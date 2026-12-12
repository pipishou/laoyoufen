import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { afterEach, describe, expect, it } from "vitest";
import { eventLogDropped } from "../src/sim/events";
import { createInitialState } from "../src/sim/state";
import { ledgerHtml, ledgerMoreShown, resetLedgerReloadHint, toggleLedgerMore } from "../src/ui/panels/ledger";

/**
 * 批 MB28′（解 P1005）· 账本段尾「更早的 N 条没记」。
 *
 * 这一份钉两件事：
 *   ① sim 侧三条裁断路径（让位 / 选完选项 / 没理会）**都**改成记账，且是累加；
 *   ② 账本只从 `eventLogDropped` 直读，N=0 整行不出现，收起态与展开态都有，不写存档。
 */
const ROOT = new URL("../", import.meta.url);
const read = (rel: string) => readFileSync(fileURLToPath(new URL(rel, ROOT)), "utf8").replace(/\r\n/g, "\n");
const evSrc = read("src/sim/events.ts");
const ledSrc = read("src/ui/panels/ledger.ts");
const stateSrc = read("src/sim/state.ts");

/** 把某个函数体抠出来（从签名到第一个顶格右括号） */
const bodyOf = (src: string, sig: string) => {
  const at = src.indexOf(sig);
  if (at < 0) return "";
  const end = src.indexOf("\n}", at);
  return end < 0 ? src.slice(at) : src.slice(at, end + 2);
};

const fresh = () => createInitialState("mb28-loghistory", 7);
const withState = (rows: number, dropped?: number) => {
  const s = fresh();
  s.events.log = Array.from({ length: rows }, (_, i) => ({ day: i, title: `事${i}`, result: `结果${i}` }));
  if (typeof dropped === "number") (s.events as typeof s.events & { logDropped?: number }).logDropped = dropped;
  return s;
};

afterEach(() => {
  if (ledgerMoreShown()) toggleLedgerMore();
  resetLedgerReloadHint();
});

describe("P1005 · sim 侧记账（源码层）", () => {
  it("三条裁断路径都改成了 trimEventLog，不再有裸裁断", () => {
    for (const sig of ["function logYield(", "export function resolveEvent(", "export function dismissEvent("]) {
      const body = bodyOf(evSrc, sig);
      expect(body).not.toBe("");
      expect(body).toContain("trimEventLog(");
      expect(body).not.toContain("length = EVENT_LOG_LIMIT");
    }
  });

  it("trimEventLog 是累加，不是记最后一批", () => {
    expect(evSrc).toContain("function trimEventLog(");
    expect(evSrc).toContain("ev.logDropped = eventLogDropped(state) + over;");
  });

  it("出口 eventLogDropped 兜住老档与脏值", () => {
    expect(evSrc).toContain("export function eventLogDropped(state: GameState): number");
    expect(eventLogDropped(withState(20))).toBe(0);
    expect(eventLogDropped(withState(20, -3))).toBe(0);
    expect(eventLogDropped(withState(20, Number.NaN))).toBe(0);
    expect(eventLogDropped(withState(20, 7))).toBe(7);
  });

  /**
   * 批 MB30′（解 P1015/P1016）把丢条四格**正经写进了 `state.ts` 的 `EventRuntime`**，
   * 原来那句「用交叉类型绕过去、不碰 state.ts」的老口径到此为止：
   * 日期要跨进程存档，绕不过去，交叉类型反而让新格子在类型上不存在。
   * 判据随之改成「四格都得是 state.ts 的显式字段」——强度没降，只是钉的东西换了。
   */
  it("丢条四格是 state.ts 的显式字段（批 MB30′ 起不再用交叉类型绕过）", () => {
    expect(evSrc).not.toContain("type EventRuntimeWithDropped");
    expect(stateSrc).toContain("logDropped?: number;");
    expect(stateSrc).toContain("logDroppedFirstDay?: number;");
    expect(stateSrc).toContain("logDroppedLastDay?: number;");
    expect(stateSrc).toContain("logDroppedLegacy?: boolean;");
  });
});

describe("P1005 · 账本直读（源码层 + 形状）", () => {
  it("账本从 sim 的出口取数，段尾印 data-evlog-dropped", () => {
    expect(ledSrc).toContain(
      'import { eventLogDropped, eventLogDroppedSpan, eventLogDroppedUnknown } from "../../sim/events";',
    );
    expect(ledSrc).toContain("const dropped = eventLogDropped(s);");
    expect(ledSrc).toContain("data-evlog-dropped");
    expect(ledSrc).toContain("更早的 ${dropped} 条没记");
  });

  it("收起态与展开态都有；0 条不印；不带 data-act", () => {
    expect(ledgerHtml(withState(20, 3))).toContain("更早的 3 条没记");
    expect(ledgerHtml(withState(20, 0))).not.toContain("data-evlog-dropped");
    toggleLedgerMore();
    const html = ledgerHtml(withState(20, 3));
    expect(html).toContain("更早的 3 条没记");
    const tag = html.match(/<div[^>]*data-evlog-dropped[^>]*>/)?.[0] ?? "";
    expect(tag).not.toContain("data-act");
  });

  it("界面不写存档、不自己估数字", () => {
    expect(ledSrc).not.toMatch(/\bs\.[A-Za-z_]+\s*=[^=]/);
    const s = withState(20, 3);
    const before = JSON.stringify(s);
    ledgerHtml(s);
    expect(JSON.stringify(s)).toBe(before);
  });
});
