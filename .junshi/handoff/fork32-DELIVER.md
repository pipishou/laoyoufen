# 批 MB11′（次窗）交付块 · P805 WebKit 两屏

> 分支 `batch/survey-floor` · worktree `fork32` · 起点 `ed074b7` · 2026-12-07
> 范围：`tools/gate/ios_probe.py` 加 `shop` 与 `recipe` 两屏；新建 `tools/gate/mb11b_probe.py`、`game/tools/mb11b.test.ts`、批文档。
> **产品代码一行未改**（`game/src/**` 全只读）。

---

## 1. 改了什么（逐文件，带行号）

| 文件 | 改动 |
| --- | --- |
| `tools/gate/ios_probe.py`（339 → 356 行） | 新增常量 `FLOOR_TOUCH=(44.0,28.0)`、`TOL=0.5`、`SCROLL_MAX_STEPS=40`；新增 `COLLECT_PANEL`（采集收在 `.modal:not([hidden])` 内，每行带 `tag`）、`SCROLL_PANEL`（滚 `.modalbody`，`step=max(120, round(ch*0.85))`）、`dedupe`（键 `(tag,cls,act,w,h,text)`）、`scan_panel(pg, tab, shot_path)`（开页签 → `scrollTop=0` → 首屏截图 → 循环采集/滚动 → `atBottom` 早停）、`js_click`、`close_panel`、`console_row`、`--out-dir`；主流程插入 shop / recipe 两屏与 `tap_floor[shop]` / `tap_floor[recipe]` 两条判据；docstring 把「`pg.click()` 在这里不可用」改成「真点击」（结构测试要求 `pg.click(` 出现 0 次） |
| `tools/gate/mb11b_probe.py`（新建，258 行） | 14 条判据：A1–A4 源码、B1 真跑 vitest、C1–C6 WebKit 运行时（复用 `ios_probe`）、D1–D2 两条判别力（`add_style_tag` 注入后重扫）、E1 `probe.json` 自证；`--skip-ios` 复用上一轮 json |
| `game/tools/mb11b.test.ts`（新建，5 例） | 两屏都调 `scan_panel`；`for key in ("shop","recipe")` 与 `tap_floor[{key}]`；`SCROLL_MAX_STEPS` ∈ (0,60] 且被 `range()` 使用 + `atBottom` 早停 + `scrollTop = 0`；`def js_click` 且源码 `pg.click(` 为 0；去重键含 `tag` 且采集收在 modal 内；probe 侧复用 `base.*` 六处 |
| `docs/WebKit两屏MB11′-2026-12-07.md`（新建） | 十一节：取证有什么/没什么 → 扫页三纪律 → 判据表 → 读数 → 判别力 → 清单 → 新缺口 P811–P816 → 复现命令 → 最易被冲回去两处 → 没做完的事 → 给老板一句话 |
| `game/data/evidence/mb11b-2026-12-07/` | `ios_probe/`（`01…04`、`05-webkit-shop.png`、`06-webkit-recipe.png`、`ios_probe.json`）+ `mb11b_probe/`（`probe.json`、`red-shop.png`、`red-recipe.png`） |

---

## 2. 判据逐条读数（14/14 true）

- A1 `ios_probe_has_shop` ✓ · 循环 + 判据 + 截图名齐
- A2 `ios_probe_has_recipe` ✓ · 同上
- A3 `ios_probe_scrolls_panels` ✓ · 上限 40 · `range()` 有用 · 到底早停 True · 每屏归零 True
- A4 `ios_probe_floor_untouched` ✓ · 粗指针口径 `(43.5, 27.5)`（没被改成一刀切 44，也没退回鼠标 24）
- B1 `mb11b_tests_green` ✓ · **5 passed** · rc=0
- C1 `webkit_shop_tap_floor` ✓ · **93 枚 · 不达标 0**
- C2 `webkit_recipe_tap_floor` ✓ · **45 枚 · 不达标 0**
- C3 `webkit_shop_scrolled` ✓ · 首屏 **8** → 滚完 **93（11.62×**，门槛 1.6）· 滚 **32 步** · 到底 True
- C4 `webkit_recipe_scrolled` ✓ · 首屏 **17** → 滚完 **45（2.65×**，门槛 1.3）· 滚 **8 步** · 到底 True
- C5 `webkit_no_new_pageerror` ✓ · console error **0 条**
- C6 `webkit_screens_shot` ✓ · `05` 108,127 B · `06` 60,321 B
- D1 `discriminative_shop_floor` ✓ · 摘掉 `.pane button` 地板 ⇒ 不达标 **58 条**（门槛 ≥8），例 `button[data-act="buildexpand"]`「¥12,000」**62.7×24.6**
- D2 `discriminative_recipe_floor` ✓ · 滑杆压到 2 px ⇒ 不达标 **1 条**（门槛 ≥1），`input:range` **87.6×1.4**（原 44 高）
- E1 `probe_json_written` ✓ · `probe.json` 三键齐，readings `['console','inject-recipe','inject-shop','ios_probe']`

`ios_probe` 自身 **12/12 true**：`tap_floor[hud] 21/0`、`[prefs] 33/0`、`[dayreport] 22/0`、`[reduced] 21/0`、`[shop] 93/0 · 32 步`、`[recipe] 45/0 · 8 步`；胶囊 152.8×44、`bar 190/190`、打烊单三件重叠 16.4/18.4 高 48.8、`animation-timeline/dvh/env(safe-area)` 全 True。

两屏最小尺寸：shop `minH 44.0 / minW 34.6`（`¥80` 的 `buybowl`）、recipe `minH 44.0 / minW 44.0`。
面板几何：`shop .modalbody sh 28,069 / ch 1,003`、`recipe sh 6,869 / ch 928`；shop `.pane` 实测 **19,138 CSS px 高**。

