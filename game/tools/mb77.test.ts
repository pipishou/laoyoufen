/**
 * 批 MB77′（副窗1）· HUD 瘦身 · 源码契约单测。
 *
 * 钉住手机首屏的信息分级与交互闭环；桌面/平板布局、sim 数值不在本批重写范围。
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
const MOBILE = read("game/src/ui/mobile.css");
const PROBE = read("tools/gate/mb77_probe.py");
const MB77 = MOBILE.slice(MOBILE.indexOf("/* 批 MB77′（解 P1344–P1348）"));

describe("MB77′ HUD 瘦身 · 源码契约", () => {
  it("P1344：手机顶栏两行 56px，只留现金与评价，四类次级统计收起", () => {
    expect(MB77).toContain("@media (max-width: 520px) {");
    expect(MB77).toContain("--pd-top: calc(56px * var(--stage-inv, 1));");
    expect(MB77).toContain('grid-template-areas: "logo date" "cash rating";');
    expect(MB77).toContain('html[data-stage="portrait"] #topbar > .stat,\n  html[data-stage="portrait"] #topbar .regsjump,');
    expect(MB77).toContain("display: none !important;");
    expect(MB77).toContain('html[data-stage="portrait"] #topbar > .stat:has([data-stars]) {');
    expect(MB77).toContain('html[data-stage="portrait"] #topbar > .stat:has([data-cash]) {');
    expect(MB77).not.toMatch(/font-size:\s*\d+(\.\d+)?px/);
  });

  it("P1344/P1345：数据入口与 dialog 有可访问名；同一张卡装五行统计，不另造镜像 hook", () => {
    expect(HUD).toContain('data-hud-data aria-label="打开数据面板" aria-controls="datahud" aria-expanded="false"');
    expect(HUD).toContain('<div id="datahud" class="card" role="dialog" aria-labelledby="datahudtitle" hidden>');
    for (const hook of ["today", "cap", "regs", "likes", "staffn", "frenzy"]) {
      expect(HUD).toContain(`data-data-${hook}`);
    }
    expect(HUD).toContain("今日客流</span>");
    expect(HUD).toContain("热卖槽</span>");
    expect(HUD).toContain('<div class="dataacts" data-data-actions></div>');
    expect(HUD).toContain('data-data-close aria-label="关闭数据面板"');
  });

  it("P1344：同一枚 [data-openpill] 两态换位；设置/音乐/热潮搬进数据卡，非手机搬回原节点", () => {
    expect(HUD).toContain("const isPhoneHud = (): boolean =>");
    expect(HUD).toContain('window.matchMedia("(max-width: 520px)").matches');
    expect(HUD).toContain("const actions: HTMLButtonElement[] = [el.prefsbtn, el.audio, el.morebtn];");
    expect(HUD).toContain("if (btn.parentElement !== el.dataActions) el.dataActions.appendChild(btn);");
    expect(HUD).toContain('if (el.openpill.classList.contains("prep")) {');
    expect(HUD).toContain("if (el.openpill.parentElement !== root) root.insertBefore(el.openpill, el.dataHud);");
    expect(HUD).toContain("el.topbar.insertBefore(el.openpill, el.dataBtn);");
    expect(HUD).toContain("window.addEventListener(\"resize\", syncMobileChrome);");
  });

  it("P1345：五行值写回同一张卡，热卖槽带百分号，喜好带分母，顶栏入口更新 aria", () => {
    // MB106′ P1432·S2：datahud 的客流/容量/员工改从 classicWorkbench().topbar.stats 取，
    // 与顶栏同源（数值与旧 s.* 逐字一致，mb106-workbench-s2 有等价断言）。
    expect(HUD).toContain("el.dataToday.textContent = String(tbStats.todayCustomers);");
    expect(HUD).toContain("el.dataCap.textContent = `/${tbStats.capacity}`;");
    expect(HUD).toContain("el.dataRegs.textContent = String(regsN);");
    expect(HUD).toContain("el.dataLikes.textContent = likesTxt;");
    expect(HUD).toContain("el.dataStaffn.textContent = String(tbStats.staffCount);");
    // MB108′（P1432）：数据面板热卖槽改吃 classicWorkbench 只读 VM 的 gaugeText。
    expect(HUD).toContain("el.dataFrenzy.textContent = hotVm.gaugeText;");
    expect(HUD).toContain('el.dataBtn.setAttribute("aria-expanded", "true");');
    expect(HUD).toContain('el.dataBtn.setAttribute("aria-expanded", "false");');
  });

  it("P1345：打开聚焦关闭钮，× 与 Esc 回焦数据入口；页签冲突由真实点击路径收起数据卡", () => {
    expect(HUD).toContain("function closeDataHud(restoreFocus = true): void {");
    expect(HUD).toContain("if (restoreFocus) el.dataBtn.focus();");
    expect(HUD).toContain("el.dataClose.focus();");
    expect(HUD).toContain("el.dataClose.addEventListener(\"click\", () => closeDataHud(true));");
    expect(HUD).toContain('if (ev.key === "Escape") {');
    expect(HUD).toContain('window.addEventListener("keydown", (ev) => {');
    expect(HUD).toContain("closeDataHud(false);");
  });

  it("P1348：可见时新飘字让旧的立即退场，同时保留隐藏期未读节点与计时泵", () => {
    expect(HUD).toContain("if (toastWrapShown()) {");
    expect(HUD).toContain("for (const old of liveToasts) old.node.remove();");
    expect(HUD).toContain("liveToasts.push({ node, left: TOAST_LIFETIME_MS });");
    expect(HUD).toContain("scheduleToastPump();");
    expect(HUD).toContain("t.unread === true && t.node.isConnected");
    expect(CSS).toContain("#toasts .toast:not(:last-child) {\n  display: none;\n}");
  });

  it("桌面/平板隔离：数据入口与卡片默认不显示，新手机规则封在 ≤520 媒体查询里", () => {
    expect(CSS).toContain("#topbar .databtn {\n  display: none;\n}\n#datahud {\n  display: none;\n}");
    const before = MB77.slice(0, MB77.indexOf("@media (max-width: 520px) {"));
    expect(before.trim().startsWith("/* 批 MB77")).toBe(true);
    const firstBrace = MB77.indexOf("{", MB77.indexOf("@media (max-width: 520px)"));
    expect(MB77.slice(firstBrace + 1)).toContain('html[data-stage="portrait"]');
    expect(MB77).not.toMatch(/^#(?:topbar|bottombar|hud)\s*\{/m);
  });

  it("探针接入看门狗、默认 4250、证据目录与固定建店种子，不存帧差基线", () => {
    expect(PROBE).toContain('probe_watchdog.arm("mb77")');
    expect(PROBE).toContain('EVID = GAME / "data" / "evidence" / "mb77-2026-12-20"');
    expect(PROBE).toContain('URL = os.environ.get("PW_URL", "http://localhost:4250/")');
    expect(PROBE).toContain("SEED_NOW_MS = 1766000000000");
    expect(PROBE).toContain('--mutate');
    expect(PROBE).toContain("mb77-probe.json");
    expect(PROBE).not.toContain("--save-baseline");
  });

  it("探针判据齐全：a–j 与树/sim/报错；桌面对照用 main 读数，不只比宽度", () => {
    for (const row of ["a_topbar_h", "b_stats_tucked", "c_openpill_row", "d_openpill_pill", "e_data_sheet", "f_toast_one", "g_counts", "h_no_overlap", "i_desktop_same", "j_focus_aria", "z_tree_assert", "s_sim_untouched", "h_no_pageerror"]) {
      expect(PROBE).toContain(row);
    }
    expect(PROBE).toContain("固定建店种子");
    expect(PROBE).toContain("before 360x800=63/20");
    expect(PROBE).toContain("DESKTOP_COMMON");
    expect(PROBE).toContain("DESKTOP_STATE");
  });

  it("两档消融：slim 停布局后 a/b/c 判据有红光，toast 同时停 JS 摘旧与 CSS 兜底才能红", () => {
    expect(PROBE).toContain('mutate_slim');
    expect(PROBE).toContain('mutate_toast');
    expect(PROBE).toContain("mb77-mutate-slim.txt");
    expect(PROBE).toContain("mb77-mutate-toast.txt");
    expect(PROBE).toContain("disable_visual_cap=True");
    expect(PROBE).toContain("#toasts .toast:not(:last-child){display:block!important}");
    expect(PROBE).toContain("return 1 if red else 0");
    expect(PROBE).toContain('return 0 if all(r["ok"] for r in ROWS) else 1');
  });
});
