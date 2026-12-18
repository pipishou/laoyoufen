# 批 MB65′ 任务书（fork51）· 窄屏下面板头「一字一行竖着排 + 压住页签 + 当前页签被顶出屏幕外」

> 派活方：主窗｜日期：2026-12-18｜来源：老板 12-18 拿 iPhone（390×664）真机看到的「面板挤成一团」；主窗用 Playwright + CDP 触摸事件复现并量到了确切数字。

## 〇 工作树与分支

- 工作树：`D:\项目\REA\REA\重构\老友粉店\.agents\worktrees\fork51`（旧树已回收勿引用）
- 起手：`git checkout -B batch/mb65-modalhead main`（main = `f7d5a178`）
- 端口：dev **4249** / preview **4250**（`--strictPort`，用完自停）
- 只许写：`game/src/ui/panels.ts`、`game/src/ui/hud.css`、`game/src/ui/hud.responsive.css`（只动 `.modalhd/.mtitle/.mtabs/.mclose` 相关段落）、`game/src/ui/panels/*.ts`（只因表头改到才动）、`game/tools/mb65.test.ts`、`tools/gate/mb65_probe.py`、`docs/批MB65-窄屏面板头-2026-12-18.md`、`game/data/evidence/mb65-2026-12-18/`
- 不许写：`game/src/sim/**`、`game/src/main.ts`、别的工作树、`docs/ACCEPTANCE.md`、`.junshi/ledger.md`、`runs/**`、别的批的探针/测试
- 四种子逐位不变 **69 889 / 81 324 / 85 613 / 83 044**；不跑替身（纯界面改动）
- 新缺口号从 **P1273** 起，最多 **P1277**

## 一 症状（主窗 12-18 实测，Playwright iPhone 13 描述符 → 可视 390×664）

打开底栏「配方」→ `[data-tab="recipe"]` 后量 `.modalhd` 与子元素：

| 元素 | rect(屏幕 px) |
|---|---|
| `.modalhd` | 7,8,375×202 |
| `.mtitle`（「配方研发 · 汤 / 粉 / 浇头」） | **14,11, 15×195**（15px 宽 → 一字一行竖排，195 高） |
| 页签「配方」 | **-120,86,62×44（屏外）** |
| 页签「员工」 | **-56,86,62×44（屏外）** |
| 页签「店铺」 | 9,86,62×44 |
| 页签「手艺/比赛/图鉴/账本」 | 73 / 137 / 201 / 266, y86, 各 62×44 |
| `.mclose` × | 335,87,44×44 |

- 重叠对：`.mtitle` × 「店铺」= **15×44**（标题压住页签）
- 页签条把前两枚（含当前激活的「配方」）滚到了屏幕外——玩家看不见自己正停在哪一页。
- 主窗也量过：**滑杆本身是好的**（把 `details.beatfold` 点开 `[data-beat-open]` 后 CDP 触摸拖 beat 75→87；soup 滑杆滚到屏中拖 40→90 都生效）。收起的 details 内容在 Chrome 里仍有布局盒但不可点 —— 别把它当 bug 去改。
- 顺带事实：此处视口是 **390×664**（不是 390×844）——量的时候要看真实 `innerHeight`。

## 二 根因线索（先自己核实，别照抄我的猜测）

- `game/src/ui/hud.css:894-916` `.modalhd{display:flex;align-items:center;gap:8px;padding:5px 6px 5px 10px;background:var(--ink)}`、`.mtitle{flex:1;font-size:var(--t-0);letter-spacing:2px}`、`.mtabs{display:flex;gap:3px}`；
- `hud.css:923-931` `.mtabs button{...min-height:var(--tap-floor, max(44px,var(--tap-min)));min-width:...}`（44 屏幕 px 地板）
- `hud.css:3022-3024` `.mtabs{overflow-x:auto;scrollbar-width:none}` `.mtabs::-webkit-scrollbar{display:none}` `.mtabs button{flex:0 0 auto}`
- `hud.responsive.css:101-119` `.mtabs{gap:4px;padding:2px 2px 3px;scroll-snap-type:x proximity}` `.mtabs button{flex:0 0 auto;min-height:var(--tap-floor);min-width:calc(var(--tap-floor)*1.4);font-size:var(--t-tab)}`
- `game/src/ui/panels.ts:84-107 centerTab(strip,btn)`（只改 scrollLeft，带舞台 scale 换算；注释写明不要 scrollIntoView）；`:113-128` 模板 `.modalhd > .mtitle / .mtabs / .mclose`；`:236-282 show()` 里对 `on` 的页签跑两次 centerTab；`:293-303` 点击处理。
- 我未核实的猜想：7 枚页签 + × 占满整行后 `.mtitle` 的 `flex:1` 被压成 15px 宽；页签条可滚动但滚动后当前页签不可见（centerTab 时序/缩放换算要查）。**以你实测为准。**

