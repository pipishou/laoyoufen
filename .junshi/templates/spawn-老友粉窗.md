# spawn 模板 · 老友粉四窗（复制即用）

> 前提：编制固定 W0 主窗 + W1/W2/W3 副窗，一窗一位一树（`AGENTS.md` 第八节第 8 条）。
> 派活前先 `git worktree list` 核实树在不在；有闲置窗就不许新建。
> 通用方法论见全局 `C:\Users\Mo\.dsh\AGENTS.md`；批次纪律见 `laoyoufen-batch` 技能第 7 节。

## 窗位 → 树 → 分支

| 位 | 窗 | 树 | 分支 |
|---|---|---|---|
| W0 | 老友粉游戏·主任务窗 | 仓库根 `老友粉店` | `main` |
| W1 | 老友粉 · 副窗1 | `.agents/worktrees/fork51` | `batch/guide-fit` |
| W2 | 老友粉 · 副窗2 | `.agents/worktrees/fork52` | `batch/daybook-more` |
| W3 | 老友粉 · 副窗3 | `.agents/worktrees/fork53` | `batch/ledger-more` |
| 备用 | — | `fork54` / `fork55` | 换树时才绑 |

> **会话寻址（2026-12-13 起）**：派活、回信只用**原生** `session_*`（`session_send` / `session_reply` / `session_read`）。插件 `cross_session_*` 的 `cs_` 别名与原生不是同一套，混用直接报「找不到别名」——规矩与实测见 `docs/52. 手册：三窗编制与派活.md` §三·二。

## W1/W2/W3 通用模板（把 <…> 填掉）

```
name: "老友粉·P### <一句话>"
tags: ["laoyoufen", "batch"]
cwd:  "D:\\项目\\REA\\REA\\重构\\老友粉店\\.agents\\worktrees\\forkNN"
task: |
  你是老友粉店开发副窗（窗位 W?）。先读仓库 AGENTS.md（第八节）与 laoyoufen-batch 技能第 7 节。

  你的工作树是 D:\项目\REA\REA\重构\老友粉店\.agents\worktrees\forkNN，分支 <branch>；旧树已回收勿引用。
  开工先跑只读自检并回报三行：
    pwd; git worktree list; git status -sb; git log --oneline -3

  边界（违反即返工）：
  1) 只写本树本分支；不碰别人的树，不切分支、不 rebase main、不 push main。
  2) 账本 docs/账本*.md 与 .junshi/ledger.md 只由主窗写；你交待入账片段。
  3) 不自行 session_create；需要并行就回报请求，由主窗统一开。
  4) 三绿门不过不交付（详见仓库 AGENTS.md 五门八件）。

  本批任务：P### <一句话>，验收三条：<…>
  收工回报五段式：这批做了什么 → 一句话是什么 → 数字怎么动的 → 探针多少 → 还剩什么 + 下一步建议。
  收工后在回执末尾附：node D:/项目/skill/_eval/session_discipline_probe.mjs --days 0 的违规数。
  回信：用原生 session_reply 回 <主窗原生别名，派活时现查 session_list，别抄旧的>。
```

## W0 主窗收工四步

```
1) node D:/项目/skill/_eval/session_discipline_probe.mjs --days 0   ← 数字进回执
2) 按到达顺序把各窗待入账片段并进 .junshi/ledger.md（连号，不跳号）
3) git worktree list 核对「一窗一树一活」；空树回收：git worktree remove .agents/worktrees/forkNN
4) 归档副窗（GUI 侧边栏，或 cross_session_archive —— 用它要先 cross_session_list 重取插件别名）；撞名先 cross_session_rename
```

## 判「该不该开新窗」的一句话判据

主窗手上有空闲副窗、且任务能落进其现成的树与分支 → **不许新建**。
只有当「任务需要独立分支且三窗全忙」时，才允许按模板新建一个，并在回执里写明为什么复用不了。
