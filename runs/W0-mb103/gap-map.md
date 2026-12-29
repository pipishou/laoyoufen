# MB102′ 之后剩余缺口任务地图（W0-mb103 只读审计）

- 审计对象：`D:\项目\REA\REA\重构\老友粉店`，main @ `68174b30`，审计日期 2026-12-29。
- 审计方式：只读源码 + 只读证据文件 + 只读 preview `http://localhost:4267/`（HTTP 200）。**未运行 build / vitest / 四种子 / 长跑门 / 任何探针**；文中所有「已过」均引自仓库里已落盘的日志与证据文件，不是本次新跑的结果。
- 工作树注意：审计时 `git status` 有**他人未提交改动**（`game/src/ui/classic-v5-deep.css` 现 12490 B / HEAD 为 6041 B；`game/src/ui/panels.ts`、`game/src/ui/panels/collection.ts`；新增未跟踪 `game/tools/mb103-deep.test.ts`、`game/tools/mb103-manual.test.ts`；`runs/W0-mb103/`）。这批改动属于 P1446 修复与 deep CSS 补丁的进行中状态，**不能当成已验收**；本文件对 P1434 的判断以 MB102′ 已提交证据（`runs/W0-mb102/recheck-after.md`）为主，并在必要处标注「当前工作树」。
- 证据口径：`game/data/evidence/mb102-2026-12-29/`、`runs/W0-mb102/`（`recheck-after.md` 145 行、`recheck-after.json`、`mb102-probe-final.log`、`fix-after.json`、`portrait-tabs-after-{360,390,412}.json`、`portrait-after-*.png`）、`docs/ACCEPTANCE.md` §119–122（L3288–3507）、`docs/批MB102-广西像素风-2026-12-29.md`、`runs/mb89/`、`docs/12. 参考：素材与美术来源.md`、`docs/设计/统一视觉-2026-12-27/06-广西像素风-V6-研究卡.md`。

## 0. 总览（先看这张表）

| 缺口 | 一句话 | 本批能否做 | 优先级 | 建议切片 |
| --- | --- | --- | --- | --- |
| P1446 | 手册首次展开→被标已读→整页重画→`<details>` 收起 | 已在做（他窗）；本审计只给验收判据与补测点 | P0（进行中） | 验收补强：p04 增加「展开后仍 open」 |
| P1434 | 七页签深页已补一轮，低对比 + 旧沙色点线 + 设置/月报/日结/数据面板仍有残留 | **能**（CSS-only 收口） | P1（本批最值） | 切片 A |
| P1433 | 竖屏操作区/七页签已做；画布正文整数倍缩放、真竖屏版式、360/390/412/667 复测未齐 | **部分能**：本机矩阵复测+固化能；真竖屏版式/整数倍缩放需设计拍板；云真机不能 | P1 | 切片 B |
| P1432 | classic 仍是 DOM 皮肤，不是 V6 画布账页 | 不建议本批做；需**单独立项** | P3（长期） | 只做拆解图，不写代码 |
| P1445 | classic 无「今日牌」真实数据源 | 只读可行性 spike 能做（不改 sim）；真接入=产品决策 | P2 | 备选切片 D |
| P1431 | 灶台四料手操在真实日循环无玩法入口 | **不能**；无既有动作可接，不造假按钮，需产品拍板 | P3（阻塞） | 无 |
| P1436 | 真机/多浏览器：本机 Chromium 8 档 + WebKit 5 档脚本在；真机不能 | **部分能**：脚本回归能；真机诚实 not_run | P2 | 切片 C |
| P1437 | 代码绘制像素资产边界：未来专业素材 manifest 字段与第三方素材红线 | 能写 schema + 校验草案；专业素材本身不能 | P3 | 文档/工具切片 |
| MB89′ IT-15 | 真人验收（三人×两天） | **本批排除，不能**（无真人设备） | 排除 | 只列所需原始记录 |

---

## 1. P1446 · 手册首次展开被标已读刷新收起

### 现状
- 代码路径：`ui/panels.ts` 的 `wrap.addEventListener("toggle", …, true)`（当前工作树 L447–468）。首次展开 `<details data-manual=…>` 时，`det.open` 为真；旧逻辑在此时调用 `actions.readManual(id)` → `state.collection.manualsRead` 变化 → `renderPane` 的 collection key 变化（旧 key 只含 `manualRead(s).length`，不含展开态）→ `body.innerHTML = html` 整页重写 → 新 `<details>` 没有 `open` 属性 → 刚展开的手册**立刻收起**。表现即「点一下展开，一眨眼又收起来了」。
- 同文件还包了两类 `<details>`：`data-beatfold`（三拍那段首次展开才填）与 `data-manual`（手册）；`data-beatfold` 分支 `return` 较早，不受影响。
- `ui/panels/collection.ts` 的 `collectionHtml(s)` 输出 `<details class="mpage" data-manual="…">`（17 条），不含 open 还原。
- 当前工作树已出现他窗的修法（**未提交，不能算过**）：`openManuals` 模块级 Set；`toggle` 里先 `openManuals.add/del` 再决定是否 `readManual`（L459–467）；collection key 追加 `[...openManuals].sort().join(",")`（L604）；`collectionHtml(s, openManuals)`（L607）。新增测试 `game/tools/mb103-deep.test.ts`、`game/tools/mb103-manual.test.ts`。

### 能否本批做
- **P1446 本身：他窗已在本批做**，本审计不重复改。本批**必须补的验收点**：现有 `mb102_probe.py` 的 `p04_manuals_all_44px_and_click_marks_read` 只断言 `readBefore 0 → readAfter 1` 与 17 个 summary 高度 ≥44px，**没有断言展开后 `<details>` 仍 `open`**——所以 P1446 的 bug 在 MB102′ 是 **15/15 true 漏过**的；只改 panels.ts 而不补一条「展开后仍 open」的探针断言，等于没有门。

### 具体文件入口
- `game/src/ui/panels.ts:447-469`（toggle 捕获监听）、`:603-607`（collection key 与 `collectionHtml` 调用）、`:619-623`（`body.innerHTML = html` 重画点）。
- `game/src/ui/panels/collection.ts`（`collectionHtml(s, openManuals?)`、`<details class="mpage" data-manual>` 输出）。
- `game/src/sim/manual.ts`（`manualRead(state)`、`readManual`）。
- 测试：`game/tools/mb103-manual.test.ts`（他窗新建）。
- 探针：`tools/gate/mb102_probe.py` 的 `p04_*`（需要加 `openAfterExpand`）；或本批新探针 `tools/gate/mb103_probe.py`。

### 验收判据
1. 单测（vitest，`--no-file-parallelism`）：手动派发 `toggle` 后 `details.open === true`；`manualRead` 计数 0→1；再点一次收起→计数仍 1；再展开→计数仍 1（不重复累加）；`collection` 面板在其它 state 变化重画后，原先展开的 `data-manual` 仍 `open`。
2. 探针（真界面）：打开图鉴 → 点第 1 本手册 summary → 立刻（100ms 内）再量：`details.open === true` 且 `mread` 记号出现；`readCount` 0→1；再点收起 → `open === false`、`readCount === 1`。
3. 回归：`mb102_probe.py` 原 15 条仍全 true（尤其 p04 的 17 个 summary ≥44px 与 `collection` 无横向溢出不能回退）。
4. 只动 UI；`npm run -s probe:standin` 四种子**逐位不变**（界面批）。

### 风险与需拍板
- `openManuals` 是模块级 Set：切 pane（`closePane`/切皮肤/重开）时是否清空、会不会在 V5 皮肤下残留旧 id——要在单测里钉住。
- 刷新页面/读档后默认全部收起（合理，不要求持久化）；不要为了「 remembers open」去改存档结构（会牵动存档版本与四种子）。
- `data-beatfold` 那条 `return` 早退的分支不要被顺手改坏。
- 无需拍板（bug 性质）。

### 优先级
P0，进行中。本审计的增量价值只在于：「现有 p04 检测不到该 bug，必须补『展开后仍 open』断言」。

---

## 2. P1434 · 七页签内页补了一轮之后，还剩哪些旧色/低对比

