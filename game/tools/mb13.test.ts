import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";

/**
 * 批 MB13′ 的结构契约（P818 / P819）。
 *
 * 这两条都属「尺子」而不是「玩法」：
 * - P818：普查从六屏补到十屏 —— 事件弹窗、账本、图鉴、赛事这四屏以前没被量过，
 *   而它们都是「点不点得中」的重灾区（长页 + 小按钮）。
 * - P819：把「对开罗 46 张表的自检」做成仓库工具，能 `--check` 复跑 ——
 *   上一次它是 `.tmp_*.py`，批末按规约删掉，结论就只能靠证据里的 md 读。
 *
 * 钉住写法，是为了下一批别把「十屏」悄悄改回「六屏」、也别把映射表写死成常量。
 */

const ROOT = new URL("../../", import.meta.url);
const read = (rel: string) => readFileSync(fileURLToPath(new URL(rel, ROOT)), "utf8");

const SURVEY = read("tools/gate/tap_survey.py");
const SELFCHECK = read("tools/gate/selfcheck_kuailuo.py");
const MAP = JSON.parse(read("tools/gate/kuailuo_map.json")) as {
  rows: { table: string; verdict: string; modules: string[] }[];
};

describe("P818 · 普查补到十屏", () => {
  it("VIEWS 里有那四个新屏", () => {
    for (const v of ["events", "ledger", "collection", "contest"]) {
      expect(SURVEY, `VIEWS 里缺 ${v}`).toMatch(new RegExp(`"${v}"`));
    }
    expect(SURVEY.match(/^VIEWS = \(/gm)?.length).toBe(1);
  });

  it("账本 / 图鉴 / 赛事走页签循环，事件弹窗走真的 pending 结构", () => {
    expect(SURVEY).toContain("PANE_VIEWS = (\"ledger\", \"collection\", \"contest\")");
    expect(SURVEY).toContain("shot_of(pane)");
    // 事件不是伪造 DOM，是塞真的 pending 再 refresh（走产品自己的 renderEvent）
    expect(SURVEY).toContain("s.events.pending = { id, absDay: s.day }");
    expect(SURVEY).toContain(".eventmodal");
    expect(SURVEY).toContain("[data-evt-choice=");
  });

  it("范围声明要写上事件弹窗那一层", () => {
    expect(SURVEY).toMatch(/SURVEY_SCOPE_NOTE = \("普查范围[\s\S]*?\.eventbox/);
  });
});

describe("P819 · 对开罗的自检入库了，而且不写死读数", () => {
  it("映射表是数据文件，47 行，分布与文档一致", () => {
    expect(MAP.rows.length).toBe(47);
    const counts = MAP.rows.reduce<Record<string, number>>((acc, r) => {
      acc[r.verdict] = (acc[r.verdict] ?? 0) + 1;
      return acc;
    }, { full: 0, part: 0, skip: 0, none: 0 });
    expect(counts).toEqual({ full: 25, part: 16, skip: 6, none: 0 });
    // 只有四条完全没有对应：气泡层、隐藏区、两张空表（mapchip / itemdata 虽标「刻意不做」，仍挂着模块）
    const empty = MAP.rows.filter((r) => r.modules.length === 0).map((r) => r.table);
    expect(empty.sort()).toEqual(["balloon", "hidearea", "master", "review"]);
  });

  it("行数 / 导出数是现算的，不是抄进映射表的", () => {
    expect(SELFCHECK).toContain("EXPORT_RE");
    expect(SELFCHECK).toContain("def module_stats");
    expect(SELFCHECK).toMatch(/os\.path\.isfile/);
    // 映射表里不该出现 lines / exports 这类写死的读数
    const raw = read("tools/gate/kuailuo_map.json");
    expect(raw).not.toContain("\"lines\"");
    expect(raw).not.toContain("\"exports\"");
  });

  it("--check 会在模块缺失 / 分布漂移时报错（不是永远 ok）", () => {
    expect(SELFCHECK).toContain("EXPECTED_COUNTS");
    expect(SELFCHECK).toMatch(/problems\.append\(f?"\{r\['table'\]\}: 模块不存在/);
    expect(SELFCHECK).toContain("结论分布漂移");
    expect(SELFCHECK).toMatch(/if args\.check and problems:\s*\n\s*return 1/);
  });
});
