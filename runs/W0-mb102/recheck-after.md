# MB102′ · classic-v5-deep.css 集成后复测（只读）

- 时间：2026-12-29 17:30　|　preview：`http://localhost:4266/?mode=classic&seed=11`（dist 17:11:28；含 classic-v5-deep.css / classic-v5-portrait.css）
- 工具：Playwright Chromium headless；桌面 1440×900 dsf1；横屏 844×390 dsf2 is_mobile；竖屏 / daily 390×844 dsf2 is_mobile
- 边界：只写 `runs/W0-mb102/recheck-*`；未改产品文件、未 build、未 commit。上次审计截图仅作旧基线，本报告全部数字来自当前 preview。
- ⚠ live build 的 recipe 面板**没有** `[data-recipe-sub]`/`[data-rsubpane]`（工作树 recipe.ts 有、dist 无）：beat 控件直接渲染在 recipe 面板，报告以 live DOM 为准。

## 一句话结论

deep CSS 的**核心 V5 项已生效**（D2 报告卡、D3 resting 行底色、D4 四维/图鉴文字色、D6 lmeta、D7 禁用火候按钮）；**D1 旧沙色点线/边框仍在多个 pane**（`.lrow`、`.empty2`、`.nrow2.locked`、`.mpage`、`.tcard` 边框），D5 `.shopmap` 与 D8 手艺树 `#d9c7a0` 阴影按要求只记录。手机横屏 `.modalbox` 在屏内、`.mtabs` 7 键均可点不溢出；daily 未命中任何 deep 规则。

## 1. 桌面 1440×900 classic（开张后七页签均打开：配方 / 员工 / 店铺 / 手艺 / 比赛 / 图鉴 / 账本）

| 项 | 选择器 | 实测 computed（当前 preview） | 是否仍缺口 | 截图 |
|---|---|---|---|---|
| D1 | `.lrow`（配方） | border-bottom `1px dotted rgba(195,173,132,0.75)` ×3 | **是** | recheck-desktop-recipe.png |
| D1 | `.lrow`（员工，雇前） | border-bottom `1px dotted rgb(201,162,107)` ×3 | **是** | recheck-desktop-staff-before.png |
| D1 | `.empty2`（员工） | border-bottom `1px dotted rgb(201,162,107)` ×1 | **是** | recheck-desktop-staff-before.png |
| D1 | `.lrow`（店铺） | border-bottom `1px dotted rgb(201,162,107)` ×158 | **是** | recheck-desktop-shop-map.png |
| D1 | `.empty2`（店铺） | border-bottom `1px dotted rgb(201,162,107)` ×1 | **是** | — |
| D1 | `.lrow`（比赛） | border-bottom `1px dotted rgb(201,162,107)` ×35 | **是** | recheck-desktop-contest.png |
| D1 | `.empty2`（比赛） | border-bottom `1px dotted rgb(201,162,107)` ×1 | **是** | — |
| D1 | `.lrow.compact`（账本，注入前/后） | border-bottom `1px dotted rgb(201,162,107)` ×1 / ×8 | **是** | recheck-desktop-ledger-before.png / -months.png |
| D1 | `.empty2`（账本） | border-bottom `1px dotted rgb(201,162,107)` ×3（注入前）/ ×1（注入后） | **是** | recheck-desktop-ledger-before.png |
| D1 | `.lrow`（员工，注入后 ×9，含 resting） | border-bottom `1px dotted rgb(201,162,107)` | **是** | recheck-desktop-staff-resting.png |
| D1 | `.nrow2.locked`（图鉴·贴士） | border-bottom `1px dashed rgb(201,162,107)` ×12 | **是** | recheck-desktop-collection-top.png |
| D1 | `.mpage`（图鉴·手册） | border-top `1px dashed rgb(201,162,107)` ×17 | **是** | recheck-desktop-collection-manual.png |
| D1 | `.tcard`（图鉴锁定态边框） | `2px dashed rgb(201,162,107)`（文字已 V5） | **是（仅边框）** | recheck-desktop-collection-legend.png |
| D2 | `.report`（账本·年度结算） | bg `#fff8e6` (`rgb(255, 248, 230)`)；border `3px solid rgb(23, 24, 32)`；shadow `rgb(53, 34, 36) 4px 4px 0px 0px`；color `rgb(23, 24, 32)`；cont 16.69:1 | **否（已 V5 ✓）** | recheck-desktop-ledger-report.png |
| D3 | `.lrow.resting`（员工） | bg `rgb(244,228,188)` `#f4e4bc`；color `rgb(23, 24, 32)`；cont **14.03:1**；opacity 1；border-bottom `1px dotted rgb(201, 162, 107)` | **底色已 V5 ✓；border 仍 old sand（同 D1）** | recheck-desktop-staff-resting.png |

