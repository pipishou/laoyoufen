# 任务书 · MB35c（三态计数 P1068 + 替身对三拍的反应 P1063 / P1065）

> 派给：副窗2（W2）· 工作树 `.agents\worktrees\fork52` · 分支 `batch/mb35c-beatstat` · dev 端口 **4252**
> **状态：锁定 DO NOT START** —— 解锁条件：**MB35b 已合并**（同批文件 `data/beat.ts` / `sim/beat*` / `mb35_probe`，撞面）。

---

## 一、两件

### P1068 三态计数（先把名字与格子修对，再谈策略）

- 计数从 good / miss 两格改为**三态** `good / pass / flunk`：`flunk` = 有一拍落到 0 档（欠火候或炒焦/滚过），名副其实。
- 档位改**联合类型** `type BeatVerdict = "good" | "pass" | "flunk"`，`beatGrade()` 返回它，计数写 `Record<BeatVerdict, number>` ⇒ **新开一格忘了计 / 同一档算两次在 `tsc` 阶段就红**。
- **判据**：①三数之和 == 总批数（现在 30）；②三数分别等于算出来的分档（good 7 / pass 8 / flunk 15，**换了名字的同一组数**）；③加一格不写计数 ⇒ `tsc` 报错（用坏样本证明一次）。
- **开工必读**：`tools/gate/mb35_probe.py` 的 `h_standin_uses_it` 现断言 `good=7 / miss=15` —— 三态落地时**同一提交内**改成「三数之和 == 30 且三数分别等值」，**不许先改代码再看门**。

### P1063 / P1065 替身对三拍的反应

- 现状（已实测）：三拍在替身手里是**常数偏移**（逐月恒定 汤 −2 / 面 +2），种子 3 三十六个月**零档位分岔**，且 `day%4` 有一拍掉档（15/30）。
- 要做：替身**按边际收益选手艺**（至少一次「因味/手艺换档而改决策」）；并把 `day%4` 那处抖定住（要么说明它是有意的节奏，要么改成确定性选择）。
- **判据**：①36 个月里至少一次「因味/手艺换档而改决策」（要在归因里指出具体哪个月、哪条决策变了）；②四种子差异**不再能被常数解释**；③+¥58,355 要么消失、要么有可复现的分岔链（逐月）。**这条允许四种子变，且必须变。**

---

## 一·五、开工前必须先修的语义（W2 读代码发现，主窗已复核实锤）

`game/src/sim/beat.ts:235` 是 `export function beatOf(state) { return state.beat ?? null; }` —— **没有 `atDay` 判断**；
而 `game/src/sim/equipment.ts:97` 是 `const beat = beatOf(state) ? beatMinutesPerBowl() : 0;`
⇒ **昨天做过的那一锅，今天照样收灶位分钟**。人玩的时候「第 3 天做过、第 4 天没做」是常见态，账却按做过算。
替身现在从不下锅（`beat === null`），所以**四种子没被这坑碰到**；一旦替身开始「跳过着做」，跳过的那天会被白扣，等于白跳。

**本批必须先落这两件（同一提交内）**：

```ts
export function beatOf(state: GameState): BeatResult | null {
  const b = state.beat ?? null;
  return b && b.atDay === state.day ? b : null;   // 「今天这一锅」才算做过
}
```

1. **判据只留一个（W2 核实后定的口径，推翻主窗原先写的「改两条旧断言」）**：`beatOf()` 全仓只有 **1 个调用点**（`game/src/sim/equipment.ts:97`），所以**不存在**「昨天的锅今天仍算做过」这类旧断言可改（`mb35b.test.ts:197` 传字面量、`:146` 断言新档为 `undefined`、`mb35.test.ts:155/226/230` 分别测 null/脏数据/未来天数，都不碰 gating）。
   但要**收敛「今天做过没有」到一个判据**：把下面 6 条绕过 `beatOf` 直接读 `state.beat` 的路全部改成读 `beatOf(state)`（各一行），否则会出现「耗时说没做、界面说做过」的自相矛盾：
   - `game/src/ui/panels/beat.ts:172` `beatVerdictText(s.beat)`（第 4 天没做还显示「这一锅（第 3 天）」）
   - `game/src/ui/panels/beat.ts:93` 调试签名 `s.beat.blanch…@${s.beat.atDay}`
   - `game/src/main.ts:375` `hud.showToast(beatVerdictText(state.beat))`（重进游戏弹昨天那锅）
   - `game/src/sim/dish.ts:76` `beat: state.beat ?? null` → `scoreRecipe()`
   - `game/src/sim/state.ts:1340` / `:1353` `beat: state.beat ?? null`（bestTaste 两处）
   - `game/src/sim/beat.ts:241` `beatPenalty()` = `beatDeltas(state.beat ?? null)`（`score.ts` 的唯一入口，是上面两条的根）
   **`state.beat` 本身保留「最近一锅」的历史语义**，给日结单与存档用（日结单说的是「今天做的这锅」，读 `beatOf` 即可）。
