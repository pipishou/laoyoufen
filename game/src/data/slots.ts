/**
 * 店里的九十六格（批次十）。
 *
 * 开罗 `casket.txt` 是 14 行 × 227 列的**家具摆放预设表** —— 它给每一套店面
 * 准备好「哪里放灶、哪里摆桌」的坐标，玩家买来的东西自动落到格子里。
 *
 * 我们此前没有坐标：家当按 `GEAR_SLOTS` 写死位置，买新件不挪窝（P112）。
 * 这一批给六套门面各一张槽位表，共用一张 12×8 的格子（96 格）：
 *
 *   - 灶 6 格（沿后墙）—— 对应设备 `stove`（批 BB1′ 补到六格，与黄金灶的六口对齐）
 *   - 桌 12 格（中间三排）—— 对应座位数
 *   - 备料 6 格（右墙）—— 对应案台 `bench`
 *   - 门面 4 格（临街）—— 对应招牌 / 锦旗 / 灯箱这类
 *
 * 三条纪律：
 *   1. **只画不玩**：格子不改数值，座位数与设备口数仍然由 `venue` / `equipment` 决定。
 *   2. **每套门面同一张 12×8**：换门面只换配色与槽位，不换尺寸。
 *   3. **槽位够用**：28 个槽 > 目前最多能买的件数，宁可空着也不挤。
 */

export const STAGE_W = 12;
export const STAGE_H = 8;
export const STAGE_CELLS = STAGE_W * STAGE_H;

export type SlotKind = "stove" | "table" | "prep" | "front";

export interface Slot {
  kind: SlotKind;
  x: number;
  y: number;
}

export const SLOT_NAMES: Readonly<Record<SlotKind, string>> = {
  stove: "灶",
  table: "桌",
  prep: "备料",
  front: "门面",
};

/** 四类槽位每套门面都一样 —— 换门面换的是配色，不是格局（格局一改，老玩家会不认识自己店） */
const BASE_SLOTS: readonly Slot[] = [
  // 灶：后墙六格（y=0），从左到右
  // 批 BB1′（解体检 P-B）：批 AZ′ 把炒锅开到第六口（黄金灶），而这里只有四个灶格
  // →「数值能到 6 口、图上只画 4 个」。后墙一排补满六格，`layoutOf` 的 cap 直接读
  // `SLOT_COUNT`，以后表变长不用再改第二处。
  { kind: "stove", x: 0, y: 0 },
  { kind: "stove", x: 2, y: 0 },
  { kind: "stove", x: 4, y: 0 },
  { kind: "stove", x: 6, y: 0 },
  { kind: "stove", x: 8, y: 0 },
  { kind: "stove", x: 10, y: 0 },
  // 桌：中间三排，每排四个
  { kind: "table", x: 2, y: 2 },
  { kind: "table", x: 5, y: 2 },
  { kind: "table", x: 8, y: 2 },
  { kind: "table", x: 10, y: 2 },
  { kind: "table", x: 2, y: 4 },
  { kind: "table", x: 5, y: 4 },
  { kind: "table", x: 8, y: 4 },
  { kind: "table", x: 10, y: 4 },
  { kind: "table", x: 2, y: 6 },
  { kind: "table", x: 5, y: 6 },
  { kind: "table", x: 8, y: 6 },
  { kind: "table", x: 10, y: 6 },
  // 备料：右墙六个
  { kind: "prep", x: 11, y: 1 },
  { kind: "prep", x: 11, y: 2 },
  { kind: "prep", x: 11, y: 3 },
  { kind: "prep", x: 11, y: 4 },
  { kind: "prep", x: 11, y: 5 },
  { kind: "prep", x: 11, y: 6 },
  // 门面：临街四个（y=7）
  { kind: "front", x: 1, y: 7 },
  { kind: "front", x: 4, y: 7 },
  { kind: "front", x: 7, y: 7 },
  { kind: "front", x: 10, y: 7 },
] as const;

export const SLOTS: readonly Slot[] = BASE_SLOTS;

export const SLOT_COUNT: Readonly<Record<SlotKind, number>> = {
  stove: BASE_SLOTS.filter((s) => s.kind === "stove").length,
  table: BASE_SLOTS.filter((s) => s.kind === "table").length,
  prep: BASE_SLOTS.filter((s) => s.kind === "prep").length,
  front: BASE_SLOTS.filter((s) => s.kind === "front").length,
};

