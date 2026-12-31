// 批 BV′（解 P518）：面板外壳与分发。
//
// 原来这一个文件 2,439 行，`mountPanels` 一个函数铺到底。现在按七个页签拆到
// `ui/panels/*.ts`，这里只留：外壳模板、元素引用、页签切换、点击分发、每页的重画键。
// 拆法只搬位置、不动任何字符串 —— 七个页签的 outerHTML 在拆分前后逐字节相同（见
// `game/data/evidence/bv-panels-split/snapshots.json`）。

import { capacityGain } from "../sim/bottleneck";
import { crewFacts } from "../sim/crew";
import { scoreOf } from "../sim/dish";
import { manualRead } from "../sim/manual";
import { alignMarks } from "../sim/align";
import { remoteLineCount } from "../ai/lines";
import { type RecipeScore } from "../sim/score";
import { type GameState } from "../sim/state";
import { collectionHtml } from "./panels/collection";
import { contestHtml } from "./panels/contest";
import { dispatchClick } from "./panels/dispatch";
import { ledgerHtml, ledgerMoreShown } from "./panels/ledger";
import { perkHtml } from "./panels/perk";
import { recipeHtml, renderRecipe, type RecipeCtx } from "./panels/recipe";
import { shopHtml } from "./panels/shop";
import { staffHtml } from "./panels/staff";
import { type PanelActions, type PanelTab, type Panels } from "./panels/types";
import { beatHtml, beatPaneKey } from "./panels/beat";
import { type BeatId } from "../data/beat";

const TAB_TITLE: Record<PanelTab, string> = {
  recipe: "配方研发 · 汤 / 粉 / 浇头",
  staff: "员工 · 招募与疲劳",
  shop: "店铺 · 门面与手艺",
  perk: "手艺 · 点数树",
  contest: "全国老友粉大赛",
  collection: "图鉴 · 收集进度",
  ledger: "账本 · 月度与年度结算",
};

const TABS: readonly { id: PanelTab; label: string }[] = [
  { id: "recipe", label: "配方" },
  { id: "staff", label: "员工" },
  { id: "shop", label: "店铺" },
  { id: "perk", label: "手艺" },
  { id: "contest", label: "比赛" },
  { id: "collection", label: "图鉴" },
  { id: "ledger", label: "账本" },
];

export type { PanelActions, PanelTab, Panels };

/**
 * 批 MB55′（解 P1205）：带锚点打开面板时，锚点上沿要落在滚动容器可视区顶下多少。
 */
export const ANCHOR_TOP_PAD = 8;

/** 账本重画时把旧内部滚动位置夹到新内容可滚范围内（批 MB105′ / P1448）。 */
export function ledgerScrollRestoreTop(previousTop: number, nextMax: number): number {
  return Math.min(Math.max(0, previousTop), Math.max(0, nextMax));
}

/**
 * 批 MB111′（P1432 · S0）：roving tabindex 的「按键 → 目标页签下标」（纯函数，可单测）。
 * 横向 tablist 用 ←/→ 循环；Home/End 跳首/尾；Up/Down 作纵向兜底同样循环。
 * 返回 null 表示不是页签组的键，调用方不拦截（Tab 焦点陷阱等照旧走原路）。
 */
export function rovingTabTarget(key: string, current: number, count: number): number | null {
  if (!Number.isInteger(count) || count <= 0) return null;
  if (!Number.isInteger(current) || current < 0 || current >= count) return null;
  switch (key) {
    case "ArrowRight":
    case "ArrowDown":
      return (current + 1) % count;
    case "ArrowLeft":
    case "ArrowUp":
      return (current - 1 + count) % count;
    case "Home":
      return 0;
    case "End":
      return count - 1;
    default:
      return null;
  }
}

/**
 * 批 MB55′（解 P1205）：「滚到锚点」的算术部分（纯函数，可单测）。
 *
 * 参数全是「滚动容器坐标」：`scrollerTop` / `targetTop` 来自 `getBoundingClientRect()`
 * （屏幕 px，带舞台缩放），`scrollTop` / `max` 来自 DOM（未缩放的布局 px）——
 * 所以差值要先 ÷ `scale`（= 容器 rect.width ÷ clientWidth，与 centerTab 同一个坑）。
 * 只给 `scrollTop` 一个目标值，**不做任何滚动行为**（不用 scrollIntoView：
 * 它会连祖先容器一起滚，帧差门 768×1024 抓过整块位移 —— 见 centerTab 的注释）。
 */
export function anchorScrollTop(
  scrollerTop: number,
  targetTop: number,
  scrollTop: number,
  max: number,
  scale: number,
): number {
  const k = scale > 0 ? scale : 1;
  const want = scrollTop + (targetTop - scrollerTop) / k - ANCHOR_TOP_PAD;
  return Math.max(0, Math.min(Math.max(0, max), Math.round(want)));
}

/**
 * 把一枚页签横向居中到它自己的条子里（批 BY′，解 P602）。
 *
 * 手机上七枚页签排到条子外面去，「手艺」正好落在可视区外，点不到。只改
 * `scrollLeft`、不动纵向：`scrollIntoView` 会连带把祖先容器上下滚一下，帧差门
 * 在 768×1024 抓到过整块 pane 位移（顶部 800 px 全变）。条子已经装得下就什么都不做，
 * 桌面端因此零变化。
 */
let mountedWrap: HTMLElement | null = null;
let centerResizeBound = false;
/** 批 MB73′（解 P1297）：标题 MutationObserver 句柄；重挂前先断开旧实例，标题离场时自清 */
let titleObserver: MutationObserver | null = null;

function syncTabOverflow(strip: HTMLElement | null): void {
  if (!strip) return;
  const overflow = strip.scrollWidth > strip.clientWidth + 1;
  if (overflow) strip.setAttribute("data-overflow", "");
  else strip.removeAttribute("data-overflow");
  const moreRight = overflow && strip.scrollLeft + strip.clientWidth < strip.scrollWidth - 1;
  if (moreRight) strip.setAttribute("data-more-right", "");
  else strip.removeAttribute("data-more-right");
}

