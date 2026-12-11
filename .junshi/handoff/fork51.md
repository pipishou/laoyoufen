# 任务书 · 副窗1（fork51 / `batch/mb26-guide-deep`）· 批 MB26′ · 引导卡几何四件

> 树：`.agents\worktrees\fork51` · 分支 `batch/mb26-guide-deep` · 起点 `03cf094`（= main HEAD）
> 端口：**4247**（`npx vite preview --port 4247 --strictPort`，只听 IPv6，URL 写 `http://localhost:4247/`）
> 回信：`cs_dM0g00RHUY`；**不 commit、不 push、不 build、不跑 eye/ai/playthrough/framediff/deploy/替身**（主窗统一跑）
> 你负责的四条：**P977 / P978 / P979 / P986** · 新缺口号段从 **P987** 起

## 一、三读（先做，再动手）

1. 仓库根 `AGENTS.md`（五门、数值纪律、坑表）
2. `docs/ACCEPTANCE.md` §五 的 P977/P978/P979/P986 四行（`git grep -n "P977\|P978\|P979\|P986" docs/ACCEPTANCE.md`）
3. `.junshi/ledger.md` 末两条（行 219 / 行 220，看上一批 MB25′ 的 P963–P965 是怎么做的）
4. 另外**必读** `docs/引导卡落点稳定MB25′-2026-12-11.md`（上一批你自己那份）——这一批是在它上面继续

## 二、四条缺口的原文与判据

| 编号 | 原文 | 判据（做完算过） |
| --- | --- | --- |
| **P977** | 引导卡避让只量 `getBoundingClientRect`，变形/旋转的容器没算 | 在有 `transform: rotate/scale` 的容器上，引导卡仍不压住它；若实测证明**本来就不会压**，必须写出量尺证明（像 MB23′ 的 P910 那样：`getBoundingClientRect` 已经含 transform），并在探针里留一条可复跑的判据 |
| **P978** | 引导卡「空位」评分只看叠加面积，没考虑视觉重心 | 评分函数纳入「重心/列对齐」项；给 4 张对照截图（评分前 / 评分后），并在探针里钉住「最空但不是最顺眼的那个位置不再被选」 |
| **P979** | 引导卡只在首屏出现，帮助键打开的走另一条路径 | 帮助键打开的卡片与首屏卡片走**同一个** `placeGuide`（源码判据 + 真界面判据各一条） |
| **P986** | 矮屏只量了 667×300，没量 568×320 这类更窄的 | 568×320 上三枚按钮 `elementFromPoint` 全命中、卡片不出视口；并把「支持的最矮视口」写进文档 |

## 三、现场锚点（`03cf094` 实测，抄下来再改）

- `game/src/ui/guide.ts` **32,507 B**：`placeGuide` 在 `:142`；`AVOID_SEL` 在 `:260`（已是「量可见容器」的版本，上一批改过）；`resizeObs` 在 `:283`；收集避让盒在 `:308`；节流重排在 `:360`；`ResizeObserver` 注册在 `:545-548`（观察名单 `["#phone-dock", ...AVOID_SEL]`）。
- `game/src/ui/guide.css` **7,218 B**：矮屏档在文件末尾 `@media (max-height: 340px)`（`.gbody{display:none}` / `.gfoot{flex-wrap:nowrap}` / `.gbtn{min-width:0;flex:1 1 0}`）。
- 上一批的探针：`tools/gate/mb25b_probe.py`（**29 条**）、`game/tools/mb25b.test.ts`；你的新探针写 `tools/gate/mb26b_probe.py`、新测试 `game/tools/mb26b.test.ts`（老的两支不许改口径，除非有硬理由并写进文档）。

## 四、怎么做（建议顺序）

1. **P986 先做**（最便宜、最确定）：568×320 起 preview 量三枚按钮与卡片矩形；若挤不下就再设一档（`@media (max-height: 330px)` 之类），量到全命中。
2. **P979**：先 grep「帮助」/`help`/`data-guide-open` 找到帮助键那条路径，把它的定位调用改成 `placeGuide`；判据要能证明「两条路径同一个函数」。
3. **P978**：把现在「叠加面积最小」的评分换成加权式：面积项 + 重心项（离舞台视觉中心越近越好，或按你实测的构图偏好）+ 列对齐项；给 4 张对照图。
4. **P977**：先写量尺脚本，构造一个带 `transform: rotate(3deg) scale(0.9)` 的假面板，量「`getBoundingClientRect` 是否已经含变换」。**结论是什么就写什么**：含 → 探针留一条「变换容器不压住」的真界面判据 + 文档写清「这条缺口的原判断不成立」；不含 → 换 `getClientRects`/`IntersectionObserver` 并给读数。

