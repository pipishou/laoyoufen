import { describe, expect, it } from "vitest";
import { shouldRegister, type ShellEnv } from "./pwa";

/* 批 BW′（2026-12-01）：外壳注册判据。
 *
 * 这几条都是**真出过事**的情形，不是凑数：
 *  · 第 3 条是微信 X5：`navigator.serviceWorker` 是 undefined 但 `"serviceWorker" in navigator`
 *    仍然为 true，早期写法直接读 `.register` 抛 TypeError，整局白屏（`h5_probe` 抓到的）。
 *  · 第 4 条是「http 直连 IP 不是安全上下文」——`8.134.86.249:80` 下必须不注册，
 *    否则控制台多一条 `SecurityError`，而它会被 `eye_gate` 判红。
 *  · 判据用 `window.isSecureContext`，**不许比主机名**：发布包里出现 `localhost` /
 *    `127.0.0.1` 会被 `debug_exit_gate` 的第 4 条按住（本批第一次跑就撞上了）。
 */

const base: ShellEnv = { prod: true, secureContext: true, hasSwRegister: true };

describe("外壳注册判据（批 BW′）", () => {
  it("生产 + 安全上下文 + 有 register ⇒ 注册", () => {
    expect(shouldRegister(base)).toBe(true);
  });

  it("dev 构建一律不注册（会缓存 HMR 模块，改一行代码看不到效果）", () => {
    expect(shouldRegister({ ...base, prod: false })).toBe(false);
  });

  it("`navigator.serviceWorker` 是 undefined（微信 X5）⇒ 不注册、不抛异常", () => {
    expect(shouldRegister({ ...base, hasSwRegister: false })).toBe(false);
  });

  it("非安全上下文（http 直连 IP）⇒ 不注册", () => {
    expect(shouldRegister({ ...base, secureContext: false })).toBe(false);
  });

  it("三项缺任何一项都不注册（不许有「差不多能行」的中间态）", () => {
    expect(shouldRegister({ prod: false, secureContext: false, hasSwRegister: false })).toBe(false);
    expect(shouldRegister({ prod: true, secureContext: false, hasSwRegister: true })).toBe(false);
    expect(shouldRegister({ prod: false, secureContext: true, hasSwRegister: true })).toBe(false);
  });
});
