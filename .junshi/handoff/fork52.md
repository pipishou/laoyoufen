# 任务书 · 副窗2（W2）· 批 MB25′ · P969 / P970 / P971（打烊单把账说全）

## 一、你的工作树（旧树已回收勿引用）

```
D:\项目\REA\REA\重构\老友粉店\.agents\worktrees\fork52
分支：batch/mb25-daybook   起点：047420f（main 当期）
端口：4249（自己起 `npx vite preview --port 4249 --strictPort`；**不要碰 4346**）
```

开工先跑只读自检，回报三行：`pwd; git worktree list; git status -sb; git log --oneline -3`

## 二、这批要解的三个缺口（`docs/ACCEPTANCE.md` §五 原文）

| 编号 | 是什么 | 判据 | 原话「为什么现在不做」 |
| --- | --- | --- | --- |
| **P969** | 到期那句只报数，不说是谁（现在写「有 N 件约好的事已经到期，还没来。」） | 句子能点名 1–2 条 | 要先把 `fireQueuedEvent` 的 pending 语义与文案对齐 |
| **P970** | 绝对日期只到「M 月 D 日」，不带年份 | 跨年条目显示年份 | 一行放不下三种日期，先定版面 |
| **P971** | `.daybody` 的 `overflow` 在非 flex 的 `.daybox` 里不生效，更长会被裁 | 长正文可滚且不被裁 | 要动 `hud.css`（上一批本窗禁碰） |

**P971 这一批开禁区了**：`game/src/ui/hud.css` 的 `.daybox` / `.daybody` 段（:1860–1930 与 :3247–3260）归你，**只许这两段**，其他行一行都不许动。

## 三、现状锚点

| 位置 | 内容 |
| --- | --- |
| `game/src/ui/dayNote.ts:242-254` | `DayBookEntry { day; who; fired? }` |
| `dayNote.ts:267` | `bookHintOf(state)`：从 `state.events.queue` 造读数（`EVENTS_BY_ID.get(q.id)?.title ?? q.note ?? "有人要来"`） |
| `dayNote.ts:338` | `bookClause(rep, book)`：`today = dayIndex(rep.month, rep.day)`，`upcoming` 只留 `day >= today+1`，`overdue = entries.filter(b => b.day <= today && !b.fired).length` —— **P969 就在这里（只数不点名）** |
| `dayNote.ts:363` | `more` 兜底「还有 N 条」 |
| `dayNote.ts:379-383` | `dateWords(absDay)`：`月 = floor(day/30)%12+1`、`日 = day%30+1`，**不写年份** —— **P970 在这里** |
| `game/src/ui/hud.css:1862` | `.daybox`（`display:block`，不是 flex —— P971 的病根） |
| `hud.css:1908-1926` | `.daybody { overflow: auto }`（在非 flex 父里高度撑不开，所以裁） |
| `hud.css:3247` | `#hud .daybody` 追加段 |

## 四、怎么做（建议路线）

1. **P969 点名**：`overdue` 从「条数」改成「条目」——句子改成「有 2 件约好的事已经到期，还没来：台风过境、老同学又来了。」；只点名前 2 条，多的写「等 3 件」。判据：单测里造 3 条过期 ⇒ 名字出现 2 个 + 「等 1 件」；造 1 条 ⇒ 没有「等」。
   - 注意 `fired` 语义：`pending` 指着的条目不算过期（`bookHintOf:274-277` 已处理），别重复过滤。
2. **P970 年份**：`dateWords` 只在**跨年**时写年份 —— 用 `state` 的年（`floor(absDay / 360)`）与今天那年比，不同才写「X 年 M 月 D 日」（`X = 年 + 1`）。判据：跨年单测（12 月 30 日 + 5 天 ⇒ 「1 年 1 月 5 日」或你定的口径）+ 同年条目**逐字不变**（老测试不许改）。
3. **P971 可滚**：`.daybox` 改 `display:flex; flex-direction:column`（或给 `.daybody` 一个 `max-height` + `flex:1 1 auto; min-height:0`），保证长正文（造 20 条「约好的账」）能滚到底、头（标题）与脚（按钮）仍在。判据：真界面量 `daybody.scrollHeight > clientHeight` 时 `scrollTop` 能到 `scrollHeight - clientHeight`，且关闭/回复按钮 `elementFromPoint` 命中自身。

