# MB110′ · P1432 S0 无障碍产品修复（classic V5）

- 基线：`main` 8901c328（W0 报告的干净基线）；本智能体是 MB110′ 子智能体，本批只做 S0 产品修复，不做只读审计报告。
- 依据：`runs/W0-mb109/p1432-notes.md` §一（S0 基线）+ `tools/gate/mb109_a11y_probe.py`（只读基线探针，未改）。
- 边界：不动 sim / 经济 / 存档 / schema；不 build / commit / deploy；preview 4278 在跑但 dist 是旧构建，**新 CSS 无法在它上面实测**。
- 本地工作树里同时有别的 MB110′ 子智能体的改动（`classic-v5-pixelfit.css`、`pixelScale.ts`、`viewport.ts`、`classic-v5-canvas-pilot.css`、`classicCanvasPilot.ts`、`mb110-canvas/p1433` 测试、`tools/gate/mb110_*`），**都不是本智能体改的**。

## 一、本批改了什么（只列本智能体的文件）

| 文件 | 改动 |
|---|---|
| `game/src/ui/panels.ts` | ① 页签语义 + pane 语义；② `div.modal` dialog 语义 + 打开入焦 / Tab 循环 / Esc 关闭还焦 |
| `game/src/ui/classic-v5-a11y.css` | **新建**。只画焦点环（`outline` / `box-shadow` / `border-color`），零几何属性；规则全部挂在 `html[data-classic-skin="v5"] #hud` 下 |
| `game/index.html` | 只加 1 行 `<link rel="stylesheet" href="./src/ui/classic-v5-a11y.css">`（+ 1 行注释），排在 `classic-v5-cookmanual.css` 之后，是全页最后一个 stylesheet link |
| `game/tools/mb110-a11y.test.ts` | **新建**。19 条源码/样式断言 |
| `runs/W0-mb110/a11y-notes.md` | 本文件 |
| `game/tools/mb110-a11y.test.ts` 外的日志 | `runs/W0-mb110/vitest-mb110-full.log`（全量 vitest 输出落盘） |

**没有改 `game/src/ui/panels/recipe.ts`（工作树零 diff）。** 原因：`tools/mb35b.test.ts` E2 钉着
`recipe.indexOf('<section class="pane" data-pane="recipe">')` 这个原样开标签字面；一旦往 section 上塞 `id/role/aria-*` 就找不到、E2 红。
所以配方页的 pane 语义改为在 `panels.ts` 的 `mountPanels()` 里 `wrap.innerHTML = ...` 之后、`root.appendChild(wrap)` 之前用 DOM 补：

```ts
const recipePane = wrap.querySelector<HTMLElement>('[data-pane="recipe"]');
if (recipePane) {
  recipePane.id = "pane-recipe";
  recipePane.setAttribute("role", "tabpanel");
  recipePane.setAttribute("aria-labelledby", "mtab-recipe");
}
```

运行时 DOM 与另外六个静态 pane 完全等价；`data-pane="recipe"`、`class="pane"` 旧选择器一个没动。
③ 改名输入焦点环走纯 CSS，本来也不需要动 recipe.ts。

## 二、① 七个主 tab 的 ARIA 语义

`.modalhd .mtabs`（desktop / mobile 共用 `panels.ts` 同一模板）：

```html
<div class="mtabs" role="tablist" aria-label="主面板页签">
  <button type="button" role="tab" id="mtab-${t.id}" aria-controls="pane-${t.id}"
          aria-selected="${t.id === "recipe" ? "true" : "false"}" data-tab2="${t.id}">…</button>
  … 共 7 个：recipe / staff / shop / perk / contest / collection / ledger
```

- 容器 `role="tablist"`：mobile 基线本来就有，现在 desktop 也是同一模板补上（基线 desktop `role=tablist` 命中 0/7，mobile 7/7）。
- 七个按钮：`role="tab"`、稳定 `id="mtab-<id>"`、`aria-controls="pane-<id>"`、初始 `aria-selected`（配方 true，其余 false）。
- `show(tab)` 里与 `b.classList.toggle("on", on)` 同拍写 `aria-selected`（`on ? "true" : "false"`），所以 realtime 切换页签两边一致；
  基线 0/0/0/0（role/aria-label/aria-selected/aria-controls）→ 现在每个按钮 role=tab、有文本名、aria-selected 有且只有一个 true、aria-controls 指向存在的 pane id。
