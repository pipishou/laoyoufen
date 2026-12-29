# MB104 · P1431 可行性核查：灶台四料手操有没有可复用的 sim 动作 / 状态

> 结论一句话：**日循环里没有可直接接线的「四料手操」动作或阶段**（P1431 的"不能"在真工程里成立）；
> **可复用的是范式与状态位** —— 尤其 `sim/beat.ts`（三拍做粉）本身就是一套"未接日循环的纯函数状态机 → 由 HUD 主动喂输入 → settle 才落账"的现成模板。
> 本批按这条范式新增了一份**纯函数原型** `game/src/sim/cookManual.ts`（未被任何产品模块 import，四种子不变），
> 但**没有接 UI / 经济 / 存档 / 替身** —— 那需要产品拍板（见 `cook-decision.md`）。
>
> 基线：main `c149abe0`（clean 时开始），只新增 `cookManual.ts` + `tools/mb104-cook.test.ts` + 本目录两份 md；未改任何现有文件，未 build / commit / deploy。

---

## 1. 「四料」是什么、出处在哪（先把名词钉死）

| 项 | 内容 | 出处（文件:行） |
|---|---|---|
| 四料 | 酸笋、豆豉、蒜米、辣椒酱（id：`soup.sourbamboo` / `soup.douchi` / `soup.garlic` / `soup.chili`） | `game/src/data/ingredients.ts:55`（"老友粉的主料**固定**是酸笋 + 蒜 + 豆豉 + 辣椒酱（地方标准 DB4501/T 0046—2024 §3.1）"）、`:58` `SOUP_MATERIALS`、`:61-64` 四行 |
| 下料顺序 | 热油先下酸笋、豆豉、蒜末与辣椒 → 爆到呛鼻 | `game/src/data/soupbase.ts:56-59`（`SOUP_PIPELINE` 第 2 步「爆香」的 `what`）、注 `:14` 概述 |
| V5 研究卡的四个方按钮 | 捞粉 / 加汤 / 下料 / 起锅；L49 明写"所有按钮只是视觉，不接游戏逻辑" | `docs/设计/统一视觉-2026-12-27/06-广西像素风-V6-研究卡.md:47`、`:49`（runs/W0-mb103/gap-map.md:262 转引） |
| 命名对照 | 研究卡的"四个方按钮" **不是**"四料"本身：捞粉 / 加汤 / 起锅各是工序动作，只有"下料"沾到料；而 HUD 的 4 步（炒料/煮粉/合煮/出餐）又是另一套字面 | 见 §4 |

> 也就是说"四料手操"至少有三套词汇在飘：**研究卡的 4 个方按钮**、**标准里的 4 味主料**、**HUD 的 4 个工序名**。本项目前没有任何 sim 动作与其中任何一套对应。

---

## 2. 日循环与时钟：现在一天是怎么跑的（决定"手操输入"能插在哪）

