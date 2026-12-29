# MB104′ · P1432「classic 真 DOM 皮肤 → V6 画布账页」：S1 只读视图模型与切屏计划

- 日期：2026-12-29
- 基线：`main c149abe0`（`git status` 里其他未跟踪文件属于并行窗口，不在本批范围）
- 本批只做 **S1**：只读视图模型 `classicWorkbench(state)` + 单测。**不重写渲染**：不改 `hud.ts`、不改 `classic-v5.css`、不改 `index.html`、不动 `sim/`、不 build / commit / deploy。
- 依据：`runs/W0-mb103/gap-map.md:178` 的 P1432 拆解、`docs/设计/统一视觉-2026-12-27/06-广西像素风-V6-研究卡.md:42`（手操工作台）、`game/src/ui/hud.ts` 现有渲染口径。

---

## 0. 一句话

P1432 的现状不是 bug，而是「DOM 负责全部交互与可访问性、V5 画布只做静态底图」的两条渲染路线并存；V6 样板是**不接 state 的视觉样张**（研究卡 `L95` 的 D-10 自评 a11y 仅「部分」）。所以本批先把「玩家此刻看见的数据」从 `hud.ts` 里**只读地抽成一份纯函数视图模型**，让后面的 DOM 适配（S2）与单屏画布试点（S3）共用同一个数据源，再谈换渲染器。**本批只走到 S1。**

---

## 1. 边界：什么是 P1432、本批不碰什么

**classic 现状（不改）**

- `game/src/ui/hud.ts` 是 classic 主控：`root.innerHTML` 一次铺出 `#topbar / #left / #right / 灶前 / 浇头 chip` 等 DOM，`render(state)` 逐字段写文字与宽度（例：`hud.ts:2199-2226` 顶栏数字、`hud.ts:2250` 候餐、`hud.ts:2411` 候餐行、`hud.ts:2560-2620` 灶前工序、`hud.ts:1334` 浇头熟练度）。
- `classic-v5.css` / `classic-v5-deep.css` / `classic-v5-portrait.css` 只是皮肤；`pixelV5.ts` 的 `paintPixelV5ClassicBackdrop` 只画静态背景，不读存档、不接点击。
- V6 HTML 的 workbench 两页账纸（「今日牌」「店里」）与底部标签/时间条**全是样张**：数值 68/79/46、¥12、候餐 3 桌、熟客 2 位、「捞粉/加汤/下料/起锅」按钮都是写死的视觉，不接游戏逻辑（研究卡 `L42-52`）。

**本批不做（明确）**

- 不重写 `hud.ts` 的渲染，不改任何 DOM 结构 / CSS / 入口 HTML / 画布代码。
- 不改 `sim/`（状态、经济、发牌、存档 schema、四种子）；不新增 state 字段。
- 不 build、不 commit、不 deploy、不跑部署。
- 不把 V6 样张里的假字段（「照常营业」「稳牌·不赌」「先爆香」「阿莫说」等没有真实 `GameState` 来源的文案）搬进模型。

---

## 2. 本批交付（S1）

| 文件 | 性质 | 内容 |
| --- | --- | --- |
| `game/src/ui/classicWorkbench.ts` | 新增 | 纯函数 `classicWorkbench(state: GameState): ClassicWorkbenchVM`（`:829`）；输出五区：`topbar / left / right / stove / toppings`（类型见 `:47-322` 各 `readonly interface`） |
| `game/tools/mb104-workbench.test.ts` | 新增 | 8 个用例（`:48, :90, :159, :249, :301, :391, :459, :507`） |
| `runs/W0-mb104/workbench-plan.md` | 新增 | 本文件：S0–S5 切屏计划 + 本批 S1 口径与判据 |

### 2.1 `ClassicWorkbenchVM` 五区与数据来源（全部真实 state / 既有 sim 纯函数）