- 旧钩子 `data-tab2="${t.id}"`、`[data-tab2]`、`.on` 类、`centerTab()` 横向滚动全部原样保留。
- 六个 JS 渲染页（`staff / shop / perk / contest / collection / ledger`）的 `<section class="pane" data-pane="<id>" hidden>` 加
  `id="pane-<id>" role="tabpanel" aria-labelledby="mtab-<id>"`；配方页见上一节（`#pane-recipe` + `#mtab-recipe`）。
- 未做：没有改成 roving tabindex / 左右方向键切页签（七个页签仍全部在 Tab 序里，与旧的键盘可达性一致，只加语义不改交互），见「未做边界」。

## 三、② classic 弹层 `div.modal`：dialog 语义 + 焦点管理

### 属性（`mountPanels` 创建 `wrap` 时、`appendChild` 之前设好）

| 属性 | 值 |
|---|---|
| `role` | `dialog` |
| `aria-modal` | `true` |
| `aria-label` | 初始 `面板`；`syncTitleLabel()` 每次同步标题时写 `desc || text || "面板"`（`desc` = `[data-mtitle]` 的 `data-aria-label`，即 MB73′ 的当前页标题描述；没有就取标题全文，空则「面板」） |
| `tabindex` | `-1`（`wrap.tabIndex = -1`，可编程聚焦但不在 Tab 序） |

旧的 `wrap.hidden` 显隐、`title` / `title` 节点 `aria-label` 逻辑、`MutationObserver` 接线、`titleObserver` 自清一个都没动。

### 焦点行为（`open` / `close` / `onPanelKeydown`，均在 `panels.ts` 闭包内）

- `open(tab, anchor?)`：若本次是从 `hidden` 打开，记下 `document.activeElement`（排除 body/documentElement、必须不在弹层内）到 `returnFocus`；
  原有 `wrap.hidden = false; show(tab, anchor);` 不变；挂 `document.addEventListener("keydown", onPanelKeydown)`（先 remove 再 add，防重复）；
  最后把焦点落到当前页签按钮 `[data-tab2="${tab}"]`，没有就落到 `wrap`（`{ preventScroll: true }`，不触发滚动，不碰 framediff）。
- `onPanelKeydown(ev)`：仅当 `!wrap.hidden && wrap.isConnected`；若 `root` 里还有别的可见 `.modal`（`evtWrap.eventmodal` / `dayWrap.dayreport` / `prefsWrap.prefmodal`）则直接返回、让给它们自己的键盘处理。
  - `Escape`：`ev.preventDefault(); close();`（**不** `stopPropagation`，其它 window 级 Esc 处理照旧收到）；关完由 `close()` 还焦。
  - `Tab`：候选 = 弹层内 `button, [href], input, select, textarea, summary, [tabindex]:not([tabindex="-1"])` 中未禁用、不在 `[hidden]` 子树、`getClientRects().length > 0` 可见的；
    焦点在最后一个（或不在弹层内）→ `preventDefault()` + 聚焦第一个；`Shift+Tab` 在第一个 / 在容器 `wrap` 上 / 在弹层外 → 聚焦最后一个；一个候选都没有 → 焦点钉回 `wrap`。
    中间位置的 Tab/Shift+Tab 不拦截，走浏览器原生顺序（只收口两端）。
- `close()`：`if (wrap.hidden) return;` → `wrap.hidden = true`（原语义）；摘掉 `document` 上的 `onPanelKeydown`；
  归还焦点 = `returnFocus`（仍在文档且不在 `[hidden]` 子树）→ 否则退回底栏当前页签 `root.querySelector('[data-tab="${current}"]')`；清空 `returnFocus`；`back.focus({ preventScroll: true })`。
- 关闭入口依旧只有 `[data-mclose]` 点击 → `close()`；新加的 Esc 走的是**同一条 `close()`**。其它弹层（设置/事件/打烊/未读/手册/今日牌）一行没碰。
- 既有模式对照：`hud.ts` 里 `prefsWrap` 的 `onPrefsKey` / `prefsReturnFocus`（MB103′）是同一套思路；本批照着做，只是监听挂在 `document` 上以便接住「焦点在容器/逃到 body」的情况，并用 `otherModalOpen()` 防止抢叠在上面的弹层的键。