- D2 补充：账本 pane **没有月份切换子按钮**（注入前 `ledger_buttons_before=[]`）；月报/年度结算只在 `state.pendingReport` 为真时渲染。本次用 `window.__laoyou.state` 注入 `pendingReport={year:1,rating:'A',revenue:52350,target:180000,customers:1235,avgSat:63.2,bonus:2000,final:false}` + `months`(3) + `years`(1) + `events.log`(3) 后 `__laoyou.refresh()`，`.report` 渲染成功（1 个），并同时注入 `staff.roster`（小陆 resting:true）+ `staff.rally` 以覆盖 D3。
  - `.report .rt`：`rgb(23, 24, 32)` on `#fff8e6` = **16.69:1**，`.report .rline`：`rgb(38, 48, 60)` on `#fff8e6` = **12.62:1**，`.report .widebtn`：「收下奖金」bg `rgb(215,163,67)` / border 2px `rgb(23,24,32)` / shadow `rgb(53,34,36) 2px 2px 0`。
- D3 补充：`.lrow.locked`（rallybox 内）bg `#fff8e6`、op .55、border-bottom 仍 dotted sand。

### D4 沙色当正文色 — 对比度（WCAG 相对亮度公式；表中 contrast 为 SCAN_JS 实算值）

| 选择器 | 实测 color / effBg | computed 对比度 | 计入 opacity 后有效对比度 | 判定 |
|---|---|---|---|---|
| `.tgname`（比赛 ×5 / 图鉴 ×8） | `rgb(38, 48, 60)` on `#fbf0cd` | 11.75:1 (A) | — | **已改 V5（#26303c）✓ 达标** |
| `.cchip`（×111） | `rgb(38, 48, 60)` on `#fff8e6`（border `2px solid rgb(122, 74, 54)`） | 12.62:1 | — | **已改 V5 ✓ 达标**（`.cchip.on` 当前 0 个，未抽测） |
| `.tcard`（锁定 ×42） | `rgb(122, 74, 54)` on `#fbf0cd`；opacity **0.75**；border `2px dashed rgb(201, 162, 107)` | 6.45:1 | **3.68:1** | 文字色已 V5（#7a4a36），但 op .75 拉低 → AA 正文 4.5 **未达**；边框仍 old sand |
| `.mcell.lock`（×8）容器 | `rgb(23, 24, 32)` on `#f4e4bc`；opacity **0.7**；border `1px dashed rgb(122, 74, 54)` | 14.03:1 | — | 边框已 V5 ✓；容器文字对比够 |
| `.mcell.lock b` / `.mcell.lock .mlock`（「?」「第 N 段」） | `rgb(122, 74, 54)` on `#f4e4bc` | 5.83:1 | **3.09:1**（父级 op .7） | 色已 V5，但 op .7 拉低 → AA 4.5 **未达** |
| `.trow2 .twhat`（×4） | `rgb(38, 48, 60)` on `#fbf0cd` | 11.75:1 | — | **已改 V5（#26303c）✓ 达标** |
| `.trow2 .tdim2`（×4） | `rgb(23, 24, 32)` | 15.53:1 | — | ✓ |
| `.nrow2.locked .ntitle` / `.nbody` | `rgb(23, 24, 32)` 15.53:1 / `rgb(38, 48, 60)` 11.75:1（op 0.85） | 11.75:1 | 7.57:1 | 文字已 V5 ✓ |
| `.mpage .mgist` / `.mbody` | `rgb(122, 74, 54)` 6.45:1 / `rgb(38, 48, 60)` 11.75:1 | ✓ | — | ✓ |
| **额外** `.sechint`（题注小字，配方/图鉴） | `rgb(215,197,159)` `#d7c59f` on `rgb(251,240,205)` | **1.49:1** | — | **旧沙色当正文色仍在（很低对比，不在 D4 清单；建议记缺口）** |
| `.tcard.on`（×1） | `rgb(23, 24, 32)` on `#fff8e6`，border `2px solid rgb(23, 24, 32)`，shadow `rgb(53, 34, 36) 2px 2px 0px 0px` | 16.69:1 | — | ✓ V5 |

- 截图：recheck-desktop-collection-top.png / -legend.png / -map.png / -manual.png

