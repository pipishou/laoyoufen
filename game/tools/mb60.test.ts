/**
 * 批 MB60′（P1223 / P1224 / P1227）的单测：极低帧率、自有墙钟、切后台不补。
 *
 * P1223：可见期 ≤4000ms 的单帧按真实墙钟计（2000ms 的 0.5fps 帧不再被砍成 1000ms）；
 *        超过 4000ms 的一跳视为挂起，退回 MAX_FRAME_MS=1000 的旧顶。
 * P1224：WorldScene.update 把时钟喂给自有墙钟 performance.now 差值（不喂 Phaser delta）；
 *        动画仍用 Phaser 的 delta，`const dt = Math.min(delta, 250);` 不动。
 * P1227：SimClock.setHidden(true) 期间 push 返回 0（蓄时余数保留），回来不补隐藏那段。
 */
import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import { MAX_FRAME_MS, MAX_VISIBLE_FRAME_MS, MS_PER_MINUTE, SimClock } from "../src/sim/clock";

const GAME = new URL("..", import.meta.url);
const read = (rel: string): string =>
  readFileSync(new URL(rel, GAME), "utf8").replace(/\r\n/g, "\n");
const stripComments = (src: string): string =>
  src.replace(/\/\*[\s\S]*?\*\//g, "").replace(/^\s*\/\/.*$/gm, "");

const CLOCK_TS = stripComments(read("src/sim/clock.ts"));
const WORLD_TS = stripComments(read("src/render/world.ts"));

function runFrames(deltaMs: number, frames: number, speed: number, c = new SimClock()): number {
  let total = 0;
  for (let i = 0; i < frames; i++) total += c.push(deltaMs, speed);
  return total;
}

describe("P1223 · 可见期极低帧率不再被 1fps 顶砍掉", () => {
  it("常量：MAX_FRAME_MS 仍是 1000；新增 MAX_VISIBLE_FRAME_MS=4000；MS_PER_MINUTE 没动", () => {
    expect(MS_PER_MINUTE).toBe(1000);
    expect(MAX_FRAME_MS).toBe(1000);
    expect(MAX_VISIBLE_FRAME_MS).toBe(4000);
    expect(CLOCK_TS).toContain("export const MAX_FRAME_MS = 1000;");
    expect(CLOCK_TS).toContain("export const MAX_VISIBLE_FRAME_MS = 4000;");
  });

  it("0.5fps（2000ms/帧）×16：每 2 秒推进 32 分 = 16 分/秒（旧写法只有 8 分/秒）", () => {
    const c = new SimClock();
    expect(c.push(2000, 16)).toBe(32);
    expect(c.push(2000, 16)).toBe(32);
    // 3 帧 6 秒 = 96 分 → 16 分/秒
    expect(runFrames(2000, 3, 16)).toBe(96);
  });

  it("rAF 节流到 500ms 帧（2fps）×16：1 秒 2 帧 = 16 分 ≥12", () => {
    expect(runFrames(500, 2, 16)).toBe(16);
    expect(runFrames(500, 10, 16)).toBe(80);
  });

  it("稳态读数不退：60fps 与 20fps ×16 仍是 16 分/秒", () => {
    expect(runFrames(16.7, 60, 16)).toBe(16);
    expect(runFrames(50, 20, 16)).toBe(16);
  });

  it("≤4000ms 的帧全算；>4000ms 的挂起大跳退回 1000ms 旧顶", () => {
    expect(new SimClock().push(4000, 1)).toBe(4);
    expect(new SimClock().push(4001, 1)).toBe(1);
    expect(new SimClock().push(30_000, 1)).toBe(1);
    expect(new SimClock().push(30_000, 16)).toBe(16);
    expect(new SimClock().push(60_000)).toBe(1);
    // SimClock(100) 的旧断言语义不变：60_000ms 被封到 1000ms → 10 份
    expect(new SimClock(100).push(60_000)).toBe(Math.floor(MAX_FRAME_MS / 100));
  });

  it("余数与坏入参语义保留：2000ms×16 后余数 0；NaN/负数/0 不推进", () => {
    const c = new SimClock();
    expect(c.push(0)).toBe(0);
    expect(c.push(-500)).toBe(0);
    expect(c.push(Number.NaN)).toBe(0);
    expect(c.push(Number.POSITIVE_INFINITY)).toBe(0);
    expect(c.push(500, 0)).toBe(0);
    expect(c.push(500, -1)).toBe(0);
    expect(c.push(2000, 16)).toBe(32);
  });

  it("源码：push 里先判 hidden 返回 0，再按 MAX_VISIBLE_FRAME_MS 分流", () => {
    expect(CLOCK_TS).toMatch(/if \(this\.hidden\) return 0;/);
    expect(CLOCK_TS).toContain("deltaMs <= MAX_VISIBLE_FRAME_MS ? deltaMs : Math.min(deltaMs, MAX_FRAME_MS)");
  });
});

describe("P1227 · 切后台/页面隐藏期间时钟暂停、回来不补", () => {
  it("setHidden(true) 后 push 一律 0，蓄时余数/acc 不被吃掉", () => {
    const c = new SimClock();
    // 先攒 600ms（不足 1 分钟，留在 acc 里）
    expect(c.push(600, 1)).toBe(0);
    c.setHidden(true);
    expect(c.isHidden()).toBe(true);
    // 隐藏 3 秒、不管来多大的 delta 都不推进
    expect(c.push(3000, 1)).toBe(0);
    expect(c.push(60_000, 16)).toBe(0);
    // 隐藏那段不算数：1× 下回来第一帧 400ms 才够 600+400=1000 → 1 分
    c.setHidden(false);
    expect(c.isHidden()).toBe(false);
    expect(c.push(400, 1)).toBe(1);
  });

  it("隐藏期间 ×16 也不补：回来第一帧只按那一帧自己的墙钟算", () => {
    const c = new SimClock();
    c.setHidden(true);
    expect(c.push(3000, 16)).toBe(0);
    c.setHidden(false);
    // 回来第一帧 62.5ms ×16 = 1000ms → 1 分（不是 3×16=48 分）
    expect(c.push(62.5, 16)).toBe(1);
  });

  it("表驱动：隐藏 −N 帧 − 回前台一帧，总推进只等于可见帧之和", () => {
    const c = new SimClock();
    let total = 0;
    total += c.push(500, 1); // 可见
    c.setHidden(true);
    for (let i = 0; i < 6; i++) total += c.push(500, 1); // 隐藏 3 秒
    c.setHidden(false);
    total += c.push(500, 1); // 回来第一帧（只算自己的 500ms）
    expect(total).toBe(1); // 500+500=1000 → 1 分
  });
});

describe("P1224 · WorldScene 用自有墙钟喂时钟，不喂 Phaser delta", () => {
  it("world.ts：有 lastWall、visibilitychange 监听、document.hidden 门、performance.now 差值", () => {
    expect(WORLD_TS).toMatch(/private lastWall = 0;/);
    expect(WORLD_TS).toContain('document.addEventListener("visibilitychange", onVisibility)');
    expect(WORLD_TS).toContain('document.removeEventListener("visibilitychange", onVisibility)');
    expect(WORLD_TS).toContain("this.clock.setHidden(hidden)");
    expect(WORLD_TS).toContain("performance.now()");
    expect(WORLD_TS).toMatch(/delta = now - this\.lastWall;/);
    // 首帧/隐藏帧只建基准：delta = 0，不推进
    expect(WORLD_TS).toMatch(/this\.lastWall = now;\s*\n\s*delta = 0;/);
  });

  it("world.ts：动画仍用 Phaser delta（movePlayer / dt 250 行不动），clock.push 字面仍在", () => {
    expect(WORLD_TS).toContain("this.movePlayer(delta);");
    expect(WORLD_TS).toContain("const dt = Math.min(delta, 250);");
    expect(WORLD_TS).toMatch(/syncActors\(st, dt\)/);
    expect(WORLD_TS).toContain("this.clock.push(delta, this.getSpeed())");
    expect(WORLD_TS).not.toContain("this.clock.push(delta * this.getSpeed())");
  });
});
