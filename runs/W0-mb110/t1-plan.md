# MB110′ · T1 计划（聚鲸工作流 / 测试口径）

- 日期：2026-12-30
- 基线：main `8901c328`（MB109′ 收口，工作树 clean）
- 用户指令：使用聚鲸 AI 工作流（ /jujing-agent-workflow /jujing-design /jujing-junshi /jujing-product /jujing-test ）干活，开工图中的任务，用子智能体并行。
- 图中剩余：P1432（S3–S5 画布账页、S0 无障碍仅审计）、P1433（整数倍无可用档、真竖屏版式待拍板）、P1436（真机/真实 Safari/微信/输入法/锁屏 not_run）、P1437（许可/专业素材/生产图标替换未做）、IT-15（三名真人各两天记录仍欠）。
- 边界：不改 sim 经济/菜谱/客流/存档 schema/server；真人验收不伪造；真机不可用/许可未取得如实 not_run/blocked；`P1449`、`P1431` 已于 MB108 关闭。

## 并行子任务

| 子智能体 | 任务 | 写范围 | 判据 |
|---|---|---|---|
| mb110-a11y | P1432 · S0 无障碍产品修复：页签 tab 语义、弹层 dialog/aria-modal/焦点陷阱、recipe 改名输入焦点环 | `game/src/ui/hud.ts`、`panels.ts`、`panels/recipe.ts`、新 `classic-v5-a11y.css`、`game/index.html`、新 `mb110-a11y.test.ts`、`runs/W0-mb110/a11y-notes.md` | tsc 0；定向测试过；不破布局/关闭语义；44px 桌面按钮等边界如实保留 |
| mb110-canvas | P1432 · S3 单屏 canvas 试点（默认关、只读真实数据、无 Canvas2D/DOM 回退） | 新 `classicCanvasPilot.ts`、新 `classic-v5-canvas-pilot.css`、新 `mb110-canvas.test.ts`、`runs/W0-mb110/canvas-notes.md` | tsc 0；定向测试过；flag off 零变化；W0 后续接线并实测 |
| mb110-p1433 | P1433 整数倍档可用：设备物理像素整数档或如实回退 | `pixelScale.ts`、`classic-v5-pixelfit.css`、`viewport.ts`（如需）、新 `mb110-p1433.test.ts`、新 `mb110_p1433_probe.py`、`runs/W0-mb110/p1433-notes.md` | 默认不带参数零变化；标签不伪造；真界面探针实测 |
| mb110-device-license | P1436 真机检查卡 + P1437 许可/生产图标核对 + IT-15 记录包 | `runs/W0-mb110/`、新 `tools/gate/mb110_device_readiness.py` | 只读、不伪造；真机/许可/真人状态如实 |

## W0 集成与退出条件

1. 回收子智能体结果，核对改动与冲突；W0 负责把 a11y / canvas pilot / pixelFit 接到实际构建并复跑真界面。
2. `npx tsc --noEmit` 0；全量 `vitest run --no-file-parallelism` 全过（新增用例只增不减，旧契约按新实现同步）。
3. `npm run -s build` ×2；五门 `copy_gate`、`debug_exit_gate`、`gen:server`、`eye_gate`、`ai_gate` 按需全过。
4. 新探针 `tools/gate/mb110_probe.py`（真界面 a11y/整数档/回归）全部 true；旧批探针回归；手机矩阵/多引擎按需复跑。
5. `framediff_probe`（视觉改动重存基准并记录）；四种子 `probe:standin` 逐位不变；daily 5 分钟长跑。
6. 写 `docs/批MB110-广西像素风-2026-12-30.md`、`docs/ACCEPTANCE.md` 顶部 + 新 §五·一百三十、`.junshi/ledger.md` 行 294。
7. 提交/push/deploy/线上核对；停 preview 4278；述职如实保留 P1432 S4–S5、P1433 真竖屏、P1436 真机、P1437 许可/素材、IT-15 真人记录等未完成项。
