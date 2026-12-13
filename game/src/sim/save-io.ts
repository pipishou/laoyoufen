/**
 * 存档进出（批 MB31′，解 P1034）：把局面**导成一个文件 / 原样读回来**。
 *
 * 为什么单独一个文件、而不是塞进 `save.ts`：
 * - `save.ts` 管的是「存档长什么样」（字段、校验、迁移），`SAVE_VERSION` 与字段集合
 *   属于 MB32′，本批一个字都不许动（判据 A4：`git diff main -- game/src/save.ts` 必须为空）；
 * - 这里只管「文件长什么样」：文件名、信封、校验和、拒绝话术。**存档内容仍是
 *   `serialize()` 的原文**，所以导出的 payload 与 localStorage 里的那一串逐字节相同。
 *
 * 信封（为什么不是直接把 serialize 的结果写进文件）：
 * ```
 * { "format": "laoyoufen-save-io-v1", "sum": "<8 位十六进制>", "payload": "<serialize 原文>" }
 * ```
 * ① 没有 `sum`，「把现金 5000 改成 9000」这种改一位数字的文件**是合法 JSON、字段也对**，
 *    读进来会静默生效 —— 判据 A3② 就靠这个校验和挡住；
 * ② `payload` 存字符串而不是嵌套对象，才能对**原始字节**算校验和，且 `JSON.parse`
 *    不会重排键序，导出两次是同一串字节（判据 A2）。
 *
 * **诚实声明**：这是 FNV-1a 32 位，用来挡「手抖改坏 / 传输截断 / 有人随手改了数字」，
 * **不是密码学校验** —— 有人存心重算一遍校验和再改，这里挡不住（要挡得等 MB32′ 上
 * 服务端签名，已记缺口）。本批只要求「改一位必须被拒」，这够用。
 */

import { SAVE_VERSION, type GameState } from "./state";
import { deserialize, serialize } from "./save";

/** 导出文件名前缀。时间戳**只准进文件名**，绝不进 payload（判据 A2）。 */
export const SAVE_FILE_PREFIX = "laoyoufen-save";
/** 信封格式标识：以后文件格式要变，改这一串，旧文件仍能被认出来并给出话术。 */
export const SAVE_FILE_FORMAT = "laoyoufen-save-io-v1";

/**
 * FNV-1a 32 位（逐 UTF-16 码元两字节）。为什么不用 `crypto.subtle`：
 * 它是异步、且要安全上下文（局域网 http 打开就没有），导出的瞬间拿不到值。
 * 这里只需要「同串同值、改一位就变」，同步比强更实用。
 */
export function checksumOf(text: string): string {
  let h = 0x811c9dc5;
  for (let i = 0; i < text.length; i++) {
    const c = text.charCodeAt(i);
    h = Math.imul(h ^ (c & 0xff), 0x01000193) >>> 0;
    h = Math.imul(h ^ ((c >>> 8) & 0xff), 0x01000193) >>> 0;
  }
  return (h >>> 0).toString(16).padStart(8, "0");
}

/**
 * 导出文件名：`laoyoufen-save-<第几天>天-<YYYYMMDD-HHmmss>.json`。
 * 天数用 `state.day`（玩家在游戏里看到的第几天），时间戳只是「同一天导两次别覆盖」，
 * 所以两次导出的**内容**仍然逐字节相同（判据 A2），只有文件名不同。
 */
export function exportFileName(day: number, at: Date): string {
  const p = (n: number, w = 2): string => String(Math.floor(n)).padStart(w, "0");
  const stamp =
    `${at.getFullYear()}${p(at.getMonth() + 1)}${p(at.getDate())}` +
    `-${p(at.getHours())}${p(at.getMinutes())}${p(at.getSeconds())}`;
  const d = Number.isFinite(day) ? Math.max(1, Math.floor(day)) : 1;
  return `${SAVE_FILE_PREFIX}-${d}天-${stamp}.json`;
}

/** 导出正文 = 信封（内含 `serialize()` 原文）。同一局面永远同一串字节。 */
export function buildExportedText(state: GameState): string {
  const payload = serialize(state);
  return JSON.stringify({ format: SAVE_FILE_FORMAT, sum: checksumOf(payload), payload });
}

export type ImportCode =
  | "empty"
  | "broken-json"
  | "not-export"
  | "future-version"
  | "tampered"
  | "invalid";

export interface ImportOk {
  ok: true;
  state: GameState;
}
export interface ImportBad {
  ok: false;
  code: ImportCode;
  /** 给玩家看的一句话：说清「没读进来」+「怎么办」，不甩英文异常 */
  message: string;
}
export type ImportCheck = ImportOk | ImportBad;

/**
 * 六种坏文件的玩家话术。**统一口径**：先说自己没动局面，再说下一步。
 * 出处：`docs/71. 档案：未解缺口与归属.md` §三 P1034 的三个必拒场景（截半 / 改一位 / 未来版本）。
 */
