/*
  批 MB35b · W2（P1057 三拍界面 + P1064 耗时与一锅 6 碗）。

  这一组钉的是「界面上的那句话、那个数，只有一个来源」：
    A 组 · 面板契约：三段读数 / 三个键 / 窗口 / 甜点 / 自证串 / 按键文字都在这张 HTML 里；
        空手时只有第一拍可按（跳步在 `sim/beat.ts` 里会被原样退回，界面不该给他按）。
    B 组 · 手上那一锅：顺序推进、跳步退回、走完到 done、重画键跟着相位变（键漏字段的第 N 次）、
        交锅之后手上空出来。
    C 组 · 耗时（P1064）：没做过三拍的人**逐值不变**；做过的人每碗 +1 分钟；
        灶台口数不摊这一轮（这一轮按手算）；`beat` 是独立一格，不并进 `wok`。
    D 组 · 一句人话：`beatVerdictText()` 是全库唯一说法（面板结论行与出锅提示共用）。
*/
import { describe, expect, it } from "vitest";
import {
  BEAT_ORDER,
  beatCfg,
  beatMinutesPerBowl,
  beatVerdictText,
  beatWindowText,
} from "../src/data/beat";
import { STATION_EQUIP } from "../src/data/equipment";
import { beginBeat, blanchAt, boilAt, settleBeat, stirAt } from "../src/sim/beat";
import {
  beatHtml,
  beatPaneKey,
  beatRunOf,
  beatRunReset,
  beatRunStart,
  beatRunStep,
  BEAT_BUILD,
} from "../src/ui/panels/beat";
import { stageMinutes } from "../src/sim/equipment";
import { createInitialState } from "../src/sim/state";
import { openForBusiness } from "../src/sim/setup";

const fresh = () => {
  const s = createInitialState("p-mb35b", 20261213);
  openForBusiness(s, "alley", "测试老友粉");
  return s;
};

describe("批 MB35b · A 组：三拍面板契约", () => {
  it("A1 三段读数、三个键、窗口、甜点、自证串都在同一张 HTML 里", () => {
    beatRunReset();
    const html = beatHtml(fresh());
    for (const id of BEAT_ORDER) {
      expect(html).toContain(`data-beat-row="${id}"`);
      expect(html).toContain(`data-beat-read="${id}"`);
      expect(html).toContain(`data-beat-step="${id}"`);
      expect(html).toContain(`data-beat-input="${id}"`);
      expect(html).toContain(`data-beat-pin="${id}"`);
      // 窗口取 `beatWindowText()`：界面上不写第二个数
      expect(html).toContain(beatWindowText(id));
      // 甜点取数据层的 coreLo/coreHi
      expect(html).toContain(`${beatCfg(id).band.coreLo}`);
    }
    expect(html).toContain(`data-beat-build="${BEAT_BUILD}"`);
    // 自证串与 index.html 上那个标记必须一致（主窗拿它证明"量到的是这棵树"）
    expect(BEAT_BUILD).toBe("mb35b-2026-12-13");
  });

  it("A2 三个键写的是人话：煸干水分 / 起锅 / 加汤", () => {
    beatRunReset();
    const html = beatHtml(fresh());
    expect(html).toContain("煸干水分");
    expect(html).toContain("起锅");
    expect(html).toContain("加汤");
  });

  it("A3 空手时只有第一拍可按，其余两拍带 disabled（跳步在数据层就会被退回）", () => {
    beatRunReset();
    const html = beatHtml(fresh());
    expect(html).toMatch(/data-beat-step="blanch"[^>]*?(?<!disabled)>\s*煸干水分/);
    // 第二、三拍：`off` + `disabled` 都在同一颗 button 上
    for (const id of ["stir", "boil"]) {
      const btn = html.slice(html.indexOf(`data-beat-step="${id}"`) - 120, html.indexOf(`data-beat-step="${id}"`) + 200);
      expect(btn).toContain("off");
      expect(btn).toContain("disabled");
    }
  });

  it("A4 结论行只说一句人话：没做过时提示三拍顺序，不出现英文 id", () => {
    beatRunReset();
    const html = beatHtml(fresh());
    const line = html.slice(html.indexOf("data-beat-line"));
    expect(line).toContain("煸干水分");
    expect(line).toContain("起锅");
    expect(line).toContain("加汤");
    for (const id of BEAT_ORDER) expect(line).not.toContain(id);
  });
});

