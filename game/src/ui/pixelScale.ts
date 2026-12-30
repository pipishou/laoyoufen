/**
 * 批 MB109′（P1433）· 像素画布 / 像素背景的整数与半倍整数缩放策略。
 *
 * 纯函数模块（不碰 DOM、不碰 sim），给两类像素源共用：
 *   - 游戏画布 `#game canvas`：位图 512×384（4:3），竖屏 CSS 盒 576×(pd-canvas-h) 舞台 px；
 *   - classic V5 背景 `.classic-v5-bg`：位图 720×450（16:10 像素画），竖屏 CSS 盒 576×360 舞台 px。
 *
 * 背景：MB107′ 的 p1433 报告把 `#game canvas` 的 rect/attr 直接相除，得到 sy≈1.45 的
 * 「非等比拉伸」结论；但 mobile.css 已给竖屏 canvas 设了 `object-fit: cover`，
 * 浏览器是等比放大后裁掉左右，不是拉长（合成对照见 runs/W0-mb109/p1433-notes.md）。
 * 现行的 cover 盒宽高比不一致，却仍是「等比内容」。
 *
 * 这里不引入 transform（独立合成层会让帧差门时红时不红，见 classic-v5.css 的注释），
 * 只提供可测的缩放判定：
 *   - `containFit`：整幅可见的最小倍数（contain）；
 *   - `coverFit`：铺满盒子的最大倍数（cover，会裁边）；
 *   - `integerScaleSteps`：不超过 fit 的整数倍档（1×、2×…）；
 *   - `halfScaleSteps`：不超过 fit 的半倍整数档（0.5×、1×、1.5×…）；
 *   - `planPixelScale`：按模式（contain / half / integer）给出最终倍数与说明；
 *     `integer` 模式没有 ≥1× 档可用时**不伪造**，保持 contain 并标注 fallback。
 *
 * 360 宽竖屏下 720 源宽的背景 fit 恰为 0.5×（精确半倍）；390 / 412 分别是
 * 0.5417× / 0.5722×（非整数 contain），标签如实写 contain，不写假「整数倍」。
 */

export type PixelFitMode = "default" | "contain" | "half" | "integer";
export type PixelScaleKind = "integer" | "half" | "fractional";

export interface PixelFitPlan {
  mode: Exclude<PixelFitMode, "default">;
  /** 整幅可见的 contain 倍数（未吸附） */
  fit: number;
  /** 实际采用的倍数：integer / half 模式下为向下吸附后的档位；无档可用时为 fit */
  scale: number;
  /** 是否真的向下吸附了（档位严格小于 fit） */
  snapped: boolean;
  kind: PixelScaleKind;
  /** 给探针 / 面板直接显示的中文说明 */
  label: string;
}

export interface FitScaleLabelOptions {
  /** true 时追加「无 ≥1× 整数档，保持 contain」（integer 模式回退用） */
  fallback?: boolean;
}

const EPS = 1e-6;
/** 判定「整数 / 半倍」时的绝对容差（0.5% 以内算半倍，0.2% 以内算整数） */
const KIND_EPS = 0.002;

function positiveAll(...nums: number[]): boolean {
  return nums.every((n) => Number.isFinite(n) && n > 0);
}

/** contain 倍数：整幅像素源完整放进盒子的最大等比缩放；尺寸非法返回 0 */
export function containFit(srcW: number, srcH: number, boxW: number, boxH: number): number {
  if (!positiveAll(srcW, srcH, boxW, boxH)) return 0;
  return Math.min(boxW / srcW, boxH / srcH);
}

/** cover 倍数：铺满盒子的最小等比缩放（会裁边）；尺寸非法返回 0 */
export function coverFit(srcW: number, srcH: number, boxW: number, boxH: number): number {
  if (!positiveAll(srcW, srcH, boxW, boxH)) return 0;
  return Math.max(boxW / srcW, boxH / srcH);
}

/** 不超过 fit 的最大半倍整数档（0.5、1、1.5、2…）；fit ≤ 0 返回 0 */
export function halfStepFloor(fit: number): number {
  if (!(Number.isFinite(fit) && fit > 0)) return 0;
  return Math.floor(fit * 2 + EPS) / 2;
}