**一刀切 44×44 的代价**：shop 93 枚按 `h<44 || w<44` 会报 **11 条**不达标（全是「高 44、宽 34.6–42」的价格钮），按粗指针口径 0 条 —— 这就是两层口径（P802）的价值。

---

## 3. 门

| 门 | 读数 |
| --- | --- |
| `npx.cmd tsc --noEmit` | **exit 0** |
| `npx.cmd vitest run --no-file-parallelism tools/mb11b.test.ts` | **5 passed** |
| `python -X utf8 tools\gate\ios_probe.py --url http://localhost:4247/ --out-dir …\ios_probe` | **12/12 true** |
| `python -X utf8 tools\gate\mb11b_probe.py --url http://localhost:4247/` | **14/14 true**（约 50 秒） |
| `--skip-ios` 复跑 | 14/14（约 23 秒） |
| 未跑（按任务书由主窗统一跑） | build / eye_gate / ai_gate / playthrough / framediff / deploy / 替身四种子 |

---

## 4. 两条判别力（逐字）

| 判据 | 基线 | 注入后 |
| --- | --- | --- |
| D1 `discriminative_shop_floor` | 93 枚 · 不达标 **0** | 摘 `.pane button` 地板 ⇒ 不达标 **58**，例 `button[data-act="buildexpand"]` ¥12,000 **62.7×24.6** |
| D2 `discriminative_recipe_floor` | 45 枚 · 不达标 **0** | 滑杆 `height:2px` ⇒ 不达标 **1**，`input:range` **87.6×1.4** |

两次注入都真起 WebKit context、真注入、真重扫；撤销后 `ios_probe` 复跑仍是 0 条不达标。

---

## 5. 新缺口（P811–P816）

- **P811** 店铺屏最窄可点钮 34.6 px 宽（`¥80` 的 `buybowl`）：判据 = 真机录屏点 20 次不误触，或价格钮改整行可点；不做原因 = 只有真机能判，改布局要动 `shop.ts`（本批只读）。
- **P812** 去重键合并同尺寸控件 ⇒ 报类数（93）不报实例数（300+）：判据 = 每枚有稳定 id 后按实例数报且不达标 0；不做原因 = 加 id 属产品代码。
- **P813** 只量 iPhone 16 一档，320 宽与横屏未跑：判据 = 加 320 档 WebKit 描述符后两屏仍 0；不做原因 = 设备描述符要另装/手改 viewport，与 Chromium 三档对齐时一起做。
- **P814** 15 枚滑杆被去重成 1 类，D2 只报 1 条：判据 = 按 `data-key` 分组逐枚报；不做原因 = 同上。
- **P815** console 白名单只按 `/laoyou-api/` 放行：判据 = 改成已知资源清单 + 忽略原因；不做原因 = 现在无第三方资源。
- **P816** `ios_probe` 无 `--headed` / `--trace`：判据 = 加 `--trace` 存包并可复现失败；不做原因 = 加开关要配套清理策略。

---

## 6. 最容易被合并冲回去的两处

1. **`scan_panel` 里 `b.scrollTop = 0` 那三行**（`ios_probe.py`，`js_click` 开页签之后）。删掉后配方屏从上一页签的位置起扫，`webkit_recipe_scrolled` 从 2.65× 掉到 0.0×（判红）。守它的是 `game/tools/mb11b.test.ts` 的「切页签后必须归零」。
2. **`SCROLL_MAX_STEPS = 40`**。改回 10，店铺屏 28,069 px 只扫到 8,020 就以为到底，`webkit_shop_scrolled` 归零 + `到底 False`。守它的是结构测试「步数上限落在 (0,60] 且被 `range()` 使用」。

附带：采集范围必须留在 `.modal:not([hidden])` 内 —— 删掉 `const modal` 改用 `document`，店铺屏会重新混进 HUD 控件（93 → 100+），而判据**仍然是绿的**（"绿着错"），所以测试里也钉了这一条。

---

## 7. 没做完的事

- 只跑 iPhone 16 一档（P813）：320 宽、667×375 横屏在 WebKit 里没量过。
- 报类数不报实例数（P812）：93 枚 ≠ 店铺页只有 93 个可点元素。
- 滑杆被合成 1 类（P814），D2 只有 1 条读数，看不出是哪一根。
- 未改任何产品代码：P811 的 34.6 px 宽钮按现口径判绿，是否改布局等老板真机意见。
- 未跑 build / eye / ai / playthrough / framediff / deploy / 替身（主窗统一跑）。

---

## 8. 复现命令

```powershell
cd D:\项目\REA\REA\重构\老友粉店\.agents\worktrees\fork32\game
npx.cmd vite --port 4247 --strictPort          # 本批禁 build，无 dist
npx.cmd vitest run --no-file-parallelism tools/mb11b.test.ts   # 5 passed
npx.cmd tsc --noEmit                                            # exit 0
cd ..
python -X utf8 tools\gate\ios_probe.py --url http://localhost:4247/ --out-dir game\data\evidence\mb11b-2026-12-07\ios_probe
python -X utf8 tools\gate\mb11b_probe.py --url http://localhost:4247/
```

---

## 9. commit

- commit：`08b87bf`（`test(gate): batch MB11′ (次窗) - iOS 探针加店铺与配方两屏（P805）`）
- 分支 `batch/survey-floor`，**未 push**，未碰 main
- `git status` 只剩未跟踪的 `.junshi/handoff/fork32-DELIVER.md`（任务书同目录，未跟踪属正常）
