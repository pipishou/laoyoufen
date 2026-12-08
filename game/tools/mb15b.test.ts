/**
 * 批 MB15′ 结构契约（P843 + P844）：事件弹窗的「关闭＝不理会」与「正文可滚」。
 *
 * 两条缺口的历史：
 *   P843 —— 事件弹窗只有「选一项」一条路，`closeX = 0`（批 MB14′ 普查实测），
 *           玩家不想管这件事只能随便点一个、白掏钱。用户拍板：给关闭叉。
 *   P844 —— `.eventbox` 没有 max-height / overflow，正文一变长就顶出视口、无处可滚。
 *
 * 关闭语义（主窗已定，本测试把它钉住）：**关闭 = 不理会** —— 不结算、不扣钱、
 * 不给好处，但必须清 `pending`。原因写在 `sim/events.ts` 的 `dismissEvent` 注释里：
 * `tickMinute` 与 `main.ts` 的 `onMinute` 都因为 `events.pending` 停表，
 * 只把弹窗 `hidden = true` 会把时钟冻住（`dayflow.test.ts` 那条停表测试钉着它）。
 *
 * 放 `game/tools/`（不是 `src/`）：`tsconfig.json` 的 include 只有 `src` 与 `vite.config.ts`，
 * 放 `src/` 里 `import "node:fs"` 会 TS2591；`vitest` 走 esbuild 不查 include。
 */
import { describe, expect, it } from "vitest";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";
import { EVENTS, EVENTS_BY_ID } from "../src/data/events";
import { dismissEvent } from "../src/sim/events";
import { createInitialState, openShop, tickMinute, type GameState } from "../src/sim/state";
import { openForBusiness } from "../src/sim/setup";

const HERE = dirname(fileURLToPath(import.meta.url));
const ROOT = join(HERE, "..", "..");
const HUD_TS = join(ROOT, "game", "src", "ui", "hud.ts");
const HUD_CSS = join(ROOT, "game", "src", "ui", "hud.css");
const EVENTS_TS = join(ROOT, "game", "src", "sim", "events.ts");
const MAIN_TS = join(ROOT, "game", "src", "main.ts");

/** 仓库里是 CRLF，直接匹配 `\n` 会永远 miss。 */
function raw(path: string): string {
  return readFileSync(path, "utf8").replace(/\r\n/g, "\n");
}

