# MB109′ · P1432 下一刀（S0 无障碍基线 + 只读 VM sibling 字段）

- 仓库：`D:\项目\REA\REA\重构\老友粉店`，base `4a7413c8`（main 干净检出时），未 commit / 未 build / 未 deploy。
- preview：`http://localhost:4277/?mode=classic&seed=11`（MB108 构建，只读探测，未改产品）。
- 本批只做两件：① S0 无障碍基线探针；② `classicWorkbench.ts` 里能安全从只读 VM 给出的 sibling 字段 + 5 条定向单测。
  `hud.ts` 一行没动（接线归 W0）；sim / 经济 / 存档 / schema 未碰。

---

## 一、S0 无障碍基线结果（`tools/gate/mb109_a11y_probe.py`）

**定位：基线探测，不是门。** 脚本只读、恒 exit 0（除非浏览器启动失败）；断言阈值留给产品/W0 拍板后再决定是否升为 gate。
产物：`runs/W0-mb109/a11y-baseline.json`（全量明细，含每个页签的焦点步序、小按钮全量清单、弹层按钮 aria 全量）、
`runs/W0-mb109/a11y-baseline.log`（逐行摘要）。两档视口：`1440×900`（desktop）、`390×844`（mobile），
进入 classic、点开七个页签（配方 / 员工 / 店铺 / 增益 / 赛事 / 图鉴 / 账本），每页签 45 次 Tab。耗时 ~23.5s，exit 0。

### 1. 键盘 Tab 可达与焦点可见

| 指标 | desktop 1440×900 | mobile 390×844 |
|---|---|---|
| 页签 tabbable（普通 `button/a/input/select/textarea/[tabindex]` 且可见未禁用） | recipe 83 / staff 48 / shop 169 / perk 64 / contest 52 / collection 48 / ledger 48 | 72 / 45 / 166 / 61 / 49 / 45 / 45 |
| 45 次 Tab 落点 unique | 126（弹层内 86 / 弹层外 40） | 120（弹层内 83 / 弹层外 37） |
| 带可见焦点指示（computed outline 或 box-shadow 非 none） | 125 | 120 |
| **无任何焦点可见指示** | **1**：desktop `recipe` 第 12 次 Tab 落到无 class 的 `<input type="text" value="老友粉">` | 0（该 input 本次走查未落到） |
| 无可用文本名 visible button / modal button | 0 / 0 | 0 / 0 |

- 那个无焦点环的 input 是 `game/src/ui/panels/recipe.ts:519` 的改名输入（`<label class="drename"><span>叫</span><input type="text" maxlength="8" data-rename …>`），隐式 label 名「叫」，
  computed `outline-style: none; outline-width: 3px; box-shadow: none` —— **真实问题：键盘 Tab 到它时看不出焦点在哪**。本批不动产品，留 W0/后续拍板。
- **焦点逃逸/无焦点陷阱**：desktop 315 步里 169 步落在弹层外，mobile 180/315。每个页签的首次逃逸点：desktop 全是顶栏 `regsjump`（常客/喜好），mobile 是底栏 `databtn`（数据）；
  弹层打开后 Tab 不会困在弹层内（shop 页签例外：desktop 45/45 全在弹层内，因该页 tabbable 多）。`noneSteps`（落到 body）两档各 6。
  → 现状是「弹层不是模态焦点域」，不是 bug 判据但影响键盘可用性，记为基线。

### 2. aria-label / role

| 指标 | desktop | mobile |
|---|---|---|
| 页签按钮数（7 页签 × 7 快照） | 49 | 49 |
| 带 `role` / `aria-label` / `aria-selected` / `aria-controls` | 0 / 0 / 0 / 0 | 0 / 0 / 0 / 0 |
| 有可见文字（可访问名来自文本） | 49 | 49 |
| `role="tablist"` 命中 | 0 / 7 快照 | **7 / 7 快照** |
| 弹层按钮带 `aria-label` | 0 | 0 |
| 弹层按钮带 `role` | 0 | 4（`recipe` 快照的 4 个 `rsub`：调味/火候/粉型/售价，89×44，`role="tab"`） |
| 弹层容器 `role=dialog / aria-modal / aria-label / tabindex` | 无 | 无 |

- 页签（7 个主 tab）没有 `role="tab"`、没有 `aria-selected`、没有 `aria-controls`，靠可见文字命名；mobile 有 `role="tablist"` 容器但子按钮不是 tab。
- 弹层 `div.modal > #hud > #stage > body` 无 dialog 语义、无 aria-modal、无名称。弹层按钮无空名（文本可读），但不带 aria-label。

### 3. 可见按钮屏幕盒 < 44px（WCAG 2.5.8 目标尺寸 24px 的下限之上 / 44px 触控建议）