| 区块 | 字段（摘要） | 数据来源 | 与 `hud.ts` 对齐点 |
| --- | --- | --- | --- |
| `topbar` | `shopName / shopNamed / phase / date{year,month,day,clock,label} / stats{cash,cashText,reputation,reputationStars,reputationText,gradeLevel,gradeMax,todayCustomers,capacity,customerLoadPct,regulars,likes,likesTotal,likesText,staffCount} / today{served,lost,revenue,revenueText}` | `s.shopName || "老友粉店"`、`s.month`（0 基）、`s.day`、`s.phase`、`s.cash`、`s.reputation`、`s.todayCustomers`、`s.capacity`、`s.gradeLevel`、`s.collection.likes`、`s.staff.roster`、`s.flow.*Today`；`clockOf / SHOP_OPEN_LABEL / SHOP_CLOSE_LABEL`（`sim/shop-hours`）、`favoriteArchetypes`、`LIKES_TOTAL`、`MAX_GRADE` | 日期四段与相位时钟（`hud.ts:1994-2008`）、现金 `formatMoney`、评价 `stars()/toFixed(1)`、客流 `min(100, today/max(1,capacity)×100)`、常客/喜好/员工、段位 `x/11` |
| `left.trends` | 4 行：`key / label / hint / value / pctText / tone` | `s.trend.{sourBamboo,douchi,porkOffal,broth}`；键/标签/提示语与 `hud.ts:101-106` 的 `TREND_ROWS` 逐字同源 | `tone`：≥60 `hot`、≥40 `warm`、其余 `calm`（对应 `trendClass`，空档用 `calm` 而非 `""`） |
| `left.dish` | `ok / name / price / priceText / total / grade / soup / noodle / charm / storeScore / cost / margin / bars[4]` | `scoreOf(state)`、`dishNameOf(state)`、`s.price`；`bars` = 味道(total)/汤(soup)/粉(noodle)/魅力(charm) 四条 0–100 | HUD 浮层 `score.total / grade / 汤·粉·魅·门店 / 成本·毛利`；**没有** V6 样张的「粉量 79 / 香气 46」这两个不存在的量 |
| `left.monthReport` | `monthIndex / revenue / target / progressPct / served / lost / wages / satisfactionAvg / gradeLevel / gradeMax / grade{current,ready,nextTitle,shortCustomers,shortCash} / trophies[≤2]{id,name,note,earned,cur,target,pct,progressText,display}` | `s.monthRevenue / monthTarget / monthServed / monthLost / monthWages / monthSatSum / monthSatCount / gradeLevel`；`checkGrade(s)`、`nextTrophies(s,2)` | 左卡「本月热潮 / 本月营收·参考线 / 下一目标·段 x/11 / 两枚下一目标」；参考线不判成败（`progressPct` 只做条宽，钳 0–100） |
| `left.hot` | `live / gauge / gaugePct / gaugeText / leftMinutes / statusLabel / barPct / manual{ok,block,short,cooldownLeft,visible,disabled,label,title}` | `s.frenzy.{gauge,until,restUntil,manualDay}`；`frenzyActive / frenzyLeftMinutes / frenzyManualCheck`（`sim/frenzy`），按钮文案/标题分支逐条照 `hud.ts:2317-2349` | 「热卖」= 真实热卖槽状态；**不**编造热卖菜品榜 |
| `right.queue` | `waiting / eating / max / text / pct` | `s.flow.customers` 按 `status==="waiting"|"eating"` 过滤；`queueMaxOf(s)` | `hud.ts:2250` 的 `候餐 n/max` 与条宽 |
| `right.customers` | 行：`id,name,status,statusLabel,regular,tag,tierId,tierWord,tierName,wallet,short,detail,note,waited,patience,elapsed` | `[...eatingList, ...waitingList].slice(0,6)`；`ARCHETYPE_BY_ID`、`tierById`、`tierBudgetPct`、`priceTolerance(score.total)` | 与 `hud.ts:2411-2434` 候餐行同序同算术：`wallet = round(arch.budget × tol × tierBudgetPct(tier))`、`short = wallet < s.price`、`detail = short ? "嫌贵" : arch.note`、`tag = regular ? "常" : "吃/等"` |
| `right.satisfaction` | `value / known / display / pct / tone` | `s.flow.lastSatisfaction`（<0 视为未知 → `display:"--"`、`tone:"unknown"`；<40 `low`、<60 `mid`、其余 `ok`） | HUD 的 `-- / sat% / hot·warm·空` 三类告警；`tone` 字段故意不叫 hot，避免与热潮混淆 |
| `right.capacity` | `seats / serveMinutes / serveMinutesText / stoveCapacity / demandCap / favor` | `s.venue.seats / s.capacity`；`bowlMinutes(s, SERVE_MINUTES, equipServeMultiplier(s))`、`demandCapOf(s)`、`favorOf(s)` | 右卡底部胶囊（座位/每碗分钟/灶台产能/需求上限/人情） |
| `right.regularsInShop / knownRegulars / totalInShop / emptyText` | 计数与空态句 | `flow.customers` 的 `regular` 标记；`favoriteArchetypes(s)`；`s.todayCustomers` | 空态两种句：`今日已接待 N 位` / `开门后顾客会排到这里` |
| `stove` | `cooking / progress / progressPct / stageLabel / hint / minutesLeft / bowlMinutes / bowlMinutesText / stoves / steps[4]{key,label,state}` | `s.flow.serveCooldown / serveInterval`；`serveMultiplier(s)`、`s.venue.stoves` | `hud.ts:2560-2620` 同款：`bowlSpan = max(0.4, serveInterval ?? SERVE_MINUTES×serveMultiplier)`；`progress = clamp01(1 - cool/bowlSpan)`；`half = progress≥0.55`、`done = progress≥0.95`；步骤名用真实工序 **炒料/煮粉/合煮/出餐**（不是 V6 样张的捞粉/加汤/下料/起锅）；`hint` 逐句同 `cookSentence` |
| `toppings` | `total / selectedCount / text / items[{id,name,selected,cost,price,tags,xp,level,levelText,badge}]` | `TOPPINGS` 全量；`s.recipe.toppings` 作 selected；`s.ingredientXp[id] ?? 0`；`levelOf / xpWords`（`sim/topping-xp`） | 与 `hud.ts:1334-1354` 的 `syncChipXp` 同口径；角标 `level>0 ? String(level) : ""` |

