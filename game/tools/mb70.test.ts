/**
 * 批 MB70′（副窗2 · fork52）· 横屏面板头两处真红（P1281 + P1278）的源码契约单测。
 *
 * 判据（对应 runs/mb70/01-计划.md IT-02 / IT-04 / IT-05 / IT-06）：
 *   1. P1281 —— `@media (max-height: 420px)` 是**独立**媒体块（不拼进混着 .setup/.arena 的
 *      `@media (max-width: 767px)`），只放 `.modalhd/.mtitle/.mclose/.mtabs` 两行头那组；
 *      767 块块头没有 max-height（高度条件不误伤桌面矮窗）。
 *   2. P1278 —— `panels.ts` 剥注释后 `.scrollIntoView(` 0 处；`[data-beat-open]` 分支只设
 *      `.modalbody` 的 scrollTop（anchorScrollTop，scale 换算），focus 带 preventScroll。
 *   3. 探针 `tools/gate/mb70_probe.py` 带 needs_dev_server 声明 + dev 守卫，含
 *      844×390 / 740×360 两档、p1281_/p1278_/s_ 判据名、两处消融（breakpoint / scrollinto）。
 */
import { readFileSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";

const HERE = dirname(fileURLToPath(import.meta.url));
const ROOT = resolve(HERE, "../..");
const read = (rel: string): string => readFileSync(resolve(ROOT, rel), "utf8").replace(/\r\n/g, "\n");
const stripComments = (s: string): string => s.replace(/\/\*[\s\S]*?\*\//g, "").replace(/(^|[^:])\/\/[^\n]*/g, "$1");

const PANELS = read("game/src/ui/panels.ts");
const RESP = read("game/src/ui/hud.responsive.css");
const PROBE = read("tools/gate/mb70_probe.py");

/** 取从 needle 起、配对花括号的那一整块（含 needle 行）。 */
function blockOf(src: string, needle: string): string {
  const at = src.indexOf(needle);
  if (at < 0) return "";
  let depth = 0;
  for (let k = src.indexOf("{", at); k !== -1 && k < src.length; k++) {
    if (src[k] === "{") depth++;
    else if (src[k] === "}") {
      depth--;
      if (depth === 0) return src.slice(at, k + 1);
    }
  }
  return "";
}

describe("MB70′ P1278 · 三拍展开只滚 .modalbody（不再 scrollIntoView 滚走祖先）", () => {
  const code = stripComments(PANELS);

  it("panels.ts 剥注释后 .scrollIntoView( 0 处", () => {
    const hits = code.match(/\.scrollIntoView\(/g) ?? [];
    expect(hits.length).toBe(0);
    expect(code).not.toContain("scrollIntoView");
  });

  it("data-beat-open 分支：anchorScrollTop + preventScroll，无 scrollIntoView", () => {
    const at = code.indexOf('if (t.closest("[data-beat-open]"))');
    expect(at).toBeGreaterThan(0);
    const seg = code.slice(at, at + 1400);
    expect(seg).toContain("anchorScrollTop(");
    expect(seg).toContain('fold.closest<HTMLElement>(".modalbody")');
    expect(seg).toContain("scroller.clientWidth");
    expect(seg).toContain("scroller.scrollTop = anchorScrollTop(");
    expect(seg).toContain("first.focus({ preventScroll: true })");
    expect(seg).not.toContain("scrollIntoView");
  });

  it("MB69′ 的带锚点打开（applyPendingAnchor）未被碰坏", () => {
    expect(code).toContain("applyPendingAnchor();");
    expect(code).toContain("pendingAnchor");
    expect(code).toContain("if (t.closest(\"[data-beat-open]\"))");
  });
});

describe("MB70′ P1281 · 两行面板头对矮横屏也生效（独立 max-height 块）", () => {
  const resp = stripComments(RESP);

  it("存在独立的 @media (max-height: 420px) 块且在 767 块之后", () => {
    expect(resp).toContain("@media (max-height: 420px) {");
    expect(resp.indexOf("@media (max-height: 420px) {")).toBeGreaterThan(resp.indexOf("@media (max-width: 767px) {"));
  });

  it("新块只放 .modalhd/.mtitle/.mclose/.mtabs 两行头那组", () => {
    const blk = blockOf(resp, "@media (max-height: 420px)");
    expect(blk.length).toBeGreaterThan(150);
    expect(blk).toContain(".modalhd {");
    expect(blk).toContain("flex-wrap: wrap;");
    expect(blk).toContain(".modalhd .mtitle {");
    expect(blk).toContain("white-space: nowrap;");
    expect(blk).toContain("text-overflow: ellipsis;");
    expect(blk).toContain("min-width: 0;");
    expect(blk).toContain(".modalhd .mclose {");
    expect(blk).toContain("order: 2;");
    expect(blk).toContain(".modalhd .mtabs {");
    expect(blk).toContain("order: 3;");
    expect(blk).toContain("flex: 0 0 100%;");
    expect(blk).toContain("scroll-snap-type: none;");
    for (const bad of [".setup", ".arena", ".sbtn", ".abtn", ".guiderestore", ".chips", ".daybtn", ".evtbtn", ".speedbtns"]) {
      expect(blk).not.toContain(bad);
    }
  });

  it("767 块块头不带 max-height（高度条件不混进宽度块），两行头规则仍在", () => {
    const m = blockOf(resp, "@media (max-width: 767px)");
    expect(m.length).toBeGreaterThan(100);
    const head = m.slice(0, m.indexOf("{"));
    expect(head).not.toContain("max-height");
    expect(m).toContain(".modalhd {");
    expect(m).toContain("flex-wrap: wrap;");
    expect(m).toContain(".modalhd .mtabs {");
  });

  it("420px 断点覆盖 390 与 360 两档且不碰竖屏（390×844 / 375×667 高度 > 420）", () => {
    expect(resp).toContain("max-height: 420px");
    expect(420).toBeGreaterThan(390);
    expect(420).toBeGreaterThan(360);
    expect(420).toBeLessThan(667);
  });
});

describe("MB70′ 探针契约（mb70_probe.py）", () => {
  it("声明 needs_dev_server + dev 守卫 + 端口默认 4251", () => {
    expect(PROBE).toContain("needs_dev_server = True");
    expect(PROBE).toContain("guard_dev(URL)");
    expect(PROBE).toContain("http://localhost:4251/");
    expect(PROBE).toContain("anchorScrollTop");
    expect(PROBE).toContain("probe_watchdog.arm(\"mb70\")");
  });

  it("覆盖两档横屏与 recipe/staff 两页签、判据名齐全", () => {
    expect(PROBE).toContain('("iphone-13-land", "iPhone 13", 844, 390)');
    expect(PROBE).toContain('("galaxy-s8-land", "Galaxy S8", 740, 360)');
    for (const k of [
      "p1281_", "_title", "_overlap", "_tab", "_tworow",
      "p1278_", "_hd_in_view", "_ancestors_still", "_fold_visible", "_focus_step", "_staff_hit", "_staff_tab",
      "s_scrollintoview_zero", "s_beat_open_anchor", "s_css_short_landscape_block", "s_css_767_block_clean",
      "s_src_scope", "s_sim_untouched", "s_mobile_probe_untouched", "h_no_pageerror",
    ]) expect(PROBE).toContain(k);
    expect(PROBE).toContain("mb66_probe");
    expect(PROBE).toContain("RULERS_JS");
  });

  it("两处消融：breakpoint（回退 420 断点）与 scrollinto（回退 scrollIntoView）", () => {
    expect(PROBE).toContain("--mutate");
    expect(PROBE).toContain('"breakpoint"');
    expect(PROBE).toContain('"scrollinto"');
    expect(PROBE).toContain("@media (max-height: 0px)");
    expect(PROBE).toContain('fold.scrollIntoView({ block: "start" })');
    expect(PROBE).toContain("mutate-red-");
    expect(PROBE).toContain("finally:");
    expect(PROBE).toContain("path.write_bytes(orig)");
  });
});
