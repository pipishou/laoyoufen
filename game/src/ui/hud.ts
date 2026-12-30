import type { EventNarrative } from "../ai/director";
import { playSfx } from "../audio/sfx";
import { applyPrefs, defaultPrefs, leanNote, loadPrefs, nextVolume, prefAnnounce, prefAriaText, prefValueWord, savePrefs, togglePref, type Prefs } from "./prefs";
import { badSaveBackupLabel, escapeText, playtestUploadResultText, playtestUploadStateText, type BadSaveBackupInfo, type PlaytestUploadResult, type PlaytestUploadState } from "./playtest";
import { ARCHETYPE_BY_ID } from "../data/customers";
import { EVENTS_BY_ID } from "../data/events";
import { isPressureEvent } from "../sim/events";
import { TOPPINGS } from "../data/ingredients";
import { LIKES_TOTAL } from "../sim/collection";
import { clockOf, minutesLeft, SHOP_CLOSE_LABEL, SHOP_OPEN_LABEL } from "../sim/shop-hours";
import { queueMaxOf } from "../sim/unlocks";
import { favorOf } from "../sim/favor";
import { hookVoiceContext, hookVoiceKeyFor, nextHook } from "../sim/hook";
import { tierBudgetPct } from "../sim/guest-tier";
import { tierById } from "../data/guest-tier";
import { checkGrade } from "../sim/grade";
import { alignMarks } from "../sim/align";
import { DEMAND_DAY } from "../data/demand";
import { crewFacts } from "../sim/crew";
import { talkFor, talkVoiceContext } from "../sim/talk";
import { tierBoard, tierCells } from "../sim/tier";
import { lossWhyOf, menuLineOf } from "../sim/advice";
import { manualSections } from "../data/manual";
import { manualRead } from "../sim/manual";
import {
  dayNoteBookCount,
  dayNoteCanExpand,
  dayNoteMoreShown,
  dayNoteOf,
  expandHintOf,
  setDayNoteMoreShown,
  toggleDayNoteMore,
  waitHintOf,
} from "./dayNote";
import { isPortrait, openPillText } from "./pillText";
import {
  TOAST_LIFETIME_MS,
  toastElapsedMs,
  toastFadeOpacity,
  toastLeftAfter,
  toastVisibleBy,
  unreadCountLabel,
  unreadCoveredText,
  unreadLiveText,
  unreadMarkText,
  unreadNewestFirst,
} from "./toast-clock";
import { actTodayLine } from "../sim/script-days";
import { fetchLine, getLine, localLine } from "../ai/lines";
import { priceTolerance, SERVE_MINUTES } from "../sim/customer";
import type { DayRecord, GameState } from "../sim/state";
// 批 MB31′（解 P1034）：存档进出的结果类型 —— HUD 只念，不判（判定在 `sim/save-io.ts`）
import type { SaveActionResult } from "../sim/save-io";
import { demandCapOf } from "../sim/district";
import { hedgedMarketIds, investSlotsWords, leanedMarketIds } from "../sim/invest";
import {
  FRENZY_MANUAL_MIN,
  SHIFT_PULL_COST,
  SHIFT_PULL_MINUTES,
  SHIFT_SERVE_MINUTES,
  absDayOf,
  frenzyActive,
  frenzyLeftMinutes,
  frenzyManualCheck,
  frenzyManualStart,
  shiftCheck,
  shiftStart,
  shiftUsedToday,
} from "../sim/frenzy";
import { isContestMonth, monthsToContest } from "../sim/calendar";
import { mountPhoneDock } from "./phoneDock";
import { paintPixelV5ClassicBackdrop } from "./pixelV5";
// 批 MB106′（P1432 · S2 第一刀）：顶栏与左卡月报改从只读视图模型 `classicWorkbench(state)` 取值。
import { classicWorkbench } from "./classicWorkbench";
import { mountClassicTodayCards } from "./classicTodayCardsPanel";

/** 成就进度显示：上万用「1.2万」，避免长串数字把成就条挤爆 */
function fmtProgress(n: number): string {
  if (n >= 10_000) return `${(n / 10_000).toFixed(n >= 100_000 ? 0 : 1)}万`;
  if (n >= 1_000) return `${Math.round(n / 100) / 10}千`;
  return String(Math.round(n));
}
import type { RecipeScore } from "../sim/score";
import { bowlMinutes, serveMultiplier } from "../sim/staff";
import { equipServeMultiplier, slowestStation, stageMinutes } from "../sim/equipment";
import { STATION_NAMES } from "../data/equipment";
import {
  marketOf,
  marketPairWords,
  marketWords,
  tomorrowMarketWords,
} from "../sim/market";
import { levelOf, nextStep, toppingXpOf, xpWords } from "../sim/topping-xp";
import { icon } from "./icons";

/**
 * 老友粉工序：炒料（煸酸笋、爆蒜米豆豉辣椒酱）与煮粉同步起锅，
 * 中途合煮（下高汤、放米粉），最后盛装。依据 DB4501/T 0046—2024。
 */
const COOK_STAGES = ["炒料", "煮粉", "合煮", "出餐"] as const;

const TREND_ROWS = [
  { key: "sourBamboo", label: "酸笋", hint: "越热，爱吃酸的客人来得越勤" },
  { key: "douchi", label: "豆豉", hint: "越热，偏好咸香的客人来得越勤" },
  { key: "porkOffal", label: "猪杂", hint: "越热，要浓汤重口的客人来得越勤" },
  { key: "broth", label: "老友汤", hint: "越热，认汤底的客人来得越勤" },
] as const;

const MENU_ITEMS = [
  { label: "配方", icon: "bowl", tab: "recipe" },
  { label: "员工", icon: "staff", tab: "staff" },
  { label: "店铺", icon: "shop", tab: "shop" },
  { label: "比赛", icon: "cup", tab: "contest" },
  { label: "图鉴", icon: "book", tab: "collection" },
  { label: "账本", icon: "crate", tab: "ledger" },
] as const;

const SPEEDS = [1, 4, 8, 16] as const;

function formatMoney(n: number): string {
  return `¥${Math.round(n).toLocaleString("zh-CN")}`;
}

/**
 * 带正负号的金额（批 MB32′，解 P1033）。
 *
 * 月结这一笔平时是负的（房租/分店/维护压过街坊回礼），年界拿到奖金时可能变成正的。
 * 结算那一句必须把符号念出来，否则「本月账已结（¥1,381）」会被读成进账。
 * 用真正的减号「−」（U+2212）而不是连字符，数字列对齐时不会错位。
 */
function formatSigned(n: number): string {
  const v = Math.round(n);
  return v < 0 ? `−¥${Math.abs(v).toLocaleString("zh-CN")}` : `+¥${v.toLocaleString("zh-CN")}`;
}

function pct(v: number): string {
  return `${Math.round(v)}%`;
}

export interface HudOptions {
  /** 点配料条上的芯片时回调，由 main 负责改 state 并重算分数 */
  onToggleTopping?: (id: string) => void;
  /** 底部菜单打开面板 */
  onOpenTab?: (tab: string) => void;
  /** 倍速 */
  onSpeed?: (speed: number) => void;
  /** 当前倍速 */
  getSpeed?: () => number;
  /** 事件弹窗里选了第几个选项 */
  onEventChoice?: (index: number) => void;
  /** 事件弹窗被关掉（关闭叉 / Esc）：这次事件不理会，不结算（批 MB15′，解 P843） */
  onEventDismiss?: () => void;
  /** 点顶栏音乐按钮 */
  onToggleAudio?: () => void;
  /** 当前是否静音 */
  getAudioMuted?: () => boolean;
  /** 顶栏「开门营业」：把 phase 从 prep 推到 open */
  onOpenShop?: () => void;
  /** 日结单「明天继续」：清掉日结、进次日准备 */
  onNextDay?: () => void;
  /**
   * 打烊单上的「去店铺 ↳」（批 MB52′，解 P1200）。
   *
   * 打烊单里写着「卡在座位」（`lostQueue` 那一行），但这一屏原来只有一颗「收工 ›」——
   * 玩家一关就忘了，30 天试玩报告里一次也没进过店铺页。这颗按钮只做两件事：
   * 关打烊单（`ackDayReport`）+ 打开店铺页签，走的是已有的 `onOpenTab("shop")` 那条路。
   * 为什么不在 hud 里自己开面板：面板是 main 的懒加载模块，hud 手里没有它。
   */
  onDayGotoShop?: () => void;
  /**
   * 补结条「知道了」（批 MB32′，解 P1033）。
   *
   * 读档时发现整月没结，`resumeSettle()` 已经把账补了并把 `settleNotice` 挂上；
   * 这条提示弹着的时候时钟停住（`main.onMinute` 直接 return），
   * 玩家点这一下才恢复 —— 与「事件弹窗压栈即停表」同一条规矩。
   */
  onAckSettle?: () => void;
  /** 设置里点开一页操作说明 —— 与图鉴页手册同一本账（批 AG′，解 P413） */
  onManualRead?: (id: string) => void;
  /**
   * 营业期满槽手动开了热卖（批 MB20′，解 P891）。
   * 状态本身由 `sim/frenzy.ts` 的 `frenzyManualStart()` 改好了，这里只是**通知**，
   * 给 main 挂音效/飘字用 —— 没有它按钮照样能开（HUD 不靠 main 才生效）。
   */
  onFrenzyManual?: () => void;
  /**
   * 营业期另外两个动作（批 MB21′，解 P905）：亲自端碗 / 招呼熟客。
   * 与 `onFrenzyManual` 同构 —— 状态由 `sim/frenzy.ts` 的 `shiftStart()` 改好，
   * 这里只把「开了哪个动作、扣了多少钱」告诉 main，让它配音效与飘字。
   */
  onShiftAction?: (kind: "serve" | "pull", paidYuan: number) => void;
  /**
   * 设置里「导出存档」（批 MB31′，解 P1034）：把现在的局面存成一个文件。
   * 存什么、叫什么名字、怎么下载都归 `sim/save-io.ts` + main；HUD 只把结果念出来。
   */
  onSaveExport?: () => SaveActionResult;
  /**
   * 设置里「导入存档」：玩家选了一个文件的全文就交上来。
   * **校验与落库都在 main**（先校验、后写入），HUD 只负责转发文本与念结果 ——
   * 界面这层手里一个字节的存档都不碰，判据 A3「拒绝时 localStorage 不变」才不会漏在 UI 里。
   */
  onSaveImport?: (text: string) => SaveActionResult;
  /**
   * 设置里「导出试玩记录」（批 MB48a′，解 G5）：把这次的摘要、每天的账与采样存成 JSON。
   * 与「导出存档」同一条规矩 —— 存什么、叫什么名字都归 `sim/telemetry.ts` + main，
   * HUD 只把结果念出来（`prefsSaveStatus`）。
   */
  onPlaytestExport?: () => SaveActionResult;
  /**
   * 设置里「上传试玩记录」（批 MB49′，解 P1154）：马上把这一份传一次，不看 10 分钟门槛。
   *
   * 为什么要有这颗按钮：手机上 Shift+U 按不出来（没有键盘），而「遇到怪事把文件发回」
   * 在手机上意味着「先下载、再找文件、再发」，掉一步就断了。上传结果**由 main 给原文**
   * （`uploadPlaytest()` 的返回值），怎么念归 HUD，句子在 `ui/playtest.ts` 里。
   */
  onPlaytestUpload?: () => Promise<PlaytestUploadResult> | PlaytestUploadResult;
  /**
   * 「上传试玩记录」下面那句状态实况要的三个事实：开没开、上次挂在哪、这一局多少分钟。
   * 由 main 现问 `sim/telemetry.ts`（`uploadEnabled` / `uploadPending` / `summarize`）——
   * 界面这层**不缓存、不推算**，否则「自动上传开着」会和真实行为对不上（那就是撒谎）。
   */
  getPlaytestUploadState?: () => PlaytestUploadState;
  /**
   * 设置里「坏档备份」（批 MB49′，解 P1152）：这台机器上实际存在的备份键与长度。
   * 只读 —— 本批不做清理/上限，理由写在 `docs/批MB49-试玩反馈入口-2026-12-15.md` 的新缺口里。
   */
  getBadSaveBackups?: () => BadSaveBackupInfo[];
  /** 点某一行的「下载」：把那份备份原文存成文件（内容与命名都归 main）。 */
  onBadSaveDownload?: (key: string) => SaveActionResult;
}

export interface Hud {
  render(state: GameState, score: RecipeScore): void;
  /** 只有 key 仍是当前事件时才覆盖文案，避免异步晚到写错弹窗 */
  setEventNarrative(key: string, narrative: EventNarrative): void;
  /** 屏幕下方飘一条结果文案；kind=like 用开罗式「新发现」高亮 */
  showToast(text: string, kind?: "info" | "like"): void;
}

function trendClass(v: number): string {
  if (v >= 60) return "hot";
  if (v >= 40) return "warm";
  return "";
}

/**
 * 顶栏「紧」档的门槛（批 FB′ 解 P631）。
 *
 * 横屏顶栏（`hud.responsive.css` 的 `@media (max-height: 500px)` 块）舞台宽 1024，
 * 正常数值下刚好排得下；到后期（¥1,234,567 / 客流 1,234/1,234 / 常客 999 喜好 999/999）
 * 按自然宽度要 1266，比 1024 多 242 —— 那时营业按钮会被压到 85 舞台 px，比
 * 「● 营业中」四个字还短。所以数值顶出容器时给 `#topbar` 打 `data-tight`，
 * CSS 里那档把年份、时钟、间距、内边距让出去，保住按钮 120 的底线。
 *
 * 这两个函数是纯的，便于单测；真正的量测在 `mountHud` 的 render 里（量之前先摘掉
 * `data-tight`，所以判据与属性无关，不会来回抖）。
 */
export function topbarNeedsTight(
  scrollWidth: number,
  clientWidth: number,
  pillOverflow = 0,
): boolean {
  // 批 MB8′（解 P770）：只看顶栏不够 —— 营业胶囊自己是 `overflow: hidden`，
  // 顶栏 `scrollWidth` 与 `clientWidth` 仍然相等（1024×500 实测 1024 / 1024），
  // 于是 5 位数的现金就已经把「（还剩 119 分）」截掉，9 位数更短（228 / 340）。
  // 胶囊量出来的溢出必须一起算进来，紧档才会真的触发。
  return scrollWidth > clientWidth + 2 || pillOverflow > 2;
}

/**
 * 顶栏量测的签名（批 MB7′ 解 P644）：只记**每项文字的长度**。
 *
 * 为什么不记整串文字：时钟每秒都变（`06:04 → 06:05`），整串比较等于每秒量一次
 * layout；而宽度真正会变的时刻只有「字符数变了」（`¥9,999 → ¥10,000`）或
 * 「缩放变了」（那由 `resize` / `ResizeObserver` 负责，见 `queueTopbarMeasure`）。
 */
export function widthSignatureOf(texts: readonly string[]): string {
  return texts.map((t) => t.length).join(",");
}

/** 取真实顶栏的签名 —— `widthSignatureOf` 的 DOM 版，顺序与 DOM 一致 */
export function topbarWidthSignature(root: HTMLElement): string {
  return widthSignatureOf(Array.from(root.children, (c) => c.textContent ?? ""));
}

/** 「紧」档要摘掉哪些东西（写在这里是为了让单测与 CSS 注释对得上同一份账） */
export const TOPBAR_TIGHT_GIVES_UP = ["年份", "时钟", "常客与喜好", "间距 4→2", "内边距 4→2"] as const;

/**
 * 批 MB38′（解 P1098）：打烊单「营业额」旁边那句旁注。
 *
 * 为什么要念：日结单的 `revenue` **含当天零售净**（`state.ts` 的 `rec.revenue + rt.net`），
 * 而月报的 `revenue` 只算堂食与分店（零售走 `offBook` 另记）—— 同一个词「营业额」两处口径不同，
 * 玩家会以为月报算错了。这里只说一句「（含零售 ¥X）」，X 直接读当天钉住的 `retailNet`，
 * 界面一分不算。今天没有零售（或字段缺失）就一个字都不加，免得天天挂个 ¥0。
 */
export function dayRevenueNote(rep: DayRecord | null | undefined): string {
  const net = rep?.retailNet;
  if (typeof net !== "number" || !Number.isFinite(net) || net <= 0) return "";
  return `（含零售 ${formatMoney(net)}）`;
}

