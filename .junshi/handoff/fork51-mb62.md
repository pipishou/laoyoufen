# 批 MB62′ 任务书（fork51）· 未读浮层二段收尾（P1235–P1239）

> 派活方：主窗（老友粉游戏 · 主任务窗）｜日期：2026-12-17｜目标：把 MB58′ 留下的 5 条未读浮层手尾收掉
> 形状：存量改造，只动界面层。

## 〇 工作树与分支

- 工作树：`D:\项目\REA\REA\重构\老友粉店\.agents\worktrees\fork51`（旧树已回收勿引用）
- 起手：`git checkout -B batch/mb62-unread-tail main`（main = `5340250c`）
- 端口：dev **4249** / preview **4250**（`--strictPort`，用完自停）
- 只许写：`game/src/ui/hud.ts`、`game/src/ui/hud.css`、`game/src/ui/toast-clock.ts`、`game/src/ui/guide.css`、`game/tools/mb62.test.ts`、`game/tools/mb58.test.ts`（仅字面同步）、`tools/gate/mb62_probe.py`、`tools/gate/mb58_probe.py`（仅字面同步）、`docs/批MB62-未读浮层收尾-2026-12-17.md`、`game/data/evidence/mb62-2026-12-17/`
- 不许写：`game/src/sim/**`、`game/src/render/**`、`main.ts`、别的工作树、`docs/ACCEPTANCE.md`、`.junshi/ledger.md`、`runs/**`、别窗文件（MB63′ 动 `tools/gate/**` 与 `game/package.json`；MB64′ 动手机适配相关 CSS/探针）
- 四种子必须**逐位不变** 69889 / 81324 / 85613 / 83044；不跑替身；SAVE_VERSION 不改
- 新缺口号从 **P1256** 起，最多用到 **P1260**

## 一 五件事现在什么样（主窗 12-17 读码）

背景：`hud.ts` 里未读浮层是 MB54′/MB57′/MB58′ 三批叠出来的；当前相关位：
- `hud.ts:42-45` import `unreadCountLabel / unreadCoveredText / unreadLiveText / unreadMarkText`
- `hud.ts:721 get 738` `bindUnreadEsc / unbindUnreadEsc`
- `hud.ts:745 unreadSigOf(texts, covered)`；`:747 renderUnreadRows(texts, covered)`（每行 `row.setAttribute("aria-expanded","false")`）
- `hud.ts:779-781` 标记文案：`unreadBtn.textContent = unreadMarkText(n, unreadCovered)` / `aria-label` 用 `unreadCountLabel(n)` / live 用 `unreadLiveText(n)`
- `hud.ts:797-814` 点开后 `renderUnreadRows(unreadNewestFirst(texts), unreadCovered)` + `unreadViewSig`
- `hud.ts:849-850` 点条目切换 `aria-expanded`
- `toast-clock.ts:96-115` 附近的 `unreadCountLabel(n)` / `unreadLiveText(n)` / `unreadMarkText(n, covered)`

### P1235 浮层重画会把已展开条目收起

- 现状：`renderUnreadRows` 每次重画都把每行 `aria-expanded` 写成 `false`；MB58′ 的 live 重画（`unreadSigOf` 变了就重画）一发生，用户刚点开的长文就被收起。
- 要做：重画时保住已展开的条目（按稳定 key，比如文本或 index-of-text；注意重复文本）。`renderUnreadRows` 重画后仍 `aria-expanded=true`、`white-space: normal`。
- 判据：开浮层 → 点开一条长文 → 再触发 1 条新 toast（列表重画）→ 那条仍展开、仍可读全文；新来的那条按默认折叠。

### P1236 读屏听不到「还有 N 条被覆盖」

- 现状：`unreadCountLabel(n)` 只念「新消息 N 条，点开看」、`unreadLiveText(n)` 只念「新消息 N 条」——被覆盖数只在**视觉**上（标记文案 & 浮层说明）。
- 要做：`covered > 0` 时把「还有 M 条被覆盖」也念出来（`aria-label` 与 `aria-live` 都要）；`covered === 0` 时**文案保持不变**（不改旧读法）。
- **注意字面**：`mb58_probe.py` 的 `p1217_covered` 断言 `aria='新消息 3 条，点开看'` / `live='新消息 3 条'`（在 covered=1 的场景下）——改了文案就要同步改它和 `mb58.test.ts` 的断言；**在回执里逐条列出你改了哪些旧字面**，语义不变。
- 判据：连发 4 条（covered=1）→ aria-label 与 live 文本都含「1 条被覆盖」。

