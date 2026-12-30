import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import { CARDS } from "../src/flow/cards";
import { createInitialState, type GameState } from "../src/sim/state";
import { classicTodayCards, type ClassicTodayCards } from "../src/ui/classicCards";
import {
  TODAY_CARDS_NOTICE,
  TODAY_CARDS_TITLE,
  todayCardsSignature,
  todayCardsView,
  todayCardsViewFromClassic,
} from "../src/ui/classicTodayCardsPanel";

function openState(seed = 11): GameState {
  const s = createInitialState("mb106-cards-ui-test", seed);
  s.phase = "open";
  return s;
}

const panelSource = readFileSync(
  new URL("../src/ui/classicTodayCardsPanel.ts", import.meta.url),
  "utf8",
);
const cssSource = readFileSync(
  new URL("../src/ui/classic-v5-todaycards.css", import.meta.url),
  "utf8",
);

describe("MB106′ P1445 · classic 今日牌只读面板投影", () => {
  it("open：三张真牌逐字段来自 classicTodayCards，不编造、不改 state", () => {
    const s = openState();
    const before = structuredClone(s);
    const source = classicTodayCards(s);
    const view = todayCardsView(s);

    expect(view.title).toBe("今日牌 · 只看");
    expect(view.title).toBe(TODAY_CARDS_TITLE);
    expect(view.notice).toBe("classic 只预告 · 不可点打");
    expect(view.notice).toBe(TODAY_CARDS_NOTICE);
    expect(view.ok).toBe(true);
    expect(view.reason).toBe("");
    expect(view.emptyText).toBe("");
    expect(view.cards).toHaveLength(3);
    expect(view.cards.map((c) => c.id)).toEqual(source.cards.map((c) => c.id));
    expect(view.cards.map((c) => c.name)).toEqual(source.cards.map((c) => c.name));
    expect(view.cards.map((c) => c.stake)).toEqual(source.cards.map((c) => c.stake));
    expect(view.cards.map((c) => c.available)).toEqual(source.cards.map((c) => c.available));

    for (const card of view.cards) {
      expect(card.statusLabel).toBe(card.available ? "可执行" : "不可执行");
      if (card.available) expect(card.lockText).toBe("");
    }
    expect(s).toEqual(before);
  });

  it("签名：同状态稳定，相位变化后变化，等于视图的 JSON", () => {
    const s = openState();
    const sigA = todayCardsSignature(s);
    const sigB = todayCardsSignature(s);
    expect(sigA).toBe(sigB);
    expect(sigA).toBe(JSON.stringify(todayCardsView(s)));

    s.phase = "prep";
    const sigPrep = todayCardsSignature(s);
    expect(sigPrep).not.toBe(sigA);
    expect(sigPrep).toBe(JSON.stringify(todayCardsView(s)));
  });

  it("非 open：setup / prep / closing / finished / dayReport 只显示 classic reason，不出牌", () => {
    const cases: Array<{ name: string; state: GameState }> = [
      { name: "setup", state: createInitialState("mb106-cards-ui-test", 11) },
    ];
    for (const phase of ["prep", "closing"] as const) {
      const s = openState();
      s.phase = phase;
      cases.push({ name: phase, state: s });
    }
    const fin = openState();
    fin.finished = true;
    cases.push({ name: "finished", state: fin });
    const rep = openState();
    rep.dayReport = {} as NonNullable<GameState["dayReport"]>;
    cases.push({ name: "dayReport", state: rep });

    for (const { name, state } of cases) {
      const expected = classicTodayCards(state);
      const view = todayCardsView(state);
      expect(view.ok, name).toBe(false);
      expect(view.cards, name).toEqual([]);
      expect(view.reason, name).toBe(expected.reason);
      expect(view.reason.length, name).toBeGreaterThan(0);
      expect(view.emptyText, name).toBe(expected.reason);
      expect(view.title, name).toBe(TODAY_CARDS_TITLE);
      expect(view.notice, name).toBe(TODAY_CARDS_NOTICE);
    }
  });

  it("合成只读投影：可执行/不可执行状态与 lockText 原样映射；ok=false 不显示任何牌", () => {
    const a = CARDS[0]!;
    const b = CARDS[1]!;
    const source: ClassicTodayCards = {
      source: "pickCards",
      ok: true,
      reason: "",
      cards: [
        { id: a.id, name: a.name, stake: a.stake, available: true, lockText: "" },
        {
          id: b.id,
          name: b.name,
          stake: b.stake,
          available: false,
          lockText: "手头还差这一样，今天先看别的",
        },
      ],
    };
    const view = todayCardsViewFromClassic(source);
    expect(view.ok).toBe(true);
    expect(view.cards).toHaveLength(2);
    expect(view.cards[0]).toMatchObject({
      id: a.id,
      available: true,
      statusLabel: "可执行",
      lockText: "",
    });
    expect(view.cards[1]).toMatchObject({
      id: b.id,
      available: false,
      statusLabel: "不可执行",
      lockText: "手头还差这一样，今天先看别的",
    });

    const closed = todayCardsViewFromClassic({
      source: "pickCards",
      ok: false,
      reason: "还没开张，开档以后才有今日牌",
      cards: source.cards,
    });
    expect(closed.ok).toBe(false);
    expect(closed.cards).toEqual([]);
    expect(closed.reason).toBe("还没开张，开档以后才有今日牌");
  });
});

