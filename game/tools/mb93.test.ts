/*
  批 MB93′ · 阿莫记得你 —— 纯逻辑 / 存储适配 / 导出块 / 面板摘要 单测。
  时间与历史全部注入；不依赖真实日期、真实 localStorage。
*/
import { describe, expect, it } from "vitest";
import {
  AMO_MEMORY_KEY,
  AMO_DIALECT_KEY,
  MEMORY_COOLDOWN_GAP,
  MEMORY_EXPIRE_DAYS,
  MEMORY_MAX_FACTS,
  MEMORY_SILENT_DAYS,
  MEMORY_TEMPLATES,
  attachMemoryBlock,
  buildMemoryExportBlock,
  clearMemoryOnNewGame,
  clearMemoryStorage,
  describeMemoryFact,
  emptyMemoryDoc,
  extractFacts,
  forgetMemoryFact,
  lineForDay,
  loadMemoryDoc,
  memoryPanelItems,
  mergeFacts,
  normalizeDoc,
  prefsFromStorage,
  readMemoryBlockFromExport,
  saveMemoryDoc,
  selectMemoryLine,
  textForTemplate,
  updateMemoryDoc,
  type AmoMemoryDoc,
  type DayLog,
  type MemoryFact,
  type MemoryStorage,
} from "../src/memory/amoMemory";

class MemStorage implements MemoryStorage {
  data = new Map<string, string>();
  failSet = false;
  failGet = false;
  failRemove = false;
  getItem(k: string): string | null {
    if (this.failGet) throw new Error("get denied");
    return this.data.has(k) ? (this.data.get(k) as string) : null;
  }
  setItem(k: string, v: string): void {
    if (this.failSet) throw new Error("quota");
    this.data.set(k, v);
  }
  removeItem(k: string): void {
    if (this.failRemove) throw new Error("remove denied");
    this.data.delete(k);
  }
}

const steadyDays = (days: number[]): DayLog[] => days.map((day) => ({ day, cardKind: "steady" }));
const gambleDays = (days: number[]): DayLog[] => days.map((day) => ({ day, cardKind: "gamble" }));

function fact(partial: Partial<MemoryFact> & Pick<MemoryFact, "id" | "kind">): MemoryFact {
  return {
    params: {},
    evidenceCount: 1,
    firstDay: 1,
    lastDay: 1,
    lastMentionedDay: 0,
    ...partial,
  };
}