/**
 * 成套度（批 J′，解 P290「96 格只画不玩」）。
 *
 * 开罗 `storepattern` 是「成套内装」：一套配齐了有整套加成，散着买没有。
 * 本作的格子此前纯装饰，这一批只给**两个**出口 —— 二次确认时把
 * 「每格 0.5%、满格 +48%」这一版撤掉了（`capacityOf` / `stageMinutes` 各自
 * 已经叠了四五层，再加一层就是第六层，P154 的上限没人验过）。
 *
 * 所以只剩两个出口：**耐心** 与 **进店率**，全部常驻、全部不改料钱、不改出碗时间。
 *
 * 批 J′ 先做两条（`room_done` / `front_done`），批 X′ 补到六条，照开罗
 * `storepattern` 的六套内装（Chic / Cafe / Retro / Natural 各五件）把「配齐一类」
 * 这件事做厚一点：
 *
 *   - `room_done`（桌 6）→ 耐心 +12%（桌子让开，坐着不挤）
 *   - `front_done`（门面 4）→ 进店 +4%（招牌、灯箱、锦旗、风扇各管一头）
 *   - `wok_done`（灶 3）→ 耐心 +3%（灶挨着排开，火不互相等）
 *   - `prep_done`（备料 4）→ 进店 +3%（案子摆到门口，路过的人看得见在切什么）
 *   - `full_house`（灶 3 + 桌 8）→ 耐心 +5%（灶与桌对上号，端过去不穿人）
 *   - `lane_show`（门面 4 + 桌 6）→ 进店 +4%（门口一条街都看见这家在满座）
 *
 * 改过一版（批 P′，解 P301）：`room_done` 原来白送座位 +1。座位是本作唯一的
 * 真瓶颈（`EAT_MINUTES = 6`），白送一个座位等于白送一天十碗，替身四种子因此多赚
 * 两成。开罗那边座位在 `storeequip` 的柜台行（0 / 700 / 1750 / 7800 换 4/6/8/12 位）
 * 是要花钱买的设备，内装成套（`storeparts` + `storepattern`）只管气氛。
 * 所以这一条改回「气氛」：桌与桌之间让开，坐着不挤，愿意多等一会儿；
 * 「多坐一位」交回 `plastic_stool` / `bamboo_chair`（各 ¥150）。
 *
 * 两个都不改料钱、不改出碗时间 —— 那是别的批已经占了的位置。
 */
export interface SlotSetDef {
  id: "room_done" | "front_done" | "wok_done" | "prep_done" | "full_house" | "lane_show";
  name: string;
  /** 凑齐条件：各类槽位至少摆满几个 */
  need: Readonly<Partial<Record<SlotKind, number>>>;
  /** 凑齐之后常驻的耐心加成（桌子让开了，坐着不挤） */
  patiencePct?: number;
  /** 凑齐之后常驻的进店加成 */
  attractPct?: number;
  line: string;
  why: string;
  kairo: string;
}

