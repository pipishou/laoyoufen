/*
  批 MB94′ 晚报小报 · 版式（纯函数）：给模型和量尺，返回 1080×1440 的块位，不碰 DOM。
  量尺由 Canvas 的真实 ctx.measureText 注入；单测可以注入确定性字符宽度量尺。
  约束：所有文本块的 bbox 都在安全边距 56 内、互不相交；超长文本先折行/缩字号，仍放不下就抛错不画。
*/
import { POSTER_COLORS, type PosterModel } from "./posterModel";

export const POSTER_WIDTH = 1080;
export const POSTER_HEIGHT = 1440;
export const POSTER_MARGIN = 56;
export const POSTER_FONT_STACK = '"Laoyou Pixel", SimSun, serif';
export const POSTER_FOOTER_TEXT = "老友粉店 · 今日一纸，收好慢慢看";

export type PosterBlockId =
  | "kicker"
  | "dateLabel"
  | "masthead"
  | "shopName"
  | "dishKicker"
  | "topDish"
  | "topDishCount"
  | "revenueLabel"
  | "revenueValue"
  | "amoLabel"
  | "amoLine"
  | "footer";

export interface PosterBlock {
  readonly id: PosterBlockId;
  readonly text: string;
  readonly lines: readonly string[];
  readonly x: number;
  readonly y: number;
  readonly w: number;
  readonly h: number;
  readonly fontPx: number;
  readonly lineHeight: number;
  readonly color: string;
  readonly align: "left" | "center";
}

export interface PosterLayout {
  readonly width: typeof POSTER_WIDTH;
  readonly height: typeof POSTER_HEIGHT;
  readonly blocks: readonly PosterBlock[];
  readonly art: { readonly x: number; readonly y: number; readonly w: number; readonly h: number };
}

/** 量尺签名：返回 text 在 fontPx 字号的绘制宽度（像素）。 */
export type PosterMeasure = (text: string, fontPx: number) => number;

export function posterFont(fontPx: number): string {
  return `900 ${fontPx}px ${POSTER_FONT_STACK}`;
}

