# MB107′ · P1431 决策卡：灶台四料手操（A 保持原型 / B 只读讲解 / C 接入日循环）

> **一句话**：**推荐 A（保持原型不接、不造入口、P1431 继续挂开）**。B 是可以诚实做的只读小切片，但**不改变 P1431 状态**，不建议为关缺口而做；C 是真新玩法，需要完整一批（粗估 3–4 人日），动 `scoreRecipe` + 替身后**四种子必变**，没拍板前不做。
> **证据**：`runs/W0-mb107/p1431_probe.py` → **21/21 PASS，exit 0**（日志 `runs/W0-mb107/p1431_probe.log`；HEAD `19bf81b0`，工作树另有同批 P1432·S2 第二刀/资产清单在改，见 §6 备注）。
> **置信度**：高（"接不了"是结构性事实，已机检；"做不做 C"是产品取舍）。

---

## 1. 先看事实：当前没有可接的既有 sim 入口（探针逐项可复算）

| # | 事实 | 文件:行（写卡时定位） | 探针 |
|---|---|---|---|
| 1 | 一天只有四态 `"setup" \| "prep" \| "open" \| "closing"`，**没有灶台/下料阶段** | `game/src/sim/state.ts:529` | 05 |
| 2 | `GameState` 只有 `beat?: BeatResult`、`beatStats?`，**没有 `cook` / `cookStats`** | `game/src/sim/state.ts:839-846` | 04 |
| 3 | 四料原型 `cookManual.ts`（181 行、**零 import**）在 `game/src` **产品路径零引用**；全 game 只有自己 + `tools/mb104-cook.test.ts`（6 例）提到它 | `game/src/sim/cookManual.ts` | 01–03b、20 |
| 4 | HUD 四步工序只是 `flow.serveCooldown` 派生的**只读进度**：亮灭由 `progress` 算；手机竖屏 `data-cook-step` 点一下只 `showToast(note,"info")`，不写 state；`ui/**` 无一处写 `serveCooldown` | `game/src/ui/hud.ts:92`（`COOK_STAGES`）、`hud.ts:1417-1428`（`STEP_NOTES` + click→toast；探针定位点击块 L1423-1428）、`hud.ts:2550-2583`（`stoveVm`/`serveCooldown` 派生步骤）；只读 VM 在 `game/src/ui/classicWorkbench.ts:734`（`const cool = num(flow.serveCooldown, 0)`） | 06–09、14 |
| 5 | 唯一"长得像手操"的玩家动作是**三拍**（煸干/爆炒/汤温），不是四料：`BeatPhase = idle\|blanch\|stir\|boil\|done`；产品写口只在 `main.ts:581 Object.assign(state, settleBeat(state, run))`；`sim/beat.ts` 与 `data/beat.ts` 不含任何四料 id | `game/src/sim/beat.ts:35,184`；`game/src/main.ts:572-588`；`game/src/ui/panels/recipe.ts:92-101`（`data-beatfold`） | 10–11 |
| 6 | 四味主料（酸笋/豆豉/蒜米/辣椒酱）在产品代码里**只出现在成本表** `data/ingredients.ts:61-64` 与 `data/ramen-calc.ts`，加原型 `cookManual.ts`；顺序出自 `data/soupbase.ts:58`「热油先下酸笋、豆豉、蒜末与辣椒」 | `game/src/data/ingredients.ts:58-66`、`game/src/data/soupbase.ts:58` | 12–13 |
| 7 | 存档只清 `beat`/`beatStats`，**没有 `cleanCook` / `parsed.cook`** | `game/src/sim/save.ts:842-862` | 15 |
| 8 | V6 研究卡自己写明：**「所有按钮只是视觉，不接游戏逻辑」**；且是「不是已完成批次」的 D2 样板 | `docs/设计/统一视觉-2026-12-27/06-广西像素风-V6-研究卡.md:47,49,4` | 16 |
| 9 | gap-map §6 已判：**不是藏着没开入口，是入口背后的玩法逻辑不存在**；不造假按钮 | `runs/W0-mb103/gap-map.md:259-285`（§6 L259） | 17 |
| 10 | `docs/ACCEPTANCE.md` 与 `.junshi/ledger.md` 仍记 **P1431 仍开** | ACCEPTANCE 22 处、账本末 40 行 | 18–19 |

