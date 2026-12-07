# fork32 · 批 MB11′ 次窗任务书（P805：WebKit 上量店铺与配方两屏）

> 你是这一批的**次窗**。主窗（`lead`）做 P801 + P802（把普查提升成 `tools/gate/tap_survey.py`，两层口径）。
> 你只做 **P805**：`tools/gate/ios_probe.py` 现在只覆盖 `hud / prefs / dayreport / 降级` 四屏，**店铺与配方面板没在 WebKit 上量过**。
> 开工起点：分支 `batch/survey-floor`，worktree `.agents\worktrees\fork32`，起点 `ed074b7`（批 MB10′ 收尾后的干净树）。

---

## 一、开工三读（不做就动手 = 违规）

```
1. D:\项目\REA\REA\重构\老友粉店\AGENTS.md            ← 规矩（技能、五门、数值纪律、坑）
2. D:\项目\REA\REA\重构\老友粉店\docs\ACCEPTANCE.md   ← 当期算什么算过关（第五节 P805 那条）
3. D:\项目\REA\REA\重构\老友粉店\.junshi\ledger.md 末 60 行
```

工作目录一律 `D:\项目\REA\REA\重构\老友粉店\.agents\worktrees\fork32`。

## 二、这条缺口的原文与判据

`docs/ACCEPTANCE.md:1114`：

> **P805**：WebKit 探针只覆盖 `hud / prefs / dayreport / 降级` 四屏，店铺与配方面板没在 WebKit 上量。
> **判据**：`ios_probe` 加 `shop` 与 `recipe` 两屏。
> **为什么现在不做**：WebKit 跑长页面慢（单轮 ~2 分钟），加两屏到 5 分钟。

**做完的标志（你自己要能指着读数说「到了」）**：

1. `tools/gate/ios_probe.py` 在 WebKit（iPhone 16 描述符 393×852）上**打开店铺面板**并扫完整个长页，输出一条判据 `tap_floor[shop]`，读数形如 `N 枚 · 不达标 0`；
2. 同样打开**配方面板**，输出 `tap_floor[recipe]`，`N 枚 · 不达标 0`；
3. 两屏都要**滚动扫**（店铺页约 17,000 CSS px 高，只看首屏等于没量），扫描步数与去重规则与本仓库 `tools/gate/mb10_probe.py` 的 `SCROLLER` / `violations()` 一致；
4. `python -X utf8 tools/gate/ios_probe.py --url http://localhost:4247/` 全绿（现在是 10 条，加两屏后应 ≥12 条）；
5. `tools/gate/mb11b_probe.py` 全 true（下面第六节给判据表）。

## 三、口径（照抄，不要自己发明）

- **楼层**：iPhone 是粗指针（`has_touch=True`、`is_mobile=True`）⇒ **高 ≥ 43.5、宽 ≥ 27.5 屏幕像素**（`ios_probe.py` 里已有 `tap_fail()`，直接用）。**不要**改成一刀切 44×44，也不要放宽到 24×24（那是鼠标口径，主窗会另做）。
- **只算视口内的元素**、先按可见性过滤（`display:none` / `visibility:hidden` / `[hidden]` 祖先）。
- **去重要按 `(cls, act, w, h, text)`**：滚动会把同一枚按钮采多次，不去重数字会虚高。
- **面板里的点击一律走 `pg.evaluate("… .click()")`**，不要用 Playwright 的 `pg.click()`：WebKit 上长页滚动 + 固定层（`#phone-dock` 在 strip 形态是 `position: fixed`）会报 `element intercepts pointer events` 或 `not stable`。这条在批 MB10′ 已经踩过两次。

## 四、文件所有权（**只许动这些**）

| 文件 | 你能做什么 |
| --- | --- |
| `tools/gate/ios_probe.py` | 加 `shop` / `recipe` 两屏：采集、滚动、判据、截图。**不许**改现有五项判据的含义，也不许改 `MEASURE` 里 `taps` 的口径（主窗的普查要与它可比）。 |
| `tools/gate/mb11b_probe.py` | 新建。你这一窗的探针（判据表见第六节）。 |
| `game/tools/mb11b.test.ts` | 新建。结构契约测试（`node:fs` 读源码，`tsconfig` 的 `include` 只有 `src`，所以必须放 `game/tools/`）。 |
| `docs/WebKit两屏MB11′-2026-12-07.md` | 新建。你的批文档。 |
| `game/data/evidence/mb11b-2026-12-07/` | 新建。你的证据（`ios_probe.json`、截图、`mb11b_probe/probe.json`）。 |
| `.junshi/handoff/fork32-DELIVER.md` | 新建。交付块（第九节格式）。 |

