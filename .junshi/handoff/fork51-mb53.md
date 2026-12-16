# MB53′ 任务书 · P1204 弹窗期间 toast 计时（藏起来不算时间）

> 来源：`docs/ACCEPTANCE.md` 五·九十六·四（P1204）· `docs/批MB52-外测前界面五条-2026-12-16.md`
> 老板指令（2026-12-16 20:10）：「/jujing-agent-workflow /jujing-design /jujing-design /jujing-product /jujing-test 使用聚鲸AI工作流， P1204推进，完成后做好测试和验收」
> 本批由**副窗1（fork51）**执行；主窗负责收口验收、合并、全门、部署与记账。

---

## 〇、工作树与分支（开工先核）

- 工作树：`D:\项目\REA\REA\重构\老友粉店\.agents\worktrees\fork51`
- 分支：`batch/mb53-toast-pause`，从 `main` 最新（含本任务书提交）开
  ```powershell
  cd D:\项目\REA\REA\重构\老友粉店\.agents\worktrees\fork51
  git status -sb          # 应干净；不干净先停在原地回报
  git checkout -B batch/mb53-toast-pause main
  ```
- 端口：dev **4249**、preview **4250**（`--strictPort`；preview 只听 IPv6，URL 写 `http://localhost:4250/`）。
- 交付：代码 + `game/tools/mb53.test.ts` + `tools/gate/mb53_probe.py` + `docs/批MB53-弹窗期间toast计时-2026-12-16.md` + 截图 `game/data/evidence/mb53-2026-12-16/`；**不要 commit 到 `main`**，本树 commit 后回报哈希由主窗合并。
- 新缺口号：本批从 **P1208** 起（P1202–P1207 已被 MB52′ 占用）。

---

## 一、唯一一件事：P1204 —— 弹窗开着时 toast 被藏起来，但 2.8s 定时照走

### 现状（主窗已核）

- `game/src/ui/hud.ts:633-641`：
  ```ts
  const showToast = (text: string, kind: "info" | "like" = "info"): void => {
    if (!text) return;
    const node = document.createElement("div");
    node.className = kind === "like" ? "toast like" : "toast";
    node.textContent = text;
    toastWrap.appendChild(node);
    while (toastWrap.children.length > 3) toastWrap.firstElementChild?.remove();
    window.setTimeout(() => node.remove(), 2800);
  };
  ```
- 藏 toast 的 CSS（MB52′ 加的，**别动**，mb52 单测与探针钉了字面）：
  - `game/src/ui/hud.css:2973` `.dayreport:not([hidden]) ~ #toasts{display:none}`
  - `game/src/ui/hud.css:2983` `html:has(.modal:not([hidden])) #toasts{display:none}`
- 结果：**任何弹窗（面板页签 / 设置 / 月报 / 打烊单）开着时**，toast 节点被推进 `#toasts` 但整块 `display:none`；`setTimeout(2800)` 照走，2.8s 后节点已经被删 → 玩家关掉弹窗**永远看不到这条话**。
- 全仓只有这一处 `2800`；`game/` 无 jsdom（单测是 Node 环境，只能写纯函数 + 源码字符串断言）。

### 改法（推荐方向，细节由你定，但要满足下面的判据）

- **只有「看得见」的时间才计时**：每条 toast 记剩余 `left = 2800ms`；用一个共享计时源（`requestAnimationFrame` 或 ~100ms 的 `setInterval`，**只在有 toast 时跑**）按经过时间递减；**仅当 `#toasts` 真的可见**（`getComputedStyle(toastWrap).display !== "none"` 且 `toastWrap.getClientRects().length > 0`，或 `toastWrap.checkVisibility?.() !== false`）才递减；`left <= 0` 才 `remove()`。
- 把「剩余时间怎么变」抽成**纯函数**（例如 `game/src/ui/toast-clock.ts`，或从 `hud.ts` 导出），`game/tools/mb53.test.ts` 在 Node 里测：不可见不减 / 可见减 / 减到 0 返回结束 / 不小于 0；再加源码断言（`hud.ts` 里 **不再** 有 `window.setTimeout(() => node.remove(), 2800)`，且计时依赖可见性判断）。
- 保留「最多 3 条，超出顶掉最旧」的现规则（`while (toastWrap.children.length > 3) ...`）。
- 可选（不硬性要求）：`document.hidden` 也暂停。
- 隐藏规则不动：`hud.css` 两条 `display:none` 一字不改；`.toast` 的 `toastout` 动画（2.35s 后淡出）也不动 —— 计时以 JS 的剩余时间为准。
- 不要给 `window.__laoyou` 新增出口（`debug_exit_gate.py` 白名单只允许 `__laoyou` / `__gameState` / `__autoplay` / `__probeReady`）。

