/**
 * 顶栏「营业中」胶囊的文案与竖屏判定（批 BW′，解 P613）。
 *
 * 为什么要单独一个模块：390×844 的竖屏顶栏只给这枚胶囊 224 舞台像素，
 * 而「● 营业中 · 06:12（还剩 118 分）」在 14 真实像素下要 472 舞台像素 ——
 * 一行放不下，CSS 的 `white-space: nowrap` 只会把它切掉。竖屏能省的字是
 * 「（还剩 N 分）」：截止时间在现炒面板的进度条与「热潮」抽屉里都有，
 * 胶囊不必重复。这两个函数不碰 DOM、不碰 Phaser，所以能直接钉成单测。
 */

/** 竖屏胶囊文案；`compact` 时省掉「（还剩 N 分）」。 */
export function openPillText(clock: string, left: number, compact: boolean): string {
  return compact ? `● 营业中 ${clock}` : `● 营业中 · ${clock}（还剩 ${left} 分）`;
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
