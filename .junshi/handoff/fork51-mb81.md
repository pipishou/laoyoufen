# fork51 · MB81′ 日循环壳（方案 A 第一步 · 批 1/5）

> 老板拍板（m20885）：「按照最新方案A 五批全做执行，做好测试和验收」。本批是五批里的**最小端到端切片**。
> 读这篇之外先读：`docs/设计/AI轻量化-2026-12-21/02-成稿.html`（成稿）、`docs/产品/AI轻量化-2026-12-21/03-方案.md`（接口与牌库）、`docs/产品/AI轻量化-2026-12-21/product.json`（验收 A1–A14）。

## 0. 你的树与分支

- 工作树：`D:\项目\REA\REA\重构\老友粉店\.agents\worktrees\fork51`
- 分支：`batch/mb81-daily-shell`，起点 = `main`（`0f9e012a`，已含 MB77′–MB80′ 合并）。开工先 `git -C <树> switch -c batch/mb81-daily-shell main`（或主窗已建好分支，直接 `git status -sb` 确认在 `batch/mb81-daily-shell` 且 HEAD=`0f9e012a`）。
- 端口：dev **4249**、preview **4250**（`http://localhost:4249/`、`http://localhost:4250/`）。起 dev 用 `Start-Process cmd /c 'npx vite --port 4249 --strictPort --host 127.0.0.1 > ..\runs\.tmp_dev4249.log 2>&1'`（**不要**直接 `Start-Process npx`，会继承句柄把 harness 挂起）。收工把自己起的进程停掉。
- 提交到分支，**不 push**；commit 后回执主窗。

## 1. 一句话目标

**清存档打开 `/?mode=daily` → 看阿莫的晨报 → 点一张牌 → 阿莫自动把一天开完 → 收晚报 → 次日晨报**；玩家每天只点 3 下（选牌前 1 下看牌、拍牌 1 下、收晚报 1 下），外加最多 2 下可点的「添一把火」。文案全部本地模板，**不接 AI**（MB82′ 才接）。

## 2. 开关与兼容（主窗拍板，五批统一口径）

- URL 参数 `mode`：`?mode=daily` → 新日循环壳；`?mode=classic` → 旧主线原样。
- **本批（MB81′）到 MB84′：无参数默认 = 旧主线 classic**（这样 30+ 支旧探针、framediff、mobile_probe 117 全部不受影响）；**MB85′ 才把无参数默认翻成 daily**，同时主窗统一给旧探针补 `?mode=classic`。你不要提前翻默认。
- 旧主线文件（`hud.ts / hud.css / hud.responsive.css / mobile.css / panels.ts / panels-mobile.css / guide.ts / guide.css / recpipe…`）**一律不改**。`?mode=classic` 或无参数时 DOM 与现在逐字节一致。
- 玩家从旧主线能进新壳的可见入口本批**不做**（MB85′ 做「自己看店」互跳），本批只认 URL。

## 3. 可以改的文件（只许这些）

- 新 `game/src/flow/**`：建议 `types.ts` `cards.ts` `runDay.ts` `template.ts` `shell.ts` `shell.css`（名字自定，但对外接口照 §4 命名，后面四批要按名字接）
- 改 `game/src/main.ts`（**只**为：解析 `mode`、在旧主线挂载点旁按 mode 分流、把 `state` / 保存函数 / 进游戏后回调交给 shell；尽量不要动旧逻辑）
- 改 `game/index.html`（如需要引入 `shell.css` 一行）
- 新 `game/src/flow/shell.test.ts`、`game/tools/mb81.test.ts`（vitest 只增不减）
- 新 `tools/gate/mb81_probe.py`、`tools/gate/ops_probe.py`
- 新 `game/data/evidence/mb81-2026-12-21/**`
- 新 `docs/批MB81-日循环壳-2026-12-21.md`
- **禁止**：`game/src/sim/**`（一行不许改）、`server/**`、旧 UI 的 ts/css、`docs/ACCEPTANCE.md`、`.junshi/**`、`runs/**`、`tools/gate/` 里别人的探针、framediff 基线（`--save-baseline` 不许跑）。