export function importMessage(code: ImportCode, extra?: { found?: number; now?: number }): string {
  switch (code) {
    case "empty":
      return "这个文件是空的，换一个再试。";
    case "broken-json":
      return "这个文件不完整（像被截断了），换一个再试。";
    case "not-export":
      return "这不是「导出存档」生成的文件，换一个再试。";
    case "future-version":
      return `这份存档来自更新的版本（v${extra?.found ?? "?"}，本机是 v${extra?.now ?? SAVE_VERSION}），现在这版读不了；请用新版本打开。`;
    case "tampered":
      return "文件内容对不上（校验和不同），可能被改过；这次没有导入，你现在的局面没动。";
    case "invalid":
    default:
      return "存档内容不合法（字段缺失或类型不对）；这次没有导入，你现在的局面没动。";
  }
}

function isRecord(v: unknown): v is Record<string, unknown> {
  return typeof v === "object" && v !== null && !Array.isArray(v);
}

/**
 * 读一个导入文件的全文 → 要么给回一份**校验过**的 `GameState`，要么给一句拒绝话术。
 *
 * 顺序是有讲究的（判据 A3 的三个场景各自命中一条）：
 * 1. 空 / JSON 坏 → `empty` / `broken-json`（截半就死在这一步）；
 * 2. 信封不对 → `not-export`（别把别的 JSON 当存档）；
 * 3. 版本更高 → `future-version`（**先于**校验和：玩家拿新版本导出的文件来旧版本读，
 *    要听到「版本过高」，不是「文件被改过」）；
 * 4. 校验和不同 → `tampered`（改一位数字死在这一步）；
 * 5. `deserialize()` 仍判废 → `invalid`（字段类型不对等）。
 *
 * 全程**只读**：这个函数不碰 localStorage，也不碰任何全局状态 —— 「先校验、后写入」
 * 是 A3 那条「localStorage 一个字节不变」能成立的根本原因。
 */
export function checkImportText(raw: string): ImportCheck {
  const text = typeof raw === "string" ? raw.trim() : "";
  if (!text) return { ok: false, code: "empty", message: importMessage("empty") };

  let env: unknown;
  try {
    env = JSON.parse(text);
  } catch {
    return { ok: false, code: "broken-json", message: importMessage("broken-json") };
  }
  if (!isRecord(env) || env.format !== SAVE_FILE_FORMAT || typeof env.payload !== "string") {
    return { ok: false, code: "not-export", message: importMessage("not-export") };
  }

  const payload = env.payload;
  let inner: unknown;
  try {
    inner = JSON.parse(payload);
  } catch {
    return { ok: false, code: "broken-json", message: importMessage("broken-json") };
  }

  const found = isRecord(inner) ? inner.saveVersion : undefined;
  if (typeof found === "number" && Number.isFinite(found) && found > SAVE_VERSION) {
    return {
      ok: false,
      code: "future-version",
      message: importMessage("future-version", { found, now: SAVE_VERSION }),
    };
  }

  if (typeof env.sum !== "string" || env.sum !== checksumOf(payload)) {
    return { ok: false, code: "tampered", message: importMessage("tampered") };
  }

  const state = deserialize(payload);
  if (!state) return { ok: false, code: "invalid", message: importMessage("invalid") };
  return { ok: true, state };
}

/**
 * 把导入的档**就地灌回**正在跑的那个 `GameState`。
 *
 * 为什么不 `state = loaded`：这个对象被 HUD、面板、Phaser 场景、`window.__laoyou.state`
 * 一堆地方按引用抓着（`main.ts` 里也是 `const state`）；换引用等于让它们全看着旧对象。
 * 就地覆盖的代价是「目标里有、载入档里没有的键会留着」—— 本批字段集合与 main 一致
 * （A4），所以这一点在当下不成立；MB32′ 若加减字段，这里要跟着改成「先删后灌」。
 */
export function applyImported(target: GameState, loaded: GameState): void {
  const from = loaded as unknown as Record<string, unknown>;
  const to = target as unknown as Record<string, unknown>;
  for (const key of Object.keys(to)) {
    const v = from[key];
    if (v !== undefined) to[key] = v;
  }
}

/** 导出动作的结果：UI 只负责把它念出来，不自己编话术。 */
export interface SaveActionResult {
  ok: boolean;
  message: string;
  /** 导出成功时的文件名（导入没有） */
  name?: string;
}

/**
 * 把一段文本存成文件（点一下浏览器就下载）。
 * 与 `sim/telemetry.ts` 的 `downloadPlaytest()` 同一套写法，只是名字与正文由调用方给。
 */
export function downloadTextFile(name: string, text: string): void {
  const blob = new Blob([text], { type: "application/json" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = name;
  a.rel = "noopener";
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