**结论**：现有日循环里没有任何可接线的四料动作/状态；`classicWorkbench` 灶前步骤也只是只读 VM（注释原话：V6 样张的「捞粉/加汤」等只是视觉壳）。**研究卡的 4 个方按钮搬进产品 = 点了没反应的假按钮 → 不可做。**

---

## 2. 决策地图（A / B / C）

| 选项 | 做什么 | 代价（粗估） | 结果：P1431 / 四种子 / 风险 |
|---|---|---|---|
| **A · 保持原型不接**（**推荐，当下**） | 维持现状：`cookManual.ts` 纯原型留库（6 测）；四料不进 UI、不进日循环、不进存档；V6 四按钮只留研究卡 | **0**（原型/单测/本卡已付；后续无） | P1431 **保持开**（状态透明，不是"已完成"）；四种子**逐位不变**；风险：样板间/研究卡的四个方按钮可能被误读为"欠一个入口"——需按 L49 原注只当视觉稿 |
| **B · 只读讲解/入口（不改数值）** | 只做一张**纯静态**「四料是什么」教学卡：在 classic 配方页签「三拍」折叠块旁加 `<details>` 文本（四味顺序 + 出处：酸笋→豆豉→蒜米→辣椒酱，`data/soupbase.ts:58`）。**无按钮、无步骤格、无写回**，不接 state/save/score/替身 | **0.3–0.5 人日**（1 处 UI 文本/折叠 + 1 CSS 微调 + 1 例单测 + 1 项探针 + 文档；无需改 sim） | **P1431 状态不变（仍开）**——缺的玩法本体仍在；四种子**逐位不变**（纯静态文案）；风险：① 看起来像可点步骤 → 必须做成纯文字说明、别用按钮/进度条样式；② classic 正被 P1432 迁往只读 VM/V6 画布，现在加 classic DOM 卡片，S3–S5 迁完可能返工；③ 手机竖屏已有 toast 讲解（`hud.ts:1417-1428`），B 的增量价值有限 |
| **C · 真新玩法接进 classic 日循环** | 按 §3 做一整个批次：sim 状态 + 存档清洗 + 数值耦合 + 替身策略 + UI 入口 + 探针/文档/门 + 数值校准 | **3–4 人日（一个完整批次）**：sim/清洗 0.5–1；UI（classic 或 V6）0.5–1；替身+数值校准 0.5–1；探针/文档/五门/四种子重跑 0.5–1 | 只有 C 才能让 P1431 **真正关闭**（验收过才算）；**替身接 → 四种子必须变**（不变 = 新系统在替身里是死的）；风险：改 `scoreRecipe`/`equipment` 牵动大量现有测试与平衡；需新增数值表与校准；与三拍权重叠加需防过强；与 P1432 形态归属未定 |

---

## 3. C 要接进 classic 日循环，到底要做什么（最小可行版）

> 原则：最小 = **开门前（prep）一天一锅、四下一局定档、只走味道链**；不动时钟、不做逐碗、不动产能分钟（沿用 MB104 已核过的方向，这里补全"工作量/四种子/风险"口径）。