## 三 修法要求（实现自定，判据必须满足）

1. 窄屏（例如 ≤768 屏幕 px）把 `.modalhd` **排两行**：第一行 = 标题 + ×；第二行 = 页签条（独占整行、可横向滚）。
2. 标题 `white-space:nowrap; overflow:hidden; text-overflow:ellipsis; min-width:0`；390 宽下宽 ≥ 120 屏 px、高 ≤ 50 屏 px。
3. 标题与任何可见页签矩形不重叠（重叠 >2 屏 px 判红）。
4. 当前激活页签**必须完整落在页签条可视框里**（含两端「配方」「账本」）；点任何页签后同样成立。
5. 7 枚页签全部可点/横向滑到，`--tap-floor` 的 44 屏幕 px 地板不动。
6. 桌面 1440×900 不回归（头高不高于现在，仍单行）。
7. 不改任何交互语义（`[data-tab2]` 点击、`.mclose`、`.modalbody` 滚动复位、锚点 `open(tab, anchor)`）。
8. **不许用 `scrollIntoView`**（会连祖先滚，帧差门抓过）；只许改 `scrollLeft`。
9. 注意旧规则：`hud.css:3269-3270` `html.prefs-lean .mtabs…`、`.prefmodal .mclose`（设置弹窗另有一套），别改坏。

## 四 交付判据（探针 `tools/gate/mb65_probe.py`，全 true）

a. 390×664 配方页：mtitle 宽 ≥ 120、高 ≤ 50，且不压任何可见页签
b. 390×664 当前页签「配方」完整可见（btn.left≥strip.left && btn.right≤strip.right）
c. 点「员工」后它可见 + 面板切到 staff；再点「账本」同理
d. 375×667 / 667×375 / 768×1024 / 1440×900 同判据
e. 7 枚页签各 ≥44 屏幕 px
f. 桌面 1440×900 头高 ≤ 现状
g. `--mutate head`（注入旧 CSS 或回滚修复）必红，红样落证据文件
h. `game/tools/mb65.test.ts` 源码断言（新 CSS 字面 + centerTab/scrollLeft 行为）
i. 回归：`mb52 18/18 · mb53 18/18 · mb54 21/21 · mb55 11/11 · mb59 11/11 · mb62 18/18 · mb27b 19/19`
j. `framediff_probe` 30/30（若基准变化须重存并写明「画面变了」原因）
k. `copy_gate` ok
l. 四种子逐位不变
m. tsc 0 · vitest 全量（`--no-file-parallelism`）· `npm run -s build`

## 五 交付物

- 代码 + 单测 + 探针 + 截图证据落 `game/data/evidence/mb65-2026-12-18/` + 文档 `docs/批MB65-窄屏面板头-2026-12-18.md`（开罗怎么做 / 本作怎么做 / 判据 / 探针清单 / 新缺口 / 复现命令）
- 在本分支 commit（别 push main）
- 回执五段式：做了什么 / 一句话是什么 / 数字怎么动 / 探针多少 / 还剩什么 + 下一步建议；附 commit sha、树是否干净、端口是否已停

## 六 别做的事

- 别顺手改 `sim/**`、`SAVE_VERSION`、`MonthRecord`、`main.ts`、别的探针
- 别改 `docs/ACCEPTANCE.md`、`.junshi/ledger.md`
- 别把「拖不动」当 bug 修（主窗已实测拖得动）
- 别跨窗、别自建窗；需要主窗配合就回执里说清
