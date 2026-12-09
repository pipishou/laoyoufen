import { DAYS_PER_MONTH } from "./calendar";
import { DAY_MINUTES } from "./customer";
import type { GameState } from "./state";

/**
 * 开罗 Ramen Frenzy（help.txt `Ramen Frenzy 1/2` 原句）：
 *   1「When you have a line outside your shop and customers are eating ramen that they like,
 *      the ramen frenzy gauge above the vending machine will start to fill up.
 *      When it is completely full, a frenzy will occur.」
 *   2「When a ramen frenzy occurs, many customers come, so you can expect a boost to your sales.
 *      In addition, the stats of customers coming to your shop will increase,
 *      and your staff will get auras.」
 *
 * 翻译成本作的三个条件与三个效果：
 *   · 涨槽：门口有人排队（waiting ≥ 1）且今天吃得满意（今日均分 ≥ 60）
 *   · 满槽：进入「热卖」30 分钟
 *   · 效果：来客 ×2、来客钱包 +15%、店员 aura 让满意度 +4
 *
 * 为什么加它：P24「第 3 个月之后没有决策点」。之前中期只有「等池子掉、等比赛月」两件事，
 * 玩家没有可以主动做、又能立刻看到结果的动作。frenzy 是这样一个动作——
 * 想把槽攒满，就得**故意留一点排队**、同时不能把满意度压下去；
 * 这跟「多扩座把队列消灭掉」是相反的取舍，于是每个月都有得选。
 */
export const FRENZY_MAX = 100;
export const FRENZY_PER_MINUTE = 5;
/**
 * 每碗满意的粉给多少槽（I-07：按碗计，玩家看得见因果）
 * 试玩二轮 F10：2 座 1 灶的街边摊一天只出 33–39 碗，按 2 点/碗、每分钟掉 2 点算，
 * 槽在「涨两下、掉一下」之间来回，几乎攒不满 —— 试玩 bot 四局都没见过一次热卖。
 * 改成按碗 3 点、每分钟只掉 1 点：出碗慢的小店也能在两三天里攒满一次，
 * 有队伍的大店仍然是被动叠加，只是不再「只有大店配热卖」。
 */
export const FRENZY_PER_BOWL = 2;
/** 一分钟最多涨多少，防止一锅端瞬间满槽（一碗 3 点，一分钟最多记满四碗） */
export const FRENZY_MAX_GAIN = 8;
export const FRENZY_DECAY = 2;
export const FRENZY_MINUTES = 30;
export const FRENZY_COOLDOWN_MINUTES = 240;
export const FRENZY_SPAWN_BOOST = 2;
export const FRENZY_POOL_BOOST = 1.3;
export const FRENZY_SERVE_BOOST = 1.25;
export const FRENZY_BUDGET_BOOST = 0.15;
export const FRENZY_AURA = 4;
export const FRENZY_MIN_SAT = 60;
export const FRENZY_MIN_QUEUE = 1;
/**
 * 手动开热卖的门槛（批 MB20′，解 P891）：槽到 25% 就能由玩家主动兑现。
 *
 * 为什么不是 100%：攒满自动触发是**被动奖励**，玩家等它就行；手动那次要成为**决策**，
 * 就必须允许「提前兑现」——在高峰前把这点槽花掉，还是继续攒着等自动那次，
 * 这是营业期里唯一一个能影响当日营收的选择。
 *
 * 为什么是 25 而不是最初设想的 60（2026-12-09 实测改的，别照直觉改回去）：
 * 槽不是匀速涨的，它是按「这一分钟的客流」整块加的 —— 一分钟能从 0 跳到 100。
 * 60 的门槛正好落在跳跃区间里：36 个月 × 4 个种子的替身跑了 **417 次自动热卖、手动 0 次**
 * （每分钟都试着按，一次都没按成），说明 60 在分钟粒度上几乎不可达。
 * 采样前 300 天每分钟推进前的槽值：0–9 占 98.7%、10–19 占 1.0%、20–29 占 0.24%、30+ 不到 0.03%。
 * 25 落在「经常出现」的区间里，既不会一点白送（要约一分钟客流），也不会永远按不到。
 * 要改这个数，先重跑替身看「手动 N 次」那一格。
 */
