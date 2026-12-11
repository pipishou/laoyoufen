/**
 * 打烊单底部那行日注（批 FA′ 从 `hud.ts` 里拆出来的）。
 *
 * 为什么单独一个文件：这几句话是**数值的翻译**，每一条都对应 `lostQueue / lostPrice / lostWait`
 * 里的一个真计数；放在 `hud.ts` 里要验它就得起浏览器，拆出来就能在 node 里钉住。
 * `hud.ts` 只负责把 `DayRecord` 递进来。
 *
 * 批 FA′ 加的一件事：**行情日要自己说出原因**。
 * 量尺（120 个玩家，第一天）显示赶圩这类「进店加成」的日子，2 座档流失 35.0%、平静日 26.3% ——
 * 玩家看到「走了 20 位」却看不到「因为我挂的是赶圩日、人一下涌进来接不住」，
 * 于是把行情读成惩罚。这里把行情名补在原因后面，后半句给的是**能做的动作**。
 */
import { ARCHETYPE_BY_ID } from "../data/customers";
import { EVENTS_BY_ID } from "../data/events";
import { demandBlockedWords, stoveNotBindingWords } from "../data/bottleneck-words";
import { EXPANSION_ORDER } from "../data/expansion";
import { MARKET_BY_ID, type MarketDef } from "../data/market";
import { PERSON_FALLBACK, personWords } from "../data/people";
import { capacityGain, capacityOf } from "../sim/bottleneck";
import { dayIndex, dayParts } from "../sim/calendar";
import { EVENT_QUEUE_LIMIT } from "../sim/events";
import { frenzyActive } from "../sim/frenzy";
import { newsDemandMult } from "../sim/news";
import { expansionLevel, nextBuyableExpansion } from "../sim/expansion";
import type { DayRecord, GameState } from "../sim/state";

/** 日结里能用来解释客流的那部分行情（只有它会影响「来多少人」） */
export interface DayMarketHint {
  name: string;
  attractPct: number;
}

/**
 * 从当天挂的行情里取出「能不能解释客流」。
 *
 * 只认 `attractPct`：猪肉起价、气价上调这类只管钱袋子的行情，**不解释人来不来**，
 * 硬写进日结会变成瞎归因。行情不在表里（老存档、改过表）就当没有。
 *
 * 要看两条的理由：行情是配对的（`gasUp` 配 `marketRush`、`roadWork` 配 `schoolOpen`），
 * 气价上调那天真正把街面变热闹的是配过来的赶圩 —— 只看主行情就会在「人明明变多」的那天闭嘴。
 * 两条都影响客流时取影响大的那条，一条名字就够，句子要塞进打烊单。
 */
export function marketHintOf(marketId?: string | null, pairId?: string | null): DayMarketHint | null {
  const pick = (id?: string | null): DayMarketHint | null => {
    if (!id) return null;
    const def: MarketDef | undefined = MARKET_BY_ID.get(id);
    if (!def) return null;
    const attractPct = def.effect.attractPct ?? 0;
    if (attractPct === 0) return null;
    return { name: def.name, attractPct };
  };
  const self = pick(marketId);
  const pair = pick(pairId);
  if (self && pair) return Math.abs(self.attractPct) >= Math.abs(pair.attractPct) ? self : pair;
  return self ?? pair;
}

/** 原因后面那句行情注（没有行情、或这条行情不影响客流，返回空串） */
function marketClause(hint: DayMarketHint | null): string {
  if (!hint) return "";
  if (hint.attractPct > 0) {
    return ` —— 今天${hint.name}，来的人比平时多；想全接住得加座或加灶。`;
  }
  return ` —— 今天${hint.name}，街上本来就冷清。`;
}

/**
 * 打烊单能点名的「不用段位、只要钱」的那一档扩建（批 NA′，解 P722）。
 *
 * 为什么打烊单要说这句：批 P648 的决策地图把「段 0–8 没有第二条产能通道」这个前提量掉了 ——
 * `hall`（¥12,000 / +2 座）与 `kitchen`（¥35,000 / +2 座 +1 灶）`minGrade` 都是 0，
 * 开局现金就够第一档。可是那句话只写在文档和探针里，玩家在屏幕上看到的是
 * 「走了 20 位：18 位是门口站满了没进来」，然后**没有任何下一步**。
 *
 * 开罗的产能就是这个形状（取证 `storeequip.txt`：柜台位 4-Spot 免费 / 6-Spot ¥700 /
 * 8-Spot ¥1,750 / 12-Spot ¥7,800）—— 店大不大看钱，不看排名。
 */
