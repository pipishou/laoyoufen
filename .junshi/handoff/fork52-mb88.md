# fork52 · MB88′ 给话 · 客人会说话（日循环 2.0 · 批 3/4）

> 老板拍板 m22414「A（推荐）开工」；方案 v2 `docs/设计/日循环2-2026-12-23/`（`01-方向.md`、`02-成稿.html` §6 四批 / §10、`03-交付.md` §六 MB88′ 行 / §七、`design.json`）。
> 本批是四批里的**第三刀：让店里的人开口**——MB86′ 开了灯（WorldScene 真开档、40 秒走完 120 分钟），MB87′ 给了手（三枚可选气泡：开热卖 / 我去端碗 / 招呼一声）。本批给**话**：客人短气泡（等 / 吃 / 夸 / 催）、`+¥N` 飘字（N 必须来自 sim 真值）、阿莫营业中一句、晚报「今日之最」、方言开关生效。**首版营业中话术全部本地（选项 A），不接远程、不碰服务端、不碰配额。**
> **先读**：`runs/mb88/02-话术对账.md`（你自己写的 308 行对账：lines.ts 29 kind / director / narrative / template / talk.ts / Beat / 护栏 / copy_gate / 字库 / 坑）——所有字段名、护栏、配额、行号以它为准。

## 0. 你的树与分支 / 两阶段开工（主窗拍板）

- 工作树：`D:\项目\REA\REA\重构\老友粉店\.agents\worktrees\fork52`（现在 `batch/mb88-recon @ 458cdb97`，干净；该 commit 已 cherry-pick 进 main `a54388d5`）。
- **阶段 1（现在就能做，不等 MB87′）**：`git -C <树> checkout -B batch/mb88-voice main`（main 现在有 MB86′ 任务书 + 两份对账；MB86′ 合并后主窗会通知你 `git merge main`）。先做**不依赖 live DOM**的部分：
  1. 新本地短句池 `game/src/data/run-talk.ts`（放 `data/` 让 `copy_gate` 扫得到）；
  2. 新纯选句器 `game/src/flow/runTalk.ts`（不 import Phaser / 不碰 DOM）；
  3. `game/tools/mb88.test.ts` 的纯逻辑部分（确定性、五态、方言两套、无阿拉伯数字/无 emoji、金额只由代码拼）；
  4. 重跑 `scripts/subset-font.py` 重建 woff2 + `--check`（新字先落进池子再重建；`game/tools/font-coverage.test.ts` 过）。
  做完先 commit 到分支（不 push），给主窗一句「阶段 1 已提交 @sha」。
- **阶段 2（等主窗消息「main 已含 MB87′」）**：`git merge main`（解冲突以 MB87′/MB86′ 的 live 实现为准，保留你的纯模块），接进 `flow/shell.ts` / `shell.css`（+ 必要时 `flow/liveDay.ts` 的极小扩展）的 live 幕；写 `tools/gate/mb88_probe.py`、证据、批文档；全门跑完再回执。
- 端口：dev **4255**（preview **4256**）——别占 W1 的 4249/4250、W3 的 4253/4254。dev：`Start-Process cmd /c 'npx vite --port 4255 --strictPort --host 127.0.0.1 > ..\runs\.tmp_mb88_dev4255.log 2>&1'`。preview 前先 `npm run -s build`。收工停自己起的进程；临时日志 `runs/.tmp_*` 回执点名。

## 1. 一句话目标

营业中（live）每 sim 分钟由 `state` 真值驱动一批**本地**短话，演在店里：
- **客人短气泡**（装饰，不可点）：等（waiting 且 `waited/patience` 小）、催（waiting 且等超过一半/接近耐心上限）、吃（eating 且 `elapsed ≥ 1`）、夸（这一分钟刚结算且满意：`satCountToday` 增 + `lastSatisfaction ≥ 60`）。同刻屏上客人气泡 **≤3 枚**、每客最多 1 枚、每枚存活约 2.5–3 秒；每句 ≤ 约 14 个汉字；无 emoji、无阿拉伯数字、无竞品真名。
- **`+¥N` 飘字**：N = 这一分钟 `state.flow.revenueToday` 的真实增量（相邻两次采样差；>0 才飘）；写 `data-amount="N"`，文本 `+¥N`。**不许写死示意金额（如 +¥11）**。
- **阿莫一句**：营业中 1–3 个关键时刻（开锅后几秒内 / 第一次有客人夸 / 排队变长或快收市）从本地池出一句短话（≤ 约 16 字，经营口吻、无 emoji/数字）。
- **晚报「今日之最」**：`eveningTemplate.best` / 界面 `[data-flow-best]` 写成明确的「今日之最」句，只用 `DailyFacts` 现有真值（`topDish`、`newRegulars`、`served`、`revenue`、`score` 等）；AI 能改措辞但数字只能是 sim 真值（远程句含数字照旧被护栏丢弃回落本地）。
- **方言开关**：新池子出普通话 / 南宁话两套；`dialectOf(storage)` 为 `"dialect"` 时客人气泡与阿莫一句走南宁话池。既有 `[data-flow-dialect]` 仍只在晨报可点（营业中不能切 → 记缺口）。
- **离线完整**：断网 / 拦掉 `/daily` `/line` → `data-ai-offline="1"`，气泡 / 飘字 / 阿莫一句 / 今日之最照常全出；营业中**不发任何网络请求**。