### P1237 展开态只量了 375×667

- 现状：mb58 的 `p1230_375_long_text` 只量了 375 的展开态，`p1230_1440_default` 只量了 1440 的默认态；768×1024 展开态、「展开时列表实时重画」组合没量。
- 要做（写进 `mb62_probe.py`）：
  - 768×1024 / 1440×900 下放长文 → 点开 → 全文可读、不裁（`scrollWidth<=clientWidth` / `scrollHeight<=clientHeight` 或可滚）；
  - 任一视口：展开着再来一条 → 展开还在（配合 P1235）。
- 判据：三视口都过。

### P1238 `guide.css` 的 `.guide` 还是字面 z-index 72

- 现状：`hud.css` 已迁 `--z-*` token（MB58′），但 `game/src/ui/guide.css` 的 `.guide` 还是字面 72（`--z-guide:72` 只是对照值）。
- 要做：把 `guide.css` 的层值改成 `var(--z-guide)`（检查该文件里还有没有别的 z-index 字面值要一并迁；先 `grep -n "z-index" game/src/ui/guide.css`）。
- 判据：`guide.css` 里 `.guide` 的 z-index 用 `var(--z-guide)`；运行时计算值仍 72（`mb18.test` 层序 / `mb18_probe` 过）。

### P1239 Esc 按需监听没做「重复挂载 / 残留监听 / 与面板 Esc 先后」的单测

- 现状：MB58′ 把 Esc 改成 `bindUnreadEsc/unbindUnreadEsc` 按需挂摘，但只量了单页一次开合；`mountHud` 重复挂载、旧实例残留监听、与面板自身 Esc 监听的先后顺序没有单测。
- 要做：`mb62.test.ts` 补用例（用 Node 环境下的轻量 fake DOM 也行 —— 先看 `mb58.test.ts` / `mb57.test.ts` 怎么在 Node 里测的；如果 Node 环境做不了 DOM，就用「源码断言 + 纯函数」或最小 fake；实在测不到就写清并记新缺口）。
- 判据：至少覆盖 ①`bind → unbind` 成对 ②重复 `mountHud` 不会堆监听（`added-removed` 平衡）③浮层开着时 Esc 只关浮层不关面板（已有行为，补断言）。

## 二 必须不退

- `mb58_probe.py` **15/15**（除上面说的字面同步外一项不许少）；`mb57_probe` **25/25**（dev 4249）；`mb54` 21/21、`mb53` 18/18、`mb52` 18/18、`mb55` 11/11、`mb18.test` 层序
- `npx tsc --noEmit`、`npx vitest run --no-file-parallelism`（≥228 文件 / ≥2240 例）、`npm run -s build`、`python -X utf8 tools/gate/copy_gate.py`、`python scripts/subset-font.py --check`（缺 0）
- `framediff_probe.py` 30/30（若画面变了要重存基准并写清）
- 旧证据被覆盖后 `git checkout -- game/data/evidence`，只留 `mb62-2026-12-17/`

## 三 交付前自检（回执逐条贴数字）

`cd game; npx tsc --noEmit` · `npx vitest run --no-file-parallelism` · `npm run -s build` · `python -X utf8 tools/gate/mb62_probe.py --url http://localhost:4250/` 全 true（含 `--mutate`）· 旧探针复跑 · `copy_gate` · `subset-font --check` · `framediff` · `git status -sb` 干净

## 四 回报五段式

① 做了什么（文件 + 行号） ② 一句话 ③ 数字怎么动 ④ 探针读数 + 消融红样原文 + 旧探针不退 ⑤ 还剩什么 + 新缺口（P1256 起最多 5 个）+ 下一步建议

**你是叶子节点，不要再往下委派。** 做不完就回报做到哪、卡在哪。