### 现状（MB102′ 已落盘证据 `runs/W0-mb102/recheck-after.md` + 本审计读 `hud.css`/`classic-v5-deep.css`）
已做（MB102′，15/15 true）：桌面 1440×900 七页签（配方/员工/店铺/手艺/比赛/图鉴/账本）外框统一 V5 米纸 `rgb(251,240,205)` + 3px `#171820` + 硬影 `6px 6px 0 #352224`，标题 `badHeads=0`（d01–d03）；图鉴三件（`.cchip`、`.tcard`、`.trow2 .twhat`、`.mcell`、`.mpage`、`.tgname`）已换皮（d04）；配方 `.beatbtn.off` 已 V5（d05）；年度结算 `.report` 已 V5（d06）；`sechint` 现存 1.49:1 极低（recheck-after.md L49 建议记缺口）。

**仍残留（按类型分，全部有实测定位）：**

| # | 位置 | 残留内容 | 实测值 |
| --- | --- | --- | --- |
| A1 | `.sechint`（图鉴/比赛/店铺的段内提示） | 旧浅沙字 `#d7c59f` on `#fbf0cd` | **1.49:1**，全仓最低；deep 清单无 `.sechint` 规则 |
| A2 | `.mmap .mcell.lock b` | `opacity .7` 后正文墨色 | 3.09:1（< AA 4.5） |
| A3 | `.tcard` 锁态 | `opacity .75` | 3.68:1（< AA 4.5） |
| A4 | `.mpage summary` 未读态 | `opacity .85` 的 `#7a4a36` | 7.57:1（过 AA 但靠透明度，非显式色） |
| B1 | 配方 `.lrow` | `border-bottom: 1px dotted rgba(195,173,132,.75)` | 旧沙色点线（hud.css:1270） |
| B2 | 员工/店铺/比赛/账本 `.lrow`、`.empty2` | `1px dotted rgb(201,162,107)` | 旧沙色点线（hud.css:618 `.cust`、:1588 `.empty2` 等） |
| B3 | `.nrow2.locked` ×12 | `1px dashed rgb(201,162,107)` | 旧虚线 |
| B4 | `.mpage` ×17 | `1px dashed rgb(201,162,107)` | 旧虚线（与手册条目同屏） |
| B5 | `.tcard` 锁态 | `2px dashed rgb(201,162,107)` | 旧虚线 |
| C1 | `.shopmap`（店铺页地图） | 深底 + `box-shadow: rgba(47,33,24,.35) 4px 4px 0`（旧软投影）；`.sm` / `.smlegend .smk` `inset -2px -2px 0 rgba(90,70,50,.18)` | 未 V5（recheck D5；hud.css:2545/2553/2591） |
| C2 | 手艺树 `.ptree .pc` | `box-shadow: rgb(217,199,160) 3px 3px 0`；`.pc.blk` border `rgb(201,162,107)` opacity `.62` | 未 V5（recheck D8） |
| C3 | `#topbar` / `#bottombar` | `box-shadow: 0 3px 0 rgba(195,173,132,.6)` / `0 -3px 0` 同 | hud.css:127/820，静默残留（不在 deep 清单） |
| D1 | `.settlebar` / `.settleack`（收摊结算条） | `background: var(--paper,#f6efe0)` / `var(--wood,#c9a06a)` | 只有 var fallback；V5 是否覆写 `--paper/--wood` 决定实际色，**未量**（hud.css:2076/2096） |
| E1 | **设置弹窗** `#hud .prefmodal .prefbox/.prefrow/.prefval/.prefhelp` | 旧纸色 + 虚线；`role=dialog` 独立于 `.modal .pane` | deep 选择器 **0 条**命中（hud.css:3091–3112、3203–3206、3291；hud.ts:1528） |
| E2 | `hud.css` 整体旧硬编码 | `rgba(195,173,132,…)` 共 5 处、`rgba(36,28,20,…)` 多处、`#f6efe0`/`#c9a06a` fallback | 见上 |

**尚未逐元素普查、必须盘点后才能定论的子屏（不建议本批拍脑袋改）**：
- 设置弹窗内部（`.prefmodal` 整体）：开关行、`.prefval.off`、帮助/复位行、语言切换。
- 收市/日结 DOM 外壳（`pixelV5.ts:157` `paintPixelV5Evening` 画的是 canvas；`.settlebar/.settleack` 是结算确认条还是日结条需确认）。
- 月报：`.report` 只在 `state.pendingReport` 真时渲染（recheck 用 `window.__laoyou.state` 注入 `pendingReport={year:1,…}` + `__laoyou.refresh()` 触发，非自然月底）；月度小结算与年度报告是否同一 DOM 需查 `panels/ledger.ts`。
- 数据面板：账本月度累计、店铺数据段（`shop-sections-a/b.ts`）、`staff` 的 roster resting、`contest` 全表、`beat` 面板其余元素（`.beatbtn.off` 已 V5，其余未抽）。
- `ui/panels/` 模块清单：`beat, collection, contest, dispatch, ledger, perk, recipe, recipe-boxes, shop, shop-sections-a, shop-sections-b, staff, shared, types`。
- 横屏 844×390 下 `recipe` 首开 `modalbody scrollWidth 1498 vs clientWidth 1494`（**+4px 横向溢出**，其余 6 个 pane 无，recheck-after.md）——属 P1434 尾项也是可顺手修的 P1 小虫。
- 说明：recheck-after.md 的竖屏基线（`.trow2` 溢 49.4、`modalbody` 627 vs 554、summary 21px）是 MB102′ 修 P1–P4 **之前**的数字；修后以 `mb102_probe` p01–p06 为准（390 档已无溢出、summary 44.67）。

### 能否本批做
- **能，且是本批性价比最高的一条**：纯 CSS 收口（`classic-v5-deep.css` / 新 `classic-v5-deep2` 或补进 deep），不动 sim、不动 DOM 结构、四种子不改。
- 范围要收紧成 2 个可验收包：
  - **P1434-a（低对比 + 旧点线/硬边）**：A1–A4 改到显式色且 ≥4.5:1；B1–B5 点线/虚线改 V5 实线（或统一为 V5 口径的硬边），C1/C2/C3 换 V5 阴影/边框口径；只动颜色/边框/阴影/透明度。
  - **P1434-b（设置弹窗 + 结算条 + 横屏 +4px）**：给 `#hud .prefmodal` 加 deep 规则（`.prefbox/.prefrow/.prefval/.prefhelp/.prefreset`），量 `.settlebar/.settleack`，修横屏 recipe 首开 +4px。
- 盘点类工作（月报/日结/数据面板逐元素）**本批只做枚举 + 截图证据**，发现的新残留记 P1447 起的新号，不趁手扩大改动面。

### 具体文件入口
- `game/src/ui/classic-v5-deep.css`（现 12.5 KB，工作树被他人改过；deep 选择器模板 `html[data-classic-skin="v5"] #hud .modal .pane[data-pane="X"] …`）。
- `game/src/ui/classic-v5.css`（20 KB；var 覆写、`.classic-v5-bg`、手机横屏 315–352 行、竖屏 `[data-stage=portrait]` 30–60 行）。
- `game/src/ui/classic-v5-portrait.css`（7.5 KB，唯一 `@media (orientation:portrait) and (max-width:640px)` 块）。
- `game/src/ui/hud.css`（136 KB，旧色硬编码出处：1270/1588/618/2545/2553/2591/127/820/2076/2096/3091–3112）。
- `game/src/ui/hud.ts:1528`（设置弹窗 `#hud .prefmodal` 打开点）。
- 面板 DOM：`game/src/ui/panels/collection.ts`（`.sechint`、`.mcell.lock`、`.tcard`、`.mpage`）、`panels/recipe.ts`、`panels/staff.ts`、`panels/shop*.ts`、`panels/contest.ts`、`panels/ledger.ts`、`panels/perk.ts`、`panels/beat.ts`。
- 探针：`tools/gate/mb102_probe.py`（d01–d06 的写法可复用：`getComputedStyle` 抽 bg/color/border/shadow + 对比度计算）→ 新 `tools/gate/mb103_probe.py` 或 `mb102_probe.py` 的 d07+。
- 证据：`runs/W0-mb102/recheck-after.md`、`recheck-after.json`（其中 D1–D8 的原始色值与行号）。

### 验收判据
1. 探针在 classic V5 皮肤、1440×900 下对**列出的每个选择器**抽 computed style：
   - 对比度：`.sechint`、`.mcell.lock b`、`.tcard`（锁态）文本/底色 ≥ 4.5:1（AA）；`.mpage summary` 不靠 opacity 压字（或 ≥7:1）；`hud.css` 硬编码 `rgba(195,173,132,*）` 在 classic V5 下 computed 不出现（除不属于 classic 的 arena 规则）。
   - 边框/阴影：`.lrow`、`.empty2`、`.nrow2.locked`、`.mpage`、`.tcard` 的 `borderStyle` 不再是 `dotted`/`dashed`（或统一 V5 实线+硬影）；`.shopmap`/`.ptree .pc` 的 shadow 为 `#352224` 系硬影、不是 `rgb(217,199,160)` / `rgba(47,33,24,.35)`。
