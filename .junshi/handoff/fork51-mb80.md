# fork51 · MB80′ 任务书 —— 引导 3.0（还差几分 · 一次只亮一个 · 三个出口）

> 副窗1（W1）· 工作树 `D:\项目\REA\REA\重构\老友粉店\.agents\worktrees\fork51` · 分支 `batch/mb80-guide3`（**起点 = 主窗合并 MB77′ / MB79′ 之后的 main**；派活时会告诉你确切 sha；不要基于旧 `batch/mb77-hud-slim` 开工）
> dev `4249` · preview `4250`
> 2026-12-20 · 依据：老板 m19601「A（推荐）两步走实施」+ `docs/设计/视角设计优化-2026-12-20/`（表 4-3 的 MB80′ 行 + §4.5 引导 3.0）+ `docs/批MB76-首局引导2-2026-12-19.md`（MB76 做的「常驻目标条 + 小教练」是 2.0，本批升 3.0）

## 0 开工自检

1. 读 `AGENTS.md`、`docs/ACCEPTANCE.md` 顶部当期行、`.junshi/ledger.md` 末 3 行；**加载 `laoyoufen-batch`、`game-ui-ux`**。
2. `pwd; git worktree list; git status -sb; git log --oneline -3` → `git checkout -B batch/mb80-guide3 main`；确认 main 里已有 MB77′/MB78′/MB79′（`git log --oneline -8 | grep -E "MB77|MB78|MB79"`）。缺任一 → 停手回报主窗。
3. 读 `guide.ts`（约 1417 行：`STEPS` 4 步、`goalFor()` / `coachFor()` / `bestSlider()` / `placeGoalBar()` / `placeCoach()` / `mountGuide()` / `guideState()`，键 `laoyou.guide.v2`）与 `guide.css`、`docs/批MB76-首局引导2-2026-12-19.md`、`tools/gate/mb76_probe.py`、`game/tools/mb76.test.ts`、`docs/批MB79-配方四子页-2026-12-20.md`（配方四子页的新钩子：默认「调味」子页、3 条关键滑杆的 `data-param` 名字——引导的高亮要对准第一条）。

## 1 一句话

MB76′ 把「九步长卡」换成了「常驻目标条 + 小教练」，但目标仍是定性的话（「把味道做到 70」）。MB80′ 把引导做成 3.0：**说数字（「还差 2 分」）、指唯一（同一时刻恰好一个高亮点/圈，圈只描边不挡点击）、只做三件事（还差多少 → 这一下点哪 → 做完推进）**；首局 70 分主线从「主界面 → 配方›调味 → 回主界面 → 开门 → 卖满 20 碗」一路贴着玩家走；三出口「先关掉 / 不用教了 / 恢复引导」永远可用；刷新后记忆不丢。

## 2 判据（360×800 Chromium DSF1；另 375×667、390×844 复核）

