import { investSlotsWords, investViews, investWords } from "../../sim/invest";
import type { GameState, MonthRecord } from "../../sim/state";
import { OFF_BOOK_KEYS } from "../../sim/offbook";
import type { OffBookKey } from "../../sim/offbook";
import { icon } from "../icons";
import { escAttr, money } from "./shared";
import { dayIndex, dayParts } from "../../sim/calendar";
import { eventLogDropped, eventLogDroppedSpan, eventLogDroppedUnknown } from "../../sim/events";

// 批 MB45′（解 P1130）：清单的**真源**搬到了 `sim/offbook.ts`，这里只是 re-export，
// 保证 `mb38/mb40/mb42.test.ts` 与 `tools/gate/*_probe.py` 的 import 路径一处不改。
// 屏幕上要用到的东西（文案标签、行对象、取整口径提示）仍留在界面层。
export { MONTH_SPLIT_KEYS, OFF_BOOK_KEYS, checkRowsBinding } from "../../sim/offbook";
export type { OffBookKey } from "../../sim/offbook";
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

/**
 * 账外五笔的清单**不在这个文件里** —— 真源是 `game/src/sim/offbook.ts` 的 `OFF_BOOK_KEYS`
 * （批 MB45′ / 解 P1130；上面几行是 re-export）。为什么搬家：这份清单同时被模拟层
 * （`noteOffBook` 的七格、`closeMonth` 写的六个 `MonthRecord` 字段）与界面层（月报五行）使用，
 * 住在 `ui/` 里的话，将来加一笔账外收入，改模拟的人不会想到来翻界面目录。
 *
 * 界面层只留「屏幕上要用的东西」：文案标签、行对象、取整口径提示。
 */

/** 每笔的人话标签；`Record<OffBookKey, string>` 保证加 key 时**编译期**就要求补文案 */
const OFF_BOOK_LABELS: Record<OffBookKey, string> = {
  retailRevenue: "零售净",
  packRevenue: "打包净",
  contestPrize: "比赛奖金",
  eventCash: "事件红包",
  giftReceived: "回礼（含年礼）",
};

/** 五行的顺序与文案由 `OFF_BOOK_KEYS` 派生（**清单顺序就是屏上顺序**） */
export const MONTH_OFF_BOOK_ROWS: { key: OffBookKey; label: string }[] = OFF_BOOK_KEYS.map(
  (key) => ({ key, label: OFF_BOOK_LABELS[key] }),
);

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

// ─────────────────── 批 MB45′（解 P1129）：取整口径 —— 只在真会差钱时才说一句 ───────────────────
const CN_DIGITS = ["零", "一", "二", "三", "四", "五", "六", "七", "八", "九", "十"] as const;

/** 清单长度 → 中文数字：屏上「账外五笔」这句由清单派生，不再手写死一个「五」 */
export function offBookCountWord(n: number): string {
  return CN_DIGITS[n] ?? String(n);
}

/**
 * 逐行取整相加 与 账外合计取整 差多少 —— 不差就返回 `null`（屏上**一个字符都不多**）。
 *
 * 为什么需要：`money()` 是「按元四舍五入」（`ui/panels/shared.ts:38`），而合计用的是**未取整原值**
 * （`monthGrandTotalOf`）。五行各带 `.5` 时，玩家把屏上五个数一加，与屏上「账外五笔」那一格
 * 会差 1 元 —— 本作不改印钱格式（改了帧差三屏基准全废），只在这种情况后面补一句人话。
 *
 * 口径（A 案，批 MB45′ 定）：**合计仍按未取整原值求和**，只在会差 1 元时追加说明；
 * 差值是**真算出来的**，不是写死 1。
 */
export function monthRoundNote(m: MonthRecord): string | null {
  const rows = monthOffBookRows(m);
  const off = monthOffBookSum(m);
  if (off === null || rows.some((r) => r.yuan === null)) return null;
  const byRow = rows.reduce((a, r) => a + Math.round(r.yuan as number), 0);
  const diff = byRow - Math.round(off);
  if (diff === 0) return null;
  return `合计按未取整累加，与逐行相加差 ¥${Math.abs(diff).toLocaleString("zh-CN")}`;
}

/** 金额或「—」（null 不画成 ¥0） */
export function yuanOrDash(v: number | null): string {
  return v === null ? "—" : money(v);
}

