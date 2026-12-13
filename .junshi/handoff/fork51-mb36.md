# 任务书 · MB36′（像素收尾与夹顶层级：P1058 / P1059 / P1060 / P1061 / P1062）

> 派给：副窗1（W1）· 工作树 `.agents\worktrees\fork51` · 分支 `batch/mb36-pixelclose` · dev 端口 **4247**
> **状态：锁定 DO NOT START** —— 解锁条件：① 你的 MB34b（建树指纹）已合并；② 副窗2 的 **MB35b 已合并**（本批要动 `hud.css`，与 MB35b 撞面）。
> 解锁时主窗会另发一条消息，并把本文件里的基线换成当时的四种子。

---

## 一、五件（一条一批，别混）

| 缺口 | 真身 | 判据 | 说明 |
|---|---|---|---|
| **P1058** | 可点与纯展示长得一样（`.pill`） | 触摸设备上可点项有 `:active` 位移 1 px 或底差，纯展示项**没有**；判据要能量到「有位移」与「没位移」两组 | 副窗1 推荐 B 档，已采纳 |
| **P1059** | 48 档图标没有使用点（`icon(name,"lg")` 全仓 0 处） | 至少**一处**真渲染 48，且尺寸判据不再虚（量 `getBoundingClientRect` = 48） | 竖屏一格约 96 px，48 + 文字必挤 ⇒ 选横屏或弹窗头 |
| **P1060** | 味道越顶 8 分漏进经济（`scoreOf({taste:130})` 门店分 = 100 但 `priceTolerance(130)` 仍 1.25、`spawnChanceAt` 逐位同味 100） | 按**决策卡 D 档**（`.junshi/decision-cards/2026-12-13-P1060-夹顶层级.md`）：在 `scoreOf`/门店分、`priceTolerance`、`tasteFactor` **三个出口函数里各夹一次** `Math.min(…, 100)`；判据 ①`scoreOf({taste:130})` = 100 ②`priceTolerance(130) === priceTolerance(100) === 1.25` ③味 108 与 100 两态 `spawnChanceAt` 逐位相等 ④`total` 仍能到 108（**夹的是出口，不是总分**） | **四种子必须逐位不变**（替身味道最高 78，摸不到 100 以上 ⇒ 不许变；一变就是夹错层） |
| **P1061** | 四个画布色该不该进界面 token | 每个色给「进 / 不进」结论 + 替代 token 名，写进 `docs/` 一小节 | 一次性口径事，别拖 |
| **P1062** | `sourSauce` 画布死色 | 全仓 0 引用后删除，或注释留证「为什么留」 | 同上 |

---

## 二、不做

- 不动三拍（`data/beat.ts` / `sim/beat*`）—— MB35b/MB35c 的地盘。
- 不动替身策略与 `beatStats` 口径（P1063/P1065/P1068 在 MB35c）。
- 不动 `vite.config.ts` / `__laoyou.build`（你 MB34b 刚做完，本批只**用**它：探针启动 `assert_tree`）。
- 不 commit/push/eye/ai/playthrough/framediff/deploy。

---

## 三、验收

1. 新探针 `tools/gate/mb36_probe.py` ≥7 项全 true，含 `a_press_shift`（两组对照）/`b_icon48`（量到 48）/`c_taste_clamp`（四条判据逐条）/`d_total_still_108`/`e_seeds_unchanged`（读 `probe:standin` 输出对基线，逐位）/`f_tree_assert`（用 MB34b 的 `probe_tree.assert_tree`）/`g_discriminative`（把夹顶删掉 ⇒ 必红）。
2. 三绿；四种子**逐位不变**（基线以解锁时主窗给的为准）。
3. `debug_exit_gate` / `copy_gate` / `audit_pixel` 仍 ok。

---

## 四、回执五段 + 「我不放心哪条读数」

另附 `git status -sb`、`assert_tree` 的实测输出（证明这次量的是 fork51，不是 main 树）、`netstat ':4247'` 并集。
