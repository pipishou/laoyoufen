# MB108′ · P1432 下一刀 · classic 工作台 VM 增量字段

日期：2026-12-30
范围：只改 `game/src/ui/classicWorkbench.ts`（纯增量，旧导出口径不变）；新增 `game/tools/mb108-p1432.test.ts`；本文件。**未改** `hud.ts`、sim、数值、存档、schema；未 build、未 commit。

## 1. 这批做了什么

在原有五区 VM（topbar / left / right / stove / toppings）上补齐「仍开在 hud.ts 里、但不需要改 sim 就能从 state 只读算出来」的字段。全部是**新增 sibling 字段**，没有改任何已有字段的类型、名称或取值；`topbar.date` 仍是不读 `dayReport` 的旧口径（mb106 的专门测试继续通过）。

新增字段一览：

| VM 位置 | 新增字段 | 取值口径（与旧 HUD 同源） | classicWorkbench 行 |
|---|---|---|---|
| `topbar` | `shownDate: ClassicTopbarDate` | 有 `dayReport`（对象）时取 `dayReport.month/day`，否则同 `date`；`clock` 同旧钟面；`label = 第{year}年{month}月{day}日 {clock}` | 类型 104；构建 468-480、505 |
| `topbar` | `fromDayReport: boolean` | `dayReport` 是对象即 true；`null`/缺失 false | 106、506 |
| `left.trends[i]` | `className: string` | 旧 `trendClass(v)`：`v>=60 → "hot"`、`v>=40 → "warm"`、其余 `""`（空档不是 `"calm"`；`tone` 仍保留原语义） | 类型 62；构建 528-542 |
| `left.dish` | `connectCode: string` | `str(state.connectCode,"")`，即今日牌上的 `el.code` | 类型 134；构建 559 |
| `left.monthReport` | `gradeChip: ClassicGradeChip` | `contest = isContestMonth(monthIndex) ? "本月比赛" : 比赛 N 个月后`；`canPromote = grade.ready && safe(alignMarks(state).hudGradeChip === true,false)`；`label = canPromote ? 可评定「nextTitle」 : contest`；`title = canPromote ? "够格了：去「店铺」页最上面交费评定" : ""`；`className = canPromote ? "chip grade hot" : "chip grade"` | 类型 171-183；MonthReport 202；构建 592-603、635 |
| `left.hot` | `barWidth: string` | 旧 HUD 条宽原式：`live ? "100%" : `${round(gauge)}%``，**不钳**（`barPct` 仍是钳 0..100 的另一个字段） | 类型 218；构建 700 |
| `right.customers[i]` | `tierNote: string` | `str(tierById(c.tierId).note,"")`；`c.tierId` 是 `tierDef.id`，即旧候选行 title 首段 | 类型 251；构建 760 |
| `right` | `satisfactionMeter: {width:string; className:string}` | 宽：`sat<0 ? "0%" : `${sat}%``（旧 HUD 不钳）；类：`sat<40 ? "hot" : sat<60 ? "warm" : ""`（旧 HUD 对未知 `-1` 也落 `"hot"`，保留） | 类型 266-271；Right 295；构建 777-781、810 |
| `toppings.items[i]` | `note: string` | `TOPPINGS[i].note ?? ""`（食材说明；与顾客行 `note` 是原型话术不是一回事） | 349-350；构建约 906 |
| `toppings.items[i]` | `source: {label,quote} \| null` | `TOPPINGS[i].source?.[0]` 存在则 `{label,quote}`，否则 `null` | 351-352；构建约 905 |
| `toppings.items[i]` | `nextXp: number \| null` | 纯函数 `nextStep(xp)`；满级（xp≥400）为 `null` | 353-354；构建 907 |

设计上的取舍：

- **`shownDate` 与 `date` 分开**：`topbar.date` 是既有导出，mb106 明确测过它不读 `dayReport`；为了保持旧口径，不改它，只新增 `shownDate` 给 W0 接线。`date` 仍是当前 `state.month/day`（原样）。
- **`gradeChip` 不返回带 SVG 的 HTML**：`icon("flag")` 属于 `ui/icons` 的静态图标，VM 只吐 `contest / canPromote / label / title / className`，HUD 继续插 `${icon("flag")}`，避免把 UI 库依赖带进 VM。
- **`contest` 用规整后的 `monthIndex`**（0 基、钳 ≥0 并 floor）：正常存档与原 `s.month` 同值；畸形 `month` 不再拼出 `NaN`，退化为稳定串（空 state 是「比赛 5 个月后」）。
- **`barWidth`/`satisfactionMeter` 保留旧不钳口径**：现有 `barPct`/`satisfaction.pct` 已钳 0..100（语义字段），新字段专供迁移旧 `style.width` / `className`，两者分工写进注释。
- **`canPromote` 只在 `grade.ready` 为真时才调 `alignMarks`**（短路），避免每次渲染白算；`alignMarks` 本身只读，测试用深拷贝核过状态逐位不变。