### 2.2 纯函数与健壮性（为什么敢说「不改 state」）

1. **无 DOM / 无 window / 无系统时钟 / 无随机**：文件不 import 任何 `ui/` DOM 模块，不调用 `Date.now / Math.random`，不读 `window`。测试里只用 `state` 与 sim 纯函数。
2. **只读 state**：`scoreOf` 只读 `s.recipe / price / main / portion / rice / bone / quality / ingredientXp / skills / custom / beat`（`sim/dish.ts:65` 起）并写的是 `score.ts` 模块级 memo，不回写 `GameState`；`checkGrade / nextTrophies / favoriteArchetypes / queueMaxOf / demandCapOf / favorOf / bowlMinutes / serveMultiplier` 均为只读。
3. **避开一个已埋的写点**：`sim/topping-xp.ts` 的 `toppingXpOf` 内部 `xpMap(state)` 会 `state.ingredientXp = {}`；模型里**直接读 `s.ingredientXp` 再调 `levelOf`**，不调 `toppingXpOf` —— 单测 `:459` 专门在删掉 `ingredientXp` 的老档夹具上断言 `"ingredientXp" in bare === false`。
4. **残缺 state 不抛**：`{} as GameState` 下所有访问走 `num/str/list/rec` 兜底 + 对 `favoriteArchetypes / queueMaxOf / bowlMinutes / demandCapOf / checkGrade / nextTrophies / frenzy*` 这组 sim helper 用 `safe()`（try/catch）包裹；`{}` 时 `dish.ok=false`、所有数为 0/空，不靠样张数补位。用例 `:48` 断言五区字段完整且 `Object.keys(empty)` 前后不变。正常存档不会走到 catch。
5. 验证：用例 `:507` 在候餐/灶前/热卖/浇头/月报都在跑的富状态上跑两次 —— `a` 与 `b` 深等、`s` 与 `structuredClone(s)` 深等。

### 2.3 本批测试结果（2026-12-29）

```
cd game
npx vitest run tools/mb104-workbench.test.ts --no-file-parallelism
 → Test Files 1 passed (1) | Tests 8 passed (8)

npx tsc --noEmit
 → 无输出（exit 0）
```

8 个用例的判据（文件 `game/tools/mb104-workbench.test.ts`）：