function bindCenterOnResize(): void {
  if (centerResizeBound || typeof window === "undefined") return;
  centerResizeBound = true;
  let resizeTimer = 0;
  const run = (): void => {
    resizeTimer = 0;
    const w = mountedWrap;
    if (!w || w.hidden) return;
    const active = w.querySelector<HTMLElement>('.modalhd [data-tab2].on');
    if (active) centerTab(active.parentElement, active);
  };
  const schedule = (): void => {
    if (resizeTimer) window.clearTimeout(resizeTimer);
    resizeTimer = window.setTimeout(run, 100);
  };
  window.addEventListener("resize", schedule);
  // 批 MB73′（解 P1295）：软键盘/移动端视觉视口单独变化时 window.resize 不一定来；
  // 与 window.resize 共用同一重算入口（防抖一次，不重复挂两套逻辑）。
  window.visualViewport?.addEventListener("resize", schedule);
}

function centerTab(strip: HTMLElement | null, btn: HTMLElement): void {
  if (!strip) return;
  syncTabOverflow(strip);
  const box = strip.getBoundingClientRect();
  const me = btn.getBoundingClientRect();
  if (!(box.width > 0) || !(me.width > 0)) return;
  // 条子末尾若还有关闭键等**非页签**兄弟，它们也占条子的宽度；
  // 只按 box.right 判会把最后一枚页签推到关闭键底下（横屏 667 实测差 24 px）。
  // 页签本身不是尾巴：MB65′ 390 宽把后面六枚页签都算进 tail，rightLimit 成负数，
  // 当前激活的「配方」被顶到 x=-120，整条被滚过 231 px。
  let tail = 0;
  for (let sib = btn.nextElementSibling; sib; sib = sib.nextElementSibling) {
    if (sib.matches("[data-tab2]")) continue;
    const r = sib.getBoundingClientRect();
    if (r.width > 0) tail += r.width + 6;
  }
  const rightLimit = box.right - tail;
  if (me.left >= box.left && me.right <= rightLimit) return;
  // 单位坑（批 DA′ 修）：舞台整体是 CSS transform 缩放的，`getBoundingClientRect()` 给的是
  // **缩放后**的屏幕 px，而 `scrollLeft` 是**缩放前**的布局 px，两者差一个 scale。
  // 667×375（scale 0.4883）实测：还差 56 屏幕 px，直接 `scrollLeft += 56` 只挪了 56 布局 px
  // ＝ 27 屏幕 px，末枚页签仍旧出界（`by_probe` 报 `账本 457..518 / 条右边界 462`）。
  const k = strip.offsetWidth > 0 && box.width > 0 ? box.width / strip.offsetWidth : 1;
  const scale = k > 0 ? k : 1;
  // 挪最小距离，不强行居中：居中会把已经看得见的那几枚推出去。
  if (me.right > rightLimit) strip.scrollLeft += (me.right - rightLimit + 6) / scale;
  else strip.scrollLeft += (me.left - box.left - 6) / scale;
  syncTabOverflow(strip);
}

