# fork53 · MB51′ 任务书（上线前必补 · 价格弹性为零：拆钱包地板）

> 派给：副窗3（老友粉模拟器-副窗3，原生别名派活时现查）
> 工作树：`D:\项目\REA\REA\重构\老友粉店\.agents\worktrees\fork53`（旧树已回收勿引用；从 `origin/main` 新建 `batch/mb51-price-elastic`，基线 `4847f89b`）
> 端口：dev **4251**、preview **4247**；收工不留端口
> 状态：**可开工**（2026-12-15 主窗发放）
> 并行：副窗1（fork51）改 `ui/hud.ts` / `ui/hud.css` / `main.ts`；副窗2（fork52）改 `vite.config.ts` 与 `main.ts` 拆包。**`sim/customer.ts` 等 sim 文件归你；`ui/**`、`vite.config.ts` 不许碰。**
> **替身资源归你独占**：本批唯一要跑 `npm run -s probe:standin` 的窗（在 `game/` 目录下跑；跑前若发现别的窗在跑替身，等它结束或报主窗）。

---

## 一、唯一目标：P1150 价格弹性为零（S1，已复核成立）

事实（MB35′ 前的试玩 A/B，可复跑）：定价 ¥15,158 基准，**涨价 +¥1 ⇒ 营收 +9.6%、+¥2 ⇒ +19.0%，且总流失率 70.4%→66.3%（不升反降）**。

根因（我亲读代码确认）：
- `game/src/sim/customer.ts:516-525`：`const walletRaw = arch.budget * …; const wallet = walletFloor(state, walletRaw); const dish = pickDish(state, wallet, dishRoll); if (!dish) { flow.lostPrice += 1; … }`
- `game/src/sim/customer.ts:449-451` `walletFloor(state, raw) = Math.max(raw, cheapestPrice(state))` ⇒ **`wallet` 恒 ≥ 最便宜那款 ⇒ `pickDish` 恒成功 ⇒ `lostPrice` 是死代码** ⇒ 涨价不掉客。

要做（走 A 案：拆地板，让价格弹性成立）：
1. 让「钱包 < 最便宜款」的客人真的掉头走（`lostPrice` 路径活起来）。最小改法：`walletFloor` 返回 `raw`（或把你选的口径写清），并核对 `pickDish`（`game/src/sim/menu.ts:254`）的语义与 `flow.lastLostReason` 文案仍是真话。
2. **随机流不许错位**：`arriveOne` 前 4 个 `nextFloat`（regular / arch / tier / dish）固定消耗，`pickDish` 里对 `roll` 的使用次数不许变（`mb12` 那批把随机流与经营结果解耦的注释在 `customer.ts:471-481`，别破坏它）。
3. 价格要**有代价**：涨价后要么流失上升、要么碗数下降，不能纯赚。至少给出：同店同状态（可用构造态或替身）下 定价 9 / 10 / 11 / 12 / 15 五档的 碗数、流失率、月营收表，写进文档与证据。
4. 这是**经济改动**：四种子**会变** —— 必须报**新四种子**（营收 / 期末现金 / 日均碗数 / 流失率，四个种子逐位）+ **逐月归因**（哪个种子、哪个月、哪一步决策分岔；`seeds` 出什么就写什么，不许只写「复利放大」）。
5. 基线写死处**归主窗改**，你别动：`tools/gate/mb36_probe.py:69` `SEEDS_BASELINE`、`mb37_probe.py:58`、`mb38_probe.py:66`、`mb35c_probe.py` 的期望（这些是本批收口时主窗按新读数换）。

判据（新探针 `tools/gate/mb51_probe.py`，接 `probe_watchdog.arm("mb51")`，**不需要浏览器的话**可只读 `--run-standin` 模式；若用浏览器则 preview 4247）：
- `a_price_elasticity`：涨价有代价 —— 给出 +¥0 / +¥1 / +¥2（或五档价）的 碗数 / 流失率 / 月营收，断言「涨价后 碗数或客流下降 ≥ 某个可量测阈值」或「流失率上升」（阈值写进探针并注明是实测标定值）；
- `b_mutate_red`：把地板加回去（只改源码重跑）⇒ `a` 必红，贴红样原文；
- `c_rng_stream`：单测钉「一次 arriveOne 消耗的 `nextFloat` 次数不变」（或等价计数器），保证随机流没错位；
- `d_lost_price_alive`：构造态（钱包 < 最便宜价）下 `flow.lostPrice` 从 0 → 1、`lastLostReason` 含「看价牌走了」，且 菜单里最便宜款 ¥9 时，¥9 定价流失 0、¥12 定价流失 >0；
- `e_seeds_changed`：新四种子 ≠ 旧四种子（旧值 124 013 / 153 095 / 152 470 / 112 108，现金 605 758 / 477 551 / 561 822 / 454 827），并贴新旧对照；
- `f_tree`：`LAOYOU_EXPECT_BRANCH` 可注入（不写死分支）。
证据落 `game/data/evidence/mb51-2026-12-15/`（含 standin 四行新读数与五档价表）。

## 二、硬边界

- 只许写：`game/src/sim/customer.ts`（及如必需 `sim/menu.ts` 的 `cheapestPrice`/`pickDish`、`sim/calibration.test.ts` 里关于 `walletFloor` 的三条断言（`:54/:60/:69`）——改/删都要在回执写明理由）、可新建 `game/src/sim/price-elastic*.ts`、`game/tools/mb51.test.ts`、`tools/gate/mb51_probe.py`、`docs/批MB51-价格弹性-2026-12-15.md`、`game/data/evidence/mb51-2026-12-15/`。
- **不许碰**：`game/src/ui/**`、`game/src/render/**`、`game/src/main.ts`、`game/vite.config.ts`、`game/src/sim/standin.probe.ts` 的决策策略（除非它因为地板消失而崩 —— 那要回执说明并最小改）、`tools/gate/mb36_probe.py` / `mb37_probe.py` / `mb38_probe.py` / `mb35c_probe.py` 的基线常量、`docs/ACCEPTANCE.md`、`.junshi/ledger.md`、`runs/**`。
- 不跑 `eye_gate` / `ai_gate` / `playthrough_gate`；不 commit / push / deploy；不 `session_create`。
- 老探针会覆写别批证据：跑完 `git checkout -- game/data/evidence`（只保留 `mb51-2026-12-15/` 与 `framediff` 不动）。
- 新缺口号：**P1185–P1189**（超了回执说明）。

## 三、回执五段（缺段打回）

1. 这批做了什么（文件 + 行号）
2. 一句话是什么
3. 数字怎么动（新旧四种子逐位对照 + 五档价表 + 归因哪一步分岔）
4. 探针多少（逐项 + 消融红样原文 + standin 四行原文）
5. 还剩什么 + 下一步建议 + **一条我不放心的读数**

开工先自检：`pwd; git worktree list; git status -sb; git log --oneline -3`，回报三行。
回信：原生 `session_send` / `session_reply` 回主窗（派活时现查别名）。
