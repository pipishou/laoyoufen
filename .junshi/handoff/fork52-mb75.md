# 批 MB75′ 任务书（fork52）· 配方面板手机版重做：去掉「左侧 175px 长条下滑」

> 派活方：主窗｜日期：2026-12-19｜来源：老板 m18491 原话「点击配方只有左侧长条下滑」「我的目标是简便的操作、简洁直观的界面，让人舒服的 UI」
> 先读（只读）：`docs/研究-游戏UI与人机交互-2026-12-19.md`、`docs/设计/手机UI重做-2026-12-19/design.json`、`docs/产品/手机UI重做-2026-12-19/product.json`、`.junshi/decision-cards/2026-12-19-手机UI重做方向.md`
> 主树 `game/.tmp_ui_diag.py`（临时诊断脚本，可读/可拷去改）读数见研究文档 §一。

## 〇 工作树与分支

- 工作树：`D:\项目\REA\REA\重构\老友粉店\.agents\worktrees\fork52`（旧树已回收勿引用）
- 起手：`git checkout -B batch/mb75-recipe-mobile main`（main 已含本批方案提交）
- 端口：dev **4251** / preview **4252**（`--strictPort`；preview 只听 IPv6 → `http://localhost:4252/`；**用完自停**）
- **只许写**：`game/src/ui/panels/recipe.ts`、`game/src/ui/panels.ts`、**新文件** `game/src/ui/panels-mobile.css`、`game/index.html`（只许加一行 `<link rel="stylesheet" href="./src/ui/panels-mobile.css">`）、新探针 `tools/gate/mb75_probe.py`、新单测 `game/tools/mb75.test.ts`、`docs/批MB75-配方面板手机重做-2026-12-19.md`、`game/data/evidence/mb75-2026-12-19/`
- **不许写**：`hud.css`、`hud.responsive.css`、`hud.ts`、`mobile.css`、`phoneDock.ts`（W1 的）、`guide.ts`、`guide.css`（W3 的）、`game/src/sim/**`、`main.ts`、其它批探针、别的 worktree、`docs/ACCEPTANCE.md`、`.junshi/ledger.md`、`runs/**`
- 四种子逐位不变 **69 889 / 81 324 / 85 613 / 83 044**（`git diff main -- game/src/sim` 0 行）
- 新缺口号从 **P1329** 起（P1329–P1334 六条）

## 一 实测现状（360×800 CSS px，main@c5dbb10f + dist ceb7bb2b05，点底部 `[data-tab="recipe"]` 后）

| 元素 | 读数 |
| --- | --- |
| `.modalbox` | 350×790（.modalhd 102.4 两行头 —— MB65/MB69/MB70 的成果，**别弄坏**） |
| `.modalbody` | 346.3×683.9 可视，scrollHeight 7893（stage px） |
| `.pane[data-pane="recipe"]` | **333.8 宽 × 4920.8 高（屏幕 px）** |
| `.rgrid` | 333.8×4785.6，display flex row，gap 12 |
| `.rcol`（左列，主表单） | **175.2 宽 × 4785.6 高** —— 一条 175px 宽、4786px 长的单列长条 |
| `.rcol.narrow`（右列，实时评分） | **154×212.5 可视**（`position:sticky; top:0; overflow:auto; max-height:min(46vh,340px)`），scrollHeight **2115** → 只露出「实时评分 / 老友粉 / 68 / 酸香…」前几行，剩下 1800 多 px 内容要在这个 154px 宽的窄框里自己滚 |
| 首屏（0 滚动）看到什么 | 顶部黄色「做这一锅」说明条 + 「三拍做粉」折叠头 + 左列菜单卡上半截；**滑杆一根都没露**（soup 滑杆在 y≈1378 stage） |

→ 玩家看到的就是：**只有左侧一条 175px 宽的长条在往下滑**，右边一个又窄又短的评分框，要看的评分看不到、要调的滑杆还在一屏之外。这就是老板那句话的根因。

## 二 要你做的（改法自定，判据见 §三）

目标：手机上点「配方」，是一张**全宽、单列、先看到评分、马上能调**的面板。

