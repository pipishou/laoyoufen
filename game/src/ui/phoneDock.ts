/**
 * 手机 / 平板专用 HUD 底座（批 BM′ 建，批 BP′ 扩成三形态 + 两行条 + 可收起）。
 *
 * ## 为什么不能只改 CSS
 * `#hud` 整个活在 `#stage`（1024×768）里，跟着 `transform: scale(var(--stage-scale))`
 * 一起缩。375×667 竖屏 scale = 0.3662，想让按钮有 44 **真实**像素就得写
 * `min-height: calc(44px / 0.3662) ≈ 120` 舞台像素 —— 而顶栏只有 52、底栏只有 100，
 * 塞不下。BJ′ 实测那六类（`.spd` 13×10、`.chip` 16×12、`.prefsbtn`/`.audio` 15×16、
 * `.pill` 29×16、`.btn` 34×29）就是这么来的：**不是忘了加内边距，是坐标系算不过来**。
 *
 * ## 所以换坐标系
 * 把按钮从 `#stage` 里**搬**到 `document.body` 上的一条底栏（屏幕坐标系，44 就是 44），
 * 退出这个形态时再搬回原位。
 *
 * ## 三种形态（批 BP′ 从一种扩到三种）
 * `dockModeFor()` 是唯一判据，`hud.responsive.css` 里两段 `@media` 必须与它一致：
 *
 * | 形态 | 条件 | 布局 | 为什么 |
 * | --- | --- | --- | --- |
 * | `docked` | `pointer: coarse` 且竖屏 且宽 ≤ 1279 | 四行竖排 | 舞台上下都是黑边，底栏从下面那块里吃（手机 + 平板） |
 * | `strip` | 粗指针 且横屏 且高 ≤ 500 且宽 ≤ 1023 | **两行**（页签并进状态行） | 横屏没有纵向黑边，只能从舞台高度里让出一条；两行是为了少让 |
 * | `off` | 其余 | 无底栏 | 桌面；平板横屏（舞台已占满整高，让不出条） |
 *
 * - **P565**（横屏手机 667×375）：原来这六类只有 10–16px —— 舞台占满整高（500×375），
 *   底下没地方。现在走 `strip`，让出约 110px，舞台等比缩到约 344×258，
 *   **按钮第一次点得着**（44 屏幕像素），代价是画面小了。这是这一批唯一诚实的换法：
 *   不给纵向空间就没有 44px，除非把按钮叠在画面上。
 * - **P566**（平板竖屏 768×1024）：原来 `modeOf()` 把 ≥768 判成 tablet、而 BM′ 的底栏
 *   上限是 767px，于是 iPad 既没有底栏、舞台里 44 舞台像素又只剩 33 屏幕像素。
 *   现在 `docked` 上限提到 1279，平板竖屏走同一条路。放得下：舞台 576 高 + 底栏 234
 *   = 810 < 1024。
 * - **P567**（底栏可收起）：`[data-dock-toggle]` 一按，只留状态行（约 59px）。
 *   这个按钮由本模块自己造 —— 它在 `#stage` 里没有原位置，也就没有「搬回去」的问题。
 *
 * ## 四条纪律
 * 1. **搬同一个 DOM 节点，不克隆**。`appendChild` 是「移动」，节点上已注册的监听
 *    （onToggleTopping / onOpenTab / onSpeed / openpill / prefs / audio）原样跟着走；
 *    克隆会丢监听，还会造出第二份状态（禁用态、`.on` 高亮、熟练度角标 `b.xl`）
 *    需要同步 —— 这个仓库为「面板缓存键」已经踩过 13 次，不给自己再造一个。
 * 2. **必须可逆**。记下原父节点与原下一个兄弟，退出时逆序插回原位。
 *    否则在 iPad 上转一次屏，浇头格就永远空了。
 * 3. **形态切换也走「先还回去再搬过来」**。`docked` ↔ `strip` 之间节点要换行，
 *    但 `origin` 永远是最初那一份 —— 这样回位不依赖上一次搬成什么样。
 * 4. **底栏高度一变就要叫 viewport 重算**。BM′ 时舞台是宽度受限的（375 竖屏宽度先撞墙），
 *    底栏多高都不改 scale；`strip` 不一样：高度才是瓶颈，`--dock-h` 一变 `fitScale()`
 *    的结果就变 —— 而 `viewport.ts` 的 `apply()` 只在 resize 时跑，所以这里量完高度
 *    要 `dispatchEvent(new Event("resize"))` 主动叫一次（它看到 scale 变了才会重算）。
 */

