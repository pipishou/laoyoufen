import { CONTEST_TIERS, CONTEST_TYPES, CONTEST_TYPE_BY_ID, tierOf } from "../../data/contest";
import { arenaSummary, arenaViews } from "../../sim/arena";
import { isContestMonth, monthsToContest } from "../../sim/calendar";
import { canEnter, contestScore, maxTierOf } from "../../sim/contest";
import type { RecipeScore } from "../../sim/score";
import type { GameState } from "../../sim/state";
import { levelProgressOf, tourneySummary, tourneyViews } from "../../sim/tourneys";
import { icon } from "../icons";
import { money } from "./shared";
// 批 BV′（解 P518）：从 ui/panels.ts 拆出来的页签模块。

// 比赛页。


export function contestHtml(s: GameState, _score: RecipeScore): string {
    const open = isContestMonth(s.month);
    const wait = monthsToContest(s.month);
    const maxTier = maxTierOf(s);
    const t = tierOf(maxTier);
    const gate = canEnter(s, maxTier);
    const typeRows = CONTEST_TYPES.map((c) => {
      const mine = contestScore(s, c.id);
      const g = canEnter(s, maxTier);
      /* 批 P1-2026-12-14（P1-D13）：不是比赛月时，这三颗「报名（¥0）」原来照样能点、
         点下去界面一个字都不变（实测 toasts=[]、面板文本前后相同）。这个月根本没有赛事，
         按钮就不该露出来 —— 换成一句说明。只动 ui，不碰 `sim/tourneys.ts`。 */
      const action = open
        ? `<button type="button" class="widebtn" data-act="contest" data-id="${c.id}" ${g.ok ? "" : "disabled"}>报名（${money(t.feeYuan)}）</button>`
        : `<div class="lmeta" data-contest-closed="1" style="opacity:.75">这个月没有赛事 · ${wait} 个月后开报</div>`;
      return `<div class="lrow">
          <div class="lname">${c.name} <span class="lmeta" style="display:inline">· 你的竞技分 ${mine}</span></div>
          <div class="lmeta">${c.basis}｜备战：${c.prep}</div>
          ${action}
        </div>`;
    }).join("");
    const history = s.contest.results
      .slice(-6)
      .reverse()
      .map((r) => {
        const name = CONTEST_TYPES.find((x) => x.id === r.type)?.name ?? r.type;
        return `<div class="lrow"><div class="lname">第 ${r.month + 1} 月 · ${name} · 第 ${r.rank} 名</div>
           <div class="lmeta">${r.tier} 档 · 竞技分 ${r.score} · 冠军 ${r.champion} · 奖金 ${money(r.prize)}</div></div>`;
      })
      .join("");
    const tViews = tourneyViews(s);
    const tLevels = levelProgressOf(s);
    const tourneySec = `<div class="sec">
        <div class="sechd">${icon("cup")}赛事阶梯 · ${tourneySummary(s)}</div>
        <div class="lmeta" style="padding:0 2px 8px">
          五级：街道办 → 城区 → 南宁市 → 广西 → 全国。街道办级随时能报（一天一场），
          其余跟一年两届走（六月 / 十二月，一届一场）。想报上一级，得先在下一级进过前三。
        </div>
        ${tLevels
          .map((p) => {
            const rows = tViews
              .filter((v) => v.def.level === p.level)
              .map((v) => {
                const best = v.best === 0 ? "还没进过名次" : `最好第 ${v.best} 名`;
                const times = v.played === 0 ? "" : ` · 打过 ${v.played} 次`;
                const basis = CONTEST_TYPE_BY_ID.get(v.def.type)?.basis ?? "";
                const why = v.gate.ok ? "" : `｜${v.gate.reason}`;
                return `<div class="lrow">
            <div class="lbtns"><button type="button" data-act="tourney" data-id="${v.def.id}" ${v.gate.ok ? "" : "disabled"}>${v.played > 0 ? "再打一次" : "报名"}</button></div>
            <div class="lname">${v.def.name} <span class="lmeta" style="display:inline">· ${best}${times}</span></div>
            <div class="lmeta">${v.def.host}｜比${basis}｜报名 ${v.feeYuan === 0 ? "免费" : money(v.feeYuan)} · 冠军 ${money(v.prizeYuan)} · 需第 ${v.minGrade} 段${why}</div>
          </div>`;
              })
              .join("");
            const head = p.best === 0 ? `${p.name} · ${p.played}/${p.total}` : `${p.name} · ${p.played}/${p.total} · 最好第 ${p.best} 名`;
            return `<div class="tgroup"><div class="tgname">${head}</div>${rows}</div>`;
          })
          .join("")}
      </div>`;
    const arenaCards = arenaViews(s)
      .map((v) => {
        const gate = v.open;
        const reason = gate.ok ? "" : gate.reason ?? "";
        return `<div class="lrow">
            <div class="lname">${v.def.name} <span class="lmeta" style="display:inline">· 这碗粉值 ${v.value}</span></div>
            <div class="lmeta">${v.def.pitch}｜对手：${v.rival.name}（约 ${v.rivalTarget} 分）${reason ? `｜${reason}` : ""}</div>
            <button type="button" class="widebtn" data-act="startarena" data-id="${v.def.id}" ${gate.ok ? "" : "disabled"}>上场</button>
          </div>`;
      })
      .join("");
    return `<div class="sec">
        <div class="sechd">${icon("cup")}${open ? "比赛月 · 可以报名" : `不是比赛月 · 还有 ${wait} 个月`}</div>
        <div class="lmeta" style="padding:0 2px 8px">
          一年两场，六月和十二月。你现在的段位能报 <b>${maxTier} 档</b>
          （冠军 ${money(t.prizeYuan)}，对手基准 ${t.rivalScore} 分）。段位不升，奖金封顶。
        </div>
        ${gate.ok ? "" : `<div class="hint">${gate.reason}</div>`}
        ${typeRows}
      </div>
      ${tourneySec}
      <div class="sec">
        <div class="sechd">${icon("flag")}落场 · ${arenaSummary(s)}</div>
        <div class="lmeta" style="padding:0 2px 8px">
          六十秒一场，按 1 / 2 / 3 出招，分数高的赢。一天一场，多打一场要 6 点人情。
          同一个场地看重的味道不一样：菜市口认份量，江边认香气，擂台上四样都要齐。
          赢了会当场压低同条街最强的那家：它掉一格名气，赢满三场就服气，往后少抢你一半的客。
        </div>
        ${arenaCards}
      </div>
      <div class="sec">
        <div class="sechd">${icon("grade")}档位与段位门槛</div>
        ${CONTEST_TIERS.map(
          (x) =>
            `<div class="lrow"><div class="lname">${x.tier} 档 · 冠军 ${money(x.prizeYuan)}</div>
             <div class="lmeta">报名 ${x.feeYuan === 0 ? "免费" : money(x.feeYuan)} · 需第 ${x.minGrade} 段 · 对手 ${x.rivalScore}</div></div>`,
        ).join("")}
      </div>
      <div class="sec">
        <div class="sechd">${icon("flag")}参赛记录（前三 ${s.contest.wins} 次）</div>
        ${history || `<div class="empty2">还没参加过。</div>`}
      </div>`;
  }

  /** 一条组合的效果写成一行中文，面板与图鉴共用 */
/**
 * 进货档两行（A5）。
 *
 * 与碗/门面不同，这里没有买不买的问题 —— 三档随时可换，只是每碗料钱与分数变了。
 * 所以按钮不写价格，写「每碗 +¥0.50 · 汤 +3」这种当场能算清的账。
 */
