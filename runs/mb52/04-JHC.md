# JHC · 老友粉店 · MB52′（外测前五条界面事）（mb52）

- **J（怎么判）**：11 条 IT 写死 expected / actual；读数来自主窗亲跑 mb52_probe（18/18）、扫批 35 支、门禁与部署比对，原样贴进 `run.json`。
- **H（怎么信）**：证据 E2 为主、附可复跑命令；S1 四条（IT-07/08/10/11）各 ≥2 条独立通道；消融四项各自红样落盘（IT-09）。
- **C（什么算完）**：见 `run.json` 的 `exit_conditions`；本批 pass。

## 不做什么（not_doing）

- 月报「结余」扣料钱（P1199-B / P1206）：动 MonthRecord 与料钱口径、会动四种子 → 数值批另立
- `data-tight` 极端值态（P1202）、弹窗期间 toast 定时走完（P1204）、去店铺定位（P1205）——已记 P1202–P1207
- 真机 iOS 手点；本批只量 Chromium 四视口

## 相关文档

- docs/批MB52-外测前界面五条-2026-12-16.md
- docs/AI玩家实测-2026-12-16.md
- game/data/evidence/mb52-2026-12-16/mb52-probe.json
- 副窗1 回执（MB52′ 交付：dc4eb90a）
