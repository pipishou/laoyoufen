# 任务书 · 副窗2（fork52 / `batch/mb26-daynote`）· 批 MB26′ · 打烊单四件

> 树：`.agents\worktrees\fork52` · 分支 `batch/mb26-daynote` · 起点 `03cf094`（= main HEAD）
> 端口：**4249**（`npx vite preview --port 4249 --strictPort`，只听 IPv6，URL 写 `http://localhost:4249/`）
> 回信：`cs_dM0g00RHUY`；**不 commit、不 push、不 build、不跑 eye/ai/playthrough/framediff/deploy/替身**
> 你负责的四条：**P980 / P981 / P982 / P985** · 新缺口号段从 **P991** 起

## 一、三读（先做，再动手）

1. 仓库根 `AGENTS.md`（五门、数值纪律、坑表，尤其「面板缓存键」那条）
2. `docs/ACCEPTANCE.md` §五 的 P980/P981/P982/P985 四行
3. `.junshi/ledger.md` 末两条（行 219 / 行 220）
4. **必读** `docs/打烊单把账说全MB25′-2026-12-11.md`（上一批你自己那份：点名 / 年份 / 可滚）

## 二、四条缺口的原文与判据

| 编号 | 原文 | 判据（做完算过） |
| --- | --- | --- |
| **P980** | 打烊单点名的「谁」是 id 直出，没翻译成人味称呼 | 界面上**不出现** `npc_*` / `fu_*` / 任何下划线 id；显示「隔壁陈姨」这类称呼。要有一张称呼表（数据层）+ 兜底规则（查不到就说「一位熟客」，不许把 id 抛给玩家） |
| **P981** | 打烊单条数超过 12 时只给「还剩 N 条」，没有展开 | 点得开全量（12 条以上也能看全）；收起态仍是「最近 N 条 + 还剩几条」；展开/收起的动作要有 `data-act`，且**点得动**（真界面量 `elementFromPoint`） |
| **P982** | `.daybox` 可滚后没有滚动提示 | 有可见的滚动暗示（渐隐遮罩 / 小箭头 / 「还有」提示任选，但必须**看得见**且**不挡文字**）；真界面截图为证 |
| **P985** | `dayNote.ts` 里还有一套局部日期反算，可换成 `dayParts` | 全文只剩**一处**日期反算（`dayParts` 那一处）；`dayNote.ts` 的局部实现删掉后，打烊单输出**逐字不变**（老测试必须原样绿） |

## 三、现场锚点（`03cf094` 实测）

- `game/src/ui/dayNote.ts`：`import { DAYS_PER_MONTH, MONTHS_PER_YEAR, dayIndex } from "../sim/calendar"` 在 `:19`；`DayBookEntry{day,who,fired?}` 在 `:242-250`；`bookHintOf` 在 `:267`（`who: EVENTS_BY_ID.get(q.id)?.title ?? q.note ?? "有人要来"`，在 `:272`）；`bookClause` 在 `:338`（`today = dayIndex(rep.month, rep.day)` 在 `:341`；`.slice(0, EVENT_QUEUE_LIMIT)` 在 `:369`；`${dayWords(...)}（${dateWords(...)}）· ${b.who}` 在 `:370`）；`overdueWords` 在 `:388`（`OVERDUE_NAMES` 上限）；**局部反算**在 `:399-410`（注释里自己写了「为什么不调现成的」——那一套可以删）。
- `game/src/sim/calendar.ts` 已有 `dayParts(absDay): CalendarDay{index,year,month,day}`（上一批副窗3 加的）。
- `game/src/ui/hud.css`：`.daybox` 在 `:1862` 附近、`.daybody` 在 `:1908` 附近、`#hud .daybody` 在 `:3247` 附近（上一批改成可滚）。
- 打烊单的渲染与点击：`game/src/ui/hud.ts` 里 `[data-day-note]` 那一段（自选器是 `data-day-note`，**不是** `data-daynote`）。
- 上一批探针：`tools/gate/mb25c_probe.py`（20 条）；你新写 `tools/gate/mb26c_probe.py`、`game/tools/mb26c.test.ts`。

## 四、怎么做（建议顺序）