/** HUD 是 DOM 覆盖层，Canvas 里不画字（规范 §6）。模板只建一次，之后按 state 打补丁。 */
export function mountHud(root: HTMLElement, opts: HudOptions = {}): Hud {
  const trendRows = TREND_ROWS.map(
    (r, i) =>
      `<div class="row" title="${r.hint}"><span class="nm">${r.label}</span><span class="track"><i data-trend="${i}"></i></span><span class="pct" data-trendpct="${i}">0%</span></div>`,
  ).join("");

  const menuBtns = MENU_ITEMS.map(
    (m) =>
      `<button type="button" class="btn" data-tab="${m.tab}">` +
      `${icon(m.icon)}${m.label}</button>`,
  ).join("");

  const speedBtns = SPEEDS.map(
    (s) => `<button type="button" class="spd" data-speed="${s}">×${s}</button>`,
  ).join("");

  const chips = TOPPINGS.map(
    (t) =>
      `<button type="button" class="chip" data-top="${t.id}" title="${t.tags.join("/")} · ¥${t.cost}">${t.name}<b class="xl" data-xp="${t.id}"></b></button>`,
  ).join("");

  root.innerHTML = `
  <div id="topbar">
    <div class="logo" data-shopname>老友粉店</div>
    <!-- 批 MB52′（P1197）：日期拆成两段（年·月 / 日·钟），CSS 才能在正常高度横屏把它钉成
         固定两行。原来是一整行自然折行 —— 店名长 + 数值大时折成 3–4 行，被定高的顶栏上下裁掉。
         data-year / data-month / data-day / data-clock 四个钩子与更新逻辑一字未动。 -->
    <div class="date"><span class="d1">第 <b data-year>1</b> 年 · <b data-month>1</b> 月</span><span class="d2"><b data-day>1</b> 日<span class="clock" data-clock>06:00</span></span></div>
    <!-- 批 MB78′（2026-12-20）：手机竖屏专用的紧凑日期（1 个文本节点，由 render 从上面四个钩子拼来）。
         桌面/平板不显示（hud.css .pdate{display:none}）；.date 在手机块里隐藏。 -->
    <span class="pdate" data-pdate></span>
    <div class="stat"><span class="k">现金</span><span class="v" data-cash>¥0</span></div>
    <div class="stat"><span class="k">评价</span><span class="stars" data-stars>☆☆☆☆☆</span><span class="v" data-rep>0.0</span></div>
    <div class="stat"><span class="k">今日客流</span><span class="v" data-today>0</span><span class="k" data-cap>/40</span><span class="bar-mini"><i data-flowbar></i></span></div>
    <div class="stat" data-regs-stat title="顾客的酸 / 辣 / 浓 / 淡偏好，对上几维就记几维；偏好发现得越多，常客回访越勤"><span class="k">常客</span><span class="v" data-regs>0</span><span class="k">喜好</span><span class="v" data-likes>0/${LIKES_TOTAL}</span></div>
    <!-- 批 MB55′（解 P1202）：data-tight 时上面那格整格被 CSS 收起（顶栏塞不下），
         这枚紧凑入口**只在 tight 时显示**（hud.responsive.css），点它开图鉴看全 -->
    <button type="button" class="regsjump" data-regs-jump title="窄屏把「常客 / 喜好」从顶栏收起来了 —— 点这里开图鉴看全"><span class="k">常客</span> <b data-regs-jump-n>0</b> <span class="k">喜好</span> <b data-regs-jump-likes>0/${LIKES_TOTAL}</b></button>
    <div class="stat"><span class="k">员工</span><span class="v" data-staffn>0</span></div>
    <div class="spacer"></div>
    <button type="button" class="prefsbtn" data-prefs title="设置：音乐、音效、音量、高对比、大字、省电">设置</button>
    <button type="button" class="audio" data-audio title="背景音乐与音效">音乐</button>
    <button type="button" class="morebtn" data-more title="本月热潮：营收与参考线、下一个成就">热潮</button>
    <div id="todaycards" class="todaycards-slot">
      <button type="button" class="todaycards-trigger" data-today-open="primary" aria-label="打开今日牌（只读预告）">今日牌</button>
    </div>
    <button type="button" class="pill prep" data-openpill title="营业时间 06:00–14:00，开门后才开始走时间">● 开门营业</button>
    <button type="button" class="databtn" data-hud-data aria-label="打开数据面板" aria-controls="datahud" aria-expanded="false" title="今日数据、设置、音乐与热潮">数据</button>
  </div>

  <div id="left" class="panel card">
    <div class="ttl">本 月 热 潮</div>
    ${trendRows}
    <div class="goal">
      <div class="lab">本 月 营 收 · 参 考 线（不 判 定 成 败）</div>
      <div class="num">¥<b data-rev>0</b> / <span data-target>¥0</span></div>
      <div class="track big"><i data-goalbar></i></div>
    </div>
    <div class="goal ach">
      <div class="lab">下 一 目 标 · 段 <span data-grade>0</span>/11</div>
      <div class="achlist" data-achlist></div>
    </div>
  </div>

  <div id="cook" class="card">
    <div class="cookttl"><span class="ct-brand">老 友 粉 · </span><span class="ct-full">现 炒 现 煮</span><span class="ct-now">现炒现煮</span></div>
    <!-- 批 MB78′：工序四格两套壳 —— 桌面/平板/横屏是原来的 <span data-cook-lbl>（不是触屏目标，几何与原版一致）；
         手机竖屏（≤520）才显示可点的 <button class="cstep" data-cook-step>（44px 地板），见 mobile.css MB78′ 块。 -->
    <div class="cookstage">${COOK_STAGES.map((n, i) => `<span data-cook-lbl="${i}">${n}</span>`).join("")}${COOK_STAGES.map((n, i) => `<button type="button" class="cstep" data-cook-step="${i}" title="这一碗现在走到「${n}」这一步">${n}</button>`).join("")}</div>
    <div class="cookbar"><i data-cookbar></i></div>
    <div class="cooknow" data-cooknow>等客落座</div>
    <!-- 批 MB78′（2026-12-20）· 单操作卡：手机竖屏把「这一碗」正文、短读与详情键搬进这一格
         （syncOpCard()）；桌面/平板这一格永远空着（#cook .opdish{display:none}）。 -->
    <div class="opdish" data-opdish></div>
  </div>

  <div id="right" class="panel card">
    <!-- 批 MB78′（2026-12-20）：手机竖屏候餐卡收成这一行摘要（44px 高的按钮），点开成叠层看全。 -->
    <button type="button" class="rightsum" data-right-more aria-expanded="false" title="候餐、排队、满意与热卖：点开看详情"><span data-right-sum>候餐 0/12 · 满意 -- · 热卖 0%</span></button>
    <div class="ttl">候 餐 顾 客</div>
    <div class="custlist" data-custlist>
      <div class="empty" data-waiting>开门后顾客会排到这里</div>
    </div>
    <div class="row queue">
      <span class="nm">排队</span>
      <span class="track"><i data-queuebar></i></span>
      <span class="pct" data-queue>0/8</span>
    </div>
    <div class="row queue sat">
      <span class="nm">满意</span>
      <span class="track"><i data-satbar></i></span>
      <span class="pct" data-sat>--</span>
    </div>
    <div class="caprow chips" data-caprow title="产能 = 座位数 × 每碗出餐时间；扩充座位或换灶才提得上去">座位 4 · 出餐 6 分/碗</div>
    <div class="frenzy" data-frenzy title="热卖：门口有人排队、客人又吃得满意，槽就往上走；出碗越慢的店攒得越吃力。涨满后来客翻倍半小时">
      <div class="fzbar"><i data-frenzybar></i></div>
      <div class="fztxt" data-frenzytxt>热卖槽 0%</div>
      <!-- 批 MB20′（解 P891）：营业期第一个主动动作 —— 槽攒到 25% 就能自己兑现。
           批 MB21′（解 P905）：营业期一共三个动作，另外两个在下面的 .fzacts 里。
           三个都只在 phase=open 时露出来，文案与能否点**全由 sim/frenzy.ts 判**
           （frenzyManualCheck() / shiftCheck()）——界面不许自己再算一遍门槛。
           注意：这段注释在模板字符串里，不能写反引号（会把模板提前截断，tsc 报 1005）。 -->
      <div class="fzacts" data-fzacts>
        <button type="button" class="fzbtn" data-frenzy-open hidden>开热卖</button>
        <button type="button" class="fzbtn fzact" data-shift="serve" hidden>亲自端碗</button>
        <button type="button" class="fzbtn fzact" data-shift="pull" hidden>招呼熟客</button>
      </div>
    </div>
  </div>

  <div id="float" class="card">
    <svg class="ico" width="26" height="26" viewBox="0 0 16 16" shape-rendering="crispEdges">
      <g fill="#3b2b1d"><rect x="1" y="7" width="14" height="1"/><rect x="2" y="8" width="12" height="1"/><rect x="3" y="9" width="10" height="2"/><rect x="5" y="11" width="6" height="1"/></g>
      <g fill="#ffc845"><rect x="4" y="6" width="2" height="1"/><rect x="9" y="5" width="2" height="1"/></g>
    </svg>
    <div>
      <!-- 批 P1-2026-12-14（P1-D11）：面板里这张菜单卡叫「味道」，HUD 这边原来叫「口味」，
           同一个数字两个名字。统一用「味道」（四维表的正名）。 -->
      <div class="t1">老友粉 · 味道 <b data-total>--</b><i class="tgrade" data-taste-grade></i></div>
      <div class="t2" data-subs>汤 -- · 粉 -- · 魅 --</div>
      <div class="t2" data-econ>售价 ¥-- · 成本 ¥--</div>
      <div class="tierrow" data-tiers></div>
      <div class="mktrow" data-market></div>
    </div>
    <button type="button" class="dishmore" data-dish-more aria-expanded="false" title="展开味道四维与今日行情">详情</button>
  </div>

  <div id="tray" class="card">
    <div class="trayttl"><span class="trayttl-lead">浇头</span><span class="trayttl-long"> · 点一下加进这碗 </span><span data-topcount>0/35</span></div>
    <div class="chips">${chips}</div>
  </div>

  <div id="bottombar">
    ${menuBtns}
    <button type="button" class="dockmore" data-dock-more aria-expanded="false" title="更多：倍速与存档">更多</button>
    <div class="speedbox">
      <div class="speedttl">时间</div>
      <div class="speedbtns">${speedBtns}</div>
    </div>
    <div class="status">
      <div>存档 <b data-save>已保存</b></div>
      <div>接续码 <b data-code>------</b></div>
    </div>
  </div>

  <!-- 批 MB77′（解 P1344）：手机顶栏只留最常看的两行。今日客流 / 常客 / 喜好 / 员工 /
       热卖槽，以及设置 / 音乐 / 热潮，都收进这张「数据」卡；桌面与平板不显示入口，
       原按钮仍留在顶栏。卡片自带关闭 ×，Esc 也关，关掉把焦点还给顶栏入口。 -->
  <div id="datahud" class="card" role="dialog" aria-labelledby="datahudtitle" hidden>
    <div class="datahd">
      <span class="datattl" id="datahudtitle">今日店铺数据</span>
      <button type="button" class="dataclose" data-data-close aria-label="关闭数据面板" title="关闭">×</button>
    </div>
    <div class="dataacts" data-data-actions></div>
    <div class="datarows">
      <div class="drow"><span class="dk">今日客流</span><span class="dval"><b data-data-today>0</b><span data-data-cap>/0</span></span></div>
      <div class="drow"><span class="dk">常客</span><span class="dval"><b data-data-regs>0</b></span></div>
      <div class="drow"><span class="dk">喜好</span><span class="dval"><b data-data-likes>0/0</b></span></div>
      <div class="drow"><span class="dk">员工</span><span class="dval"><b data-data-staffn>0</b></span></div>
      <div class="drow"><span class="dk">热卖槽</span><span class="dval"><b data-data-frenzy>0%</b></span></div>
    </div>
  </div>`;

  // 批 MB97′：classic 也站在同一间 V5 斜俯骑楼店里。画布只是静态底图，
  // 既不吃点击也不读存档；所有控件、数字和交互还是下面这套真实 HUD。
  const v5bg = document.createElement("canvas");
  v5bg.className = "classic-v5-bg";
  v5bg.width = 720;
  v5bg.height = 450;
  v5bg.setAttribute("aria-hidden", "true");
  const drawV5Backdrop = (): void => {
    if (v5bg.isConnected) paintPixelV5ClassicBackdrop(v5bg);
  };
  root.prepend(v5bg);
  drawV5Backdrop();
  if (document.fonts?.load) {
    void document.fonts
      .load('24px "Laoyou Pixel"')
      .then(drawV5Backdrop)
      .catch(() => {
        /* 字体加载失败时保持 CSS 回退字，不影响 HUD */
      });
  }

  const q = <T extends Element = HTMLElement>(sel: string): T => {
    const el = root.querySelector(sel);
    if (!el) throw new Error(`HUD 缺元素: ${sel}`);
    return el as T;
  };

  const evtWrap = document.createElement("div");
  evtWrap.className = "modal eventmodal";
  evtWrap.hidden = true;
  // 关闭叉与底部说明是批 MB15′（解 P843）加的：过去只有「选一项」一条路，
  // 玩家不想管这件事就只能随便点一个、白掏钱。关闭 = 不理会（不结算），
  // 语义落在 sim/events.ts 的 dismissEvent 上 —— 只把弹窗藏起来会把时钟冻住。
  evtWrap.innerHTML = `
    <div class="eventbox card">
      <button type="button" class="eventclose" data-evt-close aria-label="不理会这次的事，关闭弹窗">×</button>
      <div class="eventtag">今日突发</div>
      <div class="eventtitle" data-evt-title></div>
      <div class="eventbody" data-evt-body></div>
      <div class="evtsrc" data-evt-src>街上听来的</div>
      <div class="evtnote evtfu" data-evt-followup hidden style="display:none"></div>
      <div class="eventchoices" data-evt-choices></div>
      <div class="evtnote">关闭＝不理会，这次的事就过去了（不结算）</div>
    </div>`;
  root.appendChild(evtWrap);

  /**
   * 日结单：打烊那一刻的数字，点「明天继续」才进次日。
   * 开罗的「打烊报数」就是这个位置——不看一眼今天卖了多少，
   * 玩家就没法把「味道/价格/座位」的改动和结果对上号。
   */
  const dayWrap = document.createElement("div");
  dayWrap.className = "modal dayreport";
  dayWrap.hidden = true;
  dayWrap.innerHTML = `
    <div class="daybox card">
      <div class="dayhd"><span class="dttl">今天打烊了</span><span class="ddate" data-day-date></span><span class="dsettle" data-day-settle></span></div>
      <div class="daygrid">
        <div class="dcell"><span class="dk">营业额</span><span class="dv" data-day-rev>¥0</span><span class="dsub" data-day-rev-sub></span></div>
        <div class="dcell"><span class="dk">卖出去</span><span class="dv" data-day-served>0 碗</span></div>
        <div class="dcell"><span class="dk">走了</span><span class="dv" data-day-lost>0 位</span></div>
        <div class="dcell"><span class="dk">平均满意</span><span class="dv" data-day-sat>--</span></div>
      </div>
      <div class="daybody" data-day-body>
        <div class="daynote" data-day-note></div>
        <!-- 批 MB59′（解 P1220）：日注里出现「店铺页的…」时，在这句话旁边给一个直达入口
             （data-day-note-shop，锚到店铺页的 shop-expand 扩店段）；没有这句时 hidden 不占高度。 -->
        <button type="button" class="daybtn quiet" data-day-note-shop hidden>去店铺看 ↳</button>
        <button type="button" class="daybtn daymore" data-act="daynotemore" hidden></button>
        <div class="dayhook" data-day-hook><span class="hookmain" data-hook-main></span><span class="hookwhy" data-hook-why></span><span class="hookline" data-hook-line></span></div>
        <div class="daywhy"><span data-act-line></span><span data-demand-line></span><span data-crew-line></span><span data-loss-line></span><span data-menu-line></span><span data-invest-line></span><span data-thick-line></span><span data-why-fold></span></div>
      </div>
      <div class="dayfoot">
        <span class="dcash"><span class="dcashlab">现金 </span><b data-day-cash>¥0</b></span>
        <span class="dslots" data-invest-slots></span>
        <span class="dhint" data-day-hint></span>
        <span class="dhint" data-day-morehint></span>
        <!-- 批 P1-2026-12-14（P1-D03）：原来写「明天继续 ›」，玩家以为点了会自动开门（实测只关单，
             第二天要自己按右上「● 开门营业」）。改成「收工 ›」把动作说准；补的引导句放进 title，
             不加新的一行 —— 加了会把 daybody 挤矮（mb30 的 a_f/b_f_short_no_regress 实测 568x320
             正文 86 < 100 被判红），这行本来就是「不放新行」的地方。 -->
        <!-- 批 MB52′（P1200）：单里写着「顶到 65 碗（卡在座位）」「119 位站在门口没进来」，
             却只有一颗「收工 ›」—— 玩家看完就忘了去哪加座位。在「收工 ›」左边补一颗
             「去店铺 ↳」：关单 + 打开店铺页签（走已有 onOpenTab("shop") 那条路）。
             字比「收工 ›」轻（.daybtn.quiet），不抢主按钮的位置。 -->
        <button type="button" class="daybtn quiet" data-day-goto-shop title="关掉这张单，打开店铺页 —— 座位、灶位、隔墙都在那一页">去店铺 ↳</button>
        <button type="button" class="daybtn" data-day-next title="关掉这张单，回到明早 06:00；开张要自己按右上「● 开门营业」">收工 ›</button>
      </div>
    </div>`;
  root.appendChild(dayWrap);

  /**
   * 补结条（批 MB32′，解 P1033）：读档时发现整月没结，`resumeSettle()` 已经补过账，
   * 这一条只是**告诉玩家**补了多少，并且弹着的时候时钟停住。
   *
   * 为什么不用事件弹窗：那条弹窗要绑事件定义（`EVENTS_BY_ID`），而这里没有「事件」，
   * 只有一笔账。做一条不挡画面、只挡时钟的横条，成本最低且不打断玩法。
   */
  const settleBar = document.createElement("div");
  settleBar.className = "settlebar";
  settleBar.hidden = true;
  settleBar.innerHTML = `
    <span class="settlemsg" data-settle-text></span>
    <button type="button" class="settleack" data-settle-ack>知道了</button>`;
  root.appendChild(settleBar);


  const dayRev = dayWrap.querySelector("[data-day-rev]") as HTMLElement;
  /** 营业额旁注（批 MB38′，解 P1098）：只有当天真有零售才出字 */
  const dayRevSub = dayWrap.querySelector("[data-day-rev-sub]") as HTMLElement;
  const dayServed = dayWrap.querySelector("[data-day-served]") as HTMLElement;
  const dayLost = dayWrap.querySelector("[data-day-lost]") as HTMLElement;
  const daySat = dayWrap.querySelector("[data-day-sat]") as HTMLElement;
  const dayDate = dayWrap.querySelector("[data-day-date]") as HTMLElement;
  const dayCash = dayWrap.querySelector("[data-day-cash]") as HTMLElement;
  /** 打烊单上的结算状态句（批 MB32′，解 P1033）：整月结没结、结了多少 */
  const daySettle = dayWrap.querySelector("[data-day-settle]") as HTMLElement;
  const settleText = settleBar.querySelector("[data-settle-text]") as HTMLElement;
  const dayNote = dayWrap.querySelector("[data-day-note]") as HTMLElement;
  const dayNoteShop = dayWrap.querySelector("[data-day-note-shop]") as HTMLButtonElement;
  const dayHook = dayWrap.querySelector("[data-day-hook]") as HTMLElement;
  const hookMain = dayWrap.querySelector("[data-hook-main]") as HTMLElement;
  const hookWhy = dayWrap.querySelector("[data-hook-why]") as HTMLElement;
  const hookLine = dayWrap.querySelector("[data-hook-line]") as HTMLElement;
  const lossLine = dayWrap.querySelector("[data-loss-line]") as HTMLElement;
  const menuLine = dayWrap.querySelector("[data-menu-line]") as HTMLElement;
  const investLine = dayWrap.querySelector("[data-invest-line]") as HTMLElement;
  // 批 BE′（解 P506）：打烊单脚注里的门路位
  const investSlotsFoot = dayWrap.querySelector("[data-invest-slots]") as HTMLElement;
  // 批 MB10′（解 P671）：脚注提示句由 `renderDay()` 决定念不念，所以得先拿到它
  const dayFootHint = dayWrap.querySelector("[data-day-hint]") as HTMLElement;
  /**
   * 批 MB26′（解 P981 / P982）：「看全部 / 收起」按钮与「上面还有内容」滚动暗示。
   *
   * 两个都在打烊单里，但都不属于 `GameState`：展开态是「这一屏要不要看全」的开关，
   * 滚动暗示只跟 `.daybody` 的滚动位置走。按钮放正文末尾（收起时正好跟在「还有 N 条」下面），
   * 暗示放底脚（`.dhint:empty` 不占行，滚到底就消失，一个字都不挡正文）。
   */
  const dayBodyEl = dayWrap.querySelector("[data-day-body]") as HTMLElement;
  const dayMoreBtn = dayWrap.querySelector('[data-act="daynotemore"]') as HTMLButtonElement;
  const dayMoreHint = dayWrap.querySelector("[data-day-morehint]") as HTMLElement;
  /** 上一次画日注的参数：点「看全部」时只重画这一行，不必等下一次 render */
  let noteArgs: Parameters<typeof dayNoteOf> | null = null;
  let noteSig = "";
  let noteRep: unknown = null;

  /** 只重画日注那一行 + 展开按钮 + 滚动暗示（批 MB26′，解 P981 / P982） */
  function paintDayNote(): void {
    if (!noteArgs) return;
    const text = dayNoteOf(...noteArgs);
    const rep = noteArgs[0];
    const wait = noteArgs[4] ?? null;
    const count = dayNoteBookCount(rep, wait?.book);
    const all = dayNoteMoreShown();
    // `sig` 没变就整段早退：读 `scrollHeight` 会强制回流，而 `render` 每帧都会走到这里。
    const sig = `${text}|${count}|${all}`;
    if (sig === noteSig) return;
    noteSig = sig;
    dayNote.textContent = text;
    // 批 MB59′（解 P1220）：日注里点名「店铺页的…」时，旁边那枚可点入口显形；不点名就藏着
    dayNoteShop.hidden = !text.includes("店铺页的");
    const canMore = dayNoteCanExpand(rep, wait?.book);
    dayMoreBtn.hidden = !canMore;
    dayMoreBtn.textContent = canMore ? (all ? "收起" : `看全部 ${count} 条`) : "";
    syncDayScrollHint();
  }

  /** 「上面还有内容」：只在真能滚、且没滚到底时出现（批 MB26′，解 P982） */
  function syncDayScrollHint(): void {
    const left = dayBodyEl.scrollHeight - dayBodyEl.clientHeight - dayBodyEl.scrollTop;
    dayMoreHint.textContent = left > 4 ? "↑ 上面还有内容，可以往下滑" : "";
  }

  dayBodyEl.addEventListener("scroll", syncDayScrollHint, { passive: true });
  const thickLine = dayWrap.querySelector("[data-thick-line]") as HTMLElement;
  /** 批 AP′（P448）：来客天花板是闸的那天，打烊单也得说同一句话 */
  const demandLine = dayWrap.querySelector("[data-demand-line]") as HTMLElement;
  /** 批 AS′（P460）：灶位有人看没有，打烊单也要有（店面页 / 店员页 / 打烊单三处同一句） */
  const crewDayLine = dayWrap.querySelector("[data-crew-line]") as HTMLElement;
  const actLineEl = dayWrap.querySelector("[data-act-line]") as HTMLElement;
  /** 打烊单折行（批 AD′，解 P406）：窄屏上七行太长，默认只留前三条 */
  // 设置对象要先声明在这儿：下面折行要不要展开，读的就是它（别再踩 `let` 的 TDZ，见批 AG′）
  let prefs: Prefs = loadPrefs();
  const whyFoldEl = dayWrap.querySelector("[data-why-fold]") as HTMLElement;
  // 点开过就一直开着（批 AH′，解 P412）—— 存进 prefs，不进存档
  let whyOpen = prefs.whyOpen;
  whyFoldEl.addEventListener("click", () => {
    whyOpen = !whyOpen;
    prefs = { ...prefs, whyOpen };
    savePrefs(prefs);
    foldWhyLines();
  });

  /**
   * 有内容的那几行按顺序排好，超过三条就收起来。
   * 为什么是三条 —— 375 宽一屏正好放下三条十一号字，再多就要滑两屏（P406）。
   */
  function foldWhyLines(): void {
    const lines = [actLineEl, demandLine, crewDayLine, lossLine, menuLine, investLine, thickLine].filter(
      (el) => (el.textContent ?? "").trim() !== "",
    );
    // 三条是 375 宽量出来的；再窄一档（360 以下）屏上只放得下两条（P411）
    const limit = window.matchMedia("(max-width: 360px)").matches ? 2 : 3;
    lines.forEach((el, i) => {
      el.hidden = !whyOpen && i >= limit;
    });
    const rest = lines.length - limit;
    whyFoldEl.textContent = rest > 0 ? (whyOpen ? "收起" : `还有 ${rest} 条 · 点开`) : "";
  }

  dayWrap.addEventListener("click", (e) => {
    const t = e.target as HTMLElement;
    if (t.closest("[data-day-next]")) opts.onNextDay?.();
    // 批 MB52′（P1200）：「去店铺 ↳」= 关打烊单 + 开店铺页签，由 main 接线（hud 没有面板实例）
    if (t.closest("[data-day-goto-shop]")) opts.onDayGotoShop?.();
    // 批 MB59′（解 P1220）：日注旁的「去店铺看 ↳」同样走关单 + 开店铺页（带 shop-expand 锚点）
    if (t.closest("[data-day-note-shop]")) opts.onDayGotoShop?.();
    // 批 MB26′（解 P981）：「看全部 / 收起」只重画日注那一行，别的什么都不动
    if (t.closest('[data-act="daynotemore"]')) {
      toggleDayNoteMore();
      paintDayNote();
    }
  });

  // 补结条（批 MB32′，解 P1033）：点一下就清掉 `settleNotice`，时钟恢复
  settleBar.addEventListener("click", (e) => {
    const t = e.target as HTMLElement;
    if (!t.closest("[data-settle-ack]")) return;
    opts.onAckSettle?.();
  });

  const evtTitle = evtWrap.querySelector("[data-evt-title]") as HTMLElement;
  const evtBody = evtWrap.querySelector("[data-evt-body]") as HTMLElement;
  const evtSrc = evtWrap.querySelector("[data-evt-src]") as HTMLElement;
  const evtChoices = evtWrap.querySelector("[data-evt-choices]") as HTMLElement;
  const evtFu = evtWrap.querySelector("[data-evt-followup]") as HTMLElement;

  const toastWrap = document.createElement("div");
  toastWrap.id = "toasts";
  root.appendChild(toastWrap);

  // 批 MB53′（解 P1204）：弹窗（面板页签 / 设置 / 打烊单）开着时，hud.css 把 #toasts 整块
  // 藏成 display:none；旧的 window.setTimeout(() => node.remove(), 2800) 照走 ⇒ 关掉弹窗后
  // 玩家永远看不到这条话。现在每条 toast 记剩余毫秒，共享一个 rAF 计时源，
  // 只有 #toasts 真看得见时才递减（看不见 = 暂停，不是清零）。纯函数在 ./toast-clock。
  type LiveToast = { node: HTMLElement; left: number; unread?: boolean; text?: string };
  const liveToasts: LiveToast[] = [];
  let toastRaf = 0;
  let toastLastTs = 0;

  // 批 MB54′（解 P1209）：弹窗开着时 #toasts 被 CSS 藏起来，新来的 toast 玩家看不见。
  // 未读标记浮在所有弹窗之上（.toastunread z-index 97 > 设置 96）；批 MB57′（解 P1213/P1215）
  // 改成点开列全部未读（最多 3 条，最新在前），底部「全部知道了」才清零。
  // 关掉弹窗后 #toasts 自己可见 ⇒ 未读自动清零、标记消失。计时仍由 MB53′ 的 rAF 循环管。
  const unreadBtn = document.createElement("button");
  unreadBtn.type = "button";
  unreadBtn.className = "toastunread";
  unreadBtn.setAttribute("data-toast-unread", "");
  unreadBtn.hidden = true;
  unreadBtn.textContent = "新消息";
  root.appendChild(unreadBtn);

  // 读屏播报面：视觉上不存在、无障碍树里在（与设置面板的 .prefsr 同一写法）。
  const unreadLive = document.createElement("span");
  unreadLive.className = "toastunreadsr";
  unreadLive.setAttribute("role", "status");
  unreadLive.setAttribute("aria-live", "polite");
  unreadLive.setAttribute("aria-atomic", "true");
  unreadLive.setAttribute("data-toast-unread-live", "");
  root.appendChild(unreadLive);

  const unreadView = document.createElement("div");
  unreadView.className = "toastunreadview";
  unreadView.setAttribute("data-toast-unread-view", "");
  unreadView.setAttribute("role", "dialog");
  unreadView.setAttribute("aria-modal", "true");
  unreadView.setAttribute("aria-label", "未读消息");
  unreadView.tabIndex = -1;
  unreadView.hidden = true;
  const unreadViewList = document.createElement("div");
  unreadViewList.className = "tuvlist";
  unreadViewList.setAttribute("data-toast-unread-text", "");
  const unreadViewCovered = document.createElement("p");
  unreadViewCovered.className = "tuvcovered";
  unreadViewCovered.setAttribute("data-toast-unread-covered", "");
  unreadViewCovered.hidden = true;
  const unreadViewClose = document.createElement("button");
  unreadViewClose.type = "button";
  unreadViewClose.className = "tuvclose";
  unreadViewClose.setAttribute("data-toast-unread-dismiss", "");
  unreadViewClose.textContent = "全部知道了";
  unreadView.append(unreadViewList, unreadViewCovered, unreadViewClose);
  root.appendChild(unreadView);

  const anyModalOpen = (): boolean => root.querySelector(".modal:not([hidden])") !== null;

  const unreadItems = (): LiveToast[] =>
    liveToasts.filter((t) => t.unread === true && t.node.isConnected);

  let unreadViewOpen = false;
  // 批 MB58′（解 P1217）：被 DOM 上限顶掉的未读条数（只在弹窗开着、新 toast 顶掉旧未读时累加）。
  let unreadCovered = 0;
  let unreadViewSig = "";
  let unreadEscBound = false;
  // 批 MB62′（解 P1235）：重画时保住已展开的条目（按 LiveToast 对象身份，重复文本也分得开）。
  const expandedUnread = new Set<LiveToast>();
  const rowSource = new WeakMap<HTMLElement, LiveToast>();

  // 批 MB58′（解 P1232）：Esc 只在浮层开着时挂 capture 监听，关了就解绑 —— 不再常驻全局。
  const bindUnreadEsc = (): void => {
    if (unreadEscBound) return;
    window.addEventListener("keydown", onUnreadEsc, true);
    unreadEscBound = true;
  };
  // 事件先拿到，不让面板的 Esc 把整张面板关掉；关完焦点还回标记。
  function onUnreadEsc(e: KeyboardEvent): void {
    if (!unreadView.isConnected) {
      unbindUnreadEsc();
      return;
    }
    if (e.key === "Escape" && !unreadView.hidden && unreadView.isConnected) {
      e.preventDefault();
      e.stopPropagation();
      unreadViewOpen = false;
      unreadView.hidden = true;
      expandedUnread.clear();
      unbindUnreadEsc();
      syncUnreadMark();
      unreadBtn.focus();
    }
  }
  const unbindUnreadEsc = (): void => {
    if (!unreadEscBound) return;
    window.removeEventListener("keydown", onUnreadEsc, true);
    unreadEscBound = false;
  };

  // 批 MB58′（解 P1228）：浮层里的条目是可点的按钮，点一下展开全文、再点收起（解 P1230）。
  const unreadSigOf = (texts: string[], covered: number): string =>
    `${texts.length}\u0001${covered}\u0001${texts.join("\u0002")}`;
  const renderUnreadRows = (texts: string[], covered: number, sources: LiveToast[] = []): void => {
    unreadViewList.textContent = "";
    for (let i = 0; i < texts.length; i++) {
      const text = texts[i];
      const src = sources[i];
      const row = document.createElement("button");
      row.type = "button";
      row.className = "tuvitem";
      row.setAttribute("data-toast-unread-item", "");
      if (src && expandedUnread.has(src)) {
        row.setAttribute("aria-expanded", "true");
        row.setAttribute("data-expanded", "");
      } else {
        row.setAttribute("aria-expanded", "false");
      }
      if (src) rowSource.set(row, src);
      row.textContent = text;
      row.title = text;
      unreadViewList.appendChild(row);
    }
    const coveredText = unreadCoveredText(covered);
    unreadViewCovered.textContent = coveredText;
    unreadViewCovered.hidden = coveredText === "";
  };

  const syncUnreadMark = (): void => {
    if (!anyModalOpen()) {
      unreadBtn.hidden = true;
      unreadView.hidden = true;
      unreadViewOpen = false;
      unreadLive.textContent = "";
      unreadCovered = 0;
      expandedUnread.clear();
      unreadViewSig = "";
      unbindUnreadEsc();
      return;
    }
    const items = unreadItems();
    const n = items.length;
    unreadBtn.hidden = n === 0 || unreadViewOpen;
    if (n > 0) {
      unreadBtn.textContent = unreadMarkText(n, unreadCovered);
      if (unreadCovered > 0) unreadBtn.setAttribute("aria-label", unreadCountLabel(n, unreadCovered));
      else unreadBtn.setAttribute("aria-label", unreadCountLabel(n));
      const live = unreadCovered > 0 ? unreadLiveText(n, unreadCovered) : unreadLiveText(n);
      if (unreadLive.textContent !== live) unreadLive.textContent = live;
    } else {
      unreadBtn.removeAttribute("aria-label");
      unreadLive.textContent = "";
      if (unreadViewOpen) {
        unreadViewOpen = false;
        unreadView.hidden = true;
      }
      unreadCovered = 0;
      expandedUnread.clear();
      unreadViewSig = "";
      unbindUnreadEsc();
    }
    if (unreadViewOpen) {
      // 批 MB58′（解 P1228）：浮层开着时新来的未读也实时进列表；签名不变不重画（不打断展开）。
      const texts = items.map((t) => t.text ?? t.node.textContent ?? "");
      const sig = unreadSigOf(texts, unreadCovered);
      if (sig !== unreadViewSig) {
        unreadViewSig = sig;
        renderUnreadRows(unreadNewestFirst(texts), unreadCovered, unreadNewestFirst(items));
      }
    }
  };

  unreadBtn.addEventListener("click", () => {
    const list = unreadItems();
    if (list.length === 0) return;
    expandedUnread.clear();
    unreadViewList.textContent = "";
    const texts = list.map((t) => t.text ?? t.node.textContent ?? "");
    renderUnreadRows(unreadNewestFirst(texts), unreadCovered, unreadNewestFirst(list));
    unreadViewOpen = true;
    unreadView.hidden = false;
    unreadViewSig = unreadSigOf(texts, unreadCovered);
    bindUnreadEsc();
    syncUnreadMark();
    unreadView.focus();
  });
  unreadViewClose.addEventListener("click", () => {
    for (const t of liveToasts) t.unread = false;
    unreadViewOpen = false;
    unreadView.hidden = true;
    unreadCovered = 0;
    expandedUnread.clear();
    unreadViewSig = "";
    unbindUnreadEsc();
    syncUnreadMark();
    const back = root.querySelector<HTMLElement>(".modal:not([hidden]) [data-mclose]");
    back?.focus();
  });
  // 批 MB58′（解 P1229）：浮层当成模态对话框 —— Tab / Shift+Tab 只在浮层里的按钮之间打环。
  unreadView.addEventListener("keydown", (e) => {
    if (e.key !== "Tab" || unreadView.hidden || !unreadView.isConnected) return;
    const focusables = Array.from(
      unreadView.querySelectorAll<HTMLElement>(
        'button:not([disabled]), [href], input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])',
      ),
    ).filter((el) => el.getClientRects().length > 0);
    if (focusables.length === 0) return;
    const active = document.activeElement as HTMLElement | null;
    const idx = active ? focusables.indexOf(active) : -1;
    e.preventDefault();
    const next = e.shiftKey
      ? focusables[idx <= 0 ? focusables.length - 1 : idx - 1]
      : focusables[idx < 0 || idx === focusables.length - 1 ? 0 : idx + 1];
    next.focus();
  });
  unreadViewList.addEventListener("click", (e) => {
    const item = (e.target as HTMLElement).closest<HTMLElement>("[data-toast-unread-item]");
    if (!item) return;
    const expanded = item.getAttribute("aria-expanded") === "true";
    const src = rowSource.get(item);
    if (src) {
      if (expanded) expandedUnread.delete(src);
      else expandedUnread.add(src);
    }
    item.setAttribute("aria-expanded", expanded ? "false" : "true");
    if (expanded) item.removeAttribute("data-expanded");
    else item.setAttribute("data-expanded", "");
  });

  const toastWrapShown = (): boolean => {
    try {
      const cs = window.getComputedStyle(toastWrap);
      return toastVisibleBy(cs.display, cs.visibility, toastWrap.getClientRects().length, document.hidden === true);
    } catch {
      return false;
    }
  };

  const pumpToasts = (now: number): void => {
    toastRaf = 0;
    const visible = toastWrapShown();
    const elapsed = toastElapsedMs(now, toastLastTs, visible);
    toastLastTs = now;
    for (let i = liveToasts.length - 1; i >= 0; i--) {
      const item = liveToasts[i];
      if (!item.node.isConnected) {
        liveToasts.splice(i, 1);
        continue;
      }
      item.left = toastLeftAfter(item.left, elapsed, visible);
      item.node.style.opacity = String(toastFadeOpacity(item.left));
      if (item.left <= 0) {
        item.node.remove();
        liveToasts.splice(i, 1);
      }
    }
    if (visible) {
      for (const t of liveToasts) t.unread = false;
    }
    syncUnreadMark();
    if (liveToasts.length > 0) scheduleToastPump();
    else toastLastTs = 0;
  };

  const scheduleToastPump = (): void => {
    if (toastRaf) return;
    toastRaf = window.requestAnimationFrame(pumpToasts);
  };

  const showToast = (text: string, kind: "info" | "like" = "info"): void => {
    if (!text) return;
    const node = document.createElement("div");
    node.className = kind === "like" ? "toast like" : "toast";
    node.textContent = text;
    // 批 MB57′（解 P1216）：进场动画只播一次 —— 播完打 data-toast-seen，
    // CSS 见它就把 animation 关掉；否则关弹窗把 #toasts 从 display:none 放出来时
    // 浏览器会把 toastin 再播一遍（弹一下）。
    node.addEventListener("animationend", (ev) => {
      if (ev.animationName !== "toastin") return;
      node.setAttribute("data-toast-seen", "");
    });
    // 批 MB77′（解 P1348）：当前确实能看到飘字时只留一条 —— 后到的把旧的请下场，
    // 旧节点立刻摘掉（不只是透明压住），计时循环下一帧会清掉它的 liveToasts 记录。
    // 容器被弹窗藏起来时不走这段：未读最多 3 条、全部知道了与 covered 的口径原样保留。
    if (toastWrapShown()) {
      for (const old of liveToasts) old.node.remove();
      while (toastWrap.firstElementChild) toastWrap.firstElementChild.remove();
    }
    toastWrap.appendChild(node);
    while (toastWrap.children.length > 3) {
      const oldest = toastWrap.firstElementChild as HTMLElement | null;
      if (!oldest) break;
      const rec = liveToasts.find((t) => t.node === oldest);
      if (rec?.unread) unreadCovered += 1;
      oldest.remove();
    }
    if (!toastRaf) toastLastTs = 0;
    liveToasts.push({ node, left: TOAST_LIFETIME_MS });
    const added = liveToasts[liveToasts.length - 1];
    added.text = text;
    added.unread = anyModalOpen();
    syncUnreadMark();
    scheduleToastPump();
  };

  evtChoices.addEventListener("click", (e) => {
    const btn = (e.target as HTMLElement).closest<HTMLElement>("[data-evt-choice]");
    if (!btn) return;
    const index = Number(btn.dataset.evtChoice);
    if (Number.isFinite(index)) opts.onEventChoice?.(index);
  });

  // 关闭叉（批 MB15′，解 P843）：挂在整个弹窗上而不是选项容器里 ——
  // 叉是 `.eventbox` 的第一层，不在 `data-evt-choices` 内。
  evtWrap.addEventListener("click", (e) => {
    if (!(e.target as HTMLElement).closest<HTMLElement>("[data-evt-close]")) return;
    opts.onEventDismiss?.();
  });

  // Esc 也能关（键盘路径）。只在事件弹窗**真的显示着**时接管，
  // 别抢设置弹窗/面板的 Esc（它们各自有处理）。`isConnected` 防的是
  // 测试里 mountHud 多次挂载后旧实例的监听器还在（同一个 window）。
  window.addEventListener("keydown", (e) => {
    if (e.key !== "Escape") return;
    if (evtWrap.hidden || !evtWrap.isConnected) return;
    e.preventDefault();
    opts.onEventDismiss?.();
  });

  let lastEventKey = "";

  const el = {
    year: q("[data-year]"),
    month: q("[data-month]"),
    day: q("[data-day]"),
    cash: q("[data-cash]"),
    stars: q("[data-stars]"),
    rep: q("[data-rep]"),
    today: q("[data-today]"),
    cap: q("[data-cap]"),
    flowbar: q("[data-flowbar]"),
    regs: q("[data-regs]"),
    likes: q("[data-likes]"),
    regsJump: q<HTMLButtonElement>("[data-regs-jump]"),
    regsJumpN: q("[data-regs-jump-n]"),
    regsJumpLikes: q("[data-regs-jump-likes]"),
    staffn: q("[data-staffn]"),
    rev: q("[data-rev]"),
    target: q("[data-target]"),
    goalbar: q("[data-goalbar]"),
    grade: q("[data-grade]"),
    achlist: q("[data-achlist]"),
    waiting: q("[data-waiting]"),
    custlist: q("[data-custlist]"),

    // 点客人听一句（A12）：本地句立刻上屏，在线句异步替换
    
    queue: q("[data-queue]"),
    queuebar: q("[data-queuebar]"),
    sat: q("[data-sat]"),
    satbar: q("[data-satbar]"),
    caprow: q("[data-caprow]"),
    frenzy: q("[data-frenzy]"),
    frenzybar: q("[data-frenzybar]"),
    frenzytxt: q("[data-frenzytxt]"),
    fzbtn: q<HTMLButtonElement>("[data-frenzy-open]"),
    fzserve: q<HTMLButtonElement>('[data-shift="serve"]'),
    fzpull: q<HTMLButtonElement>('[data-shift="pull"]'),
    econ: q("[data-econ]"),
    tiers: q("[data-tiers]"),
  market: q("[data-market]"),
    code: q("[data-code]"),
    total: q("[data-total]"),
    subs: q("[data-subs]"),
    trendBars: TREND_ROWS.map((_, i) => q(`[data-trend="${i}"]`)),
    trendPcts: TREND_ROWS.map((_, i) => q(`[data-trendpct="${i}"]`)),
    cookSteps: COOK_STAGES.map((_, i) => q(`[data-cook-step="${i}"]`)),
    cookLbls: COOK_STAGES.map((_, i) => q(`[data-cook-lbl="${i}"]`)),
    cookbar: q("[data-cookbar]"),
    cooknow: q("[data-cooknow]"),
    audio: q<HTMLButtonElement>("[data-audio]"),
    prefsbtn: q<HTMLButtonElement>("[data-prefs]"),
    morebtn: q<HTMLButtonElement>("[data-more]"),
    clock: q("[data-clock]"),
    pdate: q("[data-pdate]"),
    shopname: q("[data-shopname]"),
    openpill: q<HTMLButtonElement>("[data-openpill]"),
    topbar: q<HTMLElement>("#topbar"),
    date: q(".date"),
    rightCard: q<HTMLElement>("#right"),
    rightMore: q<HTMLButtonElement>("[data-right-more]"),
    rightSum: q("[data-right-sum]"),
    cookCard: q<HTMLElement>("#cook"),
    opDish: q<HTMLElement>("[data-opdish]"),
    tasteGrade: q("[data-taste-grade]"),
    floatCard: q<HTMLElement>("#float"),
    dishMore: q<HTMLButtonElement>("[data-dish-more]"),
    bottombar: q<HTMLElement>("#bottombar"),
    dockMore: q<HTMLButtonElement>("[data-dock-more]"),
    dataBtn: q<HTMLButtonElement>("[data-hud-data]"),
    dataHud: q<HTMLElement>("#datahud"),
    dataActions: q<HTMLElement>("[data-data-actions]"),
    dataClose: q<HTMLButtonElement>("[data-data-close]"),
    dataToday: q("[data-data-today]"),
    dataCap: q("[data-data-cap]"),
    dataRegs: q("[data-data-regs]"),
    dataLikes: q("[data-data-likes]"),
    dataStaffn: q("[data-data-staffn]"),
    dataFrenzy: q("[data-data-frenzy]"),
  };

  /**
   * 批 MB77′（解 P1344）：手机「数据」面板。
   * 数据卡不是 `.modal`：它只让出顶栏下面的操作区，底栏页签仍可点；点页签先收起卡片，
   * 再让 main 打开真正的面板，所以两套浮层不会叠在一起。面板内三枚按钮就是原来的
   * [data-prefs] / [data-audio] / [data-more] 节点（手机搬进来、桌面搬回顶栏），旧监听全保留。
   */
  function closeDataHud(restoreFocus = true): void {
    if (el.dataHud.hidden) return;
    el.dataHud.hidden = true;
    el.dataBtn.setAttribute("aria-expanded", "false");
    el.dataBtn.setAttribute("aria-label", "打开数据面板");
    // 热潮抽屉开着时只能靠这枚钮收；数据卡先收起就把抽屉一并收干净，免得留下无人管的浮层。
    document.body.classList.remove("pd-more");
    el.morebtn.classList.remove("on");
    el.morebtn.setAttribute("aria-expanded", "false");
    if (restoreFocus) el.dataBtn.focus();
  }

  const dataFocusables = (): HTMLElement[] => {
    const nodes = el.dataHud.querySelectorAll<HTMLElement>(
      'button, [href], input, select, textarea, [tabindex]:not([tabindex="-1"])',
    );
    return [...nodes].filter((n) => !n.hasAttribute("disabled") && n.getClientRects().length > 0);
  };

  const openDataHud = (): void => {
    // 若热潮抽屉正开着，先收起；数据卡打开时不让两层浮窗同时抢屏幕。
    document.body.classList.remove("pd-more");
    el.morebtn.classList.remove("on");
    el.morebtn.setAttribute("aria-expanded", "false");
    el.dataHud.hidden = false;
    el.dataBtn.setAttribute("aria-expanded", "true");
    el.dataBtn.setAttribute("aria-label", "关闭数据面板");
    el.dataClose.focus();
  };

  el.dataBtn.addEventListener("click", () => {
    if (el.dataHud.hidden) openDataHud();
    else closeDataHud(true);
  });
  el.dataClose.addEventListener("click", () => closeDataHud(true));
  el.dataHud.addEventListener("keydown", (ev) => {
    if (ev.key === "Escape") {
      ev.preventDefault();
      ev.stopPropagation();
      closeDataHud(true);
      return;
    }
    if (ev.key !== "Tab") return;
    const list = dataFocusables();
    if (list.length === 0) return;
    const first = list[0];
    const last = list[list.length - 1];
    const active = document.activeElement as HTMLElement | null;
    const inside = active ? el.dataHud.contains(active) : false;
    if (ev.shiftKey && (!inside || active === first)) {
      ev.preventDefault();
      last.focus();
    } else if (!ev.shiftKey && (!inside || active === last)) {
      ev.preventDefault();
      first.focus();
    }
  });
  // Esc 不要求焦点还留在卡里：鼠标点过背景后也应能收起；数据卡没开时完全不碰键盘。
  window.addEventListener("keydown", (ev) => {
    if (ev.key !== "Escape" || el.dataHud.hidden || !el.dataHud.isConnected) return;
    ev.preventDefault();
    closeDataHud(true);
  });

  /**
   * 手机竖屏（≤520 屏幕 px）的顶栏瘦身：设置/音乐/热潮搬进数据卡，未开门的营业按钮
   * 搬到顶栏外独占一行。只动节点位置，不重建节点；桌面/平板把同一批按钮按原顺序放回。
   * 用节点位置而不是镜像按钮，原 hook 永远只命中一个元素。
   */
  const isPhoneHud = (): boolean => {
    if (typeof window === "undefined" || typeof window.matchMedia !== "function") return false;
    try {
      return window.matchMedia("(max-width: 520px)").matches;
    } catch {
      return false;
    }
  };
  /**
   * 批 MB78′（2026-12-20）· 单操作卡的节点搬家：
   * phone 上把「这一碗」的正文（#float > div）、短读（[data-cooknow]）与详情键搬进 #cook 的
   * [data-opdish] 槽，让操作卡只有一张、每一行 44px 可点（判据 d/f）；
   * 非 phone 按原顺序搬回（#float 的正文与详情、.cookbar 之后的 cooknow）—— 桌面/平板的 DOM 与
   * 视觉一字不动（判据 h）。只在 phone 状态真的翻转时搬一次，每帧调用也不会抖。
   */
  const floatBody = el.floatCard.querySelector<HTMLElement>(":scope > div");
  let opCardPhone: boolean | null = null;
  const syncOpCard = (phone: boolean): void => {
    if (opCardPhone === phone) return;
    opCardPhone = phone;
    if (el.cookCard.classList.contains("dish-open")) {
      el.cookCard.classList.remove("dish-open");
      el.dishMore.setAttribute("aria-expanded", "false");
      el.dishMore.textContent = "详情";
    }
    if (el.rightCard.classList.contains("open")) {
      el.rightCard.classList.remove("open");
      el.rightMore.setAttribute("aria-expanded", "false");
    }
    if (phone) {
      if (floatBody) el.opDish.appendChild(floatBody);
      el.opDish.appendChild(el.cooknow);
      el.opDish.appendChild(el.dishMore);
    } else {
      if (floatBody) el.floatCard.appendChild(floatBody);
      el.floatCard.appendChild(el.dishMore);
      // el.cookbar 是 .cookbar 里面的 <i data-cookbar>；cooknow 要插在 .cookbar 这个块之后，
      // 不是塞进进度条里面（否则桌面 #cook 会少掉「等客落座」那一行）。
      const cookbarBox = el.cookbar.closest(".cookbar") || el.cookbar;
      cookbarBox.after(el.cooknow);
    }
  };

  const syncMobileChrome = (): void => {
    const phone = isPhoneHud();
    syncOpCard(phone);
    // 批 MB99′：手机横屏 strip 操作栏接管了开门/设置/音乐三键（phoneDock.ts 的原设计）。
    // 这里若再按「非竖屏手机」把它们搬回顶栏，会撤销 phoneDock 的搬运，按钮又变回
    // 舞台里 22px 高的小键。等 phoneDock 退出 strip 时它会自己的 putBack 还回原父节点。
    if (document.getElementById("phone-dock")?.dataset.mode === "strip") return;
    const actions: HTMLButtonElement[] = [el.prefsbtn, el.audio, el.morebtn];
    if (phone) {
      for (const btn of actions) {
        if (btn.parentElement !== el.dataActions) el.dataActions.appendChild(btn);
      }
      if (el.openpill.classList.contains("prep")) {
        if (el.openpill.parentElement !== root) root.insertBefore(el.openpill, el.dataHud);
      } else if (el.openpill.parentElement !== el.topbar) {
        el.topbar.insertBefore(el.openpill, el.dataBtn);
      }
      return;
    }
    if (!el.dataHud.hidden) closeDataHud(false);
    for (const btn of actions) {
      if (btn.parentElement === el.topbar) continue;
      const ref = el.openpill.parentElement === el.topbar ? el.openpill : el.dataBtn;
      el.topbar.insertBefore(btn, ref);
    }
    if (el.openpill.parentElement !== el.topbar) el.topbar.insertBefore(el.openpill, el.dataBtn);
  };
  window.addEventListener("resize", syncMobileChrome);
  syncMobileChrome();
  // MB106′ P1445：classic 今日牌只读面板；桌面入口在 #topbar，手机竖屏由模块补进 #datahud 动作行。
  const todayCards = mountClassicTodayCards(
    el.topbar.querySelector<HTMLElement>("#todaycards") ?? el.topbar,
    { dataHudFallback: true },
  );

  let lastToday = -1;
  let lastCustKey = "";
  /** 顶栏签名的上一版（长度签名，见 `widthSignatureOf`）：只有它变了才重量一次 */
  let lastTopbarSig = "";
  /** 同一帧里只量一次的 rAF 句柄（resize / 观察器可能连着来好几次） */
  let topbarRaf = 0;
/** 四维九档的渲染缓存键：只在档位变了才重建（悬停提示否则会一直闪） */
let lastTierKey = "";
let lastMarketKey = "";

  /**
   * 量一次「摘掉 data-tight 时挤不挤」（批 FB′ 解 P631 的判据）。
   * 判据只跟内容有关，所以先摘再量 —— 不会「打上就够、摘掉就超」地来回抖。
   * 档位真的翻转时把签名清空，逼下一帧再量一次确认稳定（最多多量一次，不会循环）。
   */
  /** 紧档收起了哪几项，得有个可查的说法（批 MB8′ 解 P771） */
  let tightTold = false;
  const TIGHT_NOTE =
    "窄屏：年份、常客与喜好先收起（时间在营业胶囊里，常客在图鉴里能看全）";
  const announceTight = (): void => {
    if (el.date) el.date.title = TIGHT_NOTE;
    if (tightTold) return;
    tightTold = true;
    showToast(TIGHT_NOTE, "info");
  };

  const measureTopbar = (): void => {
    const had = el.topbar.hasAttribute("data-tight");
    if (had) el.topbar.removeAttribute("data-tight");
    // 批 MB8′（解 P770）：胶囊自己的溢出也要算进「紧」（详见 `topbarNeedsTight`）
    const pillOver = el.openpill ? el.openpill.scrollWidth - el.openpill.clientWidth : 0;
    const want = topbarNeedsTight(el.topbar.scrollWidth, el.topbar.clientWidth, pillOver);
    if (want) el.topbar.setAttribute("data-tight", "");
    if (!had && want) announceTight();
    if (had !== want) lastTopbarSig = "";
  };

  /** 一帧只量一次：换屏、观察器、字体就绪都走这里（批 MB7′ 解 P644） */
  const queueTopbarMeasure = (): void => {
    if (topbarRaf !== 0) return;
    topbarRaf = requestAnimationFrame(() => {
      topbarRaf = 0;
      measureTopbar();
    });
  };

  /**
   * 文字长度不变的「宽度变化」只能靠观察器发现（批 MB7′ 解 P644）：
   *   · 窗口缩放 / 换屏 —— 舞台缩放变了，顶栏每项的真实像素都变；
   *   · 字体就绪 —— 像素字体换上去以后同一串字的宽度会变。
   * 这两件事以前都靠「文字变了就量」顺带发现，现在文字长度稳定了，必须显式盯。
   */
  if (typeof ResizeObserver === "function") {
    const ro = new ResizeObserver(() => queueTopbarMeasure());
    ro.observe(el.topbar);
  }
  window.addEventListener("resize", queueTopbarMeasure);
  window.addEventListener("orientationchange", queueTopbarMeasure);
  if (typeof document !== "undefined" && document.fonts && typeof document.fonts.addEventListener === "function") {
    document.fonts.addEventListener("loadingdone", queueTopbarMeasure);
  }

  const chipEls = Array.from(root.querySelectorAll<HTMLButtonElement>(".chip"));
  /** 浇头熟练度（批 A′）：chip 是常量模板，等级只能每次渲染时贴上去 */
  const chipById = new Map<string, HTMLButtonElement>();
  chipEls.forEach((btn) => {
    const id = btn.dataset.top;
    if (id) chipById.set(id, btn);
  });
  const topById = new Map(TOPPINGS.map((t) => [t.id, t]));
  const syncChipXp = (game: GameState): void => {
    chipById.forEach((btn, id) => {
      const t = topById.get(id);
      if (!t) return;
      const xp = toppingXpOf(game, id);
      const level = levelOf(xp);
      const badge = btn.querySelector<HTMLElement>("[data-xp]");
      if (badge) badge.textContent = level > 0 ? `${level}` : "";
      const next = nextStep(xp);
      const src = t.source?.[0];
      btn.title =
        `${t.name}｜${t.tags.join("/")} · 料钱 ¥${t.cost}｜${xpWords(level)}（做过 ${xp} 碗` +
        `${next === null ? "，已经拿手" : `，再做 ${next} 碗升一级`}）` +
        `${src ? `｜出处：${src.label}「${src.quote}」` : ""}${t.note ? `｜${t.note}` : ""}`;
    });
  };
  const topCount = q("[data-topcount]");
  chipEls.forEach((btn) => {
    btn.addEventListener("click", () => {
      const id = btn.dataset.top;
      if (id) opts.onToggleTopping?.(id);
    });
  });

  const tabsEls = Array.from(root.querySelectorAll<HTMLButtonElement>("[data-tab]"));
  tabsEls.forEach((btn) => {
    btn.addEventListener("click", () => {
      const tab = btn.dataset.tab;
      if (tab) {
        closeDataHud(false);
        opts.onOpenTab?.(tab);
      }
    });
  });
  const speedEls = Array.from(root.querySelectorAll<HTMLButtonElement>("[data-speed]"));
  speedEls.forEach((btn) => {
    btn.addEventListener("click", () => {
      const v = Number(btn.dataset.speed);
      if (Number.isFinite(v) && v > 0) opts.onSpeed?.(v);
    });
  });
  // 手机竖屏（MB74′/MB78′）：味道卡默认只留一眼能读的分数；四维九档与行情收进「详情」。
  // MB78′ 起详情键的宿主跟着「单操作卡」走：phone 上挂在 #cook（#cook.dish-open），其余 #float。
  el.dishMore.addEventListener("click", () => {
    const host = isPhoneHud() ? el.cookCard : el.floatCard;
    const open = host.classList.toggle("dish-open");
    el.dishMore.setAttribute("aria-expanded", String(open));
    el.dishMore.textContent = open ? "收起" : "详情";
  });
  // 手机竖屏（MB78′）：候餐卡收成一行摘要；点这行把它展开成叠层（顾客 / 排队 / 满意 / 热卖与三个动作）。
  el.rightMore.addEventListener("click", () => {
    const open = el.rightCard.classList.toggle("open");
    el.rightMore.setAttribute("aria-expanded", String(open));
  });
  // 点叠层外面或按 Esc 就收起 —— 叠层盖在场景上，但不能关不掉。
  const closePhoneOverlays = (): void => {
    if (!isPhoneHud()) return;
    if (el.cookCard.classList.contains("dish-open")) {
      el.cookCard.classList.remove("dish-open");
      el.dishMore.setAttribute("aria-expanded", "false");
      el.dishMore.textContent = "详情";
    }
    if (el.rightCard.classList.contains("open")) {
      el.rightCard.classList.remove("open");
      el.rightMore.setAttribute("aria-expanded", "false");
    }
  };
  document.addEventListener("click", (e) => {
    if (!isPhoneHud()) return;
    const t = e.target as Node | null;
    if (!t) return;
    if (el.rightCard.classList.contains("open") && !el.rightCard.contains(t)) {
      el.rightCard.classList.remove("open");
      el.rightMore.setAttribute("aria-expanded", "false");
    }
    if (el.cookCard.classList.contains("dish-open") && !el.cookCard.contains(t)) {
      el.cookCard.classList.remove("dish-open");
      el.dishMore.setAttribute("aria-expanded", "false");
      el.dishMore.textContent = "详情";
    }
  });
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") closePhoneOverlays();
  });
  // 手机竖屏（MB78′）：四个步骤格现在是按钮 —— 点一下用 toast 讲这一步在干什么（只讲解，不改状态）。
  const STEP_NOTES: Record<string, string> = {
    "0": "炒料：热锅下料，把酸笋和豆豉的水分煸干",
    "1": "煮粉：米粉下锅烫散，和炒好的料同时走",
    "2": "合煮：高汤下锅，把两口的进度并成一锅",
    "3": "出餐：盛碗、撒葱花酸料，端给排队的客人",
  };
  el.cookSteps.forEach((node) => {
    node.addEventListener("click", () => {
      const k = node.dataset && node.dataset.cookStep ? node.dataset.cookStep : "";
      const note = STEP_NOTES[k];
      if (note) showToast(note, "info");
    });
  });
  // 手机竖屏（MB74′）：底栏回到单行六页签；倍速/存续退到「更多」，点开再出现。
  const setDockMore = (open: boolean): void => {
    el.bottombar.setAttribute("data-more", open ? "1" : "0");
    el.dockMore.setAttribute("aria-expanded", String(open));
    el.dockMore.textContent = open ? "收起" : "更多";
  };
  el.dockMore.addEventListener("click", () => {
    setDockMore(el.bottombar.getAttribute("data-more") !== "1");
  });

  /**
   * 手机底栏（批 BM′，解 P555）：竖屏时把这几类按钮搬到 body 上，
   * 横屏/平板自动搬回来。搬的是同一批节点，上面绑的监听全部保留。
   * 详见 ./phoneDock.ts 的文件头。
   *
   * 这里不接返回值：底栏自己管自己的媒体查询，转屏时会自己搬。
   * 而且 mountHud 一旦重跑就会整块换掉 #hud 的 innerHTML，旧节点已不存在，
   * 没有「谁来 destroy」的问题。重复挂载由 phoneDock 内按 id 清旧的那句兜住。
   */
  const phoneDock = mountPhoneDock({
    rows: {
      "pd-status": [
        q<HTMLButtonElement>("[data-openpill]"),
        q<HTMLButtonElement>("[data-prefs]"),
        q<HTMLButtonElement>("[data-audio]"),
      ],
      "pd-speed": [q<HTMLElement>("#todaycards"), ...speedEls],
      "pd-chips": chipEls,
      "pd-tabs": tabsEls,
    },
  });
  // 批 MB99′：手机横屏 strip 操作栏展开后点页签/设置，先把操作栏收回，
  // 让次级页弹窗完整落在舞台上，不被固定底栏压住下半截。桌面/竖屏 dock 不受影响。
  const tuckDockForPanel = (): void => {
    if (phoneDock.mode() === "strip") phoneDock.setCollapsed(true);
  };
  tabsEls.forEach((btn) => btn.addEventListener("click", tuckDockForPanel));
  // phoneDock 此时已把 [data-prefs] 搬出 #hud，必须用挂载前就取好的 el.prefsbtn。
  el.prefsbtn.addEventListener("click", tuckDockForPanel);


  /**
   * 设置弹窗（批 G′）：开罗把这五项放在标题菜单里，我们放在顶栏 ——
   * 手机上标题菜单离手指远，而音量是随时想改的东西。
   * 改动即存（`laoyou.prefs.v1`），不进存档，不占 `SAVE_VERSION`。
   * 这个对象现在在打烊单那段之前就声明了（批 AH′：折行状态也走它）。
   */
  const prefsWrap = document.createElement("div");
  prefsWrap.className = "modal prefmodal";
  prefsWrap.hidden = true;
  // 操作一览（批 Y′）：把手册「怎么操作」那一章搬到设置里 ——
  // 开罗的说明在菜单里随手能翻（`help.txt` 57 节），我们原来只有图鉴页深处那本书。
  // 批 AG′：这一块在 `prefsWrap.innerHTML` 里就要渲染，所以 `lastState` 必须先声明在这儿
  // （原先它写在下面第 570 行一带，`let` 的 TDZ 会让首屏直接 white screen ——「Cannot access 'G' before initialization」）。
  let lastState: GameState | null = null;

  /**
   * 营业期唯一一个主动动作（批 MB20′，解 P891）：点「开热卖」。
   *
   * 门槛判断与状态改写**都在 sim/frenzy.ts**：
   *   · HUD 里再写一遍门槛 ⇒ 按钮亮着但点了没反应（两处各自演化，本仓吃过很多次）；
   *   · HUD 自己起热卖 ⇒ 时长/冷却会和自动触发分叉。
   * 所以这里只做三件事：拿最新一帧的 state、调一次 `frenzyManualStart()`、成功就通知 main。
   */
  el.fzbtn.addEventListener("click", () => {
    if (!lastState) return;
    const res = frenzyManualStart(lastState);
    if (res.started) opts.onFrenzyManual?.();
  });
  /**
   * 营业期另外两个动作（批 MB21′，解 P905）：亲自端碗 / 招呼熟客。
   * 与上面同一条规矩：门槛在 `shiftCheck()`、改写状态在 `shiftStart()`，这里只转发。
   * `paidYuan` 由 sim 报上来（招呼熟客 30 / 端碗 0），HUD 不自己算钱。
   */
  for (const [kind, btn] of [
    ["serve", el.fzserve],
    ["pull", el.fzpull],
  ] as const) {
    btn.addEventListener("click", () => {
      if (!lastState) return;
      const res = shiftStart(lastState, kind);
      if (res.started) opts.onShiftAction?.(kind, res.paidYuan);
    });
  }
  const howPages = manualSections().find((g) => g.section === "怎么操作")?.pages ?? [];
  const howHtml = (): string =>
    howPages
      .map((p) => {
        const read = lastState ? manualRead(lastState).includes(p.id) : false;
        return `<div class="prefrow wide how" data-how="${p.id}" role="button" tabindex="0">
        <div class="preftext"><div class="prefname">${p.title}${read ? '<span class="mread">翻过</span>' : ""}</div><div class="prefhint">${p.gist}</div></div>
        <button type="button" class="prefval step" data-howbtn="${p.id}">${read ? "再看看" : "翻一下"}</button>
      </div>`;
      })
      .join("");
  prefsWrap.innerHTML = `
    <div class="prefbox card" role="dialog" aria-modal="true" aria-label="设置">
      <div class="prefhd"><span class="dttl">设置</span><button type="button" class="mclose" data-prefs-close title="关闭">×</button></div>
      <div class="prefbody" data-prefs-body></div>
      <!-- 批 MB31′（解 P1034）：导入用的选文件口。display:none 也能被按钮 click() 唤起，
           探针用 set_input_files 直接灌文件，同样不看可见性 —— 所以这里不必给它版面。 -->
      <input type="file" accept=".json,application/json" data-save-file hidden>
      <div class="preffoot">改了立刻生效。这份设置只记在这台机器上，不进存档；换台设备、清了缓存就回到默认。
        <div class="prefnote" data-playtest-hint>试玩须知在下面「操作一览」那一栏的最底下（往下滑）；遇到怪事点上面「导出试玩记录」，把下载到的文件发回给我们。</div>
        <div class="prefnotewrap" data-pref-notewrap></div>
        <div class="prefnote" data-save-status role="status" aria-live="polite"></div>
        <button type="button" class="prefclose" data-prefs-dismiss>关闭</button>
        <span class="prefsr" role="status" aria-live="polite" aria-atomic="true" data-pref-live></span>
      </div>
      <div class="prefhelp" data-pref-help>
        <div class="prefhd2">操作一览</div>
        <div data-how-list>${howHtml()}</div>
        <div class="prefhint">点开一页就算翻过，与图鉴页那本手册同一本账；完整十六页在图鉴页。</div>
        <div class="prefhd2">试玩须知</div>
        <div class="prefnotes" data-playtest-notice>
          <div>· 这是试玩版，还有没做完的地方。</div>
          <div>· 遇到怪事请点上面「导出试玩记录」，把下载到的文件发回给我们。</div>
          <div>· 试玩记录会匿名上传（不注册、不登录、不填个人信息）；上传不成也照样能玩。</div>
          <div>· 「导出试玩记录」只在点它的时候下载，不会自己上传。</div>
        </div>
      </div>
    </div>`;
  root.appendChild(prefsWrap);

  const prefsBody = prefsWrap.querySelector("[data-prefs-body]") as HTMLElement;
  // 批 MB′（解 P702）：读屏播报面**放在 `.preffoot` 里、只建一次**。
  // 为什么不能放进 `renderPrefs()` 重绘的那棵子树：`aria-live` 只有在「节点已经在文档里」
  // 之后发生的**文本变化**才会播报；整块 `innerHTML` 重建等于换了一个新节点，读屏器当它是
  // 一段新内容直接念，或者干脆不念，改档这件事就漏了。
  // 也不能挂在 `.prefbody` 容器上（任务书红线）：那样改一档会把七行全念一遍。
  const prefsLive = prefsWrap.querySelector("[data-pref-live]") as HTMLElement;
  const prefsNoteWrap = prefsWrap.querySelector("[data-pref-notewrap]") as HTMLElement;

  /**
   * 存档进出的两块 DOM（批 MB31′，解 P1034）。
   *
   * `prefsSaveStatus` 放在 `.preffoot`（只建一次、`renderPrefs()` 不重绘它）——
   * 与 `prefsLive` 同一个理由：`aria-live` 只有在「节点已在文档里」之后发生的**文本变化**
   * 才会播报，整块重绘等于换了个新节点，读屏器当新内容念或干脆不念。
   * 「导入被拒」这句话恰恰是最需要被念出来的一句。
   */
  const prefsSaveStatus = prefsWrap.querySelector("[data-save-status]") as HTMLElement;
  const prefsSaveFile = prefsWrap.querySelector("[data-save-file]") as HTMLInputElement;

  const showSaveResult = (r: SaveActionResult | undefined): void => {
    prefsSaveStatus.textContent = r ? r.message : "";
    // 成功/失败分开标，探针与样式各读各的（失败时那句「你现在的局面没动」不能只靠颜色区分）
    if (r) prefsSaveStatus.dataset.saveOk = r.ok ? "1" : "0";
    else delete prefsSaveStatus.dataset.saveOk;
  };

  /**
   * 批 MB49′（解 P1154）：上传行 + 一句状态实况。
   *
   * 状态句每次 `renderPrefs()` 现问一次（`opts.getPlaytestUploadState`），
   * 不在 mount 时算一次就冻住 —— 玩家打开设置那一刻的「挂在哪 / 多少分钟」才是他看到的那句。
   * 这一行是 `.prefrow` 里唯一的**两段说明**（hint + 状态），`aria-describedby` 两个 id 都指向。
   */
  const uploadRowHtml = (): string => {
    const state = opts.getPlaytestUploadState?.() ?? { enabled: false, pending: null, minutes: 0 };
    const text = escapeText(playtestUploadStateText(state));
    return `<div class="prefrow">
          <div class="preftext"><div class="prefname">上传试玩记录</div><div class="prefhint" id="pref-hint-upload">马上传一份给开发者；匿名，不注册、不登录</div><div class="prefnote" id="pref-upload-state" data-upload-state>${text}</div></div>
          <button type="button" class="prefval step" data-playtest-upload aria-describedby="pref-hint-upload pref-upload-state">上传试玩记录</button>
        </div>`;
  };

  /**
   * 批 MB49′（解 P1152）：坏档备份的只读清单 —— 一条备份一行，名字 + 键 + 字节数 + 下载。
   * 一份都没有时**整块不出现**（设置里不留一排空按钮；「没有」这件事首屏提示已经说过一次）。
   */
  const badSaveRowsHtml = (): string => {
    const backups = opts.getBadSaveBackups?.() ?? [];
    if (!backups.length) return "";
    const head = `<div class="prefrow">
          <div class="preftext"><div class="prefname">坏档备份</div><div class="prefhint">上次读不进来的存档原文，共 ${backups.length} 份；这里只能看和下载</div></div>
        </div>`;
    const items = backups
      .map(
        (b) => `<div class="prefrow" data-badsave-key="${escapeText(b.key)}">
          <div class="preftext"><div class="prefname">${escapeText(badSaveBackupLabel(b.key))}</div><div class="prefhint">${escapeText(b.key)} · ${b.len.toLocaleString("zh-CN")} 字节</div></div>
          <button type="button" class="prefval step" data-badsave-download="${escapeText(b.key)}">下载</button>
        </div>`,
      )
      .join("");
    return head + items;
  };

  const renderPrefs = (): void => {
    // 批 GC′：加了第六行「省电」（开罗 `Perf.` 那一档的本土化）。取词改成按 key 走
    // （原先是 `prefWords()` 的第 i 条，插一行就整排错位、i 越界会直接抛）。
    const rows: readonly { key: "music" | "sfx" | "contrast" | "bigText" | "lean" | "volume"; name: string; hint: string }[] = [
      { key: "music", name: "音乐", hint: "循环的那支曲子" },
      { key: "sfx", name: "音效", hint: "出碗、进账、门口的短音" },
      { key: "volume", name: "音量", hint: "低 / 中 / 高三档" },
      { key: "contrast", name: "高对比", hint: "亮屏下分不清深浅时开" },
      { key: "bigText", name: "大字", hint: "顶栏那几行数字放大" },
      { key: "lean", name: "省电", hint: "关掉呼吸、跳动这类一直在动的效果；不删信息，只让画面静下来" },
    ];
    const howList = prefsWrap.querySelector("[data-how-list]") as HTMLElement | null;
    if (howList) howList.innerHTML = howHtml();
    prefsBody.innerHTML = rows
      .map((r) => {
        const text = prefValueWord(prefs, r.key);
        const cls = r.key === "volume" ? " step" : text === "关" ? " off" : "";
        // 批 LB′（解 P690）：说明句与开关要**在无障碍树里相连**，否则读屏念到「省电 跟系统」
        // 就没了下文 —— 「手动选过就不再跟系统」那句是这行的全部信息量。
        // 一行一个 hint id；省电那行再接上底下那句 `.prefnote`（两句一起念，先短后长）。
        const hintId = `pref-hint-${r.key}`;
        const described = r.key === "lean" ? `${hintId} pref-note-lean` : hintId;
        // 批 MB′（解 P702 判据 3）：音量那一档的**当前值**要出现在 `aria-describedby`
        // 指向的那段字里 —— 否则改了档，屏幕阅读器复读按钮说明时听到的还是「低 / 中 / 高三档」，
        // 与按钮上的「中」对不上。这一句从 `prefValueWord` 取，不在别处再写一份映射。
        const hint = r.key === "volume" ? `三档轮换，现在是「${text}」` : r.hint;
        // 批 MB9′（解 P780）：读屏念的那一句直接出在模板里。
        // 原来由 `prefs.ts` 的装饰器 + `.prefbody` 的 MutationObserver 事后补（P711 那批），
        // 两处来源的毛病：谁重写 `renderPrefs()` 就把它冲掉；观察器要等下一 tick，
        // 读屏聚焦到刚重绘的那一行时可能还没补上。名字取 `r.name`（中文名只有这张表一份）。
        const aria = prefAriaText(prefs, r.key, r.name);
        return `<div class="prefrow">
          <div class="preftext"><div class="prefname">${r.name}</div><div class="prefhint" id="${hintId}">${hint}</div></div>
          <button type="button" class="prefval${cls}" data-pref="${r.key}" aria-describedby="${described}" aria-label="${aria}">${text}</button>
        </div>`;
      })
      .join("") + `<div class="prefrow prefreset">
          <div class="preftext"><div class="prefname">恢复默认</div><div class="prefhint" id="pref-hint-reset">音乐音效全开、音量中、高对比与大字关；省电跟系统（系统要求少动效就开）</div></div>
          <button type="button" class="prefval step" data-pref="reset" aria-describedby="pref-hint-reset">恢复</button>
        </div>
        <div class="prefrow">
          <div class="preftext"><div class="prefname">导出存档</div><div class="prefhint" id="pref-hint-export">把现在的局面存成一个文件（手机「文件」或电脑「下载」里）；清了浏览器数据也能拿它救回来</div></div>
          <button type="button" class="prefval step" data-save-export aria-describedby="pref-hint-export">导出</button>
        </div>
        <div class="prefrow">
          <div class="preftext"><div class="prefname">导入存档</div><div class="prefhint" id="pref-hint-import">选一个之前导出的文件读回来；会盖掉现在的局面，读不回来就什么都不变</div></div>
          <button type="button" class="prefval step" data-save-import aria-describedby="pref-hint-import">导入</button>
        </div>
        <div class="prefrow">
          <div class="preftext"><div class="prefname">试玩记录</div><div class="prefhint" id="pref-hint-playtest">把摘要、每天的账与采样存成 JSON 文件，遇到怪事时发回给我们</div></div>
          <button type="button" class="prefval step" data-playtest-export aria-describedby="pref-hint-playtest">导出试玩记录</button>
        </div>${uploadRowHtml()}${badSaveRowsHtml()}`;

    // 批 MB′（解 P698 / P701）：解释句与「⌄ 下面还有」搬到页脚（`.preffoot`）里的小框中。
    // 原来它跟在七行之后，实测三档视口首屏可见行数全是 **0**（整个在折线以下，
    // 320×640 要滚 2.64 屏才看得到）；它讲的是「省电现在是什么状态」，属常驻信息。
    prefsNoteWrap.innerHTML =
      `<div class="prefnote" id="pref-note-lean" data-pref-note>${leanNote(prefs)}</div>` +
      `<div class="prefnote-more" data-pref-more aria-hidden="true">⌄ 下面还有</div>`;
  };

  /**
   * 重绘之后把焦点放回去（批 HB′ 起，批 KB′ 补兜底 —— 解 P664）。
   *
   * 原来只有一句 `if (keep) querySelector(...)?.focus()`：按 `data-pref` 找得到就还回去，
   * **找不到就什么都不做** —— 焦点掉在 `body` 上，键盘用户按 Tab 得从头开始找，
   * 屏幕阅读器则直接跟丢。什么时候找不到：以后加行/换 key、某一行按条件隐藏、
   * 或者点的是「操作一览」那种没有 `data-pref` 的行。
   *
   * 兜底顺序：同一行 → 同一页说明 → 第一行开关 → 标题栏的 ×。
   * 最后那一步是保命的：只要弹窗还开着，焦点就必须在弹窗里（WAI-ARIA 的 modal 语义）。
   */
  const restorePrefsFocus = (prefKey: string, howId: string): void => {
    const exact = prefKey ? prefsBody.querySelector<HTMLElement>(`[data-pref="${prefKey}"]`) : null;
    const sameHow = howId ? prefsWrap.querySelector<HTMLElement>(`[data-how="${howId}"]`) : null;
    const firstSwitch = prefsBody.querySelector<HTMLElement>("button[data-pref]");
    const anyButton = prefsWrap.querySelector<HTMLElement>("[data-prefs-close]");
    (exact ?? sameHow ?? firstSwitch ?? anyButton ?? focusablesInPrefs()[0])?.focus();
  };

  const commitPrefs = (next: Prefs): void => {
    // 批 HB′：整块重绘会把手上的焦点丢掉（键盘用户按一下 Tab 就找不到自己按的是哪一行）。
    // 记住按的是哪个 key，重绘之后把焦点还回去；找不到时的兜底见 restorePrefsFocus。
    const active = document.activeElement as HTMLElement | null;
    const keep = active?.closest("[data-pref]") ? String(active.dataset.pref ?? "") : "";
    const keepHow = active?.closest("[data-how]") ? String((active as HTMLElement).dataset.how ?? "") : "";
    prefs = next;
    savePrefs(prefs);
    applyPrefs(prefs);
    renderPrefs();
    restorePrefsFocus(keep, keepHow);
    // 批 MB′（解 P702）：改完把「哪一行、变成了什么」写进常驻的播报面。
    // 名字与值都从刚重绘出来的 DOM 里取（第 7 行「恢复默认」不在其中），
    // 不在 JS 里再维护第二份「key → 中文名」的表。
    const liveName = keep
      ? prefsBody.querySelector(`[data-pref="${keep}"]`)?.closest(".prefrow")?.querySelector(".prefname")?.textContent
      : "";
    const liveValue = keep
      ? prefsBody.querySelector(`[data-pref="${keep}"]`)?.textContent
      : "";
    if (liveName && liveValue) prefsLive.textContent = prefAnnounce(liveName, liveValue);
    playSfx("ui");
  };

  renderPrefs();

  /**
   * 批 HB′：设置弹窗的键盘可达性。
   *
   * 抄 WAI-ARIA APG 的 Dialog (Modal) 四条：**焦点移入 / 焦点困在里面 / Esc 关闭 / 关闭后回触发者**。
   * 不抄 `<dialog>` 元素 —— 我们的弹窗是 `div.modal`，换元素会牵动 CSS 与既有探针
   * （`settings_probe.py` 量的就是 `.prefmodal`）。
   *
   * 三条实现细节：
   * - 可聚焦元素用 `getClientRects().length > 0` 判可见，**不用 `offsetParent`**：
   *   `.modal` 是 `position: fixed`，`offsetParent` 恒为 null，用它会把整张弹窗判成「没有可聚焦元素」。
   * - `Esc` 与 `Tab` 监听挂在 `prefsWrap` 自己身上，关掉时摘掉（坑 6：别全局常驻，会跟别的弹窗抢键）。
   * - 关闭走同一条 `closePrefs()`，鼠标点 × / 点背景 / Esc 三个入口都一样收尾。
   */
  let prefsReturnFocus: HTMLElement | null = null;

  const focusablesInPrefs = (): HTMLElement[] => {
    const nodes = prefsWrap.querySelectorAll<HTMLElement>(
      'button, [href], input, select, textarea, [tabindex]:not([tabindex="-1"])',
    );
    return [...nodes].filter((n) => !n.hasAttribute("disabled") && n.getClientRects().length > 0);
  };

  const closePrefs = (): void => {
    if (prefsWrap.hidden) return;
    prefsWrap.hidden = true;
    prefsWrap.removeEventListener("keydown", onPrefsKey);
    const back = prefsReturnFocus ?? el.prefsbtn;
    prefsReturnFocus = null;
    back.focus();
  };

  function onPrefsKey(ev: KeyboardEvent): void {
    if (ev.key === "Escape") {
      ev.preventDefault();
      ev.stopPropagation();
      closePrefs();
      return;
    }
    if (ev.key !== "Tab") return;
    const list = focusablesInPrefs();
    if (list.length === 0) return;
    const first = list[0];
    const last = list[list.length - 1];
    const active = document.activeElement as HTMLElement | null;
    const inside = active ? prefsWrap.contains(active) : false;
    if (ev.shiftKey && (!inside || active === first)) {
      ev.preventDefault();
      last.focus();
    } else if (!ev.shiftKey && (!inside || active === last)) {
      ev.preventDefault();
      first.focus();
    }
  }

  const openPrefs = (): void => {
    const fromDataHud = !el.dataHud.hidden;
    prefsReturnFocus = fromDataHud
      ? el.dataBtn
      : document.activeElement instanceof HTMLElement
        ? document.activeElement
        : el.prefsbtn;
    if (fromDataHud) closeDataHud(false);
    // 上次那句「已导出…」不该跟着下一次打开：玩家再进来时它已经过时了（批 MB31′）
    showSaveResult(undefined);
    prefsWrap.hidden = false;
    renderPrefs();
    prefsWrap.addEventListener("keydown", onPrefsKey);
    // 落点选**第一行开关**，不是标题栏那颗 ×：玩家打开设置是要改东西的，
    // 一进来就停在「关闭」上，按回车等于把面板关了。
    const firstRow = prefsBody.querySelector<HTMLElement>("button");
    (firstRow ?? focusablesInPrefs()[0])?.focus();
  };

  /**
   * 系统改了「减弱动效」时，`auto` 这一档要跟着变。
   * 判据：批 KB′ 起归 `settings_probe.py` 的 `lean_row_tristate`（面板内容归它）；
   * `hb_probe.py` 只管 `html.class` 上的开关与源码契约（原来的 `row_shows_system_state`
   * 与它重复，已按 P666 删掉）。
   * 老浏览器没有 `addEventListener` 就退化成不跟随 —— 不抛错，玩家下次开面板看到的就是最新的。
   */
  if (typeof matchMedia === "function") {
    try {
      matchMedia("(prefers-reduced-motion: reduce)").addEventListener?.("change", () => {
        if (prefs.lean !== "auto") return;
        applyPrefs(prefs);
        if (!prefsWrap.hidden) renderPrefs();
      });
    } catch {
      // 没有 addEventListener 的浏览器（或 node 里的假 matchMedia）就跳过
    }
  }

  el.prefsbtn.addEventListener("click", () => {
    openPrefs();
  });
  prefsWrap.addEventListener("click", (ev) => {
    const target = ev.target as HTMLElement;
    // 批 KB′（解 P662）：手机上只有键盘才有的 Esc/Tab 等于没有，所以底部补一颗
    // 足尺寸的「关闭」按钮 —— 它和标题栏那颗 × 走**同一条** closePrefs()（焦点照样回触发者）。
    if (target.closest("[data-prefs-close]") || target.closest("[data-prefs-dismiss]") || target === prefsWrap) {
      closePrefs();
      return;
    }
    const how = target.closest("[data-how]") as HTMLElement | null;
    if (how) {
      const id = String(how.dataset.how ?? "");
      if (id) {
        opts.onManualRead?.(id);
        renderPrefs();
      }
      return;
    }
    // 批 MB31′（解 P1034）：存档进出的两个按钮。**必须先于 `[data-pref]` 判**——
    // 它们是 `.prefval` 按钮，但身上没有 `data-pref`，走不到那一段；放前面只为读着顺。
    if (target.closest("[data-save-export]")) {
      showSaveResult(opts.onSaveExport?.());
      return;
    }
    if (target.closest("[data-save-import]")) {
      // 先清空再点：不清的话「再选同一个文件」不会触发 change（浏览器认为没变）
      prefsSaveFile.value = "";
      showSaveResult({ ok: false, message: "选一个之前导出的 .json 文件…" });
      // 「选文件」这句话不是错误，别留红色的 `data-save-ok=0`
      delete prefsSaveStatus.dataset.saveOk;
      prefsSaveFile.click();
      return;
    }
    // 批 MB48a′（解 G5）：导出试玩记录 —— 与导出存档一样，结果由 main 给，HUD 只念
    if (target.closest("[data-playtest-export]")) {
      showSaveResult(opts.onPlaytestExport?.());
      return;
    }
    // 批 MB49′（解 P1154）：马上上传一次。`uploadPlaytest()` 是异步的，所以先写一句
    // 「正在上传」，回来再念结果、并把状态实况重算一遍（pending 与分钟数都可能变了）。
    if (target.closest("[data-playtest-upload]")) {
      const run = opts.onPlaytestUpload;
      if (!run) return;
      prefsSaveStatus.textContent = "正在上传试玩记录…";
      delete prefsSaveStatus.dataset.saveOk;
      const refreshState = (): void => {
        const line = prefsWrap.querySelector("[data-upload-state]") as HTMLElement | null;
        if (line) {
          line.textContent = playtestUploadStateText(opts.getPlaytestUploadState?.() ?? { enabled: false, pending: null, minutes: 0 });
        }
      };
      void Promise.resolve(run())
        .then((r) => {
          showSaveResult({ ok: r.ok, message: playtestUploadResultText(r) });
          refreshState();
        })
        .catch((err: unknown) => {
          const why = err instanceof Error ? err.message : String(err);
          showSaveResult({ ok: false, message: `没传上去（${why}），之后联网会自动补。` });
          refreshState();
        });
      return;
    }
    // 批 MB49′（解 P1152）：下载某一份坏档备份 —— 原文怎么取、文件叫什么都在 main，HUD 只念结果。
    if (target.closest("[data-badsave-download]")) {
      const row = target.closest("[data-badsave-download]") as HTMLElement | null;
      const key = String(row?.dataset.badsaveDownload ?? "");
      if (key) showSaveResult(opts.onBadSaveDownload?.(key));
      return;
    }
    const btn = target.closest("[data-pref]") as HTMLElement | null;
    if (!btn) return;
    const key = String(btn.dataset.pref ?? "");
    if (key === "volume") commitPrefs(nextVolume(prefs, 1));
    else if (key === "reset") commitPrefs(defaultPrefs());
    else if (key === "music" || key === "sfx" || key === "contrast" || key === "bigText" || key === "lean") commitPrefs(togglePref(prefs, key));
  });

  /**
   * 批 MB31′（解 P1034）：玩家选完文件 → 把**全文**交给 main。
   *
   * 界面这层不解析、不校验、不落库：`checkImportText()` 与 `localStorage.setItem()`
   * 都在 `main.ts` 的 `onSaveImport` 里，顺序是「先校验、后写入」（判据 A3 的根）。
   * `file.text()` 是异步的，所以这里 `void …then`；期间玩家继续点别的按钮也不会串。
   */
  prefsSaveFile.addEventListener("change", () => {
    const file = prefsSaveFile.files && prefsSaveFile.files[0];
    if (!file) return;
    void file
      .text()
      .then((text) => {
        showSaveResult(opts.onSaveImport?.(text));
      })
      .catch(() => {
        showSaveResult({ ok: false, message: "这个文件读不出来，换一个再试。" });
      });
  });

  el.audio.addEventListener("click", () => {
    opts.onToggleAudio?.();
    const muted = opts.getAudioMuted?.() ?? false;
    el.audio.textContent = muted ? "静音" : "音乐";
    el.audio.classList.toggle("off", muted);
  });

  el.openpill.addEventListener("click", () => {
    opts.onOpenShop?.();
  });

  /**
   * 本月热潮抽屉（批 BS′，解 P582）。
   *
   * 批 BR′ 给竖版舞台排纵向预算时一格不剩，就把 `#left` 整块 `display:none` 了，
   * 玩家从此在竖屏上看不到「本月卖了多少 / 离参考线还差多少 / 下一个成就是什么」。
   * 这里给顶栏第三行加一枚「热潮」，点开给 `body` 挂 `pd-more` 类，
   * 由 hud.responsive.css 把 `#left` 变成压在现炒/候餐上的浮层卡（数据一条没删）。
   *
   * 收起只有一条路：**再点一次这枚键**。没做成假按钮压在卡片上 ——
   * 竖屏顶栏与卡片之间没有安全距离，44px 的关闭键会盖住第一行数字。
   */
  const moreWrap = root.querySelector("[data-more]") as HTMLButtonElement | null;
  if (moreWrap) {
    const setMore = (on: boolean): void => {
      document.body.classList.toggle("pd-more", on);
      moreWrap.classList.toggle("on", on);
      moreWrap.setAttribute("aria-expanded", on ? "true" : "false");
    };
    moreWrap.setAttribute("aria-expanded", "false");
    moreWrap.addEventListener("click", () => setMore(!document.body.classList.contains("pd-more")));
    // 退出竖版舞台时把这个类摘掉 —— 它是 body 上的，不会随 #hud 重建消失
    window.addEventListener("resize", () => {
      if (document.documentElement.dataset.stage !== "portrait") setMore(false);
    });
  }

  // 批 MB55′（解 P1202）：data-tight 下顶栏那格「常客/喜好」整格收起后，
  // 这枚紧凑入口（只在 tight 时由 CSS 显示）点开图鉴页看全 —— 走已有的 onOpenTab 路，
  // 不在 hud 里自己开面板（面板是 main 的懒加载模块，hud 手里没有它）。
  const regsJump = root.querySelector<HTMLButtonElement>("[data-regs-jump]");
  if (regsJump) {
    regsJump.addEventListener("click", () => opts.onOpenTab?.("collection"));
  }

  // 点一下排队里的人，他说一句（A12）：本地句立刻上屏，在线句随后替换
  el.custlist.addEventListener("click", (ev) => {
    const row = (ev.target as HTMLElement | null)?.closest?.("[data-uid]") as HTMLElement | null;
    const st = lastState;
    if (!row || !st) return;
    const uid = row.dataset.uid;
    const c = st.flow.customers.find((x) => String(x.id) === uid);
    if (!c) return;
    const got = talkFor(st, c);
    const who = ARCHETYPE_BY_ID.get(c.archetypeId)?.name ?? "顾客";
    showToast(`\u3010${who}\u3011${got.text}`, "info");
    const ask = {
      kind: "guest_talk" as const,
      key: `${c.archetypeId}:${got.def.id}`,
      context: talkVoiceContext(st, c, who),
      month: st.month,
      day: st.day,
    };
    void fetchLine(ask).then((line) => {
      if (line) showToast(`\u3010${who}\u3011${line}`, "info");
    });
  });


