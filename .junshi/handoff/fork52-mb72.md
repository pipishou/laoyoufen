# 批 MB72′ 任务书（fork52）· 宽屏档位量全：901–1023、大额文案、900 网格、横屏正文高、字号

> 派活方：主窗｜日期：2026-12-18｜来源：MB68′/MB69′/MB70′ 收口时开的缺口（P1288、P1289、P1290、P1291、P1293、P1294、P1299）。**只改界面样式与探针**，不改经济、不改 `game/src/sim/**`、不碰 `game/src/ui/hud.ts` / `panels.ts`（那是 fork53 的本批范围）。

## 〇 工作树与分支

- 工作树：`D:\项目\REA\REA\重构\老友粉店\.agents\worktrees\fork52`（旧树已回收勿引用）
- 起手：`git checkout -B batch/mb72-width-matrix main`（main = `30419b86`）
- 端口：dev **4251** / preview **4252**（`--strictPort`，用完自停）
- 只许写：`game/src/ui/hud.css`、`game/src/ui/hud.responsive.css`、`tools/gate/mb72_probe.py`、`game/tools/mb72.test.ts`、`docs/批MB72-宽屏档位-2026-12-18.md`、`game/data/evidence/mb72-2026-12-18/`、以及 framediff 基准文件（若需重存，提交信息写清「画面变了」）
- 不许写：`game/src/ui/hud.ts`、`game/src/ui/panels.ts`、`game/src/sim/**`、别的工作树、`docs/ACCEPTANCE.md`、`.junshi/ledger.md`、`runs/**`
- 新缺口号从 **P1308** 起，最多 **P1314**

## 一 要做的七条

1. **P1288 · 901–1023 宽未量**：MB68 把打烊单脚两行网格上限从 420 放到 900，但 900–1024 之间没实测。加 2 档（如 960×800、912×1368）量：打烊单脚（`.dayfoot`）不溢出、面板头 `.mtitle` 一行、页签可点。出问题就修（`hud.responsive.css`）。
2. **P1289 · 大额现金 / 超长门路文案在 430–900 网格未实测**：合成 `现金 6 876 543`、门路文案拉长（如 3 个门路名 × 超长）在 430/600/768/900 宽量：不溢出、不压字、不换行成灾难。
3. **P1290 · framediff 基准是否覆盖打烊单 430–820 档**：确认/补 framediff 的 closing 截图覆盖 430–820 档，若无则加并重存基准（备份旧基准，提交信息写「画面变了」）。
4. **P1291 · 900 网格下 `.dcashlab`「现金」标签与 `.dslots` 首列 max-content 宽度**：量 430–900 下标签是否可见、`门路` 列是否把别列挤坏；修样式。
5. **P1293 · 768×1024 根字号 150% 不驱动 `--t-tab`**：根字号放大（浏览器字号设置）时 `--t-tab` 不跟着动。要么让页签字号走相对单位/根字号，要么在文档写清两套口径并用实测（`--t-tab` 由根字号驱动）证明；判据：真实字号放大（不是硬写 `--t-tab:80px`）能触到溢出路径且横滑可到末页签。
6. **P1294 · `data-more-right` 只有视觉渐隐 mask**：读屏/键盘不知道「还能右滑」。判据：页签条上有不压字、不破坏 44 地板（粗指针）的可读提示（aria 或可见文字），375/390/430 三视口验证。
7. **P1299 · 横屏两行头下 `.modalbody` 可视高只剩 227/199px**：844×390 可视 330.2−102.8=227.4，740×360 仅 199.1。判据：给办法（压头高度、或可折叠头、或明确滚到底提示），并量到 844×390 一屏能看到的行数 ≥ 3 行（或文档写清取舍 + 读数）。

## 二 交付判据

- 新 `tools/gate/mb72_probe.py` 全 true（含上述量测档位）；`--mutate` 至少 1 档红样
- 旧探针不退：`mobile_probe` 117/117、`mb65_probe` 35/35、`mb69_probe` 29/29、`mb70_probe` 36/36、`mb68_probe` 13/13（按你树上的可跑性）
- `framediff` 30/30 · 0 px（若重存基准要备份旧基准）
- tsc 0 · vitest 全量 · 四种子不变（不改 sim）
- 新缺口记 P1308 起；改动只在允许文件内（`git diff main --stat` 自查）

## 三 交付物

- 改动 + `game/tools/mb72.test.ts` + 探针 + 红样落 `game/data/evidence/mb72-2026-12-18/`
- `docs/批MB72-宽屏档位-2026-12-18.md`（现状 / 改法 / 判据 / 量测表 / 探针清单 / 新缺口 / 复现命令）
- 分支 commit（别 push main）；回执五段式 + commit sha + 树干净 + 端口已停

## 四 别做的事

- 不改 `hud.ts`/`panels.ts`/`sim/**`、不改 ACCEPTANCE/ledger、不跨窗
- 不重存基准而不备份旧基准
