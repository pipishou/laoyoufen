# fork53 · MB79′ 任务书 —— 配方四子页（调味 / 火候 / 粉型 / 售价 · 一题一页）

> 副窗3（W3）· 工作树 `D:\项目\REA\REA\重构\老友粉店\.agents\worktrees\fork53` · 分支 `batch/mb79-recipe-tabs`（起点 main `6488e0da`）
> dev `4253`（`VITE_API_BASE='laoyou-api'; npx vite --port 4253 --strictPort --host 127.0.0.1`）· preview `4254`（`npx vite preview --port 4254 --strictPort`）
> 2026-12-20 · 依据：老板 m19601「A（推荐）两步走实施」+ `docs/设计/视角设计优化-2026-12-20/03-交付.md` §二·4（表 4-2 配方四子页签）· design.json

## 0 开工自检

1. 读 `AGENTS.md`、`docs/ACCEPTANCE.md` 顶部当期行、`.junshi/ledger.md` 末 3 行；**加载 `laoyoufen-batch`、`game-ui-ux`**。
2. `pwd; git worktree list; git status -sb; git log --oneline -3` → `git checkout -B batch/mb79-recipe-tabs main`（main = `6488e0da`）。
3. 必读：`docs/批MB75-配方面板手机重做-2026-12-19.md`（MB75 刚做的手机配方：`recipeMobileHtml()` + `panels-mobile.css` + 7 个 `details.rfold` + `recipeDesktopHtml()` 桌面版不动）、`tools/gate/mb75_probe.py`（46 项）、`game/src/ui/panels.ts`（`show()`/`renderPane`/`centerTab`/`data-pane` 切换）。本批**只动手机版配方**（`≤520px` 走 `recipeMobileHtml`），桌面 `recipeDesktopHtml()`（1440×900）保持原样。

## 1 一句话

老板原话「点击配方只有左侧长条下滑」「视觉内容还是太复杂和臃肿」。MB75′ 把长页折成 7 个折叠区但仍是一页到底（`modalbody` 3045px = **2.78 屏**，17 个滑杆，首屏 9 个）。本批按 design 表 4-2 把手机配方页改成 **四个子页签（一题一页）**：默认「**调味**」回答「这碗几分？还差哪？」（大分数 68 · B + 「还差 2 分到 70」+ 四维条 + **3 条最相关滑杆** + 「其余 N 参 ▾」折叠）；「**火候**」回答「炒、煮、合怎么控」（三拍 炒料/煮粉/合煮 三条滑杆 + 一行三拍读数说明）；「**粉型**」回答「用什么粉」（整行选项列表，**非滑杆**，+ 当前选中一句）；「**售价**」回答「卖多少合适」（售价滑杆 + 成本/毛利/参考价 一行）。默认页**内容高 ≤1.5 屏**、首屏可见滑杆 ≤3 条。原黄底大块「做这一锅」说明降级为一行 inline 提示（或收进「火候」首次点开时出现一次）。

## 2 判据（360×800 Chromium DSF1；另 375×667、390×844 复核；手机档）

