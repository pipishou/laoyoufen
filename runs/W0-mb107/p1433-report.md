# P1433 · 手机矩阵固化与实测报告（MB107′）

- 日期：2026-12-30
- 仓库：`D:\项目\REA\REA\重构\老友粉店`（main @ `19bf81b0`）
- 探针：`tools/gate/mb107_mobilematrix_probe.py`（Playwright Chromium，6 档 `is_mobile=True, has_touch=True`，UA Android 14 Pixel 7，DPR 2）
- 实测 URL：`http://localhost:4275/?mode=classic&seed=11`（运行前复核 HTTP 200，len=2449）
- **结果：6/6 档 PASS · 54/54 项检查 PASS · 0 条失败**（JSON `ok=true`，日志 80 行、`FAIL` 0 条）
- **声明：Chromium 模拟视口，非真机；真机/云真机仍归 P1436。** `is_mobile + has_touch` 只模拟 `(pointer: coarse)` / `(hover: none)` 与视口尺寸，不能替代真机、云真机、微信内置浏览器、输入法顶起、锁屏/切后台。

## 0. 技能与边界

- 已加载 `laoyoufen-batch`（按协议先读 AGENTS.md / ACCEPTANCE.md / 账本末三行，再按任务匹配技能）。
- **本会话技能目录里没有 `game-ui-ux`**，如实说明，未假装加载；界面相关判据按任务书与仓库既有 `tap_floor.TOUCH_FLOOR` 口径执行。
- 未修改产品源码 / sim / config；只新增探针、证据与报告（运行期间工作树有**别的窗口并发改动**，见 §8 说明）。

## 1. 做了什么

1. 确认 4275 预览可访问（HTTP 200）。
2. 新增 `tools/gate/mb107_mobilematrix_probe.py`：6 档依次 `?mode=classic&seed=11` → 选 `[data-site="alley"]` → 选第一个 `[data-chips] .chip` → 点 `[data-open]` → 等 `.sitecard` 消失进 classic 页面；竖屏从 `#bottombar [data-tab="recipe"]` 开弹窗，横屏从 `#phone-dock`（先展开再点）开弹窗。
3. 每档执行 9 项判据，输出 JSON、主界面/首开配方/七个页签/图鉴截图与日志。
4. 额外记录每档 `#game canvas`、文档内全部 canvas、`pixelV5 720×450` 的 CSS 尺寸与缩放倍数（整数/非整数），以及竖屏是否真重排的判定原始数据。

### 判据清单（每档 9 项，阈值不放宽）

| # | 检查 id | 判据 |
| --- | --- | --- |
| 1 | `doc_no_h_overflow` | `documentElement.scrollWidth - innerWidth ≤ 1` |
| 2 | `stage_in_viewport` | `#stage` 屏幕盒四边都在视口内（容差 1.5px；同时记录 `fillsViewport`） |
| 3 | `recipe_modal_no_h_overflow` | 配方弹窗 `.modalbody` 与可见 `.pane` 的 `scrollWidth - clientWidth ≤ 1`，且框在视口横向内、可见 pane 仅 1 个 |
| 4 | `seven_tabs_open_own_pane` | 7 个页签用 Playwright `click()` 逐个真点（每个 350ms 等待），每次都：仅 1 个可见 pane、`data-pane` == 所点页签、该页签处于选中态（`on` / `aria-selected`） |
| 5 | `seven_tabs_44_screen` | 7 个页签的真实屏幕盒（`getBoundingClientRect`）宽、高均 ≥ 44px（浮点容差 0.05px），且在视口内；横屏同口径按实际屏幕盒，不折算 stage 内部坐标 |
| 6 | `collection_modal_no_h_overflow` | 图鉴弹窗 `.modalbody` 与可见 `.pane` 无横向溢出（Δ ≤ 1） |
| 7 | `collection_summary_44` | 图鉴手册 `details.mpage > summary` 条数 ≥ 1 且最小屏幕高 ≥ 43.5px（`tap_floor.TOUCH_FLOOR[0]`） |
| 8 | `pageerror_0` | 无 pageerror |
| 9 | `console_nonapi_error_0` | 无 console error（`/laoyou-api/` 的预览替身 404 单独记 `api_console_errors`，不算产品错） |

## 2. 六档结果总表

