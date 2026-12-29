# MB104 · P1434 深层子页 V5 收口（表现层 CSS）

- 仓库：`D:\项目\REA\REA\重构\老友粉店`，分支 `main`，基线 `c149abe0`
- 范围：**只改表现层 CSS**；`hud.ts` / `sim/` / 存档 / 玩法 / `classic-v5.css` / `classic-v5-portrait.css` / `classic-v5-prefs.css` / `index.html` 全未动；未 build、未 commit、未部署
- 运行态：preview `4268` 是 MB103 旧 dist（不 build 看不到新 CSS），所以验证跑在 `vite dev`：`http://localhost:4271/`（`npx vite --port 4271 --strictPort`）

---

## 一、改了什么

### 1. `game/src/ui/classic-v5-deep.css` —— 新增「批 MB104′」块（第 353–519 行，45 条规则）

全部单选择器、逐条以 `html[data-classic-skin="v5"] #hud .modal .pane[data-pane="<对应 pane>"]` 开头；属性只用 `color / background / border-color / border-*-color / box-shadow / opacity`；**不改 display、布局、事件，不改任何尺寸**。块放在 MB103′ 标记**之前**（MB103 的单测按标记切尾，放末尾会打断它；见 `deep-move.py`）。

| 类别 | 落点 | 改法 |
|---|---|---|
| 对比（recipe） | `.dprice` / `.beatopenhint` | 改 `#7a4a36` / `#171820` |
| 对比（recipe，绿字） | `.dbtn.on`、`.qb.on b`、`.mbtn.on i` | 改成新墨绿 `#2a6b40`（≈ 5.63 / 5.09） |
| 对比（recipe） | `.scorebig .grade.gB` | 底色 `#3d7d50` → `#2a6b40`（`#fbf0cd` 字 4.34 → 5.63） |
| 对比（recipe） | `.dacts .dbtn:not(.on)` / `.dacts .dbtn:disabled` | 浏览器 UA 灰 `rgba(16,16,16,.3)`（1.97）→ `#171820` / `#7a4a36`，opacity 1 |
| 对比（contest） | `.lmeta[data-contest-closed]` | `#7a4a36` → `#171820`（内联 opacity .75 仍在，有效对比仍 ≥5.83） |
| 对比（collection） | `.mmap .mcell.here .mplace` / `i` / `.mprod` | → `#171820` |
| 对比（shop 选中态） | `.tag2.on`、`.pickbtn.on`、`.lbtns button.on` | 底/边 `#3d7d50` → `#2a6b40`（白字 4.34 → 5.63） |
| 对比（shop） | `.sechd .tag2.soft` | 金字 → `#7a4a36`，opacity .75 → 1 |
| 对比（禁用按钮） | recipe / staff / shop / contest 的 `.lbtns button:disabled`、`.macts .mact:disabled`、`.widebtn:disabled` | opacity .45/.4 → 1，字 `#7a4a36` |
| 锁态压暗 | `.lrow.locked`(shop)、`.ptree .pc.blk`(shop/perk)、`.ncard.locked/.bcard/.mcard`、`.nline`、`.flavlist .flav i`、`.nbody`、`.mpage[data-read="1"] > summary` | opacity → 1 |
| 旧软影 | `.ptree .pc:not(.on)`(shop) | 硬影 `3px 3px 0 #352224`（旧值 `rgb(217,199,160)`，perk 同值） |
| 旧虚线 | `recipes/staff/shop/contest/ledger` 的 `.lrow`、`.empty2`；collection `.mpage`、`.nrow2` | `border-bottom-color`（/`border-top-color`）→ `transparent` + `box-shadow: inset 0 ±1px 0 #c9a26b`（实线 1px 发丝线） |

新基数：`#2a6b40`（比 V5 旧绿 `#3d7d50` 深一档的墨绿）—— 不在 mb102 的禁用 hex 清单里，单测已断言其对比预算：`#fbf0cd on #2a6b40 ≈ 5.63`、`#2a6b40 on #f4e4bc ≈ 5.09`、`#2a6b40 on #fbf0cd ≈ 5.63`。

