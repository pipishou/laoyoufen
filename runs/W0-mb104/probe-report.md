# MB104′ 探针报告 · P1447（WebKit 五档整轮收尾挂起）与 P1433/P1436（本机手机矩阵固化）

> **诚实声明（先看这句）**：下面全部数字来自**本机 Playwright 模拟视口**——WebKit 是
> 本机 Playwright 打包的 WebKit 引擎，Chromium 是 headless Chromium + `is_mobile/has_touch` 模拟。
> **不是真机、不是真实 Safari**；**真机、云真机、微信内置浏览器、输入法顶起、锁屏/切后台 仍 not_run（P1436 未关）**。
> 本批只改/新增探针与静态检查；**未改 `game/src/**`、`game/index.html`，未 build/commit/deploy，未写旧证据目录**。

## 0. 结论

| 项 | 状态 | 依据 |
|---|---|---|
| **P1447** 五档整轮单进程收尾挂起 | **本机层面关闭（可判绿）** | 一条命令：5 档 / 30 项 / 30 过 / 0 红，**单次调用 rc=0，59 秒跑完**；`readings.json` `finished=true`、5 条 `child_exits` 退出码全 0、30 条读数全在盘上 |
| **P1433** 六档手机矩阵（本机固化） | **探针已固化；3 竖屏全过，3 横屏有真实红（产品侧，本批不许动源码）** | 6 档 × 10 检查 = 60 项：51 过 / 9 红；竖屏 3 档各 10/10；横屏 3 档各 7/10 |
| **P1436** 多浏览器/真机 | **本机脚本回归在；真机仍 not_run** | WebKit（本机）30/30、Chromium 6 档 51/60；真机/云真机/微信内置/输入法/锁屏未测 |
| 静态检查 `mb104-probes.test.ts` | 16 个用例全过 | `npx vitest run tools/mb104-probes.test.ts --no-file-parallelism` → 16 passed；`npx tsc --noEmit` 通过 |

## 1. P1447 · WebKit 五档整轮（iphone_flow_probe.py）

**根因**（W0-mb103 的 `probe_watchdog_iphone_flow.log` 栈）：5 档在同一个进程里连着起 5 套
WebKit，最后一档跑完、读数也打印完之后，卡在 `ctx.close()/browser.close()/sync_playwright().stop()`
的收尾里（Windows asyncio `_poll` 等不回驱动），外层看门狗 420s 打栈 `exit 97`，且当时读数只在
内存里、未落盘。

**修法（判据/档位/key 名/话术一字未改）**：
- 一条命令仍是唯一入口；父进程为**每一档起一个隔离子进程**（`subprocess.Popen` + `--_tier-child`），
  `wait(timeout=tier_seconds+15)`，超时 `taskkill /PID /T /F` + `psutil` 杀整棵树。
- 子进程：每一条读数**逐条原子落盘**到 `device-<id>.json`；整档硬截止 `--tier-seconds`（默认 150s）到点打栈、
  清 WebKit 子进程树、`exit 97`；判据跑完后先标 `final` 落盘，再按 `page → context → browser → playwright.stop`
  显式关闭，收尾加 8s 守卫（卡住就清子进程树并按已落盘读数 `os._exit(rc)`）；正常收尾后再扫一遍残留子进程。
- 父进程：每档结束、以及后台线程每 0.7s 合并写 `readings.json` / `readings.partial.json`；缺的 key 按
  `CHECK_NAMES` 补红（**保证 30 项不缩水**）；退出码 `0` 仅当「无红 且 所有子进程 rc==0」。
- 证据目录改落 `runs/W0-mb104/<tag>/`，不再写 `game/data/evidence/mb31-2026-12-13/`（旧证据只读）。

**实跑**：
```
python -X utf8 tools/gate/iphone_flow_probe.py --url "http://localhost:4268/?mode=classic" --tag mb104-webkit
```
结果（日志 `probe-iphone.log`，读数 `mb104-webkit/readings.json`）：
- `total=30 passed=30 failed=0 finished=true`；`tiers_done` 5 档齐（android360/android412/iphone390/iphone393/iphone430）
- `child_exits`：iphone393 rc0 12.1s · iphone390 rc0 11.8s · iphone430 rc0 11.8s · android360 rc0 11.3s · android412 rc0 11.6s
- 外层 `EXIT=0`，总耗时 **59s**（不再挂死；看门狗 420s 未触发）
- 每档 6 条判据沿用 MB31′ 口径：`dock_no_cover / dock_present_readout / vh_vs_visual / reload_restores / ledger_expand_sticks / no_pageerror`；老档 key 无后缀，其余 `key@<档位>`
- 截图 5 张：`mb104-webkit/<档位>-portrait.png`；每档另有 `device-<id>.json`（`final: true`）
- 旧证据目录 `game/data/evidence/mb31-2026-12-13/` 最新 mtime 停在 19:16:01（本批 20:10 之后未写入），`git status` 该目录干净

