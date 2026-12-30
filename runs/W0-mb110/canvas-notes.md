# MB110′ · S3「单屏 canvas 试点（默认关）」最小切片

日期：2026-12-30 · 范围：只读账本「月报摘要」试画，W0 负责接线。未改 `hud.ts` / `panels.ts` / `index.html` / `sim` / 经济 / 存档 / schema。

## 1. 试点选哪屏

- 选 **账本 → 月报摘要**（`classicWorkbench(state).left.monthReport` + `topbar`）。只读、无输入、无热区、数据面窄，适合验证「真实数据 → 单屏 canvas」；不选 `live` / `workbench` / 灶台等交互最密屏。
- 只画已有 VM 字段，不造 V6 样张数字：
  - 期间：`monthIndex` → `第 N 年 · M 月`（按 VM 的 0 基月份还原）；
  - 本月营收/目标/进度：`revenueText` / `targetText` / `progressPct` / `progressText`；
  - 出餐/流失/工资：`served` / `lost` / `wages`（`wages` VM 无现成文本，复用 VM 同款 `formatMoney`）；
  - 满意度：`satisfactionAvg`，`null` 显示 `—`；
  - 评级：`gradeLevel` / `gradeMax` / `gradeChip.label` / `grade.ready`；
  - 现金：`topbar.stats.cashText`；
  - 奖杯：`trophies` 前两条的 `name` / `display` / `pct` / `earned`。
- 没有编造状态句、对话气泡、固定动作词等 V6 样张概念；`{}` 照 VM 兜底画零，坏 state 返回 `null` 并让 DOM 原样可用。

## 2. 文件（均在允许写范围内）

- `game/src/ui/classicCanvasPilot.ts`（新建）
- `game/src/ui/classic-v5-canvas-pilot.css`（新建）
- `game/tools/mb110-canvas.test.ts`（新建，6 例）
- `runs/W0-mb110/canvas-notes.md`（本文件）

## 3. API

```ts
import {
  parseCanvasPilotFlag,
  mountClassicCanvasPilot,
  type ClassicCanvasPilotHandle,
} from "./ui/classicCanvasPilot";

const on = parseCanvasPilotFlag(location.search);
const pilot: ClassicCanvasPilotHandle = mountClassicCanvasPilot(hudRoot!, { enabled: on });
pilot.update(state); // 在 panels.render(state, score) 之后调用
// pilot.sync();    // 需要时手动重算；resize / hidden 变化已自动触发
// pilot.destroy(); // 拆除覆盖层与监听，DOM 账本不动
```

- 开关：`enabled === true` **并且** query 为 `?canvasPilot=1`（也认 `on` / `true`，忽略大小写和首尾空格）才挂载；缺省、`?canvasPilot=0`、`off` / `false` / 未知值 → 关闭。
- 默认关：`enabled:false` 或 query 关闭时，`mountClassicCanvasPilot` 直接返回只读句柄，**不创建任何节点、不 append、不绑定监听**（零 DOM 写入）。
- 无 Canvas2D / `getContext` 抛错：返回 `enabled:true, mounted:false`，不 append 任何节点，`update/sync/destroy` 均为空操作；原 DOM 账本即回退。
- 挂载后：canvas 覆盖层 append 到 `document.body`（不是 `#stage` 内，避免舞台 transform 缩放），`position:fixed` 对齐 `.modalbody` 的 `getBoundingClientRect()`；`pointer-events:none`，页签/关闭键仍可点，滚轮与选择事件穿到底下 DOM 账本。**原 DOM 从不删除。**
- 显示条件：面板 `.modal` 未隐藏、`[data-pane="ledger"]` 未隐藏、当前没有第二个可见 `.modal`（例如今日牌/手册/设置盖上来时自动隐藏）、`.modalbody` 有正尺寸；否则隐藏覆盖层。`MutationObserver` 监听 host 子树 `hidden` 属性变化，切页签自动显隐，无需改 `panels.ts`。

## 4. 给 W0 的具体接线点

### 4.1 样式（`game/index.html`）

在第 29 行 `<link rel="stylesheet" href="./src/ui/classic-v5-cookmanual.css">` 之后、favicon 注释之前加一行：

```html
<link rel="stylesheet" href="./src/ui/classic-v5-canvas-pilot.css">
```

（该表只在 `.classic-canvas-pilot` 节点存在时生效；flag 关闭时页面无该节点，不产生视觉/DOM 变化。）

### 4.2 `game/src/main.ts`

1. 顶部加 type-only 引入（不增加运行时 chunk）：

