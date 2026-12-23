# fork53 · MB87′ 给手 · 三枚气泡（日循环 2.0 · 批 2/4）

> 老板拍板 m22414「A（推荐）开工」；方案 v2 `docs/设计/日循环2-2026-12-23/`（`01-方向.md`、`02-成稿.html` §5 形式 / §6 四批 / §10 表 10-1、`03-交付.md` §六 MB87′ 行 / §七 A4 A5 A6 A7 A8、`design.json` targets）。
> 本批是四批里的**第二刀：把「手」还给玩家**——MB86′ 已把店点亮、牌真开档、40 秒真走 120 分钟，但营业中**没有任何可点的东西**。本批让 sim 现成的三件事在**该出现的那一分钟**冒成店里的头顶气泡（同一时刻 ≤1 枚、停 8 秒、不点无惩罚、收回「手边」1 枚）；**不改任何数值、不新增效果、不写话术**（客人说话 / 飘字 / 今日之最是 MB88′）。
> **先读**：`runs/mb87/02-气泡对账.md`（W3 自己写的逐分钟实测对账，168 行，带 file:line）——本任务书里所有阈值/字段/坑都以它为准，有冲突以源码与对账为准并在回执里指出。

## 0. 你的树与分支

- 工作树：`D:\项目\REA\REA\重构\老友粉店\.agents\worktrees\fork53`（现在 `batch/mb87-recon @ e3e1d47e`，干净）。
- **等主窗消息说「main 已含 MB86′」再开**：`git fetch` 不需要（同仓）；`git -C <树> checkout -B batch/mb87-bubbles main`。起点必须是含 MB86′ 合并提交的 main（≥ 主窗合并后的 sha）。先读 fork51 已合入的 `game/src/flow/liveDay.ts`、`shell.ts` 的 live 段、`render/world.ts` 的 daily 开关——**MB86′ 的对外契约（§4.1–4.4 of `fork51-mb86.md`）就是你接手的现实**，名字对不上以代码为准并在回执说明。
- 端口：dev **4253**、preview **4254**（`http://localhost:4253/`、`http://localhost:4254/`；别占 W1 的 4249/4250）。dev：`Start-Process cmd /c 'npx vite --port 4253 --strictPort --host 127.0.0.1 > ..\runs\.tmp_mb87_dev4253.log 2>&1'`。preview 前先 `npm run -s build`。
- 提交到分支，**不 push**；收工把自己起的进程停掉；临时日志 `runs/.tmp_*` 在回执点名。

## 1. 一句话目标

营业中（live）**每分钟重算一次**：`frenzyManualCheck(state).ok` / `shiftCheck(state,"serve").ok` / `shiftCheck(state,"pull").ok` 三件事里谁 ok 就冒谁的气泡（优先级 **开热卖 > 亲自端碗 > 招呼熟客**），同一刻只有 1 枚头顶气泡停 8 秒；不点→8 秒后收进底栏「手边」1 枚小钮（仍可点；条件消失即撤）；点了→当刻**重查 ok 后直接调 sim 现成口**（`frenzyManualStart` / `shiftStart(state,"serve")` / `shiftStart(state,"pull")`），`fireUsed+1`，气泡清掉，生意继续跑。**开档第一分钟：热卖与端碗绝不会冒**（gauge=0、waiting=0），最先能冒的是「招呼熟客」（现金 ≥30 时）。三臂照旧：`A=0 / B=2 / C=3`（`armFireMax`，`resolveArm`）；**探针必须显式 `?arm=B` 或 `?arm=C`**（无参空 storage 约 1/3 落 A＝整天 0 气泡）。营业中遇到事件挂起：收气泡与手边，顶条下浮一张**事件纸条**（真事名 + 两枚选项 + 倒计时），6 秒不点自动选 0 号（`resolveEvent(state,0)`），纸条消失、时钟继续。

## 2. 红线（先看）

