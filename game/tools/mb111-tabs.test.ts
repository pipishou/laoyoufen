/**
 * 批 MB111′（P1432 · S0）· 七个主页签 roving tabindex + 方向键/Home/End + 配方 .rsub 子页签 ARIA 接线。
 *
 * 仓库 UI 单测跑在 Node 环境（无 jsdom），所以这里用两层：
 *   1) 纯函数 `rovingTabTarget`（按键 → 目标页签下标）直接行为断言；
 *   2) 源码/样式契约：钉住「初始只有 recipe 在 Tab 序」「show() 同步 tabIndex」
 *      「方向键走 show() 再移焦」「Tab 焦点陷阱/Esc/otherModalOpen 边界原样」
 *      「rsub 四枚只在 mountPanels 运行时补 id/aria-controls，不动 recipe.ts 模板」。
 */
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";
import { describe, expect, it } from "vitest";
import { rovingTabTarget } from "../src/ui/panels";

const HERE = dirname(fileURLToPath(import.meta.url));
const GAME = join(HERE, "..");
const read = (p: string): string => readFileSync(join(GAME, p), "utf8");

const PANELS = read("src/ui/panels.ts");
const RECIPE = read("src/ui/panels/recipe.ts");
const A11Y_CSS = read("src/ui/classic-v5-a11y.css");

