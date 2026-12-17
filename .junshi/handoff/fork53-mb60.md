# 批 MB60′ 任务书（fork53）· 极低帧率与切后台：P1223 / P1224 / P1227

> 派活方：主窗（老友粉游戏 · 主任务窗）｜日期：2026-12-17｜目标：把「游戏时钟怎么走」这条线上还开着的 3 条缺口收完
> 形状：存量改造；只动时钟/渲染循环。

## 〇 工作树与分支

- 工作树：`D:\项目\REA\REA\重构\老友粉店\.agents\worktrees\fork53`（旧树已回收勿引用；当前挂的是旧分支 `batch/mb46-guide-assert`，按下面重开）
- 起手：`git checkout -B batch/mb60-clock-bg main`（main = `667c0ca5`）
- 端口：dev **4253** / preview **4254**（`--strictPort`，用完自停）
- 只许写：`game/src/sim/clock.ts`、`game/src/render/world.ts`、`game/src/main.ts`（仅当必须接 `visibilitychange`；`main.ts:1864-1869` 已有 `visibilitychange` 处理器——**能就地加就别新挂监听**）、新测试 `game/tools/mb60.test.ts`、`tools/gate/mb60_probe.py`、`docs/批MB60-极低帧率与切后台-2026-12-17.md`、`game/data/evidence/mb60-2026-12-17/`
- **可能需同步的老测试**：`game/tools/mb56.test.ts`（钉 `MAX_FRAME_MS=1000` 与 `push(delta, speed)` 语义的断言）——若你改了常量/签名，**同步改断言并在回执逐条列出**，不许删测试。
- 不许写：`game/src/ui/**`、别的工作树、`docs/ACCEPTANCE.md`、`.junshi/ledger.md`、`runs/**`、别窗文件（MB58′ 动 hud.ts/hud.css；MB59′ 动 panels/types.ts/hud.responsive.css）
- 四种子必须**逐位不变**：69889 / 81324 / 85613 / 83044（现金 128937 / 119205 / 161907 / 110839）——**改时钟语义会影响替身读数，这一条是本批最大的风险**：跑 `npm run -s probe:standin` 核实（约 250 秒），变了就说明模拟时间线动了，要报回来别自己吞。
- SAVE_VERSION 不改
- 新缺口号从 **P1245** 起，最多用到 **P1249**

## 一 三件事现在什么样（主窗 12-17 09:47 读码）

- `game/src/sim/clock.ts`（全文件 50 行）：
  ```ts
  export const MS_PER_MINUTE = 1000;
  export const MAX_FRAME_MS = 1000;   // 批 MB56′（P1170）
  export class SimClock {
    private acc = 0;
    push(deltaMs: number, speed = 1): number {
      if (!Number.isFinite(deltaMs) || deltaMs <= 0) return 0;
      if (!Number.isFinite(speed) || speed <= 0) return 0;
      const wall = Math.min(deltaMs, MAX_FRAME_MS);
      this.acc += wall * speed;
      const minutes = Math.floor(this.acc / this.msPerMinute);
      this.acc -= minutes * this.msPerMinute;
      return minutes;
    }
    reset(): void { this.acc = 0; }
  }
  ```
- `game/src/render/world.ts:158-173`：
  ```ts
  update(_time: number, delta: number): void {
    this.movePlayer(delta);
    const st = this.getState();
    if (st) { const dt = Math.min(delta, 250); this.syncShop(st); this.syncActors(st, dt); this.syncStaff(st); this.syncAmbient(st); }
    const minutes = this.clock.push(delta, this.getSpeed());
    for (let i = 0; i < minutes; i++) this.onMinute();
  }
  ```
  `:98` `private readonly clock = new SimClock();`；`:649` Phaser 配置 `createGameConfig`（无 `fps` 段 / 无 TimeStep 配置）。
