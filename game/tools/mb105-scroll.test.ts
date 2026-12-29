import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";
import { ledgerScrollRestoreTop } from "../src/ui/panels";

const PANELS_TS = readFileSync(fileURLToPath(new URL("../src/ui/panels.ts", import.meta.url)), "utf8");

describe("批 MB105′ · P1448 账本重画保持滚动", () => {
  it("ledgerScrollRestoreTop 把旧位置夹到新的可滚范围，不制造负值", () => {
    expect(ledgerScrollRestoreTop(151, 195)).toBe(151);
    expect(ledgerScrollRestoreTop(300, 195)).toBe(195);
    expect(ledgerScrollRestoreTop(0, 195)).toBe(0);
    expect(ledgerScrollRestoreTop(60, 0)).toBe(0);
    expect(ledgerScrollRestoreTop(-5, 100)).toBe(0);
    expect(ledgerScrollRestoreTop(30, -1)).toBe(0);
  });

  it("panels.ts 只在账本已有缓存键（同一页正在显示）时抓旧滚动节点", () => {
    const capture = PANELS_TS.slice(PANELS_TS.indexOf("const ledgerScrollEl"), PANELS_TS.indexOf("keys[current] = key"));
    expect(capture).toContain('current === "ledger" && keys[current] !== undefined');
    expect(capture).toContain('body.querySelector<HTMLElement>("[data-evlog-scroll]")');
    expect(PANELS_TS.indexOf("const ledgerScrollEl")).toBeLessThan(PANELS_TS.indexOf("body.innerHTML = html;"));
  });

  it("抓旧滚动在 innerHTML 之前、恢复在 applyPendingAnchor 之后，且仍用原归零逻辑", () => {
    expect(PANELS_TS.indexOf("body.innerHTML = html;")).toBeLessThan(PANELS_TS.indexOf("next.scrollTop = ledgerScrollRestoreTop("));
    expect(PANELS_TS.indexOf("applyPendingAnchor();", PANELS_TS.indexOf("const ledgerScrollEl"))).toBeLessThan(PANELS_TS.indexOf("next.scrollTop = ledgerScrollRestoreTop("));
    expect(PANELS_TS).toContain("if (scrollerEl) scrollerEl.scrollTop = 0;");
  });
});
