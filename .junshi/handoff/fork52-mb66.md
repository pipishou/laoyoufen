# 批 MB66′ 任务书（fork52）· 手机探针补三把尺：重叠 / 命中不被遮 / 触摸拖动，并把「配方面板」纳入设备矩阵

> 派活方：主窗｜日期：2026-12-18｜来源：老板 12-18 真机反馈「面板挤成一团、点不动、拖不动」。主窗用 Playwright 复现：**390 宽下 `.modalhd` 的标题被挤成 15px 宽、一字一行竖排（195 高），压住「店铺」页签 15×44；页签条把前两枚（含当前激活「配方」）顶出屏幕外**。`mobile_probe.py` 47/47 当时全绿——因为它**没测配方页签、没有重叠/命中判据、也没做触摸拖拽**。这一批只补探针的尺子，不改产品代码。

## 〇 工作树与分支

- 工作树：`D:\项目\REA\REA\重构\老友粉店\.agents\worktrees\fork52`（旧树已回收勿引用）
- 起手：`git checkout -B batch/mb66-probe-sharp main`（main = `f7d5a178`）
- 端口：dev **4251** / preview **4252**（`--strictPort`，用完自停）
- 只许写：`tools/gate/mobile_probe.py`（扩，不改已有 47 条判据的语义）、新增 `tools/gate/mb66_probe.py`（如需独立探针）、`game/tools/mb66.test.ts`、`docs/批MB66-手机探针三把尺-2026-12-18.md`、`game/data/evidence/mb66-2026-12-18/`
- 不许写：`game/src/**`（一个字节都不改）、别的工作树、`docs/ACCEPTANCE.md`、`.junshi/ledger.md`、`runs/**`
- 四种子逐位不变（不改产品 = 不变），不跑替身
- 新缺口号从 **P1278** 起，最多 **P1282**

## 一 现状（先自己核实，别照抄）

`tools/gate/mobile_probe.py`（406 行，批 MB64′）：
- 设备表 `DEVICES`（5 档竖屏：iPhone SE 3 / iPhone 13 / Pixel 7 / Galaxy S8 / iPad Mini）+ `LANDSCAPES`（2 档横屏）；`ctx_for()` 用 Playwright 设备描述符 + 显式 viewport。
- `run_device()` 走 4 屏：**建店卡 → 经营主屏（`[data-openpill]` 开张）→ `js_click('[data-tab="shop"]')` 店铺面板 → 合成打烊单**。只量 `overflowX` / `#stage` 是否在视口内 / `tap_floor` / 输入框字号 ≥16。**店铺之外的页签（配方、员工、图鉴…）没开过**。
- 辅助：`snap()`（GEOM + tap_floor.COLLECT）、`judge_screens()`、`run_mutate_font()`、`source_checks()`、`--only`、`--mutate font`、`probe_watchdog.arm("mobile")`、`probe_tree.check_tree`、`dev_guard.serves_source`。
- 现成可借的手法：主窗试点脚本量到
  - 打开页签：`js_click(pg, '[data-tab="recipe"]')`（走 `[data-tab2]` 那条，别用错的）；
  - 点开三拍折叠：`js_click(pg, '[data-beat-open]')` 后 `[data-beatfold]` open、`.beatrange` 才可点；
  - 触摸拖：CDP `Input.dispatchTouchEvent`，同一个 `context.new_cdp_session(pg)` 里发 touchStart → 若干 touchMove（每步等 ~20ms）→ touchEnd；
  - 滚到屏中：改 `document.querySelector('.modal:not([hidden]) .modalbody').scrollTop`（差值要先按舞台 scale 换算）；
  - 判「谁在点下面」：`document.elementFromPoint(rect.left+rect.width/2, rect.top+rect.height/2)`。
- 注意：Playwright 设备描述符的 iPhone 13 视口默认 390×844，而真机 Safari 可视高度更小（主窗用描述符默认视口量到的是 **390×664**）；两款都该在覆盖里。

## 二 三把尺（要交的东西）