### 2. `game/tools/mb104-deep.test.ts`（新建，8 tests）

- 静态断言 MB104 块位置（在 MB103 标记前、`beatbtn.off` 后）、规则数 ≥ 40、每条单选择器且 V5 + pane 限定；
- 属性白名单 / 值不含 `rgba(`、`blur(`、`gradient(`、`!important`；hex 只能用 9 个 V5 色 + `#2a6b40` `#352224` `#c9a26b`；
- 逐条断言上面每类规则的值；**反向断言**：块里不出现 `.tcard`、`.mcell.lock`、`.pc.on`、`border-style`、`#d9c7a0`（故 MB103 的 `.tcard` 虚线与 `.mcell.lock` 锁标记保持原样）；
- 对比预算算术断言（#fbf0cd on #3d7d50 < 4.5，on #2a6b40 ≥ 4.5，等等）。

### 3. `tools/gate/mb104_deep_probe.py`（新建，约 330 行）

自包含脚本，复用 `probe_watchdog.arm("mb104_deep")`；`--url` 默认 `http://localhost:4268/`，`--out` 默认 `runs/W0-mb104/deep-probe.log`。用 `?mode=classic&seed=11` 进游戏（`enter_classic`），逐 tab 检测：

| 检查 | 判据 |
|---|---|
| `desk_<pane>_no_overflow` | `document.documentElement.scrollWidth <= innerWidth+1`，且 `.modalbody` / `.pane` 的 `scrollWidth <= clientWidth+1` |
| `desk_<pane>_contrast` | 扫可见文本元素（含祖先 opacity 累积 + 背景混合 + `color(srgb …)` 解析），`min >= 4.5` 且无低对比条目 |
| `desk_<pane>_lock_opacity` | 每 pane 的锁态选择器（复现清单）全存在且 `opacity == 1` |
| `desk_<pane>_solid_lines` | `.lrow/.empty2/.nrow2/.nrow2.locked/.mpage` 可见虚线数 = 0，且发丝线数 = 总数 |
| `desk_<pane>_hard_shadow` | shadow 无 blur，且无旧沙色 `rgb(217,199,160)` |
| `desk_bars_hard_shadow` | `#topbar` / `#bottombar` 阴影 blur = 0 |
| `desk_pageerror_0` | 无 pageerror |
| `port_<pane>_no_overflow` | 390×844 `is_mobile=True` |
| `land_<pane>_no_overflow` | 844×390 `is_mobile=True`（横屏 phone-dock 入口） |

每条打印 `[PASS]/[FAIL] id :: json`，末尾 `RESULT ok=… passed=… total=… failed=[…]`；全过 exit 0，否则 exit 1。

---

## 二、实测数值

### 2.1 修复前 → 修复后（dev 4271 的 computed style 前后 diff，`deep-diff.py`）

| pane | 项 | before | after |
|---|---|---|---|
| recipe | `.mact` opacity / color | 0.4 / `rgba(16,16,16,.3)` | 1 / `rgb(122,74,54)` |
| recipe | `.nline` opacity | 0.62 | 1 |
| recipe | `.grade.gB` background | `rgb(61,125,80)` | `rgb(42,107,64)` |
| recipe | `.lrow` border-bottom | 1px dotted `rgb(201,162,107)` | 1px dotted `rgba(0,0,0,0)` + `inset 0 -1px 0 rgb(201,162,107)` |
| staff | `.lbtns button:disabled` opacity | 0.45 | 1 |
| shop | `.lrow.locked` opacity | 0.55 | 1 |
| shop | `.pc.blk` opacity / shadow | 0.62 / `rgb(217,199,160) 3px 3px` | 1 / `rgb(53,34,36) 3px 3px` |
| shop | `.tag2.soft` color / opacity | `rgb(232,178,76)` / .75 | `rgb(122,74,54)` / 1 |
| shop | `.tag2.on/.pickbtn.on/.lbtns button.on` bg | `rgb(61,125,80)` | `rgb(42,107,64)` |
| perk | `.pc.blk` opacity | 0.62 | 1 |
| contest | `.lmeta[data-contest-closed]` color | `rgb(122,74,54)` | `rgb(23,24,32)` |
| collection | `.mpage` border-top | 1px dashed `rgb(201,162,107)` | dashed `rgba(0,0,0,0)` + `inset 0 1px 0 rgb(201,162,107)` |
| collection | `.nbody` opacity | 0.85 | 1 |
| collection | `.mcell.here .mplace` / `i` color | `rgb(122,74,54)` / `rgb(191,58,57)` | `rgb(23,24,32)` |
| collection | `.nrow2` / `.nrow2.locked` border-bottom | 1px dashed `rgb(201,162,107)` | dashed `rgba(0,0,0,0)` + `inset 0 -1px 0 rgb(201,162,107)` |
| 保持不变（按 MB103 断言） | `.tcard` / `.mcell.lock` | 2px dashed #c9a26b / 1px dashed #7a4a36 | 同（opacity 1） |