export interface DayExpandHint {
  name: string;
  costYuan: number;
  seats: number;
  stoves: number;
  /** 这一档要不要段位；批 OA′（解 P723 / P725）：要段位的档在段位够了以后也要能点名 */
  gradeFree: boolean;
  minGrade: number;
  /** 当日现金 —— 用来把「¥12,000 就能动工」换成「还差 ¥9,000」（批 OA′，解 P724） */
  cashYuan: number;
  /**
   * 这是第几步（1 起）与一共几步 —— 批 OA2′（解 P727）。
   *
   * 为什么不写「还剩几档」而写「第 2/4 步」：阶梯页本身就是四行，玩家一眼能对上；
   * 「还剩两档」这种话要先知道总数才懂。开罗 `rank.txt` 的 17 条奖励里
   * `Ramen Hall Expansion` 出现 7 次 —— 进度感靠**反复小步给**，靠的正是「还差几步」看得见。
   */
  step: number;
  steps: number;
}

/**
 * 从状态里取那一档（买不起也照样点名 —— 那是目标价，不是判决）；没有可买的返回 null。
 *
 * 批 OA′（解 P723）：判据从「免段位」放宽成「段位已经够」。
 * 后巷要第 3 段、二楼要第 6 段 —— 到了那一段还不提，玩家会以为扩建到此为止；
 * 段位不够时仍然闭嘴（说一句当下做不到的话比不说更糟）。
 */
export function expandHintOf(state: GameState): DayExpandHint | null {
  const def = nextBuyableExpansion(state);
  if (!def) return null;
  return {
    name: def.name,
    costYuan: def.costYuan,
    seats: def.seats,
    stoves: def.stoves,
    gradeFree: def.minGrade === 0,
    minGrade: def.minGrade,
    cashYuan: state.cash,
    step: expansionLevel(state) + 1,
    steps: EXPANSION_ORDER.length,
  };
}

/** 门口站满之后那句「下一步」（没有可买的档、或主因不是队满时，返回空串） */
function expandClause(expand: DayExpandHint | null): string {
  if (!expand) return "";
  const gain = expand.stoves > 0 ? `座位 +${expand.seats}、灶位 +${expand.stoves}` : `座位 +${expand.seats}`;
  const price = `¥${expand.costYuan.toLocaleString("zh-CN")}`;
  // 批 OA′（解 P725）：四档语气统一成肯定式 ——「随时能买」/「第 N 段解锁、你已经够段位」，
  // 不再出现「不用段位」这种否定式。
  const gate = expand.gradeFree ? "随时能买" : `第 ${expand.minGrade} 段解锁、你已经够段位`;
  // 批 OA′（解 P724）：钱不够时说「还差多少」，别在现金 ¥3,000 时念「¥12,000 就能动工」——
  // 那不是报价，是催。
  const money =
    expand.cashYuan >= expand.costYuan
      ? `${price} 就能动工`
      : `要 ${price}，还差 ¥${Math.ceil(expand.costYuan - expand.cashYuan).toLocaleString("zh-CN")}`;
  return ` 店铺页的「${expand.name}」${gate}，${money} —— ${gain}（第 ${expand.step}/${expand.steps} 步）。`;
}

/**
 * 「等不及」那一支能说的事实（批 OA2′，解 P730）。
 *
 * **量出来的前提**（`zz-oa2.test.ts`，收尾已删；数字抄在文档 §二）：
 * 2 / 6 / 10 座三种店跑了 216 天，「流失 > 三成」的 142 天里 **wait 当主因 0 天**；
 * 那时的 `capacityOf().tight` 分布是 `{"seats": 120, "demand": 22}`，灶那道闸一天能出 **360 碗**，
 * 而 2 座只坐得下 **33 碗** —— 劝人「加灶」是骗钱（P730 原话是「该说加灶」，量完发现方向反了）。
 * 座位加到 24 / 30 / 40 座（96 天）流失干脆全在 30% 以下，wait 依旧没当过主因。
 *
 * 所以判据改成：**只有 `capacityGain().stove >= 1`（升一档真能多卖一碗）时才提灶**，
 * 否则就说清「卡的不是灶，是座位翻不过来」—— 这句话模型算得出，玩家也做得到。
 * 开罗的口径同向：`help.txt` 说店员「煮技」决定一次能下几碗、「服务」决定一次能端几碗，
 * 香り只管排队时间 —— 三件事分开说，不混成一句「升级灶」。
 */