export const SLOT_SETS: readonly SlotSetDef[] = [
  {
    id: "room_done",
    name: "店里坐得下了",
    need: { table: 6 },
    patiencePct: 0.12,
    line: "桌子摆开六张，桌与桌之间还能侧身过 —— 坐着的人不挤，等的人也不催。",
    why: "散着摆是挤，六张摆开才叫坐下来吃。多一个人坐还是得多一张凳，那是要另外买的；成套买的是这一口气。",
    kairo: "storepattern：成套内装给成套效果",
  },
  {
    id: "wok_done",
    name: "灶排开了",
    need: { stove: 3 },
    patiencePct: 0.03,
    line: "三口灶挨着排开，一锅炒料一锅煮粉，第三口留着下面——火不互相等。",
    why: "灶挤在一起时，谁都要等上一口让位；三口排开，手上才接得上。等的人看灶上一直有动静，就不催。",
    kairo: "storepattern：同一套里的灶位（Chic 那套五格里两口灶一张台）",
  },
  {
    id: "prep_done",
    name: "案子摆开了",
    need: { prep: 4 },
    attractPct: 0.03,
    line: "案子从墙边一路摆到门口，酸笋、豆豉、辣椒酱各自一格，路过的人都看得见在切什么。",
    why: "老友粉的料是当着人面下的——案子摆到门口，等于把「现炒」这件事写在街上。",
    kairo: "storeparts：厨房类内装（散着买没效果，摆成一片才算）",
  },
  {
    id: "full_house",
    name: "灶桌对上号",
    need: { stove: 3, table: 8 },
    patiencePct: 0.05,
    line: "灶在后墙一排，桌子从灶前沿下来——端出去不用穿人，碗到手还是烫的。",
    why: "散着摆要绕路，绕路就凉；灶与桌对上号，坐着的人看见碗一路直着过来，也就不急。",
    kairo: "storepattern：整套内装给的成套效果（位置对了才有）",
  },
  {
    id: "lane_show",
    name: "门口一条街",
    need: { front: 4, table: 6 },
    attractPct: 0.04,
    line: "招牌亮着，门口挤着六张桌都坐了人，路过的一眼就知道这家不用挑。",
    why: "门面管「看见」，满座管「信得过」——两样凑一块，比单挂一块招牌管用。",
    kairo: "storeparts + storepattern：门面类与桌椅成套叠在一起的效果",
  },
  {
    id: "front_done",
    name: "门面齐了",
    need: { front: 4 },
    attractPct: 0.04,
    line: "招牌、锦旗、灯箱、风扇都到位了，巷口一眼就看得见这家。",
    why: "招牌管远看、灯箱管夜里、锦旗管抬头、风扇管路过的人肯不肯停 —— 四样各管一头，齐了才成个门面。",
    kairo: "storeparts / 招牌类：成套的门面",
  },
];

/**
 * 铺面面积（批 T′，解「店没变大」）。
 *
 * 开罗 `store_data` 的主店 Lv1–4 是 50 / 150 / 270 / 420 的座位容量阶梯 ——
 * 玩家最能感觉到的那次跃迁不是「多买一件设备」，而是「这家店变大了」。
 * 本作的扩建四档（`data/expansion.ts`）早就在，座位/灶位/日上限也都给了，
 * 但**界面上一句话都没有**：96 格永远是同一张全亮的图。
 *
 * 这一层只补「看得见」，三个纪律：
 *   1. **一格数值都不改**：座位、灶位、日上限、产能仍然由 `venue` / `equipment` / `expansion` 决定。
 *   2. **槽位永远照画**：后墙那条灶位（y=0）在画上是固定墙位，不算铺面格，
 *      所以 `floor` 的矩形从 y=2 起 —— 不会出现「灶摆在没铺开的地上」。
 *   3. **二楼另计**：12×8 画不下二楼，第四档只把数字加上去（+24 格），
 *      在抬头里写「另有楼上」。
 *
 * 阶梯（与 `EXPANSION_ORDER` 同序，四档 + 起点）：
 *   L0 街边摊  x 2–9  · y 2–7  → 48 格
 *   L1 打通隔墙 x 1–10 · y 2–7  → 60 格
 *   L2 后厨扩容 x 0–11 · y 2–7  → 72 格
 *   L3 后巷雨棚 x 0–11 · y 0–7  → 96 格
 *   L4 二楼清出 96 + 楼上 24    → 120 格
 */
export interface StoreArea {
  /** 对应 `venue.expansion` 的档位（0 = 还没扩建） */
  level: number;
  /** 这一档店铺的样子（与 `EXPANSIONS[n].name` 对齐） */
  name: string;
  /** 铺面矩形（闭区间，含端点） */
  x0: number;
  x1: number;
  y0: number;
  y1: number;
  /** 这一档另有的「楼上」格数（画不进来的部分） */
  upstairs: number;
}

export const STORE_AREAS: readonly StoreArea[] = [
  { level: 0, name: "街边摊", x0: 2, x1: 9, y0: 2, y1: 7, upstairs: 0 },
  { level: 1, name: "打通隔墙", x0: 1, x1: 10, y0: 2, y1: 7, upstairs: 0 },
  { level: 2, name: "后厨扩容", x0: 0, x1: 11, y0: 2, y1: 7, upstairs: 0 },
  { level: 3, name: "后巷雨棚", x0: 0, x1: 11, y0: 0, y1: 7, upstairs: 0 },
  { level: 4, name: "二楼清出", x0: 0, x1: 11, y0: 0, y1: 7, upstairs: 24 },
] as const;

