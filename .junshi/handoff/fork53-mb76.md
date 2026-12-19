# 批 MB76′ 任务书（fork53）· 首局引导 2.0：目标条 + 就地指引（配方里指哪根滑杆）+ 可执行的「下一步」

> 派活方：主窗｜日期：2026-12-19｜来源：老板 m18491 原话「游戏进入后的引导太差，例如第一个步骤就是制作一碗 70 分以上老友粉，那就要围绕这个目标在对应界面做好指引」「我的目标是简便的操作、简洁直观的界面，让人舒服的 UI」
> 先读（只读）：`docs/研究-游戏UI与人机交互-2026-12-19.md`（§四·4 是本批设计决定）、`docs/设计/手机UI重做-2026-12-19/design.json`、`docs/产品/手机UI重做-2026-12-19/product.json`、`.junshi/decision-cards/2026-12-19-手机UI重做方向.md`

## 〇 工作树与分支

- 工作树：`D:\项目\REA\REA\重构\老友粉店\.agents\worktrees\fork53`（旧树已回收勿引用）
- 起手：`git checkout -B batch/mb76-guide2 main`（main 已含本批方案提交）
- 端口：dev **4253** / preview **4254**（`--strictPort`；preview 只听 IPv6 → `http://localhost:4254/`；**用完自停**）
- **只许写**：`game/src/ui/guide.ts`、`game/src/ui/guide.css`、新探针 `tools/gate/mb76_probe.py`、新单测 `game/tools/mb76.test.ts`、`docs/批MB76-首局引导2-2026-12-19.md`、`game/data/evidence/mb76-2026-12-19/`
- **不许写**：`hud.ts`、`hud.css`、`hud.responsive.css`、`mobile.css`、`phoneDock.ts`（W1 正在重做 HUD）、`panels*`（W2 正在重做配方页）、`game/src/sim/**`、`main.ts`、`index.html`、其它批探针、别的 worktree、`docs/ACCEPTANCE.md`、`.junshi/ledger.md`、`runs/**`
- **`.guiderestore` 在手机上的位置归 W1**（W1 在 `mobile.css` 用 `#hud .guiderestore{…}` 覆盖）。你**不要改** guide.css 里 `.guiderestore` 的位置规则，也别在 guide.ts 里给它写内联 left/top；它现在（360×800）在 x=296..355,y=96..140 压着「开门营业」，W1 会修。你只负责它 hidden/显示的逻辑不变。
- 四种子逐位不变 **69 889 / 81 324 / 85 613 / 83 044**（sim 0 改动）
- 新缺口号从 **P1335** 起（P1335–P1341 七条）

## 一 现状（main@c5dbb10f，读了 guide.ts 全文 798 行）

- `STEPS: Step[]` 5 步：`taste`（phase prep，标题「先把味道调起来」类，body 说「点左下『配方』，把汤和粉的滑杆往右拨，把这碗调到 70 分以上——…」，`done: (s) => scoreOf(s).total >= 70`，anchor 大概是 `[data-tab="recipe"]`）、`topping`、`price`、`open`、`first20`。
- `paint(state)`：`STEPS.find(s => !save.passed.includes(s.id) && s.phase === state.phase)`；`current()` 之前先把 `done(state)` 为真的步自动划进 `save.passed`；`mark(step.anchor)` 给锚点加 `.guide-target`（换步撤掉上一个）；`elStep.textContent = 已过+1 / 总步数`；`save.hidden` 时 `wrap.hidden=true; restore.hidden=false; mark()`。
- `[data-guide-next]` 点击：**只是把当前步手动塞进 `save.passed`**（不验证、不导航、不告诉人去哪）；`[data-guide-hide]`：`save.hidden=true`，卡片隐藏显示 restore；`[data-guide-skip]`：`finish()`（`save.done=true`，永不再出）；`restore` 点击：`save.hidden=false` 回来。
- `notify(action)`：`step.action === action` 即划步（某些动作直接过关）。
- `GuidePlace`（约 294–606 行）：`placeGuide` 用 AVOID_SEL 列表 + ResizeObserver（观察 `#phone-dock` + AVOID_SEL + discovered）/ MutationObserver(`#hud` childList) 来把卡片夹到不与目标重叠的位置；`scheduleRelayout` 120ms 节流；`data-guide-placed` 标记 JS 夹位跑过。
- 卡片（360×800 实测）：`.guide` rect [3.75,153.75,350,146.1]，`z-index:72`，`font-size:22.4px`（屏幕 px）——**直接盖在顶栏下方的整个屏幕宽**；`@media (max-width:520px)` 里 `.guide{left:4px;right:4px;top:4px;width:auto;max-height:52%}` 之类（自己读）。
- 存档 KEY `laoyou.guide.v2`（localStorage）；`guideState()` 导出给验收用。

