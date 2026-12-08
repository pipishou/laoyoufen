# fork36 任务书 · 批 MB15′ 副窗口（P843 + P844：事件弹窗关闭叉 + 正文可滚）

> 你是这个仓库的第二个开发窗口。**主窗（lead）做 P840 与全部验收/门/记账/部署**，你只做下面两件事，做完把交付摘要发回来。
> 你的分支：`batch/event-close`，worktree：`.agents\worktrees\fork36`，起点 `d63293b`。

---

## 一、开工三读（按顺序，各读一遍）

1. 仓库根 `AGENTS.md`（规矩：五门、数值纪律、八件交付物、坑表）
2. `docs/ACCEPTANCE.md` 第 1146–1147 行（P843 / P844 原文）
3. `.junshi/ledger.md` 最后三行（上一批做了什么）

---

## 二、本批范围（用户原话）

> 「使用游戏技能和插件，查看开罗拉面店的设置和内容，P840 → P843 → P844都推进解决，**事件弹窗要关闭叉**，做好任务编排和分配（**开发副窗口**），做好测试和验收，」

- 主窗负责：**P840**（`tools/gate/playthrough_gate.py` 端口表可配置 + 识别 `--remote-debugging-port`）、全部门、文档、ACCEPTANCE、账本、部署。
- **你负责：P843 + P844**，都在事件弹窗上，属于「一块界面上的两件事」，必须一起做（同一处模板/样式）。

---

## 三、两条缺口的原文与判据

`docs/ACCEPTANCE.md:1146` **P843**：
> 事件弹窗没有关闭叉（`.eventbox` 内 `closeX = 0`，模板无 `.mclose`），只能选一项结算
> 判据原文「给只读出口或撤项」 —— **本批用户已拍板：给关闭叉，所以判据改成下面的 §四**。

`docs/ACCEPTANCE.md:1147` **P844**：
> `.eventbox` 无 `max-height` / `overflow`，正文变长无处可滚（本批 32 个事件 overflow 全 0）
> 判据：**正文超长时能滚，且选项按钮始终可见可点**。

---

## 四、关闭语义（这是本批最要紧的决定，不要自己改）

**先看清一个事实**：`game/src/main.ts:35161 function onMinute()` 开头有一段

```
// 事件弹窗期间停表：玩家读文案时不该有顾客流失，也不该偷偷推进营业
const pending = state.events.pending;
if (pending && EVENTS_BY_ID.has(pending.id)) return;
```

而且 `game/src/sim/dayflow.test.ts:3691` 有一条测试钉住它（「事件弹窗期间 tickMinute 不动」），`game/src/sim/clock.ts` 侧的 `tickMinute` 也直接因为 pending 返回 false。

⇒ **只把 `evtWrap.hidden = true` 会把游戏冻死**（弹窗没了、时间也不动、玩家没有任何可做）。所以关闭必须落到 state 上。

**本批采用的语义（已定，不要换）**：

> **关闭 = 不理会（这次事件作废，不结算、不扣钱、不给好处）。**

实现要点：

1. `game/src/sim/events.ts` 新增 `export function dismissEvent(state: GameState): boolean`：
   - 无 `pending` ⇒ 返回 `false`，不改任何字段（重复点击不能弄坏存档，和 `resolveEvent` 同一条规矩）；
   - 有 `pending` 且 `EVENTS_BY_ID` 里查不到 def ⇒ 清 `pending` 返回 `true`（与 `resolveEvent` 的兜底一致）；
   - 正常：往 `state.events.log` 记一条（标题用 def.title，结果文案写「没理会」这一类，风格对齐现有 log 条目：看 `resolveEvent` 里 `state.events.log[0]?.title` 的写法与 `events.test.ts:1539` 的断言）；
   - **不要**写 `lastFired`（没结算就不算打过这一件，冷却语义不动）、**不要** `count += 1`（count 是「结算次数」）、**不要** `seen.push`（seen 是「见过」——如果你判断「见过」应该记，先别改，写进交付摘要让主窗定）；
   - `pending = null`，返回 `true`。
