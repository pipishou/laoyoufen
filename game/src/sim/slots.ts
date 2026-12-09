/**
 * 九十六格的取数（批次十）。
 *
 * 只读三个已有数：`stationCount(state,"wok")`（灶口）、`venue.seats`（座位）、
 * `stationCount(state,"bench")`（案台档），加上门面件的件数。
 * **不改任何数值** —— 这一层是画，不是玩。
 */

import {
  FIXTURES,
  FIXTURE_ALL_ID,
  FIXTURE_ALL_POS,
  FIXTURE_LINE_PCT,
  FIXTURE_SCALE_PER_LEVEL,
  SLOTS,
  SLOT_COUNT,
  SLOT_SETS,
  STAGE_CELLS,
  STAGE_H,
  STAGE_W,
  defaultFixturePos,
  fixtureById,
  floorCellsOf,
  isFloorCleared,
  storeAreaOf,
  type FixtureDef,
  type FixtureId,
  type FixturePos,
  type SlotKind,
  type SlotSetDef,
} from "../data/slots";
import { stationCount } from "./equipment";
import type { GameState } from "./state";

export interface LayoutCell {
  x: number;
  y: number;
  kind: SlotKind | null;
  /** 这一格上真的摆了东西（没摆就是空的槽位） */
  filled: boolean;
  /** 摆了什么（「灶 2」这类短标签） */
  label: string;
  /** 这一格是不是这家店真正铺开的铺面（批 T′，只影响画法） */
  floor: boolean;
}

export interface Layout {
  w: number;
  h: number;
  cells: LayoutCell[];
  /** 各类已用 / 可用 */
  used: Record<SlotKind, number>;
  cap: Record<SlotKind, number>;
  /** 扩建档位与这一档的样子（批 T′） */
  level: number;
  storeName: string;
  /** 画面里属于这家店的格数 / 这一档总共能用的格数（含楼上） */
  floor: number;
  floorTotal: number;
  /** 楼上另有几格（画不进 12×8） */
  upstairs: number;
}

/** 门面件的件数：锦旗、招牌、灯箱这类，按已买的家当里挑 */
const FRONT_GEAR = new Set(["banner", "lucky_statue", "aroma_fan", "wall_fan"]);

/**
 * 这一档店里「各类要摆几件」—— 灶口、座位、案台、门面件。
 *
 * 批 MB20′（解 P890）把这段从 `layoutOf` 里提出来：选位要知道「这一件到底有没有」，
 * 否则没买案台也能拿到案台的加成。数字来源一处不改，仍然是
 * `stationCount` / `venue.seats` / `equipment.bench` / 门面件数。
 */
export function slotWant(state: GameState): Record<SlotKind, number> {
  const stoves = Math.max(0, stationCount(state, "wok"));
  const tables = Math.max(1, Math.min(12, state.venue?.seats ?? 2));
  const preps = Math.max(0, state.equipment?.bench ?? 0);
  const owned = new Set(state.gear ?? []);
  const fronts = [...FRONT_GEAR].filter((g) => owned.has(g)).length;
  return { stove: stoves, table: tables, prep: preps, front: fronts };
}

/**
 * 这一件「有没有」的门开没开（批 MB21′ / P901）。
 *
 * 招牌 / 老灶 / 案台没有门（只看 `slotWant`）；雨棚跟着第 3 档扩建（「后巷搭雨棚」），
 * 灯笼跟着第 5 段解锁（「巷口立灯箱」）。门没开 ⇒ 不占格、不给加成，
 * 与「没买案台也能拿案台的加成」是同一条纪律。
 */
export function fixtureGateOpen(state: GameState, id: FixtureId): boolean {
  const gate = fixtureById(id)?.gate;
  if (!gate) return true;
  if (gate.kind === "expansion") return Math.floor(state.venue?.expansion ?? 0) >= gate.level;
  return Math.floor(state.gradeLevel ?? 0) >= gate.level;
}