/** 四行容器 —— 顺序就是竖屏时屏幕上的上下顺序 */
const ROWS = ["pd-status", "pd-speed", "pd-chips", "pd-tabs"] as const;
type RowName = (typeof ROWS)[number];

/** 竖屏底栏的宽度上限。`viewport.ts` 的 tablet 断点从 768 起，这里盖住 phone + tablet。 */
export const DOCK_PORTRAIT_MAX_W = 1279;
/** 横屏条的高度上限：375 / 390 / 414 / 428 / 430 这些手机横屏都在里面，平板 768 不在。 */
export const DOCK_LANDSCAPE_MAX_H = 500;
/** 横屏条的宽度上限：926（iPhone 14 Pro Max 横屏）在内，1024（平板横屏）在外。 */
export const DOCK_LANDSCAPE_MAX_W = 1023;

export type DockMode = "off" | "docked" | "strip";

/**
 * 唯一判据。抽成纯函数是为了能写单测 —— 断点散在两个文件（这里 + CSS）里，
 * 先把这里钉死，CSS 那侧由 `bp_probe.py` 在边界视口（1279 / 1280、1024×768）实测。
 *
 * **批 BR′ 起，手机竖屏不再走 `docked`**（P577）：那块舞台换成了 576×1024 的
 * 竖版（`viewport.ts` 的 `stageKindFor()`，判据一模一样是「竖屏且宽 < 768」），
 * 375 宽下 scale 0.651，44 屏幕像素 = 68 舞台像素，舞台自己的顶栏/底栏就装得下 ——
 * 把按钮搬到 body 上这个临时办法在手机上退休了。
 *
 * 平板竖屏（768–1279）仍然要搬：那一档缩的还是 1024×768 横版舞台，
 * scale 0.75 时 44 舞台像素只剩 33 屏幕像素。
 */
export function dockModeFor(v: { coarse: boolean; vw: number; vh: number }): DockMode {
  if (!v.coarse) return "off";
  if (v.vh >= v.vw) {
    if (v.vw < 768) return "off"; // 手机竖屏 → 竖版舞台，舞台内自带底栏
    return v.vw <= DOCK_PORTRAIT_MAX_W ? "docked" : "off";
  }
  if (v.vh <= DOCK_LANDSCAPE_MAX_H && v.vw <= DOCK_LANDSCAPE_MAX_W) return "strip";
  return "off";
}

/**
 * 每种形态里，四组按钮各去哪一行。
 *
 * `strip` 把页签并进状态行、把浇头并进倍速行，于是只剩**两行**
 * （第 1 行：收起 + 开门 + 设置 + 音乐 + 六个页签 = 十枚 44，667 宽里 476+间距放得下；
 *   第 2 行：四档倍速 + 21 个浇头，整行横滚）。
 * 两行 = 103px；四行 = 234px。省下的 131px 全给舞台 —— 横屏是**高度受限**的，
 * 每一像素都从画面里扣。空的 `pd-chips` / `pd-tabs` 行由 CSS 的 `.pd-row:empty` 收掉。
 */
const LAYOUT: Record<Exclude<DockMode, "off">, Record<RowName, RowName>> = {
  docked: {
    "pd-status": "pd-status",
    "pd-speed": "pd-speed",
    "pd-chips": "pd-chips",
    "pd-tabs": "pd-tabs",
  },
  strip: {
    "pd-status": "pd-status",
    "pd-speed": "pd-speed",
    // 浇头并进倍速那一行（整行横滚）
    "pd-chips": "pd-speed",
    // 页签并进状态行（排在「收起」后面）
    "pd-tabs": "pd-status",
  },
};