## 4. 对外契约（写死，MB82′–MB85′ 依赖）

### 4.1 模块与导出

`game/src/flow/cards.ts`
```ts
export type CardId = string;
export interface CardDef { id: CardId; name: string; do: string; stake: string; why: string; /* 本地模板一句 */ }
// MB81′ 先放 3 张最小牌池（MB83′ 再换成 12 张完整牌库 + 可用性/行情/段位过滤）：
//   open_regular 照常开门（永远可用，什么都不改）
//   sour_up     酸笋发酵拨到 60（soup:0 40→60）
//   two_toppings 加两样浇头（酸笋 + 豆豉）
//   one_more_yuan 每碗加一元（最便宜在架款 price+1）——可选第 4 张；至少 3 张可选
export const CARDS: readonly CardDef[];
export function cardById(id: CardId): CardDef | undefined;
export function cardAvailable(state: GameState, id: CardId): boolean; // MB81 可只做基本判断
export function pickCards(state: GameState): CardDef[]; // 确定性（不耗 sim rng）；返回 3 张：1 稳 + 2 有赌性；无参数无 Date/Math.random
```

`game/src/flow/runDay.ts`
```ts
export class CardUnavailableError extends Error {}
export interface DailyFacts {
  day: number; weather: string; phase: string;
  served: number; revenue: number; cost: number; cash: number; cashDelta: number;
  score: number; topDish: string; newRegulars: number; lostMain: string; // 流失主因（取不到可空串）
  events: string[]; memory: string[]; // memory = 最近 7 天摘要（字符串）；events = 今天自动回掉的事件标题
  settledMonth: boolean; notices: string[];
}
export interface Beat { atMin: number; kind: "serve"|"praise"|"combo"|"milestone"|"bills"; text: string }
export interface RunDayResult { state: GameState; beats: Beat[]; report: DailyFacts }
export function runDay(state: GameState, planId: CardId, opts?: { maxMinutes?: number }): RunDayResult;
export function fireOnce(state: GameState, fireUsed: number): { state: GameState; used: boolean; label: string }; // 添一把火（见 4.4）
```
- `runDay` 是**纯函数**：不得改传入的 state（先 `structuredClone` 或等价的深拷贝）；不用 `Date.now()/Math.random()`；同输入必同输出。
- 流程：校验 `planId`（`cardAvailable` 为假 → 抛 `CardUnavailableError`，不改输入）→ 把牌的 `effects` 用 sim **既有导出函数**落到克隆 state（见 §5）→ 若 `phase === "prep"` 用 sim 既有的开门函数开门（看 main.ts 里 `[data-openpill]` 点击处理调的是什么）→ 循环 `tickMinute(state)` 到打烊：遇 `events.pending` 用 `resolveEvent(state, 默认项下标)` 自动选（"默认项"= 事件自己标的默认/推荐选项；没有标记就取 0；把事件标题记进 `report.events`）→ `tickMinute` 返回 false 且无事件且已离开 open → 打烊落账（看 main.ts 里日结/`ackDayReport`/次日推进的真实调用顺序，照抄调 sim 既有函数）→ 月末 `settleMonthOnce(state)`（返回非空就记 `settledMonth:true` 与 `notices`）→ 返回 prep 的次日 state。
- 防死循环：`maxMinutes` 默认 24*60；超过就抛 Error（不要静默返回半截）。
- `report` 数字必须来自 sim 状态/日结真实字段（看 sim 的日结结构），不许自己造公式。

