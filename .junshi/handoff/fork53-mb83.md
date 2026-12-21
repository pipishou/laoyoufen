# fork53 · MB83′ 决策牌库 12 张（方案 A · 批 3/5）

> 起点 = **合并了 MB81′+MB82′ 之后的 main**。先读合并后的 `game/src/flow/cards.ts` / `runDay.ts` / `shell.ts` 实际实现（MB81′ 的最小 3 张牌池由你替换成 12 张完整牌库，接口名不变）。分支 `batch/mb83-cards`；dev **4253**、preview **4254**（`Start-Process cmd /c 'npx vite --port 4253 --strictPort --host 127.0.0.1 > ..\runs\.tmp_dev4253.log 2>&1'`）。

## 1. 一句话目标

把「三张牌」从占位变成**真牌库**：12 张牌逐张对应 sim 里**真实存在**的一个动作（不新造经济公式、不改 sim），按段位/现金/行情/昨日诊断递牌，牌面固定四行（牌名 → 做什么 → 赌的是什么 → 阿莫一句），不可用/未解锁的牌**不进三选**、在牌库里置灰。

## 2. 只许改这些

- `game/src/flow/cards.ts`（12 张牌 + `effects` + `cardAvailable` + `pickCards`）、`game/src/flow/runDay.ts`（把新牌动作落到 sim 既有导出；不得动数值逻辑）、`game/src/flow/shell.ts` / `shell.css`（牌面四行、赌性提示、牌库一览置灰）
- 新 `game/tools/mb83.test.ts`、`tools/gate/mb83_probe.py`、`game/data/evidence/mb83-2026-12-21/**`、`docs/批MB83-决策牌库12张-2026-12-21.md`
- **禁止**：`game/src/sim/**`、`server/**`、旧 UI、`template.ts` 大改（阿莫文案可由 MB82 的 NarrativeStore 接 `cardWhy`；本地模板句你只改 `cards.ts` 里的 do/stake 数据）、ACCEPTANCE、ledger、runs、他人探针、`--save-baseline`。

## 3. 十二张牌（id 固定；表见 `docs/产品/AI轻量化-2026-12-21/03-方案.md` §牌库 及成稿 表 5-1，逐张以源码为准）

| id | 牌名 | 调 sim 里哪个既有动作 | 可用性（不进三选的条件） |
|---|---|---|---|
| `open_regular` | 照常开门 | 什么都不改，按现配方/售价开门 | 永远可用；新玩家前 3 天必出 |
| `supplier_basket` | 跟料商多留一筐 | `invest`「跟料商多留一筐」1 天 ¥50 起 | 钱够、投资槽有名额（sim `investSlotsLeft`/`investToday` 的规则）；同类同时只挂一条 |
| `master_day` | 请老师傅来看一天 | `invest`「请老师傅来看一天」1 天 ¥120 起 | 同上 |
| `night_market` | 夜市摆到十点 | `invest`「夜市摆到十点」2 天 ¥300 起 | 同上（钱够 + 槽位） |
| `live_stream` | 开一场直播 | `invest`「开一场直播」1 天 ¥180 起 | 同上 |
| `sour_up` | 酸笋发酵拨到 60 | 配方滑杆 `soup:0` 40→60（只从默认「调味」子页可见的滑杆里选增量最大的一根；纯函数只写 `soup:0`） | 当前值 <60 且今日可改 |
| `two_toppings` | 加两样浇头 | 浇头 0→2（「酸笋」「豆豉」） | 现有浇头数 <2 |
| `one_more_yuan` | 每碗加一元 | 最便宜在架款 `price+1`（不低于成本+1） | 现价 ≤¥11 且昨天流失主因不是看价牌走；到 ¥12 给提醒 |
| `one_less_yuan` | 让利街坊一元 | 最便宜在架款 `price−1`（下限成本+1） | 现价 > 成本+1 且昨日流失主因含「嫌贵/看价牌走」 |
| `regular_pull` | 早上先招呼一轮熟客 | `shift pull`（`shiftStart(state,"pull")` 或源码实际导出：¥30、×1.25、60 分钟、每日 1 次） | 今日未用过、钱够 ¥30 |
| `signature_yajiao` | 挂上招牌「酸笋鸭脚粉」 | `openSignature(state,"yajiao")`（段位 ≥9、¥26,000、+4%） | 段位 ≥9 且现金 ≥¥26,000 且未挂 |
| `lunch_frenzy` | 开灶火·押午市 | `frenzyManualStart(state)`（槽 ≥25%、30 分钟 ×2、每日 1 次） | `frenzyManualCheck(state)` 通过（槽 ≥25% 且今日未用等） |

