# MB52′ 任务书 · 外测前五条界面事（AI 模拟玩家实测 黄-1 ~ 黄-5）

> 来源：`docs/AI玩家实测-2026-12-16.md`（主窗亲跑，30 天桌面 + 3 天手机，红 0 / 黄 5 / 绿 12）。
> 老板指令（2026-12-16 15:29）：「外测前，先修 4 条界面事先推进解决，完成后做好测试和验收。」
> 本批由**副窗1（fork51）**执行；主窗负责收口验收、合并、全门、部署与记账。

---

## 〇、工作树与分支（开工先核）

- 工作树：`D:\项目\REA\REA\重构\老友粉店\.agents\worktrees\fork51`
- 分支：`batch/mb52-ui-fix`，从 `main` 最新（含本任务书提交）开
  ```powershell
  cd D:\项目\REA\REA\重构\老友粉店\.agents\worktrees\fork51
  git status -sb          # 应干净；不干净先停在原地回报
  git checkout -B batch/mb52-ui-fix main
  ```
- 端口：dev **4249**、preview **4250**（`--strictPort`；preview 只听 IPv6，URL 写 `http://localhost:4250/`）。
- 交付：代码 + `game/tools/mb52.test.ts` + `tools/gate/mb52_probe.py` + `docs/批MB52-外测前界面五条-2026-12-16.md` + 截图 `game/data/evidence/mb52-2026-12-16/`；**不要 commit 到 `main`**，本树 commit 后回报哈希由主窗合并。
- 新缺口号：本批定号 P1197–P1201（对应黄-1~黄-5），**新缺口从 P1202 起**。

---

## 一、五件事（判据要逐条落地）

### P1197（黄-1）顶栏日期被上下裁 —— 1440×900 长店名 / 常客·喜好数字变长

**实测现状**（1440×900，`#topbar` 高 61、`scrollWidth==clientWidth` 默认；`.date` 是自然折行的一整行文本）：
- 短名 → 2 行 `h=50 y=4` 不裁；长名「五里亭老友粉店」无数字 → 2 行不裁；
- 长名 + 喜好 72/72 或 常客 15，或长名+全部数字 → **3 行 `h=71 y=-7` 裁**；极端（¥1,234,567 / 9.9 / 999 / 999/999 / 员工 12）→ **4 行 `h=96 y=-19` 裁**。
- **根因**：`game/src/ui/hud.ts:310` 日期是一整行文本 `<div class="date">第 <b data-year>1</b> 年 · <b data-month>1</b> 月 · <b data-day>1</b> 日<span class="clock" data-clock>06:00</span></div>`；`ui/hud.css` 里 `.date` 没 `white-space:nowrap`、没 `flex:0 0 auto`，flex 把日期压出 3–4 行，顶栏是定高 61。

**已实测的推荐改法（主窗量过）**：把日期显式拆两段，不靠自然换行
- `hud.ts`：`<div class="date"><span class="d1">第 <b data-year>1</b> 年 · <b data-month>1</b> 月</span><span class="d2"><b data-day>1</b> 日<span class="clock" data-clock>06:00</span></span></div>`（所有 `data-year/month/day/clock` 属性不动，更新逻辑不动）。
- `ui/hud.css`（或 hud.responsive.css）新增**只在 normal 高度**生效的规则：`@media (min-height: 501px) { html[data-stage="landscape"] #topbar .date { display:flex; flex-direction:column; white-space:nowrap; flex:0 0 auto; min-width:0; line-height:1.06 } }` —— 实测 1440×900：dateW=170、h=50、**默认 / 长名+喜好 / 长名+常客 / 长名+all 全部 2 行不裁**；只有极端 long+max 会 sw=1062 溢 38 px（用下面的 `data-tight` 兜底）。

**禁区（踩了会红别人家的探针）**：
- `@media (max-height:500px)` 块里 `.date{font-size:0}` + `b::after{content:"年"}` 的 compact 方案必须**继续 1 行**（实测 576×432 现 `h=14 lines=1`）；新 flex 列规则**不能**在 ≤500 高度生效。
- 竖屏 375×667：`html[data-stage="portrait"] #topbar .date` 现为 1 行（`fb_probe` 钉 `PORTRAIT_375 = {h:162.8, pillW:224.0, dateW:318.9}`）→ 用 `html[data-stage="landscape"]` 或 media 把新规则限住，竖屏别变。

**兜底**：`hud.ts:240` `topbarNeedsTight(scrollWidth, clientWidth, pillOverflow=0)`、`hud.ts:731-740` `measureTopbar()` 会按需打 `#topbar[data-tight]`（`hud.ts:269` `TOPBAR_TIGHT_GIVES_UP`，`:722-728` 首次 `showToast`）。但 `#topbar[data-tight]` 现有 CSS 全在 `@media (max-height:500px)` 里 → 正常高度打了也无效。可**在正常高度**也补一条（如 `@media (min-height:501px){ #topbar[data-tight] .stat[data-regs-stat]{display:none} }`），让极端数字靠它把 date 让回两行。

