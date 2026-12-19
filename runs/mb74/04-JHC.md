# JHC · 老友粉店 · batch MB74′（手机主界面重做 P1324–P1328；hud.ts / mobile.css）（mb74）

- **J（怎么判）**：逐条 IT 写死 expected / actual；读数来自主窗亲跑与副窗证据，原样贴进 `run.json`。
- **H（怎么信）**：证据 E2 为主、附可复跑命令；S0/S1 每条 ≥2 条独立通道；消融红样落盘（`evidence/mutate-red-*.txt`）。
- **C（什么算完）**：见 `run.json` 的 `exit_conditions`；本批 pass。

## 不做什么（not_doing）

- P1324–P1328（本批新记（横屏/小屏细项、详情与更多弹层的边缘情况、真机触感等，见 docs/批MB74-手机主界面重做-2026-12-19.md §新缺口））
- 真机 iOS/Safari（P1266）· 微信 X5（P1270）（本机无真机/无微信容器，仅 Chromium 设备仿真）

## 相关文档

- game/data/evidence/mb74-2026-12-19/
- runs/mb74/01-计划.md
- docs/批MB74-手机主界面重做-2026-12-19.md
