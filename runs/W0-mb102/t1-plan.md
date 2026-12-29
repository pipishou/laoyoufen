# MB102′ T1 测试计划（Auditor · 只读审计产出）

- 日期：2026-12-29
- 仓库：`D:\项目\REA\REA\重构\老友粉店`，HEAD `71c354a0`（MB101′ 已上线），main 干净（审计时不改产品代码、不提交、不部署）
- 被审基线：preview `http://localhost:4266/`（W0 启动，dist 构建于 11:57，对应 HEAD 71c354a0 / MB101′）
- 注意：审计期间实现者正在并行落 `game/src/ui/classic-v5-deep.css`、`game/src/ui/classic-v5-portrait.css`（未跟踪）并改了 `game/index.html` 一行 `<link>`。**本计划的实测数据全部取自当前 preview（dist=MB101′ 基线），不含实现者 WIP**。T2 正式跑之前必须先 `npm run -s build` 再起新 preview，再跑本计划的用例。
- 审计工具：Playwright Chromium（sync API，只读，不写 dist、不重启 preview）。脚本在 `C:\Users\Mo\AppData\Local\Temp\mb102-audit\`：`desktop_audit.py` / `desktop_audit2.py` / `desktop_ledger2.py` / `mobile_audit.py` / `ports_overflow.py` / `shot_tlegend.py` / `probe_restart_summary.py` / `shot_restart.py`。
- 审计截图：`runs/W0-mb102/audit-*.png`（本文件引用的都是这些）。

---

## 1. 审计口径（怎么进、怎么量）

| 场景 | 视口 / 能力 | 进入流程（全部实测通过） |
|---|---|---|
| classic 桌面 | 1440×900，`is_mobile=false` | `/?mode=classic&seed=11` → `.sitecard` → `[data-site="alley"]` → `[data-chips] .chip`(第 1 个) → `[data-open]:not([disabled])` → 等 `.sitecard` 移除 → `#bottombar [data-tab="<tab>"]` 打 `.modal` |
| classic 手机竖屏 | 390×844，`is_mobile=true, has_touch=true, dsf=2`（iPhone Safari UA） | `/?mode=classic&seed=11` → `.sitecard` → `[data-site="alley"]` → `[data-chips] .chip` → `[data-open]` → 等 sitecard 移除 → 首次引导点「不用教了/先关掉」→ `[data-openpill]` 为营业开关；数据面板是 `#topbar button.databtn[data-hud-data]` → `#datahud` |
| classic 手机横屏 | 844×390，`is_mobile=true, has_touch=true, dsf=2` | 同上；进入后 `body.has-dock.dock-collapsed`，`#phone-dock [data-dock-toggle]` 展开 → `#phone-dock [data-tab="<tab>"]` 打 `.modal` |

- 七个深层页签（`.modalhd .mtabs [data-tab2]`）：`recipe 配方研发 / staff 员工 / shop 店铺 / perk 手艺 / contest 大赛 / collection 图鉴 / ledger 账本`。
- 弹层结构（`panels.ts`）：`.modal > .modalbox.card > .modalhd(.mtitle[data-mtitle], .mtabs, .mclose[data-mclose]) + .modalbody > section.pane[data-pane="…"]`。
- 状态注入只用只读页面里的 `window.__laoyou.state`（已暴露）+ `window.__laoyou.refresh()`；备注入的：员工 3 人（含 resting、rally）、账本 pendingReport + 3 个月 + 1 年 + 3 条事件、比赛 results（**注入未渲染出结果区，见 §4 备注**）。注入只为截到"平时第一天看不到"的状态，不改任何数值逻辑。
- 首日引导（`.guide-goal` / `.guide-coach`）在桌面和竖屏都会盖在页面/弹窗顶部：这是首日教程行为，不是 MB102 配色问题。T1 截图/量测前统一先关掉引导（按钮文案 `不用教了` / `先关掉`）。
- 严重度：**S1 严重**（真实裁切/不可读/功能受阻或大面积旧配色）、**S2 一般**（明显可见的旧配色/不一致，但能用）、**S3 轻微**（打磨，尺寸差几像素等）。

---

## 2. 结论摘要（真实缺口，先给清单）

**桌面（classic 七个深层页签，1440×900）**：MB101′ 的 `.sechd` 墨蓝头、`.ptree/.pc` 四列、`.dayreport`、`#datahud` 都已是 V5 墨蓝/米黄，**没有**发现旧的棕底大色块；残留的是**逐行点线、行底色、状态按钮、硬编码字色、低对比沙色**五类。20 张截图逐页看过 + computed style 全量比对（含 border/shadow/pseudo）。

