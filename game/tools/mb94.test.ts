/*
  批 MB94′ 晚报小报 · 副窗2 / fork52 单测。

  纯函数优先：模型只认真实 facts/state（头牌数来自 menuSold，不读 facts.memory，不造 theme）、
  版式不许溢出/相交、Canvas 只用共享色板且确定性、导出三级降级与 ObjectURL 只回收一次。
*/
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { createInitialState, type GameState } from "../src/sim/state";
import type { DailyFacts } from "../src/flow/types";
import { PALETTE } from "../src/render/palette";
import {
  POSTER_COLORS,
  POSTER_THEME,
  buildPosterModel,
  posterDateLabel,
  supportsPosterCanvas,
  type PosterModel,
} from "../src/render/posterModel";
import {
  POSTER_FOOTER_TEXT,
  POSTER_HEIGHT,
  POSTER_MARGIN,
  POSTER_WIDTH,
  layoutPoster,
  posterFont,
  type PosterLayout,
  type PosterMeasure,
} from "../src/render/posterLayout";
import { PosterRenderError, drawPoster, posterMeasureFrom, posterSeed } from "../src/render/posterCanvas";
import {
  POSTER_REVOKE_DELAY_MS,
  PosterExportError,
  pendingPosterUrlCount,
  posterFileName,
  revokeAllPosterUrls,
  sharePoster,
  toPngBlob,
  type PosterShareNav,
  type PosterUrlApi,
} from "../src/render/posterExport";

const AMO = "今天的粉卖得比昨天快，你端碗的手都轻了。";

function rec(over: Record<string, unknown> = {}): Record<string, unknown> {
  return {
    month: 0,
    day: 3,
    revenue: 186,
    served: 25,
    lost: 0,
    avgSat: 3,
    price: 10,
    taste: 60,
    cash: 1000,
    menuSold: { 老友粉: 25, 炒粉: 12, 加蛋: 8 },
    ...over,
  };
}

function fixtureState(over: { shopName?: string; days?: unknown[] } = {}): GameState {
  const base = createInitialState("poster-test", 1);
  return { ...base, shopName: over.shopName ?? "阿莫老友粉", days: (over.days ?? [rec()]) as GameState["days"] };
}

function fixtureFacts(over: Record<string, unknown> = {}): DailyFacts {
  return {
    day: 3,
    weather: "晴",
    phase: "open",
    served: 25,
    revenue: 186,
    cost: 0,
    cash: 1000,
    cashDelta: 186,
    score: 72,
    topDish: "老友粉",
    newRegulars: 0,
    lostMain: "",
    events: [],
    memory: ["这条正文记忆不该被海报读取"],
    settledMonth: false,
    notices: [],
    ...over,
  } as unknown as DailyFacts;
}

function fixtureInput(over: Record<string, unknown> = {}): Record<string, unknown> {
  return {
    theme: POSTER_THEME,
    facts: fixtureFacts(),
    state: fixtureState(),
    amoLine: AMO,
    ...over,
  };
}

function buildOk(over: Record<string, unknown> = {}): PosterModel {
  const r = buildPosterModel(fixtureInput(over) as never);
  if (!r.ok) throw new Error(`fixture should build: ${r.reason}`);
  return r.model;
}

const measure: PosterMeasure = (text, fontPx) => {
  let units = 0;
  for (const ch of text) units += (ch.codePointAt(0) ?? 0) > 0xff ? 1 : 0.56;
  return units * fontPx;
};