| 行 | 用例 | 断言要点 |
| --- | --- | --- |
| `:48` | 空/初始 state 不抛错、五区字段完整 | `{}` 不抛、不被写回字段；4 条热潮/4 条工序/浇头全量；初始 state `dish.ok=true`、`dish.name===dishNameOf(s)` |
| `:90` | topbar 与 state 一致 | 年/月/日/时钟/完整句；现金格式 `¥1,235`；星级 `★★★☆☆`、评价 `3.4`；客流 `12/40 → 30%`；`likes 3/N`、员工数、常客数、段位上限；`today.served/lost/revenue`；`prep→06:00`、`closing→打烊钟`、其它相位→`clockOf(47)=09:08` |
| `:159` | 左区（热潮/今日牌/月报） | 三条阈值 72/45/20/60 → `hot/warm/calm/hot`；`dish` 各分值与 `scoreOf(s)` 逐项相等、`bars` 四条；月报金额/进度（82%、封顶 100%）、满意度均值 62、`checkGrade` 五项、`nextTrophies(s,2)` 行映射 |
| `:249` | 热卖 / 手动开热卖 | `gauge 61.4 → 61%`；`manualCheck.ok=true → "开热卖"`；`until=now+12` → `live`、`leftMinutes=12`、`"热卖中 12 分"`、`barPct=100`、按钮 `"热卖中"` 禁用；`gauge=10` → `short=15`、`"还差 15"`；`prep` 相位隐藏按钮 |
| `:301` | 右区候餐队列 | 在吃排前（`[102,101,103]`）；`waiting 2 / eating 1 / max=queueMaxOf`、`queue.text`、`pct`；`wallet` 与 `round(budget×tol×tierPct)` 逐位相等、`short`/`detail`；常客 tag「常」；满意度 55 → `mid`、30 → `low`、80 → `ok`、-1 → `unknown/--`；8 人截断 6 行且保证在吃优先；两种空态句 |
| `:391` | 灶前工序边界 | 空闲 → 全 `idle`、`0%`、`minutesLeft 0`、`等客落座 · 一碗约 10.0 分钟`；`cool=10 → progress 0` 前两步 `on`；`5.5 → 0.45` 仍双锅、`left=ceil(5.5)=6`；`4 → 0.60` 前两步 `done` 第三步 `on`；`0.4 → 0.96` 出餐亮、`left=1`、完整句含 `s.venue.stoves 口灶`；回 0 → idle；`serveInterval` 缺省回退 `SERVE_MINUTES×serveMultiplier(s)` |
| `:459` | 浇头 | 选中 2/全量；`xp 160 → level 2 → "熟练" → badge "2"`；`xp 0 → "生手"`、`badge ""`；tags/cost 透传；缺 `ingredientXp` 的老档读 0 且**不写回** |
| `:507` | 纯函数 / 确定性 | 富状态两次调用深等；`s` 与 `structuredClone(s)` 深等；且富状态确实产出真数据（2 行候餐、`cooking=true`、`live=true`、`leftMinutes=9`、`xp=60`、`dish.ok=true`） |

**本批没跑、如实说明**：全量 vitest、`npm run build`、任何探针、四种子替身、`eye_gate` —— 按任务边界（不 build / 不 commit / 不 deploy），且本批不碰 `hud.ts` / CSS / HTML / `sim/`，所以「四种子逐位不变」在 S1 是天然成立但**未实际执行验证**；留到 S2 接线时作为必过门。

---

## 3. 切屏计划 S0–S5（本批只做 S1）

> 原则：每一步都可独立回退；不一次性重写；不先动视觉先动数据源。**S0、S2–S5 本批均未执行**，仅为已批准的切屏路线与判据草案，等老板/主窗按批拍板。

