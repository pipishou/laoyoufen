# fork51 · MB86′ 开灯 · 同一家店（日循环 2.0 · 批 1/4）

> 老板拍板 m22414：「使用聚鲸 AI 工作流（ /jujing-agent-workflow /jujing-design /jujing-junshi /jujing-product /jujing-test ）干活，A（推荐）开工」。
> 方案源（唯一判定）：`docs/设计/日循环2-2026-12-23/01-方向.md`、`02-成稿.html`（§4 四幕 / §5 形式 / §6 四批 / §10 A1–A15）、`03-交付.md`（§六 四批、§七 A 表）、`design.json`（targets.batches）、`04-JHC.md`（scope/not_doing）。
> 本批是四批里的**第一刀：把舞台点亮**。只做「店真的在跑 + 四幕浮在店上」，**不做气泡、不做手边、不做新文案、不做 AI**（MB87′/MB88′ 做）。

## 0. 你的树与分支

- 工作树：`D:\项目\REA\REA\重构\老友粉店\.agents\worktrees\fork51`（现在是旧的 `batch/mb84-beats @ a9fca43d`）
- 开工：`git -C <树> checkout -B batch/mb86-live-shop main`（main = `70c9f4ca`，已含 v2 设计包）；`git status -sb` 确认 HEAD=`70c9f4ca`、树干净、分支 `batch/mb86-live-shop`。
- 端口：dev **4249**、preview **4250**（`http://localhost:4249/`、`http://localhost:4250/`）。起 dev：`Start-Process cmd /c 'npx vite --port 4249 --strictPort --host 127.0.0.1 > ..\runs\.tmp_mb86_dev4249.log 2>&1'`（**不要**直接 `Start-Process npx`）。preview 前先 `npm run -s build`。
- 提交到分支，**不 push**；收工把自己起的进程停掉，临时日志落 `runs/.tmp_*` 并在回执说明（主窗收口清）。

## 1. 一句话目标

**默认日循环（无参数）打开就是那间店**：`WorldScene` 真启动，晨报 / 选牌 / 营业 / 晚报四幕是**浮在店面前的纸件**（不盖死店景）。点一张牌 = 真开档：`plan.effects` → `openShop` → **WorldScene 自己那口钟**按「标准 40 秒走完 120 分钟」（3 分钟/秒）逐分钟吐给 `tickMinute(state)` —— 同一个 sim、同一批客人。营业幕 = 顶条（第 N 天 · 时辰 · 已卖 · 今日营收）+ 整块店景（360×800 高 ≥420px）+ 底条（「收市」+「节奏」）。**此批没有可点的气泡、没有「手边」**；一次都不点的一天，结束后的 `report` 必须与旧 `runDay(state, 牌, { fireUsed: 0 })` **逐字段相同**。

## 2. 开关与兼容（主窗拍板）

- **无参数 = daily 新壳（live 店景版）**；`?daily=box` = 旧纸盒（MB85′ 的 9 秒进度条版，**原样保留**，旧探针 mb81/mb82/mb83/mb84/mb85/ops_probe 主窗收口时统一补 `&daily=box` 继续跑）；`?mode=classic` = 旧手作主线，**一字不动**。
- `?runspeed=` 只对 `?daily=box` 生效（旧行为不动）。live 的节奏用 `?livepace=slow|std|fast` 可选覆盖（默认 std），并持久 `laoyou.daily.pace`（可选）。
- 三臂（`arm` / `fireMax`）本批不动：live 路径只按 `fireUsed: 0` 跑；`resolveArm` 保留，MB87′ 用。
- **不改 `game/src/sim/**`（一行不许）**、`game/src/data/**`、`server/**`、旧 HUD/guide/panels 的 ts/css、`tools/gate/` 里别人的探针、framediff 基线（**不许 `--save-baseline`**）、`docs/ACCEPTANCE.md`、`.junshi/**`、`runs/**`（`runs/mb86/01-计划.md` 是主窗写的，你只读）。

## 3. 可以改 / 可以新建的文件（只许这些）