| # | 判据 | 口径 |
| --- | --- | --- |
| a | 配方页顶部有 **4 个子页签**「调味/火候/粉型/售价」：`[data-recipe-sub]`（或你定的等价钩子，写进探针与文档），4 枚都 ≥44×44、可点命中自身；活动子页签有可见选中态且完整在屏内（`scrollLeft` 不必滚，4 枚在 360 宽能一排放下或可横滑但默认选中可见） | 默认打开配方 = 调味 |
| b | **默认「调味」**：`.modalbody`（或实际滚动容器）`scrollHeight ≤ 1.5 × clientHeight`（现状 3045/1094=2.78；目标 ≤1.5）；里面**首屏可见且可拖的滑杆 ≤3 条**（现状首屏 9 条 / 全页 17 条） | 量 `.modal:not([hidden]) .modalbody` |
| c | 「调味」内容：大分数（`[data-scorebig]` 数值来自 state）+ 等级 `[data-grade]` + 「还差 N 分到 70」或「已达标」一行（N = max(0, 70 − 总分的四舍五入)，文案随 state 变；数字不写死）+ 四维条 `[data-rdims]`（4 条）+ 3 条关键滑杆（`data-param` 钩子保留，如「酸笋发酵 / 豆豉量 / 猪骨浓度」具体看 SOUP_DEFS 的真实名字，自选最相关的 3 条并写文档理由）+ 「其余 N 参 ▾」折叠（展开可达其余滑杆） | 3 条关键：默认屏上 `<input type=range>` 可见数 ≤3 |
| d | 「火候」：**三拍** `[data-beat-input="blanch"｜"stir"｜"boil"]`（煸/炒/汤 或 炒料/煮粉/合煮，按现有 `[data-beat-open]` 展开逻辑搬过来）三条 `.beatrange` 滑杆都可见可拖（≥44 高）。**原有的「点 `[data-beat-open]` 开三拍」行为改成切到「火候」子页签**（`[data-beat-open]` 可保留为火候页里的元素或由子页签承担——但见 §4 老探针）；一行三拍读数说明（「煸干水分 · 爆炒 5–6 秒 · 汤 80–100℃」）；原 `[data-beatfold]` 里的 `[data-body="beat"]` 渲染钩子继续喂给 `renderBeatBlock` | 3 条 range 可拖（CDP 触摸）改值生效 |
| e | 「粉型」：粉型选项列表（非滑杆；`[data-noodles]` 内容或等价，整行 ≥44 高可点）≥ 2 个选项可见可点、当前选中高亮 + 一句当前粉型说明；**此页可见 `input[type=range]` 为 0 或仅来自别的控件** | `[data-noodles]`/`[data-noodle…]` 原钩子保留 |
| f | 「售价」：售价滑杆 `[data-price]`（min 6 max 25）+ `[data-pricev]` 数值 + 一行 成本 / 毛利 / 参考价（来自 state/econ，不写死）；可拖改值（CDP 触摸 9→15 生效） | 现有 `[data-price]` 钩子 |
| g | 保留全部渲染钩子（`renderRecipe`/`renderBases`/… 仍能找到它们）：`[data-dishname] [data-scorebig] [data-grade] [data-rdims] [data-rline] [data-scoremore] [data-dishnote] [data-sub-list] [data-econ2] [data-quality] [data-flavors] [data-pairs] [data-sliders="soup"] [data-sliders="noodle"] [data-price] [data-pricev] [data-rfold] [data-broth] [data-bases] [data-mains] [data-portions] [data-noodles] [data-grades] [data-signature] [data-sigscope] [data-beat-open] [data-beatfold] [data-body="beat"]`——可以挪进不同子页 / 折叠里的 DOM（切换用 `hidden`/display 而不是销毁，或切页后重新 `renderPane`），但**切到对应子页后 `renderX` 要能刷新到值**（缓存 key 记得同步；踩过 13 次） | grep `data-` 清单逐个核 |
| h | 子页签切换：点「火候」→ 火候页可见、调味页隐藏（或不再可命中）；点回「调味」回默认态；子页签的 `aria-selected`（或 `aria-current`）+ `role="tab"` 可选；切换后不重置滑杆值（改过的值保留） | — |
| i | 顶部保留：「老友粉 · 68 B」（标题/分数摘要，来自 state）与返回/关闭（`[data-mclose]` 44×44 仍可点）；原黄底大块（`.beatopen` 的「做这一锅」整宽说明）不再占首屏大块（收成一行 inline 或只在「火候」） | — |
| j | 桌面 1440×900 的配方页与 main 一致（`recipeDesktopHtml` 不动）；其它面板（员工/店铺/手艺/比赛/图鉴/账本）不动 | 探针 1440×900 量一次 `.pane[data-pane="recipe"]` 高与 main 同量级 |
| k | 无横向溢出（`documentElement.scrollWidth ≤ innerWidth`）；`[data-close]`/`mclose` 命中自身；无新 pageerror | — |

## 3 做法建议

- `panels/recipe.ts`：`recipeHtml(mobile)` 已分 `recipeDesktopHtml()` / `recipeMobileHtml()`。在 `recipeMobileHtml()` 里换成「子页签条 `.rsubs`（4 枚 `button [data-recipe-sub="taste|heat|noodle|price"]`）+ 4 个 `.rsub[data-rsubpane=…]`」，默认 `taste` 的 `data-on`。`stub` 的 `data-recipe-sub` 属性值写死让探针可选中（如 `taste`,`heat`,`flour`,`price`——四值写进文档）。
- 页面条数：调味 3 条滑杆是 `SOUP_DEFS`/`NOODLE_DEFS` 里的 3 条（比如「酸笋量」「豆豉量」「猪骨」——查 `sliderRows("soup", SOUP_DEFS)` 的真实 key，挑与味道分最相关的 3 条；其余放 `<details class="rmore2" data-rfold="rest">`）；「其余 N 参」用 `details` 或按钮展开；`[data-sliders="soup"]` 仍包着全部 soup 滑杆（3 条可见 + 其余藏在折叠里），保持 DOM 结构简单：别复制两套 input（`[data-param="soup:0"]` 只有一个）。
- 火候：把现在 `[data-beat-open]` + `[data-beatfold]`（`<div data-body="beat"></div>`）整块搬进「火候」子页，默认 `details[data-beatfold]` 设为 `open`（三拍直接可见可拖）；`[data-beat-open]` 这个按钮在手机新结构里可以不再存在或变成新子页签的别名——**mb66_probe 的拖拽路径**见 §4。
- 粉型：把 `[data-noodles]` 从 `rfold=noodles` 里搬到「粉型」子页（整行选项 ≥44 高真实可点，`renderNoodles` 原有行按钮即可）。
- 售价：把 `[data-price]` label（`.sl`）搬到「售价」子页 + 一行 `成本 ¥4.80 · 毛利 ¥4.20 · 参考价 …`（用已有 econ 数据）。
- 其它原 `rfold`（menu/bases/mains/portions/grades/signature）与 `[data-scoremore]` 评分细目：**放进对应子页**——调味页底部可留 `[data-scoremore]`（评分细目）；菜单/汤底/主料/份量/进货/招牌这些「原料/进货」放「调味」的「其余」或「粉型」里？最贴近表 4-2：`调味`= 分数 + 3 滑杆 + 其余 5 参（其余滑杆折叠）；`火候`= 三拍；`粉型`= 粉型列表 + 可选把「进货·米与骨」放这里（或另处折叠）；`售价`= 售价 + 成本毛利。**menu/bases/mains/portions/grades/signature 可继续折叠在「调味」页「其余」之后**（不默认展开），只要默认页总高 ≤1.5 屏。**不要丢功能**——每个原 `data-rfold` 都要在某个子页里能打开点到。
- `panels.ts`：子页签点击监听（事件委托到 `.pane[data-pane=recipe]` 或 `[data-recipe-sub]`），切 `data-on`/`hidden`；切页后若需要刷新直接调已有 `renderPane`；不要动 modal 主 7 页签（`[data-tab2]`/`centerTab`）。
- 不改：`game/src/sim/**`、`hud.ts`/`hud.css`/`mobile.css`、`guide.*`、`docs/ACCEPTANCE.md`、`.junshi/ledger.md`、`runs/`。**不要 `--save-baseline` framediff**（主窗收口统一重存；预期 375×667 的 recipe/recipe-price/recipe-score 三态会变，768/1440 不变——只报告）。

