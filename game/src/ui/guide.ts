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

/* ── 空位评分（批 MB26′，解 P978）─────────────────────────────────────────
 * 上一批的评分只有「到首选的曼哈顿距离」一项：谁离首选近就选谁。
 * 后果是卡片总是**贴着最近的那块面板的内沿**（1440×900 实测 x=198，离左栏 14 舞台 px），
 * 屏幕上明明还有大片空地，卡片却像被挤在缝里。
 *
 * 这一版把「竖直」与「水平」彻底拆开，各自只用一件事实决定：
 *   · 竖直 = **扫描顺序**：从上沿往下扫，第一个放得下的行就是它（同分取先扫到的）。
 *     竖直一旦进分，分数就会奖励「钻到某块下面那条缝」——`#float` 的高度随内容变
 *     （169.7 / 227.4 两版差 58 舞台 px），落点就跟着上下蹦 88–184 px（实测）。
 *   · 水平 = 三层加权（`W_SLACK` 比另两项大两个数量级 ⇒ 真的分级，不是三个平级数）：
 *       1. 留白：同**一行**上最近的避让块还隔多远（封顶 `SLACK_CAP`）；
 *          只算同一行 —— 全宽顶栏 `0,0,1024,52` 会把每个 x 的余量都压成负数，
 *          中置的 `.tray`（200..828）会让「越靠右越负」，两者都不是卡片该关心的。
 *       2. 重心：卡片水平中心到可用区中心的距离，越正越好。
 *       3. 就近：到首选 x 的距离，只在前两项打平时说话（防同一布局里左右乱跳）。
 *
 * 判别力（探针 `d_score_flips`）：把 `W_CENTER`、`W_SLACK` 注回 0，落点回到
 * 「贴 prefer 那条竖带」的老位置 —— 也就是 x=198 而不是实测的 254。
 */
const SLACK_CAP = 24;
const W_SLACK = 100;
const W_CENTER = 1;
const W_DIST = 0.02;

/** 两个轴对齐矩形的 L∞ 分离距离（负数 = 真的叠上了）。`gap` 视为额外的让位。 */
export function boxClearance(a: GuideBox, b: GuideBox): number {
  const sepX = Math.max(b.x - (a.x + a.w), a.x - (b.x + b.w));
  const sepY = Math.max(b.y - (a.y + a.h), a.y - (b.y + b.h));
  return Math.max(sepX, sepY);
}

/** 只看**水平**的分离距离：留白分只评「左右两侧给别人留了多少」，不评上下。
 *  上下不进分（见上方注释）—— 竖直方向跟着避让块的高度走会把卡片推到「`#float` 底下那条缝」，
 *  而 `#float` 的高度随内容变（169.7 / 227.4），实测落点上下蹦 88–184 舞台 px。 */
export function boxClearanceX(a: GuideBox, b: GuideBox): number {
  return Math.max(b.x - (a.x + a.w), a.x - (b.x + b.w));
}

/** 空位分：**越小越好**（`placeGuide` 取最小）。见上方三层的说明。 */
export function guideScore(
  p: { x: number; y: number; w: number; h: number },
  area: GuideBox,
  avoid: GuideBox[],
  prefer: { x: number; y: number },
): number {
  let slack = SLACK_CAP;
  for (const b of avoid) {
    if (b.w <= 0 || b.h <= 0) continue;
    /* 只算**同一行**上的块：卡片在 `y` 处，竖直错开的块本来就不挡这一行。
     * 这一条同时挡掉两个坑：全宽顶栏（`0,0,1024,52`）会把每个 x 的余量都压成负数，
     * 中置的 `.tray`（200..828）会让 x 越靠右越「-」，两者都不是卡片该关心的。 */
    if (!(p.y < b.y + b.h && p.y + p.h > b.y)) continue;
    const c = boxClearanceX(p, b);
    if (c < slack) slack = c;
  }
  const centerPen = Math.abs(p.x + p.w / 2 - (area.x + area.w / 2));
  /* 竖直不进分：进去过（L∞ 版），实测后果是卡片专挑「`#float` 底下」那条缝
   * —— `#float` 高 169.7 / 227.4 两版差 58 舞台 px，落点就跟着上下蹦 88–184 px。
   * 竖直位置改由扫描顺序决定：从上沿往下扫，第一行放得下就是它（同分取先扫到的）。 */
  const dist = Math.abs(p.x - prefer.x);
  return (SLACK_CAP - slack) * W_SLACK + centerPen * W_CENTER + dist * W_DIST;
}