1. **手机（≤520px 宽）改为单列全宽**：取消 `.rgrid` 的「左列表单 + 右列 46% 窄侧栏」并排；主内容列宽度 ≥ 面板内容宽 × 0.8；**不再存在**「可视高 < scrollHeight 的窄侧栏」（`.rcol.narrow` 若保留类名做结构，必须是普通文档流里的全宽块，不 sticky、不内滚）。桌面（>520 或 >767）保持现有两列布局原样（1440×900 下 `.rcol` / `.rcol.narrow` 并排 rect 与改前一致 ±2px）。
2. **「实时评分」变成常驻摘要**：放到 pane 顶部（或 `.modalhd` 下方）——大数字综合分（`[data-scorebig]`）+ 等级（`[data-grade]`）+ 四维（味道/汤/粉/…现有的味道四维或 `flavors` 条，任选紧凑表达：如一行「汤 59 · 粉 79 · 魅 30 · 门店 66」或 mini 条）+ 售价/成本一行。它是玩家调分时的「仪表盘」：拖动滑杆时数字要实时跟着变（沿用现有 render/分数机制）。**360×800 打开面板、不滚动时，这个摘要必须完整可见**。
3. **首屏必须有可调项**：不滚动时至少 2 根可拖的 range 滑杆完整可见、可点可拖（例如 汤底/主料/售价——你定哪两根先露，但要是真正影响 70 分目标的那些；首选把「汤底」「主料（粉）」「售价」这些玩家第一步就要拨的提到最前）。
4. **压掉超长滚动**：默认（不展开任何折叠）`.pane[data-pane="recipe"]` 高度 ≤ **3× 视口高**（360×800 → ≤2400 屏幕 px；现在是 4920.8）。做法自选：把次要/长说明折叠进 `<details>`（比如「做这一锅」说明、「三拍做粉」、进货、改名/师傅定、多档汤底/主料选项等），把密集的「招牌菜卡」（名字输入框、骨汤+酸笋、味道 68 B、四维九档、在架/转手、请师傅定 火料碗价、菜单位满提示…）重排或折叠；**展开后要能用**（折叠不是藏功能：点开能看到、能调、能改值）。哪些常显、哪些折叠，在文档写一张表。
5. **不许裁字/溢出**：手机下 pane 内可见文本不横向溢出、不被 `overflow:hidden` 裁掉（scrollWidth<=clientWidth+1 / scrollHeight<=clientHeight+1 或 overflow 可见）；输入框 ≥16px（mobile.css 已有，别被你的 CSS 覆盖）。
6. **触摸可拖**：CDP 触摸拖 `[data-param="soup:0"]`（当前 40）改值、拖 `[data-price]` 改值，`input` 事件后分数/售价显示（`[data-pricev]` 等）跟着变；每根滑杆命中高度 ≥44。手机上手不抖：滑杆 track 内可拖、label 不与滑杆重叠。
7. **保留钩子（别的探针/引导靠它们）**：`[data-pane="recipe"]`、`[data-beat-open]`、`[data-beatfold]`、`.beatrange`、`[data-param="soup:0"]` 等 `data-param`、`[data-price]`、`[data-pricev]`、`[data-scorebig]`、`[data-grade]`、`[data-noodles]`、`[data-noodlesum]`、`.rgrid`、`.rcol`、`.rcol.narrow`（如留）。先 `grep -n "rcol\|rgrid\|data-scorebig\|data-param\|beatfold" tools/gate/*.py game/tools/*.test.ts` 看哪些旧探针/单测依赖它们；依赖的类名/钩子**必须**保留可用（结构可换、类名可在、语义等效）；**不许改旧探针**。
8. **别弄坏 MB65′/MB69′/MB70′ 的面板头成果**：`@media (max-width:767px)` 两行头、`.mtabs` 横滑/data-more-right、`[data-tab2]` 的 centerTab 逻辑等。你的新 CSS 放 `panels-mobile.css`（在 `index.html` 里加在 `mobile.css` 之后，用 `@media (max-width:520px)` 包住；**不要**在 hud*.css 里加规则）。
9. 不要把 `panels.ts` 改出回归（若不必改 panels.ts 就别动它）。`fold.scrollIntoView` 不许再引入（mb55 有断言）。

## 三 探针 `tools/gate/mb75_probe.py`（新建；全 true 才算过）+ 消融红样

