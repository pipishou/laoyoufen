# fork44 · 批 MB21′ 副窗1：营业期动作做厚（P899 / P905 / P906 / P908 / P909 / P910）

你在 `D:\项目\REA\REA\重构\老友粉店\.agents\worktrees\fork44`（分支 `batch/active-shift`，起点 `1c8599c`）里干活。
**主窗口**（`lead`）同时在做 P896 / P897 / P898 / P900 / P907，**另一个副窗**在做 P901–P904（选位深化）、**第三个副窗**在做 P911–P915（新闻与后续事件）。

# 开工三读（不做这三步就动手 = 违规）
1. `D:\项目\REA\REA\重构\老友粉店\AGENTS.md`
2. `D:\项目\REA\REA\重构\老友粉店\docs\ACCEPTANCE.md`（只看 §三 当期数字与 §五 还剩什么）
3. `D:\项目\REA\REA\重构\老友粉店\.junshi\ledger.md` 末三行
再 `skill` 加载 **`game-ui-ux`**（本窗动界面）与 **`laoyoufen-batch`**（批次协议）。

## 一、这六条缺口原文（`docs/ACCEPTANCE.md` §五 表）

- **P899**：替身每分钟都在试开热卖（三个月被「冷却」挡 105,714 次），纯噪音且浪费 CPU。判据：替身只在槽位够时尝试，尝试次数降到个位数量级。备注：改替身要重排四种子。
- **P905**：营业期动作仍只有「开热卖」一个。判据：营业期 ≥3 个动作（加料台加速 / 亲自端碗 / 招呼熟客）。备注：先把第一个做扎实。
- **P906**：替身按热卖按得太勤，但没看时段（高峰前按才有意义）。判据：替身只在高峰前按，四种子可复现。
- **P908**：`onFrenzyManual` 未在主窗接线（替身与 UI 各走一条）。判据：主窗收口成一个入口。
- **P909**：`mb20b_probe` 只伪造状态，没跑真营业（按下去的那一分钟没真的推）。判据：探针真跑一分钟并读到碗数变化。
- **P910**：横屏未量（竖屏 sticky 有守卫，横屏没量）。判据：667×375 / 1440×900 各量一次并按需修。

## 二、现状锚点（主窗实测，别凭记忆改）

- `game/src/sim/frenzy.ts`（265 行）：`FRENZY_*` 常量；`frenzyManualCheck(state)` 返回 `{ ok, block }`（`block` 是「为什么按不了」的中文短语）；`frenzyManualStart(state)` 返回 `{ started }`；门槛 `FRENZY_MANUAL_MIN = 25`（注释写明「60 几乎不可达，采样 300 天槽值 0–9 占 98.7%」）。
- `game/src/ui/hud.ts:34` 一次 import 了 `FRENZY_MANUAL_MIN, frenzyActive, frenzyLeftMinutes, frenzyManualCheck, frenzyManualStart`；`:119-122` 有 `onFrenzyManual?: () => void` 注释；热卖槽 DOM 在 `.frenzy`（`hud.css:1810-1830` 一带）。
- `game/src/sim/standin.probe.ts`（635 行）：`:33` import `frenzyManualCheck, frenzyManualStart`；`:245` 注释「每次想按却没按成的原因分布」；`:294-296` 每分钟无条件 `const fzBtn = frenzyManualCheck(s)` → `manualBlocks[...]` → `if (frenzyManualStart(s).started) manualFrenzies += 1`（**这就是 P899 的 105,714 次噪音来源**）；`:614` 报告行 `· 热卖 ${s.frenzy.count} 次（手动 ${manualFrenzies}${blockText()}）`。
- `game/src/main.ts:969-971` 只有 `s.flow.lastFrenzy` 的 toast；**`onFrenzyManual` 的接线在 hud 的 option 里（`hud.ts:119`）**，你要把它收口成单一入口（P908）。
- 面板缓存键：`game/src/ui/panels.ts` 里 `keys.shop` 现含 `…|perks|fixtures|newsEffect`；**加了状态字段必须同步 key**（本仓已踩 21 次）。
- 探针 `tools/gate/mb20b_probe.py` 39 条（P909 要把它其中一条从「伪造状态」改成「真跑一分钟」）。

## 三、判据（做完之后必须能这样量）

1. **P899**：替身 36 个月 × 4 种子跑完，`manualBlocks` 里「冷却中」这条的次数 **< 100**（现在是 105,714）；`mb21b_probe` 有一条判据钉住「替身先 `frenzyManualCheck(s).ok` 才调 `frenzyManualStart`」。
2. **P905**：营业期 ≥ **3** 个动作（开热卖 + 你要新加的两个：建议「亲自端碗」（立刻出一批碗，当日限次）/「招呼熟客」（当日进店 +X%，耗一次人情或现金））。**每个动作都要：有门槛、有冷却或当日限次、在 HUD 上看得见剩余次数、按下后 `sfx` 有响**。
3. **P906**：替身只在「高峰前」（`minuteOfDay` 落在高峰前 `PEAK_LEAD_MIN` 分钟窗口内）才按热卖，且这个窗口写在常量里、有注释说明为什么。
4. **P908**：UI 与替身都走**同一个** `onFrenzyManual`（或同一个 `frenzyManualStart` 入口），`mb21b_probe` 有一条源码判据：`frenzyManualStart(` 在 `ui/` 与 `sim/standin.probe.ts` 都出现，且没有第二条平行实现。
5. **P909**：`tools/gate/mb21b_probe.py` 里有一条**真营业**判据：起真浏览器 → 按热卖 → 推进 N 分钟 → 碗数/营收真的变了（不是改状态后读字段）。
6. **P910**：667×375 与 1440×900 各量一次热卖槽与三个动作按钮的几何（不重叠、不出屏、≥44 px），读数写进你自己的文档；不合格就修 CSS。
7. 全窗通用：`npx tsc --noEmit` = 0；`npx vitest run --no-file-parallelism` 全绿；四种子**必须变**（你改了替身行为 ⇒ 变了才是对的），四行数字（月均营收 / 日均碗数 / 总流失率 / 期末现金）原样贴进交付。

