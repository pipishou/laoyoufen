# 任务书 · MB35b（三拍界面 P1057 + 耗时批量 P1064）

> 派给：副窗2（W2）· 工作树 `.agents\worktrees\fork52` · 分支 `batch/mb35b-beatui` · dev 端口 **4252** · 2026-12-13
> 起点：`git fetch` → `git rebase origin/main`（到 **`fdc6dcf7`**）→ `git switch -c batch/mb35b-beatui`
> 本批**只许一个变因面：三拍这条线**（界面 + 耗时/批量）。**替身三态计数（P1068）与替身策略（P1063）不在本批**，另开 MB35c。

---

## 一、开工六步（顺序不许换，每步都要贴回执）

1. `cd .agents\worktrees\fork52`；`git status -sb`（必须干净）→ `git fetch origin` → `git rebase origin/main`（确认到 `fdc6dcf7`）→ `git switch -c batch/mb35b-beatui`。
2. **依赖是 Junction，先记证**：`Get-Item game\node_modules -Force | Select-Object LinkTarget, LastWriteTime` **存一条到回执里**（开工一记；收工再记一次，对不上就**停下回报**，别当成自己的 bug 去查）。
3. **端口并集核验**：`netstat -ano | Select-String ':4252'`（IPv4 + `[::1]` 都要看）+ `Get-CimInstance Win32_Process -Filter "Name='node.exe'"` 反查 cwd，确认 4252 **空**、且没有别的 vite 在跑。
4. 起 dev：`npx vite --port 4252 --strictPort`（**不用 `npm i`**，junction 已在）。
5. **行为差自证（不是探针，是自证「我量的是自己」）**：
   - `curl.exe -s http://localhost:4252/ | Select-String '<本批独有串>'`，本批独有串 = **`mb35b-2026-12-13`**（把它写进本批新增的一个 `.ts` 或证据 slug 里，保证 curl 拿得到）；
   - 同时 `curl.exe -s http://localhost:4252/` 的首屏里看本批新加的 `data-beat-*` 属性；
   - 两条都要中，**回执贴命令原文 + 回显原文**。
6. 开工前读：`docs/三拍做粉MB35′-2026-12-13.md` §2.1（三拍窗口表）与 §2.4（三拍怎么进到数字里）；动界面前加载 **`game-ui-ux`** 技能。

---

## 二、要做的两件

### P1057 三拍界面（看得见、点得到、读得出）

- **看得见**：做粉时三拍各给一段读数（煸干百分比 / 爆炒秒 / 汤温 ℃），并在窗口内标出**甜点段**（`data/beat.ts` 的 `band.coreLo..coreHi`）与当前落点，玩家一眼知道「近了还是过了」。
- **点得到**：三拍各一个操作键（开始煸 / 起锅 / 加汤），触屏热区 ≥ 44×44 px（`game-ui-ux` 口径），禁用态与可点态**要有位移或底差**（P1058 的判据先在本批用上：`:active` 位移 1px + 阴影收缩）。
- **读得出**：做完一次给一句人话结论（如「炒过了 0.4 秒，苦味上来了」），文案只从 `beatGradeText()` / `beatLines()` 出，**不新写一套文案**。
- **硬约束**：不动 44 px 按钮地板与字号地板（`hud.css` 里 P950 口径）；`#hud` 只在 `hud.responsive.css` 或窄屏块内新增，**不许**在基础样式里改既有选择器的宽度语义；竖屏 375×667、横屏 667×375 两档都要点得到。

### P1064 三拍接耗时 + 一锅 6 碗批量

- `stageMinutes()` 只加**一个**出口：`beatMinutesPerBowl()`（`data/beat.ts` 已有 `BEAT_MINUTES / BEAT_BATCH_BOWLS`），别在别处再散加。
- 批量按**一锅 6 碗**结算（`batchBowls()`），并在界面/文案里说清「这一锅 6 碗」。
- 三拍做得越差，这一锅的耗时**不许**打折（耗时是产能，不是质量）——如果发现现有代码把质量与耗时混在一起，先回报，不要自己改口径。

---

## 三、本批不做（写了就是越界）

- 不动 `game/src/render/**`（像素渲染层）。
- 不动 `beatStats` 的 good/miss 口径与名字（**P1068 在 MB35c**）；不动替身选拍策略（**P1063 在 MB35c**）。
- 不改三拍窗口表的数值（band/core/扣分都由 `data/beat.ts` 定，本批只显示与计时）。
- 不 commit / push / build / eye_gate / ai_gate / playthrough / framediff / deploy（全在主窗做）。
- 不建会话、不动其它树；**别的树本批不许 `npm i`、不许改 `vite.config.ts`**（junction 共用依赖与 `.vite` 预打包缓存，会中途改变转译结果）。

---

## 四、验收（你自测这几条，主窗会全部亲跑）

1. **新探针** `tools/gate/mb35b_probe.py`：至少 8 项全 true，含
   - `a_ui_reads`（三段读数在真界面出现且随操作变化）
   - `b_hotspots`（三键热区 ≥44×44，`elementFromPoint` 命中自身）
   - `c_active_shift`（`:active` 有位移或底差，P1058 判据）
   - `d_verdict_line`（做完给一句人话，且不含 `_[a-z]` 形状 id）
   - `e_minutes_one_exit`（`stageMinutes()` 只经 `beatMinutesPerBow Bowl` 一个出口加时）
   - `f_batch_six`（一锅 6 碗结算）
   - `g_narrow_ok`（375×667 与 667×375 两档都点得到、不重叠）
   - `h_discriminative`（停掉本批的界面块 ⇒ 判据必红，证明判据有判别力）
2. **单测**：`game/tools/mb35b.test.ts` 覆盖耗时出口与批量；既有用例不许改期望值来过（要改先回报）。
3. **四种子必变**：改了替身会用到的耗时 ⇒ 四种子必须动。跑 `npm run -s probe:standin` 并把四个种子逐位记录，**先核两条旧疑问还在不在**：种子 3 的 +¥58,355、`day%4` 有一拍掉档（15/30）。
4. **三绿**：`npx tsc --noEmit` 0 错 · `npx vitest run --no-file-parallelism` 全过 · `npm run -s build` 成功（不要求连跑两次，主窗会跑）。
5. **收工再记一次** `node_modules` 的 `LinkTarget` 与 mtime。

---

## 五、回执五段（缺一段打回）

1. 这批做了什么（一句话）。
2. 数字怎么动的（四种子四行 + 逐月归因里能证的那几条，证不了的写「证不了」）。
3. 探针多少（全 true 的清单 + 每项读数）。
4. 还剩什么 + 下一步建议。
5. **我不放心哪条读数**（必写，且要给「怎么才能验真」的办法）。

另附：`git status -sb` 原文、`node_modules` 两次 `LinkTarget`、curl 行为差对账的命令与回显原文、开工与收工的 `netstat` 并集结果。