- **desktop 每页签 smallCount=28**，去重后 28 个（都在弹层之外，弹层打开时仍在屏上，故 7 个页签快照都数到同一批）：
  - `regsjump` 常客 0 喜好 0/72：137.1×24.8
  - `cookmanual-trigger` 四料手操：199.2×35.2
  - 4 个 `spd` 倍速 ×1/×4/×8/×16：48~56.3×38.7
  - `todaycards-trigger` 今日牌：79.1×39.8
  - 21 个 `chip` 浇头（55.1~70.9×41）：油条、煎蛋、牛肉片、牛腩、猪杂、猪粉肠、猪肉片、猪肚、猪肝、猪花肠、生菜、生鸡蛋、瘦肉片、碎肉、葱花、西红柿、豆芽、豆豉、酸笋、酸辣椒、鹌鹑蛋
- 弹层内按钮最小：desktop 48×51.6（≥44）；**mobile 全页签 smallButtons=0**（按钮高度 min 44），弹层内最小 44×44。
- visible links `a[href]`：0。

### 4. 横向溢出

| 指标 | desktop | mobile |
|---|---|---|
| 页签 `scrollWidth > clientWidth`（documentElement / body / modalBox / modalBody / paneScroll） | 0 | 0（modalBox/modalBody/paneScroll 均无溢出） |
| `body.scrollWidth` / `innerWidth` | =1440 / 1440 | **483 / 390**（documentElement.scrollWidth = 390，被 html 裁掉，不可滚动） |

→ 没有「可滚动横向溢出」；但 mobile `body` 的内容宽度 483 > 390，有被裁掉的横向内容（观察项，不阻断）。

### 5. 错误

- page errors：0 / 0；console errors（非 `/laoyou-api/`）：0 / 0。
- 唯一 console 错误是各 1 条 `/laoyou-api/line` 404（本地 preview 无后端，已单列 `apiConsoleErrors`）。

---

## 二、`classicWorkbench.ts` 新增的 sibling 字段（旧字段一个没动）

只读 VM（`classicWorkbench(state)`）补了 4 组「hud.ts 目前仍直接读 `s.*` 渲染、但只读 VM 已能安全算」的字段；不新增 state 写入、不进存档/schema。

| 新字段 | 类型 | 口径（与 hud.ts 旧式逐字同源） |
|---|---|---|
| `topbar.openPill.{clock,left,wide,compact}` | string / number / string / string | `clockOf(flow.minuteOfDay)`、`minutesLeft(flow.minuteOfDay)`、`openPillText(clock, left, false/true)`；界面用 `isPortrait()` 选 wide/compact。等价 hud.ts:2007-2011 |
| `left.dish.stationTitle` | string | `一碗 … 分：炒锅 … · 汤锅 … · 粉篓 …｜最慢是{STATION_NAMES[slow.station]}（… 分）`，同 hud.ts:2424-2428；算不出（残缺态/非有限数/站名缺失）给 `""` |
| `left.hot.{actionsUsed,actionsTag,tooltip}` | number / string / string | `actionsUsed = (frenzy.manualDay===absDayOf ? 1:0) + (shiftUsedToday(serve)?1:0) + (shiftUsedToday(pull)?1:0)`；`actionsTag = phase==="open" ? " · 今日动作 N/3" : ""`；`tooltip` 为 live / 非 live 两分支 + actionsTag。等价 hud.ts:2298-2305 |
| `right.{customerRowsKey,hasCustomers}` | string / boolean | 基于**原始** `flow.customers` 全量原序：`id + status 首字 + elapsed + (regular?"R":"") + tier ?? ""` join `"|"`；`hasCustomers = flow.customers.length > 0`（与 `data-has-cust` 同口径，不受 6 行展示上限影响）。等价 hud.ts:2384-2385 |

实现细节：所有新字段走 `safe()` 包裹，残缺 `{} as GameState` 下返回安全默认（空串 / 0 / false），不抛、不读 DOM。
`customerRowsKey` 对脏数据（非对象元素）跳过内容但保留 `"|"` 槽位；`hasCustomers` 仍按原始长度判（与旧 HUD 同义）。
测试：`game/tools/mb109-p1432.test.ts`，5 例全过（openPill 5 个钟面；hot 未用/用满/live/closing；right 9 条>6 行/空/脏数据；dish 与 stageMinutes/slowestStation/STATION_NAMES 同值含改灶数；纯函数/不改 state/两次深度相等/`{}` 默认值）。

---

## 三、`hud.ts` 建议接线（W0 做；本批未改 hud.ts）

行号以 `4a7413c8` 的 `game/src/ui/hud.ts` 为基准：

1. **顶栏营业中胶囊**（hud.ts:2006-2011）
   ```ts
   // 旧
   el.openpill.textContent = openPillText(
     clockOf(s.flow.minuteOfDay),
     minutesLeft(s.flow.minuteOfDay),
     isPortrait(),
   );
   // 新
   el.openpill.textContent = isPortrait() ? wb.topbar.openPill.compact : wb.topbar.openPill.wide;
   ```
   接线后 hud.ts:10 的 `clockOf`/`minutesLeft` 与 hud.ts:29 的 `openPillText` 若无别处使用可删；`isPortrait` 仍被别处用，保留。