## 五、文件所有权（越界 = 主窗会打回）

- **只许改**：`game/src/ui/guide.ts`、`game/src/ui/guide.css`、`game/tools/mb26b.test.ts`、`tools/gate/mb26b_probe.py`、`docs/引导卡几何四件MB26′-2026-12-11.md`、`game/data/evidence/mb26b-2026-12-11/**`
- **禁改**：`game/src/sim/**`（经济）、`game/src/ui/hud.css`、`game/src/ui/dayNote.ts`、`game/src/ui/panels/**`、`game/src/main.ts`、`game/tools/mb25b.test.ts`、`tools/gate/mb25b_probe.py`（要改先回信说明）
- 新缺口号段 **P987–P990**（别用别的号）

## 六、硬约束

1. 本次任务在当前会话内完成；需要并行时回报请求，由主窗统一开窗，不得自行 `session_create`。
2. 不 commit、不 push；改完把 `git status --porcelain` 贴回来。
3. 不跑 `npm run -s build` / `eye_gate` / `ai_gate` / `playthrough_gate` / `framediff_probe` / `deploy` / `probe:standin`（主窗统一跑，跑了会互相打架）。
4. 五门里你只跑：`npx tsc --noEmit`、`npx vitest run --no-file-parallelism game/tools/mb26b.test.ts`、你的探针。
5. 数值纪律：这一批只碰界面几何 ⇒ **四种子必须逐位不变**（121 817 / 157 120 / 152 490 / 119 529）。你若动了 `sim/` 任何一行，就是越界。

## 七、必跑命令

```powershell
cd D:\项目\REA\REA\重构\老友粉店\.agents\worktrees\fork51\game
npx tsc --noEmit
npx vitest run --no-file-parallelism tools/mb26b.test.ts
Start-Process npx.cmd -ArgumentList 'vite','preview','--port','4247','--strictPort' -WindowStyle Hidden -PassThru
cd ..; $env:PYTHONPATH='tools\gate'
python -X utf8 tools\gate\mb26b_probe.py --url http://localhost:4247/
python -X utf8 tools\gate\mb25b_probe.py --url http://localhost:4247/   # 老探针必须仍全 true
```

## 八、坑表（这台机器踩过的）

- PowerShell 里 `python -X utf8 -c "…中文…"` 必坏 ⇒ 落 `game/.tmp_*.py` 再跑（收尾自己删）。
- `Set-Content -Encoding utf8` 会加 BOM ⇒ 一律用 `write`/`edit` 工具。
- preview 只听 IPv6 ⇒ URL 必须 `http://localhost:PORT/`。
- 触屏档量尺必须 `has_touch=True, is_mobile=True, device_scale_factor=1`，否则 `pointer: coarse` 规则全不生效。
- 进店流程抄 `tools/gate/mb15b_probe.py` 的 `ENTER`（`sys.path.insert(0, 'tools/gate')` 后 `import mb15b_probe as M`）。
- 断言「某文件里只有一处 X」时小心合法重复（上一批就被双下划线误伤过）。

## 九、九格交付（回信就按这九行报）

1. 这批做了什么（P977/P978/P979/P986 逐条：改了什么 / 没做什么 / 为什么）
2. 一句话是什么（给玩家听的话）
3. 数字怎么动的（五档几何读数：375×667 / 667×375 / 568×320 / 1024×768 / 1440×900）
4. 探针多少条、多少 true（贴最后一行读数）
5. 单测多少例、rc 多少
6. `npx tsc --noEmit` rc + `git status --porcelain` 全文
7. 还剩什么（P987–P990 逐条写判据与「为什么现在不做」）
8. 下一步建议（下一批你最想先修哪一条）
9. 需要主窗配合的事（例如某条判据要主窗在 main 上复跑）