| # | 判据 | 口径 |
| --- | --- | --- |
| a | **数字差距来自 state**：首局未开门、总分 68 时目标条（`[data-guide-goal]`）可见且文案含「68」「70」「还差 2 分」（形如「把味道从 68 调到 70+ · 还差 2 分」）；把 state 分数改成 69/70（或加 1 分原料后）重绘 → 文案变成「还差 1 分」/「达标」；数字不写死 | 用探针注入/改 state 或拨滑杆实现；文案正则 `还差\s*N\s*分` |
| b | 达标态：总分 ≥70 → 目标条变绿（class/data-state 变色）文案含「达标」（如「达标 · 回主界面开门」），CTA 可点「回主界面开门」/直接高亮 `[data-openpill]` | — |
| c | **同一时刻恰好 1 个高亮**：存在 `[data-guide-focus]`（高亮圈/描边元素，`pointer-events:none` 且其所有祖先都不吃事件）；在需要指路的时刻（主界面 prep 味道<70 → 指向配方入口或目标条 CTA；配方›调味 页 → 指向第一条关键滑杆；味道达标后主界面 → 指向 `[data-openpill]`）`document.querySelectorAll('[data-guide-focus]')` 可见数 == 1；高亮的 rect 与目标控件 rect 差 ≤6px；`elementFromPoint(高亮中心)` 命中的是目标控件或其后代，**不是**高亮自身 | 高亮圈别做成实心块盖住控件 |
| d | **不压控件**：目标条 `.guide-goal`、教练 `.guide-coach` 与 `#hud` 里所有可见可点控件两两重叠 0（>2px×2px 记红；用 `overlap-allow.json` 白名单外的口径）；教练文字 ≤40 字；教练内按钮（`[data-guide-next]`/`[data-guide-hide]`/`[data-guide-skip]` 等）≥44×44 且命中自身 | 360×800 / 375×667 / 390×844 各量一次 |
| e | **目标条 CTA 一步到位**：`[data-guide-goal-cta]`（≥44×44、命中自身）点一下 → 打开配方面板并落在「调味」子页（MB79 的 `[data-recipe-sub="taste"]` 选中 / `[data-rsubpane="taste"]` 可见）；面板打开时高亮圈移到第一条关键滑杆（该 `[data-param]` 的 rect），教练文案给出方向词（「往右拉一点」/「往右调」等，含「右」或「+」），只 1 条教练 | 若关闭面板回来，高亮回到配方入口/目标条 CTA |
| f | 在调味页把关键滑杆往右拉到总分 ≥70 → 目标条/教练反映「达标」；关面板回主界面 → 唯一高亮 = `[data-openpill]`（rect 对齐，命中仍可点）；点它 → 营业中 | 用真实拖拽或改滑杆值触发；pass 状态由 `goalFor` 计算 |
| g | 营业中阶段：目标条进入「卖够 20 碗」（或「等客 · 端碗 · 卖满 20 碗」）阶段，文案含进度 `n/20`（n = state.flow.servedToday）；若还保留「两枚浇头」小步，也必须带 n/2 进度且同一时刻仍只 1 高亮 | 进度数字来自 state |
| h | **三出口**：`[data-guide-hide]`（先关掉）→ 目标条/教练/高亮全部不可见；`[data-guide-restore]` 可见可点 ≥44×44（在安全处，不压控件，命中自身）→ 点它引导回来且当前步不丢；`[data-guide-skip]`（不用教了）→ 引导全部消失、restore 也不再出现（整局完成）；`[data-guide-next]`（若有）不越步 | 出口按钮都 ≥44×44、可读名 |
| i | **刷新记忆**：做 1–2 步后 reload（同 origin 同 localStorage）→ 已过步骤保留（`passed`）、未过步骤继续；hide 后 reload → 仍隐藏且 restore 可见可点；skip 后 reload → 不再出现 | 键仍 `laoyou.guide.v2`（可扩字段，写文档） |
| j | 首局完成（open 后 servedToday ≥20，模拟 state 或真跑）→ 引导全隐且 reload 后不再出现 | — |
| k | 旧卡 `#guide` 仍存在但 `hidden`（legacy 保留）；`z-index` 仍走 `--z-guide` / `--z-guide-restore` 令牌（MB73 的判据） | grep 核 |
| l | 无横向溢出、无 pageerror、无 console error（白名单外 0） | — |
| m | 桌面 1440×900 引导态不回归（若引导只在手机档变化，桌面与 main 一致；若共享，桌面目标条/教练同样不压控件） | 量 1440×900 一次 |

## 3 做法建议（实现自由，判据为准）

- 文案与状态：`goalFor(state, passed)` 现在给「目标 + 进度 + CTA + act」；扩成 `gap = max(0, 70 − Math.round(scoreOf(state).total))`，`title` 形如 `把味道从 ${score} 调到 70+`、`sub` 形如 `还差 ${gap} 分`/`达标 · 回主界面开门`，`state: "ok"` 时 CSS 变绿（用 design 的纸墨色：达标可用 `#4b5b42`/现成绿，别用荧光绿）。读数用 `scoreOf(s).total`（小数？看它是不是已四舍五入——「68」是当前显示分，保持一致）。
- 高亮圈：`mountGuide(root, …)` 里创建一个 `<div class="guide-focus" data-guide-focus aria-hidden="true">`（`position:absolute; pointer-events:none; border:3px solid var(--brick); border-radius:6px; box-shadow: 0 0 0 3px rgba(...); background:transparent; z-index` 在引导层内；`left/top/width/height` 由目标 rect 换算到 `#hud` 舞台坐标——注意 `#stage`/`#hud` 的 `transform: scale()`，照 `placeGuide` 用舞台 px 或 `getBoundingClientRect` 相对 `#hud` 的 rect 差值）。目标选择用**已有 `data-` 钩子**：主界面 prep → 目标条 CTA 或 `[data-tab="recipe"]`；配方›调味 → MB79 文档里第一条关键滑杆的 `[data-param]` 选择器（从 W3 的 `docs/批MB79-…` 里抄，不要凭猜；找不到就降级指向 `[data-recipe-sub="taste"]` 当前页）；达标 → `[data-openpill]`；营业中 → `[data-right-more]`/`[data-tray]`?（按 design「等客·端碗·卖满 20 碗」可指向 `[data-right-more]` 或 `[data-cook-step]`——写清）。
- `paint()`：每次 state 变化（已有刷新循环）重算 `goalFor`/`coachFor` 并 `placeGoalBar`/`placeCoach`/重定位高亮圈；**别新增 rAF 轮询**（事件驱动；guide 已有刷新入口）；`ResizeObserver`/`resize` 时重算（MB69/70 有类似）。面板打开时（`onOpenTab("recipe")` 或 DOM `body.panel-open`，看现有 `guide.ts` 怎么知道面板开没开——MB76 已处理「配方同屏」）高亮到滑杆；panel 关闭恢复。
- 三出口与记忆：现有 `Save {done, passed, hidden}`；`hidden` = 先关掉；`skip` → `done=true`；`restore` 按钮 `[data-guide-restore]` 显示条件 `hidden && !done`（与 MB76 同）；`.guiderestore` 位置若在 MB77/78 改动后与控件重叠，改到安全角（别压 `[data-hud-data]` / `[data-openpill]`）。
- 旧卡 `#guide` 的 legacy DOM 保留；旧卡三个按钮的 `-legacy` 改名保留（MB76 做过）。
- 不改：`game/src/sim/**`、`hud.*`、`panels*`、`docs/ACCEPTANCE.md`、`.junshi/ledger.md`、`runs/`。**不要 `--save-baseline` framediff**（主窗统一重存；预期 375×667/360×800 的引导态会变；framediff 若不含引导态则不变——只报告）。

