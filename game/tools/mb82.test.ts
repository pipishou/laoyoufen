import { describe, expect, it } from "vitest";
import { pickCards } from "../src/flow/cards";
import {
  AI_CALLS_KEY,
  AI_CACHE_KEY,
  createNarrativeStore,
  fnv1a,
  localEveningText,
  localMorningText,
  narrativeCacheKey,
  validateDailyText,
  aiNameOf,
  setAiName,
  type EveningText,
  type MorningText,
  type NarrativeCtx,
} from "../src/flow/narrative";
import { morningTemplate } from "../src/flow/template";
import { createInitialState, openShop } from "../src/sim/state";
import type { DailyFacts } from "../src/flow/types";

function memStorage(): Storage {
  const m = new Map<string, string>();
  return {
    get length() {
      return m.size;
    },
    clear: () => m.clear(),
    getItem: (k: string) => (m.has(k) ? (m.get(k) as string) : null),
    key: (i: number) => Array.from(m.keys())[i] ?? null,
    removeItem: (k: string) => {
      m.delete(k);
    },
    setItem: (k: string, v: string) => {
      m.set(k, String(v));
    },
  };
}

function facts(day = 2): DailyFacts {
  const s = createInitialState("mb82-test", 20261221);
  s.phase = "prep";
  openShop(s);
  return {
    day,
    weather: "平常天",
    phase: "prep",
    served: 40,
    revenue: 480,
    cost: 132,
    cash: s.cash,
    cashDelta: 88,
    score: 72,
    topDish: "老友粉",
    newRegulars: 1,
    lostMain: "",
    events: [],
    memory: [],
    settledMonth: false,
    notices: [],
  };
}

const CARDS = ["open_regular", "sour_up", "two_toppings"];

function goodMorning(): MorningText {
  return {
    greet: "清早，灶台热了，先把汤吊上。",
    brief: ["今天备料稳当，先把老友粉煮好。", "早市客人来得齐，手上别乱。", "味底守住了，钱匣就稳。",],
    cardWhy: {
      open_regular: "稳牌，先把熟客的嘴养住。",
      sour_up: "酸笋要多一点，味才立起来。",
      two_toppings: "料给足，客人愿意再回来。",
    },
  };
}

function goodEvening(): EveningText {
  return {
    headline: "今天这锅汤，熬稳了",
    body: "一天卖下来，客人记住的是锅气，钱匣慢慢厚起来。",
    best: "今日最佳：老友粉，街坊点头。",
    hook: "明天把火候再稳住一点。",
    hotlist: ["酸笋卖得快", "熟客回头多", "汤底还够用"],
  };
}

function response(obj: unknown, ok = true, status = 200): Response {
  return { ok, status, json: async () => obj } as unknown as Response;
}

function stubFetch(seq: Array<(init?: RequestInit) => Promise<Response>>): {
  fetchImpl: typeof fetch;
  calls: Array<{ url: string; body: Record<string, unknown> }>;
} {
  const calls: Array<{ url: string; body: Record<string, unknown> }> = [];
  const fetchImpl = (async (input: RequestInfo | URL, init?: RequestInit) => {
    calls.push({ url: String(input), body: init?.body ? (JSON.parse(String(init.body)) as Record<string, unknown>) : {} });
    const next = seq.shift();
    if (!next) throw new Error("no more stub responses");
    return next(init);
  }) as typeof fetch;
  return { fetchImpl, calls };
}

function ctxMorning(name = ""): NarrativeCtx {
  return {
    kind: "morning",
    day: 2,
    facts: facts(),
    cardIds: CARDS,
    memory: [],
    name: name || "阿莫",
  };
}

