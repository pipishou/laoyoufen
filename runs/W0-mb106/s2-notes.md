# MB106′ · P1432 工作台 · S2 第一刀（classic 主 HUD 顶栏 + 左卡月报改吃 VM）

- 批次：MB106′（P1432 · S2 第一刀）
- 基线：`main` `e0d1947d`（开工时 clean）
- 本窗只改 `game/src/ui/hud.ts`；新增 `game/tools/mb106-workbench-s2.test.ts` 与本文件。
- 未动：`classicWorkbench.ts`、`classic-v5*.css`、`index.html`、`sim/**`、`flow/**`、`game/src/ui/classicCards*`；未 build / commit / push / deploy。

## 一、改了什么（hud.ts）

| 位置（新行号） | 改动 |
| --- | --- |
| `:51`、`:55` | 删掉 `import { favoriteArchetypes } from "../sim/regulars";` 与 `import { nextTrophies } from "../sim/trophies";`（新取值路径已不需要；`noUnusedLocals` 要求删） |
| `:73-74` | 在 `paintPixelV5ClassicBackdrop` 之后新增 `import { classicWorkbench } from "./classicWorkbench";`（注释注明 MB106′ / P1432） |
| `:134`（原 135-139） | 删除本地 `function stars(reputation: number): string`（星级改由 VM `reputationStars` 给） |
| `:2194-2200` | render 内、日结单 `if (rep) {...}` 块之后、日期块之后，一次性取 VM：`const wb = classicWorkbench(s); const tbStats = wb.topbar.stats; const monthReport = wb.left.monthReport;`；注释注明来源 `classicWorkbench.ts` `buildTopbar`（:406-461）与 `buildMonthReport`（:500-551） |
| `:2201-2205` | 现金 text ← `tbStats.cashText`；`dataset.cents` ← `String(Math.round(tbStats.cash * 100))` |
| `:2206-2210` | 星级 ← `tbStats.reputationStars`；评价数值 ← `tbStats.reputationText`；今日客流 ← `String(tbStats.todayCustomers)`；容量 ← `/${tbStats.capacity}`；客流条宽 ← `${tbStats.customerLoadPct}%` |
| `:2211-2217` | `const regsN = tbStats.regulars; const likesTxt = tbStats.likesText;`；`regs` / `likes` / `regsJumpN` / `regsJumpLikes` / `staffn` 全用 VM 值 |
| `:2218-2223` | `dataToday` / `dataCap` / `dataRegs` / `dataLikes` / `dataStaffn` 全用 VM 值；`dataFrenzy` 保持原样（`${Math.round(s.frenzy.gauge)}%`，不在本次迁移范围） |
| `:2224-2228` | 月营收 ← `Math.round(monthReport.revenue).toLocaleString("zh-CN")`（模板 `¥<b data-rev>` 的 ¥ 在 HTML 上，不用 VM 带 ¥ 的 `revenueText`）；目标 ← `monthReport.targetText`；目标条 ← `${monthReport.progressPct}%` |
| `:2229-2231` | 段位 ← `${monthReport.gradeLevel}`（语义不变） |
| `:2232-2245` | 两枚成就：`const ach = monthReport.trophies;`（VM 内源为 `nextTrophies(s, 2)`）；模板仍用旧 DOM 结构与 `fmtProgress`，字段改 `v.note` / `v.name` / `v.earned` / `v.cur` / `v.target` / `v.pct` |

未改、保持原样：`let lastState` 及整段缓存/重绘判断；日期与钟面整段（`const shown = s.dayReport ?? null; const month = shown ? shown.month : s.month; const day = shown ? shown.day : s.day; el.year/el.month/el.day/el.clock/el.pdate`）；`dataFrenzy`；`s.gradeLevel` 的语义（VM `gradeLevel` 直接取 `num(s.gradeLevel, 0)`）。

## 二、迁了哪些字段（对照）