| # | 缺口（真实） | 证据（截图 · 选择器 · 源码行号 · 实测值） | 级别 |
|---|---|---|---|
| D1 | 处处旧沙色**点线分隔**：账本/比赛/店铺/员工/配方/图鉴/月报里的行底边仍是 `1px dotted rgba(195,173,132,.75)` | `audit-desktop2-ledger-months.png`、`-staff-rally.png`、`-contest-top.png`、`-shop-quote.png`、`-portrait-shop-restart.png`；选择器 `.lrow`（员工名册/擂台/赛事阶梯/城区列表/配方行/账本月行）与 `.empty2`；`game/src/ui/hud.css:1270`（`.lrow{border-bottom:1px dotted rgba(195,173,132,.75)}`），`hud.css:1588`（`.empty2` 同色）。首屏 computed 命中：比赛 37、店铺 159、配方 3、账本 8、员工 9 | S2 |
| D2 | 月报/年度结算卡仍是大块**旧琥珀底** `rgba(255,200,69,.28)` | `audit-desktop2-ledger-report.png`：「第 1 年结算 A / 营收 ¥52,350 / 目标 ¥180,000 / 奖金 ¥2,000 / 收下奖金」，内文 fs15 墨色没问题，卡片底是旧黄；`game/src/ui/hud.css:1677`（`.report{background:rgba(255,200,69,.28)}`） | S2（面积最大） |
| D3 | 员工"今天休息"行仍是**旧金底** `rgba(255,200,69,.22)` | `audit-desktop2-staff-rally.png` 小陆行淡琥珀底；`game/src/ui/hud.css:1274`（`.lrow.resting{background:rgba(255,200,69,.22)}`） | S2 |
| D4 | 图鉴/比赛/成就里的**沙色文字**对比度不足（V5 变量当正文色误用，不是旧棕但是读不清）：锁定 `?` 格 `#c9a26b` on `#f4e4bc` = **1.88:1**；`.tgname`（"街道办级 · 0/5"、"开张头几天 0/5"）`#c9a26b` on `#fbf0cd` = 2.08:1；`.tcard` 锁定态、`.mcell.lock`、`.nrow2.locked` 同样 | `audit-desktop-collection-top.png`、`audit-desktop2-collection-s0700.png`、`audit-portrait-collection-tlegend.png`（成就 0/30 一排虚线框）；选择器 `span.cchip`（computed color rgb(201,162,107) on rgb(244,228,188)）、`.tgroup>.tgname`、`.tcard`（locked）、`.mcell.lock b`、`.nrow2.locked`；参照：V5 `--wood #7a4a36` on `#fbf0cd` = 6.45:1 | S1（可读性） |
| D5 | 店铺"店面平面图"的**旧暖棕投影**：`.shopmap` 内圈 + 硬投影 `rgb(122,74,54) 0 0 0 2px inset, rgba(47,33,24,.35) 4px 4px 0`；`.sm`/`.smk` 内投影 `rgba(90,70,50,.18)` | `audit-desktop2-shop-s03400.png`（图例块）；`game/src/ui/hud.css:2545`、`:2553`、`:2591` | S3 |
| D6 | 店铺"来源说明"两处**硬编码内联字色** `style="color:#8a7a63"`（taupe，3.66:1 on `#fbf0cd`） | `audit-desktop2-shop-quote.png`「培训一个煮粉师傅，至少要一两个月才能出师…」；`game/src/ui/panels/shop-sections-a.ts:41`、`:92`；computed rgb(138,122,99)，首屏 25 个 `.lmeta` 节点。同屏其它 `.lmeta` 已是 V5 wood（6.45:1），只有这两处掉队；`game/src/ui/classic-v5-deep.css:291` 的 WIP 注释已点名 | S2 |
| D7 | 尊贵火候折页里的**禁用按钮仍是旧墨棕** `.beatbtn.off{color:rgba(36,28,20,.45)}` | `audit-desktop2-recipe-fold.png`（"三拍做粉"折页，起锅/加汤 灰棕字）；`game/src/ui/hud.css:3995` | S2 |
| D8 | 手艺树锁定节点投影 `3px 3px 0 #d9c7a0`（V5 沙色，不是旧 hex，但投影偏浅） | `game/src/ui/classic-v5.css:610`（MB101′ 自己写的）；`audit-desktop-perk-top.png`。**可不动**，见 §3 | S3（可选） |
| D9 | 其它旧 rgba 只在 daily/通用件里：`hud.css:102/127` `.card` 投影、`hud.css:618` `.cust` 点线、`hud.css:1895` `.toast`、`arena.css` 11/27/41/81/106/115/137/229/289/299 的 `rgba(47,33,24,…)`（daily 竞技场）。classic 深层页里**未见**这些直接露出来 | 仅作备忘：**不属于本批 classic 范围**，不要去全局替换（会打到 daily） | 不做 |

**手机竖屏 390×844（classic）**：进入流程、营业条、数据面板、更多菜单、七个页签弹层**都能用**，字号整体可读（弹层内有 zoom-fit，正文 19–23px），没有 0 宽高以外的 `<12px` 文字。真实缺口 4 条（1 条裁切 + 3 条触控/字号）：