## 2. hud.ts 接线（给 W0；行号是当前 main 的未改 hud.ts）

> 原则：下面每一处都是把旧表达式/旧 import 换成新 VM 字段的同值表达式；不改 DOM id/class/文案。`hud.ts` 仍由 W0 改，本批不碰。

### 2.1 顶栏日期 / 钟面 / 手机 pdate（dayReport）

现文件：1989-1994 取 `shown/month/day/year`，2002-2003 算 `clock`，2006 拼 `pdate`；`const wb = classicWorkbench(s);` 直到 **2201** 才声明，所以接线要把 VM 声明**提到 date 之前**。

- 在 1986 `lastState = s;` 之后、1989 之前插入：
  ```ts
  const wb = classicWorkbench(s);
  ```
- 删除 2201 原来的 `const wb = classicWorkbench(s);`（保留 2202 起的 `tbStats/monthReport/...`）。
- 用下面替换 1989-1994：
  ```ts
  const shownDate = wb.topbar.shownDate;
  el.year.textContent = String(shownDate.year);
  el.month.textContent = String(shownDate.month);
  el.day.textContent = String(shownDate.day);
  ```
- 2002-2003 的 `el.clock.textContent = ...` 换成：
  ```ts
  el.clock.textContent = wb.topbar.date.clock; // shownDate.clock 与它同值；phase 仍是下面 1997 的 s.phase（按钮逻辑未迁）
  ```
- 2006 的 `el.pdate.textContent = ...` 换成：
  ```ts
  el.pdate.textContent = shownDate.label;
  ```
- 2004 的 `el.clock.classList.toggle("closed", phase !== "open")` 可留原样；若要同吃 VM，用 `wb.topbar.phase !== "open"`（正常态等价）。
- 2199 的旧注释「顶栏日期不换 —— VM 的 topbar.date 不处理 dayReport」需要同步改成「`topbar.date` 是旧口径，显示改用 `topbar.shownDate`」。`const phase = s.phase`（1997）仍供后续按钮/日结分支使用，本刀不要求改。

边界：`dayReport` 有对象但缺 `month/day` 时，VM 按字段回退到规整后的 state 值（不会拼 `NaN`）；旧 HUD 对畸形对象会拼 `NaN`，正常存档不含这种形态。

### 2.2 顶栏热卖槽 `dataFrenzy`

- 2231：
  ```ts
  // 旧：el.dataFrenzy.textContent = `${Math.round(s.frenzy.gauge)}%`;
  el.dataFrenzy.textContent = hotVm.gaugeText;
  ```
  `hotVm` 已在 2208 声明。正常存档同值；`s.frenzy` 缺失时 VM 走 0%，旧式会抛，这是退化态的改善。

### 2.3 趋势条（左卡）

现 2255-2264 用 `TREND_ROWS.forEach` + `s.trend[r.key]` + `pct(v)` / `trendClass(v)`。替换为：

```ts
wb.left.trends.forEach((r, i) => {
  const bar = el.trendBars[i];
  const label = el.trendPcts[i];
  if (bar) {
    bar.style.width = r.pctText;
    bar.className = r.className;
  }
  if (label) label.textContent = r.pctText;
});
```

- `TREND_ROWS` 仍被第 295 行模板和第 1068-1069 行查询使用，**不能删**；`pct()`（126-128）与 `trendClass()`（230-234）改完后若无其它引用可删（本刀之前 grep 仅这两处调用）。
- 边界：值 `39.6` 时 `pctText` 是 `"40%"` 但 `className` 是 `""`（阈值按原值判，与旧 `trendClass(39.6)` 一致）；`NaN`/缺失在 VM 退化为 `0%`/`""`，旧式会拼 `NaN%`。

### 2.4 满意度条（右卡）

