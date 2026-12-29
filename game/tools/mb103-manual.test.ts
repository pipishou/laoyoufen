import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";
import { MANUAL_PAGES } from "../src/data/manual";
import { manualRead, markManualRead } from "../src/sim/manual";
import { createInitialState } from "../src/sim/state";
import { collectionHtml } from "../src/ui/panels/collection";

const PANELS = readFileSync(fileURLToPath(new URL("../src/ui/panels.ts", import.meta.url)), "utf8");
const COLLECTION = readFileSync(
  fileURLToPath(new URL("../src/ui/panels/collection.ts", import.meta.url)),
  "utf8",
);

/** 取出某一页手册的 `<details ...>` 开标签；找不到直接失败。 */
function detailTag(html: string, id: string): string {
  const m = html.match(new RegExp(`<details class="mpage" data-manual="${id}"[^>]*>`));
  expect(m, `details[data-manual="${id}"] 应在图鉴 HTML 中`).toBeTruthy();
  return m![0];
}

const fresh = () => createInitialState("mb103", 7);
const outcome = /\sopen(?:\s|=|>)/;

describe("MB103′ 手册展开态不被重画收起（P1446）", () => {
  it("首次打开前：所有手册的 <details> 都没有 open 属性", () => {
    const html = collectionHtml(fresh());
    expect(MANUAL_PAGES.length).toBeGreaterThan(0);
    for (const pg of MANUAL_PAGES) {
      expect(detailTag(html, pg.id), pg.id).not.toMatch(outcome);
    }
  });

  it("传入 open 集合后：只有集合里的 id 输出 open 属性", () => {
    const a = MANUAL_PAGES[0].id;
    const b = MANUAL_PAGES[1].id;
    const html = collectionHtml(fresh(), new Set([a]));
    const tagA = detailTag(html, a);
    expect(tagA).toContain(" open");
    expect(tagA).toMatch(/\sopen(?:\s|=|>)/);
    expect(detailTag(html, b)).not.toMatch(outcome);
  });

  it("manualRead（读过）不自动等于 open：已读页默认仍收起，展开只看 open 集合", () => {
    const s = fresh();
    const a = MANUAL_PAGES[0].id;
    const b = MANUAL_PAGES[1].id;
    expect(manualRead(s)).not.toContain(a);
    expect(markManualRead(s, a)).toBe(true);

    const plain = collectionHtml(s);
    const tagA = detailTag(plain, a);
    expect(tagA).toContain('data-read="1"');
    expect(tagA).not.toMatch(outcome);

    // 展开集合独立于读过集合：已读的 a 没进集合仍收起，b 进了集合就输出 open
    const opened = collectionHtml(s, new Set([b]));
    expect(detailTag(opened, a)).not.toMatch(outcome);
    expect(detailTag(opened, b)).toMatch(/\sopen(?:\s|=|>)/);
  });

  it("panels.ts：openManuals 是面板内长期集合，render 时把集合交给 collectionHtml 并进缓存键", () => {
    expect(PANELS).toMatch(/const openManuals = new Set<string>\(\);/);
    expect(PANELS.indexOf("const openManuals = new Set<string>();")).toBeLessThan(
      PANELS.indexOf("const show = ("),
    );
    expect(PANELS).not.toContain("openManuals.clear()");
    expect(PANELS).toContain("collectionHtml(s, openManuals)");
    expect(PANELS).toContain("[...openManuals].sort().join");
    // 切页签：show() 会 delete keys[tab] 后重画，集合还在 -> 重画时仍带 open
    expect(PANELS).toMatch(/delete keys\[tab\];\s*renderPane\(lastState, lastScore\);/);
  });

  it("panels.ts 的 toggle 处理源文本包含 open 集合的增（展开）与删（收起）", () => {
    const toggleAt = PANELS.indexOf('"toggle"');
    const changeAt = PANELS.indexOf('"change"', toggleAt);
    expect(toggleAt).toBeGreaterThan(-1);
    expect(changeAt).toBeGreaterThan(toggleAt);
    const toggleSrc = PANELS.slice(toggleAt, changeAt);

    expect(toggleSrc).toContain('det.getAttribute("data-manual")');
    expect(toggleSrc).toContain("if (det.open) openManuals.add(id);");
    expect(toggleSrc).toContain("openManuals.delete(id);");
    expect(toggleSrc).toContain("actions.readManual(id)");
    // 先记展开，再触发 readManual（readManual 会同步重画）
    expect(toggleSrc.indexOf("openManuals.add(id)")).toBeLessThan(
      toggleSrc.indexOf("actions.readManual(id)"),
    );
    // 收起分支在记「读过」之前 return，不会把收起当成打开
    expect(toggleSrc.indexOf("openManuals.delete(id)")).toBeLessThan(
      toggleSrc.indexOf("actions.readManual(id)"),
    );
    expect(toggleSrc).toMatch(/else \{[\s\S]*?openManuals\.delete\(id\);[\s\S]*?return;/);
  });

  it("collection.ts：collectionHtml 接受可选 openManuals，并按 id 输出 open 属性", () => {
    expect(COLLECTION).toContain("export function collectionHtml(s: GameState, openManuals?: ReadonlySet<string>): string");
    expect(COLLECTION).toContain('${openManuals?.has(pg.id) ? " open" : ""}');
    // 不传 openManuals 的旧调用仍保持全收起（可选参数，不改现有调用方）
    expect(COLLECTION).toContain("manualRead(s).includes(pg.id)");
  });
});