## 2. 红线

- **`game/src/sim/**`、`game/src/data/events*.ts`、`game/src/data/talk.ts`（旧池）一行不改**；不改 sim 常量与四种子；「夸」只能用现有信号（`satCountToday` 增量 + `lastSatisfaction ≥ 60`），不改 sim 去逐客写满意度。
- **不接远程、不动 `server/**`、不改 `ai/lines.ts` 的 29 kind / `/line` 配额 / `/daily` 配额**；新话术全部本地（选项 A）。`narrative.ts` / 晨晚报 AI 通道保持原样（只改 `template.ts` 的 `best` 文案与必要字段，接口不变）。
- **不改 runDay 的对外数值/节拍行为**（mb81/83/84 单测守门）；**不挤占 MB84′ 的 `.daily-pop-layer` / `.pop-text` 单枚通道**（会被互顶）——客人气泡 / 飘钱 / 阿莫一句走**独立层**。
- 不碰旧 HUD/guide/panels、不进 `?mode=classic`、不碰别人探针与 framediff 基线（**不许 `--save-baseline`**）；不改 `docs/ACCEPTANCE.md`、`.junshi/**`、`runs/**`（`runs/mb88/01-计划.md` 是主窗写的，你只读）。
- 无参默认 = live（带 MB87′ 手 + 本批话）；`?daily=box` 旧纸盒不动（box 下**不出**营业中话术——只活在 live）；`?mode=classic` 零变化。
- **不许在文案里**：emoji、阿拉伯数字（半角/全角）、机制词（菜单/段位/口碑/人气/份额/评分/数值/版本/AI/系统）、竞品真名（开罗/Ramen/Kairosoft 等）、他人作品名、脏话、政治。数值一律由代码用真值拼（`+¥${n}`、`今日之最` 由模板拼）。文案池放 `game/src/data/run-talk.ts`（`copy_gate` 会扫）。

## 3. 可以改 / 可以新建的文件

改（阶段 2 才动）：
- `game/src/flow/shell.ts`、`shell.css`（live 幕的客人气泡层 / 飘钱层 / 阿莫层 / 选句计时；四幕纸件、MB87′ 手部钩子、MB86′ 顶条不动其语义）
- `game/src/flow/template.ts`（只改 `eveningTemplate.best` 为「今日之最」句；以及需要的本地短句拼接）
- `game/src/flow/liveDay.ts`（如确需极小扩展；对外旧名字与行为不许变）
- `game/src/flow/runDay.ts`（只在确需扩 `DailyFacts` 只读采样时；四种子与旧单测守门；能不改就不改）
- `game/src/main.ts`（只最小接线）

新建：
- `game/src/data/run-talk.ts`（本地短句池：客人 wait/urge/eat/praise × 普通话/南宁话 + 阿莫 amo 池 × 两套；每态每套 ≥10 句；导出类型与 `runTalkPools` 或按名导出）
- `game/src/flow/runTalk.ts`（纯选句器，**不 import Phaser / 不碰 DOM**，不消费 Math.random/rng；确定性 hash：`playerId:uid:kind:month:day:minute` 之类；输入 `GameState` + `dialect` + 上分钟采样 → 输出本分钟节拍）
- `game/tools/mb88.test.ts`（vitest）
- `tools/gate/mb88_probe.py`（watchdog `arm("mb88")`，默认 `--url http://localhost:4255/?arm=B`（live）；显式带 `arm=B` 以免随机落 A；`--mutate` ≥2 档：`offline`、`truth`（可加 `dialect`））
- `game/data/evidence/mb88-2026-12-23/**`
- `docs/批MB88-给话-2026-12-23.md`（开罗怎么做的 / 本作怎么做 / 判据 / 探针清单与读数 / 消融 / 新缺口 **P1407–P1412** / 复现命令）
- 字体重生：`game/src/ui/fonts/*.woff2`（`python -X utf8 scripts/subset-font.py` 重建后 git 会显示改动；先看脚本用法）

