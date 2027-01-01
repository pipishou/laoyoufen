/**
 * 批 MB110′（P1432 · S0）· 经典 V5 无障碍收口单测。
 *
 * 仓库的 UI 单测一律是源码/样式断言（Node 环境，无 jsdom/happy-dom）；这里钉住四件事：
 *   ① 七个主 tab 的 role="tab"、aria-selected（当前页 true 其余 false）、aria-controls 指向 pane id，
 *      页签容器 role="tablist"（desktop 由 panels.ts 模板补，mobile 的 tablist 在 panels.ts 同一模板里）；
 *   ② classic 弹层 div.modal：role="dialog" + aria-modal="true" + aria-label（跟随当前页标题）+ tabindex="-1"，
 *      打开时焦点进入弹层、Tab/Shift+Tab 在弹层内循环、Esc 与 × 走同一条 close 路径且把焦点还给触发按钮；
 *   ③ 桌面 recipe 改名输入 data-rename 的可见焦点环（只 outline/box-shadow/border-color，不改几何）；
 *   ④ classic-v5-a11y.css 在 index.html 里排最后加载，规则全部挂在 html[data-classic-skin="v5"] 下。
 *
 * 未做边界（如实记录，见 runs/W0-mb110/a11y-notes.md）：28 个 desktop <44px 按钮的几何不改，避免破 topbar/帧差。
 */
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";

import { describe, expect, it } from "vitest";

const HERE = dirname(fileURLToPath(import.meta.url));
const GAME = join(HERE, "..");
const UI = join(GAME, "src", "ui");

function readText(rel: string): string {
  return readFileSync(join(GAME, rel), "utf8").replace(/\r\n/g, "\n");
}

