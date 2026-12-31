# MB111′ · P1432 S3→S4 交互式 canvas 试点第一刀（账本双账页 + 透明 DOM 热区）

- 日期：2026-12-31
- 基线：`main 2f100287`（开工自检：仓库根 main、clean，仅 `runs/W0-mb111/` 未跟踪）
- 范围：只改 `game/src/ui/classicCanvasPilot.ts`、`game/src/ui/classic-v5-canvas-pilot.css`，新增 `game/tools/mb111-canvas-s4.test.ts` 与本笔记。未改 `hud.ts` / `panels.ts` / `main.ts` / `index.html` / `sim/**` / `mb110-canvas.test.ts`。未 build / commit / deploy。
- 说明：本机 `available_skills` 中没有 `game-ui-ux` 技能（按仓库 AGENTS 规矩直说，不假装加载）；实现遵循 MB110′ 既有 canvas 试点契约与仓库字体/触控口径。

## 1. 改了哪些文件（行数）

| 文件 | 说明 | 行数 / diff |
| --- | --- | --- |
| `game/src/ui/classicCanvasPilot.ts` | 双账页纯映射、双视图绘制、透明热区按钮、`view`/`setView` 状态机 | 现 771 行；`git diff --numstat`：+373 / −80 |
| `game/src/ui/classic-v5-canvas-pilot.css` | 热区层/按钮透明样式、≥44px 触控、focus-visible、canvas `pointer-events:none` | 现 91 行；+60 / −1 |
| `game/tools/mb111-canvas-s4.test.ts` | 新增 6 例 vitest（假 DOM，不依赖 jsdom） | 新增 591 行 |
| `runs/W0-mb111/canvas-s4-notes.md` | 本笔记 | 新增 |

> 工作区里同时出现 `game/src/ui/panels.ts` / `game/src/ui/classic-v5-a11y.css` 的改动，是并行兄弟任务 `mb111-tabs` 的（同一工作区共享），本任务未触碰；W0 合账时请按文件归属拆分。`npx tsc --noEmit` 在此工作区状态下通过。

## 2. API（向后兼容）

```ts
export type CanvasPilotView = "today" | "month";
export const CANVAS_PILOT_DEFAULT_VIEW: CanvasPilotView = "month";

export interface CanvasPilotTodaySummary { /* 见 §3 */ }
export interface CanvasPilotViews { readonly today: CanvasPilotTodaySummary | null; readonly month: CanvasPilotMonthSummary | null; }

export function buildCanvasPilotViews(state: GameState): CanvasPilotViews;          // 一次 classicWorkbench 算两视图
export function buildCanvasPilotMonthSummary(state: GameState): CanvasPilotMonthSummary | null; // 旧 API 保留
export function buildCanvasPilotTodaySummary(state: GameState): CanvasPilotTodaySummary | null; // 新增
export function paintCanvasPilot(
  ctx: CanvasPilot2D,
  monthModel: CanvasPilotMonthSummary | null,
  view: CanvasPilotView = "month",
  todayModel: CanvasPilotTodaySummary | null = null,
): void; // 旧调用 paintCanvasPilot(ctx, month) 行为不变（默认 month）

export interface ClassicCanvasPilotHandle {
  readonly enabled: boolean;
  readonly mounted: boolean;
  readonly view: CanvasPilotView;       // 新增：当前账页（pilot 内存）
  update(state: GameState | null | undefined): void;
  sync(): void;
  setView(view: CanvasPilotView): void; // 新增：只切视图并重绘
  destroy(): void;
}
```

- `mountClassicCanvasPilot(host, { enabled, search })` 签名不变；W0 接线无需改 `main.ts` / `panels.ts`。
- 旧 `data-classic-canvas-pilot="ledger-month-summary"` 属性值原样保留（mb110 测试/探针按旧值定位）；当前视图另写 `data-classic-canvas-pilot-view="today|month"`。

