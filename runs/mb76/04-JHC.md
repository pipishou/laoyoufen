# JHC · 老友粉店 · batch MB76′（首局引导 2：目标条 + 页内教练 P1335–P1341；guide.ts + guide.css）（mb76）

- **J（怎么判）**：逐条 IT 写死 expected / actual；读数来自主窗亲跑与副窗证据，原样贴进 `run.json`。
- **H（怎么信）**：证据 E2 为主、附可复跑命令；S0/S1 每条 ≥2 条独立通道；消融红样落盘（`evidence/mutate-red-*.txt`）。
- **C（什么算完）**：见 `run.json` 的 `exit_conditions`；本批 pass。

## 不做什么（not_doing）

- P1335–P1341（本批新记（引导文案未进 ACC 红线、in-pane sticky 只验 Chromium、旧 class 双号未归一、scrollTop 缩放 k 未单测、v1→v2 迁移未测、d_coach 视图余量、MutationObserver subtree 性能））
- 旧 9 步卡的过期判据（mb46 / mb23b）（MB76 用 4 步目标卡替代旧卡；旧判据由新判据 mb76_probe 17/17 替代，按判据过期记录，不改旧探针（见 docs/批MB76-首局引导2-2026-12-19.md §五））
- 真机 iOS/Safari（P1266）· 微信 X5（P1270）（本机无真机/无微信容器，仅 Chromium 设备仿真）

## 相关文档

- game/data/evidence/mb76-2026-12-19/
- runs/mb76/01-计划.md
- docs/批MB76-首局引导2-2026-12-19.md
