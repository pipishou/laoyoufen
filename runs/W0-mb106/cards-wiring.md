# MB106′ P1445 · classic 今日牌只读面板接线（W0 主窗用）

日期：2026-12-30
仓库：`D:\项目\REA\REA\重构\老友粉店`
基线：`main` `e0d1947d`（开工时 clean）

## 0. 这一批做了什么

给 classic V5 增加一个**玩家可见、只读**的「今日牌」面板。它只把 `classicTodayCards(state)` 的结果显示出来，不改 `sim/**`、`flow/**`、`classicCards.ts`，不新增玩法，不新增「打牌」动作，也不会编造牌。

- 标题直接写明：**`今日牌 · 只看`**
- 固定说明：**`classic 只预告 · 不可点打`**
- `open` 且 `classicTodayCards().ok` 时显示真实的三张牌：牌名、stake（做什么）、`可执行` / `不可执行`；`available=false` 时原样显示 `lockText`
- 非 `open`（`setup` / `prep` / `closing` / `finished` / `dayReport`）只显示 `classicTodayCards().reason`，不出牌
- 面板是挂在 `document.body` 上的全屏模态层：`#stage` 有 `scale(var(--stage-scale))`，若把面板放进 `#stage` 会在手机横屏缩小；挂 body 后按真实视口排版
- 入口：桌面 `#topbar`；手机竖屏（≤520px）隐藏 topbar 入口，模块自动在 `#datahud [data-data-actions]` 补一个「今日牌」按钮（可通过 `dataHudFallback:false` 关闭）；也支持传入 `#float` 等额外入口
- 交互：点入口打开；× 关闭按钮 ≥44px 触控地板；Esc 关闭；打开后焦点落在关闭按钮；Tab 不跑出面板；关闭后焦点回到入口；重复挂载不会多出一个面板
- 重绘：`update(state)` 先算 `todayCardsView(state)` 的 JSON 签名；签名没变不重绘；关闭状态下只记最新签名，等打开时再画

## 1. 文件清单（本窗只动这四个）

| 文件 | 状态 | 说明 |
| --- | --- | --- |
| `game/src/ui/classicTodayCardsPanel.ts` | 新增 | 纯视图投影 + 独立 DOM 控制器 + `mountClassicTodayCards` |
| `game/src/ui/classic-v5-todaycards.css` | 新增 | V5 广西像素风样式；所有规则以 `html[data-classic-skin="v5"]` 开头；无 `!important` |
| `game/tools/mb106-cards-ui.test.ts` | 新增 | 纯函数测试 + 源码/样式静态契约测试（仓库没有 jsdom 依赖，未新增包） |
| `runs/W0-mb106/cards-wiring.md` | 新增 | 本接线文档 |

未修改：`hud.ts`、`index.html`、`classicCards.ts`、`sim/**`、`flow/**`、其他 CSS/测试。未 build / commit / push / deploy。

## 2. 模块 API

```ts
// game/src/ui/classicTodayCardsPanel.ts
export const TODAY_CARDS_TITLE = "今日牌 · 只看";
export const TODAY_CARDS_NOTICE = "classic 只预告 · 不可点打";
export const TODAY_CARDS_TRIGGER_TEXT = "今日牌";
export const TODAY_CARDS_DIALOG_ID = "todaycards-dialog";

export function todayCardsView(state: GameState): TodayCardsView;
export function todayCardsSignature(state: GameState): string;
// 纯投影半段，供锁定态 fixture 测试；正常调用用上面的 todayCardsView(state)
export function todayCardsViewFromClassic(source: ClassicTodayCards): TodayCardsView;

export interface MountClassicTodayCardsOptions {
  triggers?: HTMLElement | HTMLElement[]; // 额外入口（模块会给它加 data-today-open 并负责点击）
  dataHudFallback?: boolean;              // 默认 true：自动在 #datahud [data-data-actions] 补手机入口
  onOpen?: () => void;
  onClose?: () => void;
}

export interface ClassicTodayCardsHandle {
  update(state: GameState): void;
  open(): void;
  close(): void;
  isOpen(): boolean;
  refresh(): void;  // HUD 重组/搬移入口后可重绑（当前 HUD 只搬 prefs/audio/more，不改我们的按钮，可不调）
  destroy(): void;  // 若 mountHud 有销毁钩子则调用
}

export function mountClassicTodayCards(
  host: HTMLElement,
  options?: MountClassicTodayCardsOptions,
): ClassicTodayCardsHandle;
```