**判据（进 `mb52_probe` 的 a_*）**：1440×900 与 1280×800 下，`南铁粉铺`、`五里亭老友粉店`、`五里亭老友粉店+喜好72/72`、`五里亭老友粉店+常客15`、`五里亭老友粉店+all` 五例 `date` rect 在 `#topbar` 内（`clipped=false`）且 `lines ≤ 2`；576×432 仍 `lines==1` 不裁；375×667 仍 1 行不裁。

### P1198（黄-2）toast 盖住弹窗正文（月报 / 任意 modal）

- 现状：`ui/hud.css:1778` `#toasts{z-index:80}`，`.modal` 是 `z-index:50`（`hud.css:850`）。只有 `.dayreport:not([hidden]) ~ #toasts{display:none}`（`hud.css:2911` / `:2922`）这一条例外。月报打开时三条 toast 压在正文「街上听来的」五行上（`ai-play-2026-12-16/long30-ledger-end.png`）。
- 改法：再补一条规则（按 `hud.ts` 里 `#toasts` 与 `.modal` 的兄弟顺序挑能命中的写法）：
  `html:has(.modal:not([hidden])) #toasts{display:none}` 或 `.modal:not([hidden]) ~ #toasts{display:none}`。
  不要反过来把 toast 塞到弹窗下面 —— 「上传成功/失败」「存档已损坏」这类必须让玩家看见。
- 判据（`b_*`）：开任意面板（月报 / 设置 / 图鉴）时 `#toasts` 的 `checkVisibility()` 为 false（或 computed display none）；关掉面板后新 toast 能出来；`mb49_probe`（上传成功文案）`mb39` `mb46` 仍绿。

### P1199（黄-3A，只改文案）月报「利润」不含料钱 —— 屏上必须说清

- 事实（已核）：`sim/ledger.ts:85` `profit = Math.round(revenue - wages - rent - branchCost - upkeep) + giftYuan`；料钱 `cost` 只在 `sim/customer.ts:737-739` 从 `state.cash` 扣、**不进任何月度字段**；`MonthRecord`（`sim/state.ts:347-381`）没有料钱字段。所以屏上「利润 ¥21 363」不是到手钱（同月料钱约 ¥1.48 万没减）。
- **本批只做 A（文案），不动 `sim/`**：
  - `ui/panels/ledger.ts:339`（算式行）与 `:428`（月报行）：「利润」改成有定语的说法 —— 推荐「**结余**（未扣料钱）」/「算式：营收 − 房租 − 工资 − 分店 − 维护 + 回礼 = 结余（未扣料钱）」；算式行加一句「**料钱按碗从现金里扣，不在这一行**」。
  - 也可以在月报上把「利润」行名改成「**结余 · 未扣料钱**」，保留 MB40′ 的「逐位相符」。
  - **不许**改 `sim/ledger.ts` 的 profit 算法、不许加 `MonthRecord` 字段、不许动 `SAVE_VERSION`。
- B 段（把料钱记进 `MonthRecord`、profit 改成 `营收 − 料钱 − ...`）**不做** —— 会动四种子（营收 69 889 / 81 324 / 85 613 / 83 044、现金 128 937 / 119 205 / 161 907 / 110 839 是新基线），记入文档「本批不做 · 待外测后数值批」。缺口号沿用 P1199。
- 判据（`d_*`）：月报屏**不再出现无限定语的「利润」**（凡出现「利润」二字必须紧跟口径词，正则可判）；算式行仍逐位可复算。
- **会被顺带打红的旧断言**（要一起改、在报告里逐条写）：`tools/gate/mb40_probe.py`（`c_calc_line` / `g_calc_line` 等文案）、`mb42_probe.py`、`mb45_probe.py`、`mb38_probe.py`、以及 `game/src/ui/panels/ledger.ts` 相关单测（`ledger-recon.test.ts` 等）。文案变则断言跟着变 —— 允许改断言，**只改字面、不改结构判据**。

### P1200（黄-4）打烊单写着「卡在座位」，却没有去店铺的入口

