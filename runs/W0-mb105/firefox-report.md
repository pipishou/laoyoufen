# MB105′ · Firefox 引擎覆盖报告（P1433/P1436）

- 日期：2026-12-29
- 仓库：`D:\项目\REA\REA\重构\老友粉店`
- 分支/基线：`main`，基线 `HEAD 7a183320`（本批未 commit；工作区同时存在其它副窗的改动，本报告只统计本窗文件）
- 范围：只做 Firefox 引擎覆盖与探针适配；未改产品 UI、未改 `docs/ACCEPTANCE.md` 或 `.junshi/ledger.md`，未 build/commit/deploy，未委派子智能体。

## 结论（最终状态，22:53 更新）

**Firefox 引擎现在能真实启动并跑完五档；两次全五档复跑都是 30 项 · 29 过 · 1 红，仍未到 30/30。剩余 1 红是真实的产品面板重画缺陷，不是 Firefox 启动/布局差异，也没有放宽任何判据或阈值来掩盖它。**

- 两次复跑的失败档不同：第 1 次 `ledger_expand_sticks@android360`（滚到 195 → 500 ms 后 scrollTop 0，滚动节点已是新节点）；第 2 次 `ledger_expand_sticks@iphone393`（滚到 141 → 500 ms 后 scrollTop 0，滚动节点已是新节点）。W0 之前的 run3/run4 也是同一现象（分别红在 android360 / iphone390）。
- 根因：营业中账本面板仍在按分钟刷新；只要账本重画 key 里的任一字段变化（实测 `monthLost` 0→1，后续还有 `monthRevenue`、`cash` 等），`game/src/ui/panels.ts:619-623` 就把整个 `body.innerHTML` 替换掉，`[data-evlog-scroll]` 容器被替换、其 `scrollTop` 回到 0。展开状态 `moreShown` 在内存里、行数仍是 7，所以只有内部滚动位置丢了。
- 500 ms 窗口是否撞上这次重画取决于时序（存档重载后的分钟相位 / 首笔流失或进账落在哪一刻），因此同一档单跑可能过、全跑随机某一档红。诊断脚本在同样 500 ms 判据下自然复现到 1 次失败：`diag-ledger-iphone390-natural.json` 第 8 次。
- 最小修复建议见下文；**按约定没有改产品文件**。探针只增加了不改判定的「滚动节点是否仍是同一个」诊断标记，等待仍是 500 ms，通过条件 `abs(scrollTop - target) <= 2` 原样未动。
- 默认 WebKit 冒烟保持：单档 iphone390 6/6；默认全五档 30/30（iphone393 收尾走了超过 8s 的清理路径，读数已落盘、退出码 0，见下）。

## 运行环境与探针命令

- Firefox 可执行文件（W0 安装）：`D:\项目\自媒体工具\easel\.playwright-browsers\firefox-1522\firefox\firefox.exe`，实测 `Mozilla Firefox 150.0.2`。
- dev server：`http://localhost:4274/?mode=classic`，由 W0 的 Vite 进程占用（本窗复用，**没有停止 W0 的进程**；本窗第一轮自己启动的 4274 进程早已停止）。
- 探针：`tools/gate/iphone_flow_probe.py`，五档 `iphone393 / iphone390 / iphone430 / android360 / android412`，每档 6 项。

Firefox 全五档复跑（两次）：

```powershell
cd D:\项目\REA\REA\重构\老友粉店
python -X utf8 tools/gate/iphone_flow_probe.py `
  --url "http://localhost:4274/?mode=classic" `
  --engine firefox `
  --tag firefox-followup-1 `
  --out-dir "runs/W0-mb105/firefox-followup-1" *> runs\W0-mb105\firefox-followup-1.log
# 第二次只换 --tag / --out-dir 为 firefox-followup-2
```

默认 WebKit 冒烟（不传 `--engine`，走默认 webkit）：

```powershell
python -X utf8 tools/gate/iphone_flow_probe.py `
  --url "http://localhost:4274/?mode=classic" `
  --only iphone390 `
  --tag webkit-followup-iphone390 `
  --out-dir "runs/W0-mb105/webkit-followup-iphone390"

python -X utf8 tools/gate/iphone_flow_probe.py `
  --url "http://localhost:4274/?mode=classic" `
  --tag webkit-followup-all `
  --out-dir "runs/W0-mb105/webkit-followup-all"
