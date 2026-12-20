/**
 * 批 MB79′ · 配方四子页（调味 / 火候 / 粉型 / 售价 · 一题一页）—— 单测（源码静态断言 + 探针实测读数）。
 *
 * 只动手机版配方（≤520px 走 `recipeMobileHtml`）；桌面 `recipeDesktopHtml()` 逐字未动（探针 desktop_same ±2px 核过）。
 * 证据：game/data/evidence/mb79-2026-12-20/（mb79-probe[.json|_mutate-*] + mutate-red-*.txt + 截图）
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
const PANELS = read("game/src/ui/panels.ts");
const SHARED = read("game/src/ui/panels/shared.ts");
const MOB_CSS = read("game/src/ui/panels-mobile.css");
const PROBE = read("tools/gate/mb79_probe.py");
const EV = "game/data/evidence/mb79-2026-12-20";

type CheckRow = { name: string; ok: boolean; detail: string };
type Judge = Record<string, { ok: boolean; ratio?: number; firstScreen?: string[]; why?: string }>;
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
    rest_fold?: { ok: boolean; open: boolean; vis: boolean[] };
    drag_soup?: { ok: boolean; before: number; after: number };
    heat?: { ok: boolean; beats: any[]; hint: string; bodyLen: number; open: boolean; drag: { ok: boolean; before: number; after: number } };
    flour?: { ok: boolean; visRanges: any[]; nood: any[]; clicked: string | null; after: { on: string[]; sum: string } | null };
    price?: { ok: boolean; pvBefore: string; pvAfter: string; val: number; rline: string; drag: { ok: boolean } };
    switch_keeps?: { ok: boolean; on: string[]; soupAfter: number; priceAfter: number; pane: Record<string, { vis: boolean }> };
    desktop_same?: { ok: boolean; diffs: string[]; sideBySide: boolean };
    desktop_no_subs?: { ok: boolean };
    m?: any;
  }>;
};
const P: ProbeJson = JSON.parse(read(`${EV}/mb79-probe.json`));
const M_ONE: ProbeJson = JSON.parse(read(`${EV}/mb79-probe_mutate-one.json`));
const M_SLIDERS: ProbeJson = JSON.parse(read(`${EV}/mb79-probe_mutate-sliders.json`));

const MOBILES = ["360x800", "375x667", "390x844"];
const sliceFn = (src: string, name: string): string => {
  const i = src.indexOf(`function ${name}`);
  if (i < 0) return "";
  const rest = src.slice(i + 10);
  const j = rest.search(/\n(?:export )?function /);
  return j < 0 ? src.slice(i) : src.slice(i, i + 10 + j);
};

describe("MB79′ · 配方四子页模板（recipe.ts 手机版）", () => {
  const mob = sliceFn(RECIPE, "recipeMobileHtml");
  const des = sliceFn(RECIPE, "recipeDesktopHtml");

  it("四个子页签：[data-recipe-sub=taste|heat|flour|price]，role=tab + aria-selected，默认 taste 选中", () => {
    expect(mob.length).toBeGreaterThan(800);
    expect(mob).toContain('class="rsubs"');
    expect(mob).toContain('role="tablist"');
    for (const s of ["taste", "heat", "flour", "price"]) {
      expect(mob, s).toContain(`data-recipe-sub="${s}"`);
    }
    expect(mob).toMatch(/class="rsub on" role="tab" aria-selected="true" data-recipe-sub="taste"/);
    for (const s of ["heat", "flour", "price"]) {
      expect(mob).toContain(`aria-selected="false" data-recipe-sub="${s}"`);
    }
    // 子页签顺序：调味 → 火候 → 粉型 → 售价
    const order = ["taste", "heat", "flour", "price"].map(s => mob.indexOf(`data-recipe-sub="${s}"`));
    expect(order).toEqual([...order].sort((a, b) => a - b));
  });

  it("四个子页：[data-rsubpane]，taste 常显、后三页 hidden；旧页签逻辑不复用（新四签）", () => {
    expect(mob.split("data-rsubpane=").length - 1).toBe(4);
    for (const s of ["heat", "flour", "price"]) {
      expect(mob).toContain(`data-rsubpane="${s}" role="tabpanel" hidden`);
    }
    expect(mob).toContain('data-rsubpane="taste" role="tabpanel"');
    expect(mob).not.toContain('data-rsubpane="taste" role="tabpanel" hidden');
  });

  it("默认「调味」：rgrid 单列（rcol narrow 摘要在前）→ 3 条关键滑杆（soup:0/1/2）→ 其余 5 参折叠（start=3）", () => {
    const rg = mob.indexOf('class="rgrid"');
    const nar = mob.indexOf('class="rcol narrow"');
    const col = mob.indexOf('class="rcol"');
    expect(rg).toBeGreaterThan(-1);
    expect(nar).toBeGreaterThan(rg);
    expect(col).toBeGreaterThan(nar);
    expect(mob).toContain('sliderRows("soup", SOUP_DEFS.slice(0, 3))');
    expect(mob).toContain('sliderRows("soup", SOUP_DEFS.slice(3), 3)');
    expect(mob).toContain('data-rfold="rest"');
    expect(mob).toContain("其余 ${SOUP_DEFS.length - 3} 参");
    // 摘要：scorebig / grade / rneed / rdims / scoremore
    for (const k of ["data-scorebig", "data-grade", "data-rneed", "data-rdims", "data-scoremore"]) expect(mob, k).toContain(k);
  });

  it("「火候」：黄底提示两行 + beatfold 默认展开 + [data-body=beat]；「粉型」：noodles + 5 参折叠；「售价」：price + pricev + rline", () => {
    expect(mob).toContain('<button type="button" class="beatopen" data-beat-open>');
    expect(mob).toContain('煸干水分 · 爆炒 5–6 秒 · 汤 80–100℃');
    expect(mob).toMatch(/<details class="beatfold" data-beatfold open>/);
    expect(mob).toContain('<div data-body="beat"></div>');
    expect(mob).toContain('data-rfold="noodles"');
    expect(mob).toContain('sliderRows("noodle", NOODLE_DEFS)');
    expect(mob).toContain("<input type=\"range\" min=\"6\" max=\"25\" step=\"1\" data-price>");
    expect(mob).toContain("<b data-pricev>12</b>");
    expect(mob).toContain('<div class="rline" data-rline></div>');
  });

  it("七个 rfold 全部默认收起（menu/bases/mains/portions/grades/signature/noodles）；只有 beatfold 带 open", () => {
    const names = ["menu", "bases", "mains", "portions", "noodles", "grades", "signature"];
    expect(mob.split('<details class="rfold"').length - 1).toBe(7);
    for (const n of names) expect(mob, n).toContain(`data-rfold="${n}"`);
    expect(mob.replace(/<details class="beatfold" data-beatfold open>/, ""))
      .not.toMatch(/<details[^>]*\sopen(\s|>|=)/);
    expect(mob).toContain("data-sliders=\"soup\"");
    expect(mob).toContain("data-sliders=\"noodle\"");
    expect(mob).not.toContain('data-rfold="signature" open');
  });

  it("渲染钩子齐全（28 个 data- 钩子一个不少：能挪进子页，不能丢）", () => {
    const hooks = ["data-dishname", "data-scorebig", "data-grade", "data-rdims", "data-rline",
      "data-scoremore", "data-dishnote", "data-sub-list", "data-econ2", "data-quality",
      "data-flavors", "data-pairs", 'data-sliders="soup"', 'data-sliders="noodle"',
      "data-price", "data-pricev", "data-rfold", "data-broth", "data-bases", "data-mains",
      "data-portions", "data-noodles", "data-grades", "data-signature", "data-sigscope",
      "data-beat-open", "data-beatfold", 'data-body="beat"'];
    expect(hooks.length).toBe(28);
    for (const h of hooks) expect(mob, h).toContain(h);
  });

  it("桌面模板原样保留：仍是 rcol → rcol narrow，没有任何手机子页钩子", () => {
    expect(des.length).toBeGreaterThan(500);
    expect(des).not.toContain("data-recipe-sub");
    expect(des).not.toContain("data-rsubpane");
    expect(des).not.toContain("data-rneed");
    expect(des).not.toContain("data-rfold");
    expect(des.indexOf('class="rcol"')).toBeLessThan(des.indexOf('class="rcol narrow"'));
    expect(RECIPE).toContain("if (phone) return recipeMobileHtml();");
    expect(RECIPE).toContain("return recipeDesktopHtml();");
  });
});

describe("MB79′ · panels.ts 子页签切换 + shared.ts 偏移 + CSS", () => {
  const subI = PANELS.indexOf("const showRecipeSub");
  const subJ = PANELS.indexOf("applyPendingAnchor", subI);
  const sub = subI >= 0 ? PANELS.slice(subI, subJ > 0 ? subJ : subI + 2000) : "";

  it("showRecipeSub：切 .on / aria-selected / [data-rsubpane] hidden / modalbody.scrollTop=0 / renderBeatBlock(lastState)", () => {
    expect(sub.length).toBeGreaterThan(200);
    expect(sub).toContain("data-recipe-sub");
    expect(sub).toContain("data-rsubpane");
    expect(sub).toContain('b.classList.toggle("on", on)');
    expect(sub).toContain('b.setAttribute("aria-selected", on ? "true" : "false")');
    expect(sub).toContain("p.hidden = p.dataset.rsubpane !== sub");
    expect(sub).toContain("scrollerEl.scrollTop = 0");
    expect(sub).toContain("renderBeatBlock(lastState)");
    expect(PANELS).toContain('t.closest<HTMLElement>("[data-recipe-sub]")');
    expect(PANELS).toContain("showRecipeSub(subBtn.dataset.recipeSub)");
  });

  it("sliderRows 第三参 start=0：i = k + start（其余 5 参用 start=3 不重号）", () => {
    expect(SHARED).toContain('export function sliderRows(group: "soup" | "noodle", defs: readonly ParamDef[], start = 0): string');
    expect(SHARED).toContain("const i = k + start;");
  });

  it("CSS：.rsub 高 var(--tap-floor)、选中 mustard 底；.rneed / .rhead / rmore2", () => {
    expect(MOB_CSS).toContain(".rsub");
    expect(MOB_CSS).toContain("var(--tap-floor");
    expect(MOB_CSS).toMatch(/\.rsub\.on\s*\{[^}]*background:\s*var\(--mustard\)/s);
    expect(MOB_CSS).toContain(".rneed");
    expect(MOB_CSS).toContain(".rhead");
    expect(MOB_CSS).toContain("rmore2");
  });

  it("探针带 needs_dev_server 守卫 + watchdog（mb79, 420s）+ 两档消融 + 默认 4253", () => {
    expect(PROBE).toContain("needs_dev_server = True");
    expect(PROBE).toContain('probe_watchdog.arm("mb79")');
    expect(PROBE).toContain("dev_guard.serves_source");
    expect(PROBE).toContain('choices=["", "one", "sliders"]');
    expect(PROBE).toContain("http://localhost:4253/");
    expect(P.needs_dev_server).toBe(true);
    expect(P.url).toContain("localhost:4253");
    expect(P.mutate).toBe(null);
  });
});

describe("MB79′ · 探针读数（真界面 · dev 4253）", () => {
  it("正常跑 48/48 全绿、fail 空", () => {
    expect(P.summary.total).toBe(48);
    expect(P.summary.pass).toBe(48);
    expect(P.summary.fail).toEqual([]);
    expect(P.checks.filter(c => !c.ok)).toEqual([]);
  });

  it("三档手机 13 项判据全 ok：每档行数 13（tabs4/默认高度/首屏滑杆/摘要/头关闭/钩子/无溢出/其余折叠/拖汤/火候/粉型/售价/切页保留）", () => {
    for (const k of MOBILES) {
      const j = P.viewports[k].judge!;
      const keys = ["tabs4", "default_height", "default_sliders", "taste_summary", "head_close", "hooks", "no_overflow"];
      for (const w of keys) expect(j[w]?.ok, `${k} ${w}`).toBe(true);
      expect(P.viewports[k].rest_fold?.ok, `${k} rest_fold`).toBe(true);
      expect(P.viewports[k].drag_soup?.ok, `${k} drag_soup`).toBe(true);
      expect(P.viewports[k].heat?.ok, `${k} heat`).toBe(true);
      expect(P.viewports[k].flour?.ok, `${k} flour`).toBe(true);
      expect(P.viewports[k].price?.ok, `${k} price`).toBe(true);
      expect(P.viewports[k].switch_keeps?.ok, `${k} switch_keeps`).toBe(true);
    }
  });

  it("默认「调味」高度比 ≤1.5（1.12 / 1.41 / 1.08），首屏滑杆恰 3 条（soup:0/1/2），摘要 68/B/还差 2 分到 70", () => {
    expect(MOBILES.map(k => P.viewports[k].judge!.default_height!.ratio)).toEqual([1.121, 1.412, 1.078]);
    for (const k of MOBILES) {
      const j = P.viewports[k].judge!;
      expect(j.default_sliders!.firstScreen).toEqual(["soup:0", "soup:1", "soup:2"]);
      const m = P.viewports[k].m;
      expect(m.scorebig.text).toBe("68");
      expect(m.grade.text).toBe("B");
      expect(m.rneed.text).toBe("还差 2 分到 70");
      expect(m.rdims.text).toBe("汤 59 · 粉 79 · 魅 30 · 门店 66");
      expect(m.rhead).toContain("老友粉");
      expect(m.rhead).toContain("68");
      expect(m.rline.text).toBe("成本 ¥4.8 · 毛利 ¥4.2 · 参考价 ¥10");
      // 黄底大块不在默认页（已搬进「火候」）
      expect(m.beatOpenVis).toBe(false);
    }
  });

  it("火候三拍：3 条 range 高 44 可拖（blanch 75→86），提示文案/三拍读数在；粉型 0 条 range、6 张粉卡 ≥44、点圆粉选中；售价 9→15 + 成本/毛利/参考价", () => {
    for (const k of MOBILES) {
      const v = P.viewports[k];
      expect(v.heat!.beats.map((b: any) => b.r.h)).toEqual([44, 44, 44]);
      expect(v.heat!.hint).toContain("爆炒 5–6 秒");
      expect(v.heat!.bodyLen).toBeGreaterThan(20);
      expect(v.heat!.open).toBe(true);
      expect(v.heat!.drag).toMatchObject({ ok: true, before: 75, after: 86 });

      expect(v.flour!.visRanges).toEqual([]);
      expect(v.flour!.nood.length).toBe(6);
      expect(v.flour!.nood.every((n: any) => n.r.h >= 43.5 && n.hit)).toBe(true);
      expect(v.flour!.clicked).toBe("round");
      expect(v.flour!.after!.on).toEqual(["round"]);

      expect(v.price!.pvBefore).toBe("¥9");
      expect(v.price!.pvAfter).toBe("¥15");
      expect(v.price!.val).toBe(15);
      expect(v.price!.rline).toBe("成本 ¥4.8 · 毛利 ¥4.2 · 参考价 ¥10");
      expect(v.price!.drag.ok).toBe(true);

      expect(v.switch_keeps!.on).toEqual(["taste"]);
      expect(v.switch_keeps!.soupAfter).toBe(90);
      expect(v.switch_keeps!.priceAfter).toBe(15);
      expect(v.switch_keeps!.pane.taste.vis).toBe(true);
      expect(v.switch_keeps!.pane.heat.vis).toBe(false);
      expect(v.switch_keeps!.pane.flour.vis).toBe(false);
      expect(v.switch_keeps!.pane.price.vis).toBe(false);
    }
  });

  it("桌面 1440×900：无子页签、rcol/narrow/pane 与 main 常量 ±2px 一致、两列并排", () => {
    const d = P.viewports["1440x900"].desktop_same!;
    expect(d.ok).toBe(true);
    expect(d.diffs).toEqual([]);
    expect(d.sideBySide).toBe(true);
    expect(P.viewports["1440x900"].desktop_no_subs!.ok).toBe(true);
  });

  it("源码 7 项全过（四签 / 后三页 hidden / 3+5 滑杆 / 火候 beatfold 展开 / 子页签切换 / 桌面逐字未动 / CSS）", () => {
    const src = P.checks.filter(c => c.name.startsWith("src_"));
    expect(src.length).toBe(7);
    expect(src.every(c => c.ok), src.filter(c => !c.ok).map(c => c.name).join(",")).toBe(true);
  });
});

describe("MB79′ · 探针判别力（消融红样落盘，UTF-8）", () => {
  it("mutate=one（四页并回一页）：三档 default_height 全红（3.05 / 3.76 / 2.85），红样文件写了 FAIL 行", () => {
    expect(M_ONE.mutate).toBe("one");
    expect(M_ONE.summary.total).toBe(42);
    expect(M_ONE.summary.pass).toBe(24);
    expect(M_ONE.summary.fail.length).toBe(18);
    for (const k of MOBILES) expect(M_ONE.summary.fail, k).toContain(`default_height:${k}`);
    const red = read(`${EV}/mutate-red-one.txt`);
    expect(red).toContain("FAIL default_height:360x800");
    expect(red).toContain("3.05");
    expect(red).toContain("SUM 24/42 pass");
  });

  it("mutate=sliders（其余 5 参全展开）：三档 default_sliders 全红（8 / 6 / 8 条），红样文件写了 FAIL 行", () => {
    expect(M_SLIDERS.mutate).toBe("sliders");
    expect(M_SLIDERS.summary.total).toBe(45);
    expect(M_SLIDERS.summary.pass).toBe(35);
    expect(M_SLIDERS.summary.fail.length).toBe(10);
    for (const k of MOBILES) expect(M_SLIDERS.summary.fail, k).toContain(`default_sliders:${k}`);
    const red = read(`${EV}/mutate-red-sliders.txt`);
    expect(red).toContain("FAIL default_sliders:360x800");
    expect(red).toContain("8 条");
    expect(red).toContain("SUM 35/45 pass");
  });

  it("证据文件齐（probe JSON ×3 + 红样 ×2 + 截图：360 四子页 / 375+390 调味 / 1440 桌面）", () => {
    for (const f of ["mb79-probe.json", "mb79-probe_mutate-one.json", "mb79-probe_mutate-sliders.json",
      "mutate-red-one.txt", "mutate-red-sliders.txt",
      "360x800-taste.png", "360x800-heat.png", "360x800-flour.png", "360x800-price.png",
      "375x667-taste.png", "390x844-taste.png", "1440x900-desktop.png"]) {
      expect(exists(`${EV}/${f}`), f).toBe(true);
    }
  });
});