2. `game/src/ui/hud.ts` 事件弹窗：
   - 模板（`:11668` 起 `const evtWrap = ...`）里在 `.eventbox` 内加一枚关闭按钮：`<button type="button" class="eventclose" data-evt-close aria-label="不理会这次的事，关闭弹窗">×</button>`，位置放在 `.eventbox` 内**第一层**（不要塞进 `data-evt-choices`）；
   - 底部再加一行常驻说明（**必须**，否则玩家不知道关闭＝作废）：`<div class="evtnote">关闭＝不理会，这次的事就过去了（不结算）</div>`；
   - 事件委托：现有 `evtWrap.addEventListener("click", ...)` 一带（搜 `data-evt-choice`）里加一条 `[data-evt-close]` 分支，调 `opts.onEventDismiss?.()`；
   - **Esc 也能关**：已有的全局 keydown 处理里（搜 `Escape` / `keydown`）在「有 pending 事件且弹窗可见」时走同一个 `opts.onEventDismiss?.()`。
3. `game/src/main.ts`：`onEventChoice` 旁边加 `onEventDismiss: () => { const ok = dismissEvent(state); if (ok) { hud.showToast("街上的人走了，这次的事没管", "info"); playSfx("ui"); } refresh(); }`（`showToast` / `playSfx` 的名字照 `onEventChoice` 那段现有写法抄，不要新造）。
4. **不许加新的存档字段**（不要 deferred 标记、不要「稍后再看」）。理由：加字段要写迁移、要动四种子基线，本批只做关闭叉。
5. **不许改 `tickMinute` / `onMinute` 的暂停语义**。关闭后 pending 已清空，时间自然恢复 —— 这就是我们要的。

---

## 五、P844：正文可滚（样式改动，别动结构）

`game/src/ui/hud.css` 里现有（实测）：

```
.eventmodal { z-index: 60; background: rgba(36, 28, 20, 0.42); }
.eventbox   { width: 520px; background: var(--paper); border: 3px solid var(--ink); box-shadow: 6px 6px 0 rgba(36,28,20,.5); padding: 0 0 12px; }
.eventbody  { font-size: var(--t-0); line-height: 1.9; color: var(--ink2); padding: 0 14px 10px; border-bottom: 2px dashed var(--shadow); margin: 0 4px 10px; }
.eventchoices { display: flex; flex-direction: column; gap: 6px; padding: 0 14px; }
```

要做成：**面板最高不超过视口、正文自己滚、选项永远看得见**。

- `.eventbox`：加 `max-height: calc(100% - 24px)` + `display: flex; flex-direction: column;` + `position: relative;`（关闭叉定位要用）+ `overflow: hidden;`
- `.eventbody`：`overflow-y: auto; min-height: 0;`（`min-height: 0` 是 flex 子项能收缩的关键，漏了就滚不动）
- `.eventchoices`：`flex: 0 0 auto;` + 上边框（`border-top: 2px dashed var(--shadow); padding-top: 8px;`）让「选项固定、正文在它上面滑」
- `.eventtag` / `.eventtitle` / `.evtsrc` / `.evtnote`：`flex: 0 0 auto;`
- `.eventclose`：右上角绝对定位（`top: 6px; right: 6px;`），**热区 ≥ `var(--tap-floor, max(44px, var(--tap-min)))` 的两边**，与设置面板的关闭钮 `.mclose` 视觉同族（去看 `.mclose` 的现有写法，颜色/边框照抄，别新造一套视觉语言）。
- 窄屏（`@media (max-width: 420px)`）：`.eventbox { width: calc(100% - 16px); }` 之类，保证 320 宽不横向溢出。

**必须量的**：320×640 上，把正文人为拉长（探针里可以注入一段长文本，或找现有最长的事件），`.eventbody` 的 `scrollHeight > clientHeight` 且 `scrollTop` 能推到底；`.eventchoices` 的 `getBoundingClientRect().bottom ≤ .eventbox` 的底 ≤ 视口底。

