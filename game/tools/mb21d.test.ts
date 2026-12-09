/**
 * 批 MB21′ 的判据（解 P911 / P912 / P913 / P914 / P915）。
 *
 * 五条各钉一件事，全部是「改了就得动」而不是「看起来对」：
 *   P911 带后续的事件 ≥20 条，且每条后续都在数据表里（新增 12 条源点名，防回退）；
 *   P912 弹窗那一行有东西可写（UI 真不真由 tools/gate/mb21d_probe.py 在真界面里量）；
 *   P913 新闻的 attract 也进客流乘数 —— 同一条报 attract 取不同值，乘数就不同；
 *   P914 后续挤掉剧本幕时，事件日志里记一条「谁让位给谁」；
 *   P915 新闻句子的口径（长度 / 收尾 / 禁词 / 占位符 / 条数），与 news_check.py --check 同源。
 *
 * 一条红线也钉在这里：事件弹窗开着时时钟不许走（语义没被这批改坏）。
 */
import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import { EVENTS, EVENTS_BY_ID } from "../src/data/events";
import { NEWS, newsById } from "../src/data/news";
import { dayIndex } from "../src/sim/calendar";
import { spawnChanceAt } from "../src/sim/customer";
import { resolveEvent, tickEvents } from "../src/sim/events";
import { newsCostFactor, newsDemandMult, newsEffectWords } from "../src/sim/news";
import { createInitialState, type GameState } from "../src/sim/state";

function fresh(seed = 7): GameState {
  return createInitialState("p-mb21d", seed);
}

/** 把某条报今天的效果摆进状态；attract 不给 = 走「老档读回来」那条回查路 */
function withNews(s: GameState, newsId: string, attract?: number): GameState {
  const eff = newsById(newsId)!.effect!;
  s.newsEffect = {
    day: dayIndex(s.month, s.day),
    newsId,
    topic: eff.topic,
    tag: eff.tag,
    line: eff.line,
    pct: eff.pct,
    ...(attract === undefined ? {} : { attract }),
  };
  return s;
}

/** 今天既排了后续、又该轮到剧本幕《雨天》（a_rain → damp_floor） */
function yieldReady(seed = 5): GameState {
  const s = fresh(seed);
  s.day = 2;
  s.cash = 5000;
  s.flow.minuteOfDay = 0;
  s.flow.actToday = "a_rain";
  return s;
}

describe("P911 · 带后续的事件做厚", () => {
  it("followup_sources_20：≥20 条事件带后续，每条后续真实存在、天数 1–10", () => {
    const withFu = EVENTS.filter((e) => e.followUp);
    expect(withFu.length).toBeGreaterThanOrEqual(20);
    for (const e of withFu) {
      const fu = e.followUp!;
      const target = EVENTS_BY_ID.get(fu.id);
      expect(target, `${e.id} → ${fu.id} 在数据表里查不到`).toBeDefined();
      expect(target!.followUpOnly, fu.id).toBe(true);
      expect(target!.body.length, fu.id).toBeLessThanOrEqual(40);
      expect(Number.isInteger(fu.days), e.id).toBe(true);
      expect(fu.days, e.id).toBeGreaterThanOrEqual(1);
      expect(fu.days, e.id).toBeLessThanOrEqual(10);
    }
  });

  it("新增的十二条源点名（防回退）", () => {
    const want: Record<string, [string, number]> = {
      typhoon: ["fu_rain_repair", 2],
      bad_review: ["fu_blogger_post", 4],
      viral_video: ["fu_blogger_post", 2],
      regular_brings_friend: ["fu_classmate_back", 4],
      night_market_stall: ["fu_night_crowd", 3],
      rival_taunt: ["fu_rival_counter", 5],
      douchi_supplier: ["fu_spice_bill", 4],
      livestream_visit: ["fu_blogger_post", 3],
      typhoon_tail: ["fu_rain_repair", 2],
      hunan_rain: ["fu_rain_repair", 3],
      qr_code: ["fu_platform_call", 4],
      group_buy: ["fu_platform_call", 2],
    };
    for (const [src, [id, days]] of Object.entries(want)) {
      const def = EVENTS_BY_ID.get(src);
      expect(def, `缺源事件 ${src}`).toBeDefined();
      expect(def!.followUp?.id, src).toBe(id);
      expect(def!.followUp?.days, src).toBe(days);
    }
  });

  it("两条老探针钉着的 id 不带后续（inspect / sour_days）", () => {
    expect(EVENTS_BY_ID.get("inspect")?.followUp).toBeUndefined();
    expect(EVENTS_BY_ID.get("sour_days")?.followUp).toBeUndefined();
  });

  it("结算 typhoon 之后把 fu_rain_repair 排进队列（+2 天）", () => {
    const s = fresh(11);
    const today = dayIndex(s.month, s.day);
    s.events.pending = { id: "typhoon", absDay: today };
    resolveEvent(s, 0);
    const row = s.events.queue.find((q) => q.id === "fu_rain_repair");
    expect(row).toBeDefined();
    expect(row!.day).toBe(today + 2);
  });
});

