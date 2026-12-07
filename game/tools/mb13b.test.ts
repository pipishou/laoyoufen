/**
 * 批 MB13′ 结构契约（P820）：把「帧差门为什么不再偶发红」钉进源码。
 *
 * 这条缺口的历史：`setup/375x667` 偶发报 `尺寸变了 (313,287) → (313,255)`，
 * 全量跑偶尔撞上、单跑常绿，被当成「抖动」放了两个批次。
 * 实测根因不在像素，在**夹具里混进了随机数**：
 *   `game/src/ui/setup.ts:50` 用 `Date.now()` 做名字种子 → 五个随机店名决定 `.namechips`
 *   占 58 还是 90 px → `.sitegrid`（`flex:1 1 auto` 的滚动容器）被挤掉 32 px →
 *   元素截图尺寸跟着变 → `size_mismatch`。
 *
 * 所以这里的断言全是「修法还在不在」：
 *   ① 种子必须在 `new_page()` **之前**注册（注册晚了，`Date.now()` 已经取过真时间）；
 *   ② `settle()` 三条纪律（字体就绪 / 暂停动画 / 布局连读两次一致）一个不许少；
 *   ③ `settle()` 必须在 `screenshot()` 之前调用，且把「不稳的格子」落进 `settle.json`；
 *   ④ 两个判别力后门（`--no-seed-pin` / `--no-settle`）必须接到 `capture()` 上；
 *   ⑤ 病根说明必须留在源码里 —— 否则下次有人「清理注释」，32 px 会原样回来。
 *
 * 放 `game/tools/`（不是 `src/`）：`tsconfig.json` 的 include 只有 `src` 与 `vite.config.ts`，
 * 放 `src/` 里 `import "node:fs"` 会 TS2591；`vitest` 走 esbuild 不查 include。
 */
import { describe, expect, it } from "vitest";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";

const HERE = dirname(fileURLToPath(import.meta.url));
const ROOT = join(HERE, "..", "..");
const PROBE = join(ROOT, "tools", "gate", "framediff_probe.py");

/** 仓库里是 CRLF，直接匹配 `\n` 会永远 miss。 */
function raw(): string {
  return readFileSync(PROBE, "utf8").replace(/\r\n/g, "\n");
}

/**
 * 剥掉 Python 的 `#` 注释，但**保留字符串里的内容**。
 *
 * 这里需要两份视图：
 *   · 断言「调用顺序」要看代码（注释里也写着 `new_page()`，不剥会误判）；
 *   · 断言「JS 里有 `same >= 2`」要看 `r"""…"""` 里的 JS（剥过头就永远红）。
 * 所以只剥真正的 `#` 注释，三引号/单双引号内容原样保留。
 */
function code(): string {
  const src = raw();
  let out = "";
  let i = 0;
  let quote: string | null = null;
  while (i < src.length) {
    const ch = src[i];
    if (quote !== null) {
      if (quote.length === 3) {
        if (src.startsWith(quote, i)) {
          out += quote;
          i += 3;
          quote = null;
        } else {
          out += ch;
          i += 1;
        }
        continue;
      }
      if (ch === "\\") {
        out += src.slice(i, i + 2);
        i += 2;
        continue;
      }
      out += ch;
      i += 1;
      if (ch === quote) quote = null;
      continue;
    }
    if (ch === "#") {
      while (i < src.length && src[i] !== "\n") i += 1;
      continue;
    }
    const triple = src.slice(i, i + 3);
    if (triple === '"""' || triple === "'''") {
      out += triple;
      i += 3;
      quote = triple;
      continue;
    }
    if (ch === '"' || ch === "'") {
      out += ch;
      i += 1;
      quote = ch;
      continue;
    }
    out += ch;
    i += 1;
  }
  return out;
}

describe("批 MB13′ · P820 帧差可重复", () => {
  it("名字种子在 new_page() 之前注册（晚一步就取到真时间）", () => {
    const src = code();
    const pin = src.indexOf("ctx.add_init_script(SEED_PIN)");
    const page = src.indexOf("page = ctx.new_page()");
    expect(pin).toBeGreaterThan(-1);
    expect(page).toBeGreaterThan(-1);
    expect(pin).toBeLessThan(page);
  });

  it("种子是常数，且注释里写着为什么是这个值", () => {
    const src = raw();
    expect(src).toMatch(/SEED_PIN_MS = 1\d{12}\b/);
    expect(src).toContain('SEED_PIN = "Date.now = () => %d;" % SEED_PIN_MS');
    // 挑值理由必须留着：与现有基准同一行数（chipsH 58 / grid 286.13），不必重存八份基准
    expect(src).toContain("chipsH 58");
    expect(src).toContain("286.13");
  });

  it("settle() 三条纪律齐全（字体 / 动画 / 布局连读两次）", () => {
    const src = code();
    expect(src).toContain("def settle(page");
    expect(src).toContain("document.fonts.ready");
    expect(src).toContain("animation-play-state:paused");
    expect(src).toContain("transition:none");
    expect(src).toContain("same >= 2");
    // 布局签名必须把「盒子尺寸 + 文档总高」一起看：只看高度会漏掉「宽了 1 px」
    expect(src).toContain("getBoundingClientRect");
    expect(src).toContain("document.documentElement.scrollHeight");
  });

  it("settle() 在 screenshot() 之前，且不稳的格子落进 settle.json", () => {
    const src = code();
    const settleCall = src.indexOf("settle(page, st.selector)");
    const shot = src.indexOf("target.screenshot(");
    expect(settleCall).toBeGreaterThan(-1);
    expect(shot).toBeGreaterThan(-1);
    expect(settleCall).toBeLessThan(shot);
    expect(src).toContain('"settle.json"');
    expect(src).toContain('"unstable"');
    // 报告里也要能查到（下次有人报「偶发红」，先看这次是不是没静定）
    expect(src).toContain('"use_settle": not args.no_settle');
  });

  it("两个判别力后门接到 capture() 上，默认仍然是「都开着」", () => {
    const src = code();
    expect(src).toContain('"--no-seed-pin"');
    expect(src).toContain('"--no-settle"');
    expect(src).toContain("seed_pin=not args.no_seed_pin");
    expect(src).toContain("use_settle=not args.no_settle");
  });

  it("病根说明留在源码里（32 px 与 setup.ts 的种子那一行）", () => {
    const src = raw();
    expect(src).toContain("ui/setup.ts:50");
    expect(src).toContain("32 px");
    expect(src).toContain("254.13");
    // 这不是「字体/动画」那类抖动——别在下次排查时又被归到 wait_fonts 上
    expect(src).toContain("不是字体、不是动画、不是截图时机");
  });
});
