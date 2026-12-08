# fork36 交付摘要（批 MB15′ · P843 + P844）

> 次窗 fork36 · 分支 `batch/event-close` · 起点 `d63293b` · 2026-12-08

## ① 一句话

事件弹窗现在右上角有 44 屏幕 px 的关闭叉（Esc 同路），底部常驻「关闭＝不理会，这次的事就过去了（不结算）」；
关闭走新加的 `sim/events.ts: dismissEvent()` 清 `pending` —— 只 `hidden = true` 会把时钟冻死（本批判别力实测 0→0 分钟）。
同一块界面顺手收了 P844：`.eventbox` 封顶视口、正文自己滚、选项与说明常驻。

## ② 逐文件改动（行号）

| 文件:行 | 改动 |
| --- | --- |
| `game/src/sim/events.ts:212-243` | 新增 `export function dismissEvent(state): boolean`：无 pending ⇒ false；`!def` ⇒ 清 pending；正常 ⇒ 清 pending + `log.unshift({day,title,result:"没理会，街上的人散了"})` 截到 `EVENT_LOG_LIMIT`。**不写** `lastFired` / `count` / `seen` |
| `game/src/ui/hud.ts:295-307` | 模板：`.eventbox` 第一层加 `<button class="eventclose" data-evt-close aria-label="不理会这次的事，关闭弹窗">×</button>`；末尾加 `.evtnote`「关闭＝不理会，这次的事就过去了（不结算）」 |
| `game/src/ui/hud.ts:426-431` | `evtWrap` 委托认 `[data-evt-close]` ⇒ `opts.onEventDismiss?.()` |
| `game/src/ui/hud.ts:433-441` | `window` keydown：`Escape` + `!evtWrap.hidden` + `evtWrap.isConnected` ⇒ `onEventDismiss?.()` |
| `game/src/ui/hud.ts:104-106` | `HudOptions` 加 `onEventDismiss?: () => void` |
| `game/src/ui/hud.css:1584-1600` | `.eventbox` 加 `position:relative; max-height:calc(100% - 24px); display:flex; flex-direction:column; overflow:hidden` |
| `game/src/ui/hud.css:1601-1620` | `.eventtag`/`.eventtitle` `flex:0 0 auto`；`.eventbody` `flex:1 1 auto; min-height:0; overflow-y:auto`，去 `border-bottom`、`margin:0 4px 0` |
| `game/src/ui/hud.css:1626-1640` | `.evtsrc` `flex:0 0 auto` |
| `game/src/ui/hud.css:1642-1690` | `.eventchoices` `flex:0 0 auto` + `border-top:2px dashed var(--shadow)` + `padding:8px 14px 0`；新增 `.eventclose`（绝对定位右上、`min-width/min-height: var(--tap-floor, max(44px, var(--tap-min)))`、砖红底纸色 ×）与 `.evtnote` |
| `game/src/ui/hud.css:3357-3372`（末尾） | `@media (max-width:420px){ .eventbox{width:calc(100% - 16px)} .eventtitle{padding-right:54px} .eventbody{line-height:1.7} }` |
| `game/src/main.ts:55` | `import { dismissEvent, resolveEvent } from "./sim/events";` |
| `game/src/main.ts:205-213` | 新增 `onEventDismiss`：`dismissEvent(state)` 为真 ⇒ toast「街上的人走了，这次的事没管」+ `playSfx("ui")` + `refresh()` + `tickFeedback()` |
| 新建 | `game/tools/mb15b.test.ts`（13 例）、`tools/gate/mb15b_probe.py`（20 条）、`docs/事件弹窗关闭MB15′-2026-12-08.md`、证据 `game/data/evidence/mb15b-2026-12-08/` |

## ③ 关闭叉的视觉尺寸与位置（`getBoundingClientRect`，屏幕像素）

| 视口 | 叉 宽×高 | 右下角 (x,y) | 盒子 宽×高 · 盒底 | 视口 |
| --- | --- | --- | --- | --- |
| 320×640 | **44.0 × 44.0** | (310.6, 233.7) | 311.1 × 270.7 · 底 455.3 | 320×640 |
| 375×667 | **44.0 × 44.0** | (363.9, 246.5) | 364.6 × 273.6 · 底 470.3 | 375×667 |

`--tap-floor` 在竖屏（舞台 scale < 1）下换算出更大 CSS px，两档都恰好还原 44 屏幕 px。