| 项 | 选择器 | 实测 computed | 结论 | 截图 |
|---|---|---|---|---|
| D5 | `.shopmap`（只记录） | bg `rgb(23, 24, 32)`；border `2px solid rgb(38, 48, 60)`；shadow **`rgb(122, 74, 54) 0px 0px 0px 2px inset, rgba(47, 33, 24, 0.35) 4px 4px 0px 0px`**（含旧软投影 `rgba(47,33,24,0.35) 4px 4px 0`） | **仍明显（只记录，不修）** | recheck-desktop-shop-map.png |
| D6 | `.lmeta[style*="color"]`（×25） | inline `color:#8a7a63` → computed **`rgb(122, 74, 54)`**（`#7a4a36`），on `#fbf0cd`，cont 6.45:1 | **否（已改 ✓）** | recheck-desktop-shop-quote.png |
| D7 | `.beatbtn.off`（配方·火候三拍，×2「起锅/加汤」） | color `rgb(122, 74, 54)`；bg `rgb(244, 228, 188)`；border `3px solid rgb(23, 24, 32)`；shadow `none`；fs `13.5px`；disabled=True；cont 5.83:1 | **否（已改 V5 ✓）** | recheck-desktop-recipe-beat.png |
| D8 | `.ptree .pc`（手艺树 ×16，含 .rec/.blk） | shadow **`rgb(217, 199, 160) 3px 3px 0px 0px`**；.pc.blk border `3px rgb(201, 162, 107)` | **仍是 `#d9c7a0`（只记录）** | recheck-desktop-perk.png |

- D5 补充：`.sm` 格 bg `#f4e4bc`，shadow `rgba(90, 70, 50, 0.18) -2px -2px 0px 0px inset`；`.smk` 图例色块 bg `rgb(215,163,67)` / `rgb(191,58,57)` 等。
- D8 补充：`.pc` 共 16 个；`.pc.blk` 16 个（border `3px rgb(201, 162, 107)`，color `#7a4a36`、op .62）；`.pc.can`/`.pc.on` 当前 0 个。

## 2. 手机横屏 844×390 classic（shop / contest / perk 补齐）

| 检查 | 实测 | 结论 |
|---|---|---|
| data-classic-skin | `v5`；body `has-dock dock-collapsed` | ✓ |
| dock 初始 | mode `strip`，`844×55`，y 335，bottom 390 | 折叠条 |
| dock 点开后 | mode `strip`，`844×115`，y 275，bottom 390 | ✓ 在屏内 |
| dock 页签 | 6 个：配方(recipe)、员工(staff)、店铺(shop)、比赛(contest)、图鉴(collection)、账本(ledger)；最右 `ledger` right 838 ≤ 844 | **dock 只有 6 个入口，没有「手艺」**（`.mtabs` 内才有 7 个） |
| `.modalbox`（经 dock→配方 打开） | x 94.8 / y 3.5 / w 654.3 / h 383 / right **749.1** ≤ 844 / bottom **386.5** ≤ 390 | ✓ fits=true |
| `.mtabs` | n=**7**（recipe/staff/shop/perk/contest/collection/ledger）；overflow=False（sw 1478 = cw 1478）；right 745.2 ≤ 844；每键 61.6×44、字号 29.8px、inViewport 全 true、hitSelf 全 true | ✓ 不溢出、7 键可点 |
| 七键逐个点击 | 每次点击后 `visiblePane` 依次为 recipe→staff→shop→perk→contest→collection→ledger，fits 全 true | ✓ |
| modalbody 横向 | recipe 首次打开 sw 1498 vs cw 1494 → **+4px**（ox=true）；其余 6 个 pane 点击后 ox=false | recipe 轻微 4px 横向溢出，记一笔 |
| 截图 | recheck-landscape-01-entered.png / -02-dock-open.png / -tab-shop.png / -tab-contest.png / -tab-perk.png / -perk-top.png | ✓ |

- **perk `.ptree`（844×390）**：4 列（`grid-template-columns: 362.5px 362.5px 362.5px 362.5px`，换算后每格 158.1×52），cells 4，行 1；树宽 643（sw 1474 = cw 1474），**overflowX=False，anyCellOutOfTree=False，cellOverflowRight=0，cellOverflowLeft=0** → 不溢出。
- shop / contest 打开的截图见上；modalbox 与 `.mtabs` 测量与 recipe 一致（after.fits=true, tabsOverflow=false, bodyOx=false）。

## 3. 手机竖屏 390×844 classic（只记基线；P1–P4 另派，本任务不碰）