## 二 要你做成的（MB76′「首局引导 2.0」；实现细节自定，判据见 §三）

设计决定（研究文档 §四·4）：**目标条常驻 HUD + 在对应界面就地出现 + 点一下就到那个界面 + 一次只亮一件事**。

1. **主线 4 步**（删掉 `price` 作为主线步骤——它不再是必须教的；旧存档里 `passed` 可能含 `"price"`，忽略未知 id 即可）：
   1. `taste`「做一碗 70 分以上的老友粉」：进度 = `scoreOf(state).total` / 70（如「味道 68 / 70 · 还差 2 分」），done = total ≥70；
   2. `topping`「点两下浇头加进这碗」：进度 = 已加浇头数 0/2（`state` 里加浇头的字段自己读），done = 加了 ≥2 样（原 step 的 done 是什么就用什么规则）；
   3. `open`「开门营业」：done = 已点开张（沿用原 open 步的 done / notify("open") 机制）；
   4. `first20`「今天卖够 20 碗」：done = 当日已卖 ≥20（沿用原 first20 的 done）。
   - 兼容旧存档：v2 存档 `done:true` → 仍完成；`passed` 含 taste 但没 topping → 从 topping 开始；KEY 名可保持 `laoyou.guide.v2` 或升 v3 并迁移（写测试）。**已「不用教了」的人不能再被弹出来**。
2. **目标条**（新元素，手机竖屏常驻；名字自定如 `.guide-goal`）：
   - 放在**场景区顶部**（`#topbar` 下方、`#cook` 上方的空景里——压景物可以，压任何卡片/按钮/页签绝对不行）；高度紧凑（约 40–48 屏 px 的一行/一条），风格沿用纸墨像素（`var(--paper)/var(--ink)` 2px 边、与 `.guide` 同一套 gbtn 风格）。
   - 内容：左=**目标**（如「🎯 做一碗 70 分以上的老友粉」——别用 emoji 也行，用现有字/图标风格）；中=**进度**（「味道 68 / 70」实时随 state 更新）；右=**可点 CTA**（如「去配方 ›」`[data-guide-go]`）——点击 = 打开配方面板（等价于 `[data-tab="recipe"]` 的 click，或调已有 openTab 函数）。`topping` 步 CTA 可以无或「看浇头」；`open` 步 CTA 显示「开门营业 ›」点击 = `[data-openpill].click()`（或同一处理函数）；`first20` 无 CTA，只显示「已卖 0 / 20」。
   - **必须运行时量 DOM**定位（`#topbar` 的 bottom、`#cook` 的 top 等，`getBoundingClientRect()` 相对 `#hud`），不写死 px——W1 正在改 HUD 高度，合并后重跑探针要仍零重叠。
   - 目标条只在「引导激活 && 当前阶段有主线步 && 没被 hidden」时显示；`[data-guide-hide]` 也把它藏掉，`restore` 点回来时恢复。
3. **就地指引——配方页里（核心）**：
   - 当 `taste` 步进行中且配方面板打开（`.modal:not([hidden])` 里有 `[data-pane="recipe"]`，`.pane[data-pane="recipe"]` 可见）：
     - HUD 的卡片/目标条隐藏或让位（不能压在面板上；面板 `.modal` z 更高？自己量），改由**面板内的引导条**（`.guide-coach`，由 guide.ts 在运行时插入 `.pane[data-pane="recipe"]` 的**最前面**，并在面板重渲后被冲掉时用 MutationObserver 自动补回；配合 `position:sticky; top:0` 或放顶部固定）显示：目标「做一碗 70 分以上的老友粉」+ 进度「味道 68 / 70 · 还差 2 分」+ 一句**具体动作**「把「汤底」滑杆往右拨一点」/「把「粉」滑杆往右拨」。
     - 具体动作由 state 算：写纯函数（如 `coachFor(state)`，导出给单测）——读 `scoreOf(state)` 的分项（味道/汤/粉/浇头/售价/门店/魅…看现有实现），选**当前最低且还能涨的那一维**对应的控件，给选择器：如 `[data-param="soup:0"]`、`[data-param="noodle:0"]` 或浇头盘 `[data-top="…"]`（若指出要加浇头，就 conte 写「去点浇头」并能切回 HUD）。选中控件加 `.guide-target` 描边（换步/换维度要撤旧的）。
     - 达标（total≥70）时：向导条变「达标 72 分！去加浇头 ›」+ 一个 `[data-guide-next]` 按钮（或 `[data-guide-go]`），点击 → 关掉配方面板（如 `.modal:not([hidden]) [data-mclose]` click 或等效）→ 回 HUD 进入 `topping` 步。
   - `topping` 步（HUD）：高亮两枚浇头 chip（`[data-top="酸笋"]`、`[data-top="豆豉"]`——id 以 `hud.ts:325` 那个 `t.id` 为准，自己读数据确认；只亮还没加的那几枚），配一行就地提示「点这两枚加进这碗（0/2）」放在浇头盘上方/卡片里（不得遮 chip 本身：与 `[data-top]` 的 rect 相交=0）；进度实时更新「1/2」。
   - `open` 步：高亮 `[data-openpill]`；一行「客人要来了，点开门营业」贴在场景区或目标条；**卡片/目标条与 `[data-openpill]` 的 rect 相交必须为 0**（旧版就压着按钮：`.guide` 在 y153 之前? 你自己量）；点开张后自动进 `first20`。
   - `first20` 步：目标条显示「今天卖够 20 碗 · 已卖 0 / 20」实时更新；不挡屏、无 CTA。
