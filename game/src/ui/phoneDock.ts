/**
 * 手机专用 HUD 底座（批 BM′，解 P555）。
 *
 * ## 为什么不能只改 CSS
 * `#hud` 整个活在 `#stage`（1024×768）里，跟着 `transform: scale(var(--stage-scale))`
 * 一起缩。375×667 竖屏 scale = 0.3662，想让按钮有 44 **真实**像素就得写
 * `min-height: calc(44px / 0.3662) ≈ 120` 舞台像素 —— 而顶栏只有 52、底栏只有 100，
 * 塞不下。BJ′ 实测那六类（`.spd` 13×10、`.chip` 16×12、`.prefsbtn`/`.audio` 15×16、
 * `.pill` 29×16、`.btn` 34×29）就是这么来的：**不是忘了加内边距，是坐标系算不过来**。
 *
 * ## 所以换坐标系
 * 竖屏手机时，把按钮从 `#stage` 里**搬**到 `document.body` 上的一条底栏
 * （屏幕坐标系，44 就是 44）。竖屏 375×667 舞台只占 281 高、上下各留约 190px 黑边，
 * 底下那块黑边正好放得下三行 44px 的按钮。
 *
 * ## 三条纪律
 * 1. **搬同一个 DOM 节点，不克隆**。`appendChild` 是「移动」，节点上已注册的监听
 *    （onToggleTopping / onOpenTab / onSpeed / openpill / prefs / audio）原样跟着走；
 *    克隆会丢监听，还会造出第二份状态（禁用态、`.on` 高亮、熟练度角标 `b.xl`）
 *    需要同步 —— 这个仓库为「面板缓存键」已经踩过 13 次，不给自己再造一个。
 * 2. **必须可逆**。记下原父节点与原下一个兄弟，退出竖屏时逆序插回原位。
 *    否则在 iPad 上转一次屏，浇头格就永远空了。
 * 3. **只在竖屏开**。横屏 667×375 时舞台占满整个高度（500×375，左右 83px 黑边），
 *    底下没有地方放三行底栏。判定条件与 hud.responsive.css 里的 `@media` 一字不差。
 */

/** 四行里各放什么 —— 顺序就是屏幕上的上下顺序 */
const ROWS = ["pd-status", "pd-speed", "pd-chips", "pd-tabs"] as const;
type RowName = (typeof ROWS)[number];

export interface PhoneDockParts {
  /** 四行：状态行（开门/设置/音乐）、倍速行、浇头行、页签行 */
  rows: Record<RowName, HTMLElement[]>;
}

export interface PhoneDock {
  el: HTMLElement;
  /** 按当前匹配状态重算一次（幂等，重复调不做事） */
  sync(): void;
  /** 拆除：节点插回原位、底栏移除、body 上的类清掉 */
  destroy(): void;
}

const DOCK_ID = "phone-dock";

/**
 * 与 hud.responsive.css 里 `body.has-dock` 的媒体条件必须一字不差。
 * `pointer: coarse` 挡掉桌面浏览器缩窗口；`max-width: 767px` 与 viewport.ts 的
 * phone 断点一致；`orientation: portrait` 挡掉横屏（横屏没地方放）。
 */
const DOCK_QUERY = "(pointer: coarse) and (max-width: 767px) and (orientation: portrait)";

interface Origin {
  node: HTMLElement;
  parent: Node;
  next: Node | null;
}

/**
 * 底栏实际高度写进 `--dock-h`，让 CSS 把舞台往上让。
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

  const groups = ROWS.map((name) => {
    const nodes = parts.rows[name];
    return { name, nodes, origin: remember(nodes) };
  });

  const mq = window.matchMedia(DOCK_QUERY);
  let docked = false;

  const putBack = (): void => {
    // 逆序插回：`next` 是移动前记下的下一个兄弟，正序插会让后面的插到前面去
    for (const g of groups) {
      for (let i = g.origin.length - 1; i >= 0; i -= 1) {
        const o = g.origin[i]!;
        o.parent.insertBefore(o.node, o.next);
      }
    }
  };

  const sync = (): void => {
    const want = mq.matches;
    if (want === docked) return;
    docked = want;
    if (want) {
      for (const g of groups) {
        for (const node of g.nodes) rows[g.name].appendChild(node);
      }
      document.body.appendChild(dock);
      document.body.classList.add("has-dock");
      // 先挂上去再量：挂在 body 上才有布局，量到的才是真实高度
      setDockHeight(dock.getBoundingClientRect().height);
    } else {
      putBack();
      dock.remove();
      document.body.classList.remove("has-dock");
      setDockHeight(0);
    }
  };

  /**
   * 底栏高度会随内容变：`[data-openpill]` 那行在「● 营业中 · 06:04（还剩 42 分）」
   * 时比「● 开门营业」长出十几个字，整条底栏也跟着长高（实测 222 → 234）。
   * 只量一次会让舞台在营业中途被压住脚，所以盯它自己的尺寸。
   */
  let ro: ResizeObserver | null = null;
  if (typeof ResizeObserver === "function") {
    ro = new ResizeObserver(() => {
      if (docked) setDockHeight(dock.getBoundingClientRect().height);
    });
    ro.observe(dock);
  }

  sync();
  // Safari 14 之前只有 addListener；两个都挂上，重复触发由 sync 的幂等挡掉
  if (typeof mq.addEventListener === "function") mq.addEventListener("change", sync);
  else (mq as MediaQueryList & { addListener?: (f: () => void) => void }).addListener?.(sync);

  return {
    el: dock,
    sync,
    destroy: () => {
      ro?.disconnect();
      if (docked) putBack();
      dock.remove();
      docked = false;
      document.body.classList.remove("has-dock");
      setDockHeight(0);
    },
  };
}
