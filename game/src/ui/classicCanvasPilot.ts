import type { GameState } from "../sim/state";
import { classicWorkbench } from "./classicWorkbench";

/**
 * MB110′ · S3「单屏 canvas 试点」最小切片。
 *
 * 选屏：账本的手写月报摘要（只读）。数据只从 `classicWorkbench(state).left.monthReport`
 * 与 `topbar` 来；不改 state、不碰 rng/sim/存档/schema。默认关闭：
 *   - 只有 `enabled === true` 且 query 带 `?canvasPilot=1`（或 on/true）才挂载；
 *   - `?canvasPilot=0`、缺省、未知值、`enabled:false` 一律零 DOM 写入；
 *   - 没有 Canvas2D（或 getContext 抛错）直接返回 mounted:false，DOM 账本原样可用。
 *
 * 挂载后的覆盖层放在 document.body（不是 #stage 内，避免舞台 transform 缩放），
 * 对齐 `.modalbody` 的可视矩形；`pointer-events:none`，页签与关闭键仍可点，
 * 覆盖层底下的原 DOM 账本不删除，始终是回退与读屏来源。
 */

export const CANVAS_PILOT_QUERY_KEY = "canvasPilot";
export const CANVAS_PILOT_WIDTH = 960;
export const CANVAS_PILOT_HEIGHT = 600;

const PILOT_CLASS = "classic-canvas-pilot";
const PILOT_ATTR = "data-classic-canvas-pilot";
const PILOT_SCOPE = "ledger-month-summary";

/**
 * 解析 canvas 试点开关。只认 1 / on / true（忽略大小写与首尾空格）；
 * 缺省、0、off、false、其它任何值都是关闭 —— 默认关，拼错不打开。
 */
export function parseCanvasPilotFlag(search: string): boolean {
  let raw = search.trim();
  if (raw.startsWith("?")) raw = raw.slice(1);
  if (raw.length === 0) return false;
  const value = new URLSearchParams(raw).get(CANVAS_PILOT_QUERY_KEY);
  if (value === null) return false;
  const normalized = value.trim().toLowerCase();
  return normalized === "1" || normalized === "on" || normalized === "true";
}

/** 供界面渲染的最小 2D 上下文；真实 CanvasRenderingContext2D 结构上可传入。 */
export interface CanvasPilot2D {
  fillStyle: string | CanvasGradient | CanvasPattern;
  strokeStyle: string | CanvasGradient | CanvasPattern;
  lineWidth: number;
  font: string;
  textAlign: CanvasTextAlign;
  textBaseline: CanvasTextBaseline;
  fillRect(x: number, y: number, w: number, h: number): void;
  strokeRect(x: number, y: number, w: number, h: number): void;
  fillText(text: string, x: number, y: number, maxWidth?: number): void;
  measureText(text: string): { width: number };
}

export interface CanvasPilotTrophy {
  readonly name: string;
  readonly display: string;
  readonly pct: number;
  readonly earned: boolean;
}

export interface CanvasPilotMonthSummary {
  readonly monthIndex: number;
  readonly periodLabel: string;
  readonly shopName: string;
  readonly revenueText: string;
  readonly targetText: string;
  readonly progressPct: number;
  readonly progressText: string;
  readonly served: number;
  readonly lost: number;
  readonly wagesText: string;
  readonly satisfactionText: string;
  readonly gradeText: string;
  readonly gradeChipLabel: string;
  readonly gradeReady: boolean;
  readonly cashText: string;
  readonly trophies: readonly CanvasPilotTrophy[];
}

function clampPercent(value: number): number {
  if (!Number.isFinite(value)) return 0;
  return Math.max(0, Math.min(100, value));
}

/** 与 classicWorkbench 内部 formatMoney 同款：四舍五入元 + 千分位。 */
function formatMoney(value: number): string {
  const safe = Number.isFinite(value) ? value : 0;
  return `¥${Math.round(safe).toLocaleString("zh-CN")}`;
}

/**
 * 真实数据映射：只读 classicWorkbench(state)，空/坏 state 返回 null 而不抛。
 * 不补造任何 V6 样张数字；`{}` 由 VM 的兜底给零值，也照实画零。
 */
