/**
 * 批 MB85′（方案 A · 批 5/5）· 主线模式的唯一判据。
 *
 * 轻量主线（晨报 → 拍牌 → 阿莫开档 → 收晚报）是本批之后的**默认**：
 * - `?mode=classic` → 旧手作主线（MB80′ 收口后的 HUD，行为不动）
 * - `?mode=daily` / 无参数 / 不认识的 mode → 轻量主线 daily
 *
 * 为什么单独成文件：main.ts 与 flow/ 下的壳、测试都要用同一条判断，
 * 抄两份就会哪天一边改了另一边不改（「双保险单边」不是保险）。
 */
export type GameMode = "daily" | "classic";

/** 无参数的默认主线。 */
export const DEFAULT_MODE: GameMode = "daily";

/** 一条 URL 查询串 → 走哪条主线。只有显式 `?mode=classic` 才回旧主线。 */
export function resolveMode(search: string): GameMode {
  const raw = new URLSearchParams(search).get("mode");
  return raw === "classic" ? "classic" : DEFAULT_MODE;
}

/** 切主线：保留查询串里别的参数（runspeed / arm …），只把 `mode` 换成目标值。 */
export function modeHref(mode: GameMode, search: string, pathname: string, hash = ""): string {
  const params = new URLSearchParams(search);
  params.set("mode", mode);
  return `${pathname}?${params.toString()}${hash}`;
}
