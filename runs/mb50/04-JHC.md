# JHC · 老友粉店 · MB50′（首屏拆包：解 P1163）（mb50）

- **J（怎么判）**：每条 IT 写死 expected / actual；数值来自主窗亲跑探针与单测，原样贴进 `run.json`。
- **H（怎么信）**：证据分 E1/E2；E2 附可复跑命令。S0/S1 每条 ≥2 独立通道。
- **C（什么算完）**：见 `run.json` 的 `exit_conditions`；本批 pass。

## 不做什么（not_doing）

- 第一点页签的 loading 提示 —— 本批只做拆包；无 loading 记 P1181，上线后做
- 真机弱网实测 —— 本批用 CDP 150ms/1.6Mbps 替代；真机测一次记 P1170
- mb48b 探针（改前读数源） —— 它是改前读数源，原样保留不改

## 相关文档

- docs/批MB50-首屏拆包-2026-12-15.md
- game/data/evidence/mb50-2026-12-15/mb50-probe.json
- 副窗2 回执（MB50′）