const render = (s: GameState, score: RecipeScore): void => {
    lastState = s;
    // 打烊后 endDay 已经换过日，顶栏要显示「刚过完的那天」，
    // 否则会出现顶栏 1 月 2 日、日结单写 1 月 1 日的自相矛盾
    const shown = s.dayReport ?? null;
    const month = shown ? shown.month : s.month;
    const day = shown ? shown.day : s.day;
    el.year.textContent = String(Math.floor(month / 12) + 1);
    el.month.textContent = String((month % 12) + 1);
    el.day.textContent = String(day);

    // 一天三态：钟面、开门按钮、日结单（对齐开罗「打烊报数」）
    const phase = s.phase;
    // 招牌：建店阶段先显示占位，开张后换成玩家起的店名
    el.shopname.textContent = s.shopName || "老友粉店";
    el.shopname.classList.toggle("unnamed", !s.shopName);
    // 打烊后 endDay 已把 minuteOfDay 归零，钟面得停在关门的时刻
    el.clock.textContent =
      phase === "prep" ? SHOP_OPEN_LABEL : phase === "closing" ? SHOP_CLOSE_LABEL : clockOf(s.flow.minuteOfDay);
    el.clock.classList.toggle("closed", phase !== "open");
    // 批 MB78′（2026-12-20）：手机顶栏的紧凑日期 —— 1 个文本节点，桌面不显示。
    el.pdate.textContent = `第${el.year.textContent}年${el.month.textContent}月${el.day.textContent}日 ${el.clock.textContent}`;
    if (phase === "setup") {
      el.openpill.textContent = "● 还没开张";
      el.openpill.className = "pill done";
      el.openpill.disabled = true;
    } else if (phase === "prep") {
      el.openpill.textContent = "● 开门营业";
      el.openpill.className = "pill prep";
      el.openpill.disabled = false;
    } else if (phase === "open") {
      el.openpill.textContent = openPillText(
        clockOf(s.flow.minuteOfDay),
        minutesLeft(s.flow.minuteOfDay),
        isPortrait(),
      );
      el.openpill.className = "pill live";
      el.openpill.disabled = true;
    } else {
      el.openpill.textContent = "○ 已打烊";
      el.openpill.className = "pill done";
      el.openpill.disabled = true;
    }

    // 顶栏「营业中」标记（批 FB′ 解 P633）：横屏那条「营业中把日期里的时钟让给
    // 营业按钮」的规则原来写成 `#topbar:has(.pill.live) .date .clock`，而 `:has()`
    // 要 Chrome ≥105 —— 老安卓上时钟会回来，把顶栏顶出 1079（溢出 55）。改成在这里
    // 打属性，CSS 只认属性，不依赖任何新选择器。
    el.topbar.toggleAttribute("data-live", phase === "open");
    // 批 MB78′（2026-12-20）：场景高度在手机块里按「未开门要不要让营业按钮一行」分两档
    // （prep 444 / open 496 @360×800），CSS 只认这个属性，不依赖 :has()。
    document.documentElement.dataset.hudOpen = phase === "open" ? "1" : "0";
    syncMobileChrome();

    // 顶栏「紧」档（批 FB′ 解 P631；批 MB7′ 解 P644 换了触发条件）：
    // 只有**字符数**变了才重量（时钟每秒在跳，但长度不变 ⇒ 不重量），
    // 于是这里从「每秒一次强制回流」降到「跨位数时才一次」。
    const topbarSig = topbarWidthSignature(el.topbar);
    if (topbarSig !== lastTopbarSig) {
      lastTopbarSig = topbarSig;
      measureTopbar();
    }

    const rep = s.dayReport;
    dayWrap.hidden = !rep;
    /**
     * 补结条（批 MB32′，解 P1033）：`settleNotice` 非空就亮着。
     * 时钟由 `main.onMinute()` 挡（看见它就 return），这里只管显示与关掉。
     */
    const notice = s.settleNotice;
    settleBar.hidden = !notice;
    if (notice) {
      settleBar.dataset.throughDay = String(notice.throughDay);
      settleBar.dataset.netYuan = String(Math.round(notice.net));
      settleText.textContent = `上次关掉页面时，${Math.floor(notice.month / 12) + 1} 年 ${(notice.month % 12) + 1} 月的账还没结 —— 已经补上：${formatSigned(notice.net)}`;
    } else {
      delete settleBar.dataset.throughDay;
      delete settleBar.dataset.netYuan;
    }
    if (!rep) {
      // 批 MB26′：没有打烊单时把日注那行的缓存清掉，别让上一单的参数留在里面
      noteArgs = null;
      noteSig = "";
      noteRep = null;
      dayMoreHint.textContent = "";
    }
    if (rep) {
      dayDate.textContent = `第 ${Math.floor(rep.month / 12) + 1} 年 · ${(rep.month % 12) + 1} 月 · ${rep.day} 日`;
      dayRev.textContent = formatMoney(rep.revenue);
      dayRevSub.textContent = dayRevenueNote(rep);
      dayServed.textContent = `${rep.served} 碗`;
      dayLost.textContent = `${rep.lost} 位`;
      daySat.textContent = rep.avgSat < 0 ? "--" : String(rep.avgSat);
      dayCash.textContent = formatMoney(rep.cash);
      // 批 MB32′（解 P1033）：打烊单上明说要紧的那一句 —— 这个月结没结、结了多少。
      // 判据来源是**标记**（`settledThroughDay` 对本月边界），不是界面自己猜：
      // 界面只有这一处知道「结没结」，金额则一律取 `closeMonth` 回报的那一笔。
      const boundary = (rep.month + 1) * 30;
      const settled = (s.settledThroughDay ?? 0) >= boundary;
      daySettle.dataset.state = settled ? "settled" : "open";
      daySettle.dataset.throughDay = String(boundary);
      if (typeof rep.settleNet === "number") {
        daySettle.dataset.settleCents = String(Math.round(rep.settleNet * 100));
      } else {
        delete daySettle.dataset.settleCents;
      }
      daySettle.textContent = settled
        ? `本月账已结${typeof rep.settleNet === "number" ? `（${formatSigned(rep.settleNet)}）` : ""}`
        : "还没到结账日";
      // 给探针留一个**分位**读数：元位是四舍五入的展示，逐位相等只能按分算。
      dayCash.dataset.cents = String(Math.round(rep.cash * 100));
      // 批 MB26′（解 P981 / P982）：参数存下来，点「看全部」时只重画这一行；
      // 换一天的打烊单就把展开态收回去（别把昨天的「看全」带到今天）。
      if (rep !== noteRep) {
        noteRep = rep;
        setDayNoteMoreShown(false);
      }
      noteArgs = [rep, score.margin, undefined, expandHintOf(s), waitHintOf(s)];
      paintDayNote();
      // 「明天做点什么」：一笔账不看目标就只是数字（P69）；产能跟不上时它排第一（P70）
      const plan = nextHook(s);
      hookMain.textContent = plan.text;
      hookWhy.textContent = plan.why ?? "";
      dayHook.hidden = plan.text === "";
      dayHook.classList.toggle("bad", plan.urgency === "high");
      dayHook.dataset.hookKind = plan.kind;
      // 副行只给口吻，数字全在上面那行（本地算的），AI 挂了就留本地句
      const voiceAsk = {
        kind: "hook_voice" as const,
        key: hookVoiceKeyFor(plan, s.day),
        context: hookVoiceContext(plan),
        month: s.month,
        day: s.day,
      };
      hookLine.textContent = plan.kind === "none" ? "" : getLine(voiceAsk, localLine(voiceAsk));
      /**
       * 解读层（批 C′）：为什么掉人、菜单上哪款不动。
       * 本地句带数字，AI 只补一句口气；拿不到在线句就一直是本地句，
       * 所以打烊单永远不会因为 AI 挂了而空着一行。
       */
      const why = lossWhyOf(s);
      if (why) {
        const ask = { kind: "loss_explain" as const, key: why.ask.key, context: why.ask.context, month: s.month, day: s.day };
        lossLine.textContent = getLine(ask, why.text);
      } else {
        lossLine.textContent = "";
      }
      const menuLineOfDay = menuLineOf(s);
      if (menuLineOfDay) {
        const ask = { kind: "menu_advice" as const, key: menuLineOfDay.ask.key, context: menuLineOfDay.ask.context, month: s.month, day: s.day };
        menuLine.textContent = getLine(ask, menuLineOfDay.text);
      } else {
        menuLine.textContent = "";
      }
      // 门路到点（批 Q′，解 P303）：昨天买的那条今天走完了，得有一声
      const done = s.dayReport?.investDone ?? [];
      const gain = s.dayReport?.investGain ?? [];
      const said = done
        .map((name, i) => (gain[i] ? `${name} 走完了（${gain[i]}）` : `${name} 走完了`))
        .join("；");
      // CSS 的 `[data-invest-line]::before` 已经写了「到点 · 」，正文别再重复一次
      investLine.textContent = done.length > 0 ? said : "";
      /**
       * 批 BE′（解 P506）：门路位在打烊单上也看得见。
       *
       * 原先这个数只写在门路那段抬头（`2 / 3 位`），玩家一关面板就忘了自己还有没有空位；
       * 打烊这一刻正是「明天要不要再买一条」的时候，所以位置放在脚注那一排（挨着现金），
       * 不占上面那三条折行额度（`foldWhyLines` 只收七行对白，见 P406）。
       * 一条都没挂时写「门路 0 / 2 位」—— 零也是信息（说明明天还有两位可用）。
       */
      /**
       * 批 MB10′（解 P670）：三件同一排。
       *
       * `investSlotsWords()` 给的是「0 / 2 位」——斜杠两侧的空格加「位」字，在 320 档
       * 一共占 43 屏幕像素，正好把按钮顶到第二行（改前实测：脚注内宽 218.9，
       * 现金 88.7 + 门路 93.8 + 按钮 97.8 + 两个缝 = 290.4）。这里只收掉空白与「位」，
       * 「门路」两个字留着 —— 玩家认的是这两个字，数字自己会读。
       */
      investSlotsFoot.textContent = `门路 ${investSlotsWords(s).replace(/\s*\/\s*/g, "/").replace(/\s*位$/, "")}`;
      /**
       * 批 MB10′（解 P671）：这句提示不是每天都成立，也就不是每天都该念。
       *
       * 「现金变化含熟客回礼与事件，不总等于营业额减料钱」只有在今天真有额外进账
       * （回礼 / 外带 / 零售 / 分店净入之一不为零）时才有解释力；天天摆在纸上，
       * 玩家读三遍就当它不存在了 —— 真出现差额那天反而没人看。
       *
       * **无状态实现**（不许加存档字段）：看当天 + 前四天。今天成立、前四天都不成立
       * 才念，所以十个游戏日里最多念两次（判据 `dhint_ten_days` / `dhint_why_source`）。
       * 昨天刚念过就安静一天：既保住了信息，也保住了它的分量。
       */
      const extraCash = (
        d: { giftYuan?: number; packSold?: number; retailSold?: number; branchNet?: number } | null | undefined,
      ): boolean =>
        !!d &&
        ((d.giftYuan ?? 0) > 0 || (d.packSold ?? 0) > 0 || (d.retailSold ?? 0) > 0 || (d.branchNet ?? 0) !== 0);
      const quietDays = s.days.slice(-5, -1).every((d) => !extraCash(d));
      dayFootHint.textContent = extraCash(rep) && quietDays ? "现金变化含熟客回礼与事件，不总等于营业额减料钱" : "";

      // 挂汤（批 AB′，解 P397）：猪脚卤水的胶质没有格子可落，但今天卖了几碗挂汤说得清。
      const thick = Math.max(0, Math.round(s.dayReport?.thick ?? 0));
      thickLine.textContent = thick > 0 ? `${thick} 碗走的是猪脚卤水，客人说汤挂在粉上` : "";
      // 来客天花板（批 AP′，解 P448）：店里三段都还够用，就别在打烊单里再劝人添设备
      demandLine.textContent =
        plan.key === "capacity:demand"
          ? DEMAND_DAY
          : "";
      // 灶位与掌勺的人（批 AS′，解 P460）：只在真有人手缺口时说 —— 没缺口时这行是废话
      crewDayLine.textContent = crewFacts(s).brief;
      // 前三十天十二幕（批 U′）：今天这一幕念一遍。CSS 的 ::before 已经写了「功课 · 」
      actLineEl.textContent = actTodayLine(s);
      foldWhyLines();
    }
    // 批 MB106′（P1432 · S2 第一刀）：顶栏与左卡月报改从 `classicWorkbench(state)` 取值。
    // 数据来源：classicWorkbench.ts 的 buildTopbar（:406-461）与 buildMonthReport（:500-551）。
    // 顶栏日期不换 —— VM 的 topbar.date 不处理 dayReport（上方 shown/month/day 仍是唯一来源）；
    // 下面是本区一次性取 VM，不改 DOM 结构 / class / id / CSS / 文案。
    const wb = classicWorkbench(s);
    const tbStats = wb.topbar.stats;
    const monthReport = wb.left.monthReport;
    el.cash.textContent = tbStats.cashText;
    // 批 MB32′（解 P1033）：顶栏现金留一份**分位**读数。
    // 元位是四舍五入的展示，`Math.round(a) - Math.round(b)` 不等于 `round(a-b)`，
    // 「结算前后现金差逐位相等」这条判据只能按分算（探针 B16 读这个属性）。
    el.cash.dataset.cents = String(Math.round(tbStats.cash * 100));
    el.stars.textContent = tbStats.reputationStars;
    el.rep.textContent = tbStats.reputationText;
    el.today.textContent = String(tbStats.todayCustomers);
    el.cap.textContent = `/${tbStats.capacity}`;
    el.flowbar.style.width = `${tbStats.customerLoadPct}%`;
    const regsN = tbStats.regulars;
    const likesTxt = tbStats.likesText;
    el.regs.textContent = String(regsN);
    el.likes.textContent = likesTxt;
    el.regsJumpN.textContent = String(regsN);
    el.regsJumpLikes.textContent = likesTxt;
    el.staffn.textContent = String(tbStats.staffCount);
    el.dataToday.textContent = String(tbStats.todayCustomers);
    el.dataCap.textContent = `/${tbStats.capacity}`;
    el.dataRegs.textContent = String(regsN);
    el.dataLikes.textContent = likesTxt;
    el.dataStaffn.textContent = String(tbStats.staffCount);
    el.dataFrenzy.textContent = `${Math.round(s.frenzy.gauge)}%`;
    // 左卡月报（classicWorkbench 的 buildMonthReport）：模板里 `¥<b data-rev>` 的 ¥ 在 HTML 上，
    // 所以 rev 只用 VM 的 revenue 数值本身；target 用 VM 的 targetText（与旧 formatMoney 同款）。
    el.rev.textContent = Math.round(monthReport.revenue).toLocaleString("zh-CN");
    el.target.textContent = monthReport.targetText;
    el.goalbar.style.width = `${monthReport.progressPct}%`;
    // F6 合并两套成就：左栏这一条与图鉴页共用 sim/trophies.ts 的 30 枚，
    // 老的 sim/achievements.ts（11 条、字段重叠、hint 里还留着别的作品名）已删。
    el.grade.textContent = `${monthReport.gradeLevel}`;
    // 两枚成就：classicWorkbench.ts buildMonthReport 的 trophies（源：nextTrophies(s,2)）。
    // 右列与条宽沿用旧组合：VM 的 progressText/display 走 trophies.ts 的 fmt（0/1 位小数），
    // 与 HUD 的 fmtProgress（千/万缩写）在 cur/target ≥1000 或非整数时不一致，故只迁
    // name/note/earned/cur/target/pct，显示串仍由 fmtProgress 从 VM 值拼出（逐字不变）。
    const ach = monthReport.trophies; // 左栏只有 176px 宽，两行刚好不压到灶台卡
    el.achlist.innerHTML = ach
      .map(
        (v) => `<div class="achrow" title="${v.note}">
          <span class="an">${v.name}</span>
          <span class="av">${v.earned ? "已达成" : `${fmtProgress(v.cur)} / ${fmtProgress(v.target)}`}</span>
          <span class="abar"><i style="width:${v.pct}%"></i></span>
        </div>`,
      )
      .join("");

    TREND_ROWS.forEach((r, i) => {
      const v = s.trend[r.key];
      const bar = el.trendBars[i];
      const label = el.trendPcts[i];
      if (bar) {
        bar.style.width = pct(v);
        bar.className = trendClass(v);
      }
      if (label) label.textContent = pct(v);
    });

    const waitingList = s.flow.customers.filter((c) => c.status === "waiting");
    const eatingList = s.flow.customers.filter((c) => c.status === "eating");
    const queueLen = waitingList.length;
    el.queue.textContent = `${queueLen}/${queueMaxOf(s)}`;
    el.queuebar.style.width = `${Math.min(100, (queueLen / queueMaxOf(s)) * 100)}%`;

    const sat = s.flow.lastSatisfaction;
    el.sat.textContent = sat < 0 ? "--" : String(sat);
    el.satbar.style.width = sat < 0 ? "0%" : `${sat}%`;
    el.satbar.className = sat < 40 ? "hot" : sat < 60 ? "warm" : "";
    const serveNow = bowlMinutes(s, SERVE_MINUTES, equipServeMultiplier(s));
    // 开罗 Sales Areas：本区越做越腻、别区越长肉。这几枚小牌就是「什么时候搬家／什么时候报比赛」的提示。
    const pool = demandCapOf(s);
    const contest = isContestMonth(s.month) ? "本月比赛" : `比赛 ${monthsToContest(s.month)} 个月后`;
    // 够格评段位时，这一枚直接写成「可评定」：评段位的按钮在店铺页最上面，
    // 但玩家不会为了找一个按钮把整页滚一遍（试玩 11-20：三个人都被钩子指着去评，
    // 都说找不到入口 —— 那个按钮其实在加购段下面，滚两屏才到）。
    // 批 AK′（解 P430）：够格不等于「今天该做」。只有今天这一件就是评定时才喊；
    // 否则退回比赛日历 —— 试玩 1619 第 15 天就是这颗小牌和钩子各说一件。
    const gc = checkGrade(s);
    const marks = alignMarks(s);
    const gradeChip =
      gc.ready && marks.hudGradeChip
        ? `<span class="chip grade hot" title="够格了：去「店铺」页最上面交费评定">${icon("flag")}可评定「${gc.next?.title ?? ""}」</span>`
        : `<span class="chip grade">${icon("flag")}${contest}</span>`;
    // 五枚胶囊，各带一枚像素图标：数字靠 tabular-nums 对齐，扫一眼就能读出今天的产能与压力
    el.caprow.innerHTML = [
      `<span class="chip people">${icon("people")}座位 ${s.venue.seats} · ${serveNow.toFixed(1)} 分/碗</span>`,
      // 批 P1-2026-12-14（P1-D16）：`capacity` 是**灶台**的理论产能（灶数 × 每锅碗数），
      // 跟「今天实际卖得出几碗」不是一个口径 —— 后者被座位与翻台卡住（实测 4 座卡在 33 碗）。
      // 一个数字都没改，只把标签说清是哪一个口径。
      `<span class="chip bowl" title="灶台一锅一锅能出的上限；今天真正卖多少还看座位、翻台和来客">${icon("bowl")}灶位上限 ${s.capacity} 碗</span>`,
      `<span class="chip flow">${icon("street")}客流 ${pool}/日</span>`,
      `<span class="chip favor">${icon("heart")}人情 ${favorOf(s)}</span>`,
      gradeChip,
    ].join("");
    // 热卖槽（开罗 Ramen Frenzy）：排队 + 吃得满意 → 槽涨；满了 30 分钟来客翻倍。
    // 放在 HUD 上是因为它是**可主动经营的**：想攒满就得留一点排队、又不能把满意度压下去。
    const live = frenzyActive(s);
    const fzLeft = frenzyLeftMinutes(s);
    // 批 MB78′（2026-12-20）：手机竖屏候餐卡收成一行摘要（点开看详情）。数值与上面三处同源。
    el.rightSum.textContent =
      `候餐 ${queueLen}/${queueMaxOf(s)} · 满意 ${sat < 0 ? "--" : sat} · 热卖 ${live ? `中 ${fzLeft} 分` : `${Math.round(s.frenzy.gauge)}%`}`;
    // 营业期一共三个动作（批 MB21′）：开热卖 / 亲自端碗 / 招呼熟客，各自一天一次。
    // 「今日动作 x/3」是给玩家的总账 —— 单个按钮只能说明自己能不能按，
    // 玩家要的是「今天还剩几件事可做」，这句就是答案（P905 判据里那条「看得见剩余次数」）。
    const actsUsed =
      (s.frenzy && s.frenzy.manualDay === absDayOf(s) ? 1 : 0) +
      (shiftUsedToday(s, "serve") ? 1 : 0) +
      (shiftUsedToday(s, "pull") ? 1 : 0);
    const actTag = s.phase === "open" ? ` · 今日动作 ${actsUsed}/3` : "";
    const fzFull = live
      ? `🔥 热卖中 · 还剩 ${fzLeft} 分（人比平时多一倍）${actTag}`
      : `热卖槽 ${Math.round(s.frenzy.gauge)}%（有人排队且满意才涨）${actTag}`;
    const fzPortrait = typeof document !== "undefined" && document.documentElement.dataset.stage === "portrait";
    el.frenzytxt.title = fzFull;
    el.frenzytxt.textContent = fzPortrait
      ? live
        ? `热卖中 ${fzLeft} 分`
        : `热卖 ${Math.round(s.frenzy.gauge)}%`
      : fzFull;
    el.frenzybar.style.width = live ? "100%" : `${Math.round(s.frenzy.gauge)}%`;
    el.frenzy.className = `frenzy${live ? " live" : ""}`;
    // 手动开热卖（批 MB20′，解 P891）：能不能点、按钮上写什么，全照 `frenzyManualCheck()`
    // 这一份判据说 —— 门槛只活在一个地方，界面只是把它翻译成人话。
    // 这一段每帧**无条件**重写（不进任何 key 缓存），所以新字段 `manualDay` 不会
    // 留下旧画面（「面板缓存键」这个坑本仓踩过 13 次，别再往 if 里挪）。
    const fzCheck = frenzyManualCheck(s);
    // 「营业期」由界面判：sim 侧不看 `phase`（替身与量尺直接跑 `advanceMinute()`，
    // phase 一辈子停在 setup/closing —— 把 phase 写进规则，替身就一次都按不到，见 frenzy.ts 注释）。
    // 事件 / 落场 / 日结单这三种挡法仍由 sim 报上来：它们会真的把槽白花掉。
    const fzOpenPhase = s.phase === "open";
    el.rightCard.dataset.live = fzOpenPhase ? "1" : "0";
    el.fzbtn.hidden = !fzOpenPhase || fzCheck.block === "no-state";
    el.fzbtn.disabled = !fzCheck.ok;
    // 文案一律短：三个按钮在 320 档要塞进 ~308 屏幕 px 的一行（量过：写全「开热卖 · 用满槽」
    // 会占 128 px，三个加起来 341 > 308，第三个被挤出屏幕）。细节全在 `title` 里。
    el.fzbtn.textContent =
      fzCheck.block === "ok"
        ? "开热卖"
        : fzCheck.block === "short"
          ? `还差 ${fzCheck.short}`
          : fzCheck.block === "used"
            ? "今天开过"
            : fzCheck.block === "cooling"
              ? `冷却 ${fzCheck.cooldownLeft} 分`
              : fzCheck.block === "live"
                ? "热卖中"
                : fzCheck.block === "report"
                  ? "结完账再开"
                  : "先处理事情";
    el.fzbtn.title =
      fzCheck.block === "ok"
        ? `槽 ${Math.round(s.frenzy.gauge)}%：现在兑现，来客翻倍半小时（今天只能手动开一次）`
        : fzCheck.block === "short"
          ? `槽还差 ${fzCheck.short} 点到 ${FRENZY_MANUAL_MIN}%：门口有人排、客人吃得满意才涨`
          : fzCheck.block === "used"
            ? "今天已经手动开过一次了 —— 明天再说；攒满会自动触发，那条路照旧"
            : fzCheck.block === "cooling"
              ? `刚热卖完，还要 ${fzCheck.cooldownLeft} 分钟才重新攒`
              : fzCheck.block === "live"
                ? "正在热卖，槽先不涨"
                : fzCheck.block === "report"
                  ? "打烊单上点「明天继续」之后才能开"
                  : fzCheck.block === "away"
                    ? "落场结束之后才能开"
                    : "事件弹窗关掉之后才能开";
    // 另外两个动作（批 MB21′，解 P905）：文案 / 能否点 / 为什么不能，全照 `shiftCheck()`。
    // 与上一段同样**每帧无条件**重写：它们的状态挂在 `state.flow` 上（见 frenzy.ts 里
    // 「为什么放在 flow」），任何 key 缓存都可能把「还能按」的旧画面留在屏幕上。
    const serveCheck = shiftCheck(s, "serve");
    const pullCheck = shiftCheck(s, "pull");
    el.fzserve.hidden = !fzOpenPhase;
    el.fzpull.hidden = !fzOpenPhase;
    el.fzserve.disabled = !serveCheck.ok;
    el.fzpull.disabled = !pullCheck.ok;
    el.fzserve.textContent =
      serveCheck.block === "ok"
        ? "端碗"
        : serveCheck.block === "used"
          ? "端碗·已用"
          : serveCheck.block === "empty"
            ? "端碗·没客"
            : "端碗";
    el.fzpull.textContent =
      pullCheck.block === "ok"
        ? `招呼 ¥${SHIFT_PULL_COST}`
        : pullCheck.block === "used"
          ? "招呼·已用"
          : pullCheck.block === "cash"
            ? "招呼·缺钱"
            : "招呼";
    el.fzserve.title =
      serveCheck.block === "ok"
        ? `队里有 ${serveCheck.waiting} 个在等：接下来 ${SHIFT_SERVE_MINUTES} 分钟出碗翻倍（今天只能自己上灶一次）`
        : serveCheck.block === "empty"
          ? "队里没人 —— 端碗的加速要真有人在等才算数"
          : serveCheck.block === "used"
            ? "今天已经自己端过一次了，明天再说"
            : serveCheck.block === "report"
              ? "打烊单上点「明天继续」之后才能端"
              : serveCheck.block === "event"
                ? "事件弹窗关掉之后才能端"
                : serveCheck.block === "away"
                  ? "落场结束之后才能端"
                  : "现在端不了";
    el.fzpull.title =
      pullCheck.block === "ok"
        ? `花 ¥${SHIFT_PULL_COST} 打一圈电话：${SHIFT_PULL_MINUTES} 分钟来客 +25%（今天一次；人多也会排更久）`
        : pullCheck.block === "cash"
          ? `现金不够 ¥${SHIFT_PULL_COST}`
          : pullCheck.block === "used"
            ? "今天已经喊过一圈了，明天再说"
            : pullCheck.block === "report"
              ? "打烊单上点「明天继续」之后才能喊"
              : pullCheck.block === "event"
                ? "事件弹窗关掉之后才能喊"
                : pullCheck.block === "away"
                  ? "落场结束之后才能喊"
                  : "现在喊不了";
    const custKey = s.flow.customers.map((c) => `${c.id}${c.status[0]}${c.elapsed}${c.regular ? "R" : ""}${c.tier ?? ""}`).join("|");
    el.custlist.toggleAttribute("data-has-cust", s.flow.customers.length > 0);
    if (custKey !== lastCustKey) {
      lastCustKey = custKey;
      // 顾客行带「钱包」：定价是否偏高必须让玩家看得见，否则涨价像白捡钱
      const tol = priceTolerance(score.total);
      const rows = [...eatingList, ...waitingList].slice(0, 6).map((c) => {
        const arch = ARCHETYPE_BY_ID.get(c.archetypeId);
        const name = arch?.name ?? "顾客";
        const tag = c.status === "eating" ? "吃" : "等";
        const note = arch?.note ?? "";
        // 顾客等级（A8）：钱包这一行必须是**这一档**的钱包，不然「识食的」看着跟路过的
        const tierDef = tierById(c.tier);
        const wallet = arch ? Math.round(arch.budget * tol * tierBudgetPct(tierDef)) : 0;
        const short = arch ? wallet < s.price : false;
        return (
          `<div class="cust t-${tierDef.id}${short ? " short" : ""}" data-uid="${c.id}" title="${tierDef.note}｜点一下听他说句话">` +
          `<span class="tag ${c.status}${c.regular ? " reg" : ""}">${c.regular ? "常" : tag}</span>` +
          `<span class="cn">${name}</span>` +
          `<span class="cw" title="这一位愿意出到多少钱（含味道带来的溢价）">¥${wallet}</span>` +
          `<span class="cd">${short ? "嫌贵" : note}</span>` +
          `<span class="ct">${tierDef.word}</span>` +
          `</div>`
        );
      });
      el.custlist.innerHTML =
        rows.length > 0
          ? rows.join("")
          : `<div class="empty">${s.todayCustomers > 0 ? `今日已接待 ${s.todayCustomers} 位` : "开门后顾客会排到这里"}</div>`;
    }

    el.code.textContent = s.connectCode;
    el.total.textContent = String(score.total);
    el.tasteGrade.textContent = score.grade;
    el.tasteGrade.title = `这一碗的等级：${score.grade}`;
    el.subs.textContent = `汤 ${score.soup} · 粉 ${score.noodle} · 魅 ${score.charm} · 门店 ${score.storeScore}`;
    el.econ.textContent = `售价 ¥${score.price} · 成本 ¥${score.cost.toFixed(1)} · 毛利 ¥${score.margin.toFixed(1)}`;
    if (fzPortrait) {
      // 竖屏一行读完：紧凑排版由界面做，数值一个不改；完整句子仍在 title 里。
      el.subs.textContent = `汤${score.soup} 粉${score.noodle} 魅${score.charm} 店${score.storeScore}`;
      el.econ.textContent = `售价${score.price} 成本${score.cost.toFixed(1)} 毛利${score.margin.toFixed(1)}`;
      el.subs.title = `汤 ${score.soup} · 粉 ${score.noodle} · 魅 ${score.charm} · 门店 ${score.storeScore}`;
    }
    // 三段并行的读法挂在 title 上：浮层不能变胖，但鼠标停一下要能看出卡在哪一段（批次二）
    {
      const sm = stageMinutes(s);
      const slow = slowestStation(s);
      el.econ.title = `一碗 ${(sm.total).toFixed(1)} 分：炒锅 ${sm.wok.toFixed(1)} · 汤锅 ${sm.pot.toFixed(1)} · 粉篓 ${sm.basket.toFixed(1)}｜最慢是${STATION_NAMES[slow.station]}（${slow.minutes.toFixed(1)} 分）`;
  syncChipXp(s);
    }
    /**
     * 四维九档（B1 批次一）：把「味 62 / 粉 55」换成客人会说的话。
     * 只在档位或评语变化时重建 DOM —— 每帧重写 innerHTML 会让悬停提示一直闪。
     */
    const board = tierBoard({ main: s.main ?? "pork", portion: s.portion ?? 2, recipe: s.recipe }, score);
    const boardKey = board.map((r) => `${r.id}${r.tier}`).join("|");
    if (boardKey !== lastTierKey) {
      lastTierKey = boardKey;
      el.tiers.innerHTML = board
        .map(
          (r) =>
            `<div class="trow" title="${r.name}：${r.words}">` +
            `<span class="tdim">${r.name}</span>` +
            `<span class="tcells">${tierCells(r.tier)
              .map((on, i) => `<i class="${on ? "on" : ""}${i === r.tier - 1 ? " top" : ""}"></i>`)
              .join("")}</span>` +
            `<span class="tword">${r.word}</span>` +
            `</div>`,
        )
        .join("");
    }

    // 今天街上的事（批次三）：回南天、赶圩、猪肉起价 —— 只有名字与四个数，点开才说细节
    {
      const mk = marketOf(s);
      /**
       * **第二十一次「键漏字段」（批 BE′）**：这一格原来只按「行情 id + 月 + 日」判要不要重画，
       * 而「明天：X」那半句读的是**对冲／趁势**（`hedgedMarketIds` / `leanedMarketIds`）——
       * 买下「跟监管所报个备」之后，今天那条行情往往没变（本来就不是检查），
       * 于是键也没变，整格不重画，右下角还挂着买之前那句「明天：创城检查」。
       * 探针 `bb_probe` 的 `same_day_no_inspection` / `fifteen_days_clear` 两条红就是它
       * （不是对冲没生效 —— 把对冲撤掉再读，那天真的又变回检查）。
       */
      const hedgeKey = [...hedgedMarketIds(s)].sort().join("+");
      const leanKey = [...leanedMarketIds(s)].sort().join("+");
      const mKey = `${mk ? mk.id : ""}:${s.month}:${s.day}:${hedgeKey}:${leanKey}`;
      if (mKey !== lastMarketKey) {
        lastMarketKey = mKey;
        const mp = mk ? marketPairWords(s) : "";
        const tmr = mk ? tomorrowMarketWords(s) : "";
      el.market.textContent = mk
        ? (mp
            ? `${mk.name} · ${marketWords(mk)}（${mp}）`
            : `${mk.name} · ${marketWords(mk)}`) + (tmr ? ` · ${tmr}` : "")
        : "";
        el.market.title = mk ? `${mk.when}｜${mk.line}${tmr ? `｜${tmr}` : ""}` : "";
        el.market.className = mk ? "mktrow on" : "mktrow";
      }
    }

    const selected = new Set(s.recipe.toppings);
    chipEls.forEach((btn) => btn.classList.toggle("on", selected.has(btn.dataset.top ?? "")));
    topCount.textContent = `${selected.size}/${TOPPINGS.length}`;

    if (s.todayCustomers !== lastToday) {
      lastToday = s.todayCustomers;
      el.today.classList.remove("bump");
      void el.today.offsetWidth;
      el.today.classList.add("bump");
    }

    const pending = s.events.pending;
    const eventKey = pending ? `${pending.id}:${pending.absDay}` : "";
    if (eventKey !== lastEventKey) {
      lastEventKey = eventKey;
      const def = pending ? EVENTS_BY_ID.get(pending.id) : undefined;
      if (!def) {
        evtWrap.hidden = true;
      } else {
        evtTitle.textContent = def.title;
        // 压迫型（每条选项都要掏钱）加个记号，让玩家先有心理准备（批 C″）
        evtTitle.classList.toggle("pressure", isPressureEvent(def));
        evtBody.textContent = def.body;
        evtSrc.textContent = "街上听来的";
        evtSrc.classList.remove("remote");
        // 这一件会引发后续（批 MB21′，解 P912）：把「几天后会有人来」直接写在弹窗里，
        // 玩家才看得见自己约了账；没有后续就整行收掉，不占位置（也不影响老探针量的布局）。
        const fu = def.followUp;
        if (fu) {
          const days = Math.max(1, Math.floor(fu.days));
          const later = EVENTS_BY_ID.get(fu.id);
          evtFu.textContent = `${days} 天后会有人来：${fu.note ?? later?.title ?? "还有下文"}`;
          evtFu.hidden = false;
          evtFu.style.display = "";
        } else {
          evtFu.textContent = "";
          evtFu.hidden = true;
          evtFu.style.display = "none";
        }
        evtChoices.innerHTML = def.choices
          .map(
            (c, i) =>
              `<button type="button" class="evtbtn" data-evt-choice="${i}">` +
              `<b>${c.label}</b><span>${c.summary}</span></button>`,
          )
          .join("");
        evtWrap.hidden = false;
      }
    }

    // 工序：serveCooldown 从满值倒数，正好当一碗的进度条。
    // 前 55% 炒料与煮粉两口锅并行，55%–95% 合煮，95% 之后盛装出餐。
    const bowlSpan = Math.max(0.4, s.flow.serveInterval ?? SERVE_MINUTES * serveMultiplier(s));
    const cool = s.flow.serveCooldown;
    const cooking = cool > 0;
    const progress = cooking ? Math.min(1, Math.max(0, 1 - cool / bowlSpan)) : 0;
    const half = progress >= 0.55;
    const done = progress >= 0.95;
    el.cookSteps.forEach((node, i) => {
      // 批 MB78′：步骤格是 button.cstep（手机可点），状态类接在 cstep 后面，不许把底类冲掉。
      let st = "";
      if (cooking) {
        // 0 炒料 / 1 煮粉：合煮前都亮着，合煮后算完成
        if (i <= 1) st = half ? "done" : "on";
        else if (i === 2) st = done ? "done" : half ? "on" : "";
        else st = done ? "on" : "";
      }
      node.className = st ? `cstep ${st}` : "cstep";
      // 桌面/平板/横屏显示的是非交互的 span 壳：同一状态接在它身上（老写法 class="on"/"done"）。
      const lbl = el.cookLbls[i];
      if (lbl) lbl.className = st;
    });
    el.cookbar.style.width = cooking ? `${Math.round(progress * 100)}%` : "0%";
    const left = Math.max(1, Math.ceil(cool));
    /**
     * 批 F′（试玩 11-22-2109 备注）：左下角原先写死「一碗约 6.0 分钟」，
     * 右侧座位行却随设备变。现在两处同源；而且忙着的时候也带上这个数 ——
     * 开罗的 frenzy 槽一直挂在画面上，玩家随时看得到自己的火候。
     */
    const span = `一碗约 ${bowlSpan.toFixed(1)} 分`;
    const cookSentence = !cooking
      ? `等客落座 · ${span}钟`
      : done
        ? `盛装 · 撒葱花与酸料 · ${s.venue.stoves} 口灶 · ${span}`
        : half
          ? `合煮 · 高汤下锅 · 还要 ${left} 分钟 · ${span}`
          : `炒料 + 煮粉 双锅并行 · 还要 ${left} 分钟 · ${span}`;
    el.cooknow.title = fzPortrait ? cookSentence : "";
    el.cooknow.textContent = !fzPortrait
      ? cookSentence
      : !cooking
        ? `等客 · 约${bowlSpan.toFixed(1)}分/碗`
        : done
          ? `盛装 · ${s.venue.stoves}口灶`
          : half
            ? `合煮 · 还要${left}分`
            : `双锅 · 还要${left}分`;

    const muted = opts.getAudioMuted?.() ?? false;
    el.audio.textContent = muted ? "静音" : "音乐";
    el.audio.classList.toggle("off", muted);

    const speed = opts.getSpeed?.() ?? 4;
    speedEls.forEach((btn) => btn.classList.toggle("on", Number(btn.dataset.speed) === speed));
    // MB106′ P1445：面板只读预览；视图签名没变时模块内部直接 return。
    todayCards.update(s);
  };

  const setEventNarrative = (key: string, narrative: EventNarrative): void => {
    if (key !== lastEventKey) return;
    evtBody.textContent = narrative.body;
    const remote = narrative.source === "remote";
    evtSrc.textContent = remote ? "刚在巷口听人说" : "街上听来的";
    evtSrc.classList.toggle("remote", remote);
  };

  return { render, setEventNarrative, showToast };
}