1. **P985 先做**（纯重构、可验证）：把 `dayNote.ts:399-410` 的局部反算换成 `dayParts`，跑老测试必须**原样全绿**（输出逐字不变）。若输出会变，说明两套算法不等价 —— 那就先写测试证明差在哪，再决定改谁（**不许为了绿而改期望值**）。
2. **P980**：新建 `game/src/data/people.ts`（称呼表 + `personName(id): string` + 兜底「一位熟客」），`bookHintOf` 与 `overdueWords` 都走它；再全量 grep 一次「界面上还有没有 id 直出」（`npc_`、`fu_`、`_` 连接的小写串）并逐个修。
3. **P981**：`dayNote.ts` 加模块级展开态 + `dayNoteMoreShown()` / `toggleDayNoteMore()`；`hud.ts` 打烊单段加一枚 `data-act="daynotemore"` 的按钮并挂点击代理（**只动这一段**）；展开态要进 HUD 的重画判据（否则点了不重画 —— 缓存键已经踩过 21 次）。
4. **P982**：`.daybox`/`.daybody` 加滚动暗示（CSS 渐变 + 一个「还有」小字，或 `scroll` 事件切 class 都行），截图为证；`568×320` 这类窄屏也要看一眼。

## 五、文件所有权（越界 = 主窗会打回）

- **只许改**：`game/src/ui/dayNote.ts`、`game/src/ui/dayNote.test.ts`、新建 `game/src/data/people.ts` + `game/src/data/people.test.ts`、`game/src/ui/hud.css`（只 `.daybox` / `.daybody` / `#hud .daybody` 三段）、`game/src/ui/hud.ts`（**只打烊单渲染段与它的点击代理**，别的段一行都不许动）、`game/tools/mb26c.test.ts`、`tools/gate/mb26c_probe.py`、`docs/打烊单四件MB26′-2026-12-11.md`、`game/data/evidence/mb26c-2026-12-11/**`
- **禁改**：`game/src/sim/**`（尤其 `calendar.ts`，那是别的窗的地盘）、`game/src/ui/guide.*`、`game/src/ui/panels/**`、`game/src/main.ts`、`game/src/ui/type-scale.css`
- 若 P981 真的必须动 `main.ts` / `panels/dispatch.ts`，**先回信**说明「哪个动作、哪一行」，由主窗决定谁改。
- 新缺口号段 **P991–P994**

## 六、硬约束

1. 本次任务在当前会话内完成；需要并行时回报请求，由主窗统一开窗，不得自行 `session_create`。
2. 不 commit、不 push；改完贴 `git status --porcelain`。
3. 不跑 `build` / `eye_gate` / `ai_gate` / `playthrough_gate` / `framediff_probe` / `deploy` / `probe:standin`。
4. 五门里你只跑：`npx tsc --noEmit`、`npx vitest run --no-file-parallelism`（**至少** `src/ui/dayNote.test.ts` + `tools/mb26c.test.ts` + `src/data/people.test.ts`）、你的探针 + `mb25c_probe` 复跑。
5. 数值纪律：只碰界面与文案 ⇒ **四种子必须逐位不变**（121 817 / 157 120 / 152 490 / 119 529）。

## 七、必跑命令

```powershell
cd D:\项目\REA\REA\重构\老友粉店\.agents\worktrees\fork52\game
npx tsc --noEmit
npx vitest run --no-file-parallelism src/ui/dayNote.test.ts tools/mb26c.test.ts src/data/people.test.ts
Start-Process npx.cmd -ArgumentList 'vite','preview','--port','4249','--strictPort' -WindowStyle Hidden -PassThru
cd ..; $env:PYTHONPATH='tools\gate'
python -X utf8 tools\gate\mb26c_probe.py --url http://localhost:4249/
python -X utf8 tools\gate\mb25c_probe.py --url http://localhost:4249/   # 老探针必须仍全 true
```

## 八、坑表

- `python -X utf8 -c "…"` 必坏 ⇒ 落 `game/.tmp_*.py`（收尾自己删）。`Set-Content -Encoding utf8` 会加 BOM ⇒ 用 `write`/`edit`。
- 触屏档量尺：`has_touch=True, is_mobile=True, device_scale_factor=1`；进店流程抄 `tools/gate/mb15b_probe.py` 的 `ENTER`。
- 打烊单选择器是 **`[data-day-note]`**；打烊单只在 `state.dayReport` 非空时出现。
- 事件队列上限 `EVENT_QUEUE_LIMIT = 12`（`game/src/sim/events.ts`），别改它，改显示。
- 老测试里可能钉了 id 直出的字符串（例如 `npc_chen`）—— 那不是「期望值」，要按 P980 改成称呼，并在文档里写清改了哪几条。

## 九、九格交付（回信就按这九行报）

1. 这批做了什么（P980/P981/P982/P985 逐条）
2. 一句话是什么（给玩家听的话）
3. 数字怎么动的（打烊单整单高度 / 条数 / 按钮命中 / 五档截图）
4. 探针多少条、多少 true
5. 单测多少例、rc 多少
6. `npx tsc --noEmit` rc + `git status --porcelain` 全文
7. 还剩什么（P991–P994 逐条：判据 + 为什么现在不做）
8. 下一步建议
9. 需要主窗配合的事（尤其 P981 若必须动 `main.ts`）