## 四、③ 桌面 recipe 改名输入可见焦点环（`classic-v5-a11y.css`）

基线问题（MB109 记录）：desktop `recipe` 第 12 次 Tab 落到 `panels/recipe.ts:519` 的
`<label class="drename"><span>叫</span><input type="text" maxlength="8" data-rename="${v.item.id}" …>`，
computed `outline-style: none; outline-width: 3px; box-shadow: none`——`hud.css` 的 `.pane .dcard .drename input:focus` 只把 `border-color` 改成 `var(--red)`，在 classic 底上看不出焦点。

新规则（`game/src/ui/classic-v5-a11y.css`，最后加载）：

```css
/* ③ 改名输入：墨边 + 铜鼓金双圈 */
html[data-classic-skin="v5"] #hud .modal .pane[data-pane="recipe"] .dcard .drename input:focus,
html[data-classic-skin="v5"] #hud .modal .pane[data-pane="recipe"] .dcard .drename input:focus-visible {
  outline: 3px solid #e8b54d;
  outline-offset: 2px;
  box-shadow: 0 0 0 2px #171820;
  border-color: #171820;
}
html[data-classic-skin="v5"] #hud .modal:focus { outline: none; }          /* 弹层容器只是落点，不画整圈大框 */
html[data-classic-skin="v5"] #hud .modal :focus-visible { outline: 3px solid #f5c84d; outline-offset: 2px; }
html[data-classic-skin="v5"] #hud .modal .mtabs button:focus-visible,
html[data-classic-skin="v5"] #hud .modal .mclose:focus-visible {
  outline: 3px solid #f5c84d; outline-offset: 2px; box-shadow: 0 0 0 2px #171820;
}
```

- 只写 `outline` / `outline-offset` / `box-shadow` / `border-color` / `outline: none`；**不出现** width/height/padding/margin/font-size/gap/display/position（单测钉住），不占布局尺寸、不改盒模型。
- `:focus-visible` 只在键盘走查时画（鼠标点页签不会冒金框）；改名输入的 `:focus` 也画（输入框获得焦点即需要指示）。
- 选择器比 `hud.css` 的三类规则权重高且加载更晚，压得住原来的 `outline: none; border-color: var(--red)`；所有规则挂 `html[data-classic-skin="v5"]`，别的皮肤零影响。

## 五、基线 → 现在（S0 指标对照；「现在」列为设计值，待真机探针复测）

| 指标 | MB109 基线 | 本批之后（按代码推断） |
|---|---|---|
| 七个主 tab 的 role / aria-label(显式) / aria-selected / aria-controls（49 个快照） | 0 / 0 / 0 / 0 | 49 个快照均 `role="tab"`、有文本名、aria-selected 恰一个 true、aria-controls 指向 `pane-*` 且 id 存在 |
| `role="tablist"` 命中 | desktop 0/7，mobile 7/7 | desktop 7/7，mobile 7/7（同一模板） |
| 弹层容器 `role=dialog / aria-modal / aria-label / tabindex` | 无 / 无 / 无 / 无 | `dialog` / `true` / 当前页标题(如「配方研发」) / `-1` |
| desktop recipe 改名 input：computed outline/box-shadow | outline none、shadow none | `outline-style: solid(3px #e8b54d)` + `box-shadow` 非 none |
| 7 快照 ×45 次 Tab = 315 步里落在弹层外的步数（在弹层内 = 315 − 脱出） | desktop 169（内 146）、mobile 180（内 135）；其中落到 body 各 6 | 打开期间两端都被 `onPanelKeydown` 接住：预期脱出 0（内 315/315）、落到 body 0 |
| 可见焦点指示（outline 或 box-shadow 非 none） | desktop 125/126、mobile 120/120（唯一缺口=改名 input） | 预期缺口 0（但 baseline 统计的是 `outlineWidth>0 || boxShadow!=="none"`，弹层容器 focus 我们设 outline:none，若探针把容器当步计数需看下一轮） |

> 上表右列是代码推断，**不是实测**。原因：本批禁止 build/deploy，`http://localhost:4278/` 的 dist 是旧构建，跑 `mb109_a11y_probe.py` 只能量到旧代码；如实不冒充实测。W0 装配新 dist 后重跑 `python -X utf8 tools/gate/mb109_a11y_probe.py` 即可复核（本批没改该探针）。