2. 设置弹窗：打开设置（可编程点 `#hud .prefmodal` 入口或 `[data-act]`），抽 `.prefbox` bg/border/shadow = V5 米纸/3px `#171820`/硬影；`.prefrow` 不再虚线；`.prefval` 用 V5 变量；`.prefhelp` 对比度 ≥4.5。
3. 横屏 844×390：`recipe` 首开 `modalbody.scrollWidth - clientWidth ≤ 1`（现在 +4px）。
4. 盘点输出：`.report`（月报/年度）、日结/收市 DOM、账本月度累计、店铺数据段、staff roster resting、contest 全表各有一张截图 + 一行结论（已 V5 / 残留 X → 新 P 号），**不写「无残留」除非实测**。
5. 回归：`mb102_probe.py` 15/15 仍 true；`mobile_probe.py` 手机档 `overflow` 不为真；四种子逐位不变。
6. 防回退：deep CSS 里写死像素/硬影不引 `!important` 滥用到 V6 源（V6 是样板，不在产品）。

### 风险与需拍板
- **与 P1446 他窗改动的冲突**：`panels.ts`/`collection.ts`/`classic-v5-deep.css` 都在被他人改；本批做 P1434 必须**等 P1446 落地后 rebase**，不要并发改同一批文件（`panels/collection.ts` 是 P1434-E1 `.sechint` 的 DOM 输出方）。
- 视觉口径需拍板：旧点线/虚线是否**全部**改实线（`mpage` 的虚线是「手风琴边界」，改成 V5 实线+硬影后与 d01 外框会不会太重）；建议「同页只保留一种硬边语言」，由界面负责人/老板在截图对比后拍。
- `.mcell.lock b` 与 `.tcard` 是**故意压暗表示锁定**，直接拉满对比会失去锁定语义——需拍板：用「锁图标 + 文字仍 AA + 底色变灰」替代 `opacity`。
- 设置弹窗是 `role=dialog` 独立模块，改它不影响画布舞台，但**键盘焦点环/滚动**仍需 `mobile_probe` 的 `input_font`/`tap_floor` 回归（设置里有输入）。
- 月报/日结靠注入 `pendingReport` 才现形——探针注入是读 `window.__laoyou.state` 再 `__laoyou.refresh()`，属只读调试出口（debug_exit_gate 白名单内），**不得**为了截图改生产入口。

### 优先级
**P1（本批最值）**。

---

## 3. P1433 · 手机横屏三栏 & 竖屏操作区已做，剩余三块

### 现状
**已做（MB102′，15/15 true，证据 `mb102-probe-final.log`）**：
- 竖屏 390×844：`p01` 舞台 390×843.7、scale 0.6771、顶栏实时 pill 89.2×44、步骤条 4 步 V5 色（`#e8b24c` / `#fff3d2`）、chip 21 个；`p02` 七页签各 44×44、字号 20.68、`rightEdge 378.5 < 390`，逐个点开 7 个 pane；`p03` 图鉴图例换行、`mbRight 382.6`、`mbOx=false`；`p04` 17 本手册 summary `minH 44.67`；`p05` 重开按钮 72.2×44.7 与 `.lmeta` 同行；`p06` staff/contest 按钮 `minW 44.67`、`minH 43.99`（容差内）。
- 横屏 844×390：`p08` 舞台 844×390、`portraitMQ=false`、dock `strip`、`.left block`、`docSW 844`；perk 弹窗 654.3×383、4 列 16 个、无溢出（`ox=false`）；`d06` 年度结算 V5。
- 作者侧追加复测（**非门**）：`runs/W0-mb102/portrait-tabs-after-{360,390,412}.json`（360×740 scale 0.625 / 390×844 0.6771 / 412×915 0.7153，均 `errs:[]`）+ `portrait-after-{360,390,412}.png`、`portrait-after-recipe-*.png`。

**剩余（三条，性质不同）**：
1. **画布正文缩放**：classic 的店内像素画是 `pixelV5.ts:178` `paintPixelV5ClassicBackdrop` 画的 **720×450（16:10）** canvas（`drawShopBase` + 暗化 `rgba(13,17,23,0.26)`，**画布内无文字**，文字全是 DOM）。它在舞台被 CSS 拉成：横屏 1024×768 = **1.4222×**（非整数）、手机横屏 844×390 用 `object-fit:cover`（裁切 + 非整数）、竖屏 `[data-stage=portrait]` 按宽 contain 贴顶 = `vw/720`（390→**0.5417×**、360→0.5、412→0.5722，只有 360 恰好 0.5 是半整数）；`image-rendering: pixelated` 只是缓解不了非整数缩放导致的像素宽窄不一。**「画布正文」若指 720×450 底图=店景像素画；若指正文文字，则文字实际是 DOM（需 owner 确认术语，别改错对象）**。
2. **竖屏版式**：现在不是「真竖屏重排」，是「把 568/576 逻辑宽的设计按 `viewportSize()` 重算舞台 + `classic-v5-portrait.css` 的 6 组补丁（步骤条/菜品更多/chip/实时 pill/目标条/弹窗页签/图鉴换行/手册与店铺 restart 的 44px）」。舞台逻辑宽恒 576、高 `576*vh/vw` 夹 [576,1344]（`ui/viewport.ts`：`STAGE 1024×768`、`PORTRAIT_W=576`、`stageKindFor = vh>vw && vw<768`）；竖屏信息架构仍是横屏设计的缩放，面板仍是「顶栏 + 舞台 + 底部 dock 折叠条」，没有纵向重排。
3. **360/390/412/667 云复测**：360/390/412 的**竖屏**已在 MB102′ 由作者脚本各跑过（tabs + 主屏），**但没进门**；**667×375（SE 横屏）在 MB102′ 未复测**（MB99 只量过 667×375 舞台、HUD 未重测）；375×667 竖屏、740×360、768×1024、412 横屏都未在 MB102′ 覆盖。**云真机本机不能做**（无云真机账号/设备；Playwright 设备描述符是模拟视口，不是真机——`iphone_flow_probe.py` 文件头自述「不是真机：iOS visibilitychange/内存回收/双指缩放/输入法弹起无法复现」）。

### 能否本批做
- **1（整数倍缩放）**：属画布像素口径，牵动 `classic-v5.css` 的 `object-fit:cover` / 竖屏 contain 与 `viewport.ts` 舞台，**需设计拍板**（是「整数倍缩放 + 留边」还是「按原比例 cover 裁切」）；本批不做，写清 ROI：改了会影响 `d05/d06` 与帧差基线（`framediff_probe` 基准要重存）。——归到 P1432 一族。
- **2（真竖屏版式）**：需 UI 设计（信息架构）→ **拍板后再做**，本轮不做；本批只写清现状与不该碰的原因：`classic-v5-portrait.css` 已把「可读可点」补到 44px/AA 基线之上，重排会掀掉 `p01–p08` 全部断言。
- **3（本机矩阵复测 + 固化进门）**：**能**，这是 P1433 本批唯一该做的切片（切片 B）：把 360×740、390×844、412×915 **竖屏**与 844×390、667×375（、740×360）**横屏** 纳入一支探针（扩 `mb102_probe.py` 或在 `tools/gate/mb103_probe.py` 里复用它的断言），并保留「云真机/真机未测」的诚实标注，不写进「已验真机」。

### 具体文件入口
- `game/src/ui/viewport.ts`（`STAGE`、`PORTRAIT_W=576`、`stageKindFor`、`viewportSize`、`bodyPadding`、`--stage-scale`、`:240` 写变量）。
- `game/src/main.ts:184`（resize/orientation 监听挂载点，先于 Phaser）。
- `game/src/ui/classic-v5.css:30-60`（`.classic-v5-bg` 横屏 cover / 竖屏 contain、`pixelated`）、`:315-352`（手机横屏 `orientation:landscape, max-width:1023, max-height:500, pointer:coarse` 的大屏字号 `--t-0..5`）。
- `game/src/ui/classic-v5-portrait.css`（全文，6 组竖屏补丁）。
- `game/src/ui/hud.responsive.css:23`（`--tap-min: calc(44px/var(--stage-scale))`）、`:49`（`transform: scale(var(--stage-scale))`）。
- `game/src/ui/pixelV5.ts:178` `paintPixelV5ClassicBackdrop`；`game/src/ui/pixelV5.ts:146`（`paintPixelV5Live`，V5 卡面）；`game/src/ui/pixelV5.ts:200` `paintPixelV5Deck`。
- 探针：`tools/gate/mb102_probe.py`（4 视口：1440×900 / 390×844 竖屏 / daily / 844×390 横屏；`p01–p08`、`d01–d06`）；`tools/gate/mobile_probe.py`（`DEVICES` 6 竖 + `LANDSCAPES` 2 横）；`runs/W0-mb102/portrait-tabs-after-{360,390,412}.json`（可直接改成探针断言）。

