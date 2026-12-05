# 任务书 · 第二十七批 MB6′（-2 窗：`batch/tap-and-hints`，worktree `.agents\worktrees\fork27`）

> 你是我派出去的第二个窗口。母指令（老板原话）：「使用游戏技能和插件，查看开罗拉面店的设置来和内容，推进 P751–P758，两个窗口同时推进，做好任务编排和分配，做好测试和验收；完成后告诉我距离上线测试的 gap，因为已经花了很多时间了。」
> **时间很紧**：先做 §2 的前两条（P753 + P756），做得完再看 §3（P755 + P758）。宁可在群里先说「P753/P756 已交付、另外两条留给下批」，也不要交半成品。

---

## 1. 开工三读（不做这三步就动手 = 违规）

1. `AGENTS.md`（规矩：五门、数值纪律、坑表）
2. `docs/ACCEPTANCE.md` §五「还剩什么」—— 只看 **P751–P758** 这八条（第 1109–1123 行附近）
3. `.junshi/ledger.md` **最后一行（行 200）** —— 上一批做了什么

再读本批成品文档（主窗刚交）：`docs/顶栏与现炒卡MB5′-2026-12-05.md`。**其中 §八「新缺口」就是你这批要收的东西。**

---

## 2. 你要收的两条（先做这两条）

### P753 · 开店页三张店卡没有「还能往下」的提示

- 缺口原文：`docs/ACCEPTANCE.md` §五 —— 「开店页三张店卡没有『还能往下』的提示」。
- 判据（写死）：**393×852 / 375×667 / 320×640 三档**，在 `.sitegrid` **可滚动**（`scrollHeight > clientHeight + 4`）时，必须有一个**可见的滚动提示**：
  - 要么底部一条渐隐（`.sitegrid::after` 或额外元素，`pointer-events:none`），
  - 要么右下角一个下箭头 `⌄`；
  - 滚到底之后提示**消失**（不许一直在）。
- 不许用 `position: fixed`（HUD 是全屏舞台，fixed 会脱离缩放）。
- 现场锚点：`game/src/ui/setup.css` 的窄屏段（`.sitegrid{flex:1 1 auto;min-height:0;overflow:auto;overscroll-behavior:contain}` 是上一批 `9190fa2` 加的），`game/src/ui/setup.ts` 是 DOM。
- **注意**：`.setupbox` 现在是 flex 列 + `overflow:hidden`，`.sitegrid` 是滚动容器 —— 提示必须挂在 `.sitegrid` 的**外层**或用一个不会被滚走的定位层。

### P756 · 窄屏焦点环可能被 `overflow:hidden` 裁

- 缺口原文：「窄屏焦点环可能被 `overflow:hidden` 裁」。
- 判据：三档（393×852 / 375×667 / 320×640）在各面板（设置弹窗 / 开店页 / 配方页 / 打烊单）里**用真实 Tab 走一圈**，每个获得焦点的元素其焦点环**四周都完整落在可见区域内**（用 `getBoundingClientRect` + 环宽 `outlineWidth + outlineOffset` 算四边，任何一边被祖先滚动容器裁掉即红）。
- 复用的经验（上一批 `lb_probe` 的教训）：**不要用 `el.focus()` 冒充 Tab**（程序化聚焦与本机 `:focus-visible` 不能等价），要用 `pg.keyboard.press("Tab")`。
- 修法方向（自己量完再定）：给滚动容器加 `scroll-padding` / 给焦点环改 `outline-offset: -2px`（内缩）/ 给容器留 4px 内边距。**三种都要在文档里写清代价**。

---

## 3. 有余力再收这两条

### P755 · `.gfoot` 三键顺序没有结构断言

- 判据：在 `game/tools/` 里加结构测试（`tsconfig` 的 `include` 只有 `src`，所以测试放 `game/tools/`、用 `node:fs` 读源码 —— 参考 `game/tools/mobile-fold.test.ts`），断言 `guide.ts` 里三键的 DOM 顺序是 **【先关掉 · 不用教了 · 下一步】**，且 `.gfoot` 用的是 `flex-wrap: wrap` 而不是 `nowrap`。
- 这条很小，做起来 20 分钟。