**禁止碰**：`game/src/**`（这一批一行代码都不改）、`game/src/ui/*.css`、`tools/gate/mb10*.py`、`tools/gate/mb9*.py`、`tools/gate/tap_survey.py`（主窗的新文件）、`tools/gate/mb11_probe.py`、`docs/ACCEPTANCE.md`、`.junshi/ledger.md`、`deploy/**`、`game/dist/**`、`game/public/sw.js`、`.gitignore`。

## 五、硬约束

1. **一行产品代码都不改** —— 这批只做「量得出来 + 量得准」。若你量出真缺陷（例如配方面板某枚按钮在 WebKit 上只有 22 高），**不要顺手改 CSS**，记成新缺口（从 **P807** 起）并在文档里写清判据。
2. **四种子不许你跑**（`probe:standin` 由主窗统一跑，避免并发把 CPU 抢走导致假红）。
3. **不许跑** `npm run -s build` / `eye_gate` / `ai_gate` / `playthrough_gate` / `framediff_probe` / `deploy-cli.ps1` —— 这些是主窗合并后的动作。
4. **端口只用 4247**（`npx vite --port 4247 --strictPort`，dev server）。4246 是主窗的 preview，**不许占**。
5. **不要 push、不要 commit 到 main**。在你的分支上 commit 即可。
6. WebKit 浏览器已装好（`python -X utf8 -m playwright install webkit` 已完成，`webkit-2287`）。若 `ios_probe.py` 起不来，先看是不是 `pw.webkit` 缺库，把原始报错贴进文档，不要改成 chromium 蒙过去。
7. 中文写文件一律用 `write` / `edit` 工具；**不要**用 `Set-Content -Encoding utf8`（会加 BOM）。一次性脚本落 `game/.tmp_*.py`（首行 `# -*- coding: utf-8 -*-`），运行 `python -X utf8`，**收尾时删掉**。

## 六、`mb11b_probe.py` 判据表（12–16 条，全 true 才算过）

**A 源码（4 条）**
- A1 `ios_probe_has_shop`：`ios_probe.py` 里有开店铺面板的调用（`[data-tab="shop"]`）且进了采集。
- A2 `ios_probe_has_recipe`：同上，`[data-tab="recipe"]`。
- A3 `ios_probe_scrolls_panels`：面板里调用了滚动（`scrollTop` 或 `SCROLLER` 等价物），且**步数有上限**（不许 `while True`）。
- A4 `ios_probe_floor_untouched`：`tap_fail()` 的阈值仍是 43.5 / 27.5（正则读源码），没有被顺手改成 44/44 或 24/24。

**B 行为（1 条）**
- B1 `mb11b_tests_green`：真跑 `npx.cmd vitest run --no-file-parallelism tools/mb11b.test.ts`，`passed ≥ 3` 且 exit 0。

**C 运行时（4–6 条，全部在 WebKit 上）**
- C1 `webkit_shop_tap_floor`：`tap_floor[shop]` 不达标 0，读数里要报「采到多少枚」。
- C2 `webkit_recipe_tap_floor`：`tap_floor[recipe]` 不达标 0。
- C3 `webkit_shop_scrolled`：店铺那一屏采到的元素数 **≥ 首屏数的 1.6 倍**（证明真的滚了；首屏数与滚动后都要写进 JSON）。
- C4 `webkit_recipe_scrolled`：同 C3，配方页比值门槛 1.3。
- C5 `webkit_no_new_pageerror`：整轮 `console error` 只有 `/laoyou-api/` 404 那一类（白名单按 `m.location["url"]` 判，别按文本）。
- C6（可选）`webkit_screens_shot`：每屏至少一张截图落在证据目录。