/** 档位夹到 0–4；多买不到第五档，老档也不会越界 */
export function storeAreaOf(level: number): StoreArea {
  const i = Math.max(0, Math.min(STORE_AREAS.length - 1, Math.floor(level || 0)));
  return STORE_AREAS[i]!;
}

/** 这一格的铺面是否属于这家店（只问矩形，不问槽位） */
export function isFloorCleared(x: number, y: number, level: number): boolean {
  const a = storeAreaOf(level);
  return x >= a.x0 && x <= a.x1 && y >= a.y0 && y <= a.y1;
}

/** 这一档总共能用多少格（含画不进画面的楼上） */
export function floorCellsOf(level: number): number {
  const a = storeAreaOf(level);
  const w = a.x1 - a.x0 + 1;
  const h = a.y1 - a.y0 + 1;
  return w * h + a.upstairs;
}

/** 画面里那 96 格里，有多少格属于这家店（不含楼上） */
export function floorVisibleCellsOf(level: number): number {
  const a = storeAreaOf(level);
  const w = a.x1 - a.x0 + 1;
  const h = a.y1 - a.y0 + 1;
  return w * h;
}

/**
 * 三件关键摆设的**可选位置**（批 MB20′，解 P890）。
 *
 * 开罗 `casket.txt` 是家具摆放预设表：位置固定，但按用途分区（灶沿后墙、桌在中间、
 * 案台贴墙、门面临街）。本作照这张图摆了 96 格，却**一格都不能动**（`sim/slots.ts`
 * 按 `SLOTS` 顺序自动填）—— 玩家看着一屋子格子，一个都没得选。这一批只开三个口子：
 * **招牌 / 老灶 / 案台 各三个候选位**。
 *
 * 四条纪律：
 *   1. **只走已有的两个出口**：`slotAttractMult`（进店）与 `slotPatienceMult`（耐心）。
 *      不加第六层乘数、不改料钱、不改出碗时间、不动座位数。
 *   2. **默认是「中间」，正好 0**：没动过手的老玩家与老存档，经济一格都不变。
 *   3. **选边是交换，不是白拿**：往门口摆 = 进店 +4% / 耐心 −4%；往后头摆 = 反过来。
 *      每件三个位子的总和恒为 0。
 *   4. **三件同边才有额外一条**（`fixtureBonus`）：都往门口 = 进店再 +2%，
 *      都往后头 = 耐心再 +2%，夹着摆就没有 —— 这是「整间店朝哪头」的决定。
 *
 * 为什么是这三件：招牌决定「看不看得见」，老灶决定「端过去几步」，案台决定
 * 「现切给不给人看见」—— 三件都在玩家手边，又都真的和位置有关。
 */
export type FixtureId = "sign" | "wok" | "prep" | "awning" | "lantern";

/** 这件摆设偏向哪一头：靠门（front）/ 中间（middle）/ 靠里（back） */
export type FixtureSide = "front" | "middle" | "back";

export interface FixturePos {
  id: string;
  /** 面板上的名字（「巷口」这种） */
  name: string;
  /** 96 格里的短标签（「招牌」） */
  short: string;
  /** 偏向哪一头 —— 三件同边才有成套那一条 */
  side: FixtureSide;
  x: number;
  y: number;
  /** 进店加成（可为负） */
  attractPct: number;
  /** 耐心加成（可为负） */
  patiencePct: number;
  /** 这个位置好在哪、亏在哪（一句话，面板上原样显示） */
  note: string;
}

/**
 * 这一件「有没有」的门（批 MB21′ / P901）。
 *
 * 招牌 / 老灶 / 案台跟着已有的设备与门面件走（`slotWant`）；新加的两件没有对应的
 * 家当可买 —— 它们跟着已经存在的那条线来：雨棚跟着第 3 档扩建（「后巷搭雨棚」），
 * 灯笼跟着第 5 段解锁（「巷口立灯箱」）。门没开就不占格、不给加成，
 * 与「没买案台也能拿案台的加成」是同一条纪律。
 */
export type FixtureGate =
  | { kind: "expansion"; level: number; why: string }
  | { kind: "grade"; level: number; why: string };

export interface FixtureDef {
  id: FixtureId;
  name: string;
  kind: SlotKind;
  /** 这一件什么时候才「有」（没有这一项就只看 slotWant） */
  gate?: FixtureGate;
  /** 为什么这一件值得选位（面板上一行） */
  line: string;
  positions: readonly FixturePos[];
}

