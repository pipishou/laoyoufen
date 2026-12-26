/*
  批 MB94′ 晚报小报 · 导出与分享三级降级（零新增网络）。
  - toPngBlob：只包装 canvas.toBlob，失败统一 PosterExportError。
  - sharePoster：
      一级 系统分享 Web Share Level 2（有 nav.share + nav.canShare({files})===true）；
      二级 浏览器下载 <a download> + ObjectURL（1s 后回收，关闭/pagehide 兜底提前回收）；
      三级 长按保存（返回预览 URL，由浮层显示 img 或保留 canvas + 提示）。
    用户取消（AbortError）=> cancelled，不降级下载、不报错。
  - 每个 ObjectURL 只 revoke 一次；所有创建都进同一个待回收表，供关闭/pagehide 一次清空。
*/
import type { PosterModel } from "./posterModel";

export class PosterExportError extends Error {
  readonly code: string;
  constructor(code: string, message?: string) {
    super(message ? `${code}: ${message}` : code);
    this.name = "PosterExportError";
    this.code = code;
  }
}

export function toPngBlob(canvas: HTMLCanvasElement, type = "image/png"): Promise<Blob> {
  return new Promise<Blob>((resolve, reject) => {
    if (!canvas || typeof canvas.toBlob !== "function") {
      reject(new PosterExportError("no-toBlob"));
      return;
    }
    let settled = false;
    try {
      canvas.toBlob((blob: Blob | null) => {
        if (settled) return;
        settled = true;
        if (blob) resolve(blob);
        else reject(new PosterExportError("null-blob"));
      }, type);
    } catch (err) {
      if (!settled) {
        settled = true;
        reject(err instanceof PosterExportError ? err : new PosterExportError("toBlob-threw", err instanceof Error ? err.message : String(err)));
      }
    }
  });
}

export type ShareOutcome = "shared" | "downloaded" | "longpress" | "cancelled";

export interface PosterShareNav {
  share?: (data: { files: File[]; title?: string; text?: string }) => Promise<void>;
  canShare?: (data: { files: File[] }) => boolean;
}

export interface PosterUrlApi {
  createObjectURL(blob: Blob): string;
  revokeObjectURL(url: string): void;
}

export interface PosterShareOptions {
  /** 不传用全局 navigator；显式 null 视为无 Web Share。 */
  nav?: PosterShareNav | null;
  /** 不传用全局 document；显式 null 视为无 DOM 下载能力。 */
  doc?: Document | null;
  /** 不传用全局 URL.createObjectURL/revokeObjectURL；显式 null 视为无 URL API。 */
  urlApi?: PosterUrlApi | null;
  /** 默认 setTimeout；单测可注入假调度器。 */
  schedule?: (fn: () => void, ms: number) => void;
  revokeDelayMs?: number;
  /** 三级长按：把 ObjectURL（可能为 null）交给浮层显示预览图。 */
  onPreviewUrl?: (url: string | null) => void;
}

export const POSTER_REVOKE_DELAY_MS = 1000;

interface TrackedUrl {
  url: string;
  api: PosterUrlApi;
}

/** 待回收表：模块内只此一份；关闭浮层 / pagehide 时整体清空。 */
const liveUrls: TrackedUrl[] = [];

export function pendingPosterUrlCount(): number {
  return liveUrls.length;
}

function trackUrl(api: PosterUrlApi, url: string): TrackedUrl {
  const entry: TrackedUrl = { url, api };
  liveUrls.push(entry);
  return entry;
}

function revokeOnce(entry: TrackedUrl): void {
  const i = liveUrls.indexOf(entry);
  if (i < 0) return;
  liveUrls.splice(i, 1);
  try {
    entry.api.revokeObjectURL(entry.url);
  } catch {
    /* 回收失败不影响已经完成的下载/预览 */
  }
}

export function revokeAllPosterUrls(): void {
  const copy = liveUrls.splice(0, liveUrls.length);
  for (const entry of copy) {
    try {
      entry.api.revokeObjectURL(entry.url);
    } catch {
      /* 同上 */
    }
  }
}

export function posterFileName(model: PosterModel): string {
  return `老友晚报-第${model.day}天.png`;
}

function isAbortError(err: unknown): boolean {
  if (!err || typeof err !== "object") return false;
  const e = err as { name?: unknown; code?: unknown };
  return e.name === "AbortError" || e.code === 20;
}