`host` 支持三种形态：

1. 专用容器（推荐）：`<div id="todaycards" class="todaycards-slot">…</div>`。容器里已有 `button[data-today-open]` 就直接绑定；没有就由模块创建并追加一个 `button.todaycards-trigger`。
2. 现成按钮：`<button data-today-open>今日牌</button>`。直接绑定。
3. `#topbar` 本身（兜底）：会在末尾追加按钮；**不推荐**，会改变顶栏顺序。

同一 `Document` 只建一个控制器、一个 overlay；多次 `mountClassicTodayCards()` 复用同一个实例并重绑入口，不会重复挂载。入口点击由模块在 `document` 上做事件委托（匹配 `[data-today-open]`），**主窗不需要再写 click 调用**。

## 3. 主窗接入（hud.ts + index.html 的确切改法）

### 3.1 `game/index.html`：引入 CSS（一行）

当前 `classic-v5-landscape-fix.css` 在约第 25 行。在它后面加一行（仍放在 `<head>` 内、`classic-v5.css` 之后）：

```html
<link rel="stylesheet" href="./src/ui/classic-v5-todaycards.css">
```

注意路径写 `./src/ui/...`，与现有 stylesheet 行一致；Vite 构建会自动处理。

### 3.2 `game/src/ui/hud.ts`：import

在现有 `import { classicWorkbench } from "./classicWorkbench";`（当前约第 74 行）后面加：

```ts
import { mountClassicTodayCards } from "./classicTodayCardsPanel";
```

### 3.3 `game/src/ui/hud.ts`：topbar HTML

在 `#topbar` 模板内、现有 `<button ... class="pill prep" data-openpill ...>`（当前约第 346 行）**之前**插入：

```html
        <div id="todaycards" class="todaycards-slot">
          <button type="button" class="todaycards-trigger" data-today-open="primary" aria-label="打开今日牌（只读预告）">今日牌</button>
        </div>
```

说明：

- 也可以只写 `<div id="todaycards" class="todaycards-slot"></div>`，模块挂载时会自动补上按钮；显式写按钮更便于静态检查和样式调试。
- 按钮文字是「今日牌」，面板标题才是「今日牌 · 只看」。不要用「打牌」「出牌」这类文字。
- 手机竖屏 CSS 隐藏的是 `#topbar` 下的入口（`#todaycards` / `.todaycards-slot` / `.todaycards-trigger` / `[data-today-open]`），不影响 `#datahud` 里的入口。

### 3.4 `game/src/ui/hud.ts`：挂载（在 `syncMobileChrome();` 之后）

当前 `syncMobileChrome();` 在约第 1257 行，后面是 `let lastToday = -1;`。在两者之间插入：

```ts
  // MB106′ P1445：classic 今日牌只读面板；桌面入口在 #topbar，手机竖屏由模块补进 #datahud 动作行
  const todayCards = mountClassicTodayCards(
    el.topbar.querySelector<HTMLElement>("#todaycards") ?? el.topbar,
    { dataHudFallback: true },
  );
```

- 默认就是 `dataHudFallback:true`，写出来是为了接线位置一目了然。
- 如果主窗更希望自己控制手机入口，传 `{ dataHudFallback: false }`，并在 `#datahud [data-data-actions]` 里放一个 `<button type="button" class="todaycards-data-trigger" data-today-open="fallback">今日牌</button>`（或把该按钮放进 `triggers` 选项）。
- 若以后有 `mountHud` 的销毁/重建钩子，调用 `todayCards.destroy()`。