- `game/src/main.ts:1864-1869` 已有：
  ```ts
  document.addEventListener("visibilitychange", () => {
    if (document.visibilityState === "hidden") { flushTelemetry(); void uploadPlaytest(); }
  });
  ```
- 现有探针：`tools/gate/mb56_probe.py`（6 项，含低帧率节流 ×16 游戏分/秒读数）、`game/tools/mb56.test.ts`（13 例，钉 `MAX_FRAME_MS`、封顶在乘之前）。

### P1223 低于 1fps 仍被封顶（0.5fps=2000ms 帧 → ×16 只剩 8×）

- 现状：`MAX_FRAME_MS=1000` 把 2000ms 帧砍成 1000ms，×16 ⇒ 每 2 秒只推 16 游戏分 = 8 分/秒，达不到 ×16 的 16 分/秒。
- 要做：让**可见状态**下的极低帧率也能按真实经过时间推进。候选（你定）：抬 `MAX_FRAME_MS`（如 2000–4000ms）；或把大 delta 分段（`while (remaining > 0) { chunk = min(remaining, 1000); ... }`）——**但必须与 P1227 的「切后台不补」正交**：切后台的大 delta 不能靠这个机制补回来（可见期的低帧率 ≠ 后台）。**要在 `SimClock` 里把「可见/隐藏」维度显式建模**（如 `push(delta, speed, { visible })` 或 `SimClock.setHidden()`），别用纯时间长度猜。
- 判据（`mb60_probe.py`）：rAF 节流到 500ms 帧（`\u0072af` 钩子/CPU throttle 方式自定，照 mb56_probe 的做法）+ ×16 → 测得 **≥12 游戏分/秒**；0.5fps（2000ms/帧）下 ×16 也不能更差（回执报读数）。**同时 `mb56_probe.py` 的 a/b 读数不退**（稳态 20fps / 60fps ×16 要达到的旧读数）。
- 注意：`msPerMinute` 与 `acc` 余数语义保留（不足 1 分钟留到下一帧）。

### P1224 Phaser TimeStep 前 120 帧 panic 冷却把开局前几秒 delta 夹到 16.67ms

- 现状：`update(_time, delta)` 用的是 Phaser 的 delta；Phaser TimeStep 有 panic 冷却（前 120 帧把 delta 夹到平滑值 16.67ms），所以低帧率设备**开局前 6–40 秒时钟被压低**；mb56_probe 靠 9s 预热绕开了它。
- 要做：开局前几秒也别被压。候选：①用自有墙钟（`performance.now()` 差值）喂 `clock.push`（自己记住 `lastWall`，并在 `visibilitychange` 时重置 `lastWall`——接 P1227）；②配置 Phaser `fps: { ... }` 关掉 panic 平滑（先查 Phaser 版本与 TimeStep 代码确认字段名，别猜）；③其他。**推荐 ①**（同时把 P1223/P1227 都收进来：一个墙钟源 + visible 门）。
- 判据：10fps 节流（100ms/帧）、**不预热**、开局前 10 秒：×1 下游戏时钟推进 ≈ 10 游戏分（允许 ±1 分），×16 下 ≈ 160 分（±少量）；当前实现应明显偏低（回执写红样读数）。
- 注意：动了 `update` 的 delta 来源后，`syncActors`/`movePlayer` 用的 `delta` 是 Phaser 的（与时钟无关）——**别把渲染动画的 delta 一起换了**（会改角色行走速度）。只换 `clock.push` 喂的那份。

### P1227 切后台很久回来仍只补 1 秒墙钟的 × 倍速（主窗口径已拍）

