/**
 * MB107′（P1432 · S2 第二刀）· classic 主 HUD 右侧候餐 / 灶前 / 浇头改吃 `classicWorkbench(state)`。
 *
 * 守四件事：
 * ① 静态：`hud.ts` 的 render 从 `classicWorkbench(s)` 的 `right` / `stove` / `toppings` / `left.hot`
 *    取值；本段旧直读（`s.flow.customers.filter`、`queueMaxOf(s)`、`s.flow.lastSatisfaction`、
 *    `frenzyManualCheck(s)`、`s.frenzy.gauge`、`s.flow.serveInterval`、`s.recipe.toppings`、
 *    `toppingXpOf(s, id)`）已不在这一段里，旧 import 也删了（noUnusedLocals 会拦）。
 * ② 只读：`classicWorkbench(s)` 不改 state（逐位相等；缺 `ingredientXp` 的老态也不写 `{}` ——
 *    这正是迁 `syncChipXp` 的动机：旧 `toppingXpOf` 会写 state，VM 不走它）。
 * ③ 运行时：用真实 GameState 把「VM 值 + 现在 hud.ts 的 DOM 表达式」与「旧 hud.ts 公式」逐字对比：
 *    候餐 / 满意 / 产能 / 段位牌 / 热卖（含手动开热卖 7 种 block）/ 顾客行 HTML / 浇头选中与计数 /
 *    浇头熟练度 title / 灶前四步与进度条与 hint / 竖屏短句。
 * ④ 已知不一致留证（没迁或照旧走旧表达式的地方）：
 *    - `sat` 条宽/状态类仍用 `satisfaction.value` 走旧分支（VM 的 `pct` 会钳 0..100，未知 -1 时
 *      `tone` 是 unknown，而旧 HUD 把 -1 落进 `sat < 40 → "hot"`；为逐字不变不改）；
 *    - `frenzybar` 条宽仍用 `hot.gaugePct` 不钳（`barPct` 会钳 100）；
 *    - gradeChip 的「比赛 N 个月后」与 `alignMarks` 未进 VM，HUD 保留旧式；
 *    - 浇头计数：写坏/非法 id 时旧 `new Set(...).size` ≠ VM `selectedCount`（重复 id 两边都去重，同值；
 *      正常 recipe 只含合法 id，不变）；
 *    - 热卖手动按钮 `block === "no-state"` 时 VM title 为空串、旧 title 落默认句（此时按钮 hidden）。
 *
 * 放在 `tools/` 而不是 `src/`：要读盘用 `node:fs`，本仓无 `@types/node`，tools 不入 tsc。
 */
import { readFileSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";
import { ARCHETYPE_BY_ID } from "../src/data/customers";
import { tierById } from "../src/data/guest-tier";
import { TOPPINGS } from "../src/data/ingredients";
import { alignMarks } from "../src/sim/align";
import { isContestMonth, monthsToContest } from "../src/sim/calendar";
import { priceTolerance, SERVE_MINUTES } from "../src/sim/customer";
import { demandCapOf } from "../src/sim/district";
import { scoreOf } from "../src/sim/dish";
import { equipServeMultiplier } from "../src/sim/equipment";
import { favorOf } from "../src/sim/favor";
import {
  FRENZY_MANUAL_MIN,
  absDayOf,
  absMinuteOf,
  frenzyActive,
  frenzyLeftMinutes,
  frenzyManualCheck,
  shiftUsedToday,
} from "../src/sim/frenzy";
import { checkGrade } from "../src/sim/grade";
import { tierBudgetPct } from "../src/sim/guest-tier";
import { bowlMinutes, serveMultiplier } from "../src/sim/staff";
import { createInitialState, type GameState, type QueueCustomer } from "../src/sim/state";
import { levelOf, nextStep, toppingXpOf, xpWords } from "../src/sim/topping-xp";
import { queueMaxOf } from "../src/sim/unlocks";
import { classicWorkbench } from "../src/ui/classicWorkbench";
import { icon } from "../src/ui/icons";

const HERE = dirname(fileURLToPath(import.meta.url));
const SRC = readFileSync(resolve(HERE, "..", "src", "ui", "hud.ts"), "utf8");

const fresh = (seed = 11): GameState => createInitialState("mb107-workbench-s2b", seed);
const clone = (s: GameState): GameState => JSON.parse(JSON.stringify(s)) as GameState;

function cust(partial: Partial<QueueCustomer> & { id: number; status: "waiting" | "eating" }): QueueCustomer {
  return {
    archetypeId: "student",
    dishId: 0,
    elapsed: 0,
    waited: 0,
    patience: 6,
    satisfaction: -1,
    regular: false,
    tier: "neighbor",
    survey: 0,
    ...partial,
  };
}

/** 一个各项都拉满的状态：有候餐/在吃/常客/三档位、热卖槽、灶前在煮、浇头与熟练度。 */
function richState(): GameState {
  const s = fresh(11);
  s.phase = "open";
  s.price = 14;
  s.todayCustomers = 9;
  s.capacity = 36;
  s.venue.seats = 4;
  s.venue.stoves = 2;
  s.frenzy.gauge = 62;
  s.flow.lastSatisfaction = 58;
  s.flow.serveInterval = 2.5;
  s.flow.serveCooldown = 1.0;
  s.flow.customers = [
    cust({ id: 101, status: "waiting", archetypeId: "student", tier: "passer" }),
    cust({ id: 102, status: "eating", archetypeId: "office", tier: "picky", regular: true, elapsed: 2 }),
    cust({ id: 103, status: "waiting", archetypeId: "neighbor", tier: "neighbor", waited: 3 }),
    cust({ id: 104, status: "eating", archetypeId: "student", tier: "neighbor" }),
    cust({ id: 105, status: "waiting", archetypeId: "office", tier: "passer" }),
    cust({ id: 106, status: "waiting", archetypeId: "neighbor", tier: "picky" }),
    cust({ id: 107, status: "waiting", archetypeId: "student", tier: "neighbor" }),
  ];
  s.recipe.toppings = [TOPPINGS[0].id, TOPPINGS[2].id];
  s.ingredientXp = { [TOPPINGS[0].id]: 160, [TOPPINGS[2].id]: 40 };
  return s;
}

/* ───────────── 旧 hud.ts 公式（迁移前 HEAD 逐字复刻） ───────────── */

function legacyRight(s: GameState) {
  const waitingList = s.flow.customers.filter((c) => c.status === "waiting");
  const eatingList = s.flow.customers.filter((c) => c.status === "eating");
  const queueLen = waitingList.length;
  const sat = s.flow.lastSatisfaction;
  const serveNow = bowlMinutes(s, SERVE_MINUTES, equipServeMultiplier(s));
  const pool = demandCapOf(s);
  const gc = checkGrade(s);
  const marks = alignMarks(s);
  const contest = isContestMonth(s.month) ? "本月比赛" : `比赛 ${monthsToContest(s.month)} 个月后`;
  const gradeChip =
    gc.ready && marks.hudGradeChip
      ? `<span class="chip grade hot" title="够格了：去「店铺」页最上面交费评定">${icon("flag")}可评定「${gc.next?.title ?? ""}」</span>`
      : `<span class="chip grade">${icon("flag")}${contest}</span>`;

  const score = scoreOf(s);
  const tol = priceTolerance(score.total);
  const rows = [...eatingList, ...waitingList].slice(0, 6).map((c) => {
    const arch = ARCHETYPE_BY_ID.get(c.archetypeId);
    const name = arch?.name ?? "顾客";
    const tag = c.status === "eating" ? "吃" : "等";
    const note = arch?.note ?? "";
    const tierDef = tierById(c.tier);
    const wallet = arch ? Math.round(arch.budget * tol * tierBudgetPct(tierDef)) : 0;
    const short = arch ? wallet < s.price : false;
    return (
      `<div class="cust t-${tierDef.id}${short ? " short" : ""}" data-uid="${c.id}" title="${tierDef.note}｜点一下听他说句话">` +
      `<span class="tag ${c.status}${c.regular ? " reg" : ""}">${c.regular ? "常" : tag}</span>` +
      `<span class="cn">${name}</span>` +
      `<span class="cw" title="这一位愿意出到多少钱（含味道带来的溢价）">¥${wallet}</span>` +
      `<span class="cd">${short ? "嫌贵" : note}</span>` +
      `<span class="ct">${tierDef.word}</span>` +
      `</div>`
    );
  });
  const html =
    rows.length > 0
      ? rows.join("")
      : `<div class="empty">${s.todayCustomers > 0 ? `今日已接待 ${s.todayCustomers} 位` : "开门后顾客会排到这里"}</div>`;

  return {
    queueText: `${queueLen}/${queueMaxOf(s)}`,
    queueWidth: `${Math.min(100, (queueLen / queueMaxOf(s)) * 100)}%`,
    satText: sat < 0 ? "--" : String(sat),
    satWidth: sat < 0 ? "0%" : `${sat}%`,
    satClass: sat < 40 ? "hot" : sat < 60 ? "warm" : "",
    capPeople: `${icon("people")}座位 ${s.venue.seats} · ${serveNow.toFixed(1)} 分/碗`,
    capBowl: `${icon("bowl")}灶位上限 ${s.capacity} 碗`,
    capFlow: `${icon("street")}客流 ${pool}/日`,
    capFavor: `${icon("heart")}人情 ${favorOf(s)}`,
    gradeChip,
    html,
    rowCount: rows.length,
  };
}

function vmRight(s: GameState) {
  const wb = classicWorkbench(s);
  const r = wb.right;
  const gc = wb.left.monthReport.grade;
  const marks = alignMarks(s);
  const contest = isContestMonth(s.month) ? "本月比赛" : `比赛 ${monthsToContest(s.month)} 个月后`;
  const gradeChip =
    gc.ready && marks.hudGradeChip
      ? `<span class="chip grade hot" title="够格了：去「店铺」页最上面交费评定">${icon("flag")}可评定「${gc.nextTitle}」</span>`
      : `<span class="chip grade">${icon("flag")}${contest}</span>`;
  const rows = r.customers.map(
    (c) =>
      `<div class="cust t-${c.tierId}${c.short ? " short" : ""}" data-uid="${c.id}" title="${tierById(c.tierId).note}｜点一下听他说句话">` +
      `<span class="tag ${c.status}${c.regular ? " reg" : ""}">${c.tag}</span>` +
      `<span class="cn">${c.name}</span>` +
      `<span class="cw" title="这一位愿意出到多少钱（含味道带来的溢价）">¥${c.wallet}</span>` +
      `<span class="cd">${c.detail}</span>` +
      `<span class="ct">${c.tierWord}</span>` +
      `</div>`,
  );
  const html = rows.length > 0 ? rows.join("") : `<div class="empty">${r.emptyText}</div>`;
  const cap = r.capacity;
  return {
    queueText: r.queue.text,
    queueWidth: `${r.queue.pct}%`,
    satText: r.satisfaction.display,
    satWidth: r.satisfaction.value < 0 ? "0%" : `${r.satisfaction.value}%`,
    satClass: r.satisfaction.value < 40 ? "hot" : r.satisfaction.value < 60 ? "warm" : "",
    capPeople: `${icon("people")}座位 ${cap.seats} · ${cap.serveMinutesText} 分/碗`,
    capBowl: `${icon("bowl")}灶位上限 ${cap.stoveCapacity} 碗`,
    capFlow: `${icon("street")}客流 ${cap.demandCap}/日`,
    capFavor: `${icon("heart")}人情 ${cap.favor}`,
    gradeChip,
    html,
    rowCount: rows.length,
  };
}

function legacyHot(s: GameState) {
  const live = frenzyActive(s);
  const fzLeft = frenzyLeftMinutes(s);
  const actsUsed =
    (s.frenzy && s.frenzy.manualDay === absDayOf(s) ? 1 : 0) +
    (shiftUsedToday(s, "serve") ? 1 : 0) +
    (shiftUsedToday(s, "pull") ? 1 : 0);
  const actTag = s.phase === "open" ? ` · 今日动作 ${actsUsed}/3` : "";
  const fzFull = live
    ? `🔥 热卖中 · 还剩 ${fzLeft} 分（人比平时多一倍）${actTag}`
    : `热卖槽 ${Math.round(s.frenzy.gauge)}%（有人排队且满意才涨）${actTag}`;
  const check = frenzyManualCheck(s);
  const label =
    check.block === "ok"
      ? "开热卖"
      : check.block === "short"
        ? `还差 ${check.short}`
        : check.block === "used"
          ? "今天开过"
          : check.block === "cooling"
            ? `冷却 ${check.cooldownLeft} 分`
            : check.block === "live"
              ? "热卖中"
              : check.block === "report"
                ? "结完账再开"
                : "先处理事情";
  const title =
    check.block === "ok"
      ? `槽 ${Math.round(s.frenzy.gauge)}%：现在兑现，来客翻倍半小时（今天只能手动开一次）`
      : check.block === "short"
        ? `槽还差 ${check.short} 点到 ${FRENZY_MANUAL_MIN}%：门口有人排、客人吃得满意才涨`
        : check.block === "used"
          ? "今天已经手动开过一次了 —— 明天再说；攒满会自动触发，那条路照旧"
          : check.block === "cooling"
            ? `刚热卖完，还要 ${check.cooldownLeft} 分钟才重新攒`
            : check.block === "live"
              ? "正在热卖，槽先不涨"
              : check.block === "report"
                ? "打烊单上点「明天继续」之后才能开"
                : check.block === "away"
                  ? "落场结束之后才能开"
                  : "事件弹窗关掉之后才能开";
  return {
    rightSum: `候餐 ${s.flow.customers.filter((c) => c.status === "waiting").length}/${queueMaxOf(s)} · 满意 ${s.flow.lastSatisfaction < 0 ? "--" : s.flow.lastSatisfaction} · 热卖 ${live ? `中 ${fzLeft} 分` : `${Math.round(s.frenzy.gauge)}%`}`,
    fzFull,
    portraitText: live ? `热卖中 ${fzLeft} 分` : `热卖 ${Math.round(s.frenzy.gauge)}%`,
    barWidth: live ? "100%" : `${Math.round(s.frenzy.gauge)}%`,
    className: `frenzy${live ? " live" : ""}`,
    visible: s.phase === "open" && check.block !== "no-state",
    hidden: !(s.phase === "open") || check.block === "no-state",
    label,
    title,
    disabled: !check.ok,
    block: check.block,
  };
}

function vmHot(s: GameState) {
  const wb = classicWorkbench(s);
  const h = wb.left.hot;
  const q = wb.right.queue;
  const sat = wb.right.satisfaction;
  const actsUsed =
    (s.frenzy && s.frenzy.manualDay === absDayOf(s) ? 1 : 0) +
    (shiftUsedToday(s, "serve") ? 1 : 0) +
    (shiftUsedToday(s, "pull") ? 1 : 0);
  const actTag = s.phase === "open" ? ` · 今日动作 ${actsUsed}/3` : "";
  const fzFull = h.live
    ? `🔥 热卖中 · 还剩 ${h.leftMinutes} 分（人比平时多一倍）${actTag}`
    : `热卖槽 ${h.gaugePct}%（有人排队且满意才涨）${actTag}`;
  return {
    rightSum: `候餐 ${q.text} · 满意 ${sat.display} · 热卖 ${h.live ? `中 ${h.leftMinutes} 分` : `${h.gaugePct}%`}`,
    fzFull,
    portraitText: h.statusLabel,
    barWidth: h.live ? "100%" : `${h.gaugePct}%`,
    className: `frenzy${h.live ? " live" : ""}`,
    visible: h.manual.visible,
    hidden: !h.manual.visible,
    label: h.manual.label,
    title: h.manual.title,
    disabled: h.manual.disabled,
    block: h.manual.block,
  };
}

function legacyStove(s: GameState) {
  const bowlSpan = Math.max(0.4, s.flow.serveInterval ?? SERVE_MINUTES * serveMultiplier(s));
  const cool = s.flow.serveCooldown;
  const cooking = cool > 0;
  const progress = cooking ? Math.min(1, Math.max(0, 1 - cool / bowlSpan)) : 0;
  const half = progress >= 0.55;
  const done = progress >= 0.95;
  const steps = [0, 1, 2, 3].map((i) => {
    let st = "";
    if (cooking) {
      if (i <= 1) st = half ? "done" : "on";
      else if (i === 2) st = done ? "done" : half ? "on" : "";
      else st = done ? "on" : "";
    }
    return st;
  });
  const left = Math.max(1, Math.ceil(cool));
  const span = `一碗约 ${bowlSpan.toFixed(1)} 分`;
  const hint = !cooking
    ? `等客落座 · ${span}钟`
    : done
      ? `盛装 · 撒葱花与酸料 · ${s.venue.stoves} 口灶 · ${span}`
      : half
        ? `合煮 · 高汤下锅 · 还要 ${left} 分钟 · ${span}`
        : `炒料 + 煮粉 双锅并行 · 还要 ${left} 分钟 · ${span}`;
  const portrait = !cooking
    ? `等客 · 约${bowlSpan.toFixed(1)}分/碗`
    : done
      ? `盛装 · ${s.venue.stoves}口灶`
      : half
        ? `合煮 · 还要${left}分`
        : `双锅 · 还要${left}分`;
  return {
    nodeClass: steps.map((st) => (st ? `cstep ${st}` : "cstep")),
    lblClass: steps,
    barWidth: cooking ? `${Math.round(progress * 100)}%` : "0%",
    hint,
    portrait,
  };
}

function vmStove(s: GameState) {
  const st = classicWorkbench(s).stove;
  const states = st.steps.map((x) => x.state);
  const half = states[0] === "done";
  const done = states[2] === "done";
  const portrait = !st.cooking
    ? `等客 · 约${st.bowlMinutesText}分/碗`
    : done
      ? `盛装 · ${st.stoves}口灶`
      : half
        ? `合煮 · 还要${st.minutesLeft}分`
        : `双锅 · 还要${st.minutesLeft}分`;
  return {
    nodeClass: states.map((x) => (x === "idle" ? "cstep" : `cstep ${x}`)),
    lblClass: states.map((x) => (x === "idle" ? "" : x)),
    barWidth: `${st.progressPct}%`,
    hint: st.hint,
    portrait,
  };
}

/* ───────────── ① 静态：hud.ts 接线 ───────────── */

describe("MB107′ P1432·S2b · hud.ts 静态接线", () => {
  const renderAt = SRC.indexOf("const render = (s: GameState, score: RecipeScore): void => {");
  const wbAt = SRC.indexOf("const wb = classicWorkbench(s);", renderAt);
  const tail = SRC.slice(wbAt, SRC.indexOf("const setEventNarrative = (key: string", wbAt));
  // 本刀真正改到的四段（候餐/热卖、顾客行、浇头、灶前）；别的段落（如 datahud 的 dataFrenzy）不归本刀管
  const slice = (from: string, to: string): string => {
    const a = tail.indexOf(from);
    const b = tail.indexOf(to, a);
    expect(a, from).toBeGreaterThanOrEqual(0);
    expect(b, to).toBeGreaterThan(a);
    return tail.slice(a, b);
  };
  const migrated = [
    slice("const queueVm = rightVm.queue;", 'const serveCheck = shiftCheck(s, "serve");'),
    slice("const custKey = ", "el.code.textContent"),
    slice("const topSel = new Map(", "if (s.todayCustomers !== lastToday)"),
    slice("const half = stoveVm.steps[0]", "const muted ="),
  ].join("\n");

  it("render 从 wb.right / wb.stove / wb.toppings / wb.left.hot 取值，且旧直读已清", () => {
    expect(renderAt).toBeGreaterThan(0);
    expect(wbAt).toBeGreaterThan(renderAt);
    for (const line of [
      "const rightVm = wb.right;",
      "const stoveVm = wb.stove;",
      "const topVm = wb.toppings;",
      "const hotVm = wb.left.hot;",
      "el.queue.textContent = queueVm.text;",
      "el.queuebar.style.width = `${queueVm.pct}%`;",
      "el.sat.textContent = satVm.display;",
      // 批 MB108′：条宽/状态类改吃 rightVm.satisfactionMeter（旧不钳 / 未知 sat 落 hot 口径在 VM 里逐值保留）
      "el.satbar.style.width = rightVm.satisfactionMeter.width;",
      "el.satbar.className = rightVm.satisfactionMeter.className;",
      // 批 MB108′：等级胶囊改吃 monthReport.gradeChip（VM 内用 contest 日历 + alignMarks.hudGradeChip 同口径）
      "const chip = monthReport.gradeChip;",
      "const gradeChip = `<span class=\"${chip.className}\"${chip.title ? ` title=\"${chip.title}\"` : \"\"}>${icon(\"flag\")}${chip.label}</span>`;",
      "const live = hotVm.live;",
      "const fzLeft = hotVm.leftMinutes;",
      "el.frenzytxt.title = hotVm.tooltip;",
      "el.frenzytxt.textContent = fzPortrait ? hotVm.statusLabel : hotVm.tooltip;",
      "const fzManual = hotVm.manual;",
      "el.fzbtn.hidden = !fzManual.visible;",
      "el.fzbtn.disabled = fzManual.disabled;",
      "el.fzbtn.textContent = fzManual.label;",
      "el.fzbtn.title = fzManual.title;",
      "const rows = rightVm.customers.map((c) => {",
      ": `<div class=\"empty\">${rightVm.emptyText}</div>`;",
      "syncChipXp(topVm.items);",
      "topCount.textContent = topVm.text;",
      "const half = stoveVm.steps[0]?.state === \"done\";",
      "const done = stoveVm.steps[2]?.state === \"done\";",
      "const cookSentence = stoveVm.hint;",
      "const st = stoveVm.steps[i]?.state ?? \"idle\";",
    ]) {
      expect(tail, line).toContain(line);
    }
    for (const banned of [
      "s.flow.customers.filter",
      "queueMaxOf(",
      "s.flow.lastSatisfaction",
      "demandCapOf(",
      "favorOf(",
      "checkGrade(",
      "gc.next?.title",
      "bowlMinutes(",
      "equipServeMultiplier(",
      "serveNow",
      "frenzyActive(",
      "frenzyLeftMinutes(",
      "frenzyManualCheck(",
      "FRENZY_MANUAL_MIN",
      "s.frenzy.gauge",
      "s.flow.serveInterval",
      "s.flow.serveCooldown",
      "s.recipe.toppings",
      "toppingXpOf(",
      "levelOf(",
      "xpWords(",
      "syncChipXp(s)",
      "eatingList",
      "waitingList",
    ]) {
      expect(migrated, banned).not.toContain(banned);
    }
    // 批 MB108′：contest 日历与顾客 tier note 也已迁进 VM，hud 里不再直读
    expect(tail).not.toContain("isContestMonth(s.month)");
    expect(tail).not.toContain("tierById(c.tierId).note");
    expect(tail).toContain("title=\"${c.tierNote}｜点一下听他说句话\"");
    // 批 MB109′：候餐列表重绘 key / data-has-cust 改吃 VM 的原始全量口径
    expect(tail).toContain("const custKey = wb.right.customerRowsKey;");
    expect(tail).toContain("el.custlist.toggleAttribute(\"data-has-cust\", wb.right.hasCustomers);");
    expect(tail).not.toContain("const custKey = s.flow.customers.map(");
    expect(tail).toContain("el.openpill.textContent = isPortrait() ? wb.topbar.openPill.compact : wb.topbar.openPill.wide;");
    expect(tail).toContain("el.econ.title = wb.left.dish.stationTitle;");
  });

  it("旧 import 已删、syncChipXp 不再吃整个 state", () => {
    expect(SRC).toContain('import { classicWorkbench } from "./classicWorkbench";');
    expect(SRC).toContain("const syncChipXp = (items: readonly ClassicToppingRow[]): void => {");
    expect(SRC).not.toMatch(/import\s*\{[^}]*\btoppingXpOf\b/);
    expect(SRC).not.toMatch(/import\s*\{[^}]*\blevelOf\b/);
    expect(SRC).not.toMatch(/import\s*\{[^}]*\bxpWords\b/);
    expect(SRC).not.toMatch(/import\s*\{[^}]*\bqueueMaxOf\b/);
    expect(SRC).not.toMatch(/import\s*\{[^}]*\bcheckGrade\b/);
    expect(SRC).not.toMatch(/import\s*\{[^}]*\bdemandCapOf\b/);
    expect(SRC).not.toMatch(/import\s*\{[^}]*\bbowlMinutes\b/);
    expect(SRC).not.toContain("toppingXpOf(game, id)");
  });
});

/* ───────────── ② 只读：VM 不改 state ───────────── */

describe("MB107′ P1432·S2b · classicWorkbench 只读", () => {
  it("完整状态调用前后逐位相等（含顾客/浇头/热卖/灶前）", () => {
    const s = richState();
    const before = clone(s);
    void classicWorkbench(s);
    expect(s).toEqual(before);
  });

  it("缺 ingredientXp 的老态：VM 不补写 {}；旧 toppingXpOf 会写（迁移动机）", () => {
    const s = fresh(21);
    delete (s as unknown as Record<string, unknown>).ingredientXp;
    const before = clone(s);
    void classicWorkbench(s);
    expect(s).toEqual(before);
    expect("ingredientXp" in (s as unknown as Record<string, unknown>)).toBe(false);

    const legacyState = fresh(22);
    delete (legacyState as unknown as Record<string, unknown>).ingredientXp;
    expect(toppingXpOf(legacyState, TOPPINGS[0].id)).toBe(0);
    expect("ingredientXp" in (legacyState as unknown as Record<string, unknown>)).toBe(true);
  });

  it("退化输入（空对象）也不抛错、不改对象", () => {
    const s = {} as GameState;
    expect(() => classicWorkbench(s)).not.toThrow();
    expect(Object.keys(s)).toEqual([]);
  });
});

/* ───────────── ③ 运行时：逐字一致 ───────────── */

describe("MB107′ P1432·S2b · 候餐 / 满意 / 产能 / 段位牌 / 热卖逐字一致", () => {
  it("richState 与多个满意度档位一致（-1/0/35/39/40/58/59/60/100）", () => {
    const s = richState();
    for (const sat of [-1, 0, 35, 39, 40, 58, 59, 60, 100]) {
      s.flow.lastSatisfaction = sat;
      expect(vmRight(s), `sat=${sat}`).toEqual(legacyRight(s));
      // 钉住覆盖：状态类真的走到了三档
      if (sat < 40) expect(vmRight(s).satClass).toBe("hot");
      else if (sat < 60) expect(vmRight(s).satClass).toBe("warm");
      else expect(vmRight(s).satClass).toBe("");
    }
    // 未知 sat=-1 旧行为就是 "hot"（VM tone 是 unknown，HUD 不改这个旧语义）
    s.flow.lastSatisfaction = -1;
    expect(vmRight(s).satClass).toBe("hot");
    expect(classicWorkbench(s).right.satisfaction.tone).toBe("unknown");
  });

  it("队列条宽非整除（2/6 等）与超量一致，VM pct 与旧表达式逐字相同", () => {
    for (const n of [0, 1, 2, 3, 5]) {
      const s = richState();
      s.flow.customers = Array.from({ length: n }, (_, i) =>
        cust({ id: 200 + i, status: "waiting", archetypeId: "student", tier: "passer" }),
      );
      expect(vmRight(s), `waiting=${n}`).toEqual(legacyRight(s));
      expect(vmRight(s).queueText).toBe(`${n}/${queueMaxOf(s)}`);
    }
  });

  it("顾客行：先吃后等、至多 6 行、常客/档位/嫌贵/空态逐字一致", () => {
    // 满员混合：richState 有 5 等 2 吃 = 7 人 → 截到 6 行、吃的排前面
    const s = richState();
    s.price = 40; // 让至少一位 short=true（嫌贵）
    const vm = vmRight(s);
    expect(vm).toEqual(legacyRight(s));
    expect(vm.rowCount).toBe(6);
    expect(vm.html).toContain('class="tag eating');
    expect(vm.html).toContain(" reg\">常<");
    expect(vm.html).toContain(" short\"");
    expect(vm.html).toContain(">嫌贵<");
    expect(vm.html.indexOf('data-uid="102"')).toBeLessThan(vm.html.indexOf('data-uid="101"'));

    // 空态两分支
    const e1 = fresh(31);
    e1.flow.customers = [];
    e1.todayCustomers = 0;
    expect(vmRight(e1)).toEqual(legacyRight(e1));
    expect(vmRight(e1).html).toBe('<div class="empty">开门后顾客会排到这里</div>');
    e1.todayCustomers = 4;
    expect(vmRight(e1)).toEqual(legacyRight(e1));
    expect(vmRight(e1).html).toBe('<div class="empty">今日已接待 4 位</div>');
  });

  it("热卖槽：live / 非 live / 多种 gauge（含 0、62.5、100）逐字一致", () => {
    const states: GameState[] = [];
    const a = richState();
    states.push(a);
    const g = richState();
    g.frenzy.gauge = 0;
    g.flow.lastSatisfaction = -1;
    states.push(g);
    const frac = richState();
    frac.frenzy.gauge = 62.5;
    states.push(frac);
    const full = richState();
    full.frenzy.gauge = 100;
    states.push(full);
    const live = richState();
    live.phase = "open";
    live.frenzy.until = absMinuteOf(live) + 17;
    states.push(live);

    for (const s of states) {
      expect(vmHot(s)).toEqual(legacyHot(s));
      expect(vmRight(s)).toEqual(legacyRight(s));
    }
    // live 时真的走 live 分支
    const h = vmHot(live);
    expect(h.portraitText).toBe("热卖中 17 分");
    expect(h.barWidth).toBe("100%");
    expect(h.className).toBe("frenzy live");
    // 非 live 小数 gauge：Math.round(62.5)=63
    expect(vmHot(frac).portraitText).toBe("热卖 63%");
  });

  it("手动开热卖按钮：short / ok / used / cooling / live / report 六种 block 的 visible/disabled/label/title 逐字一致", () => {
    const short = richState(); // FRENZY_MANUAL_MIN = 25：gauge 10 → short（还差 15）
    short.frenzy.gauge = 10;
    const ok = richState();
    ok.frenzy.gauge = 100;
    const used = richState();
    used.frenzy.gauge = 100;
    used.frenzy.manualDay = absDayOf(used);
    const cooling = richState();
    cooling.frenzy.gauge = 100;
    cooling.frenzy.restUntil = absMinuteOf(cooling) + 7;
    const live = richState();
    live.frenzy.until = absMinuteOf(live) + 9;
    const report = richState();
    (report as GameState & { dayReport?: unknown }).dayReport = { month: 0, day: 1 };

    for (const [name, s] of [
      ["short", short],
      ["ok", ok],
      ["used", used],
      ["cooling", cooling],
      ["live", live],
      ["report", report],
    ] as const) {
      const vm = vmHot(s);
      const lg = legacyHot(s);
      expect(vm.block, name).toBe(lg.block);
      expect(vm, name).toEqual(lg);
    }
    expect(vmHot(short).block).toBe("short");
    expect(vmHot(ok).block).toBe("ok");
    expect(vmHot(used).block).toBe("used");
    expect(vmHot(cooling).block).toBe("cooling");
    expect(vmHot(live).block).toBe("live");
    expect(vmHot(report).block).toBe("report");
    expect(vmHot(short).label).toBe("还差 15");
    // 非营业期：hidden（VM visible=false / 旧 hidden=true）
    const closed = richState();
    closed.phase = "setup";
    expect(vmHot(closed).visible).toBe(false);
    expect(vmHot(closed).hidden).toBe(legacyHot(closed).hidden);
  });

  it("缺 frenzy 的退化态：按钮隐藏一致；title 的 VM 空串 vs 旧默认句为已知差异", () => {
    const s = fresh(41);
    delete (s as unknown as Record<string, unknown>).frenzy;
    const vm = vmHot(s);
    // 旧 hud 的 fzbtn.title 在 block==="no-state" 时落默认句（legacyHot 顶层会碰 s.frenzy.gauge 会抛，
    // 所以这里只复刻按钮那一小段）
    const check = frenzyManualCheck(s);
    const lgHidden = !(s.phase === "open") || check.block === "no-state";
    expect(vm.block).toBe("no-state");
    expect(vm.visible).toBe(false);
    expect(vm.hidden).toBe(true);
    expect(lgHidden).toBe(true);
    expect(vm.title).toBe("");
    expect(check.block).toBe("no-state");
    // 旧写的默认句（缺 frenzy 时模拟：不碰 s.frenzy）
    const legacyDefaultTitle =
      check.block === "ok" || check.block === "short" || check.block === "used" || check.block === "cooling" ||
      check.block === "live" || check.block === "report" || check.block === "away"
        ? ""
        : "事件弹窗关掉之后才能开";
    expect(legacyDefaultTitle).toBe("事件弹窗关掉之后才能开");
    expect(vm.title).not.toBe(legacyDefaultTitle);
  });
});

describe("MB107′ P1432·S2b · 灶前逐字一致", () => {
  it("四步 class / 进度条 / hint / 竖屏短句：空闲与 0.1/0.5/0.7/0.96/0.99 进度一致", () => {
    const s = richState();
    s.flow.serveInterval = 2.5;
    s.venue.stoves = 3;
    for (const cool of [0, -1, 2.5, 2.2, 1.25, 0.75, 0.1, 0.025]) {
      s.flow.serveCooldown = cool;
      expect(vmStove(s), `cool=${cool}`).toEqual(legacyStove(s));
    }
    // 钉住覆盖：half 与 done 边界都走过
    s.flow.serveCooldown = 0.75; // progress = 70%
    expect(vmStove(s).nodeClass).toEqual(["cstep done", "cstep done", "cstep on", "cstep"]);
    expect(vmStove(s).lblClass).toEqual(["done", "done", "on", ""]);
    s.flow.serveCooldown = 0.1;
    expect(vmStove(s).nodeClass).toEqual(["cstep done", "cstep done", "cstep done", "cstep on"]);
    expect(vmStove(s).lblClass).toEqual(["done", "done", "done", "on"]);
    expect(vmStove(s).portrait).toBe("盛装 · 3口灶");
    s.flow.serveCooldown = 0;
    expect(vmStove(s).nodeClass).toEqual(["cstep", "cstep", "cstep", "cstep"]);
    expect(vmStove(s).barWidth).toBe("0%");
  });

  it("serveInterval 缺省走 SERVE_MINUTES × serveMultiplier 回退，结果一致", () => {
    const s = richState();
    delete s.flow.serveInterval;
    expect(serveMultiplier(s)).toBeGreaterThan(0);
    for (const cool of [0, 3.2, 1.4, 0.3]) {
      s.flow.serveCooldown = cool;
      expect(vmStove(s), `cool=${cool}`).toEqual(legacyStove(s));
    }
    // 默认锅时长为 6.0 分 → 竖屏等客短句
    s.flow.serveCooldown = 0;
    expect(vmStove(s).portrait).toBe(`等客 · 约${(SERVE_MINUTES * serveMultiplier(s)).toFixed(1)}分/碗`);
  });
});

describe("MB107′ P1432·S2b · 浇头选中 / 计数 / 熟练度逐字一致 + 退化留证", () => {
  const legacyChip = (s: GameState) => {
    const selected = new Set(s.recipe.toppings);
    const on: Record<string, boolean> = {};
    for (const t of TOPPINGS) on[t.id] = selected.has(t.id);
    return { on, count: `${selected.size}/${TOPPINGS.length}` };
  };
  const vmChip = (s: GameState) => {
    const items = classicWorkbench(s).toppings.items;
    const on: Record<string, boolean> = {};
    for (const it of items) on[it.id] = it.selected;
    return { on, count: classicWorkbench(s).toppings.text };
  };

  it("正常选中集合（空 / 单点 / 多点）chip on 与计数一致", () => {
    for (const picked of [[], [TOPPINGS[0].id], [TOPPINGS[1].id, TOPPINGS[3].id], TOPPINGS.map((t) => t.id)]) {
      const s = fresh(51);
      s.recipe.toppings = picked;
      expect(vmChip(s), `picked=${picked.join(",")}`).toEqual(legacyChip(s));
    }
    const full = fresh(52);
    full.recipe.toppings = TOPPINGS.map((t) => t.id);
    expect(vmChip(full).count).toBe(`${TOPPINGS.length}/${TOPPINGS.length}`);
  });

  it("熟练度角标 / 等级名 / title：xp=0/40/160/420 逐字一致（levelOf / xpWords / nextStep 同源）", () => {
    for (const xp of [0, 40, 160, 420]) {
      const s = fresh(53);
      s.ingredientXp = { [TOPPINGS[0].id]: xp };
      const t = TOPPINGS[0];
      const lgXp = toppingXpOf(s, t.id);
      const lgLevel = levelOf(lgXp);
      const lgBadge = lgLevel > 0 ? `${lgLevel}` : "";
      const lgNext = nextStep(lgXp);
      const src = t.source?.[0];
      const lgTitle =
        `${t.name}｜${t.tags.join("/")} · 料钱 ¥${t.cost}｜${xpWords(lgLevel)}（做过 ${lgXp} 碗` +
        `${lgNext === null ? "，已经拿手" : `，再做 ${lgNext} 碗升一级`}）` +
        `${src ? `｜出处：${src.label}「${src.quote}」` : ""}${t.note ? `｜${t.note}` : ""}`;

      const vmItem = classicWorkbench(s).toppings.items.find((i) => i.id === t.id)!;
      const vmNext = nextStep(vmItem.xp);
      const vmTitle =
        `${t.name}｜${t.tags.join("/")} · 料钱 ¥${t.cost}｜${vmItem.levelText}（做过 ${vmItem.xp} 碗` +
        `${vmNext === null ? "，已经拿手" : `，再做 ${vmNext} 碗升一级`}）` +
        `${src ? `｜出处：${src.label}「${src.quote}」` : ""}${t.note ? `｜${t.note}` : ""}`;
      expect(vmItem.badge, `xp=${xp}`).toBe(lgBadge);
      expect(vmItem.level, `xp=${xp}`).toBe(lgLevel);
      expect(vmItem.levelText, `xp=${xp}`).toBe(xpWords(lgLevel));
      expect(vmTitle, `xp=${xp}`).toBe(lgTitle);
    }
    // 钉住没走 VM.level 反而用旧 levelOf：160 碗恰好是 2 级
    const s = fresh(54);
    s.ingredientXp = { [TOPPINGS[0].id]: 160 };
    const item = classicWorkbench(s).toppings.items[0];
    expect(item.level).toBe(2);
    expect(item.badge).toBe("2");
    expect(item.levelText).toBe("熟练");
  });

  it("退化留证：非法 id 时旧 new Set size ≠ VM selectedCount；重复 id 两边同为去重（正常 recipe 不可达）", () => {
    const dup = fresh(55);
    dup.recipe.toppings = [TOPPINGS[0].id, TOPPINGS[0].id];
    expect(legacyChip(dup).count).toBe(`1/${TOPPINGS.length}`);
    expect(vmChip(dup).count).toBe(`1/${TOPPINGS.length}`);

    const bad = fresh(56);
    bad.recipe.toppings = ["not-a-topping"];
    expect(legacyChip(bad).count).toBe(`1/${TOPPINGS.length}`);
    expect(vmChip(bad).count).toBe(`0/${TOPPINGS.length}`);
  });
});