4. **关掉 / 恢复 / 不用教了 / 刷新记忆**：语义同旧版（hide / restore / skip / localStorage），但所有部件（目标条、coach、高亮、旧卡片）都要一起隐藏/恢复；`finish()` 后一个都不能剩；刷新页面后：没 skip 的停在当前步、skip 的永远不出现。
5. **旧卡片 `.guide` 还要不要**：可以把它瘦身为「只在桌面/横屏用的原卡片」或直接废弃都行；但**旧的哪些探针断言涉及它**你得先查（见 §四注意事项）；若保留，桌面（1440×900）照常工作。
6. **文案**：直白短句；别出现别的作品名（copy_gate）；单步不超过 2 行；字不裁（scrollWidth/scrollHeight 检查）。
7. **不要引入新的全局监听泄漏**：沿用已有 `mutationObs/resizeObs` 的清理纪律（关掉组件时 disconnect 由你判断；MB73 已修过 observer 断连）。

## 三 探针 `tools/gate/mb76_probe.py`（新建；全 true 才算过）+ 消融红样

- 跑在 **dev 4253**（`--url http://localhost:4253/`，needs_dev_server：改的是 TS 源码）；参考 `tools/gate/mobile_probe.py` / `mb66_probe.py` 的 boot/enter_game 写法（**不允许引导 skip**：enter_game 后停在引导出现的 prep 态）。新 context 清 localStorage 保证 fresh。
- 设备：**360×800、375×667、390×844、430×932** + 桌面 **1440×900**。每档关键画面截图到 `game/data/evidence/mb76-2026-12-19/`（如 `360x800-1-goal.png`、`360x800-2-coach.png`、`360x800-3-topping.png`、`360x800-4-open.png`）。
- 一趟流水（360×800 必走全；其他机档至少跑到 taste→coach）：
  - `a_goal_visible`：目标条可见，文本含「70」且含进度数字（68/70 或 68 / 70），rect 在视口内、不裁字（scrollWidth<=clientWidth+1）；
  - `b_goal_clear`：目标条与 `[data-openpill]`、`[data-tab]`、`[data-top]`、`#cook`、`#float`、`#right`、`#tray`、`#bottombar`、`#topbar button` 相交全部 0；且不与 `.guide`（若在）重叠；
  - `c_goal_cta`：CTA（`[data-guide-go]` 或你命名）≥44×44、命中中心=自身或子节点；**click 它** → 配方面板真的打开（`.modal:not([hidden]) .pane[data-pane="recipe"]` 可见）；
  - `d_coach`：coach 在 pane 内可见；文本含「70」与「还差 2」（或当前差值）；coach 与它指的那根滑杆 rect 相交 0；该滑杆带 `.guide-target`；滑杆在 pane 可见区内（scrollIntoView? 不许用 scrollIntoView 把祖先滚走——用容器 scrollTop，同 MB70 教训）；
  - `e_drag_to_70`：CDP 触摸拖 soup/noodle 滑杆（按 coach 指的那根；或依次拖到 total≥70）→ 分数涨、coach 文本实时变（含新分数）、达 70 后 coach 出现「达标」+ `[data-guide-next]`；
  - `f_back_to_hud`：click coach 的下一步 → 配方面板关闭；HUD 目标条/浇头提示显示 `topping` 步；两枚 `[data-top]` 带 `.guide-target`；提示文本含「浇头」或「点这两枚」且与这两枚 chip 相交 0；
  - `g_topping_tap`：真实 click（或 CDP touch tap）两枚浇头 → 进度 2/2 → 自动进 `open` 步：高亮 `[data-openpill]`，提示/目标条文本含「开门」；提示与 `[data-openpill]` 相交 0；
  - `h_open_tap`：click `[data-openpill]`（或 CTA「开门营业 ›」）→ 进入营业；目标条文本含「20」且进度「0 / 20」；无 CTA 覆盖任何按钮；不遮 `[data-tab]`/`#tray`；
  - `i_hide_restore`：`[data-guide-hide]` 可见可点 → 点它后目标条/coach/target 全隐、`.guiderestore` 可见；点 `.guiderestore` → 目标条回来且仍在原步（如 open 步）；
  - `j_reload_persist`：`page.reload()` → 重新进局（boot/enter；若存档已在营业中看 goal 条文本）→ 当前步仍是原步（或至少已过的 taste 没回退：localStorage `passed` 含 taste）；另一 fresh context 里点 `[data-guide-skip]` → reload 后目标条/引导全无；
  - `k_no_overflow`：documentElement.scrollWidth<=innerWidth+1；`pageerror` 0；
  - `l_desktop`（1440×900）：目标条/引导可见、与顶栏按钮零重叠、点 CTA 能开配方、coach 可见（或桌面走旧卡片也行——但要有明确行为并在文档写清）。