| 核查点 | 事实 | 出处（文件:行） |
|---|---|---|
| 一天四态 | `export type Phase = "setup" \| "prep" \| "open" \| "closing";` —— 没有"灶台/下料"态 | `game/src/sim/state.ts:529` |
| 分钟推进唯一入口 | `tickMinute(state): boolean`：打了烊 / 擂台 / 日结单 / 事件弹窗 / 不在 open → 直接 `return false`；否则 `advanceMinute(state)` | `game/src/sim/state.ts:1544-1553` |
| 一分钟做什么 | `advanceMinute`（:1337）：脚本 → tickCustomers（顾客进店/等位/吃/结算，serveCooldown 推进）→ tickEvents → 分钟+1 → 满 `DAY_MINUTES` 就 `recordDay` + `endDay` + `syncClosingCash` | `game/src/sim/state.ts:1337`、`endDay` :1196、`recordDay` :1398 |
| 谁在敲分钟 | Phaser 世界场景 `update()` 用自有墙钟推进 `SimClock`，**按游戏分钟逐个调 `onMinute`**；倍速由 `getSpeed()` 乘 | `game/src/render/world.ts:205-207`（`const minutes = this.clock.push(delta, this.getSpeed()); for (...) this.onMinute();`） |
| 停表规则（已是硬规约） | 事件弹窗 / 补结提示 / 擂台 / 日结单未确认 → `main.onMinute()` 早退或 `tickMinute` false；页面隐藏也暂停、回来不补 | `game/src/main.ts:1552-1565`；`game/src/render/world.ts:163-175`、`:196-203` |
| 替身按天跑什么 | 每天按 `standinBeatPlan(day)` 取三拍读数 → `beatDeltas(judgeBeat(...))` 判 gain → `beatWorthDoing` 决定做不做 → `settleBeat(s, plan)` | `game/src/sim/standin.probe.ts:24`、`:273`、`:348-350` |
| 营业 120 分钟的「节拍」 | `flow/beats.ts` 的 `BEAT_MINUTES = 120` / `beatTick()` 是**营业爽点时间轴**，跟做粉三拍毫无关系（同名不同物） | `game/src/flow/beats.ts:4`、`:34-54` |

**结论**：开放营业（open）期间分钟是自动流的，中间没有任何"等玩家点一下再走"的交互闸口；唯一会停表的都是模态层。要在 open 里插手操输入，只有两种模型：
（a）**steal-from-tick**（像 `settleBeat` 那样由 HUD 主动 `Object.assign(state, settleXxx(state, run))` 把一个结果塞进 state，见 `main.ts:569-584`）；
（b）新造一个暂停 / 子流程。**本批不选、不定，写进决策卡的拍板点。**

---

## 3. 逐条核实现有 sim 里**可复用**的动作 / 状态

### 3.1 最像"手操"的东西：三拍做粉（`beat`）——可复用范式，但它是"三拍"不是"四料"

| 核查点 | 事实（行号） |
|---|---|
| 状态机类型 | `BeatPhase = "idle" \| "blanch" \| "stir" \| "boil" \| "done"`（`sim/beat.ts:35`）；`BeatRun { phase, blanch, stir, boil, side }`（`:38-44`），注释明写"**只在内存里，不进存档** —— 中途退出等于这锅倒了"（`:37`） |
| 输入口 | `beginBeat(): BeatRun`（`:71`）；`blanchAt(run, pct)`（`:76`，不在 blanch 就原样退回）；`stirAt(run, sec)`（`:89`）；`boilAt(run, ℃)`（`:102`）；读数一次判完 `judgeBeat(readings, atDay)`（`:115`） |
| 状态机纪律 | 三拍严格顺序（`blanch → stir → boil`）；"中间任何一步没做就出锅，这一锅不算数（`phase !== "done"` 时 `settleBeat` 原样退回）"（`:1-11` 注释原文） |
| 唯一写 state 的口 | `settleBeat(state, input): GameState`（`:184`）：纯函数返回新对象，接受 done 的 `BeatRun` / 原始读数 / `BeatResult`；`withBeat` 同时写 `state.beat` 与 `state.beatStats` 计数（`:231-239`） |
| 今天与否 | `beatOf(state)`（`:249`）：只认 `atDay === state.day`，昨天那锅不算今天（MB35c 修的口径） |
| 数值表 | `data/beat.ts:90-121` `BEATS`：blanch（60–90 pct，甜点 68–82）、stir（5–6 s，甜点 5.2–5.8）、boil（80–100 ℃，甜点 85–95）；每拍 `missLow/missHigh/pass/good` 两组分 `{soup, charm}`；`beatDeltas()`（`:229`） |
| 产能代价 | `BEAT_MINUTES = 6`、`BEAT_BATCH_BOWLS = 6` → `beatMinutesPerBowl() = 1`（`data/beat.ts:135-142`）；`stageMinutes()` 里 `const beat = beatOf(state) ? beatMinutesPerBowl() : 0;`（`sim/equipment.ts:97`） |
| 味道 / 满意度耦合 | `scoreRecipe`：`beatDelta = beatDeltas(beat)` → `soup = clamp100(soupRaw + beatDelta.soup)`（`sim/score.ts:268-269`）、`charm = clamp100(charmRaw + beatDelta.charm)`（`:299`）→ `storeScore`（`:330-333`）→ `satisfactionOf` 的 taste 项（`sim/customer.ts:589`） |
| 存档 | `save.ts:6` 引 `cleanBeat`；`:842-844` 清洗后 `parsed.beat = cleanRecord`，没有就 `delete`（不赋 `undefined`）；不升 `SAVE_VERSION`（可选字段靠默认值兜底） |
| UI 入口 | `ui/panels/beat.ts`（模块级 `let run`、`beatRunStart/beatRunStep/beatRunReset`、`[data-beat-step]` / `[data-beat-input]`）；挂在配方页签 `<details data-beatfold>`（`ui/panels/recipe.ts:90-96`、`:225-229`）；事件在 `ui/panels.ts:399-453`；真正落账在 `main.ts:569-584`（`Object.assign(state, settleBeat(state, run))`） |
| 替身 | `standinBeatPlan(day)` 四种手轮着来（`sim/beat.ts:141-147`）；`standin.probe.ts:348-350` 按 gain 决定做不做 |

