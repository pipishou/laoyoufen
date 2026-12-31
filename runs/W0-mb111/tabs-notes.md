# MB111′ · P1432 剩余 S0 无障碍补齐 — 页签 roving tabindex 与配方子页签 ARIA（mb111-tabs）

基线：main `2f100287` clean（开工时只有 `runs/W0-mb111/` 未跟踪）。仅改允许文件；未 build / commit / deploy，未碰 classicCanvasPilot.ts、classic-v5-canvas-pilot.css、hud.ts、sim、旧测试、recipe.ts。

## 一、改动文件与行数

| 文件 | 行数 | 说明 |
| --- | --- | --- |
| `game/src/ui/panels.ts` | +74（835 行） | 纯函数 `rovingTabTarget`（L60–82）、挂载时初始 roving + rsub 运行时 ARIA（L214–232）、`show()` 同步 tabIndex（L397–399）、焦点陷阱可 Tab 列表过滤 `n.tabIndex >= 0`（L463–466）、`.mtabs` keydown 处理器（L530–553） |
| `game/src/ui/classic-v5-a11y.css` | +8（37 行） | 仅追加 `.rsubs .rsub:focus-visible` 焦点环（outline + box-shadow，无几何属性） |
| `game/tools/mb111-tabs.test.ts` | 新增 221 行 | 16 条 vitest（4 条纯函数行为 + 12 条源码/样式契约） |
| `runs/W0-mb111/tabs-notes.md` | 本文件 | 记录与边界 |

## 二、关键实现点

1. **初始 roving tabindex（panels.ts L214–218）**
   在 `wrap.innerHTML` 之后、`root.appendChild(wrap)` 之前，对全部 `[data-tab2]` 运行时设置：
   `b.tabIndex = b.dataset.tab2 === "recipe" ? 0 : -1;`
   —— 初始激活页签是 recipe（模板里 `aria-selected` 也为 true），其余六枚（staff/shop/perk/contest/collection/ledger）为 -1。
   没有把 `tabindex` 写进按钮模板字面：mb110-a11y 单测钉住原样开标签 `<button type="button" role="tab" id="mtab-${t.id}" aria-controls="pane-${t.id}" aria-selected="${t.id === "recipe" ? "true" : "false"}" data-tab2="${t.id}">`，写进字面会撞它。

2. **show() 同步（panels.ts L392–399）**
   在既有 `[data-tab2]` 循环里，紧跟 `.on` 与 `aria-selected` 之后加 `b.tabIndex = on ? 0 : -1;`，同拍（toggle → aria-selected → tabIndex）。
   所有入口都汇到 `show()`：鼠标点击 `show(tabBtn.dataset.tab2 as PanelTab)`（L564）、`open(tab, anchor)` → `show(tab, anchor)`（L512）、待办年报自动切页 `open("ledger")`。所以 roving 状态与 `aria-selected`、pane `hidden` 永远一致；`open()` 的落点 `[data-tab2="${tab}"]` 在 show 之后 tabIndex 已是 0，能正常接收焦点。

3. **方向键 / Home / End（panels.ts L60–82, L530–553）**
   - 纯函数 `rovingTabTarget(key, current, count)`：`ArrowRight/ArrowDown` → `(current+1)%count`；`ArrowLeft/ArrowUp` → `(current-1+count)%count`；`Home` → 0；`End` → count-1；其它键（含 Tab/Enter/Escape）→ `null`；非法 count/current → `null`。
   - `onTabStripKeydown` 绑在 `.mtabs` 上（`tabStrip?.addEventListener("keydown", onTabStripKeydown)`）：
     - 守卫：`!tabStrip || wrap.hidden || !wrap.isConnected` 返回；`otherModalOpen()` 返回；带 Alt/Ctrl/Meta 的修饰键返回（不吞浏览器快捷键）。
     - 只在 `document.activeElement` 落在某个 `[data-tab2]` 且属于 `.mtabs` 时处理，否则不拦截。
     - 命中键：`ev.preventDefault()` → `show(id as PanelTab)`（走既有路径，aria-selected / pane 显隐 / roving tabIndex 全同步）→ `next.focus({ preventScroll: true })`（不触发页面滚动，帧差无位移）。
     - 不处理 Tab 键：Tab / Shift+Tab 仍由 `onPanelKeydown` 的焦点陷阱负责；Esc 关闭、`otherModalOpen()` 边界未改；`stopPropagation` 仍未使用（上层 window 级 Esc 处理照旧收得到）。