/** 只留代码、剥掉注释：病史注释里**故意**留着「只 hidden 不改 state」这类反例说明。 */
function codeOnly(text: string): string {
  return text
    .replace(/\/\*[\s\S]*?\*\//g, "")
    .split("\n")
    .filter((line) => !/^\s*\/\//.test(line))
    .join("\n");
}

/** 取一条规则的声明体（花括号配对；CSS 里没有嵌套规则，够用）。 */
function ruleBody(css: string, selector: string): string {
  const at = css.indexOf(`${selector} {`);
  if (at < 0) return "";
  const open = css.indexOf("{", at);
  const close = css.indexOf("}", open);
  return css.slice(open + 1, close);
}

function fresh(): GameState {
  const s = createInitialState("mb15b", 7);
  // phase "setup" → 选铺位开张 → "prep" → 开门 → "open"，否则 tickMinute 一律 false
  const r = openForBusiness(s, "alley", "测试老友粉");
  expect(r.ok).toBe(true);
  openShop(s);
  return s;
}

/** 给状态挂一件真事件（用数据源里第一件的 id，别手写死 id）。 */
function withPending(s: GameState): GameState {
  const first = EVENTS[0];
  s.events.pending = { id: first.id, absDay: 0 };
  return s;
}

describe("P843 · 关闭＝不理会（dismissEvent）", () => {
  it("没有 pending：返回 false，且一个字段都不改", () => {
    const s = fresh();
    const before = JSON.stringify(s.events);
    expect(dismissEvent(s)).toBe(false);
    expect(JSON.stringify(s.events)).toBe(before);
  });

  it("正常关闭：pending 清空、写一条「没理会」日志、返回 true", () => {
    const s = withPending(fresh());
    const def = EVENTS_BY_ID.get(s.events.pending!.id)!;
    expect(dismissEvent(s)).toBe(true);
    expect(s.events.pending).toBeNull();
    expect(s.events.log.length).toBe(1);
    expect(s.events.log[0]?.title).toBe(def.title);
    expect(s.events.log[0]?.result).toContain("没理会");
  });

  it("不结算：count / seen / lastFired 一个都没动", () => {
    const s = withPending(fresh());
    const id = s.events.pending!.id;
    const count = s.events.count;
    const seen = [...s.events.seen];
    expect(dismissEvent(s)).toBe(true);
    expect(s.events.count).toBe(count);
    expect(s.events.seen).toEqual(seen);
    expect(s.events.lastFired[id]).toBeUndefined();
  });

  it("死 id：清掉 pending 并返回 true，但不写日志（与 resolveEvent 兜底一致）", () => {
    const s = fresh();
    s.events.pending = { id: "no_such_event_xyz", absDay: 0 };
    expect(dismissEvent(s)).toBe(true);
    expect(s.events.pending).toBeNull();
    expect(s.events.log.length).toBe(0);
  });

  it("连按两次 / 连点两下：第二次返回 false，日志只多一条", () => {
    const s = withPending(fresh());
    expect(dismissEvent(s)).toBe(true);
    expect(dismissEvent(s)).toBe(false);
    expect(s.events.log.length).toBe(1);
  });

  it("关闭后时钟恢复（关闭前停表、关闭后能推进一分钟）", () => {
    const s = withPending(fresh());
    expect(tickMinute(s)).toBe(false);
    const before = s.flow.minuteOfDay;
    expect(dismissEvent(s)).toBe(true);
    expect(tickMinute(s)).toBe(true);
    expect(s.flow.minuteOfDay).toBe(before + 1);
  });

  it("dismissEvent 体内不许出现 lastFired / count += / seen.push", () => {
    const src = codeOnly(raw(EVENTS_TS));
    const at = src.indexOf("export function dismissEvent");
    expect(at).toBeGreaterThan(-1);
    const body = src.slice(at, src.indexOf("\n}", at) + 2);
    expect(body).not.toContain("lastFired");
    expect(body).not.toContain("count +=");
    expect(body).not.toContain("seen.push");
    expect(body).toContain("pending = null");
  });
});

describe("P843 · 界面接线（源码契约）", () => {
  it("模板：关闭叉是 `.eventbox` 第一层、带 aria-label，底部有「不结算」说明", () => {
    const src = codeOnly(raw(HUD_TS));
    const box = src.indexOf('<div class="eventbox card">');
    expect(box).toBeGreaterThan(-1);
    const inner = src.slice(box, src.indexOf("</div>`;", box));
    const closeAt = inner.indexOf("data-evt-close");
    expect(closeAt).toBeGreaterThan(-1);
    // 第一层：叉出现在 eventtag / eventtitle / 选项容器之前（不在 data-evt-choices 里）
    expect(closeAt).toBeLessThan(inner.indexOf('class="eventtag"'));
    expect(inner.indexOf("data-evt-choices")).toBeGreaterThan(closeAt);
    expect(inner).toContain('aria-label="不理会这次的事，关闭弹窗"');
    expect(inner).toContain('class="evtnote"');
    expect(inner).toContain("不理会");
    expect(inner).toContain("不结算");
  });

  it("事件委托认 [data-evt-close]，Esc 也走同一条 onEventDismiss", () => {
    const src = codeOnly(raw(HUD_TS));
    expect(src).toContain('closest<HTMLElement>("[data-evt-close]")');
    expect(src).toContain("onEventDismiss?: () => void;");
    const escAt = src.indexOf('e.key !== "Escape"');
    expect(escAt).toBeGreaterThan(-1);
    const esc = src.slice(escAt, src.indexOf("});", escAt));
    expect(esc).toContain("evtWrap.hidden");
    expect(esc).toContain("opts.onEventDismiss?.()");
  });

  it("main.ts：接上 dismissEvent，且停表那行没被删", () => {
    const src = codeOnly(raw(MAIN_TS));
    expect(src).toContain("import { dismissEvent, resolveEvent } from \"./sim/events\";");
    expect(src).toContain("onEventDismiss:");
    expect(src).toContain("dismissEvent(state)");
    expect(src).toContain("if (pending && EVENTS_BY_ID.has(pending.id)) return;");
  });
});

describe("P844 · 正文可滚（样式契约）", () => {
  it("`.eventbox` 封顶在视口内、可伸缩列；`.eventbody` 自己滚", () => {
    const css = raw(HUD_CSS);
    const box = ruleBody(css, ".eventbox");
    // 批 MB16′（解 P853）：24 舞台 px 在 320 档只有 13.3 屏幕 px ⇒ 改成 30 * var(--stage-inv)。
    // 这条断言守的是「有个基于 100% 的封顶」，具体表达式由 mb16b.test.ts 钉死。
    expect(box).toMatch(/max-height: calc\(100% - \d+px \* var\(--stage-inv, 1\)\)/);
    expect(box).not.toContain("calc(100% - 24px)");
    expect(box).toContain("overflow: hidden");
    expect(box).toContain("display: flex");
    expect(box).toContain("flex-direction: column");
    expect(box).toContain("position: relative");
    const body = ruleBody(css, ".eventbody");
    expect(body).toContain("overflow-y: auto");
    expect(body).toContain("min-height: 0");
    expect(body).toContain("flex: 1 1 auto");
  });

  it("选项常驻（flex 0 0 auto）且关闭叉有 44 屏幕 px 地板", () => {
    const css = raw(HUD_CSS);
    const choices = ruleBody(css, ".eventchoices");
    expect(choices).toContain("flex: 0 0 auto");
    expect(choices).toContain("border-top: 2px dashed var(--shadow)");
    const close = ruleBody(css, ".eventclose");
    expect(close).toContain("position: absolute");
    expect(close).toContain("min-width: var(--tap-floor, max(44px, var(--tap-min)))");
    expect(close).toContain("min-height: var(--tap-floor, max(44px, var(--tap-min)))");
    const note = ruleBody(css, ".evtnote");
    expect(note).toContain("flex: 0 0 auto");
  });

  it("窄屏收口：320 宽不横向溢出，标题给叉让位", () => {
    const css = raw(HUD_CSS);
    const at = css.lastIndexOf("@media (max-width: 420px)");
    expect(at).toBeGreaterThan(-1);
    const block = css.slice(at, css.indexOf("\n}", css.indexOf(".eventbody", at)) + 2);
    expect(block).toContain("width: calc(100% - 16px)");
    expect(block).toContain("padding-right: 54px");
  });
});
