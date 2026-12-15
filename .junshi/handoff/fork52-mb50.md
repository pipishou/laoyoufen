# fork52 · MB50′ 任务书（上线前必补 · 弱网首屏能点时间 ≤3 s）

> 派给：副窗2（老友粉模拟器-副窗2，原生别名派活时现查）
> 工作树：`D:\项目\REA\REA\重构\老友粉店\.agents\worktrees\fork52`（旧树已回收勿引用；从 `origin/main` 新建 `batch/mb50-firstpaint-split`，基线 `4847f89b`）
> 端口：dev **4252**、preview **4250**；收工不留端口
> 状态：**可开工**（2026-12-15 主窗发放）
> 并行：副窗1（fork51）改 `ui/hud.ts` / `ui/hud.css` / `main.ts`（试玩反馈入口）；副窗3（fork53）改 `sim/customer.ts` 等 sim 文件（价格弹性）。**你不要碰 `ui/**`、`sim/**` 的行为**；`vite.config.ts` 与拆包改动归你。

---

## 一、唯一目标：P1163（IT-07 fail S2 ⇒ 结清）

事实（MB48b 实测，可复跑 `tools/gate/mb48b_probe.py` 与其证据 `game/data/evidence/mb48b-2026-12-15/weaknet-*.json`）：
- 弱网（**150 ms RTT / 1.6 Mbps**，CDP 限速）下首屏「第一个真可点按钮」出现时间 **4.1 s**（4016→4121 ms，MB48b 把字体换子集后反而没变快），门槛是 `first_actionable_ms ≤ 5000`（只够不红）；线上真实手机更慢。
- 瓶颈：首屏 JS 单包 ~572 KB（压缩后）全量下载并执行；首屏只需要选铺面/引导那一小块。
- 本批目标：**弱网 150ms/1.6Mbps 下 `t_action ≤ 3000 ms`（硬门），首屏 JS 传输字节 ≤ 现在的 60%**。

要做（自己选实现，回执写清）：
1. 把首屏不需要的大块（面板 / 账本 / 比赛 / 指南 / 数据表 …）改成动态 `import()` 拆成独立 chunk；首屏只加载启动必需。
2. 确保拆包后**行为完全不变**：选铺面→开张→进店→各面板打开都正常（pageerror 0、无 404、SW 兼容）。
3. 拆包不许改变任何 sim 数值：四种子必须逐位 124 013 / 153 095 / 152 470 / 112 108，现金 605 758 / 477 551 / 561 822 / 454 827；界面像素不许变（帧差 30/30 必须仍 0 px）。
4. `sw.js`：带 hash 的 `assets/*` 是运行时缓存、SHELL 不含它们 ⇒ 新增 chunk 不用改 SW；但你要在 dev 与 preview 上各验一遍 SW 没把新 chunk 挡掉。

判据（新探针 `tools/gate/mb50_probe.py`，接 `probe_watchdog.arm("mb50")`，preview **4250**）：
- `a_weaknet_t_action`：CDP 限速 150ms / 1.6Mbps，`t_action ≤ 3000 ms`（贴原始读数 ms 前后对比）；
- `b_first_screen_js_bytes`：首屏加载的 JS 总字节（encodedDataLength）≤ 改前 60%（写死绝对上限与实测对比）；
- `c_chunks_loaded`：第一屏网络请求里出现 ≥1 个懒加载 chunk（列出文件名）；
- `d_lazy_panel_works`：点开账本/配方至少两屏，打开后 pageerror 0、内容渲染出来（证明拆包后按需加载真生效）；
- `e_no_pageerror`：整条 0；
- `f_mutate_red`：把动态 import 改回静态 import（只改源码，重新 build 跑）⇒ `a` 或 `b` 必红（把红样贴进回执）；
- `g_tree`：`LAOYOU_EXPECT_BRANCH` 可注入（不写死分支）。
探针证据落 `game/data/evidence/mb50-2026-12-15/`（含 `weaknet-*.json` 与截图）。

## 二、硬边界

- 只许写：`game/vite.config.ts`（或 `game/vite.config.*`）、`game/src/main.ts`（只做拆包/懒加载与首屏加载顺序）、可新建 `game/src/bootstrap*.ts` / `game/src/bootstrap*.test.ts` 之类的拆包入口文件、`game/tools/mb50.test.ts`、`tools/gate/mb50_probe.py`、`docs/批MB50-首屏拆包-2026-12-15.md`、`game/data/evidence/mb50-2026-12-15/`。
- **不许碰**：`game/src/sim/**`、`game/src/data/**`、`game/src/ui/**` 的视觉/数字（只许被 dynamic import 引用，内容不许改）、`game/src/render/**`；`docs/ACCEPTANCE.md`、`.junshi/ledger.md`、`runs/**`；`tools/gate/mb48b_probe.py`（它是「改前」的读数源，别改它）。
- 不跑 `probe:standin`（替身资源归副窗3）；不跑 `eye_gate` / `ai_gate` / `playthrough_gate`；不 commit / push / deploy；不 `session_create`。
- 老探针会覆写别批证据：跑完 `git checkout -- game/data/evidence`（只保留 `mb50-2026-12-15/`）。
- 新缺口号：**P1180–P1184**（超了回执说明）。

## 三、回执五段（缺段打回）

1. 这批做了什么（文件 + 行号，拆包后 chunk 清单与大小）
2. 一句话是什么
3. 数字怎么动（`t_action` 前后 ms、首屏 JS 字节前后、chunk 数、总包体）
4. 探针多少（7 项逐项读数 + 消融红样原文）
5. 还剩什么 + 下一步建议 + **一条我不放心的读数**

开工先自检：`pwd; git worktree list; git status -sb; git log --oneline -3`，回报三行。
回信：原生 `session_send` / `session_reply` 回主窗（派活时现查别名）。
