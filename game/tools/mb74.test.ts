/**
 * 批 MB74′（副窗1）· 手机主界面重做 · 源码契约单测。
 *
 * 这些钉的是「以后谁要把手机屏改回去/接到桌面/把数字文案弄丢」会静默失效的接线：
 * 屏幕竖屏限定、五段高度预算、notes 与详情/更多入口、精简句与完整 title、
 * 横滑浇头、底部单行六页签、以及探针的固定种子与两档消融。
 */
import { readFileSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";

const HERE = dirname(fileURLToPath(import.meta.url));
const ROOT = resolve(HERE, "../..");
const read = (rel: string): string => readFileSync(resolve(ROOT, rel), "utf8").replace(/\r\n/g, "\n");

const HUD = read("game/src/ui/hud.ts");
const WB = read("game/src/ui/classicWorkbench.ts");
const MOBILE = read("game/src/ui/mobile.css");
const PROBE = read("tools/gate/mb74_probe.py");
const TAIL = MOBILE.slice(MOBILE.indexOf("/* 批 MB74′（2026-12-19）"));

describe("MB74′ 手机主界面重做 · 源码契约", () => {
  it("P1324：竖屏五段按 592 基准分配并承接剩余高度，顶栏是三行网格", () => {
    expect(TAIL).toContain("--pd-top: calc(158px + (var(--pd-hud-h) - 592px) * 0.05);");
    expect(TAIL).toContain("--pd-cook: calc(118px + (var(--pd-hud-h) - 592px) * 0.12);");
    expect(TAIL).toContain("--pd-right: calc(132px + (var(--pd-hud-h) - 592px) * 0.60);");
    expect(TAIL).toContain("--pd-tray: calc(106px + (var(--pd-hud-h) - 592px) * 0.18);");
    expect(TAIL).toContain("--pd-bottom: calc(78px + (var(--pd-hud-h) - 592px) * 0.05);");
    expect(TAIL).toContain(
      'html[data-stage="portrait"] #topbar {\n  width: var(--stage-w);\n  height: var(--pd-top);\n  grid-template-columns: minmax(0, 0.96fr) minmax(0, 1.32fr) minmax(0, 0.96fr) minmax(0, 1fr) minmax(0, 0.7fr);',
    );
    expect(TAIL).not.toMatch(/\n#topbar\s*\{/);
  });

  it("P1325：营业胶囊/顶栏操作保 tap-floor，评价与今日客流有主值排版，常客喜好压成 2×2", () => {
    expect(TAIL).toContain(
      'html[data-stage="portrait"] #topbar .prefsbtn,\nhtml[data-stage="portrait"] #topbar .audio,\nhtml[data-stage="portrait"] #topbar .morebtn,\nhtml[data-stage="portrait"] #topbar .pill {\n  box-sizing: border-box;\n  min-height: var(--tap-floor);',
    );
    expect(TAIL).toContain('html[data-stage="portrait"] #topbar .pill {\n  padding: 2px 4px;\n  line-height: 1;\n  white-space: pre-line;');
    expect(TAIL).toContain('html[data-stage="portrait"] #topbar .stat:has([data-stars]) .v {');
    expect(TAIL).toContain('html[data-stage="portrait"] #topbar .stat:has([data-today]) .v {');
    expect(TAIL).toContain('html[data-stage="portrait"] #topbar .stat[data-regs-stat] {');
    expect(TAIL).toContain("grid-template-columns: auto auto;");
    // 只换排版，不改 pillText.ts 的两行输出（mb4 探针钉死），也不删原句中的今日动作。
    // MB109′（P1432）：今日动作计数迁到只读 VM left.hot.tooltip，HUD 取 tooltip 不再自己拼串。
    expect(WB).toContain("今日动作 ${actsUsed}/3");
    expect(HUD).toContain("el.frenzytxt.title = hotVm.tooltip;");
  });

  it("P1326：现炒/味道并排在同一行，味道默认只留主值；「详情」入口 44px 且展开才显示四维/行情", () => {
    expect(TAIL).toContain('html[data-stage="portrait"] #cook,\nhtml[data-stage="portrait"] #float {\n  top: var(--pd-y-cook);\n  height: var(--pd-cook);');
    expect(TAIL).toContain('html[data-stage="portrait"] #cook {\n  left: 8px;\n  width: 218px;');
    expect(TAIL).toContain('html[data-stage="portrait"] #float {\n  left: 230px;\n  width: 338px;');
    expect(TAIL).toContain('html[data-stage="portrait"] #float .tierrow,\nhtml[data-stage="portrait"] #float .mktrow {\n  display: none;');
    expect(TAIL).toContain('html[data-stage="portrait"] #float .dishmore {');
    expect(TAIL).toContain("min-width: var(--tap-floor);\n  min-height: var(--tap-floor);");
    expect(TAIL).toContain('html[data-stage="portrait"] #float.dish-open .tierrow,\nhtml[data-stage="portrait"] #float.dish-open .trow');
    expect(TAIL).toContain('html[data-stage="portrait"] #float.dish-open .mktrow {');
    expect(TAIL).toContain('html[data-stage="portrait"] #hud:has(#float.dish-open) .guiderestore {\n  visibility: hidden;');
    expect(TAIL).not.toMatch(/font-size:\s*\d+(\.\d+)?px/);
  });

  it("P1326：详情按钮在模板里、点击切换 dish-open/aria/文案；DOM 与数值原样保留", () => {
    expect(HUD).toContain('<button type="button" class="dishmore" data-dish-more aria-expanded="false" title="展开味道四维与今日行情">详情</button>');
    expect(HUD).toContain('floatCard: q<HTMLElement>("#float")');
    expect(HUD).toContain('dishMore: q<HTMLButtonElement>("[data-dish-more]")');
    // 批 MB78′（2026-12-20）：宿主跟着单操作卡走 —— 手机挂在 #cook，桌面/平板仍挂 #float。
    expect(HUD).toContain('const host = isPhoneHud() ? el.cookCard : el.floatCard;');
    expect(HUD).toContain('const open = host.classList.toggle("dish-open");');
    expect(HUD).toContain('el.dishMore.setAttribute("aria-expanded", String(open));');
    expect(HUD).toContain('el.dishMore.textContent = open ? "收起" : "详情";');
    expect(HUD).toContain('<div class="tierrow" data-tiers></div>');
    expect(HUD).toContain('<div class="mktrow" data-market></div>');
  });

  it("P1326：候餐区活动时让出卷首标题并横滑顾客；空态/在座由 data-has-cust 与 data-live 驱动，非竖屏不隐藏", () => {
    expect(HUD).toContain('rightCard: q<HTMLElement>("#right")');
    expect(HUD).toContain('el.rightCard.dataset.live = fzOpenPhase ? "1" : "0";');
    expect(HUD).toContain('el.custlist.toggleAttribute("data-has-cust", wb.right.hasCustomers);');
    expect(TAIL).toContain('html[data-stage="portrait"] #right[data-live="1"] .ttl {\n  display: none;');
    expect(TAIL).toContain('html[data-stage="portrait"] #right[data-live="1"] .custlist:not([data-has-cust]) {\n  display: none;');
    expect(TAIL).toContain('html[data-stage="portrait"] #right .custlist {');
    expect(TAIL).toContain("flex-wrap: nowrap;");
    expect(TAIL).toContain('html[data-stage="portrait"] #right .frenzy .fzbtn {');
    expect(TAIL).toContain('html[data-stage="portrait"] #right[data-live="1"] .frenzy {\n  min-height: var(--tap-floor);');
    expect(TAIL).toContain('html[data-stage="portrait"] #right .caprow {\n  display: none;');
  });

  it("P1325/1326：热卖与成本句子在竖屏才换短读法，完整句留在 title，且「今日动作」源句不丢", () => {
    // MB109′（P1432）：full 文案改由 VM left.hot.tooltip 提供（同源两分支：热卖中 / 今日动作）。
    expect(HUD).toContain("el.frenzytxt.title = hotVm.tooltip;");
    expect(HUD).toContain('const fzPortrait = typeof document !== "undefined" && document.documentElement.dataset.stage === "portrait";');
    expect(HUD).toContain("el.frenzytxt.textContent = fzPortrait ? hotVm.statusLabel : hotVm.tooltip;");
    // MB108′（P1432）：今日牌卡片数值改由只读 VM（wb.left.dish）提供，同源表达式同步更新。
    expect(HUD).toContain("el.subs.title = `汤 ${dishVm.soup} · 粉 ${dishVm.noodle} · 魅 ${dishVm.charm} · 门店 ${dishVm.storeScore}`;");
    expect(HUD).toContain("el.subs.textContent = `汤${dishVm.soup} 粉${dishVm.noodle} 魅${dishVm.charm} 店${dishVm.storeScore}`;");
    expect(HUD).toContain("el.econ.textContent = `售价${dishVm.price} 成本${dishVm.cost.toFixed(1)} 毛利${dishVm.margin.toFixed(1)}`;");
    expect(HUD).toContain("el.cooknow.title = fzPortrait ? cookSentence : \"\";");
    // 批 MB78′（2026-12-20）：手机单操作卡预算 ≤44px 一行，短读再收成「等客 · 约X分/碗」；完整句仍由 title 保留。
    expect(HUD).toContain("? `等客 · 约${stoveVm.bowlMinutesText}分/碗`");
    expect(HUD).not.toContain("data-stage === \"portrait\" ? `等客");
  });

  it("P1327：浇头条单行且提示可横滑，21 枚料名保持 44px 地板并横向滚动", () => {
    expect(TAIL).toContain('html[data-stage="portrait"] #tray .trayttl::after {\n  content: "左右滑 →";');
    expect(TAIL).toContain('html[data-stage="portrait"] #tray .chips {\n  flex-wrap: nowrap;');
    expect(TAIL).toContain("overflow-x: auto;\n  overflow-y: hidden;\n  scrollbar-width: none;");
    expect(TAIL).toContain('html[data-stage="portrait"] #tray .chips .chip {');
    expect(TAIL).toContain("flex: 0 0 auto;\n  display: inline-flex;\n  align-items: center;\n  justify-content: center;\n  gap: 2px;\n  box-sizing: border-box;\n  min-width: var(--tap-floor);\n  min-height: var(--tap-floor);");
    // 批 MB78′（2026-12-20）：浇头一行 —— 手机只留「浇头 n/m」；长句进 .trayttl-long（桌面仍见）。
    expect(HUD).toContain('<div class="trayttl"><span class="trayttl-lead">浇头</span><span class="trayttl-long"> · 点一下加进这碗 </span><span data-topcount>0/35</span></div>');
  });

  it("P1327：底栏默认一行六页签+更多；点开后倍速/存续原位出现，aria/文案与面板状态同步", () => {
    expect(HUD).toContain('<button type="button" class="dockmore" data-dock-more aria-expanded="false" title="更多：倍速与存档">更多</button>');
    expect(HUD).toContain('bottombar: q<HTMLElement>("#bottombar")');
    expect(HUD).toContain('dockMore: q<HTMLButtonElement>("[data-dock-more]")');
    expect(HUD).toContain('const setDockMore = (open: boolean): void => {');
    expect(HUD).toContain('el.bottombar.setAttribute("data-more", open ? "1" : "0");');
    expect(HUD).toContain('el.dockMore.setAttribute("aria-expanded", String(open));');
    expect(HUD).toContain('el.dockMore.textContent = open ? "收起" : "更多";');
    expect(HUD).toContain('setDockMore(el.bottombar.getAttribute("data-more") !== "1");');
    expect(TAIL).toContain("grid-template-columns: repeat(7, minmax(0, 1fr));");
    expect(TAIL).toContain('html[data-stage="portrait"] #bottombar .speedbox,\nhtml[data-stage="portrait"] #bottombar .status {\n  display: none;');
    expect(TAIL).toContain('html[data-stage="portrait"] #bottombar[data-more="1"] .speedbox {\n  display: flex;');
    expect(TAIL).toContain('html[data-stage="portrait"] #bottombar[data-more="1"] .status {\n  display: flex;');
    expect(TAIL).toContain('html[data-stage="portrait"] #bottombar[data-more="1"] .btn {\n  display: none;');
    expect(TAIL).toContain("min-width: var(--tap-floor);\n  min-height: var(--tap-floor);\n  height: var(--tap-floor);");
  });

  it("飘字/恢复键挪到店景区，且非竖屏两个新入口 display:none（桌面不增布局）", () => {
    expect(MOBILE).toContain("#float .dishmore,\n#bottombar .dockmore {\n  display: none;\n}");
    expect(TAIL).toContain('html[data-stage="portrait"] #toasts {');
    expect(TAIL).toContain("top: calc(var(--pd-y-game) + 8px);");
    expect(TAIL).toContain('html[data-stage="portrait"] .guiderestore {');
    expect(TAIL).toContain("top: calc(var(--pd-y-game) + var(--pd-canvas-h) - var(--tap-floor) - 8px);");
    expect(TAIL).toContain("min-width: var(--tap-floor);\n  min-height: var(--tap-floor);");
    // MB64 的两条兜底不能弄丢。
    expect(MOBILE).toContain("-webkit-text-size-adjust: 100%;");
    expect(MOBILE).toContain("min-height: var(--tap-floor, max(44px, var(--tap-min, 44px)));");
  });

  it("探针：固定建店种子读桌面基线、先收再跳引导量 restore/prep、两档消融落批内证据", () => {
    expect(PROBE).toContain("SEED_NOW_MS = 1766000000000");
    expect(PROBE).toContain("ctx.add_init_script(SEED_INIT)");
    expect(PROBE).toContain("DESKTOP_EXPECT = {");
    expect(PROBE).toContain('"1440x900": {');
    expect(PROBE).toContain('"768x1024": {');
    expect(PROBE).toContain('res["restore_state"] = pg.evaluate(MEASURE, allow)');
    expect(PROBE).toContain('js_click(pg, "[data-guide-skip]")');
    expect(PROBE).toContain('ap.add_argument("--mutate", choices=["clip", "restore"], default=None)');
    expect(PROBE).toContain('(EVID / "mutate-red-clip.txt").write_text(');
    expect(PROBE).toContain('(EVID / "mutate-red-restore.txt").write_text(');
  });
});