describe("MB82′ 护栏 validateDailyText", () => {
  it("合法晨报通过", () => {
    const r = validateDailyText(goodMorning(), "morning", facts(), CARDS);
    expect(r.ok).toBe(true);
    expect(r.reasons).toEqual([]);
    expect((r.clean as { greet: string }).greet).toBe("清早，灶台热了，先把汤吊上。");
  });

  it("合法晚报通过", () => {
    const r = validateDailyText(goodEvening(), "evening", facts(), CARDS);
    expect(r.ok).toBe(true);
    expect(r.reasons).toEqual([]);
  });

  it("半角阿拉伯数字被拦：digit", () => {
    const t = goodMorning();
    t.greet = "今天卖了40碗，稳。";
    const r = validateDailyText(t, "morning", facts(), CARDS);
    expect(r.ok).toBe(false);
    expect(r.reasons).toContain("digit");
    expect(r.clean && (r.clean as { greet: string | null }).greet).toBeNull();
  });

  it("全角阿拉伯数字被拦：digit", () => {
    const t = goodMorning();
    t.brief[1] = "今天卖出４０碗，稳。";
    const r = validateDailyText(t, "morning", facts(), CARDS);
    expect(r.ok).toBe(false);
    expect(r.reasons).toContain("digit");
  });

  it("中文数字不拦", () => {
    const t = goodMorning();
    t.brief[1] = "卖了四十碗，街坊都点头。";
    const r = validateDailyText(t, "morning", facts(), CARDS);
    expect(r.ok).toBe(true);
  });

  it("emoji 被拦：emoji", () => {
    const t = goodMorning();
    t.greet = "清早，灶台热了 😀";
    const r = validateDailyText(t, "morning", facts(), CARDS);
    expect(r.ok).toBe(false);
    expect(r.reasons).toContain("emoji");
  });

  it("greet 超长：too_long", () => {
    const t = goodMorning();
    t.greet = "一".repeat(41);
    const r = validateDailyText(t, "morning", facts(), CARDS);
    expect(r.ok).toBe(false);
    expect(r.reasons).toContain("too_long");
  });

  it("body 超过九十：too_long", () => {
    const t = goodEvening();
    t.body = "一".repeat(91);
    const r = validateDailyText(t, "evening", facts(), CARDS);
    expect(r.ok).toBe(false);
    expect(r.reasons).toContain("too_long");
  });

  it("空串：empty", () => {
    const t = goodMorning();
    t.greet = "   ";
    const r = validateDailyText(t, "morning", facts(), CARDS);
    expect(r.ok).toBe(false);
    expect(r.reasons).toContain("empty");
  });

  it("缺 greet：bad_shape", () => {
    const { greet: _g, ...rest } = goodMorning();
    void _g;
    const r = validateDailyText(rest, "morning", facts(), CARDS);
    expect(r.ok).toBe(false);
    expect(r.reasons).toContain("bad_shape");
  });

  it("brief 不是三条：bad_shape", () => {
    const t = goodMorning() as unknown as { brief: string[] };
    t.brief = ["只有一条"];
    const r = validateDailyText(t, "morning", facts(), CARDS);
    expect(r.ok).toBe(false);
    expect(r.reasons).toContain("bad_shape");
  });

  it("brief 含非字符串：bad_shape", () => {
    const t = goodMorning() as unknown as { brief: unknown[] };
    t.brief = ["一天", 3, "三天"];
    const r = validateDailyText(t, "morning", facts(), CARDS);
    expect(r.ok).toBe(false);
    expect(r.reasons).toContain("bad_shape");
  });

  it("cardWhy 多出未知键：unknown_card", () => {
    const t = goodMorning();
    t.cardWhy.hack_card = "不该出现。";
    const r = validateDailyText(t, "morning", facts(), CARDS);
    expect(r.ok).toBe(false);
    expect(r.reasons).toContain("unknown_card");
  });

  it("cardWhy 缺当日键：bad_shape", () => {
    const t = goodMorning();
    delete t.cardWhy.two_toppings;
    const r = validateDailyText(t, "morning", facts(), CARDS);
    expect(r.ok).toBe(false);
    expect(r.reasons).toContain("bad_shape");
  });

  it("黑名单竞品名被拦：banned", () => {
    const t = goodMorning();
    t.greet = "隔壁肯德基都没我们香。";
    const r = validateDailyText(t, "morning", facts(), CARDS);
    expect(r.ok).toBe(false);
    expect(r.reasons).toContain("banned");
  });

  it("非对象输入：bad_shape", () => {
    expect(validateDailyText(null, "morning", facts(), CARDS).reasons).toContain("bad_shape");
    expect(validateDailyText([], "evening", facts(), CARDS).reasons).toContain("bad_shape");
  });

  it("晚报 hotlist 合法不足两条：bad_shape", () => {
    const t = goodEvening();
    t.hotlist = ["酸笋卖得快"];
    const r = validateDailyText(t, "evening", facts(), CARDS);
    expect(r.ok).toBe(false);
    expect(r.reasons).toContain("bad_shape");
  });

  it("hotlist 单条超长：too_long", () => {
    const t = goodEvening();
    t.hotlist = ["一".repeat(25), "熟客回头多"];
    const r = validateDailyText(t, "evening", facts(), CARDS);
    expect(r.ok).toBe(false);
    expect(r.reasons).toContain("too_long");
  });
});