### 判据（进 `tools/gate/mb53_probe.py`）

探针用真界面 Playwright（preview 4250），参考 `mb52_probe.py` 的 `new_page / boot / enter_game / open_tab / close_modal`。触发**真实** `showToast` 的入口：

- 弹窗开着时：开店铺页签（`open_tab(pg, "shop")`，`.pane[data-pane="shop"]` 的 modal）→ 点 `[data-act="mealdeal"]` → `main.ts:835-838` 会 `hud.showToast(state.sides.mealDeal ? "套餐开了：饮料少收 ¥1，客人觉得划算" : "套餐关了", "info")`（**必然触发**，不挑状态）。
- 无弹窗时：`[data-guide-skip]`「不用教了」→ `guide.ts:749-750` finish → `main.ts:420-422` `hud.showToast("引导完成，接下来看你自己", "info")`（**只在新档第一次**；探针要每个场景新开页）。或者别的无弹窗按钮随你挑。

必须有的用例（名字可调，判据不可少）：

1. `x_modal_toast_survives`（弹窗内触发 → 关弹窗后还看得到）：
   - 开店铺页签 → 点 `[data-act="mealdeal"]` → 确认 `#toasts` 里有 `.toast` 且隐藏（`display:none`）；
   - **等 3.8s（> 2.8s）** → 关弹窗（`close_modal(pg)`）→ 断言 `.toast` 还在、`checkVisibility()` 为真、文本含「套餐」；
   - 再等 ~1.5s 仍在；再等（关弹窗后累计 ≥3.6s）断言已消失。
2. `x_premodal_toast_paused`（先出 toast、再开弹窗 → 弹窗期间暂停）：
   - 新页 → 关引导（`[data-guide-skip]`）出 toast → 等 0.5s → 开任一页签（如 `ledger`）→ 等 3.8s → 关弹窗 → 断言 toast 仍在且可见；再等 ~3.5s 消失。
3. `x_visible_default_still_2s8`（常态不退）：无弹窗一条 toast → ~1.2s 仍在，~3.6s 已消失（旧行为）。
4. `x_cap_three`：连续触发 4 条 → `.toast` 数量 ≤ 3、最旧那条没了（保留现规则）。
5. `--mutate` 消融（自证判别力）：
   - 把计时改回 `window.setTimeout(() => node.remove(), 2800)`（或不看可见性）→ 用例 1 必红；还原后绿。
   - 消融差异写进回报（红样原文）。
6. 顺带确认 mb52 的 b_* 仍绿（`mb52_probe.py` 18/18）；**隐藏规则字面不变**。

### 单测（`game/tools/mb53.test.ts`，Node 环境）

- 纯函数用例：`left` 在隐藏时不减 / 可见时减 / 到 0 结束 / 不为负；连续多段可见+隐藏的时间线。
- 源码断言：`hud.ts` 里不再有 `setTimeout(() => node.remove(), 2800)`（或有等价的反向断言）；显示「可见性」判断存在（如 `getComputedStyle` 或 `checkVisibility` / `getClientRects`）。

---

## 二、不许碰

- `game/src/sim/**`（四种子必须逐位不变：营收 69 889 / 81 324 / 85 613 / 83 044；现金 128 937 / 119 205 / 161 907 / 110 839；**不要跑替身** `npm run -s probe:standin`）。
- `SAVE_VERSION`、存档结构、`MonthRecord`。
- `vite.config.ts`、`server/`、部署脚本。
- 别的树（fork52/53/54/55）、`docs/ACCEPTANCE.md`、`.junshi/ledger.md`（主窗写）。
- `hud.css` 里 MB52′ 的两条 `#toasts{display:none}` 规则（不动）。

---

## 三、交付前自检（缺一条不算完）

```powershell
cd game
npx tsc --noEmit                              # 0
npx vitest run --no-file-parallelism          # 全绿（上批 2130 例；用例数只增不减）
cd ..
python -X utf8 tools/gate/mb53_probe.py --url http://localhost:4250/   # 全 PASS
python -X utf8 tools/gate/mb52_probe.py --url http://localhost:4250/   # 18/18 不退
python -X utf8 tools/gate/framediff_probe.py --url http://localhost:4250/   # 30/30（本批不改画面；若红了先回报再定）
```

- 回报五段式：这批做了什么 / 一句话是什么 / 数字怎么动的 / 探针多少 / 还剩什么 + 下一步建议；带 commit 哈希、消融红样、新缺口 P1208 起编号。
- 若顺手发现别的缺口，写进回报并编号（P1208 起），不要自己开新功能。