### 验收判据
1. **本批矩阵探针**（本机 Playwright，Chromium）在 `http://localhost:PORT/` 上至少 6 档：竖屏 360×740、390×844、412×915；横屏 844×390、667×375、740×360。每档：`documentElement.scrollWidth - innerWidth ≤ 1`；`#stage` 实际盒在视口内；七页签全部 `getBoundingClientRect` 在视口内且 `w,h ≥ 44`（横屏按 `--tap-floor` 口径 × stage scale 折算，与 `mobile_probe.py` 的 `tap_floor` 一致——**口径只认 `tools/gate/tap_floor.py`**）；手册 summary `minH ≥ 44`；图鉴/配方首开弹窗无横向溢出（`sw-cw ≤ 1`）；`pageerror 0`。
2. 竖屏三档加测：主屏步骤条 4 步 V5 色、`pill` 可点且 `h≥44`、`p04` 手册展开后仍 `open`（与 P1446 验收合）。
3. 667×375 横屏额外量：舞台实际盒（预期 667×375 或 `500×375` 类 4:3 居中，需实测后填）、dock 折叠/展开高度、perk 4 列是否仍无溢出——如实填实测值，不写「应该」。
4. 证据落 `game/data/evidence/<slug>/` + `runs/W0-mb103/`（json + 截图）；报告里明写「Chromium 模拟视口，非真机；云真机/真机未做（P1436）」。
5. 回归：`mb102_probe.py` 原 15 条、`mobile_probe.py` 8 档、`iphone_flow_probe.py` 5 档全绿（见切片 C）；四种子逐位不变。

### 风险与需拍板
- **口径拍板**：「画布正文」指 720×450 店景底图还是 DOM 文字（两者改法完全不同：前者动 `classic-v5.css`/画布内部分辨率，后者是 `hud.css` 字号）；本审计按底图理解并已量出缩放倍数，**请 owner 确认**。
- **整数倍缩放是设计决策**：整数倍（0.5×/1×/2×）在 390/844 上会留边或裁切，且会改帧差基准（`framediff_probe.py` 需 `--save-baseline` 重存）；建议列为 P1432 立项内的一节，不在本批顺手改。
- **真竖屏版式重排** 会掀 `p01–p08` 与 `d05/d06`，需设计稿；建议先出「竖屏信息架构」docs 设计稿。
- **云真机**：本机无账号；真机结论只能来自 MB89′ 的真人记录（IT-15），不能用 Playwright 冒充。
- `667×375` 的 `pointer:coarse` 媒体查询在 headless Chromium 用 `hasTouch`/设备描述符才会命中——复测时必须用 `playwright` 的 `devices[...]` 或 `has_touch=True`，别用桌面鼠标上下文假测（否则横屏规则不生效，白测）。

### 优先级
**P1（本批切片 B）**。

---

## 4. P1432 · classic 仍是真 DOM 皮肤，不是 V6 画布账页

### 现状
- classic 现状 = **DOM 为骨 + V5 背景画布为皮**：`#hud` 由 `ui/hud.ts` 驱动、`hud.css` 136 KB + `hud.responsive.css` 73 KB + `mobile.css` 49 KB + `panels-mobile.css` 5.6 KB + `type-scale.css` 8.3 KB 定义；classic 只多一层 `classic-v5-bg`（720×450 的 `paintPixelV5ClassicBackdrop`，只做静态背景，不读存档、不接收点击，注释明写 classic 的模拟与所有 DOM 控件仍由 `ui/hud.ts` 负责）+ `classic-v5.css` 20 KB + `classic-v5-deep.css`（HEAD 6 KB / 工作树 12.5 KB）+ `classic-v5-portrait.css` 7.5 KB。**全部交互、焦点、键盘、读屏、输入法、滚动都在 DOM**。
- V6（`docs/设计/统一视觉-2026-12-27/06-广西像素风-V6-研究卡.md`）只是**研究卡/样板**：六屏 `select/live/workbench/library/cook/evening` 全 canvas，页脚自己写明「金额与数值是样张并在页脚声明；不接存档」「所有按钮只是视觉，不接游戏逻辑」（L49、L90）；a11y 只到「canvas 有中文 aria-label、顶部导航有 focus-visible」，D-10 自评「部分：画布内标签激活态、workbench 交互没有屏幕阅读器/键盘等价」（L95）；L110 明说若老板认这版，下一步先落 workbench（classic）共用 V5 壳，**必须真的接 `ui/hud.ts`/`hud.css` 与 `flow/shell.ts` 的既有 DOM/事件，不能旁挂样板壳**。
- 所以「classic 是 DOM 皮肤」不是 bug，是当前两条渲染路线并存的现实：V5 皮肤（classic）= DOM；V5 真画布 = `flow/shell.ts` 的 `act === "morning"|"cards"|"running"|"evening"`（`shell.ts:132-133`，`paintPixelV5Live/Cards/Deck/Evening`，`pickCards` 只在 V5 路线 `shell.ts:364` 出现）。V6 是第三条（更远的）样板。

### 能否本批做
- **不能也不应本批做**（用户要求里也明确「不要建议本批大重写」）。**需要单独立项**（建议名：`MB-UI-统一` 或 `P1432-画布账页-立项`），本批只交这张拆解图 + 风险清单 + 判据，供老板拍「做 / 不做 / 只做哪一屏」。

### 拆解步骤（若立项后，按可回退的小步走，不一次性重写）
- **S0 冻结可达性基线**（1 天，不改代码）：把 classic 现有「键盘 Tab 序、焦点环、读屏文本、输入法、≥44px 热区、照片/文案无量」写成清单（来源：mb102/mobile_probe 现有断言 + 手工清单）。**这是 V6 样板 D-10 的短板，必须先定量**，否则 canvas 化即 a11y 倒退。
- **S1 只读视图模型适配器**（纯函数，不改 sim）：`classicViewModel(state): { todayCards, shopStatus:{waiting,eating,regulars}, fireLevel, stepHint, dishName, revenue… }`。数据全从现有 `GameState` 取：牌走 `flow/cards.ts` 的 `CARDS/cardAvailable/pickCards/cardLockText`（**只读，不改发牌**）；店况走 `state` 现有字段（客人/碗数/现金/满意度），**不新增 state 字段**。产物：一份 JSON 快照 + 单测（四种子逐位不变）。这步即使不做 V6 也有用（P1445 的只读「今日牌」即吃它）。
- **S2 DOM 先吃适配器**（玩家零变化）：classic 的顶栏/步骤条改从 `classicViewModel` 渲染，DOM 结构不动、样式不动；跑 `mb102_probe` 15/15 与四种子（应全绿、逐位不变）。这一步证明「数据源」和「渲染器」解耦。
- **S3 单屏画布渲染器试点（默认关，flag 掉）**：选**最独立的一屏**（建议 `evening 收市晚报` 或 `library 牌库`，不选 `live/workbench`——它们交互最密）。渲染器吃 `classicViewModel`，画布只画不改状态；点击仍走回 DOM 热区（上层透明 DOM 按钮），渐进替换；保留「无 canvas 时回落到 DOM」分支（P1435 仍开）。
- **S4 逐屏迁**（`select → live → workbench → library → cook → evening`，每屏一 PR）：每屏迁完保留切换开关（`?canvas=1` 或 config），旧 DOM 不删，直到 N 屏稳定后再退役。
- **S5 退役旧样式**：`hud.css` 等 136 KB 按屏拆分、删死规则；**只有此时**才动帧差基准与全部 DOM 选择器探针（mb102/mobile/iphone 都依赖 `.modal .pane[data-pane]` 等）。
- 全程：四种子逐位不变（纯界面）；`framediff_probe` 每屏重存 baseline；`eye_gate`/`copy_gate` 重跑；每屏一个 `tools/gate/<批>_probe.py`。