**可复用的**：整套范式（内存 `Run` → 顺序闸门 → 纯函数 `settle` → 落 `Record` → 清洗 → 替身按 plan 走）。
**不可复用的是**：它的语义。`beat` 是三拍「煸干水分 / 爆炒 / 汤温」，对应标准里的"煸 → 爆炒 5–6 秒 → 加汤保温 80–100℃"（`data/beat.ts:4-5`），**没有"四料逐味下锅"这个粒度**；硬把四料塞进 beat 的三个槽位 = 改名冒充，不是新玩法（而且会直接改 `beatDeltas` 的数值、动四种子）。

### 3.2 其它看起来相关、实则不可接的状态 / 显示

| 候选 | 它其实是什么 | 为什么不能当「四料手操」的既有动作 | 出处 |
|---|---|---|---|
| `flow.serveCooldown` / `serveInterval` / `serveBank` | 顾客队列的出碗冷却倒数（每分钟推进） | 是计时器，不是玩家输入；读它得到的只有"还要几分钟" | `sim/customer.ts:904-907`、`:950`、`:967`、`:970`；`tickCustomers` :848 |
| `state.beat` / `beatStats` | 三拍结果 + good/pass/flunk 计数 | 三拍，不是四料（见 3.1） | `sim/state.ts:839`、`:846`；`data/beat.ts:40`、`:262` |
| `state.recipe`（soup 8 参 / noodle 7 参 / toppings） | 配方参数（静态选择） | 是滑条数值，不是手操 | `sim/state.ts` 的 `recipe` 字段；`sim/score.ts:202` `scoreRecipe` |
| `state.menu` | 6 个开始菜 / 招牌的菜单项与价格 | 菜单管理，不是动作 | `sim/state.ts` `menu: MenuItem[]` |
| `state.manual` / `state.script` | 手册读过页 / 脚本看过的事件（都是 `{...: string[]}` 记录） | 是"看过什么"的账，不是可执行动作 | `sim/state.ts:812`、`:814` |
| `state.frenzy` | 「手忙脚乱」热卖槽（由 `goodBowls` 推进） | 是顾客满意度的奖励态，不接输入 | `sim/customer.ts:990-992`；gap-map:263 已点明 |
| `soupbase` 的三道工序（吊骨汤 / 爆香 / 冲汤下粉） | `SOUP_PIPELINE` 是**数据表 + 面板解说**；`soupStepHeld/soupStages` 把站名（炒锅/汤锅/粉篓）映射到工序字面 | `STEP_BY_STATION`（`sim/soupbase.ts:96-100`）只给显示；真正的 `stageMinutes` 是产能分钟 | `data/soupbase.ts:49-65`；`sim/soupbase.ts:113-121`、`:144-155` |
| `equipment` 的站 | `StationId = "wok" \| "pot" \| "basket"`；`STAGE_MINUTES = { wok: 2.2, pot: 2.2, basket: 1.6 }` | 是产能分段（分钟/碗），不是动作 | `data/equipment.ts:22`、`:24`、`:27`；`sim/equipment.ts:62`、`:111` |
| 卡牌（`flow/cards.ts`） | 牌库/今日牌系统 | 牌不是手操（gap-map:274 已点明） | `flow/cards.ts` |
| `ui/pixelV5.ts` 的 `paintPixelV5Live` | V5 真画布路线的绘制函数（:134） | 画出来的按钮是研究卡视觉，**未接任何逻辑**（gap-map:273；研究卡 L49） | `ui/pixelV5.ts:134` |

