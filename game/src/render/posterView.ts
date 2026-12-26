/*
  批 MB94′ 晚报小报 · 浮层（只由 shell 首次点击后动态 import，不进首屏静态图）。
  职责：append body 的对话框、只读预览 1080×1440 Canvas、存到手机三级降级 UI、
  焦点圈闭 / Esc / 返回键 / 背景 inert + 滚动锁 / URL 与监听回收。
  所有失败都给安全提示，不抛到页面、不影响晚报与明天的主按钮。
*/
import type { PosterModel } from "./posterModel";
import { drawPoster, PosterRenderError } from "./posterCanvas";
import { PosterExportError, revokeAllPosterUrls, sharePoster, toPngBlob, type ShareOutcome } from "./posterExport";

export interface PosterOverlayHandle {
  /** 等同点关闭/按 Esc：有 history 标记时走 history.back()，由 popstate 完成关闭。 */
  close(): void;
  /** 立即拆浮层并尝试退掉 history 标记（供晚报重渲染/外部强制收口）。 */
  forceClose(): void;
}

export interface PosterOpenOptions {
  /** 浮层清理完成（Esc/按钮/返回/外部强制关闭）时回调一次，供壳层释放句柄、允许再次打开。 */
  onClosed?: () => void;
}

export interface PosterOpenResult {
  opened: boolean;
  handle: PosterOverlayHandle | null;
}

let activeForceClose: (() => void) | null = null;

/** 供非 UI 路径（例如壳层重渲染）收口当前小报。 */
export function closeActivePoster(): void {
  activeForceClose?.();
}

function focusableIn(dialog: HTMLElement): HTMLElement[] {
  const list = Array.from(
    dialog.querySelectorAll<HTMLElement>('button:not([disabled]), [href], input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])'),
  );
  return list.filter((el) => {
    if (el.hasAttribute("hidden")) return false;
    if (el.getAttribute("aria-hidden") === "true") return false;
    if (el.closest("[hidden]")) return false;
    return true;
  });
}

function withTimeout<T>(p: Promise<T>, ms: number): Promise<T> {
  return new Promise<T>((resolve, reject) => {
    const id = setTimeout(() => reject(new Error("timeout")), ms);
    p.then(
      (v) => {
        clearTimeout(id);
        resolve(v);
      },
      (e) => {
        clearTimeout(id);
        reject(e);
      },
    );
  });
}

async function ensurePosterFont(doc: Document): Promise<void> {
  const fonts = (doc as Document & { fonts?: FontFaceSet }).fonts;
  if (!fonts) return;
  if (typeof fonts.load === "function") {
    const faces = await withTimeout(Promise.resolve(fonts.load('900 64px "Laoyou Pixel"', "老友晚报 阿莫记得 今日头牌")), 2000);
    if (!faces || faces.length === 0) throw new Error("font-empty");
  }
  if (fonts.ready && typeof fonts.ready.then === "function") {
    await withTimeout(Promise.resolve(fonts.ready), 2000);
  }
}

function drawErrorMessage(err: unknown): string {
  if (err instanceof PosterRenderError && err.code === "font") {
    return "小报字体没铺好，这张暂时画不出来；晚报还在，关掉再试一次。";
  }
  return "这张小报暂时画不出来，晚报还在，关掉不影响营业。";
}

