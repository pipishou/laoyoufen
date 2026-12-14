import { describe, it } from "vitest";
import { FLOW } from "../data/balance";
import { nextStaffNeed, staffSlots } from "../data/staff";
import { ackDayReport, advanceMinute, createInitialState, type GameState } from "./state";
import { resolveEvent } from "./events";
import {  } from "./score";
import { buyExpansion, nextExpansion } from "./expansion";
import { buyPack, packOwned } from "./pack";
import { PACK_SETUP } from "../data/pack";
import { refreshCandidates, hire, dailyWage, toggleRest } from "./staff";
import { canEnter, contestScore, enterContest, maxTierOf } from "./contest";
import { takeOverShop } from "./rivals";
import { buyStreet, streetViews } from "./streets";
import { buyGear, hasGear, nextGear } from "./gear";
import { GEARS } from "../data/gear";
import { RIVAL_BY_ID } from "../data/rivals";
import { applyGrade, checkGrade } from "./grade";
import { districtOptions, homeEnergyOf, moveShop } from "./district";
import { buyEquipment, equipLevel, equipNextCost } from "./equipment";
import { buyCustom, customViews } from "./custom";
import { openSignature, signatureViews } from "./signature";
import { auditPlaytest, verdictLabel } from "./playtest";
import { nextFloat } from "./rng";
import { judgeBeat, settleBeat, standinBeatPlan } from "./beat";
import { beatDeltas, beatWorthDoing } from "../data/beat";
import { capacityOf } from "./bottleneck";
import { noodleKindOf, noodleViews, setNoodleKind, currentSeason } from "./noodles";
import { setSoupBase, soupBaseOf, soupBaseViews } from "./soupbase";
import { scoreOf } from "./dish";
import { mainViews, setMain, setPortion } from "./mains";
import { MAX_BRANCHES } from "../data/branches";
import { branchSizeOptions, branchViews, openBranch } from "./branches";
import { enterTourney, tourneyViews } from "./tourneys";
import { setDrinkTemp } from "./sides";
import { activeCombos } from "./combo";
import { FRENZY_MANUAL_MIN, frenzyManualCheck, frenzyManualStart, peakLeadAt, shiftCheck, shiftStart } from "./frenzy";
import { execFileSync } from "node:child_process";

/**
 * 「替身」＝游戏测试员：一个按规矩办事的假玩家，完整玩 36 个月，跑完还要交体检单。
 *
 * 它**不是**人类证据（我知道答案，会走捷径）——它是一把量尺，用来回答三件事：
 *  ① 36 个月里每个月的营收/流失/现金长什么样；
 *  ② 只做「调价 + 买设备 + 扩建 + 雇人 + 评段 + 比赛 + 换区」这些朴素操作，能不能活得下去；
 *  ③ 哪个月开始现金吃紧、哪段路开始没有决策点。
 *
 * 跑完交给 `auditPlaytest()`（`sim/playtest.ts`）出四态裁决 + 问题四桶，
 * 判据骨架来自 Claude Code Game Studios 的 playtest-report / soak-test。
 *
 * 策略（刻意朴素，不用最优解；每一条都能在开罗的 help.txt 里找到对应动作）：
 *  - 定价贴着南宁现实价：满意 <50 且价 >9 → 降 1（下限 ¥9＝老友猪杂粉现实价）；
 *    价 <11、满意 ≥75、流失 <5% → 涨 1；
 *  - 流失 >40% 且现金 >设备下档价 +¥4,000 → 买设备（P36：旧版替身从不买设备，
 *    所以「热卖没用/扩建没收益」这类结论其实是替身自己造成的）；
 *  - 现金 ≥ 下一档扩建价 + ¥8,000 → 扩建（S5，两档 ¥12,000/¥35,000）；
 *  - 有空坑（累计接待解锁的人手）且现金 ≥ 介绍费 + ¥6,000 → 只补掌勺（S2）；
 *  - 能评段位就评、比赛月报最擅长类型、本区能量掉到 85% 且别区好 25% 就搬；
 *  - 每月先爬山调配方（P40），再按味道定价；
 *  - 事件一律选第一项。
 */

/**
 * 配方爬山（P40）——真人玩家最常做的事：试一勺汤、换一档粉，满意就留着。
 *
 * 替身原来从不碰配方，于是味道永远停在初始分，`priceTolerance()` 只有 1.0，
 * 价格卡在 ¥9，营收 = 碗数 × ¥9 = 产能曲线 —— 于是「产能一满营收就不动」，
 * 被 T3 判成「长期没有决策点」。真凶不是游戏没内容，是这把量尺不会做菜。
 *
 * 策略刻意笨：每月随机挑一个参数 ±4，满意分更高就留、否则回滚，试 6 次。
 */
function climbRecipe(s: GameState): void {
  let best = scoreOf(s).total;
  for (let i = 0; i < 6; i += 1) {
    const useSoup = nextFloat(s.rng) < 0.5;
    const arr: number[] = useSoup ? s.recipe.soup : s.recipe.noodle;
    const idx = Math.floor(nextFloat(s.rng) * arr.length);
    const before = arr[idx] ?? 0;
    const step = nextFloat(s.rng) < 0.5 ? -4 : 4;
    const after = Math.max(0, Math.min(100, before + step));
    if (after === before) continue;
    arr[idx] = after;
    const total = scoreOf(s).total;
    if (total > best) best = total;
    else arr[idx] = before;
  }
}

