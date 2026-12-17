# 批 MB58′ 任务书（fork51）· 未读浮层收口二：P1217 / P1228 / P1229 / P1230 / P1231 / P1232

> 派活方：主窗（老友粉游戏 · 主任务窗）｜日期：2026-12-17｜目标：把「未读消息」这条线上还开着的 6 条缺口一次收完
> 形状：存量改造，只动界面层；量小但判据细。

## 〇 工作树与分支

- 工作树：`D:\项目\REA\REA\重构\老友粉店\.agents\worktrees\fork51`（旧树已回收勿引用）
- 起手：`git checkout -B batch/mb58-unread-live main`（main = `667c0ca5`，提交 `667c0ca5 · MB54′–MB57′ 收口回填` 之后）
- 端口：dev **4249** / preview **4250**（`--strictPort`，用完自停）
- 只许写：`game/src/ui/hud.ts`、`game/src/ui/hud.css`、`game/src/ui/hud.responsive.css`（如需）、`game/src/ui/toast-clock.ts`（如需扩）、新测试 `game/tools/mb58.test.ts`、`tools/gate/mb58_probe.py`、`docs/批MB58-未读浮层收口二-2026-12-17.md`、`game/data/evidence/mb58-2026-12-17/`
- 不许写：`game/src/sim/**`、`game/src/render/**`、`main.ts`、别的工作树、`docs/ACCEPTANCE.md`、`.junshi/ledger.md`、`runs/**`、其他批文档、别窗的探针期望值（旧探针字面必须改时在回执逐条列出）
- 四种子必须**逐位不变**：69889 / 81324 / 85613 / 83044（现金 128937 / 119205 / 161907 / 110839）；不跑替身
- SAVE_VERSION 不改；`#toasts` 在弹窗开着时仍 `display:none`（mb52_probe 的 `b_toast_hidden_under_modal` 不得破）；MB52′ 的「抓通知别被挡」与 MB53′ 的暂停计时、MB54′ 的未读标记、MB57′ 的浮层/焦点/Esc 语义**全部保留**
- 新缺口号从 **P1235** 起，最多用到 **P1239**（每窗预留 5 个）

## 一 六件事现在什么样（主窗 12-17 09:45 读码）

相关源码现场（都在 `game/src/ui/hud.ts`，MB57′ 之后）：
- `:650` `type LiveToast = { node: HTMLElement; left: number; unread?: boolean; text?: string }`
- `:656-692` 三个节点：`unreadBtn`（`button.toastunread[data-toast-unread]`）、`unreadLive`（`span.toastunreadsr[data-toast-unread-live]`，role=status aria-live）、`unreadView`（`div.toastunreadview[data-toast-unread-view]`，role=group，tabIndex=-1，内含 `.tuvlist` `unreadViewList` + `button` `unreadViewClose` 文案「全部知道了」）
- `:694-724` `anyModalOpen()` = `root.querySelector(".modal:not([hidden])") !== null`；`unreadItems()` = `liveToasts.filter(t => t.unread === true && t.node.isConnected)`；`syncUnreadMark()` 维护 `unreadBtn.hidden/textContent/aria-label`、`unreadLive.textContent`、`unreadView.hidden/unreadViewOpen`
- `:726-743` 点 `unreadBtn`：把 `unreadItems()` 的 text 经 `unreadNewestFirst(texts)` 逐条塞成 `p.tuvitem[data-toast-unread-item]`（`row.title = text`），`unreadViewOpen=true`、`unreadView.focus()`
- `:744-751` 点 `unreadViewClose`：`liveToasts.forEach(t => t.unread=false)`、关浮层、焦点找 `.modal:not([hidden]) [data-mclose]`
- `:754-767` 全局 `window.addEventListener("keydown", ..., true)`（capture）Esc 分支——**常驻**
- `:778-802` `pumpToasts(now)`：先算 `visible = toastWrapShown()`；有 visible 时 `liveToasts.forEach(t => t.unread = false)`；然后 `syncUnreadMark()`
- `:809-830` `showToast(text, kind)`：
  ```ts
  toastWrap.appendChild(node);
  while (toastWrap.children.length > 3) toastWrap.firstElementChild?.remove();
  if (!toastRaf) toastLastTs = 0;
  liveToasts.push({ node, left: TOAST_LIFETIME_MS });
  const added = liveToasts[liveToasts.length - 1];
  added.text = text;
  added.unread = anyModalOpen();
  syncUnreadMark();
  scheduleToastPump();
  ```
  **注意**：`:822` 的 `while (... > 3) firstElementChild?.remove()` 只杀 DOM，不杀 `liveToasts` 里那条（下帧 `isConnected` 才清）——P1217 的计数口径要一起想清楚