/**
 * 这件摆设「为什么没上场」（批 MB22′ / P928）—— `fixturePlaced` 与 `fixtureBlocked`
 * **共用这一套判断：改一处两处生效**，不许各写一套名额循环。
 *
 * 顺序（判据钉死）：
 * 1. 这一类一件都没有（`want[kind] <= 0`）⇒ `"none"`：不是被挡住，是根本没这回事；
 * 2. 门没开（扩建档 / 段位）⇒ `"gate"`；
 * 3. 剩下的按 FIXTURES 顺序先到先得发名额，后到的那件 ⇒ `"quota"`。
 *
 * 批 MB21′（解 P901）补了第三条：雨棚与灯笼都是「桌」这一类，桌位只有 1 张时两件抢
 * 同一个名额 —— 按 FIXTURES 的顺序先到先得，后到的那件先不上场。不加这一条，
 * `used.table` 会算成 2 而 `want.table` 只有 1，抬头出现「桌 2/12」这种自相矛盾的数
 * （与批 MB20′ 踩过的「门面 1/0」是同一种病）。
 */
function fixtureBlockWhy(state: GameState, def: FixtureDef): "none" | "gate" | "quota" {
  const want = slotWant(state);
  if (want[def.kind] <= 0) return "none";
  if (!fixtureGateOpen(state, def.id)) return "gate";
  let quota = want[def.kind];
  for (const other of FIXTURES) {
    if (other.kind !== def.kind) continue;
    if (quota <= 0) return "quota";
    // 门没开的件不占名额
    if (!fixtureGateOpen(state, other.id)) continue;
    if (other.id === def.id) return "none";
    quota -= 1;
  }
  return "quota";
}

/**
 * 这件摆设到底摆上了没有（没买 / 门没开 / 同类名额不够，都不给加成、也不占格）。
 * 与 `fixtureBlocked` 共用同一套名额循环；差别只在「这一类一件都没有」时：
 * `fixtureBlocked` 说 `"none"`（没被挡住 —— 本来就谈不上摆），这里说 false（没摆上）。
 */
export function fixturePlaced(state: GameState, id: FixtureId): boolean {
  const def = fixtureById(id);
  if (!def) return false;
  if (slotWant(state)[def.kind] <= 0) return false;
  return fixtureBlockWhy(state, def) === "none";
}

/**
 * 这件摆设为什么没上场 —— 只读，不改状态（批 MB22′ / P928）。
 *
 * `"none"` = 摆上了（或这一类一件都没有，本来就谈不上摆）；
 * `"gate"` = 门还没开；`"quota"` = 同类名额不够，按表顺序先到先得，轮到它时已经没位子了。
 * 面板靠它把「桌位不够」和「还没到手」分成两句话，不再说错。
 */
export function fixtureBlocked(state: GameState, id: FixtureId): "none" | "gate" | "quota" {
  const def = fixtureById(id);
  if (!def) return "none";
  return fixtureBlockWhy(state, def);
}

/**
 * 选位加成的缩放系数（批 MB21′ / P902）：`1 + 0.02 × 扩建档`，档位夹在 0–4。
 *
 * 为什么是这个式子见 data/slots.ts 的 `FIXTURE_SCALE_PER_LEVEL`：扩建给的是线性的
 * 座位与灶位，缩放跟同一条曲线走；默认位 0 × 任何系数仍是 0，三位同乘 ⇒ 总和仍恒 0。
 */
export function fixtureScale(state: GameState): number {
  const level = Math.max(0, Math.min(4, Math.floor(state.venue?.expansion ?? 0)));
  return 1 + FIXTURE_SCALE_PER_LEVEL * level;
}

/** 某个位子在**当前店面大小**下实际给的加成（面板按钮上显示的就是这个数） */
export function fixturePosPct(
  state: GameState,
  pos: FixturePos,
): { attractPct: number; patiencePct: number } {
  const k = fixtureScale(state);
  return { attractPct: pos.attractPct * k, patiencePct: pos.patiencePct * k };
}