---

## 4. HUD 的 `cookSteps` / `data-cook-step` 到底是什么（逐行核实）

| 核查点 | 事实（行号） |
|---|---|
| 4 个字面阶段 | `const COOK_STAGES = ["炒料", "煮粉", "合煮", "出餐"] as const;`（`ui/hud.ts:99`）—— 注意与研究卡（捞粉/加汤/下料/起锅）**字面不同** |
| DOM | `#cook` 卡片：桌面/平板/横屏是**非交互** `<span data-cook-lbl="i">`，手机竖屏才是 `<button class="cstep" data-cook-step="i">`（44px 地板），外加 `data-cookbar` / `data-cooknow` / `data-opdish`（`hud.ts:372-375`） |
| 拿节点 | `cookSteps: COOK_STAGES.map((_, i) => q('[data-cook-step="'+i+'"]'))`、`cookLbls`、`cookbar`、`cooknow`（`hud.ts:1081-1084`） |
| 点击做什么 | 注释原文："四个步骤格现在是按钮 —— 点一下用 toast 讲这一步在干什么（**只讲解，不改状态**）"；`STEP_NOTES` 四句解释 → `showToast(note, "info")`（`hud.ts:1418-1431`） |
| 亮灭从哪来 | `bowlSpan = max(0.4, flow.serveInterval ?? SERVE_MINUTES*serveMultiplier(s))`、`cool = flow.serveCooldown`、`progress = cooking ? 1 - cool/bowlSpan : 0`；`half >= 0.55`、`done >= 0.95`；`i<=1 → half?done:on`，`i==2 → done?done:half?on:""`，`i==3 → done?on:""`（`hud.ts:2560-2581`） |
| 文案 | "等客落座 · 一碗约 X 分" / "炒料 + 煮粉 双锅并行 · 还要 X 分钟" / "合煮 · 高汤下锅 · 还要 X 分钟" / "盛装 · 撒葱花与酸料 · N 口灶"（`hud.ts:2589-2596`） |

**结论**：`cookSteps` 是 **`serveCooldown` 派生的只读进度条**（4 格亮灭）+ 手机端 toast 解说；**没有任何一个 `data-act` / 事件把这个点击接到 sim**。
所以它不是"藏着没开的入口"，而是**展示层对计时器的美化**。V5 研究卡的"四个方按钮"若直接搬到 classic 上，就是点了没效果的假按钮 —— 与研究卡 L49 原注一致。

---

## 5. 核查清单（V5 研究卡的四个方按钮 × 现有 sim）—— **全部为"无"**

