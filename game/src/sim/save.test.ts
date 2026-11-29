import { describe, expect, it } from "vitest";
import { deserialize, serialize } from "./save";
import { signatureDailyBowls, signatureDrawBonus, signatureTakeawayEvery } from "./signature";
import { createInitialState, makeConnectCode, SAVE_VERSION } from "./state";

describe("save", () => {
  it("序列化再反序列化得到等价状态", () => {
    const s = createInitialState("player-abc", 1234);
    const back = deserialize(serialize(s));
    expect(back).not.toBeNull();
    expect(back).toEqual(s);
  });

  it("负数现金等合法值不被误杀", () => {
    const s = createInitialState("player-neg", 5);
    s.cash = -320.5;
    const back = deserialize(serialize(s));
    expect(back?.cash).toBe(-320.5);
  });

  it("版本不匹配一律拒绝", () => {
    const s = createInitialState("player-v", 1);
    s.saveVersion = SAVE_VERSION + 1;
    expect(deserialize(serialize(s))).toBeNull();
  });

  it("坏 JSON 与结构缺失一律返回 null", () => {
    expect(deserialize("{not json")).toBeNull();
    expect(deserialize("null")).toBeNull();
    expect(deserialize("[]")).toBeNull();
    expect(deserialize(JSON.stringify({ saveVersion: SAVE_VERSION }))).toBeNull();
  });

  it("配方长度不对拒绝", () => {
    const s = createInitialState("player-recipe", 2);
    const broken = JSON.parse(serialize(s)) as Record<string, unknown>;
    (broken.recipe as Record<string, unknown>).soup = [1, 2, 3];
    expect(deserialize(JSON.stringify(broken))).toBeNull();
  });

  it("接续码是 6 位且由 playerId 唯一决定", () => {
    const code = makeConnectCode("player-fixed");
    expect(code).toHaveLength(6);
    expect(code).toMatch(/^[2-9A-HJ-NP-Z]{6}$/);
    expect(makeConnectCode("player-fixed")).toBe(code);
    expect(makeConnectCode("player-other")).not.toBe(code);
  });

  // 批 BN′（P561）：招牌那一条兜底已经写在 `save.ts` 里，但一直没人测
  // 「存进去 → 读回来」之后三个结算出口还对不对。招牌是纯函数读
  // `state.signature` 的，所以只要这个数组原样回来，端走密度 / 合计碗数 / 到店率
  // 就都回来了 —— 这条测的就是「原样回来」这件事，不绕 `openSignature`（那要摆段位与钱）。
  it("招牌：存三块 → 读回仍是三块，端走密度与合计碗数都还原（P561）", () => {
    const s = createInitialState("player-sig", 7);
    s.gradeLevel = 10;
    s.signature = ["chaofen", "yajiao", "niunan"];
    const back = deserialize(serialize(s));
    expect(back).not.toBeNull();
    // 顺序也要一致：`openedSignatures` 按表顺序读，但存回来的是玩家挂的先后
    expect(back?.signature).toEqual(["chaofen", "yajiao", "niunan"]);
    expect(signatureTakeawayEvery(back!)).toBe(4);
    expect(signatureDailyBowls(back!)).toBe(21);
    expect(signatureDrawBonus(back!)).toBeCloseTo(0.12, 10);
  });

  it("老档没有 signature 字段：读回是一块都没挂，端走密度仍是 10（P561）", () => {
    const s = createInitialState("player-oldsave", 9);
    const obj = JSON.parse(serialize(s)) as Record<string, unknown>;
    delete obj.signature;
    const back = deserialize(JSON.stringify(obj));
    expect(back).not.toBeNull();
    expect(back?.signature).toEqual([]);
    // 10 = 没挂招牌的基础密度；「兜底成 []」不许比没挂时更紧
    expect(signatureTakeawayEvery(back!)).toBe(10);
    expect(signatureDailyBowls(back!)).toBe(0);
    expect(signatureDrawBonus(back!)).toBe(0);
  });
});