| 档位 | docSW−vw | #stage 屏幕盒（x,y,w,h） | 页签最小屏盒 W×H | 配方 mbΔ / paneΔ | 图鉴 mbΔ / paneΔ | 手册条数 / summary minH | pageerror / 非API console | 结果 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| portrait 360×740 | 0 | 0, 0, 360, 740 | 43.994 × 43.994 | 0 / 0 | 0 / 0 | 17 / 44.619 | 0 / 0 | PASS 9/9 |
| portrait 390×844 | 0 | −0.005, 0.167, 390.010, 843.667 | 43.990 × 43.990 | 0 / 0 | 0 / 0 | 17 / 44.667 | 0 / 0 | PASS 9/9 |
| portrait 412×915 | 0 | −0.006, 0.066, 412.013, 914.869 | 43.991 × 43.991 | 0 / 0 | 0 / 0 | 17 / 44.706 | 0 / 0 | PASS 9/9 |
| landscape 844×390 | 0 | 0, 0, 843.999, 389.997 | 61.600 × 43.995 | 0 / 0 | 0 / 0 | 17 / 43.995 | 0 / 0 | PASS 9/9 |
| landscape 667×375 | 0 | 0, 0, 667.000, 374.997 | 61.600 × 43.994 | 0 / 0 | 0 / 0 | 17 / 44.001 | 0 / 0 | PASS 9/9 |
| landscape 740×360 | 0 | 0, 0, 739.996, 359.996 | 61.594 × 43.997 | 0 / 0 | 0 / 0 | 17 / 43.991 | 0 / 0 | PASS 9/9 |

补充原始值：

- 六档 `#stage` 均 `fillsViewport=true`；`stage_in_viewport` 以“屏幕盒四边在视口内”判过。
- 页签：竖屏 7 枚均为约 43.99×43.99（按 44−0.05 浮点容差判过；**原始值比 44.000 小 0.003–0.010px**，来自 stage 缩放取整，四舍五入即 44；如要求 bit 级 ≥44.000 请知悉）。横屏 7 枚宽 61.59–61.60、高 43.994–43.997，全部在视口内；横屏页签坐标落在视口内（如 844 首个页签 x=101.389..162.989, y=57.810..101.805）。
- 配方首开 .modalbody `sw==cw`：竖屏 554/554、横屏 1494/1494；pane `sw==cw`：竖屏 534/534、横屏 1474/1474；全部 Δ=0。弹窗盒均在视口内（横屏 844：x 94.846..749.146，y 3.49..386.507；667：x 20.972..646.022，y 3.334..371.664；740：x 72.173..667.823，y 3.177..356.819）。
- 图鉴同样 `.modalbody` / `.pane` Δ=0；summary 17 条全可见，逐条高度均等于 minH（竖屏 44.619/44.667/44.706；横屏 43.995/44.001/43.991），最低 43.991 ≥ 43.5。
- 每档 console 仅 1 条 `/laoyou-api/line` 的 404（`Failed to load resource ... 404`），属于预览替身 API 缺失，全部归入 `api_console_errors` 未计产品错；非 API console error 均为 0，pageerror 均为 0。
- 页签“真点开各自 pane”：7 个页签点击后 `visPaneCount` 均为 1、pane = recipe/staff/shop/perk/contest/collection/ledger 各自对应、选中态唯一且匹配；无异常。

## 3. Canvas CSS 尺寸与 pixelV5 720×450 缩放倍数

> “整数倍”按有效缩放倍率是否为整数（1×、2×…）判定；0.5× 是精确的 1/2，不是整数倍。

| 档位 | `#game canvas`（attr 512×384）CSS 内部尺寸 → 屏幕盒 | 渲染缩放 sx / sy · 等比? · 整数倍? | `pixelV5`（attr 720×450）屏幕盒 | object-fit | pixelV5 sx / sy | 有效缩放 | 整数倍? |
| --- | --- | --- | --- | --- | --- | --- | --- |
| portrait 360×740 | 576px × 614.391px → 360 × 383.994 @ (0, 107.998) | 0.7031 / 1.0000 · **非等比** · 非整数 | 360 × 225 @ (0, 0)（CSS 576×360px） | contain | 0.5000 / 0.5000 | **0.5000×** | 否（精确 1/2；DPR2 下恰为 1 源 px : 1 物理 px） |
| portrait 390×844 | 576px × 720.219px → 390.010 × 487.660 @ (−0.005, 108.164) | 0.7617 / 1.2699 · **非等比** · 非整数 | 390.010 × 243.756 @ (−0.005, 0.167)（CSS 576×360px） | contain | 0.5417 / 0.5417 | **0.5417×** | 否 |
| portrait 412×915 | 576px × 781.266px → 412.013 × 558.839 @ (−0.006, 108.065) | 0.8047 / 1.4553 · **非等比** · 非整数 | 412.013 × 257.508 @ (−0.006, 0.066)（CSS 576×360px） | contain | 0.5722 / 0.5722 | **0.5722×** | 否 |
| landscape 844×390 | 1024px × 768px → 446.669 × 335.002 @ (198.662, 0) | 0.8724 / 0.8724 · 等比 · 非整数 | 446.669 × 335.002（与 game 盒同） | cover | 0.6204 / 0.7444 | **0.7444×**（max） | 否 |
| landscape 667×375 | 1024px × 768px → 426.701 × 320.026 @ (120.146, 0) | 0.8334 / 0.8334 · 等比 · 非整数 | 426.701 × 320.026 | cover | 0.5926 / 0.7112 | **0.7112×**（max） | 否 |
| landscape 740×360 | 1024px × 768px → 406.630 × 304.973 @ (166.683, 0) | 0.7942 / 0.7942 · 等比 · 非整数 | 406.630 × 304.973 | cover | 0.5648 / 0.6777 | **0.6777×**（max） | 否 |

