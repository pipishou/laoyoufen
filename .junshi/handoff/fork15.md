# fork15 任务书 · 批 FB′ · 横屏顶栏的四个遗留（P633 / P631 / P635 / P637）

> 你是这一批的第二个窗口。主窗在做 **FA′ = P632（行情日 2 座掉三成）+ P615 剩下的日子随机**，动的是 `game/src/sim/**` 与数值。
> 你动的是**顶栏那一簇界面**，两边文件不重叠，可以并行。

---

## 0. 开工三读（顺序不能换）
1. `AGENTS.md`（仓库规矩；**界面改动必须加载 `game-ui-ux` 技能**）
2. `docs/ACCEPTANCE.md` 第一节（当期是什么）与第五节（P631–P637 原文）
3. `.junshi/ledger.md` 最后一行（行 184，上一批做了什么）

再读这两份，它们是你这一批的现场：
- `docs/横屏顶栏EB′-2026-12-02.md`（上一批 -2 窗自己写的，含**几何算式**那一节）
- `game/src/ui/hud.responsive.css` 第 **1121–1198** 行（上一批的整块：`@media (max-height: 500px)` 里四件事）

---

## 1. 你要解的四条（原文照抄，别自己加戏）

**P633**（最该先做）`:has()` 要 Chrome ≥105，老安卓上多出来的时钟会让顶栏溢出 1079。
判据：**不支持 `:has()` 时也不溢出**。
现状：`game/src/ui/hud.responsive.css:1169` 只有一处 `#topbar:has(.pill.live) .date .clock { display: none; }`。

**P631** 手机横屏顶栏在**后期数值**下（`¥1,234,567` / `1,234/1,234` 这类长度）营业按钮会被裁到 165。
判据：极端数值下 `#topbar` 仍 0 溢出。
现状：上一批的解法是「日期吃省略号」，但极端状态下 `.pill` 被压到 165。

**P635** 横屏顶栏「藏 logo / 星级 / 客流细条」是本批为腾地方做的取舍，**桌面与平板也被藏了**（同一份规则）。
判据：桌面仍显示。
⚠️ **先证伪再动手**：规则在 `@media (max-height: 500px)` 里，1440×900 的高度是 900、768×1024 是 1024，**按理不该命中**。请先实测（真浏览器里量 `.logo` 的 `display`），
- 如果桌面确实还在显示 ⇒ **P635 的前提是假的**，如实记「已证伪」，别改代码；
- 如果某档桌面/平板确实被藏 ⇒ 找出真正命中的条件（可能是窗口矮、或 `data-stage` 计算），再拆规则。

**P637** `eb_probe` 只验 667×375 / 844×390 两档横屏，**390×844 与 768×1024 的顶栏没被这批改过但也没被验过**。
判据：四档都验单行。
（390×844 是竖屏、768×1024 是平板竖屏 —— 这两档本来就是单行，把它们钉成判据，防止以后有人为了修横屏把竖屏弄坏。）

---

## 2. 文件白名单（越界即返工）

**可以改**
- `game/src/ui/hud.responsive.css`（顶栏那一块）
- `game/src/ui/hud.ts`（如果 P633 需要 JS 兜底加类名）
- `game/src/ui/type-scale.css`（只在确实需要新 token 时）
- `tools/gate/eb_probe.py`（加 P637 的两档）
- 新建 `tools/gate/fb_probe.py`（本批判据，**必须新建**）
- 新建 `docs/横屏顶栏FB′-2026-12-02.md`

**禁碰**
- `game/src/sim/**`、`game/src/data/**`（主窗在改，尤其 `market.ts`）
- `docs/ACCEPTANCE.md`、`.junshi/ledger.md`（主窗统一改）
- `deploy/**`、`tools/gate/site_gate.py`
- `game/src/ui/panels/**`、`game/src/ui/hud.css` 的**字号**部分（只许动顶栏块）
- 别人的探针（`bp_probe` / `h5_probe` / `by_probe` / `cb_probe` / `fs_probe` / `ea_probe` / `db_probe`）

**不许 `git checkout --`**、不许 `git reset`、不许 deploy、不许改 `package.json` 脚本。

