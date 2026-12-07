import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";

/**
 * 批 MB11′（P801 + P802）：普查工具的**结构契约**。
 *
 * 这一批没有改产品代码，改的是「量得准不准」：
 * - P802：地板只能在 `tools/gate/tap_floor.py` 定义一次，谁都 `from tap_floor import`；
 * - P801：`tap_survey.py` 的 `dayreport` 视图必须**真跑一天**（点开门 → ×16 → 等 `state.dayReport`），
 *   等不到要打 `synthetic` 并以退出码 3 出声，不许静默当绿的。
 *
 * 这些约定靠人记会掉（批 MB10′ 就是一次性脚本各写一份 44×44），所以用测试钉住。
 * 测试放在 `game/tools/` 是因为 `tsconfig` 的 `include` 只有 `src`，`src` 里不能 `import "node:fs"`。
 */

const GATE = fileURLToPath(new URL("../../tools/gate/", import.meta.url));

function read(name: string): string {
  return readFileSync(`${GATE}${name}`, "utf8").replace(/\r\n/g, "\n");
}

function stripComments(src: string): string {
  return src.replace(/\/\*[\s\S]*?\*\//g, "").replace(/(^|[^:])\/\/[^\n]*/g, "$1");
}

describe("P802 · 地板只有一个定义", () => {
  it("tap_floor.py 定义了两个地板，且带 .5 容差", () => {
    const src = read("tap_floor.py");
    expect(src).toContain("TOUCH_FLOOR = (43.5, 27.5)");
    expect(src).toContain("FINE_FLOOR = (23.5, 23.5)");
  });

  it("没有别的 gate 脚本再定义一份地板", () => {
    const files = ["mb10_probe.py", "tap_survey.py", "mb9_probe.py", "mb10b_probe.py"];
    for (const f of files) {
      const src = stripComments(read(f));
      expect(src, `${f} 不应自己定义 TOUCH_FLOOR`).not.toMatch(/^TOUCH_FLOOR\s*=/m);
      expect(src, `${f} 不应自己定义 FINE_FLOOR`).not.toMatch(/^FINE_FLOOR\s*=/m);
    }
  });

  it("mb10_probe.py 从 tap_floor 取口径（不是复制粘贴）", () => {
    const src = read("mb10_probe.py");
    expect(src).toMatch(/from tap_floor import [^\n]*TOUCH_FLOOR/);
    expect(src).toMatch(/from tap_floor import [^\n]*violations/);
  });

  it("tap_survey.py 从 tap_floor 取口径", () => {
    const src = read("tap_survey.py");
    expect(src).toMatch(/from tap_floor import [^\n]*TOUCH_FLOOR/);
    expect(src).toMatch(/from tap_floor import [^\n]*COLLECT/);
  });

  // 合并次窗 P805 之后补的一条：第三个工具（WebKit 探针）也不许自带地板。
  // 次窗当初写的是 `FLOOR_TOUCH = (44.0, 28.0)`，与主窗的 43.5×27.5 差半像素 —— 肉眼看不出来，
  // 但「两把尺子」正是 P802 的病根本身。
  it("ios_probe.py 也从 tap_floor 取口径", () => {
    const src = stripComments(read("ios_probe.py"));
    expect(src).toMatch(/from tap_floor import [^\n]*TOUCH_FLOOR/);
    expect(src).toMatch(/FLOOR_TOUCH = TOUCH_FLOOR/);
    expect(src).not.toMatch(/FLOOR_TOUCH = \(\s*4[34]/);
  });
});

describe("P801 · dayreport 是真跑出来的", () => {
  it("tap_survey.py 有「开门 → ×16 → 等 state.dayReport」这条真路径", () => {
    const src = read("tap_survey.py");
    expect(src).toContain('document.querySelector(".pill").click()'.replace(/"/g, "'"));
    expect(src).toContain('[data-speed="16"]');
    expect(src).toMatch(/st\.get\("rep"\)|st\["rep"\]/);
    expect(src).toContain("synthetic");
  });

  it("等不到真打烊时不许静默通过", () => {
    const src = read("tap_survey.py");
    // 合成状态要打标 + 退出码 3
    expect(src).toMatch(/out\["views"\]\["dayreport"\]\["synthetic"\] = True/);
    expect(src).toMatch(/if dayreport_missing:\s*\n\s*return 3/);
  });

  it("六个视图都在，且 dayreport 在名单里（批 MB13′ 之后补到十屏，只许加不许减）", () => {
    const src = read("tap_survey.py");
    // 原句钉死六元组；P818 补了 events / ledger / collection / contest，这里改成逐名检查
    for (const view of ["guide", "hud", "prefs", "shop", "recipe", "dayreport"]) {
      expect(src, `VIEWS 里缺 ${view}`).toMatch(new RegExp(`VIEWS = \\([^)]*"${view}"`, "s"));
    }
  });

  it("长页要滚：SCROLLER 步数有上限（不许 while True）", () => {
    const src = read("tap_survey.py");
    expect(src).toMatch(/for _ in range\(steps\)/);
    expect(src).not.toMatch(/while True/);
  });
});
