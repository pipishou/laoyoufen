import { describe, it, expect } from "vitest";
import { readFileSync } from "node:fs";
import path from "node:path";
import { createInitialState } from "../src/sim/state";
import { serialize, deserialize } from "../src/sim/save";
import { eventLogDropped } from "../src/sim/events";

/**
 * 批 MB28′（解 P1005 / P1014）· 主窗接线两条。
 *
 * 副窗2 把 sim 侧的丢弃计数做完了，但**存档清洗**与**面板缓存键**是 W0 的地盘：
 * - 存档不清洗 ⇒ 老档读出 `logDropped: "abc"` 这种脏值会让段尾印出 `NaN 条`；
 * - 缓存键不含它 ⇒ 只改计数不重画，段尾停在旧数字上（面板缓存键已踩 21 次）。
 */

const ROOT = path.resolve(__dirname, "..");

describe("P1005 存档：logDropped 清洗", () => {
  it("round-trip 保留正常计数", () => {
    const s = createInitialState("p1", 1);
    (s.events as { logDropped?: number }).logDropped = 7;
    const back = deserialize(serialize(s));
    expect(back).not.toBeNull();
    expect(eventLogDropped(back!)).toBe(7);
  });

  it("负数、小数、NaN、字符串都被压成合法值", () => {
    const raw = JSON.parse(serialize(createInitialState("p1", 1)));
    raw.events.logDropped = -4;
    expect(eventLogDropped(deserialize(JSON.stringify(raw))!)).toBe(0);

    raw.events.logDropped = 3.9;
    expect(eventLogDropped(deserialize(JSON.stringify(raw))!)).toBe(3);

    raw.events.logDropped = "abc";
    expect(eventLogDropped(deserialize(JSON.stringify(raw))!)).toBe(0);

    raw.events.logDropped = Number.NaN;
    expect(eventLogDropped(deserialize(JSON.stringify(raw))!)).toBe(0);
  });

  it("老档没有这一格 ⇒ 0，不是 NaN", () => {
    const raw = JSON.parse(serialize(createInitialState("p1", 1)));
    delete raw.events.logDropped;
    const back = deserialize(JSON.stringify(raw));
    expect(back).not.toBeNull();
    expect(eventLogDropped(back!)).toBe(0);
  });
});

describe("P1014 面板缓存键含 logDropped", () => {
  it("账本 key 那一行带上了 logDropped", () => {
    const src = readFileSync(path.join(ROOT, "src/ui/panels.ts"), "utf8");
    const at = src.indexOf("ledgerMoreShown() ?");
    expect(at).toBeGreaterThan(0);
    const line = src.slice(at, src.indexOf("\n", at));
    expect(line).toContain("logDropped");
    // 冰住形状：`?? 0` 缺了会让老档读成 undefined（段尾印「undefined 条」）
    expect(line).toMatch(/logDropped\s*\?\?\s*0/);
  });
});