## 2. P1433/P1436 · 六档手机矩阵（mb104_mobilematrix_probe.py）

```
python -X utf8 tools/gate/mb104_mobilematrix_probe.py --url http://localhost:4268/ --out runs/W0-mb104/probe-matrix.json
```
Chromium headless，`is_mobile=True + has_touch=True + Android 14 Pixel 7 Mobile UA`（六档实测
`(pointer: coarse)=true`、`(hover: none)=true`；竖屏 3 档 `portraitMQ=true` 走底栏，横屏 3 档 `dockMode=strip` 走 `#phone-dock`）。
结果 JSON：`probe-matrix.json`（rc=1：横屏有红，**未放水**）；日志：`probe-matrix.log`；截图 18 张：`probe-shots/<档位>-{main,recipe,collection}.png`。

| 档位 | stage 满屏 | coarse/hover | doc 无横溢 | 七页签在视口且 ≥44 | 配方首开无横溢 | 全页签无横溢 | 图鉴无横溢 | 图例不裁切 | 手册 summary ≥43.5 | pageerror 0 | 合计 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 竖屏 360×740 | ✅ 360×740 | ✅ | ✅ 360 | ✅ 7 个 min 43.99×43.99 | ✅ 554/554 | ✅ | ✅ 554/554 | ✅ 4 行 0 截断（normal/visible） | ✅ 17 本 minH 44.62 | ✅ 0 | **10/10 PASS** |
| 竖屏 390×844 | ✅ | ✅ | ✅ 390 | ✅ min 43.99×43.99 | ✅ | ✅ | ✅ | ✅ normal/visible | ✅ minH 44.67 | ✅ 0 | **10/10 PASS** |
| 竖屏 412×915 | ✅ | ✅ | ✅ 412 | ✅ min 43.99×43.99 | ✅ | ✅ | ✅ | ✅ normal/visible | ✅ minH 44.71 | ✅ 0 | **10/10 PASS** |
| 横屏 844×390 | ✅ 844×390（scale 0.4362） | ✅ | ✅ 844 | ✅ 7 个 min 61.6×43.99 | ❌ mb 1498 vs 1494（+4），pane 1488 vs 1474 | ❌ recipe | ✅ 1494/1494 | ✅ 0 截断（但 nowrap/hidden/ellipsis，见下） | ❌ 17 本 minH **20.94** | ✅ 0 | **7/10 FAIL** |
| 横屏 667×375 | ✅ | ✅ | ✅ 667 | ✅ min 61.6×43.99 | ❌ mb 1500 vs 1494（+6），pane 1490 vs 1474 | ❌ recipe | ✅ | ✅ 同上 | ❌ minH **20.83** | ✅ 0 | **7/10 FAIL** |
| 横屏 740×360 | ✅（scale 0.3971） | ✅ | ✅ 740 | ✅ min 61.59×44 | ❌ mb 1502 vs 1494（+8），pane 1492 vs 1474 | ❌ recipe | ✅ | ✅ 同上 | ❌ minH **21.05** | ✅ 0 | **7/10 FAIL** |

**横屏 3 档的 3 条红是产品侧真实缺口（本批禁止改 `game/src/**`，只如实记录）**：
1. `recipe_first_open_no_overflow` / `all_tabs_no_modal_overflow`：配方**首开**时 `.modalbody` 横向溢出
   +4 / +6 / +8 布局像素（`.pane` 1488/1490/1492 vs 1474）；其它六个页签、以及再次切回配方均不溢。
2. `manual_summary_44`：横屏整弹窗被 `--stage-scale` 缩到约 0.40–0.44×，17 本手册 `summary` 屏幕高只有
   20.83–21.05 px（< 43.5 地板）。竖屏是 44.62–44.71。
3. **观察项（不算红）**：横屏图例 `.twhat` 是 `nowrap / overflow hidden / ellipsis`（竖屏专用 CSS 不生效），
   当前三条横屏宽度下 `scrollWidth == clientWidth`、**实际没截字**（4 行 0 截断、0 越界），所以
   `collection_legend_not_clipped` 判过；换行方式记在 JSON 的 `legend_style.wrap=false`。这是潜在风险
   （文案变长即截断），口径归产品的竖屏专用规则，需另行立项。

