# fork31 任务书 · 批 MB10′（-2 窗）：打烊单底栏一行放得下 + 提示句不再每天念

> 你（-2 窗）负责 **P670 + P671**。主窗（我）负责 **P787 + P788**（`#phone-dock` 尺寸改吃 `--tap-floor` + 全站可点元素普查）+ iOS WebKit 冒烟。
> 读这份之前先读仓库根 `AGENTS.md`、`docs/ACCEPTANCE.md` 的「当期数字」与「§五 还剩什么」、`.junshi/ledger.md` 末三行（行 204）。

## 0. 开工现场

- 工作目录：`D:\项目\REA\REA\重构\老友粉店\.agents\worktrees\fork31`（worktree，分支 `batch/tap-survey`，起点 `175016b`）。
- 两个 junction 已建好（`node_modules` 与 `game\node_modules`），`npx vitest` / `npx vite` 都能跑。
- **不要 push**，**不要动 main 检出**。做完把 commit 留在分支上，通知主窗。

## 1. 两条缺口原文（`docs/ACCEPTANCE.md`，逐字）

- **P670**（第 253 行）：**最窄档按钮独占一行、左下留白**：375×667 上第一行只放得下「现金 + 门路」，
  `明天继续` 换到第二行右对齐，左边空出一片。**判据**：三件同处一行且各 1 行；
  现在不做：要缩按钮 `padding` 或 `letter-spacing`，得重新量触屏目标。
- **P671**（第 254 行）：**提示句每屏都念一遍**：`.dhint` 恒显示，玩家读三遍就不读了，还占掉一整行高度。
  **判据**：同一句连续 N 天最多出现一次，或「首次显示 + 可关」；现在不做：属信息降噪，与其它 HUD 噪音一起排。

## 2. 代码锚点（HEAD `175016b` 实测，别凭记忆写补丁）

- 模板：`game/src/ui/hud.ts:327-331`
  ```html
  <div class="dayfoot">
    <span class="dcash">…</span>
  ```
  现行结构（按行读一遍再改）：`.dayfoot` 里依次是 `.dcash`、`.dslots`、`.dhint`、`.daybtn[data-day-next]`。
  `hud.ts` 的 `renderDay()` 在 **:1040-1130** 一带动数字（`dayCash.textContent`、`investSlotsFoot.textContent`）。
- 样式：`game/src/ui/hud.css`
  - `.dayfoot` **:1931-1943**（`flex`、`flex-wrap: wrap`、`gap: 4px 10px`、`padding: 6px 14px 0`、`background: var(--paper)`、`border-top: 1px solid var(--sand)`）
  - `.dayfoot .dhint` **:1945-1950**（`flex: 1 1 100%`、`order: 3`、`margin-top: 2px`）
  - `.dcash` **:1951-1956**（`flex: 0 0 auto`、`white-space: nowrap`、`var(--t-0)`）
  - `.dslots` **:1961-1972**（`margin-left: 10px`、`:empty{display:none}`）
  - `.daybtn` **:1974-1992**（**`min-height: max(44px, var(--tap-min))` 是 P672 的地板，不许删**；`padding: 8px 16px`、`letter-spacing: 2px`、`margin-left: auto`）
  - `.dhint` 基样式 **:131**（小字、颜色）
- 打烊单整体高度约束：`.daybox` **:1783** 起（`max-height: calc(100% - 16px)`、flex 列），`.daybody` 中段可滚（批 MB4′ 的 M01），`.dayfoot` 是 `flex: 0 0 auto` 钉底。

## 3. P670 怎么算做完（判据要能在探针里数出来）

要求三件（`.dcash` / `.dslots` / `.daybtn`）在 **375×667 与 320×640 两档**同处一行、每件文字只有一行：

1. 三件 `getBoundingClientRect()` 的 `top` 两两相差 ≤ 2 屏幕像素（同一行）；
2. 每件 `scrollHeight ≤ clientHeight + 1`（各 1 行，没有字内换行）；
3. `.daybtn` 的命中高度 **仍 ≥ 44 屏幕像素**（P672 不许回退）；
4. `.daybtn` 的宽度 ≥ 96 屏幕像素（「明天继续 ›」六个字 + 箭头要读得出来）；
5. 左右两边不留「一大片空白」：`.daybtn` 的 `right` 到 `.dayfoot` 右内边 ≤ 2 px，`.dcash` 的 `left` 到左内边 ≤ 2 px；
6. 393×852 与桌面 1440×900 **不许变差**（那两档本来是一行，改完仍一行、按钮仍 ≥44）。

