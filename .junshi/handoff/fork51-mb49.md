# fork51 · MB49′ 任务书（上线前必补 · 手机玩家的试玩反馈入口）

> 派给：副窗1（老友粉模拟器-副窗，原生别名派活时现查）
> 工作树：`D:\项目\REA\REA\重构\老友粉店\.agents\worktrees\fork51`（旧树已回收勿引用；从 `origin/main` 新建 `batch/mb49-playtest-entry`，基线 `4847f89b`）
> 端口：dev **4253**、preview **4249**；收工不留端口
> 状态：**可开工**（2026-12-15 主窗发放）
> 并行：副窗2（fork52）改首屏加载（`vite.config.ts` / `src/main.ts` 的拆包）；副窗3（fork53）改价格弹性（`sim/customer.ts` 等 sim 文件）。**你不要碰 `sim/customer.ts` / `sim/price-war.ts` / `vite.config.ts`**；`ui/hud.ts`、`ui/hud.css` 归你。

---

## 一、四件（按优先级；前两件是「外测前必须补」，后两件是「建议做」）

### 1. P1154 手机玩家够得到「上传试玩记录」（必补）

现状：`game/src/main.ts:1401-1403` 每分钟自动 `uploadPlaytest()`（节流在 `sim/telemetry.ts:509-531`：≥10 分钟一次、≥15 分钟才补传、`UPLOAD_MIN_MINUTES` 门槛）；手动催传只有键盘 `Shift+U`（`main.ts:1815`）。设置弹窗（`ui/hud.ts:886-980` 一带）里只有「导出试玩记录」，**没有上传入口、也没有上传状态**。

要做：
1. 设置弹窗加一枚 ≥44px 的「上传试玩记录」按钮，调 `uploadPlaytest(true)`（`force` 语义已存在）；结果用现有 `role=status aria-live=polite` 的那条结果面念出来（成功：`已上传（编号 xxx）`；失败/离线：说人话「没传上去，之后联网会自动补」并显示 `uploadPending()` 原因）。
2. 同步显示**当前自动上传状态**一句人话（例如「会自动匿名上传；上次没传成功：offline」/「已自动上传」），不许撒谎：读 `uploadPending()` 与 `telemetry.ts` 实际行为（`UPLOAD_MIN_MINUTES` / `UPLOAD_EVERY_MS` / `UPLOAD_STEP_MINUTES`）。
3. 不改变自动上传的节流/门限；`Shift+U`/`Shift+E` 保留不动（`main.ts:1811-1816`）。
4. 按钮 ≥44×44 屏幕像素（三档 375×667 / 393×844 / 1440×900 都量）。

判据：
- 单测 `game/tools/mb49.test.ts`：`uploadPlaytest(true)` 成功 / 失败两种结果文案各一条；`uploadPending()` 非空时状态句含原因。
- 探针 `tools/gate/mb49_probe.py`（Chromium，dev 4253，mock `/laoyou-api/playtest` 路由使 200 / 500 各一次）：点按钮 → 状态面文案正确；按钮 rect h≥44；默认（无 mock）下页面照样能开。
- 消融：把按钮去掉再跑 ⇒ `a` 必红。

### 2. P1153 「试玩须知」在 375×667 是否首屏可见（必补）

现状：`ui/hud.ts:887` `<div class="prefnotes" data-playtest-notice>` 四行试玩须知放在设置弹窗里；MB48b 只量了 `textContent`，**没量 375×667 下是否在首屏可视区**。

要做：
1. 先量：375×667 打开设置 → 取 `[data-playtest-notice]` 的 rect，看它在弹窗可视区内还是被滚出（记 `offsetTop` / 弹窗 `scrollTop` / 可视高度）。
2. 若被滚出：只许最小改动让它可见或加一行指引（例如把须知块挪到弹窗上部、或加「往下还有：试玩须知」提示）。**不许动弹窗整体布局/字号阶**；改完量 1440×900 与 393×844 不回归。
3. 若本来就在首屏：如实记读数，不改代码（但探针要把这条永久钉住，删一段须知就红）。

判据：探针 `c_playtest_notice_visible` 在 375×667 上给出 rect 与是否 in-viewport；`--mutate`（注掉须知块）必红。

### 3. P1151 坏档「导出这份存档」不是可导入档（建议）

现状：`main.ts:304-309` 导出的是 `laoyou.save.v4` 原文（不是 `save-io` 信封），导回来会被 `checkImportText` 拒。

要做：二选一（回执写明选了哪个与为什么）：
- (a) 在「导出这份存档」按钮旁/提示条上加一句人话：「这是原档文本，用来发给开发者查问题，不是可导入的存档」；或
- (b) 做成能导回（包一层 `save-io` 信封）——只有当坏档能安全还原时才做。
判据：探针/单测钉住那句话（或导回路径）在场；不改变坏档路径既有行为（`mb48a_probe` 仍 12/12）。

### 4. P1152 坏档备份不只看到当下这一份（建议，做不完可放回执）

现状：备份键 `laoyou.save.v4.bad`（`.2`、`.3` … 见 `sim/save.ts` / `main.ts` 的备份逻辑）只在 localStorage，界面只看得到 `.bad` 这份。

要做：设置里给一个最小的「坏档备份」入口：列出存在的备份键（数量 + 每份长度），能逐份下载。**不做清理策略**（那是 P1150 号段外的另一条，另一批做）。
判据：注入 `.bad` 与 `.bad.2` 两份不同内容 → 列表显示 2 份、下载内容逐字节对上；没备份时入口不显示（或写「没有」）。

## 二、硬边界

- 只许写：`game/src/ui/hud.ts`、`game/src/ui/hud.css`、`game/src/main.ts`、可新建 `game/src/ui/playtest.ts`、`game/tools/mb49.test.ts`、`tools/gate/mb49_probe.py`、`docs/批MB49-试玩反馈入口-2026-12-15.md`、`game/data/evidence/mb49-2026-12-15/`。
- **不许碰**：`game/src/sim/customer.ts` / `sim/price-war.ts` / `sim/score.ts` / `sim/telemetry.ts` 的上传逻辑（只许读）/ `sim/beat.ts` / `data/beat.ts` / `data/score-table.ts` / `sim/menu.ts` / `vite.config.ts`（副窗2/3 的活）。
- 四种子必须逐位不变：营收 124 013 / 153 095 / 152 470 / 112 108，现金 605 758 / 477 551 / 561 822 / 454 827（主窗收口时跑；本批**你不跑替身**，替身资源归副窗3 独占）。
- 不许：改 `docs/ACCEPTANCE.md`、`.junshi/ledger.md`、`runs/**`；commit / push / deploy；`eye_gate` / `ai_gate` / `playthrough_gate`；`session_create`（你是副窗）。
- 老探针会覆写别批证据：跑完 `git checkout -- game/data/evidence`（保留自己 slug 目录）。
- 新缺口号：**P1174–P1179**（超了写进回执让主窗定号）。

## 三、回执五段（缺段打回）

1. 这批做了什么（文件 + 行号）
2. 一句话是什么
3. 数字怎么动（vitest 用例数、按钮 rect、须知 rect）
4. 探针多少（逐项 + 消融红样原文）
5. 还剩什么 + 下一步建议 + **一条我不放心的读数**

开工先自检：`pwd; git worktree list; git status -sb; git log --oneline -3`，回报三行。
回信：原生 `session_send` / `session_reply` 回主窗（派活时现查别名）。
