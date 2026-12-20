/**
 * 批 MB75′ · 配方面板手机版重做 —— 单测（源码静态断言 + 探针实测读数）。
 *
 * 只动 ui：`panels/recipe.ts` 手机模板分支 + 新 `panels-mobile.css` + `index.html` 一行 link；
 * 桌面 `recipeDesktopHtml()` 原样保留（探针 desktop_same ±2px 核过）。
 * 证据：game/data/evidence/mb75-2026-12-19/mb75-probe[.json|_mutate-*] + mutate-red-*.txt。
 */
import { readFileSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";

const HERE = dirname(fileURLToPath(import.meta.url));
const GAME = resolve(HERE, "..");
const ROOT = resolve(GAME, "..");
const read = (rel: string): string => readFileSync(resolve(ROOT, rel), "utf8").replace(/\r\n/g, "\n");
const exists = (rel: string): boolean => {
  try {
    readFileSync(resolve(ROOT, rel), "utf8");
    return true;
  } catch {
    return false;
  }
};

const RECIPE = read("game/src/ui/panels/recipe.ts");
const MOB_CSS = read("game/src/ui/panels-mobile.css");
const INDEX = read("game/index.html");
const PROBE = read("tools/gate/mb75_probe.py");
const EV = "game/data/evidence/mb75-2026-12-19";

type CheckRow = { name: string; ok: boolean; detail: string };
type Judge = Record<string, { ok: boolean; why?: string }>;
type ProbeJson = {
  url: string;
  needs_dev_server: boolean;
  mutate: string | null;
  checks: CheckRow[];
  summary: { total: number; pass: number; fail: string[] };
  viewports: Record<string, {
    viewport: number[];
    mobile: boolean;
    judge?: Judge;
    desktop_same?: { ok: boolean; diffs: string[]; sideBySide: boolean; rcol: any; narrow: any; pane: any };
    expand_works?: { ok: boolean; scoremore: { open: boolean; subsVisible: boolean }; menu: { open: boolean; cards: number }; beat: { open: boolean; knob: boolean; drag: { ok: boolean; before: number; after: number } } };
    drag_soup?: { ok: boolean; scoreBefore: string; scoreAfter: string; drag: { before: number; after: number } };
    drag_price?: { ok: boolean; pricevBefore: string; pricevAfter: string; drag: { before: number; after: number } };
    pageerrors?: string[];
    m: any;
  }>;
};
const P: ProbeJson = JSON.parse(read(`${EV}/mb75-probe.json`));
const M_STRIP: ProbeJson = JSON.parse(read(`${EV}/mb75-probe_mutate-strip.json`));
const M_TALL: ProbeJson = JSON.parse(read(`${EV}/mb75-probe_mutate-tall.json`));

const MOBILES = ["360x800", "375x667", "390x844", "430x932"];
const sliceFn = (src: string, name: string): string => {
  const i = src.indexOf(`function ${name}`);
  if (i < 0) return "";
  const rest = src.slice(i + 10);
  const j = rest.search(/\n(?:export )?function /);
  return j < 0 ? src.slice(i) : src.slice(i, i + 10 + j);
};

describe("MB75′ · 配方面板手机模板（recipe.ts）", () => {
  const mob = sliceFn(RECIPE, "recipeMobileHtml");
  const des = sliceFn(RECIPE, "recipeDesktopHtml");

  it("手机模板存在：rgrid 内先 rcol narrow（评分常驻摘要）后 rcol（参数），单列单 DOM", () => {
    expect(mob.length).toBeGreaterThan(500);
    const rg = mob.indexOf('class="rgrid"');
    const nar = mob.indexOf('class="rcol narrow"');
    const col = mob.indexOf('class="rcol"');
    expect(rg).toBeGreaterThan(-1);
    expect(nar).toBeGreaterThan(rg);
    expect(col).toBeGreaterThan(nar);
    expect(mob.split('class="rgrid"').length - 1).toBe(1);
  });

  it("摘要区含 data-scorebig / data-grade / data-rdims / data-rneed / data-rline / data-scoremore / data-beatfold", () => {
    for (const k of ['data-beat-open', 'data-beatfold', 'data-scorebig', 'data-grade',
      'data-rdims', 'data-rneed', 'data-rline', 'data-scoremore', 'data-noodles', 'data-noodlesum', 'data-price', 'data-pricev']) {
      expect(mob, k).toContain(k);
    }
  });

  it("七个 rfold 折叠全部默认收起（menu/bases/mains/portions/noodles/grades/signature）+ 其余 5 参 rmore2 + 火候 beatfold 默认展开（MB79′ 一题一页）", () => {
    const names = ["menu", "bases", "mains", "portions", "noodles", "grades", "signature"];
    expect(mob.split('<details class="rfold"').length - 1).toBe(7);
    for (const n of names) expect(mob, n).toContain(`data-rfold="${n}"`);
    for (const s of ["taste", "heat", "flour", "price"]) expect(mob, s).toContain(`data-recipe-sub="${s}"`);
    expect(mob).toContain('data-rsubpane="taste"');
    expect(mob).toContain('data-rfold="rest"');
    // 只有火候页的 beatfold 许带 open；七个 rfold 与 rmore/rmore2 全部默认收起
    expect(mob).toMatch(/<details class="beatfold" data-beatfold open>/);
    expect(mob.replace(/<details class="beatfold" data-beatfold open>/, ""))
      .not.toMatch(/<details[^>]*\sopen(\s|>|=)/);
  });

  it("桌面模板原样保留：仍是 rgrid → rcol → rcol narrow，无手机钩子", () => {
    expect(des.length).toBeGreaterThan(500);
    expect(des).not.toContain("data-rfold");
    expect(des).not.toContain("data-rdims");
    expect(des.indexOf('class="rcol"')).toBeLessThan(des.indexOf('class="rcol narrow"'));
    expect(RECIPE).toContain("if (phone) return recipeMobileHtml();");
    expect(RECIPE).toContain("return recipeDesktopHtml();");
    expect(RECIPE).toMatch(/max-width:\s*520px/);
  });
});

describe("MB75′ · panels-mobile.css 与 index.html 链接", () => {
  it("index.html：panels-mobile.css 的 link 在 mobile.css 之后", () => {
    const iMob = INDEX.indexOf("./src/ui/mobile.css");
    const iPan = INDEX.indexOf("./src/ui/panels-mobile.css");
    expect(iMob).toBeGreaterThan(-1);
    expect(iPan).toBeGreaterThan(iMob);
    expect(INDEX).toContain('rel="stylesheet" href="./src/ui/panels-mobile.css"');
  });

  it("@media (max-width: 520px) 内：单列、narrow 解除 sticky/内滚、折叠标题可点", () => {
    const i = MOB_CSS.indexOf("@media (max-width: 520px)");
    expect(i).toBeGreaterThan(-1);
    const blk = MOB_CSS.slice(i);
    expect(blk).toContain("flex-direction: column");
    expect(blk).toContain("position: static");
    expect(blk).toContain("max-height: none");
    expect(blk).toContain("overflow: visible");
    expect(blk).toMatch(/\.rcol\.narrow\s*\{[^}]*position:\s*static/s);
    expect(blk).toMatch(/\.rcol\.narrow\s*\{[^}]*overflow:\s*visible/s);
    expect(blk).toContain("rfold");
    expect(blk).toContain("min-height");
  });

  it("探针带 needs_dev_server 守卫 + watchdog（mb75, 420s）", () => {
    expect(PROBE).toContain("needs_dev_server = True");
    expect(PROBE).toContain("probe_watchdog.arm(\"mb75\")");
    expect(PROBE).toContain("dev_guard.serves_source");
    expect(PROBE).toContain("--mutate");
    expect(P.needs_dev_server).toBe(true);
    expect(P.url).toContain("localhost:4253");
    expect(P.mutate).toBe(null);
  });
});

describe("MB75′ · 探针读数（真界面 · dev 4251）", () => {
  it("正常跑 46/46 全绿、fail 空", () => {
    expect(P.summary.total).toBe(46);
    expect(P.summary.pass).toBe(46);
    expect(P.summary.fail).toEqual([]);
    expect(P.checks.filter(c => !c.ok)).toEqual([]);
  });

  it("四档手机：11 项判据全 ok，单列全宽 / 高度 ≤3×vh", () => {
    const want = ["single_col", "pane_height", "summary_on_first_screen", "controls_on_first_screen",
      "no_clip", "tap_floor", "overlap"];
    for (const k of MOBILES) {
      const j = P.viewports[k].judge!;
      for (const w of want) expect(j[w]?.ok, `${k} ${w}`).toBe(true);
      expect(j.single_col.ok, `${k} single_col`).toBe(true);
      expect(P.viewports[k].pageerrors, `${k} pageerror`).toEqual([]);
    }
  });

  it("MB75′ 长页 1872–1926 → MB79′ 四子页后默认「调味」页 pane 753.5–784.5（≤3×vh，一题一页）", () => {
    const hs = MOBILES.map(k => P.viewports[k].m.pane.h);
    expect(hs).toEqual([753.5, 763, 768.4, 784.5]);
    for (const k of MOBILES) {
      const v = P.viewports[k];
      expect(v.m.pane.w).toBeGreaterThan(v.m.body.w - 20);
      const col = v.m.cols.find((c: any) => !/narrow/.test(c.cls));
      const nar = v.m.cols.find((c: any) => /narrow/.test(c.cls));
      expect(col.pos).toBe("static");
      expect(nar.pos).toBe("static");
      expect(nar.ov).not.toBe("auto");
      expect(nar.mh).toBe("none");
      expect(nar.r.w).toBeGreaterThan(col.r.w * 0.99);
      expect(nar.sh).toBeLessThanOrEqual(nar.ch + 2);
      expect(nar.r.b).toBeLessThanOrEqual(col.r.y + 2);
    }
  });

  it("首屏可调：四档恰好 3 根（soup:0/1/2），评分摘要 68/B/汤粉魅·门店/还差 2 分到 70；成本/毛利/参考价在售价子页", () => {
    for (const k of MOBILES) {
      const fr: string[] = P.viewports[k].m.firstScreenRanges;
      expect(fr, k).toEqual(["soup:0", "soup:1", "soup:2"]);
      const sb: any = P.viewports[k].m.scorebig;
      const gr: any = P.viewports[k].m.grade;
      const rd: any = P.viewports[k].m.rdims;
      const rn: any = P.viewports[k].m.rneed;
      const rl: any = P.viewports[k].m.rline;
      expect(sb.text).toBe("68");
      expect(gr.text).toBe("B");
      expect(rd.text).toBe("汤 59 · 粉 79 · 魅 30 · 门店 66");
      expect(rn.text).toBe("还差 2 分到 70");
      expect(rl.text).toBe("成本 ¥4.8 · 毛利 ¥4.2 · 参考价 ¥10");
      expect(sb.inBand && gr.inBand && rd.inBand && rn.inBand).toBe(true);
      expect(rl.inBand).toBe(false); // 售价子页默认隐藏
    }
  });

  it("拖得动：soup 0 40→90 分数 68→65；售价 9→17；细目/菜单/三拍折叠展开后可用", () => {
    for (const k of MOBILES) {
      const v = P.viewports[k];
      expect(v.drag_soup!.ok, k).toBe(true);
      expect(v.drag_soup!.drag.before).toBe(40);
      expect(v.drag_soup!.drag.after).toBe(90);
      expect(v.drag_soup!.scoreBefore).toBe("68");
      expect(v.drag_soup!.scoreAfter).toBe("65");
      expect(v.drag_price!.ok, k).toBe(true);
      expect(v.drag_price!.drag.before).toBe(9);
      expect(v.drag_price!.drag.after).toBe(17);
      expect(v.drag_price!.pricevBefore).toBe("¥9");
      expect(v.drag_price!.pricevAfter).toBe("¥17");
      const e = v.expand_works!;
      expect(e.ok, k).toBe(true);
      expect(e.scoremore.open).toBe(true);
      expect(e.scoremore.subsVisible).toBe(true);
      expect(e.menu.open).toBe(true);
      expect(e.menu.cards).toBeGreaterThanOrEqual(1);
      expect(e.beat.open).toBe(true);
      expect(e.beat.knob).toBe(true);
      expect(e.beat.drag.ok).toBe(true);
      expect(e.beat.drag.before).toBe(75);
      expect(e.beat.drag.after).toBe(86);
    }
  });

  it("桌面 1440×900 与改前常量 ±2px 逐项一致、两列并排", () => {
    const d = P.viewports["1440x900"].desktop_same!;
    expect(d.ok).toBe(true);
    expect(d.diffs).toEqual([]);
    expect(d.sideBySide).toBe(true);
    expect(d.rcol).toMatchObject({ x: 196.2, y: 220.3, w: 719.5, h: 3791.1 });
    expect(d.narrow).toMatchObject({ x: 929.8, y: 220.3, w: 314.1, h: 1229.4 });
    expect(d.pane).toMatchObject({ x: 196.2, y: 91.4, w: 1047.7, h: 3920 });
  });
});

describe("MB75′ · 探针判别力（消融红样落盘，UTF-8）", () => {
  it("mutate=strip：四档手机 single_col 全红（+桌面 desktop_same 红），红样文件写了 FAIL 行", () => {
    expect(M_STRIP.mutate).toBe("strip");
    expect(M_STRIP.summary.fail.length).toBeGreaterThanOrEqual(4);
    for (const k of MOBILES) {
      expect(M_STRIP.viewports[k].judge!.single_col.ok, k).toBe(false);
    }
    const red = read(`${EV}/mutate-red-strip.txt`);
    expect(red).toContain("FAIL single_col:360x800");
    expect(red).toContain("SUM 41/46 pass");
  });

  it("mutate=tall：四档 pane_height 全红（折叠全开），红样文件写了 FAIL 行", () => {
    expect(M_TALL.mutate).toBe("tall");
    for (const k of MOBILES) {
      expect(M_TALL.viewports[k].judge!.pane_height.ok, k).toBe(false);
    }
    const red = read(`${EV}/mutate-red-tall.txt`);
    expect(red).toContain("FAIL pane_height:360x800");
    expect(red).toMatch(/SUM \d+\/46 pass/);
  });

  it("证据文件齐（probe JSON ×3 + 红样 ×2 + overlap 白名单）", () => {
    for (const f of ["mb75-probe.json", "mb75-probe_mutate-strip.json", "mb75-probe_mutate-tall.json",
      "mutate-red-strip.txt", "mutate-red-tall.txt", "overlap-allow.json",
      "360x800-recipe.png", "375x667-recipe.png", "390x844-recipe.png", "430x932-recipe.png", "1440x900-recipe.png"]) {
      expect(exists(`${EV}/${f}`), f).toBe(true);
    }
  });
});