改：
- `game/src/main.ts`（**只**为 daily 接线：daily 也 `bootWorld`；`onMinute` 在 daily 下把分钟交给 shell 的 live 控制器而不是 `refresh()`；给 world 的 `getSpeed`/`getState` 在 live 运行期改读 shell 的 live 状态；其余旧逻辑不动）
- `game/src/flow/shell.ts`、`game/src/flow/shell.css`（四幕浮店 + live 舞台壳 + 顶条/底条 + 时间线驱动 + 收市/节奏）
- `game/src/flow/runDay.ts`（只许**抽取**共用的「走一分钟 / 收尾成 DailyFacts+beats」给 liveDay 用，**不许改 runDay 的对外行为与结果**——`mb81/mb83/mb84` 单测与 `ops_probe` 是它的守门）
- `game/src/render/world.ts`（只许：daily 下隐藏 WASD 小人并停 `movePlayer`；必要时给 daily 的取景/倍速一个开关参数；**不改任何 `syncActors/syncStaff/syncAmbient` 的 sim 读取口径**）
- `game/index.html`（如确需）

新建：
- `game/src/flow/liveDay.ts`（**纯控制器，不 import Phaser / 不碰 DOM**；只 import sim 与 flow 既有模块）
- `game/src/flow/liveScene.ts`（可选：把 shell 的 live 状态接到 world 的小胶水；也可以直接写在 shell.ts）
- `game/tools/mb86.test.ts`（vitest）
- `tools/gate/mb86_probe.py`（Playwright 真界面探针，默认 `--url http://localhost:4250/`，沿用 `probe_watchdog.arm("mb86")` 写法；`--mutate cover|instant` 至少两档）
- `game/data/evidence/mb86-2026-12-23/**`（探针 JSON、截图 5 视口 × 四幕 + 营业中段、消融红样 txt）
- `docs/批MB86-开灯-2026-12-23.md`（写清：开罗怎么做的 / 本作怎么做 / 判据 / 探针清单 / 读数 / 新缺口 P1396–P1400 / 复现命令）

## 4. 对外契约（写死，MB87′–MB89′ 按名字接）

### 4.1 `game/src/flow/liveDay.ts`

```ts
import type { GameState } from "../sim/state";
import type { CardId, RunDayResult } from "./types";

export const LIVE_MINUTES = 120;                 // 与 DAY_MINUTES 同值；一局 120 个 sim 分钟
export const LIVE_PACE = {
  slow: { seconds: 60, speed: 2 },               // 2 分钟/秒
  std:  { seconds: 40, speed: 3 },               // 3 分钟/秒  ← 默认
  fast: { seconds: 25, speed: 4.8 },             // 4.8 分钟/秒
} as const;
export type LivePaceId = keyof typeof LIVE_PACE;
export function paceFromQuery(search: string): LivePaceId;   // ?livepace=… 否则 std（可读 laoyou.daily.pace 由 shell 决定）

export interface LiveDay {
  /** 真开档后的状态副本（WorldScene 渲染它，而不是主 state） */
  readonly state: GameState;
  /** 已走过的 sim 分钟数（0..120） */
  readonly minutes: number;
  readonly done: boolean;                        // 已到日终（state.dayReport 已生成/已验证）
  /** 推进 1 个 sim 分钟：与 runDay 的 while 体同一套 —— pending 事件走 resolveEvent(state, 0)，否则 tickMinute(state)。返回推进后是否仍未结束。 */
  tick(): boolean;
  /** 把剩下的分钟同步走完（收市 / 异常兜底 / 刷新回落用），返回与 runDay 同形的 RunDayResult（含 report / beats / state） */
  finish(): RunDayResult;
}

/** 从 state 克隆一份、落牌效果（plan.effects / applyActions）、必要时 openShop —— 但不走分钟。非法牌抛 CardUnavailableError（与 runDay 同）。 */
export function startLiveDay(state: GameState, planId: CardId, opts?: { fireUsed?: number; fireMax?: number }): LiveDay;
```

**硬要求**
1. `startLiveDay(state, id, { fireUsed: 0 })` → 循环 `tick()` 到 `done` → `finish().report` 与 `runDay(state, id, { fireUsed: 0 }).report` **deep-equal**，且 `finish().state` 与 `runDay(...).state` **deep-equal**（`structuredClone` 入参不被改）。连续第 1/2/3 天都成立（第二、三天用第一天的结果 state 继续）。
2. `runDay` 与 `liveDay` **共用同一段分钟推进与收尾代码**（抽到 runDay.ts 里的内部函数并 export 给 liveDay，或放 liveDay 被 runDay import——你定，但只抄一份）。**不许** liveDay 里另写一套简化逻辑。
3. `tick()` 必须每推进一分钟就真的调用 sim（`tickMinute` 或 `resolveEvent`），不允许「先 runDay 算完再按分钟回放」。判别法：探针/单测在 `tick()` 到第 k 分钟时读 `live.state` 的分钟/已卖数，应随 k 单调变化且等于 runDay 的对应中间态（可用 `runDay` 的 samples 对照 served）。
4. `finish()` 幂等：done 之后再调返回同一结果；未走完时调用把剩余分钟走完。

