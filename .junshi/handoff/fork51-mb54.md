# 批 MB54′ 任务书（fork51）· 弹窗未读标记 + toast 淡出同步

> 派活方：主窗（老友粉游戏 · 主任务窗）｜日期：2026-12-16｜目标：P1209 + P1208
> 形状：存量改造，只动界面层。

## 〇 工作树与分支

- 工作树：`D:\项目\REA\REA\重构\老友粉店\.agents\worktrees\fork51`（旧树已回收勿引用）
- 起手：`git checkout -B batch/mb54-toast-unread main`（main = `444457ef`，提交 `444457ef · MB53′ 收口` 之后）
- 端口：dev **4249** / preview **4250**（`--strictPort`，用完自停）
- 只许写：`game/src/ui/hud.ts`、`game/src/ui/hud.css`（如需）、`game/src/ui/toast-clock.ts`（如需扩）、新测试 `game/tools/mb54.test.ts`、`tools/gate/mb54_probe.py`、`docs/批MB54-弹窗未读标记-2026-12-16.md`、`game/data/evidence/mb54-2026-12-16/`
- 不许写：`game/src/sim/**`、`main.ts`（确有需要加只读窗口出口要写进回执）、别的工作树、`docs/ACCEPTANCE.md`、`.junshi/ledger.md`、`runs/mb53|52|51/**`、旧探针的期望值（除非字面必须改并在回执逐条列出）
- 四种子必须**逐位不变**：69889 / 81324 / 85613 / 83044（现金 128937 / 119205 / 161907 / 110839）；不跑替身
- SAVE_VERSION 不改；`#toasts` 在弹窗开着时仍 `display:none`（mb52_probe 的 `b_toast_hidden_under_modal` 不得破）
- 新缺口号从 **P1213** 起，最多用到 **P1217**（每窗预留 5 个）

## 一 这两件事现在什么样（主窗 12-16 23:00 实测）

### P1209 弹窗开着时看不到新消息

- `game/src/ui/hud.ts:630-688`（MB53′ 之后）：`showToast(text, kind)` 建节点塞进 `#toasts`，`liveToasts.push({ node, left: TOAST_LIFETIME_MS })`，`pumpToasts(now)` 每帧调用 `toastElapsedMs(now, toastLastTs, visible)` / `toastLeftAfter(item.left, elapsed, visible)`，`left<=0` 才删；`toastVisibleBy(...)` 判 `display`/`visibility`/`getClientRects().length`/`document.hidden`。这条逻辑**保留**，不要退回 `setTimeout`。
- `hud.css:2983` `html:has(.modal:not([hidden])) #toasts{display:none}`（MB52′）；`hud.css:847` `.modal{z-index:50}`、`:2960` `.modal.dayreport{z-index:90}`、`:2992` `.modal.prefmodal{z-index:96}`、`:1769` `#toasts{z-index:80}`。
- 问题：弹窗开着期间来了新 toast（比如玩家在店铺页点了「套餐」`[data-act="mealdeal"]`），它被藏起来并暂停计时，玩家**完全不知道有过这么一条**；关弹窗后要么看到（还靠 MB53′ 的剩余时间）要么早被 3 条上限顶掉。
- 要做：**一个可见的未读标记**。
  - 元素带 `data-toast-unread`，必须在所有弹窗之上（z-index ≥ 97，或在弹窗内以绝对定位挂进每个 modal 的角落）；`pointer-events:auto`；`elementFromPoint` 命中它自己（不能被遮住）。
  - 文案含未读条数，如「新消息 1」；未读数 = 弹窗开着期间被藏起来且还没被玩家看过的条数；上限 3（`showToast` 本来只留 3 条）。
  - **点击**标记：把最近一条消息的完整文字展示给玩家（形式自定：就地展开一段文字 / 小浮层，随你，但必须 `checkVis` 可见、文本为那条 toast 的原文）；看过后未读数清零、标记隐藏。
  - 弹窗都用 `[data-mclose]` / `[data-prefs-dismiss]` 关；标记不要拦这些键的点击（位置要避开弹窗右上角关闭键，或给关闭键留出命中区——探针会点关闭键，你必须保证点得到）。
  - 关弹窗后：未读标记隐藏（toast 自己在 `#toasts` 里可见了），MB53′ 的暂停/恢复计时不变。
  - 没有任何未读时，标记不可见（`display:none` 或 `hidden`）。
- 判据（写进 `tools/gate/mb54_probe.py`，`probe_watchdog.arm("mb54")`，可 `--mutate`）：
  - `a_unread_hidden_initially`：无弹窗 → 标记不可见。
  - `b_unread_appears`：开店铺 → 点 `[data-act="mealdeal"]` → 标记可见、文本含 `1`。
  - `c_unread_click_shows_text`：点标记 → 屏上出现那条消息原文（如「套餐」）；且 `checkVis`。
  - `d_unread_clears`：看过后标记不可见（或数字 0 不可见）。
  - `e_unread_clickable`：`elementFromPoint` 命中标记。
  - `f_modal_still_hides_toasts`：弹窗开着时 `#toasts` 仍 `display:none`。
  - `g_after_close_resumes`：关弹窗后 toast 可见并在余时后消失（mb53 语义）。
  - `h_count_two`：连点 2 次（间隔小） → 数字 2（或 3 条上限内的表达式）。
  - 消融红：`--mutate unread`（不渲染 / 点击不清未读）必须红，红样落证据。