可用手段（按顺序试，别一次全上）：缩 `.daybtn` 的 `padding`（`8px 16px` → `6px 10px`）、
`letter-spacing`（`2px` → `1px`）、`.dslots` 的 `margin-left`（`10px` → `6px`）、`.dayfoot` 的 `gap`（`10px` → `6px`）。
**不许**把字号降到 `--t-0` 以下、不许用 `transform: scale()` 压、不许把 `.dhint` 塞进按钮里。

## 4. P671 怎么算做完（信息降噪，不许动存档）

写清一条无状态规则，让「同一句不每天念」：**只有当天这句话真的成立时才显示**。

- 提示句原文：`现金变化含熟客回礼与事件，不总等于营业额减料钱`（`hud.ts:330`）。
- 它成立的条件（数据都在 `state.dayReport` 里，读 `game/src/sim/state.ts` 的 `recordDay` 确认字段名）：
  当天**单内现金 与 「营业额 − 料钱」 不相等**（零售 / 袋装线 / 成就奖金 / 月底结算都会造成差），
  或当天确实有零售/袋装线出货（`retailSold > 0` 之类）。
- 建议规则（可换更好的，但判据要等价）：
  1. 当天不成立 ⇒ **整句不渲染**（`.dhint` 留在 DOM 里也行，`hidden` 或 `:empty` 都行，探针只认可见）；
  2. 当天成立 ⇒ 显示，**且连续 10 个游戏日里最多出现 2 次**（用「今天成立 且 上一次显示不是昨天」这种无状态条件实现，
     或干脆「只有第 1、2 天 + gap 首次变化那天显示」，总之不许新增存档字段 —— 加字段要连 `saveVersion` 与迁移测试，本批不做）。
- **判据（探针真跑 10 个游戏日）**：可见的 `.dhint` 出现天数 ≤ 2；每次出现那天 `dayReport.cash ≠ Math.round(dayReport.revenue - dayReport.cost)`（或等价的「确实有差」条件）；其余 8 天 `.dhint` 不可见（`offsetParent === null` 或 `display:none` 或空文本）。判据成立时**不许**出现「提示句在按钮上方多占一行」的副作用（`.dayfoot` 高度比改前小 ≥ 一行）。

## 5. 文件所有权（硬边界，交叉就会冲突）

**只能改这些**：
- `game/src/ui/hud.css` —— **只许** `.dayfoot` / `.dayfoot .dhint` / `.dcash` / `.dslots` / `.daybtn` 这五段（:1931-1997）以及 `:131` 的 `.dhint` 基样式。
  其它任何选择器都不许碰（主窗这一批要改 `hud.css` 里别的段来做 P788，会把你的改动冲掉）。
- `game/src/ui/hud.ts` —— **只许** `renderDay()` 里 `.dayfoot` 那几行与 `:327-331` 的模板。
  主窗这一批**不碰** `hud.ts`。
- 新建：`game/tools/mb10b.test.ts`、`tools/gate/mb10b_probe.py`、`docs/打烊单收尾MB10′-2026-12-07.md`、
  `game/data/evidence/mb10b-2026-12-07/`。
- `.junshi/handoff/fork31-DELIVER.md`（你的交付块，见 §9）。

**禁碰**：`game/src/ui/hud.responsive.css`、`game/src/ui/phoneDock.ts`、`game/src/sim/**`、`game/src/data/**`、
`tools/gate/mb9*.py`、`tools/gate/mb10_probe.py`、`docs/ACCEPTANCE.md`、`.junshi/ledger.md`、`deploy/**`、`game/public/sw.js`。

## 6. 硬约束

1. **四种子必须逐位不变**：`npm run -s probe:standin`（36 月 × 4 种子）。
   基线：营收 144,863 / 139,036 / 150,944 / 102,917；现金 373,585 / 553,492 / 545,995 / 438,065。
   本批只动展示层 ⇒ **一位都不许变**。变了说明偷偷动了经济，回头查你改的地方。
2. 字号地板：任何字号不许低于 `--t-0`；**不许 `transform: scale()` 压文字**。
3. 命中的按钮不许因为缩 padding 掉到 44 屏幕像素以下（P672 的地板 `min-height: max(44px, var(--tap-min))` 保留）。
4. 不许用 `position: fixed`；不许新增依赖。
5. 禁跑：`npm run -s build`、`probe:standin`（**四种子只许我跑**，你跑会和我撞 CPU）、`deploy`、`eye_gate`、`ai_gate`、`playthrough`、帧差 `--save-baseline`。
6. preview 用 **4247**：`cd game; npx vite preview --port 4247 --strictPort`（**只听 IPv6**，URL 写 `http://localhost:4247/`）。
7. **不要 push**。
8. Python 一律落 `game/.tmp_*.py` 再 `python -X utf8` 跑（PowerShell 里 `python -c "…中文…"` 必坏，AGENTS.md 第六节）。