### 具体文件入口（现状锚点）
- `game/src/ui/hud.ts`（classic 主控；`:1528` 设置弹窗；`_finishView` 在 `:1869` 附近，以当前文件为准）；`game/src/ui/hud.css`（136 KB）；`hud.responsive.css`（73 KB）；`mobile.css`（49 KB）；`panels-mobile.css`（5.6 KB）；`type-scale.css`（8.3 KB）。
- `game/src/ui/classic-v5.css`、`classic-v5-deep.css`、`classic-v5-portrait.css`。
- `game/src/ui/pixelV5.ts`（`paintPixelV5ClassicBackdrop:178`、`paintPixelV5Live:146`、`paintPixelV5Deck:200`、`paintPixelV5Evening:157`、`pixelV5DeckRows:187`）；`ui/pixelV5Art.ts`（1897 行，全部像素画代码绘制，`drawShopBase:1420` 无文字）。
- `game/src/flow/shell.ts:132-133`（V5 act 路由）、`:364`（`pickCards` 仅在 V5 路线）、`:418`（老存档 `patchMorning`）。
- `game/src/flow/cards.ts`（`CARDS:82`、`cardById:246`、`cardAvailable:250`、`pickCards:294`、`cardLockText:360`）。
- `docs/设计/统一视觉-2026-12-27/06-广西像素风-V6-研究卡.md`（L46–49、L75–95、L110）；`shots-guangxi-v6/*.png`（样板截图）。
- `docs/24. 手机适配设计.md` §十二（canvas 512×384 缩放口径表）。

### 验收判据（可行性门槛，不是本批验收）
- S0：a11y 清单覆盖「键盘可达/焦点可见/读屏可读/触达 ≥44px」四类，缺一不立项。
- S1：`classicViewModel` 是纯函数（无 DOM、无 `Date.now`、无 `Math.random` 新增随机源），单测固定 state 输入→固定输出；四种子逐位不变。
- S2：DOM 吃适配器后 `mb102_probe` 15/15、`mobile_probe` 8 档、`iphone_flow_probe` 5 档全绿，截图与 MB102′ 对比 diff 为 0（或仅预期文案）。
- S3+：每屏切换开关可回退；单屏迁完「旧 DOM 屏」的既有探针仍能跑到（不能断崖）。
- 如有任何一屏需要改 `sim/` → 立刻停：那是产品/玩法决策，不是 UI 重构。

### 风险与需拍板
- **a11y 倒退**（V6 D-10 自评「部分」）；**回归面巨大**（所有探针都按 DOM 选择器写：`.modal:not([hidden]) .modalbody`、`.pane[data-pane]`、`.mpage`、`[data-act]` —— canvas 化后全部重写）；**phone 热区/输入法/滚动/安全区**；**像素字体可读性**（V5 研究卡已记录问题）；**两套前端分叉扩大**（现在已有 classic DOM 皮肤 + V5 canvas 两条，V6 是第三条；不立项统一就继续分叉）。
- **需拍板**：① 是否立项（建议：先只做 S1 视图模型 + S3 单屏试点，**不要**全量换 canvas）；② 试点选哪一屏；③ 是否接受「canvas 仅做展示、交互仍用透明 DOM 热区」的混合架构（推荐的折中）；④ 老板是否愿意为「像素画布统一」承担 a11y 与回归成本。

### 优先级
**P3（长期，单独立项）**。本批只读拆解，不写代码。

---

## 5. P1445 · classic 无「今日牌」真实数据源

### 现状
- **牌库/可用性/发牌 已有可复用纯函数**（`game/src/flow/cards.ts`）：`CARDS:82`（12 张牌定义：`DeckCard` 含 id/name/kind/stake/…；`prizeOf` 在 `flow/cards.ts:31` 用 `state.shop` 表，不读存档）；`cardById:246`；`cardAvailable(state,id):250`；`pickCards(state):294`；`cardLockText(state,id):360`。这些是**只读 GameState 的纯函数**（`pickCards` 按 `state.day` 确定性发 3 张，有 `baseOk` 前置：`!state.finished && !state.dayReport && state.phase !== "setup"` 等，逐行见 `:294` 起）；**没有 `Math.random` 新增随机源**（以文件为准，spike 时用固定 state 单测验证纯性）。
- **但 classic 路线从来没用它们**：`ui/hud.ts` 不 import cards（grep 0）；`pickCards` 只出现在 V5 路线 `flow/shell.ts:364`；classic 的日循环里没有「抽牌/选牌/打牌」环节，`phase` 只有 `"setup"|"prep"|"open"|"closing"`（`sim/state.ts:529`），没有 `act` 三段（V5 的 morning/cards/running/evening 只在 `flow/shell.ts` 的存档 `act` 里）。
- **V6 样板左栏「今日牌」是样张**：06 研究卡 L46、L90 明说金额/数值是样张、不接存档；牌名来自实机牌库简称，但不是真实发牌接入。
- 结论：**「能不能只读接入」= 能在工具/探针层调用 `pickCards(classicState)` 得到 3 张牌 + `cardAvailable`/`cardLockText` 得到每张的可用性/锁定原因**——类型上 `pickCards(state: GameState)` 与 classic 的 `GameState` 同型；但**前提要实测** classic 在 `phase === "open"` 时 `baseOk(state)` 为真（否则 `pickCards` 返回空或走 fallback，需在 `flow/cards.ts:294` 起逐行看）。**「只读显示」与「玩家能打牌」是两件事**：前者是 UI 展示（可做），后者需要把牌的效果接进 classic 的经济/日循环 → `sim/` 改动 + 新玩法 = **产品决策**（且四种子必变，要重跑替身基线）。

### 能否本批做
- **能做的**：一个**只读可行性 spike**（不改 `sim/`、不改存档、不进玩家可见 UI）：写 `docs/` 实验记录或 `runs/W0-mb103/` 下的工具脚本，用 classic 的真实 state 调 `pickCards/cardAvailable/cardLockText`，确认 (a) 纯性；(b) classic `open` 相位下能否出 3 张；(c) 输出 3 张牌 + stake + 锁定文本。
- **不能做的**：把「今日牌」显示进 classic UI（若牌不能打，就是给玩家一个点不动的假牌 = 虚假承诺；V6 样板正是「所有按钮只是视觉不接逻辑」），以及让牌可打（新玩法）。
- **本批建议**：把 spike 做掉（约半天，1 份测试 + 1 份短记录），但**显示/可玩两档都要产品拍板后才进产品**。所以 P1445 的产物是「可行性结论 + 决策卡 A/B/C」，不是 UI 改动。

### 具体文件入口
- `game/src/flow/cards.ts`：`CARDS:82`、`prizeOf:31`、`cardById:246`、`cardAvailable:250`、`pickCards:294`（含 `baseOk`）、`cardLockText:360`。
- `game/src/flow/shell.ts:364`（唯一使用 `pickCards` 的地方）、`:132-133`（V5 act 路由）、`:418`（`patchMorning`）。
- `game/src/sim/state.ts:529`（`Phase = "setup"|"prep"|"open"|"closing"`）、`:761`（`phase: Phase`）、`:1138`（初始 `phase: "setup"`）。
- `game/src/ui/pixelV5.ts:187` `pixelV5DeckRows(state)`（只读：`CARDS.map(card => ({id,name,kind,available,note: available ? card.stake : cardLockText(state,id)}))`）——**这就是「今日牌只读数据源」的现成形状**；`pixelV5DeckRows` 内部只读 `state`，可直接在 classic state 上调用验证。
- `game/src/ui/hud.ts`（classic 主控，需确认它持的是 `GameState` 而不是精简副本——grep 显示 `hud.ts` 首行附近类型）。
- `docs/设计/统一视觉-2026-12-27/06-广西像素风-V6-研究卡.md` L46、L90（样张声明）。

### 验收判据（针对 spike，不是 UI）
1. 单测：对固定 state（classic `phase:"open"`、`day:1`、`finished:false`、无 `dayReport`）调 `pickCards` 两次结果相同（确定性）；`pixelV5DeckRows(state)` 返回 12 行、`available` 布尔与 `cardAvailable` 一致；不抛错。
2. 在 classic 真实 state（从 `window.__laoyou.state` 只读取一份快照）上跑同一夹具，输出 3 张牌名 + stake + 锁定原因（若有），落 `runs/W0-mb103/`。
3. 若 `baseOk` 在 classic 下不全为真（例如 classic 没有 `dayReport`、`phase` 恒 `"open"` 导致 `pickCards` 走空/报错）→ 记录具体哪一行守卫失败，**结论写「需改 sim 或加 classic 分支 = 产品决策」，不硬接**。
4. 不改 `sim/`、不改存档结构：四种子必须逐位不变（若只读脚本不跑替身，可注明未跑）；`git diff` 仅新增 `runs/` 下文件。

