# 副窗2 任务书 · 批 MB30′ · 丢条记日期 + 老档迁移（P1015 / P1016）

> 你是**开发副窗2（W2）**。工作树 `.agents\worktrees\fork52`，分支 `batch/mb30-archivemig`，dev 端口 **4249**。
> 本批编制：主窗 1 + 副窗 3（W1 fork51 + **你** + W3 fork53），备用树 fork54/fork55 不绑。
> **本窗只做这两条**（同族：存档结构与迁移），别的缺口写进回报，不自己动手。

## 一、开工三读（读完再动手，读完回报三行）

1. `AGENTS.md` —— 重点：第三节「数值纪律」、第六节「这台机器的坑」
2. `docs/00. 顶层…`（8 KB 索引）+ `docs/71. 档案：未解缺口与归属.md`
3. `.junshi/ledger.md` 最后三行；另外**必读** `docs/账本丢了多少MB28′-2026-12-12.md`（上一批谁做的 P1005、读数什么样）

## 二、缺口原文与判据（ACCEPTANCE §五，逐字）

- **P1015** 只记「丢了几条」，不记「哪天丢的」｜**判据**：段尾能说日期｜备注「要动存档结构」
- **P1016** 老存档读回来永远说「没丢过」｜**判据**：老档也能显示丢条｜备注「需要版本迁移，单独立项」

这两条都是**存档结构**问题：一条要把「丢了几条」升级成「哪天丢的」，另一条要让**老档**在迁移后仍能给出诚实说法。判据要能自己跑一遍旧实现（反事实验证）。

## 三、现场锚点（开工前先核）

- `game/src/sim/events.ts`：`export const EVENT_LOG_LIMIT = 20;` 在 `:41`；裁断三处已统一走 `trimEventLog(state, log)`（批 MB28′ 副窗2 做的）；`eventLogDropped(state)` 是公开出口。
- `game/src/sim/state.ts`：`EventRuntime` 有可选 `logDropped?: number`（主窗批 MB28′ 补的类型，「老档按 0 算」）。
- `game/src/sim/save.ts`：**清洗块在 `parsed.events.queue = eventQueueOf(...)` 之后**（`const dropped = Math.max(0, Math.floor(Number(parsed.events.logDropped) || 0)); if (dropped > 0) … else delete parsed.events.logDropped;`）——**0 时不留键**，否则老测试「事件进度随存档往返」的深等断言会红（主窗踩过）。
- `game/src/ui/panels/ledger.ts`：段尾 `droppedLine` 现在印 `<div class="sechint" data-evlog-dropped>更早的 N 条没记</div>`；`LEDGER_LOG_LIMIT = 20`、`LEDGER_COLLAPSED = 5`。
- `game/src/ui/panels.ts` 账本缓存键末尾已有 `|${s.events?.logDropped ?? 0}` —— **你加了字段就必须同步这里**（缓存键漏字段是这个项目踩过 13 次的坑）。

## 四、怎么做（建议路径，可调整但要写理由）

1. **P1015**：把「丢了 N 条」升级成「丢了 N 条（首次 第 X 天 · 最近 第 Y 天）」。落法建议：`EventRuntime` 增 `logDroppedFirstDay?: number` / `logDroppedLastDay?: number`（或一个 `{n, first, last}`，你自己定，但**要能解释为什么**），`trimEventLog` 里维护，`save.ts` 白名单同步、脏值清洗（负数/非数/大于当前日 ⇒ 丢弃该字段而不是写脏）。文案仍走 `dayParts()`/`dayIndex()`，**不许自己再写一套日期反算**（P985 的口径）。
2. **P1016**：给存档加**版本号**（若已有 `version` 就沿用，没有就加最小字段 `saveVersion`），老档（无该字段）读回时：① 不假装「没丢过」，② 若 `log.length === EVENT_LOG_LIMIT` 且无从判断 ⇒ 显示「这份存档更早，丢了多少条没记」，③ 迁移只做加法，**不许改写老档已有字段的值**。判据：拿一份**真老档**（本仓 `game/data/evidence/` 里若有旧存档样本就用它；没有就用测试夹具，并在回报里说明夹具怎么造）读回来，界面给的是上面 ② 的说法，而不是「没丢过」。
3. 两件都要有单测；`mb30b_probe.py` 要能真界面读段尾文案，并含**反事实**：注回旧实现（只印条数 / 老档不吭声）⇒ 红。

## 五、文件所有权（**只许改这些**，越界探针会红）

- `game/src/sim/events.ts`、`game/src/sim/events.test.ts`
- `game/src/sim/save.ts`、`game/src/sim/save.test.ts`、`game/src/sim/state.ts`（本批已划给你）
- 新建：`game/tools/mb30b.test.ts`、`tools/gate/mb30b_probe.py`
- 证据：`game/data/evidence/mb30-2026-12-12/`（文件名带 `w2-` 前缀）
- **不许动**：`game/src/ui/**`（含 `panels/ledger.ts` —— 文案改动请**回报给主窗**，由主窗决定由谁落）、`game/src/data/**`、`game/src/main.ts`、`docs/ACCEPTANCE.md`、`.junshi/ledger.md`

## 六、硬约束

1. **本任务在当前会话内完成**；需要并行时回报请求，由主窗统一开窗，**不得自行 `session_create`**。
2. 不 commit / push / build / `eye_gate` / `ai_gate` / `playthrough_gate` / `framediff_probe` / 部署 / 替身。改动留工作树，主窗代提交。
3. **四种子逐位不变**是硬判据：121 817 / 157 120 / 152 490 / 119 529（现金 627 154 / 532 921 / 502 530 / 514 468）。你只动存档与记账，动了经济就是错。
4. dev 只用 4249；4346 只读。
5. 老档兼容是**只加不改**：清洗只做减法（丢掉脏值），不许改已有字段语义。

## 七、必跑命令

```powershell
cd .agents\worktrees\fork52\game
npx tsc --noEmit
npx vitest run src/sim/events.test.ts src/sim/save.test.ts tools/mb30b.test.ts --no-file-parallelism
npx vite --port 4249 --strictPort --host 127.0.0.1
cd ..; python -X utf8 tools\gate\mb30b_probe.py --url http://localhost:4249/
```

## 八、坑表（都真踩过）

- **清洗块 0 值必须 `delete`**，否则老测试深等断言红（主窗批 MB28′ 实测红 1 例）。
- 面板按页签缓存 HTML ⇒ 改完状态要切走再切回才重画；探针读数前先切页签（`mb28b_probe` 里已有范式）。
- `npx vite preview` 只听 IPv6；dev 才用 `--host 127.0.0.1`。
- 探针读 JSON 落盘时注意 UTF-8（`ensure_ascii=False`），否则中文乱码。

## 九、收工回报（九格，缺格算没做完）+ 新缺口号段

1. 这批做了什么（P1015/P1016 逐条）
2. 一句话是什么
3. 数字怎么动的（条数/日期读数、老档迁移前后）
4. 探针多少（`mb30b_probe` N/N 全 true + 反事实读数）
5. 还剩什么 + 下一步建议
6. 改了哪些文件（`git status --porcelain` 逐条）
7. `tsc` / 单测读数
8. 老档夹具怎么造的（说清真伪，别让主窗猜）
9. 机检两行：`session_discipline_probe.mjs --days 0` 与 `plugin_doctor.mjs` 的数字

**新缺口号段：P1024 – P1026**。
