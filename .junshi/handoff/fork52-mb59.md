# 批 MB59′ 任务书（fork52）· 直达与紧凑补全：P1218 / P1219 / P1220 / P1221 / P1222

> 派活方：主窗（老友粉游戏 · 主任务窗）｜日期：2026-12-17｜目标：把「去店铺 / 顾客入口」这条线上还开着的 5 条缺口收完
> 形状：存量改造，界面层 + 类型层 + 一个夹具抽取。

## 〇 工作树与分支

- 工作树：`D:\项目\REA\REA\重构\老友粉店\.agents\worktrees\fork52`（旧树已回收勿引用）
- 起手：`git checkout -B batch/mb59-anchor-compact main`（main = `667c0ca5`）
- 端口：dev **4251** / preview **4252**（`--strictPort`，用完自停）
- 只许写：`game/src/ui/panels/types.ts`、`game/src/ui/panels.ts`、`game/src/ui/hud.ts`（仅 P1219/P1220 需要处）、`game/src/ui/hud.responsive.css`、`game/src/ui/panels/shop.ts`（如需）、`game/src/sim/dayNote.ts`（仅当需要给文案加锚点标识）、`game/src/main.ts`（仅 P1218 删断言用，能让就让测试去测 `Panels` 类型）、`game/tools/mb59.test.ts`、`game/tools/mb55.test.ts`（如需改夹具引用）、`tools/gate/mb59_probe.py`、`docs/批MB59-直达与紧凑补全-2026-12-17.md`、`game/data/evidence/mb59-2026-12-17/`
- 不许写：`game/src/sim/**`（除 dayNote.ts 且不许改字符串字面语义）、`game/src/render/**`、别的工作树、`docs/ACCEPTANCE.md`、`.junshi/ledger.md`、`runs/**`、别窗文件（MB58′ 动 `hud.css` / `toast-clock.ts`；MB60′ 动 `sim/clock.ts` / `render/world.ts`）
- 四种子**逐位不变**；不跑替身；SAVE_VERSION 不改
- 新缺口号从 **P1240** 起，最多用到 **P1244**

## 一 五件事现在什么样（主窗 12-17 09:45 读码）

### P1218 `PanelApi.open` 没在类型层开 anchor（就地收窄断言）

- 现场：`game/src/ui/panels/types.ts:125-126`
  ```ts
  export interface Panels {
    open(tab: PanelTab): void;
    ...
  }
  ```
  `game/src/main.ts:298` 现在是 `(p.open as (tab: PanelTab, anchor?: string) => void)("shop", "shop-expand");`；main.ts:296-297 的注释说明「上一行 `p.open("shop")` 的字面被 mb52.test.ts 钉着，所以要就地收窄」。
- 要做：`PanelApi.open(tab: PanelTab, anchor?: string): void`（在 `types.ts`），删掉 main.ts 的就地断言，改成直接 `p.open("shop", "shop-expand")`。**注意 mb52.test.ts 钉了 `p.open("shop")` 的字面**——先读那条断言，能保留字面就保留（例如断言改成仍含 `p.open("shop")` 或直调 anchor 版），若必须改断言的**字面**在回执写明。
- 判据：`grep 'as (tab: PanelTab' game/src/main.ts` 为 0；`tsc --noEmit` 过；`mb52.test.ts` 过（字面改动在回执列明）。

### P1219 `.regsjump` 只写在 `@media (min-height:501px)` 块里

- 现场：`hud.responsive.css` 的 `@media (min-height: 501px)` 块里有 `#topbar .regsjump{display:...}`（批 MB55′ 写的）；`#topbar[data-tight] .stat[data-regs-stat]{display:none}` 之类。**矮横屏（max-height:500px，如 844×390）走 compact 那套规则时，tight 态没有常客/喜好入口。**
- 要做：让 844×390 极端数据下（`data-tight`）也有常客/喜好可点入口。先读 `hud.responsive.css` 里 `@media (max-height:500px)` 整块与 `@media (min-height:501px)` 的 `.regsjump` 规则，别破坏 1440×900（MB55′ 探针）与 576×432 的既有读数（576×432 的 compact 是 mb52 的 `a/b` 读数，1 行日期）。
- 判据：844×390 + 极端数据（常客 15 / 喜好 72/72）下，顶栏上存在可点元素（含 `[data-regs-jump]`），文本含「常客」或「15」；`elementFromPoint` 命中它自己；`tsc` 过。
- **注意**：`mb55_probe.py` 是 1440×900 的；你要新增 844×390 的判据放进 `mb59_probe.py`。

### P1220 只有「去店铺 ↳」接了点名锚点

