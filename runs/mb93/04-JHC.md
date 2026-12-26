# 04-JHC · MB93′ 阿莫记得你（fork53）

- **id**：MB93′ · fork53 · `batch/mb93-memory`（从 main `4e226935` 切出；工作树 `.agents/worktrees/fork53`）
- **from**：main `4e226935`（已含 MB89′–MB92′ 前后序批次）；任务书 `.junshi/handoff/fork53-mb93.md` + W0 `cs_29t7hTEEvb` 12-25 派活 / 12-26 收口催办
- **to**：W0 `cs_29t7hTEEvb` 审阅合并（本窗不 push / 不 deploy / 不碰 ledger、ACCEPTANCE、其他窗文件）
- **goal**：让阿莫从**真实历史**里记住四类玩家小事（出牌习惯 / 招牌菜 / 连续营业 / 明示方言），只在本机存储与本地模板句里，下一次晚报以熟人语气提一句；可看可忘可全清，坏环境不静默失败。
- **user**：老板原话方向「阿莫记得你（本机可控记忆）」；不是监控画像，不改 AI 数值。
- **acceptance**：
  - 四类白名单、纯模块 `amoMemory.extractFacts/selectMemoryLine`；本地键 `laoyou.amo.memory.v1`；
  - 12 条上限、14 天过期、前两天静默、同日≤1、同事实冷却≥4（差≥4）；
  - 面板可看（人话、无内部 id/证据数字）、单条忘（墓碑不重抽）、清除（先确认；**清不掉要明说且不丢数据**）；
  - 存档损坏/旧档/导出→导入（带可选 memory 块，旧包可读并清本机记忆，坏块拒收不动原状态）；
  - 接入日报后远程调用数不增、断网照常显示；新档/重置清记忆；
  - `game/src/sim/**` 零改动；四种子逐位不变；单测 + `mb93_probe` 42 项 + 两处 `--mutate` 真红→还原回绿留证。
- **scope**：`game/src/memory/amoMemory.ts`（新）、`game/src/flow/shell.ts`、`game/src/flow/shell.css`、`game/src/main.ts`、`game/tools/mb93.test.ts`（新）、`tools/gate/mb93_probe.py`（新）、`game/data/evidence/mb93-2026-12-25/`、`runs/mb93/`、`docs/批MB93-阿莫记忆-2026-12-25.md`。
- **not_doing**：不改 `sim/**`；不改 AI 落点/prompts（不跑 ai_gate 并说明）；不重存 framediff（未改 shop 帧）；不跑长跑（W0 总跑）；不把记忆进服务端或 `GameState`；不写 ledger/ACCEPTANCE；不 push/deploy。
- **basis**：`game/src/flow/narrative.ts`（本地模板/远程 store 接口、NarrativeCtx.memory 字段）、`game/src/flow/shell.ts`（morningHtml/eveningHtml 本地节点位置）、`game/src/main.ts`（导出/导入信封、restart、无档启动）、`game/src/sim/save-io.ts`（format/sum/payload 契约）、`.junshi/handoff/fork53-mb93.md`、`runs/mb90/run.json` 判定源 schema 2。
- **assumptions**：
  - `memory` 块作为导出信封**附加可选字段**，`format/sum/payload` 不动，旧读取方仍可读；
  - 日期口径用游戏内 day 号；显示不露 day 号；
  - 「七天」按近 7 天历史窗，「连着 N 天」按连续自然日 operated/同 topDish。
- **open_questions**：
  1. 老板/真人对八条模板（尤其南宁话）语气买不买账——机检查不了（MB93-G5）；
  2. 记忆面板只在晚报出现够不够发现，出牌/浇头页是否也提示（MB93-G1）；
  3. 是否要跨设备随存档漫游（MB93-G2，需另立 schema/服务端批）；
  4. 四种子/替身不读本地记忆，只证明 sim 零扰动，不代表替身会用记忆（替身非玩家）。
- **artifacts**：`docs/批MB93-阿莫记忆-2026-12-25.md`；`runs/mb93/{01-计划.md,run.json,summary.json,04-JHC.md}`；日志 `tsc.log / vitest.log / copy_gate.log / debug_exit_gate.log / probe-final.log / probe-last.json / mutate-no-extract.{log,json} / mutate-no-clear.{log,json} / standin.log / eye_gate.log`；截图 `game/data/evidence/mb93-2026-12-25/*.png`。
- **gate**：G-T0 tsc rc0；G-T1 单测（mb93 20/20；全量 257 文件 2641 例全绿，首跑字体缺字『汰』改写后复跑绿）；G-T2 build ×2 同 id `9863d7dece`、copy_gate rc0、debug_exit_gate 3/3、eye_gate 截图；G-T3 mb93_probe 42/42 + 变异 no-extract 13 RED、no-clear 5 RED 均自动还原重建回绿 + 四种子逐位不变（见 standin.log）。
- **next**：W0 合并后跑总门（ai_gate / framediff / 长跑按需）并部署；下批可把 MB93-G1（更早的可见节点）与 MB93-G5（真人试听）列为体验线候选；不自行改数值或 AI 落点。
