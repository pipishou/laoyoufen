/**
 * 双端视口适配（骨架版）。
 *
 * 设计取舍：舞台内部一切坐标仍按 1024×768 写死（hud.css 1160 行都是绝对像素，
 * 内部改坐标系的收益远小于风险），适配只做「整体等比缩放」：
 * 算出一个 --stage-scale，由 CSS 用 transform 同时缩放 canvas 与 HUD，
 * 保证像素对齐、HUD 与画面永不脱层。
 *
 * 不选 Phaser Scale.FIT 的原因：FIT 只缩 canvas，HUD 是独立 DOM，会与画面脱层；
 * 两套缩放再各自对齐，误差会以「点了没反应」的形式出现，最难查。
 */

const STAGE_W = 1024;
const STAGE_H = 768;

/**
 * 竖屏专用舞台尺寸（批 BR′，解 P577）。
 *
 * 为什么必须换尺寸：4:3 塞 9:16 是几何死局 —— 375 宽只能推出 375×281 的舞台，
 * 281/667 = 42%，而且 44 屏幕像素要 120 舞台像素，顶栏 52 高根本塞不下（P555 的根）。
 * 换成 576×1024（9:16）之后，375×667 下 scale = 375/576 = 0.6510，
 * 舞台占满整屏（667 高），44 屏幕像素只要 68 舞台像素 —— 底栏 100 高就够，
 * 于是「把按钮搬到 body 上」那套临时办法在竖屏可以退休了。
 *
 * 为什么是 576 而不是 512：576/1024 = 9:16，与 375×667 同比例 ⇒ 零黑边。
 */
const PORTRAIT_W = 576;
const PORTRAIT_H = 1024;

export type ViewportMode = "desktop" | "tablet" | "phone";
export type StageKind = "landscape" | "portrait";

export interface ViewportInfo {
  scale: number;
  mode: ViewportMode;
  portrait: boolean;
  vw: number;
  vh: number;
  /** 舞台逻辑尺寸（1024×768 或 576×1024） */
  stageW: number;
  stageH: number;
  stage: StageKind;
}

function modeOf(vw: number): ViewportMode {
  if (vw >= 1280) return "desktop";
  if (vw >= 768) return "tablet";
  return "phone";
}

/**
 * 竖屏要不要换舞台（纯函数，可单测）。
 *
 * 判据不是「窄」而是「宽高比」：竖屏且窄于 768 —— 也就是手机竖握。
 * 平板竖屏（768×1024）保持 1024×768 舞台：scale 0.75 时舞台 768×576，
 * 1024 高的屏装得下，上面还有 448 给别的，没必要为它做第二套布局。
 */
export function stageKindFor(vw: number, vh: number): StageKind {
  return vh > vw && vw < 768 ? "portrait" : "landscape";
}

/** 某形态的舞台逻辑尺寸 */
export function stageSizeOf(kind: StageKind): { w: number; h: number } {
  return kind === "portrait" ? { w: PORTRAIT_W, h: PORTRAIT_H } : { w: STAGE_W, h: STAGE_H };
}

/** 用 visualViewport 的尺寸（移动端地址栏收起时 innerHeight 会滞后） */
function viewportSize(): { vw: number; vh: number } {
  const vv = window.visualViewport;
  return {
    vw: Math.round(vv?.width ?? window.innerWidth),
    vh: Math.round(vv?.height ?? window.innerHeight),
  };
}

/**
 * body 上的安全区内边距（= 刘海屏 inset）。
 *
 * 为什么必须扣掉：visualViewport 给的是「整块可视区」，而 body 是 flex 居中容器、
 * 左右各吃了 `--safe-left/right`。不扣这两块，横屏刘海机上舞台会被 padding 挤出去、
 * 再被 `overflow:hidden` 裁边（左边一截看不见，右边空一条）。
 */
function bodyPadding(): { padX: number; padY: number } {
  const cs = getComputedStyle(document.body);
  const px = (v: string): number => {
    const n = parseFloat(v);
    return Number.isFinite(n) ? n : 0;
  };
  return {
    padX: px(cs.paddingLeft) + px(cs.paddingRight),
    padY: px(cs.paddingTop) + px(cs.paddingBottom),
  };
}

/**
 * 从「可用宽高」算出舞台缩放倍数（纯函数，可单测）。
 *
 * 为什么不直接 `min(vw/1024, vh/768)`：body 上吃了安全区 padding（刘海屏横屏
 * 左右各 44–59px），那时真正的可用区比 `visualViewport` 报的小。不扣掉这块，
 * 舞台会被 flex 居中再挤出 `overflow:hidden` 的边界（左边一截看不见）。
 *
 * 下限 0.2 防止极端小窗算出 0 导致不可见；上限 3 防止超宽屏把像素糊成马赛克。
 */
export function fitScale(
  vw: number,
  vh: number,
  padX = 0,
  padY = 0,
  stageW = STAGE_W,
  stageH = STAGE_H,
): number {
  const availW = Math.max(1, vw - padX);
  const availH = Math.max(1, vh - padY);
  const raw = Math.min(availW / stageW, availH / stageH);
  return Math.max(0.2, Math.min(raw, 3));
}