export function mountPanels(root: HTMLElement, actions: PanelActions): Panels {
  const wrap = document.createElement("div");
  wrap.className = "modal";
  wrap.hidden = true;
  // 批 MB110′（P1432 · S0）：classic 面板弹层的无障碍语义（只补属性，不改布局）。
  // aria-label 由 syncTitleLabel() 跟着当前页标题同步（见下）。
  wrap.setAttribute("role", "dialog");
  wrap.setAttribute("aria-modal", "true");
  wrap.setAttribute("aria-label", "面板");
  wrap.tabIndex = -1;
  wrap.innerHTML = `
    <div class="modalbox card">
      <div class="modalhd">
        <div class="mtitle" data-mtitle>配方研发</div>
        <div class="mtabs" role="tablist" aria-label="主面板页签">${TABS.map((t) => `<button type="button" role="tab" id="mtab-${t.id}" aria-controls="pane-${t.id}" aria-selected="${t.id === "recipe" ? "true" : "false"}" data-tab2="${t.id}">${t.label}</button>`).join("")}</div>
        <button type="button" class="mclose" data-mclose title="关闭">×</button>
      </div>
      <div class="modalbody">${recipeHtml()}
        <section class="pane" data-pane="staff" id="pane-staff" role="tabpanel" aria-labelledby="mtab-staff" hidden><div data-body="staff"></div></section>
        <section class="pane" data-pane="shop" id="pane-shop" role="tabpanel" aria-labelledby="mtab-shop" hidden><div data-body="shop"></div></section>
        <section class="pane" data-pane="perk" id="pane-perk" role="tabpanel" aria-labelledby="mtab-perk" hidden><div data-body="perk"></div></section>
        <section class="pane" data-pane="contest" id="pane-contest" role="tabpanel" aria-labelledby="mtab-contest" hidden><div data-body="contest"></div></section>
        <section class="pane" data-pane="collection" id="pane-collection" role="tabpanel" aria-labelledby="mtab-collection" hidden><div data-body="collection"></div></section>
        <section class="pane" data-pane="ledger" id="pane-ledger" role="tabpanel" aria-labelledby="mtab-ledger" hidden><div data-body="ledger"></div></section>
      </div>
    </div>`;
  // 批 MB110′（P1432 · S0）：配方页的 section 由 recipe.ts 的 recipeHtml() 产出，旧测试（mb35b E2）
  // 钉着它原样的开标签字面 `<section class="pane" data-pane="recipe">`，所以不动那份模板，
  // 在这里统一补 pane 语义（id 与 aria-controls="pane-recipe" 对应，与另外六个静态 pane 等价）。
  const recipePane = wrap.querySelector<HTMLElement>('[data-pane="recipe"]');
  if (recipePane) {
    recipePane.id = "pane-recipe";
    recipePane.setAttribute("role", "tabpanel");
    recipePane.setAttribute("aria-labelledby", "mtab-recipe");
  }
  // 批 MB111′（P1432 · S0）：roving tabindex —— 初始只有当前激活页签（recipe）在 Tab 序里，
  // 其余六枚 tabindex=-1。按钮开标签字面被 mb110-a11y 单测钉住，所以在这里运行时补。
  wrap.querySelectorAll<HTMLElement>("[data-tab2]").forEach((b) => {
    b.tabIndex = b.dataset.tab2 === "recipe" ? 0 : -1;
  });
  // 批 MB111′（P1432 · S0）：配方子页签（手机版 .rsubs 四枚）运行时补 ARIA 接线，不改 recipe.ts
  // 模板字面（mb79 / mb35b 钉住原样开标签）。桌面模板没有这组节点，循环空转、零副作用。
  wrap.querySelectorAll<HTMLElement>("[data-recipe-sub]").forEach((b) => {
    const sub = b.dataset.recipeSub;
    if (!sub) return;
    b.id = `rsub-${sub}`;
    b.setAttribute("aria-controls", `rsubpane-${sub}`);
  });
  wrap.querySelectorAll<HTMLElement>("[data-rsubpane]").forEach((p) => {
    const sub = p.dataset.rsubpane;
    if (!sub) return;
    p.id = `rsubpane-${sub}`;
    p.setAttribute("aria-labelledby", `rsub-${sub}`);
  });
  root.appendChild(wrap);

  const title = wrap.querySelector("[data-mtitle]") as HTMLElement;
  const syncTitleLabel = (): void => {
    const text = title.textContent ?? "";
    // 批 MB73′（解 P1296）：带专属描述（data-aria-label）时以它为准，不被全文覆盖。
    const desc = title.getAttribute("data-aria-label");
    title.setAttribute("title", text);
    if (desc) title.setAttribute("aria-label", desc);
    else title.setAttribute("aria-label", text);
    // 批 MB110′（P1432 · S0）：弹层自身的可读名称 = 当前页标题（没有就退回「面板」）。
    wrap.setAttribute("aria-label", desc || text || "面板");
    // 批 MB73′（解 P1297）：旧实例被移出文档后在下一拍自清，不再留住 observer。
    if (!title.isConnected) {
      titleObserver?.disconnect();
      titleObserver = null;
    }
  };
  syncTitleLabel();
  // 批 MB73′（解 P1297）：重挂前断开旧实例的观察者；新实例登记到模块级句柄。
  titleObserver?.disconnect();
  titleObserver = null;
  if (typeof window !== "undefined" && typeof window.MutationObserver !== "undefined") {
    const NativeObserver = window.MutationObserver;
    // 包一层只为登记单例句柄；下面这一行仍保持旧测试钉住的接线字面。
    const MutationObserver = class extends NativeObserver {
      constructor(cb: MutationCallback) {
        super(cb);
        titleObserver = this;
      }
    };
    new MutationObserver(syncTitleLabel).observe(title, { childList: true, characterData: true, subtree: true });
  }
  mountedWrap = wrap;
  bindCenterOnResize();
  const tabStrip = wrap.querySelector<HTMLElement>(".modalhd .mtabs");
  if (tabStrip && typeof ResizeObserver !== "undefined") {
    const ro = new ResizeObserver(() => syncTabOverflow(tabStrip));
    ro.observe(tabStrip);
    for (const b of tabStrip.querySelectorAll("button")) ro.observe(b);
  }
  tabStrip?.addEventListener("scroll", () => syncTabOverflow(tabStrip), { passive: true });
  const priceInput = wrap.querySelector("[data-price]") as HTMLInputElement;
  const priceV = wrap.querySelector("[data-pricev]") as HTMLElement;
  const scoreBig = wrap.querySelector("[data-scorebig]") as HTMLElement;
  const gradeEl = wrap.querySelector("[data-grade]") as HTMLElement;
  const subList = wrap.querySelector("[data-sub-list]") as HTMLElement;
  const econ2 = wrap.querySelector("[data-econ2]") as HTMLElement;
  const flavorsEl = wrap.querySelector("[data-flavors]") as HTMLElement;
  const pairsEl = wrap.querySelector("[data-pairs]") as HTMLElement;
  const qualityEl = wrap.querySelector("[data-quality]") as HTMLElement;
  const gradesEl = wrap.querySelector("[data-grades]") as HTMLElement;
  const gradeSumEl = wrap.querySelector("[data-gradesum]") as HTMLElement;
  /** 招牌段（批 BI′）：行由 `signatureRows()` 生成，缓存键是「挂了几块 + 段位 + 钱档」 */
  const sigEl = wrap.querySelector("[data-signature]") as HTMLElement;
  const sigSumEl = wrap.querySelector("[data-sigsum]") as HTMLElement;

  const noodlesEl = wrap.querySelector("[data-noodles]") as HTMLElement;
  const noodleSumEl = wrap.querySelector("[data-noodlesum]") as HTMLElement;
  const mainsEl = wrap.querySelector("[data-mains]") as HTMLElement;
  const basesEl = wrap.querySelector("[data-bases]") as HTMLElement;
  const baseSumEl = wrap.querySelector("[data-basesum]") as HTMLElement;
  const brothEl = wrap.querySelector("[data-broth]") as HTMLElement;
  const deltaEl = wrap.querySelector("[data-basedelta]") as HTMLElement;
  const stepHeldEl = wrap.querySelector("[data-stepheld]") as HTMLElement;

  const mainSumEl = wrap.querySelector("[data-mainsum]") as HTMLElement;
  const menuEl = wrap.querySelector("[data-menu]") as HTMLElement;
  const menuSumEl = wrap.querySelector("[data-menusum]") as HTMLElement;
  const portionsEl = wrap.querySelector("[data-portions]") as HTMLElement;
  const portionSumEl = wrap.querySelector("[data-portionsum]") as HTMLElement;
  const dishNameEl = wrap.querySelector("[data-dishname]") as HTMLElement;
  const dishNoteEl = wrap.querySelector("[data-dishnote]") as HTMLElement;
  /** 品名 + 评语的缓存，避免每帧重写 DOM */

  let current: PanelTab = "recipe";
  let lastReportYear = -1;
  const keys: Partial<Record<PanelTab, string>> = {};
  /**
   * 批 MB35b（P1057）：三拍块住在配方页签里（不是独立页签，见 `.junshi` 的
   * 页签地板实测 —— 第八枚页签会把底栏压到 38.5×44），所以它不在 `keys`
   * 这张按 `PanelTab` 索引的表里，单独一个键。
   */
  let beatKey = "";
  /** 最近一次 render 的入参：切页签时要拿它就地重绘（见 show 里的注释） */
  let lastState: GameState | null = null;
  let lastScore: RecipeScore | null = null;
  /**
   * 批 MB55′（解 P1205）：带锚点打开时，要滚到的锚点名。只在 `open(tab, anchor)` 时设；
   * 等 `renderPane` 把 innerHTML 写完再应用（不靠调用方碰运气 —— main 先 open 再 refresh，
   * renderPane 会重写内容、滚动位置也会复位）。用一次就清掉；切页签（不带锚点）同样清。
   */
  let pendingAnchor: string | null = null;
  /** 粉型卡片单独缓存（配方页里既有滑块又有卡片，不能共用一个 key） */

  /** 九个「只在这一项变了才重画」的缓存键（原来散成十个 let，现在归一处） */
  const caches: RecipeCtx["caches"] = {
    dish: "",
    grade: "",
    sig: "",
    flavor: "",
    quality: "",
    base: "",
    noodle: "",
    main: "",
    menu: "",
    portion: 0,
  };

  /** 分店面板里选中的区县（不存档：纯粹是「我正要在这儿开」的界面状态） */
  let branchPick = "";
  /**
   * 批 MB103′（解 P1446）：当前展开着的手册页 id。
   * `<details>` 的 open 是 DOM 自己的状态；readManual() 改状态会让图鉴页重画
   * innerHTML，新节点若不带 open，刚点开的手册就被收回去。
   * 只记「现在展开的」，不是「读过的」—— 读过的页仍默认收起。
   */
  const openManuals = new Set<string>();

  const recipeCtx: RecipeCtx = {
    wrap,
    priceInput,
    priceV,
    scoreBig,
    gradeEl,
    subList,
    econ2,
    flavorsEl,
    pairsEl,
    qualityEl,
    gradesEl,
    gradeSumEl,
    sigEl,
    sigSumEl,
    noodlesEl,
    noodleSumEl,
    mainsEl,
    mainSumEl: mainSumEl,
    basesEl,
    baseSumEl,
    brothEl,
    deltaEl,
    stepHeldEl,
    menuEl,
    menuSumEl,
    portionsEl,
    portionSumEl,
    dishNameEl,
    dishNoteEl,
    keys,
    caches,
  };

  const show = (tab: PanelTab, anchor?: string): void => {
    current = tab;
    pendingAnchor = anchor ?? null;
    wrap.querySelectorAll<HTMLElement>("[data-pane]").forEach((p) => {
      p.hidden = p.dataset.pane !== tab;
    });
    wrap.querySelectorAll<HTMLElement>("[data-tab2]").forEach((b) => {
      const on = b.dataset.tab2 === tab;
      b.classList.toggle("on", on);
      // 批 MB110′（P1432 · S0）：当前页 aria-selected=true，其余 false（与 .on 同拍同步）。
      b.setAttribute("aria-selected", on ? "true" : "false");
      // 批 MB111′（P1432 · S0）：roving tabindex —— 只有当前页签留在 Tab 序（0），其余 -1。
      // 鼠标点击 / open() / 待办年报自动切页都走 show()，所以这里同步即可覆盖全部入口。
      b.tabIndex = on ? 0 : -1;
      // 批 BY′（解 P602）：条子在手机上会横向溢出（七枚、每枚至少 --tap-min 宽），
      // 第四枚「手艺」原本正好落在可视区外，点不到。只动条子自己的 scrollLeft，
      // 不用 scrollIntoView —— 那个会连带把祖先容器上下滚一下，帧差门在 768×1024
      // 抓到过整块 pane 位移（顶 800 px 全变），而这次改动本来不该动纵向。
      if (on) {
        // 只动条子自己的 scrollLeft，不用 scrollIntoView —— 那个会连带把祖先容器
        // 上下滚一下，帧差门在 768×1024 抓到过整块 pane 位移（顶 800 px 全变），
        // 而这次改动本来不该动纵向。
        // 跑两遍：`show()` 后面还会重建 pane 内容 / 改 hidden，第一遍量到的几何
        // 可能立刻被浏览器按新布局重算（喂探针时实测第一遍的 scrollLeft 没留下来）。
        const strip = b.parentElement;
        centerTab(strip, b);
        if (typeof requestAnimationFrame === "function") requestAnimationFrame(() => centerTab(strip, b));
      }
    });
    title.textContent = TAB_TITLE[tab];
    syncTitleLabel();
    // 试玩 11-21：配方页留下的滚动位置会被店铺接着用，栏目标题（和红标）跑到视野外。
    // 换页签就是「重新看这一页」，滚动位置不该继承。
    const paneEl = wrap.querySelector<HTMLElement>(`[data-pane="${tab}"]`);
    if (paneEl) {
      paneEl.scrollTop = 0;
      paneEl.querySelectorAll<HTMLElement>("[data-body]").forEach((b) => {
        b.scrollTop = 0;
      });
    }
    // 批 MB55′（解 P1205）：真正在滚的是 `.modalbody`（`.pane` 只是它的孩子）。
    // 切页签 / 不带锚点打开一律回顶部（老行为）；带锚点的，等 renderPane 写完再滚
    // （`applyPendingAnchor`）。
    const scrollerEl = wrap.querySelector<HTMLElement>(".modalbody");
    if (scrollerEl) scrollerEl.scrollTop = 0;
    // 切页签必须就地重绘。render() 只由外部 refresh()（每分钟 / 动作 / 底栏打开）驱动，
    // 顶栏切页签不触发 refresh —— 从未渲染过的页签就会是「标题对、正文空」。
    // 试玩报告 I-05 的四个空页签就是这么来的（底栏进入 18208 字符 / 顶栏切入 0 字符）。
    if (lastState && lastScore) {
      delete keys[tab];
      renderPane(lastState, lastScore);
    }
  };

  /**
   * 批 MB110′（P1432 · S0）：弹层焦点管理（不改点击/关闭语义）。
   * - 打开：记住打开前的焦点（触发按钮）→ 焦点进入当前页签；
   * - Tab / Shift+Tab：在弹层内可聚焦元素之间循环（首尾回绕，焦点落在弹层容器上时也接住）；
   * - 关闭（× / Esc 同一条 close 路径）：摘掉监听，把焦点还给触发按钮（失效时退回底栏当前页签）。
   * 文档级 keydown 只在打开期间挂着；有别的可见 .modal（设置/事件/打烊单）时让给它们。
   */
  let returnFocus: HTMLElement | null = null;
  const otherModalOpen = (): boolean => {
    const modals = root.querySelectorAll<HTMLElement>(".modal");
    for (const m of modals) {
      if (m !== wrap && !m.hidden) return true;
    }
    return false;
  };
  const focusablesInPanel = (): HTMLElement[] => {
    // 批 MB111′（P1432 · S4）：挂在 body 的只读画布热区（data-panel-portal）
    // 不在 wrap 内，但属于当前账本弹层的键盘序；焦点陷阱必须把它们与弹层内控件
    // 看成一个循环，否则 Tab 会被强行拉回页签、键盘用户永远到不了账本视图切换。
    const nodes = wrap.querySelectorAll<HTMLElement>(
      'button, a[href], area[href], input, select, textarea, summary, [tabindex]:not([tabindex="-1"])',
    );
    const portals = document.querySelectorAll<HTMLElement>("[data-panel-portal]");
    return [...nodes, ...portals].filter(
      (n) =>
        !(n as HTMLButtonElement).disabled &&
        !n.hasAttribute("disabled") &&
        !n.closest("[hidden]") &&
        // 批 MB111′（P1432 · S0）：roving tabindex 后 tabindex=-1 的页签不在原生 Tab 序里，
    // 焦点陷阱的首/尾也只能算真正可 Tab 到的控件，否则从激活页签 Shift+Tab 会移出弹层。
        n.tabIndex >= 0 &&
        n.getClientRects().length > 0,
    );
  };
  function onPanelKeydown(ev: KeyboardEvent): void {
    if (wrap.hidden || !wrap.isConnected) return;
    if (otherModalOpen()) return;
    if (ev.key === "Escape") {
      // 只关自己，不 stopPropagation：挂在本层之上的 .modal（事件单/打烊单/设置）各自的
      // window 级 Esc 处理照旧能收到这一下（以前面板不吃 Esc，不能把别人的键吞掉）。
      ev.preventDefault();
      close();
      return;
    }
    if (ev.key !== "Tab") return;
    const list = focusablesInPanel();
    if (!list.length) {
      ev.preventDefault();
      wrap.focus({ preventScroll: true });
      return;
    }
    const active = document.activeElement as HTMLElement | null;
    const at = active ? list.indexOf(active) : -1;
    ev.preventDefault();
    if (at < 0) {
      (ev.shiftKey ? list[list.length - 1] : list[0]).focus({ preventScroll: true });
      return;
    }
    const next = list[(at + (ev.shiftKey ? -1 : 1) + list.length) % list.length];
    next.focus({ preventScroll: true });
  }
  const open = (tab: PanelTab, anchor?: string): void => {
    if (wrap.hidden) {
      const ae = document.activeElement;
      if (
        ae instanceof HTMLElement &&
        ae !== document.body &&
        ae !== document.documentElement &&
        !wrap.contains(ae)
      ) {
        returnFocus = ae;
      }
    }
    wrap.hidden = false;
    show(tab, anchor);
    document.removeEventListener("keydown", onPanelKeydown);
    document.addEventListener("keydown", onPanelKeydown);
    const landing = wrap.querySelector<HTMLElement>(`[data-tab2="${tab}"]`);
    (landing ?? wrap).focus({ preventScroll: true });
  };
  const close = (): void => {
    if (wrap.hidden) return;
    wrap.hidden = true;
    document.removeEventListener("keydown", onPanelKeydown);
    const back =
      returnFocus && returnFocus.isConnected && !returnFocus.closest("[hidden]")
        ? returnFocus
        : root.querySelector<HTMLElement>(`[data-tab="${current}"]`);
    returnFocus = null;
    if (back && back.isConnected) back.focus({ preventScroll: true });
  };

  /**
   * 批 MB111′（P1432 · S0）：主 .mtabs 的 roving tabindex 键盘操作（只在焦点落在页签按钮上时生效）。
 * ←/→（含 Up/Down 兜底）循环移动并激活，Home/End 跳首尾；激活走既有 show()（aria-selected / pane 显隐 /
   * roving tabindex 同步）。Tab 键不在这里处理，仍交给 onPanelKeydown 的焦点陷阱。
   */
  const onTabStripKeydown = (ev: KeyboardEvent): void => {
    if (!tabStrip || wrap.hidden || !wrap.isConnected) return;
    if (otherModalOpen()) return;
    if (ev.altKey || ev.ctrlKey || ev.metaKey) return;
    const btns = [...tabStrip.querySelectorAll<HTMLElement>("[data-tab2]")];
    const active = document.activeElement as HTMLElement | null;
    const focused = active?.closest<HTMLElement>("[data-tab2]");
    const at = focused ? btns.indexOf(focused) : -1;
    if (at < 0) return;
    const to = rovingTabTarget(ev.key, at, btns.length);
    if (to === null) return;
    ev.preventDefault();
    const next = btns[to];
    const id = next.dataset.tab2;
    if (!id) return;
    show(id as PanelTab);
    next.focus({ preventScroll: true });
  };
  tabStrip?.addEventListener("keydown", onTabStripKeydown);

  // ---- 一次性绑定 ----
  wrap.addEventListener("click", (e) => {
    const t = e.target as HTMLElement;
    if (t.closest("[data-mclose]")) {
      close();
      return;
    }
    const tabBtn = t.closest<HTMLElement>("[data-tab2]");
    if (tabBtn?.dataset.tab2) {
      show(tabBtn.dataset.tab2 as PanelTab);
      return;
    }
    // 批 MB79′：配方四子页签（调味 / 火候 / 粉型 / 售价）—— 一题一页，只切 hidden 与选中态，不销毁 DOM
    const subBtn = t.closest<HTMLElement>("[data-recipe-sub]");
    if (subBtn?.dataset.recipeSub) {
      showRecipeSub(subBtn.dataset.recipeSub);
      return;
    }
    // 配方页顶部那颗「做这一锅」：点它 = 展开三拍那段并滚过去。
    // 不直接给按钮派活，是因为三段读数（煸 / 炒 / 汤）本来就是同一块 DOM，
    // 收着的时候不该占屏（配方页已经有三十七枚浇头 chip）。
    if (t.closest("[data-beat-open]")) {
      const fold = wrap.querySelector<HTMLDetailsElement>("[data-beatfold]");
      if (fold) {
        fold.open = true;
        if (lastState) renderBeatBlock(lastState);
        // 批 MB70′（解 P1278）：原来这里用 fold.scrollIntoView({ block: "start" }) + first?.focus()。
        // 740×360 实测点开后 hd y 4→−97、#hud y 0→−102；844×390 上 body.scrollTop 0→150、
        // #stage y 0→−150 —— 这两个调用会把**所有**祖先滚动容器一起滚（面板头被顶出视口）。
        // 照 applyPendingAnchor 的手法：只给 .modalbody 的 scrollTop 一个目标值（scale 换算）。
        const scroller = fold.closest<HTMLElement>(".modalbody") ?? wrap.querySelector<HTMLElement>(".modalbody");
        if (scroller) {
          const sr = scroller.getBoundingClientRect();
          const scale = scroller.clientWidth > 0 ? sr.width / scroller.clientWidth : 1;
          const max = scroller.scrollHeight - scroller.clientHeight;
          scroller.scrollTop = anchorScrollTop(
            sr.top,
            fold.getBoundingClientRect().top,
            scroller.scrollTop,
            max,
            scale,
          );
        }
        // 收起-展开这一步不触发 render，滑块焦点留在入口键上没必要 —— 交给 details 自己；
        // focus 必须 preventScroll，否则浏览器又会为了露出焦点把外层容器滚走。
        const first = fold.querySelector<HTMLElement>("[data-beat-step]");
        if (first && typeof first.focus === "function") first.focus({ preventScroll: true });
      }
      return;
    }
    // 批 MB35b（P1057）：三拍那三个键读**滑块当刻**的值 —— 重画会重写 innerHTML，
    // 走 `data-id` 只能带上重画那一刻的读数，滑块拖了就白拖。
    const beatBtn = t.closest<HTMLElement>("[data-beat-step]");
    if (beatBtn?.dataset.beatStep) {
      const id = beatBtn.dataset.beatStep as BeatId;
      const knob = wrap.querySelector<HTMLInputElement>(`[data-beat-input="${id}"]`);
      actions.beatStep(id, Number(knob?.value ?? 0));
      return;
    }
    const act = t.closest<HTMLElement>("[data-act]");
    if (!act) return;
    dispatchClick(act.dataset.act ?? "", act.dataset.id ?? "", actions, {
      pickBranch: (id) => {
        branchPick = id;
      },
      branchPick: () => branchPick,
    });
  });

  wrap.addEventListener(
    "toggle",
    (ev) => {
      const det = ev.target as HTMLElement;
      if (!(det instanceof HTMLDetailsElement) || !det.open) return;
      // 三拍那段是「第一次展开才填」的：面板渲染时它收着，body 是空的
      if (det.hasAttribute("data-beatfold")) {
        if (lastState) renderBeatBlock(lastState);
        return;
      }
      const id = det.getAttribute("data-manual") ?? "";
      if (id === "") return;
      // 批 MB103′（解 P1446）：先记展开/收起，再决定要不要记「读过」。
      // 重画 innerHTML 后 collectionHtml 按这个集合给 <details> 补 open。
      if (det.open) openManuals.add(id);
      else {
        openManuals.delete(id);
        return;
      }
      if (!lastState || manualRead(lastState).includes(id)) return;
      actions.readManual(id);
    },
    true,
  );

  wrap.addEventListener("change", (e) => {
    const el = e.target as HTMLInputElement;
    if (el.dataset.rename) actions.renameDish(Number(el.dataset.rename), el.value);
    else if (el.hasAttribute("data-rename-shop")) actions.renameShop(el.value);
  });

  wrap.addEventListener("input", (e) => {
    const input = e.target as HTMLInputElement;
    if (input.dataset.param) {
      const [group, idx] = input.dataset.param.split(":");
      actions.setParam(group === "noodle" ? "noodle" : "soup", Number(idx), Number(input.value));
    } else if (input.hasAttribute("data-price")) {
      actions.setPrice(Number(input.value));
    }
  });

  const bodyOf = (tab: PanelTab): HTMLElement | null =>
    wrap.querySelector<HTMLElement>(`[data-body="${tab}"]`);

  /**
   * 粉型卡片（P42）：把原来「粉宽 / 粉型」两个滑块换成六种能点的粉。
   *
   * 滑块的问题是玩家在猜数字；粉型是离散选择，每张卡直接说清
   * 「它跟现在的汤配不配（契合度）」「当季还是反季」「还差几位客人解锁」。
   */
  /**
   * 汤底三底（批 Z′）：三张卡，说清「锅里在干什么 / 汤底分 / 料钱 / 还差几位客人」。
   * 只改汤底分与料钱，不改任何乘数 —— 卡上也不写乘数。
   */
  /**
   * 菜单卡上标出「这一款拿什么打底」（批 Z″ 加，批 AA′ 解 P399）。
   * 默认底（骨汤 + 酸笋）也印，只是淡一档 —— 不印的话，「默认底」与「没有打底」在界面上是同一个样子。
   */

  /**
   * 三拍块（P1057）。它挂在配方页签顶部 `<details data-beatfold>` 里，
   * 所以不复用 `keys[current]` 那套按页签的缓存，自己守一个 `beatKey`：
   * 读数、档位、今天做没做都在键里，少一样就停在旧读数（键漏字段的又一次）。
   */
  const renderBeatBlock = (s: GameState): void => {
    const body = wrap.querySelector<HTMLElement>('[data-body="beat"]');
    if (!body) return;
    const key = beatPaneKey(s);
    if (beatKey === key) return;
    beatKey = key;
    body.innerHTML = beatHtml(s);
  };

  /**
   * 批 MB79′：配方子页签切换（只作用于手机版模板的 `[data-recipe-sub]`；桌面版没有这排按钮，调用不到）。
   * - 切 `aria-selected` 与 `.on` 选中态；切 `[data-rsubpane]` 的 `hidden`；
   * - 不动滑杆值（DOM 不销毁，隐藏再显示值原样保留）；
   * - 只改 `.modalbody` 的 scrollTop 回顶（复用 show() 的做法），不用 scrollIntoView。
   */
  const showRecipeSub = (sub: string): void => {
    const subs = wrap.querySelectorAll<HTMLElement>("[data-recipe-sub]");
    if (subs.length === 0) return;
    subs.forEach((b) => {
      const on = b.dataset.recipeSub === sub;
      b.classList.toggle("on", on);
      b.setAttribute("aria-selected", on ? "true" : "false");
    });
    wrap.querySelectorAll<HTMLElement>("[data-rsubpane]").forEach((p) => {
      p.hidden = p.dataset.rsubpane !== sub;
    });
    const scrollerEl = wrap.querySelector<HTMLElement>(".modalbody");
    if (scrollerEl) scrollerEl.scrollTop = 0;
    if (lastState) renderBeatBlock(lastState);
  };

  /**
   * 批 MB55′（解 P1205）：把待决锚点应用成滚动容器的 `scrollTop`（只改这一个数，
   * 不用 scrollIntoView）。`renderPane` 把 innerHTML 写完才调用 —— 早一步量到的几何
   * 会在重写内容之后作废。锚点找不到时静默放弃（pendingAnchor 已清）。
   */
  const applyPendingAnchor = (): void => {
    const name = pendingAnchor;
    if (!name) return;
    pendingAnchor = null;
    const scroller = wrap.querySelector<HTMLElement>(".modalbody");
    const pane = wrap.querySelector<HTMLElement>(`[data-pane="${current}"]`);
    if (!scroller || !pane) return;
    const target = pane.querySelector<HTMLElement>(`[data-anchor="${name}"]`);
    if (!target) return;
    const sr = scroller.getBoundingClientRect();
    const scale = scroller.clientWidth > 0 ? sr.width / scroller.clientWidth : 1;
    const max = scroller.scrollHeight - scroller.clientHeight;
    scroller.scrollTop = anchorScrollTop(
      sr.top,
      target.getBoundingClientRect().top,
      scroller.scrollTop,
      max,
      scale,
    );
  };

  function renderPane(s: GameState, score: RecipeScore): void {
    // 配方页不是「整块 innerHTML 重写」，而是逐块就地更新（滑条要保住焦点与光标）
    if (current === "recipe") {
      renderRecipe(s, score, recipeCtx);
      // 三拍块住在这一页里：收起态是空的，所以每次渲染都填上（收起时看不见，不费帧）
      renderBeatBlock(s);
      return;
    }

    const body = bodyOf(current);
    if (!body) return;

    let html = "";
    let key = "";
    if (current === "staff") {
      // 批 AS′（解 P458）：掌勺那句还带「补一个人多少工钱」与「人手槽还差几位」，
      // 这两样读的是灶位与累计接待量 —— 不进键的话，买灶 / 忙起来之后这一页不重画（第十六次键漏字段）
      key = `${s.staff.roster.map((m) => `${m.uid}:${m.fatigue}:${m.resting}:${m.xp ?? 0}`).join(",")}|${s.staff.candidates.map((c) => `${c.uid}:${c.wage}`).join(",")}|${Math.floor(s.cash / 100)}|${s.staff.lastEvent}|${s.venue.stoves}|${s.totalCustomers}|${crewFacts(s).idle}|${crewFacts(s).cookGain}|${crewFacts(s).growGain}`;
      html = staffHtml(s);
    } else if (current === "shop") {
      // **第十九次「键漏字段」（批 AZ′）**：换区那一段现在读 `energyWords(s)` 与
      // `homeEnergyOf(s)`，两者都按「住进这个区多久」算（`month − districtSince`）。
      // 这两样原来都不在键里 —— 住上几个季度、能量从 1.00 掉到 0.64，面板上的数字
      // 却一直是开局那个（第 11 段评上去之后同样不重画：那句「不再往下掉」永远不出现）。
      key = `${Object.entries(s.venue.upgrades).join(",")}|${Math.floor(s.cash / 100)}|${s.venue.seats}|${s.venue.stoves}|${s.capacity}|${s.venue.expansion}|${s.gradeLevel}|${s.district}|${s.month}|${s.districtSince}|${s.sides.active.join("+")}|${Object.keys(s.sides.sold).length}|${s.tally.comboHits}|${s.venue.seats}|${s.venue.stoves}|${Object.values(s.equipment ?? {}).join("")}|${s.branches.length}|${branchPick}|${s.sides.mealDeal}|${s.sides.drinkTemp}|${(s.streets ?? []).length}|${(s.gear ?? []).length}|${s.style ?? ""}|${(s.styles ?? []).length}|${s.bowl ?? ""}|${(s.bowls ?? []).length}|${s.menu.map((m) => `${m.id}:${m.price}`).join(",")}|${Object.entries(s.venue.fixtures ?? {}).sort((a, b) => a[0].localeCompare(b[0])).map(([k, v]) => `${k}:${v}`).join(",")}|${(s.rivals ?? []).filter((r) => r.closed).length}|${s.retail?.channel ?? ""}|${Object.entries(s.retail?.prices ?? {}).map(([k, v]) => `${k}:${v}`).join(",")}|${Object.values(s.retail?.sold ?? {}).reduce((n, v) => n + v, 0)}|${Object.entries(s.investments ?? {}).map(([k, v]) => `${k}:${v}`).join(",")}|${Object.entries(s.goods ?? {}).map(([k, v]) => `${k}:${v}`).join(",")}|${Math.round(s.favor ?? 0)}|${remoteLineCount()}|${s.reputation ?? 0}|${s.totalCustomers ?? 0}|${capacityGain(s).demandBlocked ? 1 : 0}|${crewFacts(s).idle}|${crewFacts(s).cost}|${crewFacts(s).cookGain}|${crewFacts(s).growGain}|${Object.entries(s.custom ?? {}).map(([k, v]) => `${k}:${v}`).join(",")}|${scoreOf(s).cost}|${(() => { const m = alignMarks(s); return `${m.focus.kind}:${m.focus.sec}:${m.focus.gearId ?? ""}:${m.focus.equipId ?? ""}:${m.gradeHot ? 1 : 0}:${m.slowHot ? 1 : 0}:${m.demoted.length}`; })()}|${Object.keys(s.perks ?? {}).sort().join(",")}|${s.newsEffect ? `${s.newsEffect.day}:${s.newsEffect.topic}:${s.newsEffect.pct}` : ""}`;
      // **第二十一次「键漏字段」（批 MB20′ / P890）**：店面页多了「三件摆在哪」这一层，
      // 玩家点一下「巷口」状态就变了，但 fixtures 不在键里 —— 页面停在旧位置，
      // 看起来像按钮没反应（探针 c_words_follow 就是这么红的）。
      html = shopHtml(s, branchPick);
    } else if (current === "perk") {
      key = `${Object.keys(s.perks ?? {}).sort().join(",")}|${s.gradeLevel}`;
      html = perkHtml(s);
    } else if (current === "contest") {
      key = `${s.month}|${s.contest.lastMonth}|${s.contest.results.length}|${score.total}|${Math.floor(s.cash / 100)}`;
      html = contestHtml(s, score);
    } else if (current === "collection") {
      key = `${s.collection.toppings.length}|${s.collection.customers.length}|${s.collection.grades.length}|${s.collection.provinces.length}|${s.collection.likes.length}|${(s.collection.flavors ?? []).length}|${(s.bowls ?? []).length}|${(s.flow.notes ?? []).length}|${s.news.length}|${(s.rivals ?? []).filter((r) => !r.closed).length}|${s.bowl ?? ""}|${s.gradeLevel}|${s.district}|${(s.branches ?? []).length}|${manualRead(s).length}|${[...openManuals].sort().join(",")}|${s.newsEffect ? `${s.newsEffect.day}:${s.newsEffect.topic}:${s.newsEffect.pct}` : ""}`;
      // 批 MB20′（解 P892）：报上那句乘数每天换一条，`news.length` 一天只长一条 ——
      // 不把 `newsEffect` 放进键，第二天翻收藏页还是昨天那句（第二十一次键漏字段）。
      html = collectionHtml(s, openManuals);
    } else {
      // **第二十次「键漏字段」（批 BE′）**：账本页末尾多了门路那一格（挂着哪几条、
      // 还剩几天、几位空着）。`investments` 与 `gradeLevel` 都不在原键里 ——
      // 不补的话，买完门路再翻账本，那一格永远停在「今天没挂门路」（1 / 3 位）。
      key = `${s.months.length}|${s.years.length}|${s.pendingReport?.year ?? -1}|${s.finished}|${Math.floor(s.cash / 100)}|${Object.entries(s.investments ?? {}).map(([k, v]) => `${k}:${v}`).join(",")}|${s.gradeLevel}|${s.days.length}|${(s.events.log ?? []).map((r) => `${r.day}:${r.title}:${r.result}`).join("~")}|${s.month}:${s.day}|${ledgerMoreShown() ? "all" : "some"}|${s.events?.logDropped ?? 0}|${s.events?.logDroppedFirstDay ?? -1}:${s.events?.logDroppedLastDay ?? -1}:${s.events?.logDroppedLegacy === true ? 1 : 0}` +
        // **又一次「键漏字段」（批 MB40′ / P1107）**：「本月至今」读的是月内累加器
        // （`monthRevenue` / `offBook` 六笔 / `monthWages` / 客数 / 流失），这些每次卖出一碗都在变。
        // 不进键的话，月中翻账本永远停在打开那一刻的数（玩家只会以为这一页是死的）。
        `|${Math.round((s.monthRevenue ?? 0) * 100)}|${Math.round((s.monthWages ?? 0) * 100)}|${s.monthServed ?? 0}|${s.monthLost ?? 0}|${["pack", "retail", "contest", "event", "gift", "branchRevenue"].map((k) => Math.round(((s.offBook as Record<string, number> | undefined)?.[k] ?? 0) * 100)).join(",")}`;
      html = ledgerHtml(s);
    }
    if (keys[current] !== key) {
      // 批 MB105′（P1448）：账本打开时，营业中的每分钟/收银变化会把整块 body 重写；
      // 旧 [data-evlog-scroll] 节点被替换后内部滚动位置会归零，玩家正读“街上听来的”会被弹回顶部。
      // 只有同一账本已经在显示（keys[current] 已存在）时才保留；初次进入/切页签的归零语义不变。
      const ledgerScrollEl =
        current === "ledger" && keys[current] !== undefined
          ? body.querySelector<HTMLElement>("[data-evlog-scroll]")
          : null;
      const ledgerScrollTop = ledgerScrollEl?.scrollTop ?? 0;
      keys[current] = key;
      body.innerHTML = html;
      applyPendingAnchor();
      if (ledgerScrollEl && ledgerScrollTop > 0) {
        const next = body.querySelector<HTMLElement>("[data-evlog-scroll]");
        if (next) {
          const max = Math.max(0, next.scrollHeight - next.clientHeight);
          next.scrollTop = ledgerScrollRestoreTop(ledgerScrollTop, max);
        }
      }
    }
  }

  const render = (s: GameState, score: RecipeScore): void => {
    lastState = s;
    lastScore = score;
    if (s.pendingReport && s.pendingReport.year !== lastReportYear) {
      lastReportYear = s.pendingReport.year;
      open("ledger");
    }
    if (wrap.hidden) return;
    renderPane(s, score);
  };

  return {
    open,
    close,
    isOpen: () => !wrap.hidden,
    render,
  };
}
