/**
 * 灶位那几句话只许有一个出处（批 AT′ 解 P462；批 AU′ 解 P465 / P467）。
 *
 * 批 AR′ 给店面页写了一句、批 AS′ 给打烊单又写了一短句 —— 两处字不同、意思相同，
 * 明天改一处忘一处就是 P451 复发。这一组测试扫源码，盯着六件事：
 *
 * ① 「口起没人看」只许在 `src/data/crew.ts` 出现（模板给了参数，别处只能调）；
 * ② 「每一口灶都烧得上」同理；
 * ③ **头也同源**（P465）：「个人掌勺」只在 `data/crew.ts` 出现一次，
 *    长短两种语体共用 `headWords`，不是两段手写的数字拼接；
 * ④ 打烊单短句与面板长句共用同一个核心（去掉尾巴就相等）；
 * ⑤ **副句与价钱句同样收进来**（P467）：`今天卡的不是灶` / `今天有人来问工` /
 *    `人手槽还差` / `今天没有煮粉的来问工` 四句各只许有一处出处
 *    （`今天卡的不是灶` 自批 MB3′ / P733 起在 `src/data/bottleneck-words.ts`，其余在 `data/crew.ts`）；
 * ⑥ 这些句子都不带「买 / 推荐 / 划算」这类劝购词，价钱只在 `cost` 里
 *    （数字只来自确定性模拟，文案不产数字）。
 *
 * 放在 `tools/` 而不是 `src/`：要读盘就得用 `node:fs`，本仓没装 `@types/node`，
 * `tsc` 盯 `src` 会报 TS2591（`demand-literal.test.ts` 踩过同一个坑）。
 */
