# MB105′ · P1434 深层内页收尾报告

日期：2026-12-29（基线 HEAD `7a183320`，branch `main`，工作区已有 MB104′ 收口）
范围：只写 `game/src/ui/classic-v5-deep.css`、`game/src/ui/panels/contest.ts`、`game/tools/mb105-deep.test.ts`、`runs/W0-mb105/`；未 build、未 commit、未 deploy，未改 `docs/ACCEPTANCE.md` 与 `.junshi/ledger.md`。

## 一、结论

1. 比赛页 `.lmeta[data-contest-closed]` 不再输出内联 `style="opacity:.75"`，改为 `class="lmeta contest-closed"`，文字、结构、事件和 `data-contest-closed` 标记不变。
2. recipe / shop 的 **非锁定语义** 旧虚线、旧线色、旧软影按 V5 米纸硬边收口：仅改颜色 / 边框色 / 阴影 / 背景 / 不透明度，未改 `display`、布局、字体、点击逻辑；边框宽度与样式保留，颜色提为 `transparent`，视觉线改由 `inset` 发丝线或 V5 墨硬影承担。
3. collection `.tcard`（2px dashed）、`.mcell.lock`（1px dashed）、perk `.pc.blk`（3px dotted）/`.pc.rec`（3px dashed + 2px dashed outline）等锁定语义未动，原测试未放宽。
4. `npx tsc --noEmit` 通过；定向 vitest **4 文件 / 19 测试全过**；真界面 `mb104_deep_probe` **52/52 通过**。

## 二、改了哪些文件

### 1. `game/src/ui/panels/contest.ts:29`

- 旧：`<div class="lmeta" data-contest-closed="1" style="opacity:.75">这个月没有赛事 · ${wait} 个月后开报</div>`
- 新：`<div class="lmeta contest-closed" data-contest-closed="1">这个月没有赛事 · ${wait} 个月后开报</div>`
- 原因：内联 `opacity:.75` 绕过 V5 深色可读性收口，关闭态说明被整体压暗。改为类名后由 V5 规则自然保持 opacity 1；未改文案、月份门槛或报名逻辑。

### 2. `game/src/ui/classic-v5-deep.css:353-410`（新增 MB105 块，位于 MB104 块之前）

选择器均限定 `html[data-classic-skin="v5"] #hud .modal .pane[data-pane="recipe|shop"]`，只改白名单属性：

- recipe：
  - `.dcard.add`、`.rcol.narrow`：`border-color: transparent; box-shadow: inset 0 0 0 1px #7a4a36`（米纸木褐硬发丝线）。
  - `.econ2`、`.flavorbox`、`.pairbox`：`border-top-color: transparent; box-shadow: inset 0 1px 0 #c9a26b`（沙色分隔发丝线）。
  - `.flav:not(.on)`：`border-color: transparent; box-shadow: inset 0 0 0 1px #c9a26b`。
  - `.flav.on`：`box-shadow: 2px 2px 0 #352224`（V5 墨硬影，不压暗）。
- shop：
  - `.tdemoted`：顶边透明 + `inset 0 1px 0 #c9a26b`，字色 `#7a4a36`。
  - `.tag2.hot2`：边框透明 + `inset 0 0 0 1px #7a4a36`，字色 `#7a4a36`。
  - `.gc.slot`：边框透明 + `inset 0 0 0 1px #c9a26b`，`opacity: 1`。
  - `.gc.bare`：底色 `#f4e4bc`，`opacity: 1`。
  - `.lbtns button.soft`：边框透明、底色 `#fff8e6`、字色 `#7a4a36`、`box-shadow: inset 0 0 0 1px #7a4a36, 2px 2px 0 #352224`。
- 未写 `display/width/height/padding/margin/font*/line-height/cursor/pointer-events`，也未写 `border-style`、`border-width`、`outline`；既有布局与事件路径保持不变。

### 3. `game/tools/mb105-deep.test.ts`（新增，4 例）