export interface DayWaitHint {
  /** 灶那道闸一天能出多少碗 */
  stoveCeil: number;
  /** 座位翻台一天能接多少碗 */
  seatCeil: number;
  /** 再添一张凳一天能多卖几碗（`capacityGain().seat(1)`，取整前的原值） */
  seatGain: number;
  /** 今天是不是「抬哪一件都卖不动」（`capacityGain().demandBlocked`） */
  demandBlocked: boolean;
  /**
   * 今天出餐能力顶到多少碗（`capacityOf().total`）—— 批 MB21′（解 P896）。
   *
   * 为什么要它：热卖与街坊报同时把门口的人推多时，产能没变、多来的全变成流失，
   * 玩家只看到「今天更热闹、钱反而更少」，界面上找不到原因。这一行把天花板与卡口说出来。
   * 老测试只传前四个字段，所以这一组是**可选**的：没有读数就不说 —— 宁可不说，也不说错。
   */
  total?: number;
  /** 卡在哪道闸（`capacityOf().tight`） */
  tight?: "stove" | "seats" | "cap" | "demand";
  /** 今天把门口的人推多了的那几件事，如「热卖」「街坊报」（都没有就是空串） */
  boost?: string;
  /**
   * 约好的账（批 MB23′，解 P933）。
   *
   * 为什么搭在这张读数上、而不是给 dayNoteOf 加第五个参数：`hud.ts` 的唯一调用点
   * `dayNoteOf(rep, score.margin, undefined, expandHintOf(s), waitHintOf(s))` 在本批是禁区，
   * 而 waitHintOf 是它唯一无条件传进来的、拿得到 state 的读数。队列在这里只读：
   * 不改语义、不加存档字段、不动经济。
   */
  book?: DayBookEntry[];
  /**
   * 账本里记着「让位」的那些天（绝对日）—— 批 MB24′，解 P960。
   *
   * 为什么传日子而不是直接传一句「今天让位了」：打烊时 `state.month/day` 已经翻到
   * 第二天（见 `DayRecord.marketId` 的注释），要判「是不是当天」只能用 rep 的那一天。
   * 这里只把日志里出现过的日子交出去，判定留在 `yieldClause`，与「约好的账」同一口径。
   */
  yieldDays?: number[];
}

/**
 * 「等不及」那一支要用的读数（批 P732 改过一轮）。
 *
 * **为什么不再给「升猛火灶」这个动作**（P732 的量尺，数字抄在文档 §二）：
 * 终局矩阵 24 格（总闸 200/400/700/900 × 座 15/20/22/24/26/30）实测 ——
 * 灶增益要到 **座 24 + 总闸 400** 才开始 ≥ 1（32.7 碗），可那时 `capacityOf().tight`
 * **依旧是 `demand`**：来客天花板 59–90 碗压在上面，升灶多出来的 33 碗**一碗也卖不出去**。
 * 也就是说 `capacityGain().stove >= 1` 与「今天真能多卖」从来不同时成立 —— 上一批
 * 那句「今天卡在灶上，一天能多卖约 N 碗」是一句**算得出来但卖不出来**的话（同 P444）。
 *
 * 所以这一支改成三档，全部由模型算：
 * ① 添一张凳真能多卖 ⇒ 说「加座比加灶管用」+ 下一步扩建；
 * ② 添什么都不多卖（`demandBlocked`）⇒ 直说「街上今晚就这么些人」；
 * ③ 都不成立 ⇒ 不给动作（退回批 FA′ 的原句，宁可不说，也不说一句做不到的话）。
 */
export function waitHintOf(state: GameState): DayWaitHint {
  const cap = capacityOf(state);
  const gain = capacityGain(state);
  /**
   * 门口被推多了的那几件事（批 MB21′ / P896）。
   *
   * 只认「真在拉客流」的两个：热卖（`frenzySpawnBoost` > 1 ⇔ `frenzyActive`）
   * 与街坊报（`newsDemandMult` ≠ 1）。行情、街面、家当这些**都不写进这一句** ——
   * 它们每天都在、写进去等于每天都有一句废话。
   */
  const boost = [
    frenzyActive(state) ? "热卖" : "",
    newsDemandMult(state) > 1.001 ? "街坊报" : "",
  ]
    .filter(Boolean)
    .join("和");
  return {
    stoveCeil: Math.round(cap.stove),
    seatCeil: Math.round(cap.seats),
    seatGain: gain.seat(1),
    demandBlocked: gain.demandBlocked,
    total: Math.round(cap.total),
    tight: cap.tight,
    boost,
    book: bookHintOf(state),
    yieldDays: yieldDaysOf(state),
  };
}

