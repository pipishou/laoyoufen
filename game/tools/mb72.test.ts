/**
 * 批 MB72′（副窗2 · P1288/P1289/P1290/P1291/P1293/P1294/P1299）单测。
 *
 * 只改样式（`hud.css` / `hud.responsive.css`）+ 探针；不改 hud.ts / panels.ts / sim/**。
 * 证据读数全部来自 `tools/gate/mb72_probe.py`（Chromium dev 4251，2026-12-18）：
 *   game/data/evidence/mb72-2026-12-18/mb72_probe.json
 *   game/data/evidence/mb72-2026-12-18/mb72_probe_mutate-{dayfoot,ttab,hint}.json
 * 与三份红样 mutate-red-{dayfoot,ttab,hint}.txt。
 */
import { readFileSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";

const HERE = dirname(fileURLToPath(import.meta.url));
const GAME = resolve(HERE, "..");
const ROOT = resolve(GAME, "..");
const read = (rel: string): string => readFileSync(resolve(ROOT, rel), "utf8").replace(/\r\n/g, "\n");

const CSS = read("game/src/ui/hud.css");
const RESP = read("game/src/ui/hud.responsive.css");
const TSCALE = read("game/src/ui/type-scale.css");
const PROBE = read("tools/gate/mb72_probe.py");
const EV = "game/data/evidence/mb72-2026-12-18";

type CheckRow = { name: string; ok: boolean; detail: string };
type ProbeJson = {
  url: string; needs_dev_server: boolean;
  checks: CheckRow[];
  summary: { total: number; pass: number; fail: string[] };
  dayfoot: Record<string, { cases: Record<string, { m: any; j: any }> }>;
  panel_768?: any;
  hint?: any;
  landscape?: any;
  lab_vis?: Record<string, any>;
};
const P: ProbeJson = JSON.parse(read(`${EV}/mb72_probe.json`));
const M_FOOT: ProbeJson = JSON.parse(read(`${EV}/mb72_probe_mutate-dayfoot.json`));
const M_TTAB: ProbeJson = JSON.parse(read(`${EV}/mb72_probe_mutate-ttab.json`));
const M_HINT: ProbeJson = JSON.parse(read(`${EV}/mb72_probe_mutate-hint.json`));

const med = (s: string, sel: string, len = 900): string | null => {
  const i = s.indexOf(sel);
  if (i < 0) return null;
  return s.slice(i, i + len);
};

describe("MB72′ · P1289/P1291 打烊单脚：首列弹性 + 长门路可换行（hud.css 新覆盖块）", () => {
  const blk = med(CSS, "批 MB72′（解 P1289 / P1291）", 3000) ?? "";

  it("新覆盖块在 MB68 网格块之后（不改 MB68 原块）", () => {
    const at = CSS.indexOf("批 MB72′（解 P1289 / P1291）");
    const m68 = CSS.indexOf("grid-template-columns: max-content 1fr auto auto;");
    expect(at).toBeGreaterThan(0);
    expect(m68).toBeGreaterThan(0);
    expect(at).toBeGreaterThan(m68);
  });

  it("两行网格首列改 minmax(0,1fr)，第二列收 0（按钮右对齐不变）", () => {
    expect(blk).toContain("grid-template-columns: minmax(0, 1fr) 0 auto auto;");
    // 原 MB68 块仍在（旧断言依赖）
    expect(CSS).toContain("grid-template-columns: max-content 1fr auto auto;");
  });

  it("dslots 可换行、dcash b 金额不折断、>900 flex 档也放行换行", () => {
    expect(blk).toMatch(/\.dayfoot \.dslots\s*\{[^}]*white-space:\s*normal;[^}]*overflow-wrap:\s*anywhere;/);
    expect(blk).toMatch(/\.dayfoot \.dcash b\s*\{[^}]*white-space:\s*nowrap;/);
    expect(blk).toMatch(/@media \(min-width: 901px\)\s*\{[\s\S]*?\.dayfoot \.dslots\s*\{[^}]*min-width:\s*0;/);
  });

  it("基样式 .dayfoot 没被动（仍 flex + wrap，不含 overflow）", () => {
    const i = CSS.indexOf(".dayfoot{");
    const j = CSS.indexOf(".dayfoot {");
    const start = i >= 0 && (j < 0 || i < j) ? i : j;
    expect(start).toBeGreaterThan(0);
    const base = CSS.slice(start, CSS.indexOf("}", start) + 1);
    expect(base).toContain("display: flex;");
    expect(base).toContain("flex-wrap: wrap;");
    expect(base).not.toContain("overflow");
  });
});

describe("MB72′ · P1288/P1289/P1291 探针读数（真界面 17 宽度 × 4 文案）", () => {
  it("探针 20/20 全 true", () => {
    expect(P.summary.total).toBe(20);
    expect(P.summary.pass).toBe(20);
    expect(P.summary.fail).toEqual([]);
    expect(P.checks.every((c) => c.ok)).toBe(true);
  });

  it("17 档 normal 全 ok（含 901–1023 三档 960×800 / 912×1368 / 1000×700）", () => {
    const keys = Object.keys(P.dayfoot);
    expect(keys.length).toBe(17);
    for (const k of ["960x800", "912x1368", "1000x700"]) expect(keys).toContain(k);
    for (const k of keys) expect(P.dayfoot[k].cases.default.j.ok, k).toBe(true);
  });

  it("大额 1234567 与超长门路在 430–900 与 901–1023 全部 ok", () => {
    for (const k of ["430x932", "480x800", "540x800", "600x800", "768x1024", "820x1180", "900x900", "960x800", "912x1368", "1000x700"]) {
      for (const c of ["big", "long", "biglong"]) {
        expect(P.dayfoot[k].cases[c].j.ok, `${k}/${c}`).toBe(true);
        expect(P.dayfoot[k].cases[c].j.overlaps, `${k}/${c}`).toEqual([]);
      }
    }
  });

  it("P1291 现金标签：430–900 可见（static、宽 34–37），375/390 仍视觉隐藏", () => {
    const lv = P.lab_vis!;
    for (const w of ["430", "480", "540", "600", "768", "820", "900"]) {
      expect(lv[w].pos, w).toBe("static");
      expect(lv[w].w, w).toBeGreaterThanOrEqual(30);
      expect(lv[w].text).toBe("现金");
    }
    for (const w of ["375", "390"]) {
      expect(lv[w].pos, w).toBe("absolute");
      expect(lv[w].w, w).toBeLessThanOrEqual(2);
    }
  });

  it("长门路下按钮不被首列挤坏（quiet/next ≥44×44 且 inside）", () => {
    for (const k of ["430x932", "600x800", "768x1024", "900x900"]) {
      const m = P.dayfoot[k].cases.biglong.m;
      expect(m.quiet.w, k).toBeGreaterThanOrEqual(44);
      expect(m.next.w, k).toBeGreaterThanOrEqual(44);
      expect(P.dayfoot[k].cases.biglong.j.inside.quiet, k).toBe(true);
      expect(P.dayfoot[k].cases.biglong.j.inside.next, k).toBe(true);
    }
  });
});

describe("MB72′ · P1293 根字号驱动 --t-tab（rem 口径）", () => {
  it("hud.responsive.css :root 里把 --t-tab 改 rem；type-scale.css 原定义未被改", () => {
    const rootAt = RESP.indexOf(":root");
    const tAt = RESP.indexOf("--t-tab: min(2.5rem, max(0.75rem, calc(0.8125rem / var(--stage-scale, 1))));");
    expect(rootAt).toBeGreaterThan(0);
    expect(tAt).toBeGreaterThan(rootAt);
    expect(tAt).toBeLessThan(RESP.indexOf("}", rootAt));
    expect(TSCALE).toContain("--t-tab: min(40px, max(12px, calc(13px / var(--stage-scale, 1))));");
    // 页签按钮仍吃 var(--t-tab)（mb69 的 --t-tab:80px 强证与本次根字号都靠它）
    expect(RESP).toContain("font-size: var(--t-tab);");
  });

  it("实测 768×1024 根字号 150%：17.33 → 26.00px（×1.50）", () => {
    const p = P.panel_768!;
    const b0 = p.base.btnFont, b15 = p.root150.btnFont;
    expect(b0).toBeCloseTo(17.33, 1);
    expect(b15).toBeCloseTo(26.0, 1);
    expect(b15 / b0).toBeCloseTo(1.5, 2);
  });

  it("实测 768×1024 根字号 250%：真溢出 sw817>cw803、more-right、横滑到末页签可点", () => {
    const p = P.panel_768!;
    expect(p.root250.strip.moreRight).toBe(true);
    expect(p.root250.strip.sw).toBeGreaterThan(p.root250.strip.cw);
    const last = p.root250_end.tabs[p.root250_end.tabs.length - 1];
    expect(last.t).toBe("账本");
    expect(last.hit).toBe(true);
  });

  it("`--t-tab:80px` 强证（mb69 依赖）仍能触发溢出", () => {
    expect(P.panel_768!.tTab80.strip.moreRight).toBe(true);
  });

  it("消融 ttab：--t-tab 回轨道舞台 px ⇒ 根字号 150% 不驱动 ⇒ 判红", () => {
    const names = M_TTAB.summary.fail.join("|");
    expect(names).toContain("d_p1293_768根字号150%驱动页签字号");
    expect(names).toContain("d_p1293_768根字号250%真溢出且data-more-right");
  });
});

describe("MB72′ · P1294 data-more-right 可读提示（CSS 生成内容 + 读屏替代文本）", () => {
  it("hud.css 有 ::after 提示：可见 » + 替代文本 + pointer-events:none，两行头贴右下角", () => {
    expect(CSS).toContain(".modalhd:has(.mtabs[data-more-right])::after");
    expect(CSS).toContain('content: "»" / "右边还有页签：往右滑看全";');
    expect(CSS).toMatch(/\.modalhd:has\(\.mtabs\[data-more-right\]\)::after\s*\{[^}]*pointer-events:\s*none;/);
    expect(CSS).toContain("@media (max-width: 767px), (max-height: 420px) {");
  });

  it("实测 375/390/430 提示在右端淡出区、不压页签中心、不破 44 地板；1440 无溢出无提示", () => {
    for (const k of ["375x667", "390x844", "430x932"]) {
      const b = P.hint![k].base;
      expect(b.af.content, k).toContain("右边还有页签：往右滑看全");
      expect(b.af.content, k).toContain("»");
      expect(b.af.pe, k).toBe("none");
      expect(b.hdPos, k).toBe("relative");
      expect(b.strip.moreRight, k).toBe(true);
      expect(b.btns44, k).toBe(true);
      expect(b.hintBox.w, k).toBeLessThanOrEqual(22);
      expect(b.hintBox.r, k).toBeLessThanOrEqual(b.strip.r + 4);
      for (const t of b.tabs) {
        const cx = t.r.x + t.r.w / 2, cy = t.r.y + t.r.h / 2;
        const inside = cx >= b.hintBox.x && cx <= b.hintBox.r && cy >= b.hintBox.y && cy <= b.hintBox.b;
        expect(inside, `${k}/${t.t}`).toBe(false);
      }
    }
    const d = P.hint!["1440x900"].base;
    expect(d.strip.moreRight).toBe(false);
    expect(d.af.content).toBe("none");
  });

  it("消融 hint：拿掉 ::after ⇒ 375/390/430 三视口判红", () => {
    const names = M_HINT.summary.fail;
    expect(names.some((n) => n.startsWith("e_p1294_375_667"))).toBe(true);
    expect(names.some((n) => n.startsWith("e_p1294_390_844"))).toBe(true);
    expect(names.some((n) => n.startsWith("e_p1294_430_932"))).toBe(true);
  });
});

describe("MB72′ · P1299 横屏两行头正文可视行数 + 探针守卫/消融红样", () => {
  it("844×390 可视 20 行 / 740×360 可视 15 行（都 ≥3 行），body 高仍是 227.4 / 199.1", () => {
    const a = P.landscape!["844x390"].base, b = P.landscape!["740x360"].base;
    expect(a.visLines).toBeGreaterThanOrEqual(3);
    expect(b.visLines).toBeGreaterThanOrEqual(3);
    expect(a.visLines).toBe(20);
    expect(b.visLines).toBe(15);
    expect(a.body.h).toBeCloseTo(227.4, 1);
    expect(b.body.h).toBeCloseTo(199.1, 1);
  });

  it("探针有 needs_dev_server 守卫 + watchdog + 三档消融", () => {
    expect(PROBE).toContain("needs_dev_server = True");
    expect(PROBE).toContain('probe_watchdog.arm("mb72")');
    expect(PROBE).toContain("dev_guard.serves_source");
    for (const m of ["dayfoot", "ttab", "hint"]) expect(PROBE).toContain(`"${m}"`);
    expect(P.needs_dev_server).toBe(true);
  });

  it("消融 dayfoot：首列回 max-content + dslots nowrap ⇒ 430/900/960 判红", () => {
    const names = M_FOOT.summary.fail.join("|");
    expect(names).toContain("b_p1289_430_900大额现金1234567不溢出");
    expect(names).toContain("b_p1289_430_900超长门路不溢出");
    expect(names).toContain("b_p1289_901_1023大额与长门路不溢出");
    expect(M_FOOT.summary.pass).toBeLessThan(M_FOOT.summary.total);
  });

  it("三份红样文本落盘（exit 1 的 FAIL 行）", () => {
    for (const f of ["mutate-red-dayfoot.txt", "mutate-red-ttab.txt", "mutate-red-hint.txt"]) {
      const t = read(`${EV}/${f}`);
      expect(t, f).toContain("FAIL ");
      expect(t, f).toMatch(/SUM \d+\/\d+ pass/);
    }
  });
});