---

## 3. 硬约束

- 顶栏高度 **52 舞台 px 不许改**（`#game` 的 top 依赖它）。行高、字号、间距可以动。
- **不许把落屏字号降到 9.5 以下**（`--t-0` 的封顶 20 舞台 px 是 P596 的几何上限，别再动它）。
- **P633 的修法不许引入新的兼容风险**：优先「JS 加类名」（`hud.ts` 里给 `#topbar` 打个 `data-live`），其次换成同级 CSS（如把时钟移出 `.date`）。
  如果是 JS 加类，**必须在 `hud.ts` 已有的渲染路径里加**（每次状态变化都刷新），并在测试里钉住。
- 竖屏（`html[data-stage="portrait"]`）的顶栏**一个字都不许动**。
- 改完 `cd game` 再跑 `npx tsc --noEmit`（在 worktree 根跑会报「This is not the tsc command」但 exit 0 —— **假绿**）。

---

## 4. 必跑命令（在 `.agents\worktrees\fork15` 里）

```powershell
cd D:\项目\REA\REA\重构\老友粉店\.agents\worktrees\fork15\game
npx tsc --noEmit                                   # 必须 0
npx vitest run --no-file-parallelism               # 基线 123 文件 1256 用例，只多不少
npm run -s build
npx vite preview --port 4247 --strictPort          # 用 run_in_background，别用 Start-Job
cd ..
python -X utf8 tools/gate/eb_probe.py              # 27 条（+ 你加的 P637 两档）
python -X utf8 tools/gate/fb_probe.py              # 你新建的
python -X utf8 tools/gate/fs_probe.py              # 59 条，字号口径别弄坏
python -X utf8 tools/gate/copy_gate.py
python -X utf8 tools/gate/bp_probe.py              # 114 条，顶栏动过必须复跑
python -X utf8 tools/gate/h5_probe.py              # 32 条
```

---

## 5. `tools/gate/fb_probe.py` 的判据（至少这些，每条都要能被证明会红）

| 判据 | 怎么量 | 红的样子 |
|---|---|---|
| `no_has_in_topbar` | 源码：`hud.responsive.css` 顶栏块里 `:has(` 0 处 | 还剩 1 处 |
| `live_class_computed` | 运行时：营业中点掉之后 `#topbar` 上有你加的类/属性 | 没有 |
| `fallback_hides_clock` | 运行时：删掉 `:has()` 支持（`page.add_style_tag("… :has(…) { display:revert !important }")` 或直接抹类）后，时钟仍不显示且栏不溢出 | 时钟回来 + `scrollWidth > clientWidth` |
| `extreme_values_fit` | 跑一个「后期数值」夹具（¥1,234,567 / 员工 12 / 12 月 30 日 23:59），`#topbar.scrollWidth ≤ clientWidth` 且 `.pill` 宽 ≥ 120 | 溢出或 pill 被压到 165 |
| `desktop_keeps_decor` | 1440×900 与 768×1024：`.logo` 的 `display !== "none"`（若 P635 被证伪，这条改成断言现状并写清） | 桌面被藏 |
| `portrait_untouched` | 375×667：竖屏顶栏与上一批逐项相同（截图哈希或关键 rect） | 变了 |
| `four_viewports_one_row` | 667×375 / 844×390 / 390×844 / 768×1024 四档，标签行数 ≤1.2 | 折行 |
| `discriminative` | 注入「改前的规则」（`.stat { min-width:0; flex:0 1 auto }` + 允许折行）⇒ `four_viewports_one_row` 判红 | 不红 |

**探针自己也要能被证明会红**：每条判据至少留一条反证记录（把注入/破坏的读数写进 `probe.json`）。

---

## 6. 边界坑（踩过的，别再踩）