/**
 * 打烊单「约好的账」里的一条（批 MB23′，解 P933）。
 *
 * 队列存的是 `{ day, id, note? }`（绝对日）；这里把 id 翻成人话标题，
 * 只留打烊单要的两格 —— 日子与谁要来。
 */
export interface DayBookEntry {
  /** 约好的那天（绝对日，与 state.events.queue 同口径、0 起） */
  day: number;
  /** 谁要来：后续事件的标题（查不到表时退回排期时记的那句 note） */
  who: string;
  /**
   * 这条是不是已经弹成当前事件（`pending` 正指着它）—— 批 MB24′，解 P955。
   *
   * 只在**是**的时候写这一格：老测试用 `{ day, who }` 造读数，
   * 多一个恒为 false 的字段会让它们逐字比对失败。
   */
  fired?: boolean;
}

/**
 * 「约好的账」：队列里排好期、还没弹的后续事件（批 MB23′，解 P933）。
 *
 * 病根：批 MB21′ 把「留了后续」做出来了，可它只在到期那天的弹窗里露一次脸 ——
 * 弹窗一关，三天里没有任何地方能看到「我约了谁、哪天来」。到期人来了，玩家
 * 已经忘了这是自己约的。打烊单是每天必看的一屏，把队列摊在这里，约定才有着落。
 *
 * 这里**不过滤也不排序**：过滤要按「今天」算，而打烊时 `state.day` 已经翻到第二天
 * （见 `DayRecord.marketId` 的注释），只有 `DayRecord` 的 month/day 是刚过完的那天。
 * 所以交给 `bookClause` 用 rep 算，免得两处各算一个「今天」。
 */
export function bookHintOf(state: GameState): DayBookEntry[] {
  const pendingId = state.events.pending?.id;
  return state.events.queue.map((q) => {
    const row: DayBookEntry = {
      day: q.day,
      // 批 MB26′（解 P980）：标题 → note → id 三级；最后一级交给称呼表翻成人话，
      // 表里没有就说「一位熟客」—— 今天这里写的是「有人要来」，id 会被原样印给玩家。
      who: personWords(EVENTS_BY_ID.get(q.id)?.title ?? q.note ?? q.id),
    };
    // 「到期未处理」要能分清「还没弹」与「正弹着」：pending 指着的那条不算没来。
    // 打烊单上看不到这一种（弹窗开着时时钟停着，走不到打烊），但单测与别的界面会。
    if (pendingId && q.id === pendingId) row.fired = true;
    return row;
  });
}

/** 等不及那句话后面跟的动作（没有读数时返回空串，退回批 FA′ 的原句） */
function waitClause(expand: DayExpandHint | null, wait: DayWaitHint | null): string {
  if (!wait) return "";
  if (wait.seatGain >= 1) {
    // 骨架取自唯一出处（批 MB3′ / P733 / P737）：`night` 语体只有字、没有数字，
    // 两个读数由这里从 `capacityOf()` 算好再拼 —— 文案不产数字。
    return (
      ` ${stoveNotBindingWords("night")}（灶一天能出 ${wait.stoveCeil} 碗，座位只坐得下 ${wait.seatCeil} 碗）。` +
      `${expandClause(expand)}`
    );
  }
  if (wait.demandBlocked) {
    return ` ${demandBlockedWords("night")}，添什么都不多卖。`;
  }
  return "";
}

/**
 * 打烊单底部那行日注。
 *
 * 试玩 11-21 第 1 条：四天三家读到的都是同一句「多半是嫌贵或者等太久」——
 * 一句哪边都不得罪的话，等于没说。按 `lostQueue / lostPrice / lostWait` 里的主因分流，
 * 玩家当天就能对上「原来他们是这样走的」。
 *
 * 判据（`tools/gate/fa_probe.py` 与 `dayNote.test.ts`）：
 * - 没有行情时，四句话与批 FA′ 之前**逐字相同**（老存档、平静日照旧）；
 * - 有「进店加成」的行情、且流失超三成时，句子里必须有这条行情的名字；
 * - 只有钱袋子效果的行情，不进这个句子。
 */