export function buildCanvasPilotMonthSummary(state: GameState): CanvasPilotMonthSummary | null {
  if (state === null || typeof state !== "object") return null;
  try {
    const vm = classicWorkbench(state);
    const report = vm.left.monthReport;
    const monthIndex = Math.max(0, Math.floor(report.monthIndex));
    return {
      monthIndex,
      periodLabel: `第 ${Math.floor(monthIndex / 12) + 1} 年 · ${(monthIndex % 12) + 1} 月`,
      shopName: vm.topbar.shopName,
      revenueText: report.revenueText,
      targetText: report.targetText,
      progressPct: clampPercent(report.progressPct),
      progressText: report.progressText,
      served: report.served,
      lost: report.lost,
      wagesText: formatMoney(report.wages),
      satisfactionText: report.satisfactionAvg === null ? "—" : String(report.satisfactionAvg),
      gradeText: `${report.gradeLevel} / ${report.gradeMax}`,
      gradeChipLabel: report.gradeChip.label,
      gradeReady: report.grade.ready === true,
      cashText: vm.topbar.stats.cashText,
      trophies: report.trophies.slice(0, 2).map((t) => ({
        name: t.name,
        display: t.display,
        pct: clampPercent(t.pct),
        earned: t.earned === true,
      })),
    };
  } catch {
    return null;
  }
}

function fitText(ctx: CanvasPilot2D, text: string, maxWidth: number): string {
  if (maxWidth <= 0) return "";
  if (ctx.measureText(text).width <= maxWidth) return text;
  let out = text;
  while (out.length > 0 && ctx.measureText(`${out}…`).width > maxWidth) out = out.slice(0, -1);
  return out.length > 0 ? `${out}…` : "…";
}

function drawText(
  ctx: CanvasPilot2D,
  text: string,
  x: number,
  y: number,
  font: string,
  color: string,
  align: CanvasTextAlign = "left",
  maxWidth?: number,
): void {
  ctx.font = font;
  ctx.fillStyle = color;
  ctx.textAlign = align;
  ctx.textBaseline = "top";
  ctx.fillText(maxWidth === undefined ? text : fitText(ctx, text, maxWidth), x, y);
}

function drawCard(ctx: CanvasPilot2D, x: number, y: number, w: number, h: number, fill = "#fff8e6"): void {
  ctx.fillStyle = "#c9a26b";
  ctx.fillRect(x + 5, y + 5, w, h);
  ctx.fillStyle = fill;
  ctx.fillRect(x, y, w, h);
  ctx.strokeStyle = "#171820";
  ctx.lineWidth = 4;
  ctx.strokeRect(x + 2, y + 2, w - 4, h - 4);
}

function drawBar(ctx: CanvasPilot2D, x: number, y: number, w: number, h: number, pct: number, color: string): void {
  const safePct = clampPercent(pct);
  ctx.fillStyle = "#e8d6aa";
  ctx.fillRect(x, y, w, h);
  const filled = Math.round((w * safePct) / 100);
  if (filled > 0) {
    ctx.fillStyle = color;
    ctx.fillRect(x, y, filled, h);
  }
  ctx.strokeStyle = "#171820";
  ctx.lineWidth = 2;
  ctx.strokeRect(x + 1, y + 1, Math.max(0, w - 2), Math.max(0, h - 2));
}

function drawStatTile(ctx: CanvasPilot2D, x: number, y: number, w: number, h: number, label: string, value: string): void {
  drawCard(ctx, x, y, w, h);
  drawText(ctx, label, x + 14, y + 12, "20px \"Noto Sans SC\", \"Microsoft YaHei\", sans-serif", "#4b5563");
  drawText(ctx, value, x + 14, y + 44, "bold 30px \"Noto Sans SC\", \"Microsoft YaHei\", sans-serif", "#171820", "left", w - 28);
}

function drawTrophy(ctx: CanvasPilot2D, x: number, y: number, earned: boolean): void {
  ctx.fillStyle = earned ? "#d7a343" : "#c9a26b";
  ctx.fillRect(x + 4, y, 24, 4);
  ctx.fillRect(x + 2, y + 4, 28, 14);
  ctx.fillRect(x, y + 6, 4, 10);
  ctx.fillRect(x + 28, y + 6, 4, 10);
  ctx.fillRect(x + 12, y + 18, 8, 8);
  ctx.fillRect(x + 8, y + 26, 16, 4);
  ctx.fillRect(x + 4, y + 30, 24, 4);
  ctx.fillStyle = "#fff3c4";
  ctx.fillRect(x + 8, y + 6, 6, 4);
}