- `:791-794` `left<=0` 才 `node.remove()` + `liveToasts.splice(i,1)`
- `hud.css` 里 `.toastunread`（z-index 97）、`.toastunreadview`、`.tuvlist`、`.tuvitem`、`.toastunreadsr`（你可以改这几条）；MB52′ 的 `html:has(.modal:not([hidden])) #toasts{display:none}` 与 MB54/57 的规则必须保留
- `hud.responsive.css` 里你要处理 P1219 之外**不要**动别的东西（P1219 在 MB59′，别抢）

### P1217 超过 3 条的未读被顶掉时静默消失

- 现状：弹窗开着时连发 4 条 → `showToast` 第 4 条顶掉第 1 条的 DOM 节点；`liveToasts` 里第 1 条还在，但 `unreadItems()` 按 `isConnected` 过滤后只剩 3 条 ⇒ 标记「新消息 3」；被顶掉那条**悄无声息**，玩家不知道有过。
- 要做（二选一或兼做，由你定）：连发 4 条时，标记/浮层里出现「有 1 条被覆盖」提示（如 `新消息 3 · 还丢了 1 条` 或浮层里一行 `还有 1 条被顶掉了`），或保留计数只增不减（直到被玩家查看才清）。**计数口径必须和 `syncUnreadMark` 的显示一致，不能出现「说 4 条却只能列出 3 条」的骗人。**
- 判据：连发 4 条 → 标记文本或浮层文本里能读出「有 1 条被覆盖」；未读数不会在玩家没看过的情况下静默变小。
- 注意：`unreadLive` 的 aria-live 文案别塞得让读屏器念一长串；保持「新消息 N 条」（`unreadLiveText`）。

### P1228 浮层打开期间新来的未读不会追加

- 现状：点开 `unreadBtn` 时把 `unreadItems()` 一次性渲染进 `unreadViewList`（快照）；之后 `syncUnreadMark()` 在 `unreadViewOpen` 时把 `unreadBtn.hidden = true`（`n===0 || unreadViewOpen`），`unreadLive` 会更新但**列表不追加**。
- 要做：浮层开着时再触发 toast，列表**实时多一条**（或浮层里出现「有新消息，点这里刷新」提示）。推荐：让 `syncUnreadMark()` 或 `pumpToasts()` 在 `unreadViewOpen` 时也调用 `renderUnreadView()`（把渲染抽成一个函数，别重复代码）。
- 判据：浮层开着 → 再发 1 条 toast → 列表里多出这一条（或出现「有新消息」提示且点了能看到）。
- 注意：新来的那条 `unread` 的判定（`anyModalOpen()` 在弹窗开着 = true ⇒ 新 toast 标 unread；若浮层开着且就在弹窗之上，也算）。

### P1229 浮层缺 role=dialog / aria-modal 与焦点圈定

- 现状：`unreadView` role=group、tabIndex=-1、`unreadView.focus()` 进入；**Tab 能漂到背后弹窗的控件**；没有 role=dialog/aria-modal。
- 要做：给 `unreadView` 加 `role="dialog"`/`aria-modal="true"`（以及 `aria-label`），并做**焦点圈定**：浮层打开时 Tab 不离开浮层（在 `unreadViewClose` 与浮层内可聚焦元素间循环），Shift+Tab 反向；Esc/关闭后焦点回 `unreadBtn`（现在 Esc 回 `unreadBtn`，Close 回 modal 的 `[data-mclose]`——按现状，若回标记更合理可改，但必须写清并让旧探针别红）。
- 判据：浮层打开 → 按 Tab 若干次 → `document.activeElement` 始终在 `unreadView` 内；Shift+Tab 同理；Esc/关闭后焦点在 `unreadBtn`（或 `.modal:not([hidden]) [data-mclose]`，以现行 MB57′ 探针为准，**先读 mb57_probe 的断言再改**）；`role` / `aria-modal` 属性在 DOM 上。
- 注意：`window.addEventListener("keydown", ..., true)` 的 Esc 分支（`:754`）与 panel 自己的 Esc 处理的关系——别破坏 mb57 的 Esc 断言。

### P1230 长文在触屏上只能看到省略号

- 现状：`.tuvitem` 单行省略（`title` 只在桌面悬停出现）；375×667 下长消息只能读一部分。
- 要做：让玩家在触屏上也能读全文——可点条目展开两行/多行（再点收起），或条目默认两行 + 点开详情。**位置不超屏幕、不裁切**（375×667 要量 `scrollWidth<=clientWidth`）。
- 判据：375×667 下浮层里放一条 30+ 字的消息，能读到整条原文（展开后全文可见、不裁）；1440×900 旧行为不退。
- 注意：别改 `.toast` 本身（老判据），只改 `.tuvitem` 相关。

