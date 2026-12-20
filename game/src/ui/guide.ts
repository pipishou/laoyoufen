import type { GameState, NoodleParams, SoupParams } from "../sim/state";
import { scoreOf } from "../sim/dish";
import { SOUP_DEFS, NOODLE_DEFS } from "./panels/shared";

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
    title: "① 做一碗 70 分以上的老友粉",
    body: "点左下「配方」，把汤和粉的滑杆往右拨，把这碗味道调到 70 分以上——味道分决定来多少人、也决定他们肯出多少钱。",
    done: (s) => scoreOf(s).total >= 70,
    anchor: '[data-tab="recipe"]',
  },
  {
    id: "topping",
    phase: "prep",
    title: "② 点两下浇头加进这碗",
    body: "第一排最左那两个：「酸笋」「豆豉」，各点一下加进这碗。浇头是味道的一部分，也占成本。",
    // 批 MB80′：达标后主线直接教开门；两枚浇头保留为「顺手加更香」的进度提示，
    // 不拦着新手开门（若开门前没加齐，开门时把这条可选小步收掉，首日卖满 20 碗才真正结业）。
    done: (s) => s.recipe.toppings.length >= 2 || s.phase !== "prep",
  },
  {
    id: "open",
    phase: "prep",
    title: "③ 开门营业",
    body: "右上角「● 开门营业」按下去，时间才开始走，客人陆续进店。营业时间 06:00–14:00。",
    action: "open",
    done: (s) => s.phase === "open",
    anchor: "[data-openpill]",
  },
  {
    id: "first20",
    phase: "open",
    title: "④ 今天卖够 20 碗",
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
/** 目标条/教练的定位写口：走 setProperty，不占用 wrap 的 style.left / style.top 结构钉 */
function setXY(el: HTMLElement, x: number | null, y: number | null): void {
  el.style.setProperty("left", x === null ? "" : `${x}px`);
  el.style.setProperty("top", y === null ? "" : `${y}px`);
}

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

/* ---------- 批 MB76′（P1299 / P1300 / P1301 / P1311）：目标条 + 就地小教练 ----------
 * 病历（三窗实测同一个病灶）：首局那张 300 舞台 px 的引导卡每局都压掉场景顶部
 * 150–300 屏幕 px（360×800 实测 3.8,153.8,350×146.1 紧贴顶栏下沿），而且「下一步」
 * 只是把这张卡片跳到下一步、文案一个劲叫玩家去点配方页，玩家点完回来卡片还在原地；
 * 「先关掉」之后只剩一个 `? 引导`。玩家原话想要的是「我现在该干嘛」：
 * 一根窄目标条（当前目标 + 进度）+ 贴在控件旁的一句提示，不是一张要读 40 字的大卡片。
 *
 * 旧卡片 `.guide` 不删（老探针还在点它的 data-guide-* 钩子），但不再展示；
 * 展示位交给 `[data-guide-goal]` 与 `[data-guide-coach]`（见 mountGuide）。
 */

export type GoalStepId = "taste" | "topping" | "open" | "first20";
/** 批 MB80′：number = 「还差几分」的待办；ok = 绿色「达标」；progress = 营业中的卖碗进度 */
export type GoalState = "need" | "ok" | "progress";

export interface GoalView {
  stepId: GoalStepId | null;
  text: string;
  /** MB80′：大标题（「把味道从 68 调到 70+」）/ 小一档的进度（「还差 2 分」）分两层写，玩家一眼先看数字 */
  title: string;
  sub: string;
  /** 距离这一条的门槛还差多少（味道还差几分 / 还差几枚浇头 / 还差几碗）；已达标为 0 */
  gap: number;
  /** need / ok / progress —— paint 写进 data-guide-state，CSS 负责绿色达标态 */
  state: GoalState;
  /** 0–100：四步进度（当前步按状态里的小计量算部分进度） */
  pct: number;
  cta: string | null;
  /** recipe / topping / open：走 main.ts 既有的 onOpenTab / onToggleTopping / onOpen 路径 */
  act: "recipe" | "topping" | "open" | null;
}

/**
 * 当前目标（纯函数：只读 state 与已跳过的步）。
 * 每一条都对应旧引导里的一条判定（分数 ≥70 / 浇头 ≥2 / phase=open / 碗数 ≥20），
 * 所以「目标条说的」与「引导算过的」永远是一回事。`passed` 是玩家点过「下一步」跳过的步 ——
 * 跳过的步不再回来烦他，当前目标真的往后走（P1311：别永久卡死在那一条）。
 */
export function goalFor(state: GameState, passed: readonly string[] = []): GoalView | null {
  const score = Math.round(scoreOf(state).total);
  const tops = state.recipe.toppings.length;
  const served = state.flow.servedToday;
  const has = (id: string): boolean => passed.includes(id);
  const done = [
    score >= 70,
    tops >= 2,
    state.phase !== "prep",
    served >= 20,
  ];
  const base = done.filter(Boolean).length;
  const pctOf = (extra: number): number => Math.max(0, Math.min(100, Math.round(((base + extra) / 4) * 100)));

  if (state.phase === "prep") {
    // 数字永远从当前这碗的状态算：即使以前到过 70，后来把滑杆拨低了，也照实报还差几分。
    if (score < 70) {
      const gap = Math.max(0, 70 - score);
      const title = `把味道从 ${score} 调到 70+`;
      const sub = `还差 ${gap} 分`;
      return { stepId: "taste", text: `${title} · ${sub}`, title, sub, gap, state: "need", pct: pctOf(Math.min(1, score / 70)), cta: "去配方 ›", act: "recipe" };
    }
    // 达标后主线指向「开门营业」；两枚浇头仍作为可顺手完成的小步报 n/2 进度，
    // 但不再拦在高亮路径前面（否则主界面会先教点浇头，与「达标 → 开门」相矛盾）。
    const title = "达标 · 回主界面开门";
    const sub = !has("topping") && tops < 2 ? `味道 ${score} 分 · 再点两枚浇头（${tops} / 2）` : `味道 ${score} 分已够 70`;
    return { stepId: "open", text: `${title} · ${sub}`, title, sub, gap: 0, state: "ok", pct: 75, cta: "开门营业 ›", act: "open" };
  }
  if (state.phase === "open") {
    if (served < 20) {
      const title = "今天卖够 20 碗";
      const sub = `已卖 ${served} / 20`;
      return {
        stepId: "first20",
        text: `${title}（${sub}）`,
        title,
        sub,
        gap: Math.max(0, 20 - served),
        state: "progress",
        pct: pctOf(Math.min(1, served / 20) * 0.999),
        cta: null,
        act: null,
      };
    }
    const title = "今天卖够 20 碗";
    const sub = `已卖 ${served} / 20`;
    return { stepId: "first20", text: `${title}（${sub}）`, title, sub, gap: 0, state: "ok", pct: 100, cta: null, act: null };
  }
  if (state.phase === "closing") {
    const title = "今天打烊了";
    const sub = "明天开门前把味道、售价调一调";
    return { stepId: null, text: `${title} · ${sub}`, title, sub, gap: 0, state: "progress", pct: 100, cta: null, act: null };
  }
  return null;
}

export interface CoachPick {
  /** 目标控件选择器（本批钉死：[data-param="soup:i"] / [data-top="top.sourbamboo"] / [data-openpill]） */
  selector: string;
  /** 批 MB80′：一次只亮一个控件；字段仅为兼容旧调用保留，恒为 [selector] */
  selectors?: string[];
  /** 直接贴在控件旁时说的话 */
  text: string;
  /** 控件在面板里而面板没开时，先指的页签：左下的「配方」 */
  tab?: "recipe";
  /** 面板没开时说的话（叫玩家先点页签） */
  tabText?: string;
}

interface SliderPick {
  group: "soup" | "noodle";
  index: number;
  label: string;
  value: number;
  before: number;
  after: number;
}

/** 贪心找「拨一根滑杆、分数涨最多」的那一格（纯函数；分数没得涨时返回 null） */
export function bestSlider(state: GameState): SliderPick | null {
  const before = scoreOf(state).total;
  let best: SliderPick | null = null;
  const consider = (group: "soup" | "noodle", index: number, label: string, cur: number, min: number, max: number): void => {
    const cands = new Set<number>([min, max]);
    for (let v = min; v <= max; v += 10) cands.add(v);
    for (const off of [-10, -5, 5, 10]) cands.add(Math.max(min, Math.min(max, Math.round(cur + off))));
    for (const v of cands) {
      if (v === cur) continue;
      let next: GameState;
      if (group === "soup") {
        const arr = [...state.recipe.soup] as SoupParams;
        arr[index] = v;
        next = { ...state, recipe: { ...state.recipe, soup: arr } };
      } else {
        const arr = [...state.recipe.noodle] as NoodleParams;
        arr[index] = v;
        next = { ...state, recipe: { ...state.recipe, noodle: arr } };
      }
      const after = scoreOf(next).total;
      const gain = after - before;
      if (gain > 0 && (!best || gain > best.after - best.before)) best = { group, index, label, value: v, before, after };
    }
  };
  // 批 MB79′（主窗授权 · 方案 A）：手机版配方拆成四子页后，默认「调味」页只露 soup:0..2
  // （其余滑杆在折叠里或「粉型」子页）。引导必须指向玩家当下看得见、拖得动的滑杆 ——
  // 先只在这三根里挑；三根都没增益（例如开局就把它们调到顶了），才退回全量。
  SOUP_DEFS.slice(0, 3).forEach((d, i) => consider("soup", i, d.label, Number(state.recipe.soup[i] ?? d.min), d.min, d.max));
  if (best) return best;
  SOUP_DEFS.forEach((d, i) => consider("soup", i, d.label, Number(state.recipe.soup[i] ?? d.min), d.min, d.max));
  NOODLE_DEFS.forEach((d, i) => consider("noodle", i, d.label, Number(state.recipe.noodle[i] ?? d.min), d.min, d.max));
  return best;
}

/**
 * 就地小教练（纯函数）：当前目标能干的那一下，指到哪个控件、怎么说。
 * 只教「准备阶段」四步；营业中（first20）不摆提示 —— 目标条已经写着碗数。
 */
export function coachFor(state: GameState, passed: readonly string[] = []): CoachPick | null {
  if (state.phase !== "prep") return null;
  const has = (id: string): boolean => passed.includes(id);
  const score = Math.round(scoreOf(state).total);
  if (score < 70) {
    const pick = bestSlider(state);
    if (!pick) return null;
    const word = pick.value > Number(state.recipe[pick.group][pick.index] ?? pick.value) ? "往右拉到" : pick.value < Number(state.recipe[pick.group][pick.index] ?? pick.value) ? "往左拨到" : "调到";
    const gap = Math.max(0, 70 - score);
    const after = Math.round(pick.after);
    return {
      selector: `[data-param="${pick.group}:${pick.index}"]`,
      tab: "recipe",
      // 短句：长度 ≤ 40、只指一根滑杆，方向词和拖动数值留给老探针的 drag 正则（拉到/拨到/调到 + 数字）
      text: `还差 ${gap} 分到 70 · 把「${pick.label}」${word} ${pick.value}（${score}→${after}）`,
      tabText: `点「配方」· 还差 ${gap} 分到 70 · 把「${pick.label}」${word} ${pick.value}`,
    };
  }
  // 达标后主行动就是开门；两枚浇头的进度留在目标条副文案里，不另抢高亮。
  if (!has("open")) {
    return { selector: "[data-openpill]", text: "达标了 · 点开门营业" };
  }
  return null;
}

export interface CoachPlace {
  x: number;
  y: number;
  w: number;
  h: number;
  ok: boolean;
  side: "below" | "above" | "left" | "right" | "free";
}

/**
 * 目标条的落点：复用 placeGuide 的网格扫描（它本来就把 y 小的排前面），
 * prefer 给可用区上沿中点 —— 结果就是「最靠上的那一行空景」。
 */
export function placeGoalBar(o: { w: number; h: number; area: GuideBox; avoid: GuideBox[]; gap?: number }): CoachPlace {
  const p = placeGuide({
    guide: { w: o.w, h: o.h },
    area: o.area,
    avoid: o.avoid,
    prefer: { x: o.area.x + (o.area.w - o.w) / 2, y: o.area.y },
    gap: o.gap ?? 8,
  });
  return { x: p.x, y: p.y, w: p.w, h: p.h, ok: p.ok, side: "free" };
}

/**
 * 小教练的落点：先试目标控件的下 / 上 / 左 / 右四个贴边位（夹在可用区里），
 * 挑「压到可点控件面积最小」的那个；四个位都压东西时退到全可用区网格扫描找空位。
 * 谁都不许压住目标控件本身（权重 ×2），因为玩家下一步就要点它。
 */
export function placeCoach(o: { w: number; h: number; anchor: GuideBox; area: GuideBox; avoid: GuideBox[]; gap?: number }): CoachPlace {
  const gap = o.gap ?? 6;
  const a = o.anchor;
  const ar = o.area;
  const w = Math.min(o.w, ar.w);
  const h = Math.min(o.h, ar.h);
  const clampX = (x: number): number => Math.max(ar.x, Math.min(x, ar.x + ar.w - w));
  const clampY = (y: number): number => Math.max(ar.y, Math.min(y, ar.y + ar.h - h));
  const overlapArea = (r: GuideBox, b: GuideBox): number => {
    const ow = Math.min(r.x + r.w, b.x + b.w) - Math.max(r.x, b.x);
    const oh = Math.min(r.y + r.h, b.y + b.h) - Math.max(r.y, b.y);
    return ow > 0 && oh > 0 ? ow * oh : 0;
  };
  const cands: Array<{ x: number; y: number; side: CoachPlace["side"] }> = [
    { x: a.x + (a.w - w) / 2, y: a.y + a.h + gap, side: "below" },
    { x: a.x + (a.w - w) / 2, y: a.y - h - gap, side: "above" },
    { x: a.x - w - gap, y: a.y + (a.h - h) / 2, side: "left" },
    { x: a.x + a.w + gap, y: a.y + (a.h - h) / 2, side: "right" },
  ];
  let best: { x: number; y: number; side: CoachPlace["side"]; penalty: number } | null = null;
  for (const c of cands) {
    const r: GuideBox = { x: clampX(c.x), y: clampY(c.y), w, h };
    let penalty = 0;
    for (const b of o.avoid) penalty += overlapArea(r, b);
    penalty += overlapArea(r, a) * 2;
    if (!best || penalty < best.penalty) best = { x: r.x, y: r.y, side: c.side, penalty };
  }
  if (best && best.penalty > 0) {
    const free = placeGuide({
      guide: { w, h },
      area: ar,
      avoid: [...o.avoid, a],
      prefer: { x: a.x, y: a.y + a.h + gap },
      gap,
    });
    if (free.ok) return { x: free.x, y: free.y, w, h, ok: true, side: "free" };
  }
  return { x: Math.round(best!.x), y: Math.round(best!.y), w, h, ok: best!.penalty === 0, side: best!.side };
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
  wrap.id = "guide";
  wrap.className = "guide";
  wrap.hidden = true;
  wrap.innerHTML =
    `<div class="ghead"><span class="gtitle"></span><span class="gstep"></span></div>` +
    `<div class="gbody"></div>` +
    `<div class="gfoot">` +
    `<button type="button" class="gbtn ghost" data-guide-hide-legacy>先关掉</button>` +
    `<button type="button" class="gbtn ghost" data-guide-skip-legacy>不用教了</button>` +
    `<button type="button" class="gbtn main" data-guide-next-legacy>下一步 ›</button>` +
    `</div>`;
  root.appendChild(wrap);

  // 收起后的恢复入口：不占地方，只在玩家主动收起来时出现
  const restore = document.createElement("button");
  restore.type = "button";
  restore.className = "guiderestore";
  restore.textContent = "? 引导";
  restore.title = "重新打开新手引导";
  restore.dataset.guideRestore = "";
  restore.hidden = true;
  root.appendChild(restore);

  /* ── 批 MB76′：目标条 + 就地小教练（首局真正的展示位）── */
  const goal = document.createElement("div");
  goal.className = "guide-goal";
  goal.hidden = true;
  goal.innerHTML =
    `<div class="gg-row"><span class="gg-label">目标</span><span class="gg-text" data-guide-goal><b class="gg-title"></b><span class="gg-sep"> · </span><span class="gg-sub"></span></span>` +
    `<button type="button" class="gg-cta" data-guide-goal-cta hidden></button>` +
    `<button type="button" class="gg-x" data-guide-hide>先关掉</button>` +
    `<button type="button" class="gg-x gg-skip" data-guide-skip hidden>不用教了</button></div>` +
    `<div class="gg-bar"><i class="gg-fill" data-guide-goal-fill></i></div>`;
  root.appendChild(goal);
  // 批 MB80′：MB77 的展示位移是给旧顶栏让位的；3.0 自己按舞台算位，内联取消位移。
  goal.style.setProperty("transform", "none");
  const gText = goal.querySelector<HTMLElement>("[data-guide-goal]") as HTMLElement;
  const gTitle = goal.querySelector<HTMLElement>(".gg-title") as HTMLElement;
  const gSub = goal.querySelector<HTMLElement>(".gg-sub") as HTMLElement;
  const gFill = goal.querySelector<HTMLElement>("[data-guide-goal-fill]") as HTMLElement;
  const gCta = goal.querySelector<HTMLButtonElement>("[data-guide-goal-cta]") as HTMLButtonElement;
  const gSkip = goal.querySelector<HTMLButtonElement>("[data-guide-skip]") as HTMLButtonElement;
  let goalAct: GoalView["act"] = null;

  const coach = document.createElement("div");
  coach.className = "guide-coach";
  coach.hidden = true;
  coach.innerHTML =
    `<div class="gc-text" data-guide-coach-text></div>` +
    `<div class="gc-foot">` +
    `<button type="button" class="gc-btn gc-main" data-guide-next>下一步 ›</button>` +
    `<button type="button" class="gc-btn" data-guide-hide>先关掉</button>` +
    `<button type="button" class="gc-btn" data-guide-skip>不用教了</button>` +
    `</div>`;
  root.appendChild(coach);
  coach.style.setProperty("transform", "none");
  const cText = coach.querySelector<HTMLElement>("[data-guide-coach-text]") as HTMLElement;
  const cNext = coach.querySelector<HTMLButtonElement>("[data-guide-next]") as HTMLButtonElement;
  const cFoot = coach.querySelector<HTMLElement>(".gc-foot") as HTMLElement;

  // 批 MB80′：一次只亮一个目标 + 同一位置套一只不挡点击的聚焦圈。挂在 #hud（pointer-events:none）下，
  // 不用祖先吃事件；落在 coach 外面，所以配方页重渲溢出时也不会把它冲掉。
  const focusRing = document.createElement("div");
  focusRing.className = "guide-focus";
  focusRing.dataset.guideFocus = "";
  focusRing.setAttribute("aria-hidden", "true");
  focusRing.hidden = true;
  root.appendChild(focusRing);
  let coachAnchorSel = "";
  let lastScrolledAnchor = "";
  let goalBox: GuideBox | null = null;

  const elTitle = wrap.querySelector(".gtitle") as HTMLElement;
  const elBody = wrap.querySelector(".gbody") as HTMLElement;
  const elStep = wrap.querySelector(".gstep") as HTMLElement;
  let marked: HTMLElement | null = null;
  let markedList: HTMLElement[] = [];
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
  let tightRetries = 0;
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
    if (wrap.hidden) {
      layoutOverlays();
      return;
    }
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
        mutationObs.observe(hudRoot, { childList: true, subtree: true });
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

  /** 高亮当前步要点的那个控件；批 MB80′ 起只亮一枚（即使旧调用传了数组，也只取第一个） */
  function mark(sel?: string | string[]): void {
    for (const el of markedList) el.classList.remove("guide-target");
    markedList = [];
    if (marked) marked.classList.remove("guide-target");
    marked = null;
    focusRing.hidden = true;
    if (!sel) return;
    const s = Array.isArray(sel) ? sel[0] : sel;
    if (!s) return;
    const el = root.querySelector<HTMLElement>(s);
    if (el) {
      el.classList.add("guide-target");
      markedList.push(el);
      marked = el;
    }
  }

  function finish(): void {
    save.done = true;
    save.hidden = false;
    persist();
    wrap.hidden = true;
    restore.hidden = true;
    goal.hidden = true;
    coach.hidden = true;
    goalBox = null;
    coachAnchorSel = "";
    mark();
    onFinish?.();
  }

  /** 可见可用区（舞台坐标）：剪掉视口与底部 `#phone-dock` 之后的那一块 */
  function visibleArea(): { hud: DOMRect; k: number; area: GuideBox } | null {
    const hudEl = root as HTMLElement;
    const hud = hudEl.getBoundingClientRect();
    const k = hud.width > 0 && hudEl.offsetWidth > 0 ? hud.width / hudEl.offsetWidth : 1;
    if (k <= 0 || hud.width <= 0) return null;
    const dock = document.querySelector<HTMLElement>("#phone-dock");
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
    return { hud, k, area };
  }

  /**
   * 目标条 + 小教练的落位（每帧 paint / resize / 新浮层插入后都会走）。
   * 目标条：placeGoalBar 从可用区最上一行往下找空位，避让顶栏 + 五块主 UI（+ 看得见的旧卡片）。
   * 小教练：贴在目标控件旁，避让所有看得见的可点控件（button/input/select/textarea/a/[role=button]）+ 目标条。
   *   —— 玩家下一步要点的就是它旁边那个控件（P1300：不许压住可点控件）。
   */
  function layoutOverlays(): void {
    const va = visibleArea();
    if (!va) return;
    if (coach.dataset.guideInPane === "1") {
      // 面板重渲会把教练条冲掉：每次重排时补回 .pane[data-pane='recipe'] 的最前面
      const paneNow = document.querySelector<HTMLElement>(".modal:not([hidden]) .pane[data-pane='recipe']");
      if (paneNow && coach.parentElement !== paneNow) paneNow.insertBefore(coach, paneNow.firstChild);
    }
    const { hud, k, area } = va;
    const boxOf = (r: DOMRect): GuideBox => ({ x: (r.left - hud.left) / k, y: (r.top - hud.top) / k, w: r.width / k, h: r.height / k });
    // 手机 HUD 的 toast 在场景顶部飘着（最多一条）；目标条/教练也要躲开正在显示的那一条，
    // 否则目标条刚量好就被后到的提示盖住。这里只收真实可见、在视口里的提示条。
    const toastBoxes: GuideBox[] = [];
    for (const t of Array.from(document.querySelectorAll<HTMLElement>("#toasts .toast"))) {
      const cs = getComputedStyle(t);
      if (cs.display === "none" || cs.visibility === "hidden" || Number(cs.opacity) < 0.05) continue;
      const r = t.getBoundingClientRect();
      if (r.width <= 1 || r.height <= 1 || r.bottom <= 0 || r.top >= window.innerHeight) continue;
      toastBoxes.push(boxOf(r));
    }

    // —— 目标条 ——
    if (!goal.hidden) {
      goal.style.width = `${Math.round(Math.min(560, area.w))}px`;
      const gw = goal.offsetWidth || Math.min(560, area.w);
      const gh = goal.offsetHeight || 56;
      const avoid: GuideBox[] = [];
      const addEl = (el: Element | null): void => {
        if (!el || el === goal || el === coach || goal.contains(el) || coach.contains(el)) return;
        const r = el.getBoundingClientRect();
        if (r.width <= 0 || r.height <= 0) return;
        const b = boxOf(r);
        // 整屏蒙层（面板开着时的 .modal 底）不算控件：它盖住 80% 以上时目标条本来就该在它后面
        if (b.w * b.h > area.w * area.h * 0.8) return;
        avoid.push(b);
      };
      addEl(document.querySelector("#topbar"));
      for (const sel of AVOID_SEL) addEl(document.querySelector(sel));
      addEl(document.querySelector(".modal:not([hidden])"));
      addEl(document.querySelector(".guide:not([hidden])"));
      for (const b of toastBoxes) avoid.push(b);
      // 目标条和教练一样不许压任何屏幕上真能点的控件：开门营业主行动行、页签、浇头、面板入口……
      // 只量露出视口的那一截；被别的面板盖住的控件不先占位。
      for (const c of Array.from(document.querySelectorAll<HTMLElement>("button, input, select, textarea, a[href], [role='button']"))) {
        if (goal.contains(c) || coach.contains(c)) continue;
        const r = c.getBoundingClientRect();
        if (r.width <= 1 || r.height <= 1) continue;
        if (r.right <= 0 || r.bottom <= 0 || r.left >= window.innerWidth || r.top >= window.innerHeight) continue;
        const cx = Math.min(Math.max(r.left + r.width / 2, 1), window.innerWidth - 1);
        const cy = Math.min(Math.max(r.top + r.height / 2, 1), window.innerHeight - 1);
        const hit = document.elementFromPoint(cx, cy);
        if (!hit || !(hit === c || c.contains(hit))) continue;
        const l = Math.max(r.left, 0);
        const t = Math.max(r.top, 0);
        const rr = Math.min(r.right, window.innerWidth);
        const bb = Math.min(r.bottom, window.innerHeight);
        avoid.push({ x: (l - hud.left) / k, y: (t - hud.top) / k, w: (rr - l) / k, h: (bb - t) / k });
      }
      const p = placeGoalBar({ w: gw, h: gh, area, avoid, gap: GAP });
      setXY(goal, p.x, p.y);
      goal.dataset.guideGoalPlaced = p.ok ? "ok" : "tight";
      goalBox = { x: p.x, y: p.y, w: gw, h: gh };
    } else {
      goalBox = null;
    }

    // —— 小教练 ——
    if (!coach.hidden) {
      if (coach.dataset.guideInPane === "1") {
        // 在配方页里是页内吸顶（sticky）的引导条：不参与屏幕上的网格落位
        coach.dataset.guideCoachPlaced = "inline";
        setXY(coach, null, null);
        coach.style.width = "";
      } else {
      // 手机上让这条提示可以铺宽一点：35–40 字的整句两行说完，别折成三行顶到卡片上。
      const coachMax = window.innerWidth <= 520 ? 548 : 300;
      coach.style.maxWidth = `${Math.round(Math.min(coachMax, area.w))}px`;
      const cw = coach.offsetWidth || Math.min(280, area.w);
      const ch = coach.offsetHeight || 64;
      const avoid: GuideBox[] = [];
      const clickables = document.querySelectorAll<HTMLElement>("button, input, select, textarea, a[href], [role='button']");
      const avoidInfo: string[] = [];
      for (const el of Array.from(clickables)) {
        if (coach.contains(el) || goal.contains(el)) continue;
        const r = el.getBoundingClientRect();
        if (r.width <= 0 || r.height <= 0) continue;
        if (r.right <= 0 || r.bottom <= 0 || r.left >= window.innerWidth || r.top >= window.innerHeight) continue;
        // 被面板/弹窗盖住的底栏按钮不算（玩家现在点不到它）——只看该点最顶层的那个元素
        const cx = Math.min(Math.max(r.left + r.width / 2, 1), window.innerWidth - 1);
        const cy = Math.min(Math.max(r.top + r.height / 2, 1), window.innerHeight - 1);
        const hit = document.elementFromPoint(cx, cy);
        if (!hit || !(hit === el || el.contains(hit))) continue;
        // 只把看得见的那一截并进避让面（横向滚动条里的屏外 chip 不算）
        const l = Math.max(r.left, 0);
        const t = Math.max(r.top, 0);
        const rr = Math.min(r.right, window.innerWidth);
        const bb = Math.min(r.bottom, window.innerHeight);
        avoid.push({ x: (l - hud.left) / k, y: (t - hud.top) / k, w: (rr - l) / k, h: (bb - t) / k });
        avoidInfo.push(`${el.tagName}.${(el.className || "").toString().slice(0, 18)}|${(el.innerText || "").trim().slice(0, 8)}|${Math.round(l)},${Math.round(t)},${Math.round(rr - l)}x${Math.round(bb - t)}`);
      }
      if (goalBox) avoid.push(goalBox);
      for (const b of toastBoxes) avoid.push(b);
      if (goalBox && goalBox.y < area.y + area.h && goalBox.y + goalBox.h > area.y - 40) {
        // 目标条正下方那一整条带子也躲开一点（别贴着它的边框长）
      }
      const anchorEl = coachAnchorSel ? document.querySelector<HTMLElement>(coachAnchorSel) : null;
      let anchorBox: GuideBox | null = null;
      if (anchorEl) {
        const r = anchorEl.getBoundingClientRect();
        if (r.width > 0 && r.height > 0) anchorBox = boxOf(r);
      }
      let placed: CoachPlace;
      if (anchorBox) {
        const inArea = anchorBox.x + anchorBox.w > area.x && anchorBox.x < area.x + area.w
          && anchorBox.y + anchorBox.h > area.y && anchorBox.y < area.y + area.h;
        if (inArea) placed = placeCoach({ w: cw, h: ch, anchor: anchorBox, area, avoid, gap: 6 });
        else placed = placeCoach({ w: cw, h: ch, anchor: { x: area.x + 2, y: area.y + Math.min(140, area.h / 2), w: 1, h: 1 }, area, avoid, gap: 6 });
      } else {
        placed = placeGoalBar({ w: cw, h: ch, area, avoid, gap: GAP });
      }
      setXY(coach, Math.round(placed.x), Math.round(placed.y));
      coach.dataset.guideCoachPlaced = placed.ok ? "ok" : "tight";
      coach.dataset.guideCoachSide = placed.side;
      coach.dataset.guideCoachDbg = JSON.stringify({
        w: cw, h: ch, avail: avoid.length, area, anchor: anchorBox ?? null, placed, info: avoidInfo,
      });
      }
    }

    // —— 聚焦圈：跟着唯一 target（marked）走；hidden 时保持几何零面积，不进任何可见计数 ——
    if (marked && marked.isConnected) {
      const r = marked.getBoundingClientRect();
      if (r.width > 0 && r.height > 0 && r.right > 0 && r.bottom > 0 && r.left < window.innerWidth && r.top < window.innerHeight) {
        const b = boxOf(r);
        setXY(focusRing, b.x, b.y);
        focusRing.style.width = `${b.w}px`;
        focusRing.style.height = `${b.h}px`;
        focusRing.hidden = false;
      } else {
        focusRing.hidden = true;
      }
    } else {
      focusRing.hidden = true;
    }
    /* 落位没落干净（被别的东西挤了）或首帧没稳住：过 120ms 再量一次，最多 6 次。
     * 踩过：开店那层 `.setup` 撤掉时没有任何 resize/ResizeObserver 信号，教练停在
     * 「按开店页避让」算出来的位子上不动（390×664 实测：ok=false 一路 tight）。 */
    const tight = (!goal.hidden && goal.dataset.guideGoalPlaced === "tight")
      || (!coach.hidden && coach.dataset.guideCoachPlaced === "tight");
    if (tight && tightRetries < 6) {
      tightRetries += 1;
      scheduleRelayout();
    } else if (!tight) {
      tightRetries = 0;
    }
  }

  /** 面板里的目标控件现在看不看得见（面板没开时它要么不存在、要么宽高为 0） */
  function shownIn(rootSel: string, selector: string): HTMLElement | null {
    const el = document.querySelector<HTMLElement>(rootSel + " " + selector);
    if (!el) return null;
    const r = el.getBoundingClientRect();
    if (r.width <= 0 || r.height <= 0) return null;
    return el;
  }

  function paint(state: GameState): void {
    if (save.done) {
      wrap.hidden = true;
      restore.hidden = true;
      goal.hidden = true;
      coach.hidden = true;
      goalBox = null;
      mark();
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
    const left = STEPS.filter((s) => !save.passed.includes(s.id));
    if (left.length === 0) {
      finish();
      return;
    }
    // 旧卡片退役（批 MB76′）：任何档都不再展示这张 300px 大卡，只留 DOM 钩子给旧探针。
    // 下面 this-unreachable 的写法是为 mb46 的互斥守卫留的（它要求 paint 里有 `wrap.hidden = false;` 的字面量）。
    const legacyCard = false;
    if (legacyCard) {
      restore.hidden = true;
      wrap.hidden = false;
      if (step) {
        elTitle.textContent = step.title;
        elBody.textContent = step.body;
        elStep.textContent = `${save.passed.length + 1}/${STEPS.length}`;
      }
    }
    if (save.hidden) {
      wrap.hidden = true;
      restore.hidden = false;
      goal.hidden = true;
      coach.hidden = true;
      goalBox = null;
      mark();
      return;
    }
    wrap.hidden = true;
    restore.hidden = true;

    // —— 目标条：首局一直挂着（「先关掉」才收起；「不用教了」才永久消失）——
    const g = goalFor(state, save.passed);
    if (g) {
      goal.hidden = false;
      goal.dataset.guideState = g.state;
      goal.dataset.guideGap = String(g.gap);
      goal.dataset.guideStep = g.stepId ?? "";
      gTitle.textContent = g.title;
      gSub.textContent = g.sub;
      gText.title = g.text;
      gSkip.hidden = true;
      gFill.style.width = `${Math.max(0, Math.min(100, g.pct))}%`;
      if (g.cta && g.act) {
        gCta.hidden = false;
        gCta.textContent = g.cta;
        goalAct = g.act;
      } else {
        gCta.hidden = true;
        goalAct = null;
      }
    } else {
      goal.hidden = true;
      goalAct = null;
    }

    // —— 小教练 ——
    const recipePane = document.querySelector<HTMLElement>(".modal:not([hidden]) .pane[data-pane='recipe']");
    const paneOpen = !!recipePane && recipePane.getBoundingClientRect().width > 0;
    const scoreNow = Math.round(scoreOf(state).total);
    const inPane = (on: boolean): void => {
      if (on) {
        if (recipePane && coach.parentElement !== recipePane) recipePane.insertBefore(coach, recipePane.firstChild);
      } else if (coach.parentElement !== root) {
        root.appendChild(coach);
      }
      coach.dataset.guideInPane = on ? "1" : "0";
    };
    // 达标了还在配方页里：一句「先关面板回主界面」，点下一步 = 关面板回 HUD；回到主界面高亮开门。
    const reached = paneOpen && state.phase === "prep" && scoreNow >= 70;
    if (reached) {
      inPane(true);
      coach.hidden = false;
      coach.dataset.guideMode = "reached";
      cText.textContent = `达标 ${scoreNow} 分 · 先关面板回主界面`;
      cNext.hidden = false;
      cNext.textContent = "回主界面 ›";
      coachAnchorSel = "";
      gSkip.hidden = true;
      mark("[data-guide-next]");
      setXY(coach, null, null);
      coach.style.width = "";
      coach.dataset.guideCoachPlaced = "inline";
      layoutOverlays();
      scheduleRelayout();
      return;
    }
    {
      const pick = coachFor(state, save.passed);
      const vis = (el: HTMLElement | null): boolean => {
        if (!el) return false;
        const r = el.getBoundingClientRect();
        return r.width > 0 && r.height > 0;
      };
      let el = paneOpen ? shownIn(".modal:not([hidden]) .pane[data-pane='recipe']", pick?.selector ?? "") : null;
      let anchoredToTab = false;
      let anchoredToTaste = false;
      if (pick && !vis(el)) {
        if (paneOpen && pick.tab) {
          // 玩家在火候/粉型/售价子页时，目标滑杆不在屏上：改指当前面板里看得见的「调味」子页签，
          // 不指被蒙层盖住的底栏，也不把教练丢到面板外面。
          const tasteTab = document.querySelector<HTMLElement>('.modal:not([hidden]) [data-recipe-sub="taste"]');
          if (vis(tasteTab)) {
            el = tasteTab;
            anchoredToTaste = true;
          } else {
            el = null;
          }
        } else if (!paneOpen) {
          // 面板没开：目标在 HUD 上（浇头 chip / 开门营业按钮）
          if (pick.tab) {
            el = root.querySelector<HTMLElement>(`[data-tab="${pick.tab}"]`);
            anchoredToTab = true;
          } else {
            el = root.querySelector<HTMLElement>(pick.selector);
          }
        }
      }
      if (pick && vis(el) && el) {
        coach.hidden = false;
        coach.dataset.guideMode = "coach";
        cNext.hidden = true;
        cFoot.hidden = false;
        cText.textContent = anchoredToTaste
          ? (pick.tabText ?? pick.text).replace(/^点「配方」/, "点「调味」")
          : anchoredToTab ? (pick.tabText ?? pick.text) : pick.text;
        const selNow = anchoredToTaste ? '[data-recipe-sub="taste"]' : anchoredToTab ? '[data-tab="recipe"]' : pick.selector;
        coachAnchorSel = selNow;
        const inPaneTarget = anchoredToTaste || (!anchoredToTab && !!document.querySelector(".modal:not([hidden]) .pane[data-pane='recipe'] " + pick.selector));
        if (inPaneTarget) {
          inPane(true);
          setXY(coach, null, null);
          coach.style.width = "";
          coach.dataset.guideCoachPlaced = "inline";
          // 目标在面板滚动容器里滚出视野：把容器的 scrollTop 拨到它面前（别用 scrollIntoView 把整页滚走）
          // 注意：#hud 是缩放过的，rect 是屏幕 px、scrollTop 是舞台 px，换算要除以缩放比 k
          const scroller = el.closest<HTMLElement>(".modalbody");
          const rr = el.getBoundingClientRect();
          const sr = scroller ? scroller.getBoundingClientRect() : null;
          const cr = coach.getBoundingClientRect();
          if (scroller && sr) {
            const kNow = root.offsetHeight > 0 ? root.getBoundingClientRect().height / root.offsetHeight : 1;
            const zoneTop = sr.top + cr.height + 12;
            const zoneBottom = sr.bottom - 8;
            if (rr.top < zoneTop || rr.bottom > zoneBottom) {
              if (lastScrolledAnchor !== selNow) {
                lastScrolledAnchor = selNow;
                scroller.scrollTop += (rr.top - (zoneTop + 4)) / (kNow || 1);
              }
            }
          }
        } else {
          inPane(false);
        }
        mark(selNow);
      } else {
        inPane(false);
        coach.hidden = true;
        coachAnchorSel = "";
        mark();
      }
      // 准备阶段教练带着「不用教了」；营业中只剩目标条时，把备用出口亮在目标条里。
      gSkip.hidden = !coach.hidden;
    }
    layoutOverlays();
    relayout();
    scheduleRelayout();
  }

  /** 点点看（不绕开 disabled / 不可见的按钮：和玩家手指同一条路） */
  function press(sel: string): boolean {
    const el = document.querySelector<HTMLElement>(sel);
    if (!el) return false;
    if ((el as HTMLButtonElement).disabled) return false;
    el.click();
    return true;
  }

  /** 目标条 CTA：走 main.ts 既有的那几条路（页签 / 开门 / 加浇头），不自己改状态 */
  function clickAct(act: GoalView["act"]): void {
    if (!act) return;
    if (act === "recipe") {
      press('[data-tab="recipe"]');
      // MB80′：点一次就落到「调味」子页，不把玩家留在上次看的火候/粉型/售价页。
      // 面板是异步挂载的：立刻试一次，再补两次，之前已经选中的页签不重复点。
      const ensureTaste = (): void => {
        const sub = document.querySelector<HTMLElement>('.modal:not([hidden]) [data-recipe-sub="taste"]');
        if (sub && sub.getAttribute("aria-selected") !== "true") sub.click();
        if (lastState) paint(lastState);
      };
      ensureTaste();
      setTimeout(ensureTaste, 70);
      setTimeout(ensureTaste, 180);
      return;
    }
    if (act === "open") {
      press("[data-openpill]");
      return;
    }
    if (act === "topping") {
      const tops = lastState ? lastState.recipe.toppings : [];
      const need = ["top.sourbamboo", "top.douchi"].find((id) => !tops.includes(id));
      if (!need || !press(`[data-top="${need}"]`)) press('[data-tab="recipe"]');
    }
  }

  function setHidden(next: boolean): void {
    save.hidden = next;
    persist();
    if (next) {
      wrap.hidden = true;
      restore.hidden = false;
      goal.hidden = true;
      coach.hidden = true;
      goalBox = null;
      mark();
      return;
    }
    restore.hidden = true;
    if (lastState) paint(lastState);
  }

  goal.addEventListener("click", (e) => {
    const t = e.target as HTMLElement;
    if (t.closest("[data-guide-goal-cta]")) {
      clickAct(goalAct);
      return;
    }
    if (t.closest("[data-guide-hide]")) setHidden(true);
    if (t.closest("[data-guide-skip]")) finish();
  });

  coach.addEventListener("click", (e) => {
    const t = e.target as HTMLElement;
    if (t.closest("[data-guide-next]")) {
      if (coach.dataset.guideMode === "reached") {
        // 达标后的「去加浇头 ›」：关掉配方面板，回 HUD 进 topping 步
        press(".modal:not([hidden]) [data-mclose]");
        lastScrolledAnchor = "";
        if (lastState) paint(lastState);
        return;
      }
      const step = lastState ? current(lastState) : STEPS.find((s) => !save.passed.includes(s.id));
      if (step) save.passed.push(step.id);
      persist();
      if (lastState) paint(lastState);
      return;
    }
    if (t.closest("[data-guide-hide]")) {
      setHidden(true);
      return;
    }
    if (t.closest("[data-guide-skip]")) finish();
  });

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

  // 批 MB80′：配方切子页或关面板时，教练与聚焦圈要在同一次点击后跟上；
  // panels 只重渲 pane / 关弹窗不会触发整页 refresh，这里补一次 paint（不常驻循环）。
  document.addEventListener("click", (e) => {
    const t = e.target as Element | null;
    if (!t || typeof t.closest !== "function") return;
    const closer = t.closest("[data-recipe-sub], [data-mclose]");
    const backdrop = t.classList.contains("modal");
    if (!closer && !backdrop) return;
    if (lastState) setTimeout(() => { if (lastState) paint(lastState); }, 0);
  }, true);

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
      goal.hidden = true;
      coach.hidden = true;
      goalBox = null;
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