- **`game/src/sim/**`、`game/src/data/**` 一行不改**（不改 `FRENZY_*` / `SHIFT_*` / `SPAWN_BOOST_CAP`，不新增效果）。三枚气泡只调 sim 现成导出口。
- **不调 `fireOnce`**（那是 runDay 的预支口径；第 1 天只有 pull 能成）；live 点气泡 = 当刻重查 check → ok 才调对应 sim 函数 → `fireUsed+1` 落盘。
- **不改 runDay 的对外行为**（mb81/mb83/mb84 单测与 `ops_probe` 是守门）；不动旧 HUD/guide/panels；不碰别人的探针与 framediff 基线（**不许 `--save-baseline`**）；不改 `docs/ACCEPTANCE.md`、`.junshi/**`、`runs/**`（`runs/mb87/01-计划.md` 是主窗写的，你只读）。
- 不接 AI、不写新文案池/新台词（气泡只用短标签：`开热卖` / `我去端碗` / `招呼一声`；事件纸条只显示 `data/events` 里该事件的真标题与选项文案）。仍沿用既有 `data-ai` 属性与本地模板路径。
- 无参默认面 = live（带气泡）；`?daily=box` = 旧纸盒（**本批气泡只活在 live**，box 不动）；`?mode=classic` 零变化。

## 3. 可以改 / 可以新建的文件（只许这些）

改：
- `game/src/flow/shell.ts`、`shell.css`（live 里的气泡层/手边/事件纸条/倒计时/点击接线/快照恢复；四幕纸件与旧钩子不动）
- `game/src/flow/liveDay.ts`（如需要：把「当刻可冒谁 / 点击结算 / 事件自动选 0 / 快照」的纯逻辑挂进来或从新文件 re-export；**对外旧名字与行为不许变**）
- `game/src/main.ts`（**只**为 MB87′ 必需的最小接线，例如新建档 seed 的确定入口——见 §4.7；改前在回执说明改了什么、为什么）
- `game/src/render/world.ts`（只在确需时；上一批已改的 daily 开关不动语义）
- `game/index.html`（如确需）

新建：
- `game/src/flow/hand.ts`（**纯逻辑，不 import Phaser / 不碰 DOM**：优先级、可冒判定、点击、手边、事件倒计时状态机；供 shell 与单测共用）
- `game/tools/mb87.test.ts`（vitest，只增不减）
- `tools/gate/mb87_probe.py`（Playwright 真界面探针，watchdog `arm("mb87")`；默认 `--url http://localhost:4254/?arm=B`，`--mutate` 至少两档）
- `game/data/evidence/mb87-2026-12-23/**`（探针 JSON、截图、消融红样 txt）
- `docs/批MB87-给手-2026-12-23.md`（开罗怎么做的 / 本作怎么做 / 判据 / 探针清单与读数 / 消融 / 新缺口 **P1401–P1406** / 复现命令）

## 4. 对外契约（写死，探针 / 单测 / MB88′ / MB89′ 按名字接）

### 4.1 `game/src/flow/hand.ts`（纯函数，全部接受 `state: GameState`）