### P1231 层级手写数字，没有统一 token

- 现状：`hud.css` 里 `.modal{z-index:50}`、`#toasts{z-index:80}`、`.toastunread{z-index:97}`、`.modal.prefmodal` 96、`.modal.dayreport` 90、引导 72 等——都是手写数字，mb18.test.ts 钉了层序「引导 72 < toast 80 < 事件 82 < 打烊单 90 < 设置 96」。
- 要做：在 `:root` 定义一组 `--z-*` 变量（如 `--z-guide:72; --z-toast:80; --z-event:82; --z-dayreport:90; --z-prefs:96; --z-unread:97;` 等），把上述规则改成 `z-index: var(--z-xxx)`。**数值不许变**（mb18.test.ts 与既有探针要能过；mb18 源码断言若钉了字面数字，需同步改成断言 token 值或保留注释）。
- 判据：源码里 append 的滚动物（modal/toasts/unread/guide/event/dayreport/prefs）的 z-index 全部走 `var(--z-*)`；`grep -n 'z-index: *[0-9]' game/src/ui/hud.css` 在滚动交互物上为 0（装饰性/内部小元素除外，回执说明）；mb18.test.ts 层序全过。
- 注意：动 hud.css 很可能触发 framediff 基准变化（z-index 通常不改像素，但若改到 modal 的显示顺序就变）——若变，重存相关状态并在回执写清。

### P1232 Esc capture 监听全局常驻

- 现状：`:754` 的 `window.addEventListener("keydown", handler, true)` 挂一次常驻，浮层关着时每次按键也走一遍判断。
- 要做：只在浮层打开时挂这个 capture 监听，关闭时 `removeEventListener`（注意 `syncUnreadMark()` 的所有关闭路径：`!anyModalOpen()`、`unreadViewClose` 点击、Esc、`n===0` 时自动关、`unreadViewOpen=false` 等都要走到解绑；别漏）。
- 判据：浮层关着时 `keydown` 不触发浮层相关逻辑（源码断言：`addEventListener` 与 `removeEventListener` 成对、有条件；或探针用计数）；浮层开着时 Esc 仍能关且不关掉背后的面板（mb57 断言不退）。
- 注意：handler 引用要保留（解绑时同一引用）。

## 二 必须不退

- `mb57_probe.py` **25/25**（dev `--url http://localhost:4249/`）、`mb54_probe.py` **21/21**、`mb53_probe.py` **18/18**、`mb52_probe.py` **18/18**、`mb18.test.ts` 层序、`gc_probe`。
- 全量 `npx vitest run --no-file-parallelism`（上批 **225 文件 / 2 197 例**，本批只增不减）、`npx tsc --noEmit`、`npm run -s build`、`python -X utf8 tools/gate/copy_gate.py`、`python tools/subset-font.py --check`（新字先查缺字；上批缺 0）。
- 旧探针证据被覆盖后 `git checkout -- game/data/evidence` 还原，只留 `mb58-2026-12-17/`。
- 别改别的窗正在写的文件（MB59′ 在动 `panels/types.ts`、`hud.responsive.css`、`dayNote.ts`、`panels.ts`；MB60′ 在动 `sim/clock.ts`、`render/world.ts`）——**你只动 hud.ts / hud.css / toast-clock.ts**。

## 三 交付前自检（回执逐条贴数字）

`cd game; npx tsc --noEmit` · `npx vitest run --no-file-parallelism`（≥225 文件 / ≥2197 例全过）· `npm run -s build`（build id 写回来）· `python -X utf8 tools/gate/mb58_probe.py --url http://localhost:4250/` 全 true（含 `--mutate` 消融红样）· mb57/mb54/mb53/mb52 复跑 · `python -X utf8 tools/gate/copy_gate.py` · `python tools/subset-font.py --check`（缺 0）· framediff（变了重存并写清）· `git status -sb` 干净、未 commit main、未 push。

## 四 回报五段式

① 这批做了什么（文件 + 行号） ② 一句话是什么 ③ 数字怎么动（tsc/vitest/build/缺字） ④ 探针多少（mb58 真跑 + 消融红样原文 + mb57/mb54/mb53/mb52 不退 + framediff） ⑤ 还剩什么 + 新缺口（从 P1235 起，最多 5 个）+ 下一步建议。

**你是叶子节点，不要再往下委派。** 做不完就回报做到哪、卡在哪。