// ─────────────────── 批 MB40′（解 P1105）：把「利润怎么算出来的」摆到屏上 ───────────────────
/**
 * 缺口实况：`closeMonth` 早就算出了房租 / 工资 / 分店 / 维护 / 回礼五个数（`sim/ledger.ts:87-99`
 * 与 `profit` 用的是同一批变量），但账本页只念一个 `profit` —— 玩家拿计算器一按对不上，
 * 只能猜「利润是不是错了」。**这不是数据缺口，是界面缺口**：本批一个字段都不新增、
 * `SAVE_VERSION` 不升、`sim/**` 一个字节不动（动了就是改经济，四种子会变）。
 *
 * 两件事必须写死：
 * 1. `rent` / `wages` 是 `MonthRecord` 的**必填**字段（`save.ts` 的 `isMonthRecord` 强制它们是
 *    有限数，缺了整份存档读不进来），所以老档能画「—」的只有 `branchCost` / `rivalGift` /
 *    `upkeep` **三格**，不是五格。
 * 2. `profit = Math.round(营收原始值 − 四项支出) + 回礼`，而 `m.revenue` 是**取整后**的营收
 *    （`customer.ts:731` 累加的实收可能是小数）⇒ 拿屏上的营收按计算器，最多差 **¥1**。
 *    这一元不许四舍五入糊过去，要**写在屏上**（`data-month-calc` 里的「取整 −¥1」）。
 */
export interface MonthCostRow {
  key: string;
  label: string;
  yuan: number | null;
  /** cost = 从利润里减掉的四项；gift = 加回来的那一项 */
  kind: "cost" | "gift";
}

/** 五项的顺序与文案：房租 / 工资 / 分店 / 维护（减）+ 回礼（加） */
export const MONTH_COST_ROWS: { key: keyof MonthRecord; label: string; kind: "cost" | "gift" }[] = [
  { key: "rent", label: "房租", kind: "cost" },
  { key: "wages", label: "工资", kind: "cost" },
  { key: "branchCost", label: "分店", kind: "cost" },
  { key: "upkeep", label: "维护", kind: "cost" },
  { key: "rivalGift", label: "回礼", kind: "gift" },
];

/** 五项原样读字段（不做任何加总；缺字段就是 null，界面画「—」） */
export function monthCostRows(m: MonthRecord): MonthCostRow[] {
  return MONTH_COST_ROWS.map((r) => ({ key: String(r.key), label: r.label, yuan: amountOf(m[r.key]), kind: r.kind }));
}

/** 四项支出的和；**任一缺失就是 null**（缺一笔还给个和，等于编了个数） */
export function monthCostSum(m: MonthRecord): number | null {
  const rows = monthCostRows(m).filter((r) => r.kind === "cost");
  if (rows.some((r) => r.yuan === null)) return null;
  return rows.reduce((a, r) => a + (r.yuan as number), 0);
}

/** 加回来的那一项（回礼 / 街坊食材抵扣）；缺失为 null */
export function monthGiftOf(m: MonthRecord): number | null {
  return amountOf(m.rivalGift);
}

export interface MonthCalc {
  /** 屏上营收（`m.revenue`，已取整） */
  revenue: number | null;
  /** 四项支出之和 */
  costSum: number | null;
  gift: number | null;
  /** 算式结果 = 营收 − 支出之和 + 回礼；任一项缺失为 null */
  result: number | null;
  /** 记账利润（`m.profit`） */
  profit: number;
  /** 算式结果与利润的**整数差**（0 = 逐位相符；±1 = 营收取整造成）；不可算时为 null */
  residual: number | null;
}

/**
 * 把「营收 − 房租 − 工资 − 分店 − 维护 + 回礼 = 利润」这条算式复算一遍。
 * `residual` 只可能是 0 或 ±1（`Math.round(a − S)` 与 `Math.round(a) − S` 的差），
 * 所以差 1 元时界面能明确说「取整」，而不是让玩家觉得账错了。
 */
export function monthCalc(m: MonthRecord): MonthCalc {
  const revenue = amountOf(m.revenue);
  const costSum = monthCostSum(m);
  const gift = monthGiftOf(m);
  const result = revenue === null || costSum === null || gift === null ? null : revenue - costSum + gift;
  return {
    revenue,
    costSum,
    gift,
    result,
    profit: m.profit,
    residual: result === null ? null : Math.round(result) - m.profit,
  };
}

/** 「取整 −¥1」/「取整 +¥1」/「逐位相符」；算不出来时说清缺了哪几笔 */
function monthCalcRemark(c: MonthCalc, m: MonthRecord): string {
  if (c.result === null) {
    const missing = monthCostRows(m)
      .filter((r) => r.yuan === null)
      .map((r) => r.label)
      .join("、");
    return `老档没记${missing}，这条算式算不准`;
  }
  if (c.residual === 0) return "逐位相符";
  const sign = (c.residual as number) < 0 ? "−" : "+";
  return `营收取整 ${sign}${money(Math.abs(c.residual as number))}`;
}