function stripComments(src: string): string {
  return src.replace(/\/\*[\s\S]*?\*\//g, "").replace(/(^|[^:])\/\/[^\n]*/g, "$1");
}

/** 取从 `needle` 起、花括号配对到闭合的那一段源码 */
function blockOf(src: string, needle: string): string {
  const at = src.indexOf(needle);
  if (at < 0) return "";
  let depth = 0;
  for (let k = src.indexOf("{", at); k < src.length; k += 1) {
    if (src[k] === "{") depth += 1;
    else if (src[k] === "}") {
      depth -= 1;
      if (depth === 0) return src.slice(at, k + 1);
    }
  }
  return "";
}

const PANELS_RAW = readText("src/ui/panels.ts");
const PANELS = stripComments(PANELS_RAW);
const RECIPE = stripComments(readText("src/ui/panels/recipe.ts"));
const A11Y_CSS = stripComments(readText("src/ui/classic-v5-a11y.css"));
const INDEX_HTML = readText("index.html");

const TABS = ["recipe", "staff", "shop", "perk", "contest", "collection", "ledger"] as const;

describe("① 七个主页签：role=tab + aria-selected + aria-controls + tablist", () => {
  const mount = blockOf(PANELS, "export function mountPanels");

  it("页签容器 .mtabs 带 role=tablist（desktop/mobile 共用同一模板）", () => {
    expect(mount).toContain('<div class="mtabs" role="tablist" aria-label="主面板页签">');
  });

  it("每个页签按钮都带 role=tab、稳定 id、aria-controls 指向 pane-<id>，并保留 data-tab2 选择器", () => {
    expect(mount).toContain(
      '<button type="button" role="tab" id="mtab-${t.id}" aria-controls="pane-${t.id}" aria-selected="${t.id === "recipe" ? "true" : "false"}" data-tab2="${t.id}">',
    );
    // 旧的 data-tab2 钩子（点击/高亮/中心滚动）必须原样保留
    expect(mount).toContain("data-tab2=\"${t.id}\"");
    expect(mount).toContain('wrap.querySelectorAll<HTMLElement>("[data-tab2]")');
  });

  it("初始模板：配方页 aria-selected=true，其余六页 false", () => {
    const expr = 't.id === "recipe" ? "true" : "false"';
    expect(mount).toContain(`aria-selected="\${${expr}}"`);
    // 默认页签列表第一项就是 recipe，且 TABS 恰好七项
    // 注：panels.ts 顶部注释里有会让朴素 stripComments 误吞的片段，TABS 表在 PANELS_RAW 上核对
    expect(PANELS_RAW).toMatch(/\{\s*id:\s*"recipe",\s*label:\s*"[^"]+"\s*\}/);
    expect(PANELS_RAW.match(/\{ id: "(recipe|staff|shop|perk|contest|collection|ledger)", label: "/g)?.length).toBe(7);
    for (const id of TABS) {
      expect(PANELS_RAW).toContain(`id: "${id}"`);
    }
  });

  it("show() 切换页签时同步 aria-selected（与 .on 同一处、同一拍）", () => {
    const show = blockOf(PANELS, "const show = (tab: PanelTab");
    expect(show).not.toBe("");
    const toggle = show.indexOf('b.classList.toggle("on", on);');
    const aria = show.indexOf('b.setAttribute("aria-selected", on ? "true" : "false");');
    expect(toggle).toBeGreaterThanOrEqual(0);
    expect(aria).toBeGreaterThan(toggle);
    expect(show).toContain("const on = b.dataset.tab2 === tab;");
  });

  it("六个 JS 渲染页的 pane 带稳定 id + role=tabpanel + aria-labelledby，旧 class/data-pane 选择器不变", () => {
    for (const id of ["staff", "shop", "perk", "contest", "collection", "ledger"]) {
      expect(mount).toContain(
        `<section class="pane" data-pane="${id}" id="pane-${id}" role="tabpanel" aria-labelledby="mtab-${id}" hidden>`,
      );
    }
    // aria-controls 拼出的 id 与上面静态 id 一一对应
    expect(mount).toContain('aria-controls="pane-${t.id}"');
  });

  it("配方页 pane 在 panels.ts 里补 id=pane-recipe + role=tabpanel + aria-labelledby（recipe.ts 模板字面不动，保旧测试）", () => {
    // recipe.ts 仍保留 mb35b E2 钉住的原样开标签（desktop / mobile 两处）
    const hits = RECIPE.match(/<section class="pane" data-pane="recipe">/g);
    expect(hits?.length).toBe(2);
    // mountPanels 在 innerHTML 之后、appendChild 之前统一补语义
    expect(mount).toContain("const recipePane = wrap.querySelector<HTMLElement>('[data-pane=\"recipe\"]');");
    expect(mount).toContain('recipePane.id = "pane-recipe";');
    expect(mount).toContain('recipePane.setAttribute("role", "tabpanel");');
    expect(mount).toContain('recipePane.setAttribute("aria-labelledby", "mtab-recipe");');
    expect(mount.indexOf('recipePane.id = "pane-recipe";')).toBeGreaterThan(mount.indexOf("wrap.innerHTML = `"));
    expect(mount.indexOf('recipePane.id = "pane-recipe";')).toBeLessThan(mount.indexOf("root.appendChild(wrap);"));
  });
});

describe("② classic 弹层 div.modal：dialog 语义 + 焦点进入/循环/归还", () => {
  const mount = blockOf(PANELS, "export function mountPanels");

  it("modal 容器补 role=dialog、aria-modal=true、初始 aria-label、tabindex=-1", () => {
    expect(mount).toContain('wrap.setAttribute("role", "dialog");');
    expect(mount).toContain('wrap.setAttribute("aria-modal", "true");');
    expect(mount).toContain('wrap.setAttribute("aria-label", "面板");');
    expect(mount).toContain("wrap.tabIndex = -1;");
    // 这些属性都在 appendChild 之前设好，且 wrap.hidden=true 的原行为不变
    expect(mount.indexOf('wrap.setAttribute("role", "dialog");')).toBeLessThan(mount.indexOf("root.appendChild(wrap);"));
    expect(mount).toContain("wrap.hidden = true;");
  });

  it("aria-label 跟随当前页标题（优先 data-aria-label 描述，空则退回「面板」），不覆盖既有 title/aria-label 逻辑", () => {
    const sync = blockOf(PANELS, "const syncTitleLabel");
    expect(sync).toContain("const desc = title.getAttribute(\"data-aria-label\");");
    expect(sync).toContain('wrap.setAttribute("aria-label", desc || text || "面板");');
    expect(sync.indexOf('wrap.setAttribute("aria-label", desc || text || "面板");')).toBeGreaterThan(
      sync.indexOf("title.setAttribute(\"title\", text);"),
    );
  });

  it("open()：记住触发前的焦点，打开后把焦点落到当前页签（没有就落到弹层容器），并挂上文档级键盘监听", () => {
    const open = blockOf(PANELS, "const open = (tab: PanelTab");
    expect(open).not.toBe("");
    expect(open).toContain("returnFocus = ae;");
    expect(open).toContain("if (wrap.hidden) {");
    expect(open).toContain("ae !== document.body &&");
    expect(open).toContain("ae !== document.documentElement &&");
    expect(open).toContain("!wrap.contains(ae)");
    expect(open).toContain("const landing = wrap.querySelector<HTMLElement>(`[data-tab2=\"${tab}\"]`);");
    expect(open).toContain("(landing ?? wrap).focus({ preventScroll: true });");
    expect(open).toContain('document.addEventListener("keydown", onPanelKeydown);');
    expect(open).toContain("wrap.hidden = false;");
    expect(open).toContain("show(tab, anchor);");
  });

  it("close()：原隐藏语义不变，摘监听并把焦点还给触发按钮（失效时退回底栏当前页签）", () => {
    const close = blockOf(PANELS, "const close = (): void =>");
    expect(close).not.toBe("");
    expect(close).toContain("if (wrap.hidden) return;");
    expect(close).toContain("wrap.hidden = true;");
    expect(close).toContain('document.removeEventListener("keydown", onPanelKeydown);');
    expect(close).toContain("returnFocus && returnFocus.isConnected && !returnFocus.closest(\"[hidden]\")");
    expect(close).toContain('root.querySelector<HTMLElement>(`[data-tab="${current}"]`)');
    expect(close).toContain("back.focus({ preventScroll: true });");
    // × 关闭仍走 close()；页签点击仍走 show()
    expect(PANELS).toContain('if (t.closest("[data-mclose]")) {\n      close();');
    expect(PANELS).toContain("show(tabBtn.dataset.tab2 as PanelTab);");
  });

  it("键盘处理：只在弹层打开且没有别的 .modal 叠在上面时生效；Esc 走 close()；Tab/Shift+Tab 首尾回绕", () => {
    const keys = blockOf(PANELS, "function onPanelKeydown");
    expect(keys).not.toBe("");
    expect(keys).toContain("if (wrap.hidden || !wrap.isConnected) return;");
    expect(keys).toContain("if (otherModalOpen()) return;");
    expect(keys).toContain('if (ev.key === "Escape")');
    expect(keys).toContain("ev.preventDefault();");
    // 不吞事件：其它 .modal（事件单/打烊单/设置）的 window 级 Esc 处理保持原样能收到
    expect(keys).not.toContain("stopPropagation");
    expect(keys).toContain("close();");
    expect(keys).toContain('if (ev.key !== "Tab") return;');
    // MB111′：焦点序是 wrap 内可聚焦控件 + body 上的 [data-panel-portal] 画布热区；
    // 全部手工循环（焦点不在列表里时 Shift+Tab 落尾、Tab 落首；在列表里则前后取模）。
    expect(keys).toContain("const at = active ? list.indexOf(active) : -1;");
    expect(keys).toContain("ev.preventDefault();");
    expect(keys).toContain("(ev.shiftKey ? list[list.length - 1] : list[0]).focus({ preventScroll: true });");
    expect(keys).toContain("const next = list[(at + (ev.shiftKey ? -1 : 1) + list.length) % list.length];");
    expect(keys).toContain("next.focus({ preventScroll: true });");
    // 一个可聚焦元素都没有时，焦点钉回弹层容器
    expect(keys).toContain("wrap.focus({ preventScroll: true });");
  });

  it("可聚焦候选只算弹层内可见、未禁用的控件（含容器 [tabindex=-1] 除外）", () => {
    const fn = blockOf(PANELS, "const focusablesInPanel");
    expect(fn).not.toBe("");
    // MB110′ 修复：SVG <use href="#…"> 不是可聚焦节点，通用 [href] 会把图标 use 当成 Tab 终点。
    expect(fn).toContain("button, a[href], area[href], input, select, textarea, summary, [tabindex]:not([tabindex=\"-1\"])");
    expect(fn).not.toContain("button, [href], input");
    expect(fn).toContain('!n.closest("[hidden]")');
    expect(fn).toContain("n.getClientRects().length > 0");
    const guard = blockOf(PANELS, "const otherModalOpen");
    expect(guard).toContain('root.querySelectorAll<HTMLElement>(".modal")');
    expect(guard).toContain("if (m !== wrap && !m.hidden) return true;");
  });
});

describe("③ 桌面 recipe 改名输入：可见焦点环（只画圈，不改布局尺寸）", () => {
  it("data-rename 输入仍在 recipe.ts 的 .dcard .drename 标签里", () => {
    expect(RECIPE).toContain('<label class="drename"');
    expect(RECIPE).toContain('data-rename="${v.item.id}"');
  });

  it("a11y CSS 给 .pane[data-pane=recipe] .dcard .drename input 的 :focus / :focus-visible 画金环 + 墨影", () => {
    const rule = blockOf(A11Y_CSS, 'html[data-classic-skin="v5"] #hud .modal .pane[data-pane="recipe"] .dcard .drename input:focus,');
    expect(rule).not.toBe("");
    expect(rule).toContain('html[data-classic-skin="v5"] #hud .modal .pane[data-pane="recipe"] .dcard .drename input:focus-visible');
    expect(rule).toContain("outline: 3px solid #e8b54d;");
    expect(rule).toContain("outline-offset: 2px;");
    expect(rule).toContain("box-shadow: 0 0 0 2px #171820;");
    expect(rule).toContain("border-color: #171820;");
  });

  it("a11y CSS 整体不改几何：不出现 width/height/padding/margin/font-size/gap/display/position", () => {
    expect(A11Y_CSS).not.toMatch(
      /(^|[;{])\s*(width|min-width|max-width|height|min-height|max-height|padding|margin|font-size|gap|display|position|line-height|letter-spacing)\s*:/m,
    );
    // 也不碰 28 个 desktop 小按钮的尺寸：不出现 min-height/min-width/tap-min 之类
    expect(A11Y_CSS).not.toMatch(/tap-min|min-height|min-width|height\s*:/);
    // 焦点环靠 outline/box-shadow 实现（不占布局）
    expect(A11Y_CSS).toContain(":focus-visible");
    expect(A11Y_CSS).toContain("outline: 3px solid #f5c84d;");
  });

  it("a11y CSS 规则全部挂在 html[data-classic-skin=v5] 下（非 classic 皮肤零影响）", () => {
    const selectors: string[] = [];
    const re = /([^{}]+)\{[^{}]*\}/g;
    let m: RegExpExecArray | null;
    while ((m = re.exec(A11Y_CSS)) !== null) {
      for (const sel of m[1].split(",")) {
        const s = sel.trim();
        if (s) selectors.push(s);
      }
    }
    expect(selectors.length).toBeGreaterThanOrEqual(4);
    for (const s of selectors) {
      expect(s.startsWith('html[data-classic-skin="v5"] #hud'), `未限定 classic v5 的选择器：${s}`).toBe(true);
    }
  });

  it("弹层容器本身 focus 时不画整圈大框（只 outline:none）", () => {
    const rule = blockOf(A11Y_CSS, 'html[data-classic-skin="v5"] #hud .modal:focus {');
    expect(rule).not.toBe("");
    expect(rule).toContain("outline: none;");
  });
});

describe("④ index.html：classic-v5-a11y.css 排最后加载", () => {
  it("stylesheets 链接存在且在 classic-v5-cookmanual.css 之后", () => {
    const tag = '<link rel="stylesheet" href="./src/ui/classic-v5-a11y.css">';
    const at = INDEX_HTML.indexOf(tag);
    const manual = INDEX_HTML.indexOf('<link rel="stylesheet" href="./src/ui/classic-v5-cookmanual.css">');
    const residual = INDEX_HTML.indexOf('<link rel="stylesheet" href="./src/ui/classic-v5-residual.css">');
    expect(at).toBeGreaterThan(manual);
    expect(at).toBeGreaterThan(residual);
  });

  it("排在 pixelfit/cookmanual 等所有 classic 层之后；MB113′ 起由 polish 收尾（a11y 倒数第二）", () => {
    const links = [...INDEX_HTML.matchAll(/<link\b[^>]*rel="stylesheet"[^>]*>/g)];
    expect(links.length).toBeGreaterThanOrEqual(15);
    const last = links[links.length - 1][0];
    const prev = links[links.length - 2][0];
    expect(last).toBe('<link rel="stylesheet" href="./src/ui/classic-v5-polish.css">');
    expect(prev).toBe('<link rel="stylesheet" href="./src/ui/classic-v5-a11y.css">');
  });
});