```ts
export type HandKind = "frenzy" | "serve" | "pull";
export const HAND_ORDER: readonly HandKind[] = ["frenzy", "serve", "pull"];   // 同刻多枚 ok 时只冒排第一的
export const BUBBLE_MS = 8000;        // 头顶气泡停留墙钟毫秒；到点未点→收回手边
export const EVENT_PAPER_MS = 6000;   // 事件纸条倒计时（到点自动选 0 号）
export const HAND_LABEL: Record<HandKind, string>;   // frenzy:"开热卖" serve:"我去端碗" pull:"招呼一声"

/** 当刻三件事各自的 ok（纯读 sim 的 check：frenzyManualCheck / shiftCheck(serve/pull)）；不修改 state */
export function handChecks(state: GameState): Record<HandKind, boolean>;
/** 当刻「能冒的」按 HAND_ORDER 排（= handChecks 过滤后）；空数组=这一刻没有可冒的 */
export function handChoices(state: GameState): HandKind[];
/** 当刻该冒的头顶气泡（handChoices[0] ?? null）；fireUsed 上限判断不在纯函数里做——见 4.3 */
export function topHand(state: GameState): HandKind | null;

/** 点一枚（气泡或手边同一入口）：当刻重查 check；ok 才调 sim 现成口并返回 {ok:true,kind}；不 ok 返回 {ok:false,kind} 且 state 一字不动 */
export function useHand(state: GameState, kind: HandKind): { ok: boolean; kind: HandKind };
//  ok 时：frenzy → frenzyManualStart(state)；serve/pull → shiftStart(state, "serve"|"pull")。不得自己改 cash/gauge/until/count。

/** 盈利/支出/名额已由 sim 函数写入 state；调用方（shell）只在 ok 后做 fireUsed+1 + 落盘 + 重算 */
```

**硬要求**
1. `useHand(s, k)` ok 时：`s` 与 `对同一份克隆直接调 sim 函数` **deep-equal**（三种 k 各测）；不 ok 时 `s` 不变。
2. `handChecks` 只读 sim 的 check（`frenzyManualCheck`、`shiftCheck`）；不得靠 `frenzy`/`shift` 内部字段自己拼一个近似判定；三函数各自的 `block/short` 原因不显示在气泡上（不写「还差 X」——那是话术，MB88′）。
3. `topHand` 的优先级：`frenzy > serve > pull`；**开档 m0（现金 ≥30）→ `pull`**；gauge<25 时不给 `frenzy`；waiting=0 时不给 `serve`。

### 4.2 三臂与 `fireUsed`

- `arm = resolveArm(storage, location.search, state.seed, now)`、`fireMax = armFireMax(arm)`（`experiment.ts` 既有，不改）。**`fireUsed` 只在 live 运行期有值**，初值 0，随快照持久。
- `fireUsed >= fireMax` → **不再冒新气泡**，手边也撤；`useHand` 不被调用（点也点不到）。
- arm A（fireMax 0）：整天 0 气泡、0 手边、没有任何可点气泡。B ≤2 下，C ≤3 下。
- `?arm=` 显式覆盖并写本地（既有 `resolveArm` 行为）；探针用 `?arm=B` / `?arm=C`；`?arm=A` 单独验。
- 每次成功点击 `fireUsed+1`（最多 `fireMax`）；被 sim `ok=false` 拒掉的不加。

### 4.3 气泡 / 手边 / 事件纸条状态机（墙钟，shell 持有；纯状态可抽进 hand.ts）

