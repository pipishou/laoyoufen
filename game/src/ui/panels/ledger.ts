import { investSlotsWords, investViews, investWords } from "../../sim/invest";
import type { GameState, MonthRecord } from "../../sim/state";
import { icon } from "../icons";
import { escAttr, money } from "./shared";
import { dayIndex, dayParts } from "../../sim/calendar";
import { eventLogDropped, eventLogDroppedSpan, eventLogDroppedUnknown } from "../../sim/events";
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

// ─────────────────────────── 批 MB27′（解 P997 / P998） ───────────────────────────
/**
 * P997：展开 12 条时面板 930 px 超出 800 px 视口（实测 modalbody 927 / 687）。
 * 做法选 A（限高 + 段内滚动）：限高由视口推导（1280×800 上 = 320 px ≈ 6.1 行），
 * 段内自己滚，`overscroll-behavior:contain` 不把滚动手势漏给面板；`tabindex=0` 让键盘也能滚。
 * 为什么不用 B（分页）：要新 data-act，接线在主窗手上；为什么不用 C（只在段尾写「下面还有 N 条」）：
 * 渲染时量不出「折在下面几条」（行高随正文换行变），写死数字就是假数字。
 * 收起提示行留在滚动格外面 —— 展开后随时能收回去，不用先滚到底。
 *
 * 【批 MB35′ 收口，P1066】`44vh` 换成 `calc(44vh - 32px)`：图标在 MB34′ 从 14 px 长到 24 px，
 * 日志行高 50 → 52 px，滚动格按 44vh 算出来 352 px 时，**段头 + 提示 + 「重载后…」那行**加起来
 * 正好把 modalbody 顶出 12 px（实测 699 / 687，`mb27b` 的 `c_expanded_12_fits_viewport` 逮到）。
 * 减掉的 32 px 就是滚动格外那三行的余量；量法见 `mb27b_probe.py` 的 `c_scroll_box_scrolls`。
 * 结构解（modalbody 改 flex column、列表 `flex:1 1 auto; min-height:0`）改动面跨三个面板，另记 P1066。
 */
const EVLOG_SCROLL_STYLE =
  "max-height:min(calc(44vh - 32px),360px);overflow-y:auto;overscroll-behavior:contain;scrollbar-gutter:stable";
/** P998 那句一次性提示的样式（不吃 .sechint，免得别的探针按类取到它） */
const EVLOG_RELOAD_STYLE = "margin:2px 0 0;font-size:var(--t-0);color:var(--wood);opacity:.85";
/** P998：提示只出现一次 —— 记在 sessionStorage（**不进存档**，主窗已拍板） */
const RELOAD_HINT_KEY = "laoyou.ledger.reloadHint";
/** 本次页面内已经印过那句提示 —— 印过就一直印（同一状态渲染两次必须逐字相同） */
let reloadHintPrinted = false;
/** 只给单测 / 探针用：模拟「之前的页面已经提示过」（node 环境里没有 sessionStorage） */
let reloadHintSuppressed = false;

/** 同一个标签页会话里，之前的页面是不是已经提示过了 */
function reloadHintSeenBefore(): boolean {
  if (reloadHintSuppressed) return true;
  try {
    return typeof sessionStorage !== "undefined" && sessionStorage.getItem(RELOAD_HINT_KEY) === "1";
  } catch {
    return false; /* 隐私模式下读不到就当还没提示过 */
  }
}

function markReloadHintSeen(): void {
  try {
    if (typeof sessionStorage !== "undefined") sessionStorage.setItem(RELOAD_HINT_KEY, "1");
  } catch {
    /* 写不进去就退化成「只在本次页面内印着」 */
  }
}

/** 现在该不该印那句重载提示（一次页面加载里最多翻转一次，之后恒定） */
function reloadHintWanted(): boolean {
  if (reloadHintPrinted) return true;
  return !reloadHintSeenBefore();
}

/** 给单测 / 探针读：本次页面里那句提示是不是已经印过（不参与渲染，也不进存档） */
export function ledgerReloadHintShown(): boolean {
  return reloadHintPrinted;
}

/**
 * 把提示状态清掉（给单测 / 探针用；不动展开态，不动存档）。
 * seen = true 模拟「之前的页面已经提示过」—— 用来验「重载后不再出现」。
 */