### P758 · 「同一屏」判据只覆盖三处

- 判据：把「A 与 B 是否同一屏」（两者 `getBoundingClientRect` 都落在 `innerHeight` 内且互不重叠之上/之下）做成探针里的一个**可复用函数**，并至少再覆盖**两处**：
  - 打烊单：`.daygrid`（四宫格）与 `.dayfoot`（明天继续）；
  - 店铺页：`.sechd.hot`（今天最要紧）与它点名的那一行按钮。
- 只要求「量得到、写得进 probe.json」，不求把全站都量完（那是 P758 的长期任务）。

---

## 4. 文件所有权（谁改什么，别抢）

**你（-2 窗）可以改：**
- `game/src/ui/setup.css`、`game/src/ui/setup.ts`（P753）
- `game/src/ui/guide.ts`、`game/src/ui/guide.css` 的**按钮顺序相关部分**（P755 只加测试，一般不用改代码）
- `game/src/ui/hud.css` 里**只许** `.daybox` / `.daybody` / `.daygrid` / `.dayfoot` 的段落，以及 `#hud button:focus-visible` 之外的**新增**规则块（P756 若要 offset 内缩，**必须新增选择器**，不许改主窗那条两色环）
- 新建 `game/tools/tap-and-hints.test.ts`（结构断言）
- 新建 `tools/gate/mb6b_probe.py`、`docs/手势与提示MB6′-2026-12-05.md`
- 证据落 `game/data/evidence/mb6b-2026-12-05/`

**主窗（我）占着，一个字别动：**
- `game/src/ui/panels/recipe.ts` / `recipe-boxes.ts` / `game/src/ui/panels/shared.ts`（P751 滑杆热区）
- `game/src/ui/guide.css` 的 `.gbtn` 高度（P752 是我在做 —— **你只加顺序断言，不改高度**）
- `game/src/ui/hud.css` 的 `.sl` 段、`game/src/ui/hud.responsive.css`、`game/src/ui/hud.ts`
- `tools/gate/mb6_probe.py`、`tools/gate/probe_diff.py`
- `docs/ACCEPTANCE.md`、`.junshi/ledger.md`、`deploy/`、`game/public/sw.js`
- `game/src/sim/**`、`game/src/data/**`（本批谁都不许动经济）

---

## 5. 硬约束

1. **四种子必须逐位不变**：`144,863 / 139,036 / 150,944 / 102,917`（现金 `373,585 / 553,492 / 545,995 / 438,065`）。**你不用跑**（太慢），但**一个数字相关的文件都不许碰**。
2. 字号地板：竖屏 `9.5` 舞台像素以下不许出现。
3. 触屏热区 ≥ **44 真实像素**（这就是本批的主题，别把你的按钮改小）。
4. 焦点环是**两色**（`outline: 3px solid var(--ink)` + `box-shadow: 0 0 0 2px var(--paper)`）—— 不许改回单色。
5. 不许新增依赖；不许 `position: fixed`；不许 `!important`（除既有约定）。
6. `preview` 只听 IPv6，URL 写 `http://localhost:PORT/`。
7. 用 `game/.tmp_*.py` 跑批量改动（`python -X utf8 -c "…中文…"` 在 PowerShell 里必坏）；改文件用 `edit` / `write` 工具，别用 `Set-Content`（会加 BOM）。
8. **不要 push**，交到我手里合并。

## 6. 必跑命令（都在 `fork27\game` 里）

```powershell
cd D:\项目\REA\REA\重构\老友粉店\.agents\worktrees\fork27\game
npx tsc --noEmit
npx vitest run --no-file-parallelism src/ui src/sim/guide* tools/tap-and-hints.test.ts
npx vite --port 4247 --strictPort      # 另开窗口；探针连 http://localhost:4247/
cd ..
python -X utf8 tools\gate\mb6b_probe.py
```
> `npx vite` 起的是 dev server（你那批的 `mb5b_probe` 就是这么跑的）。**不要跑** `npm run build` / `probe:standin` / `eye_gate` / `ai_gate` / `playthrough` / `deploy`。

