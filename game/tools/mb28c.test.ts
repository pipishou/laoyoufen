/*
  批 MB28′（P1008）：568×320 正文只有 41 px、按钮 44 px ⇒ btnFitsBody 假。

  本批只动 `game/src/ui/hud.css` 末尾新增的一个 `@media (max-height: 400px)` 块：
  放宽 `.daybox` 宽度、收 `.dayhd` 内边距、给 `.daybody` 一个保底高度。
  这一页钉的是「不许被改坏」：
    A 组 矮屏块：存在且只此一处；头确实收小；正文保底 ≥ 按钮 44 + 8；按钮不许缩；
    B 组 不许回退别人的口径：只许一处 daymore、底脚 padding（P807）、底脚换行（MB25′）、字号地板（P950）；
    C 组 判别力与归属：本批探针的钉子在、上一批探针没被削弱、归属表认领了本批文件。
*/
import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";

/** 读源码（相对本文件解析，不吃进程 CWD） */
const src = (rel: string) => readFileSync(new URL(rel, import.meta.url), "utf8");

const hudCss = src("../src/ui/hud.css");
const typeScale = src("../src/ui/type-scale.css");
const owners = src("../../tools/gate/OWNERS.md");
const mb27c = src("../../tools/gate/mb27c_probe.py");
const mb28c = src("../../tools/gate/mb28c_probe.py");

/** 取 `@media … {` 的整块（花括号配对） */
function mediaBlock(css: string, head: string): string {
  const at = css.indexOf(head);
  if (at < 0) return "";
  const open = css.indexOf("{", at);
  let depth = 0;
  for (let i = open; i < css.length; i++) {
    if (css[i] === "{") depth++;
    else if (css[i] === "}") {
      depth--;
      if (depth === 0) return css.slice(open + 1, i);
    }
  }
  return "";
}

/** 取某个选择器的第一条声明块 */
function ruleBlock(css: string, selector: string): string {
  const at = css.indexOf(selector + " {");
  if (at < 0) return "";
  const open = css.indexOf("{", at);
  const close = css.indexOf("}", open);
  return css.slice(open + 1, close);
}

const short = mediaBlock(hudCss, "@media (max-height: 400px)");

describe("批 MB28′ · A 组 矮屏块（P1008）", () => {
  it("矮屏块存在且全文件只此一处", () => {
    expect(hudCss.split("@media (max-height: 400px)").length - 1).toBe(1);
    expect(short).toContain(".daybox");
    expect(short).toContain(".dayhd");
    expect(short).toContain(".daybody");
  });

  it("矮屏档把卡片放宽（标题与日期不再折行）", () => {
    expect(short).toContain("width: min(720px, calc(100% - 16px))");
  });

  it("矮屏档把头收小（基样式 10/8 + 下外边距 10 ⇒ 6/4 + 6）", () => {
    const base = ruleBlock(hudCss, ".dayhd");
    expect(base).toContain("padding: 10px 14px 8px");
    expect(base).toContain("margin: 0 4px 10px");
    expect(short).toContain("padding: 6px 14px 4px");
    expect(short).toContain("margin: 0 4px 6px");
  });

  it("正文保底 ≥ 按钮 44 + 8（btnFitsBody 的口径）", () => {
    expect(short).toContain("min-height: calc(56px / var(--stage-scale, 1))");
    const m = short.match(/min-height:\s*calc\((\d+)px/);
    expect(m).not.toBeNull();
    expect(Number(m![1])).toBeGreaterThanOrEqual(52);
  });

  it("不许靠缩小按钮过关：矮屏块里没有 .daybtn / daymore，按钮下限仍是 44", () => {
    expect(short).not.toContain("daybtn");
    expect(short).not.toContain("daymore");
    expect(ruleBlock(hudCss, ".daybtn")).toContain("min-height: max(44px, var(--tap-min))");
  });
});

describe("批 MB28′ · B 组 不许回退别人的口径", () => {
  it("全文件只许一条 daymore 规则（MB27′ 的钉子）", () => {
    expect(hudCss.split("daymore").length - 1).toBe(1);
  });

  it("底脚 padding 没被动（MB12′ P807 的判据在 mb12_probe）", () => {
    expect(ruleBlock(hudCss, ".dayfoot")).toContain("padding: 6px 14px 12px");
    const narrow = mediaBlock(hudCss, "@media (max-width: 420px)");
    expect(narrow).toContain("padding: 6px 10px 16px");
    expect(short).not.toContain("dayfoot");
  });

  it("底脚换行规则没被改坏（MB25′：.dhint 仍独占一行）", () => {
    const hint = ruleBlock(hudCss, ".dayfoot .dhint");
    expect(hint).toContain("flex: 1 1 100%");
    expect(hint).toContain("order: 3");
  });

  it("字号地板没动（P950：矮屏块不许改 font-size，13.5 屏幕 px 仍在）", () => {
    expect(short).not.toContain("font-size");
    expect(typeScale).toContain("--t-0: min(20px, max(13.5px,");
  });
});

describe("批 MB28′ · C 组 判别力与归属", () => {
  it("本批探针的判据与判别力钉子都在", () => {
    for (const word of ["a_short_btn_fits", "b_first_screen_all", "c_no_regress", "e_min44",
      "h_discriminative", "568x320", "probe_owner_check", "OWNERS.md"]) {
      expect(mb28c).toContain(word);
    }
  });

  it("上一批探针没被削弱", () => {
    expect(mb27c).toContain("b_sticky_broken_goes_red");
    expect(mb27c).toContain("position: static !important");
    expect(mb27c).toContain("a_single_writer_commit_red");
  });

  it("归属表认领了本批文件", () => {
    for (const p of ["game/src/ui/hud.css", "game/tools/mb28c.test.ts", "tools/gate/mb28c_probe.py"]) {
      expect(owners).toContain(p);
    }
  });
});
