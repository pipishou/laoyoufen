# 任务书 · fork49 · 批 MB23′ 副窗2 —— P933（「约好的账」只在弹窗里，关掉就没了）

## 0. 开工三读
1. `AGENTS.md`（五门、数值纪律、坑表）
2. `docs/ACCEPTANCE.md` **§五**，找 `| **P933** |`
3. `.junshi/ledger.md` 末三行（批 MB22′ 行 216）

## 1. 这一条原文
> `| **P933** | 「几天后会有人来」只在弹窗里，**关掉就看不到约好的账** | 打烊单或次日晨有一行 | 批 MB22′ 只补了触发与队列，没补「记账面」；`ui/dayNote.ts` 归副窗 |

**玩家的真实处境**：事件里选了「三天后带人来」这类选项，弹窗一关，三天里**没有任何地方能看到"我约了谁、哪天来"**。到期那天人来了，玩家已经忘了这是自己约的 —— 这是「留了后续」这条机制最贵的一处断点。

## 2. 现状（主窗实测）
- 队列：`state.events.queue` 是 `{ day: number; id: string; note?: string }[]`，`EVENT_QUEUE_LIMIT = 12`（`game/src/sim/events.ts:49`）。
- 入队：`resolveEvent` 末尾按 `def.followUp` 推入（同文件 `:306-309`）；到期弹出 `fireQueuedEvent`（`:123`，出队 `:131`）。
- 打烊单文案：`game/src/ui/dayNote.ts` 导出 `marketHintOf` `:39` / `expandHintOf` `:102` / `waitHintOf` `:187` / `dayNoteOf` `:289`。**这些函数都是纯函数（吃 state、返回文案对象），适合加第 5 个 hint。**
- 打烊单渲染在 `game/src/ui/hud.ts`（`data-dayreport` 一带，别改逻辑，只许**读**它来确认落地位置）。
- `game/src/sim/events.ts` 里 10 条带 `followUp` 的事件是现成的样本（grep `followUp:` 就有 id 与文案）。

## 3. 做完的标志（**8 条，逐条给读数**）
1. 打烊单上出现一行「约好的账」，内容含**日期**（第 N 天 / 「后天」这种相对说法必须能换算成绝对天数）与**谁要来**（事件标题或 `note`）。
2. 队列里有 2 条以上时，**这一行最多列 3 条**，多出来的写「还有 N 条」。
3. 队列空时**这一行不出现**（不许留一个空壳行）。
4. 当天日落（打烊单弹出）时，`queue` 里 `day` 已过期的条目**不列**（过期 = 已经被 `fireQueuedEvent` 在处理或已处理），只列 `day >= 今天 + 1` 的。
5. 文案走已有的「老友味」口径（像人说的话，不出现「队列 / 事件 / 系统」这类词）。**文案不许出现别的作品名**（`copy_gate` 会扫）。
6. `game/src/ui/dayNote.test.ts` 里新增 **≥ 4 例**：有约好时出这行 / 空队列不出 / 超过 3 条写「还有 N 条」/ 过期条目不列。
7. `npx tsc --noEmit` = 0；`npx vitest run --no-file-parallelism src/ui/dayNote.test.ts` 全过。
8. `tools/gate/mb23c_probe.py` 全 true（≥ 8 条：A 源码 2 · B 真跑测试 1 · C 运行时 3（在真页面上往 `state.events.queue` 塞两条、`refresh()`，看打烊单那行文字）· D 判别力 1（把新增 hint 注回空串 ⇒ 那行消失）· E 经济未动 1）。

## 4. 文件所有权（**只许动这些**）
- 许改：`game/src/ui/dayNote.ts`、`game/src/ui/dayNote.test.ts`
- 许新建：`game/tools/mb23c.test.ts`、`tools/gate/mb23c_probe.py`、`docs/约好的账上打烊单P933-2026-12-10.md`、`game/data/evidence/mb23c-2026-12-10/**`、`.junshi/handoff/fork49-DELIVER.md`
- **禁碰**：`game/src/ui/hud.ts`、`game/src/ui/hud.css`、`game/src/ui/hud.responsive.css`、`game/src/ui/phoneDock.ts`、`game/src/sim/**`（**队列数据结构一行都不许改**）、`game/src/main.ts`、`docs/ACCEPTANCE.md`、`.junshi/ledger.md`、`deploy/**`、`game/dist/**`
- 打烊单若确实拿不到 state（只拿到 hint 对象），**先回信主窗**，别自己改 `hud.ts`。

## 5. 硬约束
- **不改经济、不改队列语义、不新增存档字段**。四种子**必须逐位不变**（121 817 / 157 120 / 152 490 / 119 529；现金 627 154 / 532 921 / 502 530 / 514 468）—— 你只加显示。
- **不跑** `build` / `eye_gate` / `ai_gate` / `playthrough_gate` / `framediff_probe` / `probe:standin` / `deploy`。只跑 `tsc` + 你自己的测试 + 你的探针。
- dev 端口 **4249**（`npx vite --port 4249 --strictPort`，在 `game/` 下）。**不 push**。新缺口从 **P953** 起。

## 6. 必跑命令
```powershell
cd D:\项目\REA\REA\重构\老友粉店\.agents\worktrees\fork49\game
npx tsc --noEmit
npx vitest run --no-file-parallelism src/ui/dayNote.test.ts tools/mb23c.test.ts
npx vite --port 4249 --strictPort          # 另开窗口
cd D:\项目\REA\REA\重构\老友粉店
python -X utf8 tools\gate\mb23c_probe.py --url http://localhost:4249/
```

## 7. 五条坑
1. `python -X utf8 -c "…中文…"` 在 pwsh 里会被吞 ⇒ 落 `game/.tmp_*.py`。
2. 打烊单是 `.modal.dayreport`，用 `[data-dayreport]` 或 `document.querySelector('.dayreport')` 找；**它默认 hidden，先 `state.phase` 推到打烊或用 `window.__laoyou.refresh()` 配合**（参考 `tools/gate/mb15b_probe.py` 的 `open_page`）。
3. 塞队列**不要**直接 `push` 到 `state.events.queue` 后不 refresh —— 面板有缓存键，改完要 `window.__laoyou.refresh()`。
4. 文案里不要写「第 12 天」这种冷数字，也**不要**写死「三天后」—— 一切都从 `day − state.day` 算。
5. `vitest run` 必须 `--no-file-parallelism`。

## 8. 交付（九格）
1. 一句话结论
2. 打烊单那行的真实文案样本（≥ 3 条不同队列）
3. 改了什么（文件:行 + 改前改后）
4. 判别力读数
5. 测试与探针条数
6. 没做什么 / 做不了什么
7. 新发现（P953+）
8. commit hash（只提交自己的文件）
9. 一句话给老板的说法

## 9. 为什么值一窗
「留了后续」是批 MB21′ 花了一整窗做出来的机制；**做出来了但看不见，等于没做**。这一条把机制接回玩家的记账面。
