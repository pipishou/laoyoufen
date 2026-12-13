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

1. 连带核两处旧语义断言：`game/tools/mb35b.test.ts` 里按 `state.beat ?? null` 断言的两条（`beatPenalty` 相关）要按新语义改，并在回执里写明「改了哪两条、为什么改」。
2. **「跳过」要可数**：替身输出那行加 `beatSkip`（跳了几次），否则「替身到底跳了多少天」只能靠猜 —— 这张表也是 P1063/P1065 归因要用的。
3. 新缺口 **P1077**（本批修，记进批文档与账本）：`beatOf` 不看 `atDay` ⇒ 跨天白扣灶位分钟。判据 = 「昨天做过、今天没做」时 `equipmentMinutes` 里三拍那一格为 0，且 `beatOf` 返回 `null`。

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