## 4 会牵动的旧钉（按新规格迁判据，别降数量）

- `tools/gate/mb76_probe.py`（17 行：目标条/教练/高亮/三出口/记忆——2.0 的文案与结构断言多半要迁到 3.0：如目标条要含「还差 N 分」与数字来自 state、唯一高亮 `[data-guide-focus]`、CTA 进配方›调味 等）、`game/tools/mb76.test.ts`。
- `tools/gate/mb73_probe.py`（`--z-guide` 回退 + `[data-aria-label]` 标题）、`mb74_probe.py`（开局先点 `[data-guide-hide]` 量 restore——MB80 后 `[data-guide-hide]` 的行为/位置保持可用！`restore` 期望「可见、≥44、在屏内、无命中遮挡」）、`mb77_probe.py`、`mb78_probe.py`、`mb79_probe.py`、`mb66_probe.py`、`mobile_probe.py`、`iphone_flow_probe.py`、`mb69/70/72`、`mb62`。
- 原则：行为类判据（三出口可用、可恢复、记忆保留、不压控件、无溢出、可命中）保留且不降数量；只迁「2.0 文案/结构专属」的断言并写进文档。vitest 用例数只增不减。

## 5 交付件

1. 代码 `game/src/ui/guide.ts`、`guide.css` + `game/tools/mb80.test.ts`（≥10 例：gap 文案随 state 变、达标态、唯一高亮且 pointer-events none、CTA 进调味、hide/restore/skip、reload 记忆、完成不再出现等）。
2. `tools/gate/mb80_probe.py`（`probe_watchdog.arm("mb80")`，`--url` 默认 `http://localhost:4250/`，至少两档消融：`--mutate gap`（文案写死不再随 state 变→a 红）与 `--mutate focus`（高亮圈 `pointer-events:auto` 或同时亮两个→c 红））；`game/data/evidence/mb80-2026-12-20/`（360×800 主界面引导态、达标态、配方›调味 高亮滑杆、营业中进度、hide 后 restore、375×667、390×844）。
3. `docs/批MB80-引导3.0-2026-12-20.md`（开罗对照/改法/判据表/读数 before→after/消融红样/新缺口/复现命令）。
4. 回归：tsc 0；vitest `--no-file-parallelism`；build ×2；copy_gate ok；`mb80_probe` 全 true；适配后的 `mb76_probe`/`mb73_probe`/`mb74_probe` 全过；`mb77, mb78, mb79, mb66, mb65, mb68, mb69, mb70, mb72, mb75, mb71, mobile` 117/117、`iphone_flow`、`h5`、`mb52/53/54/55/59/62/27b/40` 逐支行数；framediff 只报预期差。
5. 新缺口 **P1359–P1363**；commit `feat(ui): batch MB80' - 引导 3.0（还差几分 · 一次只亮一个 · 三出口）`（不 push）。
6. 回报五段式 + 逐支探针行数 + 改了哪些旧断言清单 + 预期 framediff 变化。
