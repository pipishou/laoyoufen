# 交付摘要 · 批 MB14′（P828 事件弹窗普查）

> 分支 `batch/gate-preflight` · worktree `fork35` · 起点 `c942ac4` · 2026-12-08

## ① 一句话结论

事件屏的普查过去量的是**弹窗背后的 HUD**（375 档 24 枚里 21 枚不属于弹窗），
而且只开一个事件、滚 3 步就收工（事件表 32 条，清单里还有 2 个不存在的死 id）。
现在范围收在 `.eventmodal:not([hidden]) .eventbox`、32 个事件逐个量：
**71 枚 · 0 不达标 · 32/32 打开 · 两次连跑一致**，并把「没有关闭叉」写进报告。

## ② 改了哪几处（都在 `tools/gate/tap_survey.py`）

| 行（改后） | 改动 |
| --- | --- |
| `:52-66` | 删手写 `EVENT_IDS` 八元组（含 `bamboo_shortage` / `street_repair` 两个死 id）→ `EVENTS_SRC` + `event_ids()` 从 `events.ts` 读，实测 32 条 |
| `:68-77` | 新增 `EVENT_SCOPE` / `EVENT_CHOICES` / `EVENT_STEPS=24` / `EVENT_CLOSE_SEL` |
| `:96-190` | 新增事件屏专用 JS：`EVENT_SCOPE_IDS`（按 `data-tap-id` 过滤）/ `EVENT_META`（choices、closeX、docWide）/ `EVENT_PUSH` / `EVENT_STATUS` |
| `:246-262` | `open_event(pg, ids=None)` 默认走 `event_ids()`；新增 `open_event_one(pg, eid)` |
| `:300-330` | `sweep(pg, steps, scope=None, pusher=None)`：范围过滤 + 可换滚动器（选择器仍只来自 `tap_floor.COLLECT`） |
| `:333-345` | `measure(..., scope=None, pusher=None, extra=None)` |
| `:348-440` | 新增 `event_scope()`（判别力后门 `none`）与 `measure_events(pg, shot)`：逐事件打开、`scrollTop=0`、范围内采集、报 `atBottom`/`overflowMax`/`closeX`/`docWide`/`maxPerEvent` |
| `:518-524` | events 调用点改成 `measure_events(...)` |
| `:566-580` | 新增 `--event-scope`（默认 `EVENT_SCOPE`）；`main()` 里 `global URL, EVENT_SCOPE` |

新增文件：`game/tools/mb14b.test.ts`（6 例）、`tools/gate/mb14b_probe.py`（15 条）、
`docs/事件弹窗普查MB14′-2026-12-08.md`、证据 `game/data/evidence/mb14b-2026-12-08/**`。

## ③ 两档的可点元素数 · 有没有关闭叉

| 档 | 改前（document 口径） | 改后（弹窗口径） | 打开事件 | 关闭叉 |
| --- | --- | --- | --- | --- |
| 375×667 | 24 枚（其中 21 枚是 HUD） | **71 枚**（32 事件合计，单事件 2–3） | 32/32 | **0**（没有） |
| 320×640 | 23 枚（其中 20 枚是 HUD） | **71 枚**（同上） | 32/32 | **0**（没有） |

「没有关闭叉」的证据：`.eventmodal .eventbox` 内 `closeX = 0`（选择器含 `.mclose`、`[aria-label*="关闭"]`
等五种），`hud.ts` 的事件弹窗模板里确实没有 `.mclose`，报告字段 `noCloseNote` 写明
「只能选一项结算」。

## ④ 探针条数与关键读数（`tools/gate/mb14b_probe.py` → **15/15 true**）

- A 源码 5：`a_event_scope` / `a_choices_selector` / `a_scroll_reset` / `a_two_numbers` / `a_events_from_source`（32 条 id、死 id 0）
- B 结构 1：`b_mb14b_tests` → **6 passed**
- C 运行时 5：`c_events_375`（71 枚 · 0 不达标）· `c_events_320`（71 枚 · 0 不达标）· `c_events_stable`（**71 / 71**）· `c_events_at_bottom`（三跑全 True、`overflowMax` 全 0）· `c_no_close_x`（`closeX` 全 0 + 结论句 + 模板无 `.mclose`）
- D 判别力 2：见 ⑥
- E `e_econ_untouched`：`game/src/**` 与事件表 **0 个改动文件**
- F `f_no_pageerror`：三跑页面错 **0** 条

## ⑤ vitest 用例数

- `tools/mb14b.test.ts` **6 passed**（新增）
- 四个旧测一起跑：`mb14b + mb13b + mb12b + mb11` → **4 文件 25 passed**
- `npx tsc --noEmit` = **0**

## ⑥ 两条判别力的实测差值

| 判别力 | 注入 | 改前读数 | 改后读数 |
| --- | --- | --- | --- |
| `d_scope_breaks` 范围放开 | `--event-scope none`（回到 document 口径） | total **71** · 单事件 **3** | total **807** · 单事件 **26** |
| `d_floor_injected` 选项按扁 | `--inject ".eventchoices .evtbtn{min-height:0!important;height:14px!important}"` | 不达标 **0** 枚 | 不达标 **3** 枚（320 档三个选项按钮全红） |

## ⑦ 新缺口

| 号 | 一句话 |
| --- | --- |
| P843 | 事件弹窗没有关闭叉（实测 0），点开必须选一项 —— 要不要给只读出口是产品决定 |
| P844 | `.eventbox` 无 `max-height`/`overflow`、`.modal` 也不滚 ⇒ 正文变长就无处可滚（本批 32 事件 overflow 全 0，未触发） |
| P845 | `--event-scope` 后门没有防呆，误用会退回旧口径 |
| P846 | 单档 events 屏 53 秒（32 事件 × 1.6s），全量四档光这一屏 3.5 分钟 |
| P847 | `docWide` 是逐事件快照取 max，HUD 显隐会让它漂 |
| P848 | 选项按钮内部 `<b>`/`<span>` 将来若加 `data-act` 会被自动算成额外可点元素 |

## ⑧ commit

- `COMMIT_PLACEHOLDER`（分支 `batch/gate-preflight`，**未 push**）

## ⑨ 我踩的坑

1. **`playwright.sync_api` 的 `evaluate` 只传一个参数**：`EVENT_META` 需要两个值（范围选择器 + 关闭控件选择器），
   第一版写成 `(sel, closeSel) => …` 再传列表，等于把整个数组当成 `sel`；改成 `([sel, closeSel]) => …` 才对。
2. **`total` 与 `docWide` 不能直接比大小**：`total` 是 32 个事件的**合计**（71），`docWide` 是**单次快照**（27），
   第一版 `scopeShrank = 0 < total < docWide` 永远 False；真正的判据是「单个事件最大枚数 < 文档全量」——
   改成 `maxPerEvent` 之后 3 < 27 才说得对。
3. **注释里的字也会被断言扫到**：`bamboo_shortage` 留在注释里当病史，`expect(code).not.toContain(...)`
   直接红；测试里加 `codeOnly()` 只剥整行 `#` 注释，病史留得住、断言也过得去。
4. **`global OUT` 的位置**：`main()` 里先 `ap.add_argument(default=OUT)` 读了全局、后面再 `global OUT`，
   Python 直接 `SyntaxError: name 'OUT' is used prior to global declaration`；`global URL, OUT` 必须放函数第一行。