### P1208 淡出动画与 JS 剩余时间不同源

- `hud.css:1782` `.toast { animation: toastin 0.18s ease-out, toastout 0.35s ease-in 2.35s forwards; }`：入场 0.18s + **2.35s 后开始 0.35s 淡出**，2.7s 完成；JS 却在 `left<=0`（2.8s）才 `remove()`。
- MB53′ 之后，弹窗把 display 切回 flex 时 **CSS 动画时间线重新开始** ⇒ 真实剩余可能只剩 0.3s，却要按「入场 0.18 + 2.35s 后才淡」走；或真实剩余 2.5s 时 CSS 在 2.7s 就淡完而 JS 到 2.8s 才删（0.1s 空档，且暂停场景会放大）。
- 要做：淡出与 JS 剩余时间**同源**。推荐：每帧按 `left` 设 `node.style.opacity = clamp(left / 350, 0, 1)`（剩余 < 350ms 才开始淡）；`.toast` 去掉 `toastout` 动画（保留 `toastin .18s ease-out`，去掉 `forwards` 或改成不含 toastout）。也可以用 `animation-delay` 写 `left-350ms`，但暂停时动画暂停不了（CSS 动画不会随 display:none 保留进度），所以更推荐 opacity 方案。
- 不要改 `TOAST_LIFETIME_MS = 2800`、3 条上限、暂停/恢复语义、`toastVisibleBy/toastElapsedMs/toastLeftAfter` 纯函数语义（可加新纯函数）。
- 看 `game/src/ui/prefs.ts`「减少动效」注释与 `tools/gate/gc_probe.py:162-163`（只断言 `"toastout" not in lean_rules`，不动 `.toast` 主规则，所以删掉 toastout 主规则不会碰它，但请自行复核 `grep toastout`）。
- 判据：
  - `i_no_early_fade`：开局立刻开弹窗藏 3.8s 再关（left≈2.8s），关后 0.2s 与 1.5s `getComputedStyle(node).opacity` 都 > 0。
  - `j_fade_synced`：关弹窗后自 close 起采样到 2.9s（每 ~100ms）：opacity 在到期前 350ms 内单调下降，节点被删时 `opacity ≤ 0.15`（不突然消失）；且节点**不早于**剩余时间删。
  - `k_paused_left_small`：先等 2.3s（left≈0.5s）再开弹窗藏 3.8s 关掉 → 关后 0.2s 屏上还有这条（可见且 opacity>0.2），不「刚露脸就淡出」。
  - `l_source_sync`：`game/tools/mb54.test.ts` 源码断言 `.toast` 不再有固定 `toastout` 或 `animation-delay` 已与 left 挂钩；`showToast` 接线有 opacity 设置。
  - 消融红：`--mutate fade`（把淡出改回固定动画）必须红。

## 二 必须不退

- `mb53_probe.py` 18/18（`--url` preview）、`mb52_probe.py` 18/18、`mb18.test.ts` 层序（引导 72 < toast 80 < 事件 82 < 打烊单 90 < 设置 96）、`gc_probe`、全量 `vitest run --no-file-parallelism`、`tsc --noEmit`、`npm run -s build`、`copy_gate.py`（不许出现别的作品名）、字体子集（新字先 `python tools/subset-font.py --check`）。
- 帧差：`hud.css` 主规则 `.toast` 很可能会变（有时不出现 toast 的状态不受影响，出现 toast 的状态截图更会变）—— 若变了，重存相关状态并在回执写清「画面变了 + 哪些状态」；若没变，跑 30/30 通过即可。
- 旧探针证据被覆盖后要 `git checkout -- game/data/evidence` 还原，只留 `mb54-2026-12-16/`。

## 三 交付前自检（回执逐条贴数字）

`cd game; npx tsc --noEmit` · `npx vitest run --no-file-parallelism`（220 文件 2149 例以上全过）· `npm run -s build`（build id 写回来）· `python -X utf8 tools/gate/mb54_probe.py --url http://localhost:4250/` 全 true · mb52/mb53 复跑 · `python -X utf8 tools/gate/copy_gate.py` · `python tools/subset-font.py --check`（缺 0）· framediff（变了重存）· vitest 用例数只增不减 · `git status -sb` 干净、未 commit main、未 push。

## 四 回报五段式

① 这批做了什么（文件 + 行号） ② 一句话是什么 ③ 数字怎么动（tsc/vitest/build/缺字） ④ 探针多少（mb54 真跑 + 消融红样原文 + mb52/mb53 不退 + framediff） ⑤ 还剩什么 + 新缺口（从 P1213 起）+ 下一步建议。

**你是叶子节点，不要再往下委派。** 做不完就回报做到哪、卡在哪。
