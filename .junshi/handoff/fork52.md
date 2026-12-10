# fork52 · 批 MB24′ 任务书（副窗2）：打烊单与「约好的账」三件 + 让位写到当天单上

## 零、开工三读（不做就动手 = 违规）

1. `D:\项目\REA\REA\重构\老友粉店\AGENTS.md`
2. `docs/ACCEPTANCE.md` 第五节里 **P953 / P954 / P955 / P960** 四行
3. `.junshi/ledger.md` **末三行**（行 217 是批 MB23′）

## 一、四条缺口的原文

| 编号 | 原文 | 判据 |
| --- | --- | --- |
| **P953** | 打烊单只列最近 3 条，第 4 条起只有「还有 N 条」（`EVENT_QUEUE_LIMIT = 12`） | 点「还有 N 条」能展开，或改成可滚动短列表 |
| **P954** | 只给相对天数，不给绝对日期，跨月要心算 | 条目同时带绝对日期，跨月换算有单测 |
| **P955** | 队列里 `day <= 今天` 但未处理的条目在单上完全不显示 | 这类条目有单独一句 |
| **P960** | 「让位」只落在账本页里，不翻账本仍不知道 | 让位当天的打烊单或账本页签上有一句 |

## 二、现状（批 MB23′ 交付的 `game/src/ui/dayNote.ts`，7 个 import / 约 380 行）

- 入口：`:14` `import { EVENT_QUEUE_LIMIT } from "../sim/events";`、`:20` `import type { DayWaitHint }`。
- 类型：`:171-181 DayWaitHint { book?: DayBookEntry[]; … }`、`:225-257 DayBookEntry`、`bookHintOf`。
- 文案：`:302-331 bookClause`（列最近 3 条 + 「还有 N 条」）、`:371` 接线。
- 现状读数（批 MB23′ 实测）：两条「约好的账：后天 · 夜市开档、5 天后 · 老同学又来了。」；五条只列三条 + 「还有 2 条」；过期（`day <= 今天`）不列；空队列整行消失。
- 生成方：`game/src/sim/events.ts` 的 `followUp` 队列（`EVENT_QUEUE_LIMIT = 12`），`fireQueuedEvent` 把到期的条目变成真事件。

**你要先读这三处再动手**：`game/src/sim/events.ts`（队列结构与 `fireQueuedEvent` 的 pending 语义）、`game/src/ui/dayNote.ts`（单子排版）、`game/tools/dayNote.test.ts`（既有口径，别改坏）。

## 三、四件怎么做（方向给了，细节自己复量）

### P953：展开或可滚
- 首选**可滚短列表**：把「约好的账」那一段包一层 `max-height` + `overflow-y:auto`（舞台像素，按 `--t-*` 换算），并保留「还有 N 条」作为**兜底**（滚动不等于全看得见）。
- 次选**点开**：需要交互与状态，会踩「面板缓存键」与「焦点」两坑 —— 若选它，把展开状态放在 `DayWaitHint` 而不是全局。
- 判据：12 条满队列时，**能读到第 4 条及以后**（滚动到底或点开后可见），且单子总高不超过舞台高的 45%。

### P954：绝对日期
- 用已有日历函数（先 `grep` `absDay` / `dayToDate` / `formatDay` 之类，别自己造一套）。
- 每条给「M 月 D 日 · 相对天数」或「后天（12 月 11 日）」——**一行放不下两种日期**，所以先量宽度：667×375 与 375×667 两档都不能折成三行。
- 判据：跨月/跨年用例（在今天 12 月 30 日、条目 +5 天）在单测里给出正确日期，且单上确实显示。

### P955：过期未处理要有单独一句
- 语义：队列里 `day <= 今天` 但**还没被 `fireQueuedEvent` 处理**的条目 —— 说明「该来的没来」，要给一句「有 N 件约好的事已经到期，还没来」并且**不列内容**（列内容会误导成还没发生）。
- 先读 `fireQueuedEvent`：确认「到期未处理」在状态里是可判的（pending 在时队列会停）。**判不了就写进诚实声明**，不许编一个状态字段。
- 判据：造一条 `day = 今天` 的队列项且让它不触发 ⇒ 单上出现那一句；不出现时也验证过（判别力）。

