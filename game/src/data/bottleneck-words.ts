/**
 * 批 MB3′（解 P733）：「灶不是那道闸」与「街上就这么多人」这两句事实的唯一出处。
 *
 * 为什么要有这个文件：批 OA2′ 给打烊单写了一句「灶不是瓶颈 —— 加座比加灶管用（灶一天能出 N 碗，
 * 座位只坐得下 M 碗）」，而店面页/雇工面板早在批 AV′ 就有一句同义句
 * （`src/data/crew.ts` 的「不过今天卡的不是灶：座位和街上的人先顶着天花板，多开一口火也不会多卖。」）。
 * 两处字不同、意思相同 —— 这就是本仓复发过四次的 P451 → P462 → P467 → P733 那一类病
 * （`game/tools/crew-literal.test.ts` 的 P467 判据当时就把它抓红过，是它守对了）。
 *
 * 现在两处都从这里取，**字面量只许出现在本文件里**：
 *
 * - `panel`：店面页 / 雇工面板那一段的长句（批 AV′ 的原文，一个字都没改 —— 它被快照与
 *   `crew-literal.test.ts` 钉着）；
 * - `night`：打烊单那一句的**骨架**，只许有字、不许有数字。
 *
 * 为什么 `night` 不带数字：AGENTS.md 三（数值纪律）—— 文案不产数字，读数由调用方从确定性
 * 模拟算好再拼（`capacityOf()` 的 `stove` / `seats`）。这里给骨架，主窗合并时拼成
 * 「灶不是瓶颈 —— 加座比加灶管用（灶一天能出 N 碗，座位只坐得下 M 碗）」。
 *
 * 纪律：以后谁要再说一遍这两件事（新面板、新提示、新气泡），从这里取；`crew-literal.test.ts`
 * 会扫源码，抓到第二处字面量就把测试弄红。
 */
import { DEMAND_HEAD } from "./demand";

/**
 * 语体：`panel` = 店面页 / 雇工面板里的完整长句（自带转折，可以单独成段）；
 * `night` = 打烊单那种一行读完的骨架（不带数字，读数由调用方拼在后面）。
 */
export type BottleneckRegister = "panel" | "night";

/** 「灶不是那道闸 → 该加的是座位」这条事实的两种语体 */
const STOVE_NOT_BINDING: Readonly<Record<BottleneckRegister, string>> = {
  panel: "不过今天卡的不是灶：座位和街上的人先顶着天花板，多开一口火也不会多卖。",
  night: "灶不是瓶颈 —— 加座比加灶管用",
};

/** 「三道闸都够、卡的是街上就这么多人」这条事实的两种语体 */
const DEMAND_BLOCKED: Readonly<Record<BottleneckRegister, string>> = {
  // 打烊单主句那一句早就是唯一出处（批 AQ′ 的 `DEMAND_HEAD`）—— 这里**引用**它，不抄一遍。
  panel: DEMAND_HEAD,
  night: "灶和座位都不是瓶颈 —— 街上今晚就这么些人",
};

/**
 * 「灶不是那道闸」这一句事实的唯一出处（批 MB3′，解 P733）。
 * panel = 店面页/雇工面板的长句；night = 打烊单那一句（带两个读数）。
 * 数字由调用方给（AGENTS.md 三、数值纪律：文案不产数字）。
 */
export function stoveNotBindingWords(register: BottleneckRegister): string {
  return STOVE_NOT_BINDING[register];
}

/** 「街上来的人就这么多，添什么都不多卖」的唯一出处（`demandBlocked` 那一档） */
export function demandBlockedWords(register: BottleneckRegister): string {
  return DEMAND_BLOCKED[register];
}
