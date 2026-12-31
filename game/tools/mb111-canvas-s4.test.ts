import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it, vi } from "vitest";
import type { GameState } from "../src/sim/state";
import {
  buildCanvasPilotMonthSummary,
  buildCanvasPilotTodaySummary,
  buildCanvasPilotViews,
  CANVAS_PILOT_DEFAULT_VIEW,
  mountClassicCanvasPilot,
  paintCanvasPilot,
  type CanvasPilot2D,
  type CanvasPilotView,
} from "../src/ui/classicCanvasPilot";
import { classicWorkbench } from "../src/ui/classicWorkbench";

interface FakeEvent {
  preventDefault(): void;
  stopPropagation(): void;
}
type FakeListener = (event: FakeEvent) => void;

class FakeNode {
  tagName: string;
  className = "";
  hidden = false;
  style: Record<string, string> = {};
  attributes: Record<string, string> = {};
  childNodes: FakeNode[] = [];
  parentNode: FakeNode | null = null;
  textContent = "";
  type = "";
  listeners: Record<string, FakeListener[]> = {};
  removedListeners: string[] = [];
  rect: { left: number; top: number; width: number; height: number } | null = null;
  querySelector: (selector: string) => FakeNode | null = () => null;

  constructor(tag: string) {
    this.tagName = tag;
  }

  setAttribute(key: string, value: string): void {
    this.attributes[key] = String(value);
  }

  getAttribute(key: string): string | null {
    return this.attributes[key] ?? null;
  }

  appendChild(node: FakeNode): FakeNode {
    node.parentNode = this;
    this.childNodes.push(node);
    return node;
  }

  removeChild(node: FakeNode): FakeNode {
    const index = this.childNodes.indexOf(node);
    if (index >= 0) this.childNodes.splice(index, 1);
    node.parentNode = null;
    return node;
  }

  addEventListener(type: string, fn: FakeListener): void {
    (this.listeners[type] ??= []).push(fn);
  }

  removeEventListener(type: string, fn: FakeListener): void {
    const list = this.listeners[type];
    if (!list) return;
    const index = list.indexOf(fn);
    if (index >= 0) list.splice(index, 1);
    this.removedListeners.push(type);
  }

  dispatch(type: string, event: FakeEvent): void {
    for (const fn of [...(this.listeners[type] ?? [])]) fn(event);
  }

  getBoundingClientRect(): { left: number; top: number; width: number; height: number } {
    return this.rect ?? { left: 0, top: 0, width: 0, height: 0 };
  }
}

function makeCtx(texts: string[]): CanvasPilot2D {
  return {
    fillStyle: "",
    strokeStyle: "",
    lineWidth: 1,
    font: "",
    textAlign: "left",
    textBaseline: "top",
    fillRect: () => {},
    strokeRect: () => {},
    fillText: (text: string) => {
      texts.push(text);
    },
    measureText: (text: string) => ({ width: text.length * 10 }),
  };
}