/** 去注释（保留换行无关紧要；`//` 只在不跟 `:` 时才算注释，避免误伤 URL 里的 `https://`）。 */
const strip = (s: string): string =>
  s.replace(/\/\*[\s\S]*?\*\//g, "").replace(/(^|[^:])\/\/[^\n]*/g, "$1");

const MOUNT_START = PANELS.indexOf("export function mountPanels");
const SHOW_START = PANELS.indexOf("const show = (", MOUNT_START);
const KEY_START = PANELS.indexOf("const onTabStripKeydown", MOUNT_START);
const KEY_LISTENER = 'tabStrip?.addEventListener("keydown", onTabStripKeydown);';
const KEY_END = PANELS.indexOf(KEY_LISTENER, KEY_START) + KEY_LISTENER.length;

const mount = strip(PANELS.slice(MOUNT_START, SHOW_START));
const showBlock = strip(PANELS.slice(SHOW_START, PANELS.indexOf("const open = ", SHOW_START)));
const keyBlock = strip(PANELS.slice(KEY_START, KEY_END));

const idx = (hay: string, needle: string): number => {
  const at = hay.indexOf(needle);
  expect(at, `missing: ${needle}`).toBeGreaterThanOrEqual(0);
  return at;
};

describe("MB111′ rovingTabTarget 纯函数：方向键 / Home / End", () => {
  it("←/→ 在七枚页签上循环移动", () => {
    expect(rovingTabTarget("ArrowRight", 0, 7)).toBe(1);
    expect(rovingTabTarget("ArrowRight", 6, 7)).toBe(0);
    expect(rovingTabTarget("ArrowLeft", 0, 7)).toBe(6);
    expect(rovingTabTarget("ArrowLeft", 3, 7)).toBe(2);
  });

  it("Home/End 跳到首尾（与当前在哪无关）", () => {
    expect(rovingTabTarget("Home", 3, 7)).toBe(0);
    expect(rovingTabTarget("End", 3, 7)).toBe(6);
    expect(rovingTabTarget("Home", 6, 7)).toBe(0);
    expect(rovingTabTarget("End", 0, 7)).toBe(6);
  });

  it("↑/↓ 作纵向兜底同样循环；其它键返回 null（不拦截）", () => {
    expect(rovingTabTarget("ArrowDown", 2, 7)).toBe(3);
    expect(rovingTabTarget("ArrowUp", 0, 7)).toBe(6);
    for (const k of ["Tab", "Enter", " ", "Escape", "a", "PageDown"]) {
      expect(rovingTabTarget(k, 2, 7)).toBeNull();
    }
  });

  it("非法 count/current 返回 null，不抛错", () => {
    expect(rovingTabTarget("ArrowRight", 0, 0)).toBeNull();
    expect(rovingTabTarget("ArrowRight", 0, -1)).toBeNull();
    expect(rovingTabTarget("ArrowRight", -1, 7)).toBeNull();
    expect(rovingTabTarget("ArrowRight", 7, 7)).toBeNull();
    expect(rovingTabTarget("ArrowRight", 1.5, 7)).toBeNull();
  });
});

describe("MB111′ 主 .mtabs：初始 roving tabindex 与 show() 同步", () => {
  it("初始只让当前激活页签 recipe 留在 Tab 序，其余六枚 tabindex=-1（模板字面不动）", () => {
    const init = idx(mount, 'wrap.querySelectorAll<HTMLElement>("[data-tab2]").forEach((b) => {');
    expect(mount).toContain('b.tabIndex = b.dataset.tab2 === "recipe" ? 0 : -1;');
    // 模板字面仍被 mb110 钉住：按钮开标签里没有 tabindex，role=tab/aria-selected/aria-controls 原样
    expect(PANELS).toContain(
      '<button type="button" role="tab" id="mtab-${t.id}" aria-controls="pane-${t.id}" aria-selected="${t.id === "recipe" ? "true" : "false"}" data-tab2="${t.id}">${t.label}</button>',
    );
    // 运行时补在 wrap.innerHTML 之后、root.appendChild(wrap) 之前
    expect(init).toBeGreaterThan(idx(mount, "wrap.innerHTML = `"));
    expect(init).toBeLessThan(idx(mount, "root.appendChild(wrap);"));
  });

  it("show() 同步 roving：.on → aria-selected → tabIndex 同拍，激活页 0 其余 -1", () => {
    const toggle = idx(showBlock, 'b.classList.toggle("on", on);');
    const sel = idx(showBlock, 'b.setAttribute("aria-selected", on ? "true" : "false");');
    const ti = idx(showBlock, "b.tabIndex = on ? 0 : -1;");
    expect(toggle).toBeLessThan(sel);
    expect(sel).toBeLessThan(ti);
    // 同一个 forEach 里用的 on 就是 data-tab2 === tab
    expect(showBlock).toContain("const on = b.dataset.tab2 === tab;");
    // pane 显隐仍与 tab 对齐（未改）
    expect(showBlock).toContain("p.hidden = p.dataset.pane !== tab;");
  });

  it("鼠标点击 / open() / 待办年报切页都走 show()，roving 随之同步", () => {
    const plain = strip(PANELS);
    // 鼠标点页签
    expect(plain).toContain("show(tabBtn.dataset.tab2 as PanelTab);");
    // open(tab) → show(tab, anchor) 后把焦点落到对应页签
    expect(plain).toContain("show(tab, anchor);");
    expect(plain).toContain('wrap.querySelector<HTMLElement>(`[data-tab2="${tab}"]`)');
    // 待办年报自动切到账本页
    expect(plain).toContain('open("ledger")');
  });
});

describe("MB111′ 方向键/Home/End 处理：走 show() 并移焦，Tab 焦点陷阱不变", () => {
  it("keydown 挂在 .mtabs 上，受 hidden/otherModalOpen/修饰键守卫", () => {
    expect(PANELS).toContain(KEY_LISTENER);
    expect(keyBlock).toContain("if (!tabStrip || wrap.hidden || !wrap.isConnected) return;");
    expect(keyBlock).toContain("if (otherModalOpen()) return;");
    expect(keyBlock).toContain("if (ev.altKey || ev.ctrlKey || ev.metaKey) return;");
  });

  it("只在焦点落在页签按钮上时生效：rovingTabTarget → preventDefault → show() → next.focus()", () => {
    expect(keyBlock).toContain('tabStrip.querySelectorAll<HTMLElement>("[data-tab2]")');
    expect(keyBlock).toContain('active?.closest<HTMLElement>("[data-tab2]")');
    const calc = idx(keyBlock, "rovingTabTarget(ev.key, at, btns.length)");
    const pd = idx(keyBlock, "ev.preventDefault();");
    const sh = idx(keyBlock, "show(id as PanelTab);");
    const fo = idx(keyBlock, "next.focus({ preventScroll: true });");
    expect(calc).toBeLessThan(pd);
    expect(pd).toBeLessThan(sh);
    expect(sh).toBeLessThan(fo);
    // 激活下一枚页签走的是既有 show()（aria-selected / pane 显隐 / tabIndex 全在 show 里同步）
    expect(keyBlock).toContain("const next = btns[to];");
  });

  it("方向键处理器不接管 Tab 键：焦点陷阱/ Esc / otherModalOpen 边界原样保留（MB111 合并 portal 循环）", () => {
    // 方向键处理器里不出现 "Tab" 键分支
    expect(keyBlock).not.toContain('"Tab"');
    const trap = strip(PANELS.slice(idx(PANELS, "function onPanelKeydown"), idx(PANELS, "const open = ")));
    expect(trap).toContain("if (wrap.hidden || !wrap.isConnected) return;");
    expect(trap).toContain("if (otherModalOpen()) return;");
    expect(trap).toContain('if (ev.key === "Escape") {');
    expect(trap).toMatch(/ev\.preventDefault\(\);\s*close\(\);/);
    expect(trap).toContain('if (ev.key !== "Tab") return;');
    // MB111′：画布试点热区挂在 body（data-panel-portal），焦点陷阱改为 wrap + portal 合并列表循环
    expect(trap).toContain("const list = focusablesInPanel();");
    expect(trap).toContain("const at = active ? list.indexOf(active) : -1;");
    expect(trap).toContain("ev.preventDefault();");
    expect(trap).toContain("(ev.shiftKey ? list[list.length - 1] : list[0]).focus({ preventScroll: true });");
    expect(trap).toContain("(at + (ev.shiftKey ? -1 : 1) + list.length) % list.length");
    expect(trap).not.toContain("stopPropagation");
  });

  it("焦点陷阱的可 Tab 列表只算 tabIndex>=0（roving 后六枚 -1 页签不算首尾）", () => {
    const fn = strip(PANELS.slice(idx(PANELS, "const focusablesInPanel"), idx(PANELS, "function onPanelKeydown")));
    expect(fn).toContain('!n.closest("[hidden]") &&');
    expect(fn).toContain("n.tabIndex >= 0 &&");
    expect(fn).toContain("n.getClientRects().length > 0");
    expect(fn.indexOf("n.tabIndex >= 0 &&")).toBeLessThan(fn.indexOf("n.getClientRects().length > 0"));
  });
});

describe("MB111′ aria-selected / aria-controls 与配方 .rsub 子页签运行时接线", () => {
  it("主页签 aria-selected 与 aria-controls 原样：七枚页签 → 七个 pane id", () => {
    const tpl = strip(PANELS.slice(idx(PANELS, '<div class="mtabs" role="tablist"'), idx(PANELS, "const tabStrip = ")));
    expect(tpl).toContain('role="tab" id="mtab-${t.id}" aria-controls="pane-${t.id}" aria-selected="${t.id === "recipe" ? "true" : "false"}"');
    for (const id of ["staff", "shop", "perk", "contest", "collection", "ledger"]) {
      expect(PANELS).toContain(
        `<section class="pane" data-pane="${id}" id="pane-${id}" role="tabpanel" aria-labelledby="mtab-${id}" hidden>`,
      );
    }
    expect(mount).toContain('recipePane.id = "pane-recipe";');
    expect(mount).toContain('recipePane.setAttribute("role", "tabpanel");');
    expect(mount).toContain('recipePane.setAttribute("aria-labelledby", "mtab-recipe");');
  });

  it("rsub 四枚子页签在 mountPanels 运行时补 id/aria-controls，子 panel 补 id/aria-labelledby", () => {
    const subBtn = idx(mount, 'wrap.querySelectorAll<HTMLElement>("[data-recipe-sub]").forEach((b) => {');
    const subPane = idx(mount, 'wrap.querySelectorAll<HTMLElement>("[data-rsubpane]").forEach((p) => {');
    expect(subBtn).toBeGreaterThan(idx(mount, "wrap.innerHTML = `"));
    expect(subBtn).toBeLessThan(idx(mount, "root.appendChild(wrap);"));
    expect(subPane).toBeLessThan(idx(mount, "root.appendChild(wrap);"));
    expect(mount).toContain("b.id = `rsub-${sub}`;");
    expect(mount).toContain("b.setAttribute(\"aria-controls\", `rsubpane-${sub}`);");
    expect(mount).toContain("p.id = `rsubpane-${sub}`;");
    expect(mount).toContain("p.setAttribute(\"aria-labelledby\", `rsub-${sub}`);");
    expect(mount).toContain("const sub = b.dataset.recipeSub;");
    expect(mount).toContain("const sub = p.dataset.rsubpane;");
  });

  it("recipe.ts 模板零改动：四枚 rsub 原样字面、无 id/aria-controls；桌面模板无子页签节点", () => {
    expect(RECIPE).toContain('<button type="button" class="rsub on" role="tab" aria-selected="true" data-recipe-sub="taste">调味</button>');
    expect(RECIPE).toContain('<button type="button" class="rsub" role="tab" aria-selected="false" data-recipe-sub="heat">火候</button>');
    expect(RECIPE).toContain('<button type="button" class="rsub" role="tab" aria-selected="false" data-recipe-sub="flour">粉型</button>');
    expect(RECIPE).toContain('<button type="button" class="rsub" role="tab" aria-selected="false" data-recipe-sub="price">售价</button>');
    for (const sub of ["taste", "heat", "flour", "price"]) {
      expect(RECIPE).toContain(`data-rsubpane="${sub}" role="tabpanel"`);
    }
    // 运行时补的 id/aria-controls 绝不写进 recipe.ts（mb79 钉着原样字面）
    expect(RECIPE).not.toContain('aria-controls="rsubpane-');
    expect(RECIPE).not.toContain('id="rsub-');
    expect(RECIPE).not.toContain('aria-labelledby="rsub-');
    // 桌面模板没有这组节点 → mount 里的两个循环在桌面空转，零副作用
    expect(RECIPE).toContain('aria-label="配方子页"');
    // showRecipeSub 仍同步 aria-selected 与 hidden（点击 / 既有路径未改）
    const sr = strip(PANELS.slice(idx(PANELS, "const showRecipeSub ="), idx(PANELS, "const showRecipeSub =") + 900));
    expect(sr).toContain('b.setAttribute("aria-selected", on ? "true" : "false")');
  });
});

describe("MB111′ classic-v5-a11y.css：只追加焦点样式，不动几何", () => {
  it(".rsubs .rsub:focus-visible 用铜鼓金 outline + 墨圈，作用域仍在 v5 #hud 下", () => {
    expect(A11Y_CSS).toContain('html[data-classic-skin="v5"] #hud .modal .rsubs .rsub:focus-visible {');
    const rule = A11Y_CSS.slice(
      idx(A11Y_CSS, 'html[data-classic-skin="v5"] #hud .modal .rsubs .rsub:focus-visible {'),
      A11Y_CSS.indexOf("}", idx(A11Y_CSS, 'html[data-classic-skin="v5"] #hud .modal .rsubs .rsub:focus-visible {')),
    );
    expect(rule).toContain("outline: 3px solid #f5c84d;");
    expect(rule).toContain("outline-offset: 2px;");
    expect(rule).toContain("box-shadow: 0 0 0 2px #171820;");
    expect(rule).not.toMatch(/\b(width|height|min-width|min-height|max-width|max-height|padding|margin|font-size|gap|display|position)\s*:/);
  });

  it("整份 a11y 样式仍是纯焦点/强调层：无几何属性、全部选择器挂在 v5 #hud 作用域下", () => {
    const css = A11Y_CSS.replace(/\/\*[\s\S]*?\*\//g, "");
    expect(css).not.toMatch(/(^|[;{])\s*(width|min-width|max-width|height|min-height|max-height|padding|margin|font-size|gap|display|position|line-height|letter-spacing)\s*:/m);
    const selectors = css
      .split("}")
      .map((b) => b.split("{")[0].trim())
      .filter((s) => s.length > 0);
    for (const sel of selectors) {
      for (const part of sel.split(",")) {
        expect(part.trim().startsWith('html[data-classic-skin="v5"] #hud'), `unscoped selector: ${part.trim()}`).toBe(true);
      }
    }
  });
});
