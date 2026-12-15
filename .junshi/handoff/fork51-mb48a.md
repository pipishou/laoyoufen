# fork51 · MB48a′ 任务书（上线试玩就绪 · 坏档不静默覆盖 + 玩家反馈入口）

> 派给：副窗1（老友粉模拟器-副窗，原生别名派活时现查）
> 工作树：`D:\项目\REA\REA\重构\老友粉店\.agents\worktrees\fork51`（旧树已回收勿引用；当前 detached，请 `git switch -c batch/mb48a-badsave origin/main` 自 `401191b1` 新建分支）
> 端口：dev **4249**、preview **4251**；收工不留端口
> 状态：**可开工**（2026-12-15 主窗发放）
> 并行：副窗2（fork52）改字体/首屏/CSS（`ui/pixel.css`、`ui/fonts/*`）、副窗3（fork53）只加 WebKit 探针 —— **你不要碰 `ui/pixel.css`、`ui/fonts/**`、`tools/gate/mb48c_webkit_run.py`**；`ui/hud.ts` / `ui/hud.css` 归你

---

## 一、两件（缺一不算完）

### 1. 坏档不许静默覆盖（P1038，G3）

现状：`game/src/main.ts:136` `const raw = localStorage.getItem(SAVE_STORAGE_KEY)`，解析/校验失败后直接走新档流程、且新档会在同一 key 上覆写 —— 玩家零提示，原档没了（P3-01 的证据：坏 JSON → 零提示回选铺面，键长 5235→5229 B）。

要做（顺序不许倒）：
1. 读档失败（JSON 非法 / `parseSave` 校验失败 / 版本不认，三种都算）时，**先把原始字符串原样备份**到 `laoyou.save.v4.bad`（若已有同名，追加序号或时间戳，不覆盖旧备份），再走新档流程。
2. 首屏给一条看得见的提示（复用现有 toast/modal 写法，别新造一套）：说人话「上次的存档读不进来，原件已留了一份」，并给一个「导出这份存档」按钮（≥44px，手机可点，下载内容就是备份的原文）。
3. 备份键不出现在正常存档/导出/导入链路里（`save-io.ts` 的导出、`serialize()` 不许碰它）。
4. 正常档（合法）走原路径：字节、行为、零提示，全部不变。

判据：
- 单测（新建 `game/tools/mb48a.test.ts`）：三种坏档各一条（提示文案 + 备份键内容等于原文）+ 合法档一条（不写备份键、不出提示）。
- 探针 `tools/gate/mb48a_probe.py`（Playwright，dev 4249）：写坏 JSON 进 `laoyou.save.v4` → reload → 断言（a）提示可见（b）`laoyou.save.v4.bad` 存在且等于原文（c）点「导出这份存档」能触发下载（download 事件文件名/内容对上）（d）revert 修复后该判据必红（消融自证）。
- 合法档路径零变化（正常进店流程跑一遍不出现提示）。

### 2. 玩家反馈入口（G5）

现状：导出试玩记录/上传只有 `Shift+E` / `Shift+U`（键盘），手机玩家够不到；`prefsWrap` 设置弹窗在 `game/src/ui/hud.ts:810` 起，里面已有「导出存档 / 导入存档」（`hud.ts:174` 一带）。

要做：
1. 设置弹窗里加一枚大按钮「导出试玩记录」（≥44×44，调 `downloadPlaytest()`），时间/字节以实测为准；
2. 「导出存档」与它并排或上下挨着，两枚都要 ≥44px 高；
3. 加 3–4 行「试玩须知」：这是试玩版；遇到怪事请点上面「导出试玩记录」把文件发回；试玩记录会匿名上传（与 `telemetry.ts` 实际上传行为一致，别写过头）。文案不许出现别的作品名（copy_gate）。
4. 键盘快捷键保留不动。

判据：
- 探针（同 `mb48a_probe.py`）：375×667 打开设置 → 量两枚按钮 rect（h ≥ 44）→ 点「导出试玩记录」→ download 事件发生、文件 JSON 可解析且含 `days` 数组 → 截图落 `game/data/evidence/mb48a-2026-12-15/`。
- `npx tsc --noEmit` = 0；`npx vitest run --no-file-parallelism` 全绿（用例数 ≥ 2065）。

## 二、硬边界

- 只许写：`game/src/main.ts`、`game/src/sim/save-io.ts`、`game/src/ui/hud.ts`、`game/src/ui/hud.css`、可新建 `game/src/ui/playtest.ts`（如要抽公共）、`game/tools/mb48a.test.ts`、`tools/gate/mb48a_probe.py`、`docs/批MB48a-坏档提示与反馈入口-2026-12-15.md`、`game/data/evidence/mb48a-2026-12-15/`。
- **不许碰**：`game/src/sim/customer.ts` / `sim/score.ts` / `sim/beat.ts` / `data/beat.ts` / `data/score-table.ts` / `sim/standin.probe.ts`（四种子必须逐位不变：营收 124 013 / 153 095 / 152 470 / 112 108，现金 605 758 / 477 551 / 561 822 / 454 827；主窗收口时跑替身认账，本批你不跑替身）。
- 不许：动 `ui/pixel.css`、`ui/fonts/**`、`docs/ACCEPTANCE.md`、`.junshi/ledger.md`、`runs/mb48/**`；commit / push / deploy；跑 `eye_gate` / `ai_gate` / `playthrough_gate`；`session_create`。
- 老探针会覆写别批已提交的证据：跑完 `git checkout -- game/data/evidence` 还原，本批证据只落 `mb48a-2026-12-15/`。
- 新缺口号：**P1150–P1159**（超了写进回执让主窗定号）。

## 三、回执五段（缺段打回）

1. 这批做了什么（文件 + 行号）
2. 一句话是什么
3. 数字怎么动（vitest 用例数、按钮 rect、备份键字长）
4. 探针多少（逐项 + 消融红样原文）
5. 还剩什么 + 下一步建议 + **一条我不放心的读数**

回信：原生 `session_send` / `session_reply` 回主窗（派活时现查别名）。
