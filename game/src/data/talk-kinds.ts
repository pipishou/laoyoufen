/**
 * 三类抱怨的**唯一出处**（批 KA′ 解 P678 / P680 / P682）。
 *
 * 为什么单独一个文件：批 JB′ 把「味 / 等 / 价」三类的判据同时写在两个地方 ——
 *   ① `game/src/sim/talk.test.ts` 里的 `KINDS` 表（断言每类 ≥3 句）
 *   ② `tools/gate/jb_probe.py` 里的 `KINDS` 字典（同样三行正则）
 * 两处各改一次，忘一处就一边绿一边红；而且两处都用**单字宽匹配**（`腥|咸|淡|汤`），
 * 于是「贵客临门」会被算成抱怨价钱、「我等得，你慢慢来」会被算成抱怨排队 ——
 * 这就是 P680。现在：
 *   · 词表写在这里，测试与探针**都从这里读**（探针用正则解析本文件的字符串字面量）；
 *   · 每条词可以带 `exempt`（反例），命中反例就算含关键词也不算这一类；
 *   · 句数下限 `COMPLAIN_FLOOR` 也只有这一份。
 *
 * 纪律：**这里只描述「怎么判断一句话在抱怨什么」，不放台词**。
 * 台词在 `talk.ts` 的六个池子里；一个池子多少句由 `talk.test.ts` 的配平判据管（P681）。
 */

export type ComplainKind = "taste" | "wait" | "price";

export interface ComplainKindDef {
  id: ComplainKind;
  /** 玩家看得懂的一类话，写日志与探针 detail 用 */
  label: string;
  /** 命中即算这一类：一律用**具体说法**，不用单字（单字会把别的意思吞进来） */
  words: readonly string[];
  /** 反例：句子里出现这些，就算含关键词也不算这一类 */
  exempt?: readonly string[];
}

export const COMPLAIN_KINDS: readonly ComplainKindDef[] = [
  {
    id: "taste",
    label: "味",
    words: ["腥", "有啲淡", "淡咗", "寡", "韧", "煮过龙", "煮得太软", "冻咗", "唔够热", "一口渣", "冇之前咁滑"],
    // 「咸鱼」「淡口味」这种夸人的说法不算挑刺
    exempt: ["咸鱼", "口味淡都食得"],
  },
  {
    id: "wait",
    label: "等",
    words: ["等咗", "等到", "等咁耐", "等得耐", "出碗太慢", "出得咁慢", "太慢", "慢都要", "迟"],
    // 客人说「我等得」「唔赶时间」「宁愿等」是体贴，不是抱怨排队
    exempt: ["等得", "唔赶", "唔急", "宁愿等", "等阵都"],
  },
  {
    id: "price",
    label: "价",
    words: ["贵", "加价", "几多钱", "唔值", "食唔起"],
    // 「贵客」是抬举，不是嫌贵
    exempt: ["贵客", "富贵"],
  },
];

/** 每一类至少要说得出这么多句（P681 的配平判据从这里取，别再各写一份） */
export const COMPLAIN_FLOOR = 3;

/** 这句话在抱怨哪几类（可能同时两类：又慢又贵）；不是抱怨就返回空数组 */
export function complainKindsOf(line: string): ComplainKind[] {
  const hits: ComplainKind[] = [];
  for (const def of COMPLAIN_KINDS) {
    if (!def.words.some((w) => line.includes(w))) continue;
    if ((def.exempt ?? []).some((w) => line.includes(w))) continue;
    hits.push(def.id);
  }
  return hits;
}