| 研究卡按钮 | sim/ 里有对应动作吗 | 依据 |
|---|---|---|
| 捞粉 | **没有** | `sim/` 非 test 文件 grep 无该动作；粉篓只是 `StationId "basket"`（`data/equipment.ts:22`）的产能站 |
| 加汤 | **没有** | 汤底是 `soupbase` 的静态选择（`sim/soupbase.ts:31/53`），没有"加汤"这一步；"冲汤下粉"只在 `SOUP_PIPELINE` 解说里（`data/soupbase.ts:60-64`） |
| 下料 | **没有** | 四料只在成本表（`data/ingredients.ts:58-64`，每碗摊薄成本），没有逐味下锅的输入 / 状态 |
| 起锅 | **没有** | 「出餐」只是 HUD 的第四格文字（`hud.ts:99`）；真正出碗由 `serveCooldown` 自动发生（`sim/customer.ts:950`） |

复现命令（PowerShell，UTF-8 读）：

```powershell
cd D:\项目\REA\REA\重构\老友粉店
# ① sim/ 非 test 文件里有没有这四个动作词（期望：无输出）
Get-ChildItem game/src/sim -Filter *.ts | ? { $_.Name -notmatch '\.test\.' } |
  Select-String -Pattern '捞粉|加汤|下料|起锅'
# ② HUD 的 cook 四步到底是啥（期望 = 4 个只读/toast 行）
Select-String -Path game/src/ui/hud.ts -Pattern 'COOK_STAGES|data-cook-step|STEP_NOTES|showToast\(note'
# ③ 三拍状态机的落账口
Select-String -Path game/src/main.ts -Pattern 'settleBeat|beatRunStep'
# ④ 本批新文件被谁 import（期望：只有 tools/mb104-cook.test.ts）
Get-ChildItem game -Recurse -Include *.ts | ? { $_.FullName -notmatch 'node_modules' } |
  Select-String -Pattern 'cookManual'
```

---

## 6. 本批落地的纯函数原型：`game/src/sim/cookManual.ts`

> 定性（照抄进报告）：**仅纯函数原型、未接 UI/经济，四种子不变**。

| 项 | 设计 | 为什么这样定 |
|---|---|---|
| 四料 id | `COOK_MATERIAL_ORDER = ["soup.sourbamboo","soup.douchi","soup.garlic","soup.chili"]` | 与 `data/ingredients.ts:61-64` 同字面，立项时可直接 join 成本表（单测第 6 例校验） |
| 顺序 | 酸笋 → 豆豉 → 蒜米 → 辣椒酱 | `data/soupbase.ts:58` 原句`热油先下酸笋、豆豉、蒜末与辣椒` |
| 内存态 | `CookRun { phase: "cooking"\|"done"; step; placed[]; misses; lastMiss? }` | 照 `BeatRun`（`sim/beat.ts:38`）：内存态不进存档 |
| 输入 | `beginCook()`；`addMaterial(run, raw)`：对 → 落下、step+1、满 4 转 `done`；**错序 → 不落下、`misses+1`、记 `lastMiss`**；认不出的料 → 原样退回；`done` 后再加 → 原样退回 | 错序不是静默忽略（那是 beat 的"不在该相位就退回"），而是**记一次失败**，这样才有"错序失败"可言 |
| 档位 | `cookGradeOf(run)`：没做完 0；done 且 0 次错序 2；1 次错序 1；≥2 次 0 | 与 `BeatGrade` 同形（0/1/2），但**不查任何数值表**——原型里不编扣分/分钟/价格 |
| 唯一写 state 的口 | `settleCook<S extends { day: number }>(state, run)`：`phase !== "done"` → **返回同一个 state 引用**（半锅不落账）；done → 返回 `{ ...state, cook: { atDay, grade, placed } }`，**不改入参** | 照 `settleBeat`（`sim/beat.ts:184`）的纯函数契约；泛型不 import `GameState`，零依赖 |
| 清洗 | `cleanCook(v): CookRecord \| null`：grade 0/1/2、atDay 非负有限、placed 四味齐且顺序全对；脏一格整格丢 | 照 `cleanBeat`（`sim/beat.ts:156`）/`save.ts:842-844` 的口径（不替玩家补及格、不赋 `undefined`） |
| 今天认哪锅 | `cookOf({day, cook?})`: 仅 `atDay === day` 才当今天 | 照 `beatOf`（`sim/beat.ts:249`）的 MB35c 口径 |
| 人话 | `cookVerdictText(run)`（"还没下完：下一味该下 X" / 到位 / 及格 / 失败） | 照 `beatVerdictText`（`data/beat.ts:295`）的单出口写法 |