describe("MB94 模型 buildPosterModel", () => {
  it("U-01 从真实 facts/state/MB93 出口派生八个字段，theme 只有 paper", () => {
    const m = buildOk();
    expect(m).toEqual({
      shopName: "阿莫老友粉",
      day: 3,
      topDish: "老友粉",
      topDishCount: 25,
      revenue: "186",
      amoLine: AMO,
      theme: "paper",
      dateLabel: "第3天",
    });
    expect(posterDateLabel(12)).toBe("第12天");
    expect(POSTER_THEME).toBe("paper");
    expect(Object.values(POSTER_COLORS).every((v) => Object.values(PALETTE).includes(v))).toBe(true);
  });

  it("U-02 theme 只收 paper；dark/空串/带空格全拒", () => {
    for (const theme of ["dark", "", " ", "paper ", "PAPER", null, undefined, 1]) {
      const r = buildPosterModel(fixtureInput({ theme }) as never);
      expect(r.ok, `theme=${String(theme)}`).toBe(false);
    }
  });

  it("U-03 缺字段/空值全部结构化失败不抛", () => {
    for (const key of ["theme", "facts", "state", "amoLine"]) {
      const input = fixtureInput();
      delete input[key];
      expect(buildPosterModel(input as never).ok, `delete ${key}`).toBe(false);
      expect(buildPosterModel(fixtureInput({ [key]: null }) as never).ok, `null ${key}`).toBe(false);
      expect(buildPosterModel(fixtureInput({ [key]: undefined }) as never).ok, `undefined ${key}`).toBe(false);
    }
    expect(buildPosterModel(null).ok).toBe(false);
    expect(buildPosterModel(undefined).ok).toBe(false);
    expect(buildPosterModel({} as never).ok).toBe(false);
    expect(buildPosterModel([] as never).ok).toBe(false);
  });

  it("U-04 店名 2–12 码点、头牌 1–32；越界/控制字符/空串拒绝", () => {
    expect(buildPosterModel(fixtureInput({ state: fixtureState({ shopName: "阿" }) }) as never).ok).toBe(false);
    expect(buildPosterModel(fixtureInput({ state: fixtureState({ shopName: "" }) }) as never).ok).toBe(false);
    expect(buildPosterModel(fixtureInput({ state: fixtureState({ shopName: "店".repeat(13) }) }) as never).ok).toBe(false);
    expect(buildPosterModel(fixtureInput({ state: fixtureState({ shopName: "阿莫\t老友粉" }) }) as never).ok).toBe(false);
    expect(buildPosterModel(fixtureInput({ state: fixtureState({ shopName: "阿莫" }) }) as never).ok).toBe(true);
    expect(buildPosterModel(fixtureInput({ state: fixtureState({ shopName: "店".repeat(12) }) }) as never).ok).toBe(true);
    for (const topDish of ["", "  ", "粉".repeat(33), "老友\n粉"]) {
      expect(buildPosterModel(fixtureInput({ facts: fixtureFacts({ topDish }) }) as never).ok, JSON.stringify(topDish)).toBe(false);
    }
    expect(buildPosterModel(fixtureInput({ facts: fixtureFacts({ topDish: "粉".repeat(32) }) }) as never).ok).toBe(true);
  });

  it("U-05 营收保留数字原值；NaN/Infinity/负数/非数拒绝", () => {
    for (const revenue of [0, 12.5, 186, 123456]) {
      const m = buildOk({ facts: fixtureFacts({ revenue }), state: fixtureState({ days: [rec({ revenue })] }) });
      expect(m.revenue).toBe(String(revenue));
    }
    for (const revenue of [-1, NaN, Infinity, -Infinity, "186", null]) {
      expect(buildPosterModel(fixtureInput({ facts: fixtureFacts({ revenue }) }) as never).ok, String(revenue)).toBe(false);
    }
  });

  it("U-06 头牌数只取匹配当日的 menuSold 最大项，不拿旧日/近似值", () => {
    const older = rec({ day: 3, served: 20, revenue: 150, menuSold: { 老友粉: 99 } });
    const m = buildOk({ state: fixtureState({ days: [older, rec()] }) });
    expect(m.topDishCount).toBe(25);
    // 打烊后 state 已翻到第 4 天：仍按 report.day=3 找回当日记录。
    const s = { ...fixtureState(), day: 4, month: 1 };
    expect(buildOk({ state: s }).topDishCount).toBe(25);
  });

  it("U-07 menuSold 缺失/坏值/空盘与有卖出矛盾 → 拒绝，绝不写 0 碗", () => {
    const badDays: unknown[] = [
      [rec({ menuSold: undefined })],
      [rec({ menuSold: null })],
      [rec({ menuSold: [] })],
      [rec({ menuSold: { 老友粉: -1 } })],
      [rec({ menuSold: { 老友粉: 1.5 } })],
      [rec({ menuSold: { 老友粉: "25" } })],
      [rec({ served: 25, menuSold: {} })],
      [rec({ served: 25, menuSold: { 老友粉: 0 } })],
      [rec({ served: 20, revenue: 150 })],
      [],
    ];
    for (const days of badDays) {
      expect(buildPosterModel(fixtureInput({ state: fixtureState({ days }) }) as never).ok, JSON.stringify(days)).toBe(false);
    }
    const restDay = buildOk({
      facts: fixtureFacts({ served: 0, revenue: 0 }),
      state: fixtureState({ days: [rec({ served: 0, revenue: 0, menuSold: {} })] }),
    });
    expect(restDay.topDishCount).toBe(0);
  });

  it("U-08 只读传入的 amoLine，不碰 facts.memory；不改输入、重复构建同值", () => {
    const facts = fixtureFacts();
    Object.defineProperty(facts, "memory", {
      enumerable: true,
      get() {
        throw new Error("poster must not read facts.memory");
      },
    });
    const input = fixtureInput({ facts, amoLine: "「今天头牌是你亲手炒的。」" });
    const before = JSON.stringify({ ...input, facts: undefined });
    const a = buildPosterModel(input as never);
    const b = buildPosterModel(input as never);
    expect(a).toEqual(b);
    if (!a.ok) throw new Error("should ok");
    expect(a.model.amoLine).toBe("「今天头牌是你亲手炒的。」");
    expect(JSON.stringify({ ...input, facts: undefined })).toBe(before);
    for (const amoLine of ["", "   ", "句".repeat(65), "今天\n卖完了", null, 12]) {
      expect(buildPosterModel(fixtureInput({ amoLine }) as never).ok, String(amoLine)).toBe(false);
    }
    expect(buildPosterModel(fixtureInput({ amoLine: "句".repeat(64) }) as never).ok).toBe(true);
  });

  it("U-09 Canvas2D 环境探测失败一律 false 不抛", () => {
    vi.stubGlobal("document", {
      createElement: () => ({
        getContext: () => null,
      }),
    });
    expect(supportsPosterCanvas()).toBe(false);
    vi.stubGlobal("document", {
      createElement: () => ({
        getContext: () => ({}),
      }),
    });
    expect(supportsPosterCanvas()).toBe(true);
    vi.stubGlobal("document", {
      createElement: () => {
        throw new Error("blocked");
      },
    });
    expect(supportsPosterCanvas()).toBe(false);
  });
});

