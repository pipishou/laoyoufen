# fork52 · MB48b′ 任务书（上线试玩就绪 · 字体瘦身/首屏实测 + 数据回收链路实测）

> 派给：副窗2（老友粉模拟器-副窗2，原生别名派活时现查）
> 工作树：`D:\项目\REA\REA\重构\老友粉店\.agents\worktrees\fork52`（当前 detached，请 `git switch -c batch/mb48b-firstpaint origin/main` 自 `401191b1` 新建）
> 端口：dev **4248**、preview **4252**；收工不留端口
> 状态：**可开工**（2026-12-15 主窗发放）
> 并行：副窗1（fork51）改 `main.ts` / `hud.ts` / `hud.css` / `save-io.ts`（坏档提示 + 设置里加按钮）—— **你不许碰这四个文件**；副窗3 只加 WebKit 探针

---

## 一、两件

### 1. 首屏轻量化 + 弱网实测（G2）

实测现状（主窗）：`index-*.js` 1 876 453 B → gzip ≈ 563 kB；**字体 `fusion-pixel-12px-proportional-sc.woff2` 694 824 B → gzip ≈ 683 kB（最大头，比 JS 还大）**；css 91 082 → 17 kB gz。@font-face 在 `game/src/ui/pixel.css:20`。

要做：
1. **字体子集化**：写脚本 `game/scripts/subset-font.py`（本机 `fontTools 4.25.0` 已装，可用 `pyftsubset`），字符集 = 扫 `game/src/**/*.{ts,html}` + `game/index.html` 里出现的全部字符（含中文、ASCII、数字、标点），生成子集 woff2 替换 `game/src/ui/fonts/fusion-pixel-12px-proportional-sc.woff2`（原全量文件改名留存或同时保留，在脚本里写清来源与复现命令）。目标：子集 woff2 **≤ 150 KB**（gz 后也报数）。
2. **防缺字断言**（必须有，否则以后改文案就缺字）：新建 `game/tools/font-coverage.test.ts`（或 python 检查接进探针）—— 扫源码里所有字符串用到的字，逐个确认在子集字体里（fontTools 读 cmap）；并给出「故意往文案塞一个生僻字 ⇒ 必红」的消融读法（写进回执即可，不用留脚本）。
3. **@font-face**：`font-display: swap`（若未设），可加 `<link rel=preload>`（在 `game/index.html`？若需改 index.html 可以，但注意与副窗1 不冲突 —— index.html 归你）。
4. **弱网首屏实测**（Playwright chromium，CDP `Network.emulateNetworkConditions`：latency 150 ms、down 1.6 Mbps ≈ 200 kB/s、up 750 kbps）：
   - 读数至少两档：①改动前（`git stash` 或个人分支上 `git show origin/main` 那版构建起 preview 量一次）②改动后；
   - 量：**首屏「可以开张」时间**（可点 `[data-openpill]` 或首个可交互按钮出现）＋ FCP ＋ 关键路径传输字节（html/css/js/font gz）；
   - 落 `docs/批MB48b-首屏与回收-2026-12-15.md` 一张 before/after 表，和 `tools/gate/mb48b_probe.py`（≥6 项，含 `font_gz_bytes`、`first_actionable_ms`、`coverage_check`、缺字消融红样）。
   - 判据：子集字体进入 `dist` 且运行时文本字形像素不被 fallback 顶掉（在 375×667 与 1440×900 各截一张图，与改动前截图做逐像素比对 **0 px 差**，或在文档写清差异原因与范围；若字体换了会影响帧差基准，写进回执让主窗重存）。

### 2. 数据回收链路实测（G4）

现状：`game/src/sim/telemetry.ts:509` `uploadPlaytest()` POST `${API_BASE}/playtest`；`server/app.py:478-529` 的 `/playtest`、`/playtest/<id>`、`/stats`、`/report` 需 `x-admin-token`，比对 `CFG.admin_token`（`:798` 读 env `LAOYOU_ADMIN_TOKEN`）；线上服务单元 `deploy/laoyoufen-api.service` 读 `/etc/laoyoufen/api.env`；服务器 ssh：`ssh -i deploy/ecs_ed25519 root@8.134.86.249`。

要做：
1. **本地 e2e**：起 `server/app.py`（换端口如 8790，`--data` 指到临时目录，`LAOYOU_ADMIN_TOKEN=mb48b-local`），POST 一条符合 schema 的 `/playtest`（`summary` dict + `days` 数组）→ 带 token GET `/playtest` 能读回 → GET `/stats` 计数 +1 → 不带 token 401。写成可复跑脚本 `tools/ops/fetch_playtests.py`（子命令 `list` / `stats` / `report`，token 读 env `LAOYOU_ADMIN_TOKEN`，不写死在代码里）。
2. **线上实测**：ssh 读 `/etc/laoyoufen/api.env` 拿 token（**回执与文档里一律不写 token 原文**），`curl -s https://8.134.86.249/laoyou-api/stats`、`/playtest` 带 token 拿回线上真实记录；若线上 0 条，用同一脚本 POST 一条带标记的合成记录（如 `device: "mb48b-selftest"`）再读回验证，并报告记录数变化。
3. 文档写清：**以后运营怎么拉玩家试玩记录**（一条命令：`LAOYOU_ADMIN_TOKEN=… python tools/ops/fetch_playtests.py list`），以及当前线上里有多少条试玩、字段是否够用（缺什么记缺口）。
4. 判据：本地 e2e 全绿（探针可跑）；线上 `/stats` 200、`/playtest` 带 token 200 且至少一条可解析、字段含 `days`/`summary`/`device`；回执贴 curl 状态码与条数（脱敏）。

## 二、硬边界

- 只许写：`game/src/ui/fonts/**`、`game/src/ui/pixel.css`、`game/index.html`、`game/scripts/subset-font.py`、`game/tools/mb48b.test.ts`、`tools/gate/mb48b_probe.py`、`tools/ops/fetch_playtests.py`、`docs/批MB48b-首屏与回收-2026-12-15.md`、`game/data/evidence/mb48b-2026-12-15/`。若发现还需要改别的文件，先在回执里报，不许直接动。
- **不许碰**：`game/src/main.ts`、`ui/hud.ts`、`ui/hud.css`、`sim/save-io.ts`（副窗1 在改）、`game/src/sim/**`（四种子必须逐位不变：营收 124 013 / 153 095 / 152 470 / 112 108，现金 605 758 / 477 551 / 561 822 / 454 827）。
- 不许：动 `docs/ACCEPTANCE.md`、`.junshi/ledger.md`、`runs/mb48/**`；commit / push / deploy；跑 `eye_gate` / `ai_gate` / `playthrough_gate`；`session_create`；不跑替身。
- 老探针会覆写别批已提交的证据：跑完 `git checkout -- game/data/evidence` 还原，本批证据只落 `mb48b-2026-12-15/`。
- 新缺口号：**P1160–P1169**（超了写进回执让主窗定号）。

## 三、回执五段（缺段打回）

1. 这批做了什么（文件 + 行号）
2. 一句话是什么
3. 数字怎么动（字体字节 before/after、弱网首屏 before/after、线上 playtest 条数）
4. 探针多少（逐项 + 缺字消融红样）
5. 还剩什么 + 下一步建议 + **一条我不放心的读数**

回信：原生 `session_send` 回主窗（派活时现查别名）。
