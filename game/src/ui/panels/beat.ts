// 批 MB35b（P1057 三拍界面 / P1064 耗时与一锅 6 碗）：三拍做粉这一页。
//
// 为什么单开一页而不是塞进「店面」：这一页只干一件事 ——
//   ① 看得见：三拍各一段读数（煸干 % / 爆炒秒 / 汤温 ℃），窗口与甜点按 `data/beat.ts` 画在条上；
//   ② 点得到：三拍各一个键（煸干水分 / 起锅 / 加汤），热区吃 `--tap-floor`（44 屏幕像素地板）；
//   ③ 读得出：做完给一句人话，**只从 `beatGradeText()` 出**，界面里不另写一套说法。
//
// 界面里的数一律从 `data/beat.ts` 与 `sim/beat.ts` 读：窗口（`band`）、甜点（`coreLo/coreHi`）、
// 一锅几碗（`batchBowls()`）、一轮几分钟（`beatMinutes()`）—— 这里**没有**第二个数源。
//
// 正在做的那一锅挂在模块里（不进存档）：中途关面板这锅不算倒，但换一天就作废（`atDay` 由
// `settleBeat` 写成当天）。手上有 `<input type=range>`，按下去读的是滑块当刻的值，
// 不靠重画把值带过来 —— 重画会重写 innerHTML，滑块读出来的是 `pick` 记的那个落点。

import {
  BEAT_ORDER,
  BEAT_VERDICTS,
  beatCfg,
  beatGradeText,
  beatMinutesPerBowl,
  beatVerdictText,
  beatWindowText,
  type BeatId,
} from "../../data/beat";
import { batchBowls, beatMinutes, beatOf, beginBeat, blanchAt, boilAt, stirAt, type BeatRun } from "../../sim/beat";
import type { GameState } from "../../sim/state";

/**
 * 本批的自证串（主窗对账用）：`index.html` 的 `#hud` 上也有同一个值，
 * `curl -s http://localhost:PORT/ | Select-String 'mb35b-2026-12-13'` 能拿它，
 * 证明「量到的是这棵树」，不是别的树。改动本批标识时两处一起改。
 */
export const BEAT_BUILD = "mb35b-2026-12-13";

/** 条上画多宽（只是显示用，判档一律走 `data/beat.ts`） */
const DOMAIN: Record<BeatId, [number, number]> = {
  blanch: [0, 100],
  stir: [4, 7],
  boil: [70, 110],
};

/** 滑块的范围与默认落点（默认落在甜点中间，玩家一上手不至于连欠六次） */
const KNOB: Record<BeatId, { min: number; max: number; step: number }> = {
  blanch: { min: 0, max: 100, step: 1 },
  stir: { min: 4, max: 7, step: 0.05 },
  boil: { min: 70, max: 110, step: 1 },
};

/** 三个键上写什么（P1057 的原话：开始煸 / 起锅 / 加汤） */
const KEY_TEXT: Record<BeatId, string> = {
  blanch: "煸干水分",
  stir: "起锅",
  boil: "加汤",
};

/** 相位走到第几格（0 空手 / 1 煸 / 2 炒 / 3 汤 / 4 出锅） */
const PHASE_AT: Record<BeatRun["phase"], number> = { idle: 0, blanch: 1, stir: 2, boil: 3, done: 4 };

/** 正在做的那一锅（只在内存里；面板重画不丢，刷新页面就没了） */
let run: BeatRun | null = null;

/** 每个滑块最后停在哪（重画后滑块回到这里，而不是回到默认值） */
const pick: Record<BeatId, number> = { blanch: 75, stir: 5.5, boil: 90 };

/** 开一锅：从「煸」开始，滑块落点保留上一锅的（手是同一个手） */
export function beatRunStart(): BeatRun {
  run = beginBeat();
  return run;
}

/** 走一拍：值由界面按下去的滑块给。没开锅就先开锅（少点一次「开始煸」也算数） */
export function beatRunStep(id: BeatId, value: number): BeatRun {
  const r = run ?? beginBeat();
  const next = id === "blanch" ? blanchAt(r, value) : id === "stir" ? stirAt(r, value) : boilAt(r, value);
  // 只有真的进了下一步才记住落点：跳步（比如没煸就起锅）被 `sim/beat.ts` 原样退回时不该改读数
  if (next !== r) pick[id] = value;
  run = next;
  return run;
}

/** 这锅交出去了（`settleBeat` 已经写进状态）—— 手上空出来 */
export function beatRunReset(): void {
  run = null;
}

export function beatRunOf(): BeatRun | null {
  return run;
}