- 设备：**360×800、375×667、390×844、430×932** + 桌面 **1440×900**（和 768×1024 可选）。
- 流程：boot → enter_game（sitecard→chips→[data-open]→setup 消→`[data-guide-skip]`）→ 点 `[data-tab="recipe"]` → 量；每档存一张首屏截图 `game/data/evidence/mb75-2026-12-19/360x800-recipe.png` 等。
- 判据（每条 true/false 落 json，失败带 rect 数字）：
  - `single_col`：手机下 `.rgrid` 内直接列/块纵向排（或 `.rcol` 宽 ≥ `.pane` 内容宽×0.8），且**不存在** `position:sticky/overflow:auto` 的窄侧栏（若 `.rcol.narrow` 存在：其宽 ≥ 内容宽×0.8 且 `overflow` 非 auto/scroll 且 scrollHeight<=clientHeight+2）。
  - `pane_height`：`.pane[data-pane="recipe"]` 高度 ≤ 3 × innerHeight（默认折叠态）。
  - `summary_on_first_screen`：`[data-scorebig]`、[data-grade] 与四维摘要在 modalbody 可视区（y ∈ [body.top, body.bottom]）内且完整可见（不裁）。
  - `controls_on_first_screen`：首屏内可见、可用的 `input[type=range]` ≥2 根（rect 完整在 modalbody 可视区且 hit 中心=自身）。
  - `no_clip`：pane 内可见的文本/控件无横向溢出、无被 overflow 裁切；面板无横向滚动（modalbody scrollWidth<=clientWidth+1）。
  - `drag_soup`：CDP 触摸拖 `[data-param="soup:0"]`（40→90）值变、分数（`[data-scorebig]` 文本或 `__laoyou` state score）变；`drag_price`：拖 `[data-price]` 值变且 `[data-pricev]`/售价显示变。
  - `expand_works`：点开一个折叠（如 `.beatfold summary` 或你新加的 `<details>` summary）后其内容可见、可操作（例如 三拍 的 `[data-beat-open]` 展开后 `.beatrange` 能拖改值）——证明折叠没把功能藏死。
  - `tap_floor`：可见 button/range/summary ≥44 高（宽 ≥44 或 range 例外按宽算 ≥44）。
  - `overlap`：可见控件两两零重叠（>2×2px 判红；白名单 json 带理由）。
  - `desktop_same`：1440×900 下 `.rcol` 与 `.rcol.narrow` 仍左右并排（rect 差 ≤2px vs 改前常量——先在 main 量一份写进探针），且旧判据全过。
  - `pageerror`：0。
- `--mutate` ≥2 档：
  - `--mutate strip`：在手机视口强行恢复旧的两列窄侧栏（`@media` 内注入 `.rgrid{display:flex;flex-direction:row} .rcol{flex:0 0 46%} .rcol.narrow{position:sticky;max-height:46vh;overflow:auto}` 之类）→ `single_col` 必红；
  - `--mutate tall`：把折叠全展开（或移除折叠）让 pane 高 > 3×视口 → `pane_height` 必红。
  - 红样写 `game/data/evidence/mb75-2026-12-19/mutate-red-*.txt`；正常跑全绿 exit 0，mutate exit 1。
- watchdog `probe_watchdog.arm("mb75")`；落 `mb75-probe.json`。

## 四 回归（dev 4251 / preview 4252 起着时跑）

- `mobile_probe.py --url http://localhost:4252/` **117/117**；`mb66_probe.py --url http://localhost:4251/` **8/8**（它走 recipe：滚到 soup 滑杆 CDP 触摸拖 40→90、beat 展开拖 75→87）；`mb65_probe.py` 35/35（preview）；`mb69_probe.py` 29/29；`mb70_probe.py --url http://localhost:4251/` 36/36（dev）；`mb72_probe.py --url http://localhost:4251/` 20/20（dev）；`mb68_probe.py` 13/13；`mb52 18 / mb53 18 / mb54 21 / mb55 11 / mb62 18 / mb27b 19 / mb40 11`；`framediff_probe --url http://localhost:4252/` 30/30 · 0 px（它只截 shop pane，但请确认）；`mb28c 14/14`、`mb30 21/21`。
  - 某支红：先判真回归 or 旧判据写死旧结构（如 mb66 的 soup 滑杆滚动流程、mb65 的配方页读数）。真回归必须修；旧判据过期**不许改旧探针**，回报里给清单（哪支哪条断言写了什么、改后多少、为什么）交主窗拍。
- 五门：`npx tsc --noEmit` 0；`npx vitest run --no-file-parallelism` 全绿（报数字；新增 `game/tools/mb75.test.ts` ≥8 例，如「panels-mobile.css 存在手机单列块」「recipe.ts 仍含 data-scorebig/data-price 钩子」「折叠默认关闭」）；`npm run -s build` 两次记 id；`copy_gate` OK。

## 五 交付物 & 回报

- 文档 `docs/批MB75-配方面板手机重做-2026-12-19.md`：① 外部资料/开罗怎么做的（引研究文档）② 改前改后对照（.pane 高 4920.8→? / .rcol 175.2 宽→? / 首屏能看到什么→什么 / 评分框可视 212.5→?）③ 「常显 vs 折叠」表 ④ 探针清单 ⑤ 消融红样读数 ⑥ 回归读数表 ⑦ 新缺口 **P1329–P1334**（判据 + 为什么这次不做）⑧ 复现命令 ⑨ 末尾留 `## 收口读数（主窗补）`。
- 证据目录 `game/data/evidence/mb75-2026-12-19/`（mb75-probe.json、各档截图、mutate 红样、overlap-allow.json）。
- commit（fork52 分支）：`feat(ui): batch MB75' - 配方面板手机重做（单列全宽/评分常驻/首屏可调）`，不 push。
- 回报五段式 + 关键 rect 改前→改后 + 各探针数字 + 新缺口号 + commit sha。