/**
 * 纯绘制：只看 model，不读 state/时钟/随机数。model=null 时只画“暂无可用月报数据”，
 * 不编造任何数字。固定逻辑尺寸 960×600，由 CSS 等比适配覆盖层。
 */
export function paintCanvasPilot(ctx: CanvasPilot2D, model: CanvasPilotMonthSummary | null): void {
  const W = CANVAS_PILOT_WIDTH;
  const H = CANVAS_PILOT_HEIGHT;
  ctx.fillStyle = "#fbf0cd";
  ctx.fillRect(0, 0, W, H);

  if (model === null) {
    drawCard(ctx, 32, 32, W - 64, H - 64);
    drawText(ctx, "月报摘要", 64, 72, "bold 40px \"Noto Sans SC\", \"Microsoft YaHei\", sans-serif", "#171820");
    drawText(ctx, "暂无可用月报数据", 64, 144, "28px \"Noto Sans SC\", \"Microsoft YaHei\", sans-serif", "#4b5563");
    return;
  }

  // 顶栏
  ctx.fillStyle = "#26303c";
  ctx.fillRect(0, 0, W, 96);
  ctx.fillStyle = "#d7a343";
  ctx.fillRect(0, 90, W, 6);
  ctx.fillStyle = "#bf3a39";
  ctx.fillRect(32, 24, 132, 48);
  drawText(ctx, "月报摘要", 98, 32, "bold 26px \"Noto Sans SC\", \"Microsoft YaHei\", sans-serif", "#fff8e6", "center");
  drawText(ctx, model.periodLabel, 190, 30, "bold 32px \"Noto Sans SC\", \"Microsoft YaHei\", sans-serif", "#fbf0cd", "left", 390);
  if (model.shopName.length > 0) {
    drawText(ctx, model.shopName, 928, 36, "24px \"Noto Sans SC\", \"Microsoft YaHei\", sans-serif", "#fbf0cd", "right", 320);
  }

  // 左列 · 本月营收
  drawCard(ctx, 32, 124, 568, 176);
  drawText(ctx, "本月营收", 56, 140, "22px \"Noto Sans SC\", \"Microsoft YaHei\", sans-serif", "#4b5563");
  drawText(ctx, model.revenueText, 56, 168, "bold 56px \"Noto Sans SC\", \"Microsoft YaHei\", sans-serif", "#171820", "left", 330);
  drawText(ctx, `目标 ${model.targetText}`, 576, 190, "22px \"Noto Sans SC\", \"Microsoft YaHei\", sans-serif", "#4b5563", "right", 170);
  drawText(ctx, `目标进度 ${model.progressText}`, 56, 250, "20px \"Noto Sans SC\", \"Microsoft YaHei\", sans-serif", "#4b5563");
  drawBar(ctx, 56, 274, 520, 14, model.progressPct, "#3d7d50");

  // 左列 · 六格
  const tileW = 178;
  const tileH = 108;
  const colX = [32, 227, 422] as const;
  drawStatTile(ctx, colX[0], 320, tileW, tileH, "出餐", String(model.served));
  drawStatTile(ctx, colX[1], 320, tileW, tileH, "流失", String(model.lost));
  drawStatTile(ctx, colX[2], 320, tileW, tileH, "工资", model.wagesText);
  drawStatTile(ctx, colX[0], 444, tileW, tileH, "满意度", model.satisfactionText);
  drawStatTile(ctx, colX[1], 444, tileW, tileH, "店铺评级", model.gradeText);
  drawStatTile(ctx, colX[2], 444, tileW, tileH, "现金", model.cashText);

  // 右列 · 评级
  drawCard(ctx, 632, 124, 296, 176, model.gradeReady ? "#fff3c4" : "#fff8e6");
  ctx.fillStyle = model.gradeReady ? "#bf3a39" : "#d7a343";
  ctx.fillRect(636, 128, 288, 8);
  drawText(ctx, "店铺评级", 656, 146, "22px \"Noto Sans SC\", \"Microsoft YaHei\", sans-serif", "#4b5563");
  drawText(ctx, model.gradeText, 656, 178, "bold 46px \"Noto Sans SC\", \"Microsoft YaHei\", sans-serif", "#171820", "left", 240);
  if (model.gradeChipLabel.length > 0) {
    drawText(
      ctx,
      model.gradeChipLabel,
      656,
      244,
      "20px \"Noto Sans SC\", \"Microsoft YaHei\", sans-serif",
      model.gradeReady ? "#9d2f31" : "#4b5563",
      "left",
      248,
    );
  }

  // 右列 · 下一枚奖杯（最多两条，VM 只给 nextTrophies 2 条）
  drawCard(ctx, 632, 320, 296, 232);
  drawText(ctx, "下一枚奖杯", 656, 336, "22px \"Noto Sans SC\", \"Microsoft YaHei\", sans-serif", "#4b5563");
  if (model.trophies.length === 0) {
    drawText(ctx, "暂无奖杯进度数据", 656, 388, "22px \"Noto Sans SC\", \"Microsoft YaHei\", sans-serif", "#4b5563", "left", 248);
  } else {
    model.trophies.forEach((trophy, index) => {
      const rowY = 370 + index * 90;
      drawTrophy(ctx, 654, rowY + 6, trophy.earned);
      drawText(ctx, trophy.name, 702, rowY, "bold 22px \"Noto Sans SC\", \"Microsoft YaHei\", sans-serif", "#171820", "left", 200);
      drawText(ctx, trophy.display, 702, rowY + 28, "20px \"Noto Sans SC\", \"Microsoft YaHei\", sans-serif", "#4b5563", "left", 200);
      drawBar(ctx, 702, rowY + 58, 200, 10, trophy.pct, trophy.earned ? "#3d7d50" : "#d7a343");
    });
  }

  drawText(ctx, "只读月报 · 来自当前存档", 32, 574, "16px \"Noto Sans SC\", \"Microsoft YaHei\", sans-serif", "#6b5b45");
}

