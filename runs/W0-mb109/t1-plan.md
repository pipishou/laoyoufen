# MB109′ · T1 计划（聚鲸工作流/测试口径）

- 日期：2026-12-30
- 基线：main `4a7413c8`（MB108′ 收口，工作树 clean）
- 用户指令：使用聚鲸五件技能干活，开工图中的任务，用子智能体并行。图中剩余：P1432、P1433、P1436、P1437。
- 边界：不改 sim 经济/菜谱/客流/存档 schema/server；真人验收 IT-15 不伪造；真机不可用的项如实 not_run。

## 并行子任务

| 子智能体 | 任务 | 写范围 | 判据 |
|---|---|---|---|
| mb109-p1432 | P1432 下一刀：S0 无障碍基线 + S2 余项 VM 审计/增补 | `tools/gate/mb109_a11y_probe.py`、`game/src/ui/classicWorkbench.ts`、`game/tools/mb109-p1432.test.ts`、`runs/W0-mb109/p1432-notes.md`、a11y baseline JSON/log | S0 基线可复跑；VM 新增字段只增不改、tsc/定向单测过；不改 hud.ts |
| mb109-p1433 | P1433 竖屏画布等比 + 像素整数缩放策略 | `game/src/ui/pixelScale.ts`（若需）、相关 CSS 或 `viewport.ts`、`game/tools/mb109-p1433.test.ts`、`tools/gate/mb109_p1433_probe.py`、`runs/W0-mb109/p1433-notes.md` | 不破坏 HUD/触控/旧探针；倍数测量真实，不伪造整数倍 |
| mb109-p1436 | P1436 六档手机矩阵 Firefox/WebKit 引擎通道 + 真机 runbook | `tools/gate/mb109_matrix_engines_probe.py`、`runs/W0-mb109/p1436-device-runbook.md`、证据 JSON/log | 两引擎各 6 档运行并如实记录；真机未测保留 |
| mb109-p1437 | P1437 PWA 图标可复现生成脚本 + 许可清单 | `tools/gate/make_pwa_icons.py`、`runs/W0-mb109/test_pwa_icons.py`、`runs/W0-mb109/p1437-notes.md` | 逐像素对比结果真实；不覆盖原图、不改许可为 approved |

## W0 集成与退出条件

1. 回收子智能体结果，核对改动，接线（P1432 VM / P1433 CSS 若需）。
2. `npx tsc --noEmit` 0；定向测试 + 全量 `vitest run --no-file-parallelism` 全过（新增测试例数只增不减，旧契约按新实现同步）。
3. `npm run -s build` ×2；`copy_gate`、`debug_exit_gate`、`gen:server`、`eye_gate`、`ai_gate` 按需全过。
4. 新探针 `tools/gate/mb109_probe.py` 或复用/组合 mb108 + a11y + p1433 + 多引擎矩阵，全部 true；旧批探针回归。
5. framediff（如改动视觉，重存基准并记录）、四种子 `probe:standin` 逐位不变、daily 5 分钟长跑。
6. 文档 `docs/批MB109-广西像素风-2026-12-30.md`、ACCEPTANCE 顶部 + 新 §五·一百二十九、ledger 行 293（末行 292）。
7. 提交/push/deploy/线上核对；停 preview 4277；述职如实保留 P1432/P1433/P1436/P1437/IT-15 未完成项。