**无风险论证**：
1. `cookManual.ts` 没有任何 `import`（连 `GameState` 都不引），因此不会把任何产品模块拖进来；
2. 全仓 grep `cookManual` 只命中 `tools/mb104-cook.test.ts` 两行（测试文件），**main.ts / hud.ts / state.ts / save.ts / standin.probe.ts 都没引**；
3. 因此 `probe:standin` 的 36 个月 × 4 种子路径完全没变（没走到新代码 = 逐位不变）；
4. 未改任何现有文件（`git status` 里 `game/src/sim/**` 下的已跟踪文件无改动）。

**单测** `game/tools/mb104-cook.test.ts`（6 例，全过）：

```
 ✓ 正确步骤成功：酸笋→豆豉→蒜米→辣椒酱，四拍齐 → done、grade 2；settleCook 落进新 state
 ✓ 错序失败：第一拍先下蒜米 → 不落下、记一次 miss、step 仍 0；此时 settleCook 原样退回；补完只算及格
 ✓ 错序两次 → 失败（grade 0）；乱序（跳过中间一味）同样失败；认不出的料不落也不罚
 ✓ 不修改原 state 与原 run：冻结入参照跑，原对象一个字段都不变
 ✓ 存档清洗 cleanCook：好样本原样保留，缺格/脏格/乱序整格丢掉
 ✓ 四料 id 与 data/ingredients.ts 的主料表同字面（立项接入不用另造一套词汇）
```

跑法（本批实测）：

```powershell
cd D:\项目\REA\REA\重构\老友粉店\game
npx vitest run tools/mb104-cook.test.ts --no-file-parallelism   # 6 passed (6)
npx tsc --noEmit                                                 # 无输出（exit 0）
```

> 说明：本批**没有**跑 `npm run -s build` / 全量 vitest / 五门 / 四种子 —— 任务边界（不 build/commit/deploy），且新增文件未被产品路径引用，四种子不变是"没走到"的结构性结论，不是重跑得到的数字。

---

## 7. 缺口与剩余产品拍板点（详见 `cook-decision.md`）

1. **玩法本体未定义**：四料手操是"四味逐一下锅的练习"还是"研究卡的捞粉/加汤/下料/起锅四步"？两套词汇必须先定一套（§1）。
2. **输入时机未定义**：open 期间分钟自动流（§2），“等玩家点”必须选模型（steal-from-tick / 暂停子流程 / 做成 prep 阶段的"备料小课"）。
3. **耦合点未定**：复用 `beatDeltas` 口径走 `scoreRecipe` 的 soup/charm，还是另开一个维度？前者直接动四种子且与三拍抢权重，后者要新表新数值校准。
4. **替身会不会用**：若替身不接，四种子不变但新系统在替身里是死的（AGENTS 三：改了"替身会不会用某系统"→ 必须变）；若接，四种子必须变，且要定替身的四料策略（照 `standinBeatPlan` 轮四种手）。
5. **存档字段**：`cook?: CookRecord`（+ `cookStats` 计数？）要不要进 `GameState` 与 `save.ts` 清洗；可选字段可不升 `SAVE_VERSION`（照 beat 先例）。
6. **开关 / 回滚**：默认关（`perks`/flag 式）还是直接开；回滚是只关 UI 还是连 `settleCook` 的写入一起拔。