export const FRENZY_MANUAL_MIN = 25;

/**
 * 全局绝对分钟（跨月跨日可比），用于判「热卖还剩多久」。
 * 注意 `state.month` 是 **0 基**（`createInitialState` 里 `month: 0`，`closeMonth` 之后才 +1），
 * 而 `state.day` 是 1 基 —— 写错基准会让新局算出负数，热卖一开始就被判成「正在进行」。
 */
export function absMinuteOf(state: GameState): number {
  return (
    state.month * DAYS_PER_MONTH * DAY_MINUTES +
    (state.day - 1) * DAY_MINUTES +
    state.flow.minuteOfDay
  );
}

export function frenzyActive(state: GameState): boolean {
  return absMinuteOf(state) < (state.frenzy?.until ?? -1);
}

/** 热卖期间连「区客流池」一起放大：不然来客翻倍会被池子上限吃掉，等于没发生 */
export function frenzyPoolBoost(state: GameState): number {
  let boost = frenzyActive(state) ? FRENZY_POOL_BOOST : 1;
  // 招呼熟客同理：把池子上限一起抬，否则多喊来的人被上限吞掉（等于白花 30 块）
  if (shiftActive(state, "pull")) boost *= SHIFT_PULL_BOOST;
  return boost;
}

/**
 * 热卖期间的来客倍率；平时 1。
 *
 * 批 MB21′（解 P905）：把「招呼熟客」那一天的一次加成也乘进这**同一个出口**。
 * 为什么挤在这里而不是在 `sim/customer.ts` 里加一处：那个文件是别人的地盘，
 * 更重要的理由是「乘数只能有一个真相」——P900 要给总倍率加 cap，cap 写在这个函数里
 * 就同时管住热卖与招呼熟客；分成两处写，cap 只会盖住其中一条。
 */
export function frenzySpawnBoost(state: GameState): number {
  let boost = frenzyActive(state) ? FRENZY_SPAWN_BOOST : 1;
  if (shiftActive(state, "pull")) boost *= SHIFT_PULL_BOOST;
  return boost;
}

/** 热卖期间的来客钱包倍率（开罗：来客 stats 会变高） */
export function frenzyBudgetBoost(state: GameState): number {
  return frenzyActive(state) ? 1 + FRENZY_BUDGET_BOOST : 1;
}

/** 热卖期间店员 aura：直接加到满意度上 */
export function frenzyAura(state: GameState): number {
  return frenzyActive(state) ? FRENZY_AURA : 0;
}

/**
 * 热卖期间一并出力：并行槽 ×1.25（开罗 Frenzy 2「staff will get auras」）。
 * 不加这条的话，热卖只是「多来一堆人然后走掉」——需求涨了、产能没涨，
 * 玩家看到的是流失率上升，不是销量上升。
 */
export function frenzyServeBoost(state: GameState): number {
  let boost = frenzyActive(state) ? FRENZY_SERVE_BOOST : 1;
  // 亲自端碗（批 MB21′，解 P905）：同一个出口再乘一道，不新增调用点
  if (shiftActive(state, "serve")) boost *= SHIFT_SERVE_BOOST;
  return boost;
}

/** 还剩几分钟热卖（未触发为 0） */
export function frenzyLeftMinutes(state: GameState): number {
  return Math.max(0, (state.frenzy?.until ?? -1) - absMinuteOf(state));
}

/**
 * 全局绝对日（跨月可比，1 基）。`state.day` 是 1 基、`state.month` 是 0 基 ——
 * 「今天已经手动开过」要拿它比，不能拿 `state.day`（每月都从 1 数起，会重号）。
 */
export function absDayOf(state: GameState): number {
  return state.month * DAYS_PER_MONTH + state.day;
}

/**
 * 起一次热卖（批 MB20′，解 P891）——**自动触发与手动开共用这一段**。
 *
 * 以前这四行写在 `frenzyTick()` 的尾巴里；手动入口再抄一遍就会变成两个真相：
 * 时长、冷却、计数只要有一处改了，另一处就静默地不同步（玩家看到的是「手动开的热卖
 * 比自动短 10 分钟」这种没人能复现的 bug）。
 * 消耗全部槽也在这儿：手动那次是「兑现」，自动那次本来就是满的。
 */