| # | 缺口（真实） | 证据（截图 · 选择器 · 实测） | 级别 |
|---|---|---|---|
| P1 | **图鉴「四维」说明行在竖屏被右裁 49px**：`.trow2` 宽 418px，右边界 431.9 vs modalbody 右 382.6；`.twhat` `white-space:nowrap`（sw=487=cw）；四行"味/镬/饱/相"的说明每行末尾被切（"…粉身挂不挂…"被截）。modalbody `overflow-x:auto` → 只能横向滑才看全，页面本身不横滚 | `audit-portrait-collection-tlegend.png`；选择器 `.pane[data-pane="collection"] .tlegend .trow2` / `.trow2 .twhat`；modalbody scrollWidth 627 vs clientWidth 554（layout px）；其余 6 个 pane 无溢出 | **S1（真实裁切）** |
| P2 | **图鉴「阿婆的笔记本」17 条手册折叠行，可点高度只有 21px**（`details.mpage > summary` 362×21，fs 22.15，cursor:pointer；相邻行 top 间距 25–26px），远低于 44px 触控地板，手指很难点开 | `audit-portrait-collection-manuals.png`；选择器 `.pane[data-pane="collection"] details.mpage > summary`，共 17 个 | **S2（触控）** |
| P3 | 店铺「换一局」：`[data-act="restart"]`「新开一局」按钮 **39×44、字号 13.33px**（全弹层最小，其它按钮 20.68px 同档），在竖屏掉到说明文字下方左对齐，而文案写"点右边" | `audit-portrait-shop-restart.png`（"换一局"段：存档只保留这一局…点右边（会清掉现在的存档）→ 下方小按钮 新开一局）；父 `.lrow`，pane=shop；实测 w39 h44 fs13.3333 | S2 |
| P4 | 小宽度按钮（高 44 达标、宽 42 差 2px；1 个 35px）：店铺 `.lbtns button`（toggleside 42×44 ×4、buybowl 42×44 ×3 + 35×44 ×1、buystyle 42×44 ×2、buy 42×44 ×2）、员工 `[data-act="hire"]` 42×44 ×3、比赛 `[data-act="tourney"]` 42×44 ×24 | 实测（mobile_audit.py 输出），触控差 2px 属轻微 | S3 |

竖屏**已可用（不用改，别重复报）**：
- 进入流程 6 步全通、无 pageerror、`docW==390` 无整页横滚（`audit-portrait-01..05`）。
- 底部 6 个页签 + 「更多」按钮均 53×44；顶栏「数据」44×44；`#datahud`（数据面板）379×628 在屏内，设置/音乐/热潮 120×44，内容字号大、无小目标（`audit-portrait-06-datahud.png`）。
- 「更多」展开：收起/×1/×4/×8/×16 均 44×44，存档状态与接续码 WENX7E 可见（`audit-portrait-more-menu.png`）。
- 弹层 `.modalbox` 379×833，在屏内；关闭 ×44×44；页签条 7 个 tab 高 44，条宽 665 layout px > 可视 538 → **横向滑条 + 右侧」箭头提示**（首屏"账本"需滑一下；滑到"图鉴"时"配方"被左裁，是滚动条正常行为，不是裁切 bug）；配方子页签 `[data-recipe-sub]` 88×44。
- `[data-openpill]` 是开门/打烊开关，**不是**数据面板入口；引导可关、关后右侧"？引导"可恢复。都正常。

**手机横屏 844×390（classic）**：**未发现回归**（MB99 的三栏/dock 收起、MB101 的手艺树 4 列都在）。`audit-landscape-01..06.png`、`audit-landscape-tab-*.png`。
- 进入后 body 为 `has-dock dock-collapsed`，`#phone-dock` 高 55，`[data-dock-toggle]` 44×44 + 「● 开门营业」115×44 可见；点开后 6 个 tab、×1..×16、配料都在 dock 内（`audit-landscape-06-dock-open.png`）。
- 四个被抽测的页签（recipe/staff/ledger/collection）弹层均 `box` x95 y3/6 w654 h383/378，bottom ≤ 390、right ≤ 844（`fits=true`）；`.mtabs` sw==cw==1478（横屏七个小页签一次全显，不用滑）；关闭 44×44；modalbody sw==cw（无横向溢出）；`inter=5`、`small(0)`、无 pageerror。
- 未抽测 shop/contest/perk 横屏弹层（时间），T1 里补上（T20）。

**daily 模式**：本轮未观察到 classic 样式外泄入口；WIP 的 `classic-v5-deep.css` 头部注释声明只作用于 `html[data-classic-skin="v5"]`，T1 用静态前缀检查 + daily 实跑锁住（T21）。**实现者注意**：两处新增 CSS 文件里每条规则都必须挂在 `html[data-classic-skin="v5"]` 下（含 `@media` 里的）。

---

## 3. 给实现者的建议（先做什么、不该做什么）

