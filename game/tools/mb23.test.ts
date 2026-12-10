/*
 批 MB23′ / P921：底栏地板的环路 + 横屏营业期三按钮点不到。
 这两条都不是「审美」问题，是**玩家点不动**：判据必须钉在数值上。
*/
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, resolve } from "node:path";
import { describe, it, expect } from "vitest";

const HERE = dirname(fileURLToPath(import.meta.url));
const SRC = resolve(HERE, "..", "src");
const read = (rel: string) => readFileSync(resolve(SRC, rel), "utf8");

const RESP = read("ui/hud.responsive.css");

describe("P921 · 底栏地板不许吃 --tap-floor", () => {
  it("#phone-dock 自己钉 44 屏幕像素", () => {
    const block = RESP.slice(RESP.indexOf("#phone-dock {"), RESP.indexOf("#phone-dock {") + 900);
    expect(block).toContain("--tap-floor: 44px;");
  });

  it("病根写进注释：dock 不在舞台 transform 里、两边互为输入", () => {
    const at = RESP.indexOf("--tap-floor: 44px;");
    const note = RESP.slice(Math.max(0, at - 900), at);
    expect(note).toContain("dock 不参与舞台 `transform`");
    expect(note).toMatch(/互为输入|环路/);
    expect(note).toContain("456");
  });

  it("横屏 #right 有上界并且自己滚（--tap-min 会把按钮放大到 110 舞台像素）", () => {
    const at = RESP.indexOf('html[data-stage="landscape"] #right {');
    expect(at).toBeGreaterThan(-1);
    const block = RESP.slice(at, at + 400);
    // 批 MB24′（P961）把它换成了变量：值仍是 70（顶栏 56 + 两侧各 7），这里钉「数值 + 来源」
    expect(block).toContain("max-height: calc(100% - var(--right-reserve));");
    expect(RESP).toContain("--right-reserve: calc(56px + 14px);");
    expect(block).toContain("overflow-y: auto;");
  });

  it("横屏触屏把 .frenzy 排到最前（纯 order，不动 DOM），且只在粗指针下生效", () => {
    const at = RESP.indexOf("html[data-stage=\"landscape\"] #right > .frenzy");
    expect(at).toBeGreaterThan(-1);
    const around = RESP.slice(Math.max(0, at - 500), at + 120);
    expect(around).toContain("@media (pointer: coarse)");
    expect(around).toContain("order: -1;");
    expect(around).toContain("display: flex;");
  });

  it("竖屏那一份 #right 没被这条改动带偏（仍按 --pd-right 定高并自己滚）", () => {
    const at = RESP.indexOf('html[data-stage="portrait"] #right {');
    expect(at).toBeGreaterThan(-1);
    const block = RESP.slice(at, at + 400);
    expect(block).toContain("height: var(--pd-right);");
    expect(block).toContain("overflow-y: auto;");
  });
});

describe("P921 · 三枚营业期按钮是同一个容器里的三件事", () => {
  it("hud.ts 里三枚按钮都在 .fzacts 里，且都带 data- 钩子", () => {
    const hud = read("ui/hud.ts");
    expect(hud).toContain('<div class="fzacts" data-fzacts>');
    expect(hud).toContain('data-frenzy-open');
    expect(hud).toContain('data-shift="serve"');
    expect(hud).toContain('data-shift="pull"');
  });

  it("门槛只在 sim/frenzy.ts 判，界面不重算（这条是防止以后有人把数值抄进 CSS）", () => {
    const hud = read("ui/hud.ts");
    const at = hud.indexOf('class="fzactions"');
    expect(hud).toContain("frenzyManualCheck");
    expect(hud).toContain("shiftCheck");
    expect(at).toBe(-1); // 容器叫 fzacts，不叫 fzactions（改名要同步改探针）
  });
});