## 五、文件所有权（越界即失败）

**只许改**
- `game/src/ui/dayNote.ts`
- `game/src/ui/dayNote.test.ts`（老测试：只许**加**，不许改已有断言的期望值；若必须改形状，先回报）
- `game/src/ui/hud.css` —— **只许** `.daybox` / `.daybody` 段（约 :1860–1930、:3247–3260）
- 新建 `game/tools/mb25c.test.ts`
- 新建 `tools/gate/mb25c_probe.py`
- 新建 `docs/打烊单把账说全MB25′-2026-12-11.md`
- 新建证据目录 `game/data/evidence/mb25c-2026-12-11/`

**禁碰**：`game/src/sim/**`、`game/src/main.ts`、`game/src/ui/hud.ts`、`game/src/ui/panels*`、`game/src/ui/guide*`、`docs/ACCEPTANCE.md`、`.junshi/ledger.md`。

## 六、硬约束

1. **不 commit、不 push、不 build、不跑** `eye_gate` / `ai_gate` / `playthrough_gate` / `framediff_probe` / `deploy` / `probe:standin`。
2. 端口 **4249**，跑完自己关；**不许杀 4346**。
3. 探针必须连真界面 + 带判别力（把旧句子 / 旧 `.daybox` 注回去 ⇒ 红）。
4. 文案纪律：**数字只来自模拟**，句子骨架可以写死，人数/条数一律从 `state` 算。
5. 不改 `state` 形状、不新增存档字段；经济面零改动（四种子必须逐位不变，主窗验）。
6. 交付附两个探针读数：`node D:/项目/skill/_eval/session_discipline_probe.mjs --days 0` 与 `node D:/项目/skill/_eval/plugin_doctor.mjs`。

## 七、必跑命令

```powershell
cd D:\项目\REA\REA\重构\老友粉店\.agents\worktrees\fork52\game
npx tsc --noEmit
npx vitest run --no-file-parallelism tools/mb25c.test.ts src/ui/dayNote.test.ts
Start-Process npx.cmd -ArgumentList 'vite','preview','--port','4249','--strictPort'
cd ..
$env:PYTHONPATH='tools\gate'; python -X utf8 tools/gate/mb25c_probe.py --url http://localhost:4249/
```

## 八、坑

- 打烊单只在 `state.dayReport` 非空时出现；探针要造 `dayReport` 或真跑到打烊（**造假态要在文档里写明是造的**，上一批 P919 记过这件事）。
- 选择器是 `[data-day-note]`（带连字符），不是 `[data-daynote]`。
- preview 只听 IPv6 ⇒ `http://localhost:PORT/`。
- `python -X utf8 -c "…中文…"` 必坏 ⇒ 落 `game/.tmp_*.py`。
- `Set-Content -Encoding utf8` 会加 BOM ⇒ 用 `edit`/`write`。
- `.daybody` 在 `#hud` 里有第二段样式（`hud.css:3247`），改一段不生效先看另一段。
- 老测试里有逐字比对（`约好的账：后天 · …` 之类）——**加年份/点名会撞**，撞了就改成带正则的版本，并在文档写清「为什么是加，不是改」。

## 九、九格交付

1. 改了哪些文件 + 字节数（前后）
2. 单测：`dayNote.test.ts` 加了几个 + `mb25c.test.ts` 几个 + 全过
3. 探针 `tools/gate/mb25c_probe.py` 全 true，条数 + 判别力条数
4. 证据清单（至少：点名句、跨年句、长正文滚到底 各一张）
5. 文档 `docs/打烊单把账说全MB25′-2026-12-11.md`（开罗取证 / 病根 / 逐字改动 / 判据表 / 探针清单 / 新缺口 / 复现命令）
6. 读数表：句子前后对照（三例：1 条过期 / 3 条过期 / 跨年）
7. 判据表：每条缺口 → `probe 项名 = true`
8. **新缺口号段：P980–P982**
9. 复现命令

## 十、验收口径

- `tsc` 0、单测全过、探针全 true 且至少一条判别力
- 375×667 与 667×375 上：长正文可滚到底、标题与按钮仍在、`elementFromPoint` 命中自身
- 老句子（同年、1 条过期）**逐字不变** —— 变的只有「跨年」和「多条目点名」
- 四种子逐位不变（主窗验）