export const FIXTURES: readonly FixtureDef[] = [
  {
    id: "sign",
    name: "招牌",
    kind: "front",
    line: "挂在哪一头，决定谁先看见你 —— 也决定门口站着的人多不多。",
    positions: [
      {
        id: "main",
        name: "正门",
        short: "招牌",
        side: "middle",
        x: 4,
        y: 7,
        attractPct: 0,
        patiencePct: 0,
        note: "正对着门，看得见也走得近；不偏不倚，两头的好处都只沾一点。",
      },
      {
        id: "alley",
        name: "巷口",
        short: "招牌",
        side: "front",
        x: 1,
        y: 7,
        attractPct: 0.04,
        patiencePct: -0.04,
        note: "人流最大的那一头，路过就看见；找过来的人也多，等起来就不耐烦。",
      },
      {
        id: "tail",
        name: "街尾",
        short: "招牌",
        side: "back",
        x: 10,
        y: 7,
        attractPct: -0.04,
        patiencePct: 0.04,
        note: "这一头清静，来的是认路的；门口不挤，坐着的人不急着走。",
      },
    ],
  },
  {
    id: "wok",
    name: "老灶",
    kind: "stove",
    line: "灶口靠门还是靠里，决定一碗粉端过去要几步 —— 也决定油烟往哪飘。",
    positions: [
      {
        id: "middle",
        name: "居中那口",
        short: "老灶",
        side: "middle",
        x: 4,
        y: 0,
        attractPct: 0,
        patiencePct: 0,
        note: "两口灶中间的位子，两头都够得着，谁也不等谁。",
      },
      {
        id: "door",
        name: "靠门那口",
        short: "老灶",
        side: "front",
        x: 0,
        y: 0,
        attractPct: -0.04,
        patiencePct: 0.04,
        note: "出锅两步就上桌，碗还是烫的；油烟往街上飘，路过的人皱鼻子。",
      },
      {
        id: "inner",
        name: "靠里那口",
        short: "老灶",
        side: "back",
        x: 10,
        y: 0,
        attractPct: 0.04,
        patiencePct: -0.04,
        note: "油烟不出街，门口干净；端到最里面那桌要绕两步。",
      },
    ],
  },
  {
    id: "prep",
    name: "案台",
    kind: "prep",
    line: "切料的地方摆在哪，决定「现切」这件事给不给人看见。",
    positions: [
      {
        id: "middle",
        name: "摆在中间",
        short: "案台",
        side: "middle",
        x: 11,
        y: 4,
        attractPct: 0,
        patiencePct: 0,
        note: "灶与门之间，两头都照应得上，都只沾一点。",
      },
      {
        id: "door",
        name: "摆到门口",
        short: "案台",
        side: "front",
        x: 11,
        y: 6,
        attractPct: 0.04,
        patiencePct: -0.04,
        note: "酸笋豆豉当着人面切，路人肯停下来看；占着门口，坐着的人嫌挤。",
      },
      {
        id: "near_stove",
        name: "贴着灶",
        short: "案台",
        side: "back",
        x: 11,
        y: 1,
        attractPct: -0.04,
        patiencePct: 0.04,
        note: "切完就下锅，手上不断线；可它缩在后头，路过的人看不见你在切什么。",
      },
    ],
  },
  {
    id: "awning",
    name: "雨棚",
    kind: "table",
    gate: {
      kind: "expansion",
      level: 3,
      why: "第 3 档扩建就叫「后巷搭雨棚」（data/expansion.ts 的 backyard）—— 棚子是跟着那一次扩建一起来的。",
    },
    line: "棚子搭在哪一头，决定下雨天谁还肯坐下来 —— 也决定太阳往哪张桌上照。",
    positions: [
      {
        id: "middle",
        name: "搭在中间",
        short: "雨棚",
        side: "middle",
        x: 5,
        y: 4,
        attractPct: 0,
        patiencePct: 0,
        note: "棚子盖在店中间，头尾都遮得到；不偏不倚，两头的好处都只沾一点。",
      },
      {
        id: "door",
        name: "搭到门口",
        short: "雨棚",
        side: "front",
        x: 2,
        y: 4,
        attractPct: 0.04,
        patiencePct: -0.04,
        note: "棚檐伸到门口，路过的人肯进来躲雨；人一多就挤，坐着的人等得不耐烦。",
      },
      {
        id: "inner",
        name: "搭到里头",
        short: "雨棚",
        side: "back",
        x: 8,
        y: 4,
        attractPct: -0.04,
        patiencePct: 0.04,
        note: "棚子缩在里头，门口清爽不挡路；可路过的人看不见里面还有位子。",
      },
    ],
  },
  {
    id: "lantern",
    name: "灯笼",
    kind: "table",
    gate: {
      kind: "grade",
      level: 5,
      why: "第 5 段解锁的是「巷口立灯箱」（data/unlocks.ts 的 roadwork）—— 同一档给的是门口的灯，灯笼是它的摆设版。",
    },
    line: "灯笼挂在哪一头，决定夜里谁先看见这口锅 —— 也决定灯下那几桌有多吵。",
    positions: [
      {
        id: "middle",
        name: "挂在中间",
        short: "灯笼",
        side: "middle",
        x: 5,
        y: 6,
        attractPct: 0,
        patiencePct: 0,
        note: "灯挂在店中间，头尾都照得到；不偏不倚，两头的好处都只沾一点。",
      },
      {
        id: "door",
        name: "挂到门口",
        short: "灯笼",
        side: "front",
        x: 2,
        y: 6,
        attractPct: 0.04,
        patiencePct: -0.04,
        note: "灯笼挑到门口，夜里路过的人一眼就看见；门口亮堂了，坐着的人反倒嫌晃眼。",
      },
      {
        id: "inner",
        name: "挂到里头",
        short: "灯笼",
        side: "back",
        x: 8,
        y: 6,
        attractPct: -0.04,
        patiencePct: 0.04,
        note: "灯缩在里头，门口不抢眼；可里头亮堂，坐着的人愿意慢慢吃。",
      },
    ],
  },
] as const;

