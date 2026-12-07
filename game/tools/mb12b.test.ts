/**
 * 批 MB12′ 结构契约（P813 / P815 / P816）：把「探针这把尺子」怎么量钉住。
 *
 * 这三条缺口都不是产品缺陷，而是 **尺子本身不够用**：
 *   - P813 只量 393×852 一档 ⇒ 320 档的长页（店铺 sh 37,059）滚不到底，报「到底 False」
 *   - P815 console 白名单只按 `/laoyou-api/` 放行 ⇒ 任何别的 404 都被静默吞掉
 *   - P816 没有 trace ⇒ 出了问题只能看静态截图，看不到「滚到哪儿、点了什么」
 *
 * 所以这批的测试全部是**对源码的结构断言**：探针改坏了，产品再好也量不出来。
 * 放 `game/tools/`（不是 `src/`）：`tsconfig.json` 的 include 只有 `src` 与 `vite.config.ts`，
 * 放进去会为了读文件把 node 类型拉进产物；`vitest` 走 esbuild 不查 include，这里能用 `node:fs`。
 */
import { describe, expect, it } from "vitest";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";

const HERE = dirname(fileURLToPath(import.meta.url));
const ROOT = join(HERE, "..", "..");
const IOS = join(ROOT, "tools", "gate", "ios_probe.py");

/** 读源码统一成 LF：仓库里是 CRLF，直接匹配 `\n` 会永远 miss。 */
function read(p: string): string {
  return readFileSync(p, "utf8").replace(/\r\n/g, "\n");
}

/**
 * 剥 Python 注释（只剥 `#`，且不在字符串里）。
 *
 * 为什么不用正则一把梭：探针里有两类「像注释的东西」——
 *   ① `r"""…"""` 里的 JS，里面有 `console.error(`、`fetch(...) // 说明` 这种真代码
 *   ② 文档串里的示例命令（`--trace …`）
 * 早先版本用 `replace(/\/\*…\*\//g)` + 去 `"""…"""` + 去 `//`，把 ① 连根拔掉，于是
 * 「有 console.error」这条判据永远红 —— 而那正是 P815 自证要的那一行。
 */
function code(): string {
  const src = read(IOS);
  const n = src.length;
  let out = "";
  let i = 0;
  let quote: string | null = null;
  while (i < n) {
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
      if (ch === quote) {
        out += ch;
        i += 1;
        quote = null;
        continue;
      }
      out += ch;
      i += 1;
      continue;
    }
    if (ch === "#") {
      while (i < n && src[i] !== "\n") i += 1;
      continue;
    }
    if (src.startsWith('"""', i) || src.startsWith("'''", i)) {
      quote = src.slice(i, i + 3);
      out += quote;
      i += 3;
      continue;
    }
    if (ch === '"' || ch === "'") {
      quote = ch;
      out += ch;
      i += 1;
      continue;
    }
    out += ch;
    i += 1;
  }
  return out;
}

describe("批 MB12′ · 探针补强（P813 / P815 / P816）", () => {
  it("P813：视口是多档参数，默认仍是 393×852，且解析器会挡住离谱尺寸", () => {
    const src = code();
    expect(src).toContain('"--viewport"');
    expect(src).toContain("def parse_viewports");
    expect(src).toMatch(/DEFAULT_VIEWPORTS\s*=\s*\[\(393,\s*852\)\]/);
    // 越界必须直接退出，不能悄悄改成默认值（否则「跑了 320 档」是假的）
    expect(src).toMatch(/240\s*<=\s*w\s*<=\s*4096/);
    expect(src).toContain("SystemExit");
    // 多档时判据名要带档位后缀，第一档保留原名（mb11b_probe 靠原名取值）
    expect(src).toContain("def vp_tag");
    expect(src).toContain('res["viewports"]');
  });

  it("P815：console 白名单是「具名资源 + 忽略原因」，未知 404 必须判红", () => {
    const src = code();
    expect(src).toContain("CONSOLE_ALLOW");
    expect(src).toContain('"match"');
    // 每一条白名单都必须写清「为什么可以吞」，否则下一个人只会往里加
    expect(src).toContain('"reason"');
    expect(src).toContain("def console_allowed");
    expect(src).toContain("def console_split");
    expect(src).toContain("console_clean");
    // 自证：只用 fetch 不够（404 是正常响应，浏览器不写 console error），必须显式报一条
    expect(src).toContain("inject_404");
    expect(src).toContain("console.error(");
  });

  it("P816：--trace 落 trace.zip，start/stop 都挂在浏览器上下文上", () => {
    const src = code();
    expect(src).toContain('"--trace"');
    expect(src).toContain("tracing.start");
    expect(src).toContain("tracing.stop");
    expect(src).toContain("trace-");
    expect(src).toContain(".zip");
    // 大小要记进结果，不然「trace 有了」无法判真假
    expect(src).toContain('"bytes"');
  });

  it("扫页有上限但能滚到底：步长按页面高度兜底，cap 仍 ≤ 60", () => {
    const src = code();
    const m = /SCROLL_MAX_STEPS\s*=\s*(\d+)/.exec(src);
    expect(m).toBeTruthy();
    expect(Number(m![1])).toBeGreaterThan(0);
    expect(Number(m![1])).toBeLessThanOrEqual(60);
    expect(src).toContain("for i in range(SCROLL_MAX_STEPS)");
    expect(src).toContain('if info["atBottom"]');
    // 320 档店铺页要滚 50 步：步长必须能按 (sh - ch) / cap 放大，否则永远报「到底 False」
    expect(src).toContain("PANEL_GEOM");
    expect(src).toMatch(/SCROLL_MAX_STEPS\s*-\s*2/);
    expect(src).toContain("pg.evaluate(SCROLL_PANEL, step)");
  });
});