**D 判别力（2 条，必须有）**
- D1 `discriminative_shop_floor`：往页面注入 `.pane button{min-height:0 !important}` 后在店铺屏复采 ⇒ 不达标数 **≥ 8**（证明你的采集真的能抓到小元素，而不是永远 0）。
- D2 `discriminative_recipe_floor`：注入 `[data-sliders] input[type="range"]{height:2px !important}`（或等价）后在配方屏复采 ⇒ 不达标数 **≥ 1**。
  > 判别力的纪律（批 MB6′ 的 P757）：**注入的必须是那个病**。若注入后读数一点没变，说明你注错了对象，先修注入再报绿。

**E 自证（1 条）**
- E1 `probe_json_written`：`probe.json` 落盘且含 `ok` / `fail` / `detail` 三个键。

## 七、七条坑（都是这个仓库踩过的）

1. `python -X utf8 -c "…中文…"` 在 PowerShell 里必坏 ⇒ 落 `.py` 再跑。
2. `Get-Content` 默认按 GBK 读中文文件会显示乱码，**不代表文件坏了**；要看内容用 `read` 工具或 python。
3. WebKit 的 `pg.click()` 在长页 + 固定层下会 `intercepts pointer events` / `not stable` ⇒ 一律 `pg.evaluate("… .click()")`。
4. 面板打开后 `document.querySelectorAll` 会同时命中「隐藏的旧 pane」⇒ 采集前过滤 `[hidden]` 祖先（`ios_probe.py` 已有，别删）。
5. 滚动容器不止一个（`.modalbody` / `.pane` / 配方左列 `.rgrid`）⇒ 取「可滚且高度最大」的那个，滚动前先确认 `scrollHeight > clientHeight + 4`。
6. WebKit 一轮 2 分钟起，加两屏会到 4–5 分钟：`sync_playwright()` 里复用同一个 browser，**别每屏重启**；超时按 20 分钟给自己留余量。
7. 修改后用 `npx tsc --noEmit` 只在你动了 TS 时才需要（本批多半只动 Python + 新建测试）。

## 八、必跑命令（在你的 worktree 里）

```powershell
cd D:\项目\REA\REA\重构\老友粉店\.agents\worktrees\fork32\game
npx.cmd vite --port 4247 --strictPort            # 另开一个终端，保持运行
# 然后在仓库根：
cd D:\项目\REA\REA\重构\老友粉店\.agents\worktrees\fork32
python -X utf8 tools\gate\ios_probe.py --url http://localhost:4247/
python -X utf8 tools\gate\mb11b_probe.py --url http://localhost:4247/
cd game; npx.cmd vitest run --no-file-parallelism tools/mb11b.test.ts
cd ..; npx.cmd --prefix game tsc --noEmit -p game    # 仅当你动了 TS
```

## 九、交付块（`.junshi/handoff/fork32-DELIVER.md`，九格）

| 格 | 写什么 |
| --- | --- |
| 1 分支与 commit | 分支名 + commit SHA（一条或多条） |
| 2 改了什么文件 | 逐个列，含新建 |
| 3 判据读数 | 每条判据一行：名字 + 读数（`tap_floor[shop] 214 枚 · 不达标 0` 这种） |
| 4 改前 vs 改后 | 这一批不改产品代码，所以写「改前：店铺/配方没在 WebKit 上量过（无读数）；改后：…」 |
| 5 判别力 | D1/D2 的注入与读数变化，两个数都要报 |
| 6 新缺口 | P807 起，一条一行：号 + 一句话 + 判据 + 为什么现在不做 |
| 7 最容易被合并冲回去的两处 | 具体到行/规则，并说明「冲回去之后哪条判据会变绿/变红」 |
| 8 没做完的事 | 有就写，不许含糊（「配方面板横滑那排没量到」这种要写清） |
| 9 复现命令 | 别人照抄就能重跑的最小命令集 |

## 十、为什么这值得一批

P788 那轮普查把「点得中」这条线第一次量清楚了，但**只在 Chromium 上量**。Safari 的排版引擎对 `min-height`、flex 收缩、`input[type=range]` 的默认样式处理都不一样 —— 老板真机上点不中，往往就出在这类差异上。P805 是把「触屏地板」这条线从「Chromium 上对」推到「WebKit 上也对」，而 P801/P802 是把普查本身变成仓库工具（主窗做）。三件事合起来，下一批才敢说「全站热区已经量过一轮」。