- 每分钟（`onWorldMinute` 推进后）、点击后、事件解决后、恢复后：**重算** `topHand(state)`。
- 头顶气泡：当前没有气泡且在冒、且 `fireUsed < fireMax`、且没有 pending 事件 → 冒 `topHand(state)`；`bubble.kind` 记录，`shownAt = now`。
- 8 秒（`BUBBLE_MS`）到墙钟：若还没点 → 气泡收进「手边」（`hand.kind = bubble.kind`）；**手边已有另一枚时不覆盖（先到先得），这枚丢弃**。收回后同一 kind **当天不再重冒**（避免 8 秒循环刷屏）；`shownToday: Set<HandKind>`。
- 气泡显示期间该 kind 的 `check` 变不 ok（例：别人用掉/现金不够）→ 立刻撤（不入手边）；**不重冒**。手边那枚若 `check` 变不 ok → 立刻撤掉。
- 点击（气泡或手边）→ `useHand(state, kind)`：ok → 清气泡/手边、`fireUsed+1`、`flushLive()`、重算；不 ok → 清掉该枚、不扣不加、重算。
- 同一时刻：**≤1 枚头顶气泡 + ≤1 枚手边**。两者可以是不同 kind（例：手边收着一枚「招呼一声」，这时又冒了「开热卖」）。
- **事件**：`state.events.pending` 非空 → 立刻撤气泡（不入手边，不进 `shownToday`？——按「该分钟的事件优先」处理并写进测试：事件结束后可重新冒当时 ok 的）并撤手边；显示 `[data-live-event]` 纸条，倒计时从 `EVENT_PAPER_MS` 开始。到点或玩家点某选项 → `resolveEvent(state, idx)`（默认自动 idx=0）→ 清计时 → pending 应为 null → 重算气泡。**6 秒内 `state.minuteOfDay` / `served` / `cash` / `frenzy` / `shift` 不因任何本批代码改变**（pending 时 sim 自己停表）。`idx` 只能用 0 或 1（`resolveEvent` 越界返回 null 且不清 pending）。若 `resolveEvent` 后 pending 仍非空（异常）→ 保持纸条、重新 6 秒，不白屏。
- 事件纸条出现时 `state.events.pending` 的 `id` → 显示标题与两选项文案：从 `game/src/data/events*.ts` 的既有定义取（`EVENT_*` 或 `eventById`/`eventsFor` 之类既有导出；以源码为准）。标题/选项若超过一行可截断，但必须有 `data-live-event-title` 与两枚 `[data-live-event-choice="0"|"1"]`。
- 收市 / 自然到点：照 MB86′（`finish()` → 晚报）；收市前若 pending 未决，`finish()`/`runDay` 口径里 `resolveEvent(work,0)` 先走默认——与 MB86′/runDay 等价；收市不计操作分。

### 4.4 快照与刷新恢复（`laoyou.daily.live.v1`，本批做）

- 形状（建议，字段名可调但内容必须够恢复；写进文档）：
  `{ v:1, day, month, planId, fireUsed, pace, startedAt, minute, served, pendingSince, state:"<serialize(state) 的字符串>" }`
- 写入时机：每分钟 tick 后、点击后、事件解决后、`visibilitychange`(hidden) / `pagehide` / `beforeunload`、收市前；**目标 = 任何一刻刷新，最多丢 1 个 sim 分钟（或 0）、绝不重复计碗**。收市/进晚报时删除该键。
- 挂载恢复：`normalizeDailySave` 给出 `act==="running"` 时，若 `laoyou.daily.live.v1` 存在且 `v===1`、`planId/day/month` 与 `save` 匹配、`deserialize(snap.state)` 非 null → `applyImported(state, restored)`（`sim/save-io`）→ 继续 live：从 `snap.minute` 起接着走，剩余墙钟 = 剩余分钟 ÷ 当前 pace.speed；`fireUsed/shownToday/pendingSince` 一并恢复（`shownToday` 可由 `fireUsed` 与 sim 状态重推，Simpler：快照里也存 `shownKind` 列表）。刷新后 **不能从 0 重新走**（探针会量「刷新后 minute ≥ 刷新前」）。
- 坏快照（JSON 坏 / v 不对 / 计划不匹配 / `deserialize` null）→ 不白屏：删除坏键，按 MB86′ 旧口径 `runDay(state, save.planId, {fireUsed: save.fireUsed, fireMax})` 一次性落晚报（数字仍对，只是老板没看到过程）。回执里写明你选的口径。
- pending 刷新回来：`snap.pendingSince` 存在且 `state.events.pending` 非空 → 重新给 6 秒纸条倒计时（在文档里写死「重新计时」）。

### 4.5 DOM 契约（探针与 MB88′/MB89′ 用；稳定名字）