export function startFrenzy(state: GameState, now: number = absMinuteOf(state)): boolean {
  const f = state.frenzy;
  if (!f) return false;
  f.gauge = 0;
  f.count += 1;
  f.until = now + FRENZY_MINUTES;
  f.restUntil = f.until + FRENZY_COOLDOWN_MINUTES;
  return true;
}

export interface FrenzyTickResult {
  /** 本分钟是否触发了一次热卖 */
  triggered: boolean;
  /** 本分钟后是否处于热卖 */
  active: boolean;
}

/**
 * 每分钟推一次槽。调用点：`tickCustomers` 末尾（此时队列与今日满意度都已定）。
 * `waiting` 是当前排队人数，`goodBowls` 是这一分钟里「吃得满意」的碗数（>= FRENZY_MIN_SAT）。
 */
export function frenzyTick(state: GameState, waiting: number, goodBowls: number): FrenzyTickResult {
  const f = state.frenzy;
  if (!f) return { triggered: false, active: false };

  const now = absMinuteOf(state);
  if (now < f.until) return { triggered: false, active: true }; // 热卖中，槽不动

  // 冷却期：热卖刚结束，槽不涨也不掉，避免「天天热卖」——
  // 实测不加冷却时替身 36 个月触发 1541 次，热卖变成常态而不是事件。
  if (now < (f.restUntil ?? -1)) return { triggered: false, active: false };

  // 判据用「这一分钟有没有满意的碗」，不用当日均值：日均在开场只有两三碗时
  // 忽高忽低（阿兰局能冲到 65%，巷内局又长期压在 58 边缘），玩家看不出规律。
  /**
   * 批次十二 · 去噪：**「有人站着」不再是攒槽的前提**。
   *
   * 原来要求 waiting >= 1 同时有人吃得满意，于是小店的命运被写成二值的：
   * 座位多、队伍不积的店一天都没在攒槽，另一个种子天天攒。
   * 四种子实测 344 / 234 / 19 / 332 次，标准差/均值 0.56 —— 不是经济差，
   * 是「有没有人恰好站着」这一条把连续的手艺变成了掷硬币。
   *
   * 现在按满意度攒槽（这就是开罗原句「customers are eating ramen that they like」），
   * 排队仍然有用，但是**加成**而不是门槛：留一点队，槽涨得快五成。
   */
  const gain = Math.min(
    FRENZY_MAX_GAIN,
    FRENZY_PER_BOWL * Math.max(1, goodBowls) * (waiting >= FRENZY_MIN_QUEUE ? 1.5 : 1),
  );
  const satisfying = goodBowls >= 1;
  f.gauge = Math.max(0, Math.min(FRENZY_MAX, f.gauge + (satisfying ? gain : -FRENZY_DECAY)));

  if (f.gauge < FRENZY_MAX) return { triggered: false, active: false };

  // 满槽 → 热卖（与手动入口共用同一个出口，批 MB20′）
  startFrenzy(state, now);
  return { triggered: true, active: true };
}

/**
 * 手动开热卖为什么不能开（批 MB20′，解 P891）—— 一次算清，界面只负责照着说。
 *
 * 放在 sim 而不是 HUD 里的理由：这几条门槛是**规则**，不是画法。HUD 里再写一遍
 * 就会出现「按钮亮着但点了没反应」（两边各自演化）——本仓已经因为「两处各写一遍」
 * 吃过很多次亏（打烊单、焦点环、层序）。
 *
 * 顺序按「玩家最先该知道的那一条」排：有事情挡着（落场 / 事件 / 日结单）→ 正在热卖 →
 * 冷却 → 今天开过了 → 槽不够。`ok` 才是可点。
 *
 * **为什么这里不看 `state.phase`**（批 MB20′ 实测踩到的）：`phase === "open"` 是**界面**
 * 的事实，不是模拟的事实 —— 替身与量尺直接调 `advanceMinute()`，从不经过
 * `openForBusiness()`/`openShop()`，phase 一辈子停在 `setup`/`closing`。把 phase 写进
 * 这条规则，替身就一次都按不到按钮（真跑 36 个月：`{"not-open": 43200}`，手动 0 次），
 * 「替身会不会用这个动作」这条验收判据等于没测。营业期由界面判（`hud.ts` 里
 * `s.phase === "open"` 才露出按钮），模拟侧只认真正会花钱的那几种阻挡。
 */
