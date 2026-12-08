import { describe, expect, it } from "vitest";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";

/**
 * 批 MB17′（解 P852）的结构测试。
 *
 * 钉的是三件「人和机器都会偷偷改坏」的事：
 *   1. 普查脚本读的是真数据文件（不是把 83 条/73 字写死在脚本里）—— 数据加一条，脚本要跟着看见；
 *   2. 探针「最长那条」的 id 来自普查结果，不许写死 `standard` —— 否则数据一改，探针还在量旧那条；
 *   3. 两条判别力的注入开关都在（注入 900 句 / 摘掉 max-height），删了它们探针就会变成「自己证明自己」。
 */
const ROOT = resolve(__dirname, "..", "..");
const CENSUS = resolve(ROOT, "tools", "gate", "event_census.py");
const PROBE = resolve(ROOT, "tools", "gate", "mb17b_probe.py");

function read(p: string): string {
  return readFileSync(p, "utf8");
}

describe("批 MB17′ · 事件正文普查与量尺", () => {
  it("普查读的是两个真数据文件，不是写死的条数", () => {
    const src = read(CENSUS);
    expect(src).toContain('"events.ts"');
    expect(src).toContain('"events-more.ts"');
    // 条数与最长 id 必须来自解析结果，不许出现在脚本里当常量
    expect(src).not.toMatch(/\b83\b\s*(#|\/\/|条)/);
    expect(src).not.toContain('"standard"');
    // 解析靠的是字段正则，不是按行号切片
    expect(src).toMatch(/ID_RE\s*=\s*re\.compile/);
    expect(src).toMatch(/BODY_RE\s*=\s*re\.compile/);
    expect(src).toMatch(/len\(body_text\)/);
  });

  it("探针的最长事件 id 来自普查结果", () => {
    const src = read(PROBE);
    expect(src).toMatch(/census_quiet\(/);
    expect(src).toMatch(/longest\s*=\s*data\["longest"\]/);
    expect(src).toMatch(/PIN,\s*longest\["id"\]/);
    // 探针里不许出现最长那条的具体 id
    expect(src).not.toContain('"standard"');
    expect(src).not.toContain("'standard'");
  });

  it("两条判别力的注入开关都在，且都进了 CHECKS", () => {
    const src = read(PROBE);
    // 1) 注入 900 句 ⇒ 要滚
    expect(src).toMatch(/INJECT_TEXT/);
    expect(src).toContain("900");
    expect(src).toContain("d_inject_900_needs_scroll");
    expect(src).toContain("d_scroll_reaches_bottom");
    // 2) 摘掉 .eventbox 的 max-height ⇒ 顶出视口
    expect(src).toContain("max-height:none");
    expect(src).toContain("d_no_maxheight_overflows");
    // 注入必须真的改 DOM/样式，不是只改一句 detail 文案
    expect(src).toMatch(/document\.head\.appendChild/);
    expect(src).toMatch(/body\.textContent\s*=/);
  });

  it("探针只连本批允许的端口，且关叉判据带亚像素容差", () => {
    const src = read(PROBE);
    expect(src).toContain("http://localhost:4247/");
    expect(src).not.toContain("4246");
    // 44 的实测值是 43.9965（舞台缩放后），硬写 >= 44 会假红
    expect(src).toMatch(/\["closeW"\]\s*>=\s*43\.4/);
    expect(src).toMatch(/\["closeH"\]\s*>=\s*43\.4/);
  });
});