**优先（按影响×成本）**
1. **P1 图鉴四维行裁切（S1）**：`classic-v5` 范围内让 `.trow2`/`.twhat` 允许换行（`white-space:normal` + 行高/间距微调），或把"味/镬/饱/相 + 点阵"与说明拆两行。**这是布局改动，不是颜色覆盖** —— 只改色的 `classic-v5-deep.css` 解决不了它，需要显式允许一小块布局改动并写进说明。
2. **D4 沙色低对比（S1 可读性）**：所有把 `--sand/#c9a26b` 当**文字/虚线框**用的地方（`.cchip` 锁定、`.tgname`、`.tcard` 锁定、`.mcell.lock`、`.nrow2.locked`）改用可读的 V5 墨/木色或更深一档的沙（目标 ≥ 3:1，正文 ≥ 4.5:1）；保留没解锁的"淡"感觉可以靠缩小字重/浅底而非 1.88:1 的字色。
3. **D2/D3 两块旧琥珀底（S2，面积最大）**：`.report` 与 `.lrow.resting` 改成 V5 纸金（如 `#fff8e6` + 2px 金边 / 浅金 tint 用 `--gold` 的 rgba），别再出现 `rgba(255,200,69,…)`。
4. **D1/D5 旧沙点线与旧棕投影（S2/S3，机械替换）**：`.lrow`/`.empty2` 的 `rgba(195,173,132,.75)`、`.shopmap/.sm/.smk` 的 `rgba(47,33,24/.35)`、`rgba(90,70,50,.18)` → V5 墨/木的淡 tint；`.card`、`.cust`、`.toast` 若在 classic 深层里出现再收，不要动 `arena.css`。
5. **D6 硬编码 `#8a7a63`（S2）**：优先改 `game/src/ui/panels/shop-sections-a.ts:41` 与 `:92` 两处内联 style 为 class（`lmeta quote`）或删掉——CSS 用 `[style*="color"]` 覆盖是次选（注释里已写，能用但不干净）。
6. **D7 `.beatbtn.off`（S2）**、**D8 `.pc` 投影（S3 可选）**。
7. **P2 手册 summary 触控高度（S2）**：`summary{display:block;padding:10px 0;min-height:44px}` 一类，视觉上仍是"一行标题"但可点面 44px；注意别把 17 行撑得太长（可 `padding:6px 0` + `line-height:32px`）。
8. **P3「新开一局」**：min-width 44 / `min-height:44` 已够，字号提到与同行一致（≥18 CSS px 渲染），或干脆把它移回文案右边（`display:flex;justify-content:space-between`）；也可把"点右边"改成不依赖方向的文案。**别改它的确认逻辑**（会清存档）。
9. **P4 42px→44px**：`min-width:44px` 给 `.lbtns button`、`[data-act="hire"]`、`[data-act="tourney"]`。低成本，顺手。

**不该做**
- 不改 `game/src/ui/classic-v5.css:11–24` 的 V5 变量/基础 token；不回退 MB101′ 的 `.sechd`（554–589）、`.ptree/.pc` 四列（591–637）、MB100 的 `.dayreport`/`#datahud`、MB99 的弹层壳与横屏（274–313、323–465）。T23 旧探针要看的就是这些。
- 不碰 `arena.css` 的 `rgba(47,33,24,…)` 与 daily 的 `.toast/.card/.cust` 全局规则（arena 是 daily 竞技场皮肤，改了 daily 就动了）。
- 不修改 `display/visibility/尺寸/事件/文案逻辑` 去"顺手优化"布局（除 P1/P2/P3/P4 这四处被点名的）；不改任何经济/数值/模拟；不动 `dist/`、不重启 preview、不跑全量门。
- 不新增图片/字体/依赖；不搞 `!important` 海；不把颜色写到 `panels/*.ts` 更多地方（D6 是往回改不是往外加）。
- 比赛 results 子页目前**没有被可靠截到**（见 §4），别声称"结果区已改"；让 T1 覆盖"赛事阶梯/擂台/上场按钮"这些真实可见的即可。

---

## 4. 审计备注 / 没覆盖到的

- **比赛 results 注入未生效**：向 `s.contest.results` 注入 `[{place:1,name:'南宁老友粉大赛',prize:500},{place:2,name:'城南米粉争霸',prize:200}]` 后画面仍只有"不是比赛月 · 还有 5 个月 / 擂台 / 赛事阶梯（街道办级 0/5）"，没出现结果区；可能是字段形状不对或另有渲染条件。**未验证结果区样式**，T1 不写"结果页已核"。
- 未抽测横屏的 shop / contest / perk 弹层（只抽了 recipe / staff / ledger / collection），T20 补齐；未做 360/412 宽度的对照（实现者自有 portrait 测试覆盖了 360/390/412，见 `runs/W0-mb102/portrait-*.png`）。
- 桌面首日引导会盖住弹层顶部（`.guide-goal/.guide-coach/.guide-focus`）；截图里出现的引导气泡/放大镜不是配色缺陷。T1 先关引导再留证。
- 桌面 `.pane[data-pane="shop"]` 超长（scrollHeight 约 18.5k CSS px ≈ 30644 layout px），审计用分段截图（s00000…s17500）；T1 只需要覆盖"店面平面图/来源说明/手艺-练/换一局"几个代表段。

