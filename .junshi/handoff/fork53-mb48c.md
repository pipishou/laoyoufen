# fork53 · MB48c′ 任务书（上线试玩就绪 · WebKit 引擎下真走满一个月）

> 派给：副窗3（老友粉模拟器·副窗3，原生别名派活时现查）
> 工作树：`D:\项目\REA\REA\重构\老友粉店\.agents\worktrees\fork53`（请 `git switch -c batch/mb48c-webkit-run origin/main` 自 `401191b1` 新建、别在旧的 `batch/mb46-guide-assert` 上接着干）
> 端口：dev **4250**、preview **4253**；收工不留端口
> 状态：**可开工**（2026-12-15 主窗发放）
> 并行：副窗1 改 `ui/hud.ts`/`hud.css`/`main.ts`；副窗2 改字体与 `ui/pixel.css`/`index.html` —— **你一行产品代码都不动**，只加一支探针

---

## 一、一件事：WebKit 走满 30 天（假 G1）

现状：`tools/gate/iphone_flow_probe.py`（WebKit）只量了「布局/按钮/交叠」30 项（5 档 × 6 条），**没在 WebKit 引擎里真跑过一天**；真机一局目前只有老板能点。本批补「引擎差异」这一层：在 Playwright **WebKit** 里走满第 1 个月（30 天），看会不会在 Safari 内核下卡死/报错/结算不出来。

要做：新建 `tools/gate/mb48c_webkit_run.py`（接 `probe_watchdog.arm("mb48c")`，默认 420 s；证据落 `game/data/evidence/mb48c-2026-12-15/`，`--url` 默认 `http://localhost:4253/`）：
1. WebKit + iPhone 档（393×844，dpr 3，`has_touch=True`，UA 用 iPhone Safari 的），进店：选铺 → 起名 → 开张（可抄 `iphone_flow_probe.py` 的 `enter()`；引导卡若在，按它的方式处理）。
2. 用游戏自带自动操作出口推进：`window.__gameState()` / `window.__autoplay(state)`（见 `tools/gate/playthrough_gate.py:618-645` 的循环：每 100 ms 一拍、每拍 `__autoplay`、连续 40 拍 phase≠playing 才算卡住）——**直到 `time` 字段到 30 天（或月结完成、进到 2 月）**；若 420 s 不够跑满 30 天，在回执里给「已跑到第几天 + 用时」，不许硬等。
3. 读数列出来（逐项 true/false）：
   - `a_reached_day30`：`__gameState().time >= 30`（或月结后 `month>=2`，以实测字段为准，写清是哪个）
   - `b_month_settled`：月结/打烊账单出现（用真实 DOM 选择器，别读内部变量——先量一次把选择器写死在探针里）
   - `c_no_pageerror`：pageerror 白名单外 0（`/laoyou-api/` 404 记噪声单列）
   - `d_canvas_alive`：画布在、非 0 尺寸
   - `e_hud_sane`：`[data-cash]` 与日期文本可读、不是 `NaN`
   - `f_shot`：三张截图落盘（开店 / 打烊单 / 月结或 30 天末态）
   - `g_discriminative`：故意把自动操作停掉（如 `--mutate` 设 `__autoplay` 不调用 / 或点错按钮）⇒ `a_reached_day30` 必红
4. 回执里写：WebKit 版本号、耗时、跑到第几天、每日耗时、卡点（若有——例如 Safari 下某选择器/某事件不响应，那是真发现，记缺口 **P1170–P1179** 并在文档写清复现步骤）。

## 二、硬边界

- 只许写：`tools/gate/mb48c_webkit_run.py`、`docs/批MB48c-WebKit全流程-2026-12-15.md`、`game/data/evidence/mb48c-2026-12-15/`。
- **产品代码 0 行**（`git diff --stat -- game/src game/index.html` 必须空）。
- 不许：动 `docs/ACCEPTANCE.md`、`.junshi/ledger.md`、`runs/mb48/**`、别的探针；commit / push / deploy；`session_create`；不跑替身；不跑 `eye_gate` / `ai_gate` / `playthrough_gate`。
- 跑完如有老证据目录被覆盖：`git checkout -- game/data/evidence` 还原，只留 `mb48c-2026-12-15/`。
- 遇环境卡点（起不来、WebKit 装不上）**5 分钟内报主窗**，别闷头重试。

## 三、回执五段（缺段打回）

1. 这批做了什么（文件 + 行号）
2. 一句话是什么
3. 数字怎么动（天数 / 耗时 / 每日耗时 / pageerror 条数）
4. 探针多少（逐项 + `g_discriminative` 红样原文）
5. 还剩什么 + 下一步建议 + **一条我不放心的读数**

回信：原生 `session_send` 回主窗（派活时现查别名）。