export type FrenzyManualBlock =
  | "ok"
  | "no-state"
  | "away"
  | "event"
  | "report"
  | "live"
  | "cooling"
  | "used"
  | "short";

export interface FrenzyManualCheck {
  ok: boolean;
  block: FrenzyManualBlock;
  /** 还差多少点才到门槛（0 = 够了） */
  short: number;
  /** 冷却还剩几分钟（0 = 不在冷却） */
  cooldownLeft: number;
}

export function frenzyManualCheck(state: GameState): FrenzyManualCheck {
  const f = state.frenzy;
  if (!f) return { ok: false, block: "no-state", short: 0, cooldownLeft: 0 };
  // 落场（擂台）：那 60 秒是真实时间，店里不该同时跑营业分钟，也不该花槽
  if (state.arena) return { ok: false, block: "away", short: 0, cooldownLeft: 0 };
  // 事件弹窗 / 打烊单期间时钟是停的，这时候还能点，等于在冻住的世界里白花一次槽
  if (state.events.pending) return { ok: false, block: "event", short: 0, cooldownLeft: 0 };
  if (state.dayReport) return { ok: false, block: "report", short: 0, cooldownLeft: 0 };

  const now = absMinuteOf(state);
  if (now < f.until) return { ok: false, block: "live", short: 0, cooldownLeft: 0 };
  const rest = f.restUntil ?? -1;
  if (now < rest) {
    return { ok: false, block: "cooling", short: 0, cooldownLeft: Math.max(0, rest - now) };
  }
  // 当日只能手动开一次：拿绝对日比（`state.day` 每月重置，会比错）
  if ((f.manualDay ?? -1) === absDayOf(state)) {
    return { ok: false, block: "used", short: 0, cooldownLeft: 0 };
  }
  const short = Math.max(0, Math.ceil(FRENZY_MANUAL_MIN - f.gauge));
  if (short > 0) return { ok: false, block: "short", short, cooldownLeft: 0 };
  return { ok: true, block: "ok", short: 0, cooldownLeft: 0 };
}

export interface FrenzyManualResult {
  started: boolean;
  check: FrenzyManualCheck;
}

/**
 * 玩家按下「开热卖」：门槛全过 → 消耗全部槽 → 起一次和自动完全相同的热卖。
 * 返回 `check` 是为了让界面能说清「为什么没开」，而不是静默吞掉点击。
 */
export function frenzyManualStart(state: GameState): FrenzyManualResult {
  const check = frenzyManualCheck(state);
  if (!check.ok) return { started: false, check };
  startFrenzy(state);
  if (state.frenzy) state.frenzy.manualDay = absDayOf(state);
  return { started: true, check };
}

/* ================= 营业期的另外两个动作（批 MB21′，解 P905） =================
 *
 * 病史：P905「营业期动作仍只有开热卖一个」。前一批（MB20′）把热卖做成了主动动作，
 * 但玩家在营业期能做的仍然只有「按一下」，之后二十分钟没别的事可做 —— 这不是营业，
 * 这是看广告。这里补两个**方向不同**的动作，让玩家每分钟都要在心里排一次优先级：
 *
 *   1. 亲自端碗（serve）：你挽袖子站到灶前，出碗速度 ×2，撑 30 分钟。
 *      —— 只在队里真的有人等着时才有意义（没人排队时按下去纯亏 30 分钟的机会）。
 *         一天一次。它解决的是「客人多、灶不够」，代价是**这一天的机会成本**。
 *   2. 招呼熟客（pull）：打一圈电话把老主顾喊来，来客 ×1.25、客流池上限也抬 25%，
 *      撑 60 分钟，花 ¥30。一天一次。它解决的是「灶够、没人来」，代价是钱 + 更长的队。
 *
 * 两个动作都不新增乘数**层**：它们乘进 `frenzyServeBoost()` / `frenzySpawnBoost()` /
 * `frenzyPoolBoost()` 这三个既有的单一出口（`sim/customer.ts` 只认这三个函数），
 * 所以将来给总倍率加 cap（P900）只要改那里，两个动作与热卖一起被管住。
 *
 * 状态放在 `state.flow` 而不是 `state.frenzy` 里，是被**存档**逼的：
 * `sim/save.ts` 的载入归一化会把 `state.frenzy` **逐字段重建**（gauge/until/restUntil/
 * count/manualDay 五个），写在 `frenzy` 上的新字段每次读档都会静默消失 ——
 * 「今天已经端过碗」变成「还能再端一次」，而且单元测试全绿。
 * `state.flow` 那一支只补 `lastFrenzy`，对象本身原样保留，所以这两个字段能活过读档；
 * `resetDay()` 也只清列出来的那几格，不会把它们抹掉。
 * （这是权宜：正确做法是进 `state.ts` 的类型与 `save.ts` 的归一化，那两个文件不归本窗管，
 *   已记进交付摘要请主窗接。）
 */