| 阶段 | 做什么 | 入口 / 范围 | 完成判据（从 false → true） | 回退 | 本批 |
| --- | --- | --- | --- | --- | --- |
| **S0 无障碍基线** | 不改代码：把 classic 现存的键盘 Tab 序、焦点环、读屏文本、输入法、≥44px 热区、文本不溢出写成清单与可复跑探针（来源：`mb102_probe` / `mobile_probe` / `iphone_flow_probe` 现有断言 + 手工清单） | `runs/W0-mb10x/` 文档 + 只读脚本 | 清单落盘且能复跑出当前基线数值（Tab 序、焦点可见、aria 名、触控热区、溢出=0） | 纯文档，无回退 | 未做（S1 前置，建议 S2 前做） |
| **S1 只读视图模型** | `classicWorkbench(state)` 纯函数，输出五区结构化数据；8 例单测 | `game/src/ui/classicWorkbench.ts` + `game/tools/mb104-workbench.test.ts` | `tsc --noEmit` 0 错；单文件 8/8 过；空/初始 state 不抛；`structuredClone` 前后深等；字段与 `state`/`scoreOf`/`queueMaxOf` 等逐项相等 | 删两个新文件即回原状（无调用方） | **已完成** |
| **S2 DOM 适配** | 让 `hud.ts` 的现有 DOM **先吃适配器**：一次只换一个区的数据来源（建议先 topbar，再核对现有探针），DOM 结构 / class / id / CSS 一字不动；面板渲染 key 若漏新字段会不重画（仓内已踩 13 次）——按字段全量覆盖 | `hud.ts`（仅改取值处，不改模板/CSS）；新增或扩展 `tools/gate/mb10x_probe.py` | `mb102_probe.py` 原 15/15 仍全 true；四种子 `npm run -s probe:standin` 逐位不变；现有 DOM 探针（mobile/iphone 相关）不回退；`hud.ts` 对 `classicWorkbench` 的调用只读、无行为变化 | 单 commit/单 hunk 回退到旧取值；VM 可保留不调用 | 未做 |
| **S3 单屏 canvas 试点（默认关）** | 选最独立的一屏（建议 `evening 收市晚报` 或 `library 牌库`，**不选** `live / workbench`——交互最密）；渲染器只吃 `classicWorkbench` 或其分区数据、只画不改 state；点击走上层透明 DOM 按钮；flag 默认关；无 canvas 必回落 DOM（`P1435` 仍成立） | 新渲染模块 + 一个默认关闭的开关（`?canvas=1` 或 config）；改 `flow/shell.ts` 只加路由不改判定 | flag off：逐点帧差 = 旧 baseline、四种子逐位不变、原探针 15/15；flag on：该屏 a11y 等价清单过（键盘可达、aria、44px、无溢出）+ 性能预算（fps/绘制/堆）达线 | flag 关；删渲染模块即回原状；旧 DOM 从未删除 | 未做 |
| **S4 逐屏迁移** | 按 `select → live → workbench → library → cook → evening` 每屏一批/一 commit；每屏保留开关、旧 DOM 不删；每屏重存对应帧差 baseline（需显式「画面变了」记录） | 每屏一个 `tools/gate/<批>_probe.py` + `framediff_probe.py --save-baseline` | 每屏：新探针全 true、旧 DOM 探针（未迁屏）不回退、四种子逐位不变、帧差仅该屏变化且已重存、a11y 等价清单过 | 每屏独立开关回旧 DOM；按屏回退 | 未做 |
| **S5 退役旧样式** | 全屏稳定后才拆 `hud.css`（136 KB）/ `hud.responsive.css`（73 KB）/ `mobile.css`（49 KB）等死规则；**此时才**动帧差基准与依赖 `.modal .pane[data-pane]` 的 DOM 选择器探针 | CSS 与探针清理批 | 包体 / 绘制下降且全部探针、单测、四种子、a11y 清单保持过；旧选择器探针迁移完成 | 保留上一版 CSS 分支；按规则块回退 | 未做 |

**时序说明**：S3/S4/S5 都是**后续独立批次**，不在本批承诺内；尤其 S4 的 `workbench` 屏要等 S2 的 DOM 适配稳定、S3 的开关/回落/透明热区范式验证过之后再迁。四个种子在 S2–S4 每一批都必须逐位不变（只动界面/数据源，不动经济）。

---

## 4. P1432 仍未完成什么（如实清单）