/**
 * 换粉型（P42）：在解锁过的粉里挑「契合度 × 季节系数」最高的。
 *
 * 粉型不是皮肤：砂锅要浓汤重蒜、干捞要豆豉辣、湿面怕酸。
 * 替身如果永远卖切粉，那 P42 等于没做 —— 量尺自己得会用新动词。
 */
function pickNoodle(s: GameState): void {
  const views = noodleViews(s).filter((v) => v.unlocked);
  let bestId = noodleKindOf(s);
  let bestScore = -1;
  for (const v of views) {
    // 反季的粉要打得过当季的才能选（×0.85 的惩罚已经在 seasonFactor 里）
    const score = v.fit * v.seasonFactor - (v.def.serveFactor - 1) * 20;
    if (score > bestScore) {
      bestScore = score;
      bestId = v.def.id;
    }
  }
  if (bestId !== noodleKindOf(s)) setNoodleKind(s, bestId);
}

/**
 * 选打底（批 Z″，解 P389「替身从不选底，收益侧零验证」；批 AA′ 修 P400）。
 *
 * 量尺：一分的汤底值多少料钱 —— `soupDelta * 1.0 - costDelta * 3`。
 * P400 的修法：不是「现金过五千就换」，而是**先把该留的钱留下** ——
 * 下一件能给座/给灶的家当与下一档扩建里便宜的那件，再加三千周转，剩下的钱才拿来换底。
 * 这样替身才不会为了多三分汤底，把当年买灶的钱吃掉。
 *
 * 批 AJ′ 修 P423：守卫挡了几次也要记账（`baseWanted` / `baseBlocked`）——
 * 只记「成功几次」看不出这台量尺有没有压力，被挡的次数才是守卫真正的成本。
 */
function pickSoupBase(s: GameState): void {
  const gear = nextGear(s);
  const exp = nextExpansion(s);
  const reserve = Math.min(gear?.costYuan ?? Infinity, exp?.costYuan ?? Infinity);
  const keep = Number.isFinite(reserve) ? reserve + 3000 : 8000;
  const cur = soupBaseOf(s).id;
  let bestId = cur;
  let best = 0;
  for (const v of soupBaseViews(s)) {
    if (!v.unlocked) continue;
    const worth = v.def.soupDelta * 1.0 - v.def.costDelta * 3;
    if (worth > best + 0.05) {
      best = worth;
      bestId = v.def.id;
    }
  }
  // 现状本来就最好（或还没解锁更好的）：不是「想换」，不记账
  if (bestId === cur) return;
  baseWanted += 1;
  if (s.cash < keep) {
    baseBlocked += 1;
    return;
  }
  if (setSoupBase(s, bestId).ok) baseSwitches += 1;
}

/**
 * 选主料（P46）：牛肉贵但客人更满意，碎肉便宜但平。
 *
 * 量化口径 = 满意加成 − 料钱压力（料钱按「一个月卖多少碗」摊到每碗的毛利里）。
 * 替身只在解锁过的里面挑，挑不到更好的就维持现状 —— 和真人一样，不会为了换而换。
 */
/**
 * 研菜单（P47）：菜单没满就加一款，并让新款跟现有款错开。
 *
 * 量尺必须会用「多款」这个新动词（P40 的教训：不会用的系统等于没测过）。
 * 做法照真店：先抄一碗卖得好的，再换个主料 —— 老友粉店就是
 * 「老友粉 / 老友猪杂粉 / 老友牛肉粉」这样排出来的。
 */
function manageMenu(s: GameState): void {
  const cap = menuCap(s);
  if (s.menu.length >= cap) return;
  // 现金留点周转（开店初期别把钱全压在推新品上）
  if (s.cash < 2_000) return;
  const r = addDish(s);
  if (!r.ok) return;
  const idx = s.menu.length - 1;
  selectDish(s, idx);
  // 换一个菜单里还没有的主料 —— 不然几款长得一模一样，等于一款
  const used = new Set(s.menu.filter((_, i) => i !== idx).map((d) => d.main));
  const cand = mainViews(s)
    .filter((v) => v.unlocked && !used.has(v.def.id))
    .sort((a, b) => b.def.satBonus - a.def.satBonus);
  const pick = cand[0];
  if (pick) setMain(s, pick.def.id);
  syncEditing(s);
  // 回主款，别把编辑指针留在新款上影响后面的定价逻辑
  selectDish(s, 0);
}

/**
 * 花人情（M3b）：先「让师傅带一手」（手艺能长期产出），再「请老师傅尝一口」（把汤往好里调）。
 * 攒着不用等于没有 —— 测试员 T15 抓的就是这个。
 */
function spendFavor(s: GameState): void {
  if (s.staff.roster.length > 0 && favorOf(s) >= 12) {
    if (useFavor(s, "teach_staff").ok) {
      favorsUsed += 1;
      return;
    }
  }
  if (favorOf(s) >= 8 && useFavor(s, "hint_recipe").ok) favorsUsed += 1;
}

/**
 * 转手滞销款（M3b）：菜单满了、又有一款挂了很久没卖动，就转手换人情。
 * 不剪枝的话，多挂一款只是把客人分流到一款没人点的粉上。
 */