4. **焦点陷阱的首/尾只算真正可 Tab 到的控件（panels.ts L463–466）**
   `focusablesInPanel()` 的过滤链加 `n.tabIndex >= 0 &&`。原选择器 `[tabindex]:not([tabindex="-1"])` 只排除 -1，但 roving 后其余六枚页签是 `tabIndex=-1` 且 `getClientRects().length>0`，若不算 tabIndex 就会出现在列表里、破坏「Shift+Tab 从首枚回到尾枚 / Tab 从尾枚回到首枚」的环形顺序（从激活页签 Shift+Tab 会直接逃出弹层）。加过滤后首枚就是唯一可 Tab 的激活页签、尾枚仍是最后一个可 Tab 控件（如关闭按钮或最后页签内按钮），环形完整。`<summary>`、`<a href>` 等原生可 Tab 元素在 Chromium 里 `tabIndex` 默认 0，不受影响。

5. **配方 .rsub 四枚子页签的 ARIA 运行时接线（panels.ts L219–232）**
   不改 `recipe.ts`（mb79 钉住 rsub 字面；mb35b 钉住配方 section 字面）。在 `mountPanels` 运行时：
   - `[data-recipe-sub]` 每枚：`b.id = "rsub-" + sub`、`b.setAttribute("aria-controls", "rsubpane-" + sub)`（四个值：taste/heat/flour/price；按钮已有 `role="tab"`、`aria-selected`，组容器已有 `role="tablist"`）。
   - `[data-rsubpane]` 每个：`p.id = "rsubpane-" + sub`、`p.setAttribute("aria-labelledby", "rsub-" + sub)`（已有 `role="tabpanel"` 与 `hidden`）。
   - `showRecipeSub()` 已同步 `aria-selected` 与 `hidden`（未改）。
   - 这组节点只在手机版 `recipeMobileHtml()` 里出现；桌面版模板没有 `.rsubs`/`data-recipe-sub`/`data-rsubpane`，两个 `forEach` 空转、零副作用。`renderRecipe()` 每次只改 recipe pane 的内部子节点，不重写 pane 骨架与 rsub 节点，所以运行时补的 id/aria 不会丢。
   - 约定 id 前缀 `rsub-` / `rsubpane-` 与既有 `mtab-*` / `pane-*` 不冲突；`mountPanels` 每页只挂一次。

6. **CSS（classic-v5-a11y.css 追加 8 行）**
   `html[data-classic-skin="v5"] #hud .modal .rsubs .rsub:focus-visible { outline: 3px solid #f5c84d; outline-offset: 2px; box-shadow: 0 0 0 2px #171820; }`
   只画焦点环（outline/box-shadow），不改任何盒尺寸/布局；作用域与既有规则一致；无 `tap-min`/高度/宽度/字号等几何属性。

## 三、测试命令与结果（game 目录）

```
npx tsc --noEmit
→ TSC_EXIT=0（无输出）

npx vitest run tools/mb111-tabs.test.ts tools/mb110-a11y.test.ts tools/mb35b.test.ts --no-file-parallelism
→ ✓ tools/mb111-tabs.test.ts (16 tests)
  ✓ tools/mb35b.test.ts (17 tests)
  ✓ tools/mb110-a11y.test.ts (19 tests)
  Test Files  3 passed (3)
       Tests  52 passed (52)
     VITEST_EXIT=0
```