/**
 * 回礼那一句（批 HA′，解 P653）。
 *
 * 为什么放在日注里：回礼发生在结账那一刻，客人随后离店，点开排队里的人永远问不到他；
 * 这句台词在批 N′ 落地之后**整整一个月 0 次触发**（批 GC′ 的 GD′ 审计）。
 * 打烊单是玩家一定会看的一屏，把它挂在这里，十句话才第一次真的被说出来。
 *
 * 没有回礼 ⇒ 返回空串 ⇒ 四句话与批 FA′ / GA′ **逐字相同**（`dayNote.test.ts` 回归守着）。
 */
function giftClause(rep: DayRecord): string {
  const yuan = rep.giftYuan ?? 0;
  if (yuan <= 0) return "";
  const name = rep.giftWho ? (ARCHETYPE_BY_ID.get(rep.giftWho)?.name ?? "熟客") : "熟客";
  const line = rep.giftLine ? `：「${rep.giftLine}」` : "";
  return ` 熟客「${name}」回礼 ¥${yuan}${line}`;
}

/**
 * 「约好的账」那一行（批 MB23′，解 P933）。
 *
 * 口径：
 * - 只列 `day >= 今天 + 1`：`day <= 今天` 的条目正在被 fireQueuedEvent 处理（或已处理），
 *   列出来就成了「昨天说好的人」。「今天」取 `rep` 的那一天，不取 `state.day` ——
 *   打烊时 state 已经翻到第二天。
 * - 最多列 3 条，多的写「还有 N 条」：打烊单一行放不下第 4 条，而「还有」让玩家知道
 *   自己没看全。
 * - 日期一律从 `day − 今天` 算，不写死「三天后」：同一句 note 在不同日子会变成谎话。
 */
/**
 * 「约好的账」的展开态（批 MB26′，解 P981）。
 *
 * 为什么是模块级：打烊单那一行是 `hud.ts` 每次 render 现算的，展开态既不属于存档、
 * 也不属于某一天的 `DayRecord` —— 它是「这一屏要不要看全」的一个开关。
 * 收起态必须与今天逐字相同（老测试逐字比对着「后续 12」与「还有 1 条」）。
 */
let moreShown = false;

/** 现在是不是展开态（界面用它决定按钮写「看全部 N 条」还是「收起」） */
export function dayNoteMoreShown(): boolean {
  return moreShown;
}

/** 直接设展开态（换一天的打烊单时收回去，别把昨天的「看全」带到今天） */
export function setDayNoteMoreShown(v: boolean): void {
  moreShown = v;
}

/** 点一下「看全部 / 收起」，返回新的展开态 */
export function toggleDayNoteMore(): boolean {
  moreShown = !moreShown;
  return moreShown;
}

/** 「约好的账」里还没到的那些，按日子升序（收起 / 展开 / 按钮三处共用同一个口径） */
function upcomingOf(rep: DayRecord, book: DayBookEntry[] | undefined): DayBookEntry[] {
  const entries = book ?? [];
  if (entries.length === 0) return [];
  const today = dayIndex(rep.month, rep.day);
  return entries.filter((b) => b.day >= today + 1).sort((a, b) => a.day - b.day);
}

/** 「约好的账」总条数（界面用它写按钮上的数字；数字只从读数来，不手写） */
export function dayNoteBookCount(rep: DayRecord, book: DayBookEntry[] | undefined): number {
  return upcomingOf(rep, book).length;
}

/** 超过队列上限才给「看全部」按钮（12 条以内本来就能看全，按钮是多余的一行） */
export function dayNoteCanExpand(rep: DayRecord, book: DayBookEntry[] | undefined): boolean {
  return upcomingOf(rep, book).length > EVENT_QUEUE_LIMIT;
}

