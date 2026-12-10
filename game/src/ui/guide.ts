import type { GameState } from "../sim/state";
import { DEFAULT_PRICE } from "../sim/score";
import { scoreOf } from "../sim/dish";

/**
 * 首局引导：5 步，绑在一天三态上（prep 四步 / open 一步）。
 *
 * 设计约束（来自 2026-11-14 玩家实测反馈 m03752 与决策卡「下一批做什么」）：
 * ① 引导必须跟着游戏进程走：准备阶段教「配方→浇头→定价→开门」，
 *    开门之后才教「卖够 20 碗」——原来是 4 步全挂在营业中，玩家一进来
 *    就在流失顾客，教程却在教改配方。
 * ② 必须能自己走：有「下一步」可以跳过当前那条，不用非得把动作做完。
 * ③ 必须能收起来：有「暂时关掉」，关掉后右下角留一个「? 引导」可以再打开；
 *    另有「不用教了」永久关闭。
 * ④ 可整块摘除：删掉 mountGuide 调用即回到无引导状态。
 */

const KEY = "laoyou.guide.v2";

type Action = "recipe" | "topping" | "price" | "open";

interface Step {
  id: string;
  /** 这一步属于哪个阶段；阶段不符就不显示 */
  phase: "prep" | "open";
  title: string;
  body: string;
  /** 玩家做过某类动作即算过 */
  action?: Action;
  /** 状态条件也算过（与 action 并用） */
  done?: (s: GameState) => boolean;
  /** 高亮哪个元素，帮玩家找到点哪里 */
  anchor?: string;
}

const STEPS: Step[] = [
  {
    id: "taste",
    phase: "prep",
    title: "① 先把味道调起来",
    body: "现在还没开门，时间不会走。点左下「配方」，把汤和粉的滑杆往右拨，把这碗调到 70 分以上——味道分决定来多少人、也决定他们肯出多少钱。",
    done: (s) => scoreOf(s).total >= 70,
    anchor: '[data-tab="recipe"]',
  },
  {
    id: "topping",
    phase: "prep",
    title: "② 加两样浇头",
    body: "第一排最左那两个：「酸笋」「豆豉」，各点一下加进这碗。浇头是味道的一部分，也占成本。",
    done: (s) => s.recipe.toppings.length >= 2,
  },
  {
    id: "price",
    phase: "prep",
    title: "③ 改个价试试",
    body: "售价也在「配方」面板里。先用 ¥10 试一天：价太低赚不到工钱，太高街坊看价牌就走。价格随时能改，明天再看。",
    done: (s) => s.price !== DEFAULT_PRICE,
    anchor: '[data-tab="recipe"]',
  },
  {
    id: "open",
    phase: "prep",
    title: "④ 开门营业",
    body: "右上角「● 开门营业」按下去，时间才开始走，客人陆续进店。营业时间 06:00–14:00。",
    action: "open",
    done: (s) => s.phase === "open",
    anchor: "[data-openpill]",
  },
  {
    id: "first20",
    phase: "open",
    title: "⑤ 今天卖够 20 碗",
    body: "客人落座后灶台自己出餐，14:00 自动打烊并报数。卖不动就趁明天开门前回去调味道和价格。",
    done: (s) => s.flow.servedToday >= 20,
  },
];

interface Save {
  done: boolean;
  passed: string[];
  /** 玩家点了「暂时关掉」：保留进度，右下角留恢复入口 */
  hidden: boolean;
}

/* ---------- 批 MB24′（解 P948）：引导卡不许压住营业动作 ----------
 * 病史：`guide.css` 一直把卡片钉在 `right:10px; bottom:96px` —— 横屏 `#right`
 * （候餐 / 热卖 / 营业动作）就在右栏，于是 1440×900 上三枚 `.fzbtn` 的中心点
 * 全落在 `.guide` 上（重叠 30 445 px²），667×375 上第 2、3 枚同样点不到。
 * 竖屏那套 `left/right/top:4px` 倒是没压到东西（重叠 0），所以这次不碰 CSS，
 * 只在运行时**夹位**：把「往哪放」写成纯函数，事件处理只读结果。
 *
 * 为什么不纯用 CSS：`#right` 的高度随队列/热卖状态变，`html:has(...)` 能写死
 * 让位方向，却写不出「这一档到底哪块是空的」；而玩家并不想看到 `#right` 被缩小。
 * 坐标一律用**舞台 px**（与 `#hud` 同坐标系，`transform: scale()` 之外）。
 */