### 风险与需拍板
- **产品决策 A/B/C**：A=只读展示（牌面 + 可用性/锁定原因，不提供点击），**风险**：玩家会问「牌为什么不能打」；B=只读 + 点击给说明（说明这是 V5 玩法，classic 不提供），**推荐度低**；C=真正在 classic 接入牌玩法（要改 `sim/`、要过四种子新基线、要设计牌效果与日循环关系），**= 新玩法立项**。建议拍板：本批只做 spike 数据核实 + 出决策卡，**不上 UI**。
- `pickCards` 是否依赖 `state.deck`/`state.collection` 等 classic 未初始化的字段：spike 里用真实 state 验证，别猜。
- 别把 `pixelV5DeckRows` 的输出当「已接入」——它只证明数据可读，不证明玩法存在。

### 优先级
**P2**（spike 小，决策大）。

---

## 6. P1431 · V5 灶台四料手操在真实日循环无玩法入口

### 现状
- **V5 样板的研究卡（06）L47 明写**：右栏「灶前 4 个方按钮（捞粉/加汤/下料/起锅）、下一步『先爆香 / 再下粉 / ↓ 看锅』」，且 L49 标注「**所有按钮只是视觉，不接游戏逻辑**」。
- **真工程里没有对应动作**：`sim/` 的日循环没有「四料手操」阶段/状态/动作。`ui/hud.ts` 的 click 路由（`data-act` 集合）里没有捞粉/加汤/下料/起锅；卡牌不是手操；`Frenzy` 是「手忙脚乱」；`shift` 是班次/人气。**没有任何既有动作可接**（不是藏着没开入口，是入口背后的玩法逻辑不存在）。
- 所以这不是「UI 没放按钮」，而是「玩法没定义」：四料手操需要新状态机（火候/汤量/配料/时机）、判定、与满意度/营收的耦合、与四种子基线的关系。任何在 classic 里加这四个按钮的做法都会是**假按钮**（点了没效果）——与用户「不造假按钮」红线冲突。

### 能否本批做
- **不能**。无既有 sim 动作可接；按用户要求「无则写『不造假按钮、需产品拍板』」。
- 本批只做：**把「为什么不能」写成可核对的证据（文件+行号）+ 决策卡**，并把 P1431 的状态从「UI 缺口」重述为「玩法立项缺口」。

### 具体文件入口（证据）
- `docs/设计/统一视觉-2026-12-27/06-广西像素风-V6-研究卡.md` L47（四个方按钮名）与 L49（明写不接逻辑）。
- `game/src/sim/`（日循环：无「捞粉/加汤/下料/起锅」四料阶段；`sim/state.ts:529` 的 `Phase` 仅 `setup/prep/open/closing`；`sim/` 内 grep 无四料动作）。
- `game/src/ui/hud.ts`（`data-act` 路由里无四料动作）、`game/src/ui/pixelV5.ts`（`paintPixelV5Live:146` 是 V5 真画布路线，不接 classic）。
- `game/src/flow/cards.ts`（牌库系统存在，但不是手操；别把它当「既有动作」硬接）。

### 验收判据
- 本批不产出产品改动，故无产品验收；验收 = `docs/`/`runs/W0-mb103/gap-map.md` 里的证据链完整且能复现（grep 命令 + 行号），并且**没有**在 classic 代码里新增任何四料按钮/假动作（`git diff` 不含 `hud.ts`/`sim/` 新动作）。
- 若未来立项，判据（提前写）：状态机单测 + 四种子**必须变**（说明新玩法真的进了替身）+ 新探针 + 新文档 + 数值校准（不归本批）。

### 风险与需拍板
- **需老板拍板**：① 是否要做四料手操新玩法（成本：sim 状态机 + 数值 + 美术 + 全套探针，约一个完整批次）；② 若做，是在 classic 的 DOM 步骤条上扩展还是随 V6 canvas 一起做（取决于 P1432 立项）；③ 不做的话，V6 样板里的四个按钮只能停留在研究卡，产品不得出现。
- 红线：**不造假按钮**。

### 优先级
**P3（阻塞于产品拍板）**。

---

## 7. P1436 · 真机 / 多浏览器

### 现状（本机**已有且能跑**的脚本矩阵，本审计只读未运行）
- **Chromium 8 档（`tools/gate/mobile_probe.py`，批 MB64′）**：`DEVICES` 6 竖屏 + `LANDSCAPES` 2 横屏。
  - 竖屏：`iphone-se3 375×667`、`iphone-13 390×844`、`iphone-13-safari 390×664`（地址栏占位 −80）、`pixel-7 412×915`、`galaxy-s8 360×740`、`ipad-mini 768×1024`。
  - 横屏：`iphone-13-land 844×390`、`galaxy-s8-land 740×360`。
  - 判据：`overflow`、`stage_fits`、`tap_floor`（≥44×28）、`input_font≥16`、`rotate`、`addressbar`、`playable`、`pageerror`、`g_source`、`--mutate font` 消融、`z_tree_assert`；设备来自 Playwright 真设备描述符 + 真视口。
- **WebKit 5 档（`tools/gate/iphone_flow_probe.py`，批 MB31′）**：`iphone393 393×844`（旧 key 不加后缀）、`iphone390 390×844`、`iphone430 430×932`、`android360 360×800`、`android412 412×915`；每档 6 条：`dock_no_cover`、`dock_present_readout`（只读数不作判据）、`vh_vs_visual`、`reload_restores`、`ledger_expand_sticks`、`no_pageerror`；接 `probe_watchdog.arm("iphone_flow")`（防挂死），默认连 `PW_URL`/`--url` 的 preview。
  - **文件头自述「不是真机」**：iOS `visibilitychange`/内存回收/双指缩放/输入法弹起无法复现。
- 另：`tools/gate/mb48c_webkit_run.py`（WebKit 393×844 跑 30 天，依赖 `__gameState/__autoplay`，7 判据，证据 `mb48c-2026-12-15`）；`tools/gate/mobile_probe.py` 之外 MB74 文档另列过 360×800/360×640 等 7 视口口径——**别把两套设备表混为一谈**。
- **MB102′ 实际只跑了 4 个 context**（桌面 1440×900、竖屏 390×844、daily、横屏 844×390），15/15 true；**没有**在 MB102′ 重跑 `mobile_probe.py` 8 档与 `iphone_flow_probe.py` 5 档（runs/W0-mb102 里也无这两支日志）。
- **真机**：当前环境无真安卓/苹果手机、无云真机服务/账号 → **真机本批做不了**；MB89′ IT-15（三名真人各两天）仍 `not_run`，`release` 状态 conditional（`runs/mb89/03-验收.md`：17 pass / 1 fail IT-19 / 1 not_run IT-15）。

### 能否本批做
- **能**：① 用现有两支脚本对当前 preview（4267，或起新的 **preview only** 端口）跑一遍回归，把结果日志落 `runs/W0-mb103/`；② 把「classic V5 竖屏 360/390/412 + 横屏 844×390/667×375」补进 `mobile_probe.py` 或新探针的一等判据（与切片 B 合并）。
- **不能**：真机、云真机、Safari 真机（WebKit 的 Playwright 模拟不等于 iOS Safari）、微信内置浏览器、输入法弹起、双指缩放、锁屏/来电中断。**必须如实标注 not_run**，不能写「多浏览器已验证」。

### 具体文件入口
- `tools/gate/mobile_probe.py`（`DEVICES`、`LANDSCAPES`、`--url`、`--mutate font`、`--slug`、`probe_tree`）。
- `tools/gate/iphone_flow_probe.py`（5 档 `DEVICES`、`probe_watchdog.arm("iphone_flow")`、`PW_URL`/`--url`）。
- `tools/gate/mb48c_webkit_run.py`（如要 30 天 WebKit 长跑，需 `__gameState/__autoplay`）。
- `tools/gate/probe_watchdog.py`（所有长探针必须 `arm`，默认 420 s，超时 `exit 97`）。
- `tools/gate/tap_floor.py`（热区口径唯一来源）。
- `tools/gate/mb102_probe.py`（4 context 的写法可复制成多视口）。
- `runs/W0-mb100..101/mobile-probe*.log`（上一次真日志）、`runs/mb89/`（IT-15 状态）。

