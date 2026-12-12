/**
 * 批 MB30′（副窗2 线，解 P1015 / P1016）：丢条要说得清**哪天**，老档不许自称没丢过。
 *
 * 两条判据都钉在「玩家读到的那句话」上，而不是钉在实现细节上：
 *
 *   - P1015：段尾除了「更早的 N 条没记」，还要说得出这段是哪两天之间（首次 / 最近一次裁断）。
 *     判据：`eventLogDroppedSpan()` 给出 {first,last}；界面文案里出现那两个日期。
 *   - P1016：老档（没有 `logDropped` 那一格）+ 日志已顶格 ⇒ 分不清「没丢过」和「丢过没人记」，
 *     界面必须说「丢了多少条没记」，不许替玩家断言没丢。判据：`eventLogDroppedUnknown()` 为真，
 *     且文案是那句「这份存档比记账功能更早」的诚实说法。
 *
 * 反事实验证写在 `tools/gate/mb30b_probe.py`（注回旧实现 ⇒ 红）：单测这边保证
 * 「数据层说得清」，探针那边保证「真界面上印得出来」。
 */
import { describe, expect, it } from "vitest";
import { EVENTS } from "../src/data/events";
import { dayIndex, dayParts } from "../src/sim/calendar";
import {
  dismissEvent,
  eventLogDropped,
  eventLogDroppedSpan,
  eventLogDroppedUnknown,
} from "../src/sim/events";
import { deserialize, serialize } from "../src/sim/save";
import { SAVE_VERSION, createInitialState, type GameState } from "../src/sim/state";
import { ledgerHtml } from "../src/ui/panels/ledger";

const firstEventId = () => EVENTS[0].id;

/** 预填 rows 条日志、挂一件待处理事件（不掷骰，直接摆态） */
function withLog(rows: number, seed = 7): GameState {
  const s = createInitialState("p1015-span", seed);
  s.events.pending = { id: firstEventId(), absDay: dayIndex(s.month, s.day) };
  s.events.log = Array.from({ length: rows }, (_, i) => ({ day: i, title: `事${i}`, result: `结果${i}` }));
  return s;
}

/** 把状态拨到第 absDay 天（只动日历，不动别的） */
function goToAbsDay(s: GameState, absDay: number): void {
  s.month = Math.floor(absDay / 30);
  s.day = absDay % 30;
}

describe("P1015 · 丢条记日期", () => {
  it("第一次裁断：条数与日期一起记下，首末同一天", () => {
    const s = withLog(22);
    const today = dayIndex(s.month, s.day);
    expect(dismissEvent(s)).toBe(true);
    expect(eventLogDropped(s)).toBe(3);
    expect(eventLogDroppedSpan(s)).toEqual({ first: today, last: today });
    // 老档兼容：不记日期的那两个键在「没丢过」时不该冒出来
    expect(s.events.logDroppedFirstDay).toBe(today);
    expect(s.events.logDroppedLastDay).toBe(today);
  });

  it("跨天两次裁断：首次不被覆盖，最近一次跟上（这就是「哪天丢的」）", () => {
    const s = withLog(22);
    goToAbsDay(s, 3);
    const d3 = dayIndex(s.month, s.day);
    s.events.pending = { id: firstEventId(), absDay: d3 };
    expect(dismissEvent(s)).toBe(true);
    expect(eventLogDropped(s)).toBe(3);

    goToAbsDay(s, 17);
    const d17 = dayIndex(s.month, s.day);
    s.events.log.unshift(
      ...Array.from({ length: 5 }, (_, i) => ({ day: d17, title: `后来${i}`, result: "结果" })),
    );
    s.events.pending = { id: firstEventId(), absDay: d17 };
    expect(dismissEvent(s)).toBe(true);

    expect(eventLogDropped(s)).toBe(9);
    expect(eventLogDroppedSpan(s)).toEqual({ first: d3, last: d17 });
  });

  it("一条没丢：span 为 null（界面就不该印括号）", () => {
    const s = withLog(10);
    expect(dismissEvent(s)).toBe(true);
    expect(eventLogDropped(s)).toBe(0);
    expect(eventLogDroppedSpan(s)).toBeNull();
  });

  it("存档往返：条数与首末两天都还在", () => {
    const s = withLog(22);
    goToAbsDay(s, 5);
    const d5 = dayIndex(s.month, s.day);
    s.events.pending = { id: firstEventId(), absDay: d5 };
    dismissEvent(s);
    const back = deserialize(serialize(s));
    expect(back).not.toBeNull();
    const b = back as GameState;
    expect(eventLogDropped(b)).toBe(3);
    expect(eventLogDroppedSpan(b)).toEqual({ first: d5, last: d5 });
  });

  it("脏日期一个都不猜：first 为负、或 last 早于 first ⇒ 两天一起丢，条数照留", () => {
    const s = withLog(22);
    s.events.pending = { id: firstEventId(), absDay: dayIndex(s.month, s.day) };
    dismissEvent(s); // 得到干净的一份：dropped 3、首末 = 今天
    const today = dayIndex(s.month, s.day);

    const raw = JSON.parse(serialize(s)) as { events: Record<string, unknown> };
    raw.events.logDroppedFirstDay = -4;
    raw.events.logDroppedLastDay = today;
    const a = deserialize(JSON.stringify(raw)) as GameState;
    expect(eventLogDropped(a)).toBe(3);
    expect(eventLogDroppedSpan(a)).toBeNull();
    expect("logDroppedFirstDay" in a.events).toBe(false);

    raw.events.logDroppedFirstDay = today;
    raw.events.logDroppedLastDay = today - 2; // last < first
    const b = deserialize(JSON.stringify(raw)) as GameState;
    expect(eventLogDropped(b)).toBe(3);
    expect(eventLogDroppedSpan(b)).toBeNull();
  });

  it("晚于「今天」的日期也是脏值（手改档不能凭空造出未来）", () => {
    const s = withLog(22);
    s.events.pending = { id: firstEventId(), absDay: dayIndex(s.month, s.day) };
    dismissEvent(s);
    const today = dayIndex(s.month, s.day);
    const raw = JSON.parse(serialize(s)) as { events: Record<string, unknown> };
    raw.events.logDroppedFirstDay = today;
    raw.events.logDroppedLastDay = today + 30;
    const back = deserialize(JSON.stringify(raw)) as GameState;
    expect(eventLogDroppedSpan(back)).toBeNull();
  });

  it("账本段尾印得出日期（单日与区间两种写法）", () => {
    const one = withLog(0);
    one.events.log = [{ day: 1, title: "事", result: "结果" }];
    one.events.logDropped = 3;
    one.events.logDroppedFirstDay = 4;
    one.events.logDroppedLastDay = 4;
    const p4 = dayParts(4);
    expect(ledgerHtml(one)).toContain(`更早的 3 条没记（${p4.month} 月 ${p4.day} 日）`);

    const span = withLog(0);
    span.events.log = [{ day: 1, title: "事", result: "结果" }];
    span.events.logDropped = 9;
    span.events.logDroppedFirstDay = 3;
    span.events.logDroppedLastDay = 17;
    const a = dayParts(3);
    const b = dayParts(17);
    expect(ledgerHtml(span)).toContain(`更早的 9 条没记（${a.month} 月 ${a.day} 日 – ${b.month} 月 ${b.day} 日）`);
  });

  it("有数没日期：说条数、说「日期没记」，不编日期", () => {
    const s = withLog(0);
    s.events.log = [{ day: 1, title: "事", result: "结果" }];
    s.events.logDropped = 7;
    const html = ledgerHtml(s);
    expect(html).toContain("更早的 7 条没记（日期没记）");
    expect(html).not.toMatch(/更早的 7 条没记（\d+ 月/);
  });
});