export function layoutOf(state: GameState): Layout {
  const level = Math.max(0, Math.floor(state.venue?.expansion ?? 0));

  const want = slotWant(state);
  const usedIndex: Record<SlotKind, number> = { stove: 0, table: 0, prep: 0, front: 0 };
  const at = new Map<string, { kind: SlotKind; label: string }>();
  // 批 MB20′（解 P890）：三件关键摆设先落到玩家选的那一格，剩下的再按表顺序补齐。
  // 它们占的仍然是同类的槽位，`used` 照常加一 —— 选位不白送格子。
  const pinnedCount: Record<SlotKind, number> = { stove: 0, table: 0, prep: 0, front: 0 };
  const pinned = new Set<string>();
  for (const fx of FIXTURES) {
    // 这一件还没买（灶 0 口 / 案台 0 张 / 一件门面都没有）就先不占格：
    // 否则 `used` 会超过 `cap`，玩家会在抬头看到「门面 1/0」这种自相矛盾的数。
    if (want[fx.kind] <= 0) continue;
    // 批 MB21′（解 P901）：新两件还有一道「有没有」的门（扩建档 / 段位），没开就先不占格
    if (!fixtureGateOpen(state, fx.id)) continue;
    // 同类名额不够（桌位只有 1 张却有雨棚 + 灯笼两件）：按表顺序先到先得，与 fixturePlaced 同一条
    if (pinnedCount[fx.kind] >= want[fx.kind]) continue;
    const pos = fixturePos(state, fx.id);
    at.set(`${pos.x},${pos.y}`, { kind: fx.kind, label: pos.short });
    pinned.add(`${pos.x},${pos.y}`);
    pinnedCount[fx.kind] = pinnedCount[fx.kind] + 1;
  }
  for (const slot of SLOTS) {
    const key = `${slot.x},${slot.y}`;
    if (pinned.has(key)) continue;
    // 编号只发给「没名字的那些」：老灶顶掉一个位子之后，剩下五口仍然叫 灶1..灶5 ——
    // 不许出现「灶1、灶2、灶4」这种中间断号的读数（断号会被当成 bug）。
    const n = usedIndex[slot.kind];
    if (n + pinnedCount[slot.kind] < want[slot.kind]) {
      usedIndex[slot.kind] = n + 1;
      at.set(key, { kind: slot.kind, label: labelOf(slot.kind, n + 1) });
    }
  }
  for (const kind of ["stove", "table", "prep", "front"] as const) {
    usedIndex[kind] = usedIndex[kind] + pinnedCount[kind];
  }

  const cells: LayoutCell[] = [];
  for (let y = 0; y < STAGE_H; y += 1) {
    for (let x = 0; x < STAGE_W; x += 1) {
      const slot = SLOTS.find((s2) => s2.x === x && s2.y === y) ?? null;
      const hit = at.get(`${x},${y}`) ?? null;
      cells.push({
        x,
        y,
        kind: slot ? slot.kind : null,
        filled: !!hit,
        label: hit ? hit.label : "",
        floor: isFloorCleared(x, y, level),
      });
    }
  }
  // 批 BB1′（解体检 P-B）：cap 原来写死 `{ stove: 4, … }`，而批 AZ′ 的黄金灶能把
  // 炒锅开到第六口 —— 于是「灶 6/4」这种自相矛盾的抬头会出现。cap 现在直接读
  // `SLOT_COUNT`（槽位表自己数出来的），表改长了这里不用再改第二处。
  const cap: Record<SlotKind, number> = { ...SLOT_COUNT };
  const area = storeAreaOf(level);
  const floor = cells.filter((c) => c.floor).length;
  return {
    w: STAGE_W,
    h: STAGE_H,
    cells,
    used: usedIndex,
    cap,
    level,
    storeName: area.name,
    floor,
    floorTotal: floorCellsOf(level),
    upstairs: area.upstairs,
  };
}

function labelOf(kind: SlotKind, n: number): string {
  if (kind === "stove") return `灶${n}`;
  if (kind === "table") return `桌${n}`;
  if (kind === "prep") return `案${n}`;
  return `招${n}`;
}

/**
 * 面板抬头那串「炒锅 N/6 · 桌 4/12 · 备料 0/6 · 门面 0/4」。
 *
 * 批 BB1′（解体检 P-B）：第一格原来写「灶 N/4」，与店面页抬头「灶 2」（扩建买来的
 * 灶位，1–3）撞名，玩家看到两个不同的数都叫「灶」。这一格数的是**设备炒锅的口数**
 * （`stationCount(state,"wok")`，1–6），所以改叫「炒锅」；扩建买的那一格在店面页
 * 抬头里改叫「灶位」。
 */
