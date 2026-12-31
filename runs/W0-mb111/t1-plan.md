# MB111′ · P1432 继续开工 · T1 计划

- 日期：2026-12-31
- 基线：`main 2f100287`（`git status -sb` 干净，无监听预览端口）
- 依据：用户原话「使用聚鲸 AI 工作流（ /jujing-agent-workflow /jujing-design /jujing-junshi /jujing-product /jujing-test ）干活，P1432开工，用子智能体并行」
- 形态/阶段：存量改造 ｜ ③开发→④测试
- 范围：**P1432 剩余切片的并行推进**，不改 `sim/**`、经济、菜谱、客流、存档、schema、server；默认不改变玩家界面（canvas 试点仍只在 `?canvasPilot=1` 下挂载）。

## 1. 目标与判据

| 切片 | 子任务 | 完成判据（false → true） | 主要文件 |
| --- | --- | --- | --- |
| P1432 · S0 页签键盘与 ARIA 补齐 | 七个主 tab 采用 roving tabindex（仅激活页 tabindex=0），ArrowLeft/ArrowRight/Home/End 切焦点并激活页签；核对并补齐配方 `.rsub` 子页签 ARIA（能安全做才做，记录边界） | 真界面键盘走查：Tab 进页签组只停一枚；方向键/Home/End 焦点与 `aria-selected`/pane 显隐同步；既有 7 页签语义与测试不回退 | `game/src/ui/panels.ts`（可含 `classic-v5-a11y.css`）+ 新 `game/tools/mb111-tabs.test.ts` |
| P1432 · S3→S4 交互式 canvas 试点第一刀 | 在现有 `classicCanvasPilot`（账本月报摘要只读覆盖层）上增加**同屏双账页切换**（今日小结/月报摘要，均取真实 VM 数据）＋透明 DOM 热区按钮（键盘可达、有 aria 状态、点击只切视图不写 state）；保留 `?canvasPilot=1` 默认关、fail-open 回 DOM | `?canvasPilot=1` 账本内可通过真实点击/键盘切换两个视图；热点按钮可聚焦、可读、≥44px（触屏或按既有地板）；canvas 仍 pointer-events:none；切页/关面板隐藏；旧 DOM 账本仍在；flag 关闭零 DOM 写入 | `game/src/ui/classicCanvasPilot.ts`、`game/src/ui/classic-v5-canvas-pilot.css` + 新 `game/tools/mb111-canvas-s4.test.ts` |
| P1432 · S5 退役前置盘点 | 只读盘点 `hud.css`/`hud.responsive.css`/`mobile.css` 与旧 `.modal .pane[data-pane]` 选择器依赖、旧探针耦合，产出可执行 S5 清理候选清单与风险分级 | 产出 `runs/W0-mb111/s5-inventory.md`：逐项文件/选择器/消费方/探针依赖/建议批次；不改任何源码 | 只读 `runs/W0-mb111/s5-inventory.md` |

## 2. 不在本批

- 不把 canvas 试点改为默认开；不删除旧 DOM/HUD CSS；不做全部六屏迁移（S4 只做账本月报覆盖层的交互第一刀）。
- 不改 `sim/**`、经济、发牌、存档 schema；四种子必须逐位不变（只改表现层/只读视图）。
- 不做真机、真实 Safari、微信内置、输入法、锁屏；不做真人验收（IT-15）。
- 不让子智能体 build / commit / deploy；由 W0 集成后统一五门与交付。

## 3. 退出条件

1. `npx tsc --noEmit` rc0；新增/既有定向测试全过；全量 `vitest --no-file-parallelism` 全过（用例数只增不减）。
2. `npm run -s build` 通过；新 `tools/gate/mb111_probe.py` 真界面全 true；旧 `mb110_probe` / `mb109_a11y_probe` / `mb110-canvas` 等不回退。
3. 五门 + 帧差（默认界面零变化优先；若有意变化要说明并重存）+ 四种子逐位不变 + daily 长跑。
4. 文档、ACCEPTANCE 当期与 §、ledger 新行、commit/push、deploy、线上核对、停预览、最终述职。

## 4. 并行分工（一对一文件所有权）

- `mb111-tabs`：`game/src/ui/panels.ts`、`game/src/ui/classic-v5-a11y.css`、`game/tools/mb111-tabs.test.ts`、`runs/W0-mb111/tabs-notes.md`
- `mb111-canvas-s4`：`game/src/ui/classicCanvasPilot.ts`、`game/src/ui/classic-v5-canvas-pilot.css`、`game/tools/mb111-canvas-s4.test.ts`、`runs/W0-mb111/canvas-s4-notes.md`
- `mb111-s5-inventory`：仅 `runs/W0-mb111/s5-inventory.md`（只读）

W0：集成、必要时补接口、构建、探针、文档、提交上线。
