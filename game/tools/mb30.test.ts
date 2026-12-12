/*
  批 MB30′ · W1（P1017 / P1018 / P1019）：窄横屏 401–480 这一带原来没档。

  改的是什么：`game/src/ui/hud.responsive.css` 末尾新增两条媒体查询 ——
    ① `@media (min-height: 401px) and (max-height: 480px)`：卡片宽度与矮屏档（hud.css 的
       `@media (max-height: 400px)`）同口径、头收一点、正文给 96 屏幕 px 保底；
    ② `@media (max-height: 480px)`：`.dttl` 单行省略（长标题不再吃正文）。
  这一组钉的是「不许被改坏」：
    A 组 · 这一档在、值对：存在且只一处；宽度口径与矮屏档一致；正文保底 ≥ 按钮 44 + 8；
    B 组 · 不许回落别人的口径：字号变量一个字都没动；`.daybtn` 44 地板不动；矮屏档原样；
    C 组 · 判别力与归属：探针里两条反事实在、量尺判据用的是 CSSOM 停媒体查询（不是拿 !important
       硬盖）；归属表认领了本批文件。
*/
import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";

/** 读源码（相对本文件解析，不吃进程 CWD） */
const src = (rel: string) => readFileSync(new URL(rel, import.meta.url), "utf8");

const respCss = src("../src/ui/hud.responsive.css");
const hudCss = src("../src/ui/hud.css");
const typeScale = src("../src/ui/type-scale.css");
const owners = src("../../tools/gate/OWNERS.md");
const probe = src("../../tools/gate/mb30_probe.py");
const mb28cProbe = src("../../tools/gate/mb28c_probe.py");

/** 取 `@media … {` 的整块（花括号配对） */
function mediaBlock(css: string, head: string, from = 0): string {
  const at = css.indexOf(head, from);
  if (at < 0) return "";
  const open = css.indexOf("{", at);
  if (open < 0) return "";
  let depth = 0;
  for (let i = open; i < css.length; i++) {
    if (css[i] === "{") depth += 1;
    else if (css[i] === "}") {
      depth -= 1;
      if (depth === 0) return css.slice(at, i + 1);
    }
  }
  return "";
}

const NARROW_HEAD = "@media (min-height: 401px) and (max-height: 480px)";
const ONE_LINE_HEAD = "@media (max-height: 480px)";
const narrow = mediaBlock(respCss, NARROW_HEAD);
const oneLine = mediaBlock(respCss, ONE_LINE_HEAD);
const shortBlock = mediaBlock(hudCss, "@media (max-height: 400px)");

describe("P1017 · 窄横屏 401–480 有档", () => {
  it("A1 这一档在 hud.responsive.css 里，且只写一处", () => {
    expect(narrow).not.toBe("");
    expect(respCss.split("min-height: 401px").length - 1).toBe(1);
  });

  it("A2 卡片宽度与矮屏档同口径（跨 400/401 这条缝不跳宽）", () => {
    const shortWidth = /\.daybox\s*\{[^}]*width:\s*min\(720px,\s*calc\(100%\s*-\s*16px\)\)/s.test(shortBlock);
    const narrowWidth = /\.daybox\s*\{[^}]*width:\s*min\(720px,\s*calc\(100%\s*-\s*16px\)\)/s.test(narrow);
    expect(shortWidth).toBe(true);
    expect(narrowWidth).toBe(true);
  });

  it("A3 正文保底 ≥ 按钮 44 + 缝 8 = 52 屏幕 px（写成 96，注释里写了依据）", () => {
    const m = narrow.match(/\.daybody\s*\{[^}]*min-height:\s*calc\((\d+)px\s*\/\s*var\(--stage-scale,\s*1\)\)/s);
    expect(m).not.toBeNull();
    const floor = Number(m![1]);
    expect(floor).toBeGreaterThanOrEqual(52);
    expect(floor).toBe(96);
  });

  it("A4 头收紧了：内边距比常规小、外边距也小", () => {
    expect(/\.dayhd\s*\{[^}]*padding:\s*7px 14px 5px/s.test(narrow)).toBe(true);
    expect(/\.dayhd\s*\{[^}]*margin:\s*0 4px 7px/s.test(narrow)).toBe(true);
  });
});

describe("P1019 · 长标题恒单行", () => {
  it("B1 单行规则在，三件套齐全（nowrap / hidden / ellipsis）", () => {
    expect(oneLine).not.toBe("");
    expect(oneLine).toMatch(/white-space:\s*nowrap/);
    expect(oneLine).toMatch(/overflow:\s*hidden/);
    expect(oneLine).toMatch(/text-overflow:\s*ellipsis/);
  });

  it("B2 单行只收在 ≤480 高里，不影响竖屏与高屏", () => {
    expect(oneLine).toMatch(/@media \(max-height: 480px\)/);
    const portraitHits = respCss.match(/@media \(max-height: 480px\)/g) || [];
    expect(portraitHits.length).toBe(1);
  });
});

describe("P1018 · 量尺口径：一个字号一个字都没动", () => {
  it("C1 新档里没有 font-size / line-height / --t-* 声明", () => {
    expect(narrow).not.toMatch(/font-size/);
    expect(narrow).not.toMatch(/line-height/);
    expect(narrow).not.toMatch(/--t-\d/);
    expect(oneLine).not.toMatch(/font-size/);
  });

  it("C2 字号地板的定义仍只在 type-scale.css 的 :root 上", () => {
    expect(typeScale).toMatch(/--t-0:/);
    expect(respCss).not.toMatch(/--t-0\s*:/);
    expect(hudCss).not.toMatch(/--t-0\s*:/);
  });

  it("C3 按钮 44 屏幕 px 地板没被本批碰过（min-height 仍来自 --tap-floor）", () => {
    const btn = mediaBlock(hudCss, ".daybtn {");
    expect(btn === "" || !/min-height:\s*\d+px/.test(btn)).toBe(true);
    expect(hudCss).toMatch(/--tap-floor/);
  });

  it("C4 矮屏档（400）原样：宽度 / 头 / 正文保底 56 一条没改", () => {
    expect(shortBlock).toMatch(/min-height:\s*calc\(56px\s*\/\s*var\(--stage-scale,\s*1\)\)/);
    expect(shortBlock).toMatch(/padding:\s*6px 14px 4px/);
  });
});

describe("判别力与归属", () => {
  it("D1 探针里两条反事实都在：停窄横档、停单行档", () => {
    expect(probe).toMatch(/KILL_MEDIA/);
    expect(probe).toMatch(/min-height: 401px/);
    expect(probe).toMatch(/max-height: 480px/);
    expect(probe).toMatch(/h_discriminative/);
  });

  it("D2 反事实是停媒体查询本身（CSSOM），不是拿 !important 硬盖", () => {
    expect(probe).toMatch(/r\.media\.mediaText = 'not all'/);
    expect(probe).toMatch(/type !== 4/);
    expect(probe).not.toMatch(/mb30-kill-narrow/);
  });

  it("D3 正文保底的判据是屏幕 px 数值，不是「看着差不多」", () => {
    expect(probe).toMatch(/BAND_FLOOR = 96/);
    expect(probe).toMatch(/bodyH/);
  });

  it("D4 归属表认领了本批改到的文件", () => {
    expect(owners).toMatch(/hud\.responsive\.css/);
    expect(owners).toMatch(/mb30_probe\.py/);
  });

  it("D5 上一批的矮屏量尺探针没被削开（判据强度不降）", () => {
    expect(mb28cProbe).toMatch(/btnFitsBody/);
    expect(mb28cProbe).toMatch(/568x320|568×320/);
  });
});