---

## 六、文件所有权

**你只能改这些**：

- `game/src/sim/events.ts`（只加 `dismissEvent`，不动 `resolveEvent` / `tickEvents`）
- `game/src/ui/hud.ts`（只动事件弹窗模板、`data-evt-close` 委托、Esc 分支、`HudOptions` 加 `onEventDismiss?`）
- `game/src/ui/hud.css`（只动 `.eventmodal` / `.eventbox` / `.eventbody` / `.eventchoices` / 新增 `.eventclose` / `.evtnote` / 对应窄屏）
- `game/src/main.ts`（只加 `onEventDismiss` 接线）
- **新建**：`game/tools/mb15b.test.ts`、`tools/gate/mb15b_probe.py`、`docs/事件弹窗关闭MB15′-2026-12-08.md`、证据目录 `game/data/evidence/mb15b-2026-12-08/`、`.junshi/handoff/fork36-DELIVER.md`

**一律不许碰**：`tools/gate/playthrough_gate.py`、`tools/gate/mb15_probe.py`、`tools/gate/tap_floor.py`、`tools/gate/tap_survey.py`、`tools/gate/mb14*`、`game/tools/mb14*`、`game/tools/mb13*`、`game/src/sim/**` 其它文件（尤其 `market.ts` / `customer.ts` / `dayflow.ts`）、`game/data/**` 里别人的证据、`docs/ACCEPTANCE.md`、`.junshi/ledger.md`、`deploy/**`、`sw.js`、`.gitignore`。

---

## 七、八条硬约束

1. **一行经济数值都不许动**（`queueMax 12` / `patienceScale 1.5` / `MARKET_CHANCE 0.34` / `MARKET_CAP 0.35`）。
2. **四种子必须逐位不变**（替身永远选第 0 项，不会 dismiss；变了就是你动了结算路径）—— 你不许自己跑替身（主窗跑），但要在文档里写清「为什么关闭叉不会影响替身」。
3. **不许新增存档字段**；`persist` 往返测试看到新字段就算违规。
4. **不许跑**：`npm run -s build`、`eye_gate`、`ai_gate`、`playthrough_gate`、`framediff_probe`、`deploy`、`probe:standin`。这些是主窗的。
5. 端口只用 **4247**（`npx vite dev --port 4247 --strictPort`），你自己的 dev server 自己关。
6. 探针要连真界面（Playwright chromium）；面板里的按钮**不许用 Playwright 真点击**（会被遮挡层挡），一律 `pg.evaluate("… .click()")`。
7. 新缺口从 **P849** 起编号（P840–P848 已被主窗占用）。
8. **不要 push**，不要 commit 到 main；在你自己的分支上 commit 一次即可，把 commit hash 写进交付摘要。

---

## 八、必跑命令

```powershell
cd D:\项目\REA\REA\重构\老友粉店\game
npx tsc --noEmit
npx vitest run --no-file-parallelism tools/mb15b.test.ts src/sim/events.test.ts src/sim/dayflow.test.ts src/ui/hud.test.ts
# 自己起 dev（4247）后：
cd ..
python -X utf8 tools/gate/mb15b_probe.py --url http://localhost:4247/
```

注意：`game/` 是 npm 根（`package.json` 在 `game/`），在仓库根跑 `npm` 会失败。

---

## 九、`tools/gate/mb15b_probe.py` 判据表（12–16 条，全部 true 才算过）