export function layoutSummary(state: GameState): string {
  const l = layoutOf(state);
  return `炒锅 ${l.used.stove}/${l.cap.stove} · 桌 ${l.used.table}/${l.cap.table} · 备料 ${l.used.prep}/${l.cap.prep} · 门面 ${l.used.front}/${l.cap.front}`;
}

/** 九十六格里摆了几格（给面板抬头用） */
export function filledCount(state: GameState): number {
  return layoutOf(state).cells.filter((c) => c.filled).length;
}

export function stageCells(): number {
  return STAGE_CELLS;
}

// ── 成套度（批 J′）─────────────────────────────────────────────

export interface SlotSetView {
  def: SlotSetDef;
  done: boolean;
  /** 「桌 4 / 6」这种进度短语 */
  progress: string;
}

function setProgress(l: Layout, def: SlotSetDef): { done: boolean; progress: string } {
  const parts: string[] = [];
  let done = true;
  for (const kind of Object.keys(def.need) as SlotKind[]) {
    const need = Math.max(0, def.need[kind] ?? 0);
    const have = Math.min(l.used[kind] ?? 0, need);
    if (have < need) done = false;
    parts.push(`${SLOT_SHORT[kind]} ${have} / ${need}`);
  }
  return { done, progress: parts.join(" · ") };
}

const SLOT_SHORT: Readonly<Record<SlotKind, string>> = {
  stove: "灶",
  table: "桌",
  prep: "备料",
  front: "门面",
};

export function slotSetViews(state: GameState): SlotSetView[] {
  const l = layoutOf(state);
  return SLOT_SETS.map((def) => {
    const { done, progress } = setProgress(l, def);
    return { def, done, progress };
  });
}

/**
 * 成套给的耐心加成（`room_done` 那一条）。
 *
 * 与 `slotAttractMult` 分开放：一个是「愿不愿意进来」，一个是「进来之后愿不愿意等」，
 * 两个出口刻意不重叠（同 energy / appetite 的分工）。
 */
export function slotPatienceMult(state: GameState): number {
  const pct = slotSetViews(state)
    .filter((v) => v.done)
    .reduce((n, v) => n + (v.def.patiencePct ?? 0), 0);
  // 批 MB20′（解 P890）：选位也走这个出口（同一层加法，不加乘算层）
  return 1 + pct + fixtureBonus(state).patiencePct;
}

/**
 * 打烊时把「今天新凑齐的成套」记下来 —— 给打烊单与 AI 用，同一套只报一次。
 *
 * 原来这里发座位（`claimSlotPrizes`）。座位不进这里了（见 data/slots.ts 的注释），
 * 这一层只剩「记一笔」，所以不再改 `venue.seats`，也不与家当、事件抢同一处改动。
 */
export function announceSlotSets(state: GameState): SlotSetDef[] {
  const said = new Set(state.flow?.slotsAnnounced ?? []);
  const fresh = slotSetViews(state)
    .filter((v) => v.done && !said.has(v.def.id))
    .map((v) => v.def);
  if (fresh.length > 0) {
    state.flow = {
      ...(state.flow as object),
      slotsAnnounced: [...said, ...fresh.map((d) => d.id)],
    } as GameState["flow"];
  }
  return fresh;
}

/** 常驻的进店加成（门面齐了那一条） */
export function slotAttractMult(state: GameState): number {
  const pct = slotSetViews(state)
    .filter((v) => v.done)
    .reduce((n, v) => n + (v.def.attractPct ?? 0), 0);
  // 批 MB20′（解 P890）：选位也走这个出口（同一层加法，不加乘算层）
  return 1 + pct + fixtureBonus(state).attractPct;
}

// ── 三件关键摆设置在哪（批 MB20′，解 P890）────────────────────────

/** 玩家给这件摆设选的位置；没选 / 存了坏值都退回默认那条（默认正好 0） */
export function fixturePos(state: GameState, id: FixtureId): FixturePos {
  const def = fixtureById(id);
  if (!def) return defaultFixturePos(id);
  const picked = state.venue?.fixtures?.[id];
  return def.positions.find((p) => p.id === picked) ?? def.positions[0]!;
}

