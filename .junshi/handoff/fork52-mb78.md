# fork52 · MB78′ 任务书 —— 单操作卡（操作 + 这一碗合一 · 候餐/热卖压成一行 · 浇头一盘一行）

> 副窗2（W2）· 工作树 `D:\项目\REA\REA\重构\老友粉店\.agents\worktrees\fork52` · 分支 `batch/mb78-opcard`（**起点 = 主窗合并 MB77′ 之后的 main**，派活时会再告诉你确切 sha；不要基于旧 `3f1793aa` 开工）
> dev `4251`（`VITE_API_BASE='laoyou-api'; npx vite --port 4251 --strictPort --host 127.0.0.1`）· preview `4252`（`npx vite preview --port 4252 --strictPort`）
> 2026-12-20 · 依据：老板 m19601「A（推荐）两步走实施」+ `docs/设计/视角设计优化-2026-12-20/`（design.json 为设计判定源）+ 上游 MB77′ 任务书 `fork51-mb77.md`

## 0 开工自检

1. 读 `AGENTS.md`、`docs/ACCEPTANCE.md` 顶部当期行、`.junshi/ledger.md` 末 3 行；**加载 `laoyoufen-batch`、`game-ui-ux`**。
2. `pwd; git worktree list; git status -sb; git log --oneline -3` → `git checkout -B batch/mb78-opcard main`；确认 `git log --oneline -5` 里能看到 MB77′ 的提交（`feat(ui): batch MB77'`）。若 main 还没有 MB77′ → 停手回报主窗。
3. 读 `docs/批MB77-HUD瘦身-2026-12-20.md` + `game/.tmp` 之外实际代码：MB77′ 改后的 `hud.ts` 模板（`#topbar` 两行条、`[data-openpill]` 主行动行、`[data-hud-data]` 数据面板）、`hud.css` / `mobile.css`。读 `docs/批MB74-手机主界面重做-2026-12-19.md`（`#cook`/`#float`/`#right`/`#tray` 现在的样子与钩子）。

## 1 一句话

MB77′ 把顶栏瘦了、统计收进「数据」；本批把剩下三块常驻卡再砍：**把并排的 `#cook`（现炒现煮 4 步）和 `#float`（这一碗：味道 68 B / 老友粉 / 详情）合成一张全宽「操作卡」（≤150px：上行 4 步 ≥44×44，下行一句 这一碗 + ≥44×44 的「详情」）；`#right`（候餐/热卖 178.5px）收成一行 ≤48px 状态条「候餐 0/12 · 满意 — · 热卖 0%」，点开才看细节；`#tray`（浇头盘 95px）收成一行 ≤52px、44 高的横滑 chip**。加上 MB77′，360×800 首屏的像素场景要回到 ≥430px（未开门 ≥53.8%）/ ≥482px（营业中 60.3%），首屏可见文字节点 ≤34、可点控件 ≤12。

## 2 判据（360×800 Chromium DSF1；另 375×667、390×844、430×932 复核；全在 `@media (max-width:520px)` 手机档；>520 桌面/平板不变）

| # | 判据 | 口径 |
| --- | --- | --- |
| a | **单操作卡**：手机档只显示一张操作卡（合并后的 `#cook` 或新卡，下称「操作卡」）；`#cook` 与 `#float` 不同时可见；操作卡 `rect.height` **≤150px**（目标 104–140） | 用 360×800 prep 与 open 两态 |
| b | 操作卡上行：「现炒现煮」+ 4 个步骤按钮 `[data-cook-step="0..3"]`（炒料/煮粉/合煮/出餐）**4 枚都可见、每枚可点 ≥44×44、命中自身**；4 枚同一行（y 相同 ±2） | — |
| c | 操作卡下行：「老友粉」或菜名 + 「味道 68 B」（数值来自 state）+ 一行短读（如「等客 · 一碗约 6.0 分」）+ `[data-dish-more]`「详情」按钮 ≥44×44 命中自身 | 文字摘要不得被裁（`scrollHeight ≤ clientHeight+2`） |
| d | 点 `[data-dish-more]` → `aria-expanded="true"`、四维 `[data-tiers]`（4 条）、行情 `[data-market]` 等详情可见（沿用 MB74 的展开卡机制：叠层/原地都行——展开态不得让操作卡永久变高到 >150 以外不可收回）；再点收回 → `aria-expanded="false"`、操作卡高回到 ≤150 | 旧 `[data-total] [data-subs] [data-tiers] [data-market] [data-dish-more]` 钩子保留（挪进合并卡即可） |
| e | `#right` 收起态：**高 ≤52px（目标 48）**，一行显示等宽摘要「候餐 0/12 · 满意 — · 热卖 0%」（数值来自 state：排队数/容量、满意、热卖百分比）；`[data-frenzy-open]`、`[data-shift]` 等动作在展开态可达 | 点一下 `#right`（或 `[data-right-more]` ≥44×44 的可点区）展开细节（候餐名单 `[data-custlist]`、排队/满意/热卖条、按钮）；再点/点别处收起；收起态不显示这些细节且不占位（不是保持 178 高的隐藏） |
| f | `#tray` 收起态：**高 ≤52px**（目标 48），chip 每个 ≥44 高、可横滑（`scrollWidth > clientWidth` 时 overflow-x auto）、`[data-topcount]` 仍显示「n/21」；一行内 | chips 命中、点选加浇头照旧（`[data-top]`） |
| g | **联合验收（与 MB77′ 一起）**：`#game canvas` rect 高 **≥430**（prep）/ ≥482（open），占 800 的 ≥53.8% / 60.3%；首屏可见文字节点 **≤34**；可点控件 **≤12**；`documentElement.scrollWidth ≤ innerWidth`；无害重叠 0（`overlap-allow.json` 白名单外）；toast 同时 ≤1 | 文字节点/可点口径写进探针与文档（照 MB77′ 的 MEASURE）；三档数字都要报 |
| h | 桌面/平板（768×1024、1440×900）与 main 一致：`#cook`/`#float`/`#right`/`#tray` 高与可见性与 MB78′ 前相同 | `hud.css` 新规则包进 `@media (max-width:520px)`；若共享 DOM 用 CSS 对桌面保持原样 |
| i | 聚焦/读屏：新合并卡可点元素都有可读名（文字或 aria-label）；`#right` 摘要行有 `aria-label` 或等价说明；不新增无名字按钮 | — |

