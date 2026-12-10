import { investSlotsWords, investViews, investWords } from "../../sim/invest";
import type { GameState } from "../../sim/state";
import { icon } from "../icons";
import { escAttr, money } from "./shared";
import { dayIndex, dayParts } from "../../sim/calendar";
// 批 BV′（解 P518）：从 ui/panels.ts 拆出来的页签模块。

// 账本页（月度 / 年度结算 + 门路台账）。

// ─────────────────────────── 「街上听来的」展开状态（批 MB25′，解 P974） ───────────────────────────
/** 收起时画几条（批 MB24′ 的 5 条上限） */
const LEDGER_COLLAPSED = 5;
/** 日志上限（sim/events.ts 的 EVENT_LOG_LIMIT = 20）：展开也只画这么多 */
const LEDGER_LOG_LIMIT = 20;
/** 展开状态存模块级，**不进存档**；主窗把它并进面板缓存键（P975） */
let moreShown = false;

/** 账本「街上听来的」现在是不是展开态（给主窗拼缓存键用，签名别改） */
export function ledgerMoreShown(): boolean {
  return moreShown;
}

/** 收起 / 展开来回切（给主窗接 data-act="ledgermore" 用，签名别改） */
export function toggleLedgerMore(): void {
  moreShown = !moreShown;
}

/** 事件行标题里的日期：「M 月 D 日」，今天那条再加「· 今天」（P972 / P973） */
function evlogWhen(absDay: number, today: number): string {
  const p = dayParts(absDay);
  return `${p.month} 月 ${p.day} 日${absDay === today ? " · 今天" : ""}`;
}