describe("MB93′ amoMemory · 四类白名单与门槛", () => {
  it("IT-01a 出牌习惯：近 7 天同类 ≥3 且严格多于另一类（并列不算）", () => {
    expect(extractFacts(steadyDays([1, 2]), undefined, 2)).toEqual([]);
    const three = extractFacts(steadyDays([1, 2, 3]), undefined, 3);
    const habit = three.find((f) => f.id === "play-habit:steady");
    expect(habit).toBeTruthy();
    expect(habit?.params).toEqual({ kind: "steady", label: "稳牌", count: 3 });
    expect(habit?.evidenceCount).toBe(3);
    expect(habit?.firstDay).toBe(1);
    expect(habit?.lastDay).toBe(3);
    // 并列 3 vs 3 不算
    const tie = extractFacts([...steadyDays([1, 2, 3]), ...gambleDays([4, 5, 6])], undefined, 6);
    expect(tie.some((f) => f.kind === "play-habit")).toBe(false);
    // 赌牌 4 > 稳牌 3 → 只出赌牌
    const moreGamble = extractFacts([...steadyDays([1, 2, 3]), ...gambleDays([1, 2, 3, 4])], undefined, 4);
    const gambles = moreGamble.filter((f) => f.kind === "play-habit");
    expect(gambles.map((f) => f.id)).toEqual(["play-habit:gamble"]);
    expect(gambles[0].params).toEqual({ kind: "gamble", label: "赌牌", count: 4 });
    // 窗口只认近 7 天（day-6..day）
    const old = extractFacts(steadyDays([1, 2, 3]), undefined, 10);
    expect(old.some((f) => f.kind === "play-habit")).toBe(false);
    const inWindow = extractFacts(steadyDays([4, 5, 6]), undefined, 10);
    expect(inWindow.some((f) => f.id === "play-habit:steady")).toBe(true);
  });

  it("IT-01b 常青招牌：同一 topDish 连续 ≥3 天，断一天/换一道就断链", () => {
    const ok = extractFacts(
      [
        { day: 1, topDish: "老友粉" },
        { day: 2, topDish: "老友粉" },
        { day: 3, topDish: "老友粉" },
      ],
      undefined,
      3,
    );
    const dish = ok.find((f) => f.kind === "signature-dish");
    expect(dish?.id).toBe("signature-dish:老友粉");
    expect(dish?.params).toEqual({ dish: "老友粉", streak: 3 });
    expect(ok.filter((f) => f.kind === "signature-dish")).toHaveLength(1);
    const broken = extractFacts(
      [
        { day: 1, topDish: "老友粉" },
        { day: 2, topDish: "老友粉" },
        { day: 4, topDish: "老友粉" },
      ],
      undefined,
      4,
    );
    expect(broken.some((f) => f.kind === "signature-dish")).toBe(false);
    const changed = extractFacts(
      [
        { day: 1, topDish: "老友粉" },
        { day: 2, topDish: "老友粉" },
        { day: 3, topDish: "螺蛳粉" },
      ],
      undefined,
      3,
    );
    expect(changed.some((f) => f.kind === "signature-dish")).toBe(false);
    // 只连续 2 天不够
    expect(extractFacts([{ day: 1, topDish: "A" }, { day: 2, topDish: "A" }], undefined, 2)).toEqual([]);
  });

  it("IT-01c 坚持营业：连续 ≥3 天真实营业；served=0/缺记录不算", () => {
    const ok = extractFacts(
      [
        { day: 1, operated: true },
        { day: 2, operated: true },
        { day: 3, operated: true },
      ],
      undefined,
      3,
    );
    const streak = ok.find((f) => f.id === "open-streak");
    expect(streak?.kind).toBe("open-streak");
    expect(streak?.params).toEqual({ streak: 3 });
    expect(streak?.evidenceCount).toBe(3);
    expect(streak?.firstDay).toBe(1);
    expect(streak?.lastDay).toBe(3);
    // 中间一天 operated=false
    const gap = extractFacts(
      [
        { day: 1, operated: true },
        { day: 2, operated: false },
        { day: 3, operated: true },
        { day: 4, operated: true },
      ],
      undefined,
      4,
    );
    expect(gap.some((f) => f.kind === "open-streak")).toBe(false);
    // 缺记录也断
    const missing = extractFacts([{ day: 1, operated: true }, { day: 3, operated: true }], undefined, 3);
    expect(missing.some((f) => f.kind === "open-streak")).toBe(false);
  });

  it("IT-01d 明示方言：只认玩家自己选过且为 dialect；没选过/普通话/未明示不抽", () => {
    expect(extractFacts([], { dialect: "dialect", dialectExplicit: true }, 3).some((f) => f.kind === "dialect")).toBe(true);
    expect(extractFacts([], { dialect: "dialect" }, 3).some((f) => f.kind === "dialect")).toBe(false);
    expect(extractFacts([], { dialect: "mandarin", dialectExplicit: true }, 3).some((f) => f.kind === "dialect")).toBe(false);
    expect(extractFacts([], undefined, 3).some((f) => f.kind === "dialect")).toBe(false);
    const d = extractFacts([], { dialect: "dialect", dialectExplicit: true, dialectSinceDay: 2 }, 5).find(
      (f) => f.kind === "dialect",
    );
    expect(d?.params).toEqual({ dialect: "南宁话" });
    expect(d?.firstDay).toBe(2);
    expect(d?.lastDay).toBe(5);
    // prefsFromStorage：键不存在＝没选过
    const st = new MemStorage();
    expect(prefsFromStorage(st).dialectExplicit).toBe(false);
    st.setItem(AMO_DIALECT_KEY, "dialect");
    expect(prefsFromStorage(st)).toEqual({ dialect: "dialect", dialectExplicit: true });
    st.setItem(AMO_DIALECT_KEY, "mandarin");
    expect(extractFacts([], prefsFromStorage(st), 3).some((f) => f.kind === "dialect")).toBe(false);
  });

  it("IT-02 脏数据/缺字段/NaN 一律跳过，不猜不崩", () => {
    const dirty = [
      null,
      undefined,
      {},
      { day: Number.NaN },
      { day: "3" },
      { day: 1, cardKind: "whatever" },
      { day: 2, topDish: 123 },
      { day: 3, operated: "yes" },
      { day: -1, operated: true },
    ] as unknown as DayLog[];
    expect(() => extractFacts(dirty, undefined, 3)).not.toThrow();
    expect(extractFacts(dirty, undefined, 3)).toEqual([]);
    expect(extractFacts([], undefined, Number.NaN)).toEqual([]);
    expect(extractFacts([], undefined, 0)).toEqual([]);
    expect(normalizeDoc({ v: 2, schema: "x" })).toBeNull();
    expect(normalizeDoc("nope")).toBeNull();
    const messy = normalizeDoc({
      v: 1,
      schema: "amo-memory-v1",
      history: [{ day: 1, operated: true }, null, { day: "x" }],
      facts: [{ id: 5 }, { id: "open-streak", kind: "nope" }],
      lastShownDay: "x",
    });
    expect(messy).not.toBeNull();
    expect(messy?.facts).toEqual([]);
    expect(messy?.history).toHaveLength(1);
    expect(messy?.lastShownDay).toBe(0);
  });

  it("IT-03 去重加权：同事实只更新证据与最近出现日，firstDay/lastMentionedDay 保留", () => {
    const d3 = extractFacts(
      [
        { day: 1, operated: true },
        { day: 2, operated: true },
        { day: 3, operated: true },
      ],
      undefined,
      3,
    );
    const prev = d3.map((f) => ({ ...f, lastMentionedDay: 3 }));
    // day4 又营业 → streak 4，但 lastMentionedDay 仍 3、firstDay 仍 1
    const d4 = extractFacts(
      [
        { day: 1, operated: true },
        { day: 2, operated: true },
        { day: 3, operated: true },
        { day: 4, operated: true },
      ],
      undefined,
      4,
    );
    const merged = mergeFacts(prev, d4, 4);
    const s = merged.filter((f) => f.id === "open-streak");
    expect(s).toHaveLength(1);
    expect(s[0].evidenceCount).toBe(4);
    expect(s[0].firstDay).toBe(1);
    expect(s[0].lastDay).toBe(4);
    expect(s[0].lastMentionedDay).toBe(3);
  });

  it("IT-04 最多 12 条：超限按 lastDay → evidenceCount → id 确定性先出局", () => {
    const many: MemoryFact[] = [];
    for (let i = 1; i <= 13; i += 1) {
      const id = `signature-dish:d${String(i).padStart(2, "0")}`;
      many.push(fact({ id, kind: "signature-dish", evidenceCount: 3, lastDay: 10 }));
    }
    // 让 d13 证据最强、d01 证据最弱，检验「证据强者优先留」
    many[12] = { ...many[12], evidenceCount: 9 };
    many[0] = { ...many[0], evidenceCount: 2 };
    const kept = mergeFacts([], many, 10);
    expect(kept).toHaveLength(MEMORY_MAX_FACTS);
    const ids = kept.map((f) => f.id);
    expect(ids).toContain("signature-dish:d13");
    expect(ids).not.toContain("signature-dish:d01");
    // 再调一次顺序完全一样（确定性）
    expect(mergeFacts([], many, 10).map((f) => f.id)).toEqual(ids);
  });

  it("IT-05 14 天过期：day - lastDay > 14 剔除；差=14 尚在", () => {
    const old = fact({ id: "open-streak", kind: "open-streak", params: { streak: 3 }, evidenceCount: 3, firstDay: 1, lastDay: 1 });
    expect(mergeFacts([old], [], 1 + MEMORY_EXPIRE_DAYS)).toHaveLength(1);
    expect(mergeFacts([old], [], 2 + MEMORY_EXPIRE_DAYS)).toEqual([]);
    expect(selectMemoryLine([old], 1 + MEMORY_EXPIRE_DAYS, 0)).not.toBeNull();
    expect(selectMemoryLine([old], 2 + MEMORY_EXPIRE_DAYS, 0)).toBeNull();
  });

  it("IT-06 模板：每类 ≥2 条、参数填满、无空占位、无禁用词、同输入同输出", () => {
    const sample: Record<string, MemoryFact> = {
      "play-habit": fact({ id: "play-habit:steady", kind: "play-habit", params: { kind: "steady", label: "稳牌", count: 4 } }),
      "signature-dish": fact({ id: "signature-dish:老友粉", kind: "signature-dish", params: { dish: "老友粉", streak: 4 } }),
      "open-streak": fact({ id: "open-streak", kind: "open-streak", params: { streak: 4 } }),
      dialect: fact({ id: "dialect:nanning", kind: "dialect", params: { dialect: "南宁话" } }),
    };
    const banned = /监视|监控|画像|一切|永远|一直在/;
    for (const [kind, f] of Object.entries(sample)) {
      const tpls = MEMORY_TEMPLATES.filter((t) => t.kind === kind);
      expect(tpls.length).toBeGreaterThanOrEqual(2);
      expect(new Set(tpls.map((t) => t.id)).size).toBe(tpls.length);
      for (const t of tpls) {
        const text = textForTemplate(f, t.id) as string;
        expect(text).toBeTruthy();
        expect(text).not.toMatch(/[{}]/);
        expect(text).not.toMatch(banned);
        expect(text).not.toContain("undefined");
        expect(textForTemplate(f, t.id)).toBe(text);
        for (const [k, v] of Object.entries(f.params)) {
          if (k === "kind") continue; // 内部判别用的枚举，不进文案
          if (typeof v === "string" && v.length >= 2) expect(text).toContain(v);
        }
        if (kind === "play-habit") expect(text).toContain("4");
        if (kind === "signature-dish") expect(text).toContain("4");
        if (kind === "open-streak") expect(text).toContain("4");
      }
    }
    expect(textForTemplate(sample["open-streak"], "play-habit-a")).toBeNull();
  });

  it("IT-07 前两天一律不展示；day3 起才可能", () => {
    const f = fact({ id: "dialect:nanning", kind: "dialect", params: { dialect: "南宁话" }, evidenceCount: 1, firstDay: 1, lastDay: MEMORY_SILENT_DAYS + 1 });
    expect(MEMORY_SILENT_DAYS).toBe(2);
    expect(selectMemoryLine([f], 1, 0)).toBeNull();
    expect(selectMemoryLine([f], 2, 0)).toBeNull();
    expect(selectMemoryLine([f], 3, 0)).not.toBeNull();
    const doc = updateMemoryDoc(emptyMemoryDoc(), { day: 1, operated: true }, undefined, 1);
    expect(lineForDay(doc, 1, 1).line).toBeNull();
    expect(lineForDay(doc, 2, 2).line).toBeNull();
  });

  it("IT-08 冷却：提后 3 天不提；日差 >=4 才可再提；无别的事实就返回 null", () => {
    expect(MEMORY_COOLDOWN_GAP).toBe(4);
    const f = fact({ id: "open-streak", kind: "open-streak", params: { streak: 3 }, evidenceCount: 3, firstDay: 1, lastDay: 3, lastMentionedDay: 3 });
    expect(selectMemoryLine([f], 4, 0)).toBeNull();
    expect(selectMemoryLine([f], 5, 0)).toBeNull();
    expect(selectMemoryLine([f], 6, 0)).toBeNull();
    const ok = selectMemoryLine([f], 7, 7);
    expect(ok?.factId).toBe("open-streak");
    expect(ok?.mentionKey).toBe("open-streak@7");
  });

  it("IT-09 同日幂等：同 day 重复调 lineForDay 返回同一句，不换句不再消耗", () => {
    const f = fact({ id: "open-streak", kind: "open-streak", params: { streak: 3 }, evidenceCount: 3, firstDay: 1, lastDay: 3 });
    const base: AmoMemoryDoc = { ...emptyMemoryDoc(), facts: [f] };
    const first = lineForDay(base, 3, 3);
    expect(first.line).not.toBeNull();
    expect(first.doc.lastShownDay).toBe(3);
    expect(first.doc.facts[0].lastMentionedDay).toBe(3);
    const again = lineForDay(first.doc, 3, 99);
    expect(again.line).toEqual(first.line);
    expect(again.doc).toBe(first.doc);
    // 即使把 cycle 换掉也不换句
    expect(lineForDay(first.doc, 3, 77).line?.text).toBe(first.line?.text);
    // 同 day 反复调永不产生第二条
    expect(lineForDay(first.doc, 3, 1).line?.templateId).toBe(first.line?.templateId);
  });

  it("IT-10 每天最多 1 条 + 轮换：两个事实合格时次日换另一条，冷却中的不再选", () => {
    const a = fact({ id: "open-streak", kind: "open-streak", params: { streak: 3 }, evidenceCount: 3, firstDay: 1, lastDay: 5 });
    const b = fact({ id: "dialect:nanning", kind: "dialect", params: { dialect: "南宁话" }, evidenceCount: 1, firstDay: 1, lastDay: 5 });
    const doc0 = updateMemoryDoc({ ...emptyMemoryDoc(), facts: [a, b] }, null, undefined, 5);
    const d5 = lineForDay(doc0, 5, 0);
    expect(d5.line?.factId).toBe("open-streak");
    const d6 = lineForDay(d5.doc, 6, 0);
    expect(d6.line?.factId).toBe("dialect:nanning");
    const d7 = lineForDay(d6.doc, 7, 0);
    expect(d7.line).toBeNull();
    // 每事实冷却期内不会出现
    expect(d7.doc.facts.find((f) => f.id === "open-streak")?.lastMentionedDay).toBe(5);
    expect(d7.doc.facts.find((f) => f.id === "dialect:nanning")?.lastMentionedDay).toBe(6);
  });

  it("IT-11 确定性：同输入两次深等；cycle 轮换可复算", () => {
    const f = fact({ id: "signature-dish:老友粉", kind: "signature-dish", params: { dish: "老友粉", streak: 3 }, evidenceCount: 3, firstDay: 1, lastDay: 3 });
    const l1 = selectMemoryLine([f], 3, 0);
    const l2 = selectMemoryLine([{ ...f }], 3, 0);
    expect(l1).toEqual(l2);
    expect(l1?.text).toContain("老友粉");
    const a = selectMemoryLine([f], 3, 0) as NonNullable<ReturnType<typeof selectMemoryLine>>;
    const b = selectMemoryLine([f], 3, 1) as NonNullable<ReturnType<typeof selectMemoryLine>>;
    expect(a.templateId).not.toBe(b.templateId);
    expect(a.mentionKey).toBe(b.mentionKey);
  });

  it("IT-12 历史写入幂等：同一天 updateMemoryDoc 两次不会算两倍", () => {
    let doc = emptyMemoryDoc();
    doc = updateMemoryDoc(doc, { day: 1, operated: true, cardKind: "steady", topDish: "老友粉" }, undefined, 1);
    doc = updateMemoryDoc(doc, { day: 1, operated: true, cardKind: "steady", topDish: "老友粉" }, undefined, 1);
    doc = updateMemoryDoc(doc, { day: 2, operated: true, cardKind: "steady", topDish: "老友粉" }, undefined, 2);
    doc = updateMemoryDoc(doc, { day: 3, operated: true, cardKind: "steady", topDish: "老友粉" }, undefined, 3);
    expect(doc.history).toHaveLength(3);
    const open = doc.facts.find((f) => f.id === "open-streak");
    expect(open?.evidenceCount).toBe(3);
    expect(doc.facts.find((f) => f.id === "play-habit:steady")?.evidenceCount).toBe(3);
    expect(doc.facts.some((f) => f.id === "signature-dish:老友粉")).toBe(true);
    // 记忆句不单独存全文：整份文档序列化里没有模板句子
    const json = JSON.stringify(doc);
    expect(json).not.toContain("阿莫记着呢");
    expect(json).not.toContain("连着 ");
    expect(json).not.toContain("开门营业，阿莫");
  });
});