### 4.2 `DailyShell` 接口扩展（`flow/shell.ts`）

```ts
export interface DailyShell {
  render(): void;
  /** main.onMinute 在 DAILY_SHELL 下唯一入口：live 运行中就推进 1 分钟并只改顶条数字；其它幕直接忽略（不 render 整屏）。返回是否消费了这一分钟。 */
  onWorldMinute(): boolean;
  /** WorldScene 的 getState 用：live 运行中返回 live.state；否则 null（main 回落主 state）。 */
  liveState(): GameState | null;
  /** WorldScene 的 getSpeed 用：live 运行中返回 pace.speed；否则 null（main 回落 classic 的 speed）。 */
  liveSpeed(): number | null;
}
```

**live 运行期的 DOM 契约（稳定钩子，探针与 MB87′ 都要用）**
- 外层：`[data-flow="daily"]` 上标 `data-flow-live="1"`（live 运行中）与 `data-flow-act="running"`。
- 舞台：`[data-live-stage]` —— 整屏店景区（里面就是 `#game` 的 canvas，**不能被纸底盖住**；`.daily-shell` 在 live 下背景透明）。
- 顶条 `[data-live-top]`：`[data-live-day]`（「第 N 天」）、`[data-live-clock]`（按 `state` 当天分钟数显示「HH:MM」或「已时」）、`[data-live-served]`（已卖碗数，纯数字）、`[data-live-revenue]`（「今日营收 ¥N」）。
- 底条 `[data-live-bottom]`：`[data-live-close]`「收市」（button，≥44×44）→ 立即 `finish()` 进晚报；`[data-live-pace]`「节奏：标准」（button，cycle 慢→标准→快，≥44×44，写 `data-pace="slow|std|fast"`）。**本批底条只这 2 枚**（手边留给 MB87′）。
- 营业中**只许改顶条那几个数字节点**（`textContent`），**不许**每分钟 `render()` 整屏 `innerHTML`（mb81 的整屏重写会闪、会丢焦点）。
- 无纸盒残留：live 下**不再出现** `.daily-running` 的旧纸面板（竖条/「阿莫在掌勺，不用点也会开完。」/进度条/添一把火）；`?daily=box` 才保留它。

### 4.3 四幕在店里
- `.daily-shell`：默认透明、`pointer-events:none`（只让纸件与按钮收点击）；晨报/选牌/晚报的 `.daily-panel` 是**浮在店上的纸件**（`pointer-events:auto`）：半透明纸感或留出店景边窗均可，但**店景 canvas 在四幕都必须可见**（探针 a/b：四幕下 canvas 的可见矩形高度 360×800 时 ≥ 屏高 30%，营业幕 ≥420px）。
- 晨报/选牌/晚报的文案、按钮、钩子**全部沿用 MB81′–MB85′**（`data-flow-cta="to-cards"`、`data-card-id`、`data-flow-next-day`、`data-flow-rename`、`data-flow-dialect`、`data-local-market`、`data-flow-effort="classic"`、`data-flow-cta="craft"`、`data-flow-cta="back-morning"`、`data-flow-cta="deck"`…）。MB85′ 修过的矮屏晨报（`max-height:100%`、`.daily-ai-card` 可滚、页脚/主 CTA 钉在视口内）与 375×667 长文案判据必须继续成立。
- 旧 live 的「分钟表」不需要：顶条时辰可读 `state` 当天已过分钟（`DAY_MINUTES=120`，营业 06:00 起 → 或沿用今天的显示口径，只要与 sim 一致）。

### 4.4 `main.ts` 接线
- `bootWorld()`：daily 也要（进入 daily 且 phase ≠ setup 时，首屏晨报先出、**空闲后**再 `bootWorld()`，不得阻塞首字）。`createGameConfig(onMinute, getSpeed, getState)` 的 `getSpeed`/`getState` 改为优先取 `dailyShell?.liveSpeed()/liveState()`，为空回落原值。
- `onMinute`：函数最前面 `if (DAILY_SHELL) { dailyShell?.onWorldMinute(); return; }`（classic 路径原样不动）。
- `WorldScene` 在 daily：隐藏 player 精灵（`setVisible(false)`）并跳过 `movePlayer`；键盘 WASD 不响应（daily 下）。classic 保持原样（可用 `data.daily` 开关传入，默认关闭 → classic 零变化）。
- daily 下 WorldScene 在 prep/evening 空转时 `tickMinute` 返回 false（sim 自带守卫），live 的 `tick()` 只在 running 且 `done===false` 时被调用。running → evening 的收尾仍走 `applyImported(state, result.state); persistGame(); save={...evening}; persistDaily(); render();`（旧 `finishRun` 的尾部）。
- **刷新**：MB86′ 的 `normalizeDailySave` 仍可把 running 的旧存档用 `runDay` 一次性落晚报（保命，不重复计碗）；「刷新接着走」是 MB87′。但 live 期间要能给出正确晚报（走 `runDay(state, save.planId, {fireUsed: save.fireUsed, fireMax})`）。
- 不新增任何 `window.__*` 出口（`debug_exit_gate` 白名单）。