- 牌面字段：`{id, name, do, stake, why, kind:"steady"|"gamble"}`。`stake` 一句话写清「赌的是什么」（如「多备的料今天卖不掉就白花钱」），探针会验非空含风险语义。
- `effects(state): PlanAction[] | null`：**null = 不可用**；可用时返回动作列表；**不得改传入 state**；`runDay` 只按动作逐个调用 sim 既有导出（invest/滑杆/浇头/价格/`shiftStart`/`openSignature`/`frenzyManualStart`）。每张牌在 `mb83.test.ts` 里都要有：可用态 effects 非 null 且数组形状正确、不可用态 null、同一 state 调两次结果一致、不改输入。
- `pickCards(state)`（确定性、不耗 sim rng、同 state 同结果）：从可用牌里取 3 张 = 1 张稳（`open_regular` 或当天的稳牌）+ 2 张有赌性；优先按 `sim/hook.ts` 的 `nextHook()`/诊断字段（昨日流失主因、行情、段位、钱）加权；**新玩家前三天必含 `open_regular`**；无牌可选时兜底 `open_regular`；返回的 3 张 id 互不相同。
- 与 MB82 的 `NarrativeStore.cardWhy` 衔接：`do/stake/why` 为本地静态文案；`why` 用阿莫口气（默认名「阿莫」或 `aiNameOf()`）。晨报「今天最该干的一件事」与三张牌同源（用 `nextHook()` 或与 MB84 共用 `todayMarket`）。

## 4. 界面

- 牌面保持 MB81′ 四行结构：`[data-card-name] [data-card-do] [data-card-stake] [data-card-why]`，每张 `button[data-card-id]`；`stake` 行显眼（如带「赌：」字样/警示色），三张卡等高、不裁字、可点面积 ≥44。
- 选牌幕加一个可选小入口 `[data-flow-cta="deck"]`「牌库 12 张 ›」→ 牌库一览幕 `[data-flow-act="deck"]`：12 张全列，可用的正常显示，**不可用的置灰 `aria-disabled="true"` / `data-card-locked="1"` 且点不动**；返回 `[data-flow-cta="deck-back"]`。牌库入口/返回是**可选**控件（ops 不点它们；ops_probe 的必做计数不变）。
- 三张牌之外不出现第 4 个可选牌；不可用牌绝不进 `[data-flow-act="cards"]` 的三张里。

## 5. 测试 / 探针 / 缺口

- `game/tools/mb83.test.ts`（≥20 例）：12 张 id 唯一、字段非空；逐张可用/不可用；effects 纯；runDay 用 12 张各跑一次同 seed 可复现；pickCards 三张互异且含 open_regular（新玩家）、不返回不可用牌、同 state 重复一致；段位/现金门槛（signature）、frenzy 槽门槛、价格边界（one_more_yuan 在 ¥12 不再出现/提醒、one_less_yuan 下限）。
- `tools/gate/mb83_probe.py`（watchdog `arm("mb83")`，preview `--url http://localhost:4254/`）：三张牌可点且每张四行非空、文本不裁、命中自身；每张 `[data-card-stake]` 非空且含风险提示；不可用牌不在三选；`[data-flow-cta="deck"]` 打开牌库 12 张、不可用者 `data-card-locked="1"` 且点击无效；选任意一张后 running→evening 正常；360×800 无横溢；pageerror 0。`--mutate` 至少两档红样（如 `pick` 把不可用牌塞进三选 → 红；`stake` 清空 stake → 红）。
- 回归：mb81、mb82、ai_text、ops（必做 3/总 ≤5）、mb74–mb80 旧批、mobile 117、framediff 30/30（不重存）、四种子逐位不变、`git diff main -- game/src/sim` 空。
- 新缺口记 **P1378–P1382**（按实写：如 12 张以外牌池未做、递牌权重未与真机留存对齐、牌库一览仅只读、招牌/热卖门槛边界的极端状态、行情加权待 MB84 接 market）。
- 五门 + eye_gate `--slug mb83-2026-12-21` + 重建 + 补证据；commit 到分支不 push；五段式回执。