### 3.5 `game/src/ui/hud.ts`：render 里更新（面板唯一的数据入口）

`render` 是 `const render = (s: GameState, score: RecipeScore): void => {`（当前约第 1982 行），结尾在 `speedEls.forEach(...)`（当前约第 2620–2621 行）之后的 `};`（当前约第 2622 行）前。加一行：

```ts
    // MB106′ P1445：classic 今日牌只读面板；签名没变时模块内部会直接 return
    todayCards.update(s);
```

必须放在 `render` 函数体内，且当前 `render` 没有提前 return（只有内部 `map` 回调里的 return）。`update(s)` 自己带缓存，不需要主窗再写 `if`。

### 3.6 可选：`#float` 第二入口（不是必须）

如果桌面/横屏想在 `#float` 详情区也放一个入口（例如顶栏拥挤时），在 `#float` 的可见区域放：

```html
<button type="button" class="todaycards-trigger" data-today-open="float">今日牌</button>
```

并在挂载时把它传入：

```ts
const floatTodayBtn = document.querySelector<HTMLElement>("#float .todaycards-trigger");
const todayCards = mountClassicTodayCards(host, {
  triggers: floatTodayBtn ? [floatTodayBtn] : undefined,
  dataHudFallback: true,
});
```

模块会给传入的 `triggers` 补 `data-today-open`、`aria-*` 并复用同一个面板。CSS 已提供 `#float .todaycards-trigger` 的 V5 样式。但 `#float` 是动态的卡牌/详情浮层，可能随时被隐藏或清空，**不建议把它当作唯一入口**；首选仍是 topbar + 手机 datahud 自动兜底。

## 4. 样式与布局要点

- 所有选择器都以 `html[data-classic-skin="v5"]` 开头；daily 没有这个属性，完全不命中。
- 调色：米纸 `#fbf0cd`、亮纸 `#fff8e6`、墨框 `#171820`、硬影 `#352224`、深靛标题带 `#26303c`、米金字 `#f4e4bc`、铜鼓金 `#d7a343`；硬边、无圆角、无大面积 `!important`。
- 面板层 `.todaycards-overlay`：`position: fixed; inset: 0; z-index: 9600;`，高于 `#phone-dock` 的 9000 和一般 V5 浮层；遮罩 `rgba(13,17,23,.78)`，`padding` 含 `env(safe-area-inset-*)`。
- `.todaycards-dialog`：`width: min(760px, 100%); max-height: 100%; display:flex; flex-direction:column; overflow:hidden;`；标题带固定，正文 `.todaycards-body` 独立 `overflow-y:auto`，所以高内容不会撑出视口。
- 关闭按钮：`min-width:44px; min-height:44px;`；实际宽 52px，高度随标题带拉伸（≥44px）。
- 桌面/横屏：三列 `repeat(3, minmax(0, 1fr))`；`@media (max-width: 640px)` 改单列；`@media (max-height: 480px)` 压紧间距，三列保留；文字 `overflow-wrap:anywhere`，长牌名/锁因不会顶宽。
- 手机竖屏 datahud 动作行入口：`#datahud .dataacts .todaycards-data-trigger`，`min-height: var(--tap-floor)`，`flex:1 1 0`，沿用 V5 米金按钮观感。

## 5. 已知风险 / 注意事项