import { readdirSync, readFileSync, statSync } from "node:fs";
import { dirname, join, relative, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";
import {
  bowlGainWords,
  crewCostWords,
  crewFitWords,
  crewGapWords,
  crewGateWords,
  crewNoneWords,
  crewNoHandsWords,
  crewWhyWords,
} from "../src/data/crew";
import { demandBlockedWords, stoveNotBindingWords } from "../src/data/bottleneck-words";

const HERE = dirname(fileURLToPath(import.meta.url));
const SRC = resolve(HERE, "..", "src");
const SELF = resolve(SRC, "data", "crew.ts");
/**
 * 批 MB3′（解 P733）：「灶不是那道闸」那句话搬去了 `bottleneck-words.ts`（唯一出处）。
 * 从此**两个家**都算「模板所在处」，别处再出现字面量就算抄写。
 */
const WORDS = resolve(SRC, "data", "bottleneck-words.ts");
const HOMES = [SELF, WORDS];

function walk(dir: string, out: string[] = []): string[] {
  for (const name of readdirSync(dir)) {
    const p = join(dir, name);
    if (statSync(p).isDirectory()) walk(p, out);
    else if (p.endsWith(".ts") || p.endsWith(".css")) out.push(p);
  }
  return out;
}

/** 去掉注释（注释里写「这一句和打烊单那句说的是同一件事」是给人看的，不算抄写） */
function codeOnly(text: string): string {
  return text
    .replace(/\/\*[\s\S]*?\*\//g, "")
    .split("\n")
    .filter((line) => !/^\s*(\/\/|\*)/.test(line))
    .join("\n");
}

const FILES = walk(SRC).filter((p) => !HOMES.includes(p) && !p.endsWith(".test.ts"));

/** 哪几个文件里出现了这句话（空数组 = 只有一处出处） */
function copiedElsewhere(sentence: string): string[] {
  return FILES.filter((p) => codeOnly(readFileSync(p, "utf8")).includes(sentence)).map((p) =>
    relative(SRC, p),
  );
}

describe("灶位那句话只有一个出处（P462 / P465 / P467）", () => {
  it("缺口句与富余句各只有一份模板", () => {
    expect(copiedElsewhere("口起没人看"), "这几处又抄了一遍「第 N 口起没人看」").toEqual([]);
    expect(copiedElsewhere("每一口灶都烧得上"), "这几处又抄了一遍「每一口灶都烧得上」").toEqual(
      [],
    );
  });

  it("头也同源：数字只在 data/crew.ts 里拼一次（P465）", () => {
    // 「个人掌勺」是头的后半截；两段手写时它会出现两次（面板一处、打烊单一处）
    expect(copiedElsewhere("个人掌勺"), "这几处又自己拼了一遍「几个人掌勺」").toEqual([]);
    // 长短两句的数字必须一致 —— 同源才可能一致
    const long = crewGapWords(5, 2);
    const short = crewGapWords(5, 2, true);
    expect(long).toContain("5 口");
    expect(short).toContain("5 口");
    expect(long).toContain("2 个人掌勺");
    expect(short).toContain("2 个人掌勺");
  });

  it("打烊单短句与面板长句共用同一个核心，只是头尾不同", () => {
    const long = crewGapWords(3, 1);
    const short = crewGapWords(3, 1, true);
    expect(short).not.toBe(long);
    // 两句都带同一截核心（第 N 口起没人看）—— 这一截只写了一次
    const core = "—— 第 2 口起没人看";
    expect(long).toContain(core);
    expect(short).toContain(core);
    // 只有面板那句带尾巴；打烊单那一行放不下
    expect(long.endsWith("，火开不起来")).toBe(true);
    expect(short.includes("火开不起来")).toBe(false);
  });

  it("副句与价钱句也只有一处出处（P467）", () => {
    expect(copiedElsewhere("今天卡的不是灶"), "这几处又抄了一遍「卡的不是灶」").toEqual([]);
    expect(copiedElsewhere("今天有人来问工"), "这几处又抄了一遍「今天有人来问工」").toEqual([]);
    expect(copiedElsewhere("人手槽还差"), "这几处又抄了一遍「人手槽还差」").toEqual([]);
    expect(copiedElsewhere("今天没有煮粉的来问工"), "这几处又抄了一遍「没人来问工」").toEqual(
      [],
    );
    // 模板本身还得真的能出这四句
    expect(crewWhyWords(false, 0)).toContain("今天卡的不是灶");
    expect(crewGateWords({ need: 800, short: 500 })).toContain("人手槽还差 500 位累计接待");
    expect(crewNoneWords()).toBe("今天没有煮粉的来问工");
  });

  it("「灶不是那道闸」搬到了 bottleneck-words.ts：crew.ts 里一个字都不许留（P733）", () => {
    // 批 MB3′：同一句事实以前在 `crew.ts` 与打烊单的 `waitClause` 各写一遍。
    // 现在字面量只许在 `bottleneck-words.ts` 出现一次，`crew.ts` 只许调函数。
    const crewCode = codeOnly(readFileSync(SELF, "utf8"));
    expect(crewCode.includes("今天卡的不是灶"), "crew.ts 里还留着那句话的字面量").toBe(false);
    expect(crewCode.includes("多开一口火也不会多卖"), "crew.ts 里还留着那句话的字面量").toBe(
      false,
    );
    // 新家：那句话只抄了一次，且面板语体与批 AV′ 的原文逐字相同
    const wordsCode = codeOnly(readFileSync(WORDS, "utf8"));
    expect(wordsCode.split("今天卡的不是灶").length - 1).toBe(1);
    expect(stoveNotBindingWords("panel")).toBe(
      "不过今天卡的不是灶：座位和街上的人先顶着天花板，多开一口火也不会多卖。",
    );
    // 调用点真的从新家取（不是自己又写了一遍）
    expect(crewWhyWords(false, 0)).toBe(stoveNotBindingWords("panel"));
    // 打烊单那一档只给骨架：不许带数字（读数由调用方拼，AGENTS.md 三）
    expect(stoveNotBindingWords("night")).not.toMatch(/\d/);
    expect(stoveNotBindingWords("night")).toContain("加座比加灶管用");
    expect(demandBlockedWords("night")).not.toMatch(/\d/);
    // 「街上就这么多人」那一句仍旧只有 `demand.ts` 一个出处（本模块只是引用常量）
    expect(demandBlockedWords("panel")).toBe("街上就这么多人 —— 店里再添什么也卖不动");
  });

  it("厨房不是最紧那道时，价钱后面带前提（P466）", () => {
    const hire = { name: "阿强", skill: 3, wage: 150, fee: 300, monthly: 3262 };
    const binds = crewCostWords(hire, true);
    const loose = crewCostWords(hire, false);
    expect(binds).toContain("日薪 ¥150");
    expect(binds).toContain("介绍费 ¥300（一次）");
    expect(binds).not.toContain("厨房不是最紧");
    expect(loose.startsWith(binds)).toBe(true);
    expect(loose).toContain("厨房不是最紧那道");
  });

  it("副句把「这口火值几碗」说出来：差一点与差很远不同一句（P470 / P473）", () => {
    const near = crewWhyWords(true, 5.45);
    const far = crewWhyWords(true, 30.2);
    const off = crewWhyWords(false, 0);
    expect(near).toContain("今天卡的就是灶");
    // 批 AW′（P473）：五碗这个量级保留一位小数 —— 5.45 写「5.5 碗」，5.4 写「5.4 碗」
    expect(near).toContain("约多卖 5.5 碗");
    expect(crewWhyWords(true, 5.4)).toContain("约多卖 5.4 碗");
    expect(near).not.toBe(crewWhyWords(true, 5.4));
    expect(far).toContain("约多卖 30 碗");
    expect(near).not.toBe(far);
    expect(off).toContain("多开一口火也不会多卖");
    // 不到一碗时不许糊成「1 碗」（那是假话），也不许写「0 碗」
    expect(crewWhyWords(true, 0.6)).toContain("约多卖 不到 1 碗");
    expect(crewWhyWords(true, 0)).not.toContain("0 碗");
  });

  it("取整只有一条规则：十碗以内带小数、十碗以上取整（P473）", () => {
    expect(bowlGainWords(0.6)).toBe("不到 1 碗");
    expect(bowlGainWords(1)).toBe("1 碗");
    expect(bowlGainWords(5)).toBe("5 碗");
    expect(bowlGainWords(5.4)).toBe("5.4 碗");
    expect(bowlGainWords(5.45)).toBe("5.5 碗");
    expect(bowlGainWords(9.4)).toBe("9.4 碗");
    expect(bowlGainWords(9.95)).toBe("10 碗");
    expect(bowlGainWords(30.2)).toBe("30 碗");
    // 负值（理论上不该出现）当 0 处理，不许写「-1 碗」
    expect(bowlGainWords(-3)).toBe("不到 1 碗");
  });

  it("副句里的人也得点名技能：技能变了句子跟着变（P472）", () => {
    const one = crewWhyWords(true, 4.2, 1);
    const five = crewWhyWords(true, 6.8, 5);
    expect(one).toContain("技能 1");
    expect(five).toContain("技能 5");
    expect(one).toContain("约多卖 4.2 碗");
    expect(one).not.toBe(five);
    // 今天没人在问工时落回「多一个人」的说法，不许编一个技能等级
    const nobody = crewWhyWords(true, 4.2, null);
    expect(nobody).toContain("多一个人约多卖");
    expect(nobody).not.toContain("技能");
  });

  it("价钱句的「雇了能多卖吗」必须由调用方算好传进来（P471）", () => {
    // `Function.length` 只数第一个默认参数之前的形参：带默认值时是 1
    expect(crewCostWords.length).toBe(2);
    const hire = { name: "阿强", skill: 3, wage: 150, fee: 300, monthly: 3262 };
    expect(crewCostWords(hire, true)).not.toContain("换不来更多的碗");
    expect(crewCostWords(hire, false)).toContain("换不来更多的碗");
  });

  it("数字由调用方给：换一组数字句子跟着变", () => {
    expect(crewGapWords(4, 2, true)).toBe("灶 4 口，只有 2 个人掌勺 —— 第 3 口起没人看");
    expect(crewFitWords(2, 2)).toBe("灶位 2 口，能开火 2 口 —— 人手够，每一口灶都烧得上");
  });

  it("不劝购：主句与副句都不带钱和推荐词", () => {
    for (const text of [crewGapWords(3, 1), crewGapWords(3, 1, true), crewFitWords(3, 3)]) {
      expect(text).not.toMatch(/¥|元|买|推荐|建议|划算/);
    }
    for (const text of [crewWhyWords(true, 0), crewWhyWords(false, 0), crewWhyWords(false, 20), crewNoneWords()]) {
      expect(text).not.toMatch(/¥|元|买|推荐|建议|划算/);
    }
  });

  it("打烊单前缀与 hud.css 对得上（那一行确实存在）", () => {
    const css = readFileSync(resolve(SRC, "ui", "hud.css"), "utf8");
    expect(css).toContain('[data-crew-line]::before{content:"灶位 · "}');
  });

  it("「今天没人来问工」与「抬不动」那两句也只许有一处出处（P476 / P477 / P480）", () => {
    expect(copiedElsewhere("只能靠现有的人往上长"), "这几处又自己写了一遍养人那条路").toEqual([]);
    expect(copiedElsewhere("再带一手也快不了"), "这几处又抄了一遍「养人也抬不动」").toEqual([]);
    expect(copiedElsewhere("补一位进来也抬不动"), "这几处又抄了一遍「补上也抬不动」").toEqual([]);
  });

  it("抬不动的时候一个数字都不许出现（P476）", () => {
    // 批 AW′ 留下的缝：`bowlGainWords(0)` 老实写「不到 1 碗」，
    // 可把它塞进「这口灶就烧得上了（约多卖 不到 1 碗）」里，前后半句互相打脸
    const thin = crewWhyWords(true, 0.3, 3);
    expect(thin).toContain("抬不动");
    expect(thin).not.toMatch(/\d/);
    expect(thin).not.toContain("不到 1 碗");
    const stuck = crewNoHandsWords(0);
    expect(stuck).not.toMatch(/\d/);
    expect(stuck).toContain("再带一手也快不了");
    // 抬得动时照旧报碗数，且报的是取整后的那一份
    expect(crewWhyWords(true, 5.45, 3)).toContain("约多卖 5.5 碗");
    expect(crewNoHandsWords(32.83)).toContain("约多卖 33 碗");
  });
});