function pruneMenu(s: GameState): void {
  // 只在「手头紧」的时候转手滞销款换人情；平时不折腾
  // —— 试过「每月都把一碗没卖的款转手」，结果菜单来回加删、编辑指针被重置，
  //    主款配方优化不下去，月均从 ¥59k 掉到 ¥39k。新菜需要养成期，玩家也是。
  if (s.cash >= 5_000) return;
  if (s.menu.length < 2) return;
  const worst = s.menu
    .map((d, i) => ({ d, i }))
    .filter((x) => x.d.on && x.i > 0)
    .sort((a, b) => (a.d.sold ?? 0) - (b.d.sold ?? 0))[0];
  if (!worst) return;
  if ((worst.d.sold ?? 0) > 0) return;
  if (lastPruneMonth === s.month) return;
  lastPruneMonth = s.month;
  const r = sellRecipe(s, worst.i);
  if (r.ok) {
    addFavorFree(s, r.favor ?? 0, "转手滞销款");
    recipesSold += 1;
  }
}

function pickMain(s: GameState): void {
  const views = mainViews(s).filter((v) => v.unlocked);
  let bestId = s.main;
  let bestScore = -Infinity;
  for (const v of views) {
    // 每 +¥1 料钱扣 1.6 分（替身怕贵），满意加成直接加分
    const score = v.def.satBonus - v.def.costYuan * 1.6;
    if (score > bestScore) {
      bestScore = score;
      bestId = v.def.id;
    }
  }
  if (bestId !== s.main) setMain(s, bestId);
}

/**
 * 选份量（P46）：三两多 ¥2 但多一分满意、出碗慢一成。
 * 只在「产能还有余量」时上三两 —— 排队排到门口的时候，多卖二两更划算。
 */
function pickPortion(s: GameState): void {
  const waiting = s.flow.customers.filter((c) => c.status === "waiting").length;
  const want = waiting <= 1 ? 3 : 2;
  if (want !== s.portion) setPortion(s, want);
}

/**
 * 手动开热卖次数（批 MB20′，解 P891）：`play()` 的返回值仍是 state（老调用点不改），
 * 这个计数器按种子串行使用 —— `play()` 开头清零，跑完在报告行里读。
 */
let manualFrenzies = 0;
/** 亲自端碗按了几次（批 MB21′，解 P905）—— 新动作也要能被替身用上，否则等于没建（P40 的老教训） */
let manualServes = 0;
/** 每次想按却没按成的原因分布（`frenzyManualCheck().block`）—— 门被谁挡着，报告行要说得出来。 */
const manualBlocks: Record<string, number> = {};

const BLOCK_WORD: Record<string, string> = {
  short: "槽不够",
  live: "热卖中",
  cooling: "冷却",
  used: "今天开过",
  event: "事件",
  report: "打烊单",
  away: "落场",
};
/** 报告行的括号里那截：只列出真的挡住过的理由，按次数从多到少。 */
function blockText(): string {
  const rows = Object.entries(manualBlocks)
    .filter(([k, v]) => k !== "ok" && v > 0)
    .sort((a, b) => b[1] - a[1])
    .map(([k, v]) => `${BLOCK_WORD[k] ?? k} ${v}`);
  return rows.length ? " · 挡：" + rows.join(" / ") : "";
}