营业中（`[data-flow="daily"][data-flow-live="1"]`）：
- 底条 `[data-live-bottom]` 增加属性：`data-hand-arm="A|B|C"`、`data-hand-used="N"`、`data-hand-max="N"`（每次点击后同步）。
- 头顶气泡：`<button data-live-bubble data-hand-kind="frenzy|serve|pull">短标签</button>`，位于 `[data-live-stage]` 内的浮层（绝对定位在店景上沿/客人上方区域，不遮顶条、不遮底条、不溢出视口）；**命中面积 ≥44×44**；带 `aria-label`（如「开热卖（可选）」）。同一刻不超过 1 枚。文字就是 §4.1 的短标签（MB88′ 会把 MB88 的话术叠上去，本批不加）。
- 手边：底栏 `<button data-live-hand data-hand-kind="…">手边：短标签</button>`（有手边时出现；无则不存在/隐藏），≥44×44，可点。底条常驻可点控件合计 ≤3（手边（有才出现）/ 收市 / 节奏）。
- 事件纸条：`<div data-live-event>`（浮在店景上方或底条上沿，不整屏、不盖死店景）内含 `[data-live-event-title]`（事件真标题）、`[data-live-event-choice="0"]`、`[data-live-event-choice="1"]`（两枚 ≥44×44 按钮，文案 = 各自 `label`）、`[data-live-event-count]`（剩余秒，整数 6→0）。点击任一选项=选它；到点自动 0。纸条出现时没有 `[data-live-bubble]`、没有 `[data-live-hand]`。
- 既有钩子全部保留：`[data-live-top] [data-live-day] [data-live-clock] [data-live-served] [data-live-revenue]`、`[data-live-close]`、`[data-live-pace]`、`[data-live-stage]`、四幕旧钩子。不新增 `window.__*` 出口（`debug_exit_gate`）。

### 4.6 main.ts 接线
- 仍按 MB86′ 的 onMinute 唯一入口；`onWorldMinute` 现在除了推进 top 数字外，还要驱动气泡重算（每分钟）。`liveState()` 返回的就是手边的 `live.state`（`useHand` 直接改它）。不新增其它全局。

### 4.7 确定性（A5 实测「热卖气泡在 gauge 过 25 的那一分钟冒」需要）
- 对账实测：4 种子 × 前 5 天，**首日 4 个种子 `frenzyManualCheck().ok` 一次都没有**（峰值 gauge 仅 9）；5 天里只有 seed3 第 2 天 m29 起、seed2 第 4 天 m51、seed4 第 3 天 m108/113 出现过。真实 app 的 seed 是 `newPlayerId()` + `Date.now()`（`main.ts:207`）→ 每次新档都不同，**探针不能靠「首日自然会冒热卖」**。
- 允许的最省做法（你自己定，写进文档）：在 `main.ts` 新建档处加一个**只影响新建档初始 seed** 的 `?seed=N` 查询入口（例：`const seedOverride = Number(new URLSearchParams(location.search).get("seed")); createInitialState(newPlayerId(), Number.isFinite(seedOverride) && seedOverride>0 ? seedOverride>>>0 : Date.now() & 0x7fffffff)`；不改其它地方；`?seed` 只用于新建档/测试）；探针用 node/vitest 先暴力搜一个整数 seed（复用 `createInitialState(newPlayerId(), seed)` 之后 app 首日同样的流程：新档 → MB85 默认三件 → 选「照常开门」→ 逐分钟 tick）使**首日 gauge 在某个可观测分钟 ≥25 且 `frenzyManualCheck().ok`**；固定该 seed 进探针 URL（`?arm=B&seed=N&livepace=slow`）。
- 若最终找不到/代价过大：**退一步并如实记缺口**——探针在真 UI 上验「出现的每一枚气泡都满足对应 check().ok（读快照）」「m0 无热卖/端碗气泡、有招呼熟客气泡」「点招呼现金恰少 30 且 fireUsed+1」「事件 pending 收气泡」；`frenzy` 气泡的出现条件与点击结算只在 vitest 用构造 state 验（`handChecks`/`useHand` 深等）。回执里点名这条缺口，不许写「已实测 frenzy 气泡」。

## 5. 尺寸与可点（探针口径）