| 玩家看到/探针读的 | 旧表达式 | 新表达式（VM） |
| --- | --- | --- |
| 现金 | `formatMoney(s.cash)` | `tbStats.cashText` |
| 现金分位 `dataset.cents` | `String(Math.round(s.cash * 100))` | `String(Math.round(tbStats.cash * 100))` |
| 评价星级 | `stars(s.reputation)` | `tbStats.reputationStars` |
| 评价数值 | `s.reputation.toFixed(1)` | `tbStats.reputationText` |
| 今日客流 | `String(s.todayCustomers)` | `String(tbStats.todayCustomers)` |
| 容量 | `/${s.capacity}` | `/${tbStats.capacity}` |
| 客流条宽 | `${Math.min(100, (s.todayCustomers / Math.max(1, s.capacity)) * 100)}%` | `${tbStats.customerLoadPct}%` |
| 常客数 | `favoriteArchetypes(s).length` | `tbStats.regulars` |
| 喜好文本 | `${s.collection.likes.length}/${LIKES_TOTAL}` | `tbStats.likesText` |
| 员工数 | `s.staff.roster.length` | `tbStats.staffCount` |
| `regsJumpN` / `regsJumpLikes` | 同上 | 同上（`regsN` / `likesTxt`） |
| `dataToday` / `dataCap` / `dataRegs` / `dataLikes` / `dataStaffn` | 同上 | 同上（VM） |
| 月营收 | `Math.round(s.monthRevenue).toLocaleString("zh-CN")` | `Math.round(monthReport.revenue).toLocaleString("zh-CN")` |
| 月目标 | `formatMoney(s.monthTarget)` | `monthReport.targetText` |
| 目标条宽 | `${Math.min(100, (s.monthRevenue / Math.max(1, s.monthTarget)) * 100)}%` | `${monthReport.progressPct}%` |
| 段位 | `${s.gradeLevel}` | `${monthReport.gradeLevel}` |
| 两枚成就 achlist | `nextTrophies(s, 2)` 的 `def.note/def.name/earned/cur/target/pct` | `monthReport.trophies` 的 `note/name/earned/cur/target/pct`（右列与条宽拼法不变） |
| 顶栏日期 | `shown`（`s.dayReport` 优先） | **未迁**，仍 `shown`（见第四节） |

## 三、发现的不一致（如实记录，未改 VM、未为迁而改文案）

1. **成就右列 `display` / `progressText` 与 HUD 旧 `fmtProgress` 不一致**（已按「只迁完全一致的部分」处理）。
   - VM：`classicWorkbench.ts` `buildMonthReport` 的 `trophies[].progressText` / `display` 来自 `sim/trophies.ts` 的 `fmt`：整数原样、非整数 `toFixed(1)`。
   - 旧 HUD：右列用本地 `fmtProgress`：`≥10000` 缩写成 `万`（`≥100000` 取整，否则 1 位小数）、`≥1000` 缩写成 `千`（`Math.round(n/100)/10`）、其余 `Math.round(n)`。
   - 实测差异（测试已钉住）：
     - `tally.bestDayRevenue = 1200` 时：`day_thousand` VM `display = "1000 / 1000"`，旧串 `"1千 / 1千"`；`day_three_thousand` VM `"1200 / 3000"`，旧串 `"1.2千 / 3千"`。
     - `reputation = 3.4` 时：`rep_four` VM `progressText = "3.4 / 4"`，旧串 `"3 / 4"`。
     - 反之 `reputation = 4.5` 时 `fmt` 也保留 `.5`，而旧 `fmtProgress(4.5)` 取整为 `"5"`。
   - **处理**：HUD 只从 VM 取 `name / note / earned / cur / target / pct`；右列仍用 `fmtProgress(v.cur) / fmtProgress(v.target)` 从 VM 值拼出，`pct` 直接用 VM 的整数百分比（VM 在 `trophyViews` 内已 `clamp(0..1)`，与旧 `Math.round(v.pct * 100)` 恒等）。测试逐字比对 VM 派生 HTML 与旧 `nextTrophies` 派生 HTML 相等。
   - **未迁**：`trophies[].display` / `progressText`（VM 有，但 HUD 文案不等价，按边界不迁）。
2. **`monthReport.revenueText` 带 `¥` 前缀**：HUD 模板 `¥<b data-rev>` 的 `¥` 在 HTML 里，若直接用 `revenueText` 会出现 `¥¥`。处理：`rev` 用 `Math.round(monthReport.revenue).toLocaleString("zh-CN")`；`target` 用 `targetText`（模板 `data-target` 无 ¥，与旧 `formatMoney(s.monthTarget)` 同款）。
3. **百分比下限**：VM 的 `clampPct` = `Math.max(0, Math.min(100, v))`，旧 HUD 客流条/目标条只 `Math.min(100, ...)`、没有 `Math.max(0, ...)`。对合法非负状态（`todayCustomers/capacity/revenue/target ≥ 0`）输出恒等；仅在负值/异常状态下二者不同（旧为负宽度串，VM 为 `0%`）。这是 VM 更稳，但严格说表达式不等价；未改 VM，记录在此。
4. **VM `topbar.date` 不处理 `dayReport`**：`buildTopbar` 只读 `s.month` / `s.day`（并把 `date.month` 归一为 1 起算的展示值）。例：`s.month = 2, s.day = 9`，`dayReport = { month: 0, day: 3 }` 时 VM `topbar.date.month = 3, day = 9`（3 月 9 日），而 HUD 当前 `shown` 分支显示 1 月 3 日。**所以顶栏日期一行未换**，`el.year/el.month/el.day/el.clock/el.pdate` 仍由 `shown`/`s` 计算，`lastState` 原逻辑原样保留。
5. **`tbStats.cash` 等数值字段**：VM 的 `num()` 对非有限数有兜底（`0`），旧表达式直接对原值 `Math.round`/`toFixed`；在类型约束的 `GameState` 下无差异，未单列测试。同上仅作记录。

