import { describe, expect, it } from "vitest";
import { CUSTOMER_ARCHETYPES } from "../src/data/customers";
import { tierById } from "../src/data/guest-tier";
import { TOPPINGS } from "../src/data/ingredients";
import { LIKES_TOTAL } from "../src/sim/collection";
import { SERVE_MINUTES, priceTolerance } from "../src/sim/customer";
import { dishNameOf, scoreOf } from "../src/sim/dish";
import { absMinuteOf, frenzyLeftMinutes, frenzyManualCheck } from "../src/sim/frenzy";
import { MAX_GRADE, checkGrade } from "../src/sim/grade";
import { tierBudgetPct } from "../src/sim/guest-tier";
import { favoriteArchetypes } from "../src/sim/regulars";
import { SHOP_CLOSE_LABEL, SHOP_OPEN_LABEL, clockOf } from "../src/sim/shop-hours";
import { serveMultiplier } from "../src/sim/staff";
import { createInitialState, type GameState, type QueueCustomer } from "../src/sim/state";
import { levelOf, xpWords } from "../src/sim/topping-xp";
import { nextTrophies } from "../src/sim/trophies";
import { queueMaxOf } from "../src/sim/unlocks";
import { classicWorkbench } from "../src/ui/classicWorkbench";

/** 固定夹具：初始存档（phase:"setup"），每个用例各取一份，互不共享可变状态。 */
function fresh(seed = 11): GameState {
  return createInitialState("mb104-workbench", seed);
}

function customer(
  id: number,
  archetypeId: string,
  status: "waiting" | "eating",
  tier: string,
  regular = false,
): QueueCustomer {
  return {
    id,
    archetypeId,
    dishId: 0,
    status,
    elapsed: status === "eating" ? 3 : 0,
    waited: status === "waiting" ? 2 : 1,
    patience: 20,
    satisfaction: -1,
    regular,
    tier,
    survey: 0,
  };
}

