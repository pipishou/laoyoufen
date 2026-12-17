/*
  批 MB53′（解 P1204）：toast 的剩余时间只按「看得见」的时间扣。

  背景：弹窗（面板页签 / 设置 / 打烊单）开着时，`hud.css` 把 `#toasts` 整块 `display:none`
  （批 MB52′ 加的两条规则）。旧写法 `window.setTimeout(() => node.remove(), 2800)`
  不管看不看得见都照走 —— 2.8s 后节点已经被删，玩家关掉弹窗永远看不到这条话。

  这里的函数是纯函数（只吃数字 / 字符串），`game/tools/mb53.test.ts` 在 Node 环境里测
  （`game/` 没有 jsdom）。真正计时的那一圈 requestAnimationFrame 在 `hud.ts` 里。
*/

/** 一条 toast 总共留在屏幕上多久（毫秒）。旧行为就是 2800，别改。 */
export const TOAST_LIFETIME_MS = 2800;

/**
 * 单帧最多扣多少毫秒。
 * 浏览器切后台 / 主线程被别人卡住一阵再回来时，一帧的间隔可能是好几秒；
 * 把那一整段都算成「看得见的时间」会让 toast 瞬间消失。正常 60fps 是 ~16.7ms，远低于它。
 */
export const TOAST_FRAME_CAP_MS = 250;

/**
 * 淡出用多久（批 MB54′，解 P1208）：剩余 ≤ 350ms 才开始淡。
 * 旧写法是 CSS `toastout` 固定 2.35s 开始淡，和 JS 的 2800ms 删除各走各的；
 * 现在每帧按剩余毫秒写 opacity —— 暂停 / 恢复后淡出与删除同源。
 */
export const TOAST_FADE_MS = 350;

/**
 * `#toasts` 此刻算不算「看得见」。
 * - 页面本身被切到后台（`document.hidden`）⇒ 不算；
 * - `display:none`（弹窗 / 打烊单那两条规则）或 `visibility:hidden` ⇒ 不算；
 * - 一个盒子都没有（在上面某处被 `display:none` 压住、或者还没挂进文档）⇒ 不算。
 */
export function toastVisibleBy(
  display: string,
  visibility: string,
  rectCount: number,
  docHidden = false,
): boolean {
  if (docHidden) return false;
  if (display === "none") return false;
  if (visibility === "hidden" || visibility === "collapse") return false;
  return Number.isFinite(rectCount) && rectCount > 0;
}

/**
 * 这一帧该扣掉多少毫秒（已经含「看不见就不扣」与「单帧封顶」）。
 * `lastMs <= 0` 表示计时源刚启动（还没有上一帧时间），第一帧一律不扣。
 */
export function toastElapsedMs(nowMs: number, lastMs: number, visible: boolean): number {
  if (!visible) return 0;
  if (!Number.isFinite(nowMs) || !Number.isFinite(lastMs) || lastMs <= 0) return 0;
  const delta = nowMs - lastMs;
  if (!(delta > 0)) return 0;
  return delta > TOAST_FRAME_CAP_MS ? TOAST_FRAME_CAP_MS : delta;
}

/**
 * 扣完这一帧之后，一条 toast 还剩多少毫秒。
 * - 看不见：原样不动（暂停，不是清零）；
 * - 看得见：减掉 elapsed，最多减到 0，不会变负；
 * - 进多少脏数（NaN / 负数）都夹在合法范围里，不抛。
 */
export function toastLeftAfter(leftMs: number, elapsedMs: number, visible: boolean): number {
  const base = Number.isFinite(leftMs) && leftMs > 0 ? leftMs : 0;
  if (!visible) return base;
  const elapsed = Number.isFinite(elapsedMs) && elapsedMs > 0 ? elapsedMs : 0;
  return base - elapsed > 0 ? base - elapsed : 0;
}

/** 剩余毫秒 → 不透明度：剩 ≥ 350ms 是 1，最后 350ms 线性到 0。脏数按 0。 */
export function toastFadeOpacity(leftMs: number): number {
  if (!Number.isFinite(leftMs) || leftMs <= 0) return 0;
  return Math.min(1, leftMs / TOAST_FADE_MS);
}

/** 剩余时间到点没有（`hud.ts` 据此 `remove()` 节点）。 */
export function toastExpired(leftMs: number): boolean {
  return !(leftMs > 0);
}

/**
 * 批 MB57′（解 P1213）：未读浮层最多列几条。
 * 未读队列按到达顺序排（旧→新），浮层要「最新在前」。
 */
export const UNREAD_VIEW_MAX = 3;

/** 未读原文列表 → 浮层显示顺序：取最后 max 条，最新在前。脏 max 当 0 条。 */
export function unreadNewestFirst<T>(items: readonly T[], max = UNREAD_VIEW_MAX): T[] {
  const n = Number.isFinite(max) ? Math.floor(max) : 0;
  if (n <= 0) return [];
  return items.slice(-n).reverse();
}

/**
 * 批 MB57′（解 P1215）：未读标记的 aria-label（含「新消息 N」）；0 条给空串。
 * 批 MB62′（解 P1236）：covered > 0 时把「还有 M 条被覆盖」也念出来；0 保持旧读法。
 */
export function unreadCountLabel(n: number, covered = 0): string {
  if (!Number.isFinite(n) || n <= 0) return "";
  const base = `新消息 ${Math.floor(n)} 条`;
  if (Number.isFinite(covered) && covered > 0) {
    return `${base}，还有 ${Math.floor(covered)} 条被覆盖，点开看`;
  }
  return `新消息 ${Math.floor(n)} 条，点开看`;
}

/**
 * 批 MB57′（解 P1215）：读屏播报（aria-live / role=status）的文案；0 条给空串。
 * 批 MB62′（解 P1236）：covered > 0 时把「还有 M 条被覆盖」也念出来；0 保持旧读法。
 */
export function unreadLiveText(n: number, covered = 0): string {
  if (!Number.isFinite(n) || n <= 0) return "";
  const base = `新消息 ${Math.floor(n)} 条`;
  if (Number.isFinite(covered) && covered > 0) {
    return `${base}，还有 ${Math.floor(covered)} 条被覆盖`;
  }
  return `新消息 ${Math.floor(n)} 条`;
}

/**
 * 批 MB58′（解 P1217）：未读标记的可见文案。
 * 旧 bug：连发 4 条时最老那条被 DOM 上限顶掉，计数从 4 悄悄变成 3，玩家永远不知道。
 * 现在只要树里真有被顶掉的未读，就把「还有 N 条被覆盖」跟在数字后面。
 */
export function unreadMarkText(n: number, covered = 0): string {
  if (!Number.isFinite(n) || n <= 0) return "";
  const base = `新消息 ${Math.floor(n)}`;
  if (!Number.isFinite(covered) || covered <= 0) return base;
  return `${base} · 还有 ${Math.floor(covered)} 条被覆盖`;
}

/** 批 MB58′（解 P1217）：浮层里的被覆盖说明；没有被顶掉的未读时给空串。 */
export function unreadCoveredText(covered: number): string {
  if (!Number.isFinite(covered) || covered <= 0) return "";
  return `还有 ${Math.floor(covered)} 条被覆盖（只保留最近 ${UNREAD_VIEW_MAX} 条）`;
}
