/**
 * 批 MB14′ 结构契约（P828）：把「事件屏到底量了什么」钉进源码。
 *
 * 这条缺口的历史：`tap_survey.py` 的 `events` 屏一直跟别的屏共用「整篇文档」采集，
 * 于是 375 档报出来的「事件屏 24 枚」里有 21 枚是弹窗**背后**的 HUD；
 * 而它真的只开了一个事件、滚 3 步就收工 —— 事件表里有 32 条。
 * 更糟的是它手写的 id 清单里有两个 id 在仓库里根本不存在
 * （`bamboo_shortage` / `street_repair`），死 id 把「只量了一个弹窗」遮了三个批次。
 *
 * 所以这里的断言全是「范围与全量还在不在」：
 *   ① 范围常量 `EVENT_SCOPE` 必须在，且指向 `.eventmodal:not([hidden]) .eventbox`；
 *   ② 选项按钮的选择器 `EVENT_CHOICES`（`[data-evt-choice]`）必须在，且被用来数枚数；
 *   ③ 事件 id 必须**从数据源读**（`event_ids()` + `events.ts`），不许再手写清单；
 *   ④ `measure_events()` 必须逐事件打开、每个事件都 `scrollTop = 0`、并报 `atBottom`；
 *   ⑤ 报告必须同时有 `total` 与 `docWide` 两个数（范围 vs 全量），否则看不出范围被放开。
 *
 * 放 `game/tools/`（不是 `src/`）：`tsconfig.json` 的 include 只有 `src` 与 `vite.config.ts`，
 * 放 `src/` 里 `import "node:fs"` 会 TS2591；`vitest` 走 esbuild 不查 include。
 */
import { describe, expect, it } from "vitest";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";

const HERE = dirname(fileURLToPath(import.meta.url));
const ROOT = join(HERE, "..", "..");
const SURVEY = join(ROOT, "tools", "gate", "tap_survey.py");
const EVENTS = join(ROOT, "game", "src", "data", "events.ts");

/** 仓库里是 CRLF，直接匹配 `\n` 会永远 miss。 */
function raw(path: string): string {
  return readFileSync(path, "utf8").replace(/\r\n/g, "\n");
}

const src = (): string => raw(SURVEY);

/**
 * 只留代码、剥掉 `#` 注释（注释里**故意**留着两个死 id 的名字当病史，
 * 断言「死 id 不许回来」时要看代码而不是注释）。
 */
function codeOnly(text: string): string {
  return text
    .split("\n")
    .map((line) => (line.trimStart().startsWith("#") ? "" : line))
    .join("\n");
}

describe("批 MB14′：事件屏的普查范围", () => {
  it("①范围常量指向弹窗自己的内容框，不是整篇文档", () => {
    expect(src()).toContain('EVENT_SCOPE = ".eventmodal:not([hidden]) .eventbox"');
    // 范围必须被真的用上：`measure_events` 里由 `event_scope()` 取到、再传给 `measure(...)`
    const fn = src().slice(src().indexOf("def measure_events"));
    expect(fn).toContain("scope = event_scope()");
    expect(fn).toContain("scope=scope");
    // 并且 `event_scope()` 只有「判别力后门」这一条放宽路径
    const helper = src().slice(src().indexOf("def event_scope()"), src().indexOf("def measure_events"));
    expect(helper).toContain("return None if EVENT_SCOPE in");
  });

  it("②选项按钮的选择器在，且枚数按它数、和 collected 枚数对得上", () => {
    expect(src()).toContain('EVENT_CHOICES = "[data-evt-choice]"');
    const fn = src().slice(src().indexOf("def measure_events"));
    expect(fn).toContain("choices");
    expect(fn).toContain("choicesMatch");
  });

  it("③事件 id 从 events.ts 读，手写清单连同两个死 id 一起消失", () => {
    const code = src();
    expect(code).toContain("def event_ids(");
    expect(code).toContain('EVENTS_SRC = os.path.join(ROOT, "game", "src", "data", "events.ts")');
    // 旧的手写元组不许回来；两个死 id 也不许作为**代码**回来（注释里留病史可以）
    expect(codeOnly(code)).not.toContain('EVENT_IDS = ("bamboo_press"');
    expect(codeOnly(code)).not.toContain("bamboo_shortage");
    // 数据源里真有 32 条，且 `event_ids` 的正则能抠出来
    const ev = raw(EVENTS);
    const ids = ev.match(/^\s*id:\s*"[a-z0-9_]+"/gm) || [];
    expect(ids.length).toBeGreaterThan(20);
    expect(code).toContain('re.findall(r\'^\\s*id:\\s*"([a-z0-9_]+)"\'');
  });

  it("④逐事件打开、每个事件先回顶部、滚到底并报 atBottom", () => {
    const fn = src().slice(src().indexOf("def measure_events"));
    expect(fn).toContain("for eid in event_ids():");
    expect(fn).toContain("open_event_one(pg, eid)");
    expect(fn).toContain("pg.evaluate(TOP)");
    expect(fn).toContain("EVENT_STATUS");
    expect(fn).toContain('"atBottom"');
    // 滚动步数不许回到「3 步收工」
    expect(src()).toContain("EVENT_STEPS = 24");
  });

  it("⑤报告同时有 total 与 docWide，且判别力字段在", () => {
    const fn = src().slice(src().indexOf("def measure_events"));
    expect(fn).toContain('"total": total');
    expect(fn).toContain('"docWide": doc_wide');
    expect(fn).toContain('"scopeShrank"');
    expect(fn).toContain('"maxPerEvent"');
    expect(fn).toContain('"eventsOpened"');
    expect(fn).toContain('"noCloseButton"');
  });

  it("⑥没有关闭叉这件事是报出来的结论，不是假装量到的", () => {
    const fn = src().slice(src().indexOf("def measure_events"));
    expect(fn).toContain("closeX");
    expect(fn).toContain("noCloseNote");
    // `hud.ts` 的事件弹窗模板里确实没有关闭控件（结论的事实依据）
    const hud = raw(join(ROOT, "game", "src", "ui", "hud.ts"));
    const tpl = hud.slice(hud.indexOf('class = "modal eventmodal"'), hud.indexOf('class = "modal eventmodal"') + 1800);
    expect(tpl).not.toContain("mclose");
  });
});