## 7. `tools/gate/mb6b_probe.py` 判据表（照这个写，14–18 条）

| 组 | id | 判据 |
| --- | --- | --- |
| A 源码 4 | `p753_hint_markup` | 有滚动提示元素/伪元素（源码里能搜到 `data-site-more` 或 `sitegrid::after`） |
| | `p753_hint_only_when_scrollable` | 提示由 `scrollHeight > clientHeight` 决定（读源码条件） |
| | `p756_ring_offsets` | 新增的窄屏焦点环规则存在（`outline-offset` 内缩或 `scroll-padding`） |
| | `p755_order_test_exists` | `game/tools/tap-and-hints.test.ts` 里断言三键顺序（读源码文本） |
| B 行为 2 | `order_tests_green` | 真跑那个测试文件，passed ≥2 |
| | `guide_tests_green` | 真跑 `src/ui/guide*.test.ts`（没有就跳过并注明） |
| C 运行时 6 | `p753_hint_visible` | 三档：可滚时有提示、`elementFromPoint` 在提示位置不返回交互元素（`pointer-events:none`） |
| | `p753_hint_gone_at_bottom` | 滚到底后提示不可见 |
| | `p756_ring_fits_setup` | 三档：开店页 Tab 三格，环四边都在视口内 |
| | `p756_ring_fits_recipe` | 三档：配方页同判据 |
| | `p758_same_screen_day` | 打烊单：四宫格与「明天继续」同一屏 |
| | `p758_same_screen_shop` | 店铺页：`.sechd.hot` 与其点名那行同一屏 |
| D 判别力 3 | `discriminative_hint` | 把提示的 `display` 注回 `none` ⇒ 判据 1 红 |
| | `discriminative_ring_clip` | 把容器 `overflow` 注回 `hidden` 且不带内缩 ⇒ 环被裁（红） |
| | `discriminative_order` | 把源码里两个按钮的顺序对调 ⇒ 结构测试红（脚本内改字符串，跑完还原） |
| E 1 | `sw_cleared` | 进入时摘掉 Service Worker 注册（0 条） |

## 8. 交付（九格）

1. commit（`feat(ui): batch MB6' (次窗) - …`，**不 push**）
2. `tools/gate/mb6b_probe.py` 全 true 的终端输出
3. `game/data/evidence/mb6b-2026-12-05/` 截图（至少：三档提示可见、环完整）
4. `docs/手势与提示MB6′-2026-12-05.md`（**写清：缺口原文 / 开罗怎么做的 / 本作怎么做的 / 判据 / 探针清单 / 新缺口 / 复现命令 / 给老板一句话**）
5. `tsc 0`、相关 vitest 读数
6. 新缺口 **从 P759 起** 记在你的文档与交付块里
7. 交付块追加在本文件末尾（`## 十、交付`）
8. 你最容易被合并冲回去的两处：`setup.css` 的 `.sitegrid` 滚动容器、`hud.css` 里你新增的焦点环内缩块（别人改 `.daybox` 时容易顺手删掉）
9. 群里回一句：改了什么 / 判据多少 / 有没有没做完的

## 9. 为什么这两条值得一批

- P753 与 P756 是**同一个病**：手机竖屏里「有东西在视线外」而界面不说。上一批把「字放回该在的地方」，这一批让玩家**知道还有下文、知道自己焦点在哪**。
- 开罗的口径（`English.lproj__help.txt`）：「Construction (Shops) … The size of the shop determines the number of staff, seats, and facilities」—— 开店是**读规格再选**的动作，规格没读完就选错；「Ramen Stats 2 … Aroma: Affects time spent in line」同理，参数要一行行读完。所以「还有下文」这条提示不是装饰，是**让玩家读完**。