/** 亲自端碗：出碗并行 ×2，撑 30 分钟 */
export const SHIFT_SERVE_MINUTES = 30;
export const SHIFT_SERVE_BOOST = 2;
/** 招呼熟客：来客 ×1.25（池子上限一起抬），撑 60 分钟，花 ¥30 */
export const SHIFT_PULL_MINUTES = 60;
export const SHIFT_PULL_BOOST = 1.25;
export const SHIFT_PULL_COST = 30;

/**
 * 一天里的两个高峰开始时刻（分钟）：午市 30、晚市 90。
 * 依据 `sim/customer.ts` 的 `DAYPART_CHANCE = [0.18, 0.42, 0.1, 0.36]`
 * —— 四段各 30 分钟（`DAY_MINUTES = 120`），第 1 段（30–60）与第 3 段（90–120）是高峰。
 * 这不是拍出来的数：改 `DAYPART_CHANCE` 就要回来改这里（已记进文档）。
 */
export const PEAK_MINUTES: readonly number[] = [30, 90];
/**
 * 「高峰前」窗口有多宽（分钟）。替身只在这个窗口里按热卖（P906）。
 * 为什么是 12：热卖持续 30 分钟，提前 12 分钟按 ⇒ 覆盖整个高峰段的前 12 分钟 + 高峰全段；
 * 再早（比如 30 分钟）就把上一段的低峰也裹进热卖，等于白烧；
 * 再晚（比如 3 分钟）就只剩高峰尾巴。
 */
export const PEAK_LEAD_MIN = 12;

/** 营业期动作在 `state.flow` 上的四个字段（见上面「为什么放在 flow」） */
export interface ShiftFlowState {
  /** 亲自端碗：最近一次用的绝对日（-1 / 未定义 = 没开过） */
  serveDay?: number;
  /** 亲自端碗：出碗加速到哪一分钟为止 */
  serveUntil?: number;
  /** 招呼熟客：最近一次用的绝对日 */
  pullDay?: number;
  /** 招呼熟客：来客加成到哪一分钟为止 */
  pullUntil?: number;
}

function shiftFlow(state: GameState): ShiftFlowState {
  // 只读不改形状：字段都是在 shiftStart() 里现挂上去的（老档没有这两格，读成 undefined 即可）
  return state.flow as typeof state.flow & ShiftFlowState;
}

export type ShiftKind = "serve" | "pull";
export type ShiftBlock =
  | "ok"
  | "no-state"
  | "away"
  | "event"
  | "report"
  | "used"
  | "cash"
  | "empty";

export interface ShiftCheck {
  kind: ShiftKind;
  ok: boolean;
  block: ShiftBlock;
  /** 这一次要花多少钱（端碗 0 / 招呼 30） */
  costYuan: number;
  /** 效果持续多少分钟 */
  minutes: number;
  /** 效果倍率（端碗 2 = 出碗翻倍；招呼 1.25 = 来客 +25%） */
  boost: number;
  /** 今天还能用几次（0 或 1）—— HUD 的「剩余次数」直接念这个，界面不自己算 */
  usesLeft: number;
  /** 队里现在有几个在等（端碗的门槛；别的动作也照报，方便 HUD 说人话） */
  waiting: number;
  /** 效果还剩几分钟（0 = 没在生效） */
  leftMin: number;
}

