/**
 * 街坊报（A11）：每天一条，报上写的就是这条街上发生的事。
 *
 * 三条纪律：
 * 1. **只写发生过的事**：每条模板都挂在一个真实条件上（开了几家店、段位到哪、
 *    落场赢没赢、街上修了什么），不凭空夸，也不报玩家没做过的成就。
 * 2. **不加任何机制**：报纸是读的，不是按钮。加成就、加奖励都会让「看报」
 *    变成刷的任务。
 * 3. **南宁口吻，写到具体地方**：水街、中山路、琅西、望州岭、邕江边 ——
 *    街坊看报认的是地名和人名，不是「本店今日营业额创新高」。
 *
 * 开罗 `news.txt` 24 行 + `topics.txt` 9 行是同一件事：让世界在自己转。
 * 我们只做「一条」，因为玩家每天只打开一次。
 */

/**
 * 句子口径（批 MB21′，解 P915；机器判据见 tools/gate/news_check.py --check）：
 *
 *   1. **长度**：模板字面 10–34 字（{店}{街}{段}{同行} 各按 2 字计）。一句一事，写不下就拆两条。
 *   2. **收尾**：必须以「。」结尾，一行就是一句。
 *   3. **禁词**：恭喜 / 热烈 / 喜报 / 再创 / 佳绩 / 盛大 / 火爆 / 爆款 / 突破 / 增长 /
 *      营业额 / 本店 / 你 / 您 / % / ¥ / ￥ —— 报纸不替玩家算账，也不夸自己。
 *   4. **占位符**：只许 {店} {街} {段} {同行} 四个。
 *   5. **语气**：南宁街坊口吻，只写这条街上真发生过的事；写地名（{街}、巷口、菜市、车站），
 *      不写数字、不写「本店今日营业额创新高」。
 */

export type NewsKind = "open" | "grade" | "contest" | "rival" | "street" | "pack" | "skill" | "plain";

/**
 * 报上那条「今天就管用」的乘数（批 MB20′，解 P892）。
 *
 * 三条纪律（多一条都会让它长成第二个行情系统）：
 *   1. **只挂已有出口**：`line: "demand"` 走客流（`sim/customer.ts` 的 spawnChanceAt 链，
 *      `demandPerDay` 跟着一起动），`line: "cost"` 走料钱（每碗成本里 marketCostFactor 旁边那一项）。
 *      不新增全局百分比层，也不再造第二套乘数。
 *   2. **一天就完**：只记「生效的那一个绝对日」，日子一过自己失效，不需要清理代码。
 *   3. **句子由数据拼**：面板那句「因为报上了《X》，今天客流 +8%」里的 X 与幅度
 *      全部从这四格来，界面里一个百分点都不许写死。
 */
export type NewsTag = "行情" | "政策" | "同行";
/** 乘数挂哪条已有出口：客流（进店）还是料钱（每碗成本） */
export type NewsLine = "demand" | "cost";

export interface NewsEffect {
  /** 报上那件事的短名，句子里引用（《酸笋涨价》） */
  topic: string;
  tag: NewsTag;
  line: NewsLine;
  /** 幅度：±0.06–0.12 之间，正数涨、负数跌 */
  pct: number;
  /**
   * 报上那件事额外招来/劝走的散客（批 MB21′，解 P913）：也走客流那条出口，不另开一层乘数。
   * 缺省 = 没有这一层；老档读回来没有这一格，按 newsId 回查数据表（不新增存档字段）。
   */
  attract?: number;
}

export interface NewsDef {
  id: string;
  kind: NewsKind;
  /** 报上印的那一行。{店} {街} {段} {同行} 会被替换成真实名字 */
  line: string;
  kairo: string;
  /** 这条报今天就顶用（见 NewsEffect）。没有这一格 = 只读，不改账 */
  effect?: NewsEffect;
}