- 现状：`ui/hud.ts:440-466` 打烊单（`.dayreport`）只有 `[data-day-next]`「收工 ›」一颗按钮；`hud.ts:589` 是 `[data-day-next]` 的委托处理。第 30 天正文：「出餐能力今天顶到 65 碗（卡在座位），多来的 119 位站在门口没进来。」AI 玩家 30 天一次没去店铺、没买过凳子。
- 改法：在 `[data-day-next]` 旁（左）加一颗 `[data-day-goto-shop]`「去店铺 ↳」；点它 = 关打烊单 + 打开店铺页签（走已有 `[data-tab="shop"]` / `onTab` 那条路径，不新开状态、不动 `state`）。
- 判据（`c_*`）：点 `[data-day-goto-shop]` 后店铺面板可见（`.pane[data-pane='shop']` 未 hidden / 标题「店铺」）、打烊单隐藏；`mb27b_probe` 19/19 仍绿（12 行仍在视口内、`.modalbody` 不炸）；若有「打烊单只有一颗按钮」的旧断言同步更新。

### P1201（黄-5）月报「合计 ¥48 523」与「利润/结余 ¥21 363」同屏无定语

- 改法：`ui/panels/ledger.ts:400` 合计行加注 —— 「**含账外收入，不是利润**」或把「合计」改「**总进账**（含账外收入，不是到手钱）」。
- 判据（`e_*`）：屏上合计行文本含该注；`mb42_probe` / `mb45_probe` 里对合计行的字面断言同步。
- **注意**：与 P1199 是同一屏两行，一起改一次过。

---

## 二、探针与单测

- `game/tools/mb52.test.ts`：纯函数/字符串层面能测的都测（如：顶栏日期两段模板的 `data-*` 保留、月报文案含定语、合计行括注、`ledger` 里不许出现无定语的「利润」）。
- `tools/gate/mb52_probe.py`（Playwright Chromium，preview 4250，**真界面**）至少 4 组：
  - `a_topbar_*`：1440×900（五例）+ 1280×800 + 576×432 + 375×667 的行数/裁切读数；要有「长名+喜好」与「长名+all」两例。
  - `b_toast_hidden_under_modal`：开月报时 toast 不可见、关掉后可见；再开设置/图鉴也成立。
  - `c_dayreport_goto_shop`：点 `[data-day-goto-shop]` → 店铺面板可见。
  - `d_ledger_words`：月报正文含口径词、无无限定语的「利润」、合计行含括注。
  - `--mutate`：至少能对「撤掉新 CSS / 撤掉新文案」做消融（红→还原绿），自证判别力。
  - 探针要接 `probe_watchdog.arm("mb52")`；跑完把截图落 `game/data/evidence/mb52-2026-12-16/`。
- 探针跑之前要先 `page.evaluate("window.dispatchEvent(new PointerEvent('pointerdown', { bubbles: true }))")`（MB50 后首次交互才拉 Phaser；dev 下要轮询重发 —— 参考 `mb38_probe.py` / `mb42_probe.py` 的 `boot()`）。
- 改文案会打红的旧探针（要跑并同步改字面）：`mb40_probe` `mb42_probe` `mb45_probe` `mb38_probe` `mb27b_probe` `mb46_probe` `mb49_probe` `mb39_probe` `p1075_probe` `mb35b_probe`。

## 三、帧差基准

- 顶栏/弹窗不在帧差截取里（`framediff_probe.py` 只截 `.pane[data-pane='shop']`、`[data-signature]`、`.pane[data-pane='ledger']`）。
- 但 **`ledger` 屏文案改了** ⇒ `framediff_probe` 的 `ledger` 状态会红。请跑一次 `python -X utf8 tools/gate/framediff_probe.py --url http://localhost:4250/` 看红在哪几张；然后 `--save-baseline` 重存**受影响的状态**（若 30 张里只有 ledger 相关变，别的别动），把重存后的基准文件一并 commit，并在回报里写「画面变了：ledger 文案改」。

## 四、不许碰

- `game/src/sim/**`（四种子必须逐位不变：营收 69 889 / 81 324 / 85 613 / 83 044，现金 128 937 / 119 205 / 161 907 / 110 839；**不要跑替身**）。
- `SAVE_VERSION`、存档结构、`MonthRecord` 字段。
- `vite.config.ts`、服务器 `server/`、部署脚本。
- 别的树（fork52/53/54/55）、`docs/ACCEPTANCE.md`、`.junshi/ledger.md`（主窗写）。

## 五、交付前自检（缺一条不算完）

```powershell
cd game
npx tsc --noEmit                              # 0
npx vitest run --no-file-parallelism          # 全绿（用例数只增不减；上批 2112）
cd ..
python -X utf8 tools/gate/mb52_probe.py --url http://localhost:4250/    # 全 PASS
# 受影响的旧探针逐支复跑（preview 4250）：
# mb40 mb42 mb45 mb38 mb27b mb46 mb49 mb39 p1075 mb35b
python -X utf8 tools/gate/framediff_probe.py --url http://localhost:4250/
```

- 回报五段式：这批做了什么 / 一句话是什么 / 数字怎么动的 / 探针多少 / 还剩什么 + 下一步建议；带上 commit 哈希、新缺口 P1202 起编号、被改的旧断言逐条列出。