function bookClause(rep: DayRecord, book: DayBookEntry[] | undefined): string {
  const entries = book ?? [];
  if (entries.length === 0) return "";
  const today = dayIndex(rep.month, rep.day);
  const upcoming = upcomingOf(rep, book);
  /**
   * 到期却还留在队里、又不是当前弹窗的那几条（批 MB24′，解 P955）。
   *
   * 为什么这是「判得出来」的：`fireQueuedEvent` 把队头变成 `pending` 时**不把它从
   * 队列里拿走**（出队在 resolveEvent / dismissEvent）。而 `pending` 在时时钟是停的
   * （main.ts 的 onMinute 与 clock.ts 的 tickMinute 都因此早退），所以打烊这一刻
   * `pending` 必为 null：`day <= 今天` 的条目就是「该来而没来」。
   * `fired` 这一格只是把这条推理写进代码，防的是有人拿它到别的时刻去用。
   *
   * 批 MB25′（解 P969）：从「只报条数」改成「点名」—— 只报数玩家不知道是谁，
   * 而过期的条目又不在「约好的账」那一行里（那行只列 day >= 今天 + 1），翻也翻不到。
   * 点名只在 **≥2 条** 时给，且只给前 `OVERDUE_NAMES` 条：
   *   - 恰好 1 条 ⇒ 老句「有 1 件约好的事已经到期，还没来。」逐字不变
   *     （验收口径「老句子（同年、1 条过期）逐字不变」，老测试逐字比对着）；
   *   - ≥2 条 ⇒ 「有 N 件…还没来：名1、名2」；再多写「，等 N-2 件」，不把一整屏塞满。
   * 谁先说按 `day` 升序（最久没来的排最前），不靠队列顺序 —— 队列顺序会被 `pending` 改写。
   */
  const overdue = entries
    .filter((b) => b.day <= today && !b.fired)
    .sort((a, b) => a.day - b.day);
  const parts: string[] = [];
  if (upcoming.length > 0) {
    // 批 MB24′（解 P953）：不再只列 3 条。`.daybody` 本来就是 `overflow: auto`
    // （hud.css，本批禁区），条目全写进去就能滚到底；EVENT_QUEUE_LIMIT 是队列的
    // 物理上限，超过它的只会是旧档/将来改上限，留「还有 N 条」兜底。
    // 批 MB26′（解 P981）：收起态与今天逐字相同（前 12 条 + 「还有 N 条」）；
    // 展开态把全部条目写出来，「还有 N 条」不再出现 —— 判据是「点得开全量」。
    const all = dayNoteMoreShown();
    const shown = upcoming
      .slice(0, all ? upcoming.length : EVENT_QUEUE_LIMIT)
      .map((b) => `${dayWords(b.day - today)}（${dateWords(b.day, today)}）· ${personWords(b.who)}`);
    const more = !all && upcoming.length > EVENT_QUEUE_LIMIT ? `，还有 ${upcoming.length - EVENT_QUEUE_LIMIT} 条` : "";
    parts.push(`约好的账：${shown.join("、")}${more}。`);
  }
  if (overdue.length > 0) parts.push(overdueWords(overdue, today));
  return parts.length > 0 ? ` ${parts.join(" ")}` : "";
}

/** 到期那句点名几条（批 MB25′，解 P969）：只点前两条，多的写「等 N 件」 */
const OVERDUE_NAMES = 2;

/**
 * 「有 N 件约好的事已经到期，还没来」那一句（批 MB24′ 解 P955；批 MB25′ 解 P969）。
 *
 * 恰好 1 条 ⇒ 老句逐字不变（「有 1 件约好的事已经到期，还没来。」）；
 * ≥2 条 ⇒ 冒号后面点名前 `OVERDUE_NAMES` 条，多出来的写「，等 N 件」。
 * 名字直接取 `DayBookEntry.who`（`bookHintOf` 已经查过表 / 退回 note），这里不产字。
 *
 * 批 MB27′（解 P994）：查到兜底「一位熟客」时**必须补一条线索**，否则玩家不知道是谁、
 * 也不知道是哪天的事。这里补的是「哪天」——`（3 天前）`。为什么不补「什么事」：
 * 走到兜底就说明连标题都没有（`bookHintOf` 是「标题 → note → id」三级），
 * 事情已经无从谈起，只剩日子能说。将来若队列条目带上标题，这里该优先写事情。
 */
function overdueWords(overdue: DayBookEntry[], today: number): string {
  const n = overdue.length;
  if (n <= 1) return `有 ${n} 件约好的事已经到期，还没来。`;
  // 批 MB26′（解 P980）：点名也走称呼表 —— 过期那句同样不许把 id 印给玩家
  const named = overdue
    .slice(0, OVERDUE_NAMES)
    .map((b) => {
      const who = personWords(b.who);
      // 批 MB27′（解 P994）：兜底要带线索（哪天）
      return who === PERSON_FALLBACK ? `${who}（${daysAgoWords(today - b.day)}）` : who;
    })
    .join("、");
  const rest = n > OVERDUE_NAMES ? `，等 ${n - OVERDUE_NAMES} 件` : "";
  return `有 ${n} 件约好的事已经到期，还没来：${named}${rest}。`;
}

