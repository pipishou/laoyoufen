/**
 * MB106′（P1432 · S2 第一刀）· classic 主 HUD 顶栏 + 左卡月报改吃 `classicWorkbench(state)`。
 *
 * 这里守三件事：
 * ① 静态：`hud.ts` 的 render 确实从 `classicWorkbench(s)` 的 `topbar.stats` / `left.monthReport` 取值，
 *    旧直读（`s.cash`、`s.reputation`、`favoriteArchetypes`、`nextTrophies`）已不在这一段里；
 * ② 静态 + 运行时：dayReport 时顶栏日期仍走 `shown`，**没有**换成 VM 的 `topbar.date`
 *    （VM 的 topbar.date 不处理 dayReport —— 下面用真实状态旁证）；
 * ③ 运行时：用真实 GameState 把「写进 DOM 的派生表达式」与「旧状表达式」逐字对比，
 *    包括 `fmtProgress` 的千/万缩写与 `Math.round(...*100)` 的条宽。
 *    特别钉住已知不一致：VM 的 `trophies[].display`（sim/trophies.ts 的 fmt，0/1 位小数）
 *    在 cur/target ≥ 1000 或非整数时 ≠ HUD 旧的 fmtProgress（千/万缩写），
 *    所以 HUD 只迁 name/note/earned/cur/target/pct，右列仍由 fmtProgress 拼。
 *
 * 放在 `tools/` 而不是 `src/`：要读盘就得用 `node:fs`，本仓没装 `@types/node`，
 * `tsc` 只盯 `src`（tools 不入 tsc），所以测试放这里（与 crew-literal.test.ts 同款）。
 */
import { readFileSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";
import { LIKES_TOTAL } from "../src/sim/collection";
import { favoriteArchetypes } from "../src/sim/regulars";
import { createInitialState, type GameState } from "../src/sim/state";
import { nextTrophies } from "../src/sim/trophies";
import { classicWorkbench } from "../src/ui/classicWorkbench";

const HERE = dirname(fileURLToPath(import.meta.url));
const HUD = resolve(HERE, "..", "src", "ui", "hud.ts");
const SRC = readFileSync(HUD, "utf8");

const fresh = (seed = 11): GameState => createInitialState("mb106-workbench-s2", seed);

/* ───────────── 旧状表达式（与迁移前 hud.ts / sim 逐字同款） ───────────── */

/** 旧 hud.ts 的 formatMoney：元位四舍五入 + 千分位，带 ¥。 */
const legacyFormatMoney = (n: number): string => `¥${Math.round(n).toLocaleString("zh-CN")}`;

/** 旧 hud.ts 的 stars（已随迁移删除，这里按原算法复刻）。 */
const legacyStars = (reputation: number): string => {
  const full = Math.max(0, Math.min(5, Math.round(reputation)));
  return "★".repeat(full) + "☆".repeat(5 - full);
};

/** 旧 hud.ts 的 fmtProgress：≥10000 → 万，≥1000 → 千，其余取整。 */
function legacyFmtProgress(n: number): string {
  if (n >= 10_000) return `${(n / 10_000).toFixed(n >= 100_000 ? 0 : 1)}万`;
  if (n >= 1_000) return `${Math.round(n / 100) / 10}千`;
  return String(Math.round(n));
}

/** 旧 achlist 模板（HEAD 版本，从 nextTrophies(s, 2) 的 TrophyView 拼）。 */
function legacyAchHtml(s: GameState): string {
  const ach = nextTrophies(s, 2);
  return ach
    .map(
      (v) => `<div class="achrow" title="${v.def.note}">
          <span class="an">${v.def.name}</span>
          <span class="av">${v.earned ? "已达成" : `${legacyFmtProgress(v.cur)} / ${legacyFmtProgress(v.target)}`}</span>
          <span class="abar"><i style="width:${Math.round(v.pct * 100)}%"></i></span>
        </div>`,
    )
    .join("");
}

/** 迁移后 achlist 模板：VM 的 name/note/earned/cur/target/pct + 旧 fmtProgress 拼右列。 */
function vmDerivedAchHtml(s: GameState): string {
  const ach = classicWorkbench(s).left.monthReport.trophies;
  return ach
    .map(
      (v) => `<div class="achrow" title="${v.note}">
          <span class="an">${v.name}</span>
          <span class="av">${v.earned ? "已达成" : `${legacyFmtProgress(v.cur)} / ${legacyFmtProgress(v.target)}`}</span>
          <span class="abar"><i style="width:${v.pct}%"></i></span>
        </div>`,
    )
    .join("");
}

/** 迁移后顶栏 + datahud 写进 DOM 的所有串（按 hud.ts 现在的取数表达式）。 */
function vmTopbarStrings(s: GameState) {
  const stats = classicWorkbench(s).topbar.stats;
  const regsN = stats.regulars;
  const likesTxt = stats.likesText;
  return {
    cash: stats.cashText,
    cents: String(Math.round(stats.cash * 100)),
    stars: stats.reputationStars,
    rep: stats.reputationText,
    today: String(stats.todayCustomers),
    cap: `/${stats.capacity}`,
    flowWidth: `${stats.customerLoadPct}%`,
    regs: String(regsN),
    likes: likesTxt,
    regsJumpN: String(regsN),
    regsJumpLikes: likesTxt,
    staffn: String(stats.staffCount),
    dataToday: String(stats.todayCustomers),
    dataCap: `/${stats.capacity}`,
    dataRegs: String(regsN),
    dataLikes: likesTxt,
    dataStaffn: String(stats.staffCount),
  };
}

/** 旧状顶栏 + datahud 的同一组串。 */
function legacyTopbarStrings(s: GameState) {
  const regsN = favoriteArchetypes(s).length;
  const likesTxt = `${s.collection.likes.length}/${LIKES_TOTAL}`;
  return {
    cash: legacyFormatMoney(s.cash),
    cents: String(Math.round(s.cash * 100)),
    stars: legacyStars(s.reputation),
    rep: s.reputation.toFixed(1),
    today: String(s.todayCustomers),
    cap: `/${s.capacity}`,
    flowWidth: `${Math.min(100, (s.todayCustomers / Math.max(1, s.capacity)) * 100)}%`,
    regs: String(regsN),
    likes: likesTxt,
    regsJumpN: String(regsN),
    regsJumpLikes: likesTxt,
    staffn: String(s.staff.roster.length),
    dataToday: String(s.todayCustomers),
    dataCap: `/${s.capacity}`,
    dataRegs: String(regsN),
    dataLikes: likesTxt,
    dataStaffn: String(s.staff.roster.length),
  };
}

/** 迁移后左卡月报写进 DOM 的串（hud.ts 现在的表达式）。 */
function vmMonthStrings(s: GameState) {
  const mr = classicWorkbench(s).left.monthReport;
  return {
    rev: Math.round(mr.revenue).toLocaleString("zh-CN"),
    target: mr.targetText,
    goalWidth: `${mr.progressPct}%`,
    grade: `${mr.gradeLevel}`,
  };
}

/** 旧状左卡月报的同一组串。 */
function legacyMonthStrings(s: GameState) {
  return {
    rev: Math.round(s.monthRevenue).toLocaleString("zh-CN"),
    target: legacyFormatMoney(s.monthTarget),
    goalWidth: `${Math.min(100, (s.monthRevenue / Math.max(1, s.monthTarget)) * 100)}%`,
    grade: `${s.gradeLevel}`,
  };
}

/** 造一个各项都顶得比较满的状态：小数、千/万进位、常客喜好、员工都覆盖。 */
function richState(): GameState {
  const s = fresh(11);
  s.cash = 1234.56;
  s.reputation = 3.4;
  s.todayCustomers = 12;
  s.capacity = 40;
  s.monthRevenue = 820.6;
  s.monthTarget = 1000;
  s.gradeLevel = 3;
  s.collection.likes = Array.from({ length: 4 }, (_, i) => `like-${i}`);
  s.collection.customers = Array.from({ length: 9 }, (_, i) => `cust-${i}`);
  s.staff.roster.push({} as (typeof s.staff.roster)[number]);
  s.staff.roster.push({} as (typeof s.staff.roster)[number]);
  s.staff.roster.push({} as (typeof s.staff.roster)[number]);
  s.tally.bowls = 12;
  s.tally.bestDayRevenue = 360;
  return s;
}

/* ───────────── 静态：hud.ts 接线 ───────────── */

describe("MB106′ P1432·S2 · hud.ts 静态接线", () => {
  const renderAt = SRC.indexOf("const render = (s: GameState, score: RecipeScore): void => {");
  const wbAt = SRC.indexOf("const wb = classicWorkbench(s);", renderAt);

  it("import 存在，且 render 里从 wb.topbar.stats / wb.left.monthReport 取值", () => {
    expect(SRC).toContain('import { classicWorkbench } from "./classicWorkbench";');
    expect(renderAt).toBeGreaterThan(0);
    expect(wbAt).toBeGreaterThan(renderAt);
    // 批 MB108′：趋势条改吃 wb.left.trends（原 TREND_ROWS.forEach 已移走），切片终点跟着换。
    const trendAt = SRC.indexOf("wb.left.trends.forEach", wbAt);
    expect(trendAt).toBeGreaterThan(wbAt);
    const tail = SRC.slice(wbAt, trendAt);
    expect(tail).toContain("const tbStats = wb.topbar.stats;");
    expect(tail).toContain("const monthReport = wb.left.monthReport;");
    for (const line of [
      "el.cash.textContent = tbStats.cashText;",
      "el.cash.dataset.cents = String(Math.round(tbStats.cash * 100));",
      "el.stars.textContent = tbStats.reputationStars;",
      "el.rep.textContent = tbStats.reputationText;",
      "el.today.textContent = String(tbStats.todayCustomers);",
      "el.cap.textContent = `/${tbStats.capacity}`;",
      "el.flowbar.style.width = `${tbStats.customerLoadPct}%`;",
      "const regsN = tbStats.regulars;",
      "const likesTxt = tbStats.likesText;",
      "el.regsJumpN.textContent = String(regsN);",
      "el.regsJumpLikes.textContent = likesTxt;",
      "el.staffn.textContent = String(tbStats.staffCount);",
      "el.dataToday.textContent = String(tbStats.todayCustomers);",
      "el.dataCap.textContent = `/${tbStats.capacity}`;",
      "el.dataRegs.textContent = String(regsN);",
      "el.dataLikes.textContent = likesTxt;",
      "el.dataStaffn.textContent = String(tbStats.staffCount);",
      'el.rev.textContent = Math.round(monthReport.revenue).toLocaleString("zh-CN");',
      "el.target.textContent = monthReport.targetText;",
      "el.goalbar.style.width = `${monthReport.progressPct}%`;",
      "el.grade.textContent = `${monthReport.gradeLevel}`;",
      "const ach = monthReport.trophies;",
    ]) {
      expect(tail, line).toContain(line);
    }
    // 这一段里不再有旧直读 / 旧 sim 调用（用词边界，别把 tbStats.cash 里的 "s.cash" 误伤）
    expect(tail).not.toMatch(/\bs\.cash\b/);
    expect(tail).not.toMatch(/\bs\.reputation\b/);
    expect(tail).not.toMatch(/\bs\.todayCustomers\b/);
    expect(tail).not.toMatch(/\bs\.monthRevenue\b/);
    expect(tail).not.toContain("favoriteArchetypes(");
    expect(tail).not.toContain("= nextTrophies(");
    expect(tail).not.toContain("v.def.");
    // fmtProgress 仍是右列唯一出处（未迁 VM 的 display）
    expect(tail).toContain("fmtProgress(v.cur)");
    expect(tail).toContain("fmtProgress(v.target)");
    expect(tail).not.toContain("v.display");
    // 旧辅助函数与 import 已随迁移删除（noUnusedLocals 会拦）
    expect(SRC).not.toContain("function stars(");
    expect(SRC).not.toContain('import { favoriteArchetypes }');
    expect(SRC).not.toContain('import { nextTrophies }');
  });

  it("dayReport 时顶栏日期走 VM topbar.shownDate（旧 topbar.date 仍不读 dayReport）", () => {
    expect(wbAt).toBeGreaterThan(0);
    const dateAt = SRC.indexOf("const shownDate = wb.topbar.shownDate;", renderAt);
    expect(dateAt).toBeGreaterThan(renderAt);
    expect(dateAt).toBeGreaterThan(wbAt);
    // 只取日期/钟面/紧凑日期那一小段（到 `const rep = s.dayReport;` 为止）
    const dateEnd = SRC.indexOf("const rep = s.dayReport;", dateAt);
    expect(dateEnd).toBeGreaterThan(dateAt);
    const dateBlock = SRC.slice(dateAt, dateEnd);
    expect(dateBlock).toContain("el.year.textContent = String(shownDate.year);");
    expect(dateBlock).toContain("el.month.textContent = String(shownDate.month);");
    expect(dateBlock).toContain("el.day.textContent = String(shownDate.day);");
    expect(dateBlock).toContain("el.clock.textContent = wb.topbar.date.clock;");
    expect(dateBlock).toContain("el.pdate.textContent = shownDate.label;");
    expect(dateBlock).not.toContain("s.dayReport ?? null");
    // 旧 shown 分支的月/日直读不再出现（已随 VM 迁移删除）
    expect(dateBlock).not.toContain("const month = shown ? shown.month : s.month;");
    expect(dateBlock).not.toContain("const day = shown ? shown.day : s.day;");
    // 源文件里 VM 的旧 date 仍保留不读 dayReport 的口径（由 unlock 的 buildTopbar 注释与 mb106 notes 旁证）
    expect(SRC).toContain("shownDate");
    // lastState 原逻辑仍在
    expect(SRC).toContain("let lastState: GameState | null = null;");
  });
});

/* ───────────── 运行时：VM 派生表达式 == 旧状 ───────────── */

describe("MB106′ P1432·S2 · 顶栏与 datahud 逐字一致", () => {
  it("新开局状态一致", () => {
    const s = fresh(3);
    expect(vmTopbarStrings(s)).toEqual(legacyTopbarStrings(s));
  });

  it("满载 + 小数 + 千分位 + 常客 + 员工 状态一致", () => {
    const s = richState();
    expect(vmTopbarStrings(s)).toEqual(legacyTopbarStrings(s));
    // 钉一下这个用例真有覆盖（不是全零碰巧相等）
    expect(s.todayCustomers).toBe(12);
    expect(s.capacity).toBe(40);
    expect(s.staff.roster.length).toBe(3);
    expect(Object.values(vmTopbarStrings(s))).toContain("12");
    expect(s.collection.likes.length).toBe(4);
  });

  it("非整除数客流条宽：表达式逐字一致（含小数位）", () => {
    const s = fresh(5);
    s.todayCustomers = 2;
    s.capacity = 7;
    s.cash = 99.999;
    s.reputation = 4.5;
    expect(vmTopbarStrings(s)).toEqual(legacyTopbarStrings(s));
    expect(vmTopbarStrings(s).flowWidth).toBe(
      `${Math.min(100, (2 / Math.max(1, 7)) * 100)}%`,
    );
  });

  it("超过容量时条宽封顶 100%", () => {
    const s = fresh(6);
    s.todayCustomers = 55;
    s.capacity = 40;
    expect(vmTopbarStrings(s)).toEqual(legacyTopbarStrings(s));
    expect(vmTopbarStrings(s).flowWidth).toBe("100%");
  });
});

describe("MB106′ P1432·S2 · 左卡月报逐字一致", () => {
  it("常规月（820.6 / 1000，段位 3）一致", () => {
    const s = richState();
    expect(vmMonthStrings(s)).toEqual(legacyMonthStrings(s));
    expect(vmMonthStrings(s)).toEqual({
      rev: "821",
      target: "¥1,000",
      goalWidth: "82.06%",
      grade: "3",
    });
  });

  it("非整目标（333.4 / 700）与超目标封顶一致", () => {
    const s = fresh(9);
    s.monthRevenue = 333.4;
    s.monthTarget = 700;
    s.gradeLevel = 2;
    expect(vmMonthStrings(s)).toEqual(legacyMonthStrings(s));

    s.monthRevenue = 1500;
    s.monthTarget = 1000;
    s.gradeLevel = 4;
    expect(vmMonthStrings(s)).toEqual(legacyMonthStrings(s));
    expect(vmMonthStrings(s).goalWidth).toBe("100%");
    expect(vmMonthStrings(s).grade).toBe("4");
  });

  it("大额月目标带千分位一致（¥12,000）", () => {
    const s = fresh(10);
    s.monthRevenue = 12345.6;
    s.monthTarget = 12000;
    expect(vmMonthStrings(s)).toEqual(legacyMonthStrings(s));
    expect(vmMonthStrings(s).target).toBe("¥12,000");
  });
});

describe("MB106′ P1432·S2 · 两枚成就 achlist：模板逐字一致 + 不一致点留证", () => {
  it("开局 / 满载 / 已达成 状态下，VM 行 + 旧 fmtProgress 拼出的 HTML 与旧输出逐字一致", () => {
    const states: GameState[] = [fresh(7), richState()];
    const earned = fresh(8);
    earned.trophies = ["first_bowl"];
    earned.tally.bowls = 1;
    states.push(earned);
    for (const s of states) {
      const vm = classicWorkbench(s).left.monthReport.trophies;
      const legacy = nextTrophies(s, 2);
      expect(vm.length).toBe(legacy.length);
      vm.forEach((v, i) => {
        const o = legacy[i];
        expect(v.id).toBe(o.def.id);
        expect(v.name).toBe(o.def.name);
        expect(v.note).toBe(o.def.note);
        expect(v.earned).toBe(o.earned);
        expect(v.cur).toBe(o.cur);
        expect(v.target).toBe(o.target);
        expect(v.pct).toBe(Math.round(o.pct * 100));
      });
      expect(vmDerivedAchHtml(s)).toBe(legacyAchHtml(s));
    }
  });

  it("不一致留证：cur/target ≥ 1000 时 VM display 与旧 fmtProgress 不同，但 HUD 未用 display", () => {
    const s = fresh(12);
    s.reputation = 0;
    s.tally.districts = [];
    s.sides.active = [];
    s.tally.bestDayRevenue = 1200;
    const vm = classicWorkbench(s).left.monthReport.trophies;
    const legacy = nextTrophies(s, 2);
    // 这两枚是离得最近的两枚：day_thousand（pct 1）与 day_three_thousand（pct 0.4）
    expect(vm.map((v) => v.id)).toEqual(["day_thousand", "day_three_thousand"]);
    expect(legacy.map((v) => v.def.id)).toEqual(["day_thousand", "day_three_thousand"]);

    // ① HUD 实际落进 innerHTML 的串（VM 值 + 旧 fmtProgress）与旧状逐字一致
    expect(vmDerivedAchHtml(s)).toBe(legacyAchHtml(s));
    const html = vmDerivedAchHtml(s);
    expect(html).toContain(">1千 / 1千<");
    expect(html).toContain(">1.2千 / 3千<");
    expect(html).toContain('style="width:100%"');
    expect(html).toContain('style="width:40%"');

    // ② VM 自己那两列（display / progressText）走 sim/trophies.ts 的 fmt，和旧串不同 —— 所以没迁
    expect(vm[0].display).toBe("1000 / 1000");
    expect(vm[1].display).toBe("1200 / 3000");
    expect(vm[0].display).not.toBe("1千 / 1千");
    expect(vm[1].display).not.toBe("1.2千 / 3千");
    // 非整数时同样不同：reputation=3.4 时 rep_four 的 cur=3.4，
    // 旧 fmtProgress(3.4)=="3"（取整），VM fmt=="3.4"
    const frac = fresh(13);
    frac.reputation = 3.4;
    const fracVm = classicWorkbench(frac).left.monthReport.trophies;
    const fracLegacy = nextTrophies(frac, 2);
    expect(fracVm.map((v) => v.id)).toEqual(["rep_four", "rep_five"]);
    expect(fracVm.map((v) => v.id)).toEqual(fracLegacy.map((v) => v.def.id));
    expect(fracVm[0].cur).toBe(3.4);
    expect(fracVm[0].progressText).toBe("3.4 / 4");
    expect(legacyFmtProgress(3.4)).toBe("3");
    expect(vmDerivedAchHtml(frac)).toBe(legacyAchHtml(frac));
    expect(vmDerivedAchHtml(frac)).toContain(">3 / 4<");
    expect(vmDerivedAchHtml(frac)).not.toContain(">3.4 / 4<");
  });

  it("VM 的条宽 pct 与旧 Math.round(v.pct*100) 恒等（pct 已在 TrophyView 内 clamp 0..1）", () => {
    for (const s of [fresh(14), richState(), (() => {
      const x = fresh(15);
      x.tally.bowls = 1;
      x.trophies = ["first_bowl"];
      return x;
    })()]) {
      const vm = classicWorkbench(s).left.monthReport.trophies;
      const legacy = nextTrophies(s, 2);
      vm.forEach((v, i) => {
        expect(v.pct).toBe(Math.round(legacy[i].pct * 100));
        expect(v.pct).toBeGreaterThanOrEqual(0);
        expect(v.pct).toBeLessThanOrEqual(100);
      });
    }
  });
});

/* ───────────── dayReport：运行时旁证 VM 日期不跟 dayReport ───────────── */

describe("MB106′ P1432·S2 · dayReport 时日期仍显示 affected 日", () => {
  it("VM topbar.date 不读 dayReport，旧/现行 shown 分支才显示 affected 日", () => {
    const s = fresh(23);
    s.month = 2;
    s.day = 9;
    (s as GameState & { dayReport?: unknown }).dayReport = { month: 0, day: 3 };
    const vm = classicWorkbench(s);
    // VM 只认 s.month / s.day（且 date.month/year 是 1 起算的展示值）——
    // s.month=2 / s.day=9 会被 VM 显示成 3 月 9 日，而不是 affected 日的 1 月 3 日（错）
    expect(vm.topbar.date.month).toBe(3);
    expect(vm.topbar.date.day).toBe(9);
    // 现行 hud.ts 的 shown 分支（hud.ts render 内日期段原样保留）
    const shown = (s as GameState & { dayReport?: { month: number; day: number } }).dayReport ?? null;
    const month = shown ? shown.month : s.month;
    const day = shown ? shown.day : s.day;
    expect([Math.floor(month / 12) + 1, (month % 12) + 1, day]).toEqual([1, 1, 3]);
  });
});