1. **没有 jsdom，DOM 行为未在本窗做运行时单测**：`package.json` 没有 jsdom，本窗按约定未加包。已测的是纯视图/签名/静态源码与 CSS 契约（9 条）；真实打开、Esc、焦点、重复点击、三档视口需要 W0 集成后跑浏览器/Playwright 验证。
2. **当前 `classicTodayCards` 的真实 `open` 结果通常三张全是可执行**：`classicCards.ts` 直接取 `pickCards(state)`，而 `pickCards` 只从 `cardAvailable` 为真的牌里抽。因此实机一般看到三个「可执行」；`available=false` 的「不可执行 + lockText」渲染分支已用合成 `ClassicTodayCards` fixture 测过，未来若源适配器返回锁定牌会照常显示，本模块不编造锁因。
3. **自动注入 datahud 动作行会改变 `#datahud .dataacts` 的按钮数量**。若既有 HUD 测试对动作行按钮数量/顺序有精确断言，需要同步更新，或挂载时传 `{ dataHudFallback:false }` 改由主窗自己放按钮。模块只在按钮末尾追加，不搬移现有的 prefs/audio/more。
4. **顶栏可能触发既有的 `data-tight` 宽度逻辑**：多了一个顶栏项，1024 宽度或窄桌面下请顺手确认 `data-tight` 是否过早收起日期/常客。真的挤就考虑把入口缩成 `#float` 或减少 topbar 间距，不要改本模块的固定标题/说明。
5. **不要 `#stage` 里挂面板**：`#stage` 被 `scale(var(--stage-scale))` 缩放，手机横屏 844×390 时若放在里面，面板和关闭按钮会跟着缩到很小；本模块已把 overlay 挂到 `document.body`，`host` 只放入口按钮。
6. **Esc 与 datahud 的层次**：模块在 `document` capture 阶段处理 Esc 并 `stopPropagation`，所以从 datahud 打开的「今日牌」按 Esc 只关面板，底下的 datahud 保持打开，焦点回到「今日牌」按钮；再按一次 Esc 才交给 HUD 关 datahud。这是有意的，别在 hud.ts 再加一个重复的 Esc 监听。
7. **重复挂载安全**：同文档多个入口共用一个 overlay；多次调用 `mountClassicTodayCards` 只会重绑入口。最后传入的 `onOpen/onClose/dataHudFallback` 生效。
8. **`#float` 入口不是唯一入口**：它随详情内容显隐，topbar（桌面）和 datahud 动作行（手机竖屏）才是稳定入口。

## 6. 手动验证步骤（W0 集成后）

1. 类型与单测（已完成，可复跑）：
   ```powershell
   cd D:\项目\REA\REA\重构\老友粉店\game
   npx tsc --noEmit
   npx vitest run tools/mb106-cards-ui.test.ts
   ```
2. 启动开发/预览（不在本窗 build）：打开 classic HUD，确认顶栏出现深靛金边「今日牌」按钮；daily（无 `data-classic-skin="v5"`）不应出现任何 `.todaycards-*` 样式或入口。
3. 1440×900 点击「今日牌」：标题「今日牌 · 只看」，说明「classic 只预告 · 不可点打」，三张牌有牌名、stake、可执行状态；点 × 或按 Esc 关闭；关闭后焦点回到入口；快速连点入口不应叠出两层遮罩。
4. 在 `prep` / `closing` / `setup` / `finished` / 有 `dayReport` 时点开：应只看到一句原因，没有牌名/牌面。
5. 844×390 横屏：面板完整在视口内，三列不挤破，长文本换行，正文可滚动，× 可点；390×844 竖屏：单列、面板可滚动、× 可点。
6. 390×844：顶栏按钮隐藏；打开 datahud，动作行有「今日牌」；点开后关面板，datahud 仍在；再关 datahud。
7. 调 `s.phase` 切回 `open` / 关闭面板再打开，确认 `update` 后内容更新且没有残留旧牌。

## 7. 本窗实测记录

```text
cd game; npx tsc --noEmit
（exit 0，无输出）

cd game; npx vitest run tools/mb106-cards-ui.test.ts
RUN v5.1.0 D:/项目/REA/REA/重构/老友粉店/game
✓ tools/mb106-cards-ui.test.ts (9 tests)
Test Files  1 passed (1)
Tests       9 passed (9)
```

收口复跑（2026-12-30 08:19）：

- `classicTodayCardsPanel.ts` 第 115 行已是 `readonly handle: ClassicTodayCardsHandle;`（public），W0 早先复跑看到的 `TS2341: Property 'handle' is private` 是修复前版本；当前 `npx tsc --noEmit` exit 0、无输出。
- `npx vitest run tools/mb106-cards-ui.test.ts` 再次 **9 passed (9)**。