/**
 * 「几天前」的人话（批 MB27′，解 P994）。
 *
 * 只服务兜底线索：1 天说「昨天」，2 天说「前天」，其余照实说天数。
 * 单独一支而不是复用 `dayWords()`：那个是「还有几天」的口径（明天 / 后天 / N 天后），
 * 负数会印出「-2 天后」这种话。
 */
function daysAgoWords(ago: number): string {
  if (ago <= 0) return "今天";
  if (ago === 1) return "昨天";
  if (ago === 2) return "前天";
  return `${ago} 天前`;
}

/**
 * 绝对日的「M 月 D 日」（批 MB24′，解 P954）；**跨年**时在前面写「第几年」（批 MB25′，解 P970）。
 *
 * 批 MB25′ 之前这里自己倒公式（那时 `sim/calendar.ts` 只有正算 `dayIndex(month, day)`
 * = `month * 30 + day - 1`，没有反算）。批 MB26′（解 P985）起改调现成的
 * `dayParts(absDay)`：全文只剩这一处日期反算，公式只有一份，老输出逐字不变。
 *
 * 年份：只写「M 月 D 日」时 `mod 12` 会把跨年折回「1 月 5 日」，玩家分不清是
 * 去年 1 月还是今年 1 月。口径与抬头同源 —— `hud.ts` 写的是
 * `第 ${Math.floor(rep.month / 12) + 1} 年`，而 `dayIndex = month * 30 + day - 1`、
 * `day - 1 < 30`，所以 `floor(绝对日 / (30 × 12))` 正好等于 `floor(month / 12)`，
 * 写出来是「年序号 + 1」（第 1 年 = 年序号 0）。
 * **只在跨年时写**：同年条目逐字不变（老存档、老测试一行都不动）。
 */
function dateWords(absDay: number, today: number): string {
  // 批 MB26′（解 P985）：日期反算全文只剩这一处，且不再自己倒公式 ——
  // 改调 `sim/calendar.ts` 的 `dayParts(absDay)`，与账本、抬头同源。
  // 旧写法留作对照（不改任何输出）：
  //   const yearOf = (d: number) => Math.floor(d / (DAYS_PER_MONTH * MONTHS_PER_YEAR));
  //   const prefix = year === yearOf(today) ? "" : `${year + 1} 年 `;
  // `dayParts(...).year` 就是「年序号 + 1」（`floor(index / 360) + 1`），与旧式的 `year + 1` 同值。
  const here = dayParts(absDay);
  const now = dayParts(today);
  const prefix = here.year === now.year ? "" : `${here.year} 年 `;
  return `${prefix}${here.month} 月 ${here.day} 日`;
}

/**
 * 账本里记着「让位」的那些天（批 MB24′，解 P960）。
 *
 * 只读 `state.events.log`（dismissEvent / logYield 写的还是同一格，不改它）：
 * 「让位」是后续事件把剧本那一幕挤掉时记的一笔，result 里带「让位」两个字。
 * 保留整天号而不是只留布尔：打烊单要判「是不是今天」，而今天只能由 rep 算。
 */
function yieldDaysOf(state: GameState): number[] {
  return state.events.log.filter((row) => row.result.includes("让位")).map((row) => row.day);
}

/** 「今天让掉了一件事」那一句：只在让位发生的当天出现，次日自然消失 */
function yieldClause(rep: DayRecord, days: number[] | undefined): string {
  if (!days || days.length === 0) return "";
  const today = dayIndex(rep.month, rep.day);
  return days.includes(today) ? " 今天让掉了一件事（街上的人散了）。" : "";
}

/** 「还有几天」的人话（1/2 天说「明天/后天」，其余照实说天数） */
function dayWords(inDays: number): string {
  if (inDays === 1) return "明天";
  if (inDays === 2) return "后天";
  return `${inDays} 天后`;
}