- `--mutate` ≥2 档（注入临时改动再还原）：
  - `--mutate goal`：把目标条强行定位到压 `[data-openpill]` 的位置（或隐藏）→ `b_goal_clear`/`a_goal_visible` 必红；
  - `--mutate coach`：禁用 coach 插入（或不给滑杆加 `.guide-target`）→ `d_coach` 必红。
  - 红样写 `game/data/evidence/mb76-2026-12-19/mutate-red-*.txt`；正常跑全绿 exit 0，mutate exit 1。
- watchdog `probe_watchdog.arm("mb76")`；结果落 `mb76-probe.json`。

## 四 回归 & 注意事项

- 你改的是 guide.ts/guide.css；**很多旧探针可能断言旧引导的几何/文案/步数**（如 mb52/mb53/mb54/mb55/mb62/mb27b、以及 `iPhone` 系的 iphone_flow、mb40 等）。动手前先 `grep -n "guide\|gstep\|guiderestore\|data-guide" tools/gate/*.py | Select-String -Pattern "mb52|mb53|mb54|mb55|mb62|mb27b"` 之类查清哪几支断言了什么，**设计时尽量保住旧钩子语义**（`[data-guide-hide]/[data-guide-skip]/[data-guide-next]/.guide-target/.guiderestore` 保留；`.guide` 元素若保留旧类名与 data-guide-placed 行为，旧几何探针多半还能过）。
- 回归（dev 4253 / preview 4254 起好后）：`mobile_probe.py --url http://localhost:4254/` **117/117**；`mb65_probe` 35/35；`mb66_probe --url http://localhost:4253/` 8/8；`mb69 29/29`；`mb70 --url 4253` 36/36；`mb72 --url 4253` 20/20；`mb68 13/13`；`mb52 18 / mb53 18 / mb54 21 / mb55 11 / mb62 18 / mb27b 19 / mb40 11`；`framediff_probe --url http://localhost:4254/` 30/30 · 0 px；`iphone_flow` 30/30、`h5` 32（preview）。
  - 若某支红：先判真回归 or 旧判据过期（旧 5 步 vs 新 4 步、旧文案、旧 `.guide` 几何都算过期）。真回归必须修；**不许改旧探针**；过期项在回报里列清单（哪支、哪条断言原文、改后读数、为何新设计更合理）交主窗拍。
- 五门自跑：`npx tsc --noEmit` 0；`npx vitest run --no-file-parallelism` 全绿（报数字；新增 `game/tools/mb76.test.ts` ≥10 例：coachFor 纯函数选维度/文案/选择器、step 选择与旧存档迁移、done 阈值等；能纯函数化的逻辑抽出来测）；`npm run -s build` 两次记 id；`copy_gate` OK。

## 五 交付物 & 回报

- 文档 `docs/批MB76-首局引导2-2026-12-19.md`：① 外部资料（NN/g 情境帮助、GDC just-in-time、Apple teach through play、Supersonic 目标可见——引研究文档）② 旧引导 vs 新引导对照表（步数/文案/做什么/锚点/CTA）③ 状态机与 localStorage 迁移说明 ④ 探针清单（a–l 每条一句话）⑤ 消融红样读数 ⑥ 回归读数表（含旧判据过期清单，若有）⑦ 新缺口 **P1335–P1341**（判据 + 为什么这次不做）⑧ 复现命令 ⑨ 末尾留 `## 收口读数（主窗补）`。
- 证据目录 `game/data/evidence/mb76-2026-12-19/`（mb76-probe.json、各步截图、mutate 红样）。
- commit（fork53 分支）：`feat(ui): batch MB76' - 首局引导 2.0（目标条/就地指引/可执行下一步）`，不 push。
- 回报五段式 + 关键读数 + 各探针数字 + 旧判据过期清单 + 新缺口号 + commit sha。