- 360×800 营业幕：canvas 可见高度仍 ≥420px；顶条 + 店景 + 底条总高 ≤800；无横向滚动。
- 气泡、手边、事件选项：每枚 ≥44×44 且 `elementFromPoint` 命中自身（或子节点）；不溢出不裁切。
- 文字节点（可见）仍 ≤45（气泡/手边/纸条计进去）；核心可点 ≤10。五视口 360×800 / 375×667 / 390×844 / 430×932 / 1440×900：营业中（有气泡时、有手边时、有纸条时——纸条难遇可跳过）无横向溢出、无被裁控件；桌面店景 ≥630px。
- 气泡不遮顶条（与 `[data-live-top]` 矩形不相交）、不遮底条（与 `[data-live-bottom]` 不相交）、在 stage 内。

## 6. 测试与探针（最低清单）

`game/tools/mb87.test.ts`（vitest，全过；最少这些）：
1. `handChecks` 与 sim check 一致：随机构造/真实开档后的 state，`handChecks(s)[k] === frenzyManualCheck(s).ok / shiftCheck(s,"serve"|"pull").ok`；`handChoices` 顺序 `frenzy>serve>pull`；`topHand` = 第一枚或 null。
2. m0：`createInitialState(...)` 新档 → `openShop` 后 `handChoices` 不含 `frenzy`/`serve`（`frenzyManualCheck.ok===false`、`shiftCheck(serve).ok===false`）；现金 ≥30 时含 `pull`；现金 <30（改 state.cash=29）时不含 `pull`。
3. `useHand` 三 kind 深等：对同一 state 克隆分别调 `useHand(s,k)` 与直接 `frenzyManualStart(s2)` / `shiftStart(s2,"serve")` / `shiftStart(s2,"pull")` 结果 deep-equal；`pull` 后 `cash` 恰少 30；不 ok 的 state（gauge 0 的 frenzy；waiting 0 的 serve；cash 20 的 pull）`useHand` 返回 `{ok:false}` 且 state deep-equal 原值。
4. 每天一次：`useHand` 成功后再 `handChecks` 该 kind 为 false（sim 的 manualDay/serveDay/pullDay 生效）。
5. 手动插入等价：`runDay(s, 牌, {fireUsed:0})` 的中间态对照——把 live 跑到某分钟 k（构造出让 k 时 `pull`/`frenzy` ok 的状态），点一下，再继续到日终；与「起点克隆 → 跑到 k → 直接调 sim 函数 → 继续 tickMinute 到日终」的 report/state deep-equal（证明点气泡 = 在那一分钟调用 sim，不是别的）。
6. 零干预等价仍在：live 一局一次不点 `finish().report` 与 `runDay(s, 牌, {fireUsed:0}).report` deep-equal（至少第 1 天，3 种牌）。
7. 事件：构造/跑到 `events.pending` 非空 → 自动选 0：`resolveEvent(state, 0)` 后 pending 为 null 且 state 与直接调 `resolveEvent(clone,0)` 结果一致；不耗分钟（`minuteOfDay` 前后相等）；`EVENT_PAPER_MS===6000`、`BUBBLE_MS===8000` 常量。
8. 快照 round-trip：live 跑到 k 分钟 → `serialize(state)` 存快照 → `deserialize` → `applyImported` 恢复 → 继续跑到日终，report/state 与不中断跑完全程 deep-equal；`fireUsed`/`minute` 字段保留。
9. 分组与上限（可只测纯函数）：`armFireMax({A:0,B:2,C:3})` 不变；`resolveArm` 显式 `?arm=` 优先（既有测试不回归）。