2. **新增两条断言（不是改两条）**：①`atDay === state.day` ⇒ `beatOf(state)!.atDay === state.day`；②`atDay !== state.day` ⇒ `beatOf(state) === null` 且 `stageMinutes(state).beat === 0`、`total` 比「今天做过」少 `beatMinutesPerBowl()`。
3. **「跳过」要可数**：替身输出**同一行**末尾加 `beatSkip 0 次`（不新开行，免得下游解析改两处），否则「替身到底跳了多少天」只能靠猜 —— 这张表也是 P1063/P1065 归因要用的。
4. 新缺口 **P1077**（本批修，记进批文档与账本）：`beatOf` 不看 `atDay` ⇒ 跨天白扣灶位分钟 + 6 处界面/评分各读各的。判据 = 「昨天做过、今天没做」时三拍那格为 0、`beatOf` 返回 `null`、界面与日结单都显示「还没做」。

---

## 一·六、主窗拍板四条（W2 开工前追问，2026-12-13 23:39）

1. **第 7 条绕过点（`:94`）并进清单**：`game/src/ui/panels/beat.ts:90-96` 的 `beatPaneKey()` 三段都算重画键，不是调试签名：
   `:93` `const b = s.beat ? …@${s.beat.atDay} : "none"` → 改读 `beatOf(state)`；`:94` `const st = s.beatStats ? `${good}/${miss}` : "-"` → **必须与三态计数同一提交**改成 `.good/.pass/.flunk`（否则计数涨了面板不重画 = 「键漏字段」第 14 次）；`:95` `return `${hand}|${b}|${st}|${s.day}`` 保持顺序，**`|${s.day}` 兜住「昨天→今天」的重画**，不许把判空挪到它前面。
2. **「总批数」= 探针自己的循环 30**（`tools/gate/mb35_probe.py:113` `for d=1..30`，内部直调 `standinBeatPlan(d)`，与替身真跑无关）。判据写死 **三数之和 == 30**；**不许**改成「等于替身下锅天数」（今后会随 `beatSkip` 变化，一改就红）。
3. **P1063 走 A 档（主窗拍）**：`standinBeatPlan` 的 `day%4` 保留为「手法的确定性轮换」（四种手：全到位 / 全及格 / 煸欠 / 煸过+炒焦）⇒ **good 7 / pass 8 / flunk 15 保住**，P1068 的可对账数不变；P1063 要的「四种子差异不再能被常数解释」**靠「做不做」制造分岔**（边际收益决定跳过）。B 档（手法按边际收益选、7/8/15 作废）不采用；若实测发现「跳过」造不出分岔，回主窗再议，**不许自行改判据**。
4. **`h_standin_uses_it` 同一提交内跟改**：`tools/gate/mb35_probe.py` 现断言 `good>0 and miss>0`，三态后 `miss` 键不存在（`stats.get("miss",0)` 恒 0 会红）⇒ 改成 `good>0 and pass>0 and flunk>0` 且三数和 == 30。

---

## 二、不做

- 不动界面（`hud.css`/`hud.responsive.css`）—— MB35b 的地盘；本批只改 sim/data + 探针 + 单测。
- 不动 P1060 夹顶（MB36′）、不动像素（MB36′）。
- 不 commit/push/eye/ai/playthrough/framediff/deploy。

---

## 三、验收

1. `game/tools/mb35c.test.ts` 覆盖：三态和的恒等式、`Record<BeatVerdict,…>` 穷举、替身决策点。
2. `tools/gate/mb35c_probe.py` ≥5 项全 true，含 `a_three_sums_30` / `b_names_match_semantics` / `c_tsc_catches_missing_branch`（坏样本红一次）/ `d_standin_varies`（36 个月至少一次因味改决策）/ `e_attribution_chain`（+58,355 或消失或有链）。
3. 三绿；四种子**必变**且逐月能归因（证不了的写「证不了」）。
4. `assert_tree` 证明量的是 fork52。

---

## 四、回执五段 + 「我不放心哪条读数」