1. `Get-Content` 打印中文会变 GBK 乱码 ⇒ 读文件用 `read` 工具或 `python -X utf8`。
2. PowerShell 里 `python -c "…中文/引号…"` 会被吞 ⇒ 一律 `write` 落 `game/.tmp_*.py` 再跑。
3. `npx vite preview` 只听 IPv6，URL 写 `http://localhost:PORT/`；起 preview 必须 `run_in_background: true`。
4. `eye_gate` 会**清空** `game/data/evidence/<slug>/`，别用它存你的截图。
5. `:has()` 在 Playwright 的 Chromium 里是支持的 —— 想验「不支持 `:has()` 的浏览器」，**不能靠换 UA**，要直接在运行时抹掉效果（改类/加覆盖样式），并在报告里写清这是模拟。
6. `eb_probe` 的 `COLLAPSED`/字号 0 的白名单逻辑是你上一批自己加的，加 P637 两档时别把它绕过。

---

## 7. DELIVER 九格（照这个格式回）

```text
branch: batch/topbar-fallback | commit: <sha>
files: <路径:行号>（改了哪些、为什么）
checks: tsc= | vitest=（文件数 / 用例数） | build=（产物名 / 字节） | eb_probe= | fb_probe= | fs_probe= | bp_probe= | copy_gate=
cards: no_has= | fallback= | extreme=（右边界 / pill 宽） | desktop=（logo display） | four_viewports=（四档行数）
proof: 每条判据的反证读数
untouched: 竖屏顶栏的对比证据
gaps: P638 起（说明判据 / 为什么现在不做）
conflict: 有没有碰到禁碰文件（应为 0）
note: 你认为主窗合并时要注意什么
```

---

## 8. 为什么这四条值得一个窗口

上一批把顶栏从「2.25 行」救到「1.13 行」，靠的是三处**取舍**：藏装饰、把日期挤成字号 0、用 `:has()` 让时钟。取舍都记账了（P631/P633/P635/P637），这一批就是**把账还上**：
- `:has()` 是四年新的选择器，老安卓（Chrome <105，2022 年及以前的机器）上顶栏会破 —— 这是**真用户**会碰到的，不是洁癖。
- 极端数值被裁，是「玩到后期才发现」的那类 bug，最伤口碑。
- P635 如果是假的，证伪本身也有价值：说明上一批的取舍比记账时以为的更窄。

---

## 9. 批 FB′ 交付块