/**
 * 选一个位置。返回 false 表示「这件 / 这个位子不认识」—— 面板据此不改状态、不重画。
 *
 * 只写 `venue.fixtures` 这一层：不碰座位 / 灶位 / 扩建档，不花钱、不吃人情。
 */
export function setFixturePos(state: GameState, id: string, posId: string): boolean {
  // 批 MB21′（解 P903）：「都按中间摆」一键 —— 复用同一个 `setfixture` 动作，
  // 不新增 main.ts 动作。每件写回自己的第一条（默认位，正好 0/0）；
  // 认不出的组合（all 配别的位子）一律不动状态、返回 false。
  if (id === FIXTURE_ALL_ID) {
    if (posId !== FIXTURE_ALL_POS) return false;
    const next: Record<string, string> = {};
    for (const fx of FIXTURES) next[fx.id] = fx.positions[0]!.id;
    state.venue = {
      ...(state.venue as object),
      fixtures: { ...(state.venue?.fixtures ?? {}), ...next },
    } as GameState["venue"];
    return true;
  }
  const def = fixtureById(id);
  if (!def) return false;
  if (!def.positions.some((p) => p.id === posId)) return false;
  state.venue = {
    ...(state.venue as object),
    fixtures: { ...(state.venue?.fixtures ?? {}), [def.id]: posId },
  } as GameState["venue"];
  return true;
}

/**
 * 三件摆设合计的进店 / 耐心加成。
 *
 * 每件三个位子的总和恒 0（选边是交换）；三件都偏向同一头时另给一条
 * `FIXTURE_LINE_PCT`（都往门口 = 进店，都往后头 = 耐心），夹着摆就没有。
 */
export function fixtureBonus(state: GameState): {
  attractPct: number;
  patiencePct: number;
  line: string;
} {
  let attractPct = 0;
  let patiencePct = 0;
  const sides: string[] = [];
  // 批 MB21′（解 P902）：选位加成随店面大小缩放；默认位 0 × 任何系数仍是 0
  const k = fixtureScale(state);
  for (const fx of FIXTURES) {
    // 没买这一件就不算（否则「没买案台也能拿案台的位置加成」）
    const pos = fixturePlaced(state, fx.id) ? fixturePos(state, fx.id) : null;
    if (!pos) continue;
    attractPct += pos.attractPct * k;
    patiencePct += pos.patiencePct * k;
    sides.push(pos.side);
  }
  // 批 MB21′：同边只问**真摆上场**的那些件 —— 五件之后「每件都往门口」永远不成立，
  // 没买的件不该把这条 +2% 顶掉；只摆上一件时也不算「整间店朝哪头」。
  let line = "夹着摆，谁也没偏";
  if (sides.length >= 2 && sides.every((v) => v === "front")) {
    attractPct += FIXTURE_LINE_PCT;
    line = `都往门口摆：进店再 +${Math.round(FIXTURE_LINE_PCT * 100)}%`;
  } else if (sides.length >= 2 && sides.every((v) => v === "back")) {
    patiencePct += FIXTURE_LINE_PCT;
    line = `都往后头摆：耐心再 +${Math.round(FIXTURE_LINE_PCT * 100)}%`;
  }
  return { attractPct, patiencePct, line };
}

/** 面板抬头：「招牌在巷口 · 老灶在靠门那口 · 案台在摆到门口」 */
export function fixtureSummary(state: GameState): string {
  return FIXTURES.map((fx) => `${fx.name}在${fixturePos(state, fx.id).name}`).join(" · ");
}

/** 面板抬头：「成套 1 / 2」 */
export function slotSetSummary(state: GameState): string {
  const vs = slotSetViews(state);
  const done = vs.filter((v) => v.done).length;
  return `成套 ${done} / ${vs.length}`;
}

export function slotSetWords(v: SlotSetView): string {
  const bits: string[] = [];
  if (v.def.patiencePct) bits.push(`耐心 +${Math.round(v.def.patiencePct * 100)}%`);
  if (v.def.attractPct) bits.push(`进店 +${Math.round(v.def.attractPct * 100)}%`);
  return bits.join(" · ");
}