## 3. 视图数据来源（只读真实 VM，不造数字、不写 state、不调 rng）

两视图都由 `buildCanvasPilotViews(state)` **一次**调用 `classicWorkbench(state)` 得出；坏 state / getter 抛错返回 `{ today: null, month: null }`，不抛。

### 今日小结（全部来自 `vm.topbar`）

| 模型字段 | VM 来源 |
| --- | --- |
| `dateLabel` | `topbar.shownDate.label`（顶栏真正显示的日期，含打烊后 dayReport 口径） |
| `shopName` | `topbar.shopName` |
| `served` / `lost` / `revenueText` | `topbar.today.served` / `topbar.today.lost` / `topbar.today.revenueText`（来自 `state.flow.*Today`） |
| `cashText` | `topbar.stats.cashText` |
| `todayCustomers` | `topbar.stats.todayCustomers` |
| `customerLoadPct` | `topbar.stats.customerLoadPct`（再 clamp 0..100；画布上的 `${Math.round(pct)}%` 只是该真实字段的显示取整） |
| `reputationText` / `reputationStars` | `topbar.stats.reputationText` / `topbar.stats.reputationStars` |
| `gradeText` | `${topbar.stats.gradeLevel} / ${topbar.stats.gradeMax}` |
| `likesText` | `topbar.stats.likesText` |
| `staffCount` / `regulars` | `topbar.stats.staffCount` / `topbar.stats.regulars` |
| `openPillWide` | `topbar.openPill.wide`（宽屏营业中胶囊文案；窄宽由 `fitText` 截断） |

画布：顶栏两枚标签 + 日期 + 店名；主卡「今日进账」；六格「今日已卖 / 今日流失 / 今日客流 / 口碑 / 评级 / 现金」；右卡「店铺口碑」（口碑分/星/收藏）；右下「营业信息」（营业状态 / 在编员工 / 常客）。

### 月报摘要（与原 MB110′ 完全同源同字段）

`left.monthReport`：`monthIndex`→`第 N 年 · M 月`、`revenueText`、`targetText`、`progressPct`、`progressText`、`served`、`lost`、`wages`（同款 `formatMoney`）、`satisfactionAvg`（`null`→`—`）、`gradeLevel / gradeMax`、`gradeChip.label`、`grade.ready`、`trophies` 前两条；`topbar.stats.cashText`、`topbar.shopName`。字段与 MB110′ 测试一致，未改口径。

## 4. 视图状态机口径（pilot 内存）

- 默认视图：`month`（`CANVAS_PILOT_DEFAULT_VIEW`），保持 MB110′ 单屏首帧与旧测试断言。
- 状态只存在 `mountClassicCanvasPilot` 闭包变量 `currentView` 中；**不写 state、不写 storage、不调 rng、不触发任何游戏动作**。
- `setView(next)` / 点按钮：仅 `today` / `month` 合法；非法值忽略；同值只刷新 aria，不重绘；不同值更新 `aria-pressed`、`data-classic-canvas-pilot-view` 后调用 `sync()` 重绘 canvas。
- 保持规则：`pilot.update(state)`、面板关闭再打开、切走账本页签再切回、其他弹窗盖上再移走，**都保持当前视图**（隐藏期间切视图也记住，重新可见时按新视图画）。
- 重置规则：只有 `destroy()` 后重新 `mount` 才回到默认 `month`；`destroy()` 后再 `setView` 为空操作（保留销毁时的 `view` 只读值）。
- 余额/隐藏：当前视图对应模型为 `null`（坏 state / VM 抛错）时，`syncNow` 调用 `hide()` 隐藏覆盖层与热区，旧 DOM 账本回退可用。

## 5. 交互与 a11y 细节