## 7. 必跑命令

```powershell
cd D:\项目\REA\REA\重构\老友粉店\.agents\worktrees\fork31\game
npx tsc --noEmit
npx vitest run tools/ 2>&1 | Select-Object -Last 20        # 你新建的结构测试
npx vitest run src/ui 2>&1 | Select-Object -Last 20        # 别把 UI 现有用例跑红
npx vite preview --port 4247 --strictPort                   # 另一个窗口常驻
python -X utf8 ../tools/gate/mb10b_probe.py --url http://localhost:4247/
```

## 8. `mb10b_probe` 判据表（12–16 条，全 true 才算过）

A 源码（3–4 条）：`.daybtn` 地板 `max(44px, var(--tap-min))` 还在 · `.dhint` 的可见条件写成表达式而不是恒显示 ·
`.dayfoot` 的 `flex-wrap` 还在（防回归）· 你新加的类/属性名在 `hud.ts` 与 `hud.css` 两边都出现。
B 行为（2 条）：真跑 `vitest tools/mb10b.test.ts`（≥4 passed）· 真跑 `npx vitest run src/ui`（≥90 passed）。
C 运行时（4–6 条）：375×667 与 320×640 两档三件同行（`top` 差 ≤2）· 各 1 行 · `.daybtn` 命中 ≥44 屏幕像素
（`min-height` 实测 + `elementFromPoint` 中心命中）· 按钮宽 ≥96 · `.dayfoot` 总高 ≤ 改前（不许因为改法反而更高）。
D 降噪（2 条）：10 个游戏日的跑动里 `.dhint` 可见天数 ≤2 · 可见那天 `dayReport.cash ≠ revenue − cost`（或等价条件成立）。
E 判别力（2 条）：把 `.daybtn` 的 `padding` 注回 `8px 16px` **且** `letter-spacing: 2px` ⇒ 375 档必须翻红（三件不再同行）·
把 `.dhint` 注成 `display:flex !important` 恒显示 ⇒ 降噪判据必须翻红。**注入必须真的改动读数**（P757 的纪律：
注入前后没有可见差 ⇒ 报「注入的不是那个病」，不许静默绿）。
F 数字（1 条）：`econ_untouched` —— `queueMax 12 / patienceScale 1.5 / MARKET_CHANCE 0.34 / MARKET_CAP 0.35`。
G 干净（1 条）：`no_pageerror`（`/laoyou-api/` 404 按 `m.location` 的 url 白名单放过）。

**构建产物上不许静默绿**（P783）：源码注入注不进 bundle 时，改成对 DOM 注入自检，并在 `probe.json` 里写明是哪种模式。

## 9. 交付九格（写进 `.junshi/handoff/fork31-DELIVER.md`）

1. 改了什么（逐文件、逐选择器，含行号）2. 判据表（12–16 条逐条读数）3. 375/320/393/1440 四档量尺原始数字
4. 10 个游戏日的 `.dhint` 出现记录 5. `tsc` / 两个 vitest 的计数 6. `mb10b_probe` N/12
7. 两条判别力注入前后的数 8. 新缺口（**从 P796 起**，每条写判据 + 为什么现在不做）9. 你最担心被下一次合并冲回去的一处 + 守它的那个测试

## 10. 七条坑（这个仓库踩过多次）

1. `edit` 工具给 CRLF 文件写回时会变 LF ⇒ 之后按 `\r\n` 拼的锚点全 miss；用 python 补丁脚本先 `replace("\n","\r\n")`。
2. 注释里出现 `.dhint` / `display:none` 这类字样会让「源码判据」误判 ⇒ 判据前先 `strip_comments`（`/* */` 与 `//` 两种都要剥）。
3. `python -X utf8 -c "…中文/引号…"` 在 PowerShell 里会被吞 ⇒ 一律落 `.py`。
4. `Set-Content -Encoding utf8` 会加 BOM ⇒ TS 直接炸；要改文件用 `edit`/`write`。
5. 面板缓存键漏字段（踩过 13 次）：加了状态字段就同步 `renderX` 的 key。
6. `playthrough` 与替身不许同跑（你会撞我的替身）；你只跑 `src/ui` 与 `tools/` 的 vitest。
7. `npx vite preview` 只听 IPv6；URL 写 `localhost`，别写 `127.0.0.1`。

## 11. 为什么这两条值得一批

它们同属一块 DOM（打烊单底栏）：P670 要「三件挤进一行」，P671 要「那句话别再天天念」——
两件事互相帮忙：提示句占掉的那一整行腾出来，三件更容易同排；三件同排之后按钮变宽，读得更清。
反过来做会互相打脸（只缩按钮 → 那句话还是每天多占一行；只删句子 → 按钮仍独占第二行）。
