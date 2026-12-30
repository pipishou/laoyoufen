# MB108′ · P1431 — 四料手操接入真实日循环：状态机 + 只读适配（W0 接线说明）

日期：2026-12-30 · 分支 main（基线 c8983f71）· 未 build、未 commit
文件范围：只动 `game/src/sim/cookManual.ts`（扩展纯函数，原 API 与实现未改语义），新增 `game/src/ui/classicCookManual.ts`、`game/tools/mb108-p1431.test.ts`、本 notes。

---

## 一句话

四料手操（酸笋→豆豉→蒜米→辣椒酱）从"零调用的原型"推进为**跟着真实日循环走、只读 GameState 的纯函数状态机 + UI 适配层**：营业期**第一碗真实出碗才开锅**，一天一锅，打烊收锅（半锅作废），跨日重置。**不改经济、不改存档、不改 sim 核心结算与数值**；但 `hud.ts` 尚未接线（W0 负责，本文给接线点与片段），所以**产品界面上暂时还看不到入口**——P1431 要等 W0 接完线、探针在真界面上点出来才算关闭。

---

## 为什么不接 "出碗窗口"（设计决定）

`DAY_MINUTES = 120`（`sim/customer.ts:86`），`main.ts:244` 注释默认 ×4 = 一天 30 秒、`main.ts:246` 实际 `let speed = 1`（默认 ×1）；`data/balance.ts:160 serveMinutes: 1`。一碗的出碗窗口只有 1 个游戏分钟 = ×1 下 1 秒左右。四步手操塞进这个窗口在真实节奏里点不完，所以**不按碗**、**按天**：碗照旧自动出（零改动），手操是当天开锅后由玩家自己按顺序下四味，不卡碗、不加时、不扣钱。这样入口真实存在（要让玩家拖长一天才误触不到），且完全不碰经济。

## 状态机 API（`game/src/sim/cookManual.ts`）

原有原型（MB104，未改）：`CookMaterialId` / `COOK_MATERIAL_ORDER` / `CookRun` / `CookRecord` / `isCookMaterial` / `beginCook` / `addMaterial` / `cookGradeOf` / `cookVerdictText` / `cleanCook` / `settleCook` / `cookOf`。

新增（追加在 `cookOf` 之后）：

| 导出 | 签名 | 作用 |
| --- | --- | --- |
| `CookLoopPhase` | `"setup" \| "prep" \| "open" \| "closing"` | 日循环阶段（与 GameState.phase 对齐） |
| `CookLoopFlow` | `{ servedToday?: number; serveBank?: number; serveCooldown?: number; serveInterval?: number }` | 只声明本状态机读的 flow 字段（结构化，不 import 产品类型） |
| `CookLoopState` | `{ day: number; phase: CookLoopPhase; flow?: CookLoopFlow }` | 真实 `GameState` 直接可传（结构化子类型） |
| `CookManualRecord` | `CookRecord & { misses: number }` | 落进会话内存的当天记录 |
| `CookManualSession` | `{ day: number; inOpen: boolean; startedToday: boolean; run: CookRun \| null; records: readonly CookManualRecord[] }` | 会话（纯值对象，immutable 更新） |
| `beginCookManualSession` | `(day?: number) => CookManualSession` | 空会话（day 默认 0；HUD 初始化用） |
| `syncCookManual` | `(session, state: CookLoopState) => CookManualSession` | 每次交互/渲染前同步真实日循环（幂等；不修改入参） |
| `createCookManualSession` | `(state: CookLoopState) => CookManualSession` | `syncCookManual(beginCookManualSession(), state)` |
| `cookNextMaterial` | `(run: CookRun \| null) => CookMaterialId \| null` | 下一味；未开锅/下齐 → null |
| `recordCookRun` | `(run, atDay) => CookManualRecord \| null` | 仅 done 时产记录（placed 复制一份） |

**同步规则（`syncCookManual`，全部纯函数、返回新对象）**

1. `Number.isFinite(state.day) && Math.floor(day)` 与 `session.day` 不同 → **新的一天**，返回全新空会话（`run=null`、`records=[]`、`startedToday=false`），按新一天重新判定。
2. `state.phase !== "open"` → `inOpen=false`、`run=null`（半锅或满锅都在打烊时收掉；已完成的记录**保留**）。
3. `state.phase === "open"` → `inOpen=true`；若 `!startedToday` 且（`servedToday > 0` 或 `serveCooldown > 0`）→ 开今天这一锅：`startedToday=true`、`run=beginCook()`。**`serveBank` 单独涨不算**（没出过碗不开锅）。
4. `startedToday === true` 后：同一天无论再出多少碗、同日再进 open，都**不重开第二锅**（满锅不重开、半锅打烊后同日再开门也不补发）。