export interface PhoneDockParts {
  /** 四组：状态（开门/设置/音乐）、倍速、浇头、页签 */
  rows: Record<RowName, HTMLElement[]>;
}

export interface PhoneDock {
  el: HTMLElement;
  /** 按当前匹配状态重算一次（幂等，重复调不做事） */
  sync(): void;
  /** 收起 / 展开（P567）。返回收起后的状态。 */
  setCollapsed(next: boolean): boolean;
  /** 当前是否收起 */
  isCollapsed(): boolean;
  /** 当前形态（`off` 表示按钮都在舞台里） */
  mode(): DockMode;
  /** 拆除：节点插回原位、底栏移除、body 上的类清掉 */
  destroy(): void;
}

const DOCK_ID = "phone-dock";

/**
 * 收起状态的存储键（解 P579）。
 * 存的是「玩家自己的偏好」，不是存档数据 —— 所以走 `localStorage` 而不是 `save.ts`：
 * 它不该进四种子基线，也不该被「读档」覆盖。键名带作品前缀，避免同域共存时撞名。
 */
const COLLAPSED_KEY = "laoyoufen:dock-collapsed";

/**
 * 第一次进游戏、又是 `strip` 形态、视口还矮的时候，底栏**默认收起**（批 MB24′ / P962）。
 *
 * 为什么要有默认值：667×375 上底栏展开占 118 高（占视口 31%），而它收起来只剩状态行。
 * 玩家想看操作栏，按一下那个 ▾ 就行（收起态有文案提示「操作栏已收起」）。
 * 阈值 420 是「两行底栏放得下、舞台还剩得下动作区」的分界：375 / 390 都 < 420，
 * 667 高（竖屏）不是 strip 形态，走不到这里。
 */
function autoCollapsedFor(mode: string, vh: number): boolean {
  return mode === "strip" && vh < 420;
}

/**
 * 读偏好。`localStorage` 在隐私模式/被禁时会抛，读不到就当没设置过。
 *
 * 批 MB24′（解 P962）：返回值多了第三种 —— **`null` = 从没设过**。
 * 原来「明确展开」与「没设过」都是 `false`，于是「小横屏默认收起」这个默认值
 * 永远没机会生效（玩家一按展开就被记成 `false`，与没设过无法区分）。
 * 现在展开写 `"0"`、收起写 `"1"`、没设过读成 `null`，默认值只在 `null` 时参与。
 */
function readCollapsed(): boolean | null {
  try {
    const raw = window.localStorage.getItem(COLLAPSED_KEY);
    if (raw === "1") return true;
    if (raw === "0") return false;
    return null;
  } catch {
    return null;
  }
}

/** 写偏好。写失败无所谓（下次进游戏回到默认），不要把异常抛给调用方。 */
function writeCollapsed(on: boolean): void {
  try {
    window.localStorage.setItem(COLLAPSED_KEY, on ? "1" : "0");
  } catch {
    /* 隐私模式下写不进去，忽略 */
  }
}

/**
 * 收起/展开的图标（解 P580）。
 * 原来写的是 `▾` / `▴` 两个字符 —— 它们落在字体回退链的哪个字体上不可控，
 * 实测在部分安卓 WebView 里被渲染成方块，而且与 `.btn .ico` 那套 20×20 线性图标
 * 完全不是一个语汇。这里改成同规格的行内 SVG，收起时用 CSS 转 180°，
 * 只换一个 class，不换 DOM。
 */
const CHEVRON_SVG =
  '<svg class="pd-ico" viewBox="0 0 24 24" width="20" height="20" aria-hidden="true" ' +
  'fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" ' +
  'stroke-linejoin="round"><path d="M6 9.5l6 6 6-6"/></svg>';

interface Origin {
  node: HTMLElement;
  parent: Node;
  next: Node | null;
}

