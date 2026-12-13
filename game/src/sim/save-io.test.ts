import { describe, expect, it } from "vitest";
import { deserialize, serialize } from "./save";
import {
  SAVE_FILE_FORMAT,
  SAVE_FILE_PREFIX,
  applyImported,
  buildExportedText,
  checkImportText,
  checksumOf,
  exportFileName,
} from "./save-io";
import { createInitialState, SAVE_VERSION, type GameState } from "./state";

/** 一条合法的日结单（账本面板读的就是 `state.days`，所以往返要比它的条数） */
function dayRecord(month: number, day: number, revenue: number): GameState["days"][number] {
  return { month, day, revenue, served: 6, lost: 0, avgSat: 62, price: 12, taste: 55, cash: revenue };
}

/** 一个「已经玩过一阵」的局面：四项读数都不是初始值，往返才能真的比出来 */
function playedState() {
  const s = createInitialState("player-io", 20260101);
  s.day = 12;
  s.cash = 4321.5;
  s.phase = "prep";
  // setup 阶段的空 `site` 会在读档时被迁移成默认铺位，那样「逐位相同」就说不清了；
  // 这里用一个**已经开张**的局面：铺位与店名都定了，读回来应当一模一样。
  s.site = "alley";
  s.shopName = "阿婆老友粉";
  s.days = [dayRecord(0, 10, 120), dayRecord(0, 11, 180)];
  return s;
}

/** 只改信封里的 payload 一个字符（sum 保持旧值）—— 这就是「改一位数字」 */
function tamperPayload(text: string, mutate: (payload: string) => string): string {
  const env = JSON.parse(text) as { format: string; sum: string; payload: string };
  env.payload = mutate(env.payload);
  return JSON.stringify(env);
}

describe("存档进出（批 MB31′ / P1034）", () => {
  it("A1 往返：导出 → 导入，phase / 现金 / 天数 / 账本条数 四项逐位相同", () => {
    const s = playedState();
    const back = checkImportText(buildExportedText(s));
    expect(back.ok).toBe(true);
    if (!back.ok) return;
    expect(back.state.phase).toBe(s.phase);
    expect(back.state.cash).toBe(s.cash);
    expect(back.state.day).toBe(s.day);
    expect(back.state.days.length).toBe(s.days.length);
    expect(back.state).toEqual(s);
  });

  it("A2 两次导出字节相同：同一局面连导两次，文件正文一模一样（时间戳只进文件名）", () => {
    const s = playedState();
    expect(buildExportedText(s)).toBe(buildExportedText(s));
    // 换成「过了一秒再导」也必须一样：payload 里不许出现任何时间/随机串
    const again = JSON.parse(buildExportedText(s)) as { payload: string };
    expect(again.payload).toBe(serialize(s));
    expect(again.payload).not.toMatch(/exportedAt|timestamp|random/i);
  });

  it("A2 文件名带天数与时间戳，且两次不同、payload 不含时间戳（T13）", () => {
    const a = exportFileName(12, new Date(2026, 11, 13, 8, 9, 10));
    const b = exportFileName(12, new Date(2026, 11, 13, 8, 9, 11));
    expect(a).toBe(`${SAVE_FILE_PREFIX}-12天-20261213-080910.json`);
    expect(b).toBe(`${SAVE_FILE_PREFIX}-12天-20261213-080911.json`);
    expect(a).not.toBe(b);
    expect(buildExportedText(playedState())).not.toContain("080910");
  });

  it("A3① 截掉后半段必须拒绝（broken-json），且不返回任何 state", () => {
    const text = buildExportedText(playedState());
    const half = text.slice(0, Math.floor(text.length / 2));
    const r = checkImportText(half);
    expect(r.ok).toBe(false);
    if (r.ok) return;
    expect(r.code).toBe("broken-json");
    expect(r.message).toContain("不完整");
  });

  it("A3② 改一位数字必须拒绝（tampered）：现金 4321.5 → 9321.5", () => {
    const text = buildExportedText(playedState());
    const bad = tamperPayload(text, (p) => p.replace("4321.5", "9321.5"));
    expect(bad).not.toBe(text);
    const r = checkImportText(bad);
    expect(r.ok).toBe(false);
    if (r.ok) return;
    expect(r.code).toBe("tampered");
    expect(r.message).toContain("没动");
  });

  it("A3③ version 改成未来版本必须拒绝（future-version），话术说「版本过高」而不是「被改过」", () => {
    const text = buildExportedText(playedState());
    const bad = tamperPayload(text, (p) => p.replace(`"saveVersion":${SAVE_VERSION}`, `"saveVersion":${SAVE_VERSION + 7}`));
    const r = checkImportText(bad);
    expect(r.ok).toBe(false);
    if (r.ok) return;
    expect(r.code).toBe("future-version");
    expect(r.message).toContain("更新的版本");
    expect(r.message).toContain(`v${SAVE_VERSION + 7}`);
  });

  it("A3 别的 JSON 不当存档：随便一段合法 JSON 判 not-export", () => {
    expect((checkImportText("{}") as { code?: string }).code).toBe("not-export");
    expect((checkImportText("[]") as { code?: string }).code).toBe("not-export");
    expect((checkImportText(`{"format":"x","payload":"{}"}`) as { code?: string }).code).toBe("not-export");
    expect((checkImportText("") as { code?: string }).code).toBe("empty");
    expect((checkImportText("   ") as { code?: string }).code).toBe("empty");
  });

  it("信封字段集合固定：format / sum / payload 三个，不多不少", () => {
    const env = JSON.parse(buildExportedText(playedState())) as Record<string, unknown>;
    expect(Object.keys(env).sort()).toEqual(["format", "payload", "sum"]);
    expect(env.format).toBe(SAVE_FILE_FORMAT);
    expect(typeof env.sum).toBe("string");
    expect(env.sum).toBe(checksumOf(String(env.payload)));
  });

  it("A4 导入不改存档形状：字段集合、SAVE_VERSION 与导入前完全一致", () => {
    const s = playedState();
    const keysBefore = Object.keys(s).sort();
    const versionBefore = s.saveVersion;
    const text = buildExportedText(s);
    const loaded = checkImportText(text);
    expect(loaded.ok).toBe(true);
    if (!loaded.ok) return;
    expect(Object.keys(loaded.state).sort()).toEqual(keysBefore);
    expect(loaded.state.saveVersion).toBe(versionBefore);
    expect(SAVE_VERSION).toBe(versionBefore);
  });

  it("就地灌回：同一个对象引用被改写，不是换一个新对象（HUD / __laoyou.state 都抓着它）", () => {
    const live = createInitialState("player-live", 7);
    const saved = playedState();
    const ref = live;
    applyImported(live, saved);
    expect(live).toBe(ref);
    expect(live.day).toBe(12);
    expect(live.cash).toBe(4321.5);
    expect(live.days.length).toBe(2);
    // 灌回来之后仍然是一份合法存档（不许因为就地覆盖而变得读不回来）
    expect(deserialize(serialize(live))).not.toBeNull();
  });

  it("校验和：同串同值、改一个字符就变", () => {
    expect(checksumOf("abc")).toBe(checksumOf("abc"));
    expect(checksumOf("abc")).not.toBe(checksumOf("abd"));
    expect(checksumOf("")).toHaveLength(8);
    expect(checksumOf("老友粉")).toMatch(/^[0-9a-f]{8}$/);
  });
});