## 四、测试

新增 `game/tools/mb106-workbench-s2.test.ts`（13 个用例，纯静态 + 真实 `GameState`，不依赖 jsdom）：

- 静态：`hud.ts` 存在 `import { classicWorkbench } from "./classicWorkbench";`；render 里 `const wb = classicWorkbench(s);` 之后确实使用 `wb.topbar.stats` / `wb.left.monthReport`，并逐行断言 22 条新赋值；旧 `s.cash/s.reputation/s.todayCustomers/s.monthRevenue` 直读、`favoriteArchetypes(`/`= nextTrophies(` 不再出现在该段；旧 `function stars(` 与两条旧 import 已删；`fmtProgress(v.cur)` 仍在、未用 `v.display`。
- 静态：日期段仍有 `shown/month/day` 三行与 `el.year/el.month/el.day.textContent`；`const wb` 之后无 `el.(year|month|day|clock|pdate).textContent =`；`let lastState: GameState | null = null;` 仍在。
- 运行时（新建 `GameState` + 真实 `classicWorkbench`）：
  - 顶栏 + datahud：新开局、满载（现金小数/评价 3.4/客流 12/容量 40/常客/3 员工）、非整客流条宽（2/7）、超容量封顶（100%）四组，与旧表达式产出的对象 `toEqual`。
  - 月报：820.6/1000（rev `"821"`、target `"¥1,000"`、条宽 `"82.06%"`、grade `"3"`）、333.4/700、1500/1000 封顶、12345.6/12000（`"¥12,000"`）四组一致。
  - achlist：开局/满载/已达成（`trophies: ["first_bowl"]`）三态下，VM 行 + 旧 `fmtProgress` 拼出的 HTML 与旧 `nextTrophies` 拼出的 HTML 字符串逐字 `toBe`；并逐行比对 `id/name/note/earned/cur/target/pct`。
  - 不一致留证：`bestDayRevenue=1200` 状态断言 VM `display` 为 `"1000 / 1000"` / `"1200 / 3000"` 而 HUD 实际 HTML 仍为 `">1千 / 1千<"` / `">1.2千 / 3千<"`；`reputation=3.4` 状态断言 VM `progressText = "3.4 / 4"` 而 HUD HTML 为 `">3 / 4<"`；条宽 `pct` 与旧 `Math.round(v.pct*100)` 恒等且落在 0..100。
  - dayReport：运行时旁证 VM `topbar.date` 在 `s.month=2,s.day=9,dayReport={month:0,day:3}` 下给出 `month=3, day=9`，而 `shown` 分支给出 `1 年 1 月 3 日`。

### 命令与结果

```
cd game
npx tsc --noEmit
# 08:13:59 首次运行：exit 0（当时 classicTodayCardsPanel.ts 尚未被其它窗口写入）
# 08:15:12 / 08:15:30 复跑：exit 1，仅 2 条报错，全部在**非本窗、未跟踪**的
#   src/ui/classicTodayCardsPanel.ts(462,37)/(463,21): TS2341 Property 'handle' is private
#   该文件 mtime 2026-12-30 08:14:58（由其它窗口并发写入；本窗未触碰、不在允许改动范围，按要求不修）
# 08:16:01 再次复跑：exit 1，仍是同一文件同一 TS2341，行号漂到 (470,37)/(471,21)
#   （其它窗口仍在编辑该文件，同时出现未跟踪的 src/ui/classic-v5-todaycards.css）；
#   tsc 输出里 hud.ts 报错数 = 0
# hud.ts 无任何 tsc 报错（tsc 输出过滤掉该文件后为空）
```

```
npx vitest run tools/mb106-workbench-s2.test.ts tools/mb104-workbench.test.ts --no-file-parallelism
# ✓ tools/mb106-workbench-s2.test.ts (13 tests) 45ms
# ✓ tools/mb104-workbench.test.ts (8 tests) 54ms
# Test Files  2 passed (2)
#      Tests  21 passed (21)
# VITEST_EXIT=0
```

## 五、还剩什么 / 下一步

- 本刀仅 S2 的「顶栏 + 左卡月报」取数迁移（VM 已有的 `topbar` / `left.monthReport`）；S2 其余卡片（右卡、`classicTodayCards*` 等）不在本窗范围。
- 后续若要让 HUD 右列改吃 VM 的 `display`，需先统一 `fmtProgress` 与 `sim/trophies.ts` 的 `fmt` 口径（属于 VM/sim 侧改动，不在本刀权限内）。
- `classicTodayCardsPanel.ts` 的 TS2341 是其它窗口的进行中改动，本窗未改；主窗合并前需由属主修复（方法 `handle` 为 private）。