function makeHarness(
  opts: {
    search?: string;
    context?: "ok" | "null" | "throw";
    open?: boolean;
    paneOpen?: boolean;
    otherOpen?: boolean;
  } = {},
) {
  const search = opts.search ?? "?canvasPilot=1";
  const context = opts.context ?? "ok";
  const texts: string[] = [];
  const ctx = makeCtx(texts);
  const created: string[] = [];
  const createdNodes: FakeNode[] = [];

  const pane = new FakeNode("section");
  pane.hidden = !(opts.paneOpen ?? true);
  const domLedger = new FakeNode("div");
  domLedger.textContent = "旧 DOM 账本月报内容";
  pane.appendChild(domLedger);

  const modalBody = new FakeNode("div");
  modalBody.rect = { left: 10, top: 20, width: 900, height: 500 };

  const modal = new FakeNode("div");
  modal.hidden = !(opts.open ?? true);
  modal.querySelector = (selector: string): FakeNode | null => {
    if (selector === '[data-pane="ledger"]') return pane;
    if (selector === ".modalbody") return modalBody;
    if (selector === "[data-pane]") return pane;
    if (selector === ".mtabs") return null;
    return null;
  };

  const otherModal = new FakeNode("div");
  otherModal.hidden = !(opts.otherOpen ?? false);
  const modals = [modal, otherModal];

  const body = new FakeNode("body");

  const win = {
    location: { search },
    addEventListener: (_type: string, _fn: FakeListener): void => {},
    removeEventListener: (_type: string, _fn: FakeListener): void => {},
    visualViewport: null,
    MutationObserver: undefined,
  };

  const doc = {
    body,
    documentElement: body,
    defaultView: win,
    createElement(tag: string): FakeNode {
      created.push(tag);
      if (tag === "canvas") {
        const canvas = new FakeNode("canvas") as FakeNode & {
          width: number;
          height: number;
          getContext(kind: string): unknown;
        };
        canvas.width = 0;
        canvas.height = 0;
        canvas.getContext = (kind: string): unknown => {
          if (kind !== "2d") return null;
          if (context === "throw") throw new Error("getContext boom");
          if (context === "null") return null;
          return ctx;
        };
        createdNodes.push(canvas);
        return canvas;
      }
      const node = new FakeNode(tag);
      createdNodes.push(node);
      return node;
    },
    querySelector(selector: string): FakeNode | null {
      return selector === ".modal" ? modal : null;
    },
    querySelectorAll(selector: string): FakeNode[] {
      return selector === ".modal" ? modals : [];
    },
  };

  const host = {
    ownerDocument: doc as unknown as Document,
    matches: () => false,
    querySelector: (selector: string) => (selector === ".modal" ? modal : null),
    querySelectorAll: (selector: string) => (selector === ".modal" ? modals : []),
  } as unknown as HTMLElement;

  return {
    search,
    host,
    doc,
    body,
    modal,
    modalBody,
    pane,
    domLedger,
    otherModal,
    created,
    createdNodes,
    texts,
    ctx,
  };
}

function makeState(overrides: Record<string, unknown> = {}): GameState {
  return {
    month: 13,
    day: 5,
    phase: "open",
    cash: 50000,
    reputation: 72.5,
    capacity: 40,
    todayCustomers: 25,
    gradeLevel: 3,
    shopName: "测试粉店",
    flow: { servedToday: 42, lostToday: 3, revenueToday: 1234, minuteOfDay: 600 },
    monthRevenue: 123456,
    monthTarget: 200000,
    monthServed: 321,
    monthLost: 12,
    monthWages: 23456,
    monthSatCount: 4,
    monthSatSum: 350,
    ...overrides,
  } as unknown as GameState;
}

function findFrame(h: ReturnType<typeof makeHarness>): FakeNode {
  const frame = h.body.childNodes.find((n) => n.className === "classic-canvas-pilot");
  if (!frame) throw new Error("pilot frame not found");
  return frame;
}

function findLayer(frame: FakeNode): FakeNode {
  const layer = frame.childNodes.find((n) => n.className === "classic-canvas-pilot-hotspots");
  if (!layer) throw new Error("hotspot layer not found");
  return layer;
}