- **真按钮**：覆盖层内新增 `div.classic-canvas-pilot-hotspots`（`role="group"`、`aria-label="账本视图切换"`），内含两个原生 `<button type="button">`：
  - 「今日小结」：`aria-label="今日小结：查看今日进账、已卖、流失与现金"`；
  - 「月报摘要」：`aria-label="月报摘要：查看本月营收、目标进度、出餐流失、评级与奖杯"`；
  - 均有 `aria-pressed="true|false"` 随当前视图同步；`textContent` 即按钮名，原生可 Tab 聚焦（未设负 tabindex），Enter/Space 触发原生 click。
- **几何**：热区层由 JS 按 `.modalbody` rect 与 canvas `object-fit: contain` 算出实际内容区（`rect.width/height - 6`，对应覆盖层 3px 边框），绝对定位在 frame 内；按钮按百分比覆盖顶栏两枚画布标签：
  - 今日小结 `left:2.5% top:3.6667% width:14.1667% height:8.6667%`（对应逻辑坐标 x=24 y=22 w=136 h=52）；
  - 月报摘要 `left:17.5%`，其余同尺寸（x=168）。
  - TS `drawPilotTabs` 的坐标与 CSS 必须同步改；备注见 §8。
- **触控与透明**：`.classic-canvas-pilot-tab` 背景/文字透明、`border:0`、`min-width:44px`、`min-height:44px`、`touch-action:manipulation`；`:focus-visible` 显示浅色描边 + 红色外环。`.classic-canvas-pilot`、`.classic-canvas-pilot > canvas`、`.classic-canvas-pilot-hotspots` 均 `pointer-events:none`；仅按钮 `pointer-events:auto`。
- **点击语义**：click handler 先 `preventDefault()` + `stopPropagation()`，再 `selectView(next)`；不调用 `panelActions`、不派发游戏事件、不写 state。浮层 append 在 `document.body`，本就不在 `.modal` 内；阻止冒泡是额外保险。
- **可见性同步**：`hide()` 同时置 `frame.hidden = true` 与 `hotspots.hidden = true`；只有 `syncNow` 通过 modal/pane/body/模型/rect 全部检查并完成绘制后才 `frame.hidden = false; hotspots.hidden = false`。初始创建时热区层 `hidden = true`。
- **读屏**：frame 不再设 `aria-hidden="true"`（否则会吞掉热区按钮）；canvas 仍 `aria-hidden="true"`；原 DOM 账本始终保留、不删除，是回退与读屏来源。
- **fail-open**：
  - flag 关闭（`enabled !== true` 或 query 非 1/on/true）：在 `createElement` 之前直接返回 `offHandle`，零 DOM 写入、零节点创建、零监听；`setView` 空操作。
  - 无 Canvas2D / `getContext` 抛错：只创建过 `canvas` 探路（与 mb110 测试断言 `created === ["canvas"]` 一致），返回 `unsupportedHandle`，不 append、不抛、不绑监听。
  - 坏 state：`buildCanvasPilotViews` 捕获异常返回双 null；`update/sync` 不抛，覆盖层与热区隐藏，旧 DOM 账本可用。
  - `destroy()` 只移除 frame（含 canvas、热区层、两按钮）并解绑 resize/按钮监听；modal/pane/旧 DOM 账本节点一个不动。

## 6. 测试与结果（定向）

命令（在 `game/`）：

```powershell
npx tsc --noEmit
npx vitest run tools/mb111-canvas-s4.test.ts tools/mb110-canvas.test.ts --no-file-parallelism
```

结果：

- `npx tsc --noEmit`：通过（无输出，exit 0）。
- `npx vitest run tools/mb111-canvas-s4.test.ts tools/mb110-canvas.test.ts --no-file-parallelism`：
  - `tools/mb111-canvas-s4.test.ts`：**6/6 通过**
  - `tools/mb110-canvas.test.ts`：**6/6 通过**
  - 合计 **2 files / 12 tests passed**。

新增 6 例覆盖：

