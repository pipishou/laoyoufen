/*
  批 MB58′（P1217 / P1228 / P1229 / P1230 / P1231 / P1232）· 未读浮层收口二。

  Node 环境（无 jsdom）：
    ① 文案 helper 用纯函数直接喂数字；
    ② 接线/结构/层序用源码断言（先剥注释再比，避免注释里的旧写法误伤）。
*/
import { describe, expect, it } from "vitest";
import { readFileSync } from "node:fs";
import { unreadCoveredText, unreadCountLabel, unreadLiveText, unreadMarkText } from "../src/ui/toast-clock";

const GAME = new URL("..", import.meta.url);
const read = (rel: string): string => readFileSync(new URL(rel, GAME), "utf8").replace(/\r\n/g, "\n");

const stripComments = (src: string): string =>
  src.replace(/\/\*[\s\S]*?\*\//g, "").replace(/(^|[^:])\/\/[^\n]*/g, "$1");

const HUD_TS = stripComments(read("src/ui/hud.ts"));
const HUD_CSS = read("src/ui/hud.css");
const CSS_CODE = stripComments(HUD_CSS);
const CLOCK_TS = stripComments(read("src/ui/toast-clock.ts"));

function cssBlock(src: string, selector: string): string {
  const re = new RegExp(selector.replace(/[.*+?^${}()|[\]\\]/g, "\\$&") + "\\s*\\{");
  const m = re.exec(src);
  expect(m, `找不到 ${selector}`).not.toBeNull();
  const start = m!.index;
  const end = src.indexOf("}", start);
  return src.slice(start, end + 1);
}

describe("P1217 · 被顶掉的未读要明说（不再静默变小）", () => {
  it("unreadMarkText：没有覆盖时只念条数（与 MB57 的 endswith(str(n)) 兼容）", () => {
    expect(unreadMarkText(3)).toBe("新消息 3");
    expect(unreadMarkText(1, 0)).toBe("新消息 1");
    expect(unreadMarkText(2, -1)).toBe("新消息 2");
  });

  it("unreadMarkText：有覆盖时把「还有 N 条被覆盖」跟在后面；0 / 脏数给空串", () => {
    expect(unreadMarkText(3, 1)).toBe("新消息 3 · 还有 1 条被覆盖");
    expect(unreadMarkText(2, 2)).toBe("新消息 2 · 还有 2 条被覆盖");
    expect(unreadMarkText(0, 1)).toBe("");
    expect(unreadMarkText(Number.NaN, 1)).toBe("");
  });

  it("unreadCoveredText：0 / 脏数给空串；有覆盖给一句说明", () => {
    expect(unreadCoveredText(0)).toBe("");
    expect(unreadCoveredText(-2)).toBe("");
    expect(unreadCoveredText(Number.NaN)).toBe("");
    expect(unreadCoveredText(1)).toBe("还有 1 条被覆盖（只保留最近 3 条）");
  });

  it("aria-live：covered=0 仍是旧读法；covered>0 加念「还有 N 条被覆盖」", () => {
    expect(unreadLiveText(3)).toBe("新消息 3 条");
    expect(unreadCountLabel(3)).toBe("新消息 3 条，点开看");
    expect(unreadLiveText(3, -1)).toBe("新消息 3 条");
    expect(unreadCountLabel(3, Number.NaN)).toBe("新消息 3 条，点开看");
    expect(unreadLiveText(3, 1)).toBe("新消息 3 条，还有 1 条被覆盖");
    expect(unreadCountLabel(3, 1)).toBe("新消息 3 条，还有 1 条被覆盖，点开看");
    expect(HUD_TS).toContain("const live = unreadCovered > 0 ? unreadLiveText(n, unreadCovered) : unreadLiveText(n);");
    expect(HUD_TS).toContain("unreadBtn.setAttribute(\"aria-label\", unreadCountLabel(n, unreadCovered));");
  });

  it("showToast 顶掉最旧一条时：它要是未读就记一笔 unreadCovered", () => {
    expect(HUD_TS).toContain("let unreadCovered = 0;");
    expect(HUD_TS).toContain("const rec = liveToasts.find((t) => t.node === oldest);");
    expect(HUD_TS).toContain("if (rec?.unread) unreadCovered += 1;");
    expect(HUD_TS).toContain("unreadBtn.textContent = unreadMarkText(n, unreadCovered);");
    expect(HUD_TS).toContain("unreadViewCovered.textContent = coveredText;");
    expect(HUD_TS).toContain("unreadViewCovered.hidden = coveredText === \"\";");
    // 清未读的路径（关闭键 / 无弹窗 / 浮层空）都要把计数归零
    expect(HUD_TS.split("unreadCovered = 0;").length - 1).toBeGreaterThanOrEqual(4);
  });
});

describe("P1228 · 浮层开着时新来的未读实时进列表", () => {
  it("渲染抽成 renderUnreadRows，点标记与 syncUnreadMark 共用", () => {
    expect(HUD_TS).toContain("const renderUnreadRows = (texts: string[], covered: number, sources: LiveToast[] = []): void => {");
    expect(HUD_TS).toContain("renderUnreadRows(unreadNewestFirst(texts), unreadCovered, unreadNewestFirst(list));");
  });

  it("syncUnreadMark 在 unreadViewOpen 时按签名重渲染（只变才重画，不打断展开）", () => {
    expect(HUD_TS).toContain("if (unreadViewOpen) {");
    expect(HUD_TS).toContain("const sig = unreadSigOf(texts, unreadCovered);");
    expect(HUD_TS).toContain("unreadViewSig = unreadSigOf(texts, unreadCovered);");
    expect(HUD_TS).toContain("if (sig !== unreadViewSig) {");
    expect(HUD_TS).toContain("renderUnreadRows(unreadNewestFirst(texts), unreadCovered, unreadNewestFirst(items));");
  });
});

describe("P1229 · 浮层是模态 dialog + 焦点圈定", () => {
  it("role=dialog、aria-modal=true、aria-label 保留", () => {
    expect(HUD_TS).toContain('unreadView.setAttribute("role", "dialog")');
    expect(HUD_TS).toContain('unreadView.setAttribute("aria-modal", "true")');
    expect(HUD_TS).toContain('unreadView.setAttribute("aria-label", "未读消息")');
  });

  it("浮层内 Tab / Shift+Tab 打环（查可聚焦元素、preventDefault、首尾回绕）", () => {
    const i = HUD_TS.indexOf('unreadView.addEventListener("keydown"');
    expect(i).toBeGreaterThan(0);
    const block = HUD_TS.slice(i, HUD_TS.indexOf("});", i));
    expect(block).toContain('e.key !== "Tab"');
    expect(block).toContain('unreadView.querySelectorAll<HTMLElement>(');
    expect(block).toContain("e.shiftKey");
    expect(block).toContain("e.preventDefault();");
    expect(block).toContain("next.focus();");
  });

  it("关闭（「全部知道了」）焦点回弹窗关闭钮；Esc 焦点回标记（MB57 语义保留）", () => {
    const close = HUD_TS.slice(
      HUD_TS.indexOf('unreadViewClose.addEventListener("click"'),
      HUD_TS.indexOf("});", HUD_TS.indexOf('unreadViewClose.addEventListener("click"')),
    );
    expect(close).toContain('root.querySelector<HTMLElement>(".modal:not([hidden]) [data-mclose]")');
    expect(close).toContain(".focus()");
    expect(HUD_TS).toContain("unreadBtn.focus();");
  });
});

describe("P1230 · 375 触屏上长文可展开读全文", () => {
  it("条目是带 aria-expanded 的按钮；点一下切换展开/收起", () => {
    expect(HUD_TS).toContain('const row = document.createElement("button");');
    expect(HUD_TS).toContain('row.setAttribute("aria-expanded", "false");');
    expect(HUD_TS).toContain('unreadViewList.addEventListener("click"');
    expect(HUD_TS).toContain('item.setAttribute("aria-expanded", expanded ? "false" : "true");');
  });

  it("默认仍一行省略号（MB57 的 vp_*_view_longtext 判据不动）", () => {
    const item = cssBlock(CSS_CODE, ".toastunreadview .tuvitem");
    expect(item).toContain("white-space: nowrap;");
    expect(item).toContain("overflow: hidden;");
    expect(item).toContain("text-overflow: ellipsis;");
    expect(item).toContain("max-width: 100%;");
  });

  it("展开态解除省略：多行换行、全文可见；浮层能滚不越屏", () => {
    const expanded = cssBlock(CSS_CODE, '.toastunreadview .tuvitem[aria-expanded="true"]');
    expect(expanded).toContain("white-space: normal;");
    expect(expanded).toContain("overflow: visible;");
    expect(expanded).toContain("text-overflow: clip;");
    const view = cssBlock(CSS_CODE, ".toastunreadview");
    expect(view).toContain("max-height: calc(100% - 20px);");
    expect(view).toContain("overflow-y: auto;");
  });

  it("被覆盖说明有样式、hidden 时不占位", () => {
    const cov = cssBlock(CSS_CODE, ".toastunreadview .tuvcovered");
    expect(cov).toContain("overflow-wrap: anywhere;");
    expect(CSS_CODE).toContain(".toastunreadview .tuvcovered[hidden] { display: none; }");
  });
});

describe("P1231 · 层级走 --z-* token，数值不变", () => {
  const tokens: Record<string, number> = {};
  for (const m of CSS_CODE.matchAll(/(--z-[a-z0-9-]+):\s*(-?\d+)\s*;/g)) tokens[m[1]!] = Number(m[2]);

  it(":root 里定义了一套 token，数值与旧值逐个一致", () => {
    expect(tokens["--z-modal"]).toBe(50);
    expect(tokens["--z-settle"]).toBe(60);
    expect(tokens["--z-dayreport-base"]).toBe(70);
    expect(tokens["--z-toast"]).toBe(80);
    expect(tokens["--z-event"]).toBe(82);
    expect(tokens["--z-dayreport"]).toBe(90);
    expect(tokens["--z-prefs"]).toBe(96);
    expect(tokens["--z-unread"]).toBe(97);
    expect(tokens["--z-badnotice"]).toBe(11000);
  });

  it("滚动物（modal/event/toast/dayreport/settlebar/prefmodal/badnotice/unread）全走 var(--z-*)", () => {
    const pairs: Array<[string, string]> = [
      [".modal", "--z-modal"],
      [".eventmodal", "--z-event"],
      ["#toasts", "--z-toast"],
      [".dayreport", "--z-dayreport-base"],
      [".settlebar", "--z-settle"],
      [".modal.dayreport", "--z-dayreport"],
      [".modal.prefmodal", "--z-prefs"],
      [".badnotice", "--z-badnotice"],
      [".toastunread", "--z-unread"],
      [".toastunreadview", "--z-unread"],
    ];
    for (const [sel, tok] of pairs) {
      const block = cssBlock(CSS_CODE, sel);
      expect(block, `${sel} 的 z-index 应走 ${tok}`).toMatch(new RegExp(`z-index:\\s*var\\(${tok}\\)`));
    }
  });

  it("层序梯子不变：引导 72 < toast 80 < 事件 82 < 打烊单 90 < 设置 96 < 未读 97", () => {
    expect(tokens["--z-guide"]).toBe(72);
    expect(tokens["--z-toast"]!).toBeLessThan(tokens["--z-event"]!);
    expect(tokens["--z-event"]!).toBeLessThan(tokens["--z-dayreport"]!);
    expect(tokens["--z-dayreport"]!).toBeLessThan(tokens["--z-prefs"]!);
    expect(tokens["--z-prefs"]!).toBeLessThan(tokens["--z-unread"]!);
  });
});

describe("P1232 · Esc capture 监听按需挂/解绑", () => {
  it("用同一 handler 的 add / remove 成对（capture=true）", () => {
    expect(HUD_TS).toContain("const bindUnreadEsc = (): void => {");
    expect(HUD_TS).toContain("const unbindUnreadEsc = (): void => {");
    expect(HUD_TS).toContain('window.addEventListener("keydown", onUnreadEsc, true);');
    expect(HUD_TS).toContain('window.removeEventListener("keydown", onUnreadEsc, true);');
    expect(HUD_TS).toContain("function onUnreadEsc(e: KeyboardEvent): void {");
  });

  it("不再有常驻的匿名 capture 监听（旧写法已删）", () => {
    expect(HUD_TS).not.toMatch(/window\.addEventListener\(\s*"keydown",\s*\(e\)\s*=>\s*\{[\s\S]{0,400}unreadView\.hidden/);
  });

  it("开浮层时绑、Esc / 关闭 / 无弹窗 / 浮层空 都解绑", () => {
    const click = HUD_TS.slice(
      HUD_TS.indexOf('unreadBtn.addEventListener("click"'),
      HUD_TS.indexOf("});", HUD_TS.indexOf('unreadBtn.addEventListener("click"')),
    );
    expect(click).toContain("bindUnreadEsc();");
    expect(HUD_TS.split("unbindUnreadEsc();").length - 1).toBeGreaterThanOrEqual(4);
  });
});

describe("MB52′ 隐藏规则与 MB53′ 计时语义未动", () => {
  it("两条 #toasts display:none 规则字面仍在；toastclock 仍是纯函数", () => {
    expect(HUD_CSS).toContain(".dayreport:not([hidden]) ~ #toasts{display:none}");
    expect(HUD_CSS).toContain("html:has(.modal:not([hidden])) #toasts{display:none}");
    expect(CLOCK_TS).not.toContain("window.");
    expect(CLOCK_TS).not.toContain("document.");
  });
});