describe("MB111′ S3→S4 · 账本 canvas 双账页切换与透明 DOM 热区", () => {
  it("双视图纯映射：今日取 topbar.today/stats，月报取 left.monthReport，state 不变", () => {
    const state = makeState();
    const before = JSON.stringify(state);
    const vm = classicWorkbench(state);
    const views = buildCanvasPilotViews(state);
    if (!views.today || !views.month) throw new Error("expected both view models");

    expect(views.today.dateLabel).toBe(vm.topbar.shownDate.label);
    expect(views.today.shopName).toBe(vm.topbar.shopName);
    expect(views.today.served).toBe(42);
    expect(views.today.lost).toBe(3);
    expect(views.today.revenueText).toBe(vm.topbar.today.revenueText);
    expect(views.today.cashText).toBe(vm.topbar.stats.cashText);
    expect(views.today.todayCustomers).toBe(25);
    expect(views.today.customerLoadPct).toBe(vm.topbar.stats.customerLoadPct);
    expect(views.today.reputationText).toBe(vm.topbar.stats.reputationText);
    expect(views.today.reputationStars).toBe(vm.topbar.stats.reputationStars);
    expect(views.today.gradeText).toBe(`${vm.topbar.stats.gradeLevel} / ${vm.topbar.stats.gradeMax}`);
    expect(views.today.likesText).toBe(vm.topbar.stats.likesText);
    expect(views.today.staffCount).toBe(vm.topbar.stats.staffCount);
    expect(views.today.regulars).toBe(vm.topbar.stats.regulars);
    expect(views.today.openPillWide).toBe(vm.topbar.openPill.wide);

    const report = vm.left.monthReport;
    expect(views.month.periodLabel).toBe("第 2 年 · 2 月");
    expect(views.month.revenueText).toBe(report.revenueText);
    expect(views.month.targetText).toBe(report.targetText);
    expect(views.month.served).toBe(321);
    expect(views.month.lost).toBe(12);
    expect(views.month.cashText).toBe(vm.topbar.stats.cashText);

    expect(buildCanvasPilotTodaySummary(state)).toEqual(views.today);
    expect(buildCanvasPilotMonthSummary(state)).toEqual(views.month);

    const texts: string[] = [];
    paintCanvasPilot(makeCtx(texts), views.month, "today", views.today);
    expect(texts).toContain("今日小结");
    expect(texts).toContain("今日进账");
    expect(texts).toContain(views.today.revenueText);
    expect(texts).toContain("42");
    expect(texts).not.toContain(views.month.revenueText);
    expect(JSON.stringify(state)).toBe(before);
  });

  it("缺省/坏 state 不抛：双视图 null、{} 照 VM 兜底、getter 抛错返回 null、空视图不写假数字", () => {
    expect(buildCanvasPilotViews(null as unknown as GameState)).toEqual({ today: null, month: null });
    expect(buildCanvasPilotViews(undefined as unknown as GameState)).toEqual({ today: null, month: null });
    expect(buildCanvasPilotTodaySummary(null as unknown as GameState)).toBeNull();
    expect(buildCanvasPilotMonthSummary(null as unknown as GameState)).toBeNull();

    const emptyVm = classicWorkbench({} as GameState);
    const empty = buildCanvasPilotViews({} as GameState);
    if (!empty.today || !empty.month) throw new Error("expected VM fallback models");
    expect(empty.today.served).toBe(0);
    expect(empty.today.lost).toBe(0);
    expect(empty.today.revenueText).toBe(emptyVm.topbar.today.revenueText);
    expect(empty.today.customerLoadPct).toBe(0);
    expect(empty.month.served).toBe(0);

    const bad = {
      month: Number.NaN,
      monthRevenue: Number.NaN,
      monthTarget: -5,
      shopName: 42,
      monthSatSum: Number.POSITIVE_INFINITY,
      flow: { servedToday: Number.NaN, revenueToday: Number.NaN, minuteOfDay: Number.NaN },
      cash: Number.NaN,
      capacity: -1,
    } as unknown as GameState;
    expect(() => buildCanvasPilotViews(bad)).not.toThrow();

    const throwing = {
      get month(): number {
        throw new Error("boom");
      },
    } as unknown as GameState;
    expect(buildCanvasPilotViews(throwing)).toEqual({ today: null, month: null });

    const texts: string[] = [];
    paintCanvasPilot(makeCtx(texts), null, "today", null);
    expect(texts).toContain("暂无可用今日数据");
    expect(texts.some((t) => t.includes("¥"))).toBe(false);
  });

  it("视图切换状态机：默认月报；setView 只重绘；update/隐藏重开保持；同值不重绘；非法值忽略", () => {
    const h = makeHarness();
    const pilot = mountClassicCanvasPilot(h.host, { enabled: true, search: h.search });
    expect(pilot.enabled).toBe(true);
    expect(pilot.mounted).toBe(true);
    expect(pilot.view).toBe(CANVAS_PILOT_DEFAULT_VIEW);

    const state = makeState();
    const before = JSON.stringify(state);
    pilot.update(state);
    expect(h.texts).toContain("本月营收");
    expect(h.texts).not.toContain("今日进账");

    h.texts.length = 0;
    pilot.setView("today");
    expect(pilot.view).toBe("today");
    expect(h.texts).toContain("今日进账");
    expect(h.texts).toContain("42");
    expect(h.texts).not.toContain("本月营收");
    expect(JSON.stringify(state)).toBe(before);

    // 同值 setView 不应触发重绘
    h.texts.length = 0;
    pilot.setView("today");
    expect(h.texts).toHaveLength(0);

    // update 保持当前视图，并用新 state 重绘
    const state2 = makeState({
      flow: { servedToday: 77, lostToday: 1, revenueToday: 8888, minuteOfDay: 700 },
    });
    const vm2 = classicWorkbench(state2);
    const before2 = JSON.stringify(state2);
    h.texts.length = 0;
    pilot.update(state2);
    expect(pilot.view).toBe("today");
    expect(h.texts).toContain(vm2.topbar.today.revenueText);
    expect(h.texts).toContain("77");
    expect(JSON.stringify(state2)).toBe(before2);

    // 切走账本页签 → 改视图（隐藏期间只记状态）→ 回来 update，仍是改后的视图
    h.pane.hidden = true;
    pilot.sync();
    h.texts.length = 0;
    pilot.setView("month");
    expect(pilot.view).toBe("month");
    expect(h.texts).toHaveLength(0);
    h.pane.hidden = false;
    h.texts.length = 0;
    pilot.update(state2);
    expect(pilot.view).toBe("month");
    expect(h.texts).toContain("本月营收");
    expect(h.texts).not.toContain("今日进账");

    // 非法运行时值忽略
    pilot.setView("bogus" as CanvasPilotView);
    expect(pilot.view).toBe("month");

    pilot.destroy();
    pilot.setView("today");
    expect(pilot.view).toBe("month");
  });

  it("flag 关闭零 DOM 写入；无 Canvas2D / getContext 抛错时 mounted=false、不挂节点、不抛", () => {
    const off = makeHarness({ context: "throw" });
    const hOff = mountClassicCanvasPilot(off.host, { enabled: false, search: "?canvasPilot=1" });
    expect(hOff.enabled).toBe(false);
    expect(hOff.mounted).toBe(false);
    expect(hOff.view).toBe(CANVAS_PILOT_DEFAULT_VIEW);
    hOff.update(makeState());
    hOff.sync();
    hOff.setView("today");
    expect(hOff.view).toBe(CANVAS_PILOT_DEFAULT_VIEW);
    hOff.destroy();
    expect(off.created).toEqual([]);
    expect(off.body.childNodes).toHaveLength(0);

    const q0 = makeHarness({ search: "?canvasPilot=0", context: "throw" });
    const hQ0 = mountClassicCanvasPilot(q0.host, { enabled: true, search: "?canvasPilot=0" });
    expect(hQ0.enabled).toBe(false);
    hQ0.update(makeState());
    hQ0.setView("today");
    hQ0.destroy();
    expect(q0.created).toEqual([]);
    expect(q0.body.childNodes).toHaveLength(0);

    const noCtx = makeHarness({ context: "null" });
    const hNoCtx = mountClassicCanvasPilot(noCtx.host, { enabled: true, search: "?canvasPilot=1" });
    expect(hNoCtx.enabled).toBe(true);
    expect(hNoCtx.mounted).toBe(false);
    expect(() => {
      hNoCtx.update(makeState());
      hNoCtx.setView("today");
      hNoCtx.sync();
      hNoCtx.destroy();
    }).not.toThrow();
    expect(noCtx.created).toEqual(["canvas"]);
    expect(noCtx.body.childNodes).toHaveLength(0);

    const throwing = makeHarness({ context: "throw" });
    const hThrow = mountClassicCanvasPilot(throwing.host, { enabled: true, search: "?canvasPilot=1" });
    expect(hThrow.enabled).toBe(true);
    expect(hThrow.mounted).toBe(false);
    expect(() => {
      hThrow.update(makeState());
      hThrow.sync();
      hThrow.destroy();
    }).not.toThrow();
    expect(throwing.created).toEqual(["canvas"]);
    expect(throwing.body.childNodes).toHaveLength(0);
  });

  it("热区：两枚真 button、可读 aria、点击切视图并阻止冒泡、不改 state；CSS 触控 ≥44px 且 canvas pointer-events:none", () => {
    const h = makeHarness();
    const state = makeState();
    const before = JSON.stringify(state);
    const pilot = mountClassicCanvasPilot(h.host, { enabled: true, search: h.search });
    pilot.update(state);

    const frame = findFrame(h);
    const canvas = frame.childNodes.find((n) => n.tagName === "canvas");
    expect(canvas).toBeTruthy();
    expect(canvas?.attributes["aria-hidden"]).toBe("true");
    expect(frame.attributes["aria-hidden"]).toBeUndefined();

    const layer = findLayer(frame);
    expect(layer.attributes["role"]).toBe("group");
    expect(layer.attributes["aria-label"]).toBe("账本视图切换");
    const buttons = layer.childNodes.filter((n) => n.tagName === "button");
    expect(buttons).toHaveLength(2);
    const [todayBtn, monthBtn] = buttons;

    expect(todayBtn.textContent).toBe("今日小结");
    expect(monthBtn.textContent).toBe("月报摘要");
    for (const btn of buttons) {
      expect(btn.type).toBe("button");
      expect(btn.className).toContain("classic-canvas-pilot-tab");
      expect((btn.attributes["aria-label"] ?? "").length).toBeGreaterThan(4);
      expect(["true", "false"]).toContain(btn.attributes["aria-pressed"]);
      expect(btn.listeners.click).toHaveLength(1);
    }
    expect(todayBtn.attributes["aria-pressed"]).toBe("false");
    expect(monthBtn.attributes["aria-pressed"]).toBe("true");
    expect(frame.hidden).toBe(false);
    expect(layer.hidden).toBe(false);

    // 点「今日小结」：切视图、重绘、阻止默认与冒泡，state 原样
    h.texts.length = 0;
    const preventToday = vi.fn();
    const stopToday = vi.fn();
    todayBtn.dispatch("click", { preventDefault: preventToday, stopPropagation: stopToday });
    expect(preventToday).toHaveBeenCalledTimes(1);
    expect(stopToday).toHaveBeenCalledTimes(1);
    expect(pilot.view).toBe("today");
    expect(todayBtn.attributes["aria-pressed"]).toBe("true");
    expect(monthBtn.attributes["aria-pressed"]).toBe("false");
    expect(h.texts).toContain("今日进账");
    expect(h.texts).not.toContain("本月营收");
    expect(frame.hidden).toBe(false);
    expect(layer.hidden).toBe(false);
    expect(JSON.stringify(state)).toBe(before);

    // 点「月报摘要」：切回去
    h.texts.length = 0;
    const preventMonth = vi.fn();
    const stopMonth = vi.fn();
    monthBtn.dispatch("click", { preventDefault: preventMonth, stopPropagation: stopMonth });
    expect(preventMonth).toHaveBeenCalledTimes(1);
    expect(stopMonth).toHaveBeenCalledTimes(1);
    expect(pilot.view).toBe("month");
    expect(todayBtn.attributes["aria-pressed"]).toBe("false");
    expect(monthBtn.attributes["aria-pressed"]).toBe("true");
    expect(h.texts).toContain("本月营收");
    expect(h.texts).not.toContain("今日进账");
    expect(JSON.stringify(state)).toBe(before);

    const css = readFileSync(resolve(process.cwd(), "src/ui/classic-v5-canvas-pilot.css"), "utf8");
    expect(css).toMatch(/\.classic-canvas-pilot-tab\s*\{[^}]*min-height:\s*44px/s);
    expect(css).toMatch(/\.classic-canvas-pilot-tab\s*\{[^}]*min-width:\s*44px/s);
    expect(css).toMatch(/\.classic-canvas-pilot-hotspots\s*\{[^}]*pointer-events:\s*none/s);
    expect(css).toMatch(/\.classic-canvas-pilot-tab\s*\{[^}]*pointer-events:\s*auto/s);
    expect(css).toMatch(/\.classic-canvas-pilot\s*>\s*canvas\s*\{[^}]*pointer-events:\s*none/s);
    expect(css).toMatch(/\.classic-canvas-pilot-tab:focus-visible\s*\{/);

    pilot.destroy();
  });

  it("热区同步：面板未开/切页/别的弹窗盖上时隐藏；可见时显示；destroy 移除热区但旧 DOM 账本原样保留", () => {
    // 面板打开：初始无 state 隐藏，update 后显示
    const h = makeHarness({ open: true, paneOpen: true });
    const pilot = mountClassicCanvasPilot(h.host, { enabled: true, search: h.search });
    const frame = findFrame(h);
    const layer = findLayer(frame);
    expect(frame.hidden).toBe(true);
    expect(layer.hidden).toBe(true);

    pilot.update(makeState());
    expect(frame.hidden).toBe(false);
    expect(layer.hidden).toBe(false);
    expect(frame.style.left).toBe("10px");
    expect(frame.style.top).toBe("20px");
    expect(frame.style.width).toBe("900px");
    expect(frame.style.height).toBe("500px");
    expect(parseFloat(layer.style.width)).toBeGreaterThan(0);
    expect(parseFloat(layer.style.height)).toBeGreaterThan(0);

    // 切走账本页签：热区层随覆盖层一起隐藏
    h.pane.hidden = true;
    pilot.sync();
    expect(frame.hidden).toBe(true);
    expect(layer.hidden).toBe(true);
    expect(h.domLedger.parentNode).toBe(h.pane);
    expect(h.pane.childNodes).toContain(h.domLedger);

    // 切回账本：重新显示
    h.pane.hidden = false;
    pilot.sync();
    expect(frame.hidden).toBe(false);
    expect(layer.hidden).toBe(false);

    // 另一个可见 .modal 盖上来（今日牌/手册/设置）：隐藏
    h.otherModal.hidden = false;
    pilot.sync();
    expect(frame.hidden).toBe(true);
    expect(layer.hidden).toBe(true);
    h.otherModal.hidden = true;
    pilot.sync();
    expect(frame.hidden).toBe(false);
    expect(layer.hidden).toBe(false);

    // 面板整个关闭：隐藏
    h.modal.hidden = true;
    pilot.sync();
    expect(frame.hidden).toBe(true);
    expect(layer.hidden).toBe(true);
    h.modal.hidden = false;
    pilot.sync();
    expect(frame.hidden).toBe(false);
    expect(layer.hidden).toBe(false);

    // 面板一开始就没开：update 也不显示热区
    const h2 = makeHarness({ open: false, paneOpen: true });
    const pilot2 = mountClassicCanvasPilot(h2.host, { enabled: true, search: h2.search });
    const frame2 = findFrame(h2);
    const layer2 = findLayer(frame2);
    pilot2.update(makeState());
    expect(frame2.hidden).toBe(true);
    expect(layer2.hidden).toBe(true);
    h2.modal.hidden = false;
    pilot2.sync();
    expect(frame2.hidden).toBe(false);
    expect(layer2.hidden).toBe(false);
    pilot2.destroy();

    // destroy：覆盖层与热区从 body 移除、按钮监听解绑，DOM 账本节点从未被删
    const todayBtn = layer.childNodes.find((n) => n.textContent === "今日小结");
    expect(todayBtn).toBeTruthy();
    pilot.destroy();
    expect(pilot.mounted).toBe(false);
    expect(frame.parentNode).toBeNull();
    expect(h.body.childNodes).toHaveLength(0);
    expect(todayBtn?.listeners.click ?? []).toHaveLength(0);
    expect(todayBtn?.removedListeners).toContain("click");
    expect(h.modal.hidden).toBe(false);
    expect(h.pane.hidden).toBe(false);
    expect(h.domLedger.parentNode).toBe(h.pane);
    expect(h.pane.childNodes).toContain(h.domLedger);
    expect(() => pilot.destroy()).not.toThrow();
  });
});