## 4. 契约（名字写死；实现自由，行为要可测）

### 4.1 `game/src/flow/runTalk.ts`（纯）

```ts
export type GuestTalkKind = "wait" | "urge" | "eat" | "praise";
export type RunTalkKind = GuestTalkKind | "amo";
export interface RunTalkLine { kind: RunTalkKind; text: string; }            // 一句
export interface GuestBubble { uid: string; kind: GuestTalkKind; text: string; }  // 挂某位客人
export interface MinuteTalk {
  guests: GuestBubble[];          // 本分钟新出的客人们短气泡（≤3）
  amo: string | null;             // 本分钟阿莫一句（至多 1；不含就是 null）
  money: number;                  // 本分钟 revenueToday 真增量（>0 才飘；0 不飘）
}
export function runTalkAt(state: GameState, dialect: DailyDialect, prev: { satCount: number; lastSat: number } | null, minute: number): MinuteTalk;
```
（签名可微调，但**必须**：纯函数、不读 storage / 不读时钟 / 不碰 DOM；`dialect` 决定两套池；同一 `(state, dialect, prev, minute)` 输出完全相同。`prev` 用于判「这一分钟刚结算的新夸」：`state.flow.satCountToday > prev.satCount && state.flow.lastSatisfaction >= 60`。首分钟 `prev=null` 视为无新结算。）

**选句规则（必须满足，判据见 §5）**
- `wait`：`status==="waiting"` 且 `waited < patience*0.6` 的客人，每分钟按确定性 hash 抽至多 1 位说一句（同一客人同一天同一 kind 不重复同一句；连续分钟可轮换；没有合适的就不出）。
- `urge`：`status==="waiting"` 且 `waited >= Math.floor(patience*0.6)`（还没走，`waited < patience`）→ 至多 1 位催一句。**不要用 `waited >= patience`（那时已走）**；不要用 `c.satisfaction`（店内恒 -1）。
- `eat`：`status==="eating"` 且 `elapsed >= 1` → 至多 1 位说一句（快吃完 `elapsed >= 吃满分钟 - 1` 可换一句"快食完"语气的吃池，或同一池）。
- `praise`：新结算且 `lastSatisfaction >= 60` → 至多 1 枚（归属刚结算的客人 uid 不可得时可用 `"counter"`/餐盘位；文案不点名具体人）；若无法归到人，可发「阿莫转述/飘字」——但 DOM 仍用 `[data-live-talk][data-talk-kind="praise"]`。
- 同分钟 `guests.length <= 3`；每种 kind 同分钟最多 1 枚。
- `amo`：触发时刻三选：① 营业第 1 分钟（开锅，一条）；② 当天首次出现 `praise`（"夸"的那一分钟，说一条，可与客人夸同分钟）；③ `minute === 119` 前最后一两分钟快收市 或 当前 waiting ≥ 4（忙）——至少保证**正常一天 ≥2 条阿莫句**（开锅 + 首次夸 或 快收市/忙）；同一分钟最多 1 条。选句按确定性 hash。
- `money`：`state.flow.revenueToday - prevRevenueToday`；`prevRevenueToday` 由 shell 每分钟记（或由 `MinuteTalk` 传入上分钟 revenue；签名自定）。**必须等于 sim 真增量**；不得用 `report`/估算。首分钟相对 0 或上一分钟。若当分钟无收入 → 0。
- 句子长度：池内每句去空后 ≤ 14 个汉字（阿莫 ≤ 16 字）；**池内不得含任何阿拉伯数字 `/[0-9０-９]/`、不得含 emoji（Extended_Pictographic 区间或直接白名单检查）；不得含机制词/竞品名**（单测扫全池）。
- 方言：`dialect === "dialect"` 用南宁话池，`"mandarin"` 用普通话池；两套文本**必须不同**（同一 kind 至少 80% 句子不同；测试可验 集合不相等且抽样不同）。阿莫池也要两套。