### 验收判据
1. `python tools/gate/mobile_probe.py --url http://localhost:<preview端口>/ --slug mb103-mobile` 全档 `pass=true`，日志落 `runs/W0-mb103/mobile-probe.log`；`iphone_flow_probe.py` 5 档全绿，日志落 `runs/W0-mb103/iphone-flow-probe.log`；失败项**如实入账**（不藏）。
2. 每档 json 里 `device/viewport/ua` 落盘，证据目录 `game/data/evidence/mb103-mobile-*`（注意 `eye_gate` 清空证据目录——先跑 eye_gate 再跑探针补截图）。
3. 报告里有一节「已跑（本机模拟）」与「未跑（真机/云真机/微信内置/输入法/锁屏）」两栏，未跑项逐条列原因与所需资源（两名安卓 + 一名苹果真机、各系统版本、微信内打开、云真机账号）。
4. 不把 Playwright WebKit 写成「苹果真机通过」。

### 风险与需拍板
- 长任务卡死三件套（仓库 AGENTS §六）：超时（watchdog）+ 落盘（Tee 日志）+ 进度可观测；`job_output` 流不可信，**不要**只靠它判断。
- 后台 job 上限 10；`npx vite preview` 只听 IPv6，URL 必须 `http://localhost:PORT/`；`--strictPort` 若 4267 被占需另起端口，不要抢当前 preview。
- 8 档 Chromium + 5 档 WebKit 跑完耗时 > 单次命令超时，须拆步/落日志看 mtime。
- **需老板提供**：真机验收资源（否则 IT-15 永远 not_run、release 永远 conditional）；本批不代填。

### 优先级
**P2（切片 C）**。

---

## 8. P1437 · 代码绘制像素资产的边界 & 未来专业素材 manifest

### 现状
- **全部像素画面是代码绘制**：`game/src/ui/pixelV5Art.ts`（1897 行；`drawShopBase:1420` 画整店底图且**无文字**；文字在 `drawCardArt` 等用 `p.T`/`fillText` 绘制）；怪/牌/晚报画布 = `pixelV5.ts` 的 `paintPixelV5Live/Cards/Deck/Evening`（内部 `paint(canvas, draw)`，格子 = 480×300 一屏，V5 7 屏）。**没有任何第三方位图**；`game/public/icons/` 只有 4 个 png（对齐 `docs/12` §一「界面主体是 CSS+字体，招牌字在 `data/dish-name.ts`」；本审计未逐一核对 4 个 png 的许可，**P1437 应把「4 个 png 是什么、谁画的、许可」补记**）。
- **来源边界（`docs/12. 参考：素材与美术来源.md` §四）**：① 自己画/代码画 = 能；② **开罗原作**（`REA/逆向/_逆向上游/TheRamenSensei`）**只作对照，不进产物、不拷文件**；③ 第三方素材逐一看许可，商用不清不进；④ AI 生图可用，但需人工检查无别作角色/标识，再过 `copy_gate`。
- **现状缺口（`docs/12` §五 自认）**：**没有独立素材清单的自动校验**——新加一个 png，任何门都不会发现；也没有 manifest。
- 对照 `docs/12` §三 新增美术四步：① 定口径（1x 逻辑尺寸 / 整数倍）；② 出图存 `public/icons` 整数倍（1x/2x/4x）；③ 接界面；④ 过 `eye_gate` + 探针 + 进本表。

### 能否本批做
- **能**：给出 manifest schema + `tools/gate/asset_manifest.py`（校验：路径存在、格式/尺寸与声明一致、sha256 一致、每条有 source/license、禁止项扫描：`REA/逆向` 路径、开罗文件名、无许可 third-party）；这是纯新增工具 + 文档，不改产品。
- **不能**：引入专业素材本身（本机无素材、无采购/授权流程；且「不可复制第三方素材」是硬边界）；也不能把开罗图拿来当 manifest 示例（示例用代码绘制资产的占位条目即可）。

### 建议 manifest 字段（每件素材一条，JSON，落 `game/public/assets.manifest.json` 或 `docs/assets-manifest.json` 由立项定）
| 字段 | 说明 |
| --- | --- |
| `id` | 稳定短名（如 `shop-front-sign`） |
| `kind` | `tile` / `icon` / `sign` / `sprite` / `card-art` / `backdrop` / `font` |
| `path` | 仓库相对路径（如 `game/public/icons/xxx.png`） |
| `format` | `png` / `webp` / `avif` / `svg` / `ttf` |
| `logicalSize` | 逻辑尺寸 `{w,h}`（1x CSS px，基于 1024×768 舞台口径） |
| `scales` | 提供的倍率 `[1,2,4]` 与对应文件尺寸；**必须整数倍**（与像素整数缩放口径一致） |
| `palette` | 色板（≤N 色；V5 口径）——可选 |
| `alpha` | 是否有透明底 |
| `anchor` | 挂点 `{x,y,ox,oy}`（sprite/招牌定位用） |
| `atlas` | 若走图集：`{file, frame}`；否则 null |
| `source` | `{type: "code"|"original"|"commission"|"ai"|"third-party", author, model, date}` |
| `license` | `{spdx, file(许可文本/采购凭证路径), commercial: true|false, territory}` |
| `review` | `{by, date, noThirdPartyMarks: true, aiHumanChecked: true}` |
| `sha256` | 文件哈希（防替换） |
| `usage` | 用在哪些屏/组件（`["classic", "v5.live", "v6.workbench"]`） |
| `status` | `approved` / `draft` / `rejected` |

### 当前不可复制的边界（写死）
1. **`REA/逆向/_逆向上游/TheRamenSensei` 的任何文件、字体、贴图、UI 截图 → 不进 `game/`**；只可读作对照（该目录在实际仓库外，本仓库 `.gitignore` 之外；`copy_gate.py` 只扫文案红线，不查图片）。
2. **不得从网络/第三方游戏截图/淘宝/字体站直接取图**；商用许可不清 = 不进。
3. **AI 生图**:可作为 `source.type="ai"` 的候选，但必须 `review.aiHumanChecked=true` 且无别作角色/标识，再过 `copy_gate`（文案）+ 人工目检（图）。
4. **字体**是资产也要进 manifest（`kind:"font"`，`license.file` 必填）——目前字体（`game/public` 下）来源需补记，本审计未核。
5. 代码绘制（`pixelV5Art.ts`）也应有 manifest 条目（`kind:"code"`, `path:"game/src/ui/pixelV5Art.ts"`, `source.type:"code"`），以便未来替换专业图时逐一对照，不遗漏。

### 具体文件入口
- `game/src/ui/pixelV5Art.ts`（1897 行；`drawShopBase:1420`）、`game/src/ui/pixelV5.ts`（`paintPixelV5Live:146`、`paintPixelV5Evening:157`、`paintPixelV5ClassicBackdrop:178`、`paintPixelV5Deck:200`）。
- `game/public/icons/`（4 个 png，待核对）；`game/public/`（字体等）。
- `docs/12. 参考：素材与美术来源.md` §一/§三/§四/§五。
- `tools/gate/copy_gate.py`（只扫文案，不查图片）；`tools/gate/eye_gate.py`（截图，会清空 `game/data/evidence/<slug>`）。
- `game/data/dish-name.ts`（招牌字数据，不是位图）。

### 验收判据
1. 文档：`docs/`（或 `runs/W0-mb103/asset-manifest-schema.md`）给出上表全部字段 + 一份「代码绘制条目」示例 + 4 个 png 的盘点（是什么/来源/许可）。
2. 工具（若做）：`python -X utf8 tools/gate/asset_manifest.py` 对现状返回 0 个违规（4 个 png 若有缺字段则先标 `draft` 并如实报缺口，不伪造 `license`）；故意塞一条 `path` 指向 `REA/逆向/...` 或 `license.commercial=false` 的条目 → 必须报红（消融自证）。
3. 边界句进文档：开罗素材只对照不进产物；第三方许可不清不进；AI 图人工检查 + copy_gate。
4. 不改 `game/` 产品源码/图片；本批不新增任何第三方图。

