# fork51 · MB77′ 任务书 —— HUD 瘦身（手机首屏重新分配像素 · 方案 A 第一步第一半）

> 副窗1（W1）· 工作树 `D:\项目\REA\REA\重构\老友粉店\.agents\worktrees\fork51` · 分支 `batch/mb77-hud-slim`（起点 main `6488e0da`）
> dev `4249`（`$env:VITE_API_BASE='laoyou-api'; npx vite --port 4249 --strictPort --host 127.0.0.1`）· preview `4250`（`npx vite preview --port 4250 --strictPort`）
> 2026-12-20 · 依据：老板 m19601「**A（推荐）两步走实施，要达到聚鲸AI工作流要求**」+ `docs/设计/视角设计优化-2026-12-20/03-交付.md`（design.json 是设计判定源，本批不改 design.json）

## 0 开工自检

1. 读 `AGENTS.md`、`docs/ACCEPTANCE.md` 顶部当期行、`.junshi/ledger.md` 末 3 行；**加载技能 `laoyoufen-batch` 与 `game-ui-ux`**。
2. `pwd; git worktree list; git status -sb; git log --oneline -3` → `git checkout -B batch/mb77-hud-slim main`（main 当前 `6488e0da`；若 main 位数前进且 ≤ 6488e0da 之后的 docs/验收类提交，照常起）。
3. 读 `docs/设计/视角设计优化-2026-12-20/01-方向.md`、`03-交付.md`（§二 方案要点），需要原句就 grep `02-成稿.html` 的「4.1」「4.3」「表 4-1」「表 4-3」。读 `docs/批MB74-手机主界面重做-2026-12-19.md`（本批直接改它动过的 `hud.ts` / `hud.css` / `mobile.css`）。

## 1 背景与目标（一句话）

MB74′ 让手机 HUD「不打架」（不压、不裁、可点）。本批按老板拍板的方案 A 做第一步第一半：**把 360×800 首屏的像素重新分配**——信息降到三级（一眼 / 在场 / 查阅），顶栏压成一条 **≤60px** 的两行条；**「● 开门营业」未开门时独占一行、高 ≥52px 的主行动**；营业中收成顶栏里的绿胶囊；`今日客流 / 常客 / 喜好 / 员工 / 热卖槽` 不再摊在首屏，收进一个 **44×44 的「数据」入口**（打开一张「数据」小面板，顺带承载 `设置 / 音乐 / 热潮` 三枚二级按钮）；**同时可见 toast ≤1 条**。像素场景 ≥430px（≥53.8%）是 **MB77′+MB78′ 合起来的联合目标**，本批只交自己那半。

## 2 本批判据（360×800 Chromium viewport，DSF1；另 375×667、390×844 复核）

| # | 判据 | 口径 |
| --- | --- | --- |
| a | 顶栏压成一条：`#topbar` 高 **≤60px**（现状 prep ~106.7） | prep 与 open 两态都量；`max(scrollHeight, rect.height)` |
| b | 顶栏里首屏**不再常显** `[data-today]`、`[data-regs-stat]`（常客/喜好）、`[data-staffn]`（员工）、`[data-regs-jump]`：可见性判定用 `rect 与视口相交 + visibility/opacity + cs.display != none` | ≤520px 手机上；桌面/平板不要求 |
| c | 未开门（prep）：`[data-openpill]` 可见可点、`elementFromPoint(中心)` 命中它或后代；**高度 ≥52px、宽度 ≥ 300px（360 宽下 ≥ 83%）**；独占一行（不与任何别的可点控件同 y 带） | `[data-openpill]` 仍是那枚可点元素（探针都点它） |
| d | 营业中（open）：`[data-openpill]` 仍在顶栏内、可见可点（≥44×44 命中），文案含「营业中」；不另占一行（顶栏高仍 ≤60） | 用 `[data-openpill]` 点开营业后量 |
| e | 「数据」入口：新增 44×44（可点 ≥44×44）的 `[data-hud-data]` 按钮在顶栏，命中自身或后代；点开出一张「数据」面板（`role="dialog"` 或等价），**一屏内能读到** 今日客流（n/200）、常客、喜好（n/72）、员工（n）、热卖槽（%），值随状态；并能点到 `设置 [data-prefs]`、`音乐 [data-audio]`、`热潮 [data-more]` 三枚（各 ≥44×44，带原 hook 名） | 三项数值型用当前 state；关闭：×（`[data-data-close]`）与 Esc；关闭后焦点回 `[data-hud-data]`；开着「数据」时点开别的面板（页签）不打架 |
| f | 同时可见 toast **≤1 条**：快速连发 3 条 `showToast`（或让游戏一开局连出 3 条），`#toasts` 内可见子项恒为 1，后到的显示、旧的让位；未读计数逻辑（mb57/mb62 语义）不退 | 用页面内 `window.__laoyou` 里能触发的真实 toast 或等价路径；桌面同样成立 |
| g | 首屏可见文字节点 / 可点控件下降：360×800 prep 现状 63 / 20 → 文字节点 **≤48**、可点控件 **≤18**（联合终值 ≤34 / ≤12 由 MB78′ 一起收口，主窗验收） | 计数口径照 `docs/设计/…/design.json` 的 `measured_definition`（`#hud` 内可见、有非空自有文本的元素；可点 = 可见且命中自身的交互元素）——把你量到的口径写进探针与文档 |
| h | 无害重叠 0（沿用 mb66/mb74 的 `overlap-allow.json` 白名单，白名单外不得有 >2px×2px 的可见可点控件重叠）；无横向溢出（`documentElement.scrollWidth ≤ innerWidth`） | 360×800 / 375×667 / 390×844 |
| i | 桌面/平板不回归：**768×1024 与 1440×900** 的 `#topbar`、三枚按钮、`[data-today]` 等统计与 main 一致（本批新结构只在 `@media (max-width:520px)` 生效；用同一 DOM + CSS 显隐也行） | 可在探针里 1440×900 量 `#topbar` 高、`[data-today]` 可见、`[data-prefs]` 在顶栏可点 |
| j | 聚焦/读屏：新「数据」面板与顶栏按钮有 `aria-label` 或可见文字；开面板后 `document.activeElement` 在面板内；Esc 关闭 | — |