/** 舞台坐标下的矩形（左上角 + 宽高） */
export interface GuideBox {
  x: number;
  y: number;
  w: number;
  h: number;
}

export interface GuidePlaceOpts {
  /** 卡片自身尺寸（舞台 px） */
  guide: { w: number; h: number };
  /** 可用区：视口内去掉四边留白之后的矩形 */
  area: GuideBox;
  /** 不许压住的盒子：`#right` / `#left` / `#cook` / `#float` / `#tray` */
  avoid: GuideBox[];
  /** 首选落点（现在待的位置）；命不中就从这里向外找最近的空位 */
  prefer?: { x: number; y: number };
  /** 与 avoid 的最小间距 */
  gap?: number;
  /** 扫描步长：小一点更贴合，大一点更快 */
  step?: number;
}

export interface GuidePlace {
  x: number;
  y: number;
  w: number;
  h: number;
  /** true = 找到了**完全不重叠**的落点；false = 屏幕实在太挤，返回的是最不坏的那个 */
  ok: boolean;
}

/** 两个盒子是否相交（pad > 0 时要求至少隔开 pad） */
export function guideOverlap(a: GuideBox, b: GuideBox, pad = 0): boolean {
  return a.x < b.x + b.w + pad && a.x + a.w + pad > b.x && a.y < b.y + b.h + pad && a.y + a.h + pad > b.y;
}

/**
 * 在 `area` 里给引导卡找一个不压 `avoid` 的落点。
 *
 * 做法是**网格扫描**而不是「四角试一遍」：`#right` 的高度随游戏状态变，
 * 固定候选角在某一档上必然撞车；扫描对任意布局都成立，代价是几千次矩形比较
 * （1024×768、步长 8 ⇒ 一万出头），一次 paint 一次，可以忽略。
 * 距离用曼哈顿距离，平手时取 x 小的（靠左更远离右栏）。
 */
export function placeGuide(o: GuidePlaceOpts): GuidePlace {
  const gap = o.gap ?? 8;
  const step = Math.max(2, o.step ?? 8);
  const area = o.area;
  const w = Math.max(120, Math.min(o.guide.w, area.w));
  const h = Math.max(60, Math.min(o.guide.h, area.h));
  const prefer = o.prefer ?? { x: area.x + area.w - w, y: area.y + area.h - h };
  const clampX = (v: number): number => Math.max(area.x, Math.min(v, area.x + area.w - w));
  const clampY = (v: number): number => Math.max(area.y, Math.min(v, area.y + area.h - h));

  const boxes = o.avoid.filter((b) => b.w > 0 && b.h > 0);
  const fits = (x: number, y: number): boolean => {
    const r: GuideBox = { x, y, w, h };
    for (const b of boxes) if (guideOverlap(r, b, gap)) return false;
    return true;
  };

  let best: { x: number; y: number; d: number } | null = null;
  let fallback: { x: number; y: number; d: number } | null = null;

  // 首选点自己就空着 ⇒ 原样返回，别为了贴网格把它挪 2px（换阶段时卡片不该抖）
  {
    const px = clampX(prefer.x);
    const py = clampY(prefer.y);
    if (fits(px, py)) return { x: Math.round(px), y: Math.round(py), w, h, ok: true };
  }

  const maxX = area.x + area.w - w;
  const maxY = area.y + area.h - h;
  for (let y = area.y; y <= maxY + 0.01; y += step) {
    for (let x = area.x; x <= maxX + 0.01; x += step) {
      const d = Math.abs(x - prefer.x) + Math.abs(y - prefer.y);
      if (!fallback || d < fallback.d) fallback = { x, y, d };
      if (!fits(x, y)) continue;
      if (!best || d < best.d || (d === best.d && x < best.x)) best = { x, y, d };
    }
  }
  // 网格步长可能跨过右边界：把最后一次扫描补到边缘上
  for (const x of [maxX, area.x]) {
    for (let y = area.y; y <= maxY + 0.01; y += step) {
      const d = Math.abs(x - prefer.x) + Math.abs(y - prefer.y);
      if (!fallback || d < fallback.d) fallback = { x, y, d };
      if (!fits(x, y)) continue;
      if (!best || d < best.d || (d === best.d && x < best.x)) best = { x, y, d };
    }
  }

  if (best) return { x: Math.round(best.x), y: Math.round(best.y), w, h, ok: true };
  // 全都撞：退到「离首选最近」的那个位置，并如实标 ok=false（调用方会缩宽度再试）
  const fb = fallback ?? { x: clampX(prefer.x), y: clampY(prefer.y), d: 0 };
  return { x: Math.round(fb.x), y: Math.round(fb.y), w, h, ok: false };
}


