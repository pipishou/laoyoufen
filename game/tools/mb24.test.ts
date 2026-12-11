/**
 * 批 MB24′ 主窗（解 P950 / P961 / P962）：
 * - 横屏字号按「落屏像素」反算上限，桌面/竖屏一个数都不许动；
 * - `#right` 的让位量从变量推导，不许再写 `calc(100% - 70px)` 这种目测数；
 * - 底栏折叠状态三态可存（没设过 / 收起 / 展开），收起后只剩「≡ + 状态 + 一句提示」。
 */
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";

const root = fileURLToPath(new URL("../", import.meta.url));
/** 批 MB26′：断言里写的是带 `\n` 的多行片段，而新开的 worktree 会被 core.autocrlf
 *  转成 CRLF ⇒ 同一份源码在两棵树里一个绿一个红。统一按 LF 读，断言与检出方式无关。 */
const readLf = (rel: string): string =>
  readFileSync(root + rel, "utf8").replace(/\r\n/g, "\n");
const css = readLf("src/ui/hud.responsive.css");
const type = readLf("src/ui/type-scale.css");
const dock = readLf("src/ui/phoneDock.ts");

const landscapeBlock = (): string => {
  const at = type.indexOf('html[data-stage="landscape"]');
  expect(at, "横屏字号块要在 type-scale.css 里").toBeGreaterThan(-1);
  return type.slice(at, at + 1200);
};

describe("P950 横屏字号按落屏反算", () => {
  it("横屏块给六档都设了上限，且 t-0 上限不小于 40 舞台 px", () => {
    const block = landscapeBlock();
    for (const name of ["--t-0", "--t-1", "--t-2", "--t-3", "--t-4"]) {
      expect(block.includes(name + ":"), name + " 要重设").toBe(true);
    }
    expect(block).toContain("--t-0: min(44px, max(13.5px");
    // 批 MB25′（P976）：t-5 不再拍 44px，改成由 t-4 按 34/22 的比导出；
    // 强度不降 —— 还要求「横屏块里必须是比例式」且「全文不许再有字面 44px/34px」。
    expect(block).toContain("--t-5: calc(var(--t-4) * 1.5455);");
    expect(type).not.toContain("--t-5: 44px");
    expect(type).not.toContain("--t-5: 34px");
  });

  it("每条都用 `--stage-inv` 反算，不再只给舞台 px", () => {
    const block = landscapeBlock();
    expect(block.match(/var\(--stage-inv, 1\)/g)?.length ?? 0).toBeGreaterThanOrEqual(5);
    expect(block).toContain("max(13.5px");
  });

  it("桌面档（非横屏）的字号一个都没被改", () => {
    // 基础六档仍然是「上限 20 / 下限 13.5」这一套
    expect(type).toContain("--t-0: min(20px, max(13.5px, calc(13.5px * var(--stage-inv, 1))));");
    // 桌面覆盖块（宽屏那一段）仍是原来的 14px 反算
    expect(type).toContain("--t-0: calc(14px * var(--stage-inv, 1.5361));");
    expect(type).not.toMatch(/html\[data-stage="desktop"\][\s\S]{0,200}--t-0/);
  });
});

describe("P961 让位量从变量推导", () => {
  it("横屏声明了 --right-reserve，且 #right 用它", () => {
    const decl = css.indexOf("--right-reserve: calc(56px + 14px);");
    const use = css.indexOf("max-height: calc(100% - var(--right-reserve));");
    expect(decl, "横屏块里要声明让位变量").toBeGreaterThan(-1);
    expect(use, "#right 要用这个变量").toBeGreaterThan(decl);
    // 声明要在横屏块里面，不能落在 :root 上（否则竖屏也会跟着缩）
    const block = css.lastIndexOf('html[data-stage="landscape"]', decl);
    expect(block).toBeGreaterThan(-1);
    expect(decl - block).toBeLessThan(1200);
  });

  it("`calc(100% - 70px)` 这种目测数不许回来", () => {
    expect(css.includes("calc(100% - 70px)")).toBe(false);
  });
});

describe("P962 底栏折叠三态与收起后的入口", () => {
  it("readCollapsed 三态：没设过返回 null", () => {
    expect(dock).toContain("function readCollapsed(): boolean | null {");
    expect(dock).toContain('if (raw === "1") return true;');
    expect(dock).toContain('if (raw === "0") return false;');
    expect(dock).toContain("return null;");
  });

  it("writeCollapsed 两个方向都落字节", () => {
    expect(dock).toContain('setItem(COLLAPSED_KEY, on ? "1" : "0")');
  });

  it("默认收起由形态与高度决定，阈值 420", () => {
    expect(dock).toContain("function autoCollapsedFor(mode: string, vh: number): boolean {");
    expect(dock).toContain('return mode === "strip" && vh < 420;');
    expect(dock).toContain("if (stored === null) collapsed = autoCollapsedFor(mode, window.innerHeight);");
  });

  it("收起后有一句看得见的提示，且页签与设置收进展开态", () => {
    expect(dock).toContain('"操作栏已收起"');
    expect(css).toContain("#phone-dock .pd-collapsed-note {\n  display: none;");
    expect(css).toContain("body.dock-collapsed #phone-dock .pd-collapsed-note {\n  display: inline;");
    expect(css).toContain("body.dock-collapsed #phone-dock .pd-status > .btn {");
  });

  it("初次进入就把状态画上（aria 与类不能等玩家点一下才有）", () => {
    expect(dock).toContain("  applyCollapsed();\n  // Safari 14 之前只有 addListener");
  });
});
