/**
 * 批 MB56′（P1170 低帧率下游戏时钟匀速）的单测。
 *
 * 平时 60fps × 16 倍速：`16.7ms × 16 = 267ms`，旧写法先乘后封顶（250ms）就已经丢了一点；
 * 低帧率（17fps 的 59ms × 16 = 944ms）会被 250 的顶吃掉四分之三 —— 16× 实际只剩 ~4×。
 * 本批把 MAX_FRAME_MS 抬到 1000（1fps），并把倍速挪到「封顶之后」：
 *   `push(deltaMs, speed = 1)` 先 `Math.min(deltaMs, MAX_FRAME_MS)` 再乘 speed。
 * 切后台回来的一次大 delta 仍被封顶（16× 最多补 16 分钟，不会一帧跳一天）。
 *
 * `render/world.ts` 的接线用源码断言钉住（Node 环境跑不了 Phaser）。
 */
import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import { MAX_FRAME_MS, MS_PER_MINUTE, SimClock } from "../src/sim/clock";

const GAME = new URL("..", import.meta.url);
const read = (rel: string): string =>
  readFileSync(new URL(rel, GAME), "utf8").replace(/\r\n/g, "\n");
const stripComments = (src: string): string =>
  src.replace(/\/\*[\s\S]*?\*\//g, "").replace(/^\s*\/\/.*$/gm, "");

const CLOCK_TS = stripComments(read("src/sim/clock.ts"));
const WORLD_TS = stripComments(read("src/render/world.ts"));

function runFrames(deltaMs: number, frames: number, speed: number): number {
  const c = new SimClock();
  let total = 0;
  for (let i = 0; i < frames; i++) total += c.push(deltaMs, speed);
  return total;
}

describe("P1170 · 封顶口径与倍速位置", () => {
  it("MAX_FRAME_MS 从 250 抬到 1000（1fps）；MS_PER_MINUTE 没动", () => {
    expect(MS_PER_MINUTE).toBe(1000);
    expect(MAX_FRAME_MS).toBe(1000);
    expect(CLOCK_TS).toContain("export const MAX_FRAME_MS = 1000;");
  });

  it("push 的签名带 speed（默认 1），源码里是「先封顶、再乘倍速」", () => {
    expect(CLOCK_TS).toMatch(/push\(deltaMs: number, speed = 1\): number/);
    expect(CLOCK_TS).toContain("Math.min(deltaMs, MAX_FRAME_MS)");
    expect(CLOCK_TS).not.toMatch(/Math\.min\(deltaMs,\s*MAX_FRAME_MS\)\s*\*/);
    expect(CLOCK_TS.indexOf("* speed")).toBeGreaterThan(CLOCK_TS.indexOf("Math.min(deltaMs, MAX_FRAME_MS)"));
  });

  it("world.ts：时钟拿 delta 与倍速分开传；syncActors 的 dt 仍是 min(delta, 250)", () => {
    expect(WORLD_TS).toContain("this.clock.push(delta, this.getSpeed())");
    expect(WORLD_TS).not.toContain("this.clock.push(delta * this.getSpeed())");
    expect(WORLD_TS).toContain("const dt = Math.min(delta, 250);");
    expect(WORLD_TS).toMatch(/syncActors\(st, dt\)/);
  });
});

describe("P1170 · 倍速移出封顶后的推进量", () => {
  it("60fps（16.7ms）×16：1 秒约 16 分钟（±1，旧写法 15）", () => {
    const total = runFrames(16.7, 60, 16);
    expect(Math.abs(total - 16)).toBeLessThanOrEqual(1);
    expect(total).toBe(16);
  });

  it("17fps（59ms）×16：1 秒 ≥ 15 分钟（旧写法封顶只剩 ~4）", () => {
    const total = runFrames(59, 17, 16);
    expect(total).toBeGreaterThanOrEqual(15);
    expect(total).toBe(16);
  });

  it("3fps（333ms）×1：约 1 分钟/秒（60 帧 ≈ 19.98 分钟 ≥18；旧写法只剩 15）", () => {
    const total = runFrames(333, 60, 1);
    expect(total).toBeGreaterThanOrEqual(18);
    expect(Math.abs(total - 20)).toBeLessThanOrEqual(1);
    expect(total).toBe(19);
  });

  it("3fps ×16：仍是 16 倍速（60 帧 ≈ 319.7 分钟；旧写法只剩 240）", () => {
    const total = runFrames(333, 60, 16);
    expect(total).toBeGreaterThanOrEqual(300);
    expect(total).toBe(319);
  });

  it("同 1 秒墙钟，60fps 与 17fps 在 16× 下的推进量一致（相差 ≤1 分钟）", () => {
    expect(Math.abs(runFrames(16.7, 60, 16) - runFrames(59, 17, 16))).toBeLessThanOrEqual(1);
  });

  it("余数跨帧累计：倍速乘出来的零头不丢（SimClock(100) + speed 16）", () => {
    const c = new SimClock(100);
    expect(c.push(30, 16)).toBe(4); // 480ms → 4 分，剩 80
    expect(c.push(30, 16)).toBe(5); // 480 + 80 = 560 → 5 分，剩 60
  });
});

describe("P1170 · 封顶边界与其他入参", () => {
  it("一次 30 秒的大 delta 仍被封顶：1× 只补 1 分钟、16× 只补 16 分钟", () => {
    expect(new SimClock().push(30_000)).toBe(1);
    expect(new SimClock().push(30_000, 16)).toBe(16);
    expect(new SimClock().push(30_000)).not.toBe(30);
  });

  it("1fps 整帧不封（1000ms 全算）；MB60′ 起 4000ms 内的极低帧率帧也全算（2500ms×16=40）", () => {
    expect(new SimClock().push(1000, 1)).toBe(1);
    expect(new SimClock().push(1001, 1)).toBe(1);
    expect(new SimClock().push(1000, 16)).toBe(16);
    // 批 MB60′（P1223）：2500ms 是 0.4fps 的可见帧，按真实墙钟算 2500×16=40000ms → 40 分（旧口径砍到 1000 给 16）。
    expect(new SimClock().push(2500, 16)).toBe(40);
  });

  it("旧行为不变：默认 speed=1；push(60_000) 在 SimClock(100) 下等于 floor(MAX_FRAME_MS/100)", () => {
    const c = new SimClock(100);
    expect(c.push(60_000)).toBe(Math.floor(MAX_FRAME_MS / 100));
    expect(c.push(60_000)).toBe(10);
  });

  it("非正数 / NaN / Infinity 的 delta 或 speed 都不推进", () => {
    const c = new SimClock();
    expect(c.push(0)).toBe(0);
    expect(c.push(-500)).toBe(0);
    expect(c.push(Number.NaN)).toBe(0);
    expect(c.push(Number.POSITIVE_INFINITY)).toBe(0);
    expect(c.push(500, 0)).toBe(0);
    expect(c.push(500, -1)).toBe(0);
    expect(c.push(500, Number.NaN)).toBe(0);
    expect(c.push(500, Number.POSITIVE_INFINITY)).toBe(0);
    // 坏入参不会污染积蓄值：再推 1000ms 还是整 1 分钟
    expect(c.push(1000, 1)).toBe(1);
  });
});