```

## 五档结果

### Firefox 两次全五档复跑

| 轮次 | 结果 | 失败档 / 项 | 原始读数与日志 |
| --- | --- | --- | --- |
| followup-1 | **29/30**，exit 1，五档子进程全部完成 | `ledger_expand_sticks@android360`：滚到 195（可滚 195）→ scrollTop 0；`不弹回=False，滚动节点仍是同一个=False` | `runs/W0-mb105/firefox-followup-1/readings.json`、`runs/W0-mb105/firefox-followup-1.log` |
| followup-2 | **29/30**，exit 1，五档子进程全部完成 | `ledger_expand_sticks@iphone393`：滚到 141（可滚 141）→ scrollTop 0；`不弹回=False，滚动节点仍是同一个=False` | `runs/W0-mb105/firefox-followup-2/readings.json`、`runs/W0-mb105/firefox-followup-2.log` |

逐档：

| 档位 | followup-1 | followup-2 | 备注 |
| --- | --- | --- | --- |
| iphone393（393×844） | 6/6 | 5/6（ledger 红） | 失败细节同上 |
| iphone390（390×844） | 6/6 | 6/6 | 两次绿；lead 转述的 W0 run4 红在 iphone390 |
| iphone430（430×932） | 6/6 | 6/6 | 两次绿 |
| android360（360×800） | 5/6（ledger 红） | 6/6 | 失败细节同上；W0 run3 也红在这档 |
| android412（412×915） | 6/6 | 6/6 | 两次绿 |
| 合计 | **29/30** | **29/30** | 其余 29 项全部通过 |

- 两次复跑的每档都有 PNG 落盘（各 5 张），`readings.json` 中 `engine=firefox`、`finished=true`、`tiers_done` 五档齐全、`failed=1`。
- 历史 W0 证据（非本窗重跑）：`runs/W0-mb105/firefox-run3/readings.json` 29/30，红 `android360`；`runs/W0-mb105/firefox-run4/readings.json` 29/30，红 `iphone390`；日志分别为 `firefox-probe3.log` / `firefox-probe4.log`。

### 默认 WebKit 冒烟（确认默认行为未变）

| 运行 | 结果 | 证据 |
| --- | --- | --- |
| 单档 `--only iphone390`，默认 webkit | **6/6**，exit 0，engine=webkit | `runs/W0-mb105/webkit-followup-iphone390/readings.json`、`webkit-followup-iphone390.log` |
| 全五档，默认 webkit | **30/30**，exit 0，engine=webkit | `runs/W0-mb105/webkit-followup-all/readings.json`、`webkit-followup-all.log` |

- 全五档 WebKit 中 iphone393 子进程日志出现：`收尾（page/context/browser/stop）超过 8s → 清 WebKit 子进程树，按已落盘读数 exit 0`，随后 `Browser.close: Connection closed while reading from the driver`（被忽略）。这是**既有收尾清理路径**（非判据失败）；该档 6 项读数已经落盘且全过，整轮仍 exit 0。其余 4 档正常收尾。
- 探针首轮在 Firefox 可执行文件缺失时的 30 红记录已作历史保留：`runs/W0-mb105/firefox-run/readings.json`、`firefox-probe.log`；那是环境未就位时的如实失败，不代表当前 Firefox 结果。

## 根因证据（产品面板重画，不是 Firefox 布局问题）

### 代码链路

1. `game/src/sim/state.ts:1544-1553`：`tickMinute(state)` 只在 `finished / arena / dayReport / events.pending / phase !== "open"` 时返回 false；**账本面板打开本身不会停表**。`advanceMinute`（`state.ts:1337-1360`）在每分钟调用 `tickCustomers`、`tickEvents`。
2. `game/src/main.ts:1552-1575`：`onMinute` 在 `tickMinute(state)` 返回 true 后调用 `refresh()`；`refresh()`（`main.ts:1514-1540`）会调用 `panels.render(state, score)`，无论当前是否停在账本页签。
3. `game/src/ui/panels.ts:612-616`：账本缓存 key 包含 `Math.floor(s.cash / 100)`、`s.monthRevenue`、`s.monthWages`、`s.monthServed`、**`s.monthLost`**、`offBook` 等营业中的高频变化量。
4. `game/src/ui/panels.ts:619-623`：`if (keys[current] !== key) { keys[current] = key; body.innerHTML = html; applyPendingAnchor(); }`。`body.innerHTML` 整块替换会把账本里的 `[data-evlog-scroll]` 容器一起换掉；`applyPendingAnchor()` 只恢复显式锚点，不恢复账本内部滚动。新容器 `scrollTop` 初始为 0。
5. `game/src/ui/panels/ledger.ts:469-536`：展开后 `rows` 仍是 7 行，`moreShown` 在模块内存里仍为 true，所以「行数 5→7、展开键仍是收起」都还在；被清掉的只有滚动容器的滚动位置。

### 诊断脚本（只读产品，不改判定）

- 脚本：`runs/W0-mb105/diag_ledger_firefox.py`，复用 `iphone_flow_probe` 的 Firefox 启动、上下文参数、`enter`/`SEED_LOG`/`READ_LEDGER`/点击逻辑，复刻同样 500 ms 判定；额外每 20 ms 采样 `window.__laoyou.state` 与账本面板 DOM，拦截 `[data-body="ledger"]` 的 `innerHTML` 写入，记录 MutationObserver 与标记点（`t` 为注入脚本后的毫秒数）。
- **长等实验** `diag-ledger-iphone390-224213.json`：2362 ms 滚到 151，2881 ms（+500ms）仍 151（单看 500ms 是 pass）；之后 t≈5377 ms 发生 `ledger` 的 `innerHTML` 重写（2961→2959 字符、仍含 7 行与 `data-evlog-scroll`），节点身份失效；t=5383 ms 的采样为 `flowMinute 6→7`、`monthLost 0→1`、`scrollTop 151→0`、`elSame true→false`。后续 7379/8378/9385/12381 ms 又在 `monthRevenue / monthServed / cash` 变化时重画。
- **自然 500 ms 失败复现** `diag-ledger-iphone390-natural.json` 第 8 次（10 次里 1 次失败、9 次通过，说明是时序命中而非固定档位）：t=2344 ms 滚到 151（`flowMinute=3`，`monthLost=0`，节点仍是原节点）；t=2372 ms 账本 `innerHTML` 被重写；t=2386 ms 采样 `flowMinute=4`、`monthLost 0→1`、`scrollTop 151→0`、`elSame true→false`；500 ms 标记 t=2865 ms 读到 scrollTop 0，`pass=False, stuck=False`；`pageerror` 为空。其余 9 次在同一脚本下均通过且 500 ms 内无 key 变化。
- 失败时页面没有 JS 报错、7 行数据和展开键都正常，说明不是 Firefox 滚动容器本身不工作，而是 DOM 被产品逻辑替换。WebKit 若在同一 500 ms 窗口内撞到 `monthLost/monthRevenue/cash` 变化，同样会被清掉；Firefox 下因分钟相位/重载存档时机不同更容易在本次探针窗口命中。

## 探针改动（不掩盖问题）

文件：`tools/gate/iphone_flow_probe.py`（本轮首次交付时已加 `--engine webkit|firefox`；本轮 follow-up 只追加诊断）

- `READ_LEDGER` 新增只读字段 `stickMarker`：读取 `[data-evlog-scroll]` 上探针自己写入的 `data-probe-scroll-stick="1"`。
- 设置滚动位置时同时给容器打该标记（只加一个 data 属性，不参与产品逻辑、不改变布局/滚动）；500 ms 后 `l3.stickMarker` 为 false 表示旧滚动节点已经被替换。
- 失败/通过细节字符串追加：`滚动节点仍是同一个=True/False`。**等待仍是 `pg.wait_for_timeout(500)`，`stuck = abs(got - target) <= 2`，`ok = seeded > 0 and rows 增加 and stuck` 全部原样未改**；没有重试、没有加等待、没有放宽阈值。
- 默认 `--engine` 仍为 `webkit`；`_launch_browser`、子进程透传、watchdog、收尾清理与默认证据路径未变。

### 是否改默认行为

**否**：不传 `--engine` 仍走 WebKit，`readings.json` 的引擎元字段、默认证据路径和所有判据/退出码不变；WebKit 单档 6/6 与全五档 30/30 已实测保持。

## 最小修复建议（产品文件未改，供 W0 排批）

在 `game/src/ui/panels.ts:619-623` 重画时保留账本内部滚动容器的滚动位置（最小侵入，不改变 key 逻辑）：

1. `body.innerHTML = html` 之前，若当前是 `ledger` 且 `body.querySelector('[data-evlog-scroll]')` 存在，记下 `const oldScroll = el.scrollTop`（可同时记旧元素引用）。
2. `body.innerHTML = html; applyPendingAnchor();` 之后，取新的 `[data-evlog-scroll]`，若存在则 `newEl.scrollTop = Math.min(oldScroll, Math.max(0, newEl.scrollHeight - newEl.clientHeight))`。
3. 仅在「同一面板已打开、旧滚动容器存在」时恢复；点击展开/收起使容器从无到有或行数大改时 `oldScroll` 为 0，不会误恢复；新面板、切页签的首帧也不受影响。
4. 补一条产品回归测试：账本展开 7 行后滚到底，再改 `monthLost` 或 `monthRevenue` 并刷新/渲染，断言 `scrollTop` 不回 0、容器仍可滚。

替代方案是把账本轮询里的高频数字改成原位文本更新（不整块 `innerHTML` 替换），但对现有渲染结构改动更大；建议先用上面的滚动位置恢复。

## 测试与类型检查（follow-up 后复跑）

```powershell
cd game
npx vitest run tools/mb105-browser.test.ts tools/mb104-probes.test.ts
# Test Files  2 passed (2)
# Tests       20 passed (20)   （mb105-browser 4 + mb104-probes 16）
npx tsc --noEmit
# exit 0，无输出
```

`game/tools/mb105-browser.test.ts` 仍为 4 例：真实调用 Python 解析器验证 `--engine` 默认值/显式 Firefox/非法值 exit 2、默认 WebKit 分支与路径、Firefox 复用现有父子进程/watchdog/清理链路、`_context_args` 仅对 Firefox 去掉 `is_mobile` 且不改原设备表。

## 本窗新增/修改文件

- 修改：`tools/gate/iphone_flow_probe.py`（首轮 `--engine` 适配；follow-up 增加 `stickMarker` 诊断字段与细节串，不改判定）
- 新增：`game/tools/mb105-browser.test.ts`（4 例）
- 报告：`runs/W0-mb105/firefox-report.md`（本文件）
- 诊断：`runs/W0-mb105/diag_ledger_firefox.py`、`runs/W0-mb105/diag-ledger-iphone390-223959.json`、`diag-ledger-iphone390-224213.json`、`diag-ledger-iphone390-natural.json`
- follow-up 证据：`runs/W0-mb105/firefox-followup-1/`、`firefox-followup-1.log`、`firefox-followup-2/`、`firefox-followup-2.log`、`webkit-followup-iphone390/`、`webkit-followup-iphone390.log`、`webkit-followup-all/`、`webkit-followup-all.log`
- 首轮历史证据：`runs/W0-mb105/firefox-run/`、`firefox-probe.log`、`webkit-smoke/`、`webkit-smoke.log`、`firefox-vite-4274.out.log`、`firefox-vite-4274.err.log`、`firefox-vite-4274.pid`

未触碰其它副窗的 `game/src/ui/classic-v5-deep.css`、`game/src/ui/panels/contest.ts`、`game/tools/mb105-deep.test.ts` 及他人的证据文件；未改产品源码。

## 剩余缺口

1. **Firefox 30/30 仍缺**：不是引擎覆盖缺口，而是被 `ledger_expand_sticks` 的产品重画缺陷挡着；两次复跑 29/30、W0 两次 29/30，未能达到全绿。修复 `panels.ts` 的滚动保持后需重跑五档确认 30/30。
2. **产品缺陷未修**：`ledger_expand_sticks` 在账本打开且营业继续时可能被整块重画清掉内部滚动；本轮按边界只上报，未改 `game/src/ui/panels.ts`。建议 W0 另开最小修复批并加回归测试。
3. **Firefox 上下文差异**：Playwright Firefox 不支持 `is_mobile`，探针仅对 Firefox 去掉该选项；结果代表 Playwright Firefox 的 viewport/DPR/touch/UA 本机模拟，不等同真实移动版 Firefox，也不等同 WebKit/Safari。
4. **真机/真实环境仍未验**：真机 iOS/Android、云真机、真实 Safari、微信内置浏览器、输入法顶起、锁屏/切后台、真实双指缩放等均未覆盖。