### P960：让位写到当天单上
- 批 MB23′ 已让「让位」进 `state.events.log`（`dismissEvent`）。打烊单只读 `state.events.log` 里**当天**的 `result` 含「让位」的那条，给一句「今天让掉了一件事（街上的人散了）」。
- 判据：同一天让位一次 ⇒ 单上有这一句；**次日**（换天）不再有；没让位时没有。三条都要在单测里。

## 四、文件所有权（只许动这些）

| 允许 | 说明 |
| --- | --- |
| `game/src/ui/dayNote.ts` | 主要改动 |
| `game/tools/dayNote.test.ts` | 加用例（既有断言不许删） |
| `game/tools/mb24c.test.ts` | 新建（钉住四条判据） |
| `tools/gate/mb24c_probe.py` | 新建（运行时：真打烊单截图 + 三条读数） |
| `docs/打烊单三补MB24′-2026-12-10.md` | 新建 |
| `game/data/evidence/mb24c-2026-12-10/` | 截图与 json |
| `.junshi/handoff/fork52-DELIVER.md` | 交付摘要 |

**禁碰**：`game/src/sim/**`（除只读）· `game/src/data/**` · `game/src/ui/panels/**` · `game/src/ui/panels.ts` · `game/src/ui/guide.ts` · `game/src/ui/guide.css` · `game/src/ui/type-scale.css` · `game/src/ui/hud.responsive.css` · `game/src/ui/phoneDock.ts` · `game/src/main.ts` · `docs/ACCEPTANCE.md` · `.junshi/ledger.md` · `deploy/**` · `tools/gate/mb24_probe.py`。

## 五、硬约束

1. **一行模拟/数值都不许改**；只改打烊单的显示。
2. 不许跑 build / eye / ai / playthrough / framediff / deploy / 替身。
3. 端口只用 **4247**；4346 是主窗 preview，不许杀（可只读访问）。
4. 不许 commit / push。
5. 新缺口编号从 **P969** 起（P966–P968 是副窗1，P963–P965 与 P973+ 归其他窗）。
6. `npx tsc --noEmit` 必须 0；`npx vitest run --no-file-parallelism tools/dayNote.test.ts tools/mb24c.test.ts` 全绿。

## 六、必跑命令

```powershell
cd D:\项目\REA\REA\重构\老友粉店\game
npx tsc --noEmit
npx vitest run --no-file-parallelism tools/dayNote.test.ts tools/mb24c.test.ts
cd ..
$env:PYTHONPATH='tools\gate'
python -X utf8 tools/gate/mb24c_probe.py --url http://localhost:4346/
```

## 七、这台机器的坑

1. `python -X utf8 -c "…中文…"` 必坏 ⇒ 落 `game/.tmp_*.py`。
2. 写文件用 `edit` / `write`（`Set-Content -Encoding utf8` 会加 BOM，TS 直接炸）。
3. 打烊单是**舞台坐标系**里的（吃 `transform: scale()`），字号用 `var(--t-*)`，别写死 px。
4. 打烊单的显示 key 在 `game/src/ui/panels.ts` 或 `hud.ts` 里 —— 你**不许改**那两个文件。若发现「状态变了单子不重画」，把它记成新缺口（P969 起），别自己改 key。
5. 中文文案里不要出现别的作品名（`copy_gate` 会扫）。
6. `vitest` 并行会假红 ⇒ 一律 `--no-file-parallelism`。
7. Windows 上 dev server 跑着时别用原子替换改 `game/` 里的文件（会 `EBUSY`）。

## 八、交付九格

1. 改前读数（三档：两条 / 五条 / 十二条队列在单上的高度与可见条目数）
2. 改后读数（同表）
3. 判别力：把列表改回「只列 3 条」⇒ 判据红；把日期改回相对 ⇒ 跨月用例红（给出红的条目）
4. 单测与探针条数
5. 改了哪些文件（字节数）
6. 新缺口 P969–P972
7. 诚实声明（到期未处理判不了的部分、版面取舍）
8. 一句话结论（P953/P954/P955/P960 各算不算解掉）
9. 截图路径

## 九、验收怎么算过

- 12 条队列能读到第 4 条以后；日期含绝对日且跨月单测过；过期一句有且判别力红；让位当天有、次日没有；
- `tsc 0` + 两份测试全绿 + `mb24c_probe` 全 true；
- 主窗合并后长跑门仍 9/9（单子变长但不得卡顿）。
