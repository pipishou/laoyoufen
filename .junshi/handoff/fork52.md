# 任务书 · 第四十七批 MB27′ · 副窗2（fork52 / `batch/mb27-ledger-fit`）

> 你只干这两条：**P997（账本展开 930 px 超出 800 视口）+ P998（重载后收回 5 条没有任何说明）**。

## 一、开工三读

```
1. AGENTS.md
2. docs/ACCEPTANCE.md §五（P997 在 `:568`、P998 在 `:569`）
3. .junshi/ledger.md 最后三行（末行 = 行 221）
```

开工自检三段式，回报三行。你的工作树是 `.agents\worktrees\fork52`，分支 `batch/mb27-ledger-fit`（起点 `70a5520`），旧树已回收勿引用。

## 二、缺口原文

- **P997**：账本展开 12 条时面板 930 px 超出 800 px 视口，要滚｜判据：**12 条展开在基准视口内不滚，或段尾提示「下面还有 N 条」**｜备注：改布局要连带重跑 `framediff` / `eye_gate`。
- **P998**：账本展开态重载后收回 5 条且没有任何说明｜判据：**存进 settings 或重载后提示一次**｜备注：**是否新增存档字段要拍板**。

> **P998 已拍板（主窗 2026-12-11）：不进存档。** 展开态是「这一次看账本的姿势」，重载收回 5 条是预期行为。你要做的是**重载后给一句说明**（一次性提示即可，`sessionStorage` 或模块级「已经提示过」都行），**不许往 `venue` / `settings` 里加字段**。

## 三、现状锚点（已核）

- `game/src/ui/panels/ledger.ts:12 const LEDGER_COLLAPSED = 5;`、`:14 const LEDGER_LOG_LIMIT = 20;`、`:16 let moreShown = false;`、`:19 ledgerMoreShown()`、`:23–:25 toggleLedgerMore()`。
- `:91 function streetLogSec(s: GameState)`：`:92 shown`、`:93 limit = moreShown ? LEDGER_LOG_LIMIT : shown`、`:102` 行模板、`:111 rest`、`:112 head`、`:113–:116` 的 `data-evlog-more data-act="ledgermore"` 两种文案、`:119` 段容器 `data-evlog`。
- 读数（MB26′ 实测，1280×800 · 12 条）：收起 5 行高 566 px → 展开 12 行高 **930 px**（视口 800）。
- 面板外壳：`game/src/ui/panels.ts` 的账本 key 已是整份日志指纹（别动）；面板滚动容器在 `game/src/ui/panels/panels.css`（先读再改）。

## 四、怎么做（建议路径）

1. 先量：12 条展开时**逐行高**、段高、面板可用高度（`pane` 的 `clientHeight`），把 930 怎么来的算清（每行多少 px、提示行多少 px）。
2. P997 选一条路并写清理由：
   - **A：限高 + 段内滚动**（`max-height` 由面板可用高度推导，段内 `overflow-y:auto`，滚动容器加 `tabindex=0` 与可见滚动条）；
   - **B：分页**（每页 5 条 + 「下一页」—— 要新 `data-act`，**接线不在你手上**，选它就在回报里写「要主窗接线」）；
   - **C：段尾明写**「下面还有 N 条，往下滚」（视口内可滚，不再追求「不滚」）。
   判据只认「12 条展开在基准视口内不滚 **或** 段尾给出 N 条提示」，A 和 C 都能过，B 也能过但要接线。
3. P998：重载回 5 条时在段首加一句「重载后从最近 5 条看起（展开状态不存档）」，**只出现一次**（记在 `sessionStorage`），并给探针一个「第二次进入不再出现」的判据。

## 五、文件所有权

- 可改：`game/src/ui/panels/ledger.ts`、`game/src/ui/panels/ledger.test.ts`、`game/src/ui/panels/panels.css`（只许账本段相关选择器，改前 `grep` 确认那些选择器只账本用）。
- 可建：`game/tools/mb27b.test.ts`、`tools/gate/mb27b_probe.py`、`docs/账本展开适配MB27′-2026-12-12.md`、`game/data/evidence/mb27b-2026-12-12/`。
- **禁改**：`game/src/ui/hud.css`、`game/src/ui/hud.ts`、`game/src/ui/dayNote.ts`、`game/src/ui/panels.ts`（缓存键）、`game/src/sim/**`、`game/src/main.ts`、`game/src/ui/panels/dispatch.ts`、`.junshi/ledger.md`、`docs/ACCEPTANCE.md`。

## 六、硬约束

1. 端口 **4249**（`npx vite preview --port 4249 --strictPort`，URL `http://localhost:4249/`）。不许碰 4346 / 4247。
2. **不 commit、不 push、不 build、不跑 eye/ai/playthrough/framediff/替身**。
3. 不许新增存档字段（P998 已拍板）；不许改账本缓存键的语义。
4. 判据先写、后动手；每条要有判别力（把改动注回去要变红）。
5. 只做这两条，别顺手改别的。

## 七、必跑命令

```
cd .agents/worktrees/fork52/game
npx tsc --noEmit
npx vitest run --no-file-parallelism src/ui/panels/ledger.test.ts tools/mb27b.test.ts
cd ..\..
python -X utf8 tools/gate/mb27b_probe.py --url http://localhost:4249/    # 全 true
```

## 八、坑

- 账本页签在 375 宽要横向滚动，Playwright 判「不可见」会超时 ⇒ 切页签用 DOM `click()`，等 450 ms。
- 面板按键缓存：**切走页签会 `delete keys[tab]`**，切回来重画；注入状态前先切走再切回。
- `python -X utf8 -c` 在 PowerShell 必坏 ⇒ 落 `.py` 文件跑。
- 你的探针若用 `--commit`，只认你自己那次提交。

## 九、九格交付

1. 判据（两条各一行）｜2. 改前读数（930 的逐项拆解）｜3. 改了什么（逐文件逐段）｜4. 单测（文件名 + 例数）｜5. 探针（项数 + 全 true 输出）｜6. 真界面读数（1280×800 与 375×667 各一张 + 数字）｜7. 新缺口（**P1003 起**，带「判据 / 为什么现在不做」）｜8. 复现命令｜9. 还剩什么 + 下一步建议

> 新缺口号段：**P1003–P1006**。