describe("MB104′ P1432·S1 · classic 工作台只读视图模型", () => {
  it("空 state 与初始 state 都不抛错，五区字段完整；空 state 不会被偷偷补字段", () => {
    const empty = {} as GameState;
    const keysBefore = Object.keys(empty);
    const vmEmpty = classicWorkbench(empty);

    // 纯读：没给空对象补 ingredientXp 之类的字段（toppingXpOf 会写 state，这里没走它）
    expect(Object.keys(empty)).toEqual(keysBefore);

    expect(vmEmpty.topbar.shopName).toBe("老友粉店");
    expect(vmEmpty.topbar.shopNamed).toBe(false);
    expect(vmEmpty.topbar.date.clock).toBe("06:00");
    expect(vmEmpty.topbar.stats.cash).toBe(0);
    expect(vmEmpty.topbar.stats.customerLoadPct).toBe(0);

    expect(vmEmpty.left.trends.map((r) => r.key)).toEqual(["sourBamboo", "douchi", "porkOffal", "broth"]);
    expect(vmEmpty.left.dish.ok).toBe(false);
    expect(vmEmpty.left.dish.total).toBe(0);
    expect(vmEmpty.left.dish.bars.map((b) => b.key)).toEqual(["total", "soup", "noodle", "charm"]);
    expect(vmEmpty.left.monthReport.revenue).toBe(0);
    expect(vmEmpty.left.monthReport.satisfactionAvg).toBeNull();
    expect(vmEmpty.left.hot.gauge).toBe(0);
    expect(vmEmpty.left.hot.manual.visible).toBe(false);

    expect(vmEmpty.right.customers).toEqual([]);
    expect(vmEmpty.right.queue.waiting).toBe(0);
    expect(vmEmpty.right.emptyText).toBe("开门后顾客会排到这里");
    expect(vmEmpty.right.satisfaction.tone).toBe("unknown");

    expect(vmEmpty.stove.cooking).toBe(false);
    expect(vmEmpty.stove.steps.map((x) => x.state)).toEqual(["idle", "idle", "idle", "idle"]);
    expect(vmEmpty.toppings.items).toHaveLength(TOPPINGS.length);
    expect(vmEmpty.toppings.selectedCount).toBe(0);

    const s = fresh();
    const vm = classicWorkbench(s);
    expect(vm.left.dish.ok).toBe(true);
    expect(vm.left.dish.name).toBe(dishNameOf(s));
    expect(vm.stove.steps.map((x) => x.label)).toEqual(["炒料", "煮粉", "合煮", "出餐"]);
    expect(vm.toppings.items.map((x) => x.id)).toEqual(TOPPINGS.map((t) => t.id));
    expect(vm.topbar.stats.gradeMax).toBe(MAX_GRADE);
  });

  it("topbar：日期/现金/评价/客流/常客/喜好/员工/今日进账与 state 一致，时钟按相位切换", () => {
    const s = fresh();
    s.shopName = "";
    s.cash = 1234.56;
    s.reputation = 3.4;
    s.todayCustomers = 12;
    s.capacity = 40;
    s.gradeLevel = 2;
    s.collection.likes = ["a", "b", "c"];
    s.month = 26; // 0-based：第 3 年 3 月
    s.day = 17;
    s.phase = "open";
    s.flow.minuteOfDay = 47; // 06:00 + 47×4 分 = 09:08
    s.flow.servedToday = 9;
    s.flow.revenueToday = 234.6;
    s.flow.lostToday = 3;

    const vm = classicWorkbench(s);
    const t = vm.topbar;

    expect(t.shopName).toBe("老友粉店");
    expect(t.shopNamed).toBe(false);
    expect(t.phase).toBe("open");
    expect(t.date).toEqual({
      year: 3,
      month: 3,
      day: 17,
      clock: "09:08",
      label: "第3年3月17日 09:08",
    });

    expect(t.stats.cash).toBe(1234.56);
    expect(t.stats.cashText).toBe("¥1,235");
    expect(t.stats.reputation).toBe(3.4);
    expect(t.stats.reputationStars).toBe("★★★☆☆");
    expect(t.stats.reputationText).toBe("3.4");
    expect(t.stats.gradeLevel).toBe(2);
    expect(t.stats.gradeMax).toBe(MAX_GRADE);
    expect(t.stats.todayCustomers).toBe(12);
    expect(t.stats.capacity).toBe(40);
    expect(t.stats.customerLoadPct).toBeCloseTo(30, 10);
    expect(t.stats.likes).toBe(3);
    expect(t.stats.likesTotal).toBe(LIKES_TOTAL);
    expect(t.stats.likesText).toBe(`3/${LIKES_TOTAL}`);
    expect(t.stats.regulars).toBe(favoriteArchetypes(s).length);
    expect(t.stats.staffCount).toBe(s.staff.roster.length);

    expect(t.today).toEqual({
      served: 9,
      lost: 3,
      revenue: 234.6,
      revenueText: "¥235",
    });

    // 起名后直接用店名
    s.shopName = "阿莫老友粉";
    expect(classicWorkbench(s).topbar.shopName).toBe("阿莫老友粉");
    expect(classicWorkbench(s).topbar.shopNamed).toBe(true);

    // prep → 固定 06:00；closing → 打烊钟；其它相位才看 minuteOfDay
    s.phase = "prep";
    expect(classicWorkbench(s).topbar.date.clock).toBe(SHOP_OPEN_LABEL);
    expect(classicWorkbench(s).topbar.date.label).toBe(`第3年3月17日 ${SHOP_OPEN_LABEL}`);
    s.phase = "closing";
    expect(classicWorkbench(s).topbar.date.clock).toBe(SHOP_CLOSE_LABEL);
    s.phase = "setup";
    expect(classicWorkbench(s).topbar.date.clock).toBe(clockOf(47));
  });

  it("左区：热潮/今日牌/月报/下一目标与 state 及源函数逐项一致（不照抄 V6 样张数字）", () => {
    const s = fresh();
    s.trend.sourBamboo = 72;
    s.trend.douchi = 45;
    s.trend.porkOffal = 20;
    s.trend.broth = 60;
    s.monthRevenue = 820;
    s.monthTarget = 1000;
    s.monthServed = 33;
    s.monthLost = 4;
    s.monthWages = 120;
    s.monthSatSum = 248;
    s.monthSatCount = 4;
    s.gradeLevel = 3;

    const vm = classicWorkbench(s);

    expect(vm.left.trends.map((r) => [r.key, r.label, r.value, r.tone, r.pctText])).toEqual([
      ["sourBamboo", "酸笋", 72, "hot", "72%"],
      ["douchi", "豆豉", 45, "warm", "45%"],
      ["porkOffal", "猪杂", 20, "calm", "20%"],
      ["broth", "老友汤", 60, "hot", "60%"],
    ]);

    const sc = scoreOf(s);
    expect(vm.left.dish.ok).toBe(true);
    expect(vm.left.dish.name).toBe(dishNameOf(s));
    expect(vm.left.dish.price).toBe(s.price);
    expect(vm.left.dish.priceText).toBe(`¥${s.price}`);
    expect(vm.left.dish.total).toBe(sc.total);
    expect(vm.left.dish.grade).toBe(sc.grade);
    expect(vm.left.dish.soup).toBe(sc.soup);
    expect(vm.left.dish.noodle).toBe(sc.noodle);
    expect(vm.left.dish.charm).toBe(sc.charm);
    expect(vm.left.dish.storeScore).toBe(sc.storeScore);
    expect(vm.left.dish.cost).toBe(sc.cost);
    expect(vm.left.dish.margin).toBe(sc.margin);
    expect(vm.left.dish.bars).toEqual([
      { key: "total", label: "味道", value: sc.total, pct: Math.min(100, sc.total) },
      { key: "soup", label: "汤", value: sc.soup, pct: Math.min(100, sc.soup) },
      { key: "noodle", label: "粉", value: sc.noodle, pct: Math.min(100, sc.noodle) },
      { key: "charm", label: "魅力", value: sc.charm, pct: Math.min(100, sc.charm) },
    ]);

    const mr = vm.left.monthReport;
    expect(mr.monthIndex).toBe(0);
    expect(mr.revenue).toBe(820);
    expect(mr.revenueText).toBe("¥820");
    expect(mr.target).toBe(1000);
    expect(mr.targetText).toBe("¥1,000");
    expect(mr.progressPct).toBeCloseTo(82, 10);
    expect(mr.progressText).toBe("82%");
    expect(mr.served).toBe(33);
    expect(mr.lost).toBe(4);
    expect(mr.wages).toBe(120);
    expect(mr.satisfactionAvg).toBe(62);
    expect(mr.gradeLevel).toBe(3);
    expect(mr.gradeMax).toBe(MAX_GRADE);

    const gc = checkGrade(s);
    expect(mr.grade).toEqual({
      current: gc.current,
      ready: gc.ready,
      nextTitle: gc.next?.title ?? "",
      shortCustomers: gc.shortCustomers,
      shortCash: gc.shortCash,
    });

    const ach = nextTrophies(s, 2);
    expect(mr.trophies.map((t) => [t.id, t.name, t.earned, t.cur, t.target, t.progressText, t.display])).toEqual(
      ach.map((v) => [
        v.def.id,
        v.def.name,
        v.earned,
        v.cur,
        v.target,
        v.progressText,
        v.earned ? "已达成" : v.progressText,
      ]),
    );
    for (const t of mr.trophies) {
      expect(t.pct).toBeGreaterThanOrEqual(0);
      expect(t.pct).toBeLessThanOrEqual(100);
    }

    // 超参考线时进度条钳在 100（参考线不判定成败，这里只做宽度口径）
    s.monthRevenue = 1500;
    expect(classicWorkbench(s).left.monthReport.progressPct).toBe(100);
  });

  it("热卖：live/gauge/倒计时与手动按钮文案全部由 state.frenzy 与 frenzyManualCheck 驱动", () => {
    const s = fresh();
    s.phase = "open";
    s.frenzy.gauge = 61.4;

    let vm = classicWorkbench(s);
    expect(vm.left.hot.gauge).toBe(61.4);
    expect(vm.left.hot.gaugePct).toBe(61);
    expect(vm.left.hot.gaugeText).toBe("61%");
    expect(vm.left.hot.live).toBe(false);
    expect(vm.left.hot.statusLabel).toBe("热卖 61%");
    expect(vm.left.hot.barPct).toBe(61);

    const chk = frenzyManualCheck(s);
    expect(chk.ok).toBe(true);
    expect(vm.left.hot.manual.ok).toBe(true);
    expect(vm.left.hot.manual.block).toBe(chk.block);
    expect(vm.left.hot.manual.label).toBe("开热卖");
    expect(vm.left.hot.manual.visible).toBe(true);
    expect(vm.left.hot.manual.disabled).toBe(false);

    // 热卖进行中
    s.frenzy.until = absMinuteOf(s) + 12;
    vm = classicWorkbench(s);
    expect(vm.left.hot.live).toBe(true);
    expect(vm.left.hot.leftMinutes).toBe(frenzyLeftMinutes(s));
    expect(vm.left.hot.leftMinutes).toBe(12);
    expect(vm.left.hot.statusLabel).toBe("热卖中 12 分");
    expect(vm.left.hot.barPct).toBe(100);
    expect(vm.left.hot.manual.block).toBe("live");
    expect(vm.left.hot.manual.label).toBe("热卖中");
    expect(vm.left.hot.manual.title).toBe("正在热卖，槽先不涨");
    expect(vm.left.hot.manual.disabled).toBe(true);

    // 槽不够：还差 25 - 10 = 15
    s.frenzy.until = -1;
    s.frenzy.gauge = 10;
    vm = classicWorkbench(s);
    expect(vm.left.hot.live).toBe(false);
    expect(vm.left.hot.statusLabel).toBe("热卖 10%");
    expect(vm.left.hot.manual.block).toBe("short");
    expect(vm.left.hot.manual.short).toBe(15);
    expect(vm.left.hot.manual.label).toBe("还差 15");
    expect(vm.left.hot.manual.disabled).toBe(true);

    // 非营业相位：按钮隐藏（判据仍在 sim，界面只翻译）
    s.phase = "prep";
    expect(classicWorkbench(s).left.hot.manual.visible).toBe(false);
    s.phase = "open";
    expect(classicWorkbench(s).left.hot.manual.visible).toBe(true);
  });

  it("右区：候餐在吃在前/候餐在后、上限与钱包算术同 hud、满意度与空态由 state 驱动", () => {
    const s = fresh();
    s.phase = "open";
    s.price = 12;
    const arch1 = CUSTOMER_ARCHETYPES[0]!;
    const arch2 = CUSTOMER_ARCHETYPES[1]!;
    s.flow.lastSatisfaction = 55;
    s.flow.customers = [
      customer(101, arch1.id, "waiting", "picky", false),
      customer(102, arch2.id, "eating", "passer", true),
      customer(103, arch1.id, "waiting", "neighbor", false),
    ];

    const vm = classicWorkbench(s);
    const r = vm.right;
    const tol = priceTolerance(scoreOf(s).total);

    expect(r.queue.waiting).toBe(2);
    expect(r.queue.eating).toBe(1);
    expect(r.queue.max).toBe(queueMaxOf(s));
    expect(r.queue.text).toBe(`2/${queueMaxOf(s)}`);
    expect(r.queue.pct).toBeCloseTo(Math.min(100, (2 / Math.max(1, queueMaxOf(s))) * 100), 10);
    expect(r.totalInShop).toBe(3);
    expect(r.regularsInShop).toBe(1);
    expect(r.knownRegulars).toBe(favoriteArchetypes(s).length);

    // 在吃的排前面，候餐按原顺序
    expect(r.customers.map((c) => c.id)).toEqual([102, 101, 103]);

    const rowEat = r.customers[0]!;
    expect(rowEat.name).toBe(arch2.name);
    expect(rowEat.status).toBe("eating");
    expect(rowEat.statusLabel).toBe("吃");
    expect(rowEat.regular).toBe(true);
    expect(rowEat.tag).toBe("常");
    expect(rowEat.tierId).toBe("passer");
    expect(rowEat.tierWord).toBe(tierById("passer").word);
    expect(rowEat.tierName).toBe(tierById("passer").name);
    expect(rowEat.wallet).toBe(Math.round(arch2.budget * tol * tierBudgetPct(tierById("passer"))));
    expect(rowEat.short).toBe(rowEat.wallet < s.price);
    expect(rowEat.detail).toBe(rowEat.short ? "嫌贵" : arch2.note);
    expect(rowEat.elapsed).toBe(3);
    expect(rowEat.waited).toBe(1);

    const rowWait = r.customers[1]!;
    expect(rowWait.status).toBe("waiting");
    expect(rowWait.statusLabel).toBe("等");
    expect(rowWait.regular).toBe(false);
    expect(rowWait.tag).toBe("等");
    expect(rowWait.tierId).toBe("picky");
    expect(rowWait.tierName).toBe(tierById("picky").name);
    expect(rowWait.wallet).toBe(Math.round(arch1.budget * tol * tierBudgetPct(tierById("picky"))));
    expect(rowWait.short).toBe(rowWait.wallet < s.price);
    expect(rowWait.detail).toBe(rowWait.short ? "嫌贵" : arch1.note);

    // 满意度
    expect(r.satisfaction).toEqual({ value: 55, known: true, display: "55", pct: 55, tone: "mid" });
    s.flow.lastSatisfaction = 30;
    expect(classicWorkbench(s).right.satisfaction.tone).toBe("low");
    s.flow.lastSatisfaction = 80;
    expect(classicWorkbench(s).right.satisfaction.tone).toBe("ok");

    // 容量胶囊（真实值）
    expect(r.capacity.seats).toBe(s.venue.seats);
    expect(r.capacity.stoveCapacity).toBe(s.capacity);
    expect(r.capacity.favor).toBe(Math.max(0, Math.round(s.favor)));
    expect(r.capacity.serveMinutes).toBeGreaterThan(0);
    expect(r.capacity.serveMinutesText).toBe(r.capacity.serveMinutes.toFixed(1));
    expect(r.emptyText).toBe("");

    // 8 位：在吃 3 在前 → 只取前 6 行
    s.flow.customers = Array.from({ length: 8 }, (_, i) =>
      customer(200 + i, arch1.id, i < 3 ? "eating" : "waiting", "neighbor"),
    );
    const capped = classicWorkbench(s).right;
    expect(capped.totalInShop).toBe(8);
    expect(capped.customers.map((c) => c.id)).toEqual([200, 201, 202, 203, 204, 205]);

    // 空态：没客人时按今日是否已接待给一句
    s.flow.customers = [];
    s.flow.lastSatisfaction = -1;
    s.todayCustomers = 0;
    const emptyVm = classicWorkbench(s);
    expect(emptyVm.right.customers).toEqual([]);
    expect(emptyVm.right.emptyText).toBe("开门后顾客会排到这里");
    expect(emptyVm.right.satisfaction).toMatchObject({ known: false, display: "--", pct: 0, tone: "unknown" });
    s.todayCustomers = 4;
    expect(classicWorkbench(s).right.emptyText).toBe("今日已接待 4 位");
  });

  it("灶前：progress/步骤态/提示句随 serveCooldown 与 serveInterval 走 55%/95% 边界", () => {
    const s = fresh();
    s.phase = "open";
    s.flow.serveInterval = 10;
    s.flow.serveCooldown = 0;

    let vm = classicWorkbench(s);
    expect(vm.stove.cooking).toBe(false);
    expect(vm.stove.progress).toBe(0);
    expect(vm.stove.progressPct).toBe(0);
    expect(vm.stove.steps.map((x) => x.state)).toEqual(["idle", "idle", "idle", "idle"]);
    expect(vm.stove.minutesLeft).toBe(0);
    expect(vm.stove.stageLabel).toBe("等客落座");
    expect(vm.stove.bowlMinutes).toBe(10);
    expect(vm.stove.bowlMinutesText).toBe("10.0");
    expect(vm.stove.hint).toBe("等客落座 · 一碗约 10.0 分钟");

    // 刚起锅（progress 0）：前两步亮，合煮/出餐未开始
    s.flow.serveCooldown = 10;
    vm = classicWorkbench(s);
    expect(vm.stove.cooking).toBe(true);
    expect(vm.stove.progress).toBe(0);
    expect(vm.stove.steps.map((x) => x.state)).toEqual(["on", "on", "idle", "idle"]);
    expect(vm.stove.stageLabel).toBe("炒料·煮粉");
    expect(vm.stove.minutesLeft).toBe(10);
    expect(vm.stove.hint).toBe("炒料 + 煮粉 双锅并行 · 还要 10 分钟 · 一碗约 10.0 分");

    // progress 0.45 < 0.55：仍双锅；left = ceil(5.5) = 6
    s.flow.serveCooldown = 5.5;
    vm = classicWorkbench(s);
    expect(vm.stove.progress).toBeCloseTo(0.45, 10);
    expect(vm.stove.progressPct).toBe(45);
    expect(vm.stove.steps.map((x) => x.state)).toEqual(["on", "on", "idle", "idle"]);
    expect(vm.stove.minutesLeft).toBe(6);

    // progress 0.60 ≥ 0.55：合煮亮，前两步 done
    s.flow.serveCooldown = 4;
    vm = classicWorkbench(s);
    expect(vm.stove.progress).toBeCloseTo(0.6, 10);
    expect(vm.stove.progressPct).toBe(60);
    expect(vm.stove.steps.map((x) => x.state)).toEqual(["done", "done", "on", "idle"]);
    expect(vm.stove.stageLabel).toBe("合煮");
    expect(vm.stove.minutesLeft).toBe(4);
    expect(vm.stove.hint).toBe("合煮 · 高汤下锅 · 还要 4 分钟 · 一碗约 10.0 分");

    // progress 0.96 ≥ 0.95：出餐亮，前三步 done
    s.flow.serveCooldown = 0.4;
    vm = classicWorkbench(s);
    expect(vm.stove.progress).toBeCloseTo(0.96, 10);
    expect(vm.stove.progressPct).toBe(96);
    expect(vm.stove.steps.map((x) => x.state)).toEqual(["done", "done", "done", "on"]);
    expect(vm.stove.stageLabel).toBe("出餐");
    expect(vm.stove.minutesLeft).toBe(1);
    expect(vm.stove.stoves).toBe(s.venue.stoves);
    expect(vm.stove.hint).toBe(`盛装 · 撒葱花与酸料 · ${s.venue.stoves} 口灶 · 一碗约 10.0 分`);

    // 回到空闲
    s.flow.serveCooldown = 0;
    vm = classicWorkbench(s);
    expect(vm.stove.cooking).toBe(false);
    expect(vm.stove.steps.map((x) => x.state)).toEqual(["idle", "idle", "idle", "idle"]);

    // 没写 serveInterval 时退回 SERVE_MINUTES × serveMultiplier(state)，与 hud 同源
    const s2 = fresh();
    s2.flow.serveInterval = undefined;
    expect(classicWorkbench(s2).stove.bowlMinutes).toBe(Math.max(0.4, SERVE_MINUTES * serveMultiplier(s2)));
  });

  it("浇头：选中/熟练度/等级与 state 一致；缺 ingredientXp 的老档只读不写回", () => {
    const s = fresh();
    const picked = TOPPINGS.slice(0, 2).map((t) => t.id);
    s.recipe.toppings = [...picked];
    s.ingredientXp = { [picked[0]!]: 160 };

    const vm = classicWorkbench(s);
    expect(vm.toppings.total).toBe(TOPPINGS.length);
    expect(vm.toppings.selectedCount).toBe(2);
    expect(vm.toppings.text).toBe(`2/${TOPPINGS.length}`);
    expect(vm.toppings.items.map((t) => t.name)).toEqual(TOPPINGS.map((t) => t.name));
    expect(vm.toppings.items.map((t) => t.id)).toEqual(TOPPINGS.map((t) => t.id));

    const first = vm.toppings.items[0]!;
    expect(first.selected).toBe(true);
    expect(first.xp).toBe(160);
    expect(first.level).toBe(levelOf(160));
    expect(first.level).toBe(2);
    expect(first.levelText).toBe(xpWords(2));
    expect(first.levelText).toBe("熟练");
    expect(first.badge).toBe("2");
    expect(first.tags).toEqual([...TOPPINGS[0]!.tags]);
    expect(first.cost).toBe(TOPPINGS[0]!.cost);

    const second = vm.toppings.items[1]!;
    expect(second.selected).toBe(true);
    expect(second.xp).toBe(0);
    expect(second.level).toBe(0);
    expect(second.levelText).toBe("生手");
    expect(second.badge).toBe("");

    const third = vm.toppings.items[2]!;
    expect(third.selected).toBe(false);
    for (let i = 2; i < vm.toppings.items.length; i++) {
      expect(vm.toppings.items[i]!.selected).toBe(false);
      expect(vm.toppings.items[i]!.xp).toBe(0);
    }

    // 老档缺 ingredientXp：VM 读 0，但绝不把 {} 写回 state（toppingXpOf 的 xpMap 会写）
    const bare = fresh() as Partial<GameState>;
    delete bare.ingredientXp;
    expect("ingredientXp" in bare).toBe(false);
    const vmBare = classicWorkbench(bare as GameState);
    expect(vmBare.toppings.selectedCount).toBe(bare.recipe!.toppings.length);
    expect(vmBare.toppings.items.every((t) => t.xp === 0 && t.level === 0 && t.badge === "")).toBe(true);
    expect("ingredientXp" in bare).toBe(false);
  });

  it("纯函数：两次调用深度相等；候餐/灶前/热卖/浇头都在跑时 state 深拷贝前后完全一致", () => {
    const s = fresh();
    s.phase = "open";
    s.cash = 888.8;
    s.todayCustomers = 7;
    s.flow.minuteOfDay = 33;
    s.flow.serveCooldown = 2.5;
    s.flow.serveInterval = 7;
    s.flow.lastSatisfaction = 71;
    s.frenzy.gauge = 40;
    s.frenzy.until = absMinuteOf(s) + 9;
    s.recipe.toppings = [TOPPINGS[0]!.id];
    s.ingredientXp = { [TOPPINGS[0]!.id]: 60 };
    const arch = CUSTOMER_ARCHETYPES[0]!;
    s.flow.customers = [
      customer(1, arch.id, "waiting", "neighbor"),
      customer(2, arch.id, "eating", "picky", true),
    ];

    const before = structuredClone(s);
    const a = classicWorkbench(s);
    const b = classicWorkbench(s);

    expect(a).toEqual(b);
    expect(s).toEqual(before);

    // 这份富状态确实把各区都算出了真东西（不是全空壳）
    expect(a.right.customers).toHaveLength(2);
    expect(a.stove.cooking).toBe(true);
    expect(a.left.hot.live).toBe(true);
    expect(a.left.hot.leftMinutes).toBe(9);
    expect(a.toppings.items[0]!.xp).toBe(60);
    expect(a.left.dish.ok).toBe(true);
  });
});