describe("MB82′ 店长名", () => {
  it("默认名是阿莫", () => {
    expect(aiNameOf(memStorage())).toBe("阿莫");
  });

  it("二到四字可存并读回", () => {
    const st = memStorage();
    expect(setAiName("李姐", st)).toBe("李姐");
    expect(aiNameOf(st)).toBe("李姐");
    expect(setAiName("阿莫加砖", st)).toBe("阿莫加砖");
    expect(aiNameOf(st)).toBe("阿莫加砖");
  });

  it("一字、五字、空都回落阿莫并删键", () => {
    for (const bad of ["李", "阿莫加砖头", "", "   "]) {
      const st = memStorage();
      setAiName("李姐", st);
      expect(setAiName(bad, st)).toBe("阿莫");
      expect(st.getItem("laoyou.ai.name")).toBeNull();
      expect(aiNameOf(st)).toBe("阿莫");
    }
  });

  it("模板跟随名字", () => {
    const a = morningTemplate(facts(), "阿莫");
    const b = morningTemplate(facts(), "李姐");
    expect(JSON.stringify(b)).toContain("李姐");
    expect(JSON.stringify(b)).not.toContain("阿莫");
    expect(a.greet).not.toBe(b.greet);
  });
});

describe("MB82′ NarrativeStore 供给顺序", () => {
  it("离线：直接本地模板，不耗调用次数", async () => {
    const storage = memStorage();
    const store = createNarrativeStore({ storage, endpoint: null });
    const out = await store.morning(ctxMorning());
    expect(out.local).toBe(true);
    expect(out.source).toBe("local");
    expect(out.reasons).toContain("offline");
    expect(out.text.greet).toBe(localMorningText(facts(), "阿莫", CARDS).greet);
    expect(store.calls(2)).toEqual({ morning: 0, evening: 0 });
  });

  it("远程成功：原文渲染，local=false", async () => {
    const storage = memStorage();
    const { fetchImpl, calls } = stubFetch([async () => response({ ok: true, local: false, text: goodMorning() })]);
    const store = createNarrativeStore({ storage, fetchImpl });
    const out = await store.morning(ctxMorning());
    expect(out.local).toBe(false);
    expect(out.source).toBe("remote");
    expect(out.text.greet).toBe(goodMorning().greet);
    expect(calls).toHaveLength(1);
    expect(store.calls(2).morning).toBe(1);
  });

  it("远程含数字：该句回落模板，其余句保留远程，local=true 记 digit", async () => {
    const storage = memStorage();
    const remote = goodMorning();
    remote.greet = "今天卖了40碗，稳。";
    const { fetchImpl } = stubFetch([async () => response({ ok: true, local: false, text: remote })]);
    const store = createNarrativeStore({ storage, fetchImpl });
    const out = await store.morning(ctxMorning());
    expect(out.local).toBe(true);
    expect(out.reasons).toContain("digit");
    expect(out.text.greet).toBe(localMorningText(facts(), "阿莫", CARDS).greet);
    expect(out.text.brief[0]).toBe(remote.brief[0]);
    expect(out.localFields.greet).toBe(true);
    expect(out.localFields["brief.0"]).toBe(false);
  });

  it("坏 JSON：回落本地，local=true", async () => {
    const storage = memStorage();
    const { fetchImpl } = stubFetch([
      async () =>
        ({
          ok: true,
          status: 200,
          json: async () => {
            throw new Error("bad json");
          },
        }) as unknown as Response,
    ]);
    const store = createNarrativeStore({ storage, fetchImpl });
    const out = await store.morning(ctxMorning());
    expect(out.local).toBe(true);
    expect(out.reasons).toContain("bad_shape");
    expect(out.text.greet).toBe(localMorningText(facts(), "阿莫", CARDS).greet);
  });

  it("超时：AbortController 触发后回落，记 timeout", async () => {
    const storage = memStorage();
    const { fetchImpl } = stubFetch([
      (init) =>
        new Promise<Response>((_resolve, reject) => {
          init?.signal?.addEventListener("abort", () => {
            const err = new Error("aborted");
            err.name = "AbortError";
            reject(err);
          });
        }),
    ]);
    const store = createNarrativeStore({ storage, fetchImpl, timeoutMs: 50 });
    const t0 = Date.now();
    const out = await store.morning(ctxMorning());
    expect(out.local).toBe(true);
    expect(out.reasons).toContain("timeout");
    expect(Date.now() - t0).toBeLessThan(1000);
  });

  it("HTTP 500：回落，记 http_error", async () => {
    const storage = memStorage();
    const { fetchImpl } = stubFetch([async () => response({}, false, 500)]);
    const store = createNarrativeStore({ storage, fetchImpl });
    const out = await store.morning(ctxMorning());
    expect(out.local).toBe(true);
    expect(out.reasons).toContain("http_error");
  });

  it("服务端回 local=true：照收但标 server_local", async () => {
    const storage = memStorage();
    const { fetchImpl } = stubFetch([async () => response({ ok: true, local: true, text: goodMorning() })]);
    const store = createNarrativeStore({ storage, fetchImpl });
    const out = await store.morning(ctxMorning());
    expect(out.local).toBe(true);
    expect(out.reasons).toContain("server_local");
  });

  it("缓存命中：第二次同 ctx 不再发请求，也不耗次数", async () => {
    const storage = memStorage();
    const { fetchImpl, calls } = stubFetch([async () => response({ ok: true, local: false, text: goodMorning() })]);
    const store = createNarrativeStore({ storage, fetchImpl });
    const first = await store.morning(ctxMorning());
    expect(first.cached).toBe(false);
    const second = await store.morning(ctxMorning());
    expect(second.cached).toBe(true);
    expect(second.local).toBe(false);
    expect(calls).toHaveLength(1);
    expect(store.calls(2).morning).toBe(1);
    expect(storage.getItem(AI_CACHE_KEY)).toContain("清早");
  });

  it("每天早晚各一次：第二次晨报本地 quota，晚报仍可调；次日重置", async () => {
    const storage = memStorage();
    const morningRemote = () => response({ ok: true, local: false, text: goodMorning() });
    const eveningRemote = () => response({ ok: true, local: false, text: goodEvening() });
    const { fetchImpl, calls } = stubFetch([
      async () => morningRemote(),
      async () => eveningRemote(),
      async () => morningRemote(),
    ]);
    const store = createNarrativeStore({ storage, fetchImpl });
    await store.morning(ctxMorning());
    const secondMorning = await store.morning({ ...ctxMorning(), facts: facts(2) });
    // 同 facts 会命中缓存，换一天的事实来触发 quota
    void secondMorning;
    const other = { ...ctxMorning(), facts: { ...facts(2), revenue: 999 } };
    const quota = await store.morning(other);
    expect(quota.local).toBe(true);
    expect(quota.reasons).toContain("quota");
    expect(calls).toHaveLength(1);
    expect(storage.getItem(AI_CALLS_KEY)).toContain('"morning":1');

    const ev = await store.evening({ ...ctxMorning(), kind: "evening", facts: facts(2), cardIds: [] });
    expect(ev.local).toBe(false);
    expect(calls).toHaveLength(2);
    expect(store.calls(2)).toEqual({ morning: 1, evening: 1 });

    const next = await store.morning({ ...ctxMorning(), day: 3, facts: facts(3) });
    expect(next.local).toBe(false);
    expect(calls).toHaveLength(3);
    expect(store.calls(3)).toEqual({ morning: 1, evening: 0 });
  });

  it("缓存键随 name 变化，短哈希稳定", () => {
    const a = narrativeCacheKey(ctxMorning("阿莫"));
    const b = narrativeCacheKey(ctxMorning("李姐"));
    expect(a).not.toBe(b);
    expect(fnv1a("阿莫")).toBe(fnv1a("阿莫"));
    expect(a.split(":")[0]).toBe("2");
    expect(a.split(":")[1]).toBe("morning");
  });

  it("本地模板与 store 文本同形且三张牌 why 都有", () => {
    const m = localMorningText(facts(), "阿莫", CARDS);
    expect(Object.keys(m.cardWhy).sort()).toEqual([...CARDS].sort());
    for (const k of CARDS) expect(m.cardWhy[k].length).toBeGreaterThan(0);
    const e = localEveningText(facts(), "阿莫");
    expect(e.hotlist.length).toBeGreaterThanOrEqual(2);
    expect([e.headline, e.body, e.best, e.hook].every((x) => typeof x === "string" && x.length > 0)).toBe(true);
  });

  it("pickCards 的三张牌与本地模板输出一致（不依赖外部状态）", () => {
    const s = createInitialState("mb82-test", 20261221);
    const ids = pickCards(s).map((c) => c.id);
    const m = localMorningText(facts(), "阿莫", ids);
    for (const id of ids) expect(typeof m.cardWhy[id]).toBe("string");
  });
});