describe("MB94 版式 layoutPoster", () => {
  function expectInside(layout: PosterLayout): void {
    expect(layout.width).toBe(1080);
    expect(layout.height).toBe(1440);
    expect(layout.blocks.length).toBe(12);
    for (const b of layout.blocks) {
      expect(b.lines.length).toBeGreaterThan(0);
      expect(b.x, `${b.id}.x`).toBeGreaterThanOrEqual(POSTER_MARGIN - 0.01);
      expect(b.x + b.w, `${b.id}.right`).toBeLessThanOrEqual(POSTER_WIDTH - POSTER_MARGIN + 0.01);
      expect(b.y, `${b.id}.y`).toBeGreaterThanOrEqual(POSTER_MARGIN - 0.01);
      expect(b.y + b.h, `${b.id}.bottom`).toBeLessThanOrEqual(POSTER_HEIGHT - POSTER_MARGIN + 0.01);
      expect(Object.values(POSTER_COLORS)).toContain(b.color);
    }
    for (let i = 0; i < layout.blocks.length; i += 1) {
      for (let j = i + 1; j < layout.blocks.length; j += 1) {
        const a = layout.blocks[i];
        const b = layout.blocks[j];
        const ow = Math.min(a.x + a.w, b.x + b.w) - Math.max(a.x, b.x);
        const oh = Math.min(a.y + a.h, b.y + b.h) - Math.max(a.y, b.y);
        expect(ow > 0.01 && oh > 0.01, `${a.id} overlaps ${b.id} (${ow}x${oh})`).toBe(false);
      }
    }
    expect(layout.art.x).toBeGreaterThanOrEqual(POSTER_MARGIN);
    expect(layout.art.x + layout.art.w).toBeLessThanOrEqual(POSTER_WIDTH - POSTER_MARGIN);
    expect(layout.art.y).toBeGreaterThanOrEqual(POSTER_MARGIN);
    expect(layout.art.y + layout.art.h).toBeLessThanOrEqual(POSTER_HEIGHT - POSTER_MARGIN);
  }

  it("U-10 常规输入：12 块在 56 安全边距内、互不相交、页脚贴底", () => {
    const layout = layoutPoster(buildOk(), measure);
    expectInside(layout);
    expect(layout.blocks.map((b) => b.id)).toEqual([
      "kicker",
      "dateLabel",
      "masthead",
      "shopName",
      "dishKicker",
      "topDish",
      "topDishCount",
      "revenueLabel",
      "revenueValue",
      "amoLabel",
      "amoLine",
      "footer",
    ]);
    const footer = layout.blocks.find((b) => b.id === "footer")!;
    expect(footer.text).toBe(POSTER_FOOTER_TEXT);
    expect(footer.y + footer.h).toBe(POSTER_HEIGHT - POSTER_MARGIN);
    expect(layoutPoster(buildOk(), measure)).toEqual(layout);
  });

  it("U-11 最长合法字段（12字店名/32字头牌/64字阿莫）仍不溢出、头牌≤2行阿莫≤3行", () => {
    const m = buildOk({
      facts: fixtureFacts({
        topDish: "老友粉".repeat(10) + "老友",
        served: 123456,
        revenue: 123456789012,
      }),
      state: fixtureState({
        shopName: "老友粉店".repeat(3),
        days: [rec({ served: 123456, revenue: 123456789012, menuSold: { 老友粉: 123456 } })],
      }),
      amoLine: "嗦".repeat(64),
    });
    const layout = layoutPoster(m, measure);
    expectInside(layout);
    const top = layout.blocks.find((b) => b.id === "topDish")!;
    const amo = layout.blocks.find((b) => b.id === "amoLine")!;
    expect(top.lines.length).toBeLessThanOrEqual(2);
    expect(top.lines.join("")).toBe(m.topDish);
    expect(amo.lines.length).toBeLessThanOrEqual(3);
    expect(amo.lines.join("")).toContain(m.amoLine);
  });

  it("U-12 量尺坏值/超长放不下 → 抛错不出畸形版", () => {
    const m = buildOk();
    expect(() => layoutPoster(m, () => NaN)).toThrow(/poster-measure/);
    expect(() => layoutPoster(m, () => -1)).toThrow(/poster-measure/);
    expect(() => layoutPoster(m, () => 1e9)).toThrow(/poster-overflow/);
  });
});