| 面 | 要做的事 | 落点（文件:行，均为现有代码） | 估算 |
|---|---|---|---|
| **state** | `GameState` 加可选 `cook?: CookRecord {atDay, grade, placed}`（+ 可选 `cookStats` 计数）；`CookRun` 只存内存（照 `BeatRun`），`settleCook` 是唯一写口、纯函数返回新对象、半锅（`phase!=="done"`）原样退回、不改入参——**原型已具备** | `game/src/sim/cookManual.ts:83-180`；`game/src/sim/state.ts:839-846` 旁 | — |
| **时机** | 推荐只在 `prep`（开门前，时钟不走：`tickMinute` 仅在 `open` 推进，`state.ts:1544-1553`）；**不新增 Phase**。若要在 `open` 营业中做，得从"steal-from-tick"或"暂停子流程"里二选一（更贵、破坏停表单一规约的风险高） | `state.ts:529,1544`；`state.ts:1496 openShop`（prep→open） | sim 合计 0.5–1 人日 |
| **存档清洗** | `save.ts` 引 `cleanCook`，照 beat：脏一格整格丢、删键不赋 `undefined`、不升 `SAVE_VERSION`；`cookOf(state)` 只认当天（照 `beatOf`） | `game/src/sim/save.ts:842-862`（beat 先例）；`cookManual.ts:141-180` | 含在上面 |
| **输入 / UI** | classic 配方页签照三拍折叠块加四料块：`<details data-cookfold>` + 四个料格按序；每下对一味走 `addMaterial`，满四味 `done` → 落 `settleCook`（照 `main.ts:572-588` 的 `beatStep`→`settleBeat` 写法与 `panels.ts` 的 `[data-beat-step]` 路由）。每格 44px 地板、键盘可达。**或者**等 P1432 迁完随 V6 画布做（避免 classic DOM 做两遍） | `ui/panels/recipe.ts:92-101,225-234`；`ui/panels/beat.ts`；`ui/panels.ts:435-441`；`main.ts:572-588` | 0.5–1 人日 |
| **数值耦合** | 新表 `cookDeltas(record) → {soup, charm}`（3 档 grade 0/1/2）；照 `beatDeltas` 在 `scoreRecipe` 并入：`soup = clamp100(soupRaw + ...)`、`charm = clamp100(charmRaw + ...)`；不直接加钱，只走 味道→满意度→口碑→客流→碗数 的既有链。**必须校准**避免与三拍叠加过重（建议：四料只做 ±小量，或与三拍分权/二选一）。**最小版不建议再动 `equipment.stageMinutes` 的产能分钟**（beat 先例 `equipment.ts:97` 每碗+1 分钟；再扣一轮要多一次校准） | `data/beat.ts:229-283`（表与判 worth 先例）；`sim/score.ts:268-269,299`；`sim/customer.ts` 满意度链；`sim/equipment.ts:97` | 数值校准 0.5–1 人日 |
| **替身** | 照 `standinBeatPlan(day)` + `beatWorthDoing` 判收益做不做，新增 `standinCookPlan(day)`（全对/错一次/错两次/跳过 4 种手轮换）；worth 时 `settleCook` | `sim/beat.ts:141-147`；`data/beat.ts:283`；`sim/standin.probe.ts:347-350` | 含在替身+校准 |
| **四种子** | **若替身接 → 必须变**：跑 `npm run -s probe:standin`（36 月 × 4 种子）出改前/改后对照（营收/日均碗/流失/现金），不变即失败（AGENTS 三）。若拍"只给玩家、替身不碰" → 必须逐位不变 + 文档声明"替身不模拟四料手操" + 加玩家侧探针（**替代方案，不推荐默认**）。**现行基线**（`game/data/standin-latest.json`，commit `e0d1947d`，2026-12-30T00:48Z）：月均营收 **69,889 / 81,324 / 85,613 / 83,044**；日均碗 **120.2 / 147.9 / 152.4 / 147.0**；总流失率 **73 / 66 / 65 / 66%**；期末现金 **128,937 / 119,205 / 161,907 / 110,839**；tasteMax 76/77/78/77 | `game/data/standin-latest.json` | 0.5–1 人日（含 calibration 轮次） |
| **验收/门** | 五门全过（tsc / vitest `--no-file-parallelism` 只增不减 / build / copy_gate / eye_gate / ai_gate）；新探针全 true（真界面点完四料 → `state.cook` 变、亮灭正确、无假按钮）；新文档 + ACCEPTANCE 三处 + 账本一行；如动 classic UI → 帧差重存基准；四种子对照表 | AGENTS 四；`game/tools/mb104-cook.test.ts` 现有 6 例可扩 | 0.5–1 人日 |
| **回滚/开关** | 可选给 `?cook=1` 或常量开关，默认关=现状；可选字段不迁存档，回滚只关开关或 revert 批 commit | 同 beat 先例 | — |

