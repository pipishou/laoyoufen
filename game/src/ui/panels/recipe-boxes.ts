import type { FlavorEffect } from "../../data/flavor";
import type { GradeDef } from "../../data/grades";
import { TOPPINGS } from "../../data/ingredients";
import { PAIRING_TOTAL } from "../../data/pairing";
import type { PairingEffect } from "../../data/pairing";
import { flavorSummary, flavorViews, nearlyFlavor } from "../../sim/flavor";
import { boneViews, riceViews } from "../../sim/materials";
import { pairingSummary, pairingViews } from "../../sim/pairing";
import { qualitySummary, qualityViews, qualityWords } from "../../sim/quality";
import type { GameState } from "../../sim/state";
import { icon } from "../icons";
// 批 BV′（解 P518）：从 ui/panels.ts 拆出来的页签模块。

// 配方页右栏的几个小盒子（汤味 / 品质 / 搭配 / 进货档）与段位按钮。


export function gradeBtn(kind: "rice" | "bone", def: GradeDef<string>, active: boolean): string {
  const delta =
    def.costDelta === 0
      ? "料钱不动"
      : def.costDelta > 0
        ? `每碗 +¥${def.costDelta.toFixed(2)}`
        : `每碗 −¥${Math.abs(def.costDelta).toFixed(2)}`;
  const eff = def.soupDelta
    ? ` · 汤 ${def.soupDelta > 0 ? "+" : ""}${def.soupDelta}`
    : def.noodleDelta
      ? ` · 粉 ${def.noodleDelta > 0 ? "+" : ""}${def.noodleDelta}`
      : "";
  return `<button class="mbtn${active ? " on" : ""}" data-act="set${kind}" data-id="${def.id}" title="${def.why}｜出处：${def.source.label}"><b>${def.name}</b><i>${delta}${eff}</i></button>`;
}

export function gradesHtml(s: GameState): string {
  const r = riceViews(s);
  const b = boneViews(s);
  return (
    `<div class="grow"><span class="gk">米</span>${r.map((v) => gradeBtn("rice", v.def, v.active)).join("")}</div>` +
    `<div class="grow"><span class="gk">骨</span>${b.map((v) => gradeBtn("bone", v.def, v.active)).join("")}</div>` +
    `<div class="gnote">${r.find((v) => v.active)?.def.look ?? ""}｜${b.find((v) => v.active)?.def.look ?? ""}</div>`
  );
}

export function effectWords(e: FlavorEffect | PairingEffect): string {
  const out: string[] = [];
  if (e.soup) out.push(`味道 +${e.soup}`);
  if (e.charm) out.push(`魅力 +${e.charm}`);
  if (e.sat) out.push(`满意 +${e.sat}`);
  if (e.patiencePct) out.push(`耐心 +${Math.round(e.patiencePct * 100)}%`);
  if (e.costPct) out.push(`料钱 −${Math.round(e.costPct * 100)}%`);
  if (e.servePct) out.push(`出碗 −${Math.round(e.servePct * 100)}%`);
  return out.join(" · ");
}

/**
 * 味道区（B1）：六条成型吃法。
 *
 * 成立的写效果，没成立的写「还差哪几味」—— 与成就同一条纪律：
 * 未达成的也写名字，让玩家看见还能试什么。
 * title 里带「什么时候最有用 + 为什么 + 出处」，想核对的人 hover 就能看到。
 */
export function flavorBoxHtml(s: GameState): string {
  const nameOf = (id: string) => TOPPINGS.find((t) => t.id === id)?.name ?? id;
  const views = flavorViews({ toppings: s.recipe.toppings, noodle: s.noodle, nameOf });
  const nearDef = nearlyFlavor(s.recipe.toppings, s.noodle);
  const nearView = nearDef ? views.find((v) => v.def.id === nearDef.id) : null;
  const head = `<div class="flavhd">${icon("pan")}这锅的味道 · ${flavorSummary(s.recipe.toppings, s.noodle)}${
    nearView ? `<span class="sechint">再添「${nearView.missing.join("、")}」就凑成「${nearView.def.name}」</span>` : ""
  }</div>`;
  const chips = views
    .map((v) => {
      const title = `${v.def.when}｜${v.def.why}｜出处：${v.def.source.map((x) => x.label).join("；")}`;
      return `<span class="flav${v.active ? " on" : ""}" title="${title}">${v.def.name}${
        v.active ? `<b>${effectWords(v.def.effect)}</b>` : `<i>还差${v.missing.join("、")}</i>`
      }</span>`;
    })
    .join("");
  return `${head}<div class="flavlist">${chips}</div>`;
}

/**
 * 进货档（批次五）：三档 chips。这一档**不收钱**，代价全在每碗料钱里 ——
 * 所以按钮上直接写乘数，让玩家自己算一碗要贵几毛。
 */
export function qualityBoxHtml(s: GameState): string {
  const views = qualityViews(s);
  const cur = views.find((v) => v.active)?.def;
  const chips = views
    .map((v) => {
      const title = `${v.def.word}｜${v.def.why}｜出处：${v.def.source.label}`;
      const act = v.def.id === (s.quality ?? "plain") ? " on" : "";
      const tag = v.def.id === (s.quality ?? "plain") ? `<b>正在用</b>` : `<i>料钱 ×${v.def.costMult}</i>`;
      return `<span class="qb${act}" data-act="quality" data-id="${v.def.id}" title="${title}">${v.def.name}${tag}</span>`;
    })
    .join("");
  return `<div class="qhd">进货 · ${qualitySummary(s)}<span class="sechint">${cur ? qualityWords(s) : ""}</span></div><div class="qlist">${chips}</div>`;
}

/**
 * 搭配区（A2）：24 条两件套。与味道区同一个写法，但**只列成立的与差一件的** ——
 * 24 条全铺出来会把配方页撑成一屏，玩家反而记不住哪条跟自己有关。
 * 其余那些收成一句「还有 N 搭要换别的配料」，想看全的去图鉴。
 */
export function pairBoxHtml(s: GameState): string {
  const nameOf = (id: string) => TOPPINGS.find((t) => t.id === id)?.name ?? id;
  const views = pairingViews({ toppings: s.recipe.toppings, nameOf });
  const on = views.filter((v) => v.active);
  const near = views.filter((v) => !v.active && v.missing.length === 1);
  const restCount = PAIRING_TOTAL - on.length - near.length;
  const head = `<div class="flavhd">${icon("bowl")}这一碗的搭配 · ${pairingSummary(s.recipe.toppings)}${
    on.length === 0 && near.length > 0
      ? `<span class="sechint">再添「${near[0]!.missing.join("、")}」就是一搭「${near[0]!.def.name}」</span>`
      : restCount > 0
        ? `<span class="sechint">还有 ${restCount} 搭要换别的配料</span>`
        : ""
  }</div>`;
  const rows = [...on, ...near]
    .slice(0, 8)
    .map((v) => {
      const title = `${v.def.why}｜出处：${v.def.source.map((x) => x.label).join("；")}`;
      return `<span class="flav${v.active ? " on" : ""}" title="${title}">${v.def.name}${
        v.active ? `<b>${effectWords(v.def.effect)}</b>` : `<i>只差${v.missing.join("、")}</i>`
      }</span>`;
    })
    .join("");
  return `${head}<div class="flavlist">${rows || `<span class="flav"><i>这一碗还没凑成任何一搭</i></span>`}</div>`;
}
