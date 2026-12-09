// 批 MB20′ / P890：三件关键摆设能选位 —— 数据表自证 + 布局真的挪格 + 两个已有出口真的动。
//
// 这一批的口径先定死在三处，测试就钉这三处：
//   ① 候选格必须在真格子表里、且同类（不能选一个不存在的位子）；
//   ② 每件三个位子的总和恒 0，且**默认那条正好是 0** —— 没动过手的玩家经济一格不变；
//   ③ 选边是交换（进店↑耐心↓），三件同边另有 +2%，夹着摆没有。
// 另外还钉「布局真的挪格」（不只是改个数字）与「存档坏值丢掉」。
import { describe, expect, it } from "vitest";

import { FIXTURES, FIXTURE_LINE_PCT, SLOTS, fixtureById } from "../src/data/slots";
import { createInitialState } from "../src/sim/state";
import { deserialize, serialize } from "../src/sim/save";
import {
  fixtureBonus,
  fixturePlaced,
  fixturePos,
  fixtureSummary,
  layoutOf,
  setFixturePos,
  slotAttractMult,
  slotPatienceMult,
} from "../src/sim/slots";

const fresh = () => createInitialState("p890", 11);

describe("P890 · 三件摆设的候选位（数据层自证）", () => {
  // 批 MB21′（副窗 fork45 解 P901）：件数从三件长到五件（雨棚 / 灯笼）——
  // 原来这里写死三件，加件就红；改成本批该有的五件，往后再加件照样要显式改这一行。
  it("五件，各有三个候选位，且都落在真格子上、同类、互不重合", () => {
    expect(FIXTURES.map((f) => f.id)).toEqual(["sign", "wok", "prep", "awning", "lantern"]);
    for (const fx of FIXTURES) {
      expect(fx.positions).toHaveLength(3);
      for (const p of fx.positions) {
        const cell = SLOTS.find((s) => s.x === p.x && s.y === p.y);
        expect(cell, `${fx.id}/${p.id} 的 (${p.x},${p.y}) 不在 SLOTS 里`).toBeTruthy();
        expect(cell!.kind).toBe(fx.kind);
      }
      const keys = new Set(fx.positions.map((p) => `${p.x},${p.y}`));
      expect(keys.size).toBe(3);
      // 三件之间也不许抢同一格
      const kinds = new Set(fx.positions.map((p) => `${p.x},${p.y}`));
      expect(kinds.size).toBe(fx.positions.length);
    }
  });

  it("每件三个位子的总和恒 0，且第一个（默认）那条正好是 0", () => {
    for (const fx of FIXTURES) {
      const sums = fx.positions.map((p) => Number((p.attractPct + p.patiencePct).toFixed(6)));
      expect(new Set(sums), `${fx.id} 三个位子的总和是 ${sums.join(" / ")}`).toEqual(new Set([0]));
      const dflt = fx.positions[0]!;
      expect(dflt.attractPct, `${fx.id} 默认位不该白送进店`).toBe(0);
      expect(dflt.patiencePct, `${fx.id} 默认位不该白送耐心`).toBe(0);
      expect(dflt.side).toBe("middle");
    }
    expect(FIXTURE_LINE_PCT).toBeCloseTo(0.02, 6);
  });

  it("每个位子都有名字、短标签、偏向与一句「好在哪亏在哪」（面板直接用）", () => {
    for (const fx of FIXTURES) {
      for (const p of fx.positions) {
        expect(p.name.length).toBeGreaterThan(0);
        expect(p.short.length).toBeGreaterThan(0);
        expect(p.note.length).toBeGreaterThan(8);
        expect(["front", "middle", "back"]).toContain(p.side);
      }
      expect(fx.line.length).toBeGreaterThan(8);
    }
  });
});