function play(seed: number): GameState {
  // `let`：三拍（批 MB35′）落一次结果会换一个新对象（`settleBeat` 是纯函数），
  // 其余地方都是就地改（`advanceMinute(s)` 那种），两种都能接住。
  let s = createInitialState("standin", seed);
  TASTE_MAX_THIS_RUN = 0;
  let lastMonth = 0;
  /** 最后「决定了做不做三拍」的那一天（判重，见开门那段） */
  let lastBeatDay = -1;
  /** 跳过三拍的天数（P1073 ③：同一行末尾印出来，否则只能靠猜） */
  let beatSkip = 0;
  let guard = 0;
  const log: string[] = [];
  let expands = 0;
  let hires = 0;
  let equips = 0;
  manualFrenzies = 0;
  manualServes = 0;
  for (const k of Object.keys(manualBlocks)) delete manualBlocks[k];
  /** 店底子（批 BA′）：买断了几级 —— 期末现金该往下走的那一格里，钱花到哪去了 */
  let customs = 0;
  /** 招牌（批 BI′）：挂了几块 —— 这一批唯一会让营收往上走的买断 */
  let sigs = 0;
let gears = 0;
  /** 上月试涨价时的价与营收（这月用来判断该不该退） */
  let trialPrice = 0;
  let trialRevenue = 0;

  while (!s.finished && s.months.length < 36 && guard < 5_000_000) {
    if (s.events.pending) {
      resolveEvent(s, 0);
      continue;
    }
    // 营业期的主动动作（批 MB20′，解 P891；批 MB21′ 收窄，解 P899 / P906）。
    //
    // 改前：每分钟无条件 `frenzyManualCheck()` 一次，把「没按成」也记一笔 ——
    // 36 个月下来「冷却中」被记了 105,714 次，报告行里那串数字 99.9% 是噪音，
    // 真正按成的那几十次反而看不出来（P899）。
    // 现在两道前置筛子：① 槽已经过门槛（`FRENZY_MANUAL_MIN`），② 现在是高峰前那 12 分钟
    // （`peakLeadAt()`，依据 `DAYPART_CHANCE` 的两段高峰）。只有这两条都满足才去问规则。
    //
    // 为什么「高峰前」才算对（P906）：热卖只持续 30 分钟，按早了就把低峰也一起烧掉；
    // 按晚了只剩尾巴。窗口宽度写在 `PEAK_LEAD_MIN` 里，附理由，别换成魔法数。
    if (peakLeadAt(s.flow.minuteOfDay) && (s.frenzy?.gauge ?? 0) >= FRENZY_MANUAL_MIN) {
      const fzBtn = frenzyManualCheck(s);
      if (fzBtn.ok && frenzyManualStart(s).started) manualFrenzies += 1;
      else manualBlocks[fzBtn.block] = (manualBlocks[fzBtn.block] ?? 0) + 1;
    }
    // 亲自端碗（批 MB21′，解 P905 的新动作之一）：队里真的有人在等，替身就挽袖子上灶。
    // 只教它这一个、不教「招呼熟客」：后者要花 30 块、还会把队伍拉长，
    // 值不值得是玩家的判断，替身没有这把尺子（见交付摘要的新缺口）。
    if (shiftCheck(s, "serve").ok && shiftStart(s, "serve").started) manualServes += 1;
    advanceMinute(s);
    guard += 1;

    // 每天开门那一刻：先点掉昨天的日结单（玩家会点「明天继续」），
    // 否则 phase 永远停在 closing —— 而 moveShop() 要求 phase === "prep"，
    // 换区就会被一直拒绝（这是替身自己踩过的坑：模拟器绕过状态机，测出来的是假世界）。
    if (s.dayReport) ackDayReport(s);

    // 每天开门那一刻排班：疲劳过 70 就让他今天休（半薪），别等到 100 辞职
    if (s.flow.minuteOfDay === 0) {
      for (const m of s.staff.roster) {
        if (m.fatigue >= 70 && !m.resting) toggleRest(s, m.uid);
      }
      // 三拍做粉（批 MB35′，B1；批 MB35c 的 P1063 / P1073① 改「先看灶位，再决定做不做」）：
      //   手法仍是 `day%4` 的确定性轮换（全到位 / 全及格 / 煸欠 / 煸过+炒焦，A 档），
      //   但**做不做**由边际收益定 ——
      //     ① 灶位就是今天的卡点（`tight === "stove"`）：三拍那 1 分钟/碗在抢出碗，
      //        只有「这一手能把味/面子抬上去」（`beatDeltas` 净和 > 0）才值得花；
      //     ② 灶位不是卡点：分钟不要钱，照做（charm 还能攒满意度）。
      // 跳过要记进 `beatSkip` 并印在种子那一行 —— 否则「替身跳了多少天」只能靠猜（P1073 ③）。
      // 用本地的 `lastBeatDay` 而不是 `s.beat.atDay` 判重：跳过那天 `s.beat` 不会变，
      // 拿它判重会让同一分钟反复进这块、`beatSkip` 虚涨。
      if (lastBeatDay !== s.day) {
        lastBeatDay = s.day;
        const plan = standinBeatPlan(s.day);
        const gain = beatDeltas(judgeBeat(plan, s.day));
        const worth = beatWorthDoing(capacityOf(s).tight === "stove", gain);
        if (worth) s = settleBeat(s, plan);
        else beatSkip += 1;
      }
    }

    if (s.months.length !== lastMonth) {
      lastMonth = s.months.length;
      const m = s.months[s.months.length - 1];
      if (!m) continue;
      const sat = s.flow.lastSatisfaction;
      const lostRate = m.lost / Math.max(1, m.customers + m.lost);

      // 决策点：一个月看一次
      // 定价贴着南宁现实（老友粉主力价 10 元）：只有「卖出去的人不满意」才降价，
      // 只有「人人满意且几乎没人走」才敢涨。流失多不等于需求旺 —— 也可能是价太高把人吓走，
      // 所以流失率高时不许涨价（这条是替身自己踩过的坑：一路涨到 12，流失 77%、日均掉到 30 碗）。
      // ── 先调味道，再定价 ──
      climbRecipe(s);
      // 换粉型（P42）：在已解锁的粉里挑「契合度 × 季节」最高的。
      // 量尺自己也得会用新动词，否则新系统永远测不出东西（P40 的教训）。
      pickNoodle(s);
      // 主料与份量（P46）：牛肉/牛腩比碎肉卖得贵也更受欢迎，三两比二两多卖 ¥2。
      // 量尺不会这两下，就等于这一期做的东西没被测过（P40 的老教训）。
      pickMain(s);
      pickPortion(s);
      // 打底（批 Z″，解 P389）：手中过了五千才肯多花料钱换底；挑「汤底分值多少 − 料钱多花多少」最高的那一底。
      pickSoupBase(s);
      // 菜单（P47）：够段位就多挂一款 —— 不然后面的定价/产能判断都只针对一碗
      manageMenu(s);
pruneMenu(s);
spendFavor(s);
      // 饮料冰热（P43）：冬天上热的、其余上冰的 —— 量尺不跟着季节换，冬天冰绿豆沙就白扣分。
      const seasonNow = currentSeason(s);
      const wantTemp = seasonNow === "winter" ? "hot" : "ice";
      if (s.sides.drinkTemp !== wantTemp) setDrinkTemp(s, wantTemp);
      const tasteNow = scoreOf(s).total;
      if (tasteNow > TASTE_MAX_THIS_RUN) TASTE_MAX_THIS_RUN = tasteNow;

      // 定价三段（P40）：
      //  ① 上月试涨价 → 这月看营收：跌 5% 以上就退（比看流失准；高产能店流失永远几十个百分点）；
      //  ② 味道不行（满意 <50）且价还高于南宁现实价 ¥9 → 降回 ¥9；
      //  ③ 味道上来了（满意 ≥65）且忙不过来（有人被挡门外，流失 >25%）→ 涨 1 元试一个月。
      // 旧规则要求「流失 <5% 才敢涨」，可产能一满流失就到 60%+，于是价永远卡 ¥9。
      if (trialPrice > 0) {
        if (s.price === trialPrice && m.revenue < trialRevenue * 0.95) s.price -= 1;
        trialPrice = 0;
      }
      if (sat >= 0 && sat < 50 && s.price > 9) s.price -= 1;
      else if (sat >= 65 && s.price < 12 && lostRate > 0.25) {
        trialRevenue = m.revenue;
        s.price += 1;
        trialPrice = s.price;
      }
      // 价格与配方都是「这一款」的属性（P47）：不落笔，改的就是空气
      syncEditing(s);

      // 先买设备再扩建：一个灶/一档粉篓 ¥1,500 起，比 ¥12,000 的扩建便宜一个数量级，
      // 而且直接改「每轮几碗」。旧版替身从不买设备，于是所有「产能不够」的结论
      // 都被记到了扩建头上（P36）。
      // 先看加座：试玩 11-24 证明「只加灶走失不掉、加一张矮凳（¥150）就掉到 25–33%」。
      // 替身原来照设备单子买，从来不买矮凳，于是 D′ 修好的「出碗变快」换不来碗数（P285）。
      if (lostRate > 0.4) {
        const seatGear = GEARS.filter((g) => (g.seats ?? 0) > 0 && !hasGear(s, g.id)).sort(
          (x, y) => x.costYuan - y.costYuan,
        )[0];
        if (seatGear && s.cash >= seatGear.costYuan + 4_000 && buyGear(s, seatGear.id).ok) {
          gears += 1;
        }
      }

      if (lostRate > 0.4) {
        for (const id of ["stove", "strainer", "bench"] as const) {
          const cost = equipNextCost(s, id);
          if (!Number.isFinite(cost)) continue;
          if (s.cash < cost + 4_000) continue;
          if (buyEquipment(s, id).ok) {
            equips += 1;
            break;
          }
        }
      }

      // 家当（M3）：一件几十到几千、买了常驻，是这张表里性价比最高的一层。
      // 替身不买，T14 就永远测不到 —— 新动词必须让量尺会用（P40 的老教训）。
      const gearPick = nextGear(s);
      if (gearPick && s.cash >= gearPick.costYuan + 8_000) {
        if (buyGear(s, gearPick.id).ok) gears += 1;
      }

      // 袋装线（批 AI′，解 P374）：¥3,800 一台封口机，之后每天按口碑与段位出几袋。
      // 替身原来从不开这条线，于是 W′ 的三档货永远没人验 —— 新东西必须让量尺会用（P40）。
      // 钱先留给该留的：扩建与家当各留八千，这台机器再另算一万二周转。
      if (!packOwned(s) && s.cash >= PACK_SETUP.costYuan + 12_000) {
        if (buyPack(s).ok) packsOpened += 1;
      }

      const exp = nextExpansion(s);
      if (exp && s.cash >= exp.costYuan + 8_000) {
        if (buyExpansion(s).ok) expands += 1;
      }

      /**
       * 店底子（批 BA′，解「钱多了没处放」）。
       *
       * 排在家当、袋装线、扩建之后 —— 这三件都是「开得动就不该等」的东西，
       * 置办是「真富余了才买」的那一格。
       *
       * 守卫是跑出来的（三版）：
       *   ① 首版只留 ¥30,000、也没有月份闸 → 钱全锁在置办里，四种子期末现金从 ¥99 万
       *      掉到 ¥9 万（−90.8%），营收也掉 16%：该买的设备与家门反而买不起。
       *   ② 加「第一年不买」+ ¥120,000 → 现金 ¥26 万，但营收还是掉 3.9%
       *      （提前花掉的那几笔挤掉了当月该做的资产）。
       *   ③ 现在是「第一年不买」+ **手上至少留 ¥200,000**（约五个月工资加料钱）：
       *      营收 / 碗数 / 流失三个数与批 AZ′ **逐位相同**，只有现金少 ¥657,500 ——
       *      这一批要的就是这个形状：置办只吃现金，不许偷偷改经济。
       */
      /**
       * 招牌（批 BI′）：段位到了、钱也够就挂 —— 它是**加法不是倍率**
       * （日上限 +N 碗、到店率 +N），挂上就一直在，没有「等更划算的时机」这回事。
       *
       * 排在这里（扩建之后、店底子之前）：扩建是「座位不够」时的硬需求，
       * 招牌是「段位到了就该立起来」的长期项，比置办优先 —— 置办只吃现金，
       * 招牌是这三十个月里唯一会让**营收**往上走的买断。
       *
       * 守卫只留 ¥40,000（约一个月工资加料钱）：不留这条，钱全锁进牌子，
       * 当月该买的设备就买不动了 —— 与置办那条同样是从「先别把钱花干净」起算的。
       */
      const sigPick = signatureViews(s).find((v) => v.canOpen);
      if (sigPick && s.cash >= sigPick.def.openCostYuan + 40_000) {
        if (openSignature(s, sigPick.def.id).ok) sigs += 1;
      }

      const customPick = customViews(s)
        .filter((v) => !v.maxed)
        .sort((a, b) => a.nextCost - b.nextCost)[0];
      if (s.months.length >= 12 && customPick && s.cash >= customPick.nextCost + 200_000) {
        if (buyCustom(s, customPick.def.id).ok) customs += 1;
      }

      const slots = staffSlots(s.totalCustomers);
      const onDutyCooks = s.staff.roster.filter((m) => m.role === "cook").length;
      // 只补「掌勺」：灶位是上限、人手是实际开火数（见 staff.ts 的 cookSlots）。
      // 跑堂/备料对小店是薄利，替身不雇 —— 这是真实小店的算术，不是刻意摆烂。
      if (slots > s.staff.roster.length && onDutyCooks + 1 < s.venue.stoves) {
        refreshCandidates(s);
        const cookCand = s.staff.candidates.filter((m) => m.role === "cook").sort((a, b) => a.wage - b.wage)[0];
        if (cookCand && s.cash >= cookCand.wage * 2 + 6_000) {
          if (hire(s, cookCand.uid).ok) hires += 1;
        }
      }
      // 排班：疲劳过 70 就让他今天休（半薪），别等到 100 辞职
      // （每天开门那一刻统一处理，见上面的 minuteOfDay === 0 分支）
      const need = nextStaffNeed(s.totalCustomers);

      // ── 开罗式中期三件事：评段位 → 报比赛 → 该换区就换区 ──
      // 段位能评就评（升了才能报更高档比赛）
      const gc = checkGrade(s);
      if (gc.ready) {
        const g = applyGrade(s);
        if (g.ok) log.push(`  ↳ 升段：${g.level} 段（花 ¥${g.spentYuan}，奖 ¥${g.rewardYuan}）`);
      }

      // 比赛月就报最擅长的那一类，用段位允许的最高档
      let contestNote = "";
      if (canEnter(s, maxTierOf(s)).ok) {
        const types: Array<"staff" | "customers" | "shop"> = ["staff", "customers", "shop"];
        const best = types
          .map((t) => ({ t, score: contestScore(s, t) }))
          .sort((a, b) => b.score - a.score)[0]!;
        const r = enterContest(s, best.t, maxTierOf(s));
        if (r) contestNote = ` · 比赛 ${best.t} 第 ${r.rank} 名 奖 ¥${r.prize}`;
      }

      // 具名赛事（C 批）：能报就报，先报层级高的（一届只有一场），但得留 ¥30,000 周转。
      // 量尺不报，14 场赛事就永远没人验（P44 起的老规矩：新动词必须进替身）。
      {
        const openT = tourneyViews(s)
          .filter((v) => v.gate.ok && s.cash >= v.feeYuan + 30_000)
          .sort((a, b) => b.def.level - a.def.level || a.feeYuan - b.feeYuan)[0];
        if (openT) {
          const r = enterTourney(s, openT.def.id);
          if (r) {
            tourneysPlayed += 1;
            contestNote += ` · ${r.def.name} 第 ${r.rank} 名 奖 ¥${r.prize}`;
          }
        }
      }

      // 接手铺面（M1）：同行撑不住关门了，趁便宜盘下来 —— 租金打折、门口多一个入口。
      // 量尺不接，M1 的「接手」这条线就永远没人验（P40 的老教训）。
      {
        const closed = s.rivals.filter((r) => r.closed && !s.takenOver.includes(r.id));
        const afford = closed
          .map((r) => ({ r, fee: RIVAL_BY_ID.get(r.id)?.takeoverFeeYuan ?? 0 }))
          .filter((x) => s.cash >= x.fee + 20_000)
          .sort((a, b) => a.fee - b.fee)[0];
        if (afford) {
          const r = takeOverShop(s, afford.r.id);
          if (r.ok) log.push(`  ↳ 接手同行铺子：¥${r.feeYuan}（租金打折、池子变大）`);
        }
      }

      // 本区能量掉到 0.85 以下，且有个买得起、有效客流至少高 25% 的区，就搬
      let moveNote = "";
      if (homeEnergyOf(s) < 0.85) {
        const cur = districtOptions(s).find((o) => o.current)!;
        const target = districtOptions(s)
          .filter((o) => !o.current && o.affordable && o.effective > cur.effective * 1.25)
          .sort((a, b) => b.effective - a.effective)[0];
        if (target) {
          const mv = moveShop(s, target.id);
          if (mv.ok) moveNote = ` · 搬到 ${target.name}（¥${mv.paid}，日客流 ${target.effective}）`;
        }
      }

      // 开分店（S6）：主店到第 10 段后，续得上就再开一家 —— 这是中期唯一的
      // 「营收还能往上走」的出口（主店被座位/灶位/粉价三重封顶）。挑月净最高、
      // 且买得起那一档。**必须留够 ¥60,000 周转**：分店头 18 天只养口碑，
      // 不赚钱还要照付房租店长（第一版只留 ¥8,000，一个月连开四家直接现金链断）。
      let branchNote = "";
      if (s.branches.length < MAX_BRANCHES) {
        const allProfitable = branchViews(s).every((v) => v.monthNet > 0);
        const best = allProfitable
          ? branchSizeOptions(s)
              .filter((o) => !o.locked && s.cash >= o.def.openFeeYuan + 25_000)
              .sort((a, b) => b.monthNet - a.monthNet)[0]
          : undefined;
        if (best) {
          // 选区：优先挑「已经去过、有效客流最大、且这个区还没开过分店」的区
          const used = new Set(s.branches.map((b) => b.district));
          const spot = districtOptions(s)
            .filter((o) => !used.has(o.id) && o.effective >= 60)
            .sort((a, b) => b.effective - a.effective)[0];
          if (spot) {
            const br = openBranch(s, spot.id, best.def.id);
            if (br.ok) branchNote = ` · 开分店 ${spot.name}·${best.def.name}（¥${best.def.openFeeYuan.toLocaleString("zh-CN")}）`;
          }
        }
      }

      // 街面（M2）放最后：钱先给分店（那是营收出口），剩下的才修街。
      // 顺序反了会抢分店的启动金 —— 种子 1 试过，月均从 ¥69,553 掉到 ¥46,251。
      {
        const todo = streetViews(s)
          .filter((v) => !v.built && s.cash >= v.def.costYuan + 12_000)
          .sort((a, b) => a.def.costYuan - b.def.costYuan)[0];
        if (todo) {
          const r = buyStreet(s, todo.def.id);
          if (r.ok) log.push(`  ↳ 修街面：${todo.def.name}（¥${todo.def.costYuan.toLocaleString("zh-CN")}）`);
        }
      }

      log.push(
        `M${String(m.month).padStart(2, "0")} 现金 ¥${Math.round(s.cash).toLocaleString("zh-CN")}` +
          ` · 营收 ¥${m.revenue.toLocaleString("zh-CN")}` +
          ` · 客 ${m.customers} · 流失 ${(lostRate * 100).toFixed(0)}%` +
          ` · 价 ¥${s.price} · 味 ${tasteNow} · 座 ${s.venue.seats}/灶 ${s.venue.stoves}` +
          ` · 工 ${s.staff.roster.length}/${slots}（日薪 ¥${dailyWage(s)}）` +
          ` · 设备 ${equipLevel(s, "stove")}/${equipLevel(s, "strainer")}/${equipLevel(s, "bench")}` +
          ` · 段 ${s.gradeLevel} · 区能量 ${(homeEnergyOf(s) * 100).toFixed(0)}%` +
          (need ? ` · 下一个还差 ${need.short} 位` : "") +
          contestNote +
          moveNote +
          branchNote,
      );
    }
  }

  const sc = scoreOf(s);
  if (sc.total > TASTE_MAX_THIS_RUN) TASTE_MAX_THIS_RUN = sc.total;
  const bs = s.beatStats ?? { good: 0, pass: 0, flunk: 0 };
  console.log(
    `\n=== 种子 ${seed} · 味道 ${sc.total} · 粉 ${noodleKindOf(s)} · 期末现金 ¥${Math.round(s.cash).toLocaleString("zh-CN")}` +
      ` · 扩建 ${expands} 次 · 雇人 ${hires} 人 · 买设备 ${equips} 次 · 置办 ${customs} 级 · 招牌 ${sigs} 块 · 家当 ${gears} 件 · 换底 ${baseSwitches} 次 · 袋装线 ${packsOpened} 次 · 搭配 ${activeCombos(s).length} 组 · 人情 ${favorsUsed} 次 · 转手 ${recipesSold} 款 · 赛事 ${tourneysPlayed} 场 · 成就 ${(s.trophies ?? []).length} 枚 · 三拍跳 ${beatSkip} 天 · 三拍 good ${bs.good}/pass ${bs.pass}/flunk ${bs.flunk}（下锅 ${bs.good + bs.pass + bs.flunk} 天） ===`,
  );
  for (const line of log) console.log(line);

  // 跑完交体检单（CCGS playtest-report 的四态裁决 + 问题四桶）
  const rep = auditPlaytest(s);
  console.log(
    `\n[测试员 · 种子 ${seed}] 裁决：${rep.verdict}（${verdictLabel(rep.verdict)}）` +
      ` · 日均 ${rep.quant.bowlsPerDay} 碗 · 流失 ${(rep.quant.lostRate * 100).toFixed(0)}%` +
      ` · 均价 ¥${rep.quant.avgPrice} · 成长 ×${rep.quant.growth.toFixed(2)}` +
      ` · 最长持平 ${rep.quant.flatStreak} 月 · 比赛 ${rep.quant.contestCount} 场 · 段 ${rep.quant.gradeLevel}`,
  );
  for (const f of rep.findings) {
    console.log(`  [${f.severity}/${f.bucket}] ${f.id} ${f.title} —— ${f.evidence}`);
  }
  return s;
}