describe("MB106′ P1445 · 模块静态契约（无 jsdom 依赖）", () => {
  it("导出纯函数与挂载 API；数据只走 classicTodayCards，不直接读牌库/抽牌", () => {
    expect(panelSource).toContain(
      "export function mountClassicTodayCards(",
    );
    expect(panelSource).toContain("export function todayCardsView(");
    expect(panelSource).toContain("export function todayCardsSignature(");
    expect(panelSource).toContain("classicTodayCards(");
    expect(panelSource).not.toMatch(/from\s+["']\.\.\/flow\/cards["']/);
    expect(panelSource).not.toContain("pickCards");
    expect(panelSource).toContain("return todayCardsViewFromClassic(classicTodayCards(state));");
  });

  it("只读模态：标题/说明/关闭按钮/Esc/44px 触控地板/缓存签名都在", () => {
    expect(panelSource).toContain('TODAY_CARDS_TITLE = "今日牌 · 只看"');
    expect(panelSource).toContain('TODAY_CARDS_NOTICE = "classic 只预告 · 不可点打"');
    expect(panelSource).toContain('this.closeBtn = this.createEl("button", "todaycards-close", "×")');
    expect(panelSource).toContain('this.closeBtn.setAttribute("aria-label", "关闭今日牌")');
    expect(panelSource).toContain('this.dialog.setAttribute("role", "dialog")');
    expect(panelSource).toContain('this.dialog.setAttribute("aria-modal", "true")');
    expect(panelSource).toContain('if (ev.key === "Escape" || ev.key === "Esc")');
    expect(panelSource).toContain("this.focusClose();");
    expect(panelSource).toContain("if (this.hasState && signature === this.latestSignature) return;");
    expect(panelSource).toContain("if (this.hasRendered && this.renderedSignature === this.latestSignature) return;");
    expect(panelSource).toContain('(this.doc.body ?? this.doc.documentElement).appendChild(this.overlay)');
    expect(panelSource).toContain('const trigger = target.closest<HTMLElement>("[data-today-open]");');
    expect(panelSource).toContain('const actions = this.doc.querySelector<HTMLElement>("#datahud [data-data-actions]");');
    expect(panelSource).not.toContain("打牌");
  });

  it("卡片只读：卡片渲染不创建 button、不绑定 click；唯一关闭按钮", () => {
    const start = panelSource.indexOf("private renderCard(");
    const end = panelSource.indexOf("private setExpanded(", start);
    expect(start).toBeGreaterThan(-1);
    expect(end).toBeGreaterThan(start);
    const renderCard = panelSource.slice(start, end);
    expect(renderCard).not.toContain("button");
    expect(renderCard).not.toContain("addEventListener");
    expect(renderCard).not.toContain("tabIndex");
    expect(renderCard).toContain("card.lockText");
    expect(renderCard).toContain("card.available");
    expect(panelSource.match(/createEl\("button"/g)?.length).toBe(3);
    expect(panelSource).toContain('this.closeBtn.addEventListener("click", this.handleCloseClick)');
  });
});

describe("MB106′ P1445 · V5 CSS 静态契约", () => {
  it("每条规则都限定 html[data-classic-skin=v5]；无 !important", () => {
    const noComments = cssSource.replace(/\/\*[\s\S]*?\*\//g, "");
    const selectors: string[] = [];
    for (const match of noComments.matchAll(/([^{}]+)\{/g)) {
      const raw = match[1]!.trim();
      if (!raw || raw.startsWith("@media")) continue;
      for (const sel of raw.split(",")) selectors.push(sel.trim());
    }
    expect(selectors.length).toBeGreaterThan(30);
    for (const sel of selectors) {
      expect(sel.startsWith('html[data-classic-skin="v5"]'), sel).toBe(true);
    }
    expect(noComments).not.toContain("!important");
  });

  it("V5 配色、真实视口固定层、44px 触控地板、三列/单列/矮横屏都在", () => {
    for (const color of ["#fbf0cd", "#fff8e6", "#171820", "#352224", "#26303c", "#f4e4bc", "#d7a343"]) {
      expect(cssSource).toContain(color);
    }
    expect(cssSource).toContain("position: fixed;");
    expect(cssSource).toContain("inset: 0;");
    expect(cssSource).toContain("min-width: 44px;");
    expect(cssSource).toContain("min-height: 44px;");
    expect(cssSource).toContain("var(--tap-floor)");
    expect(cssSource).toContain("grid-template-columns: repeat(3, minmax(0, 1fr));");
    expect(cssSource).toContain("@media (max-width: 640px)");
    expect(cssSource).toContain("grid-template-columns: 1fr;");
    expect(cssSource).toContain("@media (max-height: 480px)");
    expect(cssSource).toContain("overflow-y: auto;");
    expect(cssSource).toContain("overflow-wrap: anywhere;");
  });

  it("横屏/平板 dock：今日牌入口随 pd-speed 搬家并保持 44px 触控地板", () => {
    const hudSource = readFileSync(
      new URL("../src/ui/hud.ts", import.meta.url),
      "utf8",
    );
    // MB108′：四料手操入口也进 pd-speed（排在今日牌前），今日牌仍在行内、≤520 竖屏仍走 datahud fallback。
    expect(hudSource).toContain('"pd-speed": [q<HTMLElement>("#cookmanual"), q<HTMLElement>("#todaycards"), ...speedEls],');
    expect(cssSource).toContain('html[data-classic-skin="v5"] #phone-dock .todaycards-slot');
    expect(cssSource).toContain('html[data-classic-skin="v5"] #phone-dock .todaycards-trigger');
    expect(cssSource).toContain("min-height: var(--tap-floor, 44px);");
    expect(cssSource).toContain("min-width: var(--tap-floor, 44px);");
  });
});
