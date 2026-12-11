# 任务书 · 第四十七批 MB27′ · 副窗1（fork51 / `batch/mb27-words`）

> 你只干这两条：**P991（句中 id 不翻）+ P994（兜底说出线索）**。产品代码只在下面「文件所有权」列的范围里动。

## 一、开工三读（不做就动手 = 违规）

```
1. AGENTS.md
2. docs/ACCEPTANCE.md 的 §五（`:558–:569` 是 P987–P998，P991 在 `:562`、P994 在 `:565`）
3. .junshi/ledger.md 最后三行（末行 = 行 221）
```

开工自检三段式，回报三行：`pwd; git worktree list; git status -sb; git log --oneline -3`。你的工作树是 `.agents\worktrees\fork51`，分支 `batch/mb27-words`（起点 `70a5520`），旧树已回收勿引用。

## 二、缺口原文（ACCEPTANCE 抄录）

- **P991**：id 嵌在句子里不翻（`personWords` 只认「整串是 id」，note 写成 `npc_chen` 夹在句中仍会漏出下划线）｜判据：**打烊单任意输出里不出现 `_[a-z]` 形状的下划线 id**｜备注：要先定「句中 id」替换规则并清洗数据层，跨 `data/events*.ts`。
- **P994**：兜底「一位熟客」没有线索，玩家不知道是谁、什么事｜判据：**兜底时至少给出「哪天」或「什么事」之一**｜备注：要给队列条目补 `note`，在 `game/src/sim/events.ts`。

## 三、现状锚点（我已核过，别凭记忆）

- `game/src/data/people.ts:63 export function personWords(who: string | null | undefined): string` —— 现在只处理「整串就是 id」；`:23 export const PERSON_FALLBACK = "一位熟客";`；`:42 npc_chen: "隔壁陈姨"` 等 24 条派生。
- `game/src/ui/dayNote.ts:275 who: personWords(EVENTS_BY_ID.get(q.id)?.title ?? q.note ?? q.id)` —— 标题 → note → id 三级；`:441 const named = overdue.slice(0, OVERDUE_NAMES).map((b) => personWords(b.who)).join("、")`；`:419` 展开后逐条 `personWords(b.who)`。
- 队列形状：`state.events.queue` = `{ day, id, note? }[]`（绝对日）；`game/src/sim/events.ts` 里 `resolveEvent` 往队列 push followUp（含 `note`）。

## 四、怎么做（建议路径，能更简单就照你的来）

1. 先**取证**：写一个只读脚本扫 `game/data/events*.ts` 的 `note:` 与 `title:`，把含 `_[a-z]` 形状片段的条目列出来（这是判据的输入，也决定清洗面有多大）。
2. `personWords` 加层：**整串走表 → 否则按 token 替换**（`/[a-z0-9]+(?:_[a-z0-9]+)+/g` 命中的片段逐个查表，查不到才保留或降级），并保证幂等（`personWords(personWords(x)) === personWords(x)`）。
3. P994：兜底不是「一位熟客」，而是 `一位熟客（{哪天}）` 或 `一位熟客（{什么事}）` —— 优先「什么事」（`EVENTS_BY_ID.get(q.id)?.title`），没有就「哪天」（`dayWords`）。**不许为此新增存档字段**。
4. 数据层尽量只改「note 里写死 id」的那几条，改成自然说法（`npc_chen` → `陈姨`），别大改事件表。

## 五、文件所有权（越界 = 打回）

- 可改：`game/src/data/people.ts`、`game/src/data/events.ts`、`game/src/data/events-more.ts`、`game/src/ui/dayNote.ts`（只许 `personWords` 调用点与兜底句，**别动日期/展开/滚动那段**）、`game/src/ui/dayNote.test.ts`。
- 可建：`game/tools/mb27.test.ts`、`tools/gate/mb27_probe.py`、`docs/句中id与兜底线索MB27′-2026-12-12.md`、`game/data/evidence/mb27-2026-12-12/`。
- **禁改**：`game/src/ui/hud.css`、`game/src/ui/hud.ts`、`game/src/ui/panels/**`、`game/src/sim/calendar.ts`、`game/src/main.ts`、`.junshi/ledger.md`、`docs/ACCEPTANCE.md`。

## 六、硬约束

1. 端口 **4247**（`npx vite preview --port 4247 --strictPort`；preview 只听 IPv6，URL 写 `http://localhost:4247/`）。**不许**碰 4346，不许杀别人的 preview。
2. **不 commit、不 push、不 build、不跑 eye/ai/playthrough/framediff/替身**。落盘即回报。
3. 事件弹窗必须暂停时钟这条不许碰；免费无内购。
4. 判据先写、后动手：每条各写「探针哪项从 false 变 true」+ 判别力（把旧写法注回去要变红）。
5. 一批只做这两条，**别顺手修别的**（看到别的就记缺口）。

## 七、必跑命令

```
cd .agents/worktrees/fork51/game
npx tsc --noEmit
npx vitest run --no-file-parallelism src/ui/dayNote.test.ts tools/mb27.test.ts
cd ..\..
python -X utf8 tools/gate/mb27_probe.py --url http://localhost:4247/     # 全 true 才算过
```

## 八、坑（本仓库踩过的）

- `python -X utf8 -c "…中文…"` 在 PowerShell 必坏 ⇒ 落 `game/.tmp_*.py` 再跑。
- 改文件用 `edit`/`write` 工具；`Set-Content -Encoding utf8` 会加 BOM。
- 探针要连真界面：`sys.path.insert(0, "tools/gate")` + `import mb15b_probe as _M` + `pg.evaluate(_M.ENTER)` 才会到 `phase==='open'`。
- 你的探针若用 `--commit`，只认**你自己那次提交**（合并后工作树干净，读工作树会空过）。
- `personWords` 是纯函数，**别在里面读 state**（会被 dayNote 的模板串重复调用）。

## 九、九格交付（缺一格算没做完）

1. 一句判据（每条一行）｜2. 现状读数（改前扫到的 id 条数）｜3. 改了什么（逐文件逐段）｜4. 单测（文件名 + 例数）｜5. 探针（项数 + 全 true 输出）｜6. 真界面读数（任意一档截图 + 数字）｜7. 新缺口（**P999 起**，每条带「判据 / 为什么现在不做」）｜8. 复现命令｜9. 还剩什么 + 下一步建议

> 新缺口号段：**P999–P1002**。别用别人的号段（P1003+ 归副窗2，P1007+ 归副窗3）。
