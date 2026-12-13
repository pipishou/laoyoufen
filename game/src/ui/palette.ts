/**
 * 12 色板 —— 界面层的「名字 → 色值」映射
 *
 * 规则：
 *  1. 界面上不许再出现字面色值 —— 一律 `var(--xxx)`；canvas / Phaser 里用 `hex("ink")`。
 *  2. 真源**只有一处**：`render/palette.ts` 的 16 色（美术规范 §14.2）。这里不再抄值，
 *     只把 16 色里界面用得上的 12 个挑出来、挂成本作的历史变量名（`--ink`、`--paper`……）。
 *  3. 新增颜色 = 改 `render/palette.ts`，然后决定它挂到哪个界面变量上；不许在组件里临时加。
 *
 * 逐行映射（MB34′ 定，方案 §四）：
 *   ink   ← ink        ink2  ← douchi      wood  ← wood      sand  ← shadow
 *   cream ← paperDark  paper2← paper       paper ← riceWhite red   ← brick
 *   orange← warmOrange green ← bamboo      gold  ← mustard   blue  ← sky
 *
 * 真源里另有 4 色界面未用（chili / sourSauce / porkOffal / concrete）：
 * 保留在 render/palette.ts，标为「美术/画布侧专用」，不往界面变量上挂 —— 删了画布要缺色。
 */

import { PALETTE as ART } from "../render/palette";

/** CSS 变量名 → 色值。key 就是变量名去掉 `--` 的部分；值一律取自 render/palette.ts */
export const PALETTE = {
  ink: ART.ink, // 最深：正文、像素描边
  ink2: ART.douchi, // 次深：次级文字、木色
  wood: ART.wood, // 木褐：说明文字、摆件
  sand: ART.shadow, // 土黄：地面、进度槽底
  cream: ART.paperDark, // 米黄：浅底、分隔
  paper2: ART.paper, // 纸黄：卡片底
  paper: ART.riceWhite, // 纸白：卡片高亮底
  red: ART.brick, // 红：价格、失败、自己的比分
  orange: ART.warmOrange, // 橙：提醒、熟客
  green: ART.bamboo, // 绿：选中、成功、员工
  gold: ART.mustard, // 金：钱、段位、客人
  blue: ART.sky, // 蓝：街面、场外信息
} as const;

export type PaletteKey = keyof typeof PALETTE;

/** canvas / Phaser 用：'#3b2b1d' → 0x3b2b1d */
export function hex(key: PaletteKey): number {
  return parseInt(PALETTE[key].slice(1), 16);
}

/** 把 12 色写进 :root，运行时也保持一致（CSS 里另有同值声明，这里只做自检兜底） */
export function applyPalette(root: HTMLElement = document.documentElement): void {
  for (const [k, v] of Object.entries(PALETTE)) {
    if (!root.style.getPropertyValue(`--${k}`)) root.style.setProperty(`--${k}`, v);
  }
}

/** 像素网格：一切尺寸都是它的整数倍，避免半像素发虚 */
export const PX = 4;

/** 字号只允许四档 —— 新像素层遵守，旧界面不动（全站重排风险大于收益） */
export const FONT_SIZE = { sm: 12, md: 14, lg: 16, xl: 20 } as const;