- 判据 1：非比赛月 `contestHtml` 含 `class="lmeta contest-closed"`、`data-contest-closed="1"`、原文案，且不含内联 `opacity`。
- 判据 2：MB105 块位于 MB104 块之前，只作用于 classic V5 的 recipe/shop；声明属性在白名单内，不含旧 rgba/软模糊/渐变/`!important`；块内不写 `.tcard/.mcell.lock/.pc.blk/.pc.rec`、`border-style`、`outline`。
- 判据 3：逐条断言 recipe/shop 新 V5 规则（硬边、发丝线、墨硬影、字色与 opacity）。
- 判据 4：`hud.css` 中 collection `.tcard` 2px dashed、`.mcell.lock` 1px dashed、perk `.pc.blk` dotted、`.pc.rec` dashed outline 仍在；MB103 对 collection 锁定透明度的规则仍在，且未新增对 perk 锁定的覆盖。

### 4. `runs/W0-mb105/`（本报告与实测工件）

- `deep-report.md`：本报告。
- `deep-computed.py` / `deep-computed.json`：真界面 computed style 抓取脚本与结果。
- `deep-probe.log` / `deep-probe.json`：`mb104_deep_probe.py` 对 Vite 4272 的完整输出（52/52）。
- `deep-recipe.png` / `deep-shop.png`：recipe、shop 真界面截图。
- `vite-4272.out.log` / `vite-4272.err.log`、`tsc.log`、`vitest.log`：启动与测试日志。

## 三、锁定语义与未动项

- collection `.tcard:not(.on)`：实测 `n=41`，`border: dashed 2px rgb(201,162,107)`，未改。
- collection `.mmap .mcell.lock`：实测 `n=8`，`border: dashed 1px rgb(122,74,54)`，未改。
- perk `.pc.rec`：实测 `n=4`，`border: dashed 3px rgb(201,162,107)`，`outline: dashed 2px rgb(122,74,54)`，未改。
- perk `.pc.blk`：实测 `n=12`，`border: dotted 3px rgb(201,162,107)`；opacity 已由更早批次提到 1，锁定语义仍由 dotted 边保留，本批未改。
- `.ptree .pc.rec/.pc.blk` 同上述值，未改。
- 原有 mb102/mb103/mb104 CSS 断言一条未动；定向运行全部通过。

## 四、真界面实测值（Vite 4272，1440×900 起始）

### contest 关闭态

- `.lmeta[data-contest-closed]`：`n=3`；`className="lmeta contest-closed"`；`inlineStyle=null`；`opacity=1`；`color=rgb(23,24,32)`；`border: none 0px`；`box-shadow: none`。

### recipe（非锁定遗留类）

| 选择器 | n | 计算边框（颜色） | box-shadow | opacity |
| --- | ---: | --- | --- | ---: |
| `.dcard.add` | 1 | `2px dashed rgba(0,0,0,0)` | `rgb(122,74,54) 0 0 0 1px inset` | 1 |
| `.rcol.narrow` | 1 | `2px dashed rgba(0,0,0,0)` | `rgb(122,74,54) 0 0 0 1px inset` | 1 |
| `.econ2` | 1 | 顶边 `2px dashed rgba(0,0,0,0)` | `rgb(201,162,107) 0 1px 0 0 inset` | 1 |
| `.flavorbox` | 1 | 顶边 `1px dashed rgba(0,0,0,0)` | `rgb(201,162,107) 0 1px 0 0 inset` | 1 |
| `.pairbox` | 1 | 顶边 `1px dashed rgba(0,0,0,0)` | `rgb(201,162,107) 0 1px 0 0 inset` | 1 |
| `.flav:not(.on)` | 8 | `1px dashed rgba(0,0,0,0)` | `rgb(201,162,107) 0 0 0 1px inset` | 1 |
| `.flav.on` | 0 | 初始状态未点亮，静态规则已断言 `2px 2px 0 #352224` | — | — |

### shop（非锁定遗留类）

| 选择器 | n | 计算边框（颜色） | box-shadow / 底色 | opacity |
| --- | ---: | --- | --- | ---: |
| `.tdemoted` | 1 | 顶边 `1px dashed rgba(0,0,0,0)` | `rgb(201,162,107) 0 1px 0 0 inset`；字色 `rgb(122,74,54)` | 1 |
| `.tag2.hot2` | 6 | `1px dashed rgba(0,0,0,0)` | `rgb(122,74,54) 0 0 0 1px inset`；字色 `rgb(122,74,54)` | 1 |
| `.gc.slot` | 23 | `1px dashed rgba(0,0,0,0)` | `rgb(201,162,107) 0 0 0 1px inset` | 1 |
| `.gc.bare` | 31 | `1px solid rgba(0,0,0,0)` | 底色 `rgb(244,228,188)`（`#f4e4bc`） | 1 |
| `.lbtns button.soft` | 1 | `2px dashed rgba(0,0,0,0)` | `rgb(122,74,54) 0 0 0 1px inset, rgb(53,34,36) 2px 2px 0 0`；底色 `#fff8e6`；字色 `#7a4a36` | 1 |
| `.tag2.soft` | 1 | `solid 1px rgb(122,74,54)` | 无 | 1 |

