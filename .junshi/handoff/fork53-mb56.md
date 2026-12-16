# 批 MB56′ 任务书（fork53）· 低帧率下游戏时钟匀速（P1170）

> 派活方：主窗｜日期：2026-12-16｜目标：P1170
> 形状：存量改造，动 `sim/clock.ts` + `render/world.ts` 的时钟推进（**不是**改经济数值）。

## 〇 工作树与分支

- 工作树：`D:\项目\REA\REA\重构\老友粉店\.agents\worktrees\fork53`（旧树已回收勿引用）
- 起手：`git checkout -B batch/mb56-clock-fps main`（main = `444457ef`）
- 端口：dev **4253** / preview **4254**（`--strictPort`，用完自停；别用 4249–4252）
- 只许写：`game/src/sim/clock.ts`、`game/src/render/world.ts`（只动时钟推进那几行）、`game/src/sim/clock.test.ts` 或新 `game/tools/mb56.test.ts`、`tools/gate/mb56_probe.py`、`docs/批MB56-低帧率时钟-2026-12-16.md`、`game/data/evidence/mb56-2026-12-16/`
- 不许写：别的 sim 逻辑、别的工作树、`docs/ACCEPTANCE.md`、`.junshi/ledger.md`、`runs/mb53|52/**`；不改四种子；SAVE_VERSION 不改
- 新缺口号从 **P1223** 起，最多用到 **P1227**

## 一 现场（主窗 12-16 23:00 读码）

- `game/src/sim/clock.ts`：`export const MS_PER_MINUTE = 1000;`、`export const MAX_FRAME_MS = 250;`；`push(deltaMs)` 做 `this.acc += Math.min(deltaMs, MAX_FRAME_MS); minutes = floor(acc / msPerMinute); acc -= minutes * msPerMinute;`；`reset()`。
- `game/src/render/world.ts:98` `private readonly clock = new SimClock();`；`:158-172` `update(_time, delta) { … const dt = Math.min(delta, 250); … const minutes = this.clock.push(delta * this.getSpeed()); for (i<minutes) this.onMinute(); }`；`:96/119` `getSpeed: () => number`（1/4/8/16）。
- 问题：`delta * speed` **先乘倍速再被 250ms 封顶**。60fps 16× 时 `16.7×16=267` → 封到 250 ⇒ 15 分/秒（本该 16）；WebKit 无头 dpr=3（约 17fps，`delta≈59ms`）16× 时 `59×16=944` → 封到 250 ⇒ **4.25 分/秒（实测 4.6）**，玩家开 16× 实际只有 ~4×。P1170 原判据：「低帧率下（模拟 3 fps）时钟仍按墙钟推进，或把口径写进 docs」。
- 已有测试 `game/src/sim/clock.test.ts` 6 例（含 `push(60_000) === Math.floor(MAX_FRAME_MS / 100)`、`new SimClock(0|-1)` 抛、`60 帧 × 16.7ms 约 1 分钟`）—— 改签名时保留旧语义（默认 `speed=1`）。

## 二 要做

1. 把倍速移出封顶：`push(deltaMs: number, speed = 1)`：`const wall = Math.min(deltaMs, MAX_FRAME_MS); this.acc += wall * speed;`（或等价做法），`world.ts:170` 改 `this.clock.push(delta, this.getSpeed())`。
2. **3fps（delta 333ms）下也要接近墙钟**：现在 250 的封顶把 333 压到 250（1× 时 0.75 分/秒）。选一条并写进文档：
   - A 把 `MAX_FRAME_MS` 抬到 ≥ 500（例如 1000），并说明「切后台回来的一次大 delta 仍被封顶」；
   - B 保留 250 但把口径写进 docs（说明 4fps 以下会变慢）—— 这与原判据的「或把口径写进 docs」对齐。
   - 推荐 A：`MAX_FRAME_MS = 1000`（1fps 以下才封顶）；切后台（`document.hidden`）时 `Phaser` 的 `delta` 会很大（秒级/分钟级）—— 超过 1000 仍被封，不会一次跳几十天；在文档里写清这条边界。
3. 其余按直觉：`Math.min(delta, MAX_FRAME_MS)` 只用在时钟累积；`syncActors(dt)` 的 `Math.min(delta,250)` 保留（视觉动画不用改）。
4. 测试（`game/tools/mb56.test.ts` 或 clock.test.ts 补充，用例只增不减）：
   - 60fps（delta 16.7ms）×16：每秒累计 ≈ 16 分钟（允许浮点误差，如 60 帧合计 960±1 分钟）；
   - 17fps（delta 59ms）×16：≥ 15 分/秒（旧 4.25）；
   - 3fps（delta 333ms）×1：≈ 1 分/秒（若选 A）；
   - 1 次超大 delta（如 30_000ms）仍被 `MAX_FRAME_MS` 封顶（不跳 30 分）；
   - `push(60_000)` 旧行为（默认 speed=1，封顶内）保持不变；负数/NaN 返回 0。
5. 探针 `tools/gate/mb56_probe.py`（`probe_watchdog.arm("mb56")`，可 `--mutate`）：在浏览器里实测时钟推进速度。
   - 建议：Playwright 打开 preview（4249→4250 各窗不同）→ 进游戏（开张）→ 点 `[data-speed="16"]` → 用 CDP `Emulation.setCPUThrottlingRate` 把帧率压到 ~15–20fps（或 `page.evaluate` 把 rAF 驱动压帧）→ 记 `[data-clock]` 文本在 ~4 秒内的推进量 → 期望 ≥ 12 分/秒（旧实现只有 ~4.6 分/秒，差距大、判定稳）；同时 60fps 不节流时 16× ≥ 15 分/秒。
   - 消融 `--mutate clock`：还原 `push(delta * speed)` 旧写法应红，红样落证据。
   - 探针不得依赖「结算 / 打烊单」中途弹窗把时钟停掉（长跑/事件弹窗会暂停 —— 若遇事件弹窗，点掉或改用窗口内多次采样取最大）。
6. 四种子：`cd game; npm run -s probe:standin` 跑一次确认仍是 **69889 / 81324 / 85613 / 83044**（headless 仿真不走 wall clock，理应不变；若变了，停下回报，不许改基线）。替身是纯 CPU 单核 ~500–600 秒，**不要与长跑门同时跑**。
7. 文档写清：为什么（P1170 的实测数字 4.6 vs 12.4）、改法（哪一行、封顶前后）、选了 A 还是 B + 边界（切后台大 delta 的处理）、请的判据、探针清单、新缺口。

## 三 必须不退

`mb51_probe.py` 6/6（e_seeds_changed 四种子 = 69889/81324/85613/83044）· `tsc --noEmit` · 全量 `vitest run --no-file-parallelism`（220 文件 2149 例以上全过，用例只增不减）· `npm run -s build` · `copy_gate.py` · 字体子集缺 0 · `framediff_probe` 30/30（**若真变了画面/时间戳类截图，重存并写明**；时钟推进不影响静态截图，理应仍 30/30）· `playthrough_gate --minutes 5`（可最后跑；别和替身同时）· `git status -sb` 干净、未 commit main、未 push。

## 四 回报五段式

① 这批做了什么（文件 + 行号） ② 一句话是什么 ③ 数字怎么动（四种 seed 读数、60/17/3fps 推进量） ④ 探针多少（mb56 真跑 + 消融红样 + 不退项） ⑤ 还剩什么 + 新缺口（从 P1223 起）+ 下一步建议。

**你是叶子节点，不要再往下委派。**
