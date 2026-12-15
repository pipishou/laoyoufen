/*
  批 MB48a′（解 P1038 坏档不静默覆盖）：读档失败时必须「先备份原件 → 再走新档」。

  这里守四件事（任务书判据）：
    ① 三种坏档（JSON 非法 / 字段校验不过 / 版本不认）各一条：都给提示文案 + 备份键里的内容 = 原文；
    ② 合法档走原路径：不写备份键、不出提示、state 拿得回来；
    ③ 旧备份绝不覆盖（第二份坏档落 `.2`，第一份原样留着）；
    ④ 备份键不进正常存档链路（serialize / 导出信封里都看不到它）。
*/
import { describe, it, expect } from "vitest";
import { createInitialState, type GameState } from "../src/sim/state";
import { serialize } from "../src/sim/save";
import {
  BAD_SAVE_MESSAGE,
  BAD_SAVE_MESSAGE_NO_BACKUP,
  BAD_SAVE_STORAGE_KEY,
  badSaveFileName,
  backupBadSave,
  buildExportedText,
  exportFileName,
  readBootSave,
} from "../src/sim/save-io";

class MemStore implements Storage {
  private m = new Map<string, string>();
  get length(): number {
    return this.m.size;
  }
  clear(): void {
    this.m.clear();
  }
  getItem(k: string): string | null {
    return this.m.has(k) ? (this.m.get(k) as string) : null;
  }
  key(i: number): string | null {
    return Array.from(this.m.keys())[i] ?? null;
  }
  removeItem(k: string): void {
    this.m.delete(k);
  }
  setItem(k: string, v: string): void {
    this.m.set(k, String(v));
  }
}

class FullStore extends MemStore {
  override setItem(): void {
    throw new Error("QuotaExceededError");
  }
}

/** 一份开张后的合法存档（相位 prep + 有 site，避开读档迁移，往返才说得清） */
function played(): GameState {
  const s = createInitialState("mb48a-test-seed", 48);
  s.phase = "prep";
  s.site = "alley";
  s.shopName = "阿婆老友粉";
  return s;
}

describe("MB48a′ 坏档不静默覆盖（P1038）", () => {
  it("①a JSON 非法：给提示 + 备份键内容逐字节等于原文", () => {
    const raw = '{"saveVersion":38,"cash":123,';
    const store = new MemStore();
    const r = readBootSave(raw, store);
    expect(r.state).toBeNull();
    expect(r.notice).not.toBeNull();
    expect(r.notice?.message).toBe(BAD_SAVE_MESSAGE);
    expect(r.notice?.raw).toBe(raw);
    expect(r.notice?.backupKey).toBe(BAD_SAVE_STORAGE_KEY);
    expect(store.getItem(BAD_SAVE_STORAGE_KEY)).toBe(raw);
  });

  it("①b 字段校验不过（合法 JSON 但 isGameState 不认）：给提示 + 备份", () => {
    const s = played();
    const obj = JSON.parse(serialize(s)) as Record<string, unknown>;
    obj.cash = "不是数字";
    const raw = JSON.stringify(obj);
    const store = new MemStore();
    const r = readBootSave(raw, store);
    expect(r.state).toBeNull();
    expect(r.notice?.message).toBe(BAD_SAVE_MESSAGE);
    expect(store.getItem(BAD_SAVE_STORAGE_KEY)).toBe(raw);
  });

  it("①c 版本不认（未来版本号）：给提示 + 备份", () => {
    const s = played();
    const obj = JSON.parse(serialize(s)) as Record<string, unknown>;
    obj.saveVersion = 999;
    const raw = JSON.stringify(obj);
    const store = new MemStore();
    const r = readBootSave(raw, store);
    expect(r.state).toBeNull();
    expect(r.notice?.message).toBe(BAD_SAVE_MESSAGE);
    expect(store.getItem(BAD_SAVE_STORAGE_KEY)).toBe(raw);
  });

  it("② 合法档走原路径：拿回 state、不出提示、不写备份键", () => {
    const raw = serialize(played());
    const store = new MemStore();
    const r = readBootSave(raw, store);
    expect(r.state).not.toBeNull();
    expect(r.state?.cash).toBe(played().cash);
    expect(r.notice).toBeNull();
    expect(store.getItem(BAD_SAVE_STORAGE_KEY)).toBeNull();
    expect(store.length).toBe(0);
  });

  it("③ 已有旧备份时不覆盖：第二份落 .2，第一份原样留着", () => {
    const store = new MemStore();
    store.setItem(BAD_SAVE_STORAGE_KEY, "old-bad-1");
    const raw = "{oops";
    const r = readBootSave(raw, store);
    expect(r.notice?.backupKey).toBe(`${BAD_SAVE_STORAGE_KEY}.2`);
    expect(store.getItem(BAD_SAVE_STORAGE_KEY)).toBe("old-bad-1");
    expect(store.getItem(`${BAD_SAVE_STORAGE_KEY}.2`)).toBe(raw);
  });

  it("④ 备份键不进正常存档/导出链路：serialize 与导出信封里都看不到它", () => {
    const raw = "{bad";
    const store = new MemStore();
    readBootSave(raw, store);
    expect(store.getItem(BAD_SAVE_STORAGE_KEY)).toBe(raw);
    const s = played();
    const ser = serialize(s);
    expect(ser.includes(BAD_SAVE_STORAGE_KEY)).toBe(false);
    const env = buildExportedText(s);
    expect(env.includes(BAD_SAVE_STORAGE_KEY)).toBe(false);
    expect(env.includes(raw)).toBe(false);
  });

  it("从没存过档 / 空串：不备份、不出提示（老路径）", () => {
    const store = new MemStore();
    expect(readBootSave(null, store)).toEqual({ state: null, notice: null });
    expect(readBootSave("", store)).toEqual({ state: null, notice: null });
    expect(store.length).toBe(0);
  });

  it("浏览器存不下（配额满）：照样提示，但话术不说「已留了一份」", () => {
    const raw = "{bad";
    const store = new FullStore();
    const r = readBootSave(raw, store);
    expect(r.state).toBeNull();
    expect(r.notice?.backupKey).toBeNull();
    expect(r.notice?.message).toBe(BAD_SAVE_MESSAGE_NO_BACKUP);
    expect(r.notice?.message.includes("留了一份")).toBe(false);
  });

  it("backupBadSave 在 store 为 null 时返回 null（不抛）", () => {
    expect(backupBadSave("{x", null)).toBeNull();
  });

  it("导出文件名：坏档原件是 .txt 且带时间戳；正常存档仍是 .json", () => {
    const at = new Date(2026, 11, 15, 9, 8, 7);
    expect(badSaveFileName(at)).toBe("laoyoufen-badsave-20261215-090807.txt");
    expect(exportFileName(7, at)).toBe("laoyoufen-save-7天-20261215-090807.json");
  });
});
