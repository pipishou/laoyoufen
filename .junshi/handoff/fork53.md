# 任务书 · 副窗3（fork53 / `batch/mb26-ledger`）· 批 MB26′ · 账本两件

> 树：`.agents\worktrees\fork53` · 分支 `batch/mb26-ledger` · 起点 `03cf094`（= main HEAD）
> 端口：**4251**（`npx vite preview --port 4251 --strictPort`，只听 IPv6，URL 写 `http://localhost:4251/`）
> 回信：`cs_dM0g00RHUY`；**不 commit、不 push、不 build、不跑 eye/ai/playthrough/framediff/deploy/替身**
> 你负责的两条：**P983 / P984** · 新缺口号段从 **P995** 起

## 一、三读（先做，再动手）

1. 仓库根 `AGENTS.md`（尤其「面板缓存键」那条 —— 已踩 21 次）
2. `docs/ACCEPTANCE.md` §五 的 P983 / P984 两行
3. `.junshi/ledger.md` 末两条（行 219 / 行 220）
4. **必读** `docs/日历反算与账本历史MB25′-2026-12-11.md`（上一批你自己那份）与 `docs/横屏字号与底栏收起MB24′-2026-12-10.md` 的账本节

## 二、两条缺口的原文与判据

| 编号 | 原文 | 判据（做完算过） |
| --- | --- | --- |
| **P983** | 账本缓存键含月/日与展开态，但没含日志内容总量 | 日志**增删**（不是改内容）时账本必重画：key 里加进「日志条数与首末条指纹」，并有真界面判据 —— 注入一条日志后**不清缓存**直接重渲染，面板必须换字 |
| **P984** | 账本展开态切页签后丢失（不持久化） | 展开 → 切到别的页签 → 切回，**仍是展开态**；并且这个状态**不进存档**（重载页面回到收起，这是设计选择，写进文档） |

## 三、现场锚点（`03cf094` 实测）

- `game/src/ui/panels/ledger.ts`：`streetLogSec` 在 `:67` 附近；`const shown = 5;` 在 `:68`；`.slice(0, shown)` 在 `:74`；`data-evlog-more` 在 `:91`；上一批新增的 `ledgerMoreShown()` / `toggleLedgerMore()` 与模块级 `moreShown` 在同一文件。
- `game/src/ui/panels.ts` 账本 key 一行（`ledgerHtml` 那个 renderX 的 key）：上一批追加了 `|${s.month}:${s.day}|${ledgerMoreShown() ? "all" : "some"}`。
- 上一批探针：`tools/gate/mb25d_probe.py`（18 条，含 `--commit` 模式）；你新写 `tools/gate/mb26d_probe.py`、`game/tools/mb26d.test.ts`。

## 四、怎么做（建议顺序）

1. **先写量尺脚本，把 P984 的现状量出来**：模块级 `moreShown` 理论上切页签不该丢 —— 若实测**不丢**，说明这条缺口的原判断不成立，你要写出证明（截图 + 读数），再把它改成「已核实不成立」并记一条新缺口（例如「展开态不持久化」是另一回事）。**结论是什么就写什么。**
2. **P983**：key 里补日志指纹（条数 + 首条 `day:title` + 末条），改完注入一条日志做「不清缓存重渲染」判据。
3. 若 P984 实测确实丢：找出是谁在重画时重置了模块状态（大概率是 `panels` 每次重建模块或 `moreShown` 被别处覆盖），修成「切页签保留、重载归零」。
4. 展开态**不进存档**这条要写成断言（`game/src/sim/save.ts` 里不许出现 `moreShown`）。

## 五、文件所有权（越界 = 主窗会打回）

- **只许改**：`game/src/ui/panels/ledger.ts`、`game/src/ui/panels/ledger.test.ts`、`game/src/ui/panels.ts`（**只许账本那一行的 key**）、`game/tools/mb26d.test.ts`、`tools/gate/mb26d_probe.py`、`docs/账本两件MB26′-2026-12-11.md`、`game/data/evidence/mb26d-2026-12-11/**`
- **禁改**：`game/src/sim/**`、`game/src/ui/dayNote.ts`、`game/src/ui/guide.*`、`game/src/ui/hud.css`、`game/src/main.ts`、`game/src/ui/panels/dispatch.ts`、`game/src/ui/panels/types.ts`
- 新缺口号段 **P995–P998**

## 六、硬约束

1. 本次任务在当前会话内完成；需要并行时回报请求，由主窗统一开窗，不得自行 `session_create`。
2. 不 commit、不 push；改完贴 `git status --porcelain`。
3. 不跑 `build` / `eye_gate` / `ai_gate` / `playthrough_gate` / `framediff_probe` / `deploy` / `probe:standin`。
4. 五门里你只跑：`npx tsc --noEmit`、`npx vitest run --no-file-parallelism src/ui/panels/ledger.test.ts tools/mb26d.test.ts`、你的探针 + `mb25d_probe` 复跑。
5. 数值纪律：只碰账本显示 ⇒ **四种子必须逐位不变**（121 817 / 157 120 / 152 490 / 119 529）。

## 七、必跑命令

```powershell
cd D:\项目\REA\REA\重构\老友粉店\.agents\worktrees\fork53\game
npx tsc --noEmit
npx vitest run --no-file-parallelism src/ui/panels/ledger.test.ts tools/mb26d.test.ts
Start-Process npx.cmd -ArgumentList 'vite','preview','--port','4251','--strictPort' -WindowStyle Hidden -PassThru
cd ..; $env:PYTHONPATH='tools\gate'
python -X utf8 tools\gate\mb26d_probe.py --url http://localhost:4251/
python -X utf8 tools\gate\mb25d_probe.py --url http://localhost:4251/ --commit 03cf094
```

## 八、坑表

- `python -X utf8 -c "…"` 必坏 ⇒ 落 `game/.tmp_*.py`（收尾自己删）；`Set-Content -Encoding utf8` 会加 BOM。
- 面板按页签缓存 HTML（`keys[current] !== key` 才重画）：**只改显示不改进 key ⇒ 界面不重画**（已踩 21 次）。
- 375 宽时页签条要横向滚动，Playwright 判「不可见」会超时 ⇒ 用 DOM click。
- 探针里量完要**还原**（`display:none` 量，别 `remove()` —— 上一批踩过，删了节点提示再也回不来）。
- `mb25d_probe` 的 `--commit` 模式判「只有本窗那次提交动过」，工作树必须干净。

## 九、九格交付（回信就按这九行报）

1. 这批做了什么（P983 / P984 逐条；P984 若证伪，写清「原判断不成立」的读数）
2. 一句话是什么
3. 数字怎么动的（日志条数 / 面板高度 / 切页签前后状态）
4. 探针多少条、多少 true
5. 单测多少例、rc 多少
6. `npx tsc --noEmit` rc + `git status --porcelain` 全文
7. 还剩什么（P995–P998：判据 + 为什么现在不做）
8. 下一步建议
9. 需要主窗配合的事