`tools/gate/mb87_probe.py`（默认 `--url http://localhost:4254/?arm=B`，`--url` 可覆盖；watchdog；`ALL PASS n/n`；`--mutate` ≥2 档：至少 `all-ok`（把 `handChecks` 恒真或去掉 ok 判定 → m0 就冒热卖/端碗 → 红）与 `no-arm`（忽略 fireMax/arm → `?arm=A` 仍冒气泡 → 红）；红样落盘 `game/data/evidence/mb87-2026-12-23/mb87-mutate-<档>.txt`）：
1. `a_three_bubbles`：`?arm=B&livepace=slow`（或 std）新档 → 进 daily → 拍第一张牌 → 营业中在 m0~ 看到 `[data-live-bubble][data-hand-kind="pull"]`（文字「招呼一声」），且**一开始没有** frenzy/serve 气泡；读快照/采样，任一时刻出现的 `data-hand-kind=k` 都满足对应 check 条件（frenzy：gauge≥25；serve：waiting≥1；pull：cash≥30；且今天未用）。
2. `b_frenzy_at_gauge`：按 §4.7 固定 seed（若做了）跑首日：记录每分钟 gauge 与气泡；断言 gauge 首次 ≥25 且 check ok 的那一分钟（或之前最近一次采样）出现 `data-hand-kind="frenzy"`；m0 时刻不在。若 §4.7 退一步，本项改写为「frenzy 气泡的出现/结算只在单测」并在探针输出与文档里如实标 skipped/not_run。
3. `c_click_applies`：点当前气泡（优先 `pull`：`?arm=B&livepace=slow` 首日 m0 的 pull）→ 点击后：快照 `fireUsed` +1、`pullDay==today`、`pullUntil == minuteOfDay+60`（±1 分钟容差按墙钟/采样）、`cash` 比点击前恰少 30；气泡消失；时钟继续（`[data-live-clock]` 还在走，随后仍到晚报）。
4. `d_hand_slot`：不点气泡等 >8s：气泡消失、`[data-live-hand]` 出现且 `data-hand-kind` 与刚才一致、命中 ≥44px；点手边 → 同样生效（fireUsed+1、cash −30）；手边随后消失。
5. `e_cap_arms`：`?arm=A` 全程无 `[data-live-bubble]`、无 `[data-live-hand]`；`?arm=B` 点击成功次数 ≤2（再想点也没得点）；`?arm=C` 能到 3 次（或在允许的 min 内达到上限后不再冒）。读 `data-hand-used/max`。
6. `f_event_paper`：跑到有事件的一天（首日对账无事件：seed1 第 2 天、seed2 第 2 天…；若 §4.7 的 seed 首日无事件，可连跑 2 天或选一个第 2 天有事件的 seed）→ `[data-live-event]` 出现、含 title 与两枚 choice、倒计时在走；出现时无 bubble/hand；不点 → ≈6s 后纸条消失、倒计时后 `pending` 清（读快照 state.events.pending 为空）、时钟恢复；期间 minute 不变。
7. `g_close_early`：营业中点 `[data-live-close]` → ≤2s 到晚报；晚报数字与同牌同日自然跑完（或不点收市）逐字相同、无重复计碗。
8. `h_reload_resume`：营业中（如 m≈30–40）刷新 → 恢复营业中（`[data-flow-live="1"]`）且新快照 minute ≥ 刷新前 minute、`served` 不回退；继续到晚报数字与不刷新一致（允许 ±0 或 1 碗？——必须逐字一致：因为状态从快照恢复）；坏快照（localStorage 写 `laoyou.daily.live.v1 = "{bad"` 再刷新）→ 不白屏，能到晚报（`runDay` 回落）且四数字与正常一致。
9. `i_layout`：五视口（有气泡/手边时）无横向溢出、无 clipped；360×800 canvas 仍 ≥420px；气泡与手边 ≥44×44 命中自身；气泡不遮顶条、底条；营业幕常驻可点控件 ≤3；文字节点 ≤45、核心可点 ≤10。
10. `j_zero_intervention`：`?arm=B` 不点任何气泡到晚报，四数字与 `?daily=box` 同牌同日逐字相同（端到端对账；与 MB86 同口径）。
11. `k_box_classic`：`?daily=box` 下旧纸盒仍无气泡（`.daily-running` 在、无 `[data-live-bubble]`）；`?mode=classic` 仍无 `[data-flow]`、old HUD 在。
12. `l_console`：pageerror 0、console error 白名单外 0。
13. `z_tree_assert`：改动路径 ⊆ 白名单（`game/src/flow/**`、`game/src/main.ts`、`game/src/render/world.ts`、`game/src/ui/**` 仅确需、`game/index.html`、`game/tools/mb87.test.ts`、`tools/gate/mb87_probe.py`、`game/data/evidence/mb87-2026-12-23/**`、`docs/批MB87-给手-2026-12-23.md`）；`git diff <合并起点> -- game/src/sim` 空。

