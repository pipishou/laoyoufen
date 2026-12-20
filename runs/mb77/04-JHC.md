# JHC · batch mb77′ HUD 瘦身

## J（判断）

- 这批解决的问题：HUD 瘦身——方案 A（docs/设计/视角设计优化-2026-12-20/02-成稿.html）四批中的 mb77′。
- 为什么现在做：手机端 360×800 下世界只占 33.8%、常驻卡片 366.5px、可见文字 63、可点 20——玩家第一眼看不到「一碗粉」。
- 判定依据：design.json 的 targets（world_share_min_pct 54 / canvas_min_px_at_360x800 430 / visible_text_nodes_max 34 / clickable_visible_max 12 / toast_visible_max 1 / tap_floor_px 44）与三批任务书。

## H（怎么做）

五门：tsc 0 · vitest 246/2451 · build×2 b9caec7aac · copy ok · 眼门 0 真红 · AI 门 4 ok · 长跑 9/9 · 帧差 30/30 · 四种子逐位不变。

## C（确认）

- 机器判定：`runs/mb77/run.json` → 13/13 pass；`test_gate.py runs\mb77` → PASS。
- 主窗亲跑：见 `runs/mb77/evidence/it-probe.txt`。

## 不做什么（not_doing）

- 真机（iOS Safari / 微信 X5）走查与读屏——本机只有 Chromium 模拟视口（P1359）
- 其它页签手机单列——方案 A 只做视角四批
- 横屏 prefsbtn 小目标旧债——非本批引入（P1365）

## 相关文档

- 批文档：`docs/批MB77-HUD瘦身-2026-12-20.md`
- 计划：`runs/mb77/01-计划.md`
- 设计判定源：`docs/设计/视角设计优化-2026-12-20/design.json`