describe("批 MB35b · B 组：手上那一锅（相位与重画键）", () => {
  it("B1 顺序推进：煸 → 炒 → 汤 → 出锅；跳步被原样退回", () => {
    beatRunReset();
    // 空手先点「起锅」：`stirAt` 在相位不对时返回同一个对象
    const start0 = beatRunStart();
    expect(stirAt(start0, 5.5)).toBe(start0);

    let r = beatRunStep("blanch", 75);
    expect(r.phase).toBe("stir");
    // 还没炒就加汤：退回
    expect(boilAt(r, 90)).toBe(r);
    r = beatRunStep("stir", 5.5);
    expect(r.phase).toBe("boil");
    r = beatRunStep("boil", 90);
    expect(r.phase).toBe("done");
    // 三拍都进甜点 ⇒ 全是 2 档（`run` 上放的就是判好的档，别再喂回 `judgeBeat` —— 那是原始读数口）
    expect({ blanch: r.blanch, stir: r.stir, boil: r.boil }).toEqual({ blanch: 2, stir: 2, boil: 2 });
  });

  it("B2 重画键跟着相位走：做完一拍键就变（键漏字段的又一次）", () => {
    beatRunReset();
    const s = fresh();
    const k0 = beatPaneKey(s);
    beatRunStep("blanch", 75);
    const k1 = beatPaneKey(s);
    expect(k1).not.toBe(k0);
    beatRunStep("stir", 5.5);
    const k2 = beatPaneKey(s);
    expect(k2).not.toBe(k1);
    beatRunStep("boil", 90);
    expect(beatPaneKey(s)).not.toBe(k2);
  });

  it("B3 交锅之后手上空出来：`beatRunReset` 回 idle，面板回到「还没到这一拍」", () => {
    beatRunReset();
    const s = fresh();
    let r = beginBeat();
    r = blanchAt(r, 75);
    r = stirAt(r, 5.5);
    r = boilAt(r, 90);
    Object.assign(s, settleBeat(s, r));
    beatRunReset();
    expect(beatRunOf()).toBeNull();
    const html = beatHtml(s);
    expect(html).toContain("还没到这一拍");
    // 落盘的那一锅进结论行
    expect(html).toContain("第 1 天");
  });
});

describe("批 MB35b · C 组：耗时（P1064）一个出口、不摊口数", () => {
  it("C1 没做过三拍的人逐值不变：beat 是 0，total 等于三段之和", () => {
    const s = fresh();
    expect(s.beat).toBeUndefined();
    const m = stageMinutes(s);
    expect(m.beat).toBe(0);
    expect(m.total).toBeCloseTo(m.wok + m.pot + m.basket, 10);
    // 老基准 6.0 不许动
    expect(m.total).toBeCloseTo(6, 1);
  });

  it("C2 做过三拍的人每碗 +1 分钟，且是独立一格不是并进 wok", () => {
    const s = fresh();
    const before = stageMinutes(s);
    let r = beginBeat();
    r = blanchAt(r, 75);
    r = stirAt(r, 5.5);
    r = boilAt(r, 90);
    Object.assign(s, settleBeat(s, r));
    const after = stageMinutes(s);
    expect(after.beat).toBe(beatMinutesPerBowl());
    expect(after.beat).toBe(1);
    expect(after.wok).toBeCloseTo(before.wok, 10);
    expect(after.pot).toBeCloseTo(before.pot, 10);
    expect(after.basket).toBeCloseTo(before.basket, 10);
    expect(after.total - before.total).toBeCloseTo(beatMinutesPerBowl(), 10);
  });

  it("C3 灶台口数不摊这一轮：这一轮按手算，不按炉子算", () => {
    const s = fresh();
    let r = beginBeat();
    r = blanchAt(r, 75);
    r = stirAt(r, 5.5);
    r = boilAt(r, 90);
    Object.assign(s, settleBeat(s, r));
    const one = stageMinutes(s).beat;
    // 把灶台拉到满档：wok 那一段按口数摊下去会变小，`beat` 不该跟着动
    const before = stageMinutes(s).wok;
    s.equipment[STATION_EQUIP.wok] = 9;
    const two = stageMinutes(s);
    expect(two.wok).toBeLessThan(before);
    expect(two.beat).toBe(one);
  });
});

describe("批 MB35b · D 组：一句人话只有一个出口", () => {
  it("D1 没做过时说的是三拍顺序，不是空字符串", () => {
    const t = beatVerdictText(undefined);
    expect(t).toContain("煸干水分");
    expect(t).toContain("起锅");
    expect(t).toContain("加汤");
  });

  it("D2 做过之后带上「第 N 天」与档位词，且不含英文 id", () => {
    const beat = { blanch: 2 as const, stir: 1 as const, boil: 0 as const, atDay: 7 };
    const t = beatVerdictText(beat);
    expect(t).toContain("第 7 天");
    expect(t).toContain("到位");
    expect(t).toContain("及格");
    for (const id of BEAT_ORDER) expect(t).not.toContain(id);
  });
});