---

## 5. T1 用例清单（MB102′）

通道代号：`DESK` = desktop chromium 1440×900；`P390` = 390×844 is_mobile+has_touch dsf2；`L844` = 844×390 is_mobile+has_touch dsf2；`PROBE` = `tools/gate/mb102_probe.py`（Playwright + preview）；`HUMAN` = 人工/真机。全部用例在 `npm run -s build` 后新 preview 上跑。断言里的"旧色"= `rgba(195,173,132`、`rgba(255,200,69`、`rgba(47,33,24`、`rgba(90,70,50`、`rgb(138,122,99)`、`color:#8a7a63`、`#c9a26b` 当文本色、`rgba(36,28,20,.45)`。

### A. 桌面深层页配色（自动可判为主）

| id | title | method | channels | expected | severity |
|---|---|---|---|---|---|
| MB102-T01 | 七页签无旧色 census | DESK 注入状态后逐页签遍历 `.pane[data-pane]` 全部可见后代（含伪元素），统计 computed `color/background-color/border-*-color/box-shadow/background-image` 命中"旧色"清单的节点数 | DESK, PROBE | 命中 = 0（白名单：`.pc` 的 `#d9c7a0` 若保留则单列 allowlist；`.sechd` 的 rgb(38,48,60)/rgb(244,228,188) 必须仍在） | S2 |
| MB102-T02 | 账本月报/年度结算卡配色 | DESK：`s.pendingReport=true`（或注入等价的第 1 年结算 DayReport）→ ledger → 量 `.report` 的 computed background/border/color | DESK, PROBE | `.report` 背景不再是 `rgba(255,200,69,0.28)`；落到 V5 纸金/白卡系（与 `--paper2 #fff8e6` 或 `--gold #d7a343` 同族）；卡内文字对比度 ≥ 4.5:1；截图 `audit-desktop2-ledger-report.png` 对照 | S2 |
| MB102-T03 | 账本内嵌卡：月行/年行/老街坊报/投资账/事件 | DESK 注入 3 个月 + 1 年 + 3 条 `events.log` → ledger；量 `.lrow.compact`、`.lrow`、`.empty2`、`[data-evlog]`、`[data-ledger-invest]` 的 borderBottom/boxShadow/background | DESK, PROBE | 无 `rgba(195,173,132,.75)` 点线；无旧琥珀底；月行等级徽 A/B/C 颜色可辨 | S2 |
| MB102-T04 | 图鉴锁定态对比度（cchip/tgname/tcard/mcell/nrow2） | DESK collection 初始（全锁）+ 打开 1 个 `details.mpage`；用 WCAG 相对亮度算 `span.cchip`、`.tgroup>.tgname`、`.tcard` 锁定、`.mcell.lock b`、`.nrow2.locked` 的 fg/bg 对比度 | DESK, PROBE | 每个 ≥ 3.0（正文 ≥ 4.5）；沙色当字色的 1.88/2.08 不得再出现；`.nrow2.locked` 虚线边不再是沙色 | S1 |
| MB102-T05 | 图鉴详情星标/进度/成就 | DESK collection 滚到 四维/成就 段（`audit-desktop2-collection-s2300/s2900.png`）；量 `details.mpage[open]` 内星标/进度条/成就框 | DESK, PROBE | 星标不再靠旧金/沙；成就虚线框文字 ≥ 3:1；无旧色命中 | S2 |
| MB102-T06 | 比赛子页：赛事阶梯/擂台/报名按钮 | DESK contest（首日 + 注入 `results` 若日后能渲染）；量 `.tgroup>.tgname`、`.tgroup .lrow`、`.widebtn`（可点/锁定/已报名 `:disabled`/`.on`） | DESK, PROBE | 阶梯行底边非旧点线；`.tgname` 对比度 ≥ 3.0；可点 widebtn 为 V5 红/墨实底白字，锁定态非旧棕 | S2 |
| MB102-T07 | 员工页：名册/休息/擂台/候选/雇佣按钮 | DESK 注入 roster（阿强 cook 疲劳 95 + rally、阿梅 server、小陆 prep resting）→ staff（`audit-desktop2-staff-rally.png`）；量 `.lrow`、`.lrow.resting`、`.rallybox`、`.crewbox`、`.empty2`、`[data-act="hire"]` | DESK, PROBE | `.lrow.resting` 背景非 `rgba(255,200,69,.22)`；名册行底边非旧点线；rally 框可读；hire 按钮四态不旧棕 | S2 |
| MB102-T08 | 店铺页：平面图/来源说明/手艺-练/换一局 | DESK shop 滚到 店面（`audit-desktop2-shop-s03400.png`）、来源说明（`-shop-quote.png`）、火候（`-portrait-shop-restart.png` 同段）；量 `.shopmap`/`.sm`/`.smk` 的 box-shadow、`.lmeta`（shop-sections-a 的 v.def.line / v.line 两处）的 color、`.lbtns button` 各态 | DESK, PROBE | `.lmeta` 两处 color == rgb(122,74,54)（或 V5 wood 系，对比 ≥ 4.5:1），不再有 `rgb(138,122,99)`；`.shopmap/.sm/.smk` 无旧棕投影；`.lbtns button` 正常/`.on`/`:disabled`/`.ghost` 配色为 V5 | S2 |
| MB102-T09 | 配方页：火候折页三拍按钮/子页签 | DESK recipe → 展开火候折页（`audit-desktop2-recipe-fold.png`）；量 `.beatbtn`（含 `.off`）、`.beatmeter .bzone/.bcore`、`[data-recipe-sub]` | DESK, PROBE | `.beatbtn.off` 颜色不再是 `rgba(36,28,20,.45)`（改浅墨/浅木，可辨为禁用但非旧棕）；其余按钮 V5 | S2 |
| MB102-T10 | 手艺页不回归 | DESK perk（`audit-desktop-perk-top.png`）；量 `.ptree .pc` 四列列数、`.pc` 投影/边框、`.sechd` | DESK, PROBE | 4 列仍成立（`getComputedStyle(.ptree).gridTemplateColumns` 4 值）；`.sechd` 仍是 rgb(38,48,60)；`.pc` 投影若非 `#d9c7a0` 需与 V5 一致且不破对比 | S2 |
| MB102-T11 | 桌面截图对照（人工抽检） | DESK 七页签各 top/mid/bottom + 注入态截图，人眼对照 `audit-desktop*.png` 风格 | HUMAN | 无大块旧琥珀/旧沙底；点线/字色统一为 V5 墨/木；无新引入的对比不足或"补丁感" | S2 |

