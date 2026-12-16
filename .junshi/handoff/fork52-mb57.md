# 批 MB57′ 任务书（fork52）· 弹窗未读浮层收口（P1213 / P1214 / P1215 / P1216）

> 派活方：主窗｜日期：2026-12-16｜目标：MB54′ 留下的四条缺口
> 形状：存量改造，只动 UI 层（`game/src/ui/**` + 测试 + 探针 + 文档），**不动 sim / 经济 / 存档**。

## 〇 工作树与分支

- 工作树：`D:\项目\REA\REA\重构\老友粉店\.agents\worktrees\fork52`（旧树已回收勿引用）
- 起手：`git checkout -B batch/mb57-unread-a11y main`（main = `7dd4ab32`，**已含 MB52′/MB53′/MB54′/MB55′**）
- 端口：dev **4255** / preview **4256**（`--strictPort`，用完自停；别用 4249–4254）
- 只许写：`game/src/ui/hud.ts`、`game/src/ui/hud.css`、`game/src/ui/hud.responsive.css`、`game/src/ui/toast-clock.ts`（只许加纯函数）、`game/tools/mb57.test.ts`、`tools/gate/mb57_probe.py`、`docs/批MB57-未读浮层收口-2026-12-17.md`、`game/data/evidence/mb57-2026-12-17/`
- 不许写：`sim/**`、`main.ts`、别的面板、别的工作树、`docs/ACCEPTANCE.md`、`.junshi/ledger.md`、`runs/**`；SAVE_VERSION 不改、不加 `window.__laoyou` 出口
- 新缺口号从 **P1228** 起，最多用到 **P1232**

## 一 现场（主窗 12-16 23:58 读码 + MB54′ 回执）

- `game/src/ui/hud.ts:649-703`（MB54′ 加的未读 UI）：
  - `button.toastunread[data-toast-unread]`（hidden，root 挂载）、`div.toastunreadview[data-toast-unread-view]`（`p.tuvtext[data-toast-unread-text]` + `button.tuvclose[data-toast-unread-dismiss]`）。
  - `anyModalOpen()` 只看 `.modal:not([hidden])`；`unreadItems()` 过滤 `unread===true && node.isConnected`；`syncUnreadMark()` 写「新消息 N」并控制显隐；**点标记只摊最近一条**（`text ?? node.textContent`）、**全部 `unread=false`**、标记隐藏。
  - `:725` `pumpToasts` 在 `left<=0` 删除前写 `opacity=toastFadeOpacity(item.left)`；`:731-734` visible 时清 unread 并 sync；`:753-756` `showToast` 记 `text`、`unread=anyModalOpen()` 并 sync。
- `game/src/ui/toast-clock.ts:27,73-77`：`TOAST_FADE_MS=350`、`toastFadeOpacity(leftMs)`（≤0/非法→0，否则 min(1,left/350)）。
- `game/src/ui/hud.css:1789-1795` 一带：`.toast{animation: toastin 0.18s ease-out;}`（`toastout` 关键帧已删）；`:3989-4049` 未读标记块（z-index:97、pointer-events:auto、44 地板用本地 `--toast-unread-tap`、无 hex / 无 border-radius / 无 fixed / 无 :has）；`:2973` `.dayreport:not([hidden]) ~ #toasts{display:none}`、`:2983` `html:has(.modal:not([hidden])) #toasts{display:none}`（MB52′ 两条字面**不许改**）。
- `hud.responsive.css:1206-1210` 竖屏 `.date` nowrap；`:1348-1443` `@media (max-height:500px)` 紧凑顶栏；`:1300-1326` 一带 `@media (min-width:501px)` 的 MB52′ 块（顶栏 `.date` 两行 flex column）。**375×667 / 768×1024 的未读标记与浮层位置一律没量过**。
- `game/tools/mb54.test.ts` 14 例、`tools/gate/mb54_probe.py` 21 项（`k_paused_left_small` 等）——本批别改它们的判据，除非新语义必须（改了在文档写清哪条、为什么）。

## 二 要做（四条，一条不许省）