describe("MB93′ amoMemory · 本机存储 / 清除 / 导出块 / 面板摘要", () => {
  it("IT-13a 读：缺键 / 坏 JSON / 别的 schema / get 抛错 → 空记忆", () => {
    const st = new MemStorage();
    expect(loadMemoryDoc(st)).toEqual(emptyMemoryDoc());
    st.setItem(AMO_MEMORY_KEY, "{not json");
    expect(loadMemoryDoc(st)).toEqual(emptyMemoryDoc());
    st.setItem(AMO_MEMORY_KEY, JSON.stringify({ v: 99, schema: "x" }));
    expect(loadMemoryDoc(st)).toEqual(emptyMemoryDoc());
    st.failGet = true;
    expect(loadMemoryDoc(st)).toEqual(emptyMemoryDoc());
    expect(loadMemoryDoc(null)).toEqual(emptyMemoryDoc());
  });

  it("IT-13b 写：set 抛错返回 false 不崩；正常往返一致", () => {
    const st = new MemStorage();
    const doc = updateMemoryDoc(emptyMemoryDoc(), { day: 1, operated: true }, undefined, 1);
    expect(saveMemoryDoc(st, doc)).toBe(true);
    expect(loadMemoryDoc(st)).toEqual(doc);
    st.failSet = true;
    expect(saveMemoryDoc(st, doc)).toBe(false);
  });

  it("IT-13c 清除：成功删键；remove 抛错 → false 且原样保留；单条忘掉写墓碑不再被重抽", () => {
    const st = new MemStorage();
    let doc = emptyMemoryDoc();
    doc = updateMemoryDoc(doc, { day: 1, operated: true }, undefined, 1);
    doc = updateMemoryDoc(doc, { day: 2, operated: true }, undefined, 2);
    doc = updateMemoryDoc(doc, { day: 3, operated: true }, undefined, 3);
    saveMemoryDoc(st, doc);
    const before = st.getItem(AMO_MEMORY_KEY) as string;
    st.failRemove = true;
    expect(clearMemoryStorage(st)).toBe(false);
    expect(st.getItem(AMO_MEMORY_KEY)).toBe(before);
    st.failRemove = false;
    // 单条清除：set 失败 → 原样保留
    st.failSet = true;
    const failed = forgetMemoryFact(st, "open-streak");
    expect(failed.ok).toBe(false);
    expect(failed.doc.facts.some((f) => f.id === "open-streak")).toBe(true);
    st.failSet = false;
    const done = forgetMemoryFact(st, "open-streak");
    expect(done.ok).toBe(true);
    expect(done.doc.facts.some((f) => f.id === "open-streak")).toBe(false);
    expect(done.doc.forgotten).toContain("open-streak");
    // 同日再收口一次也不会把忘掉的重新抽回来
    const again = updateMemoryDoc(done.doc, { day: 3, operated: true }, undefined, 3);
    expect(again.facts.some((f) => f.id === "open-streak")).toBe(false);
    // 全清成功
    expect(clearMemoryStorage(st)).toBe(true);
    expect(loadMemoryDoc(st)).toEqual(emptyMemoryDoc());
  });

  it("IT-14 新档/重置清记忆；导出附可选块、旧包兼容、坏块拒绝", () => {
    const st = new MemStorage();
    const doc = updateMemoryDoc(emptyMemoryDoc(), { day: 3, operated: true, topDish: "老友粉" }, undefined, 3);
    saveMemoryDoc(st, doc);
    expect(loadMemoryDoc(st).history).toHaveLength(1);
    clearMemoryOnNewGame(st);
    expect(loadMemoryDoc(st)).toEqual(emptyMemoryDoc());
    // 导出：旧信封 + 可选 memory 块，format/sum/payload 原样
    saveMemoryDoc(st, doc);
    const envelope = JSON.stringify({ format: "laoyoufen-save-io-v1", sum: "deadbeef", payload: "{\"a\":1}" });
    const withMem = attachMemoryBlock(envelope, st);
    const env = JSON.parse(withMem);
    expect(env.format).toBe("laoyoufen-save-io-v1");
    expect(env.sum).toBe("deadbeef");
    expect(env.payload).toBe("{\"a\":1}");
    expect(env.memory).toEqual(buildMemoryExportBlock(st));
    const back = readMemoryBlockFromExport(withMem);
    expect(back.present).toBe(true);
    expect(back.ok).toBe(true);
    expect(back.doc).toEqual(doc);
    // 旧包（无 memory 键）可读，present=false
    const legacy = readMemoryBlockFromExport(envelope);
    expect(legacy).toEqual({ present: false, ok: true, doc: null });
    // 坏块拒绝
    const bad = readMemoryBlockFromExport(JSON.stringify({ ...env, memory: { v: 1, schema: "amo-memory-v1", facts: "x" } }));
    expect(bad.present).toBe(true);
    expect(bad.ok).toBe(false);
    // 非 JSON → 当作旧数据，不崩
    expect(readMemoryBlockFromExport("garbage")).toEqual({ present: false, ok: true, doc: null });
  });

  it("IT-15 面板摘要：空态/人话，不含内部 id / evidenceCount 数字 / 置信分", () => {
    expect(memoryPanelItems(emptyMemoryDoc())).toEqual([]);
    const facts: MemoryFact[] = [
      fact({ id: "play-habit:steady", kind: "play-habit", params: { kind: "steady", label: "稳牌", count: 5 }, evidenceCount: 5, lastDay: 6 }),
      fact({ id: "signature-dish:老友粉", kind: "signature-dish", params: { dish: "老友粉", streak: 4 }, evidenceCount: 4, lastDay: 6 }),
      fact({ id: "open-streak", kind: "open-streak", params: { streak: 6 }, evidenceCount: 6, lastDay: 6 }),
      fact({ id: "dialect:nanning", kind: "dialect", params: { dialect: "南宁话" }, evidenceCount: 1, lastDay: 6 }),
    ];
    const items = memoryPanelItems({ ...emptyMemoryDoc(), facts });
    expect(items).toHaveLength(4);
    for (const it of items) {
      expect(it.label).not.toMatch(/\d/);
      expect(it.label).not.toContain(it.factId);
      expect(it.label).not.toContain(":");
      expect(it.label).not.toMatch(/置信|evidence|score|id/i);
    }
    expect(items.map((i) => i.label)).toEqual([
      "你最近出牌偏「稳牌」",
      "「老友粉」连着几天都是卖得最好的那碗",
      "连着几天都开门营业",
      "你把阿莫的话调成了南宁话",
    ]);
    expect(describeMemoryFact(facts[3])).toContain("南宁话");
  });
});
