# 任务书 · fork50 · 批 MB23′ 副窗3 —— P932（「让位」只写进日志，界面上看不到）

## 0. 开工三读
1. `AGENTS.md`（五门、数值纪律、坑表）
2. `docs/ACCEPTANCE.md` **§五**，找 `| **P932** |`
3. `.junshi/ledger.md` 末三行（批 MB22′ 行 216）

## 1. 这一条原文
> `| **P932** | 让位只写进事件日志，**界面上看不到** | 事件日志面板能读到「让位」 | 面板在 `ui/panels/**` |

**机制背景**：同一天既排了「后续事件」、又该轮到剧本那一幕时，队列优先、剧本幕被挤掉。批 MB21′ 在 `game/src/sim/events.ts:159` 加了 `logYield()`，把这件事写成 `state.events.log` 的一条：

```
{ day: today, title: "让位", result: `今天剧本幕《${actTitle}》让位给后续《${queuedTitle}》` }
```

**但主窗实测 `grep 'events\.log' game/src/ui/**` = 0 命中** —— 也就是说**现在没有任何界面读事件日志**。所以这条缺口的第一件事不是写 UI，是**先核实落点**。

## 2. 第一步必须先回答的三个问题（写进交付）
1. `state.events.log` 到底有没有界面在用？（把 `grep -rn "events.log" game/src` 的真实结果贴出来）
2. 如果没有：**最合适的落点是哪**？候选：① 现有「账本」页（`game/src/ui/panels/ledger.ts`）加一段「街上听来的」；② 打烊单底部一行「今天街上的事」；③ 新开一个窄页签。给出你的选择与理由（**不要新开页签**，除非前两条都不成立）。
3. `state.events.log` 里都有哪些 `title`（把真实枚举列全：事件标题 / `"让位"` / `"没理会"` 之类），确认「让位」不是孤例。

## 3. 做完的标志（**8 条，逐条给读数**）
1. 界面上能读到「让位」那一条的 `result` 全文（含两个剧目名）——给出真实截图与 DOM 文字。
2. 那个位置最多列 **5 条**，按 `day` 倒序；空日志时整段**不出现**（不许留空壳）。
3. 每行带天数（「第 N 天」）与标题，标题与正文**都在一个可点区域内不溢出**（宽度不够时正文折行，不许横向滚动）。
4. 375×667 与 320×640 两档上，**那一段的最长一行不溢出容器**（`scrollWidth <= clientWidth + 1`）。
5. 深色/浅色都一样（本作只有一套皮，别新造色）；字号吃 `var(--t-*)`，**不许写死 px**。
6. 判别力：把「让位」那条从 `state.events.log` 里删掉（注入）后，**界面上那一行必须消失**，而其他条仍在。
7. `npx tsc --noEmit` = 0；`npx vitest run --no-file-parallelism` 只跑你动的文件与新建测试（**≥ 3 例**）。
8. `tools/gate/mb23d_probe.py` 全 true（≥ 8 条：A 源码 2 · B 真跑测试 1 · C 运行时 3（塞 3 条日志含让位，读 DOM）· D 判别力 2（删让位行消失 / 日志空时整段消失）· E 经济未动 1）。

## 4. 文件所有权（**只许动这些**）
- 许改：`game/src/ui/panels/ledger.ts`（或你论证后选定的**单个**面板文件）+ 它对应的 `game/src/ui/panels/*.test.ts`
- 许新建：`game/tools/mb23d.test.ts`、`tools/gate/mb23d_probe.py`、`docs/让位写到界面上P932-2026-12-10.md`、`game/data/evidence/mb23d-2026-12-10/**`、`.junshi/handoff/fork50-DELIVER.md`
- **禁碰**：`game/src/ui/hud.ts`、`game/src/ui/hud.css`、`game/src/ui/hud.responsive.css`、`game/src/ui/phoneDock.ts`、`game/src/ui/dayNote.ts`（fork49 的）、`game/src/sim/**`、`game/src/main.ts`、`docs/ACCEPTANCE.md`、`.junshi/ledger.md`、`deploy/**`、`game/dist/**`
- 面板缓存键：**加了新字段/新段必须同步 `game/src/ui/panels.ts` 里那个页签的 key**（这个坑踩过 21 次）。`panels.ts` 允许你**只改 key 那一行**，改完在交付里写清行号。

## 5. 硬约束
- 只加显示，**不改日志写入逻辑、不加新存档字段**。四种子**必须逐位不变**（121 817 / 157 120 / 152 490 / 119 529；现金 627 154 / 532 921 / 502 530 / 514 468）。
- **不跑** `build` / `eye_gate` / `ai_gate` / `playthrough_gate` / `framediff_probe` / `probe:standin` / `deploy`。只跑 `tsc` + 自己的测试 + 自己的探针。
- dev 端口 **4251**。**不 push**。新缺口从 **P958** 起。

## 6. 必跑命令
```powershell
cd D:\项目\REA\REA\重构\老友粉店\.agents\worktrees\fork50\game
npx tsc --noEmit
npx vitest run --no-file-parallelism src/ui/panels
npx vite --port 4251 --strictPort          # 另开窗口
cd D:\项目\REA\REA\重构\老友粉店
python -X utf8 tools\gate\mb23d_probe.py --url http://localhost:4251/
```

## 7. 五条坑
1. `python -X utf8 -c "…中文…"` 在 PowerShell 会被吞 ⇒ 落 `game/.tmp_*.py`。
2. 面板渲染走**缓存键**：`state` 变了但 key 没变 ⇒ 不重画（本仓踩过 21 次）。塞日志后要 `window.__laoyou.refresh()`。
3. 面板页签用 `[data-tab="ledger"]` 点开（`<button data-tab>`），不是 `[data-pane]`。
4. 长文本溢出判据要量 `scrollWidth/clientWidth`，**别只看 rect**（rect 会被父级裁掉而看不出来）。
5. `vitest run` 必须 `--no-file-parallelism`。

## 8. 交付（九格）
1. 一句话结论 + **落点选择与理由**
2. `grep -rn "events.log" game/src` 的真实输出
3. 改了什么（文件:行 + 改前改后 + panels key 行号）
4. 判别力读数
5. 测试与探针条数
6. 没做什么 / 做不了什么
7. 新发现（P958+）
8. commit hash（只提交自己的文件）
9. 一句话给老板的说法

## 9. 为什么值一窗
「让位」是玩家**最容易被冤枉**的一刻：他明明排了剧本，却被另一个事件挤掉了。现在系统记了这笔账，但**只记在看不了的地方** —— 那就等于没记。
