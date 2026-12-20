import { signatureViews, signatureWords } from "../../sim/signature";
import type { GameState } from "../../sim/state";
// 批 BV′（解 P518）：从 ui/panels.ts 拆出来的页签模块。

// 七个页签共用的小件：参数表、转义、钱、滑块行、招牌行。


export interface ParamDef {
  label: string;
  min: number;
  max: number;
  step: number;
}

export const SOUP_DEFS: readonly ParamDef[] = [
  { label: "酸笋发酵", min: 0, max: 100, step: 1 },
  { label: "豆豉量", min: 0, max: 100, step: 1 },
  { label: "猪骨浓度", min: 0, max: 100, step: 1 },
  { label: "咸度", min: 0, max: 100, step: 1 },
  { label: "鲜度", min: 0, max: 100, step: 1 },
  { label: "辣度", min: 0, max: 100, step: 1 },
  { label: "蒜香", min: 0, max: 100, step: 1 },
  { label: "汤浊度", min: 0, max: 100, step: 1 },
];

export const NOODLE_DEFS: readonly ParamDef[] = [
  { label: "米种陈度", min: 0, max: 100, step: 1 },
  { label: "发酵酸度", min: 0, max: 100, step: 1 },
  { label: "米香", min: 0, max: 100, step: 1 },
  { label: "韧性", min: 0, max: 100, step: 1 },
  { label: "汤水比", min: 20, max: 50, step: 1 },
];

export function escAttr(v: string): string {
  return v.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
}

export function money(n: number): string {
  return `¥${Math.round(n).toLocaleString("zh-CN")}`;
}

export function sliderRows(group: "soup" | "noodle", defs: readonly ParamDef[], start = 0): string {
  return defs
    .map(
      (d, k) => {
        const i = k + start;
        return (
        `<label class="sl"><span class="slk">${d.label}</span>` +
        `<input type="range" min="${d.min}" max="${d.max}" step="${d.step}" data-param="${group}:${i}">` +
        `<b data-slval="${group}:${i}">0</b></label>`
        );
      },
    )
    .join("");
}

/**
 * 招牌那一段的行（批 BI′）。
 *
 * 界面三条（`game-ui-ux` 的规矩，与设备 / 店底子同一条）：
 *   ① 一行只说一件事 —— 角标给「挂没挂 / 第几段才做」，价钱在按钮上；
 *   ② 三态写死：已挂上（无按钮）/ 挂得起（标价）/ 段位不够（写「段位不够」，点了会说第几段）；
 *   ③ 不写死像素，复用 `lrow` / `lname` / `tag2` / `lmeta` / `lbtns`，这一页不加新样式。
 */
export function signatureRowsHtml(s: GameState): string {
  return signatureViews(s)
    .map((v) => {
      const tag = v.opened
        ? `<span class="tag2 on" data-sig-tag>已挂上</span>`
        : v.gradeOk
          ? ``
          : `<span class="tag2" data-sig-tag>第 ${v.def.minGrade} 段才做</span>`;
      const btn = v.opened
        ? `<span class="tag2">挂在门口</span>`
        : `<button type="button" data-act="opensig" data-id="${v.def.id}" ${v.canOpen ? "" : "disabled"}>${
            v.gradeOk ? money(v.def.openCostYuan) : "段位不够"
          }</button>`;
      return `<div class="lrow" data-sig-row="${v.def.id}">
        <div class="lname">${v.def.name}${tag}</div>
        <div class="lmeta">${v.def.pitch}｜${signatureWords(v.def)}｜评到第 ${v.def.minGrade} 段才能挂</div>
        <div class="lbtns">${btn}</div>
      </div>`;
    })
    .join("");
}