2. **热卖动作计数与 tooltip**（hud.ts:2298-2308）
   ```ts
   // 旧：2298-2305 actsUsed / actTag / fzFull 三段整块删除，改为
   el.frenzytxt.title = wb.left.hot.tooltip;
   el.frenzytxt.textContent = fzPortrait ? hotVm.statusLabel : wb.left.hot.tooltip;
   ```
   同块 2323 `const fzOpenPhase = s.phase === "open";` → `const fzOpenPhase = wb.topbar.phase === "open";`；
   2302 的 open 判断已含在 `wb.left.hot.actionsTag` 里（旧 `absDayOf`/`shiftUsedToday` 若 hud.ts 别处无引用可清 import）。
3. **候餐列表重绘 key / data-has-cust**（hud.ts:2384-2385）
   ```ts
   // 旧
   const custKey = s.flow.customers.map((c) => `${c.id}${c.status[0]}${c.elapsed}${c.regular ? "R" : ""}${c.tier ?? ""}`).join("|");
   el.custlist.toggleAttribute("data-has-cust", s.flow.customers.length > 0);
   // 新
   const custKey = wb.right.customerRowsKey;
   el.custlist.toggleAttribute("data-has-cust", wb.right.hasCustomers);
   ```
4. **今日牌 econ title**（hud.ts:2424-2428）
   ```ts
   // 旧
   {
     const sm = stageMinutes(s);
     const slow = slowestStation(s);
     el.econ.title = `一碗 …`;
   }
   // 新
   el.econ.title = wb.left.dish.stationTitle === "" ? el.econ.title : wb.left.dish.stationTitle;
   ```
   （或直接 `el.econ.title = wb.left.dish.stationTitle;`——旧式在残缺态会抛/出 NaN，新字段给 `""`；W0 按现有容错口径选。）
5. **可选**：hud.ts:1989 `const phase = s.phase;` → `wb.topbar.phase`；1991-1992 `s.shopName` → `wb.topbar.shopName` / `wb.topbar.shopNamed`。低风险，随 W0 顺手。

---

## 四、仍未迁出 `hud.ts` 的 `s.*`（本批判断：需子 VM / DOM / 产品拍板）

- **日结单 `dayReport` 整块（hud.ts:2039-2186）**：需要 `dayReport` 结构的只读派生（明细行、汇总、建议文案），字段多且带业务文案，建议单独做 VM 切片，不宜在本次零散塞。
- **事件弹窗 `events.pending`（hud.ts:2495-2531）**：依赖事件队列与文案分支，需产品确认弹窗文案来源。
- **市场行情 `market`（hud.ts:2453-2478）** 与 **`tierBoard`（hud.ts:2434-2450）**：涉及数组渲染、分档文案，需专门 VM 子结构。
- **语音/对话 `ask` 里的 `s.month`/`s.day`（hud.ts:2103-2126）**、**`s.todayCustomers` 增量 bump（hud.ts:2488-2493）**（`topbar.stats.todayCustomers` 已有可直接用，但涉及缓存键语义，留给 W0 统一处理）。
- 其余 `s.frenzy` / `s.settledThroughDay` 缓存键等：属于写时序/缓存键，不是只读 VM 能替代的。

## 五、未解边界（未做）

- **S0 产品修复未做**：页签缺 `role=tab`/`aria-selected`/`aria-controls`（mobile 有 tablist 无 tab 子）、弹层无 `role=dialog`/`aria-modal`/焦点陷阱、desktop recipe 改名 input 无可见焦点环、28 个 desktop <44px 按钮、mobile `body.scrollWidth 483 > 390`——全部只记基线，未改产品。
- **hud.ts 未接线**：W0 负责（本批只给字段 + 建议片段 + 单测）。
- **S3 画布试点未做**、**S4 未做**、**S5 未做**。
- 未 build / commit / push / deploy；未跑全量 vitest / 其它 gate（按本批边界）。

## 六、本批文件

| 文件 | 动作 |
|---|---|
| `tools/gate/mb109_a11y_probe.py` | 新增（只读基线探针） |
| `runs/W0-mb109/a11y-baseline.json` | 新增（基线明细） |
| `runs/W0-mb109/a11y-baseline.log` | 新增（基线日志） |
| `game/src/ui/classicWorkbench.ts` | 修改：新增 sibling 字段（旧字段未动） |
| `game/tools/mb109-p1432.test.ts` | 新增（5 例定向单测） |
| `runs/W0-mb109/p1432-notes.md` | 新增（本文件） |

验证：`npx tsc --noEmit` exit 0；`npx vitest run tools/mb109-p1432.test.ts --no-file-parallelism` → 1 file / 5 tests passed；探针 exit 0。