现 2276-2279 手写宽度/类。替换为：

```ts
el.sat.textContent = satVm.display;
el.satbar.style.width = rightVm.satisfactionMeter.width;
el.satbar.className = rightVm.satisfactionMeter.className;
```

- 旧语义原样保留：`sat=-1`（未知）→ 宽 `0%`、类 `hot`、`satisfaction.tone="unknown"`；`sat=150` → 宽 `150%`（不钳）、类 `""`。
- `satisfaction.value/known/display/pct/tone` 全部不动。

### 2.5 月报 gradeChip（左卡）

现 2281、2287-2292：

```ts
const contest = isContestMonth(s.month) ? "本月比赛" : `比赛 ${monthsToContest(s.month)} 个月后`;
const gc = monthReport.grade;
const marks = alignMarks(s);
const gradeChip =
  gc.ready && marks.hudGradeChip
    ? `<span class="chip grade hot" title="够格了：去「店铺」页最上面交费评定">${icon("flag")}可评定「${gc.nextTitle}」</span>`
    : `<span class="chip grade">${icon("flag")}${contest}</span>`;
```

替换为：

```ts
const chip = monthReport.gradeChip;
const gradeChip =
  `<span class="${chip.className}"${chip.title ? ` title="${chip.title}"` : ""}>${icon("flag")}${chip.label}</span>`;
```

- `gradeChip` 变量仍用于 2302 的 `el.caprow.innerHTML = [..., gradeChip].join("")`，不用改 DOM。
- 改后 `gc`、`marks` 无其它引用（grep 确认），2281/2287/2288 可删；`import { alignMarks } from "../sim/align"`（13 行）与 `import { isContestMonth, monthsToContest } from "../sim/calendar"`（60 行）可删。`icon` 仍要保留。
- 边界：`monthReport.gradeChip.contest` 用 VM 规整后的 `monthIndex`；正常存档与原 `s.month` 同值。`alignMarks` 在 `grade.ready=false` 时不再被调用（旧 HUD 每帧都调），但结果分支同值。

### 2.6 顾客行 title 的 `tierById(...).note`

现 2407-2410：

```ts
// 行上仍要 tierById(tierId).note（VM 行不带 note）；空态文案来自 right.emptyText。
...
`<div class="cust t-${c.tierId}${c.short ? " short" : ""}" data-uid="${c.id}" title="${tierById(c.tierId).note}｜点一下听他说句话">` +
```

替换 2410 的属性为：

```ts
`<div class="cust t-${c.tierId}${c.short ? " short" : ""}" data-uid="${c.id}" title="${c.tierNote}｜点一下听他说句话">` +
```

- 2407 注释同步删掉「VM 行不带 note」。`import { tierById } from "../data/guest-tier"`（12 行）改后无其它引用（grep 确认仅 2410 调用），可删。
- 2400-2401 的 `custKey` / `data-has-cust` **不要改**：见下面「不能迁」。
- 边界：`c.tierNote = tierById(c.tierId).note`，三档位 passer/neighbor/picky 测试逐位等值；非法 tier 在 buildRight 已回退 `neighbor`，与旧 HUD `tierById(c.tierId)` 同口径。

### 2.7 浇头 chip tooltip（syncChipXp，非渲染主循环）

现 1327-1346 仍用 `topById` + `TOPPINGS` 取 name/tags/cost/source/note + `nextStep(xp)` 拼 title。新 VM 行已带齐这些字段，可改：

```ts
// 删除 1327: const topById = new Map(TOPPINGS.map((t) => [t.id, t]));
const syncChipXp = (items: readonly ClassicToppingRow[]): void => {
  const vmById = new Map(items.map((item) => [item.id, item]));
  chipById.forEach((btn, id) => {
    const vm = vmById.get(id);
    if (!vm) return;
    const badge = btn.querySelector<HTMLElement>("[data-xp]");
    if (badge) badge.textContent = vm.badge;
    btn.title =
      `${vm.name}｜${vm.tags.join("/")} · 料钱 ¥${vm.cost}｜${vm.levelText}（做过 ${vm.xp} 碗` +
      `${vm.nextXp === null ? "，已经拿手" : `，再做 ${vm.nextXp} 碗升一级`}）` +
      `${vm.source ? `｜出处：${vm.source.label}「${vm.source.quote}」` : ""}${vm.note ? `｜${vm.note}` : ""}`;
  });
};
```