1. **双视图纯映射**：今日逐字段等于 `topbar.today/stats/shownDate/openPill`（含具体 `served=42/lost=3/todayCustomers=25`），月报逐字段等于 `left.monthReport`；`buildCanvasPilotViews` 一次给出两视图；`JSON.stringify(state)` 前后不变；今日画布包含真实今日数字且不混入月报营收。
2. **缺省/坏 state 不抛**：`null/undefined` → 双 null；`{}` 照 VM 兜底零值；NaN/负数/Infinity 不抛；getter 抛错 → 双 null；今日空模型只写「暂无可用今日数据」且不含 `¥`。
3. **视图切换状态机**：默认 month；`setView("today")` 只重绘为今日；同值不重绘；`update(state2)` 保持 today 并用新 state 数字重绘；隐藏后切 month + 重新显示 update 保持 month；非法值忽略；`destroy` 后 `setView` 无效；state 不变。
4. **flag 关闭/无 Canvas2D/getContext 抛错**：`enabled:false`、`?canvasPilot=0` 零 `createElement`、零 append；`getContext` 返回 null / 抛错时 `enabled:true, mounted:false`，仅创建 `canvas`，`update/setView/sync/destroy` 均不抛。
5. **热区按钮与 a11y**：两枚 `button`、`type=button`、`textContent`、非空 `aria-label`、`aria-pressed` 初值正确、`role=group` 容器；点「今日小结」/「月报摘要」各触发 `preventDefault` + `stopPropagation` 一次，视图与 `aria-pressed` 同步、重绘内容切换、state 不变；读取真实 CSS 断言 button `min-width/min-height:44px`、热区与 canvas `pointer-events:none`、按钮 `pointer-events:auto`、存在 `:focus-visible`。
6. **热区同步与回收**：未 update/面板未开时 frame 与热区层均隐藏；可见时显示并按 rect 定位；切走账本页签、其他 `.modal` 盖上、面板关闭都同步隐藏；恢复后同步显示；`destroy` 后 frame 从 body 移除、按钮 click 监听归零、旧 DOM 账本节点仍挂原 pane 且 modal/pane 未被改动。

## 7. 复现与验证状态

- 已跑：`npx tsc --noEmit`、上述定向 vitest（2 文件 12 例）。
- 未跑（按任务边界留给 W0）：build、全量 vitest、真浏览器 `mb111_probe.py`、无障碍走查、触控尺寸实测、帧差、四种子、部署。本切片新增测试使用假 DOM；真浏览器中热区与画布标签的像素对齐、`object-fit: contain` 下的点击落点、`focus-visible` 外观仍需 W0 真界面探针确认。

## 8. 边界 / 已知风险

1. **坐标耦合**：TS `drawPilotTabs` 与 CSS 百分比位置是手工同源的两份坐标；后续改标签尺寸/位置必须同时改两处（两处注释已互相标注）。
2. **边框假设**：热区层几何按覆盖层 CSS 3px border 计算（`rect - 6`）；若改 border 宽度需同步改 `syncNow` 里的 `6`。
3. **无方向键 roving tabindex**：采用 `role="group"` + 两枚独立 `aria-pressed` 按钮（两枚都是 Tab 停靠点），未做 `role="tablist"` 的 ArrowLeft/ArrowRight 方向键切换。若后续要严格 tablist 模式需补 roving tabindex 与方向键并同步 aria。
4. **今日视图文案截断**：`openPill.wide` 较长，窄覆盖层下由 `fitText` 以 `…` 截断，不丢数据但可能显示不全；属外观层待真界面确认项。
5. **真鼠标/触屏路径未在本切片实测**：单测用假 DOM 的 `dispatch("click")` 验证监听与状态，真实浏览器事件、Tab 焦点序、44px 实测由 W0 探针兜底。
6. **并发工作区**：`panels.ts` / `classic-v5-a11y.css` 的改动来自并行任务，不在本任务文件范围内；提交时请按归属拆分。