export function resetLedgerReloadHint(seen = false): void {
  reloadHintPrinted = false;
  reloadHintSuppressed = seen;
  try {
    if (typeof sessionStorage === "undefined") return;
    if (seen) sessionStorage.setItem(RELOAD_HINT_KEY, "1");
    else sessionStorage.removeItem(RELOAD_HINT_KEY);
  } catch {
    /* 同上 */
  }
}

/** 事件行标题里的日期：「M 月 D 日」，今天那条再加「· 今天」（P972 / P973） */
function evlogWhen(absDay: number, today: number): string {
  const p = dayParts(absDay);
  return `${p.month} 月 ${p.day} 日${absDay === today ? " · 今天" : ""}`;
}

// ─────────────────── 批 MB38′（解 P1098）：月报把「账外」那几笔摆出来 ───────────────────
/**
 * 为什么要这张表：`MonthRecord.revenue` 只是**堂食 + 分店**，而玩家这个月真收进现金的
 * 还有打包、零售、比赛奖金、事件红包、顾客回礼五笔（六处改现金的地方见 `sim/offbook.ts` 的
 * 文件头注释）。月结时它们已经被抄进 `MonthRecord`，只是账本页一个字都不念 ——
 * 玩家拿计算器一按就差几万。这批只**读**这五个字段把它画出来，`monthRevenue` 与
 * `sim/**` 一个字节都不动（动了就是改经济，四种子会变）。
 *
 * `yuan === null` 的语义：**这一格没有可靠数字**（老档没有这些字段 / 值不是有限数），
 * 界面画「—」。不要退化成 0 ——「这项没记」与「这项是 0」在账本上是两件事。
 */
export interface MonthSplitRow {
  /** 字段名（只给测试与探针定位用，界面不显示） */
  key: string;
  /** 界面文案，必须是人话（不许出现 `retailRevenue` 这种字段名） */
  label: string;
  yuan: number | null;
}

/** 五行的顺序与文案：零售 / 打包 / 奖金 / 事件 / 回礼（`MonthRecord` 里都是可选字段） */
export const MONTH_OFF_BOOK_ROWS: { key: keyof MonthRecord; label: string }[] = [
  { key: "retailRevenue", label: "零售净" },
  { key: "packRevenue", label: "打包净" },
  { key: "contestPrize", label: "比赛奖金" },
  { key: "eventCash", label: "事件红包" },
  { key: "giftReceived", label: "回礼（含年礼）" },
];

/** 有限数才算数；`undefined` / `NaN` / `Infinity` 一律 null（老档就是这一类） */
function amountOf(v: unknown): number | null {
  return typeof v === "number" && Number.isFinite(v) ? v : null;
}

/** 月报的五行明细（原样读字段，不做任何加总） */
export function monthOffBookRows(m: MonthRecord): MonthSplitRow[] {
  return MONTH_OFF_BOOK_ROWS.map((r) => ({ key: String(r.key), label: r.label, yuan: amountOf(m[r.key]) }));
}

/** 五行的和；**任一行缺失就是 null**（缺一行还给个和，等于编了个数） */
export function monthOffBookSum(m: MonthRecord): number | null {
  const rows = monthOffBookRows(m);
  if (rows.some((r) => r.yuan === null)) return null;
  return rows.reduce((a, r) => a + (r.yuan as number), 0);
}

/** 分店营收（已含在 `revenue` 里，单列出来是为了让玩家能自己减一遍） */
export function monthBranchOf(m: MonthRecord): number | null {
  return amountOf(m.branchRevenue);
}

/** 堂食 = 月报营收 − 分店（老档没有分店字段时按 0 算：那时也真没有分店） */
export function monthTangshiOf(m: MonthRecord): number | null {
  const rev = amountOf(m.revenue);
  const branch = m.branchRevenue === undefined ? 0 : amountOf(m.branchRevenue);
  return rev === null || branch === null ? null : rev - branch;
}

/**
 * 合计 = 月报营收（堂食 + 分店）+ 账外五行。
 *
 * 等价写法：堂食 + 分店 + 五行 —— 测试里两条都断言，免得「合计口径」将来各说各话。
 * `monthRevenue` 的写法（`branches.ts:225` 把分店也加进去）决定了「营收」这一格本来就含分店，
 * 所以合计不需要再单独加一次分店。
 */
export function monthGrandTotalOf(m: MonthRecord): number | null {
  const rev = amountOf(m.revenue);
  const off = monthOffBookSum(m);
  return rev === null || off === null ? null : rev + off;
}