### B. 手机竖屏可用性（自动 + 人工）

| id | title | method | channels | expected | severity |
|---|---|---|---|---|---|
| MB102-T20 | 竖屏进入流程 + 整页不横滚 | P390：`/?mode=classic&seed=11` → `.sitecard` → `[data-site="alley"]` → `[data-chips] .chip` → `[data-open]` → sitecard 移除 → 关引导 → `[data-openpill]` 可点；断言 `document.documentElement.scrollWidth <= innerWidth`、无 pageerror | P390, PROBE | 6 步全通；docW == 390；无 pageerror；`[data-openpill]` rect 390×52；`#cook/#right/#tray/#bottombar` 在屏内 | S1（回归锁） |
| MB102-T21 | 竖屏弹层壳：适配/页签/关闭 | P390 逐页签开弹层（≤ 7 个）：`.modalbox` rect ⊂ viewport；`.mclose` ≥44×44；tab 高 ≥44；`.mtabs` 可横滑露出"账本"与"图鉴"（scrollLeft 到末端能完整看到 账本）；子页签 `[data-recipe-sub]` ≥44 高 | P390, PROBE | box fits、close 44、tab h≥44、七个 tab 均可点中（scrollIntoView 后点击成功切换 pane title）；`#hud .modal` 不超出视口 | S1 |
| MB102-T22 | 图鉴四维说明行不裁切（P1） | P390 collection → 滚到 `.tlegend`；量 `.trow2`/`.twhat` rect 与 modalbody 右边界；断言 `.modalbody.scrollWidth <= clientWidth + 1` 且每个 `.trow2` right ≤ body.right | P390, PROBE | 四行不再溢出 49px；文本完整可见（换行或拆行皆可）；modalbody 无横向滚动；截图与 `audit-portrait-collection-tlegend.png` 对照 | **S1** |
| MB102-T23 | 图鉴手册折叠行触控高度（P2） | P390 collection；量 17 个 `details.mpage > summary` 的 rect | P390, PROBE | 每个 h ≥ 44（w ≥ 44）；点第 1 个 summary 能展开 `.mread/.mgist/.mbody`，再点收起 | S2 |
| MB102-T24 | 店铺「新开一局」尺寸与文案一致（P3） | P390 shop → `scrollIntoView([data-act="restart"])`；量 rect、font-size、它与说明文字的相对位置 | P390, PROBE | w ≥ 44、h ≥ 44、渲染字号 ≥ 18 CSS px（或与相邻正文同级）；若文案仍写"点右边"，按钮必须在其右侧/同一行；否则改文案（二选一，写进实现说明） | S2 |
| MB102-T25 | 全弹层小触控目标清零（P4） | P390 七个页签可见的 `button, a, summary, [role=button], label`：记录 rect < 44×44 的（排除装饰 span / 隐藏） | P390, PROBE | 可见可点控件 0 个宽或高 < 44（至少：hire、tourney、lbtns button、restart 都 ≥44）；输入框 input 可豁免（但 ≤ 23px 高的店铺改名输入框需确认可点中） | S3 |
| MB102-T26 | 竖屏数据面板 | P390 点 `[data-hud-data]` → `#datahud` 可见；量 rect、5 行数据、设置/音乐/热潮/关闭按钮；点 `.dataclose` 关闭 | P390, PROBE | `#datahud` ⊂ viewport；按钮 ≥44；行文 ≥ 16px 渲染；关闭后 `display:none` | S2（回归锁） |
| MB102-T27 | 竖屏「更多」菜单 | P390 点 `button.dockmore[data-dock-more]`；量 收起/×1/×4/×8/×16 与 存档/接续码 文本可见 | P390, PROBE | 五个按钮 ≥44×44 且在一屏内；"存档 已保存 / 接续码 XXXXXX" 可见且不截断 | S2（回归锁） |
| MB102-T28 | 竖屏无微字（<12px 渲染） | P390 七个页签 + 主界面：遍历可见文本节点 computed font-size（宽高为 0 的装饰 span 排除） | P390, PROBE | 0 个 < 12px；记录最小字号（应为 13.33 的 restart 修后 ≥18，或整体最小 ≥ 12） | S3 |
| MB102-T29 | 竖屏首次引导可关可恢复 | P390 进入后 `.guide-goal`/`.guide-coach` 出现 → 点 `不用教了`/`先关掉` → 两者 rect 为 0；右侧"？引导"出现并可点恢复 | P390, PROBE | 关掉后不遮挡画布与弹层；恢复按钮 ≥44 | S2（回归锁） |
| MB102-T30 | 竖屏真机观感 | 真机/浏览器设备仿真人工看：iOS Safari 的安全区（刘海/底部横条）、字体栅格、滑动惯性、tab 条横滑手感、P2 行点按是否好点 | HUMAN | 无内容被安全区遮住；底部条不被 Home indicator 压；tab 横滑顺畅；四维/手册触控手感可接受 | S2 |