- `import { nextStep } from "../sim/topping-xp"`（83 行）改后无其它引用，可删。
- `TOPPINGS`（8 行）**仍要留**：310 行附近浇头 chip 的 DOM 模板和别处静态列表还用它；它属于挂载期静态结构，不是每帧 VM 取数范围。
- 边界：所有 TOPPINGS 都有 `source[0]`，但字段按可空实现；满级 `xp>=400` 时 `nextXp=null`，文案走「，已经拿手」，与旧 `nextStep` 相同。

### 2.8 今日牌 dish 卡（2425-2436）

新 `wb.left.dish` 已含 `connectCode` 与全部分数/价格字段；可在 2425 前加 `const dishVm = wb.left.dish;`，然后：

```ts
el.code.textContent = dishVm.connectCode;
el.total.textContent = String(dishVm.total);
el.tasteGrade.textContent = dishVm.grade;
el.tasteGrade.title = `这一碗的等级：${dishVm.grade}`;
el.subs.textContent = `汤 ${dishVm.soup} · 粉 ${dishVm.noodle} · 魅 ${dishVm.charm} · 门店 ${dishVm.storeScore}`;
el.econ.textContent = `售价 ¥${dishVm.price} · 成本 ¥${dishVm.cost.toFixed(1)} · 毛利 ¥${dishVm.margin.toFixed(1)}`;
if (fzPortrait) {
  el.subs.textContent = `汤${dishVm.soup} 粉${dishVm.noodle} 魅${dishVm.charm} 店${dishVm.storeScore}`;
  el.econ.textContent = `售价${dishVm.price} 成本${dishVm.cost.toFixed(1)} 毛利${dishVm.margin.toFixed(1)}`;
  el.subs.title = `汤 ${dishVm.soup} · 粉 ${dishVm.noodle} · 魅 ${dishVm.charm} · 门店 ${dishVm.storeScore}`;
}
```

- 旧 `score` 参数在 render 其余处仍有使用，先不要删参数；`wb.left.dish` 与 `scoreOf(s)` 正常同源同值。`el.code` 是正常字符串 `state.connectCode`；缺失时 VM 给空串（旧 `textContent = undefined` 的浏览器行为不保证稳定，这是退化态差异）。
- `dish.price/cost/margin` 是数值，`toFixed(1)` / 拼接仍由 HUD 做，避免把竖屏/横屏两套文案搬进 VM。

## 3. 哪些字段不能迁（原因）

1. **`custKey` / `data-has-cust`（hud 2400-2401）——不能迁**
   它们是渲染缓存/差分机制：`custKey` 遍历**全部** `s.flow.customers`（含任意 status、未截断），而 VM 的 `right.customers` 按旧显示口径先吃后等、只保留 `waiting/eating` 且 `slice(0,6)`。把缓存键换成 VM 行会漏掉第 7 位顾客或未知 status 的状态变化，导致 DOM 不重画。缓存键属于 DOM 渲染管线，不是展示字段。
2. **`s.flow.customers` 之外的今天动作 / 按钮可用性（hud 2314-2317 的 `absDayOf / shiftUsedToday`，以及 `shiftCheck(s,"serve"/"pull")` 附近）——本刀不迁**
   这些要判断「今天招呼熟客/亲自端碗还能不能按、余几次」，需要读 sim 的动作状态与规则；不是单个展示字段，要新增一个 action/controls builder 并可能触碰 sim 口径，超出只读 VM 补字段范围。`hot.manual` 只覆盖热卖按钮，不覆盖 serve/pull。
3. **浇头 chip 的静态 DOM 模板（hud 310 一带用 `TOPPINGS.map`）——不迁**
   它是挂载期一次性结构（按钮顺序、图标、data 属性），不是随 state 变化的每帧显示值；保留静态数据合理。每帧 tooltip 已由 2.7 的 VM 行字段覆盖。
4. **`icon("flag")`、`icon(...)` 与 `fzPortrait` / `document.documentElement.dataset.stage` 分支——不能迁**
   属于 DOM/图标/竖屏媒体判断。VM 只给 `gradeChip.className/label/title` 等语义串，HUD 在插模板时继续拼图标与 portrait 文案。