describe("P890 · 选位改的是布局，不只是数字", () => {
  it("老灶挪到靠里那口之后，96 格里被占的那一格跟着挪", () => {
    const s = fresh();
    expect(fixturePos(s, "wok").id).toBe("middle");
    const before = layoutOf(s);
    const midCell = before.cells.find((c) => c.x === 4 && c.y === 0)!;
    expect(midCell.filled).toBe(true);
    expect(midCell.label).toBe("老灶");

    expect(setFixturePos(s, "wok", "inner")).toBe(true);
    expect(fixturePos(s, "wok").id).toBe("inner");
    const after = layoutOf(s);
    const innerCell = after.cells.find((c) => c.x === 10 && c.y === 0)!;
    expect(innerCell.filled).toBe(true);
    expect(innerCell.label).toBe("老灶");
    const old = after.cells.find((c) => c.x === 4 && c.y === 0)!;
    expect(old.label).not.toBe("老灶");
  });

  it("没买的件不占格：开局只有老灶（灶口 1 口），案台与招牌要等买了才上场", () => {
    const s = fresh();
    const l = layoutOf(s);
    const fxCells = l.cells.filter((c) => ["招牌", "老灶", "案台"].includes(c.label));
    expect(fxCells.map((c) => c.label)).toEqual(["老灶"]);
    // 没占格就不许把 used 顶过 cap（这是「门面 1/0」那种自相矛盾读数的根）
    for (const kind of ["stove", "table", "prep", "front"] as const) {
      expect(l.used[kind]).toBeLessThanOrEqual(l.cap[kind]);
    }
    expect(l.used.prep).toBe(0);
    expect(l.used.front).toBe(0);
  });

  it("买了案台与门面件之后：三件各占一格、互不重合，used 仍等于「真摆上的格数」", () => {
    const s = fresh();
    s.equipment.bench = 2;
    s.gear = [...(s.gear ?? []), "banner", "lucky_statue"];
    const l = layoutOf(s);
    const fxCells = l.cells.filter((c) => ["招牌", "老灶", "案台"].includes(c.label));
    // sort() 按 UTF-16 码位排（招 U+62DB < 案 U+6848 < 老 U+8001），不是拼音序
    expect(fxCells.map((c) => c.label).sort()).toEqual(["招牌", "案台", "老灶"]);
    expect(new Set(fxCells.map((c) => `${c.x},${c.y}`)).size).toBe(3);
    for (const kind of ["stove", "prep", "front"] as const) {
      expect(l.used[kind]).toBe(l.cells.filter((c) => c.kind === kind && c.filled).length);
    }
  });

  it("没买的件即使先选了位子，也不给加成（fixturePlaced 是这道门）", () => {
    const s = fresh();
    expect(fixturePlaced(s, "sign")).toBe(false);
    expect(fixturePlaced(s, "prep")).toBe(false);
    expect(fixturePlaced(s, "wok")).toBe(true);
    setFixturePos(s, "sign", "alley");
    setFixturePos(s, "prep", "door");
    // 只有老灶（默认居中 0/0）在算 ⇒ 两个出口都不动
    expect(fixtureBonus(s).attractPct).toBe(0);
    expect(fixtureBonus(s).patiencePct).toBe(0);
    expect(slotAttractMult(s)).toBe(1);
    expect(slotPatienceMult(s)).toBe(1);
    // 买了之后同一个位子立刻生效
    s.gear = [...(s.gear ?? []), "banner"];
    expect(fixturePlaced(s, "sign")).toBe(true);
    expect(fixtureBonus(s).attractPct).toBeCloseTo(0.04, 6);
  });

  it("认不出的件 / 认不出的位子：返回 false 且状态一格不动", () => {
    const s = fresh();
    const snap = JSON.stringify(s.venue.fixtures ?? {});
    expect(setFixturePos(s, "table", "door")).toBe(false);
    expect(setFixturePos(s, "wok", "nowhere")).toBe(false);
    expect(setFixturePos(s, "", "")).toBe(false);
    expect(JSON.stringify(s.venue.fixtures ?? {})).toBe(snap);
    expect(fixturePos(s, "wok").id).toBe("middle");
  });
});