## ④ 正文可滚（320×640，注入 900 句长正文）

- `.eventbody` `scrollHeight / clientHeight` = **30,858 / 737**（41.87 倍，CSS px）
- 滚到底 `scrollTop` = **30,121**
- `.eventchoices` 底 **601.0** ≤ `.eventbox` 底 **633.4** ≤ 视口 **640**；盒高 626.7
- 改前：`.eventbox` 无 `max-height`、`.eventbody` 无 `overflow-y`（32 个事件 `overflowPx` 全 0，MB14′ 实测）

## ⑤ 单测

- 新文件 `game/tools/mb15b.test.ts` **13 例**（关闭不写三样字段 / 死 id 不写日志 / 连点只记 1 条 / 关闭后 `tickMinute` 恢复且分钟 +1 / 模板与委托与 Esc 接线 / CSS 封顶与滚 / 末尾 420 媒体块）
- `npx vitest run --no-file-parallelism tools/mb15b.test.ts src/sim/events.test.ts src/sim/dayflow.test.ts src/ui/hud.test.ts` = **4 文件 35 passed**
- `npx tsc --noEmit` = **0**

## ⑥ 探针 `tools/gate/mb15b_probe.py`（20/20 true）

A 源码 5（`a_close_button`/`a_dismiss_fn`/`a_note_text`/`a_pause_kept`/`a_css_scroll`）、B 1（`b_tests` ≥8）、
C 运行时 10（`c_close_visible[320x640]`/`[375x667]`、`c_close_works`×2、`c_no_side_effect`×2、`c_log_written`×2、
`c_body_scrolls`、`c_choices_visible`、`c_pause_regression`、`c_esc_closes`）、D 1（`d_hidden_only_freezes`）、E 1（`e_probe_json`）。

实测：叉 44.0×44.0；关闭后 `pending rival_shop → None`、`hidden=True`；现金 15000→15000、声望 3→3、count 0→0；
日志 0→1 条「没理会，街上的人散了」；停表回归先走到 1 分钟再挂事件 ⇒ **1 → 1**；Esc 同样关闭。

## ⑦ 判别力 `d_hidden_only_freezes`（实测）

| 阶段 | `minuteOfDay` | `pending` |
| --- | --- | --- |
| 只 `document.querySelector('.eventmodal').hidden = true` 后 1.5 s | 0 → **0**（停住） | 仍 `rival_shop` |
| 再走 `dismissEvent` 后 1.3 s | 0 → **1**（恢复） | 已清空 |

## ⑧ 新缺口（P849–P853 + P859–P860，为什么现在不做）

| 号 | 一句话 | 为什么现在不做 |
| --- | --- | --- |
| P849 | 关闭不写 `seen` ⇒ `once` 类事件关掉后还会再抽到 | 主窗明确先别改 `seen`，本批只做关闭叉 |
| P850 | Esc 监听在 `window` 上，将来擂台等全屏层也吃 Esc 时顺序未定义 | 擂台 handler 只在 `arenaUi.isOpen()` 时动，冲突未发生 |
| P851 | 打开弹窗时焦点不自动落到叉上，键盘玩家要 Tab 几下 | 焦点管理是另一套范式（`openPrefs`） |
| P852 | 长正文判据靠注入 900 句，真实事件最长百余字 | 等真有长事件再拿真实文案量 |
| P853 | 320 档盒顶 6.7 屏幕 px，再加一行说明会挤正文 | 现在只有两行 |
| P859 | 关闭无二次确认，误点即作废不可撤销 | 会打断「一眼读完」节奏 |
| P860 | `dismissEvent` 未挂 `window.__laoyou`，只能走 UI 触发 | 挂出口要过 `debug_exit_gate` 白名单，留给主窗定 |

## ⑨ 环境与提交

- 未跑（按禁令）：`build` / `eye_gate` / `ai_gate` / `playthrough_gate` / `framediff_probe` / `deploy` / `probe:standin`。
- 端口：只用 **4247**（dev server，本批无 `game/dist` 不能 `vite preview`）；起停一次，跑完 kill。
- commit：**`e1a10b3`**（`feat(ui): batch MB15' - event modal close (P843) and scrollable body (P844)`），分支 `batch/event-close`，**未 push**；本文件回填 hash 的补提交见 `git log --oneline -1`。
