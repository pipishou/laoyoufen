# MB105′ T1 计划（聚鲸测试 · 2026-12-29）

- 对象：老友粉店 classic V5 深层内页残留（P1434）与多浏览器探针（P1433/P1436）。
- 基线：main `7a183320`；本批不改 sim / 经济 / 菜谱 / 客流 / 存档 / server。
- 事实来源：MB104 收口文档与 `runs/W0-mb104/deep-report.md` 的未收项；`iphone_flow_probe.py` 既有五档。

## 范围与退出条件

| id | 目标 | 判定（通过条件） | 通道 |
| --- | --- | --- | --- |
| T1 | P1434 比赛页关闭态不再被内联 opacity 压暗 | 渲染后没有 `style="opacity:.75"`，正文仍是 V5 可读色 | 源码/单测/真界面 |
| T2 | P1434 深层非锁定虚线/旧线色收口 | 新增 `mb105-deep.test.ts` 全过；旧锁定语义断言不变；深探针不回退 | 单测 + CSS 规则 + 真界面 |
| T3 | Firefox 引擎五档复用既有手机流程 | Firefox 5 档 × 6 项全过，或如实记失败项与证据 | 真界面 Firefox |
| T4 | 默认 WebKit 行为不被破坏 | `iphone_flow_probe.py` 默认仍为 WebKit，五档回归 30/30 | 真界面 WebKit |

退出条件：tsc 0、新增/既有定向单测全过；W0 构建后跑真界面、五门、帧差、四种子与 daily 长跑；任何未达项如实记 not_run/FAIL，不写成 pass。
