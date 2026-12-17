import type { RecipeScore } from "../../sim/score";
import type { GameState } from "../../sim/state";
// 批 BV′（解 P518）：从 ui/panels.ts 拆出来的页签模块。

// 对外接口（`panels.ts` 原样再导出，main.ts / hud.ts 的引用一行都不用改）。

export type PanelTab =
  | "recipe"
  | "staff"
  | "shop"
  | "perk"
  | "contest"
  | "collection"
  | "ledger";


export interface PanelActions {
  setParam(group: "soup" | "noodle", index: number, value: number): void;
  setPrice(value: number): void;
  hire(uid: string): void;
  fire(uid: string): void;
  learnSpecialty(uid: string, id: string): void;
  toggleRest(uid: string): void;
  rally(id: string): void;
  buy(id: string): void;
  buyEquip(id: string): void;
  /** 店底子（批 BA′）：`taste` / `cost` 各五级，买断 */
  buyCustom(id: string): void;
  buyExpand(): void;
  /** 加料/饮料上架或下架（P41） */
  toggleSide(id: string): void;
  /** 换粉型（P42）：flat / round / yifu / wetchow / dry / claypot */
  setNoodle(id: string): void;
  setMain(id: string): void;
  setPortion(size: number): void;
  /** 菜单（P47）：切到某一款编辑 / 加一款 / 删一款 / 上下架 */
  pickDish(index: number): void;
  addDish(): void;
  removeDish(index: number): void;
  /** M3b：把一款转手（换人情，开罗 Ramen Lab 的卖配方） */
  sellRecipe(index: number): void;
  /** 老师傅的方子（A6）：给第 index 款定一条方子 */
  applyMaster(index: number, id: string): void;
  /** 菜单改名（批 M′）：itemId 是菜单款的 id，不是 index */
  renameDish(itemId: number, name: string): void;
  /** 换招牌（批 Y′）：清洗规则与开张一致，不改任何数值 */
  renameShop(name: string): void;
  /**
   * 批 MB20′（解 P890）：把三件关键摆设之一挪到某个候选位。
   * `id` = sign / wok / prep，`posId` = 该件的候选位 id（见 data/slots.ts 的 FIXTURES）。
   */
  setFixture(id: string, posId: string): void;
  /** 批 MB25′（解 P975）：账本「街上听来的」收起 ↔ 展开 */
  toggleLedgerMore(): void;
  /** 手册读完一页（只有读没读，不给奖励） */
  readManual(id: string): void;
  /** 袋装线（A7）：置办包装机 */
  buyPack(): void;
  /** 批次七：货架换渠道 / 调价 */
  setRetailChannel(id: string): void;
  stepRetailPrice(id: string, dir: number): void;
  /** 街上的门路（批 B′）：花一次钱买一天的量 */
  buyInvest(id: string): void;
  /** 批 BC′：撤一条正在走的门路（不退钱，只为空出位子） */
  cancelInvest(id: string): void;
  /**
   * 批 BE′（解 P505）：一步换掉一条正在走的门路 —— 撤旧 + 买新，位子不空。
   * 两个参数是「换掉谁」与「换成谁」。
   */
  swapInvest(from: string, to: string): void;
  /** 杂货铺（批 B′）：花人情买一天的方便 */
  buyGood(id: string): void;
  buyPerk(id: string): void;
  /** M3b：花人情 */
  useFavor(id: string): void;
  toggleDish(index: number): void;
  /** 开关「粉 + 饮料」套餐（P42） */
  toggleMealDeal(): void;
  /** 饮料冰 / 热（P43）：ice / hot */
  setDrinkTemp(temp: string): void;
  /** 报名比赛：type = staff / customers / shop（见 data/contest.ts） */
  enterContest(type: string): void;
  startArena(id: string): void;
  /** 报一场具名赛事（C 批，见 data/tourneys.ts） */
  enterTourney(id: string): void;
  /** 交费评段位 */
  applyGrade(): void;
  /** 换区（付转让费） */
  moveDistrict(id: string): void;
  /** 在分店面板里选中一个区县（S6） */
  pickBranchDistrict(id: string): void;
  /** 在选中的区开一家分店，size = small / normal / big / amazing */
  openBranch(size: string, district: string): void;
  /** 关掉一家分店（退半个月租） */
  closeBranch(id: string): void;
  takeOver(id: string): void;
  buyStreet(id: string): void;
  buyGear(id: string): void;
  /** 装修一套门面（A1） */
  buyStyle(id: string): void;
  /** 换上已经装过的门面（免费） */
  setStyle(id: string): void;
  buyBowl(id: string): void;
  setBowl(id: string): void;
  /** 换进货档（批次五）：免费，代价在每碗料钱里 */
  setQuality(id: string): void;
  learnSkill(id: string): void;
  /** 进货档（A5）：换米 / 换骨，随时可换、代价进每碗料钱 */
  setRice(id: string): void;
  setBone(id: string): void;
  setSoupBase(id: string): void;
  /** 新开一局：清存档、回建店界面（I-20） */
  restart(): void;
  /**
   * 批 MB35b（P1057）：三拍做粉。
   * `value` 是滑块当刻的读数（煸 % / 炒秒 / 汤℃）。空手时第一下会自己开锅；
   * 走到 `done` 之后由实现方 `settleBeat` 落进状态（这一页不直接改 state）。
   */
  beatStep(id: string, value: number): void;
  /** 挂一块招牌（批 BI′）：钱不够/段位不够/已挂过都会拒绝，且不扣钱 */
  openSignature(id: string): void;
  dismissReport(): void;
}

export interface Panels {
  open(tab: PanelTab, anchor?: string): void;
  close(): void;
  isOpen(): boolean;
  render(state: GameState, score: RecipeScore): void;
}