### 4.2 DOM 契约（只有 live 幕；`?daily=box` 下不出现）

- 客人气泡：`<span data-live-talk data-talk-kind="wait|urge|eat|praise" data-talk-uid="…">短句</span>`，放在 `[data-live-stage]` 内的**气泡层**（绝对定位/按 slot 分配均可），`pointer-events:none`，**不遮 `[data-live-top]`、`[data-live-bottom]`、`[data-live-bubble]`（MB87′ 的可点气泡）**，在 stage 内不溢出。同刻屏上 `[data-live-talk]` ≤3；每枚墙钟存活 ≈2500–3000ms 后自淡出/移除（CSS 动画 + JS 定时移除均可）。同一 uid 同刻 ≤1 枚。
- `+¥N` 飘字：`<span data-live-money data-amount="N">+¥N</span>`（N 为 `money` 真增量；文本就是 `+¥` + N），独立层（**不复用 `.pop-text` / `.daily-pop-layer`**），单枚 ≈1.2s 后移除，同刻 ≤2 枚、可叠放不遮顶/底条。
- 阿莫一句：`<span data-live-amo>短句</span>`（或带说话人小标），独立层，单枚 ≈3s，同刻 ≤1；出现在灶台/店景上沿区域，不遮顶条与底条、不遮 `[data-live-bubble]`。
- 三层都 `pointer-events:none`、`aria-hidden="true"`（装饰不抢焦点/不占可点计数）；**文字节点计数**：mb86/mb87 的「营业中文字节点 ≤45」口径若把这三层瞬时节点算进去会爆——探针/文档要写清口径：装饰层（`[data-live-talk]/[data-live-money]/[data-live-amo]`）不计入可点/文字节点上限，或只计「常驻」。和 MB87′ 的探针口径对齐（主窗收口统一）。
- **方言**：`shell` 在 live 启动时读 `dialectOf(storage)`（既有）传给 `runTalkAt`。`[data-flow-dialect]` 维持只在晨报可点（不改可点幕）。
- **节拍驱动**：每分钟 `onWorldMinute` 推进后调一次 `runTalkAt`（用上一分钟的 `prev`），把结果渲染进三个层（先清到期的）。`finish()`/收市进入晚报时清掉所有计时器与层。刷新恢复时 `prev` 可由恢复状态重取（`satCountToday` 与 `lastSatisfaction`），`money` 首分钟不飘（prevRevenue=当分钟 revenueToday）。不新增 `window.__*`。

### 4.3 晚报「今日之最」
- `eveningTemplate(facts, name, dialect)` 的 `best` 字段改为「今日之最」句：至少含「今日之最」或等义领头词 + 用 `facts.topDish`（最多人点）与 `facts.newRegulars`（熟客簿）或 `facts.served`/`facts.revenue`（若做「最旺一日」）真值拼；**不得出现事实里没有的数字**（`facts.served/revenue/score/day` 可为中文数字，走既有 `cnNumber`）。远程 `best` 仍受 `narrative.ts` 句检；含数字的远程句被丢回落本地（既有）。`[data-flow-best]` 保留、`data-ai-voice="evening-best"` 保留。
- 既有单测（mb80/mb81/mb82 的模板断言）若写死了旧 `best` 文案：优先改 `template.ts` 让旧断言语义仍成立；确需改旧测试时只改断言不改口径，并在回执列出（不许删测）。

## 5. 测试与探针（最低清单）