- **主窗拍板口径（2026-12-17，写进文档与判据）**：**切后台 / 锁屏 / 页面隐藏期间，游戏时钟暂停，回来不补**。即 `document.hidden` 为 true 的整段时间不计入游戏时间；回到前台的第一帧不补这批时间（第一帧的墙钟 delta 记 0 或 ≤ 1 帧量级）；×16 同理（回来最多推进 1 个游戏分钟量级，不许「锁屏 5 分钟回来 ×16 补 80 分钟」）。
- 现状：`MAX_FRAME_MS=1000` 只把回来那一帧的 delta 砍到 1000ms → ×16 仍补 16 游戏分钟；且如果按 P1223 把封顶抬到 2000+，会更糟。所以 P1227 必须在 P1223 **之前/同时**做进同一个门里。
- 要做：`WorldScene` 里可见性门（`document.hidden` / `visibilitychange`；`visibilityState==="hidden"` 时停止记账，`visible` 时把 `lastWall` 重设为 `performance.now()`）；或 `SimClock` 提供 `setHidden(bool)`，`push` 在 hidden 时返回 0 并清 `lastWall`。表驱动单测（纯函数）覆盖 hidden 段不推进、回来首帧不补。
- 判据（`mb60_probe.py`）：①`document.hidden` 模拟（CDP `Emulation.setPageVisibilityOverride` 或 `page.evaluate` 派发 `visibilitychange` + 覆盖 `document.hidden`）隐藏 3 秒 → 期间 `window.__laoyou.state()` 的时钟/日期分钟数不涨；②回来首帧后 1 秒内，游戏分钟推进 ≤ 2（不是 3×speed 的补量）；③×16 下同样 ≤ 2；④正常可见 10 秒 ×1 仍 ≈10 分（不退）。
- 注意：`onMinute` 每调用一次推 1 分钟；回来补 16 分钟会连触 16 次 `onMinute`（事件闸门/顾客到店都会串扰）——这就是 P1227 的痛处，判据 ② 要能抓住它。另：`main.ts:1864` 已有 visibilitychange（flush/upload），加时钟门可以放 world 或 main，但**别让 `world.ts` 读不到 `document` 的测试环境炸**（vitest 是 Node 环境，纯函数单测别依赖 document；`SimClock` 的 hidden 状态用参数传，不自己读 DOM）。

## 二 必须不退

- `mb56_probe.py` **6/6**（dev `--url http://localhost:4253/`）、`mb51_probe.py` 6/6（若你没动 sim 数值就不必重跑替身；动了就重跑并报四种子读数）、`mb42_probe.py` 12/12（含 `m_seeds_unchanged`）、`mb53_probe.py` 18/18（时钟是 toast 暂停的旁系邻居）、`mb57_probe.py` 25/25（dev）。
- `npx tsc --noEmit`、`npx vitest run --no-file-parallelism`（≥225 文件 / ≥2197 例）、`npm run -s build`、`copy_gate.py`、`subset-font.py --check`（缺 0）
- 四种子 `npm run -s probe:standin` 负责任地跑一次：**逐位不变**；变了立刻在回执标红并写清差在哪（这意味着模拟时间线动了，本批要回滚）。
- 旧证据被覆盖后 `git checkout -- game/data/evidence`，只留 `mb60-2026-12-17/`

## 三 交付前自检（回执逐条贴数字）

`cd game; npx tsc --noEmit` · `npx vitest run --no-file-parallelism` · `npm run -s build`（build id）· `python -X utf8 tools/gate/mb60_probe.py --url http://localhost:4253/` 全 true（含 `--mutate` 消融：去掉可见性门必红 / 去掉低帧率修复必红）· `mb56_probe` 6/6、`mb42_probe` 12/12 不退 · `npm run -s probe:standin` 四种子逐位读数 · `git status -sb` 干净、未 commit main、未 push

## 四 回报五段式

① 这批做了什么（文件 + 行号） ② 一句话是什么 ③ 数字怎么动（tsc/vitest/build/四种子/低帧率读数） ④ 探针多少（mb60 真跑 + 消融红样原文 + mb56/mb42 不退） ⑤ 还剩什么 + 新缺口（P1245 起，最多 5 个）+ 下一步建议

**你是叶子节点，不要再往下委派。** 做不完就回报做到哪、卡在哪。
