/*
  批 MB94′ 晚报小报 · 纯 Canvas 2D 绘制（1080×1440）。
  - 输入只来自 PosterModel + 共享 PALETTE；无 DOM 事件、无网络、无图片/字体外部请求。
  - 先校验画布尺寸，再取 2D 上下文，再算版式；任何一环失败抛 PosterRenderError，由浮层整模块安全提示。
  - 全部用 fillRect / strokeRect / fillText（无渐变、无阴影 API、无随机、无时钟）。
*/
import { POSTER_COLORS, type PosterModel } from "./posterModel";
import {
  POSTER_HEIGHT,
  POSTER_MARGIN,
  POSTER_WIDTH,
  layoutPoster,
  posterFont,
  type PosterBlock,
  type PosterLayout,
  type PosterMeasure,
} from "./posterLayout";

export class PosterRenderError extends Error {
  readonly code: string;
  constructor(code: string, message?: string) {
    super(message ? `${code}: ${message}` : code);
    this.name = "PosterRenderError";
    this.code = code;
  }
}

export interface PosterMeasureContext {
  font: string;
  measureText(text: string): { width: number };
}

export function posterMeasureFrom(ctx: PosterMeasureContext): PosterMeasure {
  return (text: string, fontPx: number): number => {
    ctx.font = posterFont(fontPx);
    const m = ctx.measureText(text);
    return m && typeof m.width === "number" ? m.width : 0;
  };
}

/** FNV-1a 32 位：由模型字段确定性派生纸张纹理/配料的轻微变化。 */
export function posterSeed(model: PosterModel): number {
  const s = [model.shopName, model.day, model.topDish, model.topDishCount, model.revenue, model.amoLine, model.dateLabel, model.theme].join("\u0001");
  let h = 0x811c9dc5;
  for (const ch of s) {
    h ^= ch.codePointAt(0) ?? 0;
    h = Math.imul(h, 0x01000193) >>> 0;
  }
  return h >>> 0;
}

function hashStep(seed: number, i: number): number {
  return (Math.imul(seed ^ Math.imul(i + 1, 0x9e3779b1), 0x85ebca6b) >>> 0);
}

export function drawPoster(canvas: HTMLCanvasElement, model: PosterModel): PosterLayout {
  if (!canvas || typeof canvas !== "object") throw new PosterRenderError("no-canvas");
  if (canvas.width !== POSTER_WIDTH || canvas.height !== POSTER_HEIGHT) {
    throw new PosterRenderError("bad-size", `canvas must be ${POSTER_WIDTH}x${POSTER_HEIGHT}`);
  }
  if (typeof canvas.getContext !== "function") throw new PosterRenderError("no-context");
  let ctx: CanvasRenderingContext2D | null;
  try {
    ctx = canvas.getContext("2d") as CanvasRenderingContext2D | null;
  } catch (err) {
    throw new PosterRenderError("no-context", err instanceof Error ? err.message : String(err));
  }
  if (!ctx) throw new PosterRenderError("no-context");
  try {
    return paint(ctx, model);
  } catch (err) {
    if (err instanceof PosterRenderError) throw err;
    throw new PosterRenderError("draw-failed", err instanceof Error ? err.message : String(err));
  }
}

