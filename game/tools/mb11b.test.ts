/**
 * 批 MB11′ 结构契约（P805）：WebKit 探针补了店铺与配方两屏，这里把「怎么扫」钉住。
 *
 * 为什么放 `game/tools/`：`tsconfig.json` 的 include 只有 `src` 与 `vite.config.ts`，
 * 放进 `src/` 会为了一个读文件的测试把 node 类型拉进产物；`vitest` 走 esbuild，
 * 不查 `include`，所以这里能用 `node:fs`。
 */
import { describe, expect, it } from "vitest";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";

const HERE = dirname(fileURLToPath(import.meta.url));
const ROOT = join(HERE, "..", "..");
const IOS = join(ROOT, "tools", "gate", "ios_probe.py");
const PROBE = join(ROOT, "tools", "gate", "mb11b_probe.py");

/** 读源码时统一成 LF：仓库里这两个文件是 CRLF，直接匹配 `\n` 会永远 miss。 */
function read(p: string): string {
  return readFileSync(p, "utf8").replace(/\r\n/g, "\n");
}

/** 剥注释：判据只看代码，不看注释里「解 P805」这类字样（踩过：注释里写了就算过）。 */
function code(p: string): string {
  const src = read(p);
  return src.replace(/\/\*[\s\S]*?\*\//g, "").replace(/(?<!:)\/\/[^\n]*/g, "");
}

describe("批 MB11′ · WebKit 两屏（P805）", () => {
  it("店铺与配方都真的接进了 ios_probe，并按两屏循环出判据", () => {
    const src = code(IOS);
    expect(src).toContain('scan_panel(pg, "shop"');
    expect(src).toContain('scan_panel(pg, "recipe"');
    expect(src).toContain('for key in ("shop", "recipe")');
    expect(src).toContain('f"tap_floor[{key}]"');
    // 两屏截图必须落盘：没有图就没法人工复核「扫到哪儿了」
    expect(src).toContain("05-webkit-shop.png");
    expect(src).toContain("06-webkit-recipe.png");
  });

  it("滚页有上限、到底就停、每屏从顶部开始扫", () => {
    const src = code(IOS);
    const m = /SCROLL_MAX_STEPS\s*=\s*(\d+)/.exec(src);
    expect(m).toBeTruthy();
    const cap = Number(m![1]);
    expect(cap).toBeGreaterThan(0);
    expect(cap).toBeLessThanOrEqual(60); // 再大就是没找到「到底」的判据
    expect(src).toContain("for i in range(SCROLL_MAX_STEPS)");
    expect(src).toContain('if info["atBottom"]');
    // 切页签时 modalbody 会保留上一个页签的 scrollTop（MB11′ 踩过：recipe 从 5609 起扫）
    expect(src).toContain("b.scrollTop = 0");
  });

  it("面板内点击一律走 DOM 点击，不赌 Playwright 的命中测试", () => {
    const src = code(IOS);
    expect(src).toContain("def js_click");
    expect(src).toContain(".click(); return true;");
    expect(src.match(/\bpg\.click\(/g) ?? []).toHaveLength(0);
    // js_click 必须被面板扫描用上，而不是定义了放着
    expect(src).toContain('js_click(pg, f\'[data-tab="{tab}"]\')');
  });

  it("去重键含标签、类名、动作与尺寸——同一枚按钮滚两次必须对得上", () => {
    const src = code(IOS);
    expect(src).toContain('key = (r["tag"], r["cls"], r["act"], r["w"], r["h"], r["text"])');
    expect(src).toContain('tag: (el.tagName||\'\').toLowerCase()');
    // 采集范围必须收在打开的 modal 里，否则会把背后的 HUD 按钮也算进「店铺屏」
    expect(src).toContain("const modal = document.querySelector('.modal:not([hidden])');");
    expect(src).toContain("modal.querySelectorAll(sel)");
  });

  it("mb11b_probe 复用 ios_probe 的同一套口径，不另写一份", () => {
    const src = code(PROBE);
    expect(src).toContain("import ios_probe as base");
    expect(src).toContain("base.scan_panel");
    expect(src).toContain("base.FLOOR_TOUCH");
    expect(src).toContain("base.IPHONE");
    expect(src).toContain("base.open_app");
    expect(src).toContain("base.URL = URL");
  });
});