`game/src/flow/template.ts`（本地模板，MB82′ 会在其外再包一层 NarrativeStore）
```ts
export const DEFAULT_AI_NAME = "阿莫"; // 2–4 字名在 MB82′ 生效，本批只用默认名
export function morningTemplate(facts: DailyFacts, name?: string): { greet: string; brief: string[] }; // greet 1 句 + brief 3 条
export function cardWhyTemplate(card: CardDef, facts: DailyFacts, name?: string): string; // 1 句
export function eveningTemplate(facts: DailyFacts, name?: string): { headline: string; body: string; best: string; hook: string; hotlist: string[] };
```
- 模板非空、每处 ≤ 60–80 字、不用 emoji；人话来自 facts（例：「昨天卖了 23 碗，比前天多 5 碗」「今天回南天，地板冒水」——天气取 state 的天气字段，没有就按 day 判）。
- **不出现阿拉伯数字**：模板里的数字一律中文数字（sim 的数字先在模板里转中文），为 MB82′ 的护栏口径先立好规矩；但晚报数字格（DOM）直接显示 sim 数字不受此限。

### 4.2 存档 `laoyou.daily.v1`（JSON）

```ts
interface DailySave {
  v: 1; day: number;              // 当前正在过的这一天（与 state 的天数对齐）
  act: "morning"|"cards"|"running"|"evening";
  planId: CardId | null;
  startedAt: number | null;        // 选牌时刻 Date.now()（只在写入时取一次，不参与 runDay 确定性）
  report: DailyFacts | null;       // 晚报页用的快照
  fireUsed: number;                // 当日已添火次数 0..2
  aiName?: string;                 // 预留（MB82′ 用）
}
```
- 存档游戏本体仍用 main.ts 的既有键与既有保存函数（不要另建一套游戏档）；每次状态变化后落盘。
- 选牌即写 `{act:"running", planId, startedAt}` 落盘；跑完写 `{act:"evening", report}` 并把 game state 存好；点次日按钮后清成 `{act:"morning", day+1, planId:null, report:null, fireUsed:0}`。
- **离线/中途离开**：挂载时若 `laoyou.daily.v1` 的 `act==="running"` 且已有 planId（不管经过多久）→ 直接 `runDay` 跑完落晚报（不扣不罚、不重算）；`act==="evening"` 且有 report → 直接渲染晚报（不重跑）；`act` 与 state 天数不一致（旧档/坏档）→ 重置成当天 morning。

### 4.3 DOM 契约（MB82′–MB85′ 只在这些钩子上加）

根：`[data-flow="daily"]`，带 `data-act`（当前幕：`morning|cards|running|evening`）、`data-day="<n>"`。
- 晨报幕：`[data-flow-act="morning"]`；`[data-ai-voice="morning-greet"]`（内含 `[data-flow-greet]`）、`[data-ai-voice="morning-brief"]`（3 条 `<li>` 或 3 个 `[data-flow-brief]`）；主按钮 `[data-flow-cta="to-cards"]` + `data-act="flow-to-cards"`「看今天的牌」。
- 选牌幕：`[data-flow-act="cards"]`；三张 `button[data-card-id="<id>"]`，每张四行固定：`[data-card-name]` / `[data-card-do]` / `[data-card-stake]` / `[data-card-why]`（`data-card-why` 同时带 `data-ai-voice="card-why"`）；`data-act="flow-pick-card"`。可以有一个不显眼的 `[data-flow-cta="back-morning"]` 返回（非必做，ops 不点它）。
- 开档幕：`[data-flow-act="running"]`：进度条 `[data-flow-progress]`、已卖 `[data-flow-served]`、可选按钮 `[data-flow-fire]`（`data-act="flow-fire"`，文案含「添一把火」与剩余次数）「阿莫在掌勺，不用点也会开完」提示。**无必点控件**。自动跑：按 `startedAt` 用 rAF/interval 把 `beats` 在约 `RUN_MS`（常量，建议 9000ms，可被 `?runspeed=` 缩短但不得小于 800ms）内播完，然后落晚报。进度用 `tickMinute` 的分钟比例，或按经过的真实时间线性到 100%。
- 晚报幕：`[data-flow-act="evening"]`；`[data-ai-voice="evening-headline"]` 内含 `[data-flow-headline]`；数字格 `[data-flow-stat="revenue|served|cash|score"]`；`[data-ai-voice="evening-best"]` 内含 `[data-flow-best]`；`[data-ai-voice="evening-hook"]` 内含 `[data-flow-hook]`；主按钮 `[data-flow-cta="next-day"]` + `data-act="flow-next-day"`「收下晚报，等明天」。
- 本地模板填的 slot 一律带 `data-ai-local="1"`；MB82′ 远程成功时换成 `data-ai-local="0"`。
- 新壳**不新增任何 `window.__*` 出口**（`debug_exit_gate` 只白名单旧出口）。
- 旧主线元素（`#topbar/#cook/#float/#right/#tray/#bottombar/#guide` 等）在 daily 模式下必须**不渲染/不挂载**（每日 ops 只能数到 flow 的 `data-act`）。

