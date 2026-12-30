import { describe, expect, it } from "vitest";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, resolve } from "node:path";

/**
 * 批 MB20′（P891）结构契约：营业期那个「开热卖」按钮。
 *
 * 这批的判据一半在行为里（frenzy.test.ts 的 5 例），一半在**接线**上：
 * 按钮有没有真接到 frenzyManualStart、门槛是不是只有一处定义、写热卖状态的地方
 * 是不是只有 startFrenzy 一个、迁移有没有把 manualDay 兜回来。
 * 接线断了行为测试也照样绿（只是按钮按不动），所以这里逐个钉住。
 */

const HERE = dirname(fileURLToPath(import.meta.url));
const ROOT = resolve(HERE, "..");

function src(rel: string): string {
  return readFileSync(resolve(ROOT, rel), "utf8").replace(/\r\n/g, "\n");
}

/** 去掉整行 `//` 注释（注释里也会出现要断言的字符串，踩过假绿）。 */
function codeOnly(text: string): string {
  return text
    .split("\n")
    .filter((line) => !line.trimStart().startsWith("//"))
    .join("\n");
}

/**
 * 去掉 `/* … *\/` 块注释。
 * 病史：本批在 `.fzbtn` 后面追加了一段讲病史的注释，里面写着「也不加 !important」——
 * 拿原文找 `!important` 会当场翻红（`mb20b_probe` 首跑就是这么红的）。
 */