### 风险与需拍板
- **专业素材来源需老板/法务拍板**（采购/委托画师/许可范围/署名），不是工程能定；manifest 只是把「来源/许可」变成可校验字段。
- 4 个现有 png 与字体的真实来源若查不清，manifest 只能标 `draft/unknown`，**不要编许可**。
- `copy_gate` 只查文案不查图 → 图片类素材的红线靠人工 + `asset_manifest` 校验，别指望现有门。

### 优先级
**P3**（文档/工具，不阻塞）。

---

## 9. MB89′ IT-15 · 真人验收（本批排除，列出仍需的原始记录）

### 现状
- `runs/mb89/run.json:131`：**三名不同真人各完整两天**；`runs/mb89/02-真机试玩记录模板.md`（5748 B，**空白**，不入 pass，**AI 不得代填**）；`runs/mb89/03-验收.md`：IT-15 `not_run`；`release` 状态 conditional（17 pass / 1 fail IT-19 / 1 not_run IT-15）。
- 本批用户已排除真人验收；当前环境无真人、无真机 → **本批不能做，也不该伪造**。

### 仍需的原始记录（模板字段，逐项）
1. **试玩人身份与设备**：三名不同真人；每人记 姓名/代称、手机型号、系统版本、浏览器或「微信内打开」、屏幕分辨率、网络（Wi‑Fi/4G/5G）、首次安装否、开始时间。
2. **逐时段记录（两天，每天按自然使用时段）**：时刻 / 原话（逐字，不转述）/ 看见什么、卡在哪 / 是否自己完成（**由试玩人本人勾**）/ 截屏编号（文件命名规则）。
3. **体验项**：阿莫/方言开关/收市后等关键体验是否自己发现并完成；哪些地方问过「这是啥」。
4. **两段「试玩人亲口」**：最爽、最烦、还想不想再开、只改一件事。
5. **中断与恢复**：刷新、旋转、锁屏、来电/切后台后是否续玩。
6. **合规收尾**：截屏文件名、记录人签名、记录人姓名与日期、**试玩人确认引语**（本人同意引用）。
7. 每名真人一份独立记录（不得三人合并成一份）；证据截图存 `runs/mb89/` 或 `game/data/evidence/mb89-*`（与 `eye_gate` 清目录规则错开）。

### 能否本批做
- **不能**（本批排除 + 无真人/真机）。本审计只做：把它写成上面的「所需原始记录清单」，并标明 `not_run` 与 release 影响，留待有真人时执行。

### 具体文件入口
- `runs/mb89/run.json`（IT-15 定义，`:131`）、`runs/mb89/02-真机试玩记录模板.md`、`runs/mb89/03-验收.md`。
- `docs/ACCEPTANCE.md:3421`（P1436 仍开 + IT-15 未记入代码批）、`:3451`（IT-15 仍欠）、`:3478`（MB89′ IT-15 未记入代码批）。

### 验收判据
- 本批不验收（排除）。未来验收：3 份独立记录全部填满模板字段、试玩人本人勾选与确认引语齐全、可追溯到截屏文件；缺任一项即 `not_run`，不得 AI 补写。

### 风险与需拍板
- AI 不得代填/代引；不得用 Playwright 模拟结论冒充真人。
- 三名真人须覆盖不同机型/系统（至少两名安卓 + 一名苹果，具体由老板定）。

### 优先级
**排除（本批不做）**；`release` 保持 conditional，直到有真人记录。

---

## 10. 本批最值得做的 3 个具体切片（推荐顺序）

### 切片 A（P1434 收口，CSS-only）— **最值**
- **做什么**：在 `classic-v5-deep.css`（或新 `classic-v5-deep-extra.css` + 一个 import）里补：① `.sechint`、`.mcell.lock b`、`.tcard` 锁态的显式色达 AA；② `.lrow/.empty2/.nrow2.locked/.mpage/.tcard` 的点线/虚线换 V5 口径；③ `.shopmap`、`.ptree .pc`、`#topbar/#bottombar` 的旧软影换 V5 硬影（或明确不改 → 记新 P 号）；④ `#hud .prefmodal .prefbox/.prefrow/.prefval/.prefhelp/.prefreset` 整套 V5；⑤ 横屏 recipe 首开 +4px 横向溢出。
- **文件**：`classic-v5-deep.css`、`classic-v5.css`、`hud.css`（只作对照，不改旧文件则新规则全放 deep）、`ui/panels/*.ts`（仅当需要换 `.sechint` 的 DOM 输出，尽量不改）、新/扩探针 `tools/gate/mb103_probe.py`。
- **验收**：探针对上述每个选择器实测 `getComputedStyle` 对比度 ≥4.5（或已拍板阈值）、`borderStyle` 非 dotted/dashed、shadow 为 `#352224` 系；设置弹窗 V5；横屏 recipe 无 +4px；`mb102_probe` 15/15 回归；四种子逐位不变；截图入 `game/data/evidence/mb103-*`。
- **注意**：必须等 P1446 他窗落地后 rebase；不要改 `hud.css` 原规则（改 deep 覆盖，免得动 V5 路线）；先盘点月报/日结/数据面板再决定是否收进本切片，盘出的一律记新 P。
- **预计**：0.5–1 天，改动集中 1 个 CSS + 1 个探针。

### 切片 B（P1433 手机矩阵复测 + 固化）— **次值**
- **做什么**：把 6 档（竖屏 360×740、390×844、412×915；横屏 844×390、667×375、740×360）做成一支 `tools/gate/mb103_mobilematrix_probe.py`（或扩 `mb102_probe.py` 的 contexts），断言：无横向溢出、七页签全在视口且 ≥44×44、手册 summary ≥44、图鉴/配方首开弹窗无溢出、`pageerror 0`，并复用 `mb102_probe.py` 的 `p01–p08` 断言逻辑；667×375 首次实测并记录舞台/ dock/ perk 4 列实测值。
- **文件**：`tools/gate/mb102_probe.py`（复制断言）、`tools/gate/mobile_probe.py`（`tap_floor` 口径来源 `tools/gate/tap_floor.py`）、`game/src/ui/classic-v5-portrait.css`（若 360/412 实测出小溢出才改）、`runs/W0-mb102/portrait-tabs-after-*.json`（可直接作为先验）。
- **验收**：6 档全 pass，证据 `game/data/evidence/mb103-mobilematrix-*` + `runs/W0-mb103/mobilematrix.log`；报告明确「Chromium 模拟视口，非真机」；`mb102_probe` 15/15 回归；四种子不变。
- **注意**：横屏 667×375 必须用 `has_touch`/设备描述符让 `pointer:coarse` 生效；preview 用新端口不要抢 4267。
- **预计**：0.5 天（脚本复用为主）。

### 切片 C（P1436 本机多浏览器回归）— **第三值**
- **做什么**：用现有 `tools/gate/mobile_probe.py --url http://localhost:<port>/ --slug mb103-mobile` 跑 **Chromium 8 档**、`tools/gate/iphone_flow_probe.py --url …` 跑 **WebKit 5 档**，日志落 `runs/W0-mb103/`；在报告里列「已跑（本机模拟）/未跑（真机、云真机、微信内置、输入法、锁屏）」两栏；同时把 MB102′ 只跑 4 context 的缺口补上（即 8+5 档回归覆盖到当前 HEAD）。
- **文件**：`tools/gate/mobile_probe.py`、`tools/gate/iphone_flow_probe.py`、`tools/gate/probe_watchdog.py`、`tools/gate/tap_floor.py`。
- **验收**：两支脚本全绿（失败如实入账）；日志文件 + 每档 json/截图；`eye_gate` 清目录的坑记住（先 eye 后探针补图）；不声称真机。
- **注意**：耗时长 → 拆步、watchdog、落日志看 mtime；后台 job 上限 10。
- **预计**：约半天（取决于 preview 启动与超时）。

**备选（若只做 2 个代码切片）**：切片 D = P1445 只读 spike（`pixelV5DeckRows(classicState)` / `pickCards` 纯性 + classic `baseOk` 实测，半天，产出决策卡）；切片 E = P1437 manifest schema 文档（0.5 天）。

---

## 11. 明确不做的（本批）
- P1432 大重写 / V6 画布全量替换 → 只立项讨论，本批不动代码。
- P1431 四料手操 → 不造假按钮，等产品拍板。
- P1433 真竖屏版式重排 / 画布整数倍缩放 → 设计拍板，归 P1432 立项。
- MB89′ IT-15 真人验收 → 本批排除，AI 不代填。
- 真机/云真机 → 当前环境不可做，如实 not_run。
- 任何 `sim/` 改动、四种子重跑、build/长跑门（本审计也一律未跑）。