## 六、验证

```
cd D:\项目\REA\REA\重构\老友粉店\game
npx tsc --noEmit                                                      → exit 0
npx vitest run tools/mb110-a11y.test.ts --no-file-parallelism         → 1 file, 19 tests passed
npx vitest run --no-file-parallelism                                  → 292 files, 2900 tests passed (263s)
```

- `mb110-a11y.test.ts` 19 条：① 6 条（tablist、tab 按钮属性、初始 selected、show 同步、六个 pane、配方 pane DOM 补语义）；② 7 条（dialog 属性、aria-label 跟随标题、open、close、键盘处理、候选过滤/otherModalOpen）；③ 5 条（rename 输入仍在、焦点环规则、CSS 无几何属性、全部限定 classic v5、容器 focus 不画框）；④ 2 条（link 在 cookmanual/residual 之后、是最后一个 stylesheet）。
- 全量 292/2900 是在「移除 stopPropagation」这一小改**之前**跑的（日志 `runs/W0-mb110/vitest-mb110-full.log`）；之后重跑 `npx tsc --noEmit` 与 8 个相关文件（mb110-a11y / mb15b / mb35b / mb55 / mb65 / mb69 / mb70 / mb73）= 86 tests，全过。
- 26 个相关回归文件（gap-a11y、mb15b、mb35/35b/35c/35c2、mb55/57/58/65/69/70/73、mb103-*、mb106/107/108/109-*）= 239 tests 全过。
- 过程中踩到并恢复：改了 `recipe.ts` 的 section 开标签后 `mb35b.test.ts` E2 红 → 回退 recipe.ts、改在 panels.ts 运行时补属性（见 §一）。

## 七、未做边界（如实保留）

1. **桌面 28 个 `<44px` 按钮几何不动**（MB109 基线 §3）：`regsjump` 常客(137.1×24.8)、`cookmanual-trigger` 四料手操(199.2×35.2)、4 个 `spd` 倍速(48~56.3×38.7)、`todaycards-trigger` 今日牌(79.1×39.8)、21 个 `chip` 浇头(55.1~70.9×41)。这些都在弹层外、常驻 topbar / 今日牌区，抬到 44 会改顶栏高度与 `.pane[data-pane='shop']` 的相对位置，**会破 topbar 布局与 framediff 基准**；本批只补 aria 语义与焦点可见性，不碰触控几何。desktop 仍没有 44px 触控地板（mobile 基线已 0 个 smallButtons）。
2. **不加 roving tabindex / 方向键切页签**：`role="tab"` 的完整 APG 模式要求页签组内只保留一枚在 Tab 序、左右键切页；本批保留七枚全部在 Tab 序（旧可达性），避免改变键盘操作面与顶部横向滚动行为；只加 role/aria-selected/aria-controls。
3. **配方页子页签（`.rsub` 四枚，已有 `role="tab"`）没动**：未补 `aria-selected` / `aria-controls` / 关联 panel；不在本批四条任务内。
4. **其余弹层（设置 `.prefmodal`、事件 `.eventmodal`、打烊 `.dayreport`、未读、手册、今日牌、badnotice）没动**：它们的 dialog/焦点已有各自实现或不在 S0 四条内；面板的 `otherModalOpen()` 只在它们可见时让出键盘。
5. **mobile `body.scrollWidth 483 > 390` 横向溢出**（MB109 §4 观察项）未动：与焦点/语义无关。
6. **真机/新构建未测**：本批禁 build，preview 4278 是旧 dist；新 CSS/新 DOM 属性只经 `tsc` + 2900 条源码/逻辑单测验证，未经 Playwright 实测。W0 构建后须重跑 `mb109_a11y_probe.py` 与 framediff（新 CSS 只在 `:focus-visible`/`:focus` 时生效，鼠标点开的静态帧预期零像素差；若有差，先查 `.modal:focus` 落点那一帧）。
7. **没有改 `hud.ts`**：面板的 dialog/焦点全部收在 `panels.ts` 内部，`hud.ts` 工作树零 diff。
8. sim / 经济 / 存档 / schema 零改动（本批全在 UI 层 + 静态 CSS + 单测）。