function cssCode(text: string): string {
  return text.replace(/\/\*[\s\S]*?\*\//g, "");
}

const HUD = codeOnly(src("src/ui/hud.ts"));
const FRENZY = codeOnly(src("src/sim/frenzy.ts"));
const SAVE = codeOnly(src("src/sim/save.ts"));
const CSS = src("src/ui/hud.css");

describe("MB20′ 主动开热卖 · 接线契约", () => {
  it("按钮在 .frenzy 里，默认 hidden，文案是「开热卖」", () => {
    const tpl = HUD.slice(HUD.indexOf('class="frenzy"'), HUD.indexOf('class="frenzy"') + 900);
    expect(tpl).toContain('class="fzbtn"');
    expect(tpl).toContain("data-frenzy-open");
    expect(tpl).toContain(" hidden>");
    expect(tpl).toContain("开热卖");
    // el 映射里必须有它，否则 handler 拿到 undefined
    expect(HUD).toMatch(/fzbtn:\s*q<HTMLButtonElement>\("\[data-frenzy-open\]"\)/);
  });

  it("点击真的调 frenzyManualStart，且只在 started 之后才通知外面（音效不该白响）", () => {
    const handler = HUD.slice(HUD.indexOf('el.fzbtn.addEventListener'), HUD.indexOf('el.fzbtn.addEventListener') + 500);
    expect(handler).toContain("frenzyManualStart(lastState)");
    expect(handler.indexOf("if (res.started)")).toBeGreaterThan(-1);
    expect(handler.indexOf("onFrenzyManual")).toBeGreaterThan(handler.indexOf("if (res.started)"));
    // 没 lastState 时直接 return（首帧还没 render 过）
    expect(handler).toContain("if (!lastState) return;");
  });

  it("门槛只有一处定义，界面不许自己写死数字", () => {
    const m = FRENZY.match(/export const FRENZY_MANUAL_MIN = (\d+);/);
    expect(m, "FRENZY_MANUAL_MIN 要有一处带数字的定义").toBeTruthy();
    const value = Number(m![1]);
    // 值的理由在 frenzy.ts 的注释里（实测 60 按不到，改成 25）；这里只钉住「是个门槛」：
    // 0 等于白送、100 等于「等自动触发就好」，两头都让这个动作消失。
    expect(value).toBeGreaterThan(0);
    expect(value).toBeLessThan(100);
    expect(FRENZY.split("FRENZY_MANUAL_MIN =").length - 1).toBe(1);
    expect(HUD).not.toContain("FRENZY_MANUAL_MIN =");
    // 批 MB107′（P1432 · S2 第二刀）：门槛与「还差 N」都在 classicWorkbench 的 hot.manual；
    // HUD 只消费结果，不再 import 门槛常量，也不自己拿门槛去减。
    expect(HUD).not.toContain("FRENZY_MANUAL_MIN");
    expect(HUD).toContain("const fzManual = hotVm.manual;");
    expect(HUD).toContain("el.fzbtn.title = fzManual.title;");
  });

  it("写热卖状态（gauge/count/until/restUntil）只有 startFrenzy 一处", () => {
    for (const field of ["f.gauge = 0", "f.count += 1", "f.until =", "f.restUntil ="]) {
      expect(FRENZY.split(field).length - 1, field).toBe(1);
    }
    // 自动与手动都必须走它
    expect(FRENZY).toContain("startFrenzy(state, now);");
    expect(FRENZY).toContain("startFrenzy(state)");
    expect(FRENZY).toMatch(/export function startFrenzy\(state: GameState, now: number = absMinuteOf\(state\)\): boolean/);
  });

  it("禁用/露出的判断每帧都做（不进 key 缓存），且挡法按固定顺序", () => {
    expect(HUD.split("el.fzbtn.disabled = fzManual.disabled;").length - 1).toBe(1);
    expect(HUD).toContain("el.fzbtn.hidden = !fzManual.visible;");
    // 「营业期」在界面判（sim 侧不看 phase —— 替身直接跑分钟，phase 永远不是 open）
    // MB109′（P1432）：营业期判断改吃只读 VM 的 topbar.phase（旧口径同值）。
    expect(HUD).toContain('const fzOpenPhase = wb.topbar.phase === "open";');
    // 顺序：落场 → 事件 → 打烊单 → 热卖中 → 冷却 → 今天开过 → 槽够不够
    const order = ['"away"', '"event"', '"report"', '"live"', '"cooling"', '"used"', '"short"'];
    let last = -1;
    for (const token of order) {
      const at = FRENZY.indexOf(token);
      expect(at, token).toBeGreaterThan(last);
      last = at;
    }
    // 规则里不许再出现 phase —— 那会把「替身会不会用」这条判据废掉
    const checkBody = FRENZY.slice(FRENZY.indexOf("export function frenzyManualCheck"));
    expect(checkBody.slice(0, 1200)).not.toContain("state.phase");
    // 必须无条件执行：VM 这一行不能在某个 if (…key…) 的块里
    const renderAt = HUD.indexOf("const fzManual = hotVm.manual;");
    expect(renderAt).toBeGreaterThan(-1);
    const before = HUD.slice(Math.max(0, renderAt - 400), renderAt);
    expect(before).not.toContain("if (key");
  });

  it("存档迁移把 manualDay 兜回 -1，脏数据不许让按钮永远亮着", () => {
    // 两条分支都要有：整块缺失时补 -1；有值但不是非负数字也补 -1
    expect(SAVE).toContain("manualDay: -1");
    const at = SAVE.indexOf("typeof fz.manualDay");
    expect(at).toBeGreaterThan(-1);
    const near = SAVE.slice(at, at + 200);
    expect(near).toContain("isFinite(fz.manualDay)");
    expect(near).toMatch(/fz\.manualDay >= 0/);
    expect(near).toContain(": -1");
  });

  it("CSS：按钮 ≥44 屏幕像素、能藏住、点得到、不靠 !important", () => {
    const code = cssCode(CSS);
    const at = code.indexOf(".fzbtn");
    expect(at).toBeGreaterThan(-1);
    const block = code.slice(at, at + 1200);
    expect(block).toContain("var(--tap-floor, max(44px, var(--tap-min)))");
    expect(block).toContain(".fzbtn[hidden]");
    expect(block).toContain("display: none");
    // `.panel { pointer-events: none; }` 会继承下来 —— 少了这一行，热区量得再大也点不穿
    expect(block).toContain("pointer-events: auto;");
    expect(block).not.toContain("!important");
    // 竖屏要把它钉在候餐卡底部（否则 44 的热区落在倍速键底下）
    expect(code).toContain('html[data-stage="portrait"] #right .frenzy');
    expect(code).toContain("position: sticky;");
  });

  it("hud.test.ts 的 options 面没被撑破：onFrenzyManual 是可选的", () => {
    expect(HUD).toMatch(/onFrenzyManual\?: \(\) => void;/);
  });
});
