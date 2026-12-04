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
import { MARKET_BY_ID, type MarketDef } from "../data/market";
import { nextBuyableExpansion } from "../sim/expansion";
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
  return ` 店铺页的「${expand.name}」${gate}，${money} —— ${gain}。`;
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

export function dayNoteOf(
  rep: DayRecord,
  margin: number,
  hint: DayMarketHint | null = marketHintOf(rep.marketId, rep.pairId),
  expand: DayExpandHint | null = null,
): string {
  return dayNoteBody(rep, margin, hint, expand) + giftClause(rep);
}

function dayNoteBody(
  rep: DayRecord,
  margin: number,
  hint: DayMarketHint | null,
  expand: DayExpandHint | null,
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
    return `走了 ${rep.lost} 位：${w} 位是等不及 —— 出碗慢的时候，人站着就烦。${tail}`;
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
