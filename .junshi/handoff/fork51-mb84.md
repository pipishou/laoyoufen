# fork51 · MB84′ 爽点节拍 + 本土化（方案 A · 批 4/5）

> 起点 = **合并了 MB81′+MB82′+MB83′ 之后的 main**。先读合并后的 `game/src/flow/**`（`runDay.ts` 的 `beats[]`、`shell.ts` 的 running/evening 幕、`template.ts`、`narrative.ts`）。分支 `batch/mb84-beats`；dev **4249**、preview **4250**（`Start-Process cmd /c 'npx vite --port 4249 --strictPort --host 127.0.0.1 > ..\runs\.tmp_dev4249.log 2>&1'`）。

## 1. 一句话目标

自动开档那十几秒里**店里自己冒爽点**（飘字 / 夸赞 / 连击 / 里程碑，每次 ≥3 个、最大间隔 ≤20s），晚报有「今日之最」「明日预告」；**时令用 `sim/data/market.ts` 真实五类行情**（回南天 / 赶圩日 / 高温天 / 台风外围 / 寒潮）驱动晨报、递牌与晚报同一套账；文案有南宁地名人物语气层，方言是可选开关（默认普通话）。

## 2. 只许改这些

- `game/src/flow/beats.ts`（新：BeatClock / `beatTick(now, runState)`）、`runDay.ts`（beats 生成，纯函数、不改数值）、`shell.ts`/`shell.css`（running 幕的 `.pop-text`/`.combo`/夸赞气泡；`.pop-text` 用 `animation` 上浮淡出、不拦点击）、`template.ts`/`narrative.ts`（时令行情文案、方言语气层、`[data-local-market]`、`[data-ai-voice]` 槽位照旧）
- 新 `game/src/flow/market.ts`（或直接 import `../sim/data/market` 的既有导出 `todayMarket(state)`——若 sim 已导出就直接用，不复制规则；缺导出只读引用，**不改 sim**）
- 新 `game/tools/mb84.test.ts`、`tools/gate/mb84_probe.py`、`game/data/evidence/mb84-2026-12-21/**`、`docs/批MB84-爽点节拍与本土化-2026-12-21.md`
- **禁止**：`game/src/sim/**`、`server/app.py`（远程 prompt 可只在客户端 narrative 请求体里带 market/dialect 字段；server 若必须动，先回报主窗）、旧 UI、ACCEPTANCE、ledger、runs、他人探针、`--save-baseline`。

## 3. 契约与要点

### 3.1 爽点节拍（running 幕）
- `runDay` 产出的 `beats[]` 要更丰富：按 sim 真实发生的事生成（如：出餐里程碑「第 10 碗」、收入里程碑「+¥50」、夸赞（顾客满意/熟客回头）、连击（连续出餐 3 连/5 连）、热卖/招牌触发、事件自动处理提示），每条 `{atMin, kind, text}`，`atMin` 落在当天营业分钟轴上；纯函数确定性。
- `BeatClock`（新 `flow/beats.ts`）：`beatTick(nowMs, runState)` 按 runState 的已播分钟/进度吐出「本时刻该放的爽点」；running 幕用 rAF/interval 驱动，在 `RUN_MS` 内播完。**页面 DOM**：飘字 `.pop-text`（每一条独立元素、带 `data-beat-kind`，可见 ≥1.2s 后移除或隐藏）、连击 `.combo`、夸赞 `[data-beat-praise]`。元素 `pointer-events:none`，不挡 `[data-flow-fire]`。
- 节奏硬尺（探针量）：一次自动营业的 running 幕内，`.pop-text`/`.combo`（可见态）出现 **≥3 次**；相邻两次出现时刻（`performance.now()` 或 `Date.now()` 采样）**最大间隔 ≤20s**；第一条在开档后 ≤6s 内；晚报有 `[data-flow-best]`「今日之最」与 `[data-flow-hook]`「明日预告」（MB81 已留槽，本批填实内容并有 `data-ai-voice="evening-best"/"evening-hook"`）。
- 若默认 `RUN_MS=9000`，则间隔自然 ≤20s；但 `?runspeed=` 放慢到 30s 时仍要满足间隔 ≤20s（即按分钟轴均匀铺，不靠堆在开头）——请让 `beatTick` 以进度为轴，并在探针里至少用默认速度实测 3 天。