/**
 * 坏档首屏提示（批 MB48a′，解 P1038）：读档失败时告诉玩家「上次的存档读不进来，原件已留了一份」，
 * 并给一枚「导出这份存档」把原件下回本地。
 *
 * 为什么挂 `host`（main 传 document.body）而不是 #hud：
 * 首屏是「选铺面」那一屏 —— `setup.css` 的 `.setup` z-index 10000，会盖住 #hud 里
 * 一切 `.modal`（z-index 50–96）。这一条恰恰必须开屏第一眼就看得到。
 *
 * 返回摘除函数，探针/测试点完「知道了」好把页面还原。
 */
export function mountBadSaveNotice(
  host: HTMLElement,
  notice: { message: string; raw: string; backupKey: string | null },
  onExport: () => void,
): () => void {
  const wrap = document.createElement("div");
  wrap.className = "badnotice";
  wrap.dataset.badnotice = "1";
  if (notice.backupKey) wrap.dataset.badBackupKey = notice.backupKey;
  wrap.innerHTML =
    '<div class="badbox card" role="alertdialog" aria-modal="true" aria-label="上次的存档读不进来">' +
    '<div class="badttl">上次的存档读不进来</div>' +
    '<p class="badbody" data-badnotice-body></p>' +
    '<div class="badacts">' +
    '<button type="button" class="badbtn" data-badnotice-export>导出这份存档</button>' +
    '<button type="button" class="badbtn" data-badnotice-dismiss>知道了</button>' +
    '</div>' +
    // 批 MB49′（解 P1151）：说清下载到的是什么 —— 上次存档的**原文**，不是能「导入存档」的档
    '<div class="badhint" data-badnotice-hint>下载到的是上次存档的原文（不是能「导入存档」的档）；留在手机里发给开发者查问题用。</div>' +
    '</div>';
  // message 用 textContent 写（不拼 HTML）：它带着玩家原文里的长度，拼字符串会被啃
  const body = wrap.querySelector("[data-badnotice-body]") as HTMLElement;
  body.textContent = notice.message;

  const btns = Array.from(wrap.querySelectorAll<HTMLButtonElement>("button"));
  const first = btns[0] ?? null;
  const last = btns[btns.length - 1] ?? null;
  const remove = (): void => {
    document.removeEventListener("keydown", onKey);
    wrap.remove();
  };
  const onKey = (ev: KeyboardEvent): void => {
    if (ev.key === "Escape") {
      ev.preventDefault();
      remove();
      return;
    }
    if (ev.key !== "Tab" || !first || !last) return;
    const active = document.activeElement;
    if (ev.shiftKey && (active === first || !wrap.contains(active))) {
      ev.preventDefault();
      last.focus();
    } else if (!ev.shiftKey && active === last) {
      ev.preventDefault();
      first.focus();
    }
  };
  wrap.querySelector("[data-badnotice-export]")?.addEventListener("click", () => onExport());
  wrap.querySelector("[data-badnotice-dismiss]")?.addEventListener("click", () => remove());
  document.addEventListener("keydown", onKey);
  host.appendChild(wrap);
  first?.focus();
  return remove;
}