export async function openPosterView(model: PosterModel, opener: HTMLElement | null, options: PosterOpenOptions = {}): Promise<PosterOpenResult> {
  if (typeof document === "undefined" || !document.body) return { opened: false, handle: null };
  if (activeForceClose) {
    try {
      activeForceClose();
    } catch {
      /* ignore previous close failure */
    }
  }
  const doc = document;
  const win = doc.defaultView ?? window;
  const body = doc.body;
  const previouslyFocused = opener ?? (doc.activeElement instanceof HTMLElement ? doc.activeElement : null);

  // --- DOM ---
  const root = doc.createElement("div");
  root.className = "poster-backdrop";
  root.setAttribute("data-poster-root", "");
  root.setAttribute("data-poster-theme", model.theme);
  root.dataset.posterState = "loading";

  const dialog = doc.createElement("div");
  dialog.className = "poster-dialog";
  dialog.setAttribute("role", "dialog");
  dialog.setAttribute("aria-modal", "true");
  dialog.setAttribute("aria-labelledby", "poster-dialog-title");
  dialog.setAttribute("data-poster-dialog", "");
  dialog.tabIndex = -1;

  const head = doc.createElement("header");
  head.className = "poster-head";
  const title = doc.createElement("h2");
  title.id = "poster-dialog-title";
  title.className = "poster-title";
  title.tabIndex = -1;
  title.setAttribute("data-poster-title", "");
  title.textContent = "晚报小报";
  const topClose = doc.createElement("button");
  topClose.type = "button";
  topClose.className = "poster-btn poster-close-top";
  topClose.setAttribute("data-poster-close", "top");
  topClose.setAttribute("aria-label", "关闭小报");
  topClose.textContent = "关闭";
  head.appendChild(title);
  head.appendChild(topClose);

  const bodyEl = doc.createElement("div");
  bodyEl.className = "poster-body";
  bodyEl.setAttribute("data-poster-body", "");
  const stage = doc.createElement("div");
  stage.className = "poster-stage";
  stage.setAttribute("data-poster-stage", "");

  const canvas = doc.createElement("canvas");
  canvas.className = "poster-canvas";
  canvas.width = 1080;
  canvas.height = 1440;
  canvas.setAttribute("data-poster-canvas", "loading");
  canvas.setAttribute("aria-label", "老友晚报小报");

  const previewImg = doc.createElement("img");
  previewImg.className = "poster-preview";
  previewImg.setAttribute("data-poster-preview", "");
  previewImg.alt = "晚报小报预览";
  previewImg.hidden = true;

  const statusEl = doc.createElement("p");
  statusEl.className = "poster-status";
  statusEl.setAttribute("data-poster-status", "");
  statusEl.setAttribute("role", "status");
  statusEl.setAttribute("aria-live", "polite");
  statusEl.textContent = "正在铺纸…";

  const longTip = doc.createElement("p");
  longTip.className = "poster-longpress";
  longTip.setAttribute("data-poster-longpress", "");
  longTip.hidden = true;

  stage.appendChild(canvas);
  stage.appendChild(previewImg);
  bodyEl.appendChild(stage);
  bodyEl.appendChild(statusEl);
  bodyEl.appendChild(longTip);

  const foot = doc.createElement("footer");
  foot.className = "poster-foot";
  const saveBtn = doc.createElement("button");
  saveBtn.type = "button";
  saveBtn.className = "poster-btn poster-save";
  saveBtn.setAttribute("data-poster-save", "");
  saveBtn.textContent = "存到手机";
  saveBtn.disabled = true;
  const bottomClose = doc.createElement("button");
  bottomClose.type = "button";
  bottomClose.className = "poster-btn poster-close-bottom";
  bottomClose.setAttribute("data-poster-close", "bottom");
  bottomClose.textContent = "关闭";
  foot.appendChild(saveBtn);
  foot.appendChild(bottomClose);

  dialog.appendChild(head);
  dialog.appendChild(bodyEl);
  dialog.appendChild(foot);
  root.appendChild(dialog);

  // --- 背景 inert / aria-hidden / 滚动锁（关闭时逐项还原） ---
  const inertList: Array<{ el: HTMLElement; hadInert: boolean; ariaHidden: string | null }> = [];
  const stageRoot = doc.getElementById("stage");
  const inertTargets: HTMLElement[] = [];
  if (stageRoot) inertTargets.push(stageRoot);
  else {
    for (const child of Array.from(body.children)) {
      if (child === root) continue;
      const tag = child.tagName;
      if (tag === "SCRIPT" || tag === "STYLE" || tag === "LINK" || tag === "TEMPLATE") continue;
      if (child instanceof HTMLElement) inertTargets.push(child);
    }
  }
  for (const el of inertTargets) {
    inertList.push({ el, hadInert: el.hasAttribute("inert"), ariaHidden: el.getAttribute("aria-hidden") });
    el.setAttribute("inert", "");
    (el as HTMLElement & { inert?: boolean }).inert = true;
    el.setAttribute("aria-hidden", "true");
  }
  const htmlEl = doc.documentElement;
  const prevHtmlOverflow = htmlEl.style.overflow;
  const prevBodyOverflow = body.style.overflow;
  const hadHtmlLock = htmlEl.classList.contains("poster-open");
  const hadBodyLock = body.classList.contains("poster-open");
  htmlEl.classList.add("poster-open");
  body.classList.add("poster-open");
  htmlEl.style.overflow = "hidden";
  body.style.overflow = "hidden";

  body.appendChild(root);
  root.setAttribute("data-poster-mount", "1");

  // --- 状态 ---
  let closed = false;
  let closing = false;
  let historyPushed = false;
  let fallbackTimer: ReturnType<typeof setTimeout> | null = null;
  let exporting = false;
  const token = { cancelled: false };

  const cleanup = (): void => {
    if (closed) return;
    closed = true;
    token.cancelled = true;
    if (fallbackTimer !== null) {
      clearTimeout(fallbackTimer);
      fallbackTimer = null;
    }
    doc.removeEventListener("keydown", onKeyDown, true);
    win.removeEventListener("popstate", onPopState as EventListener);
    win.removeEventListener("pagehide", onPageHide as EventListener);
    try {
      root.remove();
    } catch {
      if (root.parentNode) root.parentNode.removeChild(root);
    }
    revokeAllPosterUrls();
    try {
      previewImg.removeAttribute("src");
      canvas.setAttribute("data-poster-canvas", "removed");
    } catch {
      /* ignore */
    }
    for (const item of inertList) {
      if (!item.hadInert) {
        item.el.removeAttribute("inert");
        (item.el as HTMLElement & { inert?: boolean }).inert = false;
      }
      if (item.ariaHidden === null) item.el.removeAttribute("aria-hidden");
      else item.el.setAttribute("aria-hidden", item.ariaHidden);
    }
    if (!hadHtmlLock) htmlEl.classList.remove("poster-open");
    if (!hadBodyLock) body.classList.remove("poster-open");
    htmlEl.style.overflow = prevHtmlOverflow;
    body.style.overflow = prevBodyOverflow;
    if (activeForceClose === forceClose) activeForceClose = null;
    const target =
      previouslyFocused && previouslyFocused.isConnected
        ? previouslyFocused
        : (doc.querySelector<HTMLElement>('[data-flow-cta="next-day"]') ?? null);
    if (target && typeof target.focus === "function") {
      try {
        target.focus({ preventScroll: true });
      } catch {
        try {
          target.focus();
        } catch {
          /* ignore */
        }
      }
    } else if (typeof body.focus === "function") {
      try {
        body.focus();
      } catch {
        /* ignore */
      }
    }
    try {
      options.onClosed?.();
    } catch {
      /* 关闭回调失败不影响清理完成 */
    }
  };

  function finishClose(): void {
    cleanup();
  }

  function forceClose(): void {
    if (closed) return;
    const hadHistory = historyPushed;
    cleanup();
    if (hadHistory) {
      try {
        win.history.back();
      } catch {
        /* ignore */
      }
    }
  }
  activeForceClose = forceClose;

  function requestClose(): void {
    if (closed || closing) return;
    closing = true;
    if (historyPushed) {
      try {
        win.history.back();
      } catch {
        finishClose();
        return;
      }
      fallbackTimer = setTimeout(() => {
        if (!closed) finishClose();
      }, 400);
    } else {
      finishClose();
    }
  }

  function onPopState(): void {
    if (closed) return;
    closing = true;
    finishClose();
  }

  function onPageHide(): void {
    // pagehide 兜底回收所有仍登记的 ObjectURL（不销毁浮层 DOM，留给 bfcache 恢复时的安全检查）。
    if (!closed) {
      try {
        revokeAllPosterUrls();
      } catch {
        /* ignore */
      }
    }
  }

  function onKeyDown(ev: KeyboardEvent): void {
    if (closed) return;
    // 所有浮层按键都停在捕获阶段，绝不漏到壳层改名/回车逻辑。
    try {
      ev.stopPropagation();
      ev.stopImmediatePropagation?.();
    } catch {
      /* ignore */
    }
    if (ev.key === "Escape" || ev.key === "Esc") {
      ev.preventDefault();
      requestClose();
      return;
    }
    if (ev.key === "Tab") {
      ev.preventDefault();
      const list = focusableIn(dialog);
      if (list.length === 0) return;
      const active = doc.activeElement as HTMLElement | null;
      const idx = active ? list.indexOf(active) : -1;
      let next: HTMLElement;
      if (ev.shiftKey) next = idx <= 0 ? list[list.length - 1] : list[idx - 1];
      else next = idx < 0 || idx >= list.length - 1 ? list[0] : list[idx + 1];
      try {
        next.focus({ preventScroll: true });
      } catch {
        next.focus();
      }
      return;
    }
  }

  doc.addEventListener("keydown", onKeyDown, true);
  win.addEventListener("popstate", onPopState as EventListener);
  win.addEventListener("pagehide", onPageHide as EventListener);

  // 历史标记：同 URL 不刷新，返回键可关小报。
  try {
    const hs = win.history.state as unknown;
    const base = hs && typeof hs === "object" ? (hs as Record<string, unknown>) : {};
    win.history.pushState({ ...base, __laoyouPoster: 1 }, "");
    historyPushed = true;
  } catch {
    historyPushed = false;
  }

  // --- 焦点：打开后焦点在浮层标题上（CSS 给可见轮廓） ---
  try {
    title.focus({ preventScroll: true });
  } catch {
    title.focus();
  }

  // --- 点击 ---
  root.addEventListener("click", (ev: Event) => {
    const t = ev.target as Element | null;
    if (!t || typeof t.closest !== "function") return;
    if (t.closest("[data-poster-close]")) {
      ev.preventDefault();
      requestClose();
      return;
    }
    if (t === root) {
      ev.preventDefault();
      requestClose();
      return;
    }
    if (t.closest("[data-poster-save]")) {
      ev.preventDefault();
      void onSave();
    }
  });

  function showDrawError(err: unknown): void {
    if (closed || token.cancelled) return;
    root.dataset.posterState = "error";
    canvas.setAttribute("data-poster-canvas", "error");
    saveBtn.disabled = true;
    statusEl.textContent = drawErrorMessage(err);
  }

  async function onSave(): Promise<void> {
    if (closed || token.cancelled || exporting) return;
    const state = root.dataset.posterState;
    if (state !== "ready" && state !== "longpress") return;
    exporting = true;
    root.dataset.posterExport = "busy";
    saveBtn.setAttribute("aria-busy", "true");
    statusEl.textContent = "正在打包这一张小报…";
    try {
      let blob: Blob;
      try {
        blob = await toPngBlob(canvas);
      } catch {
        if (!closed && !token.cancelled) {
          root.dataset.posterExport = "error";
          statusEl.textContent = "这张小报暂时存不下来，晚报还在；再点一次试试。";
        }
        return;
      }
      if (closed || token.cancelled) return;
      let previewUrl: string | null = null;
      let outcome: ShareOutcome;
      try {
        outcome = await sharePoster(blob, model, {
          onPreviewUrl: (url) => {
            previewUrl = url;
          },
        });
      } catch {
        if (!closed && !token.cancelled) {
          root.dataset.posterExport = "error";
          statusEl.textContent = "这张小报暂时存不下来，晚报还在；再点一次试试。";
        }
        return;
      }
      if (closed || token.cancelled) return;
      root.dataset.posterShare = outcome;
      root.dataset.posterExport = outcome;
      if (outcome === "shared") {
        statusEl.textContent = "已打开分享。";
      } else if (outcome === "cancelled") {
        statusEl.textContent = "已取消分享，小报还在这儿。";
      } else if (outcome === "downloaded") {
        statusEl.textContent = "已开始下载，去相册或下载里找找。";
      } else {
        root.dataset.posterState = "longpress";
        longTip.hidden = false;
        if (previewUrl) {
          previewImg.src = previewUrl;
          previewImg.hidden = false;
          longTip.textContent = "长按上面的小报图片保存到相册";
        } else {
          previewImg.hidden = true;
          longTip.textContent = "这个浏览器不能直接存图，长按或截屏留下这一张小报。";
        }
        statusEl.textContent = "准备长按保存。";
      }
    } catch (err) {
      if (!closed && !token.cancelled) {
        root.dataset.posterExport = "error";
        statusEl.textContent = err instanceof PosterExportError ? "这张小报暂时存不下来，晚报还在；再点一次试试。" : "这张小报暂时存不下来，晚报还在；再点一次试试。";
      }
    } finally {
      exporting = false;
      saveBtn.removeAttribute("aria-busy");
    }
  }

  // --- 异步：字体就绪 → 绘制；失败整模块安全提示 ---
  void (async () => {
    try {
      await ensurePosterFont(doc);
      if (closed || token.cancelled) return;
      drawPoster(canvas, model);
      if (closed || token.cancelled) return;
      canvas.setAttribute("data-poster-canvas", "ready");
      root.dataset.posterState = "ready";
      statusEl.textContent = "";
      saveBtn.disabled = false;
    } catch (err) {
      showDrawError(err);
    }
  })();

  return {
    opened: true,
    handle: { close: requestClose, forceClose },
  };
}
