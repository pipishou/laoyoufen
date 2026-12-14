# 任务书 · MB38′（P1098 账外显形）· 副窗1

> 状态：**可开工**（主窗 2026-12-14 11:46 解锁）
> 树：`D:\项目\REA\REA\重构\老友粉店\.agents\worktrees\fork51` · 分支 `batch/mb38-offbook`（从 `origin/main` = `2cb3c056` 切）
> dev：**4247**（`npx vite --port 4247 --strictPort`）；preview 需要时用 **4243**
> 上一批（AI 玩家实测）已合并并上线，基线见下。

## 一、这批要解决的一句话

玩家看到的「营业额」有两个口径：**日结单**含零售与打包净，**月报营收**只含堂食与分店 —— 差 ¥120/日（¥3,600/月），而 `game/src/sim/offbook.ts` 的 `noteOffBook()` 早已把差额按来源记下来了，**只是没显示**。这批把差额显示出来，**一个写入点都不动**。

## 二、范围（只许改这些）

| 文件 | 改什么 |
| --- | --- |
| `game/src/ui/panels/ledger.ts` | 月报「营收」下方加五行明细 + 一行合计：零售净 / 打包净 / 比赛奖金 / 事件收入 / 回礼（含年礼） |
| `game/src/ui/hud.ts`（仅打烊单区） | 「营业额」旁注「（含零售 ¥X）」；`X` 只读 `MonthRecord.retailRevenue` 或当日 `DayRecord` 零售净，不许自己算 |
| `game/tools/` | 新建 `mb38.test.ts`（纯函数级：五行 === 各来源、合计 === 堂食 + 五行的月内加总） |
| `tools/gate/` | 新建 `mb38_probe.py`（真界面读 DOM 文本） |

**新缺口从 P1105 起**（P1091–P1104 已被上批占用）。

## 三、硬边界（违反即打回）

1. **`game/src/sim/**` 一个字节都不许动**（`offbook.ts` 是上批刚落的，只读它）。动了就说明你在改经济。
2. **四种子必须逐位不变**：`124 013 / 153 095 / 152 470 / 112 108`（现金 `605 243 / 477 331 / 561 599 / 454 427`）。变了当场停，写清变在哪一格。
3. 不动 `data/beat.ts` / `sim/beat*`（副窗2 地盘）、不动 `render/**`、不动存档结构（`SAVE_VERSION` 不许升）。
4. 不 commit / push / build / eye / ai / playthrough / framediff / deploy；`game/.tmp_*` 交付前删净。
5. 探针第一件事 `assert_tree`，**不许写死分支名**（MB34c 范式：env > 本树 git > 兜底）；另用 `LAOYOU_EXPECT_BRANCH=batch/not-this-one` 跑一次，红在 `z_tree_assert` 才算判别力成立。
6. 探针接 `probe_watchdog.arm("mb38")`（默认 420 s，超时打栈 `exit 97`）。

## 四、判据（全 true 才算过）

| 号 | 判据 | 怎么量 |
| --- | --- | --- |
| M1 | 月报出现五行 + 一行合计，标签是人话（不是 `retailRevenue` 这种字段名） | DOM 文本正则 + 否定词表 |
| M2 | 合计 == 堂食 + 五行（同一 `MonthRecord` 内逐月成立） | 单测：造 3 个月，逐月比 |
| M3 | 打烊单「营业额」旁注存在且 `¥X` == 当日零售净 | 单测 + 探针各一处 |
| M4 | **四种子逐位不变** | `npm run -s probe:standin` |
| M5 | 空值/老档（无 `offbook` 字段）不崩、显示「—」而不是 `NaN` | 单测：删字段后读回 |
| M6 | 探针全绿（含 `z_tree_assert` 判别力） | `mb38_probe.py` |
| M7 | tsc 0 · 全量 vitest 不并跑 · 测试数只增不减（现 2008） | 三绿 |

## 五、交付物

1. 代码 + `mb38.test.ts`（≥6 条，含 M2/M5 的红样说明）
2. `tools/gate/mb38_probe.py`（≥8 项）+ 截图落 `game/data/evidence/mb38-2026-12-14/`
3. 回执五段（做了什么 / 一句话是什么 / 数字怎么动 / 探针多少 / 还剩什么 + 下一步），**必写一条「我自己不放心哪条读数」**
4. 贴 `git status -sb`

## 六、这批的坑（先看再动手）

- 面板按页签缓存 HTML ⇒ 注入状态后要切页签逼重画（上批 P1-D05 就是这么复现的）。
- 改 TS 不重启 dev 像没改；**抓源文件读到新内容不能当「服务已新」的证据**。
- PowerShell 改文件会加 BOM；编辑一律用 `edit`/`write` 工具。
- 两个窗同时跑 `probe:standin` 会互相拖慢：跑之前先看有没有别人在跑（副窗2 可能同时在跑 MB35c 二批）。