### 3.2 真实五类行情（`data/market.ts`）
- `todayMarket(state)` 的真实命中规则与修正值**以 `game/src/sim/data/market.ts` 现有实现为唯一来源**；`game/src/flow/market.ts` 只做只读包装（`marketToday(state)` 返回 `{id, name, line, trafficMult, ticketMult, …}`）供模板/递牌用。
- vitest `todayMarket`（或包装名）：构造/挑选能让五类各命中一次的 state（看 market.ts 的判定条件：天序、天气字段等），每类断言 `name` 命中且修正值与 market.ts 导出的表逐位一致；无命中 → 常规日，不造新词条。
- 晨报 greet/brief 的行情句、晚报 hook、递牌加权（cards.ts `pickCards` 可在 MB83 的钩子上用行情）共用同一个 `marketToday(state)`。DOM：晨报幕有 `[data-local-market]` 节点，文案含行情名与「南宁」地名（如「南宁·回南天」），取值随 state 变化（探针至少验 2 个不同行情日显示不同）。
- 保留行情只由确定性数据计算的边界：**不调 AI 来判定今天是哪种行情**。

### 3.3 本土化语气层 + 方言开关
- 语气层：模板句有南宁地名/人物称呼（如「南宁」「街坊」「阿叔」）与老友粉掌故白名单（酸笋、豆豉、辣椒、镬气、回南天、赶圩、三月三）；不出现竞品名/真实店名。
- 方言开关：`laoyou.ai.dialect = "mandarin"(默认) | "dialect"`；晨报页可选小控件 `[data-flow-dialect]`（按钮/复选框，**非必做**），切换后模板句子换语气（如「老板，早晨」/「今日回南天啵」之类轻量南宁口吻），并带进远程请求参数 `dialect`；远程 prompt 相应要求。方言版也须过护栏（不含阿拉伯数字/emoji）。
- 探针：切到 dialect 后晨报 greet 文本与 mandarin 不同且非空，`laoyou.ai.dialect==="dialect"`，刷新后保持。

## 4. 测试 / 探针 / 缺口

- `game/tools/mb84.test.ts`（≥15 例）：五类 todayMarket 命中与修正值、常规日；beatTick 确定性/进度轴分布（密集≤20s）、beats 非空且顺序按 atMin；模板含行情名与南宁地名；方言开关切换两版文本不同且无阿拉伯数字；晨报→选牌→晚报共用同一行情（同一天）。
- `tools/gate/mb84_probe.py`（watchdog `arm("mb84")`，preview `--url http://localhost:4250/`）：running 幕 3 天每天记录 `.pop-text/.combo` 可见出现时刻 → 次数 ≥3、最大间隔 ≤20s、首条 ≤6s；`pointer-events:none` 且 `[data-flow-fire]` 中心命中；晚报 `[data-flow-best]`/`[data-flow-hook]` 非空；晨报 `[data-local-market]` 含「南宁」+行情名；切方言文本变、刷新保持；360×800 三档无横溢、不裁字、触控 ≥44；pageerror 0。`--mutate` 两档红样（如 `pops` 关掉飘字 → 次数/间隔红；`market` 恒定常规日 → `[data-local-market]` 红）。
- 回归：mb81/82/83、ai_text、ops（必做 3/总 ≤5）、mb74–mb80、mobile 117、framediff 30/30（不重存）、四种子逐位不变、`git diff main -- game/src/sim` 空。
- 新缺口 **P1383–P1387**（按实写：如 飘字只做文字无音效/美术、方言语气仅模板层未做真方言评测、五类行情只验构造态未做全年序列、爽点节奏未真机测帧率、夸赞/连击文案未进 AI 评测集）。
- 五门 + eye_gate `--slug mb84-2026-12-21` + 重建 + 补证据；commit 到分支不 push；五段式回执。