- 现场：`hud.ts:495` `[data-day-goto-shop]` → `main.ts:298` `open("shop", "shop-expand")`；`panels.ts` 有 `ANCHOR_TOP_PAD=8`、`anchorScrollTop()`、`open(tab, anchor?)`（`:178-182` `pendingAnchor`）；`shop.ts:281` 给扩店段挂了 `data-anchor="shop-expand"`。
- 现状：`dayNote.ts:136` 生成的文案「店铺页的「…」…（第 N/4 步）」只是文字，没有直达按钮；另外打烊单里「最紧要」红框/缺灶位提示等提到「店铺页」的地方也没有入口。
- 要做：**所有提到「店铺页可买」的入口都带锚点**（P1220 判据原话）。范围控制在：打烊单里的「店铺页的…」文案旁边给可点入口（锚到 `shop-expand`，若涉及灶位/别的段，shop.ts 里对应段要有 `data-anchor`）。先读 `game/src/sim/dayNote.ts:120-150`、`hud.ts` 打烊单构造（约 `:440-520`）、`shop.ts` 的分段锚点，再决定加 1 颗「看店铺」或把「店铺页的」变成可点链接。**不要大面积改文案**（dayNote.test.ts 已有 10+ 条字面断言）。
- 判据：打烊单里出现「店铺页的…」时，同一张单上有可点入口（`data-*` 钩子），点了关单并打开店铺页且滚到对应段（`scrollTop > 0`）；`dayNote.test.ts` 旧断言不退（只许加不改字面）。
- 注意：`hud.ts` 的 `[data-day-goto-shop]` 是 MB52′/MB55′ 的，别改坏；MB55′ 的 mb55_probe `a_day_goto_scroll`、`b_anchor` 读数要复跑不退。

### P1221 极端数据夹具内联在探针里，没沉淀成可复用 fixture

- 现场：`tools/gate/mb55_probe.py:279-334` 的 `SET_EXTREME_JS`（或同型 JS 字符串）里内联写 `s.collection.likes = []`、`N=...` 之类极端数据；`game/tools/mb55.test.ts` 没有共用夹具。
- 要做：把夹具抽成一份可复用的数据（建议 `game/tools/fixtures/extreme-topbar.json` 或 `game/src/ui/extreme-fixture.ts`——**要在 `game/` 内让 vitest 能 import**；Python 探针可以读同一个 JSON 或继续用等价 JS 但引用同一常量；若探针侧读 JSON 更麻烦，至少让 TS 测试与探针共用一份 JSON 并由 `mb59.test.ts` 断言 JSON 与 JS 一致）。**要写清放在哪、谁在用**。
- 判据：夹具文件存在、`mb55.test.ts` 或 `mb59.test.ts` import 它、`mb55_probe.py` 的读写不改语义 11/11 不退；回执写清文件路径与行号。

### P1222 图鉴「常客 N 位」只有 title 提示（触屏不可见）

- 现场：`hud.ts:336` 的 `[data-regs-stat]` 有 `title="顾客的酸 / 辣 / 浓 / 淡偏好…"`；`:339` `.regsjump` 有 title。MB55′ 在图鉴页内新增一行「常客 N 位」（在 `panels/collection.ts` 里，先 grep `常客`）。触屏拿不到 `title`。
- 要做：让这个信息在触屏可见——候选：图鉴页那一行显示完整文字；或 `.regsjump` 的说明做成可见副文案（375×667 下不挤爆顶栏）。**选小改：只改图鉴那一行/图鉴页内的说明，不动顶栏宽**（顶栏被 mb52 的 7 例裁切判据钉着）。
- 判据：375×667 下图鉴页能读到「常客 N 位」的可见文本（不是只有 title）；1440×900 不退；mb55_probe 11/11 不退。

## 二 必须不退

- `mb55_probe.py` **11/11**（dev）、`mb52_probe.py` 18/18、`mb27b_probe.py` 18/19（`f_boundary_respected` 红=白名单问题，与本批无关）、`framediff_probe.py` **30/30**（若改到画面，重存并写清）、`mb18.test.ts` 层序。
- `npx tsc --noEmit`、`npx vitest run --no-file-parallelism`（≥225 文件 / ≥2197 例）、`npm run -s build`、`copy_gate.py`、`subset-font.py --check`（缺 0）
- 旧证据被覆盖后 `git checkout -- game/data/evidence`，只留 `mb59-2026-12-17/`

## 三 交付前自检（回执逐条贴数字）

`cd game; npx tsc --noEmit` · `npx vitest run --no-file-parallelism` · `npm run -s build`（build id）· `python -X utf8 tools/gate/mb59_probe.py --url http://localhost:4251/` 全 true（含 `--mutate`）· `mb55_probe` 11/11 不退 · `mb52_probe` 18/18 不退 · `framediff` · `copy_gate` · `subset-font --check` · `git status -sb` 干净、未 commit main、未 push

## 四 回报五段式

① 这批做了什么（文件 + 行号） ② 一句话是什么 ③ 数字怎么动 ④ 探针多少（mb59 真跑 + 消融红样原文 + mb55/mb52 不退 + framediff） ⑤ 还剩什么 + 新缺口（P1240 起，最多 5 个）+ 下一步建议

**你是叶子节点，不要再往下委派。** 做不完就回报做到哪、卡在哪。