describe("P1016 · 老档迁移不自称没丢过", () => {
  /** 造一份「比记账功能更早」的存档：旧版本号、没有 logDropped、日志顶格 */
  function oldSave(opts: { rows?: number; version?: number } = {}): string {
    const s = withLog(opts.rows ?? 20);
    const raw = JSON.parse(serialize(s)) as { events: Record<string, unknown>; saveVersion?: number };
    delete raw.events.logDropped;
    delete raw.events.logDroppedFirstDay;
    delete raw.events.logDroppedLastDay;
    delete raw.events.logDroppedLegacy;
    raw.saveVersion = opts.version ?? SAVE_VERSION - 1;
    return JSON.stringify(raw);
  }

  it("老档 + 日志顶格 ⇒ 「丢没丢过不知道」，不是「没丢过」", () => {
    const s = deserialize(oldSave()) as GameState;
    expect(eventLogDropped(s)).toBe(0); // 条数确实未知
    expect(eventLogDroppedUnknown(s)).toBe(true);
    const html = ledgerHtml(s);
    expect(html).toContain("这份存档比记账功能更早，丢了多少条没记");
    expect(html).toContain("data-evlog-dropped-legacy");
  });

  it("老档 + 日志没顶格 ⇒ 确实一条没丢，不印这句（别乱吓人）", () => {
    const s = deserialize(oldSave({ rows: 5 })) as GameState;
    expect(eventLogDroppedUnknown(s)).toBe(false);
    expect(ledgerHtml(s)).not.toContain("丢了多少条没记");
  });

  it("新档（版本号是当前的）日志顶格 ⇒ 也不印这句（记账功能一直在，只是没丢过）", () => {
    const s = deserialize(oldSave({ rows: 20, version: SAVE_VERSION })) as GameState;
    expect(eventLogDroppedUnknown(s)).toBe(false);
    expect(ledgerHtml(s)).not.toContain("丢了多少条没记");
  });

  it("老档迁移只做加法：已有字段一个都不改（现金/天数/日志条数逐位相同）", () => {
    const rawOld = oldSave();
    const before = JSON.parse(rawOld) as Record<string, unknown>;
    const s = deserialize(rawOld) as GameState;
    expect(s.cash).toBe(before.cash);
    expect(s.month).toBe(before.month);
    expect(s.day).toBe(before.day);
    expect(s.events.log).toHaveLength(20);
    expect(s.events.count).toBe(before.events ? (before.events as { count: number }).count : 0);
  });

  it("老档之后又真丢了一条 ⇒ 立刻改口报数，`不知道` 那句收回去", () => {
    const s = deserialize(oldSave()) as GameState;
    expect(eventLogDroppedUnknown(s)).toBe(true);
    s.events.pending = { id: firstEventId(), absDay: dayIndex(s.month, s.day) };
    dismissEvent(s); // 21 条 → 丢 1 条
    expect(eventLogDropped(s)).toBe(1);
    expect(eventLogDroppedUnknown(s)).toBe(false);
    expect("logDroppedLegacy" in s.events).toBe(false);
    expect(ledgerHtml(s)).toContain("更早的 1 条没记");
  });
});