interface Fake2D {
  font: string;
  fillStyle: string;
  strokeStyle: string;
  lineWidth: number;
  textAlign: string;
  textBaseline: string;
  measureText(text: string): { width: number };
  fillRect(x: number, y: number, w: number, h: number): void;
  strokeRect(x: number, y: number, w: number, h: number): void;
  fillText(text: string, x: number, y: number): void;
}

function fakeCanvas(opts: { getThrow?: boolean; ctxNull?: boolean; fillThrow?: boolean } = {}) {
  const rects: Array<{ color: string; x: number; y: number; w: number; h: number }> = [];
  const strokes: Array<{ color: string; x: number; y: number; w: number; h: number }> = [];
  const texts: Array<{ text: string; x: number; y: number; font: string; color: string; align: string }> = [];
  const ctx: Fake2D = {
    font: "",
    fillStyle: "#000000",
    strokeStyle: "#000000",
    lineWidth: 1,
    textAlign: "left",
    textBaseline: "alphabetic",
    measureText(text: string) {
      const m = /(\d+(?:\.\d+)?)px/.exec(ctx.font);
      const px = m ? Number(m[1]) : 16;
      let u = 0;
      for (const ch of text) u += (ch.codePointAt(0) ?? 0) > 0xff ? 1 : 0.56;
      return { width: u * px };
    },
    fillRect(x, y, w, h) {
      rects.push({ color: ctx.fillStyle, x, y, w, h });
    },
    strokeRect(x, y, w, h) {
      strokes.push({ color: ctx.strokeStyle, x, y, w, h });
    },
    fillText(text, x, y) {
      if (opts.fillThrow) throw new Error("injected fillText failure");
      texts.push({ text, x, y, font: ctx.font, color: ctx.fillStyle, align: ctx.textAlign });
    },
  };
  const canvas = {
    width: 1080,
    height: 1440,
    getContext(kind: string) {
      if (kind !== "2d") return null;
      if (opts.getThrow) throw new Error("getContext exploded");
      return opts.ctxNull ? null : ctx;
    },
  };
  return { canvas: canvas as unknown as HTMLCanvasElement, raw: canvas, rects, strokes, texts };
}