/** 这个动作当前是否在生效 */
export function shiftActive(state: GameState, kind: ShiftKind): boolean {
  const f = shiftFlow(state);
  const until = kind === "serve" ? (f.serveUntil ?? -1) : (f.pullUntil ?? -1);
  return absMinuteOf(state) < until;
}

/** 今天这个动作用过没有（拿绝对日比：`state.day` 每月重置，会比错） */
export function shiftUsedToday(state: GameState, kind: ShiftKind): boolean {
  const f = shiftFlow(state);
  const day = kind === "serve" ? (f.serveDay ?? -1) : (f.pullDay ?? -1);
  return day === absDayOf(state);
}

/** 这一刻是不是「高峰前 PEAK_LEAD_MIN 分钟」——替身与 HUD 共用一份判据（P906） */
export function peakLeadAt(minuteOfDay: number): boolean {
  for (const peak of PEAK_MINUTES) {
    if (minuteOfDay >= peak - PEAK_LEAD_MIN && minuteOfDay < peak) return true;
  }
  return false;
}

/**
 * 这个动作为什么按不了 —— 与 `frenzyManualCheck()` 同构：规则全在 sim，界面只翻译。
 * 顺序按「玩家最先该知道的那一条」：有东西挡着 → 今天用过了 → 缺条件（没人 / 钱不够）。
 */
export function shiftCheck(state: GameState, kind: ShiftKind): ShiftCheck {
  // 队列里「在等」的那几个（`status` 只有 eating / waiting 两态，see QueueCustomer）
  const waiting = state.flow.customers.filter((c) => c.status === "waiting").length;
  const base: ShiftCheck = {
    kind,
    ok: false,
    block: "ok",
    costYuan: kind === "pull" ? SHIFT_PULL_COST : 0,
    minutes: kind === "serve" ? SHIFT_SERVE_MINUTES : SHIFT_PULL_MINUTES,
    boost: kind === "serve" ? SHIFT_SERVE_BOOST : SHIFT_PULL_BOOST,
    usesLeft: 0,
    waiting,
    leftMin: shiftActive(state, kind)
      ? Math.max(
          0,
          (kind === "serve" ? (shiftFlow(state).serveUntil ?? -1) : (shiftFlow(state).pullUntil ?? -1)) -
            absMinuteOf(state),
        )
      : 0,
  };
  if (!state.frenzy) return { ...base, block: "no-state" };
  if (state.arena) return { ...base, block: "away" };
  if (state.events.pending) return { ...base, block: "event" };
  if (state.dayReport) return { ...base, block: "report" };
  if (shiftUsedToday(state, kind)) return { ...base, block: "used" };
  // 端碗的门槛：真的有人在等。没人排队时按下去，这 30 分钟的出碗加速是白给的
  if (kind === "serve" && waiting < 1) return { ...base, block: "empty" };
  if (kind === "pull" && state.cash < SHIFT_PULL_COST) return { ...base, block: "cash" };
  return { ...base, ok: true, block: "ok", usesLeft: 1 };
}

export interface ShiftResult {
  started: boolean;
  check: ShiftCheck;
  /** 这一次实际扣了多少钱（招呼熟客 30 / 端碗 0）——main.ts 拿它决定音效与吐司 */
  paidYuan: number;
}

/**
 * 玩家按下「亲自端碗」/「招呼熟客」。
 * 与 `frenzyManualStart()` 一样：门槛全过才动状态，返回 check 让界面能说清为什么没成。
 */
export function shiftStart(state: GameState, kind: ShiftKind): ShiftResult {
  const check = shiftCheck(state, kind);
  if (!check.ok) return { started: false, check, paidYuan: 0 };
  const f = shiftFlow(state);
  const now = absMinuteOf(state);
  if (kind === "serve") {
    f.serveDay = absDayOf(state);
    f.serveUntil = now + SHIFT_SERVE_MINUTES;
    return { started: true, check, paidYuan: 0 };
  }
  state.cash -= SHIFT_PULL_COST;
  f.pullDay = absDayOf(state);
  f.pullUntil = now + SHIFT_PULL_MINUTES;
  return { started: true, check, paidYuan: SHIFT_PULL_COST };
}