```ts
import type { ClassicCanvasPilotHandle } from "./ui/classicCanvasPilot";
```

2. 第 251 行 `let panels: Panels | null = null;` 旁：

```ts
let classicCanvasPilot: ClassicCanvasPilotHandle | null = null;
```

3. `ensurePanels()` 第 256-259 行的动态 import 改成（`mountPanels` 之后立刻挂试点；挂载时还没有 state，等 `refresh()` 送第一份）：

```ts
panelsLoading = import("./ui/panels").then(async ({ mountPanels }) => {
  panels = mountPanels(hudRoot!, panelActions);
  const { mountClassicCanvasPilot, parseCanvasPilotFlag } = await import("./ui/classicCanvasPilot");
  classicCanvasPilot = mountClassicCanvasPilot(hudRoot!, {
    enabled: parseCanvasPilotFlag(location.search),
  });
  return panels;
});
```

4. `refresh()` 第 1522-1524 行：在 `panels?.render(state, score);` 之后加：

```ts
classicCanvasPilot?.update(state);
```

- 必须在 `panels.render` **之后**调用，这样面板自动打开账本（`pendingReport` 那年）时 overlay 能拿到最新 state 并判断可见性。
- `hud.ts` / `panels.ts` 无需改：页签内切换不触发 `refresh()` 的问题由 `MutationObserver` 兜住，它用上一次 `update(state)` 保存的 state 重画。
- 若希望 pilot 完全懒加载且不阻塞面板首开，可把 `await import` 改为 `void import(...).then(...)`；那样需在该 `.then` 里补一次 `classicCanvasPilot?.update(state)`（`state` 是 main 模块变量），避免首开面板时没有第一帧。

## 5. 判据与本次自检

### 已满足（本切片，机检）

- `npx tsc --noEmit`：通过（无输出，exit 0）。
- `npx vitest run tools/mb110-canvas.test.ts --no-file-parallelism`：**6/6 通过**。
- 6 例覆盖：
  1. flag 真值表：缺省/0/off/false/未知关；1/on/true/嵌套 query 开；`?canvasPilot` 空值关。
  2. 真实数据映射：营收/目标/进度/出餐/流失/工资/满意度/评级/现金/奖杯逐项来自 `classicWorkbench(state)`；`JSON.stringify(state)` 前后不变。
  3. 空/坏 state：`null`/`undefined` → `null`；`{}` → VM 零值且满意度 `—`；`NaN`/负数/坏类型不抛；getter 抛错被捕获返回 `null`。
  4. flag 关闭零 DOM 写入（连 `createElement` 都不调用）；`?canvasPilot=0` 同；无 Canvas2D 返回 `mounted:false`、不 append、不抛。
  5. 纯绘制：有效模型写出真实数字文本；空模型只写「暂无可用月报数据」，不出现 `¥` 假数字。
  6. 开启路径（假 DOM）：创建并 append 覆盖层；面板未开不显示；账本页签可见时显示并按 `.modalbody` rect 对齐（10/20/900/500）；其他可见 `.modal` 盖上来时隐藏；切走账本只隐藏覆盖层；`destroy` 拆除后原面板/页签节点仍在。
- 纯函数/控制器不写 state、不调 rng、不碰 sim/经济/存档/schema；源码无写 state 调用。

### 还需 W0 接完后验证（本切片未跑，不冒充通过）

- flag off：逐点帧差 = 旧 baseline、四种子逐位不变、原探针 15/15、无额外 DOM/监听（`mount` 早期返回）。
- flag on：账本月报屏的键盘可达/aria/44px/无溢出清单、fps/绘制/堆预算。
- 本切片是只读屏，**没有**透明 DOM 热区层（该屏不需要点击）；S3 完整「点击走上层透明 DOM 按钮」范式需在交互屏（如 S4 workbench）再验。

## 6. 未做 / 仍开

- **S4（workbench / live / 灶台等交互屏迁 canvas）未做**：透明热区、输入、点击回写、a11y 等价清单均未开始。
- **S5（全量切换 / 删 DOM 回退 / 默认开）未做**：旧 DOM 仍保留，删 pilot 即回原状。
- 本批只交 S3 的最小验证切片，不改 `flow/shell.ts` 路由、不改 `hud.ts` / `panels.ts` / `index.html`；W0 接线后才进入整批验收。
- 未 build / commit / deploy / 跑探针（按任务边界）；已知风险：W0 若漏加 CSS link，覆盖层会以无样式 block 呈现；若漏在 `refresh()` 调 `update(state)`，则不显示（无 state 不会画假数据）。