说明：computed 的 `border-style` 仍可能报 `dashed/dotted`，但颜色为完全透明 `rgba(0,0,0,0)`，无任何虚线像素；可见线由实心 `inset` box-shadow 提供。此做法不改边框宽度，不会挤动布局。

### 探针汇总

- 命令：`python -X utf8 tools/gate/mb104_deep_probe.py --url http://localhost:4272/ --out runs/W0-mb105/deep-probe.log --save-json runs/W0-mb105/deep-probe.json`
- 结果：`RESULT ok=True passed=52 total=52 failed=[]`，exit 0。
- 桌面 1440×900、移动竖屏 390（is_mobile+has_touch）、移动横屏 844×390 各 7 pane 无溢出，页面异常 0。
- 文本对比：desk recipe `n=259, min=4.58`；staff `n=20, min=5.83`；shop `n=848, min=4.76`；perk `n=52, min=4.76`；contest `n=146, min=5.83`；collection `n=348, min=4.67`；ledger `n=16, min=6.45`；`low` 均为空。
- 软影扫描：`desk_recipe_hard_shadow total=37 blurBad=[]`；`desk_shop_hard_shadow total=431 blurBad=[]`。
- 探针判定：recipe 无残留虚线；shop 仅保留 `pc.rec:4, pc.blk:12`；collection 保留 `tcard:41, mcell.lock:8`；perk 保留 `pc.rec:4, pc.blk:12`。
- 本次实测 `land_recipe_no_overflow` 为 PASS：`docSW=844`，`mb sw=cw=1494`，`pane sw=cw=1474`。与 MB104 报告中的横屏 `+4` 不同；本批未改任何布局属性，不宣称修过该溢出，仅如实记录本次运行环境的结果，根因未查。

## 五、测试与进程

- `npx tsc --noEmit`：`tsc_exit=0`，`tsc.log` 为空（0 错误/警告）。
- 定向 vitest 命令（在 `game/`）：
  `npx vitest run --no-file-parallelism tools/mb102-pages.test.ts tools/mb103-deep.test.ts tools/mb104-deep.test.ts tools/mb105-deep.test.ts`
- 输出摘要：`Test Files 4 passed (4)`，`Tests 19 passed (19)`，`vitest_exit=0`。
  - `mb102-pages.test.ts` 3 tests
  - `mb103-deep.test.ts` 4 tests
  - `mb104-deep.test.ts` 8 tests
  - `mb105-deep.test.ts` 4 tests
- Vite 4272 用 `Start-Process` 起在后台，探针结束后 `finally` 内 `taskkill /PID <pid> /T /F`；复查 `Get-NetTCPConnection -LocalPort 4272 -State Listen` 为空，`port 4272: not listening`。

## 六、剩余 / 未做

1. `.flav.on` 在初始界面状态未出现，真界面 computed 只覆盖到 `.flav:not(.on)`；`.flav.on` 由静态测试断言。若需要界面复核，需先点亮一味后再抓一次 computed。
2. `.pc.blk` 的锁定线是 `dotted 3px`（不是 dashed），按“锁定语义不动”保留；未将其改成实线或发丝线。
3. computed `border-style` 仍保留旧值但颜色透明；若后续硬性要求 computed `border-style: solid`，需改基础样式来源，超出本批“只改颜色/阴影”边界，本批未做。
4. 未跑全量 vitest、未 build、未 commit、未 deploy、未改账本/验收；按任务边界留给调度实施。
5. 工作期间 `git status` 出现非本批改动：`tools/gate/iphone_flow_probe.py`（M）与 `game/tools/mb105-browser.test.ts`（??），应为其它并行任务写入；本批未触碰、未还原，也不计入本批交付。