- 文档内 canvas 共 2 个：`#game` 下的 512×384（游戏画布）、`#hud` 下的 `classic-v5-bg`（pixelV5 720×450 背景）。
- 竖屏：pixelV5 以 `object-fit: contain` 等比缩到 16:10（360×225 / 390.01×243.756 / 412.013×257.508），内部构图没有竖屏重排；`#game canvas` 则被**非等比拉伸**（CSS 高 614→781px，而源 512×384 是 4:3）。
- 横屏：`#game canvas` 等比（sx=sy）但倍率非整数；pixelV5 用 `object-fit: cover` 铺满 game 盒，取 max 倍率（0.7444× / 0.7112× / 0.6777×），x/y 缩放比不等（会裁边）。
- 六档 pixelV5 有效缩放**全部非整数倍**。

## 4. 竖屏是否真重排的判定信息

| 档位 | `data-stage` / `(orientation: portrait)` | `#left` | `#tray` | `#bottombar` | `#phone-dock` | `#right` 相对 `#game` | `#game canvas` 等比 | 判定 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| portrait 360×740 | portrait / true | 隐藏 | 显示 | 显示（56px，贴底） | 不存在 | 在 game 下方（rightBelowGame=true） | 否（0.7031/1.0000） | **HUD 重排；画布非等比** |
| portrait 390×844 | portrait / true | 隐藏 | 显示 | 显示（56px，贴底） | 不存在 | 在 game 下方（rightBelowGame=true） | 否（0.7617/1.2699） | **HUD 重排；画布非等比** |
| portrait 412×915 | portrait / true | 隐藏 | 显示 | 显示（56px，贴底） | 不存在 | 在 game 下方（rightBelowGame=true） | 否（0.8047/1.4553） | **HUD 重排；画布非等比** |
| landscape 844×390 | landscape / false | 显示 | 隐藏 | 隐藏 | 显示（55px） | 在 game 右侧（rightBesideGame=true） | 是（0.8724 等比） | 横屏版式（非整数倍） |
| landscape 667×375 | landscape / false | 显示 | 隐藏 | 隐藏 | 显示（55px） | 屏幕 x 投影与 game 盒重叠（见下） | 是（0.8334 等比） | 横屏版式（非整数倍） |
| landscape 740×360 | landscape / false | 显示 | 隐藏 | 隐藏 | 显示（55px） | 屏幕 x 投影与 game 盒重叠（见下） | 是（0.7942 等比） | 横屏版式（非整数倍） |

竖屏栈式顺序（以 360×740 为例，屏幕坐标）：`#game` y 108.0–492.0 → `#cook` y 492.0–588.0 → `#right` y 588.0–636.0 → `#tray` y 636.0–684.0 → `#bottombar` y 684.0–740.0（390/412 同构，数值按比例放大）。`body.dock-collapsed` 仅在横屏出现，横屏三档 `#phone-dock` 高 55px 位于底部。

**判定结论**：

1. **竖屏 HUD 是真重排**：`#left` 隐藏、`#right` 由侧栏移到 `#cook` 下方、`#tray` 显示、`#bottombar` 贴底给出 7 个页签入口、无 `#phone-dock`；`data-stage=portrait` 与 `(orientation: portrait)` 一致。这是独立于横屏的竖屏版式，不是把横屏整页旋转。
2. **游戏画布不是真竖屏版式**：`#game canvas` 在竖屏被非等比拉高（sx<sy，最高 1.4553×），会纵向变形；pixelV5 仅用 `object-fit: contain` 等比装入 16:10，没有竖屏专属构图。若老板要“真竖屏版式”，需要另给 `#game canvas` 做等比 contain（或竖屏重绘 3:4/9:16 素材）+ 竖屏 HUD 间距重排，不能停在现在这种拉伸状态。