describe("P890 · 两个已有出口真的动（一涨一落）", () => {
  it("招牌挂巷口：进店更高、耐心更低；挂街尾反过来；正门在中间", () => {
    const alley = fresh();
    alley.gear = [...(alley.gear ?? []), "banner"];
    setFixturePos(alley, "sign", "alley");
    const tail = fresh();
    tail.gear = [...(tail.gear ?? []), "banner"];
    setFixturePos(tail, "sign", "tail");
    const main = fresh();
    main.gear = [...(main.gear ?? []), "banner"];

    expect(slotAttractMult(alley)).toBeGreaterThan(slotAttractMult(main));
    expect(slotAttractMult(tail)).toBeLessThan(slotAttractMult(main));
    expect(slotPatienceMult(tail)).toBeGreaterThan(slotPatienceMult(main));
    expect(slotPatienceMult(alley)).toBeLessThan(slotPatienceMult(main));
  });

  it("三件都往门口摆：进店再 +2%；三件都往后头摆：耐心再 +2%；夹着摆没有", () => {
    const front = fresh();
    front.equipment.bench = 2;
    front.gear = [...(front.gear ?? []), "banner"];
    setFixturePos(front, "sign", "alley");
    setFixturePos(front, "wok", "door");
    setFixturePos(front, "prep", "door");
    const fb = fixtureBonus(front);
    // 门口三件：招牌 +4 / 老灶 −4 / 案台 +4 = +4%，再加同边那条 +2% ⇒ +6%
    expect(fb.attractPct).toBeCloseTo(0.06, 6);
    expect(fb.patiencePct).toBeCloseTo(-0.04, 6);
    expect(fb.line).toContain("都往门口摆");

    const back = fresh();
    back.equipment.bench = 2;
    back.gear = [...(back.gear ?? []), "banner"];
    setFixturePos(back, "sign", "tail");
    setFixturePos(back, "wok", "inner");
    setFixturePos(back, "prep", "near_stove");
    const bb = fixtureBonus(back);
    expect(bb.line).toContain("都往后头摆");
    expect(bb.patiencePct).toBeGreaterThan(0);

    const mixed = fresh();
    setFixturePos(mixed, "sign", "alley");
    expect(fixtureBonus(mixed).line).toContain("夹着摆");
  });

  it("默认状态：两个出口一格不动（1 / 1），这是「没动过手不加不减」的硬证据", () => {
    const s = fresh();
    expect(fixtureBonus(s).attractPct).toBe(0);
    expect(fixtureBonus(s).patiencePct).toBe(0);
    expect(slotAttractMult(s)).toBe(1);
    expect(slotPatienceMult(s)).toBe(1);
  });

  it("抬头那句把五件的位置都说出来（面板直接显示）", () => {
    const s = fresh();
    const words = fixtureSummary(s);
    // 前三件是批 MB20′ 的；后两件是批 MB21′（P901）加的 —— 都在默认位时说「在中间」。
    expect(words).toContain("招牌在正门 · 老灶在居中那口 · 案台在摆在中间");
    expect(words).toContain("雨棚在搭在中间");
    expect(words).toContain("灯笼在挂在中间");
    setFixturePos(s, "prep", "door");
    expect(fixtureSummary(s)).toContain("案台在摆到门口");
  });
});

describe("P890 · 存档：坏值丢掉、老档退回默认位", () => {
  it("认识的位置能存下来再读回来", () => {
    const s = fresh();
    setFixturePos(s, "sign", "tail");
    setFixturePos(s, "prep", "door");
    const back = deserialize(serialize(s))!;
    expect(back.venue.fixtures).toEqual({ sign: "tail", prep: "door" });
    expect(fixturePos(back, "sign").id).toBe("tail");
  });

  it("存档里写了不认识的位置 / 不认识的件：一律丢掉，回默认位", () => {
    const s = fresh();
    const raw = JSON.parse(serialize(s)) as Record<string, unknown>;
    (raw.venue as Record<string, unknown>).fixtures = {
      sign: "moon",
      wok: "door",
      prep: 42,
      table: "door",
    };
    const back = deserialize(JSON.stringify(raw))!;
    expect(back.venue.fixtures).toEqual({ wok: "door" });
    expect(fixturePos(back, "sign").id).toBe("main");
    expect(fixturePos(back, "prep").id).toBe("middle");
  });

  it("老档完全没有 fixtures 这个键：照读，三件都在默认位", () => {
    const s = fresh();
    const raw = JSON.parse(serialize(s)) as Record<string, unknown>;
    delete (raw.venue as Record<string, unknown>).fixtures;
    const back = deserialize(JSON.stringify(raw))!;
    expect(back.venue.fixtures).toEqual({});
    expect(fixtureById("sign")!.positions[0]!.id).toBe(fixturePos(back, "sign").id);
  });
});
