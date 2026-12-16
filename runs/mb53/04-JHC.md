# JHC · 老友粉店 · MB53′（弹窗期间 toast 计时）（mb53）

- **J（怎么判）**：11 条 IT 写死 expected / actual；读数来自主窗亲跑 mb53_probe（18/18）、mb52_probe（18/18）、扫批 36 支、门禁与部署比对，原样贴进 `run.json`。
- **H（怎么信）**：证据 E2 为主、附可复跑命令；S1 五条（IT-01/05/06/08/11）各 ≥2 条独立通道；消融 `--mutate timer` 红样落盘（IT-04）。
- **C（什么算完）**：见 `run.json` 的 `exit_conditions`；本批 pass。

## 不做什么（not_doing）

- toastout 2.35s 淡出动画与 JS 剩余时间的同步（P1208）、弹窗内未读提示（P1209）、单帧封顶的停留变长（P1210）、rAF 接线的 DOM 单测（P1211）、弹窗期间 rAF 泵每帧空转（P1212）
- 真机 iOS 手点；本批量的是 Chromium 四视口 + 5 分钟长跑

## 相关文档

- docs/批MB53-弹窗期间toast计时-2026-12-16.md
- game/data/evidence/mb53-2026-12-16/mb53-probe.json
- 副窗1 回执（MB53′ 交付：be0a3c76）