1. **玩家现在看到的界面没有任何变化**：`hud.ts` 仍走原来的渲染；`classicWorkbench` 目前**没有调用方**（只有测试引用）。这是 S1 的定位，不是遗漏。
2. **S0 无障碍基线未冻结**：键盘 Tab 序、焦点环、读屏文本、输入法、≥44px 热区、文本不溢出这些「V6 样张 D-10 的短板」还没有一份可复跑基线文档落盘（本批任务只让做 S1）。
3. **S2 未接线**：顶栏/灶前/候餐/浇头都还没改从 `classicWorkbench(state)` 取值；面板缓存 key 漏字段、`hud.ts` 现有 `lastCustKey / lastTierKey / syncChipXp` 等 DOM 增量逻辑尚未与 VM 对齐。
4. **S3 未试点**：没有任何单屏 canvas 渲染器、没有默认关闭开关、没有「无 canvas 回落 DOM」分支、没有透明 DOM 热区层；整数倍缩放（0.5×/1×/2× 留边还是裁切）也没有设计拍板。
5. **S4/S5 未开始**：六屏无一迁移；`hud.css` 等 280+ KB 旧样式一行没删；帧差基准未改。
6. **V6 样张里的下列视觉概念没有真实数据源，本模型有意未提供**：「照常营业」状态句、「稳牌·不赌」小条、「阿莫说」气泡（属对话/提示系统）、「先爆香 / 再下粉 / ↓ 看锅」固定动作词（实际是工序四步，用 `stove.stageLabel`/`hint` 派生）、「捞粉/加汤/下料/起锅」四按钮（sim 无此手操动作，见 gap-map P1431：需产品拍板）。这些留给 S2/S3 由设计决策，不在 S1 造字段。
7. **本模型未包含的既有 UI 小件**（后续需要再补进 VM 或另开 VM）：顶栏设置/音乐/开门营业 pill、右卡三个营业动作（端碗/招呼/开热卖之外的两个 `shift`）、`alignMarks` 的「可评定」小牌高亮、比赛日历小牌、左卡「下一目标」的完整行文案（只给了 `trophies` 结构）、营业速度 `×1/×4/×8/×16`（属界面偏好，不在 `GameState`）、`classicCards.ts`（P1445 的今日牌，另一窗交付，本模型未依赖/未合并）。
8. **本批未做整仓验证**：全量 vitest / 构建 / 四种子 / 探针 / `eye_gate` 均按边界未跑；Batch 文档、账本、commit、push、部署交付物也不在本批（由主窗/后续窗口统一收口）。

---

## 5. 后续最小下一步（建议）

**最小可落地的一步（S2 第一刀，另开批/另派窗）**：只把 `hud.ts` 顶栏的「现金 / 评价 / 今日客流 / 常客 / 喜好 / 员工 / 段位 / 当月营收·参考线」改为从 `classicWorkbench(state).topbar` 与 `left.monthReport` 取值，**DOM 结构、class、id、CSS 一字不改**；同一批加一条探针断言「VM 值与 DOM 文本一致」，并跑 `mb102_probe.py` 原 15/15 与四种子 `probe:standin` 逐位不变。顶栏过了再按区复制到灶前 / 候餐 / 浇头。

**S2 之前建议先补 S0**：一页只读基线（Tab 序、焦点可见、aria 名、44px 热区、无溢出）+ 复跑命令，成本低且是后面 canvas 试点能否「不回退 a11y」的唯一尺子。

**需要拍板的问题**（不在本批擅动）：

- ① S3 试点选 `evening 晚报` 还是 `library 牌库`？（我建议 `library`，交互少、数据面窄；`workbench` 留到 S4）
- ② 是否接受「先只换数据源、视觉一行不动」的 S2，再谈画布？—— 这是唯一能把 15/15 探针与四种子作为硬门、又不会一次重写掉 DOM a11y 的路径。
- ③ 「阿莫说 / 照常营业 / 稳牌·不赌」这三句 V6 视觉文案：是作为纯装饰层（无 state 来源、S3 再定），还是要产品先定义真实数据来源（如 `alignMarks` / 提示系统）？

---

## 6. 复现命令

```powershell
cd D:\项目\REA\REA\重构\老友粉店\game
npx tsc --noEmit
npx vitest run tools/mb104-workbench.test.ts --no-file-parallelism
```

本批没有改动 `hud.ts` / `classic-v5.css` / `index.html` / `sim/` / 其他窗口文件；没有 build / commit / deploy。
