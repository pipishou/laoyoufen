import { describe, expect, it } from "vitest";
import { PERK_FAMILY_NAMES, PERKS } from "../../data/perk";
import { buyPerk, perkPoints } from "../../sim/perk";
import { createInitialState } from "../../sim/state";
import { perkGainBadge, perkHtml } from "./perk";
import { shopHtml } from "./shop";

/**
 * 批 BX′（解 P591）：手艺点树从批 K′ 起就在跑（十六条、段位发点），
 * 但 `panels.ts` 的 `TABS` 有七页、`hud.ts` 的 `MENU_ITEMS` 只有六枚 ——
 * 那一页在界面上从来没有门，永远是 87 B 空壳。
 *
 * 这一批把它接进**店铺页**（开罗的 Rank Bonuses 也在店铺菜单里），
 * 于是这里钉两件事：① 那一页的 HTML 本身是对的；② 它真的出现在店铺页里。
 */
const fresh = () => createInitialState("perk-panel-test", 7);

const countBuy = (html: string): number => (html.match(/data-act="buyperk"/g) ?? []).length;

describe("手艺 · 点数树（批 BX′ 接进店铺页）", () => {
  it("十六条手艺全部画出来，四条线的抬头都在", () => {
    const s = fresh();
    const html = perkHtml(s);
    expect(countBuy(html)).toBe(PERKS.length);
    expect(PERKS.length).toBe(16);
    for (const fam of Object.values(PERK_FAMILY_NAMES)) {
      expect(html).toContain(fam);
    }
    // 四段线各一块
    expect((html.match(/class="pblock"/g) ?? []).length).toBe(4);
  });

  it("一点也没有的时候：抬头写「还剩 0 点」，每项都写清为什么点不了", () => {
    const s = fresh();
    s.gradeLevel = 0;
    const html = perkHtml(s);
    expect(perkPoints(s)).toBe(0);
    expect(html).toContain("还剩 <b>0</b> 点手艺");
    // 起手那项（线的第一格）写「还差 N 点手艺」，不是「先点 X」
    expect(html).toContain("还差");
    expect(html).not.toContain('class="pc can');
  });

  it("评到第 12 段：64 点在手，四线起手都能点", () => {
    const s = fresh();
    s.gradeLevel = 12;
    const html = perkHtml(s);
    expect(perkPoints(s)).toBe(64);
    expect(html).toContain("还剩 <b>64</b> 点手艺");
    expect((html.match(/pc can /g) ?? []).length).toBe(4);
  });

  it("点掉一项之后：点数减 3、那一格变「已点」、抬头数对得上", () => {
    const s = fresh();
    s.gradeLevel = 12;
    const first = PERKS.find((p) => p.cost === 3) ?? PERKS[0];
    const r = buyPerk(s, first.id);
    expect(r.ok).toBe(true);
    const html = perkHtml(s);
    expect(perkPoints(s)).toBe(64 - first.cost);
    expect(html).toContain(`class="pc on `);
    expect(html).toContain("点了 1 / 16 项");
    // 同一项不能点第二次
    expect(buyPerk(s, first.id).ok).toBe(false);
  });

  it("四条线的「下一项为什么还不能点」写在明面上，不只是按钮的 title", () => {
    const s = fresh();
    s.gradeLevel = 0;
    const html = perkHtml(s);
    expect(html).toContain("四条线下一项：");
    // 零点是「还差 3 点手艺」，不是空白
    expect(html).toMatch(/还差 \d+ 点手艺/);
    // 点掉全线第一项之后，镬气那一段的下一项换成「先点「X」」
    s.gradeLevel = 12;
    for (const p of PERKS.filter((x) => x.family === "heat").slice(0, 1)) buyPerk(s, p.id);
    const after = perkHtml(s);
    expect(after).toContain("先点「");
  });

  it("店铺页里真的有这一段（这是 P591 的判据：从界面上够得着）", () => {
    const s = fresh();
    const html = shopHtml(s, "");
    expect(countBuy(html)).toBe(PERKS.length);
    expect(html).toContain("还剩 <b>0</b> 点手艺");
    // 和手艺树那一格挨着：手艺点在「手艺树」之后、「新开一局」之前
    const craft = html.indexOf("手艺树");
    const perk = html.indexOf('data-act="buyperk"');
    const restart = html.indexOf("新开一局");
    expect(craft).toBeGreaterThan(-1);
    expect(perk).toBeGreaterThan(craft);
    expect(restart).toBeGreaterThan(perk);
  });
});

/**
 * 批 CB′（解 P616）：手艺十六格原来只有「四字名字」，效果只写在 `title` 里 ——
 * 触屏没有 hover，格面又是 19×19 屏幕像素（横屏 9.6），既点不准也读不到给了什么。
 * 这一批把格面改成「名字 + 短效果」两行，短效果用 `perkGainBadge` 统一生成，
 * 上面再补一行图例解释四个缩写。这里钉的是「生成的 HTML 真的这么长」。
 */
describe("手艺格面（批 CB′：名字 + 短效果）", () => {
  // 整格（含 `<button …>` 开标签，因为 title 写在属性上）
  const cellOf = (html: string, id: string): string | null => {
    const re = new RegExp(`data-act="buyperk" data-id="${id}"[\\s\\S]*?</button>`);
    const m = html.match(re);
    return m ? m[0] : null;
  };

  it("十六格都带 pcgain，而且和 perkGainBadge 逐条对得上", () => {
    const html = perkHtml(fresh());
    expect((html.match(/class="pcgain"/g) ?? []).length).toBe(PERKS.length);
    for (const p of PERKS) {
      const cell = cellOf(html, p.id);
      expect(cell, p.id).not.toBeNull();
      expect(cell as string).toContain(`<span class="pcname">${p.name}</span>`);
      expect(cell as string).toContain(`<span class="pcgain">${perkGainBadge(p.effect)}</span>`);
    }
  });

  it("短效果只四种写法，不超过 6 个字（格面只有 46 屏幕像素宽）", () => {
    for (const p of PERKS) {
      const badge = perkGainBadge(p.effect);
      expect(badge, p.id).toMatch(/^(味|浇|碗|人情)[+−]\d/);
      expect(badge.length).toBeLessThanOrEqual(6);
    }
  });

  it("整句效果仍然留在 title 里（桌面 hover 还能看全）", () => {
    const html = perkHtml(fresh());
    expect((html.match(/title="[^"]*｜[^"]*"/g) ?? []).length).toBe(PERKS.length);
    for (const p of PERKS) {
      const cell = cellOf(html, p.id);
      expect(cell as string).toContain("｜");
      expect(cell as string).toContain(p.name);
    }
  });

  it("图例把四个缩写都解释了（否则格面就是黑话）", () => {
    const html = perkHtml(fresh());
    expect(html).toContain("data-perk-legend");
    for (const word of ["味+N", "浇+N", "碗−0.1", "人情+N"]) {
      expect(html).toContain(word);
    }
  });
});