## 3 做法建议（判据以 §2 为准，实现自由）

- **顶栏**（`hud.ts` 的 `#topbar` 模板 + `hud.css`/`mobile.css`）：现有三段 = 店名·日期一行 + 5 个 `.stat` + 4 个按钮。目标手机版两行：① `店名`（截断可）·`第1年·1月1日`·`06:00` 右侧 44×44「数据」；② `现金 ¥15,000`（重点，字大一号）·`★3.0`。`[data-openpill]` 不再挤在里面当第 4 个按钮。
- **主行动行**：prep 时在顶栏下独占一行（全宽 52px 高的砖红条，文案仍 `● 开门营业`，仍是 `[data-openpill]`）；open 时这行收起，同一枚 `[data-openpill]`（或顶栏里的同一个元素）变成顶栏内的绿胶囊「● 营业中 · 余 118 分」——**同一个元素两态切换样式**比造两枚按钮稳（探针只认 `[data-openpill]`，且 mb55/mb74 等旧探针会点它）。用现有的 `[data-openpill]` 文案状态机改（`hud.ts` 约 L1717-1735 的「● 开门营业 / ● 营业中…」）。
- **「数据」面板**：新建一个 `#datahud`（名字自定）卡片或走已有的 modal 壳都行——但别和 `panels.ts` 的 `.modal`（页签面板）抢 z-index / hidden 开关；MB57′ 起 `#toasts` 在面板开着时被 CSS 藏、未读标记浮在上面的逻辑要兼容（`.toastunread` z 97）。里面：五行统计（今日客流、常客、喜好、员工、热卖槽）+ 三枚二级按钮（带 `[data-prefs]`/`[data-audio]`/`[data-more]`，复用 `hud.ts` 现有 `el.prefs/el.audio/el.more` 还是把旧按钮挪进来，由你定：**旧按钮在桌面仍在顶栏，手机上等同移进「数据」**，所以最省是 DOM 保留原按钮、手机 `display:none` 旧行、数据面板里放同 hook 的镜像按钮并同步 `aria-pressed`/文案）。数值更新：`render`/`renderFast` 里同步（把新字段加入缓存 key——**踩过 13 次的坑**）。
- **toast 上限 1**：`showToast()` push 进 `liveToasts` 之前，若已有可见 toast，就把最老的那条立即退场（`node.remove()` 或加 `.out` 并在 `liveToasts` 里剔除），保证任意时刻 `#toasts` 可见子项 ≤1。别破坏 `toast-clock`、未读计数（`.toastunread` / `data-unread`）、`pumpToasts` 的 rAF 调度与 mb53′/mb57′/mb62′ 的语义。**若连发 3 条时旧逻辑依赖多条同时在场**，找最小改法；旧单测/探针因此变红的，按新语义改判据并写文档。
- **计数口径**：自己写测量 JS（`#hud` 内可见元素：`getClientRects().length>0` 且 `visibility!=hidden` 且 `parseFloat(opacity)>0.05` 且 `display!=none` 且 rect 与视口相交 且 有非空自有文本节点）。可点：`button, a, input, select, textarea, summary, [role=button], [data-tab], [data-openpill], [data-top], [data-hud-data], [data-beat-input], [data-param], [data-price], [data-speed], [data-dish-more], [data-dock-more], [data-guide-restore]…` 可见且命中自身或后代（`elementFromPoint(中心)` 在元素内）去重。把测量 JS 放进 `mb77_probe.py` 的 MEASURE，结果写 `game/data/evidence/mb77-2026-12-20/mb77-probe.json`。
- **别动**：`game/src/sim/**`、`game/src/ui/panels*.ts|css`、`guide.*`、`panels/`。**别 `--save-baseline` framediff**（主窗收口统一重存；画面肯定变，只报告预期受影响的状态）。**别写** `docs/ACCEPTANCE.md`、`.junshi/ledger.md`、`runs/`（主窗收口）。
- 钉旧布局的单测/探针（我查过会牵动的）：`game/tools/mb52.test.ts(3)`、`mb55.test.ts(15)`、`mb59.test.ts(7)`、`mb64.test.ts(4)`、`mb7.test.ts(4)`、`mb74.test.ts(2)`；`tools/gate/mb52_probe.py`、`mb55_probe.py`、`mb59_probe.py`（844×390 横屏—本批不动 >520 宽，应无碍）、`mb66_probe.py(1)`、`mb74_probe.py`、`mb7_probe.py`、`mb8_probe.py`、`eb/fb/seat/soupbase/today/autoplay/demand_probe.py`、`framediff_probe.py`。**桌面/平板（>520）保持原样 ⇒ 这些应全绿**；只有手机档（≤520）受新结构影响的，按新设计改它们的手机档断言（保留判别力、写文档、vitest 总数只增不减）。

