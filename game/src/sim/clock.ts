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

export class SimClock {
  private acc = 0;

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
    const wall = Math.min(deltaMs, MAX_FRAME_MS);
    this.acc += wall * speed;
    const minutes = Math.floor(this.acc / this.msPerMinute);
    this.acc -= minutes * this.msPerMinute;
    return minutes;
  }

  reset(): void {
    this.acc = 0;
  }
}