## 3 做法建议（实现自由，判据为准）

- **合并**：MB74 里 `#cook`（`.cookttl` + `.cookstage` 4 步 + `.cookbar`）和 `#float`（svg 碗 + `.t1` 老友粉·味道 + `.t2` subs/econ + `.tierrow` + `.mktrow` + `button.dishmore`）。手机档把 `#float` 的「这一碗一行摘要 + 详情按钮」并进 `#cook` 变成第二个 `.row`：**旧 `#float` 在 ≤520 隐藏**（`#float{display:none}` 或把它的节点移进 `#cook`——探针会 `q("[data-dish-more]")` 取第一枚，别留两枚同名可见/可点的）。`[data-dish-more]` 的展开机制（MB74 的 `dishExp` 状态 / `.dishx`？看代码）跟着搬；展开内容位置改成叠在操作卡上方/下方不挤占 canvas（或用 `position:absolute` popover）。
- **`#right`**：新建一个摘要行元素（可点，≥44 高，`role=button` 或 `<button>`，带 `[data-right-more]`/`aria-expanded`）。收起态 `#right` 高度 ≤48–52：只显摘要；展开态（`.open`/`[data-open]`）把原候餐/热卖内容放出来（可 absolute 叠层，不永久膨胀布局）。收不起/抢命中都算红。原 `[data-frenzy-open]`「开热卖」、`[data-shift=serve]`「亲自端碗」、`[data-shift=pull]`「招呼熟客」在展开态可点（≥44）。
- **`#tray`**：padding 收一圈、height 48–52、chips 仍 ≥44 高（可 44）横滑；标题行「浇头 · 点一下加进这碗 左右滑 → 0/21」压成一行（别两行）。
- 关注 `hud.ts` 的 `render`/`renderFast` 缓存 key（**新字段不进 key 界面不重画，踩过 13 次**）与 `layoutOverlays()`/`guide` 的 avoid 盒（`guide.ts` 的 `placeCoach`/`placeGuide` avoid 里若引用了 `#float`/`#right` 的新 rect，照常传）。
- 不改：`game/src/sim/**`、`guide.*`、`panels*`、`docs/ACCEPTANCE.md`、`.junshi/ledger.md`、`runs/`。**不要 `--save-baseline` framediff**（主窗收口统一重存；只需报告哪些状态/视口预期变化：375×667 的 shop 类状态；768/1440 应不变）。

## 4 会牵动的旧钉（先 grep 再说，别盲改）

- `game/tools/mb74.test.ts`（`#cook`/`#float`/`#right`/`#tray` 几何与文案）、`mb52.test.ts`/`mb55.test.ts`/`mb59.test.ts`/`mb64.test.ts`/`mb7.test.ts`（topbar 类，MB77 已处理）；`mb75.test.ts`（配方，不归你）。
- `tools/gate/mb74_probe.py`（88 行：cook/float/right/tray 的 fit、overflow、命中、dish 展开 `dishExp/dishText/tiers==4/market_ok`、dock 更多）、`mb66_probe.py`（命中 5 点 + 拖拽，含 recipe）、`mobile_probe.py`（117 条：tap_floor 等）、`mb52_probe.py`、`mb55_probe.py`、`mb69_probe.py`、`mb72_probe.py`、`mb70_probe.py`、`mb68_probe.py`、`iphone_flow_probe.py`、`h5_probe.py`、`framediff_probe.py`（其状态自造 DOM？只报）。
- 手机档按新设计改断言、保留判别力；桌面档不许变红。vitest 用例数只增不减。

## 5 交付件

1. 代码 `game/src/ui/hud.ts`、`hud.css`、`hud.responsive.css`、`mobile.css`（按需）+ `game/tools/mb78.test.ts`（≥8 例）。
2. `tools/gate/mb78_probe.py`（`probe_watchdog.arm("mb78")`，`--url` 默认 `http://localhost:4252/`，至少 `--mutate merge`（拆回两卡→a 红）与 `--mutate right`（`#right` 恢复 178 高→e/g 红）两档红样）；`game/data/evidence/mb78-2026-12-20/`（360×800 prep/open/详情展开/`#right` 展开 四张、390×844、1440×900）。
3. `docs/批MB78-单操作卡-2026-12-20.md`（开罗对照/改法/判据/读数 before→after/消融/新缺口/复现）。
4. 回归：tsc 0；vitest `--no-file-parallelism`；build ×2（记 build id）；copy_gate ok；`mb78_probe` 全 true；**`mb74_probe` 适配后全过**；`mb77_probe` 全过；`mb66`、`mb65`、`mb69`、`mb68`、`mb70`、`mb72`、`mb75`、`mb76`、`mobile` 117/117、`iphone_flow`、`h5`、`mb52/53/54/55/59/62/27b/40/28c/30` 逐支行数；framediff 只报差。
5. 新缺口 **P1349–P1353**；commit `feat(ui): batch MB78' - 单操作卡（cook+float 合一 · 候餐热卖一行 · 浇头一行）`（不 push）。
6. 回报五段式 + 逐支探针行数 + 预期 framediff 变化清单。
