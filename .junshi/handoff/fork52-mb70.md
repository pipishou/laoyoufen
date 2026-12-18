# 批 MB70′ 任务书（fork52）· 横屏两处真红：P1281 两行头漏了 844 宽横屏 + P1278 三拍展开把面板头顶出屏

> 派活方：主窗｜日期：2026-12-18｜来源：MB66′ 探针在 main 上量出（117 条里 4 红，全横屏）
> 依据：`docs/批MB66-手机探针三把尺-2026-12-18.md` 的 P1278 / P1281；`runs/mb66` 的读数

## 〇 工作树与分支

- 工作树：`D:\项目\REA\REA\重构\老友粉店\.agents\worktrees\fork52`（旧树已回收勿引用）
- 起手：`git checkout -B batch/mb70-landscape-head main`（main = **f9872cd8**，已含 MB65′/MB66′/MB67′/MB69′）
- 端口：dev **4251** / preview **4252**（`--strictPort`，用完自停）
- 只许写：`game/src/ui/panels.ts`（只 `[data-beat-open]` 那段）、`game/src/ui/hud.responsive.css`（只 `.modalhd/.mtabs` 相关）、`tools/gate/mb70_probe.py`、`tools/gate/mobile_probe.py`（如确需小修，**判据一条不许放宽**）、`game/tools/mb70.test.ts`、`docs/批MB70-横屏面板头-2026-12-18.md`、`game/data/evidence/mb70-2026-12-18/`
- 不许写：`game/src/sim/**`、`main.ts`、别的工作树、ACCEPTANCE、ledger、runs/**、别的批探针
- 四种子逐位不变 **69 889 / 81 324 / 85 613 / 83 044**；新缺口号从 **P1298** 起

## 一 两条红（MB66′ 读数，先自己复现）

### P1281 —— 两行头断点漏 844 宽横屏
- 现状：MB65′ 的 `.modalhd` 两行头写在 `@media (max-width: 767px)`（`hud.responsive.css`）；**844×390（iphone-13-land）** 宽 844 不命中 → 老病复发：`.mtitle` 14.4×192.4 竖排、`button«图鉴» × button.mclose«×» 44.0×43.8` 重叠、条 sl=2 sw=1017 cw=748。
- 做：把两行头在**矮视口横屏**也启用。注意：别直接把 `(max-height: 420px)` 拼进原来那个 `@media (max-width: 767px)` 块（那里面还混着 `.setup .sbtn/.arena .abtn` 等规则，拼进去会误伤矮桌面窗）——**另起一个 `@media (max-height: 420px)` 只放 `.modalhd/...` 那组规则**（或等效的 `(max-width:900px) and (max-height:480px)`，自己定并写理由）。
- 判据：844×390 下 `.mtitle` 宽 ≥100、高 ≤50、与所有页签无重叠、活动页签完整在条内；8 档设备 mobile_probe 全绿。

### P1278 —— 三拍展开用 scrollIntoView 把祖先滚走
- 现状：`panels.ts` 里 `[data-beat-open]` 那段（MB69 后约 `:361-369`）：`fold.scrollIntoView({ block: "start" })` + `first?.focus()`。740×360（galaxy-s8-land）上 `hd y 4→−97`、`box y 3→−98`、`#hud y 0→−102`；844×390 上 `body.scrollTop 0→150`、`#stage y 0→−150`、`box y=−198`。真鼠标点视口内 `[data-beat-open]` 同样复现（证据 `game/data/evidence/mb66-2026-12-18/diag-galaxy-s8-land-real.png`）。
- 做：照 `panels.ts:61-80` 的 `anchorScrollTop` 手法——**只设 `.modalbody`（或该折所在的滚动容器）的 `scrollTop`**，把 `fold` 顶到滚动容器顶（留 PAD，用 scale 换算，别用 scrollIntoView）；`focus` 用 `{ preventScroll: true }`（或 focus 完再设一次 scrollTop）。
- 判据：740×360 与 844×390 下点 `[data-beat-open]`：`.modalhd` 仍在视口内（`hd.y >= 0`）、`#hud`/`#stage` 的 y 不动、三拍块滚到可见；`scrollIntoView(` 在 `panels.ts` 里 0 处（剥注释后）；真鼠标点也成立。

## 二 交付判据

a. `mobile_probe` 全量 **117/117**（8 档；修前 113/117 重跑留红样）
b. `mb70_probe.py` 两条各自 before/after 读数 + `--mutate`（如把 media 断点改回只 max-width 767 必红；把 scrollIntoView 放回去必红）落红样
c. 回归：mb65 35/35 · mb69 29/29 · mb52 18/18 · mb54 21/21 · mb55 11/11 · mb62 18/18 · mb27b 19/19 · `framediff` 30/30（若 375 画面变才重存并写明）；`iphone_flow` 30/30；`h5_probe` 32 PASS
d. tsc 0 · vitest 全量 · build
e. 四种子逐位不变

## 三 交付物

- 代码 + 单测 + 探针 + 红样 + `docs/批MB70-横屏面板头-2026-12-18.md`（两条逐条：读数前/后 / 改法 / 判据 / 回归 / 新缺口）
- 分支 commit（别 push main）、自停端口、回执五段式 + commit sha + 树是否干净

## 四 别做的事

不改 sim、不改 ACCEPTANCE/ledger、不改 main.ts、不放宽任何判据、别跨窗、别自建窗。