### 2.2 探针结果

**`python -X utf8 tools/gate/mb104_deep_probe.py --url http://localhost:4271/ --out runs/W0-mb104/deep-probe.log`**
→ `RESULT ok=False passed=51 total=52 failed=["land_recipe_no_overflow"]`（exit 1 是预期：唯一 FAIL 是已知未修缺口，见第三节）

- 桌面 1440×900 七 pane 全部：`ok` 溢出（docSW 1440；mb 914/914；pane 894/894）
- 竖屏 390×844 七 pane 全部：`ok`（docSW 390；mb 554/554；pane 534/534）
- 横屏 844×390：**recipe FAIL** `mb sw 1498 / cw 1494（+4）`、`pane sw 1488 / cw 1474（+14）`、`docSW 844 = vw`；其余六 pane 全部 `sw == cw`
- 对比度（文本元素 min）：recipe 4.58（n=259）、staff 5.83（20）、shop 4.76（848）、perk 4.76（52）、contest 5.83（146）、collection 4.67（348）、ledger 6.45（16）
- 锁态 opacity：`ncard.locked` n=15 / `bcard` 3 / `mcard` 10 / `.nline` 19 / `.flav i` 8 / `lrow.locked` 71 / `.pc.blk` 12 / `.tcard:not(.on)` 41 / `.mcell.lock` 8 / `.nbody` 12 —— 全部 minOp = maxOp = 1
- 硬影：各 pane `blurBad=[]`、旧沙影 `sand=0`；`#topbar` `rgb(122,74,54) 0 3px 0`、`#bottombar` `rgb(215,163,67) 0 -3px 0`

**对照（旧 dist）** `--url http://localhost:4268/ --out runs/W0-mb104/deep-probe-4268-stale.log`
→ `RESULT ok=False passed=32 total=52 failed=[共 20 条：7 个 pane 的 contrast / lock / solid_lines，shop hard_shadow(sand=16)，以及 land_recipe]`
即：在未 build 的 4268 上，旧 CSS 的对比度最低 1.33（recipe）/ 1.43（shop）/ 1.98（staff、contest）/ 2.37（collection）/ 2.82（perk），锁态 opacity 0.45–0.62，虚线全部未转，旧沙影 16 处。**这组数字是修复前基线，说明 MB104 的规则只在 dev 源码头生效。**

### 2.3 单测与回归

- `npx vitest run tools/mb104-deep.test.ts` → 8 passed
- `npx vitest run tools/mb102-pages.test.ts tools/mb102-portrait.test.ts tools/mb103-deep.test.ts tools/mb103-manual.test.ts tools/mb103-prefs.test.ts tools/mb104-deep.test.ts` → 6 files / **30 tests passed**
- `npx tsc --noEmit` → 无输出（通过）

---

## 三、仍剩什么（如实区分）

**已修（在 dev 4271 实测通过）**：上面 45 条规则涉及的 7 个 pane 对比度、锁态 opacity、`lrow/empty2/nrow2/nrow2.locked/mpage` 虚线转实发丝线、shop ptree 旧软影、禁用按钮 UA 灰字。

**未修（明确遗留）**：