### 4.4 「添一把火」fireOnce
- 每可选 1 下；每天最多 2 次（`fireUsed` 0→2）。点一次 = 阿莫挑 sim 里**现成可做**的一件去做，优先序按方案：「端碗 / 招呼熟客 / 手动热卖」里挑最划算的——实现只许调 sim 既有导出（如 `frenzyManualStart(state)`；招呼熟客看 `shiftStart(state, "pull")` 或对应导出；端碗看 sim 的端碗/出餐函数，W1 自行查源码）。**不许自造经济公式**；查不到可用 API 就把它做成"若 `frenzyManualStart` 可用则手动热卖、否则返回 `{used:false}`（按钮置灰不计数）"，并在回执里写明。
- 用 `fireOnce(state, fireUsed)`，返回 `{state, used, label}`；`used:false` 时不得消耗次数。
- 添一把火只能手动点，**不得自动触发**；skip 策略全程 0 次。

## 5. 给你查源码的入口（省时间）

- `game/src/sim/state.ts`：`tickMinute(state)`（L1544，open 且无弹窗才推进）、`openShop(state)`（L1496）、`ackDayReport(state)`（L1505）、`settleMonthOnce(state)`（L1281）、`advanceMinute(state)`（L1337）。
- `game/src/sim/events.ts` `resolveEvent(state, choiceIndex)`（L347）；事件默认项字段看 `events.ts` / `EventDef`。
- `game/src/sim/frenzy.ts`：`frenzyManualCheck(state)`（L241）、`frenzyManualStart(state)`（L274）、`shiftCheck(state,kind)`（L403）、`shiftStart(state,kind)`（L445）。
- `game/src/sim/retail.ts` `setPrice(state,id,next)`（L78）；`sim/invest.ts` `investToday(state,id)`（L56）；`sim/signature.ts` `openSignature(state,id)`（L109）。
- 配方滑杆/浇头/价格在 UI 里怎么落到 sim：看 `game/src/ui/panels.ts`/`panels/recipe.ts` 调用的 sim 函数（照抄调用，不重写公式）。
- 天气/时令：`game/src/sim/data/market.ts`（MB84′ 才接，本批天气字段取 state 里已有的就行）。
- main.ts 的旧流程：L116 `mountHud`、L165 读档、L219 `mountHud(hudRoot, …)`、L330 `localStorage.setItem(SAVE_STORAGE_KEY, serialize(state))`、L424 `mountGuide`、L948 清档。setup 首启流程（站点/开场）也在 main.ts 里—— daily 模式沿用同一套首启前置，只把进入游戏后的主体换成 shell。

## 6. 视觉与触控（沿用 MB74–MB80 的尺子）