export function computeViewport(): ViewportInfo {
  const { vw, vh } = viewportSize();
  const { padX, padY } = bodyPadding();
  const stage = stageKindFor(vw, vh);
  const { w, h } = stageSizeOf(stage);
  return {
    scale: fitScale(vw, vh, padX, padY, w, h),
    mode: modeOf(vw),
    portrait: vh > vw,
    vw,
    vh,
    stageW: w,
    stageH: h,
    stage,
  };
}

/**
 * 在用户手势里尝试「全屏 + 锁横屏」（P550）。
 *
 * 为什么要绑手势：`requestFullscreen()` 与 `screen.orientation.lock()` 都要求
 * 用户激活（transient activation），在定时器/加载回调里调用会被直接拒。
 *
 * 为什么全部 try/catch 吞掉：iPhone 不支持元素级 Fullscreen API
 * （`documentElement.requestFullscreen` 直接抛 TypeError），iOS 也不实现
 * `screen.orientation.lock`；桌面浏览器多半也拒。失败就是「什么都不发生」，
 * 玩家仍然能用现有布局，没有降级成本。
 */
export async function enterFullscreenLandscape(): Promise<boolean> {
  let locked = false;
  try {
    if (!document.fullscreenElement && typeof document.documentElement.requestFullscreen === "function") {
      await document.documentElement.requestFullscreen();
    }
  } catch {
    /* NotAllowedError / TypeError（iPhone）→ 静默 */
  }
  try {
    const orientation = screen.orientation as ScreenOrientation & {
      lock?: (o: string) => Promise<void>;
    };
    if (typeof orientation?.lock === "function") {
      await orientation.lock("landscape");
      locked = true;
    }
  } catch {
    /* 未安装 / 非全屏上下文 / iOS → 静默 */
  }
  return locked || document.fullscreenElement !== null;
}

/*
 * 「点我一键横屏」已退役（批 BR′，解 P577）。
 *
 * 它当初存在的唯一理由是：竖屏 9:16 里塞 4:3 的舞台，只能用 42% 的屏高
 * （375×667 舞台只有 375×281，上下各 170px 黑），所以劝玩家转横屏把画面放大。
 *
 * 批 BR′ 之后手机竖屏换成了自己的 576×1024 竖版舞台（`stageKindFor()`）：
 * 舞台铺满整屏、按钮全是 44 真实像素、纵向重排的 HUD 一屏说得清 —— 再劝人
 * 转屏就是打扰。更要紧的是它带着 `body.hint-rotate #stage { translateY(-8%) }`
 * （见 hud.responsive.css）：舞台从 42% 变成 100% 之后，这条位移直接把舞台
 * 顶出屏幕 53px（实测 `getBoundingClientRect().y = -53`），顶栏被裁掉一截。
 *
 * `enterFullscreenLandscape()` 留着不动：它是「请求全屏 + 锁横屏」的通用能力，
 * 以后要给别的入口（比如设置页里的「全屏」）用得上。
 */

/**
 * 挂上适配：返回一个「立即重算」函数，方便在 HUD 重建后手动触发。
 */
export function initViewport(onChange?: (info: ViewportInfo) => void): () => void {
  const root = document.documentElement;
  let lastKey = "";

  const apply = (): void => {
    const info = computeViewport();
    /**
     * 缓存的 key 里必须带 scale、形态与舞台尺寸，不能只有 vw×vh。
     *
     * 批 BP′ 踩到的：横屏底栏一出现，body 多了 `padding-bottom: var(--dock-h)`
     * （见 hud.responsive.css），可用高度从 375 掉到 259，`fitScale()` 算出 0.337；
     * 但视口尺寸一点没变（还是 667×375），只比 vw×vh 的 key 直接 return，
     * 舞台停在 0.488 —— 结果 375 高的舞台塞进 259 的可用区，上下各被裁掉 58px。
     *
     * 批 BR′ 又把 stage 形态与舞台尺寸放进来：375×667 切到竖屏舞台（576×1024）时，
     * 视口尺寸同样没变，若 key 还只比 vw×vh 就会漏掉这一次换装。
     */
    const key = `${info.vw}x${info.vh}@${info.scale.toFixed(4)}#${info.stage}${info.stageW}x${info.stageH}`;
    if (key === lastKey) return;
    lastKey = key;
    root.style.setProperty("--stage-scale", info.scale.toFixed(4));
    root.style.setProperty("--stage-w", `${info.stageW}px`);
    root.style.setProperty("--stage-h", `${info.stageH}px`);
    root.dataset.viewport = info.mode;
    root.dataset.orientation = info.portrait ? "portrait" : "landscape";
    root.dataset.stage = info.stage;
    // 见文件上方那条注释：批 BR′ 起不再劝横屏，`body.hint-rotate` 也一并撤掉
    document.body.classList.remove("hint-rotate");
    onChange?.(info);
  };

  apply();
  window.addEventListener("resize", apply);
  window.addEventListener("orientationchange", apply);
  window.visualViewport?.addEventListener("resize", apply);
  return apply;
}
