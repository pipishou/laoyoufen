// 批 MB21′ / P901–P904：可选位从三件做到五件、加成随店面扩建缩放、一键回默认、手册多一页。
//
// 四条纪律在这一份里各钉一处：
//   ① 五件、每件三个位子、落在真格子且同类、跨件不抢格；
//   ② 每件三位总和恒 0、默认位正好 0 —— 缩放之后仍然恒 0（任意扩建档）；
//   ③ 新两件「没到手不占格、不给加成」（走 slotWant + fixtureGateOpen）；
//   ④ 数字不许手写：手册那一页的占比与位子名从 FIXTURES 表里取。
import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";

import {
  FIXTURES,
  FIXTURE_ALL_ID,
  FIXTURE_ALL_POS,
  FIXTURE_LINE_PCT,
  FIXTURE_SCALE_PER_LEVEL,
  SLOTS,
  fixtureById,
} from "../src/data/slots";
import { MANUAL_PAGES, manualPageById } from "../src/data/manual";
import { createInitialState } from "../src/sim/state";
import {
  fixtureBlocked,
  fixtureBonus,
  fixtureGateOpen,
  fixturePlaced,
  fixturePos,
  fixturePosPct,
  fixtureScale,
  fixtureSummary,
  layoutOf,
  setFixturePos,
  slotAttractMult,
  slotPatienceMult,
  slotWant,
} from "../src/sim/slots";

const fresh = () => createInitialState("p901", 11);
/** 把门打开：雨棚跟第 3 档扩建，灯笼跟第 5 段 */
const opened = () => {
  const s = fresh();
  s.venue.expansion = 3;
  s.gradeLevel = 5;
  return s;
};
const near = (v: number) => Number(v.toFixed(6));