export function ledgerHtml(s: GameState): string {
    const report = s.pendingReport;
    const reportHtml = report
      ? `<div class="report">
          <div class="rt">第 ${report.year} 年结算<span class="grade g${report.rating}">${report.rating}</span></div>
          <div class="rline">营收 ${money(report.revenue)} / 目标 ${money(report.target)}</div>
          <div class="rline">客流 ${report.customers} 位 · 平均满意度 ${report.avgSat}</div>
          <div class="rline">奖金 ${money(report.bonus)}</div>
          ${report.final ? `<div class="rline strong">三年经营结束，你就是南宁的老友粉王。</div>` : ""}
          <button type="button" class="widebtn" data-act="dismiss">收下奖金</button>
        </div>`
      : "";

    const months = s.months
      .slice(-8)
      .reverse()
      .map(
        (m) => `<div class="lrow compact">
          <div class="lname">${Math.floor(m.month / 12) + 1} 年 ${(m.month % 12) + 1} 月<span class="grade g${m.grade}">${m.grade}</span></div>
          <div class="lmeta">营收 ${money(m.revenue)} / 目标 ${money(m.target)} · 客 ${m.customers} · 满意 ${m.avgSat} · 利润 ${money(m.profit)}</div>
        </div>`,
      )
      .join("");

    const years = s.years
      .map(
        (y) => `<div class="lrow compact">
          <div class="lname">第 ${y.year} 年<span class="grade g${y.rating}">${y.rating}</span></div>
          <div class="lmeta">营收 ${money(y.revenue)} · 客 ${y.customers} · 平均满意 ${y.avgSat} · 奖金 ${money(y.bonus)}</div>
        </div>`,
      )
      .join("");

    return `${reportHtml}
      <div class="sec"><div class="sechd">${icon("crate")}月度账本 · 最近 8 个月</div>${months || `<div class="empty2">还没走完一个月。</div>`}</div>
      <div class="sec"><div class="sechd">${icon("crate")}年度成绩</div>${years || `<div class="empty2">满 12 个月出一次年度结算。</div>`}</div>
      ${streetLogSec(s)}${investLedgerSec(s)}`;
  }

  /**
   * 批 MB23′（解 P932）：「让位」这类事件只写进了 `state.events.log`，界面上一直读不到。
   *
   * 落点选账本页末（在门路那一格之前），不新开页签：账本本来就是「这一段时间的底账」，
   * 事件日志是同一件事的另一半（钱记在月结里，事记在街面上）。打烊单是 fork49 的地盘，
   * 本窗不碰；事件弹窗关掉就没了，也不适合翻旧账。
   *
   * 三条硬规矩：
   *   ① 最多 5 条、按 day 倒序（日志本身是 unshift，但读档/注入的顺序不能假定）；
   *   ② 空日志整段不出现，不留空壳；
   *   ③ 标题与正文放同一条 `.lrow` 里（`.lmeta` 是 flex:1 0 100%，宽度不够时换行，
   *      不横向滚动）。不写死字号/颜色，全部吃 `--t-*` 与现有类；
   *   ④ 多于 5 条时补一行「卷宗里还有 N 条」（批 MB24′，P958）；批 MB25′ 起可以展开
   *      （P974），日期改用 `dayParts()` 反算成「M 月 D 日」（P973），今天那条再加「今天」（P972）。
   *
   * 纯展示，不接动作：日志条目没有对应的 PanelAction，本窗也不许改 dispatch / main.ts。
   */
  function streetLogSec(s: GameState): string {
    const shown = LEDGER_COLLAPSED;
    const limit = moreShown ? LEDGER_LOG_LIMIT : shown;
    const log = Array.isArray(s.events?.log) ? s.events.log : [];
    if (log.length === 0) return "";
    const today = dayIndex(s.month, s.day);
    const rows = log
      .slice()
      .sort((a, b) => b.day - a.day)
      .slice(0, limit)
      .map(
        (row) => `<div class="lrow compact" data-evlog-row>
          <div class="lname">第 ${row.day + 1} 天 · ${evlogWhen(row.day, today)} · ${escAttr(row.title)}</div>
          <div class="lmeta">${escAttr(row.result)}</div>
        </div>`,
      )
      .join("");
    // 批 MB25′（解 P974）：收起态与批 MB24′ 逐字一致（5 条 + 「卷宗里还有 N 条」）；
    // 展开态由模块级 moreShown 控制（不进存档），行数 = 全部（上限 20）。
    // 那一下点击由主窗接线（P975）：本窗只把 data-act="ledgermore" 印在提示行上。
    const rest = log.length - shown;
    const head = moreShown ? `全部 ${Math.min(log.length, LEDGER_LOG_LIMIT)} 条` : `最近 ${shown} 条`;
    const more = moreShown
      ? `<div class="sechint" data-evlog-more data-act="ledgermore">收起（只留最近 ${shown} 条）</div>`
      : rest > 0
        ? `<div class="sechint" data-evlog-more data-act="ledgermore">只留最近 ${shown} 条 · 卷宗里还有 ${rest} 条</div>`
        : "";
    return `
  <div class="sec" data-evlog>
    <div class="sechd">${icon("crate")}街上听来的 · ${head}</div>
    ${rows}${more}
  </div>`;
  }

  /**
   * 批 BE′（解 P506）：门路位在账本里也有一格。
   *
   * 原来这个数只出现在门路那段抬头（`2 / 3 位`）——玩家一关面板就忘了自己还有没有空位，
   * 而「还剩几位」正是决定「明天要不要再认一条街」的那句话。放在账本页末，
   * 因为它跟钱一样是「这一段时间的底账」：挂着哪几条、还剩几天、几位空着。
   * 一条都没挂时也印（0 / 2 位是信息），只是换成一句说明怎么买。
   */
  function investLedgerSec(s: GameState): string {
    const live = investViews(s).filter((v) => v.active);
    const rows =
      live.length > 0
        ? live
            .map(
              (v) => `<div class="lrow compact" data-ledger-invest-id="${v.def.id}">
          <div class="lname">${v.def.name}</div>
          <div class="lmeta">${investWords(v.def)} · 还剩 ${v.leftDays} 天</div>
        </div>`,
            )
            .join("")
        : `<div class="empty2">今天没挂门路。</div>`;
    return `
  <div class="sec" data-ledger-invest>
    <div class="sechd">${icon("crate")}门路 · ${investSlotsWords(s)}</div>
    ${rows}
  </div>`;
  }