export function layoutPoster(model: PosterModel, measure: PosterMeasure): PosterLayout {
  const W = POSTER_WIDTH;
  const H = POSTER_HEIGHT;
  const M = POSTER_MARGIN;
  const innerW = W - M * 2;
  const blocks: PosterBlock[] = [];
  const safeMeasure = (text: string, fontPx: number): number => {
    const n = measure(text, fontPx);
    if (!Number.isFinite(n) || n < 0) throw new Error("poster-measure");
    return n;
  };

  function wrap(text: string, fontPx: number, maxWidth: number, maxLines: number): string[] | null {
    const chars = [...text];
    const lines: string[] = [];
    let cur = "";
    for (const ch of chars) {
      const cand = cur + ch;
      if (safeMeasure(cand, fontPx) <= maxWidth || cur === "") {
        cur = cand;
      } else {
        lines.push(cur);
        cur = ch;
        if (lines.length >= maxLines) return null;
      }
    }
    if (cur !== "") lines.push(cur);
    // 避头尾：别让最后一行只剩孤零零的句号/引号；从前一行挪一个字下来陪它（仍须放得下）。
    const tailPunct = /^[。，、；：！？）」』】…]+$/;
    if (lines.length >= 2 && tailPunct.test(lines[lines.length - 1])) {
      const prev = [...lines[lines.length - 2]];
      const last = [...lines[lines.length - 1]];
      if (prev.length > 1) {
        const moved = prev.pop() as string;
        const candidate = moved + last.join("");
        if (safeMeasure(candidate, fontPx) <= maxWidth) {
          lines[lines.length - 2] = prev.join("");
          lines[lines.length - 1] = candidate;
        }
      }
    }
    if (lines.length === 0 || lines.length > maxLines) return null;
    if (lines.some((l) => safeMeasure(l, fontPx) > maxWidth + 0.01)) return null;
    return lines;
  }

  function widthOf(lines: readonly string[], fontPx: number): number {
    let w = 0;
    for (const l of lines) w = Math.max(w, safeMeasure(l, fontPx));
    return Math.ceil(w);
  }

  function push(
    id: PosterBlockId,
    text: string,
    lines: readonly string[],
    fontPx: number,
    lineHeight: number,
    y: number,
    color: string,
    mode: "left" | "center" | "right",
  ): PosterBlock {
    const w = widthOf(lines, fontPx);
    if (w > innerW + 1) throw new Error(`poster-overflow:${id}`);
    const x = mode === "left" ? M : mode === "right" ? W - M - w : Math.round((W - w) / 2);
    const h = lines.length * lineHeight;
    const b: PosterBlock = { id, text, lines, x, y, w, h, fontPx, lineHeight, color, align: mode === "center" ? "center" : "left" };
    blocks.push(b);
    return b;
  }

  /** 单行文字：能从 max 放到 min 找到不超宽的字号；找不到返回 null。 */
  function fitSingle(text: string, maxFont: number, minFont: number, maxWidth: number): { fontPx: number } | null {
    for (let px = maxFont; px >= minFont; px -= 2) {
      if (safeMeasure(text, px) <= maxWidth) return { fontPx: px };
    }
    return null;
  }

  // 顶栏：左刊头小字，右「第 N 天」。
  const kickerText = "老友粉店 · 每日晚报";
  const kickerFit = fitSingle(kickerText, 30, 24, innerW) ?? { fontPx: 24 };
  const kicker = push("kicker", kickerText, [kickerText], kickerFit.fontPx, 36, M, POSTER_COLORS.ink, "left");

  const dateFit = fitSingle(model.dateLabel, 32, 24, innerW) ?? { fontPx: 24 };
  const date = push("dateLabel", model.dateLabel, [model.dateLabel], dateFit.fontPx, 38, M + 2, POSTER_COLORS.ink, "right");

  const mastheadText = "老友晚报";
  const mastheadFont = 176;
  const mastheadLine = Math.round(mastheadFont * 1.2);
  const mastheadY = Math.max(kicker.y + kicker.h, date.y + date.h) + 8;
  const masthead = push("masthead", mastheadText, [mastheadText], mastheadFont, mastheadLine, mastheadY, POSTER_COLORS.brick, "center");

  // 店名（模型已校验 2–12 码点；放不下就逐级缩到 72 再试，仍不行抛错）。
  const shopFit = fitSingle(model.shopName, 54, 30, innerW);
  const shopSize = shopFit?.fontPx ?? 30;
  const shopLine = Math.round(shopSize * 1.18);
  const shopName = push("shopName", model.shopName, [model.shopName], shopSize, shopLine, masthead.y + masthead.h + 24, POSTER_COLORS.ink, "center");

  // 头牌区。
  const dishKickerText = "今日头牌";
  const dishKickerSize = 30;
  const dishKickerLine = 36;
  const dishKicker = push("dishKicker", dishKickerText, [dishKickerText], dishKickerSize, dishKickerLine, shopName.y + shopName.h + 22, POSTER_COLORS.brick, "left");

  let topSize = 0;
  let topLines: string[] | null = null;
  // 先尝试单行（大字），最短能放到 72；再允许两行（76 起，最小 44）。
  for (let px = 118; px >= 72; px -= 2) {
    if (safeMeasure(model.topDish, px) <= innerW) {
      topSize = px;
      topLines = [model.topDish];
      break;
    }
  }
  if (!topLines) {
    for (let px = 76; px >= 44; px -= 2) {
      const r = wrap(model.topDish, px, innerW, 2);
      if (r && r.length <= 2) {
        topSize = px;
        topLines = r;
        break;
      }
    }
  }
  if (!topLines) throw new Error("poster-overflow:topDish");
  const topLine = Math.round(topSize * 1.18);
  const topDish = push("topDish", model.topDish, topLines, topSize, topLine, dishKicker.y + dishKicker.h + 4, POSTER_COLORS.ink, "center");

  const countText = `${model.topDishCount} 碗`;
  const countFit = fitSingle(countText, 44, 28, innerW) ?? { fontPx: 28 };
  const countLine = Math.round(countFit.fontPx * 1.24);
  const topDishCount = push("topDishCount", countText, [countText], countFit.fontPx, countLine, topDish.y + topDish.h + 4, POSTER_COLORS.brick, "center");

  // 进账账框：标签 + 大数字（框是装饰，不属于文字块；文字在框内左起 24 像素）。
  const boxX = M;
  const boxW = innerW;
  const boxPad = 24;
  const revLabelText = "今日进账 · 元";
  const revLabelSize = 30;
  const revLabelLine = 36;
  const revLabelY = topDishCount.y + topDishCount.h + 24;
  const revLabel = push("revenueLabel", revLabelText, [revLabelText], revLabelSize, revLabelLine, revLabelY, POSTER_COLORS.ink, "left");
  // 重新定位到框内：push 给了证据兼容的 M 位置，账框文字整体右移 pad。
  // （重排块对象字段为可写后调整 x。）
  (revLabel as { x: number }).x = boxX + boxPad;
  const revText = `¥${model.revenue}`;
  const revFit = fitSingle(revText, 78, 30, boxW - boxPad * 2) ?? { fontPx: 30 };
  const revLine = Math.round(revFit.fontPx * 1.2);
  const revY = revLabel.y + revLabel.h + 2;
  const revValue = push("revenueValue", revText, [revText], revFit.fontPx, revLine, revY, POSTER_COLORS.brick, "left");
  (revValue as { x: number }).x = boxX + boxPad;

  // 插画区（右下 / 下方），版式上独占 200 高。
  const art = { x: (W - 500) / 2, y: revValue.y + revValue.h + 28, w: 500, h: 200 };

  // 阿莫记得（来自 MB93′ 固定句，最多 3 行）。
  const amoLabelText = "阿莫记得";
  const amoLabelSize = 30;
  const amoLabelLine = 36;
  const amoLabel = push("amoLabel", amoLabelText, [amoLabelText], amoLabelSize, amoLabelLine, art.y + art.h + 14, POSTER_COLORS.brick, "left");
  const amoText = `「${model.amoLine}」`;
  const amoFont = 40;
  const amoLines = wrap(amoText, amoFont, innerW, 3) ?? wrap(model.amoLine, amoFont, innerW, 3);
  if (!amoLines) throw new Error("poster-overflow:amoLine");
  const amoLineHeight = Math.round(amoFont * 1.25);
  const amoLine = push("amoLine", model.amoLine, amoLines, amoFont, amoLineHeight, amoLabel.y + amoLabel.h + 4, POSTER_COLORS.ink, "left");

  // 页脚固定贴底：底部正好落在安全边距上。
  const footerSize = 24;
  const footerLine = 28;
  const footerY = H - M - footerLine;
  const footer = push("footer", POSTER_FOOTER_TEXT, [POSTER_FOOTER_TEXT], footerSize, footerLine, footerY, POSTER_COLORS.douchi, "center");

  if (amoLine.y + amoLine.h > footer.y - 6) throw new Error("poster-overflow:footer-gap");

  return { width: W, height: H, blocks, art };
}