`game/tools/mb88.test.ts`（vitest，全过）：
1. **池子合规**：扫 `run-talk.ts` 全部句子——非空、长度（客 ≤14 汉字，阿莫 ≤16 汉字）、无阿拉伯/全角数字、无 emoji、无机制词（菜单/段位/口碑/人气/份额/评分/数值/版本/AI/系统）、无竞品名（ramen/ラーメン/kairosoft/kairo/开罗/spirit point/rank bonus/charisma）；每态每套 ≥10 句；两套（普通话/南宁话）各 kind 文本集合不相等（≥80% 不同）。
2. **确定性**：同 state/prev/minute/dialect 调两次 deep-equal；不随调用次数变化。
3. **五种话各自触发**：构造/跑到含 waiting（短等）、waiting（等 ≥0.6 patience）、eating（elapsed≥1）、新结算满意（satCount+1 且 lastSat≥60）的 state → 分别产出 wait / urge / eat / praise；不满足条件时（如全 eating、全 waiting 刚来）不出对应 kind；`guests.length<=3` 每 kind ≤1；praise 只在 satCount 增且 lastSat≥60 时出；`waited<0.6p` 的不出 urge。
4. **阿莫**：第 1 分钟必有一条 `amo`；正常一天（跑到日终）`amo` 出现次数 ≥2；同一分钟 ≤1；dialect 两套文案不同。
5. **钱**：`money` 等于相邻分钟 `revenueToday` 真增量（用 live tick 逐分钟验证：对每分钟 `money` 求和 == 日终 `report.revenue`，允许首分钟口径差为 0）；无收入分钟 money=0；**没有常量 11**（可 grep 断言模板无硬编码 `+¥11`）。
6. **`+¥N` 文本**：`formatMoney(23) === "+¥23"` 之类（由 4.1/4.2 实现）。
7. **今日之最**：`eveningTemplate(facts,...)` 的 best 含「今日之最」（或约定领头词）且含 `facts.topDish`；不含 facts 之外的数字（可断言 best 中出现的每个数字都来自 facts 的 served/revenue/score/day/newRegulars 之一——中文数字转换后比对）。
8. **方言**：`dialectOf` 为 mandarin vs dialect 时 `runTalkAt` 输出文本集合不同；切方言后同 state 的输出不同。
9. **离线**：`runTalkAt` / `eveningTemplate` 不引用 fetch / `ai/` 远程通道（可静态 grep 或代码审查）；纯本地。

`tools/gate/mb88_probe.py`（默认 `--url http://localhost:4255/?arm=B`，`--url` 可覆盖；watchdog；`ALL PASS n/n`；`--mutate offline|truth`（可加 `dialect|overlap|care`）：
1. `a_first_talk`：显式 `?arm=B`、新档、进 daily（点 CTA/拍第一张牌）→ 营业中 **≤8s 出现第一枚** `[data-live-talk]` 或 `[data-live-amo]` 或 `[data-live-money]`，且营业幕仍见店景（canvas 可见）。
2. `b_guest_bubbles`：一整局采样：`[data-live-talk]` 出现过的 `data-talk-kind` 至少覆盖 `wait` 与 `eat`（正常首日必有 waiting + eating）；同刻 `[data-live-talk]` 数量峰值 ≤3；每枚 rect 不溢 stage、不与顶条/底条/MB87 气泡相交；`pointer-events:none`。
3. `c_money_truth`：每个 `[data-live-money]` 出现时 `dataset.amount` 是正整数；**出油/收市后读数**：所有飘字 amount 之和 == 当日报表 revenue（**逐位相等**；或按「snap 采样和 ≤ report.revenue 且差 = 未采样帧的增量 ≤ 若干」——以你在探针里能稳定量到为准，写进文档；至少断言没有任何 amount 是常量 11 全等、且 amount 取自 `revenueToday` 差分：可通过读 live 快照 state 的 revenueToday 序列对账）。`data-amount` 与文本数字一致（`+¥` + amount）。
4. `d_amo_lines`：一整局 `[data-live-amo]` 出现 ≥2 次（开锅一条 + 随后至少一条）；文本与 `data/run-talk.ts` 阿莫池之一相等（不是硬编码别句）；同刻 ≤1。
5. `e_evening_best`：到晚报 → `[data-flow-best]` 存在、文本含「今日之最」；其点名的菜 == 当日 `report.topDish`（读快照/`window.__laoyou` 若可读；读不到就比对 `?daily=box` 同牌同日的 best 兜底真值或页面可见 `今日之最` 与 `report` 不矛盾——至少断「不是写死的示例」）。
6. `f_dialect`：清 storage（mandarin）跑一局收样句子集合 S1；设定 `laoyou.ai.dialect="dialect"`（或点晨报 `[data-flow-dialect]`）再跑同牌同日 → 样本 S2；S1 ≠ S2（或首条客人气泡文本不同）；切回普通话复原。
7. `g_offline`：`page.route('**/daily', abort)` + `page.route('**/line', abort)`（或 `**/laoyou-api/**`）→ 进 daily 仍出 `[data-live-talk]`/`[data-live-money]`/`[data-live-amo]`，`[data-flow][data-ai-offline="1"]`，pageerror 0；营业中无任何新网络请求（可数 `/daily` 只在晨晚报各 ≤1）。
8. `h_no_overlap_hud`：三层任一元素 rect 与 `[data-live-top]`、`[data-live-bottom]`、`[data-live-bubble]`、`[data-live-event]`（若在屏）互不相交（留 ≥2px）；五视口 360×800 / 375×667 / 390×844 / 430×932 / 1440×900 下无横向溢出、不裁。
9. `i_no_click`：三层元素 `pointer-events:none`（或 elementFromPoint 永不命中它们）→ 点它们不会触发任何状态变化（fireUsed 不变、不暂停时钟）。
10. `j_ops_regression`：MB87′ 钩子仍在（`[data-live-bubble]`/`[data-live-hand]` 若存在）、`ops_probe` 口径不破（营业中本批话术不计操作分：`ops_probe` 主窗收口复跑）；`?daily=box` 下无 `[data-live-talk]`；`?mode=classic` 无 `[data-flow]` 且旧 HUD 在。
11. `k_console`：pageerror 0、console error 白名单外 0。
12. `z_tree_assert`：改动路径 ⊆ 白名单（`game/src/flow/**`、`game/src/data/run-talk.ts`、`game/src/main.ts`、`game/src/ui/fonts/**`、`game/index.html` 如确需、`game/tools/mb88.test.ts`、`tools/gate/mb88_probe.py`、`game/data/evidence/mb88-2026-12-23/**`、`docs/批MB88-给话-2026-12-23.md`）；`git diff <合并起点> -- game/src/sim` 空、`game/src/data/talk.ts` 未改、`game/src/ai/**` 未改、`server/**` 未改。