/** 金额或「—」（null 不画成 ¥0） */
export function yuanOrDash(v: number | null): string {
  return v === null ? "—" : money(v);
}

/** 月报某一行的明细 HTML：一行五笔 + 一行合计（都带 data 标记，探针据此读数） */
function monthSplitHtml(m: MonthRecord): string {
  const rows = monthOffBookRows(m);
  const off = monthOffBookSum(m);
  const total = monthGrandTotalOf(m);
  const branch = monthBranchOf(m);
  const cells = rows
    .map((r) => `<span class="lsi" data-off="${r.key}">${r.label} ${yuanOrDash(r.yuan)}</span>`)
    .join(" · ");
  return `<div class="lmeta" data-month-split>${cells}</div>
          <div class="lmeta" data-month-total>合计 ${yuanOrDash(total)}（营收 ${yuanOrDash(amountOf(m.revenue))} + 账外五笔 ${yuanOrDash(off)}）· 其中分店 ${yuanOrDash(branch)}</div>`;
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
          ${monthSplitHtml(m)}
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
    <!-- 批 P1-2026-12-14（P1-D14）：标题写「最近 8 个月」、正文却在当月写「还没走完一个月」，
         同一屏两句话打架。标题改成「已结算的月份（最多 8 期）」，只改措辞，数据源一分没动。 -->
    <div class="sec"><div class="sechd">${icon("crate")}月度账本 · 已结算的月份（最多 8 期）</div>${months || `<div class="empty2">这个月还没结账 —— 月底打烊时出第一张月报。</div>`}</div>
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
    // 批 MB27′（解 P997）：展开态把行装进限高的滚动格；收起态逐字不变（body === rows）。
    const body = moreShown
      ? `<div data-evlog-scroll tabindex="0" role="group" aria-label="街上听来的全部条目" style="${EVLOG_SCROLL_STYLE}">${rows}</div>`
      : rows;
    // 批 MB27′（解 P998）：展开态不存档，重载后回到 5 条 —— 第一次看到时给一句说明，只给一次。
    const wantHint = !moreShown && rest > 0 && reloadHintWanted();
    const reloadHint = wantHint
      ? `<div data-evlog-reload style="${EVLOG_RELOAD_STYLE}">重载后从最近 ${shown} 条看起（展开状态不存档）</div>`
      : "";
    if (wantHint && !reloadHintPrinted) {
      reloadHintPrinted = true;
      markReloadHintSeen();
    }
    // 批 MB28′（解 P1005）：展开也只画 20 条，更早的被 sim 裁掉了 —— 段尾写清丢了多少条。
    // N 只来自 sim 的记账（`eventLogDropped`），界面不估算；一条没丢就整行不出现。
    // 这一行不吃 data-act / data-evlog-more：它只是说明，点它不该收放。
    //
    // 批 MB30′（解 P1015 / P1016）：这句话要说得出**时间**，说得出就别说谎。
    //   ① 有数有日期：「更早的 N 条没记（M 月 D 日 – M 月 D 日）」
    //   ② 有数没日期（老档 / 手改档）：「更早的 N 条没记（日期没记）」——不编日期
    //   ③ 连数都没有（比记账功能更早的存档 + 日志已顶格）：「这份存档更早，丢了多少条没记」
    const dropped = eventLogDropped(s);
    const span = eventLogDroppedSpan(s);
    const unknown = dropped <= 0 && eventLogDroppedUnknown(s);
    const when =
      span === null
        ? ""
        : span.first === span.last
          ? `${dayParts(span.first).month} 月 ${dayParts(span.first).day} 日`
          : `${dayParts(span.first).month} 月 ${dayParts(span.first).day} 日 – ${dayParts(span.last).month} 月 ${dayParts(span.last).day} 日`;
    const droppedLine =
      dropped > 0
        ? `<div class="sechint" data-evlog-dropped>更早的 ${dropped} 条没记${when ? `（${when}）` : "（日期没记）"}</div>`
        : unknown
          ? `<div class="sechint" data-evlog-dropped data-evlog-dropped-legacy>这份存档比记账功能更早，丢了多少条没记</div>`
          : "";
    return `
  <div class="sec" data-evlog>
    <div class="sechd">${icon("crate")}街上听来的 · ${head}</div>
    ${body}${more}${reloadHint}${droppedLine}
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
