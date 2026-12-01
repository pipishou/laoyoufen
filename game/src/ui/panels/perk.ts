import { perkFamilies, perkPoints, perkSummary, perkViews } from "../../sim/perk";
import type { GameState } from "../../sim/state";
import type { PerkEffect } from "../../data/perk";
import { icon } from "../icons";
// 批 BV′（解 P518）：从 ui/panels.ts 拆出来的页签模块。

// 手艺（技法点数树）页。

/**
 * 批 CB′（解 P603）：格面上的**短效果**。
 *
 * 原来效果词只写在 `title` 里 —— 触屏没有 hover，等于没有。
 * 格面一共 46 屏幕像素宽（见 hud.css 的手机档地板），放不下「味道末段 +1」这种整句，
 * 所以缩成 2–4 个字：`味+1` / `浇+1` / `碗−0.1` / `人情+2`，再用页面顶部那行图例解释。
 * 整句仍然留在 `title` 里，桌面端 hover 还能看全。
 */
export function perkGainBadge(e: PerkEffect): string {
  if (e.kind === "taste") return `味+${e.amount}`;
  if (e.kind === "topping") return `浇+${e.amount}`;
  if (e.kind === "serve") return `碗−${e.amount.toFixed(1)}`;
  return `人情+${e.amount}`;
}


export function perkHtml(s: GameState): string {
    const views = perkViews(s);
    const pts = perkPoints(s);
    const fams = perkFamilies(s);
    const familyColor: Record<string, string> = {
      heat: "red",
      knife: "gold",
      memory: "green",
      human: "blue",
    };
    const blocks = fams
      .map((fam) => {
        const cells = fam.rows
          .map((v) => {
            const rec = fam.rec === v.def.id;
            const cls = v.owned ? "pc on" : v.affordable ? "pc can" : v.blocked ? "pc blk" : "pc";
            const title = `${rec ? "先点这个 · " : ""}${v.def.name}｜${v.effectWords}｜${v.reason || "点一下就用掉手艺点"}`;
            const gain = perkGainBadge(v.def.effect);
            return `<button type="button" class="${cls}${rec ? " rec" : ""} ${familyColor[fam.family] ?? "ink"}" data-act="buyperk" data-id="${v.def.id}"${rec ? ' data-rec="1"' : ""} title="${title}"><span class="pcname">${v.def.name}</span><span class="pcgain">${gain}</span></button>`;
          })
          .join("");
        return `<div class="pblock"><div class="phead">${fam.name}<span class="tag2">${fam.owned} / ${fam.total}</span></div><div class="ptree">${cells}</div></div>`;
      })
      .join("");
    // 批 BX′（P591 落地时的顺手一修）：每一条线的「下一项为什么还不能点」
    // 原来说在按钮的 `title` 里 —— 触屏上没有 hover，等于没说。
    // 这里把四条线各自的下一项摊成一行可见的字（不加新 CSS 类，用现成 .lmeta）。
    const nextWords = fams
      .map((fam) => {
        const nx = fam.rows.find((v) => !v.owned);
        if (!nx) return "";
        return `${fam.name}「${nx.def.name}」${nx.reason ? `：${nx.reason}` : ""}`;
      })
      .filter((x) => x !== "")
      .join("｜");
    return `
  <div class="sec">
    <div class="sechd">${icon("star")}${perkSummary(s)}</div>
    <div class="sechint">段位每升一级发手艺点，一共 ${perkPoints(s)} 点在手。<b>点了就退不回来</b>，四条线各管一头：镬气管味道、刀工管浇头、记性管出碗、人情管人情。线要从最便宜那一项起手，前一项没点，后一项写「先点「X」」。</div>
    <div class="ppoints">还剩 <b>${pts}</b> 点手艺</div>
    <div class="lmeta" data-perk-legend>格面第二行是效果：<b>味+N</b> 味道末段 · <b>浇+N</b> 加购多一个浇头 · <b>碗−0.1</b> 出碗分 · <b>人情+N</b> 人情日上限</div>
    ${blocks}
    <div class="lmeta">${views.filter((v) => v.owned).length} / ${views.length} 项已经点上</div>
    ${nextWords ? `<div class="lmeta" data-perk-next>四条线下一项：${nextWords}</div>` : ""}
  </div>`;
  }
