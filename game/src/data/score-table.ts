/**
 * 一碗粉怎么算分：四维常量表（MB34′ B6 表化）
 *
 * 为什么要这张表：分数公式原先散在两处 —— `sim/score.ts` 里四位小数权重与三处
 * `Math.min(100, …)`，`data/tier.ts` 里八条桶边界。调整「味道占多重」要改代码、
 * 调「几档」也要改代码，两个数还看不出是同一套口径。
 *
 * 现在只有一个地方写死：
 *  - 权重、封顶：`SCORE_DIMS`（一行一维）
 *  - 九档边界：`BUCKET_BOUNDS`（九个数 = 九段的上界，末位 = 封顶）
 *
 * 两条不许动的纪律：
 *  ① **表只放常量，不放算法**。加成一概不加在表上，也不许乘在档位上。
 *  ② **表里的 cap 是口径，不是闸门**：封顶仍由 `score.ts` 在累加前自己做
 *     （味道维允许额外 +8 的熟练度/手艺加成越过 100，这是有意留的余量，
 *     真在这里截断会把老档的分数悄悄改掉）。
 *
 * 四维取的是「客人真会说的四件事」里能算的三件 + 一件成本：
 *   味（taste）← 汤与粉合成的总分；相（look）← 魅力分；
 *   价（value）← 这个价便不便宜；本（cost）← 毛利率。
 * 而 `data/tier.ts` 的四维（味/镬/饱/相）是**读法**，九档边界与这里共用同一套。
 */

/** 进店评分（storeScore）的四维 */
export type ScoreDimId = "taste" | "look" | "value" | "cost";

export interface ScoreDim {
  /** 维 id */
  dim: ScoreDimId;
  /** 中文简称（文档、面板标题用） */
  name: string;
  /** 进 storeScore 的权重（四维之和 = 1） */
  weight: number;
  /** 这一维的封顶（分）。只是口径说明：实际截断在 score.ts 里做 */
  cap: number;
  /** 九段桶的上界（单调递增，长度 = 9，末位 = cap） */
  bucketBounds: readonly number[];
}

/**
 * 九段桶的上界：0–100 切九段，中间宽两头窄。
 *
 * 为什么共用一套：四维的九档是「同一套客人的耳朵」，味说「淡」、相说「乱」，
 * 分词的宽窄应当一样；真要按维分别调，把某一行的 bucketBounds 换成别的数组即可，
 * 读表的一侧不用改。
 */
export const BUCKET_BOUNDS: readonly number[] = [15, 28, 40, 52, 64, 76, 86, 95, 100];

export const SCORE_DIMS: readonly ScoreDim[] = [
  { dim: "taste", name: "味", weight: 0.45, cap: 100, bucketBounds: BUCKET_BOUNDS },
  { dim: "look", name: "相", weight: 0.25, cap: 100, bucketBounds: BUCKET_BOUNDS },
  { dim: "value", name: "价", weight: 0.2, cap: 100, bucketBounds: BUCKET_BOUNDS },
  { dim: "cost", name: "本", weight: 0.1, cap: 100, bucketBounds: BUCKET_BOUNDS },
];

const ROW_BY_ID: ReadonlyMap<ScoreDimId, ScoreDim> = new Map(SCORE_DIMS.map((r) => [r.dim, r]));

export function dimRow(id: ScoreDimId): ScoreDim {
  const row = ROW_BY_ID.get(id);
  if (!row) throw new Error(`score-table: 没有这一维 ${id}`);
  return row;
}

export function weightOf(id: ScoreDimId): number {
  return dimRow(id).weight;
}

export function capOf(id: ScoreDimId): number {
  return dimRow(id).cap;
}

export function boundsOf(id: ScoreDimId): readonly number[] {
  return dimRow(id).bucketBounds;
}

/**
 * 出口夹顶（批 MB36′ P1060 · 决策卡 D 档）
 *
 * 味道允许算到 108（汤 100 + 粉 100 + 熟手 +2 + 手艺点 +6），这是**显示**上的越顶，
 * 是有意留的余量（见文件头纪律 ②，`totalFinal` 不夹）。但下游有六条通道把它当
 * 0–100 用：门店分、来访系数、容忍价、两条钱包上限、比价护盾。
 * 夹顶放在**出口函数**里各夹一次，不动调用点 —— 调用点有五处，各写一遍必然漂移。
 *
 * 三个常量就是「这一批的三个出口」，不许在别处再写 `Math.min(100, …)` 的字面量：
 *  - `STORE_SCORE_CAP`   门店分（每碗 `storeScore` 与菜单聚合 `menuStoreScore` 两个出口都夹）
 *  - `TOLERANCE_TASTE_CAP` 容忍价的「味道输入」上限（`priceTolerance` 文档写的就是「味道 100 = 敢贵 25%」）
 *  - `TASTE_FACTOR_CAP`  来访系数上限（`customer.ts` 注释写死 0.7/1.0/1.3 三点，夹到 1.3 是照注释办事）
 *
 * 为什么不是 `capOf("taste")`：那一个数是**每一维的封顶**（含 108 的余量口径），
 * 这三个是**出口口径**；两者今天同为 100，但它们是两件事，将来一句话就能分开改。
 */
export const STORE_SCORE_CAP = 100;
export const TOLERANCE_TASTE_CAP = 100;
export const TASTE_FACTOR_CAP = 1.3;

/**
 * 味道喂进「钱包购买力」与「比价护盾」这两条通道时的天花板（批 MB36′ 记的 P1078）。
 *
 * 数值与 `capOf("taste")` 同为 100，但**语义不同**，所以单独命名、不从 `capOf` 取：
 *  - `capOf("taste")` 是「这一维最多多少分」（含 108 的余量口径，是**分数**的事）；
 *  - 这个是「下游按 0–100 读味道」（是**常识刻度**的事：一个 0–100 的量表被喂进
 *    「味道 100 = 敢贵 25%」「领先 10 分就不看价牌」这种门槛判断）。
 * 今天两者同为 100；哪天维度满分改成 120，这两条通道**仍然该按 0–100 读**，
 * 谁也不用去改它们 —— 这就是为什么分开写。
 */
export const CHANNEL_TASTE_CEIL = 100;

/**
 * 0–100 → 第 1…9 档（落在哪一段桶里）。
 *
 * 口径：**第一个「值小于它」的上界所在段**；越界向上归最后一档，非有限值归第 1 档
 * （与 `tier.ts` 的旧实现逐值等价，含 NaN）。
 */
export function bucketOf(value: number, bounds: readonly number[] = BUCKET_BOUNDS): number {
  const v = Number.isFinite(value) ? value : 0;
  for (let i = 0; i < bounds.length; i += 1) {
    if (v < bounds[i]!) return i + 1;
  }
  return bounds.length;
}

/**
 * 加权总分（storeScore）。
 *
 * 只做乘加，**不截断**：各维的封顶在调用前各自做完（见文件头纪律 ②），
 * 顺序固定按 `SCORE_DIMS`（味 → 相 → 价 → 本），保证浮点结合顺序与旧写法逐位一致。
 */
export function scoreOf(values: Readonly<Record<ScoreDimId, number>>): number {
  let sum = 0;
  for (const row of SCORE_DIMS) sum += values[row.dim] * row.weight;
  return sum;
}
