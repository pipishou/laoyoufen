/**
 * 招牌（批 BI′，解 B12「中期没有新决策」）。
 *
 * 问题：段位评到第 8–11 段之后，菜单、设备、家当、门路都还在，但**没有一件是
 * 「把某样东西立起来、以后一直吃它」**——12 个月里玩家能做的只有换更贵的同类，
 * 营收曲线在段位打满那天就平了。
 *
 * 这一表给的是「门口那块木牌」：挂一块，全店从今往后有人为它专门来。
 * 三块按段位分档（第 8 / 9 / 10 段），每块**只能挂一块**意义上的三级阶梯，
 * 但三块可以都挂 —— 挂几块，来的人就多几成（`drawBonus` 相加）。
 *
 * 与其它系统的分工（不许重叠）：
 *   - 菜单（`data/menu.ts`）：今天卖哪几款、卖多少钱 —— 天天能改。
 *   - 品质 / 店底子（`data/custom.ts`）：每碗的底子 —— 买断，但只改这一碗。
 *   - **招牌（本表）**：不改任何一碗的做法，改的是「冲着你家来的有多少人」。
 *
 * 数值口径：`extraBowls` 是「日上限兜底闸 +N 碗」（与 `data/expansion.ts` 的
 * `capacity` 字段同一个闸，见 `sim/bottleneck.ts:18`）；`drawBonus` 是到店率的乘数增量。
 * 两者都是**加法、不是倍率**：招牌买的是「多一档量」，不参与任何一层百分比叠乘。
 */
export type SignatureId = "chaofen" | "yajiao" | "niunan";

export interface SignatureDef {
  id: SignatureId;
  /** 门口那块牌上写的名字 */
  name: string;
  /** 一句话是什么（钩子副行、面板都用它，不许带数字） */
  pitch: string;
  /** 开罗对照：写清这一条在开罗那里有没有对应物 */
  kairo: string;
  /** 评到第几段才准挂 */
  minGrade: number;
  /** 一口气付清的价钱 */
  openCostYuan: number;
  /** 日上限兜底闸 +N 碗 */
  extraBowls: number;
  /** 到店率 +N（0.03 = +3%） */
  drawBonus: number;
}

export const SIGNATURES: readonly SignatureDef[] = [
  {
    id: "chaofen",
    name: "老友炒粉",
    pitch: "镬气足、出锅快，专治「今天不想等」的人",
    kairo: "开罗没有「挂一块招牌」这一步，最接近的是菜单里的「人气 No.1」标记；本作把它做成花钱买断的一块牌子（[INFERRED]，照开罗的 menu popularity 反推）",
    minGrade: 8,
    openCostYuan: 18_000,
    extraBowls: 12,
    drawBonus: 0.03,
  },
  {
    id: "yajiao",
    name: "酸笋鸭脚粉",
    pitch: "酸得人记路，一条街只有你家做得出这个味",
    kairo: "开罗的招牌菜靠「配方等级」堆出来（同款练到 5 级才有名）；本作不让一锅汤无限练，改成一次性立起一块牌子（[INFERRED]）",
    minGrade: 9,
    openCostYuan: 26_000,
    extraBowls: 16,
    drawBonus: 0.04,
  },
  {
    id: "niunan",
    name: "牛腩粉",
    pitch: "料重价实，中午肯专门绕路来的那批人认这个",
    kairo: "开罗后段靠开分店拉总量；本作把「一家店怎么越卖越多」这一步留在主店，招牌就是那一步（[INFERRED]）",
    minGrade: 10,
    openCostYuan: 34_000,
    extraBowls: 20,
    drawBonus: 0.05,
  },
] as const;

export const SIGNATURE_TOTAL = SIGNATURES.length;

export const SIGNATURE_BY_ID: ReadonlyMap<string, SignatureDef> = new Map(SIGNATURES.map((d) => [d.id, d]));

export function signatureById(id: string): SignatureDef | undefined {
  return SIGNATURE_BY_ID.get(id);
}