1. **844×390 手机横屏 recipe `modalbody` 横向溢出（+4px）未修** —— 探针唯一 FAIL。
   根因：`.rcol.narrow`（宽 ~116.9，`scrollWidth 280 / clientWidth 264`）里 `.subs` / `.subrow` / `<b>` 文本 min-content 宽超出列宽（`.subrow sw 272 > cw 248`、`B sw 50 > cw 26`）。要修必须动列宽 / 字号 / 文本截断等**布局或尺寸属性**，超出本轮「只改颜色 / 边框色 / 硬影 / 底色 / 透明度」白名单与门禁，故未动。建议下一批在 `classic-v5-portrait.css` 或 `hud.css` 处理（属横向适配，不属 P1434 配色范围）。
2. **contest `.lmeta[data-contest-closed]` 的内联 `style="opacity:.75"` 未去掉** —— 无 `!important` 配额可覆盖；文字已改 `#171820`，有效对比仍 ≥5.83，可读；彻底去压暗需改 `contest.ts` 的内联样式或调单测配额（不在本批允许改动范围）。
3. **其余虚线未统一（非本轮清单、故意保留）** —— recipe：`.dcard.add` `rcol.narrow` `.econ2` `.flavorbox` `.flav`×8 `.pairbox`；shop：`.tdemoted` `.tag2.hot2`×6 `.gc.slot`×23 `.soft` `.pc.rec`×4 `.pc.blk`×12；perk：`.pc.rec`×4 `.pc.blk`×12；collection：`.tcard`×41 `.mcell.lock`×8。其中 `.tcard` 与 `.mcell.lock`、`.pc.blk/.pc.rec` 是 MB103 的锁定态标记（d05 断言 `.tcard` 2px dashed、`.mcell.lock` 1px dashed #7a4a36），**不能改**。
4. **preview 4268 仍是旧 dist** —— 未 build；要在 4268 上看到新 CSS，需 lead 统筹 build 后复跑：`python -X utf8 tools/gate/mb104_deep_probe.py --url http://localhost:4268/`（结论同 4271：51/52，`land_recipe_no_overflow` 仍 FAIL）。
5. **未覆盖的运行时状态** —— collection `.mpage[data-read="1"] > summary` 只在单测静态断言（dev 默认态没有已读 mpage）；未改 hud.ts，未做性能/帧差/长跑门（按约定未 build）。

**P1434 未全部收口**：配色/锁态/边框/硬影部分已收口（探针 51/52 通过，4268 基线对照 32/52），但横屏 recipe +4px 溢出、contest 内联 opacity、其余虚线三块仍遗留，需下一批处理。

---

## 四、复现

```powershell
cd D:\项目\REA\REA\重构\老友粉店\game
# 1) 单测 + 回归 + 类型
npx vitest run tools/mb104-deep.test.ts
npx tsc --noEmit
# 2) 源码态真界面（未 build 时用 dev，替代 preview 4268）
npx vite --port 4271 --strictPort
# 3) 探针（真界面，dev 4271）
cd ..
python -X utf8 tools/gate/mb104_deep_probe.py --url http://localhost:4271/ --out runs/W0-mb104/deep-probe.log
# 4) 旧 dist 对照（4268，需 preview 在跑；未 build 时预期 32/52）
python -X utf8 tools/gate/mb104_deep_probe.py --url http://localhost:4268/ --out runs/W0-mb104/deep-probe-4268-stale.log
```

## 五、产物清单（runs/W0-mb104/）

`deep-report.md`（本文件）、`deep-probe.log` / `deep-probe.json`（4271，51/52）、`deep-probe-4268-stale.log`（旧 dist 基线，32/52）、`deep-style.before.json` / `deep-style.json`（computed style 前后）、`deep-diff.py`、`deep-contrast.py/.log/.json`（对比度扫描）、`deep-move.py`、`deep-dev.log`、`deep-land.py`、`deep-land.before.json`、`deep-shots.py`、`deep-shots.log`、`deep-shot-recipe.png` / `deep-shot-shop.png` / `deep-shot-collection.png`（1440×900 取证截图）。