- 纸墨像素风：新 `shell.css` 用既有 CSS 变量（`--paper/--paper2/--ink/--red/--mustard/--wood` 等，见 `hud.css`/`type-scale.css` 的 `:root`），2px 描边 + 硬阴影；不引外部库、不引字体。
- 三档手机 360×800、375×667、390×844 + 桌面 1440×900 都要可用；手机单列、根容器 `overflow-x: hidden` 且每幕 `scrollWidth <= innerWidth`；可点控件命中矩形 ≥44×44 CSS px（`min-height:44px`）；正文字号 ≥12px；文字不被裁（`scrollHeight<=clientHeight+1`）。
- 晨报/晚报是「一屏一结论」：每幕主按钮 1 个；`?mode=daily` 下常显可点控件 ≤ 5（晨报 1、选牌 3(+back)、晚报 1、running 1）。不叠 toast。

## 7. 测试与探针（判定以探针为准）

新 `game/tools/mb81.test.ts`（vitest，建议 ≥10 例）：
1. `runDay` 同 seed 同牌 10 次 → 10 份 `{report}` JSON 全等；
2. 不改输入 state（深比 before/after）；
3. 非法/不可用 planId → `CardUnavailableError`；
4. 跑完 `phase==="prep"`、`state.day === before.day+1`；
5. 有 `events.pending` 的 state → 自动选默认项并进 `report.events`；
6. 月末日 → `settledMonth===true`；
7. `fireOnce` 每天最多 2 次、`used:false` 不计数；
8. `pickCards` 返回 3 张且含 1 张 open_regular、两次调用同结果；
9. `morningTemplate/eveningTemplate` 非空、无阿拉伯数字、无 emoji；
10. `runDay` 的结果对同一输入重复调用仍同值（纯函数不残留）。

`tools/gate/ops_probe.py`（watchdog `arm("mb81")`）：Playwright chromium 模拟手机 360×800（`is_mobile=True, has_touch=True`），打开 `http://localhost:4250/?mode=daily` → 走既有 `boot` 流程进游戏（可参考 `tools/gate/mobile_probe.py` 的 `boot/enter_game`；daily 模式下 `[data-guide-skip]` 可能不存在，注意别等它）→ 之后**所有点击都用 `pointerdown/click` 真实派发并计数**：
- 在 `document` 上注入 `addEventListener('pointerdown', e => log(e.target.closest('[data-act]')?.dataset.act), true)` 计数；
- 策略 `default`：晨报点 `[data-act="flow-to-cards"]` → 点第一张牌 `[data-card-id]`（`[data-act="flow-pick-card"]`）→ running 中等 `[data-flow-fire]` 可点就连点至多 2 次（不相隔太近，等按钮 enabled）→ 等 `[data-flow-act="evening"]` → 点 `[data-act="flow-next-day"]` → 到下一天晨报；连做 3 天；
- 策略 `skip`：全程不点 fire；三天同样走完；断言每天 `must==3`（flow-to-cards / flow-pick-card / flow-next-day 各 1）且 `total==3`，最终 `data-day` 走到 +3；
- 断言 `default` 每天 `must<=3` 且 `total<=5`（实际应为 3 或 5）；
- 写 `game/data/evidence/mb81-2026-12-21/ops-probe.json`（按策略/天/act 明细 + 断言布尔）。
- `--classic` 可选：同法量旧主线一天（只记录不设门槛，回执里给个数即可）。

