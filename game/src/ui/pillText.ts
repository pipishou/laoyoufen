/**
 * 顶栏「营业中」胶囊的文案与竖屏判定（批 BW′，解 P613；批 MB4′ 改，解 M04）。
 *
 * 竖屏这枚胶囊的格宽是 **218 舞台像素**（实测 393×852 / 375×667 / 320×640 都一样，
 * 它 `grid-column: 4 / span 2`）。量过的三种写法：
 *
 * | 写法 | 需要宽（舞台 px） |
 * | --- | --- |
 * | `● 营业中 · 06:12（还剩 118 分）` | 303（375 上 317、320 上 293） |
 * | `● 营业中 · 118 分` | 242（320 上 293） |
 * | `● 营业中 06:12` （批 BW′ 用过的） | 218（**320 上 233，已经被切掉**） |
 * | `● 营业中` / `还剩 118 分` 两行 | 两行各 ≤ 218，三档都放得下 |
 *
 * 2026-12-05 真机试玩（M04）说的正是：竖屏只看得到「营业中 08:28」，
 * **看不到还剩几分**，想判断该不该上倍速只能自己拿钟面减关门时间。
 * 而批 BW′ 当初省掉它，理由是「现炒面板与热潮抽屉里都有」—— 那是**另一块面板**，
 * 不在这一眼上。
 *
 * 所以改成两行：第一行状态，第二行倒计时。钟面**不再抄进胶囊** ——
 * 竖屏里 `.date .clock` 一直是显示的（隐藏规则 `#topbar[data-live] .date .clock`
 * 只写在 `@media (max-height: 500px)` 那个横屏矮屏块里），同一个时间没必要写两处。
 * 这两个函数不碰 DOM、不碰 Phaser，所以能直接钉成单测。
 */

/** 竖屏两行的分隔符：CSS 用 `white-space: pre-line` 把它显示成换行。 */
export const PILL_LINE_BREAK = "\n";

/**
 * 营业中胶囊文案。
 *
 * - `compact = false`（横屏/桌面）：`● 营业中 · 06:12（还剩 118 分）` —— 一行放得下。
 * - `compact = true`（竖屏）：两行 `● 营业中` + `还剩 118 分`。
 */
export function openPillText(clock: string, left: number, compact: boolean): string {
  return compact
    ? `● 营业中${PILL_LINE_BREAK}还剩 ${left} 分`
    : `● 营业中 · ${clock}（还剩 ${left} 分）`;
}

/** 只要有一个 `dataset.stage` 就行 —— 不写死 HTMLElement，单测里能给普通对象。 */
export interface StageHolder {
  dataset?: { stage?: string } | undefined;
}

/**
 * 现在是不是竖版舞台。判据只有一处：`viewport.ts` 把形态写在
 * `<html data-stage="portrait|landscape">` 上，CSS 与 TS 都读同一个属性
 * （批 BM′ 的教训：两份断点迟早会漂）。
 */
export function isPortrait(root?: StageHolder): boolean {
  const el: StageHolder | undefined =
    root ?? (typeof document === "undefined" ? undefined : (document.documentElement as StageHolder));
  return el?.dataset?.stage === "portrait";
}
