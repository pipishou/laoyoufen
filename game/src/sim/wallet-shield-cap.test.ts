import { describe, expect, it } from "vitest";
import { createInitialState, type GameState } from "./state";
import { openForBusiness } from "./setup";
import { priceWarMult, shieldedBy, rivalPrices, TASTE_SHIELD } from "./price-war";
import { walletAffordable } from "./customer";
import { CHANNEL_TASTE_CEIL } from "../data/score-table";
import { scoreRecipe } from "./score";

/**
 * P1078「最后两条通道」的回归锁（批 MB37′）
 *
 * MB36′ 把四条通道夹完了（门店分 / 菜单聚合 / 来访系数 / 容忍价），剩下两条：
 *  ① **钱包购买力** —— `arch.budget × 味道换来的容忍价`（正餐一次、加购一次）；
 *  ② **比价护盾**   —— 「味道领先 10 分，这家的价牌就不算数」。
 *
 * 两条都在读「味道」这个 0–100 的量表，而味道能算到 108（汤 100 + 粉 100 + 熟手 +2 + 手艺点 +6）。
 * 不夹的话：108 比 100 多买得起一点、多压住一条街 —— 那 8 分是**配方分上的余量**，
 * 不该在这里换成钱和客流。
 *
 * 全部是构造态（`lockedTaste` 钉死味道），一根毛都不靠替身 —— 替身味道顶 78，摸不到这条线。
 */
function fresh(): GameState {
  const s = createInitialState("cap2-player", 11);
  expect(openForBusiness(s, "alley", "测试老友粉").ok).toBe(true);
  return s;
}

/** 造一碗「味道已知」的粉（`lockedTaste` 是既有机制，MB36′ 的用例也这么造） */
function at(total: number): GameState {
  const s = fresh();
  s.menu[0]!.lockedTaste = total;
  return s;
}

describe("P1078 ① 钱包购买力（walletAffordable）", () => {
  it("味道 108 / 130 与 100 的购买力逐位相同", () => {
    const b = 12;
    const p100 = walletAffordable(b, 100);
    expect(walletAffordable(b, 108)).toBe(p100);
    expect(walletAffordable(b, 130)).toBe(p100);
    // 顶以下仍按原样算（不许把整段压平）
    expect(walletAffordable(b, 78)).toBeLessThan(p100);
    expect(walletAffordable(b, 55)).toBe(b);
  });

  it("夹的是「味道输入」，不是把预算按比例压掉", () => {
    // 100 与 108 花一样的钱，但都还花得起 1.25 倍：预算 × 1.25
    expect(walletAffordable(10, 108)).toBeCloseTo(12.5, 10);
    expect(walletAffordable(10, 100)).toBeCloseTo(12.5, 10);
    expect(CHANNEL_TASTE_CEIL).toBe(100);
  });
});

describe("P1078 ② 比价护盾（shieldedBy）", () => {
  it("味道 108 不再多压住一条街：108 与 100 判定相同", () => {
    // 同行最高 95：不夹时 108 >= 105 ⇒ true（白赚一个护盾），夹后 100 >= 105 ⇒ false
    expect(shieldedBy(108, 95)).toBe(false);
    expect(shieldedBy(108, 95)).toBe(shieldedBy(100, 95));
    // 门槛本身还在：领先满 10 分照样不看价牌
    expect(shieldedBy(100, 90)).toBe(true);
    expect(shieldedBy(100, 90 - 1)).toBe(true);
    expect(shieldedBy(100, 95)).toBe(false);
    expect(shieldedBy(108, 78)).toBe(TASTE_SHIELD <= 108 - 78);
  });

  it("整条街的比价乘数：味道 108 与 100 逐位相同", () => {
    // 青秀区两家最高味道 78 → 护盾线 88：100 与 108 都在线上（同样压住），78 在楼下
    const inQingxiu = (t: number) => {
      const s = at(t);
      s.district = "qingxiu";
      return s;
    };
    const m100 = priceWarMult(inQingxiu(100));
    const m108 = priceWarMult(inQingxiu(108));
    expect(m108).toBe(m100);
    // 两家都还在店里（护盾改的是权重，不是把同行删掉）
    expect(rivalPrices(inQingxiu(108)).length).toBe(rivalPrices(inQingxiu(100)).length);
    // 线上/线下真的不一样：取权重不同 ⇒ 乘数必须不同（否则这条判据是假的）
    expect(inQingxiu(100).menu.length).toBeGreaterThan(0);
    expect(rivalPrices(inQingxiu(108)).every((r) => r.shielded)).toBe(true);
    expect(rivalPrices(inQingxiu(78)).some((r) => r.shielded)).toBe(false);
    expect(priceWarMult(inQingxiu(78))).not.toBe(m100);
  });
});

describe("d 组：100 分以上边际为 0（主窗点名的那条）", () => {
  it("构造 108 vs 100：门店分与四维读数逐位相同，只有 total / grade 该变", () => {
    const item = fresh().menu[0]!;
    const at = (t: number) => scoreRecipe(item.recipe, item.price, "flat", { lockedTotal: t });
    const a100 = at(100);
    const a108 = at(108);
    // 门店分与四维：一个字都不许变
    expect(a108.storeScore).toBe(a100.storeScore);
    expect(a108.charm).toBe(a100.charm);
    expect(a108.valueScore).toBe(a100.valueScore);
    expect(a108.cost).toBe(a100.cost);
    // 该变的只有「总分」—— 那 8 分是配方分上的余量，看得见但不换钱。
    // 评级（grade）在 100 与 108 上**同一档**（都在最高档 ≥95），所以也不该变：
    // 这条是量出来的，不是拍的 —— 主窗问的「100 以上还有没有边际变化」，答案是「总分有、grade 没有」。
    expect(a108.total).toBe(108);
    expect(a100.total).toBe(100);
    expect(a108.grade).toBe(a100.grade);
    // 汤/粉两维本来就是配方自己的事，与 lockedTotal 无关
    expect(a108.soup).toBe(a100.soup);
    expect(a108.noodle).toBe(a100.noodle);
  });
});
