/*
  批 MB27′（P995 / P992 / P993）：探针归属口径 + 打烊单「展开全部」首屏可见 + 极矮档滚动暗示。

  本批不改产品逻辑，只动两处：`game/src/ui/hud.css` 的 `.daybody` 段（按钮钉底）与三个门探针的越界判据
  （改成按 `tools/gate/OWNERS.md` 归属表过滤）。这一页钉的是「不许被改坏」：
    A 组 归属表：四个窗位 / 单写口 / 共享 / 门 四段都在；四个门探针都引用 OWNERS.md；
    B 组 底脚可见：`.daybody .daymore:not([hidden])` 必须 sticky 钉底；全文件只许这一条 daymore 规则；
                  MB25′ 定的底脚换行规则（`.dhint` 独占一行）不许被改坏；
    C 组 判别力：「把 sticky 改回 static ⇒ 必须红」的钉子、极矮两档、越界判据都还在。
*/
import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";

/** 读源码（相对本文件解析，不吃进程 CWD） */
const src = (rel: string) => readFileSync(new URL(rel, import.meta.url), "utf8");

const hudCss = src("../src/ui/hud.css");
const owners = src("../../tools/gate/OWNERS.md");
const mb25d = src("../../tools/gate/mb25d_probe.py");
const mb26c = src("../../tools/gate/mb26c_probe.py");
const mb26d = src("../../tools/gate/mb26d_probe.py");
const mb27c = src("../../tools/gate/mb27c_probe.py");

describe("批 MB27′ · A 组 归属表（P995）", () => {
  it("OWNERS.md 里四个窗位、单写口、共享、门四段都在", () => {
    for (const head of ["[window W0]", "[window W1]", "[window W2]", "[window W3]",
      "[single-writer]", "[shared]", "[gate-probes]"]) {
      expect(owners).toContain(head);
    }
    expect(owners).toContain("<!-- OWNERS:BEGIN -->");
    expect(owners).toContain("<!-- OWNERS:END -->");
  });

  it("单写口与 hud.ts 无主的口径写进表里", () => {
    expect(owners).toContain(".junshi/ledger.md");
    expect(owners).toContain("docs/ACCEPTANCE.md");
    expect(owners).toContain("game/src/ui/hud.ts");
  });

  it("四个门探针都引用了归属表", () => {
    for (const p of [mb25d, mb26c, mb26d, mb27c]) {
      expect(p).toContain("probe_owner_check");
      expect(p).toContain("OWNERS.md");
    }
  });
});

describe("批 MB27′ · B 组 展开全部首屏可见（P992）", () => {
  const rule = (() => {
    const at = hudCss.indexOf(".daybody .daymore:not([hidden])");
    expect(at).toBeGreaterThan(0);
    return hudCss.slice(at, at + 420);
  })();

  it("按钮钉在滚动区底边", () => {
    expect(rule).toContain("position: sticky");
    expect(rule).toContain("bottom: 0");
    expect(rule).toContain("display: block");
  });

  it("全文件只许这一条 daymore 规则（不许出现第二个覆盖）", () => {
    expect(hudCss.split("daymore").length - 1).toBe(1);
  });

  it("底脚换行规则没被改坏（.dhint 仍独占一行）", () => {
    const at = hudCss.indexOf(".dayfoot .dhint {");
    expect(at).toBeGreaterThan(0);
    const block = hudCss.slice(at, at + 160);
    expect(block).toContain("flex: 1 1 100%");
    expect(block).toContain("order: 3");
  });
});

describe("批 MB27′ · C 组 判别力（P992 / P993）", () => {
  it("「改回 static ⇒ 必须红」的钉子还在", () => {
    expect(mb27c).toContain("b_sticky_broken_goes_red");
    expect(mb27c).toContain("position: static !important");
  });

  it("极矮两档与越界判据都在", () => {
    expect(mb27c).toContain("568x320");
    expect(mb27c).toContain("320x568");
    expect(mb27c).toContain("a_single_writer_commit_red");
  });
});
