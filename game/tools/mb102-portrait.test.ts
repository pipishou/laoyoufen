// MB102′ · classic V5 手机竖屏补皮（P1433 竖屏档）静态守门测试。
// CSS 本体：src/ui/classic-v5-portrait.css（由 W0 在 index.html 里落后一行 <link>）。
// 四例：①规则只在 classic V5 portrait ≤640 范围、不碰 #stage；②无 display:none / visibility:hidden / overflow:hidden / z-index / transform 等会藏控件或改舞台的属性，
//      新增布局属性只用于竖屏触控收口（图例换行 / summary 44px / 换一局靠右 / 按钮 44px）；
//      ③关键可见修复选择器（现炒四拍、浇头 chip、页签行七枚收纳、营业牌字色、引导键）都在且带上了 V5 色板与字号地板；
//      ④MB102′ 审计四缺口（P1 四维图例换行、P2 手册 summary ≥44px、P3 换一局同字号靠右、P4 .lbtns 按钮 min-width≥44px）。
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";

const CSS = readFileSync(fileURLToPath(new URL("../src/ui/classic-v5-portrait.css", import.meta.url)), "utf8");
const NO_COMMENT = CSS.replace(/\/\*[\s\S]*?\*\//g, "");

/** 极简 CSS 扫描：只认 @media 块 + 一层规则（本文件刻意不用嵌套/at 规则），返回 [selector, body]。 */
function parseRules(text: string): { media: string[]; rules: Array<{ sel: string; body: string; media: string }>; topLevelRules: string[] } {
  const media: string[] = [];
  const rules: Array<{ sel: string; body: string; media: string }> = [];
  const topLevelRules: string[] = [];
  let i = 0;
  let depth = 0;
  let curMedia = "";
  let buf = "";
  while (i < text.length) {
    const ch = text[i];
    if (ch === "{") {
      const head = buf.trim();
      buf = "";
      depth++;
      if (depth === 1) {
        if (head.startsWith("@media")) {
          curMedia = head;
          media.push(head);
        } else {
          topLevelRules.push(head);
          curMedia = "";
        }
      } else if (depth === 2) {
        const end = text.indexOf("}", i);
        rules.push({ sel: head, body: text.slice(i + 1, end), media: curMedia });
        i = end;
        depth--;
      }
      i++;
      continue;
    }
    if (ch === "}") {
      depth--;
      buf = "";
      if (depth === 0) curMedia = "";
      i++;
      continue;
    }
    buf += ch;
    i++;
  }
  return { media, rules, topLevelRules };
}

const { media, rules, topLevelRules } = parseRules(NO_COMMENT);
const PORTRAIT = "@media (orientation: portrait) and (max-width: 640px)";
const SKIN = 'html[data-classic-skin="v5"]';
const selList = rules.flatMap((r) => r.sel.split(",").map((s) => s.trim()));
const find = (needle: string) => rules.find((r) => r.sel.replace(/\s+/g, " ").trim() === needle);

describe("MB102′ · classic V5 手机竖屏补皮（classic-v5-portrait.css）", () => {
  it("① 规则只在 classic V5 的竖屏 ≤640 范围：全文件唯一 @media 就是 (orientation: portrait) and (max-width: 640px)，每条选择器都挂 html[data-classic-skin=\"v5\"]，且不碰 #stage", () => {
    expect(topLevelRules).toEqual([]);
    expect(media).toEqual([PORTRAIT]);
    expect(rules.length).toBeGreaterThanOrEqual(8);
    for (const r of rules) {
      expect(r.media).toBe(PORTRAIT);
      for (const s of r.sel.split(",").map((x) => x.trim())) {
        expect(s.startsWith(SKIN)).toBe(true);
      }
    }
    // 不选 #stage / #hud 本体 / html / body，也不出现 640 以外的断点
    for (const s of selList) {
      expect(s).not.toMatch(/#stage\b/);
      expect(s).not.toMatch(/(^|[\s>+~])(html|body)(\s|$|[,>+~])/);
    }
    expect(NO_COMMENT).not.toMatch(/@media[^{]*min-width/);
    expect(NO_COMMENT).not.toMatch(/@media[^{]*orientation:\s*landscape/);
    expect(NO_COMMENT).not.toMatch(/@import\b/);
  });

  it("② 只改皮肤与竖屏布局属性：不隐藏任何控件（无 display:none / visibility:hidden / overflow:hidden）、不改层级与 transform、不改 #stage 尺寸；声明只落在白名单里", () => {
    // 含注释的全文也不许出现这些词（防「注释里说没干、正文干了」）
    expect(CSS).not.toMatch(/display\s*:\s*none/);
    expect(CSS).not.toMatch(/visibility\s*:/);
    expect(CSS).not.toMatch(/overflow\s*:\s*hidden/);
    expect(CSS).not.toMatch(/z-index\s*:/);
    expect(CSS).not.toMatch(/transform\s*:/);
    expect(CSS).not.toMatch(/#stage/);
    // 逐条声明只许落在白名单里（@media 条件里的 max-width 是媒体特征，不是声明，故不在此处过滤）
    const BANNED = new Set(["width", "height", "position", "inset", "grid", "visibility", "z-index", "transform", "opacity", "pointer-events"]);
    const ALLOWED = new Set([
      "background",
      "color",
      "border",
      "border-color",
      "box-shadow",
      "min-width",
      "min-height",
      "padding",
      "padding-left",
      "padding-right",
      "letter-spacing",
      "gap",
      "row-gap",
      "font-size",
      "font-family",
      "line-height",
      "display",
      "flex",
      "flex-wrap",
      "align-items",
      "white-space",
      "overflow",
      "text-overflow",
      "cursor",
    ]);
    for (const r of rules) {
      const decls = r.body.split(";").map((d) => d.trim()).filter(Boolean);
      expect(decls.length).toBeGreaterThan(0);
      for (const d of decls) {
        const prop = d.slice(0, d.indexOf(":")).trim();
        const val = d.slice(d.indexOf(":") + 1).trim();
        expect(BANNED.has(prop), `banned property "${prop}" in ${r.sel}`).toBe(false);
        expect(ALLOWED.has(prop), `unexpected property "${prop}" in ${r.sel}`).toBe(true);
        expect(d).not.toContain("!important");
        // display 只允许 flex（用于让 summary 文字垂直居中 + 触控地板），不许改成 none/block 之类藏控件或改写流
        if (prop === "display") expect(val, `display in ${r.sel}`).toBe("flex");
        // overflow 只允许 visible（放开图例文字裁切），不许 hidden 藏内容
        if (prop === "overflow") expect(val, `overflow in ${r.sel}`).toBe("visible");
      }
    }
  });

  it("③ 关键可见修复都在：现炒四拍待做/当前/已做三态换 V5 色板、浇头 chip 换墨框米白底、页签行七枚收起胖底并抬字号到 14px 屏幕地板、营业牌字色提亮、引导键 V5 化", () => {
    const cstep = find(`${SKIN} #hud > #cook .cookstage .cstep`);
    const cstepOn = find(`${SKIN} #hud > #cook .cookstage .cstep.on`);
    const cstepDone = find(`${SKIN} #hud > #cook .cookstage .cstep.done`);
    expect(cstep && cstepOn && cstepDone).toBeTruthy();
    // 待做=米白底墨字（对比 ≈15:1）；当前=铜鼓金；已做=青瓦绿底亮纸字
    expect(cstep!.body).toMatch(/background:\s*#fff3d2/);
    expect(cstep!.body).toMatch(/color:\s*#171820/);
    expect(cstep!.body).toMatch(/border:\s*2px solid #171820/);
    expect(cstepOn!.body).toMatch(/background:\s*#e8b24c/);
    expect(cstepDone!.body).toMatch(/background:\s*#3d7d50/);
    expect(cstepDone!.body).toMatch(/color:\s*#fff8e6/);

    const chip = find(`${SKIN} #hud > #tray .chips .chip`);
    expect(chip).toBeTruthy();
    expect(chip!.body).toMatch(/background:\s*#fff3d2/);
    expect(chip!.body).toMatch(/border-color:\s*#171820/);
    expect(chip!.body).toMatch(/box-shadow:\s*2px 2px 0 #352224/);
    const chipOn = find(`${SKIN} #hud > #tray .chips .chip.on`);
    expect(chipOn && /background:\s*#3d7d50/.test(chipOn.body)).toBe(true);

    const pill = find(`${SKIN} #topbar button.pill.live`);
    expect(pill).toBeTruthy();
    expect(pill!.body).toMatch(/color:\s*#fffdf2/);

    const goal = find(`${SKIN} #hud .guide-goal`);
    const cta = find(`${SKIN} #hud .guide-goal .gg-cta`);
    const xs = find(`${SKIN} #hud .guide-goal .gg-x,\n${SKIN} #hud .guide-goal .gg-skip`)
      ?? rules.find((r) => /\.gg-x/.test(r.sel) && /\.gg-skip/.test(r.sel));
    expect(goal && cta && xs).toBeTruthy();
    expect(cta!.body).toMatch(/background:\s*#9d2f31/);
    expect(xs!.body).toMatch(/background:\s*#fff3d2/);

    // 页签行：胖底（var(--tap-floor)*1.4，约 61.6px/枚 × 7 = 450px > 364px 可视 → 图鉴被切半、账本在屏外）
    // 收回到 44px 触控地板本身（7×44+6×2 = 320px ≤ 360），字号取 --t-tab 与 14px×stage-inv 的大者
    const mtabs = find(`${SKIN} #hud .modal .mtabs`);
    const mtabsBtn = find(`${SKIN} #hud .modal .mtabs button`);
    expect(mtabs).toBeTruthy();
    expect(mtabsBtn).toBeTruthy();
    expect(mtabs!.body).toMatch(/gap:\s*2px/);
    expect(mtabsBtn!.body).toMatch(/min-width:\s*var\(--tap-floor\)/);
    expect(mtabsBtn!.body).toMatch(/font-size:\s*max\(var\(--t-tab\),\s*calc\(14px \* var\(--stage-inv, 1\)\)\)/);
    expect(mtabsBtn!.body).toMatch(/padding:\s*6px 5px 5px/);
  });

  it("④ MB102′ 四缺口收口：P1 四维图例换行不溢出、P2 手册 summary 44px 可展开、P3 换一局同字号靠右、P4 .lbtns 按钮 min-width≥44px", () => {
    // P1 图鉴「四维」：.trow2 允许换行，.twhat 独占一行并正常折行（不再 nowrap 撑破 modalbody）
    const trow2 = find(`${SKIN} #hud .modal .pane[data-pane="collection"] .trow2`);
    const twhat = find(`${SKIN} #hud .modal .pane[data-pane="collection"] .trow2 .twhat`);
    expect(trow2, "P1 .trow2 竖屏换行规则").toBeTruthy();
    expect(twhat, "P1 .twhat 竖屏折行规则").toBeTruthy();
    expect(trow2!.body).toMatch(/flex-wrap:\s*wrap/);
    expect(trow2!.body).toMatch(/align-items:\s*flex-start/);
    expect(twhat!.body).toMatch(/flex:\s*1 1 100%/);
    expect(twhat!.body).toMatch(/min-width:\s*0/);
    expect(twhat!.body).toMatch(/white-space:\s*normal/);
    expect(twhat!.body).toMatch(/overflow:\s*visible/);
    expect(twhat!.body).toMatch(/text-overflow:\s*clip/);

    // P2 图鉴「店里的手册」：17 个 details.mpage > summary 抬到 44px 触控地板，flex 垂直居中
    // （+1px 设计像素抵消 --stage-scale≈0.677 的缩放取整，保证屏幕实测 ≥44.0 而非 43.99）
    const sum = find(`${SKIN} #hud .modal .pane[data-pane="collection"] .mpage > summary`);
    expect(sum, "P2 mpage > summary 竖屏 44px 规则").toBeTruthy();
    expect(sum!.body).toMatch(/display:\s*flex/);
    expect(sum!.body).toMatch(/align-items:\s*center/);
    expect(sum!.body).toMatch(/min-height:\s*calc\(var\(--tap-floor\) \+ 1px\)/);

    // P3 店铺「换一局」：44×44 触控地板 + 与 .lbtns button 同一个 --t-0 字号；说明占剩余宽度、按钮靠右同一行
    const restart = find(`${SKIN} #hud .modal .pane[data-pane="shop"] .lrow > button[data-act="restart"]`);
    expect(restart, "P3 换一局按钮样式").toBeTruthy();
    expect(restart!.body).toMatch(/flex:\s*0 0 auto/);
    expect(restart!.body).toMatch(/min-width:\s*calc\(var\(--tap-floor\) \+ 1px\)/);
    expect(restart!.body).toMatch(/min-height:\s*calc\(var\(--tap-floor\) \+ 1px\)/);
    expect(restart!.body).toMatch(/font-size:\s*var\(--t-0\)/);
    expect(restart!.body).toMatch(/font-family:\s*inherit/);
    const restartRow = find(`${SKIN} #hud .modal .pane[data-pane="shop"] .lrow:has(> button[data-act="restart"])`);
    expect(restartRow, "P3 换一局所在行不换行").toBeTruthy();
    expect(restartRow!.body).toMatch(/flex-wrap:\s*nowrap/);
    const restartMeta = find(`${SKIN} #hud .modal .pane[data-pane="shop"] .lrow:has(> button[data-act="restart"]) > .lmeta`);
    expect(restartMeta, "P3 说明占据剩余宽度").toBeTruthy();
    expect(restartMeta!.body).toMatch(/flex:\s*1 1 0/);
    expect(restartMeta!.body).toMatch(/min-width:\s*0/);

    // P4 所有 .lbtns button（staff 雇佣 ×3、contest 比赛 ×24、shop 行内按钮）最小宽抬到 44px 触控地板
    const lbtnsBtn = find(`${SKIN} #hud .modal .pane .lbtns button`);
    expect(lbtnsBtn, "P4 .lbtns button min-width 规则").toBeTruthy();
    expect(lbtnsBtn!.body).toMatch(/min-width:\s*calc\(var\(--tap-floor\) \+ 1px\)/);
  });
});