function load(): Save {
  try {
    const raw = localStorage.getItem(KEY) ?? localStorage.getItem("laoyou.guide.v1");
    if (raw) {
      const v = JSON.parse(raw) as Partial<Save>;
      if (typeof v.done === "boolean" && Array.isArray(v.passed)) {
        return { done: v.done, passed: v.passed, hidden: v.hidden === true };
      }
    }
  } catch {
    /* 坏档当新档 */
  }
  return { done: false, passed: [], hidden: false };
}

export interface Guide {
  render(state: GameState): void;
  /** 玩家做了某类动作 */
  notify(action: Action): void;
  /** 永久关掉：以后不再出现 */
  dismiss(): void;
  /** 收起面板（保留进度），右下角出现恢复入口 */
  hide(): void;
  /** 恢复面板 */
  show(): void;
}

export function mountGuide(root: HTMLElement, onFinish?: () => void): Guide {
  const save = load();
  const wrap = document.createElement("div");
  wrap.className = "guide";
  wrap.hidden = true;
  wrap.innerHTML =
    `<div class="ghead"><span class="gtitle"></span><span class="gstep"></span></div>` +
    `<div class="gbody"></div>` +
    `<div class="gfoot">` +
    `<button type="button" class="gbtn ghost" data-guide-hide>先关掉</button>` +
    `<button type="button" class="gbtn ghost" data-guide-skip>不用教了</button>` +
    `<button type="button" class="gbtn main" data-guide-next>下一步 ›</button>` +
    `</div>`;
  root.appendChild(wrap);

  // 收起后的恢复入口：不占地方，只在玩家主动收起来时出现
  const restore = document.createElement("button");
  restore.type = "button";
  restore.className = "guiderestore";
  restore.textContent = "? 引导";
  restore.title = "重新打开新手引导";
  restore.hidden = true;
  root.appendChild(restore);

  const elTitle = wrap.querySelector(".gtitle") as HTMLElement;
  const elBody = wrap.querySelector(".gbody") as HTMLElement;
  const elStep = wrap.querySelector(".gstep") as HTMLElement;
  let marked: HTMLElement | null = null;
  /** 「下一步」需知道当前在哪个阶段，才能决定跳过哪一条 */
  let lastState: GameState | null = null;

  /** 不许被引导卡压住的 HUD 块：右栏动作区、左栏两卡、中央浮卡、托盘 */
  const AVOID_SEL = ["#right", "#left", "#cook", "#float", "#tray"];
  /** 卡片与四边、与 avoid 的留白（舞台 px） */
  const EDGE = 6;
  const GAP = 8;
  let lastPlaced = "";
  /** 补算用的闸 + 「布局稳了几帧」计数（见 relayout 末尾） */
  let settlePending = false;
  let lastSig = "";
  let stableFrames = 0;
  let rafFrames = 0;

  /** 屏幕盒 → 舞台盒（`#hud` 与卡片同一个 `transform`，用 offsetWidth 反推缩放） */
  function toStage(r: DOMRect, hud: DOMRect, k: number): GuideBox {
    return { x: (r.left - hud.left) / k, y: (r.top - hud.top) / k, w: r.width / k, h: r.height / k };
  }

  /**
   * 夹位：把卡片放到不压 `#right`（以及左栏/浮卡/托盘）的空处。
   *
   * 三档宽度递减着试：先保持现有宽度，实在挤不下再缩到 240 / 200 ——
   * 缩宽度会让卡片变高，所以每次都要重新量 `offsetHeight` 再算。
   * 结果写 `data-guide-placed`，探针据此区分「JS 夹位跑过」与「CSS 兜着」。
   */
  function relayout(): void {
    if (wrap.hidden) return;
    const hudEl = root as HTMLElement;
    const hud = hudEl.getBoundingClientRect();
    const k = hud.width > 0 && hudEl.offsetWidth > 0 ? hud.width / hudEl.offsetWidth : 1;
    /* 底栏 `#phone-dock` 是 `position: fixed` 挂在舞台外面（屏幕坐标、z-index 9000），
     * 小横屏上它会盖住舞台底部 —— 主窗实测 667×375 时 `.guide .gbtn` 中心命中
     * `button.pill.live` 就是这条。所以可用区要**先剪掉底栏**，卡片才不会被它吃掉。 */
    const dock = document.querySelector<HTMLElement>("#phone-dock");
    // 注意：`position: fixed` 的元素 `offsetParent` 恒为 null，不能拿它判可见 —— 量宽高
    const dockRect = dock ? dock.getBoundingClientRect() : null;
    const dockTop = dockRect && dockRect.height > 0 ? dockRect.top : Number.POSITIVE_INFINITY;
    const visTop = Math.max(0, hud.top);
    const visBottom = Math.min(hud.bottom, window.innerHeight, dockTop);
    const visLeft = Math.max(0, hud.left);
    const visRight = Math.min(hud.right, window.innerWidth);
    const area: GuideBox = {
      x: (visLeft - hud.left) / k + EDGE,
      y: (visTop - hud.top) / k + EDGE,
      w: Math.max(120, (visRight - visLeft) / k - EDGE * 2),
      h: Math.max(60, (visBottom - visTop) / k - EDGE * 2),
    };
    const avoid: GuideBox[] = [];
    for (const sel of AVOID_SEL) {
      const el = root.querySelector<HTMLElement>(sel);
      if (!el) continue;
      const r = el.getBoundingClientRect();
      if (r.width <= 0 || r.height <= 0) continue;
      avoid.push(toStage(r, hud, k));
    }
    if (dockRect && dockRect.height > 0 && dockRect.top < hud.bottom) {
      avoid.push(toStage(dockRect, hud, k));
    }
    // 布局签名：可用区 + 五块避让 + 底栏，取整后拼串。连续两帧一模一样才算「稳」。
    // 稳之前一律用「贴右下」当首选（位置只由布局决定，可复现）；稳之后改成「现在待的位置」，
    // 免得面板内容一涨卡片就跟着跳。批 MB24′ 踩过：不稳就用当前位置当首选 ⇒ 同一个 1024×768
    // 两次跑分别落在 526,302 与 270,302，探针读数跟着漂。
    const sig = `${Math.round(area.x)},${Math.round(area.y)},${Math.round(area.w)},${Math.round(area.h)}|`
      + avoid.map((b) => [b.x, b.y, b.w, b.h].map((v) => Math.round(v)).join(",")).join(";");
    if (sig === lastSig) stableFrames += 1;
    else {
      lastSig = sig;
      stableFrames = 0;
      rafFrames = 0;
    }
    const settled = stableFrames >= 2;
    const cur = wrap.getBoundingClientRect();
    const curPos = cur.width > 0 ? { x: (cur.left - hud.left) / k, y: (cur.top - hud.top) / k } : null;

    const baseW = Math.max(160, Math.min(wrap.offsetWidth || 300, area.w));
    let placed: GuidePlace | null = null;
    for (const w of [baseW, Math.min(240, baseW), Math.min(200, baseW)]) {
      wrap.style.width = `${Math.round(w)}px`;
      const h = wrap.offsetHeight || 120;
      const prefer = settled && curPos
        ? curPos
        : { x: area.x + area.w - Math.round(w), y: area.y + area.h - h };
      const p = placeGuide({ guide: { w: Math.round(w), h }, area, avoid, prefer, gap: GAP });
      if (!placed) placed = p;
      if (p.ok) {
        placed = p;
        break;
      }
    }
    const psig = `${placed!.x},${placed!.y},${placed!.w},${placed!.h}`;
    const moved = psig !== lastPlaced;
    if (moved) {
      lastPlaced = psig;
      wrap.style.left = `${placed!.x}px`;
      wrap.style.top = `${placed!.y}px`;
      wrap.style.right = "auto";
      wrap.style.bottom = "auto";
    }
    wrap.dataset.guidePlaced = placed!.ok ? "ok" : "tight";
    // 布局没稳（`.tray` 的内容是异步画的、`.fzbtn` 文案也会变）就自己补帧，最多 60 帧；
    // 稳了以后只有「真挪过」才补一帧。两种情况都不会自激。
    const wantRaf = rafFrames < 60 && (!settled || moved);
    if (wantRaf && typeof requestAnimationFrame === "function" && !settlePending) {
      settlePending = true;
      rafFrames += 1;
      requestAnimationFrame(() => {
        settlePending = false;
        relayout();
      });
    }
  }

  if (typeof window !== "undefined") {
    window.addEventListener("resize", () => relayout());
  }

  const persist = (): void => {
    try {
      localStorage.setItem(KEY, JSON.stringify(save));
    } catch {
      /* 存不下不影响玩 */
    }
  };

  const current = (state: GameState): Step | undefined =>
    STEPS.find((s) => !save.passed.includes(s.id) && s.phase === state.phase);

  /** 高亮当前步要点的那个按钮，换步就撤掉上一个 */
  function mark(sel?: string): void {
    if (marked) marked.classList.remove("guide-target");
    marked = null;
    if (!sel) return;
    const el = root.querySelector<HTMLElement>(sel);
    if (el) {
      el.classList.add("guide-target");
      marked = el;
    }
  }

  function finish(): void {
    save.done = true;
    save.hidden = false;
    persist();
    wrap.hidden = true;
    restore.hidden = true;
    mark();
    onFinish?.();
  }

  function paint(state: GameState): void {
    if (save.done) {
      wrap.hidden = true;
      restore.hidden = true;
      return;
    }
    // 状态条件先划掉（玩家直接加了浇头，不必等他再点一次）
    let changed = false;
    for (const s of STEPS) {
      if (save.passed.includes(s.id)) continue;
      if (s.done && s.done(state)) {
        save.passed.push(s.id);
        changed = true;
      }
    }
    if (changed) persist();

    const step = current(state);
    if (!step) {
      // 本阶段没有剩余步：营业中就等打烊，准备阶段说明都做完了
      const left = STEPS.filter((s) => !save.passed.includes(s.id));
      if (left.length === 0) {
        finish();
        return;
      }
      wrap.hidden = true;
      restore.hidden = true;
      mark();
      return;
    }
    // 面板正在显示时，右下角不该再挂一个「? 引导」
    restore.hidden = true;
    wrap.hidden = false;
    if (save.hidden) {
      wrap.hidden = true;
      restore.hidden = false;
      mark();
      return;
    }
    elTitle.textContent = step.title;
    elBody.textContent = step.body;
    const total = STEPS.length;
    elStep.textContent = `${save.passed.length + 1}/${total}`;
    mark(step.anchor);
    // 批 MB24′：内容换了 ⇒ 高度可能变 ⇒ 重新夹一次（同一位置不重复写样式）
    relayout();
  }

  wrap.addEventListener("click", (e) => {
    const t = e.target as HTMLElement;
    if (t.closest("[data-guide-next]")) {
      const step = lastState ? current(lastState) : STEPS.find((s) => !save.passed.includes(s.id));
      if (step) save.passed.push(step.id);
      persist();
      if (lastState) paint(lastState);
      return;
    }
    if (t.closest("[data-guide-hide]")) {
      save.hidden = true;
      persist();
      wrap.hidden = true;
      restore.hidden = false;
      mark();
      return;
    }
    if (t.closest("[data-guide-skip]")) {
      finish();
    }
  });

  restore.addEventListener("click", () => {
    save.hidden = false;
    persist();
    restore.hidden = true;
    if (lastState) paint(lastState);
  });

  return {
    render(state: GameState) {
      lastState = state;
      paint(state);
    },
    notify(action: Action) {
      if (save.done) return;
      const step = lastState ? current(lastState) : STEPS.find((s) => !save.passed.includes(s.id));
      if (step && step.action === action && !save.passed.includes(step.id)) {
        save.passed.push(step.id);
        persist();
        if (lastState) paint(lastState);
      }
    },
    dismiss() {
      finish();
    },
    hide() {
      save.hidden = true;
      persist();
      wrap.hidden = true;
      restore.hidden = false;
      mark();
    },
    show() {
      save.done = false;
      save.hidden = false;
      persist();
      restore.hidden = true;
      if (lastState) paint(lastState);
    },
  };
}

/** 给验收脚本用：当前引导状态快照 */
export function guideState(): Save {
  return load();
}