function defaultNav(): PosterShareNav | null {
  try {
    return typeof navigator !== "undefined" ? (navigator as unknown as PosterShareNav) : null;
  } catch {
    return null;
  }
}

function defaultDoc(): Document | null {
  try {
    return typeof document !== "undefined" ? document : null;
  } catch {
    return null;
  }
}

function defaultUrlApi(): PosterUrlApi | null {
  try {
    if (typeof URL !== "undefined" && typeof URL.createObjectURL === "function" && typeof URL.revokeObjectURL === "function") {
      return URL as unknown as PosterUrlApi;
    }
  } catch {
    /* ignore */
  }
  return null;
}

export async function sharePoster(blob: Blob, model: PosterModel, opts: PosterShareOptions = {}): Promise<ShareOutcome> {
  const nav = opts.nav !== undefined ? opts.nav : defaultNav();
  const doc = opts.doc !== undefined ? opts.doc : defaultDoc();
  const urlApi = opts.urlApi !== undefined ? opts.urlApi : defaultUrlApi();
  const schedule: (fn: () => void, ms: number) => void =
    opts.schedule ??
    ((fn, ms) => {
      setTimeout(fn, ms);
    });
  const delay = typeof opts.revokeDelayMs === "number" && opts.revokeDelayMs >= 0 ? opts.revokeDelayMs : POSTER_REVOKE_DELAY_MS;

  let file: File;
  try {
    const name = posterFileName(model);
    if (typeof File !== "undefined") {
      file = new File([blob], name, { type: "image/png" });
    } else {
      file = { name, type: "image/png" } as unknown as File;
    }
  } catch {
    file = { name: posterFileName(model), type: "image/png" } as unknown as File;
  }
  const title = `老友晚报 · 第${model.day}天`;
  const text = `${model.shopName} · 第${model.day}天`;

  // 一级：系统分享。只有 canShare({files}) 明确为 true 才调用 share。
  if (nav && typeof nav.share === "function") {
    let can = false;
    if (typeof nav.canShare === "function") {
      try {
        can = nav.canShare({ files: [file] }) === true;
      } catch {
        can = false;
      }
    }
    if (can) {
      try {
        await nav.share({ files: [file], title, text });
        return "shared";
      } catch (err) {
        if (isAbortError(err)) return "cancelled";
        // 其它异常（NotAllowedError/TypeError/网络/权限）落二级。
      }
    }
  }

  // 二级：ObjectURL + a[download]。
  let entry: TrackedUrl | null = null;
  if (urlApi && typeof urlApi.createObjectURL === "function") {
    try {
      const url = urlApi.createObjectURL(blob);
      if (typeof url === "string" && url !== "") entry = trackUrl(urlApi, url);
    } catch {
      entry = null;
    }
  }

  let anchor: HTMLAnchorElement | null = null;
  let canDownload = false;
  if (doc && typeof doc.createElement === "function") {
    try {
      const a = doc.createElement("a") as HTMLAnchorElement;
      if (a && "download" in a && typeof a.click === "function") {
        anchor = a;
        canDownload = true;
      }
    } catch {
      anchor = null;
      canDownload = false;
    }
  }

  if (entry && anchor && canDownload) {
    let appended = false;
    try {
      anchor.href = entry.url;
      anchor.download = posterFileName(model);
      anchor.rel = "noopener";
      if (doc && doc.body && typeof doc.body.appendChild === "function") {
        try {
          doc.body.appendChild(anchor);
          appended = true;
        } catch {
          appended = false;
        }
      }
      anchor.click();
      if (appended) {
        try {
          if (typeof anchor.remove === "function") anchor.remove();
          else if (anchor.parentNode) anchor.parentNode.removeChild(anchor);
        } catch {
          /* 清不掉临时节点不影响下载 */
        }
      }
      const tracked = entry;
      schedule(() => revokeOnce(tracked), delay);
      return "downloaded";
    } catch {
      // 点击抛错 → 丢到三级，ObjectURL 留着做长按预览。
      if (appended) {
        try {
          if (typeof anchor.remove === "function") anchor.remove();
          else if (anchor.parentNode) anchor.parentNode.removeChild(anchor);
        } catch {
          /* ignore */
        }
      }
    }
  }

  // 三级：长按保存。URL 留在待回收表，由浮层关闭 / pagehide 回收。
  try {
    opts.onPreviewUrl?.(entry ? entry.url : null);
  } catch {
    /* 回调失败不影响长按提示 */
  }
  return "longpress";
}