export const NEWS: NewsDef[] = [
  // 开张与生意
  { id: "n_open", kind: "open", line: "{街}新开一间粉店，老板凌晨四点就起来熬汤。", kairo: "news：开店报道" },
  { id: "n_open2", kind: "open", line: "街口那家粉店挂招牌了，红纸还没撕干净。", kairo: "news：开店报道" },
  { id: "n_open3", kind: "open", line: "有人说{街}这家新店的酸笋是自己腌的。", kairo: "news：开店报道" },
  // 手上的功夫练出来了
  { id: "n_skill", kind: "skill", line: "{店}的老板把一手功夫练成了，{街}有人专门跑来学。", kairo: "news：技艺报道" },
  { id: "n_skill2", kind: "skill", line: "听说{店}那口灶现在闭着眼也烧得稳，隔壁店的人来看了两回。", kairo: "news：技艺报道" },
  // 段位
  { id: "n_grade", kind: "grade", line: "{店}评上了「{段}」，街坊说早就该评。", kairo: "news：评级报道" },
  { id: "n_grade2", kind: "grade", line: "「{段}」的牌子挂出来了，红底金字。", kairo: "news：评级报道" },
  // 赛事
  { id: "n_contest", kind: "contest", line: "{店}在市里的比赛上拿了名次，回来请街坊吃了一轮。", kairo: "news：赛事报道" },
  { id: "n_contest2", kind: "contest", line: "比赛的评委说，今年的老友味比往年正。", kairo: "news：赛事报道" },
  // 同行
  {
    id: "n_rival",
    kind: "rival",
    line: "{同行}那边最近人少了些，老板站在门口抽烟。",
    kairo: "news：同行风波",
    effect: { topic: "同行散客", tag: "同行", line: "demand", pct: 0.1, attract: 0.03 },
  },
  {
    id: "n_rival2",
    kind: "rival",
    line: "{同行}换了新锅，说是要从火候上找回来。",
    kairo: "news：同行风波",
    effect: { topic: "同行换锅", tag: "同行", line: "demand", pct: -0.06 },
  },
  {
    id: "n_rival3",
    kind: "rival",
    line: "有人看见{同行}的老板半夜还在洗灶台。",
    kairo: "news：同行风波",
    effect: { topic: "同行半夜洗灶", tag: "同行", line: "demand", pct: -0.06 },
  },
  // 街面
  {
    id: "n_street",
    kind: "street",
    line: "{街}的路灯修好了，晚上收摊的人说亮堂多了。",
    kairo: "news：街区变化",
    effect: { topic: "路灯修好", tag: "政策", line: "demand", pct: 0.06, attract: 0.04 },
  },
  {
    id: "n_street2",
    kind: "street",
    line: "街坊凑钱修的那段路，雨天终于不积水。",
    kairo: "news：街区变化",
    effect: { topic: "巷子修路", tag: "政策", line: "demand", pct: 0.06 },
  },
  { id: "n_street3", kind: "street", line: "巷口的公告栏换了新玻璃，贴的还是有线电视通知。", kairo: "news：街区变化" },
  // 政策（批 MB20′，解 P892）：上头下来的事，一贴出来今天就改了账
  {
    id: "n_policy_drain",
    kind: "street",
    line: "{街}要挖排水管，巷口的路面挖开一半，人得绕着走。",
    kairo: "news：政策通知",
    effect: { topic: "挖排水", tag: "政策", line: "demand", pct: -0.08, attract: -0.03 },
  },
  {
    id: "n_policy_night",
    kind: "street",
    line: "{街}的夜市批文下来了，晚上准摆到十点。",
    kairo: "news：政策通知",
    effect: { topic: "夜市批文", tag: "政策", line: "demand", pct: 0.1 },
  },
  {
    id: "n_policy_gas",
    kind: "street",
    line: "煤气与电费的新价目贴出来了，这个月灶上的开销要贵一点。",
    kairo: "news：政策通知",
    effect: { topic: "气电调价", tag: "政策", line: "cost", pct: 0.08 },
  },
  // 袋装
  { id: "n_pack", kind: "pack", line: "外地的亲戚打电话来，问能不能寄两袋老友粉。", kairo: "news：袋装出货" },
  { id: "n_pack2", kind: "pack", line: "车站那边有人拎着一整箱粉上车，说是带给同事。", kairo: "news：袋装出货" },
  // 兜底
  {
    id: "n_plain1",
    kind: "plain",
    line: "天要转凉了，街上喝汤的人多起来。",
    kairo: "news：日常",
    effect: { topic: "天转凉", tag: "行情", line: "demand", pct: 0.08 },
  },
  {
    id: "n_plain2",
    kind: "plain",
    line: "菜市的酸笋今天涨价，几个老板在摊前讲价。",
    kairo: "news：日常",
    effect: { topic: "酸笋涨价", tag: "行情", line: "cost", pct: 0.08 },
  },
  {
    id: "n_plain3",
    kind: "plain",
    line: "修车摊的老陈说，这条街今年比去年热闹。",
    kairo: "news：日常",
    effect: { topic: "街上热闹", tag: "行情", line: "demand", pct: 0.06, attract: 0.03 },
  },
  {
    id: "n_plain4",
    kind: "plain",
    line: "下午下了半场雨，撑伞来的客人鞋都湿了。",
    kairo: "news：日常",
    effect: { topic: "下午那场雨", tag: "行情", line: "demand", pct: -0.08 },
  },
  { id: "n_plain5", kind: "plain", line: "隔壁铺子的小孩放学又来问有没有剩下的粉。", kairo: "news：日常" },
];

export const NEWS_BY_ID: Map<string, NewsDef> = new Map(NEWS.map((n) => [n.id, n]));
export const NEWS_TOTAL = NEWS.length;
export function newsById(id: string): NewsDef | undefined {
  return NEWS_BY_ID.get(id);
}

/** 报纸上最多留几天。再多玩家也不会往回翻。 */
export const NEWS_KEEP = 5;