export interface MountClassicCanvasPilotOptions {
  /** 接线侧的显式开关；还要 query 的 `canvasPilot` 也打开才生效。 */
  enabled: boolean;
  /** 测试注入；缺省读宿主窗口 location.search。 */
  search?: string;
}

export interface ClassicCanvasPilotHandle {
  /** 开关是否实际打开（enabled && query flag）。 */
  readonly enabled: boolean;
  /** canvas 是否拿到 2D 上下文并已把覆盖层挂到 body。 */
  readonly mounted: boolean;
  /** 用当前 state 重画；modal 未开/不在账本页时不画、不显示。 */
  update(state: GameState | null | undefined): void;
  /** 重新判断可见性与几何；resize / hidden 属性变化会自动调用。 */
  sync(): void;
  /** 拆除覆盖层与监听；DOM 账本不动。 */
  destroy(): void;
}

const offHandle: ClassicCanvasPilotHandle = Object.freeze({
  enabled: false,
  mounted: false,
  update: (_state: GameState | null | undefined): void => {},
  sync: (): void => {},
  destroy: (): void => {},
});

const unsupportedHandle: ClassicCanvasPilotHandle = Object.freeze({
  enabled: true,
  mounted: false,
  update: (_state: GameState | null | undefined): void => {},
  sync: (): void => {},
  destroy: (): void => {},
});

function findPanelModal(host: HTMLElement, doc: Document): HTMLElement | null {
  try {
    if (host.matches(".modal")) return host;
    // #hud 里还有事件单 / 打烊单 / 设置三个隐藏的 .modal；必须按「未隐藏且带主面板页签或 pane」
    // 去找真正的面板弹层，不能拿 querySelector 的第一个（那是 hidden 的事件单，会永远不显示）。
    const all: HTMLElement[] = [];
    // 轻量测试夹具可能只实现 querySelector（没有 querySelectorAll）；有就全取，没有就退回第一个。
    if (typeof host.querySelectorAll === "function") {
      all.push(...Array.from(host.querySelectorAll<HTMLElement>(".modal")));
    } else {
      const one = host.querySelector?.(".modal") as HTMLElement | null;
      if (one) all.push(one);
    }
    if (typeof doc.querySelectorAll === "function") {
      all.push(...Array.from(doc.querySelectorAll<HTMLElement>(".modal")));
    }
    for (const m of all) {
      if (m.hidden) continue;
      if (m.querySelector(".mtabs") || m.querySelector("[data-pane]")) return m;
    }
    for (const m of all) if (!m.hidden) return m;
    return all[0] ?? null;
  } catch {
    return null;
  }
}

/**
 * 挂载试点。host 传 `#hud`（含 panels 的 `.modal`）或直接传 `.modal` 元素。
 * 必须在 panels 已经建好之后调用（mountPanels 返回后）；W0 在 refresh() 里调用 update(state)。
 */
