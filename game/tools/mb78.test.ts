/**
 * 批 MB78′（副窗2）· 手机单操作卡 · 源码契约单测。
 *
 * 钉住：三张卡各收成一行（操作卡 96 / 候餐 48 / 浇头 48）的 DOM 宿主搬家与叠层交互；
 * 场景预算（--pd-canvas-h）与 object-fit: cover 等比铺满；
 * 桌面/平板不显示任何新节点（#cook .opdish / .pdate / .tgrade / .rightsum 一律 display:none）。
 */
import { readFileSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";

const HERE = dirname(fileURLToPath(import.meta.url));
const ROOT = resolve(HERE, "../..");
const read = (rel: string): string => readFileSync(resolve(ROOT, rel), "utf8").replace(/\r\n/g, "\n");

const HUD = read("game/src/ui/hud.ts");
const CSS = read("game/src/ui/hud.css");
const RESP = read("game/src/ui/hud.responsive.css");
const MOBILE = read("game/src/ui/mobile.css");
const PROBE = read("tools/gate/mb78_probe.py");
const MB78 = MOBILE.slice(MOBILE.indexOf("/* ══════════════════════════════════════════════════════════════════════════\n   批 MB78′"));

describe("MB78′ 手机单操作卡 · 源码契约", () => {
  it("P1349：模板里有单操作卡槽、紧凑日期、评分等级、候餐摘要与可拆浇头标题；桌面默认隐藏这些节点", () => {
    expect(HUD).toContain('<span class="pdate" data-pdate></span>');
    expect(HUD).toContain('<span class="ct-full">现 炒 现 煮</span><span class="ct-now">现炒现煮</span>');
    expect(HUD).toContain('<button type="button" class="cstep" data-cook-step="${i}" title="这一碗现在走到「${n}」这一步">${n}</button>');
    expect(HUD).toContain('<div class="opdish" data-opdish></div>');
    expect(HUD).toContain('<i class="tgrade" data-taste-grade></i>');
    expect(HUD).toContain('<button type="button" class="rightsum" data-right-more aria-expanded="false" title="候餐、排队、满意与热卖：点开看详情"><span data-right-sum>候餐 0/12 · 满意 -- · 热卖 0%</span></button>');
    expect(HUD).toContain('<div class="trayttl"><span class="trayttl-lead">浇头</span><span class="trayttl-long"> · 点一下加进这碗 </span><span data-topcount>0/35</span></div>');
    for (const row of [
      "#cook .opdish { display: none; }",
      ".cookttl .ct-now { display: none; }",
      ".tgrade { display: none; }",
      "#right .rightsum { display: none; }",
      ".pdate { display: none; }",
    ]) {
      expect(CSS).toContain(row);
    }
  });

  it("P1349：syncOpCard 在 phone 翻转时把正文/短读/详情搬进 #cook，非 phone 按原位搬回，桌面 DOM 不增", () => {
    expect(HUD).toContain('const floatBody = el.floatCard.querySelector<HTMLElement>(":scope > div");');
    expect(HUD).toContain("let opCardPhone: boolean | null = null;");
    expect(HUD).toContain("const syncOpCard = (phone: boolean): void => {");
    expect(HUD).toContain("if (opCardPhone === phone) return;");
    expect(HUD).toContain("if (floatBody) el.opDish.appendChild(floatBody);");
    expect(HUD).toContain("el.opDish.appendChild(el.cooknow);");
    expect(HUD).toContain("el.opDish.appendChild(el.dishMore);");
    expect(HUD).toContain("if (floatBody) el.floatCard.appendChild(floatBody);");
    expect(HUD).toContain("el.floatCard.appendChild(el.dishMore);");
    // el.cookbar 是 .cookbar 里的 <i data-cookbar>：cooknow 要插在 .cookbar 这个块之后（不是塞进进度条里）
    expect(HUD).toContain('const cookbarBox = el.cookbar.closest(".cookbar") || el.cookbar;');
    expect(HUD).toContain("cookbarBox.after(el.cooknow);");
    expect(HUD).toContain("const phone = isPhoneHud();\n    syncOpCard(phone);");
  });

  it("P1349/P1352：详情键宿主跟着 phone 走；候餐摘要点开成叠层；点外/Esc 都能收起", () => {
    expect(HUD).toContain("const host = isPhoneHud() ? el.cookCard : el.floatCard;");
    expect(HUD).toContain('const open = host.classList.toggle("dish-open");');
    expect(HUD).toContain('el.rightMore.addEventListener("click", () => {');
    expect(HUD).toContain('const open = el.rightCard.classList.toggle("open");');
    expect(HUD).toContain('el.rightMore.setAttribute("aria-expanded", String(open));');
    expect(HUD).toContain("const closePhoneOverlays = (): void => {");
    expect(HUD).toContain('document.addEventListener("keydown", (e) => {');
    expect(HUD).toContain('if (e.key === "Escape") closePhoneOverlays();');
    expect(HUD).toContain("if (el.rightCard.classList.contains(\"open\") && !el.rightCard.contains(t)) {");
    expect(HUD).toContain("if (el.cookCard.classList.contains(\"dish-open\") && !el.cookCard.contains(t)) {");
  });

  it("P1350：四步是 44px 按钮，点了只用 toast 讲这一步在干什么（不改状态）", () => {
    expect(HUD).toContain("const STEP_NOTES: Record<string, string> = {");
    for (const note of ["炒料：热锅下料，把酸笋和豆豉的水分煸干", "煮粉：米粉下锅烫散，和炒好的料同时走", "合煮：高汤下锅，把两口的进度并成一锅", "出餐：盛碗、撒葱花酸料，端给排队的客人"]) {
      expect(HUD).toContain(note);
    }
    expect(HUD).toContain("if (note) showToast(note, \"info\");");
    expect(HUD).toContain('const k = node.dataset && node.dataset.cookStep ? node.dataset.cookStep : "";');
    // 步进状态类只接在 cstep 后面，不把底类冲掉
    expect(HUD).toContain('node.className = st === "idle" ? "cstep" : `cstep ${st}`;');
  });

  it("P1351/P1353：render 写紧凑日期、场景两档属性、候餐摘要、评分等级；摘要与源钩子同源", () => {
    // MB108′（P1432）：顶栏日期整句改由 VM 的 shownDate.label 输出（含 dayReport 口径）。
    expect(HUD).toContain("el.pdate.textContent = shownDate.label;");
    expect(HUD).toContain('document.documentElement.dataset.hudOpen = phase === "open" ? "1" : "0";');
    expect(HUD).toContain("el.rightSum.textContent =");
    expect(HUD).toContain("`候餐 ${queueVm.text} · 满意 ${satVm.display} · 热卖 ${live ? `中 ${fzLeft} 分` : `${hotVm.gaugePct}%`}`;");
    // MB108′（P1432）：评分等级改由 dishVm（wb.left.dish）输出。
    expect(HUD).toContain("el.tasteGrade.textContent = dishVm.grade;");
    expect(HUD).toContain("el.queue.textContent = queueVm.text;");
    expect(HUD).toContain("el.sat.textContent = satVm.display;");
  });

  it("P1351：手机竖屏高度预算 56+52/0+96+48+48+56，canvas 等比铺满不拉长", () => {
    expect(MB78).toContain("--pd-top: calc(56px * var(--stage-inv, 1));");
    expect(MB78).toContain("--pd-pill: calc(52px * var(--stage-inv, 1));");
    expect(MB78).toContain("--pd-cook: calc(96px * var(--stage-inv, 1));");
    expect(MB78).toContain("--pd-right: calc(48px * var(--stage-inv, 1));");
    expect(MB78).toContain("--pd-tray: calc(48px * var(--stage-inv, 1));");
    expect(MB78).toContain("--pd-bottom: calc(56px * var(--stage-inv, 1));");
    expect(MB78).toContain("--pd-canvas-h: calc(var(--stage-h) - var(--pd-top) - var(--pd-cook) - var(--pd-right) - var(--pd-tray) - var(--pd-bottom));");
    expect(MB78).toContain('html[data-stage="portrait"][data-hud-open="0"] {');
    expect(MB78).toContain("--pd-canvas-h: calc(var(--stage-h) - var(--pd-top) - var(--pd-pill) - var(--pd-cook) - var(--pd-right) - var(--pd-tray) - var(--pd-bottom));");
    expect(MB78).toContain("object-fit: cover;");
    expect(MB78).toContain("object-position: center bottom;");
    // 旧 4:3 固定高不许在手机块里残留
    expect(MB78).not.toContain("* 0.75");
  });

  it("P1352：候餐叠层、详情叠层、浇头一行与底栏规则都在 ≤520 媒体查询的 MB78 块里（排在 MB77 之后）", () => {
    expect(MOBILE.indexOf("批 MB78′")).toBeGreaterThan(MOBILE.indexOf("批 MB77′"));
    expect(MB78).toContain("@media (max-width: 520px) {");
    expect(MB78).toContain('html[data-stage="portrait"] #float { display: none !important; }');
    expect(MB78).toContain('html[data-stage="portrait"] #cook.dish-open {');
    expect(MB78).toContain("z-index: 80;");
    expect(MB78).toContain('html[data-stage="portrait"] #right:not(.open) > :not(.rightsum) { display: none !important; }');
    expect(MB78).toContain('html[data-stage="portrait"] #right.open {');
    expect(MB78).toContain("z-index: 82;");
    expect(MB78).toContain('html[data-stage="portrait"] #right.open .rightsum { display: none; }');
    expect(MB78).toContain('html[data-stage="portrait"] #right.open .ttl { display: block !important; }');
    expect(MB78).toContain('html[data-stage="portrait"] #right.open[data-live="0"] .frenzy { display: flex !important; }');
    expect(MB78).toContain('html[data-stage="portrait"] #tray .trayttl .trayttl-long { display: none; }');
    expect(MB78).toContain('html[data-stage="portrait"] #tray .trayttl [data-topcount] { display: inline !important; }');
    expect(MB78).toContain("flex-wrap: nowrap;");
    expect(MB78).not.toMatch(/font-size:\s*\d+(\.\d+)?px/);
  });

  it("旧钩子兼容：cookstage 样式改挂 .cstep（含省电高对比），其余写法不动", () => {
    expect(CSS).toContain(".cookstage .cstep {");
    expect(CSS).toContain(".cookstage .cstep.on {");
    expect(CSS).toContain(".cookstage .cstep.done {");
    expect(CSS).toContain("html.prefs-lean .cookstage .cstep.on,");
    expect(RESP).toContain('html[data-stage="portrait"] #cook .cookstage .cstep,');
  });

  it("探针：dev 守卫 + 看门狗 + 固定建店种子 + 五防红样，不存帧差基线", () => {
    expect(PROBE).toContain("needs_dev_server = True");
    expect(PROBE).toContain('probe_watchdog.arm("mb78")');
    expect(PROBE).toContain("dev_guard.serves_source");
    expect(PROBE).toContain('EVID = GAME / "data" / "evidence" / "mb78-2026-12-20"');
    expect(PROBE).toContain('URL = os.environ.get("PW_URL", "http://localhost:4252/")');
    expect(PROBE).toContain("SEED_NOW_MS = 1766000000000");
    expect(PROBE).toContain("mb78-probe.json");
    expect(PROBE).toContain("--mutate");
    expect(PROBE).not.toContain("--save-baseline");
  });

  it("工序四格两套壳：桌面/平板/横屏是原 span（非触控目标），手机竖屏才显示 button.cstep", () => {
    expect(HUD).toContain('${COOK_STAGES.map((n, i) => `<span data-cook-lbl="${i}">${n}</span>`).join("")}');
    expect(HUD).toContain('cookLbls: COOK_STAGES.map((_, i) => q(`[data-cook-lbl="${i}"]`)),');
    expect(HUD).toContain('const lbl = el.cookLbls[i];\n      if (lbl) lbl.className = st === "idle" ? "" : st;');
    // 基础样式：老 span 规则原样恢复；.cstep 默认隐藏（只有 ≤520 竖屏块里 display:block）
    expect(CSS).toContain(".cookstage span {");
    expect(CSS).toContain(".cookstage span.on {");
    expect(CSS).toContain(".cookstage span.done {");
    expect(CSS).toMatch(/\.cookstage \.cstep \{[^}]*display: none;/);
    expect(CSS).toContain("html.prefs-lean .cookstage span.on,");
    expect(MB78).toContain('html[data-stage="portrait"] #cook .cookstage .cstep {\n    display: block;');
    expect(MB78).toContain('html[data-stage="portrait"] #cook .cookstage > span { display: none; }');
  });

  it("探针判据齐全：a–k 与树/sim/报错，桌面基线取 HEAD 的 mb74 证据", () => {
    for (const row of [
      "a_single_op_card", "b_steps_buttons", "c_detail_open", "c_detail_close",
      "d_right_summary", "d_right_open", "d_right_close", "e_tray_one_row",
      "f_canvas_budget", "g_counts", "h_no_overlap", "i_desktop_same", "j_focus_aria",
      "z_tree_assert", "s_sim_untouched", "z_no_pageerror",
    ]) {
      expect(PROBE).toContain(row);
    }
    expect(PROBE).toContain("DESKTOP_BASE");
    expect(PROBE).toContain("1440x900");
    expect(PROBE).toContain("768x1024");
  });
});
