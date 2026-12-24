# JHC · batch mb86 MB86′ 开灯（日循环 2.0 第一刀 · 同一家店）

## J（判断）

- 这批解决的问题：日循环 2.0 四批（MB86′ 开灯 → MB87′ 给手 → MB88′ 给话 → MB89′ 收口）的第一刀——让自动营业真正看得见：营业中不再是纸面板盖住世界，而是点牌即开档、世界按模拟分钟一小步一小步走、顶条读数实时在变。
- 为什么现在做：老板 m22414「A（推荐）开工」→ 设计 `docs/设计/日循环2-2026-12-23/03-交付.md` §六 MB86′ 行；本批覆盖 A1 A2 A3 A8 A9 A10 A11 A14。
- 判定依据：`runs/mb86/01-计划.md` 用例表 IT-01…IT-15 与退出条件；任务书 `.junshi/handoff/fork51-mb86.md` §4 契约。

## H（怎么做）

- 交付：W1 fork51 `batch/mb86-live-shop` @ `dc18ac4b`（未 push 前由主窗合并）；主窗合并进 main `da398ae8`（ahead origin 2）。
- 新增 `game/src/flow/liveDay.ts`（LIVE_MINUTES=120、三档 slow/std/fast=60/40/25s、paceFromQuery、startLiveDay、finish 幂等补全）；`flow/runDay.ts` 抽出 createDayEngine；`flow/shell.ts` running 切 data-view="live" 轻读数壳；`render/world.ts` 只读快照纯画；`flow/shell.css` 纸面透明留世界；`main.ts` 接 warmWorld。
- 测试：`game/tools/mb86.test.ts` 10 例；`tools/gate/mb86_probe.py` 76 项 + `--mutate cover|instant` 红样。

## C（确认）

- 机器判定：`python -X utf8 C:\Users\Mo\.dsh\skills\jujing-test\scripts\test_gate.py runs\mb86` → 见收口日志（15/15 pass，S0 8 · S1 6 · S2 1）。
- 主窗亲跑（main@da398ae8 干净树）：tsc 0；vitest 253 文件 / 2571 例全过；build 合并后 b8e3912db6 ×2、ai_gate 后 1ade9190dd ×2；copy_gate rc0；debug_exit_gate rc0；ai_gate rc0；framediff classic 30/30；四种子 69889 / 81324 / 85613 / 83044 逐位不变；sim diff 空。明细 `runs/mb86/evidence/gates.txt`。
- W1 分支探针 76/76；main 复跑 74/76，两红为探针硬编码旧 dist 文件名与 z_tree_assert 白名单未含 W2/W3 docs（环境性，见 03-验收 §二）。
- mobile classic 115/117：两红为 P1365 既有旧债。
- 未重跑：旧探针 34 支整批扫批（沿用 MB85′ 29/34）；真机（MB89′）。

## 不做什么（not_doing）

- 三枚气泡 / 手边 / 三臂 / 事件纸条 / 刷新续走快照 —— MB87′（给手）
- 客人气泡 / 夸赞 / 飘钱 / 阿莫一句 / 今日之最 / 方言新语气 —— MB88′（给话）
- 真机试玩、deploy 上线核对、三视口外多设备 —— MB89′（收口）
- 改 `game/src/sim/**` 经济或四种子 —— 全程红线，本批 sim 零 diff
- 竖屏取景导播（店景做上 60%）、40 秒体感标定 —— 未知项，真机后调
- `?daily=box` 纸盒下线 —— 保留为旧回退面与旧探针载体

## 相关文档

- 批文档：`docs/批MB86-开灯-2026-12-23.md`
- 计划：`runs/mb86/01-计划.md`
- 任务书：`.junshi/handoff/fork51-mb86.md`
- 设计：`docs/设计/日循环2-2026-12-23/03-交付.md`
- 主窗读数：`runs/mb86/evidence/gates.txt`、`runs/mb86/evidence/mobile.txt`、`runs/mb86/03-验收.md`
