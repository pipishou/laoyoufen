# 批 MB68′ 任务书（fork53）· P1283：打烊单脚在 430/768 宽真掉行（两行网格只到 ≤420）

> 派活方：主窗｜日期：2026-12-18｜来源：MB67′ 回执自报新缺口（`docs/批MB67-打烊单脚一行-2026-12-18.md` §新缺口 P1283）：
> 「打烊单脚 >420 宽度真掉行——430×932：cash/slots 同行、quiet 与 next 不同行、掉到块下，overlapSB −15.7、脚高 105.2；768×1024 同型 −16.2。成因：两行网格只在 ≤420 生效，>420 旧 flex 四件排不下。」

## 〇 工作树与分支

- 工作树：`D:\项目\REA\REA\重构\老友粉店\.agents\worktrees\fork53`（旧树已回收勿引用）
- 起手：`git checkout -B batch/mb68-dayfoot-wide main`（main = **1b9d6aeb**，已含 MB67′）
- 端口：dev **4253** / preview **4254**（`--strictPort`，用完自停）
- 只许写：`game/src/ui/hud.css`（`@media (max-width:420px)` 那段 dayfoot 网格及其邻近）、`game/src/ui/hud.ts`（仅 dayfoot 段落）、`tools/gate/ios_probe.py`（若判据需随几何调）、`tools/gate/mb68_probe.py`（新）、`game/tools/mb68.test.ts`、`docs/批MB68-打烊单脚宽屏-2026-12-18.md`、`game/data/evidence/mb68-2026-12-18/`
- 不许写：`game/src/sim/**`、`main.ts`、别的工作树、ACCEPTANCE、ledger、runs/**、别的批探针
- 四种子逐位不变 **69 889 / 81 324 / 85 613 / 83 044**
- 新缺口号从 **P1288** 起，最多 **P1292**

## 一 要做什么

1. **先量清楚**：320/375/390/393/430/480/540/600/667×375/768/820/1024/1440 各宽度下 `.dayfoot` 的四件（`.dcash/.dslots/[data-day-next]/.dayquiet` 或 quiet 实际 class 名）+ `.dhint` 的 rect、`display`、`grid-template-*`、是否掉行、脚高。查清 421–767 与 768–1024 两段各是什么形态。
2. **定改法**（推荐，顺序）：
   - 首选：把两行网格（MB52′ 在 ≤420 的那套）的启用范围扩到「实际排不下的宽度」——按实测确定上限（例如 `max-width: 767px` 或 `max-width: 900px`），**不要动 >上限 的桌面单行形态**；
   - 其次：改基样式让它在任何宽度都不掉行（必须证明 1440×900 样子没变差，若变了要说明）。
   - 不要用 `flex-wrap` 凑合（那正是掉行的样子），也不要给按钮加 `overflow`。
3. **判据重立**：`ios_probe` 的 `dayfoot_one_line` 现在判 `noWrap` — 修完后 320/375/390/393/430/480/667×375/768 **全绿**；若改判据，写清理由与判别力（注入 `display:flex;flex-direction:column` 或改窄必红）。
4. **多视口**：`ios_probe` 现有多视口那组改前 50/52 → 改后 **52/52**（或条数不变全绿）。
5. **回归**：`iphone_flow` 30/30 · `h5_probe` 32 PASS · `mobile_probe` 47/47 · `mb28c` 的 `c_no_regress` · `mb52` 18/18 · `mb54/55/65` 不退化；若 `framediff` 基准受影响才重存（写明哪帧变了、旧基准备份）。
6. 新 `tools/gate/mb68_probe.py` 要有 `--mutate` 消融（如把 grid 改回 flex 必红）与红样落盘。

## 二 交付判据

a. 13 个宽度全量读数表（改前/改后），掉行数 0
b. `ios_probe` 默认 393 与多视口全绿（条数不减少）
c. 消融红样成立
d. 回归 listed above
e. tsc 0 · vitest 全量 · build
f. 四种子逐位不变（按任务书不跑替身时以「sim 未改」口径）

## 三 交付物

- 代码/判据改动 + 单测 + 探针 + 红样 + `docs/批MB68-打烊单脚宽屏-2026-12-18.md`
- 分支 commit（别 push main）、自停端口、回执五段式 + commit sha + 树是否干净

## 四 别做的事

不改 sim、不改 ACCEPTANCE/ledger、别跨窗、别自建窗、不删判据变绿。