### C. 手机横屏不回归（MB99 锁）

| id | title | method | channels | expected | severity |
|---|---|---|---|---|---|
| MB102-T31 | 横屏进入 + dock 收起/展开 | L844 进入流程 → 断言 body `has-dock dock-collapsed`、`#phone-dock` 高 ≈55、`[data-dock-toggle]` ≥44；点开后出现 6 个 tab + 全部 speed + 配料 | L844, PROBE | dock 收起态只有 toggle + 开门营业；展开后所有项可见在屏内；无 pageerror；docW == 844 | S1（回归锁） |
| MB102-T32 | 横屏七页签弹层适配 | L844 点开全部 7 个页签（含上次未抽的 shop/contest/perk）：`.modalbox` bottom ≤ 390、right ≤ 844、h 在屏内；`.mtabs` sw==cw（七 tab 一次全显）；`.mclose` ≥44；modalbody 无横向溢出 | L844, PROBE | 7/7 fits=true、tsw==tcw、close 44、bodySW ≤ bodyCW + 1 | S2 |
| MB102-T33 | 横屏手艺树四列不回归（MB101） | L844 perk：`.ptree` 列数 = 4；`.pc` 行数/分布与 MB101 一致 | L844, PROBE | 4 列仍在，无挤压重叠（`.pc` rect 两两不重叠） | S1 |
| MB102-T34 | 横屏截图对照 | L844 七页签截图（`audit-landscape-06-dock-open.png`、`-tab-*.png` 对照） | HUMAN | 三栏/弹层无破版，无竖屏样式漏进横屏 | S2 |

### D. daily 默认不受影响

| id | title | method | channels | expected | severity |
|---|---|---|---|---|---|
| MB102-T40 | daily 默认入口无 v5 皮肤 | 不写 `mode` 打开 `/`（默认 daily）：断言 `html[data-classic-skin]` 不为 `v5`（无 classic-v5 样式生效）；`.pane[data-pane="shop"]` 的底色/边框与 MB101′ 基线一致；截图 hash 对照（或 framediff 由实现者决定是否重存基准） | 浏览器/PROBE | daily 根皮肤不变；无 v5 选择器命中（`document.querySelectorAll('.pc')` 等 classic-only 节点为 0 或样式不生效） | S1 |
| MB102-T41 | 新增 CSS 只挂在 classic-v5 作用域 | 静态检查 `game/src/ui/classic-v5-deep.css`（及实现者新增的 portrait/其它 css）：每条规则（含 `@media` 内）选择器前缀包含 `html[data-classic-skin="v5"]`；不含裸 `body`/`.card`/`button` 全局规则；文件里不出现 `arena` / `daily` 相关选择器 | PROBE（grep/AST 简单脚本）, HUMAN 复核 | 越界规则 0 条；`index.html` 只多一行 `<link>`（或在 build 中注入），不删旧 link | S1 |
| MB102-T42 | 经济零变动：四种子逐位不变 | 本批只动 CSS → `npm run -s probe:standin` 四种子输出与 MB101′ 账本/文档记录逐位比对；`vitest` 用例数只增不减 | PROBE（命令）, HUMAN 核对 | 四种子月均营收/日均碗数/总流失率/期末现金 **完全一致**；vitest 数量 ≥ 上批 | S0（纪律） |