## 4 交付件（缺一不可）

1. 代码：`game/src/ui/hud.ts`、`hud.css`、`hud.responsive.css`、`mobile.css`（按需）+ `game/tools/mb77.test.ts`（新单测 ≥8 例，钉：顶栏 ≤60、prep CTA 52、数据面板内容/关闭/Esc/焦点回、toast ≤1、桌面不回归的 CSS 依据）
2. 探针：`tools/gate/mb77_probe.py`（接 `probe_watchdog.arm("mb77")`、`--url` 默认 `http://localhost:4250/`、至少两档消融 `--mutate slim`（把新结构停用→a/b/c 红）与 `--mutate toast`（去掉上限→f 红），红样落 `mb77-mutate-*.txt`）；行名建议 `a_topbar_h`、`b_stats_tucked`、`c_openpill_row`、`d_openpill_pill`、`e_data_sheet`、`f_toast_one`、`g_counts`、`h_no_overlap`、`i_desktop_same`、`j_focus_aria`、`z_tree_assert`、`s_sim_untouched`、`h_no_pageerror`。截图 `game/data/evidence/mb77-2026-12-20/`（360×800 prep/open/data 面板、390×844 prep、1440×900）。
3. 文档：`docs/批MB77-HUD瘦身-2026-12-20.md`（开罗怎么做的/本作怎么做的/判据 §2 表/探针清单/读数表 before→after/消融红样/新缺口/复现命令）。
4. 回归：`tsc --noEmit` 0；`vitest run --no-file-parallelism`；`npm run -s build` ×2（记 build id）；`copy_gate.py` ok；在 **dev 4249 / preview 4250** 上：mb77_probe 全 true；`mb74_probe --url <preview>` 88 行不红（若按新布局改了断言则全过）；`mb66_probe`、`mb65_probe`、`mb69_probe`、`mb68_probe`、`mb70_probe`（dev）、`mb72_probe`（dev）、`mb75_probe`（dev）、`mb76_probe`（dev）、`mobile_probe` 117/117、`iphone_flow`、`h5`、`mb52/53/54/55/59/62/27b/40/28c/30` 逐支跑并给行数；`framediff_probe` 只报预期差（不存基线）。
5. 新缺口号：**P1344–P1348**（5 条，如实记「知道但这次没做」的：例如真机未验 / 数据面板读屏未实测 / 某宽度未覆盖 等，写进批文档 §新缺口）。
6. commit：`feat(ui): batch MB77' - HUD 瘦身（顶栏≤60 · 开门营业独占主行动行 · 数据入口 · toast≤1）`（只提交你范围的文件；`game/data/evidence/mb77-2026-12-20/` 入库；`git status -sb` 干净）；**不要 push**。
7. 回报（五段式）：这批做了什么 → 一句话是什么 → 数字怎么动 → 探针多少（逐支行数）→ 还剩什么 + 新缺口 P1344–P1348 + 预期 framediff 哪些状态会变。

## 5 联合目标（提醒，不在本批单独验收）

MB77′ + MB78′ 合起来，360×800 手机首屏要达：`#game canvas` 高 **≥430px（≥53.8%）** 未开门 / **≥482px（60.3%）** 营业中；首屏可见文字节点 **≤34**、可点控件 **≤12**；常驻卡总高 `#cook+#float+#right+#tray` ≤104+48+48（+顶栏 60 + 主行动 52/0 + 底栏 60 + 缝）→ 主窗在 MB78′ 合并后验收。