/** 重画键：这一页只看这几样东西，变了就重画（面板缓存键的第 N 次教训） */
export function beatPaneKey(s: GameState): string {
  const r = run;
  const hand = r ? `${r.phase}:${r.blanch}${r.stir}${r.boil}` : "idle";
  // 批 MB35c（P1077）：两处都读 `beatOf(state)` —— 昨天那锅不许在今天装作「今天做过」
  const today = beatOf(s);
  const b = today ? `${today.blanch}${today.stir}${today.boil}@${today.atDay}` : "none";
  // 批 MB35c（P1068）：计数从两格改三态，键必须跟着改（否则计数涨了面板不重画）
  const st = s.beatStats ? BEAT_VERDICTS.map((v) => s.beatStats?.[v] ?? 0).join("/") : "-";
  return `${hand}|${b}|${st}|${s.day}`;
}

function pctOf(id: BeatId, v: number): number {
  const [lo, hi] = DOMAIN[id];
  const n = hi > lo ? ((v - lo) / (hi - lo)) * 100 : 0;
  return Math.max(0, Math.min(100, Number.isFinite(n) ? n : 0));
}

function bandPct(id: BeatId, lo: number, hi: number): { left: number; width: number } {
  const a = pctOf(id, lo);
  const b = pctOf(id, hi);
  return { left: Math.min(a, b), width: Math.abs(b - a) };
}

/** 这一拍的落点读数（读的是「这一锅做过的」，不是滑块的当前位置） */
function readText(id: BeatId, r: BeatRun | null): string {
  const cfg = beatCfg(id);
  const at = r ? PHASE_AT[r.phase] : 0;
  const mine = PHASE_AT[id === "blanch" ? "blanch" : id === "stir" ? "stir" : "boil"];
  if (!r || at <= mine) return "还没到这一拍";
  const u = cfg.band.unit === "s" ? " 秒" : cfg.band.unit === "c" ? "℃" : "%";
  return `落点 ${pick[id]}${u} · ${beatGradeText(id, r[id], r.side[id])}`;
}

/** 三拍是不是都过了（决定结论那一行说什么） */
function phaseStep(id: BeatId, r: BeatRun | null): "todo" | "now" | "done" {
  const at = r ? PHASE_AT[r.phase] : 0;
  const i = BEAT_ORDER.indexOf(id);
  if (at >= i + 2) return "done";
  if (at === i + 1) return "now";
  return "todo";
}

export function beatHtml(s: GameState): string {
  const r = run;
  const rows = BEAT_ORDER.map((id) => {
    const cfg = beatCfg(id);
    const win = bandPct(id, cfg.band.lo, cfg.band.hi);
    const core = bandPct(id, cfg.band.coreLo, cfg.band.coreHi);
    const u = cfg.band.unit === "s" ? " 秒" : cfg.band.unit === "c" ? "℃" : "%";
    const step = phaseStep(id, r);
    // 能按的只有「这一拍」：空手时第一拍可按，做完一拍才轮到下一拍
    const on = step === "now" || (step === "todo" && id === BEAT_ORDER[0]);
    const knob = KNOB[id];
    return `
    <div class="beatrow ${step}" data-beat-row="${id}">
      <div class="beatrowhd">
        <b>${cfg.name}</b>
        <span class="beatwin">窗口 ${beatWindowText(id)}</span>
        <span class="beatsweet">甜点 ${cfg.band.coreLo}–${cfg.band.coreHi}${u}</span>
      </div>
      <div class="beatmeter" data-beat-meter="${id}">
        <i class="bzone" style="left:${win.left.toFixed(1)}%;width:${win.width.toFixed(1)}%"></i>
        <i class="bcore" style="left:${core.left.toFixed(1)}%;width:${core.width.toFixed(1)}%"></i>
        <i class="bpin" data-beat-pin="${id}" style="left:${pctOf(id, pick[id]).toFixed(1)}%"></i>
      </div>
      <div class="beatread" data-beat-read="${id}">${readText(id, r)}</div>
      <div class="beatctl">
        <input class="beatrange" type="range" data-beat-input="${id}"
               min="${knob.min}" max="${knob.max}" step="${knob.step}" value="${pick[id]}"
               aria-label="${cfg.name}">
        <button type="button" class="beatbtn${on ? "" : " off"}" data-beat-step="${id}"
                ${on ? "" : "disabled"}>${KEY_TEXT[id]}</button>
      </div>
    </div>`;
  }).join("");
  return `
  <div class="sec beatsec" data-beat data-beat-build="${BEAT_BUILD}">
    <div class="sechd">三拍做粉 · 一锅 ${batchBowls()} 碗</div>
    <div class="sechint">煸干水分 → 爆炒 5–6 秒 → 汤 80–100℃。一锅 ${batchBowls()} 碗、一轮 ${beatMinutes()} 分钟，
      摊到每碗 ${beatMinutesPerBowl()} 分钟 —— <b>做得糙也是这几分钟</b>（耗时是产能，不是质量）。</div>
    <div class="beatsteps" data-beat-steps>${BEAT_ORDER.map((id, i) => {
      const step = phaseStep(id, r);
      return `<span class="bstep ${step}">${i + 1} ${beatCfg(id).name}</span>`;
    }).join('<span class="barrow">→</span>')}</div>
    ${rows}
    <div class="beatline" data-beat-line>${beatVerdictText(beatOf(s))}</div>
  </div>`;
}