/**
 * 在 `area` 里给引导卡找一个不压 `avoid` 的落点。
 *
 * 做法是**网格扫描**而不是「四角试一遍」：`#right` 的高度随游戏状态变，
 * 固定候选角在某一档上必然撞车；扫描对任意布局都成立，代价是几千次矩形比较
 * （1024×768、步长 8 ⇒ 一万出头），一次 paint 一次，可以忽略。
 * 落点用 `guideScore()` 打分（留白 → 重心 → 就近三层），平手时取 x 小的（靠左更远离右栏）。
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
      const d0 = Math.abs(x - prefer.x) + Math.abs(y - prefer.y);
      const d = guideScore({ x, y, w, h }, area, boxes, prefer);
      if (!fallback || d0 < fallback.d) fallback = { x, y, d: d0 };
      if (!fits(x, y)) continue;
      if (!best || y < best.y || (y === best.y && (d < best.d || (d === best.d && x < best.x)))) {
        best = { x, y, d };
      }
    }
  }
  // 网格步长可能跨过右边界：把最后一次扫描补到边缘上
  for (const x of [maxX, area.x]) {
    for (let y = area.y; y <= maxY + 0.01; y += step) {
      const d0 = Math.abs(x - prefer.x) + Math.abs(y - prefer.y);
      const d = guideScore({ x, y, w, h }, area, boxes, prefer);
      if (!fallback || d0 < fallback.d) fallback = { x, y, d: d0 };
      if (!fits(x, y)) continue;
      if (!best || y < best.y || (y === best.y && (d < best.d || (d === best.d && x < best.x)))) {
        best = { x, y, d };
      }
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

  /** 不许被引导卡压住的 HUD 块：右栏动作区、左栏两卡、中央浮卡、托盘。
   *  批 MB25′（解 P964）：这只是**兜底名单** —— 真正要躲谁由 `avoidTargets()` 现查 DOM，
   *  新加一个浮层不必再回来改这张表。留着的意义有两个：
   *  ① `document.querySelector` 在这些块上永远可用（DOM 扫描要求 `position` 非 static，
   *     而它们将来若改成 static 布局，扫描就看不见了）；
   *  ② 单测可以在没有布局的环境里钉住「这五块一定要让」。 */
  const AVOID_SEL = ["#right", "#left", "#cook", "#float", "#tray"];
  /** 自动发现的门槛：小于 400 舞台 px² 的浮层（徽标、箭头、提示点）不值得为它挪整张卡 */
  const AVOID_MIN_AREA = 400;
  /** 盖住可用区 80% 以上的层视为「背景」（面板蒙层/整屏 modal）：卡片本来就压在它上面，
   *  让它参与避让只会把卡片挤出屏幕。批 MB25′ 实测：面板打开时 `.modal` 是 inset:0。 */
  const AVOID_COVER_SKIP = 0.8;
  /** 卡片与四边、与 avoid 的留白（舞台 px） */
  const EDGE = 6;
  const GAP = 8;
  let lastPlaced = "";
  /** 夹过一次位没有：没有时不许拿「现在的位置」当首选（那位置是 CSS 默认的右下，压着 `#right`） */
  let placedOnce = false;
  /** 补算用的闸 + 「布局稳了几帧」计数（见 relayout 末尾） */
  let settlePending = false;
  let lastSig = "";
  let stableFrames = 0;
  let rafFrames = 0;
  /** 自动发现的浮层（P964）：每 250 ms 最多重扫一次，别在每次 paint 里 getComputedStyle */
  let discovered: HTMLElement[] = [];
  let discoveredAt = 0;
  /** 落位后的一次性复查：`paint()` 只认事件，内容长齐后不会再触发重排 */
  let recheckTimer: ReturnType<typeof setTimeout> | null = null;
  /** 观察器句柄：新发现的浮层要补观察（P965） */
  let resizeObs: ResizeObserver | null = null;
  /** 结构观察器：事件弹窗、落场卡片是运行时插进 `#hud` 的（P964） */
  let mutationObs: MutationObserver | null = null;

  /** 屏幕盒 → 舞台盒（`#hud` 与卡片同一个 `transform`，用 offsetWidth 反推缩放） */
  function toStage(r: DOMRect, hud: DOMRect, k: number): GuideBox {
    return { x: (r.left - hud.left) / k, y: (r.top - hud.top) / k, w: r.width / k, h: r.height / k };
  }

  /**
   * 要躲的块：兜底名单 + 现查 DOM（P964）。
   *
   * 扫描规则（题目给的口径）：`#hud` 里 `position` 非 static、可见、面积 ≥ 400 舞台 px²。
   * 三条排除：卡片自己与祖先（`el === wrap` / `wrap.contains(el)` / `el.contains(wrap)`）、
   * 盖住可用区 80% 以上的整屏层（面板蒙层，卡片本来就压在它上面）。
   * 结果按 `x,y,w,h` 排序 —— 顺序稳定，布局签名才不会被 DOM 顺序变化抖到。
   */
  function avoidTargets(k: number, area: GuideBox, now: number): HTMLElement[] {
    const out: HTMLElement[] = [];
    const seen = new Set<HTMLElement>();
    const add = (el: HTMLElement | null): void => {
      if (!el || seen.has(el) || el === wrap || wrap.contains(el) || el.contains(wrap)) return;
      seen.add(el);
      out.push(el);
    };
    for (const sel of AVOID_SEL) add(root.querySelector<HTMLElement>(sel));
    if (now - discoveredAt > 250) {
      discoveredAt = now;
      const found: HTMLElement[] = [];
      for (const el of Array.from(root.querySelectorAll<HTMLElement>("*"))) {
        if (el === wrap || wrap.contains(el) || el.contains(wrap)) continue;
        /* 提示条（`#toasts`）是「闯进来的临时层」：几秒就消失、位置也随队列变。
         * 让它参与避让，卡片会跟着提示一跳一跳（批 MB25′ 实测 667×375 上提示条正压着卡片正文）。
         * 提示条本来就压在卡片上面（它 z-index 更高），挪卡片也躲不开它。 */
        if (el.closest("#toasts")) continue;
        const cs = getComputedStyle(el);
        if (cs.position === "static" || cs.display === "none" || cs.visibility === "hidden") continue;
        /* 「画得出东西」才算块：`#toasts` 这种纯容器（无底色、无边框、无阴影）占着中间一大片，
         * 把它算进避让会把卡片挤成一根竖条（批 MB25′ 实测 667×375 宽度从 300 缩到 200 舞台 px）。 */
        const bg = cs.backgroundColor;
        const painted = (bg !== "" && bg !== "transparent" && bg !== "rgba(0, 0, 0, 0)")
          || parseFloat(cs.borderTopWidth) > 0
          || parseFloat(cs.borderLeftWidth) > 0
          || (cs.boxShadow !== "" && cs.boxShadow !== "none");
        if (!painted) continue;
        const r = el.getBoundingClientRect();
        const w = r.width / k;
        const h = r.height / k;
        if (w <= 0 || h <= 0 || w * h < AVOID_MIN_AREA) continue;
        if (w * h >= area.w * area.h * AVOID_COVER_SKIP) continue;
        found.push(el);
      }
      discovered = found;
      if (resizeObs) for (const el of found) resizeObs.observe(el);
    }
    for (const el of discovered) add(el);
    const rank = (el: HTMLElement): number[] => {
      const r = el.getBoundingClientRect();
      return [Math.round(r.left), Math.round(r.top), Math.round(r.width), Math.round(r.height)];
    };
    out.sort((a, b) => {
      const ra = rank(a);
      const rb = rank(b);
      for (let i = 0; i < ra.length; i += 1) if (ra[i] !== rb[i]) return ra[i] - rb[i];
      return 0;
    });
    return out;
  }

  /** 这个落点现在还合法吗（在可用区内、且不压任何避让块）—— 复核用，不再扫描 */
  function fitsAt(p: GuidePlace, area: GuideBox, avoid: GuideBox[]): boolean {
    if (p.x < area.x || p.y < area.y) return false;
    if (p.x + p.w > area.x + area.w || p.y + p.h > area.y + area.h) return false;
    for (const b of avoid) if (guideOverlap(p, b, GAP)) return false;
    return true;
  }

  /** 节流后的重排：`ResizeObserver` / `orientationchange` 都走这里（P965） */
  let relayoutTimer: ReturnType<typeof setTimeout> | null = null;
  function scheduleRelayout(): void {
    if (relayoutTimer !== null) return;
    relayoutTimer = setTimeout(() => {
      relayoutTimer = null;
      relayout();
    }, 120);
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
    for (const el of avoidTargets(k, area, Date.now())) {
      const r = el.getBoundingClientRect();
      if (r.width <= 0 || r.height <= 0) continue;
      avoid.push(toStage(r, hud, k));
    }
    if (dockRect && dockRect.height > 0 && dockRect.top < hud.bottom) {
      avoid.push(toStage(dockRect, hud, k));
    }
    /* 高度先按可用区封顶：内容再长也不许长到可用区外面（批 MB25′ 实测 1440×900
     * 换成长文案后卡片底 927 > 视口 900，就是因为横屏那条 `max-height:calc(100% - 16px)`
     * 按舞台算、等于没封顶）。 */
    wrap.style.maxHeight = `${Math.floor(area.h)}px`;
    const bodyH = elBody ? elBody.scrollHeight : 0;
    const ownH = Math.round(wrap.offsetHeight || 0);
    // 布局签名：可用区 + 避让块 + **卡片自己的高度与正文滚动高度**，取整后拼串。
    // 批 MB25′（解 P963）：原来只拼 area/avoid —— 卡片第一次夹位时正文还没排完，
    // 量到的高度是「半张卡」，落点就定在半空；同尺寸两次加载分别落在 y=42.5 与 y=2.5
    // （667×375，实测）。把内容高度并进签名，连续两帧一样才认为「真的稳了」。
    const sig = `${Math.round(area.x)},${Math.round(area.y)},${Math.round(area.w)},${Math.round(area.h)}|`
      + avoid.map((b) => [b.x, b.y, b.w, b.h].map((v) => Math.round(v)).join(",")).join(";")
      + `|${ownH}|${bodyH}`;
    if (sig === lastSig) stableFrames += 1;
    else {
      lastSig = sig;
      stableFrames = 0;
      rafFrames = 0;
    }
    const settled = stableFrames >= 2;
    /* 还没稳、而且一次都没夹过 ⇒ 先别落位：CSS 的默认位（右下）比「按半张卡算出来的位」
     * 更接近最终结果，也不会在两次加载之间分叉。夹过一次之后就只在稳了的那一帧重算。 */
    if (!settled && !lastPlaced) {
      if (rafFrames < 60 && typeof requestAnimationFrame === "function" && !settlePending) {
        settlePending = true;
        rafFrames += 1;
        requestAnimationFrame(() => {
          settlePending = false;
          relayout();
        });
      }
      return;
    }
    const cur = wrap.getBoundingClientRect();
    const curPos = cur.width > 0 ? { x: (cur.left - hud.left) / k, y: (cur.top - hud.top) / k } : null;

    const baseW = Math.max(160, Math.min(wrap.offsetWidth || 300, area.w));
    /* 批 MB26′（解 P978 的连带修正）：首选位的**竖直**分量永远取可用区上沿，不拿历史位置。
     * 上一批只保证「第一次」用左上；此后 `prefer` 跟着当前位置走，于是竖直方向一旦被
     * 某个瞬态帧推到 y=246，下一帧就以 246 为首选、再也回不来 —— 实测 1024×768 两次加载
     * 分别落在 y=62 与 y=246（drift 184）。水平方向保留历史位置（正文变长时不左右乱跳），
     * 竖直方向钉在「最靠上那行」：玩家从上往下读，卡片本来也不该浮到屏幕中间。 */
    const home = placedOnce && curPos ? { x: curPos.x, y: area.y } : { x: area.x, y: area.y };
    /* 卡片高度也参与尝试：644 舞台 px 的整卡在 667×375 上放不进「顶栏以下、托盘以上」
     * 那 436 px 的竖带，硬放只会缩成一根竖条（实测 83 屏幕宽）。先试原高，
     * 放不下就按可用区 62% / 45% / 240 依次收，收到能放进某条竖带为止 —— 正文自己滚。 */
    const hTries: number[] = [];
    const pushH = (h: number): void => {
      const c = Math.max(120, Math.min(Math.floor(area.h), Math.round(h)));
      if (hTries.indexOf(c) < 0) hTries.push(c);
    };
    pushH(ownH);
    /* 再从避让块的**上沿**取几个候选高度：卡片最自然的姿势是「从上往下铺到某块为止」，
     * 按可用区百分比切的档位只是兜底（67 席的浮卡高度五花八门，切不中就是白试）。 */
    for (const b of avoid) if (b.y > area.y) pushH(b.y - area.y - GAP);
    for (const f of [0.62, 0.45]) pushH(Math.floor(area.h * f));
    pushH(240);
    /* 大顶小：先试「原高」，再试「铺到某块上沿」，最后才是按比例切的兜底档。
     * 最多六个候选 —— 每次 `placeGuide` 都是一次网格扫描（1024×768 约一万个点位），
     * 候选给多了会把这个函数从「几毫秒」推到「几十毫秒」。 */
    const hTry = hTries.sort((a, b) => b - a).slice(0, 6);
    let placed: GuidePlace | null = null;
    let placedCap = 0;
    outer: for (const cap of hTry) {
      wrap.style.maxHeight = `${cap}px`;
      for (const w of [baseW, Math.min(240, baseW)]) {
        wrap.style.width = `${Math.round(w)}px`;
        const h = Math.min(cap, wrap.offsetHeight || 120);
        const p = placeGuide({ guide: { w: Math.round(w), h }, area, avoid, prefer: home, gap: GAP });
        if (!placed) {
          placed = p;
          placedCap = cap;
        }
        if (p.ok) {
          placed = p;
          placedCap = cap;
          break outer;
        }
      }
    }
    if (!placed) {
      wrap.style.maxHeight = `${Math.floor(area.h)}px`;
      wrap.style.width = `${Math.round(baseW)}px`;
      placedCap = Math.floor(area.h);
      placed = placeGuide({ guide: { w: Math.round(baseW), h: wrap.offsetHeight || 120 }, area, avoid, gap: GAP });
    }
    wrap.style.maxHeight = `${placedCap}px`;
    wrap.dataset.guideAvoid = avoid.map((b) => [b.x, b.y, b.w, b.h].map((v) => Math.round(v)).join(",")).join(";"); // TMP-MB25
    /* 落位之后再用**当前的**避让块复核一次：第一次落位往往发生在 DOM 还没长齐的那一帧
     * （`#float` 那一刻的 rect 还是 0），等内容长出来卡片就压在它上面了（667×375 实测：
     * 卡片压着「今天卖够 20 碗」那张浮卡）。复核不过就按「左上」重扫，且**不再**拿
     * 当前位置当首选 —— 否则压着别人的位置会被当成合法解固化下来。 */
    if (!fitsAt(placed!, area, avoid)) {
      const w = placed!.w;
      wrap.style.width = `${w}px`;
      const h = Math.min(placedCap, wrap.offsetHeight || placed!.h);
      const p = placeGuide({ guide: { w, h }, area, avoid, gap: GAP });
      placed = p.ok || !placed!.ok ? p : placed;
    }
    const psig = `${placed!.x},${placed!.y},${placed!.w},${placed!.h}`;
    const moved = psig !== lastPlaced;
    if (moved) {
      lastPlaced = psig;
      placedOnce = true;
      wrap.style.left = `${placed!.x}px`;
      wrap.style.top = `${placed!.y}px`;
      wrap.style.right = "auto";
      wrap.style.bottom = "auto";
      /* 复查一次：避让名单是 250 ms 节流的，第一落位可能用的是「`#float` 还没长出来」
       * 的旧名单；而内容长齐之后往往没有下一次 paint 来纠正它。260 ms 后再看一遍（只排一次）。 */
      if (recheckTimer === null) {
        recheckTimer = setTimeout(() => {
          recheckTimer = null;
          relayout();
        }, 260);
      }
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
    window.addEventListener("resize", () => scheduleRelayout());
    window.addEventListener("orientationchange", () => scheduleRelayout());
    /* 批 MB25′（解 P965）：底栏 `#phone-dock` 自己会变高（收起/展开、横竖屏切换），
     * `resize` 不会因此触发 —— 只挂 window 的话卡片会停在一个「按旧可用区算的」位子上。
     * 这里观察「谁变了要重算」的那几个块，统一走 120 ms 节流（`scheduleRelayout`），
     * 不每帧算：`placeGuide` 在 1024×768 是一次一万出头的矩形比较。 */
    if (typeof ResizeObserver !== "undefined") {
      const ro = new ResizeObserver(() => scheduleRelayout());
      resizeObs = ro;
      const watchSel = ["#phone-dock", ...AVOID_SEL];
      const watch = (el: Element | null): void => {
        if (el) ro.observe(el);
      };
      watch(wrap);
      watch(elBody);
      const tick = (left: number): void => {
        for (const sel of watchSel) watch(document.querySelector(sel));
        for (const el of discovered) watch(el);
        if (discovered.length > 0 || left <= 1) return;
        // 第一帧 `#right` 之类可能还没挂上：补两帧就够，别开长跑的定时器
        requestAnimationFrame(() => tick(left - 1));
      };
      tick(3);
    }
    /* 批 MB25′（解 P964）：新浮层是「插进来」的，不是「长出来」的。
     * 事件弹窗、落场结算卡、比赛结果都在运行时往 `#hud` 里插节点，
     * 既不触发 `resize`，也不在 ResizeObserver 的观察名单里 ——
     * 没有这一条，卡片会一直坐在刚出现的浮层底下（探针 `d_new_layer_dodged` 钉的就是它）。
     * 只看 `#hud` 的直接子节点：卡片自己的正文重排由 `wrap`/`elBody` 的观察器负责。 */
    if (typeof MutationObserver !== "undefined") {
      const hudRoot = document.querySelector("#hud");
      if (hudRoot) {
        mutationObs = new MutationObserver(() => {
          // 结构变了 ⇒ 名单必须重扫（不然 250 ms 的节流会把「刚插进来的浮层」漏掉一整轮）
          discoveredAt = 0;
          scheduleRelayout();
        });
        mutationObs.observe(hudRoot, { childList: true });
      }
    }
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