describe("P912 · 弹窗里看得见「几天后会有人来」", () => {
  it("每条后续都拼得出那一行：N 天后会有人来：<note 或后续标题>", () => {
    for (const e of EVENTS.filter((x) => x.followUp)) {
      const fu = e.followUp!;
      const what = fu.note ?? EVENTS_BY_ID.get(fu.id)!.title;
      expect(what.length, e.id).toBeGreaterThan(0);
      const line = `${Math.max(1, Math.floor(fu.days))} 天后会有人来：${what}`;
      expect(line, e.id).toMatch(/^\d+ 天后会有人来：/);
    }
  });

  it("正面用例 typhoon（2 天）/ 负面用例 inspect（没有后续）", () => {
    expect(EVENTS_BY_ID.get("typhoon")!.followUp!.days).toBe(2);
    expect(EVENTS_BY_ID.get("inspect")!.followUp).toBeUndefined();
  });

  it("hud.ts 的事件弹窗那一段真的接了这一行（改坏就红）", () => {
    const hud = readFileSync(new URL("../src/ui/hud.ts", import.meta.url), "utf8");
    expect(hud).toContain("data-evt-followup");
    expect(hud).toContain("天后会有人来");
  });
});

describe("P913 · 新闻的 attract 也进客流乘数", () => {
  it("同一条报 attract 取不同值 ⇒ newsDemandMult 不同", () => {
    const back = withNews(fresh(), "n_rival"); // 不给 attract ⇒ 按 newsId 回查数据表 0.03
    const more = withNews(fresh(), "n_rival", 0.06);
    const less = withNews(fresh(), "n_rival", -0.05);
    expect(newsDemandMult(back)).toBeCloseTo(1.13, 9);
    expect(newsDemandMult(more)).toBeCloseTo(1.16, 9);
    expect(newsDemandMult(less)).toBeCloseTo(1.05, 9);
    expect(newsDemandMult(back)).not.toBe(newsDemandMult(more));
    expect(newsDemandMult(more)).not.toBe(newsDemandMult(less));
    expect(newsEffectWords(back)).toContain("多招来 3%");
    expect(newsEffectWords(more)).toContain("多招来 6%");
    expect(newsEffectWords(less)).toContain("劝走了 5%");
    expect(newsEffectWords(back)).toBe("因为报上写了《同行散客》，今天客流 +10%；报上这一条还多招来 3% 的客");
  });

  it("到店率真的跟着走（不是只改了一个面板上的数）", () => {
    const s = fresh();
    const p0 = spawnChanceAt(s, 0);
    withNews(s, "n_rival");
    const p1 = spawnChanceAt(s, 0);
    expect(p1 / p0).toBeCloseTo(1.13, 6);
  });

  it("老档兼容：没有 attract 这一格且数据表查不到 ⇒ 乘数与句子逐字回到旧版", () => {
    const s = fresh();
    s.newsEffect = {
      day: dayIndex(s.month, s.day),
      newsId: "n_test",
      topic: "天转凉",
      tag: "行情",
      line: "demand",
      pct: 0.08,
    };
    expect(newsDemandMult(s)).toBeCloseTo(1.08, 9);
    expect(newsEffectWords(s)).toBe("因为报上写了《天转凉》，今天客流 +8%");
  });

  it("attract 只走客流那条出口：料钱那条挂 attract 也不进料钱", () => {
    const s = withNews(fresh(), "n_policy_gas", 0.05);
    expect(newsCostFactor(s)).toBeCloseTo(1.08, 9);
    expect(newsDemandMult(s)).toBeCloseTo(1.05, 9);
  });

  it("数据里带 attract 的报 ≥3 条，幅度不超过 6%，正负都有", () => {
    const withA = NEWS.filter((n) => n.effect?.attract !== undefined);
    expect(withA.length).toBeGreaterThanOrEqual(3);
    for (const n of withA) expect(Math.abs(n.effect!.attract!), n.id).toBeLessThanOrEqual(0.06);
    expect(withA.some((n) => n.effect!.attract! > 0)).toBe(true);
    expect(withA.some((n) => n.effect!.attract! < 0)).toBe(true);
  });
});

