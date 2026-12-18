# 批 MB69′ 任务书（fork51）· 面板头的五条小尾巴（P1273–P1277）

> 派活方：主窗｜日期：2026-12-18｜来源：MB65′ 回执自报新缺口（见 `docs/批MB65-窄屏面板头-2026-12-18.md` §新缺口）
> 都是同一片代码（`panels.ts` 的 `centerTab`/`show` + `hud.responsive.css` 的 `.modalhd`/`.mtabs`）的小尾巴，合一批做。

## 〇 工作树与分支

- 工作树：`D:\项目\REA\REA\重构\老友粉店\.agents\worktrees\fork51`（旧树已回收勿引用）
- 起手：`git checkout -B batch/mb69-panelhead-tail main`（main = **1b9d6aeb**，已含 MB65′/MB67′）
- 端口：dev **4249** / preview **4250**（`--strictPort`，用完自停；若被占换 4256/4257 并在回执写明）
- 只许写：`game/src/ui/panels.ts`、`game/src/ui/hud.responsive.css`、`game/src/ui/hud.css`（仅 `.modalhd/.mtabs` 段落）、`game/tools/mb69.test.ts`、`tools/gate/mb69_probe.py`、`docs/批MB69-面板头小尾巴-2026-12-18.md`、`game/data/evidence/mb69-2026-12-18/`
- 不许写：`game/src/sim/**`、`main.ts`、别的工作树、ACCEPTANCE、ledger、runs/**、别的批探针
- 四种子逐位不变 **69 889 / 81 324 / 85 613 / 83 044**；新缺口号从 **P1293** 起

## 一 五条要收的尾巴（逐条：现状 + 判据）

1. **P1273 旋转/resize 后不重算 centerTab**
   - 现状：`centerTab()` 只在 `show()` 里靠两次 rAF 调；没有监听 `resize`/`orientationchange`。
   - 做：`panels.ts` 加窗口 `resize`（可 debounce ~100ms）→ 当前开着的面板里对活动 `[data-tab2].on` 重算 centerTab（用 `getBoundingClientRect` 的 scale 换算，别用 scrollIntoView）。要防重复挂监听（模块级只挂一次）。
   - 判据：probe 在 390×664 打开配方 → 活动页签在条内；把视口换到 430×932 再回 390 → 活动页签仍在条内（不用重新点）；旋转（viewport swap）后同样。
2. **P1274 >767 系统字号放大后仍可能被 scroll-snap 吸回**
   - 现状：只有 `@media (max-width:767px)` 关掉了 `.mtabs { scroll-snap-type }`；>767 还留着 `x proximity`。
   - 做：要么全局关（改 `hud.css` 那条），要么用 `.mtabs.overflowing` 之类的显式信号关。推荐直接全局关掉 snap（本仓其它探针不依赖 snap）。
   - 判据：probe 在 768×1024 把根字号放大到 150%（`document.documentElement.style.fontSize = ...` 或注入 `html{font-size:150%}`）→ 条子溢出 → 点账本/最后一枚：`scrollLeft` 不被吸回 0，最后一枚完整可点。
3. **P1275 标题 ellipsis 无 `title`/全文提示**
   - 做：`[data-mtitle]` 设 `title` = 当前标题全文（show() 里更新）。若被截断（`scrollWidth > clientWidth`）再给出可见提示（至少 `title`；能做 `aria-label` 更好）。
   - 判据：probe 注入超长标题（`el.textContent='很长…'`）→ `el.title` 等于全文；正常标题时也有 title。
4. **P1276 767/768 临界未测 + 横向可滚动无提示**
   - 做：①probe 加 767×800、768×800 两档（标题/活动页签/最后页签都要能点到）；②页签条加「还能横滑」的可见提示（如右端渐隐 mask 或 `::after` 渐变，只在溢出时显示 —— 用 `scrollWidth > clientWidth` 的类或 `overflow` 测量）。别遮挡页签文字，别改 44px 地板。
   - 判据：767/768 两档全过；条子溢出时有提示元素且不压文字；不溢出时无提示。
5. **P1277 窄屏两行头占正文高度：小屏首屏可见行数**
   - 做：量 320×568 与 667×375 下打开「账本」「图鉴」时正文区可见高度与首屏关键行数；若首屏只剩 ≤1 行，适当压缩头部垂直内边距（保持 44 地板与两行形态）或让 `.modalbody` 可多看到一行。
   - 判据：probe 报出改前/改后的「正文可见高度 + 首屏可见行数」；两档都不比改前差。
   - 属测量+小修（不必须把行数拉满）。

## 二 交付判据

a. 五条各有 probe 判据（mb69_probe.py 每档 `--mutate` 至少一条能证明判别力：如去掉 resize 监听 / 恢复 snap / 去掉 title / 去掉提示 / 拉大头部 padding 必红）
b. 回归：mb65_probe 35/35（含它自己的 mutate head）、mb52 18/18、mb54 21/21、mb55 11/11、mb62 18/18、mb27b 19/19、framediff 30/30（若动了 `.mtabs`/`.modalhd` 使 375 画面变则按规矩重存并写明）、`copy_gate`、字体缺 0
c. tsc 0 · vitest 全量 · build
d. 四种子逐位不变

## 三 交付物

- 代码 + 单测 + probe + 红样 + `docs/批MB69-面板头小尾巴-2026-12-18.md`（五条逐条：现状/改法/判据/读数/未做的）
- 分支 commit（别 push main）、自停端口、回执五段式 + commit sha + 树是否干净

## 四 别做的事

不改 sim、不改 ACCEPTANCE/ledger、不改 main.ts、别跨窗、别自建窗、不删判据变绿。
