import { describe, expect, it } from "vitest";
import { createInitialState, type GameState } from "./state";
import { openForBusiness } from "./setup";
import {
  hasSignature,
  openSignature,
  openedSignatures,
  signatureDailyBowls,
  signatureDrawBonus,
  signatureDrawMult,
  signatureSummary,
  signatureTakeawayEvery,
  signatureViews,
  signatureWords,
  SIGNATURE_SCOPE_WORDS,
} from "./signature";
import { SIGNATURES, SIGNATURE_BOWLS_TOTAL, SIGNATURE_BY_ID, SIGNATURE_TOTAL, signatureById } from "../data/signature";
import { spawnChanceAt } from "./customer";

function fresh(): GameState {
  const s = createInitialState("sig-player", 11);
  expect(openForBusiness(s, "alley", "测试老友粉").ok).toBe(true);
  return s;
}

/** 段位与钱都摆好（这两样是这个系统的唯一两道闸） */
function ready(grade = 10, cash = 200_000): GameState {
  const s = fresh();
  s.gradeLevel = grade;
  s.cash = cash;
  return s;
}

describe("招牌表（批 BI′）", () => {
  it("三块，段位 8 / 9 / 10，价钱与效果逐档抬高", () => {
    expect(SIGNATURE_TOTAL).toBe(3);
    expect(SIGNATURES.map((d) => d.id)).toEqual(["chaofen", "yajiao", "niunan"]);
    expect(SIGNATURES.map((d) => d.minGrade)).toEqual([8, 9, 10]);
    expect(SIGNATURES.map((d) => d.openCostYuan)).toEqual([18_000, 26_000, 34_000]);
    expect(SIGNATURES.map((d) => d.extraBowls)).toEqual([6, 7, 8]);
    expect(SIGNATURES.map((d) => d.drawBonus)).toEqual([0.03, 0.04, 0.05]);
    // 越往后越贵、越好：不许出现「后一块更便宜」这种倒挂
    for (let i = 1; i < SIGNATURES.length; i += 1) {
      expect(SIGNATURES[i]!.openCostYuan).toBeGreaterThan(SIGNATURES[i - 1]!.openCostYuan);
      expect(SIGNATURES[i]!.extraBowls).toBeGreaterThan(SIGNATURES[i - 1]!.extraBowls);
      expect(SIGNATURES[i]!.drawBonus).toBeGreaterThan(SIGNATURES[i - 1]!.drawBonus);
    }
    expect(SIGNATURE_BY_ID.size).toBe(3);
    expect(signatureById("chaofen")?.name).toBe("老友炒粉");
    expect(signatureById("nope")).toBeUndefined();
  });

  it("一块都没挂时三个出口都是恒等：0 碗、+0%、乘数恰好 1（老档逐位不变）", () => {
    const s = ready();
    expect(openedSignatures(s)).toEqual([]);
    expect(signatureDailyBowls(s)).toBe(0);
    expect(signatureDrawBonus(s)).toBe(0);
    expect(signatureDrawMult(s)).toBe(1);
    expect(signatureSummary(s)).toContain("一块都没挂");
    // 批 BN′（P559）：一块都没挂时就要说清「三块合计」这个分母
    expect(signatureSummary(s)).toContain(`三块合计约 ${SIGNATURE_BOWLS_TOTAL} 碗`);
    expect(SIGNATURE_BOWLS_TOTAL).toBe(21);
    // 老档读进来没有这一格（undefined）也是同一个结果
    delete s.signature;
    expect(signatureDailyBowls(s)).toBe(0);
    expect(signatureDrawMult(s)).toBe(1);
    expect(hasSignature(s, "chaofen")).toBe(false);
  });

  it("段位不够：拒绝、说清第几段、一分不扣", () => {
    const s = ready(7);
    const before = s.cash;
    const r = openSignature(s, "chaofen");
    expect(r.ok).toBe(false);
    expect(r.reason).toContain("第 8 段");
    expect(s.cash).toBe(before);
    expect(s.signature ?? []).toEqual([]);
  });

  it("钱不够：拒绝、说还差多少、一分不扣", () => {
    const s = ready(10, 18_000 - 1);
    const r = openSignature(s, "chaofen");
    expect(r.ok).toBe(false);
    expect(r.reason).toContain("还差");
    expect(s.cash).toBe(18_000 - 1);
    expect(s.signature ?? []).toEqual([]);
  });

  it("挂成一块：扣钱、进名单、端走的人多一成、到店率 +3%（三个数同源）", () => {
    const s = ready(10, 200_000);
    const capBefore = s.capacity;
    const everyBefore = signatureTakeawayEvery(s);
    const r = openSignature(s, "chaofen");
    expect(r.ok).toBe(true);
    expect(r.line).toContain("老友炒粉");
    expect(s.cash).toBe(200_000 - 18_000);
    expect(s.signature).toEqual(["chaofen"]);
    // 抬的是「端走的人有多少」——每 10 位 1 个 → 每 8 位 1 个
    expect(everyBefore).toBe(10);
    expect(signatureTakeawayEvery(s)).toBe(8);
    // 不碰 `state.capacity`（第一版抬错过，见 signature.ts 注释）
    expect(s.capacity).toBe(capBefore);
    expect(signatureDailyBowls(s)).toBe(6);
    expect(signatureDrawBonus(s)).toBe(0.03);
    expect(signatureDrawMult(s)).toBeCloseTo(1.03, 10);
    // 批 BN′（P559）：单块那个数是摊分，说的时候必须带合计
    expect(signatureWords(SIGNATURES[0]!)).toContain("摊分约 6 碗");
    expect(signatureWords(SIGNATURES[0]!)).toContain("三块合计 21 碗");
    expect(signatureWords(SIGNATURES[0]!)).not.toContain("每天多卖");
  });

  it("同一块挂第二次：拒绝并说已经挂上，不重复扣钱、也不重复加碗", () => {
    const s = ready(10, 200_000);
    expect(openSignature(s, "chaofen").ok).toBe(true);
    const everyOnce = signatureTakeawayEvery(s);
    const capOnce = s.capacity;
    const r = openSignature(s, "chaofen");
    expect(r.ok).toBe(false);
    expect(r.reason).toContain("已经挂上");
    expect(s.cash).toBe(200_000 - 18_000);
    expect(signatureTakeawayEvery(s)).toBe(everyOnce);
    expect(s.capacity).toBe(capOnce);
    expect(signatureDailyBowls(s)).toBe(6);
  });

  it("三块全挂：碗数与到店率相加（21 碗 · +12%），端走比例一次加够不双算", () => {
    const s = ready(11, 500_000);
    const capBefore = s.capacity;
    for (const d of SIGNATURES) expect(openSignature(s, d.id).ok).toBe(true);
    expect(s.signature).toEqual(["chaofen", "yajiao", "niunan"]);
    expect(s.cash).toBe(500_000 - (18_000 + 26_000 + 34_000));
    // 三块挂满：每 10 位 1 个 → 每 4 位 1 个（10 - 2×3 = 4，正好触到地板）
    expect(signatureTakeawayEvery(s)).toBe(4);
    expect(s.capacity).toBe(capBefore);
    expect(signatureDailyBowls(s)).toBe(21);
    expect(signatureDrawBonus(s)).toBeCloseTo(0.12, 10);
    // 纯函数，读多少次都是 4
    expect(signatureTakeawayEvery(s)).toBe(4);
    // 批 BN′（P559）：挂满时只说合计，不再补「三块挂满」那句（已经在合计里了）
    expect(signatureSummary(s)).toContain("已挂 3 块 · 合计多卖约 21 碗");
    expect(signatureSummary(s)).not.toContain("挂满约");
  });

  it("说法口径（批 BN′ / P559 + P560）：挂一块就说「已挂 1 块 · 合计」，并且有一句「只算本店这一间」", () => {
    const s = ready(10, 200_000);
    expect(openSignature(s, "chaofen").ok).toBe(true);
    const one = signatureSummary(s);
    expect(one).toContain("已挂 1 块");
    expect(one).toContain("合计多卖约 6 碗");
    // 一块的时候必须把「三块挂满是多少」一起说出来，否则 6 会被读成边际
    expect(one).toContain("三块挂满约 21 碗");
    // 分店那句是常量，面板直接渲染它（P560）
    expect(SIGNATURE_SCOPE_WORDS).toContain("只算本店这一间");
    expect(SIGNATURE_SCOPE_WORDS).toContain("分店");
  });

  it("到店率真的按 +3% 走，端走的人也从每 10 位 1 个变成每 8 位 1 个", () => {
    const s = ready(10, 200_000);
    const before = spawnChanceAt(s, 1);
    const everyBefore = signatureTakeawayEvery(s);
    expect(openSignature(s, "chaofen").ok).toBe(true);
    // 乘数只多这一层 ⇒ 比值恰好是 1.03（其它乘数都没动）
    expect(spawnChanceAt(s, 1) / before).toBeCloseTo(1.03, 10);
    // 端走密度真的宽了 —— 这条才是「每天多卖约 N 碗」兑现的地方
    expect(everyBefore).toBe(10);
    expect(signatureTakeawayEvery(s)).toBe(8);
  });

  it("没挂招牌时端走密度原样是 10（老档与四种子在挂之前逐位不变）", () => {
    const s = ready(10, 200_000);
    expect(signatureTakeawayEvery(s)).toBe(10);
    expect(openSignature(s, "chaofen").ok).toBe(true);
    // 挂上之后才变
    expect(signatureTakeawayEvery(s)).toBe(8);
  });

  it("三态 reason：已挂上 / 第 N 段才做 / 还差多少，canOpen 只在三条都过时为真", () => {
    const s = ready(8, 18_000);
    const v0 = signatureViews(s);
    expect(v0).toHaveLength(3);
    const chaofen = v0.find((v) => v.def.id === "chaofen")!;
    expect(chaofen.canOpen).toBe(true);
    expect(chaofen.reason).toBeUndefined();
    // 第 9 段的还挂不了
    expect(v0.find((v) => v.def.id === "yajiao")!.reason).toContain("第 9 段");
    // 钱刚好够第一块，第三块连段位都不够
    expect(v0.find((v) => v.def.id === "niunan")!.gradeOk).toBe(false);
    // 挂上之后变成「已挂上」
    expect(openSignature(s, "chaofen").ok).toBe(true);
    const after = signatureViews(s).find((v) => v.def.id === "chaofen")!;
    expect(after.opened).toBe(true);
    expect(after.canOpen).toBe(false);
    expect(after.reason).toBe("已挂上");
  });

  it("不认的 id：拒绝，说店里没有这块招牌", () => {
    const s = ready(11);
    const r = openSignature(s, "bogus");
    expect(r.ok).toBe(false);
    expect(r.reason).toContain("没有这块招牌");
    expect(s.cash).toBe(200_000);
  });
});
