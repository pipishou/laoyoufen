/**
 * 批 MB25′ 主窗（解 P976）：`--t-5` 不再是一个「拍出来的数」，而是从 `--t-4` 按比例导出。
 *
 * 病根（实测，五档）：
 *   改前 `--t-5` 是字面量（基础档 34px、横屏档 44px、竖屏档 34px）。它在 667×375 上只有
 *   18.33 屏幕像素，而同一屏的正文大号 `--t-4` 是 22.0 —— **大数字比正文还小**。
 *   44 这个数没有任何量尺支撑，只是「比 34 大一点，免得标题比正文小」的猜测。
 *
 * 口径：34 / 22 = 1.5455 就是原来那一对（t-4 22、t-5 34）的比。
 *   于是 `--t-5: calc(var(--t-4) * 1.5455)` 在任何视口恒为「正文大号 × 1.5455」，
 *   竖屏落屏逐位不变（22.13 / 18.89），667×375 从 18.33 抬到 34.0。
 */
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";

const root = fileURLToPath(new URL("../", import.meta.url));
const type = readFileSync(root + "src/ui/type-scale.css", "utf8");
const hud = readFileSync(root + "src/ui/hud.css", "utf8");

const RATIO = 34 / 22; // 1.545454…

describe("P976 --t-5 由 --t-4 按比例导出", () => {
  it("四处在定义，全部是比例式，没有一处字面 px", () => {
    const hits = type.match(/--t-5: calc\(var\(--t-4\) \* 1\.5455\);/g) ?? [];
    expect(hits.length, "四处：:root / 竖屏 / 横屏 / 屏幕坐标层").toBe(4);
    expect(type).not.toMatch(/--t-5:\s*\d+(\.\d+)?px/);
  });

  it("比例的字面值就是 34/22，与注释里那句话一致", () => {
    const m = type.match(/--t-5: calc\(var\(--t-4\) \* (\d+\.\d+)\);/);
    expect(m, "比例式要在").not.toBeNull();
    const used = Number((m as RegExpMatchArray)[1]);
    expect(Math.abs(used - RATIO)).toBeLessThan(5e-4);
  });

  it("--t-4 的四档没被顺手改掉（上限 32 / 66，下限 22）", () => {
    expect(type).toContain("--t-4: min(32px, max(22px, calc(22px * var(--stage-inv, 1))));");
    expect(type).toContain("--t-4: min(66px, max(22px, calc(22px * var(--stage-inv, 1))));");
    expect(type).toContain("  --t-4: 22px;");
  });

  it("唯一用点还在：.scorebig b 用 var(--t-5)，没有别的选择器直接写数字字号", () => {
    expect(hud).toContain(".scorebig b {");
    expect(hud).toMatch(/\.scorebig b \{[^}]*font-size: var\(--t-5\);/);
    // 六个 UI CSS 里 t-5 只出现在这一处
    expect((hud.match(/var\(--t-5\)/g) ?? []).length).toBe(1);
  });

  it("横屏块里再没有 44px 这个拍出来的值", () => {
    const at = type.indexOf('html[data-stage="landscape"]');
    expect(at).toBeGreaterThan(-1);
    const block = type.slice(at, at + 1400);
    expect(block).not.toContain("--t-5: 44px");
    expect(block).toContain("--t-5: calc(var(--t-4) * 1.5455);");
  });
});

// ─────────────────────────── P975：账本提示行的接线（主窗） ───────────────────────────
// 副窗3 只负责把 `data-act="ledgermore"` 印在提示行上、把 `toggleLedgerMore()` 导出；
// 点一下能不能重画，是本窗的事。三处必须同时在场，缺一处就是「点了没反应」。
const dispatch = readFileSync(root + "src/ui/panels/dispatch.ts", "utf8");
const main = readFileSync(root + "src/main.ts", "utf8");
const panels = readFileSync(root + "src/ui/panels.ts", "utf8");
const ledger = readFileSync(root + "src/ui/panels/ledger.ts", "utf8");

describe("P975 账本「街上听来的」展开键接线", () => {
  it("dispatch 有 ledgermore 分支，且调的是 actions.toggleLedgerMore()", () => {
    expect(dispatch).toMatch(/case "ledgermore":[\s\S]{0,200}actions\.toggleLedgerMore\(\);/);
  });

  it("main.ts 把动作接到实现上，并且刷新面板", () => {
    expect(main).toMatch(/import \{ toggleLedgerMore as toggleLedgerMoreImpl \} from "\.\/ui\/panels\/ledger";/);
    expect(main).toMatch(/toggleLedgerMore\(\) \{[\s\S]{0,200}toggleLedgerMoreImpl\(\);[\s\S]{0,120}refresh\(\);/);
  });

  it("账本缓存键并进了展开态与月/日（P983），否则点了不重画", () => {
    const line = panels.split("\n").find((l) => l.includes("ledgerMoreShown()")) ?? "";
    expect(line, "账本 key 那行要带上展开态").not.toBe("");
    expect(line).toContain("${s.month}:${s.day}");
    expect(line).toContain('ledgerMoreShown() ? "all" : "some"');
  });

  it("展开状态是模块级、不进存档（重进游戏回到收起）", () => {
    expect(ledger).toMatch(/let moreShown = false;/);
    const save = readFileSync(root + "src/sim/save.ts", "utf8");
    expect(save).not.toContain("moreShown");
  });
});