/**
 * 三件同边的成套（批 MB20′ / P890）：都往门口 +2% 进店，都往后头 +2% 耐心。
 * 夹着摆（有中间那条）就没有 —— 这是「整间店朝哪头」的决定，不是三次独立小账。
 */
export const FIXTURE_LINE_PCT = 0.02;

/**
 * 选位加成随店面大小缩放（批 MB21′ / P902）。
 *
 * 为什么是 `1 + 0.02 × 扩建档`：四档扩建给的是**线性**的座位（+2 / +2 / +3 / +4 桌）
 * 与灶位 —— 店面越大，摆在哪一头影响到的桌数越多，缩放跟着同一条曲线走，
 * 才不会出现「店小的时候摆位比店大的时候更值钱」这种反直觉。最高档 1.08 把
 * ±4% 抬到 ±4.32%，仍比成套那几条（+3% ~ +12%）小一个量级，盖不过资本开支。
 *
 * 两条纪律：
 *   1. 默认位是 0/0，0 乘任何系数还是 0 —— 没动过手的玩家经济一格不变；
 *   2. 三个位子同乘一个系数 ⇒ **任意扩建档下三位总和仍然恒 0**（选边仍是交换）。
 *
 * 同边那条 `FIXTURE_LINE_PCT` 不缩放：它是「整间店朝哪头」的一次性决定，
 * 与店面大小无关。
 */
export const FIXTURE_SCALE_PER_LEVEL = 0.02;

/** 面板「都按中间摆」一键（批 MB21′ / P903）：复用已有的 `setfixture` 动作，不新增动作 */
export const FIXTURE_ALL_ID = "all";
export const FIXTURE_ALL_POS = "middle";

export function fixtureById(id: string): FixtureDef | undefined {
  return FIXTURES.find((f) => f.id === id);
}

/** 默认位置 = 每件的第一条（正好 0）—— 老档没有 `venue.fixtures` 就走这条 */
export function defaultFixturePos(id: FixtureId): FixturePos {
  const def = fixtureById(id);
  return (
    (def ? def.positions[0] : undefined) ?? {
      id: "mid",
      name: "中间",
      short: "摆件",
      side: "middle" as FixtureSide,
      x: 0,
      y: 0,
      attractPct: 0,
      patiencePct: 0,
      note: "",
    }
  );
}

export const SLOT_SET_TOTAL = SLOT_SETS.length;

export function slotSetById(id: string): SlotSetDef | undefined {
  return SLOT_SETS.find((s) => s.id === id);
}