describe("替身 36 个月", () => {
  it("按朴素策略完整玩 3 年", async () => {
    FLOW.spawnScale = 6;
    FLOW.serveMinutes = 1;
    FLOW.eatScale = 1;
    FLOW.patienceScale = 1.5;
    FLOW.queueMax = 12;

    for (const seed of [1, 2, 3, 4]) {
      const s = play(seed);
      const months = s.months.length;
      const rev = s.months.reduce((n, m) => n + m.revenue, 0);
      const lost = s.months.reduce((n, m) => n + m.lost, 0);
      const cust = s.months.reduce((n, m) => n + m.customers, 0);
      const wages = s.months.reduce((n, m) => n + m.wages, 0);
      STANDIN_ROWS.push({
        seed,
        months,
        avgRevenue: Math.round(rev / months),
        avgWages: Math.round(wages / months),
        bowlsPerDay: Number((cust / (months * 30)).toFixed(1)),
        lostRatePct: Math.round((lost / Math.max(1, cust + lost)) * 100),
        cash: Math.round(s.cash),
        tasteMax: TASTE_MAX_THIS_RUN,
      });
      console.log(
        `\n[替身 ${seed}] ${months} 个月 · 月均营收 ¥${Math.round(rev / months).toLocaleString("zh-CN")}` +
          ` · 月均工资 ¥${Math.round(wages / months).toLocaleString("zh-CN")}` +
          ` · 日均 ${(cust / (months * 30)).toFixed(1)} 碗 · 总流失率 ${((lost / (cust + lost)) * 100).toFixed(0)}%` +
          ` · 热卖 ${s.frenzy.count} 次（手动 ${manualFrenzies}${blockText()}）· 端碗 ${manualServes} 次` +
          ` · 加购 ¥${Math.round(s.tally.sideRevenue).toLocaleString("zh-CN")}（占 ${(s.tally.sideRevenue / Math.max(1, s.tally.sideRevenue + rev) * 100).toFixed(1)}%，组合 ${s.tally.comboHits} 次）` +
          ` · 换底 ${baseSwitches} 次（想换 ${baseWanted} 次，被钱挡 ${baseBlocked} 次）· 袋装线 ${packsOpened > 0 ? "开了" : "没开"}` +
          ` · 期末现金 ¥${Math.round(s.cash).toLocaleString("zh-CN")}`,
      );
    }
    // 批 MB47′（解 P1128）：四行读完自己落 UTF-8 JSON（不经 PowerShell 重定向）
    const out = await writeStandinJson();
    console.log(`\n[替身读数已落盘] ${out}（4 种子，UTF-8 JSON）`);
  }, 900_000);
});import { addDish, menuCap, selectDish, sellRecipe, syncEditing } from "./menu";
import { addFavorFree, favorOf, useFavor } from "./favor";