/**
 * 「今天产能顶到几碗、多来的人怎么走的」（批 MB21′，解 P896）。
 *
 * 病根是批 MB20′ 测出来的那一串数：新闻单开种子2 139,653 碗均营收、热卖单开 144,727，
 * **两条一起只有 125,505** —— 门口更热闹、账更薄。原因是两个引擎都在拉人，
 * 出餐能力一格没涨，多来的全在门口走掉；而打烊单原来只说「走了 N 位」，
 * 不说「今天最多能出几碗、卡在哪」。玩家于是把「更热闹」读成「更倒霉」。
 *
 * 措辞分两种：主句已经说过「门口站满了没进来」时不再重复人数（`queueSpoken`），
 * 只补天花板；没说时把人补上。**数字全部来自 `capacityOf()` 与 `DayRecord`**，不手写。
 */
const GATE_WORDS: Record<string, string> = {
  stove: "灶",
  seats: "座位",
  cap: "案台",
  demand: "街上的人就这么多",
};

function crowdClause(rep: DayRecord, wait: DayWaitHint | null, queueSpoken: boolean): string {
  const q = rep.lostQueue ?? 0;
  if (!wait || wait.total == null || q <= 0) return "";
  const gate = GATE_WORDS[wait.tight ?? "cap"] ?? "出餐能力";
  const who = wait.boost ? `今天${wait.boost}把门口的人推多了，` : "";
  const head = ` ${who}出餐能力今天顶到 ${wait.total} 碗（卡在${gate}）`;
  return queueSpoken
    ? `${head}，上面那 ${q} 位就是这么走的。`
    : `${head}，多来的 ${q} 位站在门口没进来。`;
}

export function dayNoteOf(
  rep: DayRecord,
  margin: number,
  hint: DayMarketHint | null = marketHintOf(rep.marketId, rep.pairId),
  expand: DayExpandHint | null = null,
  wait: DayWaitHint | null = null,
): string {
  const body = dayNoteBody(rep, margin, hint, expand, wait);
  // 主句已经点过「门口站满了没进来」就别再说一遍人数（批 MB21′ / P896）
  const queueSpoken = body.includes("门口站满了");
  return (
    body +
    crowdClause(rep, wait, queueSpoken) +
    giftClause(rep) +
    bookClause(rep, wait?.book) +
    yieldClause(rep, wait?.yieldDays)
  );
}

function dayNoteBody(
  rep: DayRecord,
  margin: number,
  hint: DayMarketHint | null,
  expand: DayExpandHint | null,
  wait: DayWaitHint | null,
): string {
  const visited = rep.served + rep.lost;
  if (rep.served === 0) {
    return "一碗都没卖出去：先回去把味道调上去、把价降到街坊掏得出的数，再开门。";
  }
  if (visited > 0 && rep.lost / visited > 0.3) {
    const q = rep.lostQueue ?? 0;
    const p = rep.lostPrice ?? 0;
    const w = rep.lostWait ?? 0;
    const top = p >= q && p >= w ? "price" : q >= w ? "queue" : "wait";
    const tail = marketClause(hint);
    if (top === "price") return `走了 ${rep.lost} 位：${p} 位是看价牌掉头的 —— 最便宜那款再低一块试试。${tail}`;
    if (top === "queue") return `走了 ${rep.lost} 位：${q} 位是门口站满了没进来。${tail}${expandClause(expand)}`;
    return `走了 ${rep.lost} 位：${w} 位是等不及 —— 出碗慢的时候，人站着就烦。${tail}${waitClause(expand, wait)}`;
  }
  // 批 GA′（解 P640）：好日子里也要说清「为什么好」。
  // 行情日的门满不是耐心问题 —— 量出来的是 4 座档 22.0% 全是队满、等超时 0；
  // 真正把产量抬上去的是「端走」（段 9 之后 4 座 3.76%）。所以好日子的句子点名行情，
  // 并且在有端走的时候把那个数字报出来：玩家才会明白「门外那笔账」也是生意。
  const takeaway = rep.takeaway ?? 0;
  if (hint && hint.attractPct > 0) {
    const head = `今天站住了：一碗毛利约 ¥${margin.toFixed(1)}。今天${hint.name}`;
    if (takeaway > 0) return `${head}，打包带走 ${takeaway} 份 —— 这些不占座，桌子才翻得过来。`;
    return `${head}，坐满了一轮接一轮。`;
  }
  return `今天站住了：一碗毛利约 ¥${margin.toFixed(1)}，明天试试多卖几碗。`;
}