## 5. 尺寸与可点（主窗口径，探针据此判）

- 360×800 营业幕：`[data-live-stage]` / 其中 canvas 可见高度 **≥420px**（目标 444+ 也可以，由布局决定）；顶条 + 店景 + 底条总高 ≤ 800 不溢出；无横向滚动（`documentElement.scrollWidth <= innerWidth`）。
- 五视口：360×800 / 375×667 / 390×844 / 430×932 / 1440×900 —— 四幕与营业中段均无横向溢出、无被视口裁掉的按钮；**1440×900 营业幕店景高度 ≥630px**。
- 营业幕常驻可点控件 ≤3（本批 2 枚：收市、节奏），每枚 ≥44×44 且命中自身；文字节点 ≤45、可点 ≤10（沿用 mb77/78 计数口径，只数可见节点）。
- 节奏三档真改时长：探针用 `?livepace=fast` 量一局从拍牌到晚报 ≈25s（±4s），标准档 ≈40s（±5s）；`?daily=box` 仍 ≈9s 旧行为。

## 6. 测试与探针（最低清单，名字自定但要在文档里对上）

`game/tools/mb86.test.ts`（vitest）：
1. `startLiveDay` + `tick()` 到 `done` 与 `runDay` report/state 逐字段相等（第 1/2/3 天、至少「照常开门」与一张有把握牌各跑一遍）；
2. `finish()` 中途调用 = 全程 tick；幂等；入参 state 未被修改；
3. `tick()` 每分钟真推进：取第 30/60/90 分钟读 `live.state` 的当天已过分钟/已卖数，与 runDay samples 对照一致；`done` 后 `tick()` 不再动；
4. 非法牌抛 `CardUnavailableError`；
5. `LIVE_PACE` 三档秒数×speed ≈ 120；`paceFromQuery` 解析。

`tools/gate/mb86_probe.py`（默认 preview 4250，`--url` 可覆盖；每项 `{name, ok, msg}`，末尾 `ALL PASS n/n`；`--mutate` 至少两档：
- `--mutate cover`：注入使店景被纸底重新盖住（如 `.daily-shell` 背景纸色/舞台隐藏）→ `a_world_visible` 必红；
- `--mutate instant`：把拍牌改成不经 live（或直接 finish 到晚报 / 0 秒）→ `b_shop_seconds` 与 `c_live_running` 必红。
）：
1. `a_world_visible`：默认无参进 daily，四幕（晨报/选牌/晚报）与营业中 canvas 均可见；360×800 营业幕 canvas 可见高度 ≥420，且 canvas 区域**不是纯色纸底**（读像素或 `canvas` 截图非单色）；
2. `b_shop_seconds`：360×800 标准档拍牌后到晚报耗时 ≈40s（≥35s 且 ≤52s）；`?livepace=fast` ≈25s（≤32s）；
3. `c_live_running`：营业中 `[data-flow-live="1"]`，顶条在跑：`[data-live-served]` 文本先 0 后 >0（或 `[data-live-clock]` 变化），且此时**不出现** `.daily-running` 纸盒（`?daily=box` 才有）；
4. `d_zero_intervention`：不点任何东西到晚报，晚报四个数字与「同牌同日」的 `?daily=box` 跑出来逐字相同（两次都从全新存档起、同一天同一张牌——可用探针读 localStorage 选同 id 牌，或固定走第一张稳牌）；
   - 更硬的口径在单测里（§6.1）；探针这行是端到端对账；