### E. 旧回归探针（各跑一次，全 true）

| id | title | method | channels | expected | severity |
|---|---|---|---|---|---|
| MB102-T50 | `mb101_probe.py` 全 true | 新 build + 新 preview 上跑 `python -X utf8 tools/gate/mb101_probe.py`（自设超时 420s + 落日志 + 看 mtime，遵守 AGENTS.md 六节坑表） | PROBE | 输出全 true；覆盖 `.sechd` 墨蓝头、`.ptree` 四列、dayreport、datahud、横屏手机交互 | S1 |
| MB102-T51 | `mb100_probe.py` 全 true | 同上 | PROBE | 全 true（根调色板 / dayreport / #datahud） | S1 |
| MB102-T52 | `mb99_probe.py` 全 true | 同上 | PROBE | 全 true（landscape 三栏 + 弹层壳 + 手机交互） | S1 |
| MB102-T53 | 本批新探针 `tools/gate/mb102_probe.py` 全 true | 实现者新增；须覆盖 T01/T02/T04/T10/T20–T27/T31–T33 的自动断言，截图落 `game/data/evidence/mb102/` | PROBE | 全 true；任何一条为 false 视为本批未完成 | S0（交付） |

**自动 vs 人工**
- 可自动判（机器出布尔/数字）：T01–T10、T20–T28、T31–T33、T40–T43、T50–T53。多数就是"computed style 命中旧色 = 0 / rect 在边界内 / 对比度 ≥ 阈值 / 列数 == 4 / 全 true"。
- 只能人工或真机：T11、T30、T34（观感、"像不像同一套皮"、iOS 安全区/字体/手感）；T41 可由脚本初筛但要人复核规则语义；T42 的数字比对建议人核一遍账本原值（防脚本自己读自己）。
- 注：T22/T23/T24/T25 的期望值已经是"数字型"，**不依赖审美**，实现者可以直接写成探针断言。

---

## 6. 复现命令（只读）

```powershell
# 审计脚本在 C:\Users\Mo\AppData\Local\Temp\mb102-audit\，全部只读，不写仓库产品文件
cd C:\Users\Mo\AppData\Local\Temp\mb102-audit
python -X utf8 desktop_audit.py      # 七页签 census + 分段截图 -> runs\W0-mb102\audit-desktop-*.png
python -X utf8 desktop_audit2.py     # 注入态 census + 截图 -> audit-desktop2-*.png
python -X utf8 desktop_ledger2.py    # 账本 pendingReport/月/年/事件
python -X utf8 mobile_audit.py portrait   # 390x844 全量 -> audit-portrait-*.png
python -X utf8 mobile_audit.py landscape  # 844x390 -> audit-landscape-*.png
python -X utf8 ports_overflow.py     # 各 pane 横向溢出诊断（T22 的判定逻辑原型）
python -X utf8 shot_tlegend.py       # audit-portrait-collection-tlegend.png + 四维行实测
python -X utf8 probe_restart_summary.py  # 手册 summary / restart 实测 -> audit-portrait-collection-manuals.png
python -X utf8 shot_restart.py       # audit-portrait-shop-restart.png

# T2 正式跑（实现者 build 之后；本审计未跑）
cd D:\项目\REA\REA\重构\老友粉店\game; npm run -s build
# 新 preview（另起端口或将正在监听 4266 的 preview 指向新 dist，由 W0 决定，不要双开）
python -X utf8 tools\gate\mb102_probe.py
python -X utf8 tools\gate\mb101_probe.py
python -X utf8 tools\gate\mb100_probe.py
python -X utf8 tools\gate\mb99_probe.py
```

---

## 7. 留痕（审计期间的工作区状态）

- `git status -sb`：`M game/index.html`、`?? game/src/ui/classic-v5-deep.css`、`?? game/src/ui/classic-v5-portrait.css`、`?? game/tools/mb102-pages.test.ts`、`?? game/tools/mb102-portrait.test.ts`、`?? runs/W0-mb102/` —— 除 `runs/W0-mb102/` 外均为实现者并行产出，Auditor 未改任何产品文件、未提交、未部署、未重启 preview。
- `runs/W0-mb102/` 里 `audit-*.png` 与 `t1-plan.md` 为 Auditor 产出；`portrait-*.png/json/err`、`current-portrait-open-390.png`、`shot_classic_portrait.py`、`portrait.log` 为其它成员产出，未改动。
