# JHC · batch mb79′ 配方四子页

## J（判断）

- 这批解决的问题：配方四子页——方案 A（docs/设计/视角设计优化-2026-12-20/02-成稿.html）四批中的 mb79′。
- 为什么现在做：手机端 360×800 下世界只占 33.8%、常驻卡片 366.5px、可见文字 63、可点 20——玩家第一眼看不到「一碗粉」。
- 判定依据：design.json 的 targets（world_share_min_pct 54 / canvas_min_px_at_360x800 430 / visible_text_nodes_max 34 / clickable_visible_max 12 / toast_visible_max 1 / tap_floor_px 44）与三批任务书。

## H（怎么做）

五门全过；mb79_probe 48/48（dev 4253 亲跑）；两档消融红；mb76_probe 17/17 原字面全绿；framediff 探针适配四子页后重存 5 状态、30 张全过。

## C（确认）

- 机器判定：`runs/mb79/run.json` → 12/12 pass；`test_gate.py runs\mb79` → PASS。
- 主窗亲跑：见 `runs/mb79/evidence/it-probe.txt`。

## 不做什么（not_doing）

- 真机（iOS Safari / 微信 X5）走查与读屏——本机只有 Chromium 模拟视口（P1359）
- 其它页签手机单列——方案 A 只做视角四批
- 横屏 prefsbtn 小目标旧债——非本批引入（P1365）

## 相关文档

- 批文档：`docs/批MB79-配方四子页-2026-12-20.md`
- 计划：`runs/mb79/01-计划.md`
- 设计判定源：`docs/设计/视角设计优化-2026-12-20/design.json`