function paint(ctx: CanvasRenderingContext2D, model: PosterModel): PosterLayout {
  const W = POSTER_WIDTH;
  const H = POSTER_HEIGHT;
  const M = POSTER_MARGIN;
  const innerW = W - M * 2;
  const C = POSTER_COLORS;
  const seed = posterSeed(model);
  const layout = layoutPoster(model, posterMeasureFrom(ctx as unknown as PosterMeasureContext));
  const byId = new Map<string, PosterBlock>();
  for (const b of layout.blocks) byId.set(b.id, b);
  const block = (id: string): PosterBlock => {
    const b = byId.get(id);
    if (!b) throw new PosterRenderError("layout-missing", id);
    return b;
  };
  const rect = (x: number, y: number, w: number, h: number, color: string): void => {
    ctx.fillStyle = color;
    ctx.fillRect(Math.round(x), Math.round(y), Math.round(w), Math.round(h));
  };
  const frame = (x: number, y: number, w: number, h: number, color: string, lw: number): void => {
    ctx.strokeStyle = color;
    ctx.lineWidth = lw;
    ctx.strokeRect(Math.round(x), Math.round(y), Math.round(w), Math.round(h));
  };
  const disc = (cx: number, cy: number, rx: number, ry: number, color: string): void => {
    const step = 8;
    for (let dy = -ry; dy < ry; dy += step) {
      const mid = dy + step / 2;
      const k = Math.sqrt(Math.max(0, 1 - (mid * mid) / (ry * ry)));
      const half = Math.round((rx * k) / step) * step;
      if (half > 0) rect(cx - half, cy + dy, half * 2, step, color);
    }
  };

  // 1. 纸张底色 + 极淡的像素纸纹（颜色全部来自 PALETTE；相位由模型 FNV 派生）。
  rect(0, 0, W, H, C.paper);
  ctx.fillStyle = C.paperDark;
  const phase = seed % 4;
  for (let row = 0, y = 22; y < H - 18; y += 26, row += 1) {
    for (let col = 0, x = 20 + ((row + phase) % 2) * 13; x < W - 18; x += 26, col += 1) {
      if ((seed + col * 13 + row * 7) % 5 === 0) ctx.fillRect(x + ((seed >>> 3) & 3), y + ((seed >>> 5) & 3), 2, 2);
    }
  }

  // 2. 双线报框。
  frame(26, 26, W - 52, H - 52, C.ink, 4);
  frame(38, 38, W - 76, H - 76, C.shadow, 2);

  // 3. 各文字块的后方装饰（都在字之前画，字始终最上层）。
  const masthead = block("masthead");
  const kicker = block("kicker");
  const date = block("dateLabel");
  const shop = block("shopName");
  const dishKicker = block("dishKicker");
  const topDish = block("topDish");
  const topCount = block("topDishCount");
  const revLabel = block("revenueLabel");
  const revValue = block("revenueValue");
  const amoLabel = block("amoLabel");
  const amoLine = block("amoLine");
  const footer = block("footer");

  // 刊头小字下的小横线。
  rect(kicker.x, kicker.y + kicker.h + 2, kicker.w, 3, C.ink);
  // 「第 N 天」日报日期章：芥末黄底 + 墨线边。
  rect(date.x - 14, date.y - 5, date.w + 28, date.h + 8, C.mustard);
  frame(date.x - 14, date.y - 5, date.w + 28, date.h + 8, C.ink, 3);
  // 报头下的砖红双线。
  const mastRuleY = masthead.y + masthead.h + 4;
  rect(M, mastRuleY, innerW, 4, C.ink);
  rect(M, mastRuleY + 9, innerW, 2, C.brick);

  // 店名两侧的砖红小方块（只有离边距够远才画）。
  if (shop.x - M > 34) {
    rect(shop.x - 26, shop.y + Math.round(shop.h / 2) - 4, 9, 9, C.brick);
    rect(shop.x + shop.w + 17, shop.y + Math.round(shop.h / 2) - 4, 9, 9, C.brick);
  }
  // 头牌小标题右边的延长线。
  rect(dishKicker.x + dishKicker.w + 16, dishKicker.y + Math.round(dishKicker.h / 2) - 1, W - M - (dishKicker.x + dishKicker.w + 16), 3, C.brick);

  // 头牌碗数：芥末黄像素牌。
  rect(topCount.x - 18, topCount.y - 2, topCount.w + 36, topCount.h + 4, C.mustard);
  frame(topCount.x - 18, topCount.y - 2, topCount.w + 36, topCount.h + 4, C.ink, 3);

  // 进账账框：纸深底墨线框，标签下方一条点线。
  const boxX = M;
  const boxY = revLabel.y - 14;
  const boxH = revValue.y + revValue.h + 14 - boxY;
  rect(boxX, boxY, innerW, boxH, C.paperDark);
  frame(boxX, boxY, innerW, boxH, C.ink, 4);
  frame(boxX + 5, boxY + 5, innerW - 10, boxH - 10, C.shadow, 1);
  const dashY = revLabel.y + revLabel.h + 2;
  for (let x = revLabel.x; x < boxX + innerW - 24; x += 18) {
    rect(x, dashY, 9, 2, C.shadow);
  }
  // 账框四角的小票缺口（纸色小方块，像素票根感）。
  rect(boxX - 5, boxY + Math.round(boxH / 2) - 5, 10, 10, C.paper);
  rect(boxX + innerW - 5, boxY + Math.round(boxH / 2) - 5, 10, 10, C.paper);

  // 阿莫记得：左竖线 + 小标题下砖红短线。
  rect(amoLabel.x - 18, amoLabel.y + 2, 5, amoLine.y + amoLine.h - amoLabel.y - 6, C.brick);
  rect(amoLabel.x, amoLabel.y + amoLabel.h - 4, Math.min(amoLabel.w, 128), 4, C.brick);

  // 页脚上方的细线与居中砖红点。
  rect(M, footer.y - 14, innerW, 2, C.shadow);
  rect(W / 2 - 5, footer.y - 20, 10, 10, C.brick);

  // 4. 插画：一碗老友粉的像素画（全部 8px 网格；无外部图）。
  const art = layout.art;
  const cx = art.x + art.w / 2;
  const topY = art.y + 72;
  // 汤碗后面的小太阳（芥末黄），由 seed 决定上下 1 格的位置。
  const sunY = art.y + 42 + ((seed >>> 7) % 3 - 1) * 8;
  disc(cx + 128, sunY, 28, 28, C.mustard);
  disc(cx + 128, sunY, 16, 16, C.warmOrange);

  // 热气：三缕 8px 像素汽，高度由 seed 决定（在碗上方，不遮字）。
  const steamBase = topY - 40;
  for (let i = 0; i < 3; i += 1) {
    const sx = cx - 88 + i * 64 + ((hashStep(seed, i) & 1) * 8 - 4);
    const puffs = 3 + (hashStep(seed, i + 5) % 4);
    for (let j = 0; j < puffs; j += 1) {
      const wobble = ((j + i + ((seed >>> 4) & 1)) % 2) * 8;
      rect(sx + wobble - 4, steamBase - j * 12, 8, 8, j === puffs - 1 ? C.paperDark : C.shadow);
    }
  }

  // 碗底影子。
  disc(cx, topY + 98, 164, 16, C.shadow);
  rect(cx - 90, topY + 112, 180, 8, C.shadow);

  // 碗身：上宽下窄的阶梯像素碗（暖木色 + 砖红腰线）。
  for (let j = 0; j <= 10; j += 1) {
    const half = (20 - Math.round(j * 0.7)) * 8;
    const c = j >= 4 && j <= 6 ? C.brick : j >= 9 ? C.douchi : C.wood;
    rect(cx - half, topY + j * 8, half * 2, 8, c);
  }
  // 高光条（左上两格）。
  rect(cx - 136, topY + 16, 24, 8, C.mustard);
  // 碗脚。
  rect(cx - 88, topY + 88, 176, 8, C.douchi);
  rect(cx - 64, topY + 96, 128, 8, C.wood);

  // 汤面：辣椒红外圈 + 暖橙汤底。
  const soupY = topY - 14;
  disc(cx, soupY, 160, 16, C.chili);
  disc(cx, soupY, 144, 12, C.warmOrange);

  // 河粉：几段米白扁条（位置由 seed 轻微错位）。
  for (let i = 0; i < 6; i += 1) {
    const ox = ((hashStep(seed, i + 11) % 5) - 2) * 8;
    const nx = cx - 112 + i * 40 + ox;
    rect(nx, soupY - 8 + (i % 2) * 8, 32, 8, C.riceWhite);
    rect(nx + 16, soupY - 8 + ((i + 1) % 2) * 8, 24, 8, C.riceWhite);
  }
  // 酸笋（芥末黄小丁）、豆豉（深褐小丁）、葱花（竹绿小丁）、肉片（粉褐小片）。
  const garnish: Array<[number, number, string]> = [
    [-112, 0, C.mustard],
    [-48, -8, C.bamboo],
    [24, 0, C.porkOffal],
    [88, -8, C.mustard],
    [128, 0, C.bamboo],
    [-72, 4, C.porkOffal],
    [56, 4, C.douchi],
    [-16, 4, C.bamboo],
    [104, 4, C.douchi],
    [-96, -4, C.douchi],
    [4, -6, C.porkOffal],
    [72, -4, C.bamboo],
  ];
  const rot = seed % garnish.length;
  for (let k = 0; k < garnish.length; k += 1) {
    const g = garnish[(k + rot) % garnish.length];
    rect(cx + g[0], soupY + g[1], 8, 8, g[2]);
  }

  // 筷子：两根木色像素筷斜靠在碗右侧（在插画区内）。
  for (let k = 0; k < 12; k += 1) {
    rect(cx + 150 + k * 4, topY - 40 + k * 8, 8, 18, C.wood);
    rect(cx + 162 + k * 4, topY - 34 + k * 8, 6, 16, C.douchi);
  }

  // 5. 最后画所有文字块（报头带一层阴影，其余单层）。
  ctx.textBaseline = "top";
  ctx.textAlign = "left";
  const drawBlock = (b: PosterBlock, color: string, dx: number, dy: number): void => {
    ctx.fillStyle = color;
    ctx.font = posterFont(b.fontPx);
    for (let i = 0; i < b.lines.length; i += 1) {
      const line = b.lines[i];
      const lw = ctx.measureText(line).width;
      const lx = b.align === "center" ? Math.round(b.x + (b.w - lw) / 2) : b.x;
      ctx.fillText(line, lx + dx, b.y + i * b.lineHeight + dy);
    }
  };
  for (const b of layout.blocks) {
    if (b.id === "masthead") drawBlock(b, C.shadow, 5, 5);
    drawBlock(b, b.color, 0, 0);
  }
  // 让 TS 知道已校验的块被使用（不产生运行时输出）。
  void topDish;

  return layout;
}