| 组 | 名字 | 判什么 |
| --- | --- | --- |
| A 源码 | `a_close_button` | `hud.ts` 事件模板里有 `data-evt-close`，且 `.eventbox` 第一层（用 `evtWrap.innerHTML` 那段字符串断言） |
| A | `a_dismiss_fn` | `events.ts` 有 `export function dismissEvent`，且**没有** `lastFired` / `count +=` / `seen.push` 写在这函数体里（截函数体正则断言） |
| A | `a_note_text` | `.evtnote` 文案含「不理会」与「不结算」 |
| A | `a_pause_kept` | `main.ts` 里 `if (pending && EVENTS_BY_ID.has(pending.id)) return;` 仍在（暂停语义没被删） |
| A | `a_css_scroll` | `.eventbox` 有 `max-height` 与 `overflow`，`.eventbody` 有 `overflow-y: auto` 与 `min-height: 0` |
| B 单测 | `b_tests` | 真跑 `npx vitest run tools/mb15b.test.ts`，`Tests  N passed` 且 N ≥ 8 |
| C 运行时 | `c_close_visible` | 事件弹窗出现后 `[data-evt-close]` 可见、矩形两边 ≥ 43.5（320/375 两档） |
| C | `c_close_works` | 点它之后：`state.events.pending === null`、弹窗隐藏、时钟恢复（`state.flow.minuteOfDay` 在 1.5 s 内增加） |
| C | `c_no_side_effect` | 关闭前后现金、声望、`events.count` 都没变（±0） |
| C | `c_log_written` | `state.events.log` 多了一条，且条目文案含「没理会」一类字样 |
| C | `c_body_scrolls` | 320×640 注入长正文 ⇒ `.eventbody` `scrollHeight > clientHeight`，`scrollTop` 能推到底 |
| C | `c_choices_visible` | 滚到底后 `.eventchoices` 底 ≤ `.eventbox` 底 ≤ 视口底 |
| C | `c_pause_regression` | 打开弹窗时停表：1.5 s 内 `minuteOfDay` 不变 |
| C | `c_esc_closes` | 按 Esc ⇒ pending 清空（键盘路径也要能关） |
| D 判别力 | `d_hidden_only_freezes` | 只 `.hidden = true`（不改 state）⇒ `c_close_works` 必翻红（也就是证明本探针抓得住「冻死」这个错） |
| E 自证 | `e_probe_json` | 本轮探针自己的 json 全 true，且 `probe.json` 落在证据目录 |

---

## 十、五条坑（都是这个仓库踩过的）

1. **`hud.ts` 是 6.7 万字节的 CRLF 大文件**：改它只用 `edit` 工具做字面替换（先 `read` 看准），不要用 PowerShell `Set-Content`（会加 BOM 炸 TS）。
2. **不要在 CSS 里插块注释**：`hud.css` 里 `.modal` 那几段有嵌套/未闭合的历史注释，插错位置会让紧邻规则整体失效（批 MB10′ 踩过，dock 按钮退回 24×27）。要写注释就写在规则**内部**并配平自检。
3. **`lastEventKey` 判重**：`hud.ts:53024` 一带 render 段按 `pending.id + pending.absDay` 判重，`!def` 时 `evtWrap.hidden = true`。关闭必须走 `dismissEvent` 改 state，**别只改 hidden**（否则下一次 render 会按旧 key 不再重开，看起来「关了」，但时钟永远停）。
4. **`.daybox` / `.eventbox` 都有 `padding: 0 0 12px`**：按 anchor 改 CSS 前先数命中次数，命中 2 次就是改错对象。
5. **探针跑前先确认 4247 单监听**：`Get-NetTCPConnection -LocalPort 4247`；重复起 preview/dev 会有两个监听，探针量到旧的那个（批 MB14′ 踩过，被自己的门拦住）。

---

## 十一、交付九格（交付摘要里按这九项写）

1. 改了哪几条（P843 / P844）与**关闭语义**一句话
2. 逐文件改动（文件:行 与改了什么）
3. 关闭叉的**视觉尺寸与位置**（320/375 两档 rect）
4. 正文可滚的读数（320 档 `scrollHeight / clientHeight`、滚到底后的按钮底）
5. 单测：文件、例数、全过
6. 探针：条数、全 true 的读数摘要（把 `c_*` 的实测数字写出来）
7. 判别力：`d_hidden_only_freezes` 的实测现象
8. 新缺口（P849 起）与「为什么现在不做」
9. commit hash + 你启动过又关掉的进程（端口）

做完把这份摘要用 `session_send` 发回主窗，不要自己 push。