/** 不超过 fit 的全部整数倍档（升序）；当前竖屏手机下为 []（576 < 720） */
export function integerScaleSteps(srcW: number, srcH: number, boxW: number, boxH: number): number[] {
  const max = Math.floor(containFit(srcW, srcH, boxW, boxH) + EPS);
  const out: number[] = [];
  for (let n = 1; n <= max; n++) out.push(n);
  return out;
}

/** 不超过 fit 的全部半倍整数档（升序）：0.5、1、1.5… */
export function halfScaleSteps(srcW: number, srcH: number, boxW: number, boxH: number): number[] {
  const max = Math.floor(containFit(srcW, srcH, boxW, boxH) * 2 + EPS);
  const out: number[] = [];
  for (let n = 1; n <= max; n++) out.push(n / 2);
  return out;
}

/** 把实测倍数归类：整数倍 / 半倍 / 非整数 */
export function classifyPixelScale(scale: number, eps = KIND_EPS): PixelScaleKind {
  if (!(Number.isFinite(scale) && scale > 0)) return "fractional";
  if (Math.abs(scale - Math.round(scale)) <= eps) return "integer";
  const twice = scale * 2;
  if (Math.abs(twice - Math.round(twice)) <= eps * 2) return "half";
  return "fractional";
}

/**
 * 人读标签。非整数时绝不写「整数倍 / 半倍」，只写 contain 与向下最近半倍档。
 * 例：0.5 →「0.5×（精确半倍）」；0.5417 →「0.5417×（contain 非整数；向下最近半倍档 0.5×）」。
 */
export function fitScaleLabel(scale: number, opts: FitScaleLabelOptions = {}): string {
  if (!(Number.isFinite(scale) && scale > 0)) return "0×（尺寸无效）";
  const kind = classifyPixelScale(scale);
  const num = `${Number(scale.toFixed(4))}×`;
  let base: string;
  if (kind === "integer") base = `${num}（整数倍）`;
  else if (kind === "half") base = `${num}（精确半倍）`;
  else base = `${num}（contain 非整数；向下最近半倍档 ${halfStepFloor(scale)}×）`;
  return opts.fallback ? `${base}；无 ≥1× 整数档，保持 contain` : base;
}

/**
 * 按模式给出缩放计划（纯函数）：
 *   - contain：scale = fit；
 *   - half：取 ≤ fit 的最大半倍整数档；
 *   - integer：取 ≤ fit 的最大整数档；一档都没有（fit < 1）时不伪造，保持 fit 并标注 fallback。
 */
export function planPixelScale(
  srcW: number,
  srcH: number,
  boxW: number,
  boxH: number,
  mode: Exclude<PixelFitMode, "default"> = "contain",
): PixelFitPlan {
  const fit = containFit(srcW, srcH, boxW, boxH);
  let scale = fit;
  let snapped = false;
  if (fit > 0 && mode === "half") {
    const step = halfStepFloor(fit);
    if (step > 0) {
      scale = step;
      snapped = step < fit - EPS;
    }
  } else if (fit > 0 && mode === "integer") {
    const step = Math.floor(fit + EPS);
    if (step >= 1) {
      scale = step;
      snapped = step < fit - EPS;
    }
  }
  const kind = classifyPixelScale(scale);
  const fallback = mode === "integer" && kind !== "integer";
  return { mode, fit, scale, snapped, kind, label: fitScaleLabel(scale, { fallback }) };
}

/**
 * 解析 URL 上的 `?pixelFit=`：
 *   contain → 游戏画布改 4:3 contain（完整画面，底部留白在 #game 内）；
 *   half    → classic V5 背景吸附到 0.5× 精确半倍（仅 CSS 规则，见 classic-v5.css 末尾）；
 *   integer → 只登记 html[data-pixel-fit="integer"] 供探针核对，当前竖屏无整数档可用，CSS 不生效。
 * 其他值 / 缺省一律 default（保持现状，零行为变化）。
 */
export function parsePixelFitParam(search: string): PixelFitMode {
  let raw = "";
  try {
    const s = search.startsWith("?") ? search.slice(1) : search;
    raw = new URLSearchParams(s).get("pixelFit") ?? "";
  } catch {
    return "default";
  }
  const v = raw.trim().toLowerCase();
  if (v === "contain" || v === "half" || v === "integer") return v;
  return "default";
}