**探针注意**：显式 `&arm=B`/`&arm=C`/`&arm=A`；URL 带 query 时 `dev_guard.source_urls` 已支持（W2 改过）；preview 4254 直接可跑。`livepace=slow`（60s）便于观察 8 秒 / 6 秒；一局 std 40s 也行。别把「随机分组落 A」当产品缺陷。

## 7. 收工前自己跑的（主窗收口还会再跑一遍）
- `npx tsc --noEmit` rc0；`npx vitest run --no-file-parallelism` 全绿（只增不减；现 252 文件/2561 例 + MB86 新增）；`npm run -s build` ×2 同 id（分支名进包，与 main 不同没关系）。
- 新 `mb87_probe` 全 true；`mb87.test.ts` 全过；`--mutate` 红样落盘。
- `?daily=box` 下 `mb81_probe`（无参默认 URL 可能要带 `?daily=box`；以 W1 的适配为准）、`ops_probe` 过（营业中操作不计操作分——若 ops 的点击计数把它算了，先看 `ops_probe.py` 口径，不要改它；在回执说明）。
- `git diff main -- game/src/sim` 空；`copy_gate.py` rc0；`debug_exit_gate.py` rc0；`npm run -s gen:server` rc0。
- 四种子（6.5 分钟）本批没改 sim，回执写「未改 sim，四种子由主窗收口复跑」；若要自己跑，别与长跑同跑，跑后 `git checkout -- game/data/evidence/mb63-2026-12-17/standin-run.json game/data/standin-latest.json`。

## 8. 文档与缺口
- `docs/批MB87-给手-2026-12-23.md`：开罗怎么做的（顾客气泡=一句话需求、点头顶气泡即办；本作三枚气泡=sim 本就有、只是此前被纸盒预支吃掉的三种「伸手」）／本作怎么做（hand.ts 契约、状态机、三臂、事件纸条、快照、seed 入口）／判据（A4–A8）／探针清单与读数（逐分钟气泡表：分钟·gauge·waiting·cash·气泡 kind；五视口截图；8 秒/6 秒实测秒数）／消融／**新缺口 P1401–P1406**（例：真实首日热卖气泡几乎不冒的体感、8 秒 vs 6 秒未经试玩标定、手边先到先得丢弃规则、刷新后 6 秒重计、气泡位置为固定上沿非逐客头顶、`?seed` 仅测试用）／复现命令。
- **不要**改 `docs/ACCEPTANCE.md`、`.junshi/ledger.md`、`runs/**`（主窗收口写）。
- 回执（回主窗 `cs_kyp8R8Qq09`）：做了什么 / 一句话 / 数字怎么动的（gauge 过 25 分钟、气泡出现/点击次数、8 秒与 6 秒实测、五视口读数、首屏增量、vitest 例数、build id）/ 探针多少 / 还剩什么（缺口号）+ 分支名与 HEAD sha + 你起的进程已停。

## 9. 红线（再念一遍）
- `game/src/sim/**`、`game/src/data/**` 一行不改；三枚气泡只调 `frenzyManualStart` / `shiftStart`；不调 `fireOnce`。
- 不接 AI、不写话术、不新建美术；短标签之外不加文案。
- 无参默认面 = live（带气泡）；`?daily=box` 旧纸盒不动；`?mode=classic` 零变化。
- 三绿自己先跑；不许删旧测；不许 `--save-baseline`。