## 5. 决策建议（本批是否建议改 —— 不代改）

| 事项 | 建议 | 理由 |
| --- | --- | --- |
| 整数倍缩放（pixelV5 / game canvas） | **本批不建议改；单独立项评估** | 六档有效倍率全部非整数（0.5000/0.5417/0.5722/0.7444/0.7112/0.6777）。横屏 720×450 在 446.7×335 的 game 盒里只能 cover 裁切到 0.7444×，若强上 1× 放不下、强上 0.5× 会留下大量黑边；竖屏 360 是精确 0.5× 且 DPR2 下恰 1:1 物理像素，但 390/412 仍是 0.5417/0.5722。改整数倍会牵动 stage 基准分辨率、黑边策略、帧差基准与像素素材，不宜在本批顺带改。 |
| 真竖屏版式 | **本批不建议改产品；建议登记独立缺口（竖屏画布等比 / 竖屏构图）** | 竖屏 HUD 重排已成立、9 项判据 6 档全过；但 `#game canvas` 非等比拉伸是实测事实（见 §3/§4）。修它要改画布适配方式或出竖屏素材，会影响帧差基准与美术构图，应等 lead 拍板立项；不在 MB107′ 探针批里顺手动产品。 |
| 真机验证 | 仍归 **P1436** | 本批只是 Chromium 模拟视口（headless，DPR2，Android UA），不能代表真机/云真机/微信内置浏览器。 |

## 6. 失败项

无。6 档 54 项检查 0 失败，日志 `FAIL` 0 条；断言未放宽（页签屏幕高 43.990–43.997 的取整差已在上表如实列出；判过用的是 44−0.05 浮点容差，`tap_floor` 地板为 43.5）。

## 7. 产物与复现

- 探针：`tools/gate/mb107_mobilematrix_probe.py`（新增）
- JSON：`game/data/evidence/mb107-mobilematrix-2026-12-30/mb107-mobilematrix.json`（198,746 bytes）
- 截图：`game/data/evidence/mb107-mobilematrix-2026-12-30/shots/`（54 张 PNG，约 7.69 MB；每档 `<tier>-main.png`、`<tier>-recipe.png`（配方首开）、`<tier>-tab-{staff,shop,perk,contest,ledger}.png`、`<tier>-collection.png`）
- 日志：`runs/W0-mb107/matrix.log`（80 行，34,138 bytes，`FAIL` 0 条）
- 报告：本文件 `runs/W0-mb107/p1433-report.md`

复现：

```powershell
cd D:\项目\REA\REA\重构\老友粉店
python -X utf8 tools\gate\mb107_mobilematrix_probe.py --url http://localhost:4275/ *>&1 | Tee-Object -FilePath runs\W0-mb107\matrix.log
# 单档排障：
python -X utf8 tools\gate\mb107_mobilematrix_probe.py --only landscape-667x375
```

探针自带 `probe_watchdog.arm("mb107_matrix")`（420s 超时打栈 `exit 97`），每个页签真点后落盘截图，进度可看证据目录 mtime。

## 8. 观察项与边界说明（不计入判据）

- 运行期间工作树出现**别的窗口的并发改动**：`game/src/ui/hud.ts`（09:22:47）、`game/public/assets.manifest.json`（09:22:47）、`tools/gate/asset_manifest.py`（09:22:03）。**不是本探针改的**（本探针只写 `tools/gate/mb107_mobilematrix_probe.py`、`game/data/evidence/mb107-mobilematrix-2026-12-30/`、`runs/W0-mb107/`）；结果对应 4275 预览在本次实测时刻（JSON `at=2026-12-30 09:23:36`，运行前 HTTP 200）的页面。若并发改动之后重建了 4275，请以重建后的预览重跑本探针为准。
- 主界面截图观察（不在 P1433 的 9 项判据内，仅供参考）：横屏 667×375 / 740×360 的 `#right` 盒在屏幕 x 投影上落入 `#game` 盒范围内（667：right.x 486.152 < game.r 546.847；740：right.x 567.654 < game.r 573.313），且 844/667 主界面右栏/左栏贴边文字有换行或尾部截断的观感（例如「候餐顾客·排队 0/」尾部、667 左上「本月热潮」的「40%」）。这属于横屏主界面文字排布观察项，不是本次 9 项失败。
- 未验证项（not_run）：真机 iOS/Android、云真机、微信内置浏览器、输入法顶起、锁屏/切后台 —— 全部归 **P1436**。