5. **成就条右列 `fmtProgress(v.cur) / fmtProgress(v.target)`（hud 2247-2250）——不迁**
   VM `trophies` 的 `progressText`/`display` 走 `trophies.ts` 的 `fmt`，与 HUD `fmtProgress` 在 ≥1000 或非整数时不一致；mb106 已明确只迁 `name/note/earned/cur/target/pct`，显示串仍由 HUD 用 `fmtProgress` 拼。要统一必须先改旧 HUD 格式口径，本批保持逐字不变。
6. **`score` 参数在 render 其它段（tierBoard、dayNote 等）的用法——不在本刀范围**
   今日牌能由 `wb.left.dish` 覆盖；但 render 里 `score` 还传给其它 UI 函数/算日结，迁移它们涉及更多函数签名与调用点，不属于本次「只补 VM 字段」。保留 `score`，不要因为 2.8 改了 dish 卡就以为可删。
7. **`phase = s.phase`（hud 1997）的按钮/弹窗分支——保留原样**
   `wb.topbar.phase` 是 sanitize 后的显示口径；按钮分支要按真实状态流转（setup/prep/open/closing），不是纯展示字段；本刀不要求改。
8. **保存/写入类字段全部不迁**
   `nextStep` 是纯函数已接入；`toppingXpOf` 仍禁止在 VM 用（缺 `ingredientXp` 会写 state）。本批 VM 仍只读，未新增 state 字段。

## 4. 验证与边界

命令（在 `game/` 下）：

- `npx tsc --noEmit` → **exit 0**（无输出）。
- `npx vitest run tools/mb108-p1432.test.ts tools/mb104-workbench.test.ts tools/mb106-workbench-s2.test.ts tools/mb107-workbench-s2b.test.ts --no-file-parallelism` → **4 文件 42 用例全过**：
  - `mb108-p1432.test.ts`：**5/5**（新增）
  - `mb104-workbench.test.ts`：8/8（旧 topbar.date / monthReport.grade / satisfaction / dish.bars 形状未变）
  - `mb106-workbench-s2.test.ts`：13/13（dayReport 时旧 `date` 仍不读 dayReport 的断言继续过）
  - `mb107-workbench-s2b.test.ts`：16/16（旧候选/热卖/灶前/浇头口径未变）

新增测试覆盖：

1. `shownDate` 跟 `dayReport.month/day`、跨年（monthIndex 14）、phase=prep 的钟面、`dayReport=null` 回落；同时断言旧 `topbar.date` 仍是 state 当前日。
2. `gradeChip`：0/5/6/11/12/35 月的 `contest` 与旧 `isContestMonth/monthsToContest` 同值；普通态 `canPromote=false` 回日历；把 `totalCustomers=5000, cash=1_000_000, gradeLevel=0` 的够格态实测 `grade.ready=true` 且 `alignMarks(s).hudGradeChip=true` → `canPromote=true`、文案/类名/hot title 正确；调用前后 state 深拷贝 equal（`alignMarks` 无写回）。
3. 趋势 `className` 阈值边界（60 hot、40 warm、39.6 原值判空串但 pctText 40%）；热卖 `barWidth` 62%→162%→-20% 不钳，而 `barPct` 仍 0..100；`dish.connectCode` 正常态透传。
4. 顾客行三档位（passer/neighbor/picky）`tierNote === tierById(tierId).note`；满意度的 `-1/0/39/40/59/60/150` 全边界：`satisfaction` 语义字段与旧式 `satisfactionMeter` 宽度/类同时断言（未知 -1 落 hot 保留）。
5. 浇头 `note/source/nextXp` 与 TOPPINGS/nextStep 同值；xp=160→nextXp=240，xp=400→levelText 拿手、nextXp=null；`{} as GameState` 空 state 不抛、不新增 key、新字段安全默认（如 gradeChip「比赛 5 个月后」、barWidth 0%、satisfactionMeter 0%/hot、source/note 有值）。

未做/边界说明：

- 未跑全量五门、未 build、未改文档/账本、未 commit（按本批分工）。
- 本轮工作树 `git status` 中另有其它并行批改动（如 `sim/cookManual.ts`、`ui/classic-v5-residual.css`、`mb108-p1431/1449`、`runs/W0-mb108/p1449-notes.md`），非本子智能体改动，未碰。
- 接线后建议 W0 复跑上述 4 个测试 + 本批探针；mb106/mb107 里针对「hud 仍旧读 shown/tierById」的静态断言会在 W0 改 hud 后需要同步更新（本批未动 hud，故当前它们仍全绿）。