/** 月报的一行：四项支出 + 回礼（都带 data 标记，探针据此读数） */
function monthCostHtml(m: MonthRecord): string {
  const rows = monthCostRows(m);
  const cells = rows
    .map(
      (r) =>
        `<span class="lsi" data-cost="${r.key}">${r.kind === "gift" ? "+" : "−"}${r.label} ${yuanOrDash(r.yuan)}</span>`,
    )
    .join(" · ");
  const c = monthCalc(m);
  return `<div class="lmeta" data-month-cost>${cells}</div>
          <div class="lmeta" data-month-calc>算式 ${yuanOrDash(c.revenue)} − 支出 ${yuanOrDash(c.costSum)} + 回礼 ${yuanOrDash(c.gift)} = 结余（未扣料钱）${money(c.profit)} · ${monthCalcRemark(c, m)} · 料钱按碗从现金里扣，不在这一行</div>`;
}

// ─────────────────── 批 MB40′（解 P1107）：本月至今（未结账也要能看） ───────────────────
/**
 * 为什么需要：月报只在**月底打烊那一刻**才出现，玩家手里只有 HUD 上「营收 ¥X / 目标 ¥Y」一行 ——
 * 这个月到底收进来多少、花了多少，月中完全看不见。
 *
 * 一条硬边界：**只显示已经发生的数**。房租、分店成本、设备维护都是「月结时才扣」，
 * 这里如果调 `monthlyRentOf` / `monthlyUpkeepOf` 去**预估**月底要扣多少，那就是拿今天的段位
 * 编一个月底的数（段位会变、员工会变），等于在账本上写谎话。所以本段刻意不出现这两个函数
 * （`mb40_probe.py` 里有一条静态检查盯着），末尾只留一句「利润等月结才准」。
 */
export interface MonthSoFarRow {
  key: string;
  label: string;
  yuan: number;
}

/** 本月至今已发生的进项（账外那五笔缺省按 0：累加器没建 = 这个月还没这类流水） */
export function monthSoFarRows(s: GameState): MonthSoFarRow[] {
  const ob = s.offBook;
  const n = (v: number | undefined): number => (typeof v === "number" && Number.isFinite(v) ? v : 0);
  return [
    { key: "monthRevenue", label: "堂食 + 分店营收", yuan: n(s.monthRevenue) },
    { key: "pack", label: "打包净", yuan: n(ob?.pack) },
    { key: "retail", label: "零售净", yuan: n(ob?.retail) },
    { key: "contest", label: "比赛奖金", yuan: n(ob?.contest) },
    { key: "event", label: "事件红包", yuan: n(ob?.event) },
    { key: "gift", label: "顾客回礼", yuan: n(ob?.gift) },
  ];
}

/** 本月至今的实收合计（已发生的六笔之和，不含任何预估） */
export function monthSoFarTotal(s: GameState): number {
  return monthSoFarRows(s).reduce((a, r) => a + r.yuan, 0);
}

/** 本月至今的一段 HTML：一笔合计 + 六笔明细 + 已发工资与客流，末尾一句「等月结」（P1107） */
function monthSoFarHtml(s: GameState): string {
  const rows = monthSoFarRows(s);
  const total = monthSoFarTotal(s);
  const cells = rows
    .map((r) => `<span class="lsi" data-sofar="${r.key}">${r.label} ${money(r.yuan)}</span>`)
    .join(" · ");
  return `<div class="lrow compact" data-month-sofar>
          <div class="lname">本月至今${s.finished ? "" : " · 还没结账"}</div>
          <div class="lmeta">实收 ${money(total)} · 工资已发 ${money(s.monthWages ?? 0)} · 客 ${s.monthServed ?? 0} · 流失 ${s.monthLost ?? 0}</div>
          <div class="lmeta" data-sofar-detail>${cells}</div>
          <div class="lmeta" data-sofar-note>月底打烊时才扣房租、分店成本与设备维护 —— 结余（未扣料钱）要等月结算出来才准。</div>
        </div>`;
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
  // 批 MB45′（解 P1129）：整数局面下 note === null ⇒ 这一段与上一批**逐字节相同**（帧差不重存）。
  const note = monthRoundNote(m);
  const noteHtml = note ? ` · <span class="lmeta-sub" data-month-round>${note}</span>` : "";
  return `<div class="lmeta" data-month-split>${cells}</div>
          <div class="lmeta" data-month-total>合计 ${yuanOrDash(total)}（营收 ${yuanOrDash(amountOf(m.revenue))} + 账外${offBookCountWord(OFF_BOOK_KEYS.length)}笔 ${yuanOrDash(off)}）· 其中分店 ${yuanOrDash(branch)} · 含账外收入，不是到手钱${noteHtml}</div>`;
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
          <div class="lmeta">营收 ${money(m.revenue)} / 目标 ${money(m.target)} · 客 ${m.customers} · 满意 ${m.avgSat} · 结余（未扣料钱）${money(m.profit)}</div>
          ${monthCostHtml(m)}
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
    <div class="sec"><div class="sechd">${icon("crate")}月度账本 · 已结算的月份（最多 8 期）</div>${monthSoFarHtml(s)}${months || `<div class="empty2">这个月还没结账 —— 月底打烊时出第一张月报。</div>`}</div>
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
