# 任务书 · W2 副窗 · 批 MB33′（P1033 月结可见 + 只结一次）

> **状态：锁定（DO NOT START）**。本文件由 W0 主窗预先落盘，等 **MB31′ 合并进 main** 之后才派活。
> 若你收到派活消息才发现本文件，**以派活消息里的「开工」二字为准**；没看到就只读不动手。
> 编号：第五十一批 **MB33′** ｜ 形态：存量演进 ｜ 阶段：③开发 → ④测试
> 技术方案（先读）：`.junshi/solution-P1033-月结可见与只结一次.md`

---

## 0 开工三件（先跑，再动手）

```powershell
cd D:\项目\REA\REA\重构\老友粉店\.agents\worktrees\fork52
pwd; git worktree list; git status -sb; git log --oneline -3
```

- 你的工作树是 **`.agents\worktrees\fork52`**，分支 **`batch/mb33-monthsave`**，dev 端口 **4249**，起点 `main@<MB31′ 合并后>`；旧树（batch/mb30-archivemig）已回收，勿引用。
- 树脏或 `pwd` 指不到就停下回报。只写本树；不碰 fork51/53/54/55、main、`.junshi/ledger.md`、`docs/ACCEPTANCE.md`。

## 1 这一批要什么（一句话）

**玩家把一个月玩完时，打烊单上要有一行告诉他人这个月结了什么；而且不管重载几次，这个月只结一次。**

## 2 范围（严格照技术方案 A 执行，别自己加东西）

| 面 | 文件 | 只做这些 |
| --- | --- | --- |
| 月结守卫 | `game/src/sim/ledger.ts` `closeMonth` 开头 | `if (state.lastSettledMonth === state.month) return;` 并在结算成功后 `state.lastSettledMonth = state.month` |
| 字段 | `game/src/sim/state.ts`（`GameState`） | 新增 `lastSettledMonth: number`，默认 `-1`；**老档读到缺失值必须是 `-1`** |
| 可见 | `state.ts` `recordDay` 或打烊单渲染处（取现成小字槽） | 加一行「本月结算：营收 ¥X · 支出 ¥Y · 净利 ¥Z」，数据**只读**刚推入的 `MonthRecord` |
| 单测 | `game/src/sim/*.test.ts` | 三条：正常月结、回档重放不重结、跨年同帧（月结行 + 年结单都在） |
| 探针 | **新建** `tools/gate/mb33_probe.py` | 全 true 才算过（第 30/60/90 天 + 回档 + 跨年） |

## 3 验收

| # | 判据 | 怎么算过 |
| --- | --- | --- |
| M1 | 第 30 天打烊单有「本月结算」一行，净利 = 现金变化 | 探针读文本 + 前后现金差相等 |
| M2 | 第 60 / 90 天同样成立 | 同上，跑到 60 / 90 |
| M3 | **回档不重结** | 第 30 天 `closing` 态存档 → 重载 → 现金与 `months.length` 都不变；`months` 里 `month` 号不重复 |
| M4 | 跨年第 12 月：月结行与年结单同时成立 | 跑到第 360 天 |
| M5 | **四种子逐位不变** | 121 817 / 157 120 / 152 490 / 119 529；现金 627 154 / 532 921 / 502 530 / 514 468 |
| M6 | 老档能跑 | 导入 MB31′ 导出的旧存档（无该字段）不报错，按 `-1` 处理 |

## 4 not_doing

- 不做月结弹窗、不改 HUD 屏幕栈、不加按钮（方案 B 已否）；
- 不改租/工资/分店/维护任何数值，不动 `data/`；
- 不与 MB32′ 抢升 `SAVE_VERSION`：**本批只加一个带默认值的字段，不升版本号**（版本号留给 MB32′ 一次升）；
- 不 `commit` / 不 `push` / 不 `build` / 不 `eye`/`ai`/`playthrough`/`framediff`/`deploy` / 不跑替身（M5 的替身由主窗合并后跑）；
- 不 `session_create`、不给自己派活。

## 5 回执（五段）

①这批做了什么 ②一句话是什么 ③数字怎么动（M1–M6 读数，四种子若没跑就写「未跑，主窗执行」）④探针多少 ⑤还剩什么+下一步，并**必须写一条「我自己不放心哪条读数」**。

回信：`session_reply` → 主窗原生别名（派活消息里给了，用前 `session_list` 现查）。