### 1. 重叠检测（visible-box overlap）
- 对「可见的元素盒」两两求交（只收有意义的可交互控件与文本块：`button`、`input`、`[data-act]`、`[data-tab2]`、`[data-tab]`、`.mtitle`、`.pane` 里的一级/二级标题、`.rcol` 等），**必须做可见性过滤**（`display/visibility/opacity`、`[hidden]` 祖先、`details:not([open])` 内部、`getClientRects().length`、`overflow` 裁剪）——主窗踩过：不收就会把收起的 `<details>` 里的内容算成「重叠」。
- 白名单机制：允许的重叠对写在一处（JSON 或模块常量），每条要写理由；默认空表。
- 阈值：交叠 >2 屏 px × 2 屏 px 才报。

### 2. 命中不被遮（hit-test）
- 对每个可见可点控件的中心点 `elementFromPoint`，命中必须是**该控件自身或它的子节点**（或者是它的 `label`/包装体——要写清口径）。
- 覆盖：页签 `[data-tab2]`、底栏/顶栏按钮、`.modalhd` 的 `.mclose`、面板里可见的 `[data-act]`、滑杆 `input[type=range]`。
- 屏幕外的、被裁剪的、禁用的控件跳过并在 detail 里说明。

### 3. 触摸拖动真改值（touch drag）
- 对**可见的** range 滑杆（`[data-param="soup:0"]`、`[data-price]`、以及先 `[data-beat-open]` 展开后的 `.beatrange[data-beat-input=⋯]`），把它滚到视口中间后 CDP 触摸拖：值必须变。
- 用真触摸上下文（`is_mobile/has_touch` 的 device descriptor 或显式 `has_touch=True`）。
- 主窗实测基准值（390×664，preview 4250）：beat `blanch` 75 → 拖到 85% 处 **87**；`soup:0` 40 → **90**。

### 4. 覆盖扩到配方面板 + 员工页签
- 每档设备（或至少 iPhone 13 / SE / 横屏 iPhone 13 / iPad Mini）在 `run_device` 里补：开面板 → 配方页签（默认就在）量表头（mtitle 宽/高、与页签重叠、活动页签是否在条内）→ 点「员工」页签量同组 → 再做三把尺。
- 旧 47 条判据**语义不变**，条数只增不减。

### 5. 消融（辨别力自证）
- `--mutate` 至少加两档：`overlap`（注入 CSS 让 `.mtitle` 变窄竖排/压住页签 → 重叠判据必红）与 `hide`（注入一条覆盖层盖住页签 → 命中判据必红）；红样文本落 `game/data/evidence/mb66-2026-12-18/mutate-red-*.txt`。
- 保留 `--mutate font` 不动。

## 三 交付判据（探针/红样）

a. 在修复后的主窗（MB65′ 合并后）上全绿——**在 main 上跑会是红**（这就是它的判别力），红样要留证据
b. 重叠检测：修复前 390 宽配方页报出「mtitle × 店铺」一条（15×44）；修复后 0 条
c. 命中检测：修复前「页签 配方」在屏外/不可点 → 报出；修复后 0
d. 触摸拖动：beat/soup 两条值变化（修复前也成立，是防回归）
e. 7 档设备（5 竖 + 2 横）全部跑过且无 pageerror
f. 旧 47 条不退化（`mobile_probe` 条数 = 47 + 新增）
g. `--mutate overlap|hide` 红样成立
h. `game/tools/mb66.test.ts` 源码断言（新判据的可见性过滤/白名单/阈值，至少要能钉住「别退化成全部元素」）
i. `--only` 与 `--mutate font` 仍可用
j. tsc 0 · vitest 全量 · （必要时）build

## 四 交付物

- 探针改动 + 单测 + 红样 + `docs/批MB66-手机探针三把尺-2026-12-18.md`（判据 / 探针清单 / 白名单表 / 红样 / 新缺口 / 复现命令）
- 分支 commit（别 push main）
- 回执五段式 + commit sha + 树是否干净 + 端口是否已停

## 五 别做的事

- 不改 `game/src/**`、不改旧探针、不改 ACCEPTANCE/ledger
- 别跨窗、别自建窗