/**
 * 底栏实际高度写进 `--dock-h`，让 CSS 把舞台让开。
 *
 * 为什么必须让：竖屏 375×667 时舞台高 281、上下各留约 193px，而底栏四行要 222–234px
 * （「● 营业中 · 06:04（还剩 N 分）」这行比「● 开门营业」长，高度会随状态变）。
 * 只把底栏贴在 `bottom: 0` 而不动舞台，实测**压住舞台底部 6px** ——
 * 那 6px 正好是 `#bottombar` 里「存档 / 接续码」那两行字的下缘。
 * 有了这个变量，CSS 用 `padding-bottom` 把舞台的居中区域抬起来（见 hud.responsive.css），
 * 舞台不用改 transform，也就不会和 `body.hint-rotate` 那条位移打架。
 */
function setDockHeight(px: number): void {
  document.documentElement.style.setProperty("--dock-h", `${Math.round(px)}px`);
}

function remember(nodes: HTMLElement[]): Origin[] {
  return nodes.map((node) => ({
    node,
    parent: node.parentNode as Node,
    next: node.nextSibling,
  }));
}

export function mountPhoneDock(parts: PhoneDockParts): PhoneDock {
  // 热重载 / 二次 mountHud：先清掉旧的，避免两条底栏叠在一起
  document.getElementById(DOCK_ID)?.remove();

  const dock = document.createElement("div");
  dock.id = DOCK_ID;
  dock.setAttribute("role", "toolbar");
  dock.setAttribute("aria-label", "手机操作栏");

  const rows = {} as Record<RowName, HTMLElement>;
  for (const name of ROWS) {
    const row = document.createElement("div");
    row.className = `pd-row ${name}`;
    rows[name] = row;
    dock.appendChild(row);
  }

  // 收起按钮（P567）。它由本模块自己造 —— 在 `#stage` 里没有原位置，
  // 也就不需要「搬回去」；底栏整块 remove 时它跟着消失。
  const toggle = document.createElement("button");
  toggle.type = "button";
  toggle.className = "pd-toggle";
  toggle.dataset.dockToggle = "";
  toggle.setAttribute("aria-expanded", "true");
  toggle.innerHTML = CHEVRON_SVG;

  // 收起态的唯一线索（批 MB24′ / P962）：只剩一个箭头图标时，玩家不知道「这里还能展开」。
  // 它跟着状态行一起留在底栏里，展开时由 CSS 的 `body.dock-collapsed` 规则藏起来。
  const collapsedNote = document.createElement("span");
  collapsedNote.className = "pd-collapsed-note";
  collapsedNote.textContent = "操作栏已收起";

  const groups = ROWS.map((name) => {
    const nodes = parts.rows[name];
    return { name, nodes, origin: remember(nodes) };
  });

  const mqCoarse = window.matchMedia("(pointer: coarse)");
  let current: DockMode = "off";
  /** `null` = 玩家没表过态，此时才让 `autoCollapsedFor` 决定 */
  const stored = readCollapsed();
  let collapsed = stored === true;

  const putBack = (): void => {
    // 逆序插回：`next` 是移动前记下的下一个兄弟，正序插会让后面的插到前面去
    for (const g of groups) {
      for (let i = g.origin.length - 1; i >= 0; i -= 1) {
        const o = g.origin[i]!;
        o.parent.insertBefore(o.node, o.next);
      }
    }
  };

  /** 按形态把四组按钮摆进对应的行。只碰本模块自己造的四个 `.pd-row` 容器。 */
  const place = (mode: Exclude<DockMode, "off">): void => {
    const map = LAYOUT[mode];
    for (const name of ROWS) rows[name].replaceChildren();
    // 收起按钮永远在状态行最前（收起之后它是唯一还看得见的那一行里的东西）
    rows["pd-status"].appendChild(toggle);
    rows["pd-status"].appendChild(collapsedNote);
    for (const g of groups) {
      const target = rows[map[g.name]];
      for (const node of g.nodes) target.appendChild(node);
    }
  };

  /**
   * 量高度 → 写 `--dock-h` → 叫 viewport 重算 scale。
   * 第三步在 `strip` 形态是必须的：横屏舞台是高度受限的，底栏一变高，
   * 舞台该跟着变小（否则会被 `padding-bottom` 挤出去、只能看见一半）。
   * 竖屏时它无害：375 宽先撞墙，scale 不变，`viewport.ts` 的 key 里有 scale，
   * 值不变就直接 return。
   */
  const measure = (): void => {
    setDockHeight(dock.getBoundingClientRect().height);
    window.dispatchEvent(new Event("resize"));
  };

  const applyCollapsed = (): void => {
    const on = collapsed && current !== "off";
    document.body.classList.toggle("dock-collapsed", on);
    toggle.classList.toggle("is-collapsed", collapsed);
    toggle.setAttribute("aria-expanded", collapsed ? "false" : "true");
    toggle.setAttribute(
      "aria-label",
      collapsed ? "展开操作栏（现在是收起状态）" : "收起操作栏",
    );
    if (current !== "off") measure();
  };

  const sync = (): void => {
    const mode = dockModeFor({
      coarse: mqCoarse.matches,
      vw: window.innerWidth,
      vh: window.innerHeight,
    });
    if (mode === current) return;
    // 没表过态时，形态/视口决定默认值（批 MB24′ / P962）
    if (stored === null) collapsed = autoCollapsedFor(mode, window.innerHeight);
    // 先放回原位再换形态：docked ↔ strip 之间节点要换行，
    // 但 origin 永远是最初那一份，回位不依赖上一次搬成什么样。
    if (current !== "off") putBack();
    current = mode;
    if (mode === "off") {
      dock.remove();
      document.body.classList.remove("has-dock", "dock-collapsed");
      setDockHeight(0);
      window.dispatchEvent(new Event("resize"));
      return;
    }
    place(mode);
    // 形态写给 CSS 看：hud.responsive.css 的规则全部挂在 `#phone-dock[data-mode="…"]` 上，
    // 断点只在这里一处（dockModeFor），CSS 不再硬抄 767/1023 那些数字 ——
    // BM′ 那条「两边必须一字不差」的坑就是两份断点迟早会漂。
    dock.dataset.mode = mode;
    document.body.appendChild(dock);
    document.body.classList.add("has-dock");
    document.body.classList.toggle("dock-collapsed", collapsed);
    // 先挂上去再量：挂在 body 上才有布局，量到的才是真实高度
    measure();
  };

  /**
   * 底栏高度会随内容变：`[data-openpill]` 那行在「● 营业中 · 06:04（还剩 42 分）」
   * 时比「● 开门营业」长出十几个字，整条底栏也跟着长高（实测 222 → 234）。
   * 只量一次会让舞台在营业中途被压住脚，所以盯它自己的尺寸。
   */
  let ro: ResizeObserver | null = null;
  if (typeof ResizeObserver === "function") {
    ro = new ResizeObserver(() => {
      if (current !== "off") measure();
    });
    ro.observe(dock);
  }

  sync();
  // 初次进入就把 aria / is-collapsed 画上：sync 只切 body 的类（批 MB24′ / P962）
  applyCollapsed();
  // Safari 14 之前只有 addListener；两个都挂上，重复触发由 sync 的幂等挡掉
  if (typeof mqCoarse.addEventListener === "function") mqCoarse.addEventListener("change", sync);
  else
    (mqCoarse as MediaQueryList & { addListener?: (f: () => void) => void }).addListener?.(sync);
  // 形态还取决于视口宽高（CSS 的 @media 用的是布局视口，与 innerWidth/innerHeight 同源）
  window.addEventListener("resize", sync);
  window.addEventListener("orientationchange", sync);

  toggle.addEventListener("click", () => {
    collapsed = !collapsed;
    writeCollapsed(collapsed);
    applyCollapsed();
  });

  return {
    el: dock,
    sync,
    setCollapsed: (next: boolean) => {
      collapsed = next;
      writeCollapsed(collapsed);
      applyCollapsed();
      return collapsed;
    },
    isCollapsed: () => collapsed,
    mode: () => current,
    destroy: () => {
      ro?.disconnect();
      if (current !== "off") putBack();
      dock.remove();
      current = "off";
      document.body.classList.remove("has-dock", "dock-collapsed");
      setDockHeight(0);
      window.removeEventListener("resize", sync);
      window.removeEventListener("orientationchange", sync);
    },
  };
}
