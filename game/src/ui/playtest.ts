/**
 * 批 MB49′（解 P1154 / P1153 / P1151 / P1152）：试玩反馈入口的**纯文案与清单工具**。
 *
 * 为什么单独一个文件：设置弹窗（`hud.ts`）与 main 之间只该传「事实」（上传开没开、
 * 上次挂在哪、这一局多少分钟、有哪些坏档备份），**一句人话怎么说是界面的事**。
 * 把这些句子放这里，单测能直接钉住「不许撒谎」的三条：
 *
 * 1. 上传真没开（`uploadEnabled()` false）时说「没开」，不许说「会自动传」；
 * 2. 有 `uploadPending()` 时**原因要出现在句子里**（`offline` / `http_500` / …），
 *    玩家报问题时抄的就是这半句；
 * 3. 三个数字（10 分钟门槛 / 120 秒间隔 / 15 分钟补传）与 `sim/telemetry.ts` 一致 ——
 *    那边是私有常量（本批不许改 sim/**），所以这里抄了一份；`mb49.test.ts` 会读
 *    `sim/telemetry.ts` 的源码逐个核这三个数，抄错就红。缺口 P1174 记的是「早晚要把
 *    它们从 telemetry 导出来，消掉这次抄写」。
 */
import { BAD_SAVE_STORAGE_KEY } from "../sim/save-io";

/** 与 `sim/telemetry.ts:458` 的 `UPLOAD_MIN_MINUTES` 一致（见文件头第 3 条）。 */
export const UPLOAD_MIN_MINUTES = 10;
/** 与 `sim/telemetry.ts:460` 的 `UPLOAD_EVERY_MS` 一致。 */
export const UPLOAD_EVERY_MS = 120_000;
/** 与 `sim/telemetry.ts:462` 的 `UPLOAD_STEP_MINUTES` 一致。 */
export const UPLOAD_STEP_MINUTES = 15;

/** 设置里那一句状态实况要的三个事实（由 main 现问 telemetry，界面不自己算）。 */
export interface PlaytestUploadState {
  /** `uploadEnabled()`：这个页面有没有配上报地址 */
  enabled: boolean;
  /** `uploadPending()`：上次没传成功的原因（`offline` / `http_500` / …），成功或没传过是 null */
  pending: string | null;
  /** `summarize().minutes`：这一局累计玩了多少分钟 */
  minutes: number;
}

/** `uploadPlaytest()` 的返回值里界面用得上的那几格（`sim/telemetry.ts` 的 `UploadResult`）。 */
export interface PlaytestUploadResult {
  ok: boolean;
  id?: string;
  skipped?: string;
  error?: string;
}

/** 一条坏档备份：键名 + 原文长度（设置里只读不改，P1152）。 */
export interface BadSaveBackupInfo {
  key: string;
  len: number;
}

/** 把 telemetry 的原因码翻成人话；翻不出来的原样返回（别把玩家看不懂的码吞掉）。 */
export function uploadReasonText(reason: string): string {
  if (reason === "no_api_base") return "这个页面没配上报地址";
  if (reason === "offline") return "现在离线";
  if (reason === "too_short") return `这一局还没玩够 ${UPLOAD_MIN_MINUTES} 分钟`;
  const http = /^http_(\d{3})$/.exec(reason);
  if (http) return `服务器回 ${http[1]}`;
  return reason;
}

/** 「原因码（人话）」；人话与码一样时只留码，避免「offline（offline）」。 */
function reasonWithHint(reason: string): string {
  const human = uploadReasonText(reason);
  return human === reason ? reason : `${reason}（${human}）`;
}

/**
 * 设置里「上传试玩记录」下面那句状态实况（P1154 必补项）。
 * 三档：没配地址 / 上次没传成功（带原因）/ 正常（还没到门槛 or 到了门槛的节奏）。
 */
export function playtestUploadStateText(s: PlaytestUploadState): string {
  if (!s.enabled) {
    return "自动上传没开：这个页面没配上报地址。想交记录就点上面的「导出试玩记录」，把文件发回给我们。";
  }
  if (s.pending) {
    return `上次没传成功：${reasonWithHint(s.pending)}，联网或继续玩之后会自动补传（也可以点上面的按钮马上再试）。`;
  }
  const minutes = Math.max(0, Math.floor(s.minutes));
  if (minutes < UPLOAD_MIN_MINUTES) {
    return `自动上传开着：这一局玩够 ${UPLOAD_MIN_MINUTES} 分钟后开始自动匿名上传，现在才 ${minutes} 分钟。`;
  }
  return `自动上传开着：再推进 ${UPLOAD_STEP_MINUTES} 分钟、且距上一次 ≥ ${UPLOAD_EVERY_MS / 1000} 秒就自动再传一次（不注册、不登录）。`;
}

/** 手动点「上传试玩记录」之后念的那一句（成功 / 各种失败都给下一步怎么办）。 */
export function playtestUploadResultText(r: PlaytestUploadResult): string {
  if (r.ok) return `试玩记录已上传（编号 ${r.id ?? "ok"}）。`;
  if (r.skipped === "no_api_base") return "没传上去：这个页面没配上报地址（「导出试玩记录」仍旧可用）。";
  if (r.skipped === "too_short") {
    return `没传上去：这一局还没玩够 ${UPLOAD_MIN_MINUTES} 分钟，之后会自动传。`;
  }
  if (r.skipped === "offline") return "没传上去：现在离线，之后联网会自动补。";
  const reason = r.skipped ?? r.error ?? "";
  return `没传上去（${reason ? reasonWithHint(reason) : "未知原因"}），之后联网会自动补。`;
}

/** 设置里「坏档备份」那几行：实际存在的键 + 原文长度（一份都没有就返回空数组）。 */
export function listBadSaveBackups(store: Storage | null): BadSaveBackupInfo[] {
  if (!store) return [];
  const keys = [BAD_SAVE_STORAGE_KEY];
  for (let n = 2; n < 100; n += 1) keys.push(`${BAD_SAVE_STORAGE_KEY}.${n}`);
  const out: BadSaveBackupInfo[] = [];
  for (const key of keys) {
    let raw: string | null = null;
    try {
      raw = store.getItem(key);
    } catch {
      raw = null;
    }
    if (raw !== null) out.push({ key, len: raw.length });
  }
  return out;
}

/** 备份键给玩家看的短名（`laoyou.save.v4.bad.2` → `坏档备份 2`，第一份没有序号）。 */
export function badSaveBackupLabel(key: string): string {
  const m = /^laoyou\.save\.v4\.bad(?:\.(\d+))?$/.exec(key);
  if (!m) return key;
  return m[1] ? `坏档备份 ${m[1]}` : "坏档备份";
}

/** 把任意文本塞进 innerHTML 前先转义（上传原因可能是服务器原文，不能当标记解析）。 */
export function escapeText(text: string): string {
  return text
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}