5. `e_close_early`：营业中点「收市」→ 立即（≤2s）到晚报，晚报数字与不点收市那次相同，无重复计碗；成本：live 内部 `finish()` 走完剩余分钟；
6. `f_controls`：营业幕常驻可点控件 ≤3（收市、节奏），均 ≥44×44 命中自身；视觉文字节点 ≤45、可点 ≤10；
7. `g_viewports`：五视口 × 四幕/营业中段：无横向溢出、无 clipped 可见按钮、1440×900 营业幕店景 ≥630px；
8. `h_acts_hooks`：晨报/选牌/晚报旧钩子仍在（`data-flow-cta="to-cards"`、三张 `data-card-id` 各四行、`data-flow-next-day`、`data-flow-effort="classic"`、`data-flow-rename`、`data-flow-dialect`、`data-local-market`）；375×667 长文案晨报不裁（沿用 mb85 k_viewport 口径）；
9. `i_classic_untouched`：`?mode=classic` 下 old HUD（`[data-openpill]`、`#cook`）仍在、无 `[data-flow]`；`?daily=box` 下旧纸盒 `.daily-running` 仍在、约 9s 落晚报；
10. `j_first_paint`：拦 `/world-` 与 `phaser` 请求 1.5 秒 → 晨报文字先出且 `data-flow-cta="to-cards"` 可点；放行后营业幕仍见店景（A11）；并记录首屏 JS 增量（gzip 字节，与合并前 build 对比 ≤15 KB）；
11. `k_console`：pageerror 0、console error 白名单外 0；
12. `z_tree_assert`：本批改动路径 ⊆ 允许清单（`game/src/flow/**`、`game/src/render/world.ts`、`game/src/main.ts`、`game/index.html`、`game/tools/mb86.test.ts`、`tools/gate/mb86_probe.py`、`game/data/evidence/mb86-2026-12-23/**`、`docs/批MB86-开灯-2026-12-23.md`、字体重生文件如确需）；`git diff <起点> -- game/src/sim` 空。
13. `z_console_clean` / `z_sim_diff` 可并入上两项。

**消融红样落盘**：`game/data/evidence/mb86-2026-12-23/mb86-mutate-cover.txt`、`mb86-mutate-instant.txt`（各写明哪几行红）。

## 7. 收工前自己跑的（主窗收口还会再跑一遍）
- `npx tsc --noEmit` rc0；`npx vitest run --no-file-parallelism` 全绿（只增不减，现 252 文件/2561 例）；`npm run -s build` ×2 同 id（分支名进包，与 main 不同没关系）。
- 新 `mb86_probe` 全 true；`mb86.test.ts` 全过；`--mutate cover|instant` 红样落盘。
- `?daily=box` 下 `mb81_probe`（若它无参默认 URL/自找工作台，按你的树能跑就跑；跑不了在回执里写明原因）、`ops_probe` 过。
- `sim` 零 diff；四种子若要跑约 6.5 分钟（可与别的不同跑）——本批没改 sim，回执可写「未改 sim，四种子由主窗收口复跑」。
- `copy_gate.py` rc0；`debug_exit_gate.py` 过；`gen:server` rc0。

## 8. 文档与缺口
- `docs/批MB86-开灯-2026-12-23.md`：开罗怎么做的（顾客气泡=一句话需求、卖什么与卖得怎样在同一条时间线、像素店景是主角；参考 01-方向 §「形式怎么选」）／本作怎么做（liveDay 契约、main 接线、四幕浮店、尺寸）／判据（A1 A2 A3 A8 A9 A10 A11 A14）／探针清单与读数（五视口截图、节奏秒数、canvas 高度、字数、首屏增量）／消融／**新缺口 P1396–P1400**（例：竖屏取景未做导播只做整屏、三档节奏没经试玩标定、刷新续走留 MB87′、气泡/手边留 MB87′、事件纸条暂停时钟体感未验）／复现命令。
- **不要**改 `docs/ACCEPTANCE.md`、`.junshi/ledger.md`、`runs/**`（主窗收口写）。
- 回执（回主窗 `cs_kyp8R8Qq09`）：做了什么 / 一句话 / 数字怎么动的（秒数、店景 px、首屏增量、vitest 例数、build id）/ 探针多少 / 还剩什么（缺口号）+ 分支名与 HEAD sha + 你起的进程已停。

## 9. 红线
- `game/src/sim/**` 一行不改（包括不能为了 live 去改 `tickMinute`/`DAY_MINUTES`）。
- 不新建美术、不接 AI、不写新文案池（顶条/底条文字除外：第 N 天、时辰、已卖、今日营收、收市、节奏）。
- 无参默认面必须是 live；`?daily=box` 保旧纸盒；`?mode=classic` 零变化（旧探针、framediff、mobile 117 不受影响）。
- 三绿（tsc / vitest / build）自己先跑；不许删旧测。