**四步推进（`ui/classicCookManual.ts` 的 `tapCookMaterial`）**

- 先 `syncCookManual(session, state)`，再按 `run` 状态判定：
  - 无 `run`：`inOpen===false` → `not-open`；`inOpen===true`（还没出第一碗）→ `not-started`。均拒绝。
  - `run.phase==="done"` → `done` 拒绝（不重复记记录）。
  - `raw` 不在 `COOK_MATERIAL_ORDER` → `unknown-material` 拒绝，**不记错序、不推进**。
  - `raw !== 下一味` → `wrong-step`：**拒绝这一步**（不 placed、step 不变），调用原 `addMaterial` 使 `misses+1`、写 `lastMiss`，会话 run 换成新对象；返回 `accepted:false, expected, got, step, message`。
  - 正确 → 调用原 `addMaterial` 推进；第四味下齐后 `phase==="done"`，`recordCookRun(run, day)` 若 `records` 还没有同 `atDay` 记录则追加（会话内唯一允许的"写"）。
- 评级沿用原 `cookGradeOf`：**4/4 且 0 错序 → 2（到位）；4/4 且 1 次错序 → 1（及格）；≥2 次错序 → 0（失败）**。错序后仍可补完（只是评级降档）。
- 文案：`cookMaterialLabel(id)` → 酸笋 / 豆豉 / 蒜米 / 辣椒酱。

## UI 适配 API（`game/src/ui/classicCookManual.ts`，纯函数，只 import `../sim/cookManual`）

| 导出 | 说明 |
| --- | --- |
| `COOK_MANUAL_LABELS` | `{ "soup.sourbamboo": "酸笋", "soup.douchi": "豆豉", "soup.garlic": "蒜米", "soup.chili": "辣椒酱" }`（每个料必须有中文名，否则 HUD 不算可读入口） |
| `COOK_MANUAL_TOTAL` | `4` |
| `cookManualView(session)` | 生成 views：`key, day, status("idle"\|"cooking"\|"done"\|"closed"\|"discarded"), title, inOpen, active, done, canTap, step, total, progressPct, nextId, nextLabel, hint, verdict, misses, grade, hasGrade, steps, record, records, startedToday` |
| `cookManualFrame(session, state)` | `{ session: syncCookManual(...), view: cookManualView(...) }` — HUD 每次 render 调它 |
| `tapCookMaterial(session, state, raw)` | `{ session, accepted, reason: "ok"\|"not-open"\|"not-started"\|"done"\|"unknown-material"\|"wrong-step", expected, got, step, done, grade, message }` |
| `cookManualVerdictText(run)` | 到位/及格/失败的中文评语 |
| `cookGradeLabel(grade)` | `"到位（零错序）" \| "及格（错一次）" \| "失败（错两次及以上）"` |

**视图语义（给 HUD 文案与状态）**

- `status`：`idle` 今天还没开锅（`hint` 区分「还没开门」与「开门后第一碗出碗才开锅」）；`cooking` 进行中；`done` 今天已下齐；`closed` 今天已收锅（有记录）；`discarded` 今天半锅打烊作废（无记录）。
- `canTap = status === "cooking"`；**入口按钮必须按它启用/禁用**（不是假按钮：禁用即真实状态，不是靠 CSS 藏）。
- `steps`：固定 4 项，每项 `{ id, index, label, state: "done"|"next"|"pending", stateLabel: "已下"|"下一味"|"待下", pressed: state==="done", dataMaterial: id }`（供 DOM `data-cook-material`、`aria-pressed`、样式用）。
- `grade/hasGrade`：`done` 后为实际评级与 true（0 分也算有评级）；其余为 0/false（注意区分"0 分"与"没评级"）。
- `hint`：人话提示（如「第一碗出碗才开锅」「下一味：酸笋（1/4）」「顺序不对…该下酸笋」「错序 1 次：仍可收锅，只能评及格」「四料下齐：到位（零错序）」「今日已收锅：到位（零错序）」）。
- `key = d{day}:o{inOpen?1:0}:{status}:{step}:{misses}:{g{grade}|-}`：**`inOpen` 也在 key 里**（开门但还没出碗时 hint 会从"开门"变"第一碗"，缓存键必须变）；错序次数也在 key 里（否则错序提示不重画——仓库第 13 次踩的面板缓存键坑）。
- `progressPct`：`step/4*100`（0/25/50/75/100）。