`tools/gate/mb81_probe.py`（watchdog `arm("mb81")`，默认 `--url http://localhost:4250/`，可 `--url` 覆盖；建议 3 档视口 360×800 / 375×667 / 390×844 + 1440×900）。行建议：
- `a_entry_daily`：`?mode=daily` 出现 `[data-flow="daily"]` 且 `#hud` 旧元素不渲染（`[data-openpill]` 不存在）；
- `b_legacy_classic`：不带参数与 `?mode=classic` 都出现旧主线 `[data-openpill]`，且 `[data-flow]` 不存在；
- `c_morning`：晨报幕可见、greet 非空、brief=3 条、阿莫名在文案里、三个 CTA 可点且命中自身；
- `d_cards`：点看牌 → `[data-flow-act="cards"]`，三张牌各四行非空、文本不裁、每张可点；
- `e_pick_runs`：点一张牌 → 出现 running 幕；`data-day` 不变；
- `f_auto_evening`：不点任何东西，≤RUN_MS+4s 内自动进入 evening 幕；数字格 4 个都是数字；
- `g_evening_copy`：headline/best/hook 非空、无 emoji；
- `h_next_day`：点收下晚报 → 回到 morning 且 `data-day` +1、`laoyou.daily.v1.day` 同步 +1；
- `i_offline_resume`：选牌进入 running 后立刻 `reload` → 不点任何必做 → 直接落到 evening（同一天、同 report 数字不重算；可与 f 的数字逐位比）；
- `j_tap_font_overflow`：三档手机四幕逐一量：所有可见可点控件 `rect.width>=44 && height>=44`；字体 `fontSize>=12`；`documentElement.scrollWidth<=innerWidth`；每幕文字不被裁；主 CTA 不被其它可点控件/浮层遮挡（`elementFromPoint` 中心命中自身或子孙）；
- `k_desktop`：1440×900 四幕正常、无横溢；
- `l_console`：pageerror=0、未放行 console error=0（允许 preview 无代理的 `/laoyou-api/*` 404，白名单计数写明）；
- `m_tree`：`git diff main -- game/src/sim` 为空；本分支改动路径 ⊆ 白名单；
- `z_mutate` 由 `--mutate` 驱动，至少两档：`--mutate auto`（把自动进晚报关掉/不触发 → f_auto_evening 红）、`--mutate skipfire`（让 skip 策略也被强塞一次火/多一个必点 → ops skip 红）之类，红样日志存 `game/data/evidence/mb81-2026-12-21/mutate-red-*.txt`。mutate 只能用「临时改源码→跑→finally 还原」，红样退出码 1 属预期。

## 8. 门与回归

五门（`tsc --noEmit`、`vitest run --no-file-parallelism`、`build`×2 记 build id、`copy_gate`、`eye_gate shot --slug mb81-2026-12-21` + `ai_gate` + 重建）都跑；eye_gate 会清目录，跑完要重跑 mb81/ops 补证据。旧探针回归至少跑：`mobile_probe --url 4250`（117）、`mb74_probe --url 4249`、`mb77_probe`、`mb78_probe`、`mb79_probe --url 4249`、`mb80_probe`、`framediff_probe --url 4250`（不许 --save-baseline，应 30/30）。红了的旧批范围守卫照实列（主窗合并后有兜底口径），不要为了绿去改旧探针断言。四种子 `npm run -s probe:standin` 必跑，月均营收逐位 = 69889/81324/85613/83044、`sim_changed=[]`。

## 9. 新缺口（本批记 P1368–P1372，写进批文档「新缺口」）

建议方向（按实写）：P1368 真机触屏/微信内置浏览器未验；P1369 晨报/晚报的本地模板在 MB82′ 接 AI 前不含任何时令行情（MB84′ 才接 `market.ts`）；P1370 添一把火只实现了可用动作里的一件、端碗/招呼精选顺序未与玩家意图对齐；P1371 离线跨日（离开一整天以上）只结算当日选定计划，不累计多日；P1372 `?mode=daily` 尚无 UI 入口（MB85′ 补「自己看店」互跳并翻默认）。

## 10. 回执（五段式，发主窗）

① 这批做了什么（改了哪些文件、commit sha）② 一句话是什么 ③ 数字怎么动的（runDay 确定性、ops 计数、build id、study 等）④ 探针多少（mb81、ops、旧探针、四种子、五门）⑤ 还剩什么 + 下一步建议（哪些旧断言被改/为何、哪些没跑）。