describe("MB94 纯 Canvas 绘制 drawPoster", () => {
  it("U-13 画布尺寸/2D 上下文错误 → PosterRenderError，不抛裸错", () => {
    const m = buildOk();
    for (const [w, h] of [
      [300, 150],
      [1080, 1439],
      [1081, 1440],
      [0, 0],
    ]) {
      const canvas = { width: w, height: h, getContext: () => null } as unknown as HTMLCanvasElement;
      try {
        drawPoster(canvas, m);
        throw new Error("should throw");
      } catch (err) {
        expect(err).toBeInstanceOf(PosterRenderError);
        expect((err as PosterRenderError).code).toBe("bad-size");
      }
    }
    for (const opts of [{ ctxNull: true }, { getThrow: true }]) {
      const { canvas } = fakeCanvas(opts);
      try {
        drawPoster(canvas, m);
        throw new Error("should throw");
      } catch (err) {
        expect(err).toBeInstanceOf(PosterRenderError);
        expect((err as PosterRenderError).code).toBe("no-context");
      }
    }
    const { canvas } = fakeCanvas({ fillThrow: true });
    try {
      drawPoster(canvas, m);
      throw new Error("should throw");
    } catch (err) {
      expect(err).toBeInstanceOf(PosterRenderError);
      expect((err as PosterRenderError).code).toBe("draw-failed");
    }
  });

  it("U-14 1080×1440 全画：铺纸、12 块文字全上、颜色只来自共享色板", () => {
    const m = buildOk();
    const f = fakeCanvas();
    const layout = drawPoster(f.canvas, m);
    expect(layout.width).toBe(1080);
    expect(layout.height).toBe(1440);
    expect(f.rects[0]).toMatchObject({ x: 0, y: 0, w: 1080, h: 1440, color: PALETTE.paper });
    const palette = new Set<string>(Object.values(POSTER_COLORS));
    expect(f.rects.every((r) => palette.has(r.color))).toBe(true);
    expect(f.strokes.every((r) => palette.has(r.color))).toBe(true);
    expect(f.texts.every((t) => palette.has(t.color))).toBe(true);
    const allText = f.texts.map((t) => t.text).join("|");
    for (const needle of ["老友粉店 · 每日晚报", "第3天", "老友晚报", "阿莫老友粉", "今日头牌", "老友粉", "25 碗", "今日进账 · 元", "¥186", "阿莫记得", POSTER_FOOTER_TEXT, AMO]) {
      expect(allText, needle).toContain(needle);
    }
    expect(f.texts.every((t) => t.font === posterFont(Number(/(\d+)px/.exec(t.font)?.[1] ?? 0)))).toBe(true);
    // 12 块每块至少一行都真的 fillText 了。
    expect(f.texts.length).toBeGreaterThanOrEqual(12);
  });

  it("U-15 同模型逐次调用绘制指令一致（无随机/无时钟）；FNV seed 稳定", () => {
    const m = buildOk();
    const a = fakeCanvas();
    const b = fakeCanvas();
    drawPoster(a.canvas, m);
    drawPoster(b.canvas, m);
    expect(a.rects).toEqual(b.rects);
    expect(a.strokes).toEqual(b.strokes);
    expect(a.texts).toEqual(b.texts);
    expect(posterSeed(m)).toBe(posterSeed(buildOk()));
    expect(posterSeed(m)).not.toBe(posterSeed({ ...m, amoLine: "另外一句。" }));
    const c = fakeCanvas();
    drawPoster(c.canvas, { ...m, amoLine: "另外一句。" });
    expect(c.texts.map((t) => t.text).join("|")).toContain("另外一句。");
  });

  it("U-16 posterMeasureFrom 用真实 ctx.measureText；字体串含 900 与像素栈", () => {
    let seenFont = "";
    const ctx = {
      font: "",
      measureText(text: string) {
        seenFont = ctx.font;
        return { width: [...text].length * 10 };
      },
    };
    const fn = posterMeasureFrom(ctx);
    expect(fn("老友", 48)).toBe(20);
    expect(seenFont).toBe('900 48px "Laoyou Pixel", SimSun, serif');
    expect(posterFont(24)).toBe('900 24px "Laoyou Pixel", SimSun, serif');
  });
});