| 检查 | 实测 |
|---|---|
| skin / 媒体查询 | `data-classic-skin=v5`；`(orientation: portrait) and (max-width: 640px)` = True；doc 390×844 |
| deep/portrait 命中（主界面） | `.cstep`「炒料」bg `rgb(255, 243, 210)` / color `rgb(23, 24, 32)` / border `2px solid rgb(23, 24, 32)` / shadow `rgb(53, 34, 36) 2px 2px 0px 0px`；`.dishmore` 同；`.chip`「酸笋」同（44×44，fs 20.6766px） |
| deep 命中（modal `.mtabs`） | gap 2px，padL 0px，fs 20.6766px，minW 64.983px，sw 538 = cw 538（容器 w 364.3） |
| 图鉴·四维行 | modalbody sw 627 vs cw 554 → **横向溢出 73px**；`.trow2` right 431.9 vs body right 382.6 → **溢出 +49.4px**；`.twhat` w 272.4 right 374.6（body 内，nowrap） |
| 图鉴·手册 | `details.mpage` ×17；summary 高 **21px**（字号 22.1535px，cursor pointer）→ 触控高度偏小；mpage border-top `1px rgb(201,162,107)` 旧沙 |
| 图鉴 deep 取值基线 | `.cchip` bg `rgb(255, 248, 230)` color `rgb(38, 48, 60)` / `.tcard` `rgb(251, 240, 205)` `rgb(122, 74, 54)` / `.mcell.lock` bg `rgb(244, 228, 188)` / `.mlock` `rgb(122, 74, 54)` / `.tgname` `rgb(38, 48, 60)` / `.tWhat` `rgb(38, 48, 60)` |

- 截图：recheck-portrait-01-entered.png / -02-recipe.png / -03-collection-top.png / -04-collection-legend.png / -05-collection-manual.png

## 4. daily 390×844（deep/portrait 不应命中）

| 检查 | 实测 |
|---|---|
| `data-classic-skin` | `None`（null）；attr `None` |
| 全部样式表含 `data-classic-skin` 的规则数 | **159** 条，其中位于当前命中媒体查询内 **123** 条；portrait media = True |
| 这些规则在 daily 页命中的元素数 | **0**（matchedRuleSamples 空） |
| 抽样 | `.lrow/.empty2/.report/.cchip/.beatbtn.off/.lmeta[style*="color"]/.cstep/.mtabs` 全部不存在（null）；#hud 存在 ×1；body class `` |
| pageerrors | [] |
| 截图 | recheck-daily-390.png |

## 5. 未覆盖 / 说明

- .cchip.on 当前状态 0 个（无选中 chip）未实测其 V5 值
- .mpage .mread 当前状态 0 个（无已读手册条目）未实测
- 账本月报为状态注入（pendingReport）触发，未走自然月底结算流程
- 横屏 dock 只暴露 6 个入口（无手艺/perk）；perk 只能经 .mtabs 进入（本次经 dock→recipe→.mtabs→perk 实测可达）
- 竖屏 P1–P4 由另一子智能体处理；本报告只记基线，不给结论
- D2/D3/D7 之外，其余 pane（配方/员工/店铺/比赛）中只抽了与 D1–D8 对应选择器，未逐元素普查全部旧色

## 6. 产物

- 汇总 JSON：`runs/W0-mb102/recheck-after.json`（含每个 D 项完整 computed 值、raw 片段、对比度）
- 复测脚本：`recheck-after.py`（`desktop|landscape|portrait|daily|all`）→ `recheck-part-*.json`；`recheck-build.py` 合并出本报告
- 截图（27 张，全部 `runs/W0-mb102/recheck-*.png`）：
  - `recheck-daily-390.png`
  - `recheck-desktop-collection-legend.png`
  - `recheck-desktop-collection-manual.png`
  - `recheck-desktop-collection-map.png`
  - `recheck-desktop-collection-top.png`
  - `recheck-desktop-contest.png`
  - `recheck-desktop-ledger-before.png`
  - `recheck-desktop-ledger-months.png`
  - `recheck-desktop-ledger-report.png`
  - `recheck-desktop-perk.png`
  - `recheck-desktop-recipe-beat.png`
  - `recheck-desktop-recipe.png`
  - `recheck-desktop-shop-map.png`
  - `recheck-desktop-shop-quote.png`
  - `recheck-desktop-staff-before.png`
  - `recheck-desktop-staff-resting.png`
  - `recheck-landscape-01-entered.png`
  - `recheck-landscape-02-dock-open.png`
  - `recheck-landscape-perk-top.png`
  - `recheck-landscape-tab-contest.png`
  - `recheck-landscape-tab-perk.png`
  - `recheck-landscape-tab-shop.png`
  - `recheck-portrait-01-entered.png`
  - `recheck-portrait-02-recipe.png`
  - `recheck-portrait-03-collection-top.png`
  - `recheck-portrait-04-collection-legend.png`
  - `recheck-portrait-05-collection-manual.png`