// ---------------------------------------------------------------------------
// E 组 · 装配契约（批 MB35b 第二版，主窗 2026-12-13 22:10 拍板 A 方案后加）
//
// 为什么要有这一组：三拍原来占面板的**第八枚**页签、底栏的**第七枚**入口。
// 实测 375×667 下底栏每枚从 58.6×44 掉到 38.5×44 —— 44 屏幕像素地板当场被破
// （`hud.responsive.css:29` 的 `--tap-floor` 就是兜这个的）。所以三拍改折进
// 「配方」页签顶部：一颗入口键 + 一条默认收起的 `<details>`。
// 这一组钉住「别再被加回页签」，也钉住「折进去之后配方页那段没被拆掉」。
// ---------------------------------------------------------------------------
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";

const HERE = dirname(fileURLToPath(import.meta.url));
const UI = join(HERE, "..", "src", "ui");

function readUi(name: string): string {
  return readFileSync(join(UI, name), "utf8").replace(/\r\n/g, "\n");
}

describe("批 MB35b · E 组：三拍折在配方页（页签不要第八枚）", () => {
  const panels = readUi("panels.ts");
  const recipe = readUi("panels/recipe.ts");
  const hud = readUi("hud.ts");
  const css = readUi("hud.css");

  it("E1 面板页签回到七枚，且没有 beat 页签、没有 `data-pane=\"beat\"`", () => {
    // TABS 数组本体（从 `const TABS` 到配对的 `];`）
    const at = panels.indexOf("const TABS");
    const end = panels.indexOf("];", at);
    const block = panels.slice(at, end);
    expect(block.length).toBeGreaterThan(100);
    expect((block.match(/id: "/g) ?? []).length).toBe(7);
    expect(block.includes('"beat"')).toBe(false);
    expect(panels.includes('data-pane="beat"')).toBe(false);
    expect(panels.includes('beat: "三拍')).toBe(false);
  });

  it("E2 三拍块在 recipe 页签里：入口键 + 默认收起的 details + data-body=beat", () => {
    const section = recipe.slice(recipe.indexOf('<section class="pane" data-pane="recipe">'));
    expect(section.includes("data-beat-open")).toBe(true);
    const foldAt = section.indexOf('<details class="beatfold" data-beatfold>');
    expect(foldAt).toBeGreaterThan(0);
    const bodyAt = section.indexOf('<div data-body="beat"></div>');
    // details 必须先出现，body 在它里面（顺序反了就是没包住）
    expect(bodyAt).toBeGreaterThan(foldAt);
    // 默认收起：details 上不许写 open
    const openTag = section.slice(foldAt, section.indexOf(">", foldAt) + 1);
    expect(openTag.includes("open")).toBe(false);
  });

  it("E3 `data-beat-*` 选择器一个没改（探针与 A 组按它们找东西）", () => {
    // 选择器由 `panels/beat.ts` 产出，折进配方页只是挂载点变了
    const beatPane = readUi("panels/beat.ts");
    for (const sel of [
      'data-beat-row="',
      'data-beat-read="',
      'data-beat-step="',
      'data-beat-input="',
      'data-beat-pin="',
      'data-beat-build="',
      'data-beat-line',
    ]) {
      expect(beatPane.includes(sel)).toBe(true);
    }
    expect(beatPane.includes("data-beatfold")).toBe(false);
  });

  it("E4 底栏回到六枚，没有 `tab: \"beat\"`", () => {
    const at = hud.indexOf("const MENU_ITEMS");
    const end = hud.indexOf("] as const;", at);
    const block = hud.slice(at, end);
    expect((block.match(/\{ label:/g) ?? []).length).toBe(6);
    expect(block.includes('tab: "beat"')).toBe(false);
  });

  it("E5 入口键与 summary 都吃 44 屏幕像素地板，不许写死像素", () => {
    for (const sel of [".beatopen {", ".beatfoldhd {"]) {
      const at = css.indexOf(sel);
      expect(at).toBeGreaterThan(0);
      const block = css.slice(at, css.indexOf("}", at) + 1);
      expect(block).toContain("min-height: var(--tap-floor");
      expect(/min-height:\s*\d+px/.test(block)).toBe(false);
    }
  });
});