**消融**：`--mutate offline`（让话术依赖远程/无远程就不出 → `g_offline` 红）；`--mutate truth`（把 `+¥` 金额写死成 11 → `c_money_truth` 红）；落盘 `mb88-mutate-offline.txt`、`mb88-mutate-truth.txt`（各写明哪几行红）。

## 6. 收工前自己跑的
- `npx tsc --noEmit` rc0；`npx vitest run --no-file-parallelism` 全绿（只增不减）；`npm run -s build` ×2 同 id。
- `mb88_probe` 全 true（默认 dev 4255，需 dev；或 preview 4256 亦可若探针不需 dev——以你写的 `needs_dev_server` 为准）；`mb88.test.ts` 全过；两档 mutate 红样落盘。
- `python -X utf8 scripts/subset-font.py --check`（在 game/ 下）rc0；`copy_gate.py` rc0；`debug_exit_gate.py` rc0；`npm run -s gen:server` rc0。
- `git diff main -- game/src/sim` 空；四种子本批没改 sim → 回执写「未改 sim，由主窗收口复跑」。
- `?daily=box` / `?mode=classic` 回归由主窗收口扫批；你自测 `mb87_probe`（若已合）与 `ops_probe` 尽量跑，跑不了写明原因。

## 7. 文档与缺口
- `docs/批MB88-给话-2026-12-23.md`：开罗怎么做的（顾客气泡=一句话需求、店里的人会说话；本作客人短气泡是装饰性回响，不新增可点）／本作怎么做（run-talk.ts 池子清单与句数、runTalkAt 规则与阈值、三层 DOM、钱=真增量、今日之最、方言、离线）／判据 A12 A13 + 本任务书 §5 ／探针读数（首条出现秒数、每日各类气泡计数与样本、飘字对账、阿莫句、方言两套样本、离线）／消融／**新缺口 P1407–P1412**（例：营业中不能切方言 / 夸只按 flow 级信号不逐客 / 催等阈值为估计值 / 气泡位置为 slot 非逐客头顶 / 连击条未做 / 营业中远程未接）／复现命令。
- **不要**改 `docs/ACCEPTANCE.md`、`.junshi/ledger.md`、`runs/**`（主窗收口写）。
- 回执（回主窗 `cs_kyp8R8Qq09`）：做了什么 / 一句话 / 数字怎么动（首条秒数、各类计数、飘字和 vs report.revenue、方言样本、字数、首屏增量、vitest 例数、build id）/ 探针多少 / 缺口号 + 分支名与 HEAD sha + 进程已停。

## 8. 红线（再念）
- `game/src/sim/**` 零 diff；不改旧 `data/talk.ts`、`ai/**`、`server/**`；不接远程。
- 钱只来自 sim 真值；文案池无阿拉伯数字、无 emoji、无竞品名、无机制词；不写死 `+¥11`。
- 三层装饰不挡可点气泡/顶条/底条；`pointer-events:none`。
- 三绿自跑；不删旧测；不 `--save-baseline`。