function fakeUrls() {
  const created: string[] = [];
  const revoked: string[] = [];
  let n = 0;
  const api: PosterUrlApi = {
    createObjectURL() {
      n += 1;
      const u = `blob:mb94-${n}`;
      created.push(u);
      return u;
    },
    revokeObjectURL(u) {
      revoked.push(u);
    },
  };
  return { api, created, revoked };
}

function fakeDoc(opt: { clickThrow?: boolean; makeThrows?: boolean; noDownload?: boolean } = {}) {
  const events: string[] = [];
  const anchor = {
    href: "",
    download: "",
    rel: "",
    parentNode: null as unknown,
    click() {
      events.push(`click:${this.href}:${this.download}`);
      if (opt.clickThrow) throw new Error("gesture lost");
    },
    remove() {
      events.push("remove");
    },
  };
  const body = {
    appendChild(el: unknown) {
      events.push("append");
      (anchor as { parentNode?: unknown }).parentNode = body;
      return el;
    },
  };
  const doc = {
    body,
    createElement(tag: string) {
      if (tag !== "a") return {};
      if (opt.makeThrows) throw new Error("no create");
      if (opt.noDownload) return { click() {} };
      return anchor;
    },
  };
  return { doc: doc as unknown as Document, anchor, events };
}

describe("MB94 导出/三级降级", () => {
  beforeEach(() => {
    revokeAllPosterUrls();
  });
  afterEach(() => {
    revokeAllPosterUrls();
    vi.unstubAllGlobals();
  });

  it("U-17 toPngBlob：成功返回同一 PNG blob；缺失/空/抛错统一 PosterExportError", async () => {
    const blob = new Blob(["png"], { type: "image/png" });
    let seenType = "";
    const good = {
      toBlob(cb: (b: Blob | null) => void, type?: string) {
        seenType = type ?? "";
        cb(blob);
      },
    } as unknown as HTMLCanvasElement;
    await expect(toPngBlob(good)).resolves.toBe(blob);
    expect(seenType).toBe("image/png");
    const cases: Array<[unknown, string]> = [
      [{}, "no-toBlob"],
      [{ toBlob: (cb: (b: Blob | null) => void) => cb(null) }, "null-blob"],
      [
        {
          toBlob: () => {
            throw new Error("tainted");
          },
        },
        "toBlob-threw",
      ],
    ];
    for (const [canvas, code] of cases) {
      try {
        await toPngBlob(canvas as HTMLCanvasElement);
        throw new Error("should reject");
      } catch (err) {
        expect(err).toBeInstanceOf(PosterExportError);
        expect((err as PosterExportError).code).toBe(code);
      }
    }
    expect(posterFileName(buildOk())).toBe("老友晚报-第3天.png");
  });

  it("U-18 一级：canShare({files})===true 才调 share 返回 shared；不建 ObjectURL/不点下载", async () => {
    const m = buildOk();
    const calls: Array<{ files: unknown[]; title?: string; text?: string }> = [];
    const nav: PosterShareNav = {
      canShare: vi.fn((d) => Array.isArray(d.files) && d.files.length === 1) as never,
      share: vi.fn(async (d) => {
        calls.push(d as never);
      }),
    };
    const urls = fakeUrls();
    const d = fakeDoc();
    const out = await sharePoster(new Blob(["x"]), m, { nav, doc: d.doc, urlApi: urls.api, schedule: () => undefined });
    expect(out).toBe("shared");
    expect(nav.canShare).toHaveBeenCalledTimes(1);
    expect(nav.share).toHaveBeenCalledTimes(1);
    expect(calls[0].files).toHaveLength(1);
    expect((calls[0].files[0] as { name?: string }).name).toBe("老友晚报-第3天.png");
    expect(calls[0].title).toContain("第3天");
    expect(urls.created).toEqual([]);
    expect(d.events).toEqual([]);
  });

  it("U-19 一级不可用/异常落二级下载；AbortError 与 code=20 → cancelled 不降级", async () => {
    const m = buildOk();
    for (const nav of [
      { canShare: () => false, share: vi.fn() } as PosterShareNav,
      {} as PosterShareNav,
      {
        canShare: () => {
          throw new Error("unsupported");
        },
        share: vi.fn(),
      } as PosterShareNav,
    ]) {
      const urls = fakeUrls();
      const d = fakeDoc();
      const out = await sharePoster(new Blob(["x"]), m, { nav, doc: d.doc, urlApi: urls.api, schedule: () => undefined });
      expect(out).toBe("downloaded");
      expect(urls.created).toHaveLength(1);
      expect(d.anchor.href).toBe(urls.created[0]);
      expect(d.anchor.download).toBe("老友晚报-第3天.png");
      expect(d.events[0]).toBe("append");
      expect(d.events.some((x) => x.startsWith("click:"))).toBe(true);
      revokeAllPosterUrls();
    }
    for (const err of [Object.assign(new Error("cancel"), { name: "AbortError" }), Object.assign(new Error("cancel"), { code: 20 })]) {
      const share = vi.fn(async () => {
        throw err;
      });
      const urls = fakeUrls();
      const d = fakeDoc();
      const out = await sharePoster(new Blob(["x"]), m, {
        nav: { canShare: () => true, share },
        doc: d.doc,
        urlApi: urls.api,
        schedule: () => undefined,
      });
      expect(out).toBe("cancelled");
      expect(urls.created).toEqual([]);
      expect(d.events).toEqual([]);
    }
    const urls = fakeUrls();
    const d = fakeDoc();
    const out = await sharePoster(new Blob(["x"]), m, {
      nav: {
        canShare: () => true,
        share: async () => {
          throw Object.assign(new Error("denied"), { name: "NotAllowedError" });
        },
      },
      doc: d.doc,
      urlApi: urls.api,
      schedule: () => undefined,
    });
    expect(out).toBe("downloaded");
    expect(urls.created).toHaveLength(1);
  });

  it("U-20 二级：ObjectURL 延迟 1000ms 回收一次；反复到期不重复 revoke", async () => {
    const m = buildOk();
    const urls = fakeUrls();
    const d = fakeDoc();
    const timers: Array<{ fn: () => void; ms: number }> = [];
    const out = await sharePoster(new Blob(["x"]), m, {
      nav: null,
      doc: d.doc,
      urlApi: urls.api,
      schedule: (fn, ms) => timers.push({ fn, ms }),
    });
    expect(out).toBe("downloaded");
    expect(POSTER_REVOKE_DELAY_MS).toBe(1000);
    expect(timers).toHaveLength(1);
    expect(timers[0].ms).toBe(1000);
    expect(urls.revoked).toEqual([]);
    expect(pendingPosterUrlCount()).toBe(1);
    timers[0].fn();
    timers[0].fn();
    expect(urls.revoked).toEqual([urls.created[0]]);
    expect(pendingPosterUrlCount()).toBe(0);
  });

  it("U-21 三级长按：无 share/下载点击抛错/无 URL API 都返回 longpress 不崩，并交回预览 URL", async () => {
    const m = buildOk();
    // 点击抛错：ObjectURL 留着给长按预览。
    {
      const urls = fakeUrls();
      const d = fakeDoc({ clickThrow: true });
      let preview: string | null = "unset";
      const out = await sharePoster(new Blob(["x"]), m, {
        nav: null,
        doc: d.doc,
        urlApi: urls.api,
        schedule: () => undefined,
        onPreviewUrl: (u) => {
          preview = u;
        },
      });
      expect(out).toBe("longpress");
      expect(preview).toBe(urls.created[0]);
      expect(urls.revoked).toEqual([]);
      expect(pendingPosterUrlCount()).toBe(1);
      revokeAllPosterUrls();
      expect(urls.revoked).toEqual([urls.created[0]]);
      expect(pendingPosterUrlCount()).toBe(0);
    }
    // 无 URL API、无 DOM：仍只回 longpress，null 预览。
    for (const opts of [
      { nav: null, doc: null, urlApi: null },
      { nav: {}, doc: fakeDoc({ noDownload: true }).doc, urlApi: fakeUrls().api },
      { nav: {}, doc: fakeDoc({ makeThrows: true }).doc, urlApi: fakeUrls().api },
    ]) {
      let preview: string | null | undefined = "unset";
      let called = 0;
      const out = await sharePoster(new Blob(["x"]), m, {
        ...opts,
        schedule: () => undefined,
        onPreviewUrl: (u) => {
          called += 1;
          preview = u;
        },
      });
      expect(out).toBe("longpress");
      expect(called).toBe(1);
      if (opts.urlApi === null) expect(preview).toBeNull();
      revokeAllPosterUrls();
    }
  });

  it("U-22 连两次下载/长按后关闭：每个 URL 恰好 revoke 一次，待回收表清空", async () => {
    const m = buildOk();
    const urls = fakeUrls();
    const d1 = fakeDoc();
    const d2 = fakeDoc({ clickThrow: true });
    const timers: Array<() => void> = [];
    const a = await sharePoster(new Blob(["1"]), m, {
      nav: null,
      doc: d1.doc,
      urlApi: urls.api,
      schedule: (fn) => timers.push(fn),
    });
    const b = await sharePoster(new Blob(["2"]), m, {
      nav: null,
      doc: d2.doc,
      urlApi: urls.api,
      schedule: (fn) => timers.push(fn),
    });
    expect(a).toBe("downloaded");
    expect(b).toBe("longpress");
    expect(urls.created).toHaveLength(2);
    expect(pendingPosterUrlCount()).toBe(2);
    // 关闭浮层：一次性回收。
    revokeAllPosterUrls();
    expect(urls.revoked).toEqual(urls.created);
    expect(pendingPosterUrlCount()).toBe(0);
    // 之后延迟定时器再跑，也不许二次回收。
    for (const fn of timers) fn();
    revokeAllPosterUrls();
    expect(urls.revoked).toEqual(urls.created);
  });
});