## `hud.ts` 接线点（W0 做；本批按约束**未改** `hud.ts`）

已核实的锚点（当前 main）：

- `game/src/ui/hud.ts:90` `const COOK_STAGES = ["炒料","煮粉","合煮","出餐"] as const;` —— 这是**自动灶台工序**（`cookStageOf` 驱动），与本手操是两回事，**不要改/不要复用 `data-cook-step`**（MB78′ 有既有布局/探针/移动端契约）。
- `game/src/ui/hud.ts:294` `export function mountHud(root: HTMLElement, opts: HudOptions = {}): Hud` —— 在这里加会话变量。
- `game/src/ui/hud.ts:358-368` `<div id="cook" class="card">` … `.cookstage`（`data-cook-lbl` / `data-cook-step`）… `.cookbar [data-cookbar]` … `data-cooknow` … `.opdish [data-opdish]` —— 新增块放 `#cook` **内部末尾**（`.opdish` 之后、`</div>` 之前），或 W0 自己定位置；不要占 `.cookstage`。
- `game/src/ui/hud.ts:1070-1071` `els.cookSteps` / `els.cookLbls` 是旧灶台的；手操元素自己 `q(...)` 查。
- `game/src/ui/hud.ts:1484` `let lastState: GameState | null = null;` 在 `createHud` 闭包里 —— 点击监听要放能访问 `lastState` 的作用域（与现有 `els.cookSteps` 的监听放在一起），或给 `render(s)` 里存一份 `lastState = s`。

**最小接线片段（示例，W0 按既有风格落地）**

```ts
// 1) import（hud.ts 顶部）
import { beginCookManualSession } from "../sim/cookManual";
import { cookManualFrame, tapCookMaterial } from "./classicCookManual";

// 2) mountHud 模板 #cook 内新增（放在 .opdish 之后）
//   <div id="cookManual" class="cookmanual" data-cookmanual>
//     <div class="cookmanual__hint" data-cookmanual-hint>四料手操</div>
//     ${COOK_MATERIAL_ORDER.map(id =>
//       `<button type="button" class="cookmanual__btn" data-cook-manual="${id}" aria-pressed="false" disabled>${cookMaterialLabel(id)}</button>`).join("")}
//     <div class="cookmanual__verdict" data-cookmanual-verdict></div>
//   </div>
//   （按钮文案/顺序也可直接从 view.steps 渲染；若要静态 HTML，就用 COOK_MANUAL_LABELS）

// 3) mountHud 内、render 定义之前声明（避免 TDZ：闭包读它之前已初始化）
let cookSession = beginCookManualSession();
let cookKey = "";

// 4) render(s) 末尾（或在 lastState 更新之后）：
const frame = cookManualFrame(cookSession, s);
cookSession = frame.session;
if (frame.view.key !== cookKey) {
  cookKey = frame.view.key;
  const v = frame.view;
  q("[data-cookmanual-hint]").textContent = v.hint;
  q("[data-cookmanual-verdict]").textContent = v.verdict;
  q("[data-cookmanual]").dataset.status = v.status;
  for (const st of v.steps) {
    const b = q(`[data-cook-manual="${st.id}"]`) as HTMLButtonElement;
    b.disabled = !v.canTap;
    b.setAttribute("aria-pressed", String(st.pressed));
    b.dataset.state = st.state;
  }
}

// 5) 点击监听（同一作用域）：
for (const id of COOK_MATERIAL_ORDER) {
  const b = q(`[data-cook-manual="${id}"]`) as HTMLButtonElement;
  b.addEventListener("click", () => {
    const s = lastState;
    if (!s) return;
    const r = tapCookMaterial(cookSession, s, id);
    cookSession = r.session;
    // 下一帧 render 会按新 key 重画；要即时反馈就立刻调一次 render(s)
  });
}
```

要点：**`lastState` 是当前 `GameState`，不是副本**；每次点击先过 `syncCookManual`，所以跨日、打烊、第一碗出碗都由真实状态驱动，没有"自己攒的计数器"。

## 判据（W0 接线后怎么算真入口）