**C 的硬风险（要认）**：① 动 `scoreRecipe`（`sim/score.ts:268-269,299`）+ 替身 → **四种子必变**，要重跑与重校准（最贵的一段）；② 与三拍语义相近，玩家可能觉得重复（三拍=火候/工序，四料=下料顺序），要明确分工；③ classic 正在迁往 V6/只读 VM（P1432），形态归属没定就做 classic DOM 会返工；④ 若为了"让 P1431 关掉"而接一个没人用/只看不写的新玩法，就是假按钮的升级版——宁可 A。

---

## 4. 推荐与理由（明确）

- **现在推荐 A**：① 没有任何信号表明玩家需要/抱怨"灶台手操"（试玩未提为主诉）；② P1432 正在迁 classic → V6 只读 VM，形态未定，现在往 classic DOM 加 UI 可能做两遍；③ C 的代价不在写代码（原型已 6 测绿），而在改数值链与替身 → 四种子必变 → 要校准；④ B 不解决"无玩法入口"，只是讲解，现有手机 toast 已覆盖一部分。
- **什么时候转 C**（任一）：试玩反馈"营业时没事干 / 三拍太浅 / 灶台只是看"成为主要抱怨；或产品决定把"手操"作为 V6 卖点（那 P1432 一起拍）；或竞品/对标要求更强操作层。转 C 前先答 §5 五问。
- **什么时候做 B**：老板想先给玩家一点"四料是什么"的诚实交代、且接受 0.3–0.5 人日与随后可能随 P1432 重迁；**B 落地时文档/账本必须写「P1431 仍开，这不是玩法入口」**。

---

## 5. 需要拍板的点（按顺序答完才能转 C）

1. **词汇**：四料手操 = 四味主料顺序（**酸笋→豆豉→蒜米→辣椒酱**，出自 `data/soupbase.ts:58`）还是 V6 研究卡的四个方按钮（捞粉/加汤/下料/起锅，目前是纯视觉）？先定一套。
2. **时机**：只在 `prep` 开门前做（推荐，一天一次、不动时钟），还是 `open` 营业中也要能做（要先选 steal-from-tick / 暂停子流程）？
3. **替身**：替身接不接？接 → 四种子必变 + 重校准（推荐）；不碰 → 四种子逐位不变 + 文档声明"替身不模拟手操"。
4. **耦合**：复用 `scoreRecipe` 的 `soup`/`charm`（与三拍同路，需校准防叠加），还是另开维度（新表新数值，更贵）？推荐复用最小量。
5. **形态归属**：做在 classic 配方页签折叠块里，还是等 P1432（classic→V6 统一）之后随画布一起做？

---

## 6. 复算与备注

- 复算命令：`python -X utf8 runs/W0-mb107/p1431_probe.py`（只读；不启浏览器/不写存档；输出同写 `runs/W0-mb107/p1431_probe.log`）。本次跑出 **21/21 ALL_GREEN，exit 0**，HEAD `19bf81b0`。
- **动态备注**：取证时同批另一路正在做 **P1432·S2 第二刀**（未提交改 `game/src/ui/hud.ts` 等）：灶前四步在 HEAD 是直读 `s.flow.serveCooldown`，在该路改动后改读 `classicWorkbench(state).stove` 的只读 `stoveVm`（内部仍是 `num(flow.serveCooldown, 0)`）——**两种形态都只读、都不接受输入**；探针 #08 两种都认（本次跑出=经只读 VM）。因此本卡对 `hud.ts` 的行号引用会随该路改动漂移，**检索锚点请用符号名**（`COOK_STAGES` / `STEP_NOTES` / `data-cook-step` / `stoveVm` / `serveCooldown`）。
- 本卡与探针**未改任何产品代码、sim、存档**；P1431 **状态不变：仍开**（B 若被选也只是可选切片，不改变该状态）。
- 前序材料：`runs/W0-mb104/cook-decision.md`、`runs/W0-mb104/cook-feasibility.md`（MB104 首版 A/B/C 与可行性核查；本卡为其后的当前口径复验与更新）。