```text
branch: batch/topbar-fallback | commit: 8788199
files:
  game/src/ui/hud.ts:142  export function topbarNeedsTight(scrollWidth, clientWidth): scrollWidth > clientWidth + 2（2 舞台 px 抖动余量）
  game/src/ui/hud.ts:147  export const TOPBAR_TIGHT_GIVES_UP = ["年份","时钟","间距 4→2","内边距 4→2"]
  game/src/ui/hud.ts:442-449  el 查询表加 topbar / date；新增 let lastTopbarText = ""（只在文字变了才量）
  game/src/ui/hud.ts:757  el.topbar.toggleAttribute("data-live", phase === "open")（P633：替掉 :has()）
  game/src/ui/hud.ts:762-767  先摘 data-tight 再量，量出「装不下」才打回去（P631）
  game/src/ui/hud.responsive.css:1175  #topbar[data-live] .date .clock { display: none }（原 :1169 的 :has() 版已删）
  game/src/ui/hud.responsive.css:1206  .pill { min-width: 120px }（极端数值下的地板）
  game/src/ui/hud.responsive.css:1219-1221  #topbar[data-tight] 让出 gap/padding/年份/时钟
  game/src/ui/hud.test.ts（新建，EXTRA，任务书外：白名单只到 hud.ts 与 CSS）3 例钉阈值与四样
  tools/gate/fb_probe.py（新建，45 条）· tools/gate/eb_probe.py（27→40 条，P637 两档）
  docs/横屏顶栏FB′-2026-12-02.md（在主检出，未跟踪 —— 同 EB′ 的做法，交付靠 present）
checks: tsc=0 | vitest=124 文件 / 1259 用例（基线 123/1256 ⇒ +1 文件 +3 例）| build=index-yk5QonIb.js 1,781.85 kB / index-DKOyxD0T.css 74.36 kB | eb_probe=40/40 | fb_probe=45/45 | fs_probe=59/59 | bp_probe=114 ALL PASS | h5_probe=32 ALL PASS | copy_gate=ok
cards:
  no_has=选择器里 0 处（全文 3 次都在注释里）· 运行时：营业中抹掉 data-live ⇒ 时钟回来、顶栏 1024→1079 溢出；打回去 ⇒ 藏住、1024
  fallback=营业中 date 里的时钟 display:none 且顶栏 scrollWidth 1024 == clientWidth 1024（时钟回来就是 1079）
  extreme=（667×375 与 844×390 各一组）不紧 1114（开张前）/1055（营业中）溢出 → 紧档 scrollWidth 1024、pill 135（地板 120）、被裁 211、`.k`/`.v` 1.13 行、最小落屏 9.77/10.16、高 52
  desktop=1440×900 与 768×1024 的 .logo display=block（P635 证伪，没改代码）；768×1024 `.k` 2.22 行（data-stage 被 viewport.ts:72 判成 landscape —— 任务书那句「平板本来就单行」不成立）
  four_viewports=667×375 1.13 行 · 844×390 1.12 行 · 390×844 1.0 行 · 768×1024 2.22 行（钉 ≤2.3）
proof:
  proof_without_tight_overflows：不紧档 scrollWidth 1055 > clientWidth 1024（溢出 31）⇒ 紧档不是装饰
  proof_pill_floor_matters：不紧档 + 拆掉 min-width ⇒ pill 84.6（有地板 120）—— 第一版在紧档下拆，读数 135（地板没被触发）判红，已改
  discriminative_old_rules_fold：注入 EB′ 之前的规则（.stat{flex:1 1 auto;min-width:0} + 允许折行）⇒ 行数 2.25，≤1.35 判据立刻红
  css_no_has_selector：选择器 0 处（注释里 3 处不算）· js_measures_before_marks：removeAttribute(@30501) 早于 setAttribute(@30651)
untouched:
  竖屏 375×667：h 162.8 / pillW 224 / dateW 318.9（钉 ±2）、`.k`/`.v` 1.0 行、scrollWidth 576 == clientWidth 576、营业中时钟与年份仍显示
  竖屏 390×844：1.0 行、576/576、时钟与年份仍显示
  git diff 只动了 hud.responsive.css 的横屏块与 hud.ts 的 render —— 竖屏块（:492-736）一个字节没改
gaps:
  P638 极端数值下 pill 被裁 211 舞台 px，只露「● 营业中…」；判据=1024 宽里腾出 211 px；现在做不到（紧档只腾得出 31）
  P639 data-tight 在 @media (max-height:500px) 里 ⇒ 平板 768×1024 极端 1074 溢出救不了；判据=那档 0 溢出；先要定平板排布（P640）
  P640 viewport.ts:72 的 vw<768 严格小于 ⇒ 768 宽平板竖屏被判 landscape、`.k` 2.22 行；判据=平板竖屏单行；改判定要重标定 h5/bp 多档
  P641 紧档量测在 render 里，现金/客流每秒变 ⇒ 每秒一次强制回流；判据=ResizeObserver 或按分钟降频；先在真机看掉帧
  P642 hud.test.ts 只能测纯函数（无 jsdom、无 node 类型）⇒ 源码契约靠 Python 探针，两套尺子靠人守
  P643 TOPBAR_TIGHT_GIVES_UP 只是文案，CSS 里那四条没有机器校验「恰好等于这四样」
conflict: 0（没碰 game/src/sim/**、game/src/data/**、panels/**、ACCEPTANCE、ledger、deploy、别人的探针）
note:
  1) 合并顺序照旧主窗先；本分支只动 hud.ts / hud.responsive.css 与两个探针，`fs_probe.py` 没改（COLLAPSED 那套照旧生效）。
  2) `data-tight` 是**运行时**判据：静态看 CSS 看不出它会不会被触发 —— 要验就 `fb_probe.py`，别只看截图。
  3) 平板 768×1024 那档的 2.22 行是**现状**（不是本批引入），探针按 ≤2.3 钉住；要修得先解 P640。
  4) 极端数值夹具只改 DOM 文本（¥1,234,567 / 员工 12 / 12月30日 23:59），没动存档；注入与读数必须在同一次 JS 执行里，否则 render 每秒会把文本改回去（EB′ 那版有这风险）。
```

---
