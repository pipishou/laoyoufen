import { describe, expect, it } from "vitest";
import type { GameState } from "../src/sim/state";
import {
  buildCanvasPilotMonthSummary,
  mountClassicCanvasPilot,
  paintCanvasPilot,
  parseCanvasPilotFlag,
  type CanvasPilot2D,
  type CanvasPilotMonthSummary,
} from "../src/ui/classicCanvasPilot";
import { classicWorkbench } from "../src/ui/classicWorkbench";

describe("MB110′ S3 · classic 单屏 canvas 试点（账本·月报摘要）", () => {
  it("flag 解析：默认关，只认 1/on/true；0/off/false/未知都关", () => {
    expect(parseCanvasPilotFlag("")).toBe(false);
    expect(parseCanvasPilotFlag("?foo=1")).toBe(false);
    expect(parseCanvasPilotFlag("?canvasPilot")).toBe(false);
    expect(parseCanvasPilotFlag("?canvasPilot=0")).toBe(false);
    expect(parseCanvasPilotFlag("?canvasPilot=off")).toBe(false);
    expect(parseCanvasPilotFlag("?canvasPilot=false")).toBe(false);
    expect(parseCanvasPilotFlag("?canvasPilot=maybe")).toBe(false);
    expect(parseCanvasPilotFlag("?canvasPilot=1")).toBe(true);
    expect(parseCanvasPilotFlag("?canvasPilot=on")).toBe(true);
    expect(parseCanvasPilotFlag("?canvasPilot=true")).toBe(true);
    expect(parseCanvasPilotFlag("?canvasPilot=%20TRUE%20")).toBe(true);
    expect(parseCanvasPilotFlag("?foo=1&canvasPilot=1&bar=2")).toBe(true);
  });

  it("真实数据映射：月报/顶栏逐项来自 classicWorkbench(state)，不改 state", () => {
    const state = {
      month: 13,
      monthRevenue: 123456,
      monthTarget: 200000,
      monthServed: 321,
      monthLost: 12,
      monthWages: 23456,
      monthSatCount: 4,
      monthSatSum: 350,
      gradeLevel: 3,
      shopName: "测试粉店",
      cash: 50000,
    } as unknown as GameState;
    const before = JSON.stringify(state);
    const vm = classicWorkbench(state);
    const report = vm.left.monthReport;
    const model = buildCanvasPilotMonthSummary(state);
    if (!model) throw new Error("expected a month summary");

    expect(model.periodLabel).toBe("第 2 年 · 2 月");
    expect(model.shopName).toBe(vm.topbar.shopName);
    expect(model.revenueText).toBe(report.revenueText);
    expect(model.targetText).toBe(report.targetText);
    expect(model.progressPct).toBe(report.progressPct);
    expect(model.progressText).toBe(report.progressText);
    expect(model.served).toBe(321);
    expect(model.lost).toBe(12);
    expect(model.wagesText).toBe("¥23,456");
    expect(model.satisfactionText).toBe(String(report.satisfactionAvg));
    expect(model.gradeText).toBe(`${report.gradeLevel} / ${report.gradeMax}`);
    expect(model.gradeChipLabel).toBe(report.gradeChip.label);
    expect(model.gradeReady).toBe(report.grade.ready);
    expect(model.cashText).toBe(vm.topbar.stats.cashText);
    expect(model.trophies.map((t) => t.name)).toEqual(report.trophies.slice(0, 2).map((t) => t.name));
    expect(JSON.stringify(state)).toBe(before);
  });

  it("空/坏 state：不抛；null 返回 null；{} 照 VM 兜底画零；getter 抛错返回 null", () => {
    expect(buildCanvasPilotMonthSummary(null as unknown as GameState)).toBeNull();
    expect(buildCanvasPilotMonthSummary(undefined as unknown as GameState)).toBeNull();

    const empty = buildCanvasPilotMonthSummary({} as GameState);
    if (!empty) throw new Error("expected VM fallback model");
    expect(empty.revenueText).toBe(classicWorkbench({} as GameState).left.monthReport.revenueText);
    expect(empty.served).toBe(0);
    expect(empty.lost).toBe(0);
    expect(empty.satisfactionText).toBe("—");
    expect(Number.isFinite(empty.progressPct)).toBe(true);

    const bad = {
      month: Number.NaN,
      monthRevenue: Number.NaN,
      monthTarget: -5,
      shopName: 42,
      monthSatSum: Number.POSITIVE_INFINITY,
    } as unknown as GameState;
    expect(() => buildCanvasPilotMonthSummary(bad)).not.toThrow();

    const throwing = {
      get month(): number {
        throw new Error("boom");
      },
    } as unknown as GameState;
    expect(buildCanvasPilotMonthSummary(throwing)).toBeNull();
  });

  it("flag 关闭零 DOM 写入；无 Canvas2D 时 mounted=false、不抛、不挂任何节点", () => {
    type FakeDoc = {
      createElement(tag: string): {
        tagName: string;
        width: number;
        height: number;
        className: string;
        style: Record<string, string>;
        hidden: boolean;
        getContext: () => unknown;
        setAttribute(): void;
        appendChild(): void;
      };
      body: { appendChild(node: unknown): void };
      documentElement: { appendChild(node: unknown): void };
      defaultView: {
        location: { search: string };
        addEventListener(): void;
        removeEventListener(): void;
        visualViewport: null;
        MutationObserver: undefined;
      };
      querySelector(): null;
      querySelectorAll(): [];
    };

    const makeHarness = (getContext: () => unknown) => {
      const created: string[] = [];
      const appended: unknown[] = [];
      const doc: FakeDoc = {
        createElement: (tag: string) => {
          created.push(tag);
          return {
            tagName: tag,
            width: 0,
            height: 0,
            className: "",
            style: {},
            hidden: false,
            getContext,
            setAttribute: () => {},
            appendChild: () => {},
          };
        },
        body: { appendChild: (node: unknown) => appended.push(node) },
        documentElement: { appendChild: (node: unknown) => appended.push(node) },
        defaultView: {
          location: { search: "?canvasPilot=1" },
          addEventListener: () => {},
          removeEventListener: () => {},
          visualViewport: null,
          MutationObserver: undefined,
        },
        querySelector: () => null,
        querySelectorAll: () => [],
      };
      const host = { ownerDocument: doc as unknown as Document } as unknown as HTMLElement;
      return { host, created, appended };
    };

    const off = makeHarness(() => {
      throw new Error("flag off should not ask for Canvas2D");
    });
    const hOff = mountClassicCanvasPilot(off.host, { enabled: false, search: "?canvasPilot=1" });
    expect(hOff.enabled).toBe(false);
    expect(hOff.mounted).toBe(false);
    hOff.update({} as GameState);
    hOff.sync();
    hOff.destroy();
    expect(off.created).toHaveLength(0);
    expect(off.appended).toHaveLength(0);

    const q0 = makeHarness(() => {
      throw new Error("?canvasPilot=0 should not ask for Canvas2D");
    });
    const hQ0 = mountClassicCanvasPilot(q0.host, { enabled: true, search: "?canvasPilot=0" });
    expect(hQ0.enabled).toBe(false);
    hQ0.update({} as GameState);
    expect(q0.created).toHaveLength(0);
    expect(q0.appended).toHaveLength(0);

    const noCtx = makeHarness(() => null);
    const hNoCtx = mountClassicCanvasPilot(noCtx.host, { enabled: true, search: "?canvasPilot=1" });
    expect(hNoCtx.enabled).toBe(true);
    expect(hNoCtx.mounted).toBe(false);
    expect(() => hNoCtx.update({} as GameState)).not.toThrow();
    hNoCtx.sync();
    hNoCtx.destroy();
    expect(noCtx.created).toEqual(["canvas"]);
    expect(noCtx.appended).toHaveLength(0);
  });

  it("纯绘制：有效模型写出真实数字；空模型只写缺数据文案，不写假数字", () => {
    const texts: string[] = [];
    const ctx: CanvasPilot2D = {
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
    const model: CanvasPilotMonthSummary = {
      monthIndex: 13,
      periodLabel: "第 2 年 · 2 月",
      shopName: "测试粉店",
      revenueText: "¥123,456",
      targetText: "¥200,000",
      progressPct: 61.7,
      progressText: "62%",
      served: 321,
      lost: 12,
      wagesText: "¥23,456",
      satisfactionText: "88",
      gradeText: "3 / 11",
      gradeChipLabel: "比赛 3 个月后",
      gradeReady: false,
      cashText: "¥50,000",
      trophies: [{ name: "百碗招牌", display: "321/100", pct: 100, earned: true }],
    };
    expect(() => paintCanvasPilot(ctx, model)).not.toThrow();
    expect(texts).toContain("月报摘要");
    expect(texts).toContain("¥123,456");
    expect(texts).toContain("目标进度 62%");
    expect(texts).toContain("百碗招牌");

    texts.length = 0;
    paintCanvasPilot(ctx, null);
    expect(texts).toContain("暂无可用月报数据");
    expect(texts.some((t) => t.includes("¥"))).toBe(false);
  });

  it("开启时创建覆盖层、对齐账本、其他弹窗覆盖时隐藏；destroy 拆除且 DOM 账本保留", () => {
    const texts: string[] = [];
    const ctx: CanvasPilot2D = {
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
    const appended: Array<Record<string, unknown>> = [];
    let otherVisible: { hidden: boolean } | null = null;
    const pane = { hidden: true };
    const modalBody = {
      getBoundingClientRect: () => ({ left: 10, top: 20, width: 900, height: 500, right: 910, bottom: 520 }),
    };
    const modal: Record<string, unknown> = {
      hidden: true,
      querySelector: (sel: string) => {
        if (sel === '[data-pane="ledger"]') return pane;
        if (sel === ".modalbody") return modalBody;
        return null;
      },
    };
    const body = {
      appendChild(node: Record<string, unknown>) {
        appended.push(node);
        node.parentNode = body;
        return node;
      },
      removeChild(node: Record<string, unknown>) {
        const index = appended.indexOf(node);
        if (index >= 0) appended.splice(index, 1);
        node.parentNode = null;
        return node;
      },
    };
    const doc = {
      body,
      documentElement: body,
      defaultView: {
        location: { search: "?canvasPilot=1" },
        addEventListener: () => {},
        removeEventListener: () => {},
        visualViewport: null,
        MutationObserver: undefined,
      },
      createElement(tag: string) {
        if (tag === "canvas") {
          return {
            tagName: "canvas",
            width: 0,
            height: 0,
            className: "",
            hidden: false,
            style: {},
            attributes: {},
            parentNode: null as unknown,
            setAttribute(key: string, value: string) {
              this.attributes[key] = value;
            },
            appendChild: () => {},
            getContext: (kind: string) => (kind === "2d" ? ctx : null),
          };
        }
        return {
          tagName: tag,
          className: "",
          hidden: false,
          style: {},
          attributes: {},
          childNodes: [] as unknown[],
          parentNode: null as unknown,
          setAttribute(key: string, value: string) {
            this.attributes[key] = value;
          },
          appendChild(node: Record<string, unknown>) {
            node.parentNode = this;
            this.childNodes.push(node);
            return node;
          },
        };
      },
      querySelector: (sel: string) => (sel === ".modal" ? modal : null),
      querySelectorAll: (sel: string) => {
        if (sel !== ".modal") return [];
        return otherVisible ? [modal, otherVisible] : [modal];
      },
    };
    const host = {
      ownerDocument: doc as unknown as Document,
      matches: () => false,
      querySelector: (sel: string) => (sel === ".modal" ? modal : null),
    } as unknown as HTMLElement;

    const pilot = mountClassicCanvasPilot(host, { enabled: true, search: "?canvasPilot=1" });
    expect(pilot.enabled).toBe(true);
    expect(pilot.mounted).toBe(true);
    expect(appended).toHaveLength(1);
    const frame = appended[0] as {
      hidden: boolean;
      style: Record<string, string>;
      attributes: Record<string, string>;
    };
    expect(frame.attributes["data-classic-canvas-pilot"]).toBe("ledger-month-summary");
    expect(frame.hidden).toBe(true);

    // 面板未开：保留覆盖层但不显示，不画假数字到屏幕。
    pilot.update({} as GameState);
    expect(pilot.mounted).toBe(true);
    expect(frame.hidden).toBe(true);

    modal.hidden = false;
    pane.hidden = false;
    pilot.update({} as GameState);
    expect(frame.hidden).toBe(false);
    expect(frame.style.left).toBe("10px");
    expect(frame.style.top).toBe("20px");
    expect(frame.style.width).toBe("900px");
    expect(frame.style.height).toBe("500px");
    expect(texts).toContain("月报摘要");

    // 另一个可见 modal 盖上来（今日牌/手册/设置）：隐藏试点，避免压住别的弹窗。
    otherVisible = { hidden: false };
    pilot.sync();
    expect(frame.hidden).toBe(true);
    otherVisible = null;
    pilot.sync();
    expect(frame.hidden).toBe(false);

    // 切走账本页签：只隐藏覆盖层，DOM 账本节点本身没被删。
    pane.hidden = true;
    pilot.sync();
    expect(frame.hidden).toBe(true);
    expect(modal.hidden).toBe(false);
    pane.hidden = false;
    pilot.sync();
    expect(frame.hidden).toBe(false);

    pilot.destroy();
    expect(pilot.mounted).toBe(false);
    expect(appended).toHaveLength(0);
    expect(modal.hidden).toBe(false);
    expect(pane.hidden).toBe(false);
    expect(() => pilot.destroy()).not.toThrow();
  });
});