// 替身的计数器放模块级：花人情/转手的函数在 describe 外面
export let favorsUsed = 0;
export let recipesSold = 0;
export let tourneysPlayed = 0;

// ── 批 MB47′（解 P1128）：替身读数落 UTF-8 JSON ─────────────────────────────
// 以前靠 `npm run -s probe:standin | Tee-Object` 落 .txt = UTF-16LE，按 utf-8 读回来是乱码、
// 四种子读成 `[]`，看着像「经济被动了」。现在由替身自己写 `game/data/standin-latest.json`。
// 只记数值、不改模拟：下面两个变量只是「观测」。
export interface StandinRow {
  seed: number;
  months: number;
  avgRevenue: number;
  avgWages: number;
  bowlsPerDay: number;
  lostRatePct: number;
  cash: number;
  tasteMax: number;
}
const STANDIN_ROWS: StandinRow[] = [];
let TASTE_MAX_THIS_RUN = 0;

/** 每种子跑完把这一行记下来（观测面，不改 s 的任何字段）。 */
export function standinRowsSnapshot(): StandinRow[] {
  return STANDIN_ROWS;
}

/**
 * 把四行读数写进 `data/standin-latest.json`（UTF-8），带 `git rev-parse --short HEAD`
 * 证明是哪份源码跑出来的。写不进就抛 —— 不许静默成功。
 *
 * 本仓没装 `@types/node`（见 `game/vite-build-info.d.ts`）：`node:fs` 的动态 import 用一行
 * `@ts-expect-error` 压掉 TS2307；它只在 vitest（node 环境）里跑，不进浏览器包。
 */
export async function writeStandinJson(): Promise<string> {
  // @ts-expect-error 本仓无 @types/node；运行期在 vitest/node 里能解析 node:fs
  const fs = await import("node:fs");
  let commit = "unknown";
  try {
    commit = String(execFileSync("git", ["rev-parse", "--short", "HEAD"], { encoding: "utf8" })).trim();
  } catch {
    /* 没装 git 就落 unknown —— 读数仍在，来源老实标出来 */
  }
  const doc = {
    format: "laoyoufen-standin-v1",
    commit,
    generatedAt: new Date().toISOString(),
    seeds: STANDIN_ROWS,
  };
  const out = "data/standin-latest.json";
  fs.writeFileSync(out, JSON.stringify(doc, null, 1) + "\n", "utf8");
  return out;
}
let lastPruneMonth = -1;
/** 批 AI′：替身一共换过几次底、开过几次袋装线 —— 报尾要看得见，不然等于没测（P389）。 */
let baseSwitches = 0;
let packsOpened = 0;
/** 批 AJ′（P423）：想过要换几天、被「先留钱」挡住几天 —— 守卫的成本也要看得见。 */
let baseWanted = 0;
let baseBlocked = 0;
