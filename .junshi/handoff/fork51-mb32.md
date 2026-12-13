# 任务书 · 副窗1（fork51）· 批 MB32′ · P1033 到期自动结算（最小版）

> 发件：W0 主窗 · 2026-12-13 · 对应 `docs/ACCEPTANCE.md` §六·一 P1033（外测前唯一剩下的硬阻断）
> 计划书：`runs/mb32/01-计划.md`（26 条，全 `[待跑]`，由你落盘，本任务书以它为准，不重写）

## 一、工作树与分支（先自检再动手）

```
pwd                                   # 应为 .agents\worktrees\fork51
git worktree list                     # fork51 → .agents\worktrees\fork51
git switch -c batch/mb32-settle main  # main 已含 MB31′ 合并（d1c54ad 之后），当前分支 batch/mb31-saveiol 已合并，可离开
git log --oneline -3                  # 应为 main 顶端（30d024b 或更新）
git status -sb                        # runs/ 保持未跟踪
```

- dev 端口：**4247**（已实测 free；`npx vite --port 4247 --strictPort`）。
- preview 端口：**4243**（自用，`npx vite preview --port 4243 --strictPort`；preview 只听 IPv6，URL 写 `http://localhost:4243/`）。
- 旧树已回收，勿引用 fork52/53/54/55。

## 二、范围（只做这些）

1. **`closeMonth` 回报净额**：函数改为返回本次结算的净变化（gift 收入 − 房租 − 分店成本 − 维护 + **年界 bonus**），界面一律取返回值，不许自算、不许四舍五入。
2. **绝对日锚**：`state.days.length`（或等价绝对日）作到期判据；结算判定处**不许出现裸 `state.day ===`**。
3. **标记字段**：存档加「已结到哪个绝对日」（`settledThroughDay` 或你定的名），`SAVE_VERSION 37 → 38`，带迁移分支。
4. **幂等闸**：结算函数入口判「标记 ≥ 目标日就 return」，不靠界面不多点。
5. **resume 兜底**：仅对「**有标记但落后**」的档生效；**无字段的老档走 E1：只落标记、不搬钱**。
6. **打烊单状态句**由标记判（「本月账已结 / 还没到结账日」），金额取 `closeMonth` 返回值；提示若弹窗，走「暂停时钟」那条路径。
7. 探针 `tools/gate/mb32_probe.py`：按 `runs/mb32/01-计划.md` 的 **A6 + B16 + C3 + E1**，C 组三条必须**真跑证明会红**（临时摘闸/换口径，跑完还原）。

## 三、口径裁定（已定，不再讨论）

| 项 | 裁定 | 理由 |
| --- | --- | --- |
| 「结算」指哪笔 | **只有 `closeMonth`** | §六·一 现象指向月结；invest 到期 / 设备维护 / 分店成本不并进来 |
| 「到点」定义 | **跨月边界的那次打烊序列内结** + resume 兜底 | 第 30 天关页面天没跳不算未结；兜底覆盖「关了又开」 |
| 老档（无标记） | **E1：只落标记、一分钱不动** | 白扣一次比晚结一次更容易炸；老档本来就逐月结过，只是没标记 |
| 年界金额 | **必含 `YEAR_BONUS[rating]`** | 否则第 12/24/36 月 B10/B16 假红 |
| 四种子 | **必变**，且逐格归因（`TMP-MB32-AB` 开关退回旧口径证明逐位回原） | 变了不解释等于没验 |
| 打烊单现金 | 结算后必须 `syncClosingCash()`，保证**顶栏 == 打烊单** | B01 同型坑 |

## 四、硬边界（越一条即返工）

- 不 commit、不 push、不 build、不跑 eye_gate / ai_gate / playthrough / framediff / deploy / 替身（这些是主窗合并后的活）。
- 不改 `game/src/**` 之外的仓库结构；不动 `tools/gate/` 里别人的探针（只新增 `mb32_probe.py`，需要改动老探针前先回报）。
- `TMP-MB32-AB` 开关**只许留在工作区、不进 commit**；回执里贴它的 diff，并给四条种子「改前 → 改后 → 开关退回 → 逐位回原」四列读数。
- 新缺口号段从 **P1049** 起（P1039–P1048 已占）。
- 不许自行 `session_create`；需要并行回报请求。

## 五、验收（主窗会亲跑，不自查）

tsc 0 · 全量 `vitest run --no-file-parallelism` · `mb32_probe` 26/26（含 C 组三条「必红」证据）· 四种子逐格归因 · `SAVE_VERSION 38` 老档首次加载现金不动 · 打烊单状态句与标记一致。

## 六、交付物

1. 代码 + 单测（`SAVE_VERSION 38` 与迁移分支要有测试；用例数只增不减）
2. `tools/gate/mb32_probe.py`（全 true + C 组必红证据落 `game/data/evidence/mb32-2026-12-13/`）
3. `docs/到期结算MB32′-2026-12-13.md`（开罗怎么做的 / 本作怎么做 / 判据 / 探针清单 / 四种子归因表 / 新缺口 / 复现命令）
4. 回执五段式（这批做了什么 / 一句话 / 数字怎么动 / 探针多少 / 还剩什么 + 下一步）
