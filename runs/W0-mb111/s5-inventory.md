# MB111′ · P1432 S5「退役旧样式 / 旧 DOM」前置盘点（只读）

- 日期：2026-12-31
- 任务：`mb111-s5-inventory`，P1432 · S5 前置盘点；唯一写入本文件。
- 基线：`main 2f100287`。开工时 clean（仅本批 `runs/W0-mb111/` 未跟踪）；盘点途中并行 S0/S4 开始改工作树，见 §5 快照说明。
- 路径约定：下文路径均相对仓库根 `D:\项目\REA\REA\重构\老友粉店\`。
- 方法：只读 `read` / `grep` / PowerShell 文本统计；未 build、未跑 vitest、未跑探针、未打开浏览器。证据是源码静态事实，不等于计算样式实测。

## 0. 一句话结论

**现在不能整体退 `hud.css` / `hud.responsive.css` / `mobile.css`，也不能删 `.modal` / `.mtabs` / `.pane[data-pane]` / `.rsub` 旧 DOM。** 旧 CSS 仍是 V5 的布局底座，七个深层页签与设置/日结/事件弹窗全部在用，44 个 gate 探针、9 个单测直接摸 `.pane[data-pane]`，硬帧差基准还钉住 recipe/shop/ledger。S4 六屏尚无一批落地，S5 只能先冻结清单。当前仅发现少量「挂着 `.pane` 前缀但实际只存在于 `.prefmodal`」的孤儿规则可作为第一批零风险候选；大头全部等 S4 全屏迁完 + 探针迁完。

## 1. 加载顺序与当前运行真相

1. **旧三层先载，V5 是后载的叠加皮，不是替换。** `game/index.html:10-33`：`hud.css:11` → `hud.responsive.css:12` → `mobile.css:18` → `panels-mobile.css:19` → `classic-v5*.css:21-33`。同权重后写的 V5 盖色/边框/尺寸，旧文件提供布局与响应式。
2. **classic 默认挂 V5。** `game/src/main.ts:149-155`：默认日循环壳；仅 `?mode=classic` 回旧主线；非日循环壳时 `document.documentElement.dataset.classicSkin = "v5"`（`:155`）。`game/src/ui/palette.ts:52-54` 在 `root.dataset.classicSkin === "v5"` 时拒绝往根元素写旧行内变量。故 V5 是当前 classic 生产 Appearance，不是参考样张。
3. **规模（当前文件，UTF-8 文本统计）**：`game/src/ui/hud.css` 4288 行 / 136750 B；`game/src/ui/hud.responsive.css` 1664 行 / 73791 B；`game/src/ui/mobile.css` 1625 行 / 49444 B。三者合计 280 KB，与 `runs/W0-mb104/workbench-plan.md:105` 的 136/73/49 KB 口径一致（数字因取整略有差异）。
4. **S4 计划边界**：`runs/W0-mb104/workbench-plan.md:98-107`，S4 逐屏 `select → live → workbench → library → cook → evening`；每屏保留开关、旧 DOM 不删；**S5 全屏稳定后才拆旧样式、才动帧差基准和 `.modal .pane[data-pane]` 探针**（`:105`）。目前六屏「无一迁移」（`:117`），`runs/W0-mb111/t1-plan.md:14,19` 本批 S4 只做账本月报 canvas 覆盖层，不删旧 DOM/CSS。
5. **当前 DOM（并行 S0 之后的行号快照）**：`game/src/ui/panels.ts:179-204` `mountPanels()` 建 `div.modal`（`:180-181`）→ `.modalbox`（`:190`）→ `.modalhd`（`:191`）→ `.mtitle`（`:192`）→ `.mtabs[role=tablist]` 七个 `button[role=tab][data-tab2]`（`:193`）→ `.mclose[data-mclose]`（`:194`）→ `.modalbody`（`:196`）→ 六个静态 `section.pane[data-pane][role=tabpanel]`（`:197-202`）；配方 pane 由 recipe 模板产出、运行时补 `id="pane-recipe"`/role/labelledby（`:205-213`）。`show()` 仍在 `:386-394` 用 `p.dataset.pane` 显隐、`[data-tab2]` 做 `.on`/aria；`:392` 同步 roving。`otherModalOpen()` 在 `:448` 查 `.modal`。`showRecipeSub` 在 `:703-715` 用 `[data-recipe-sub]` / `[data-rsubpane]`。
6. **`.rsub` 样式不在本次三份文件里**：只在 `game/src/ui/panels-mobile.css:117-141`（手机配方子页签）与并行新增的 `game/src/ui/classic-v5-a11y.css:34-36`（焦点环）。模板在 `game/src/ui/panels/recipe.ts:161-167,224,237,247`。**S5 若只改三份目标 CSS，`.rsub` 不会随之退役；删它必须另找 `panels-mobile.css` 所有者并先改探针。**

## 2. 存量 CSS 规则盘点

### 2.1 `game/src/ui/hud.css`（主体旧壳 + 深层内容样式）

| 行范围 / 选择器 | 区域 | 谁消费 | 依赖与判定 |
| --- | --- | --- | --- |
| `:909-922` `.modal`, `.modal[hidden]` | 全屏遮罩、居中、`z-index:var(--z-modal)`、hidden 隐藏 | panels 主面板 `panels.ts:180-181`；事件 `hud.ts:472`；日结 `:496`；设置 `:1465` | 所有弹窗共同底座。禁删。`hud.ts:738` 用 `.modal:not([hidden])` 判 any open，`:876` 查关闭键，`classicCanvasPilot.ts:502-518` 也用 `.modal` 找宿主。 |
| `:931-955` `.modalbox`, `.modalhd`, `.mtitle` | 920px 面板框、纵向 flex、标题带 | `panels.ts:190-195` | V5 `classic-v5.css:274-288` 只覆盖背景/边框/硬影/字色；宽高、flex、padding、标题 `flex:1` 仍靠这里。禁删。`mb99.test.ts:20-21`、`mb101.test.ts:12-14` 钉新皮，但不能反推旧底座可删。 |
| `:957-1005` `.mtabs`, `.mtabs[data-more-right]`，`.modalhd:has(...)` 渐隐/`»`/读屏替代 | 七主 tab 容器、右滑溢出提示 | `panels.ts:193,392-394,539`；`data-more-right` 由 panels 运行态写 | `game/tools/mb69.test.ts:73-74,80`、`mb72.test.ts:167-175`；探针 `tools/gate/mb72_probe.py:76`、`mb69_probe.py:496,501-502,535-536`。**可访问性提示，禁删**；改 `data-more-right` 名字会同时断探针与屏幕阅读文案。 |
| `:1007-1049` `.mtabs button`, `.mtabs button.on`, `.mclose` | 页签 44px 触控地板、激活态、× 关闭键 | `panels.ts:193-194` | `mb9`/`mb9b`/`mb65`/`mb69`/`mb70`/`mb72` 与 `mb102-portrait` 钉过；`classic-v5.css:290-313` 只换色，`classic-v5-portrait.css:100-110` 再收窄。**44px 与可见焦点是硬门槛，禁删；V5 下也不可整块删。** |
| `:1051-1058` `.modalbody`, `.pane[hidden]` | 滚动正文容器、pane 显隐兜底 | `panels.ts:196,386-394`；`hud.ts` 的外部 panel gate 读尺寸 | `.pane[hidden]{display:none}` 是切换语义，不只是外观；`classicCanvasPilot.ts:635` 读 `.modalbody` 矩形来对齐 overlay。禁删。 |
| `:1061-1102` `.rgrid`, `.rcol`, `.rcol.narrow`, 其内响应式 | 配方两栏/窄栏布局 | `panels/recipe.ts` 桌面模板；`runs/W0-mb111` 之外旧 mb79 探针 | `tools/gate/mb79_probe.py:105-149,249-267` 用 `.rgrid > .rcol` 做消融；`framediff_probe.py:455-472` 钉 recipe 选择器。`classic-v5-deep.css:363` 给 `.rcol.narrow` 上色、`classic-v5-landscape-fix.css:7-11` 仍靠 `.subrow` 旧几何。只能等配方屏 S4 迁完 + 探针迁移。 |
| `:1224-1231` `.subrow` | 配方营养/参数三列网格 | 配方模板；`classic-v5-landscape-fix.css:7-11` | 同上。属配方屏，非 S0–S4 现在可删。 |
| `:3000-3017` `.rcol .qlist/.qb` | 配方份量/档按钮 | `panels/recipe.ts`；`classic-v5-deep.css:437` `.rcol .qb.on b` | 配方屏依赖；不能按「旧」删。 |
| `:3018-3031`, `:3182-3192`, `:3236-3245` `.pane .ngroup/.nghd/.nrow2/.ntitle/.nbody`, `.mcell/.mplace/.lock`, `.mgroup/.mghd/.mpage/.mread/.mgist/.mbody` | 图鉴图鉴条目、地图地名、手册折叠页 | `game/src/ui/panels/collection.ts:123-185`、`panels/shop-sections-b.ts` | V5 `classic-v5-deep.css:113-198,543-600` 有的只覆盖色，有的增强触控；旧字号/折叠/虚线仍活。图鉴屏迁完前禁删。 |
| `:3034-3042`, `:3261` `.pane .g96/.gc` | 店铺 96 格示意 | `game/src/ui/panels/shop-sections-b.ts:215` | 店铺屏；V5 `:396-401` 只补 slot/bare 配色。 |
| `:3078-3085`, `:3302-3311` `.pane .todaybox/.lrow.hotrow/.lmeta.tightline/.crewbox/...` | 店铺今日条、员工灶位说明 | `panels/shop.ts:97-104,124,284,295`；`panels/staff.ts:56` | 店铺/员工屏；探针大量 `.lrow`/`.sechd`。只能等对应 S4 屏稳定。 |
| `:3091-3101`, `:3289-3299`, `:3420-3690` `.prefmodal .prefbox/.prefhd/.prefbody/.prefrow/.prefval/.preffoot/.prefhelp` 等 | 设置弹窗旧布局 + 折叠/焦点/窄屏 | `game/src/ui/hud.ts:1465-1538,1636-1656` | **不属六个 S4 屏清单**（`workbench-plan.md:104` 只有六屏），且 `mb103-prefs.test.ts:186` 钉 `PREFIX .prefrow.prefreset .prefval`，`tools/gate/mb103_probe.py:110` 查 `.prefrow.prefreset .prefval/.prefclose/.prefhelp`，`mb6b_probe.py:391-392` 也钉 `.prefmodal`。没有单独 S4 迁移决策前**禁止动**。 |
| `:3112` `.pane .prefrow.prefreset` | 挂着 `.pane` 祖先的孤儿样式 | 源码中 `prefreset` 唯一产出在 `hud.ts:1641`，其祖先为 `.modal.prefmodal > .prefbox > .prefbody`，无 `.pane`（`:1464-1465,1513-1515,1636-1644`） | **当前可安全删候选**（静态）；`mb103` 钉的是 `.prefmodal .prefrow.prefreset .prefval`，与本条 `.pane ...` 无关。删前用浏览器在七页 + 设置查一次匹配数 0。 |
| `:3153-3174`, `:3213-3214` `.pane .pblock/.phead/.ptree/.pc/.pc.can/.pc.on/.rec/.ppoints`；`:3171-3173` `.mtabs` 横滑兜底 | 手艺树、通用页签横滑 | `game/src/ui/panels/perk.ts:29-43`；`.mtabs` 被七页共用 | `mb101.test.ts:25-34` 同时钉旧 `hud.css` 的 4×28 格与 V5 的宽格；`mb102-portrait.test.ts` 再钉竖屏；`classic-v5-portrait.css:106-110` 留 44px。手艺/所有屏迁完前禁删。`:3171-3173` 的 `overflow-x:auto`/scrollbar 仍为横滑必需。 |
| `:3177-3179` `.pane .dcard .drename input` | 菜单改名输入框旧色/焦点 | `panels/recipe.ts`；V5 a11y `:7-8` 加金环 | 新 `mb110-a11y.test.ts:203-214`、`mb111-tabs.test.ts:186-199` 钉 recipe 模板/焦点。禁删。 |
| `:3195-3196`, `:3248-3258`, `:3262-3265`, `:3285-3286` `.setdone/.expdone/.dmine/.dbase/.rallybox` 等 | 店铺/员工/配方内容态样式 | `panels/shop.ts:198`、`shop-sections-b.ts:275`、`staff.ts:56`、`recipe.ts:542` | V5 deep 只补字色/底色；旧布局还在。非 S5 前段可删。 |
| `:3203-3206` `.pane .prefhelp`, `.pane .prefhelp .prefhd2`, `.pane .prefhelp .prefrow`, `.pane .prefhelp .prefhint` | 挂在面板 `.pane` 下的旧「手艺先点这个/操作一览」样式 | 全仓 `class=prefhelp` 只有 `hud.ts:1526`，位于 `.prefmodal`；`panels/*.ts` 无 `prefhelp`（grep 0） | **当前可安全删候选**（静态，4 条）。注意 `:3341` 的拥挤组规则只删其中 `.pane .prefhelp .prefhd2` 这一个 selectors，不能整组删（同组还有 `.pane .sechd` 等活规则）。 |
| `:3207-3212` `.pane .shopname...` | 店铺改名输入 | `panels/shop.ts`（shopname 模板） | 店铺屏。V5 prefs/portrait 不能替它。 |
| `:3251-3265` 等其它 `.pane .mpage/.g96/.lrow` 后续追加 | 各深层页内容 | 各 panels 模板 | 与对应面板同生共死，不能跨屏提前删。 |
| `:3326-3385` `@media (max-width:1000px), (max-height:800px)` 下 `.pane` 字号变量、`.pane .sechd/.prefhelp/.pc/.ptree` 重排 | 手机/矮屏字号地板、手艺格 | `hud.css:3323-3325` 注释明确“这块必须留在文件最后”；V5 宽屏规则在 `classic-v5.css:591-635` 只覆盖宽桌面 | 这是可访问性/触控地板的一部分，**不能因看着旧而删**。删整块会让小屏字号和 44px 格回退。 |
| `:3696-3765` `.pane .pickbtn/.pbtn/.dpick/.qb/.mact`, `.modalhd button`, `.pickbtn` 基础壳 | MB10′ 触控地板（追加式，不是旧规则） | 所有 panels 按钮；`.modalhd .mclose` | **禁删**。同文件后段不该被目录名「旧 hud.css」一锅端。 |

**`hud.css` 的 S5 提示**：这份文件同时含 2025–2026 各批仍生效的功能规则（44px、焦点、响应式字号），不是纯旧样式库。S5 只能按 selector/模块拆分删除，**不能按文件删**。

### 2.2 `game/src/ui/hud.responsive.css`

| 行 / 范围 | 区域 | 消费与依赖 | 判定 |
| --- | --- | --- | --- |
| `:57` 起 `@media (pointer: coarse)`；`:108-128` `.mtabs`, `.mtabs button` | 粗指针下 tab 的 gap/padding、触控滚动、`min-height:var(--tap-floor)`、`min-width:calc(var(--tap-floor)*1.4)`、`font-size:var(--t-tab)`、`scroll-snap-align` | `panels.ts:193,539`；`mb65/mb69/mb70/mb72`；`classic-v5-portrait.css:100-110` 只在竖屏再覆盖，粗指针横屏仍靠此 | 触控地板与横滑，**禁止删**；S5 全屏替换后也要把等价约束搬进新 tab 再删。 |
| `:130-162` `@media (max-width:767px)` `.modalhd` 换行、`.mtitle` 省略、`.mclose order:2`、`.mtabs order:3/flex-basis:100%/width:100%/scroll-snap-type:none` | 窄屏两行页签头 | `panels.ts:191-194`；`mb65.test.ts`、`tools/gate/mb65_probe.py`、`mb66/mb70` | 解决 7 页签被裁切/标题竖排；只能等所有 DOM 面板退场并迁走对应探针。 |
| `:164-197` `@media (max-height:420px)` `.modalhd/.mtitle/.mclose/.mtabs` 同款矮横屏两行头 | 844×390/740×360 横屏修 | `mb70`（`mb70_probe.py:21,99,370`、`mb70.test.ts:6,78,89,105`） | 同上；与竖屏 767 块刻意分开（注释 `:166-169`），**不能合并或按一个断点删**。 |

`hud.responsive.css` 其余 1,500+ 行是 HUD 布局/字号/安全区，不在本次深层弹窗主题；S5 禁止整文件删。旧 `.pane[data-pane]` 选择器只出现在上述 `.mtabs/.modalhd` 规则（本文件其余没有 `.modal .pane` 直接选择器）。

### 2.3 `game/src/ui/mobile.css`

- 全文件与 `.modal/.pane/.mtabs/.rsub/.rgrid/.rcol/.subrow/prefmodal` 相关的只有 **`game/src/ui/mobile.css:1200-1204`**：在 `html[data-stage="portrait"]` 且 `#hud:has(.modal:not([hidden]))` 时，把未开门主行动 `[data-openpill].pill.prep` 设 `visibility:hidden; pointer-events:none`。注释 `:1200` 明确是防止它压住配方页签。
- 作用对象是 `#hud` 直接子 `[data-openpill]`，不是旧深层 DOM；消费方是所有 `.modal` 通用打开态（包括设置/日结），不是只 panels。**这是活规则，S5 不可删**；只有在「新主任务界面彻底不用 `.modal` 打开态且动作行改由新壳隐藏」后才能随壳一起迁。
- `mobile.css` 的其它规则（文本输入 16px 防 iOS 放大、`text-size-adjust`、粗指针地板等）被 `game/tools/mb64.test.ts:26-34`、`mb109/mb110` 钉住，属可访问性，不是退役对象。

### 2.4 `classic-v5*.css` 与旧规则的重叠（参考样式 / 活皮）

| 文件:行 | 与旧面板重叠 | 判定 |
| --- | --- | --- |
| `game/src/ui/classic-v5.css:270-313` | `.modal .modalbox/.modalhd/.mtitle/.mtabs/.mtabs button/.on/.mclose` 只换 V5 账册色、边框、硬影 | 当前 classic 生产外观。**参考样式+活皮，禁删。**旧结构规则在其下仍供 layout。 |
| `classic-v5.css:448-459` | 手机横屏让 `.modalbox` 宽 1500、弹窗打开时 `#phone-dock` 隐藏 | 探针 `mb99.test.ts:29-38`、`mb110_probe.py` 钉。 |
| `classic-v5.css:550-635` | `.pane .sechd/.sechint/.ptree/.pc` 宽桌面重排 | `mb101.test.ts:11-34` 钉；与旧 `hud.css:3153-3174` 叠加。 |
| `game/src/ui/classic-v5-deep.css`（602 行） | 选择器全部挂 `html[data-classic-skin="v5"] #hud .modal .pane[data-pane=...]`，在 `:22-223` 管 recipe 的 beatmeter/风味，`:231-332` 管 staff/shop/contest 按钮，`:338-600` 管 recipe/perk/shop/collection/ledger 等 | 这是「按页签面板」后期补丁层。任何删除都必须先归并进新渲染器，不是 S5 第一批可清对象。`mb103-deep/mb104-deep/mb105-deep/mb107-residual` 钉。 |
| `classic-v5-portrait.css:7,25-110,124-171` | 竖屏 `.mtabs` gap/最小宽/字号、`.trow2/.mpage summary/.lbtns`、`.pane[data-pane=collection]` 等 | `mb102-portrait.test.ts` 钉。 |
| `classic-v5-prefs.css:19-112` | `.prefmodal .prefhd/.prefval/.prefrow/.prefhelp/...` | 设置弹窗 V5 皮；**不属六屏 S4，禁删**。 |
| `classic-v5-landscape-fix.css:7-17` | `.pane[data-pane=recipe] .rcol.narrow .subrow`、`collection .mpage > summary` | 和旧 `.subrow`/`.mpage` 绑；配方/图鉴迁完前禁动。 |
| `classic-v5-a11y.css:7-8,16-36`（并行 S0 新增） | `html[data-classic-skin="v5"] #hud .modal ... .mtabs button:focus-visible`, `.mclose`, `.rsubs .rsub` | 新键盘可访问性，**禁删**；`mb110-a11y.test.ts:208-214`、`mb111-tabs.test.ts:204-214` 钉。 |
| `classic-v5-residual.css` | 旧优先级残留；被 `mb107-residual.test.ts:106-198` 等钉 | 不是上面三份旧库，但在同一叠加链；S5 只能随探针重写。 |
| `classic-v5-canvas-pilot.css`（并行 S4） | 独立 `.classic-canvas-pilot` overlay，Z9500，pointer-events:none；**仍是 DOM 子层叠加，不是完整 canvas 屏级替代** | `classicCanvasPilot.ts:502-518,630-635` 硬依赖 `.modal`/`.mtabs`/`[data-pane="ledger"]`/`.modalbody`。S5 即使删旧 styles，S4 pilot 仍要这些 selector，不能改名。 |

**`.rsub` 的结论**：本任务三份 CSS 无 `.rsub` 规则；`panels-mobile.css:117-141` 与 `classic-v5-a11y.css:34-36` 有；模板 `recipe.ts:161-167,224,237,247`；探针 `framediff_probe.py:818-819`、`mb79_probe.py:124-125,251-252,535-536,546,566-568`、`mb80_probe.py:115`；单测 `mb79.test.ts`、`mb111-tabs.test.ts` 钉。**禁止删/改名 `.rsub`, `[data-recipe-sub]`, `[data-rsubpane]`, `.rsubs`，至少在全屏 S4 + 配方子页 ARIA 新实现落地前。**

## 3. 探针与测试依赖清单

### 3.1 `tools/gate/*.py`（真界面门禁）

grep 粗略命中（同一行可多项）：`.modal` 394 行 / 92 文件；`.pane[data-pane` 115 / 44；`data-pane=` 124 / 49；`.mtabs` 71 / 19；`.rsub`（含 `.rsubs`）6 / 2；`data-more-right` 10 / 2；`.mclose` 26 / 13；`.modalbody` 74 / 30。说明这不是少量 peeking，S5 改选择器会大面积打红。

| 硬门 / 文件 | 具体断言位置 | 风险 |
| --- | --- | --- |
| `tools/gate/framediff_probe.py` | `:10-16,33-36` 明说基准锁旧 DOM；`:455-472` recipe 注释“选择器一个字都不许动”、HTTP 变量 `RECIPE_PIN`；状态 `:347 .sitegrid`, `:363 .pane[data-pane='shop']`, `:390/:424/:452 .daybox`, `:471 [data-signature]`, `:488 label.sl:has(input[data-price])`, `:499 .scorebig`, `:541 .pane[data-pane='ledger']`；`:818-819` 还原 `.rsub` | S5 改这些选择器/画面必须显式重存对应 baseline；否则默认界面帧差红。`recipe` 被多文件引为像素基准。 |
| `tools/gate/mb110_probe.py` | `:44-47` 从 `#bottombar [data-tab=recipe]` 进面板；`:51-75` TAB_SNAP 查 `.modal .mtabs [data-tab2] .pane[data-pane]`；`:78-100` CANVAS_SNAP 查 `.modalbody`/ledger；`:148-180` 七 tab/pane id、role、逐页切换；`:182-207` 焦点陷阱/Esc/归还；`:209-221` rename 焦点；`:283` classicModal 数 | 最新综合门。S0 roving 之后它也不回退（t1-plan 退出条件）。S5 至少先迁此探针。 |
| `tools/gate/mb109_a11y_probe.py` | `:56-75` open_tab 用 `.modalhd [data-tab2]`、要求 `pane[data-pane]`；`:79-176` PAGE_SNAP 锁 `.modal/.modalbody/.modalbox/.pane[data-pane]/.modalhd [data-tab2]/role=tablist` 并量溢出、尺寸、按钮 44 | a11y 硬门；这些选择器同时是读屏/焦点验收定位点，不是纯测试实现细节。 |
| `tools/gate/mb79_probe.py` | `:105-149` 配方旧结构 `.pane[data-pane=recipe]`、`.modal:not([hidden]) .modalbody`、`[data-recipe-sub]`、`[data-rsubpane]`、`.rgrid > .rcol`、`[data-mclose]`；`:249-267` 用旧选择器做消融；`:270-285` 四子页签热区；`:528-568` 源码字面断言（4 rsubpanes、`.rsub` 在 panels-mobile.css 等） | 旧配方结构 + 子页签双锁。S5 前先迁 mb79 或保留兼容层。 |
| `tools/gate/mb80_probe.py` | `:115` `tastePaneVisible` 用 `[data-rsubpane=taste]`、`tasteSelected` 用 `[data-recipe-sub=taste][aria-selected]` | 子页签交互依赖。 |
| `tools/gate/mb103_probe.py` | `:110` `.prefrow.prefreset .prefval`, `.prefclose`, `.prefhelp` | 设置弹窗；不在 S4 六屏，别顺手删旧 prefmodal。 |
| `tools/gate/mb65_probe.py`, `mb69_probe.py`, `mb72_probe.py`, `mb70_probe.py` | mb65 `:6,147,316`；mb69 `:89-94,140,481-536`；mb72 `:20,76,158,206,289,301,438`；mb70 `:21,99,370`（`.mtabs`/`data-more-right`） | 响应式 tab、溢出提示、滚动/热区。S5 删 responsive 前逐一迁。 |
| `tools/gate/mb6b_probe.py`, `mb8b_probe.py` | mb6b `:391-392` 注入 `#hud .prefmodal .prefbody/.prefhelp`；mb8b `:408` 注入 `.prefmodal ...` | 设置弹窗探针/样式注入，禁删 prefmodal 选择器。 |
| `tools/gate/mb75_probe.py`, `mb6b_probe.py` 等 | 抽样 `:60-62,98,208,299,465-491` / `:314-333,423-432`（`.pane[data-pane]`）；多数 gate 以旧 `.pane` 为入口 | 老批次回归仍会被全量 gate 跑；迁移需按文件清单批量改，不能只改 mb110。 |

**`.pane[data-pane` 的 44 个 gate 文件（所有行）**：
`tools/gate/az_probe.py:93,118,136`；`ba_probe.py:78`；`bb_probe.py:56`；`bc_probe.py:55,128-129`；`bd_probe.py:54`；`be_probe.py:57`；`bowl_probe.py:69`；`by_probe.py:27,98,135`；`cb_probe.py:96,102,178,193`；`crew_probe.py:88,110`；`framediff_probe.py:11,363,467,541`；`mb100_probe.py:116-117,121`；`mb101_probe.py:49,73`；`mb102_probe.py:48`；`mb103_probe.py:145,155,158,240,249`；`mb104_mobilematrix.py:118`；`mb107_mobilematrix.py:205,243`；`mb107_probe.py:42,53`；`mb108_probe.py:82,201`；`mb109_a11y_probe.py:71,108,112`；`mb110_probe.py:55,82,212,218`；`mb20c_probe.py:164`；`mb36_probe.py:6,300`；`mb52_probe.py:360,456,464,490,510`；`mb53_probe.py:133,202`；`mb54_probe.py:123,230`；`mb55_probe.py:137,172,342`；`mb57_probe.py:148`；`mb58_probe.py:145`；`mb59_probe.py:299,374,407`；`mb5_probe.py:218`；`mb5b_probe.py:245`；`mb6_probe.py:48`；`mb62_probe.py:136`；`mb65_probe.py:114`；`mb69_probe.py:106`；`mb6b_probe.py:314-333,423-432`；`mb73_probe.py:131`；`mb75_probe.py:60-62,98,208,299,465-491`；`mb76_probe.py:53,66,258,412,438`；`mb77_probe.py:340,342`；`mb79_probe.py:105,251-256,265,362,365,374`；`mb80_probe.py:66`；`mb99_probe.py:54,107`。（本表来自对 `tools/gate/*.py` 的只读 grep；`mb110-canvas` 的 `.modal` 另见下。）

### 3.2 `game/tools/*.test.ts`（单测 / 源码契约）

1. **V5 CSS 与旧 DOM 源码字面钉住**（改 CSS 就会红，不只是行为测试）：
   - `game/tools/mb99.test.ts:20-26`：正则匹配 `html[data-classic-skin=v5] #hud .modal .modalbox/.modalhd/.mtabs button.on/.mclose` 的色值，且断言 V5 不含 `.pane[data-pane="recipe"]`、`.rgrid`（说明旧布局仍在 hud.css，不能在 V5 里重复声明）。
   - `game/tools/mb101.test.ts:5-34`：读 `classic-v5.css`、`hud.css`、`index.html`、`panels/perk.ts`；`:30` 字面 `HUD_CSS` 的 `.pane .ptree{...4,28px...}`，`:32` 文件加载先后顺序，`:33` `:where(...)` 规则。
   - `game/tools/mb9.test.ts:52-60`：剥注释读 `hud.responsive.css`/`hud.ts`/`prefs.ts`，钉 `--tap-floor` 唯一定义；`mb9b.test.ts:15`、`mb10.test.ts:15-16`、`mb101.test.ts:8` 等都直接读旧 CSS 文本。
   - `game/tools/mb110-a11y.test.ts:58-68`：`.mtabs[role=tablist]` 容器与 `data-tab2` 必须保留；`:112-122` pane id/role；`:168-197` `.modal` 的 Esc/Tab 焦点；`:203-214` recipe rename 与 V5 a11y 规则。
   - `game/tools/mb111-tabs.test.ts:77-98,159-192,206-214`（并行 S0 新增）：roving 后 `data-tab2` 初始值、`.on`/aria 同步、`p.dataset.pane !== tab`、六静态 pane 的原样模板、recipe `.rsub` 四枚字面与运行时 id、a11y CSS 焦点规则。**这使 S5 更不能先改这些属性/class。**
2. **旧 DOM 入口的测试**：`game/tools/mb79.test.ts:266-269`（`.pane[data-pane]`/rgrid 等），`mb75.test.ts:165,169,235`，`mb102-pages.test.ts:56`，`mb102-portrait.test.ts:186-223`，`mb103-deep.test.ts:92-128`，`mb104-deep.test.ts:47,93`，`mb105-deep.test.ts:46-103,174-175`，`mb107-residual.test.ts:106-198`，`mb108-p1449.test.ts:13,91`，`mb99.test.ts:25`。这些中一部分是 DOM/HTML 字符串行为测试，另一部分是 `readFileSync` CSS，两种都必须随 S5 迁移。
3. **`classicCanvasPilot` 新依赖**：`game/tools/mb111-canvas-s4.test.ts:129-132` fake DOM 用 `.modalbody`、`.mtabs`、`[data-pane]`，`:504` 读 `classic-v5-canvas-pilot.css`；`:535-594` 断言 ledger 的旧 DOM pane 不被删（`domLedger.parentNode === pane`），并要求新 overlay 只隐藏不替换。S4 试点本身仍把旧 ledger DOM 保留为回落；S5 只能在该 flag/旧 DOM 的新方案另立后处理。
4. **`classic-v5-canvas-pilot` 实际 TS**（比测试更要紧）：`game/src/ui/classicCanvasPilot.ts:466,502-518,618-635` 引用 `.modal`、`[data-pane]`、`.mtabs`、`[data-pane="ledger"]`、`.modalbody`。所以即便把 gate 全部改完，pilot 在 `?canvasPilot=1` 下仍会因改名而找不到宿主；S5 不是只改 CSS/测试。

### 3.3 禁止删 / 禁止改名清单（在迁移前）

- **模块入口**：`.modal`（含 `[hidden]` 语义）、`.modalbox`、`.modalhd`、`.mtitle`、`.modalbody`、`.mtabs`、`[data-tab2]`、`.mclose`、`[data-mclose]`、`.pane[data-pane]`、`#pane-*`、`#mtab-*`。
- **配方子页**：`.rsubs`、`.rsub`、`[data-recipe-sub]`、`[data-rsubpane]`、`.rgrid/.rcol/.subrow`。
- **可访问性/触控**：`hud.css:1019-1048` 44px、`hud.css:3326-3385` 小屏字号/宽格、`hud.responsive.css:108-128,135-197`、`classic-v5-a11y.css` 全部焦点环、`mobile.css:1201-1204`、`panels-mobile.css:117-141`。这些即使 S5 也不该「删了再说」；新渲染器先有等价行为。
- **非六屏但活的弹窗**：`.prefmodal/.prefbox/.prefhead/.prefbody/.prefhelp/.prefval/.prefclose/.prefnote/.preffoot`（设置）、`.dayreport/.daybox`（日结，帧差状态 `:390/:424/:452`）、`.eventmodal`（事件），除非 S5 带新方案和探针迁移。
- **参考样式**：`classic-v5.css`、`classic-v5-deep.css`、`classic-v5-portrait.css`、`classic-v5-prefs.css`、`classic-v5-residual.css`、`classic-v5-a11y.css`、`classic-v5-canvas-pilot.css` 是当前 V5 皮/兼容/无障碍，不是旧样式；只能在新设计接管并被验证后逐条转写，不能以「退役旧样式」名义删整文件。

## 4. 可分 3–5 批执行的 S5 清理候选

> 结论：**全部按「先迁探针 → 再删规则 → 最后删文件」逆序可回退**；每批一个独立提交、保留上一版分支/commit。纯删冗余规则应保持帧差不变（不重存 baseline）；只有当 S4 删除旧 DOM 或改画面时才更新对应 frame baseline，并写「画面变了」。当前无任何 S4 屏完成，所以 B1–B4 只是候选库，不代表现在可开工。

| 批序 | 范围 | 前置条件 / 依赖 | 判定与回退 |
| --- | --- | --- | --- |
| **B0（现在可删的孤儿规则）** | `game/src/ui/hud.css:3112` `.pane .prefrow.prefreset`；`:3203-3206` `.pane .prefhelp...` 四条；`:3341` selectors 组里只移除 `.pane .prefhelp .prefhd2` 一项。共静态孤儿，不动活动选择器 | 源码证据：`prefreset` 只在 `hud.ts:1641`、`prefhelp` 只在 `hud.ts:1526`，均在 `.prefmodal` 下无 `.pane`；`panels/*.ts` grep `prefhelp` 0。删除前在七页签 + 设置、桌面/竖屏各查 `document.querySelectorAll('.pane .prefhelp, .pane .prefrow.prefreset').length===0`（本盘点未跑真界面，只读要求下留待 W0）。全量 vitest、a11y gate 回归 | **现在最安全**，预期零视觉/行为变化。单 hunk revert 即可；不动 prefmodal 的 `.prefrow.prefreset` 测试（`mb103-prefs.test.ts:186`）。若考虑删除 `:3341` 组，只能删单个 selector，不能动整组。不动三份文件里的其它部分。 |
| **B1（面板内容：图鉴/店铺/员工/手艺）** | `hud.css:3018-3031,3034-3042,3078-3085,3153-3169,3182-3192,3195-3214,3236-3265,3285-3286,3302-3311` 中依模块归属的旧规则；`classic-v5-deep.css` 对应 pane 主题规则最终移入新渲染器的等价表 | 对应 S4 屏（图鉴/店铺/员工/手艺）先迁完并稳定；`mb101`（手艺）`mb79`（配方）`mb103/mb105/mb107-residual` 等所有读旧 CSS 的单测改读新源；`mb75/mb76/mb79` 等 `.lrow/.sechd` 探针迁走；`classic-v5-deep.css:22-600` 仍依赖旧 DOM 选择器时**不能先删旧布局** | 必须等 S4 对应屏迁完。按模块一提交；旧 DOM 删除前留开关与旧分支；回退到上一批提交/恢复 CSS 文件。任何一个 `.lrow/.sechd/.ptree` gate 未迁完，本批不动该 selector。 |
| **B2（配方专用旧布局）** | `hud.css:1061-1102` `.rgrid/.rcol/.rcol.narrow` 及其内响应式、`:1224-1231 .subrow`、`:3000-3017 .qlist/.qb`、`:3177-3179 .drename input`、`:3285-3286 .dbase`；`classic-v5-landscape-fix.css:7-11` 的 `.subrow` 依赖同步 | S4 `cook`/配方相关屏（六屏名单中无 recipe 单名，须由 S4 主笔明确映射）先迁完；**先**改 `framediff_probe.py` recipe 的 `[data-signature]`/price/score 基线（`:466-499`）与 `mb79_probe.py:105-149,249-267,528-568`；`mb111-tabs` 的 `.rsub` ARIA 不能丢；`classicCanvasPilot` 不依赖 recipe DOM 时可独立，但新屏仍要验证 | 必须等 S4 配方屏 + 帧差重存（recipe 是 3 个状态）。`framediff_probe.py:455-472` 明令未迁前一份字都不许动。回退：保留旧分支；按该屏开关回 DOM。 |
| **B3（共享弹窗壳与页签）** | `hud.css:909-1058` `.modal/.modalbox/.modalhd/.mtitle/.mtabs/.mclose/.modalbody/.pane[hidden]`、`:3171-3173` 通用 `.mtabs`；`hud.responsive.css:108-128,135-197`；`panels-mobile.css:117-141`、`classic-v5-a11y.css:16-36` 的新样式在等价实现落地后才可退 | **必须 S4 select/live/workbench/library/cook/evening 全迁完并稳定**，且旧 DOM 回落策略被正式取消（workbench-plan `:103-105` 每屏保留开关；未取消前不能删）。先把 `mb110_probe.py:44-75,148-221`、`mb109_a11y_probe.py:56-176`、`mb79_probe.py`、`mb69/mb70/mb72/mb65` 及 44 个 `.pane[data-pane]` gate 全部迁到新语义；`classicCanvasPilot.ts:502-518,630-635` 改找新宿主；`mb111-tabs.test.ts` / `mb111-canvas-s4.test.ts` 的旧结构断言同步改版；`mobile.css:1201-1204` 随新壳决定保留还是搬 | 最大一批，必须等**全部六屏**；共享状态无法只等「某屏」。旧 DOM 是与 `.modal`/`.mtabs` 同生共死，不能先删 CSS 留 DOM 再用无样式。回退：上一版 CSS/commit + 每屏旧 DOM 分支。 |
| **B4（V5 皮去重与响应式收口）** | `classic-v5.css:270-313,448-459,550-635` 等已被新渲染器吸收的 V5 规则；`classic-v5-deep.css` 整个按 pane 的补丁；`classic-v5-portrait.css/.landscape-fix/.residual` 中不再需要的旧 DOM 兼容；最终才删空的历史文件 | 只在 B3 后、新主界面通过 a11y/44px/视觉基线；`classic-v5-a11y.css` 的焦点环需先搬到新组件；`classic-v5-prefs.css` 与设置弹窗不属六屏，单独立项；`mb99/mb101/mb102-* /mb103-*/mb104-*/mb105-* /mb107-residual/mb108-p1449/mb109/mb110-a11y/mb111-*` 源码契约测试逐个迁移/删除对应断言（删除断言需有替代） | 必须等前三批 + 设计验收。不是「删旧文件」而是「迁移后清理皮」；任何一个新组件无等价焦点/字号/热区都不许删。回退：每文件独立 commit，可恢复 V5 参考文件。 |

**「现在可安全删」与「必须等 S4」的界线**：当前只有 **B0 的 6 个 selectors/规则（2 个孤儿块 + 1 个组内孤儿 selector）** 可进入第一批；`hud.css:909-1058` 的大块、`rgrid`、`ptree` 和所有 responsive 都不是 now-safe。**禁止删**清单见 §3.3，不因 S5 名称而删除。

## 5. 边界、未验证点与并行快照

1. **只读边界**：本子智能体只写 `runs/W0-mb111/s5-inventory.md`；未改任何 `game/src/**`、`game/tools/**`、`tools/gate/**`、配置、测试；未 build、未 install、未 vitest、未启动 preview、未跑 gate、未 commit/push/deploy、未新建会话、未再派子智能体。
2. **并发快照**：开工基线 `2f100287` clean；盘点途中（2026-12-31 09:33 左右）`git status -sb` 显示并行 S0/S4 已改/新增：`game/src/ui/classic-v5-a11y.css`（+8）、`classic-v5-canvas-pilot.css`（+61/-?）、`game/src/ui/classicCanvasPilot.ts`（+453/-81 级）、`game/src/ui/panels.ts`（+74），以及未跟踪 `game/tools/mb111-canvas-s4.test.ts`、`mb111-tabs.test.ts`。因此 `panels.ts` / `classicCanvasPilot.ts` / 新测试的**行号是本盘点时快照**，合并前后以最终提交为准；`hud.css`、`hud.responsive.css`、`mobile.css` 及既有探针未在这半小时内被改动，行号对 `2f100287` 稳定。
3. **未验证**：没有在真浏览器测 computed style，因此「B0 两处 `.pane .prefhelp/.prefreset` 不匹配」是静态证据而非运行时 `querySelectorAll` 实测；没有跑 `npm test`/`tsc`/`build`/任何 gate；没有证明删除 B0 后包体/绘制下降的具体数字；没有做六屏与七页签/设置/日结/事件的完整 S4 映射（plan 只列六屏名），不能凭本文声称某屏已迁或某新 API 已实现。
4. **未覆盖但相邻风险**：`panels-mobile.css:117-141` 的 `.rsub` 样式、`hud.css:3696-3765` 的按钮地板、`classic-v5-*.css` 的焦点/响应式、设置/日结/事件弹窗以及 `classicCanvasPilot` 的 `.modal/.mtabs/.modalbody` 读取，均不在「删三份旧 CSS」的乐观假设里；S5 主笔必须把它们列为前置工作，不可只按本文 B0 开始大扫除。
5. **复现本次读取**：在仓库根运行只读 grep：`rg -n "\.pane\[data-pane|\.mtabs|\.rsub|data-tab2|\.modal" tools/gate game/tools game/src/ui`；CSS 行号可用 `read` 或 `Select-String`。本报告未附原始完整 grep 文件（只读约束且无需落盘），所有引用均可在上述文件对应行直接复核。

## 附：主要证据索引（文件:行）

- **加载/模式**：`game/index.html:10-33`；`game/src/main.ts:149-155`；`game/src/ui/palette.ts:52-54`；`runs/W0-mb104/workbench-plan.md:98-107,117`；`runs/W0-mb111/t1-plan.md:14,19`。
- **旧壳**：`game/src/ui/hud.css:909-1058`（modal 壳）、`:1061-1102`（rgrid）、`:1224-1231`（subrow）、`:3000-3017`（qb）、`:3018-3311`（pane 内容）、`:3326-3385`（小屏字号/树）、`:3696-3765`（按钮地板）；`game/src/ui/hud.responsive.css:108-128,130-162,164-197`；`game/src/ui/mobile.css:1200-1204`。
- **DOM/消费**：`game/src/ui/panels.ts:179-233,386-394,448,470-540,703-715`；`game/src/ui/panels/recipe.ts:161-167,224,237,247`；`game/src/ui/panels/perk.ts:29-43`；`game/src/ui/panels/collection.ts:123-185`；`game/src/ui/hud.ts:472,496,738,876,1464-1538,1636-1656`；`game/src/ui/classicCanvasPilot.ts:466,502-518,618-635`。
- **V5/可访问**：`game/src/ui/classic-v5.css:270-313,448-459,550-635`；`classic-v5-deep.css:22-600`；`classic-v5-portrait.css:88-110,124-171`；`classic-v5-prefs.css:19-112`；`classic-v5-a11y.css:7-8,16-36`；`classic-v5-canvas-pilot.css:11-97`；`panels-mobile.css:117-141`。
- **硬门**：`tools/gate/framediff_probe.py:10-16,330-541,818-819`；`mb110_probe.py:44-75,148-221,283`；`mb109_a11y_probe.py:56-176`；`mb79_probe.py:105-149,249-285,528-568`；`mb65_probe.py`、`mb69_probe.py`、`mb70_probe.py`、`mb72_probe.py`、`mb103_probe.py` 见 §3.1；44 文件 `.pane[data-pane]` 索引见 §3.1。
- **单测**：`game/tools/mb99.test.ts:20-26`；`mb101.test.ts:5-34`；`mb110-a11y.test.ts:58-68,112-122,168-214`；`mb111-tabs.test.ts:77-98,159-214`；`mb111-canvas-s4.test.ts:129-132,504,535-594`；`mb79.test.ts:266-269`；`mb103-prefs.test.ts:186`；`mb9.test.ts:52-60`；`mb9b.test.ts:15`；`mb10.test.ts:15-16`；`mb102-portrait.test.ts:186-223`；`mb103-deep.test.ts:92-128`；`mb107-residual.test.ts:106-198`。