1. **真状态驱动**：日循环里（PLAY 跑真实时钟）营业前/未出第一碗时四味按钮 `disabled`（不是隐藏的装饰）；第一碗真实出碗后同一天四味按钮启用。
2. **顺序与拒绝**：按 酸笋→豆豉→蒜米→辣椒酱 点完出现"四料下齐：到位（零错序）"；开局先点豆豉，按钮侧无推进（进度仍 0/4），提示变"顺序不对…该下酸笋"，错序计数 1，补完评"及格"；三次错序（或两次错序后补完）评"失败"；未知料（不存在的 data 值）不推进也不加错序。
3. **日循环边界**：同日第二碗出碗不重置、不重开第二锅；打烊后提示"已收锅"且按钮禁用；次日开门后回到"第一碗出碗才开锅"；半锅打烊 → "作废"、次日不串。
4. **零经济**：接线只调用 `syncCookManual` / `tapCookManual` / `cookManualView` / `tapCookMaterial`，**不读也不写 `cash/score/reputation/flow.servedToday`**；`settleCook` 不被调用（手操不产生任何经济结算——它现在是纯操作展示，不给钱、不加客、不减时、不碰碗）。接线后跑四种子探针应**逐位不变**（`npm run -s probe:standin`）。
5. **DOM 探针**：在真实 preview 页面上 `#cook [data-cook-manual]` 4 个按钮，且至少一个在 idle 时 `disabled`，第一碗出碗后 `disabled` 去掉、aria 状态随顺序变化——用 Playwright 在 `http://localhost:PORT/` 走真时钟，不要用假 click。

## 边界 / 明确未做

- **未改 `hud.ts`、未加 CSS**：接线与视觉（`game-ui-ux` 口径：焦点、44px 触屏、安全区、屏幕栈）归 W0。本机 skills 目录**没有** `game-ui-ux` / `create-game-assets`，不是假装加载，按 AGENTS 用现有工具完成并在此说明。
- **未改经济 / 数值 / 结算**：`settleCook` 存在但本层不调用；不改 `sim/customer`、`sim/stove`、`data/balance`；无新存档字段。
- **只活在内存**：`CookManualSession` 在 HUD 闭包内，刷新/重开页面丢；重开页面后若还在同一天营业期且已出过碗，会重新开一锅（等于当天可重做，不影响经济）。若要防重做或把评级写进存档/日结/成就，需要 sim/存档负责人给一个字段或出口——本批不动 schema。
- **评级没有产物**：`grade 2/1/0` 只显示在 `#cookManual` 的提示与 verdict 文案里，没有进入 `CookRecord` 之外任何地方（`records` 只在会话内）。若以后要接"评级→口碑/钱/客"，那是一次经济改动，需要单独批次 + 四种子必变 + 判据重写。
- **一停一锅的取舍**：一天只开一锅（第一碗出碗开锅，之后不重开）。如果试玩觉得"当天想再来一锅"或"第一碗前想先练手"，改的是 `syncCookManual` 第 3 条（重开条件 / `serveBank` 阈值 / 手动重置）——都是纯函数，补单测即可；本批不擅自给。
- **`serveCooldown>0` 视为已出碗**：`flow.servedToday` 缺失/为 0 的首帧兜底（真实 `GameState.flow` 始终有这两字段）。若 W0 的 sim 改动让 `serveCooldown` 在开门时为非 0（如冷却跨日），那会误开锅——需回看 `sim/customer` 的冷却语义。
- **旧灶台与手操并存**：`#cook` 里会同时有"炒料/煮粉/合煮/出餐"（自动碗工序展示）和四料手操（玩家操作），语义不同；建议 W0 给手操块一个清晰小标题（view.title = "今日四料手操"），避免玩家把"出餐"当第四味。
- **未 build / 未 commit / 未改账本与 ACCEPTANCE**（按本批约束）；`runs/W0-mb108/` 里其它文件（W1/W2/W3 的）未触碰。

## 验证（本批实跑）

| 命令（在 `game/`） | 结果 |
| --- | --- |
| `npx tsc --noEmit` | exit 0 |
| `npx vitest run tools/mb108-p1431.test.ts tools/mb104-cook.test.ts --no-file-parallelism` | 2 files / 14 tests passed（新 8 + 旧 6），exit 0，507ms |

新测试 8 例覆盖：未出碗不开锅（含 `serveBank` 不算、`servedToday`/`serveCooldown` 两种出碗信号、`not-open` 区分）；四步顺序正确 → grade 2 记录；错误步拒绝 + 补完 grade 1；未知料无罚 + 两次错序 → grade 0 记录；一天一锅 + 打烊保留记录 + 同日不重开 + 跨日重置；半锅作废 + 同日不补发 + 跨日清零；冻结 `GameState`/会话 JSON 逐字不变且无 `cook` 字段；`cookManualFrame` 的 key 随 prep/open/步数/错序变化（防 HUD 缓存不重画）。