## 四、文件所有权（只许改这些）

- `game/src/sim/frenzy.ts`（新动作的状态与 API）
- `game/src/sim/standin.probe.ts`（P899 / P906）
- `game/src/main.ts`（动作接线、P908 收口）
- `game/src/ui/hud.ts`（**只改热卖槽与营业期动作那一段**；事件弹窗那一段归第三个副窗，你**一个字都不许动**）
- `game/src/ui/hud.css`（只加/改你那些按钮与横屏规则）
- 新建：`game/tools/mb21b.test.ts`、`tools/gate/mb21b_probe.py`、`docs/营业期动作MB21′-2026-12-09.md`、证据 `game/data/evidence/mb21b-2026-12-09/`、`.junshi/handoff/fork44-DELIVER.md`
- **禁碰**：`game/src/ui/dayNote.ts`、`game/src/sim/customer.ts`、`game/src/sim/news.ts`、`game/src/data/news.ts`、`game/src/data/events*.ts`、`game/src/sim/events.ts`、`game/src/data/slots.ts`、`game/src/sim/slots.ts`、`game/src/ui/panels/**`、`tools/gate/mb20_probe.py`、`tools/gate/mb20b_probe.py`（**P909 的新判据写进你自己的 `mb21b_probe.py`，不去改老探针**）、`docs/ACCEPTANCE.md`、`.junshi/ledger.md`、`deploy/**`

## 五、硬约束

- 只做这六条，**不做别的**；也不许顺手重构。
- **不许跑** `npm run -s build` / `eye_gate` / `ai_gate` / `playthrough_gate` / `framediff_probe` / `probe:standin` 的完整四种子（太重，主窗统一跑）——**但 P899/P906 需要你自己量化替身尝试次数**：用 `npx vitest run --config vitest.probe.config.ts -t 替身` 单种子即可（`-t 替身` 会跑 4 个种子，接受；跑完把四行贴出来）。
- dev server 只用 **4247**（`npx vite --port 4247 --strictPort`，preview 不听 `/src`，你要 dev）。**不许杀 4246 / 4346 / 4249 / 4250 上的进程**。
- **不许 commit、不许 push**，也不许动主检出（`D:\项目\REA\REA\重构\老友粉店\game\...` 只有 worktree 里的那份是你的）。
- 新缺口号段 **P921–P925**，只在 `P905` 之外的真发现上用，用一条少一条。
- 事件弹窗必须暂停时钟这条红线不许破；AI 不产数字。
- 面板/日志里出现的数字必须来自模型，不许手写。

## 六、必跑命令

```powershell
cd D:\项目\REA\REA\重构\老友粉店\.agents\worktrees\fork44\game
npx tsc --noEmit
npx vitest run --no-file-parallelism tools/mb21b.test.ts
npx vitest run --config vitest.probe.config.ts -t 替身        # 记四行 + 手动次数
# dev server（另开一个后台）
npx vite --port 4247 --strictPort
# 回到仓库根
cd ..
python -X utf8 tools/gate/mb21b_probe.py --url http://localhost:4247/   # 由你自己实现，全 true
```

## 七、这台机器的坑（别再踩）

1. `python -X utf8 -c "…中文…"` 在 PowerShell 会被吞 ⇒ 一律写 `game/.tmp_*.py` 再跑。
2. 补丁脚本 `out.replace(anchor, anchor + block)` 是**插在锚点后面**；重复跑会把块插两遍 ⇒ 先 `assert s.count(old) == 1`，或改完立刻 `git diff` 看一眼。
3. `Set-Content -Encoding utf8` 会加 BOM ⇒ 用 `edit`/`write` 工具。
4. 面板缓存键漏字段已踩 21 次：改状态不补 key = 界面不重画且**测试全绿**。
5. 兄弟窗共用 `hud.ts`：只改你那段；`git diff` 里出现事件弹窗那段的改动就说明你越界了。
6. 四种子日志重定向到不存在的目录会「读到上一批的旧日志」（本仓真踩过）⇒ 先 `Test-Path` 再读，或直接用 `cmd /c "... > ..\game\.tmp_standin_mb21b.log 2>&1"`。
7. `git push` 的 stderr 会让 PowerShell 报 exit 1 —— 你不 push，忽略。

## 八、交付九格（回摘要时逐格填）

1. 本窗 commit（**只 commit 到自己的分支**，写清 hash）
2. 六条缺口逐条：做完 / 没做完 + 一句为什么
3. 新增动作的**门槛与代价**表（动作名 / 触发条件 / 当日限次 / 冷却 / 效果数值）
4. `tsc` 读数、`mb21b.test.ts` 例数、`mb21b_probe.py` 条数与真假分布
5. 四种子四行（月均营收 / 日均碗数 / 总流失率 / 期末现金）+ 手动热卖次数 + 被挡次数（改前 105,714）
6. 横屏两档几何读数（P910）
7. 判别力：至少两条「故意改坏 ⇒ 判据变红」的实测读数
8. 新缺口（P921–P925 里用掉的号）+ 建议主窗合并时的注意点
9. 一句话：这批之后，玩家在营业期能做什么（以前只有一件事）