**口径说明**：七页签「≥44×44」允许 0.5px 取整容差（`TAB_MIN=43.5`，实测 43.99/44.0）；
手册 summary 地板直接 `from tap_floor import TOUCH_FLOOR` → `TOUCH_MIN_H=TOUCH_FLOOR[0]=43.5`
（与 `mobile_probe.py` 同一口径，不在探针里另写数字）。

## 3. 静态检查（新建 `game/tools/mb104-probes.test.ts`）

16 个用例，只读两份探针源码：
- `iphone_flow_probe.py`：五档不删（id/视口/dpr）、六条判据名不变且每档都调、老档 key 口径、
  子进程隔离 + `wait(timeout)` + `taskkill /T /F`、显式 `page/context/browser/close` + `pw.stop()` + 8s 守卫、
  `probe_watchdog.arm("iphone_flow")` + 硬截止 `exit 97`、逐条原子落盘（`os.replace`）、
  缺项按 `CHECK_NAMES` 补红（≥2 处）、证据落 `runs/W0-mb104/<tag>` 且路径里不再拼旧目录、
  退出码 `0` 仅当无红且无子进程非 0、固定打印「档位 N/5」。
- `mb104_mobilematrix_probe.py`：六档尺寸/id 齐、`is_mobile+has_touch+Mobile UA`、`pointer: coarse`/`hover: none` 断言、
  10 条 check id 齐、`pageerror` 监听、七页签清单、竖屏/横屏两种入口、`tap_floor.TOUCH_FLOOR` 口径、
  图例/配方/溢出判据、诚实 `DISCLAIMER` + `not_run` 清单、`rc=0` 仅当全过、watchdog、不写旧证据目录。

结果：`npx vitest run tools/mb104-probes.test.ts --no-file-parallelism` → **16 passed (16)**；`npx tsc --noEmit` → 通过。

## 4. 文件清单

| 文件 | 说明 |
|---|---|
| `tools/gate/iphone_flow_probe.py` | 修改：子进程隔离 + 逐条原子落盘 + 收尾守卫/清理 + `--out-dir` 改 `runs/W0-mb104/<tag>/` |
| `tools/gate/mb104_mobilematrix_probe.py` | 新增：六档手机矩阵探针（10 判据/档，默认 `--url http://localhost:4268/`） |
| `game/tools/mb104-probes.test.ts` | 新增：两份探针的静态检查（16 例） |
| `runs/W0-mb104/probe-report.md` | 本报告 |
| `runs/W0-mb104/probe-matrix.json` / `probe-matrix.log` | 矩阵读数 / 逐条日志（截图在 `probe-shots/`） |
| `runs/W0-mb104/probe-iphone.log` | WebKit 五档整轮日志（逐条读数在 `mb104-webkit/readings.json`、`device-*.json`、`*-portrait.png`） |
| `runs/W0-mb104/probe-static-test.log` | 静态检查 vitest 输出 |

**未改**：`game/src/**`、`game/index.html`、旧证据 `game/data/evidence/mb31-2026-12-13/`、其它 agent 的
`runs/W0-mb104/deep-*`、`cards-*`、`cook-*`、`assets-*` 文件；未 build / commit / deploy。

## 5. 复现命令（仓库根 `D:\项目\REA\REA\重构\老友粉店`）

```powershell
$env:PYTHONIOENCODING='utf-8'
# ① 六档矩阵（Chromium 模拟；横屏 3 档会 rc=1，是真实红）
python -X utf8 tools/gate/mb104_mobilematrix_probe.py --url http://localhost:4268/ --out runs/W0-mb104/probe-matrix.json *>&1 | Tee-Object runs/W0-mb104/probe-matrix.log
# ② WebKit 五档整轮（P1447：应为 rc=0、59s 左右、30/30）
python -X utf8 tools/gate/iphone_flow_probe.py --url "http://localhost:4268/?mode=classic" --tag mb104-webkit *>&1 | Tee-Object runs/W0-mb104/probe-iphone.log
# ③ 静态检查
cd game; npx vitest run tools/mb104-probes.test.ts --no-file-parallelism; npx tsc --noEmit
```

## 6. 仍 not_run / 下一步建议

- **not_run**：真机 iOS/Android、云真机、微信内置浏览器、输入法顶起、锁屏/切后台/内存回收（P1436）。
- 横屏三条红（配方首开 +4/+6/+8px 溢出、summary 20.8–21.1px、横屏图例 nowrap/ellipsis 潜在截断）
  属**产品源码**（`hud`/`classic-v5` 横屏 CSS 与 `--stage-scale` 口径），本批边界不许改；建议顺着
  P1433 的切片另开一条产品批，或在竖屏专用 CSS 之外补一份横屏的模态/手册规则。