新测试 16 条分布：
- `rovingTabTarget` 纯函数 4 条：→/← 循环（含 0→1、6→0、0→6、3→2）；Home/End 跳首尾；↑/↓ 兜底 + Tab/Enter/Space/Escape/a/PageDown 返回 null；非法 count/current 返回 null 不抛错。
- 主 .mtabs 3 条：初始只有 recipe=0 其余 -1 且模板字面不动（无 tabindex 字面）且补在 innerHTML 之后 appendChild 之前；show() 中 `.on` → `aria-selected` → `tabIndex` 顺序同拍 + pane hidden 仍对齐；鼠标点击 / open() / `open("ledger")` 都走 show()。
- 方向键与焦点陷阱 4 条：keydown 挂在 tabStrip 且有 hidden/otherModalOpen/修饰键守卫；rovingTabTarget → preventDefault → show() → next.focus({preventScroll:true}) 顺序；方向键处理器不含 `"Tab"` 分支且 Esc/close/otherModalOpen/Tab 环形分支原样、无 stopPropagation；焦点陷阱列表含 `n.tabIndex >= 0 &&` 且排在 getClientRects 之前。
- ARIA / rsub 3 条：七枚页签 aria-selected/aria-controls 模板原样 + 6 个静态 pane 开标签 + recipePane 运行时 id/role/aria-labelledby；rsub 两个运行时循环位置与赋 id/aria-controls/aria-labelledby 字面；recipe.ts 模板零改动（四枚 rsub 原样字面、无 id/aria-controls/aria-labelledby、桌面模板无子页签节点）+ showRecipeSub 仍同步 aria-selected。
- CSS 2 条：`.rsubs .rsub:focus-visible` 规则内容与作用域、无几何属性；整份 a11y css 无几何属性、全部选择器以 `html[data-classic-skin="v5"] #hud` 开头。

## 四、未做 / 风险边界

- **未做真浏览器行为验证**：仓库 UI 单测为 Node 环境（无 jsdom），本批只用「纯函数行为 + 源码/样式契约」；未跑 vite preview / Playwright / 截图 / 帧差门（按任务边界不 build、不跑全量）。真实键盘事件的聚焦表现留给 W0 集成后的探针批验证：建议探针覆盖——初始 7 枚 tabindex（0×1、-1×6）、→ 从 recipe 到 staff 后 aria-selected/pane/tabindex 三同步、6→→回绕到 0、← 从 0→6、Home/End、Tab 环形（从激活页签 Shift+Tab 落到最后可 Tab 控件而非其他页签）、Esc 仍关闭且焦点回到触发按钮、其他 .modal 可见时方向键不切页、手机版 rsub 四枚存在 `id="rsub-*"`/`aria-controls="rsubpane-*"` 且四个 pane id/labelledby 对应、点击 rsub 后 aria-selected 同步。
- **rsub 只补了 ARIA 接线，未做 roving tabindex / 方向键**：四枚 rsub 仍在原生 Tab 序里（都有 tabindex 默认 0），Tab 焦点陷阱自动覆盖它们；之所以不顺手做 rsub 的 roving 与方向键：任务边界要求不动 recipe.ts，而 rsub 的 `showRecipeSub()` 在 recipe.ts 里（本批没改它），在 panels.ts 里另派键盘逻辑会与 recipe.ts 的现有 click 委托（L568–571）形成两套入口；ARIA 三属性已能安全补齐，方向键/roving 留作后续子项（需在 recipe.ts 的 showRecipeSub 内同步 tabIndex，或统一在 panels.ts 侧接线并加测试）。
- **rsub 的 `aria-selected` 由 recipe.ts 的 `showRecipeSub` 同步**，本批未改其逻辑，只由测试钉住其字面未变；若以后 recipe 模板重写，runtime id 可能被覆盖——当前 `renderRecipe` 只改子节点内层，不重建 rsub 骨架。
- **`mountPanels` 重复调用会重复写同 id**（`rsub-taste` 等）：当前每页只挂一次；若未来支持多实例，需要给 id 加前缀（仅 ARIA 引用，不影响现有单实例）。
- **game-ui-ux 技能在本机不可用（unknown skill）**：按仓库 AGENTS.md 的界面规矩（锚点/焦点/安全区不硬编码像素、只追加焦点样式不动几何）与 MB110′ 既有范式执行，未假装加载。`mb79.test.ts` 未在本批指定命令里跑，但 recipe.ts 零改动，不会受影响；`mb111-tabs.test.ts` 里已复钉 recipe.ts rsub 字面。
- 工作区里还有其它子智能体的改动（非本批文件），本笔记只对本任务四个文件负责；未做 commit。