## 4 老探针/老单测会牵动（先跑一遍再改，按新规格迁判据）

- `tools/gate/mb66_probe.py`：拖拽路径 = 打开配方 → 拖 `[data-param="soup:0"]` 40→90；再点 `[data-beat-open]` → 拖 `.beatrange[data-beat-input="blanch"]` 75→85。新结构里 `soup:0` 若不在默认 3 条里可换默认 3 条之一（如 `soup:0` 就放默认）；`blanch` 在「火候」子页：**允许你把 mb66_probe 这一步改成「先点 `[data-recipe-sub="heat"]` 再拖」**（这是判据随 UI 迁移，写文档；8 行数不减，哪 5 点命中测试同理：`[data-regs-jump]` 那种在手机态已由 MB77 改，不归你，若 mb66 因 MB77 已改过，以 main 最新版为准）。
- `tools/gate/mobile_probe.py`（117 条，其中 recipe 拖拽相关同样路径）、`mb75_probe.py`（46 项：钉的 7 折叠/`[data-beat-open]`/首屏滑杆等大概率要按四子页重写语义）、`mb75.test.ts`（16 例）、`mb72_probe.py`/`mb73_probe.py`（若用到 `[data-param]`/`[data-beat-input]`）、`mb69_probe.py`、`mb70_probe.py`、`mb74_probe.py`、`mb76_probe.py`（引导打开配方时的命中/文案）。
- 原则：**行为类判据（可拖改值、可点、可关闭、无溢出、可命中）保留且不降数量；只把「旧结构专属」的字面断言迁到新结构**。vitest 用例数只增不减；改了哪些旧断言在文档列清单。

## 5 交付件

1. 代码：`game/src/ui/panels/recipe.ts`、`panels.ts`（按需）、`game/src/ui/panels-mobile.css`、`index.html`（若新 CSS） + `game/tools/mb79.test.ts`（≥10 例：四子页 DOM、默认调味、≤3 滑杆、其余折叠、火候三拍、粉型非滑杆、售价带成本毛利、渲染钩子齐全、桌面不动等）。
2. `tools/gate/mb79_probe.py`（`probe_watchdog.arm("mb79")`，`--url` 默认 `http://localhost:4253/`，至少 `--mutate one`（把四页签并回一页→b 红）与 `--mutate sliders`（调味页 3 条滑杆全展开→b 红）两档）；`game/data/evidence/mb79-2026-12-20/`（360×800 四子页各一张 + 375×667 调味 + 390×844 调味 + 1440×900 桌面配方）。
3. `docs/批MB79-配方四子页-2026-12-20.md`（开罗「一题一页」对照/改法/判据/读数 before→after/消融/新缺口/复现）。
4. 回归：tsc 0；vitest `--no-file-parallelism`；build ×2；copy_gate ok；`mb79_probe` 全 true；适配后的 `mb75_probe`/`mb66_probe`/`mobile_probe` 117/117 全过；`mb65, mb68, mb69, mb70, mb72, mb73, mb74, mb76, mb71, mb53, mb54, mb52, mb55, mb59, mb62, mb27b, mb40` 逐支行数；framediff 只报预期差。
5. 新缺口 **P1354–P1358**；commit `feat(ui): batch MB79' - 配方四子页（调味/火候/粉型/售价 · 一题一页）`（不 push）。
6. 回报五段式 + 逐支探针行数 + 改了哪些旧断言清单 + 预期 framediff 变化。