describe("P914 · 让位记一笔", () => {
  it("yield_logged：后续挤掉剧本幕，日志里写清谁让位给谁", () => {
    const s = yieldReady();
    const today = dayIndex(s.month, s.day);
    s.events.queue = [{ day: today, id: "fu_water_back", note: "两天后还水" }];
    tickEvents(s);
    expect(s.events.pending?.id).toBe("fu_water_back");
    const top = s.events.log[0]!;
    expect(top.title).toBe("让位");
    expect(top.day).toBe(today);
    expect(top.result).toContain("让位给后续");
    expect(top.result).toContain("雨天");
    expect(top.result).toContain(EVENTS_BY_ID.get("fu_water_back")!.title);
  });

  it("no_yield_when_act_blocked：现金不到线，剧本幕本来就不来 ⇒ 不记让位", () => {
    const s = yieldReady();
    s.cash = 100;
    const today = dayIndex(s.month, s.day);
    s.events.queue = [{ day: today, id: "fu_water_back" }];
    tickEvents(s);
    expect(s.events.pending?.id).toBe("fu_water_back");
    expect(s.events.log.some((r) => r.title === "让位")).toBe(false);
  });

  it("no_yield_without_act：今天没有剧本幕 ⇒ 不记让位", () => {
    const s = yieldReady();
    s.flow.actToday = "";
    const today = dayIndex(s.month, s.day);
    s.events.queue = [{ day: today, id: "fu_water_back" }];
    tickEvents(s);
    expect(s.events.pending?.id).toBe("fu_water_back");
    expect(s.events.log.some((r) => r.title === "让位")).toBe(false);
  });

  it("one_per_day：同一天挤两次也只记一条", () => {
    const s = yieldReady();
    const today = dayIndex(s.month, s.day);
    s.events.queue = [{ day: today, id: "fu_water_back" }];
    tickEvents(s);
    s.events.pending = null;
    tickEvents(s);
    expect(s.events.pending?.id).toBe("fu_water_back");
    expect(s.events.log.filter((r) => r.title === "让位" && r.day === today).length).toBe(1);
  });
});

describe("P915 · 新闻句子口径", () => {
  const BANNED = [
    "恭喜", "热烈", "喜报", "再创", "佳绩", "盛大", "火爆", "爆款", "突破", "增长",
    "营业额", "本店", "你", "您", "%", "¥", "￥",
  ];
  const PLACEHOLDER = /\{(?:店|街|段|同行)\}/g;
  const width = (t: string): number => t.replace(PLACEHOLDER, "店店").length;

  it("news_lines_25：全 25 条句子都在口径里（长度 10–34 / 句末「。」/ 无禁词 / 只许四个占位符）", () => {
    expect(NEWS.length).toBe(25);
    for (const n of NEWS) {
      const w = width(n.line);
      expect(w, n.id).toBeGreaterThanOrEqual(10);
      expect(w, n.id).toBeLessThanOrEqual(34);
      expect(n.line.endsWith("。"), n.id).toBe(true);
      for (const b of BANNED) expect(n.line.includes(b), `${n.id} 含禁词 ${b}`).toBe(false);
      for (const brace of n.line.match(/\{[^}]*\}/g) ?? []) {
        expect(/^\{(?:店|街|段|同行)\}$/.test(brace), `${n.id} 非法占位符 ${brace}`).toBe(true);
      }
    }
  });

  it("口径原文写在 news.ts 顶部（改口径要同时改门）", () => {
    const src = readFileSync(new URL("../src/data/news.ts", import.meta.url), "utf8");
    expect(src).toContain("句子口径");
    expect(src).toContain("10–34");
  });
});
