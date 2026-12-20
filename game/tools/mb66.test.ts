/**
 * 批 MB66′（副窗2）· 手机探针三把尺的源码契约单测。
 *
 * 判据都是「被谁删了不会当场报错」的那一层：
 *   1. 尺子 1（重叠）：可见性过滤五件套（[hidden] 祖先 / display / visibility / opacity /
 *      getClientRects / closed <details>）、overflow 裁剪、祖先/后代排除、
 *      阈值 2px×2px、白名单默认空表且理由必填；
 *   2. 尺子 2（命中）：elementFromPoint + 同一 <label> 包装体 + disabled 跳过；
 *   3. 尺子 3（触摸拖）：CDP Input.dispatchTouchEvent 三件套，
 *      soup:0（40→~90）、beat 先 [data-beat-open] 再 [data-beat-input="blanch"]（75→~87）；
 *   4. 覆盖面：recipe / staff 两页签 + 7 档设备（新增 iphone-13-safari 390×664）；
 *   5. 消融红样：--mutate overlap|hide，落 mutate-red-overlap.txt / mutate-red-hide.txt；
 *   6. 旧 47 条语义不变（旧 check 名仍在）。
 */
import { execFileSync } from "node:child_process";
import { existsSync, readFileSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";

const HERE = dirname(fileURLToPath(import.meta.url));
const ROOT = resolve(HERE, "../..");
const GATE = resolve(ROOT, "tools/gate");
const read = (rel: string): string => readFileSync(resolve(ROOT, rel), "utf8").replace(/\r\n/g, "\n");

const M66 = read("tools/gate/mb66_probe.py");
const MP = read("tools/gate/mobile_probe.py");

describe("MB66′ 手机探针三把尺 · 源码契约", () => {
  it("尺子 1：可见性过滤五件套 + overflow 裁剪都在 RULERS_JS 里", () => {
    expect(M66).toContain("[hidden] 祖先");
    expect(M66).toContain("hasAttribute('hidden')");
    expect(M66).toContain("getComputedStyle(n)");
    expect(M66).toContain("cs.display === 'none'");
    expect(M66).toContain("cs.visibility === 'hidden'");
    expect(M66).toContain("parseFloat(cs.opacity) === 0");
    expect(M66).toContain("el.getClientRects().length === 0");
    expect(M66).toContain("details:not([open])");
    expect(M66).toContain("overflowX");
    expect(M66).toContain("overflowY");
  });

  it("尺子 1：后代不算重叠；原始 rect 求交；阈值 2×2 屏 px；白名单默认空表且理由必填", () => {
    expect(M66).toContain("A.el.contains(B.el) || B.el.contains(A.el)");
    expect(M66).toMatch(/OVERLAP_MIN_PX\s*=\s*2\.0/);
    expect(M66).toMatch(/OVERLAP_ALLOW\s*=\s*\[\]\s*$/m);
    expect(M66).toContain("if (ix > opts.minPx && iy > opts.minPx) overlaps.push(");
    expect(M66).toContain("not str(it.get(\"why\", \"\")).strip()");
    expect(M66).toContain("def overlap_allowed(");
  });

  it("尺子 1 逻辑：白名单空表不放行；缺理由不放行；a/b 命中且理由齐全才放行", () => {
    const out = execFileSync(
      "python",
      [
        "-X",
        "utf8",
        "-c",
        [
          "import sys; sys.path.insert(0, r'" + GATE + "');",
          "import mb66_probe as M;",
          "assert M.OVERLAP_ALLOW == [];",
          "assert M.overlap_allowed('div.mtitle', 'button') is False;",
          "assert M.overlap_allowed('div.mtitle', 'button', [{'a': 'mtitle', 'b': 'button', 'why': ''}]) is False;",
          "assert M.overlap_allowed('div.mtitle', 'button', [{'a': 'mtitle', 'b': 'button', 'why': '装饰性角标'}]) is True;",
          "print('ok')",
        ].join(" "),
      ],
      { encoding: "utf8" },
    );
    expect(out.trim()).toBe("ok");
  });

  it("尺子 2：elementFromPoint 命中自身/子节点/同一 label；disabled 跳过并计数", () => {
    expect(M66).toContain("document.elementFromPoint(c.cx, c.cy)");
    expect(M66).toContain("const ok = !!e && (e === el || el.contains(e) || (!!lab && e.closest('label') === lab));");
    expect(M66).toContain("el.disabled || el.getAttribute('aria-disabled') === 'true'");
    expect(M66).toContain("hit.bad.push(");
    expect(M66).toContain("hit.clipped++");
    expect(M66).toContain("hit.disabled++");
  });

  it("活动页签判据：rect 全在视口内 + 裁剪完整 + 命中自身", () => {
    expect(M66).toContain("inView: r.x >= -0.5 && r.y >= -0.5 && r.r <= vw + 0.5 && r.b <= vh + 0.5");
    expect(M66).toContain("full: c.w >= r.w - 1 && c.h >= r.h - 1");
    expect(M66).toContain("hitSelf: !!e && (e === actEl || actEl.contains(e))");
    expect(M66).toContain('act["inView"] and act["full"] and act["hitSelf"]');
  });

  it("尺子 3：CDP Input.dispatchTouchEvent 三件套，先把滑杆滚到 .modalbody 中间再量（不滚 window）", () => {
    expect(M66).toContain('ctx.new_cdp_session(pg)');
    expect(M66).toContain('"type": "touchStart"');
    expect(M66).toContain('"type": "touchMove"');
    expect(M66).toContain('"type": "touchEnd"');
    expect(M66).toContain("el.closest('.modalbody') || el.closest('.modalbox')");
    expect(M66).toContain("box.scrollTop += ((er.top + er.height / 2) - (br.top + br.height / 2)) / sc;");
    expect(M66).toContain("window.scrollTo(0, 0)");
    expect(M66).not.toContain("el.scrollIntoView(");
    expect(M66).toContain('abs(after - before) >= 0.5');
  });

  it("尺子 3：soup:0（40→~90）与 beat 先切「火候」子页（[data-recipe-sub=\"heat\"]）再点 [data-beat-open] 拖 [data-beat-input=\"blanch\"]（75→~87）", () => {
    expect(M66).toContain("touch_drag(pg, ctx, '[data-param=\"soup:0\"]', 0.90)");
    expect(M66).toContain("js_click('[data-recipe-sub=\"heat\"]')");
    expect(M66).toContain("js_click(\"[data-beat-open]\")");
    expect(M66).toContain("touch_drag(pg, ctx, '[data-beat-input=\"blanch\"]', 0.86)");
  });

  it("覆盖面：recipe 与 staff 两页签；7 档设备含新增 iphone-13-safari 390×664", () => {
    expect(M66).toContain("run_rulers(pg, ctx, key, \"recipe\", check)");
    expect(M66).toContain("run_rulers(pg, ctx, key, \"staff\", check)");
    expect(M66).toContain("js_click('[data-tab=\"recipe\"]')");
    expect(M66).toContain("js_click('[data-tab2=\"staff\"]')");
    expect(MP).toContain('("iphone-13-safari", "iPhone 13", 390, 664)');
    expect(MP).toContain("for key, dev, w, h in DEVICES:");
    expect(MP).toContain("for key, dev, w, h in LANDSCAPES:");
    const devCount = MP.slice(MP.indexOf("DEVICES = ["), MP.indexOf("LANDSCAPES = [")).split("\n").filter((l) => l.trim().startsWith("(\"")).length;
    expect(devCount).toBe(6);
    expect(MP).toContain('("iphone-13-land", "iPhone 13", 844, 390)');
    expect(MP).toContain('("galaxy-s8-land", "Galaxy S8", 740, 360)');
  });

  it("新判据走 m66_ 前缀，旧 47 条语义不变", () => {
    for (const nm of ["m66_overlap:", "m66_hit:", "m66_tab:", "m66_drag_soup:", "m66_drag_beat:"]) {
      expect(M66).toContain(nm);
    }
    for (const old of ['"overflow:%s"', '"stage_fits:%s"', '"tap_floor:%s"', '"input_font:%s"', '"rotate:%s"', '"addressbar:%s"', '"playable:%s"', '"pageerror:%s"', '"g_source"', '"z_tree_assert"']) {
      expect(MP).toContain(old);
    }
    expect(MP).toContain("out[\"mb66\"] = M66.run_panel_checks(pg, ctx, key, check)");
  });

  it("消融红样：--mutate overlap|hide；红样落盘 mutate-red-overlap.txt / mutate-red-hide.txt；font 仍可用", () => {
    expect(MP).toContain('ap.add_argument("--mutate", choices=["font", "overlap", "hide"], default=None)');
    expect(M66).toContain('MUTATE_OVERLAP_CSS');
    expect(M66).toContain('fname = "mutate-red-overlap.txt"');
    expect(M66).toContain('fname = "mutate-red-hide.txt"');
    expect(M66).toContain("mb66-mut-overlap");
    expect(M66).toContain("mb66-mut-hide");
    expect(MP).toContain("def run_mutate_font(b, devices):");
    expect(M66).toContain("EVID / fname).write_text(");
  });

  it("证据目录与 watchdog 就位：mb66-2026-12-18 存在，watchdog 挂了 mb66", () => {
    expect(existsSync(resolve(ROOT, "game/data/evidence/mb66-2026-12-18"))).toBe(true);
    expect(existsSync(resolve(ROOT, "game/data/evidence/mb66-2026-12-18/mutate-red-overlap.txt"))).toBe(true);
    expect(existsSync(resolve(ROOT, "game/data/evidence/mb66-2026-12-18/mutate-red-hide.txt"))).toBe(true);
    expect(M66).toContain('probe_watchdog.arm("mb66")');
    expect(M66).toContain('EVID = GAME / "data" / "evidence" / "mb66-2026-12-18"');
  });
});