export function mountClassicCanvasPilot(
  host: HTMLElement,
  options: MountClassicCanvasPilotOptions,
): ClassicCanvasPilotHandle {
  if (!host || !host.ownerDocument) return offHandle;
  const doc = host.ownerDocument;
  const search = options.search ?? doc.defaultView?.location?.search ?? "";
  if (options.enabled !== true || !parseCanvasPilotFlag(search)) return offHandle;

  let canvas: HTMLCanvasElement | null = null;
  let ctx: CanvasRenderingContext2D | null = null;
  try {
    canvas = doc.createElement("canvas");
    canvas.width = CANVAS_PILOT_WIDTH;
    canvas.height = CANVAS_PILOT_HEIGHT;
    ctx = canvas.getContext("2d");
  } catch {
    ctx = null;
  }
  if (!canvas || !ctx) return unsupportedHandle;

  const mountRoot = doc.body ?? doc.documentElement;
  if (!mountRoot) return unsupportedHandle;

  const frame = doc.createElement("div");
  frame.className = PILOT_CLASS;
  frame.setAttribute(PILOT_ATTR, PILOT_SCOPE);
  frame.setAttribute("aria-hidden", "true");
  frame.hidden = true;

  canvas.className = "classic-canvas-pilot-canvas";
  canvas.setAttribute("aria-hidden", "true");
  frame.appendChild(canvas);
  mountRoot.appendChild(frame);

  let lastState: GameState | null = null;
  let destroyed = false;
  let observer: MutationObserver | null = null;

  const hide = (): void => {
    frame.hidden = true;
  };

  const syncNow = (): void => {
    if (destroyed) return;
    if (!lastState) {
      hide();
      return;
    }
    const modal = findPanelModal(host, doc);
    if (!modal || modal.hidden) {
      hide();
      return;
    }
    const others = doc.querySelectorAll<HTMLElement>(".modal");
    for (const other of Array.from(others)) {
      if (other !== modal && !other.hidden) {
        hide();
        return;
      }
    }
    const pane = modal.querySelector<HTMLElement>('[data-pane="ledger"]');
    if (!pane || pane.hidden) {
      hide();
      return;
    }
    const body = modal.querySelector<HTMLElement>(".modalbody");
    if (!body) {
      hide();
      return;
    }
    const model = buildCanvasPilotMonthSummary(lastState);
    if (!model) {
      hide();
      return;
    }
    try {
      paintCanvasPilot(ctx, model);
    } catch {
      hide();
      return;
    }
    const rect = body.getBoundingClientRect();
    if (!(rect.width > 0) || !(rect.height > 0)) {
      hide();
      return;
    }
    frame.style.left = `${Math.max(0, Math.round(rect.left))}px`;
    frame.style.top = `${Math.max(0, Math.round(rect.top))}px`;
    frame.style.width = `${Math.round(rect.width)}px`;
    frame.style.height = `${Math.round(rect.height)}px`;
    frame.hidden = false;
  };

  const sync = (): void => {
    if (destroyed) return;
    try {
      syncNow();
    } catch {
      hide();
    }
  };

  const update = (state: GameState | null | undefined): void => {
    lastState = state ?? null;
    sync();
  };

  const win = doc.defaultView;
  const onResize = (): void => sync();
  try {
    win?.addEventListener("resize", onResize);
    win?.visualViewport?.addEventListener("resize", onResize);
  } catch {
    // 环境无事件目标时只靠手动 sync。
  }
  try {
    const ObserverCtor = win?.MutationObserver;
    if (ObserverCtor) {
      observer = new ObserverCtor(() => sync());
      observer.observe(host, { attributes: true, attributeFilter: ["hidden"], subtree: true });
    }
  } catch {
    observer = null;
  }

  const destroy = (): void => {
    if (destroyed) return;
    destroyed = true;
    hide();
    try {
      observer?.disconnect();
    } catch {
      // 忽略拆除失败
    }
    observer = null;
    try {
      win?.removeEventListener("resize", onResize);
      win?.visualViewport?.removeEventListener("resize", onResize);
    } catch {
      // 忽略拆除失败
    }
    try {
      if (frame.parentNode) frame.parentNode.removeChild(frame);
    } catch {
      // 已不在 DOM
    }
  };

  return {
    enabled: true,
    get mounted(): boolean {
      return !destroyed && frame.parentNode !== null;
    },
    update,
    sync,
    destroy,
  };
}
