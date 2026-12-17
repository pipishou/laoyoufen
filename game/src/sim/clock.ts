/**
 * 真实毫秒 → 游戏分钟的蓄时器。
 * 抽出来是为了能脱离 Phaser 单测：无头浏览器里 rAF 帧数不可控，
 * 靠截图验不出时钟；逻辑一旦放进 Scene.update 就只能靠肉眼。
 */
export const MS_PER_MINUTE = 1000;

/**
 * 单帧最大计入时长（墙钟，毫秒）：1000ms 即 1fps。
 * 低于 1fps 的卡顿、以及标签页切后台再回来的大 delta（可能是几十秒）会被封顶，
 * 不会一帧跳掉一整天 —— 16× 时一次最多也只补 16 分钟。（批 MB56′ · P1170）
 */
export const MAX_FRAME_MS = 1000;

/**
 * 批 MB60′（P1223）：可见期「极低帧率」单帧的计入口径。
 * 0.5fps（2000ms 一帧）这类卡顿仍按真实经过时间算（这里给 4000ms 的容差）；
 * 只有超过 4000ms 的一跳（挂起 / 断点后的大 delta）才视为异常，退回 MAX_FRAME_MS 的旧顶 1fps。
 */
export const MAX_VISIBLE_FRAME_MS = 4000;

export class SimClock {
  private acc = 0;
  /** 批 MB60′（P1227）：页面隐藏（切后台/锁屏）期间时钟暂停、回来不补。不读 DOM，由 Scene 喂。 */
  private hidden = false;

  constructor(private readonly msPerMinute: number = MS_PER_MINUTE) {
    if (!(msPerMinute > 0)) throw new Error("msPerMinute 必须大于 0");
  }

  /**
   * 返回本次应当推进的整分钟数；余数留到下一帧。
   * 倍速 (`speed`, 1/4/8/16) 在封顶之后才乘：先按墙钟把这一帧裁到 MAX_FRAME_MS，
   * 再乘倍速。旧写法 `push(delta * speed)` 是先乘数再封顶 —— 低帧率 + 高倍速时
   * 被 250ms 的顶吃掉（17fps ×16 实际只有 ~4×），P1170 修的就是这个。
   */
  push(deltaMs: number, speed = 1): number {
    if (!Number.isFinite(deltaMs) || deltaMs <= 0) return 0;
    if (!Number.isFinite(speed) || speed <= 0) return 0;
    if (this.hidden) return 0;
    // 批 MB60′（P1223）：≤4000ms 的可见帧按真实墙钟算（2000ms 的 0.5fps 帧不再被砍半）；
    // 超过 4000ms 的单帧视为挂起/大跳，退回旧顶（1fps 的 MAX_FRAME_MS），不当成真走过的时间。
    const wall = deltaMs <= MAX_VISIBLE_FRAME_MS ? deltaMs : Math.min(deltaMs, MAX_FRAME_MS);
    this.acc += wall * speed;
    const minutes = Math.floor(this.acc / this.msPerMinute);
    this.acc -= minutes * this.msPerMinute;
    return minutes;
  }

  /** 批 MB60′（P1227）：hidden=true 期间 push 一律 0（蓄时余数保留），回来不补隐藏那段。 */
  setHidden(hidden: boolean): void {
    this.hidden = hidden;
  }

  isHidden(): boolean {
    return this.hidden;
  }

  reset(): void {
    this.acc = 0;
  }
}