1. **P1213 多条未读可逐条看**：点标记打开浮层，**列出全部未读**（最多 3 条，最新在前，每条一行原文，长文可省略号），标记数字 = 未读条数；浮层底部「全部知道了」清零并隐藏。当前「只摊最近一条 + 全清」的语义要改掉（改 mb54.test 里对应的那条断言，写进文档）。
2. **P1214 三视口量尺**：375×667、768×1024、1440×900 三档，量并修正未读标记与浮层的 ①点击区 ≥ 44 屏幕px（用现有 `--toast-unread-tap`，**不许动 `--tap-floor`**）②不盖左上关键控件（`.logo` / `.date` / 引导按钮），不越出安全区 ③浮层长文本换行不撑破。探针每档出读数 + 截图（`game/data/evidence/mb57-2026-12-17/*.png`）。
3. **P1215 键盘与读屏**：浮层打开时焦点进入浮层（首个可点元素或浮层本身 `tabindex="-1"`）；`Escape` 关浮层且**焦点还给触发按钮 `[data-toast-unread]`**；标记 button 有 `aria-label`（含「新消息 N」），用 `aria-live="polite"` 或 `role="status"` 播报未读条数；「全部知道了」可键盘 Enter。
4. **P1216 恢复不重播入场**：弹窗关闭后 toast 从暂停恢复，**不再重播 `toastin 0.18s`** 入场动画（首次出现才播）。做法自选（如首次 `animationend` 后打 `data-toast-seen` + CSS `.toast[data-toast-seen]{animation:none}`，或 JS 控制）；判据：探针能测出恢复前后 `getComputedStyle(node).animationName` 或 opacity 不再从 0 跳变。

## 三 测试与探针

- `game/tools/mb57.test.ts`（≥ 12 例，Node 环境，纯函数 + 源码接线断言）：多条未读列表/全部清空/上限 3；aria 属性与 aria-live；Escape 归还焦点（源码断言 + 探针实测）；`data-toast-seen`（或等价）存在、CSS 有对应 `animation:none`；MB52′ 两条隐藏规则字面仍在。
- `tools/gate/mb57_probe.py`（`probe_watchdog.arm("mb57")`，`--url`、`--mutate a11y|anim|list`）：
  - 真界面造 2–3 条未读（引导卡 `[data-guide-skip]` → 开账本 `[data-tab="ledger"]` 时触发 toast 本就有：开张 + 引导完成两条；或点 `[data-act="mealdeal"]` 套餐开关），测：标记数字、浮层条数与顺序、点「全部知道了」后清空；
  - 键盘：`page.keyboard.press("Escape")` 后浮层隐藏且 `document.activeElement === [data-toast-unread]`；
  - 三视口读数（点击区 px、是否盖控件、是否越界、截图）；
  - 恢复动画：进弹窗触发 toast、3.8s 后关弹窗，读 `animationName` / opacity 序列验证无重播；
  - 消融 `--mutate a11y`（去掉 aria-live / 焦点归还）与 `--mutate anim`（恢复入场动画）各出红样落 `game/data/evidence/mb57-2026-12-17/mutate-red-*.txt`，还原后 preview 复跑全 true。
- 不退：`mb54_probe 21/21`、`mb53_probe 18/18`、`mb52_probe 18/18`、`mb27b_probe 19/19`（若 `f_boundary_respected` 红，先看是否 ALLOWED 白名单过期 → 改判据前回报）、`mb42_probe 12/12`、`mb38_probe 9/9`；`framediff_probe 30/30`（未读浮层默认隐藏，理应 0 px；若真变写明）；`tsc --noEmit` exit 0；全量 `vitest run --no-file-parallelism` **222 文件 2170 例以上全过**；`npm run -s build`；`copy_gate.py` ok；`subset-font.py --check` 缺 0（**注释里别写生僻字**，前两批踩过）；四种子不跑替身（sim 零改动，读数沿用 69889/81324/85613/83044）。
- 文档 `docs/批MB57-未读浮层收口-2026-12-17.md`：开罗怎么做的（有则写，无则写「未对照」）/ 本作怎么做的 / 判据 / 探针清单 / 三视口读数 / 新缺口 P1228–P1232 / 复现命令。

## 四 收口

- 本分支 commit（消息 `feat(ui): batch MB57′ - P1213/P1214/P1215/P1216 未读浮层收口`），`git status -sb` 干净，**不 push、不部署、不 commit main**，回五段式回执。
- **你是叶子节点，不要再往下委派。**