describe("P901 · 五件摆设的候选位（数据层自证）", () => {
  it("至少五件，且老三件还在最前面（面板抬头与老探针的子串都靠这个顺序）", () => {
    expect(FIXTURES.length).toBeGreaterThanOrEqual(5);
    expect(FIXTURES.slice(0, 3).map((f) => f.id)).toEqual(["sign", "wok", "prep"]);
    expect(FIXTURES.map((f) => f.id)).toContain("awning");
    expect(FIXTURES.map((f) => f.id)).toContain("lantern");
  });

  it("每件三个位子：落在真格子上、同类、跨件也不抢同一格", () => {
    const seen = new Map<string, string>();
    for (const fx of FIXTURES) {
      expect(fx.positions).toHaveLength(3);
      for (const p of fx.positions) {
        const cell = SLOTS.find((s) => s.x === p.x && s.y === p.y);
        expect(cell, `${fx.id}/${p.id} 的 (${p.x},${p.y}) 不在 SLOTS 里`).toBeTruthy();
        expect(cell!.kind).toBe(fx.kind);
        const key = `${p.x},${p.y}`;
        expect(seen.has(key), `${key} 被 ${seen.get(key)} 与 ${fx.id} 同时占用`).toBe(false);
        seen.set(key, fx.id);
      }
    }
  });

  it("每件三位总和恒 0，且第一条（默认）正好 0/0、side=middle", () => {
    for (const fx of FIXTURES) {
      const sums = fx.positions.map((p) => near(p.attractPct + p.patiencePct));
      expect(new Set(sums), `${fx.id} 三个位子的总和是 ${sums.join(" / ")}`).toEqual(new Set([0]));
      const dflt = fx.positions[0]!;
      expect(dflt.attractPct, `${fx.id} 默认位不该白送进店`).toBe(0);
      expect(dflt.patiencePct, `${fx.id} 默认位不该白送耐心`).toBe(0);
      expect(dflt.side).toBe("middle");
    }
  });

  it("每个位子都有名字、短标签、偏向与一句「好在哪亏在哪」", () => {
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

  it("新两件各带一道「有没有」的门，并写清了为什么是这一档", () => {
    for (const id of ["awning", "lantern"] as const) {
      const gate = fixtureById(id)!.gate;
      expect(gate, `${id} 缺 gate`).toBeTruthy();
      expect(gate!.why.length).toBeGreaterThan(8);
      expect(["expansion", "grade"]).toContain(gate!.kind);
    }
    // 老三件没有门：它们只看「买没买」
    for (const id of ["sign", "wok", "prep"] as const) expect(fixtureById(id)!.gate).toBeUndefined();
  });
});

describe("P901 · 没到手不占格、不给加成；到手之后 96 格里认得出它", () => {
  it("开局：门没开 ⇒ 不占格、不进加成", () => {
    const s = fresh();
    expect(fixtureGateOpen(s, "awning")).toBe(false);
    expect(fixtureGateOpen(s, "lantern")).toBe(false);
    expect(fixturePlaced(s, "awning")).toBe(false);
    expect(fixturePlaced(s, "lantern")).toBe(false);
    const labels = layoutOf(s).cells.map((c) => c.label);
    expect(labels).not.toContain("雨棚");
    expect(labels).not.toContain("灯笼");
    expect(fixtureBonus(s).attractPct).toBe(0);
    expect(fixtureBonus(s).patiencePct).toBe(0);
  });

  it("门开了：两件各占一格，格子上标的是它们自己的名字", () => {
    const s = opened();
    expect(fixtureGateOpen(s, "awning")).toBe(true);
    expect(fixtureGateOpen(s, "lantern")).toBe(true);
    const l = layoutOf(s);
    const fxCells = l.cells.filter((c) => ["雨棚", "灯笼"].includes(c.label));
    expect(fxCells.map((c) => c.label).sort()).toEqual(["灯笼", "雨棚"]);
    expect(new Set(fxCells.map((c) => `${c.x},${c.y}`)).size).toBe(2);
    // 占的仍然是同类槽位：used 不得超过 cap（否则抬头会出现「桌 13/12」这种自相矛盾的数）
    for (const kind of ["stove", "table", "prep", "front"] as const) {
      expect(l.used[kind]).toBeLessThanOrEqual(l.cap[kind]);
    }
  });

  it("门开了但还是默认位：经济一格不动（默认位 0 × 任何系数仍是 0）", () => {
    const s = opened();
    expect(fixtureBonus(s).attractPct).toBe(0);
    expect(fixtureBonus(s).patiencePct).toBe(0);
    expect(slotAttractMult(s)).toBe(1);
    expect(slotPatienceMult(s)).toBe(1);
  });

  it("门没开时先选位子：状态记下了，但不给加成（与「没买案台」同一条纪律）", () => {
    const s = fresh();
    expect(setFixturePos(s, "awning", "door")).toBe(true);
    expect(fixturePos(s, "awning").id).toBe("door");
    expect(fixtureBonus(s).attractPct).toBe(0);
    expect(fixtureBonus(s).patiencePct).toBe(0);
  });

  it("同类名额不够（只有 1 张桌位）：按表顺序先到先得，used 不超过 want", () => {
    const s = opened();
    s.venue.seats = 1;
    expect(slotWant(s).table).toBe(1);
    expect(fixturePlaced(s, "awning")).toBe(true);
    expect(fixturePlaced(s, "lantern")).toBe(false);
    const l = layoutOf(s);
    expect(l.used.table).toBe(1);
    const labels = l.cells.map((c) => c.label);
    expect(labels).toContain("雨棚");
    expect(labels).not.toContain("灯笼");
    // 没上场的那件即使选了位子也不给加成
    setFixturePos(s, "lantern", "door");
    expect(fixtureBonus(s).attractPct).toBe(0);
    expect(fixtureBonus(s).patiencePct).toBe(0);
  });
});

describe("P902 · 加成随店面扩建缩放", () => {
  it("系数是 1 + 0.02 × 扩建档，夹在 0–4 档", () => {
    expect(FIXTURE_SCALE_PER_LEVEL).toBeCloseTo(0.02, 6);
    expect(FIXTURE_LINE_PCT).toBeCloseTo(0.02, 6);
    const s = fresh();
    expect(fixtureScale(s)).toBe(1);
    for (const lvl of [0, 1, 2, 3, 4]) {
      s.venue.expansion = lvl;
      expect(fixtureScale(s)).toBeCloseTo(1 + 0.02 * lvl, 6);
    }
    s.venue.expansion = 9;
    expect(fixtureScale(s)).toBeCloseTo(1.08, 6);
  });

  it("同一个选位，expansion=0 与 expansion=4 的 attractPct 不同（探针那条判据的单测版）", () => {
    const a = fresh();
    a.gear = [...(a.gear ?? []), "banner"];
    setFixturePos(a, "sign", "alley");
    const b = fresh();
    b.gear = [...(b.gear ?? []), "banner"];
    b.venue.expansion = 4;
    setFixturePos(b, "sign", "alley");
    expect(fixtureBonus(a).attractPct).toBeCloseTo(0.04, 6);
    expect(fixtureBonus(b).attractPct).toBeCloseTo(0.0432, 6);
    expect(fixtureBonus(b).attractPct).toBeGreaterThan(fixtureBonus(a).attractPct);
  });

  it("未选位仍 0；任意扩建档下每件三位总和仍恒 0", () => {
    for (const lvl of [0, 1, 2, 3, 4]) {
      const s = fresh();
      s.venue.expansion = lvl;
      for (const fx of FIXTURES) {
        const sums = fx.positions.map((p) => {
          const v = fixturePosPct(s, p);
          return near(v.attractPct + v.patiencePct);
        });
        expect(new Set(sums), `${fx.id} @expansion=${lvl} 总和 ${sums.join(" / ")}`).toEqual(new Set([0]));
        const dflt = fixturePosPct(s, fx.positions[0]!);
        expect(dflt.attractPct).toBe(0);
        expect(dflt.patiencePct).toBe(0);
      }
    }
  });

  it("缩放不改「没动过手」的经济：全默认位时两个出口都是 1", () => {
    for (const lvl of [0, 2, 4]) {
      const s = fresh();
      s.venue.expansion = lvl;
      s.gradeLevel = 5;
      expect(fixtureBonus(s).attractPct).toBe(0);
      expect(fixtureBonus(s).patiencePct).toBe(0);
      expect(slotAttractMult(s)).toBe(1);
      expect(slotPatienceMult(s)).toBe(1);
    }
  });

  it("同边那条 +2% 只问真摆上场的件：只摆一件时不算「整间店朝哪头」", () => {
    const s = fresh();
    setFixturePos(s, "wok", "door");
    expect(fixtureBonus(s).line).toContain("夹着摆");
    expect(fixtureBonus(s).attractPct).toBeCloseTo(-0.04, 6);
  });
});

describe("P903 · 「都按中间摆」一键回默认", () => {
  it("点一下：每件都回到自己的默认位，加成归零", () => {
    const s = opened();
    s.gear = [...(s.gear ?? []), "banner"];
    s.equipment.bench = 2;
    setFixturePos(s, "sign", "alley");
    setFixturePos(s, "wok", "door");
    setFixturePos(s, "prep", "door");
    setFixturePos(s, "awning", "door");
    setFixturePos(s, "lantern", "inner");
    expect(fixtureBonus(s).attractPct).not.toBe(0);

    expect(setFixturePos(s, FIXTURE_ALL_ID, FIXTURE_ALL_POS)).toBe(true);
    for (const fx of FIXTURES) expect(fixturePos(s, fx.id).id).toBe(fx.positions[0]!.id);
    expect(fixtureBonus(s).attractPct).toBe(0);
    expect(fixtureBonus(s).patiencePct).toBe(0);
    expect(slotAttractMult(s)).toBe(1);
    expect(slotPatienceMult(s)).toBe(1);
    // 抬头回到三个默认词
    expect(fixtureSummary(s)).toContain("招牌在正门 · 老灶在居中那口 · 案台在摆在中间");
  });

  it("认不出的组合（all 配别的位子 / 别的件）一律 false 且状态一格不动", () => {
    const s = fresh();
    setFixturePos(s, "sign", "alley");
    const snap = JSON.stringify(s.venue.fixtures ?? {});
    expect(setFixturePos(s, FIXTURE_ALL_ID, "door")).toBe(false);
    expect(setFixturePos(s, "all", "")).toBe(false);
    expect(setFixturePos(s, "table", "door")).toBe(false);
    expect(JSON.stringify(s.venue.fixtures ?? {})).toBe(snap);
    expect(fixturePos(s, "sign").id).toBe("alley");
  });
});

describe("P904 · 手册多一页「三件摆在哪」（数字从表里取）", () => {
  it("页存在，分章与格式都合规矩", () => {
    const page = manualPageById("m.fixtures");
    expect(page).toBeTruthy();
    expect(page!.title.length).toBeGreaterThan(1);
    expect(page!.gist.length).toBeGreaterThan(4);
    expect(page!.body.length).toBeGreaterThan(20);
    expect(page!.where).toMatch(/^(data|sim)\//);
    expect(MANUAL_PAGES.filter((p) => p.id === "m.fixtures")).toHaveLength(1);
  });

  it("正文写清：三件各三个位子、总和恒为零、往门口换来客、往后头换耐心", () => {
    const body = manualPageById("m.fixtures")!.body;
    expect(body).toContain("招牌、老灶、案台这三件");
    expect(body).toContain("各有三个位子");
    expect(body).toContain("恒为零");
    expect(body).toContain("往门口那一头换来客");
    expect(body).toContain("往后头那一头换耐心");
  });

  it("占比与位子名是从 FIXTURES 取的，不是手写的", () => {
    const body = manualPageById("m.fixtures")!.body;
    const sign = fixtureById("sign")!;
    const door = sign.positions.find((p) => p.side === "front")!;
    const back = sign.positions.find((p) => p.side === "back")!;
    expect(body).toContain(door.name);
    expect(body).toContain(back.name);
    expect(body).toContain("百分之四");
    // 表里的数改了，这一页跟着改（不是写死的字符串）
    const pct = Math.round(Math.abs(door.attractPct) * 100);
    expect(body).toContain(`百分之${pct === 4 ? "四" : String(pct)}`);
  });

  it("正文与 gist 不写阿拉伯数字（数字换成汉字写，表里照旧）", () => {
    const page = manualPageById("m.fixtures")!;
    expect(/[0-9]/.test(page.body)).toBe(false);
    expect(/[0-9]/.test(page.gist)).toBe(false);
  });
});

// ── 批 MB22′ / P928：三种「没上场」分得清（门没开 / 桌位不够 / 还没到手）────────────
describe("P928 · fixtureBlocked：三种「没上场」分得清", () => {
  it("默认档（座位默认、扩建 0、段位 0）：招牌 / 老灶 / 案台都是 none（判据 3）", () => {
    const s = fresh();
    expect(s.venue.expansion).toBe(0);
    expect(s.gradeLevel).toBe(0);
    for (const id of ["sign", "wok", "prep"] as const) {
      expect(fixtureBlocked(s, id)).toBe("none");
    }
  });

  it("门没开：扩建 0 ⇒ 雨棚 gate；段位 0 ⇒ 灯笼 gate（判据 4）", () => {
    const s = fresh();
    expect(fixtureBlocked(s, "awning")).toBe("gate");
    expect(fixtureBlocked(s, "lantern")).toBe("gate");
    expect(fixturePlaced(s, "awning")).toBe(false);
    expect(fixturePlaced(s, "lantern")).toBe(false);
  });

  it("桌位不够：座位 1 张 + 两门全开 ⇒ 雨棚 none、灯笼 quota（判据 5）", () => {
    const s = opened();
    s.venue.seats = 1;
    expect(slotWant(s).table).toBe(1);
    expect(fixtureBlocked(s, "awning")).toBe("none");
    expect(fixtureBlocked(s, "lantern")).toBe("quota");
  });

  it("同源对账：名额够不够与 fixturePlaced 同一个答案（判据 6）", () => {
    const tight = opened();
    tight.venue.seats = 1;
    const states = [fresh(), opened(), tight];
    for (const s of states) {
      const want = slotWant(s);
      for (const fx of FIXTURES) {
        if (want[fx.kind] <= 0) {
          // 这一类一件都没有：不算被挡住，但也没摆上
          expect(fixtureBlocked(s, fx.id)).toBe("none");
          expect(fixturePlaced(s, fx.id)).toBe(false);
          continue;
        }
        expect(fixturePlaced(s, fx.id)).toBe(fixtureBlocked(s, fx.id) === "none");
      }
    }
    expect(fixturePlaced(tight, "awning")).toBe(true);
    expect(fixturePlaced(tight, "lantern")).toBe(false);
  });

  it("纯查询 + 签名 + 名额循环只有一处（判据 1、2）", () => {
    const src = readFileSync(new URL("../src/sim/slots.ts", import.meta.url), "utf8");
    expect(src).toContain(
      'export function fixtureBlocked(state: GameState, id: FixtureId): "none" | "gate" | "quota"',
    );
    // 改一处两处生效：名额循环只许有一处，两个出口都走它
    expect(src.split("let quota = want[").length - 1).toBe(1);
    expect(src.split("fixtureBlockWhy(state, def)").length - 1).toBe(2);
    // 函数体内不许改状态
    const body = src.slice(src.indexOf("export function fixtureBlocked(")).split("\n}")[0];
    expect(/state\.[A-Za-z0-9_?.\[\]]+\s*=[^=]/.test(body)).toBe(false);
  });
});
