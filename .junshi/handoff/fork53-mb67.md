# 批 MB67′ 任务书（fork53）· P1272：`ios_probe` 的 `dayfoot_one_line` 在 main 上是红的（cash 与 slots 不在一行，overlapCS −6）

> 派活方：主窗｜日期：2026-12-18｜来源：MB62′–MB64′ 收口时主窗记的缺口（ACCEPTANCE 五·一百·四）：「`ios_probe` 的 `dayfoot_one_line` 在 main `19942706` 上已是红：cash 与 slots 不再同一行（overlapCS −6），判据可能要按现几何重立或查是否真回归——本批未动，待下批」。
> 这是**先查清是不是真回归**的批：查不清就不能靠改判据变绿。

## 〇 工作树与分支

- 工作树：`D:\项目\REA\REA\重构\老友粉店\.agents\worktrees\fork53`（旧树已回收勿引用）
- 起手：`git checkout -B batch/mb67-ios-dayfoot main`（main = `f7d5a178`）
- 端口：dev **4253** / preview **4254**（`--strictPort`，用完自停）
- 只许写：`game/src/ui/hud.css`、`game/src/ui/hud.ts`（只在 dayfoot/打烊单相关段落）、`game/src/ui/hud.responsive.css`（同一段）、`tools/gate/ios_probe.py`、`game/tools/mb67.test.ts`（或改 `ios.test.ts` 里同一条）、`docs/批MB67-打烊单脚一行-2026-12-18.md`、`game/data/evidence/mb67-2026-12-18/`
- 不许写：`game/src/sim/**`、`game/src/main.ts`、别的工作树、`docs/ACCEPTANCE.md`、`.junshi/ledger.md`、`runs/**`、别的批探针
- 四种子逐位不变 **69 889 / 81 324 / 85 613 / 83 044**
- 新缺口号从 **P1283** 起，最多 **P1287**

## 一 现场

- `tools/gate/ios_probe.py:135-149` 量 `.dayfoot` 里的 `.dcash` / `.dslots` / `[data-day-next]`：`overlapCS = min(cash.bottom, slots.bottom) - max(cash.top, slots.top)`，`overlapSB` 同理；`:145` `oneLine = 每个 scrollHeight ≤ clientHeight+1`
- `:486` 判据：`bool(f) and f.overlapCS > 0 and f.overlapSB > 0 and f.oneLine`
- 收口读数时 **12/13**，唯一红就是这条，`overlapCS −6`（一并去查 `overlapSB` 与三件的 rect 原值）
- 消息源：`hud.ts:487-489` `<div class="dayfoot"><span class="dcash">…<b data-day-cash>…</span><span class="dslots" data-invest-slots></span> …`（`[data-day-next]` 是后面那颗「明天继续」）
- CSS 线索：`hud.css:2135` 注释「`.dcash` / `.dslots` / `.daybtn` 必须 nowrap」；`:2138` `.dayfoot`；`:2169` `.dcash`、`:2179` `.dslots`；`:2247-2307` 另一段（含 `.dayfoot .dcash` / `.dslots` / `.daybtn` 覆盖）；`hud.css:1904-1906` 脚注 `.dhint` 在 `.dayfoot` 里。
- **可能相关**：`f314aef4 fix(mb52): 打烊单脚注窄屏改两行网格 - 收工按钮不再掉行（mb28c c_no_regress 回归）`——MB52′ 改过 `.dayfoot` 布局；先 `git show f314aef4 -- game/src/ui/hud.css` 看它改了什么，再判断这条红是「该改动带来的真排行问题」还是「判据按老几何写死了」。

## 二 要求（先定性，再动手）

1. **先复现**：在 main 上跑 `ios_probe`（WebKit，`python -X utf8 tools/gate/ios_probe.py`，看它自己怎么起 preview/URL），记录 `res["dayreport"]["foot"]` 的原始 `cash/slots/btn` rect、`overlapCS/overlapSB/oneLine/height`。
2. **定性**：
   - 若「现金」与「投资槽」真的不在同一行（排版回归，用户看得见）→ 修布局让它回到同一行（或给出新判据 + 为什么这样也行）；
   - 若只是几何变了（例如按钮比文字高，居中对齐后 6px 差）→ 把判据改成按现几何的等价说法（例如「三件同一行 = 纵向中心差 ≤ 阈值」或「三件 top 差」），**要在文档里写清原判据为什么不再成立、新判据怎么同样能抓「掉行」**；
   - 两种都要留「掉行会红」的判别力证据（注入换行/窄宽必红）。
3. 顺便看 `.dhint` 脚注在窄屏两行是否把三件挤掉（MB52′ 是为此改的）——**别把已有的好改动改回去**。
4. 其它 12 条 ios_probe 判据不许降级。

## 三 交付判据

a. `ios_probe` 全绿（13/13，或改判据后条数不减少）
b. 判别力：把 dayfoot 改回两行/给 `.dayfoot` 注入 `flex-direction:column` 时对应判据必红（红样落 `game/data/evidence/mb67-2026-12-18/mutate-red-dayfoot.txt`）
c. 回归：`iphone_flow_probe` 30/30 · `h5_probe` 32 条 ALL PASS · `mobile_probe` 47/47（未合并 MB66′ 扩尺前）
d. 若动了 CSS：`framediff_probe` 30/30（画面变了才重存，写明哪帧）、`mb28c` 的 `c_no_regress` 不退、`mb52 18/18`
e. `tsc 0` · `vitest --no-file-parallelism` 全量 · `build`
f. 四种子逐位不变

## 四 交付物

- 代码/判据改动 + 单测（若改判据或 CSS，须有测试）+ 红样 + `docs/批MB67-打烊单脚一行-2026-12-18.md`（：症状 / 是不是真回归（证据）/ 改了什么 / 判据 / 探针清单 / 新缺口 / 复现）
- 分支 commit（别 push main）
- 回执五段式 + commit sha + 树是否干净 + 端口是否已停

## 五 别做的事

- 不改 `sim/**`、不改 ACCEPTANCE/ledger、不改别的探针
- 别为了变绿直接删判据；改判据必须写「为什么原来那条不再成立」
- 别跨窗、别自建窗
