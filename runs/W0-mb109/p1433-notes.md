# MB109′ · P1433 手机竖屏画布版式 + 像素整数缩放（notes）

> 分支/基线：main 干净 4a7413c8。本批只写新模块 / 测试 / 探针 / notes，不改 sim、不改 hud.ts、不 build、不 commit、不 deploy。
> preview（http://localhost:4277/）是旧构建：本批改动需 W0 重建后才会原生生效。下文「预演」是用探针 `--inject-css` 在页面里只读注入 classic-v5.css 的开关规则 + 手写 `data-pixel-fit` 得到的，**不是**构建后实测。

## 1. 改了什么

| 文件 | 类型 | 内容 |
| --- | --- | --- |
| `game/src/ui/pixelScale.ts` | 新增（纯函数，无 DOM/无副作用） | `parsePixelFitParam(search)` 解析 `?pixelFit=contain\|half\|integer`（其它值/缺省 → `default`）；`containFit / coverFit / halfStepFloor / integerScaleSteps / halfScaleSteps`；`classifyPixelScale(scale)`（`integer` / `half` / `fractional`，容差 0.002）；`fitScaleLabel(scale, {fallback})` 给出「0.5×（精确半倍）」「0.5417×（contain 非整数；向下最近半倍档 0.5×）」「…；无 ≥1× 整数档，保持 contain」这类如实标注；`planPixelScale(srcW, srcH, boxW, boxH, mode)` → `{mode, fit, scale, snapped, kind, label}`。 |
| `game/src/ui/viewport.ts` | 改 6 行 | `initViewport` 内 `const pixelFit = parsePixelFitParam(window.location.search); if (pixelFit !== "default") root.dataset.pixelFit = pixelFit;`。**默认不写属性**。未动 `stageSizeOf` 的 576 逻辑宽、未动 `--stage-*` 计算。 |
| `game/src/ui/classic-v5.css` | 文件末尾**追加**开关块（带注释） | 默认规则一行未改。新增：`html[data-classic-skin="v5"][data-stage="portrait"][data-pixel-fit="contain"] #game canvas { object-fit: contain !important; object-position: center top !important; }` 与 `…[data-pixel-fit="half"] #hud > .classic-v5-bg { inset: 0 auto auto 0 !important; width: calc(360px * var(--stage-inv, 1)) !important; max-width: none !important; height: auto !important; object-fit: contain !important; object-position: left top !important; }`。`integer` 模式**不设任何 CSS 规则**（有断言防止将来被写成假整数倍）。 |
| `game/tools/mb109-p1433.test.ts` | 新增 6 例 | 覆盖 `integerScaleSteps/halfScaleSteps`、`planPixelScale` 三档竖屏、`half/integer` 吸附与回退、512×384 画布在竖屏盒里的 contain/cover 几何、`parsePixelFitParam`、以及静态读 mobile.css / classic-v5.css / viewport.ts 的接线断言。 |
| `tools/gate/mb109_p1433_probe.py` | 新增探针 | 六档（竖 360×740 / 390×844 / 412×915，横 844×390 / 667×375 / 740×360，DPR2 移动模拟）。量 `#game canvas` 与 `.classic-v5-bg` 的 attr/rect/CSS 尺寸、`object-fit`、`object-position`、`image-rendering`，算 `sx/sy`、生效缩放、是否等比、是否整数/半倍、文档横向溢出、`--stage-*`、`#stage` 与 HUD 六个盒位置；竖屏三档 × 三开关模式各跑一次比对。`--inject-css` 仅用于旧构建只读预演。 |
| `runs/W0-mb109/p1433-notes.md` | 本文件 | — |

触发方式（默认关闭，全部走 URL 参数，无需构建开关）：

- 默认（不带参数）：一切照旧。
- `?mode=classic&seed=11&pixelFit=contain`：竖屏 `#game canvas` 由 `cover`（裁左右）改为 `contain`（整幅 512×384 可见），`object-position: center top`。
- `?pixelFit=half`：竖屏 `#hud > .classic-v5-bg` 宽度锁到 360 逻辑 px（`360 * --stage-inv` = 0.5× 精确半倍，720×450 源图 → 360×225），左对齐；360 宽时与默认一致，390/412 时右侧留 30 / 52 CSS px（露出 `#stage` 深色底 `#101923`）。
- `?pixelFit=integer`：只登记属性，**不加任何 CSS**——720×450 源图放进 ≤576 逻辑 px 的盒子没有 ≥1× 整数档，`planPixelScale` 回退到 contain 计划并标注 fallback，不伪造 1×。

## 2. 实测

### 2.1 基线（旧构建，默认档，6 档全绿）

`python -X utf8 tools/gate/mb109_p1433_probe.py --url http://localhost:4277/ --out runs/W0-mb109/p1433-before.json --no-switches --shots runs/W0-mb109/before-shots`
summary：`{"defaultOk": true, "switchOk": null, "failures": [], "tierCount": 6}`

| 档位 | `#game canvas` object-fit / rect / sx, sy / 生效缩放 | `.classic-v5-bg` fit / rect / 生效缩放 / 判定 | 文档横溢 |
| --- | --- | --- | --- |
| 竖 360×740 | cover / 360×383.99 / 0.7031, 1.0 / 1×（integer，贴底裁左右） | contain / 360×225 / 0.5 / **half** | 0 |
| 竖 390×844 | cover / 390.01×487.66 / 0.7617, 1.2699 / 1.2699 fractional | contain / 390.01×243.76 / 0.5417 fractional | 0 |
| 竖 412×915 | cover / 412.01×558.84 / 0.8047, 1.4553 / 1.4553 fractional | contain / 412.01×257.51 / 0.5722 fractional | 0 |
| 横 844×390 | fill / 446.67×335.0 / 0.8724 = 0.8724 | cover / 446.67×335.0 / 0.7444 | 0 |
| 横 667×375 | fill / 426.7×320.03 / 0.8334 = 0.8334 | cover / 426.7×320.03 / 0.7112 | 0 |
| 横 740×360 | fill / 406.63×304.97 / 0.7942 = 0.7942 | cover / 406.63×304.97 / 0.6777 | 0 |

竖屏 `--stage-w` 三档都是 `576px`，横屏都是 `1024px`；`--stage-scale` 0.6250 / 0.6771 / 0.7153（竖）。控制台只有 preview 替身的 `/laoyou-api/line` 404（归入 `apiConsoleErrors`，不判错）。

**对 MB107「非等比拉伸（sy 1.45）」的复核**：Chromium 对 `<canvas>` 应用了 `object-fit`。竖屏 412 档 `rect/attr` 比 = 0.8047 / 1.4553，但实际是 `object-fit: cover` 的**等比放大 + 左右裁切**（sx、sy 对位图内容并不是两个拉伸系数：cover 下内容统一放大 `max(sx, sy)`=1.4553，裁掉左右 ~45%）。另用 512×384 合成位图（左红右蓝顶绿）在 Chromium 实测：`cover` 下红蓝条都从 100px 变成 ~161px，各色块等比，没有拉伸；只有 `fill` 且 `sx≠sy` 才是真拉伸。横屏三档 `fill` 下 `sx==sy`（盒子本身是 4:3），所以也未拉伸。探针把「fill 且 |sx−sy|≤0.02」视为等比；「fill 且 sx≠sy」仍会判 FAIL。

### 2.2 开关预演（旧构建 + 探针只读注入，9 项全绿）

`python -X utf8 tools/gate/mb109_p1433_probe.py --url http://localhost:4277/ --out runs/W0-mb109/p1433-preinject.json --inject-css --shots runs/W0-mb109/preinject-shots`
summary：`{"defaultOk": true, "switchOk": true, "switchNativeAttr": false, "switchInjected": true, "failures": [], "tierCount": 6, "switchCount": 9}`

| 档位 | contain：canvas | half：bg | integer：bg |
| --- | --- | --- | --- |
| 360×740 | contain，0.7031，整幅可见；bg 仍 0.5 | 0.5 half，宽 360，gap 0，与默认一致 | 0.5 half，未伪造 |
| 390×844 | contain，0.7617，整幅可见；bg 仍 0.5417 | 0.5 half，宽 359.995，右留 30.01 px，默认 0.5417 | 0.5417 fractional，未伪造 |
| 412×915 | contain，0.8047，整幅可见；bg 仍 0.5722 | 0.5 half，宽 360.019，右留 51.99 px，默认 0.5722 | 0.5722 fractional，未伪造 |

每项开关都验证了：`data-pixel-fit` 已设、`#stage`/`#game`/`#topbar`/`#cook`/`#right`/`#tray`/`#bottombar` 七盒 x/y/w/h 与默认差为 0（容差 0.05px）、文档横溢 0、竖屏 `--stage-w` 仍 576px；`half` 下 `image-rendering` 仍为 `crisp-edges`（chromium 计算值）；`contain` 下 bg 与默认一致；`integer` 下 canvas 与默认一致。

> `switchNativeAttr: false` 是因为旧构建里没有本批代码，属性是探针注入时手写的。W0 重建后不带 `--inject-css` 重跑，应变为 `true`。

### 2.3 类型与单测

- `cd game; npx tsc --noEmit` → exit 0。
- `cd game; npx vitest run tools/mb109-p1433.test.ts --no-file-parallelism` → Test Files 1 passed，Tests 6 passed（约 0.3s）。

## 3. W0 重建后复跑（待做）

```powershell
cd D:\项目\REA\REA\重构\老友粉店
python -X utf8 tools/gate/mb109_p1433_probe.py --url http://localhost:4277/ --out runs/W0-mb109/p1433-after.json --require-switches --shots runs/W0-mb109/after-shots
```

- 验收：exit 0；`summary.defaultOk=true`、`summary.switchOk=true`、`summary.switchNativeAttr=true`、`summary.switchInjected=false`。
- 另可手点：`http://localhost:4277/?mode=classic&seed=11&pixelFit=contain`（竖屏档）与 `…&pixelFit=half` 看观感；`pixelFit=integer` 应与默认完全一致；横屏加参数不生效。
- 探针是 Playwright Chromium 模拟视口（is_mobile+has_touch，DPR2），**不是真机**；真机 WebKit / 低端安卓 GPU 的像素采样属 P1436。

## 4. 风险与已知取舍

1. **contain 模式的底部留白**：画布盒 `#game` 高度仍是 ~384/488/559 CSS px，contain 后位图高 ~270/292/309 CSS px，盒子底部留 ~114/195/250 CSS px 的空位（露出盒背景）。`#stage` 和 HUD 都没动，所以叠在 `#game` 下半部的 HUD 元素会盖在留白上而不是画面上；这是「不破坏 HUD 堆叠、不偏移触控盘」的直接代价，观感是否接受需产品看截图。
2. **half 模式的右侧留白**：390/412 档背景从 0.5417 / 0.5722 缩到 0.5，右侧露 30 / 52 CSS px 的 `#101923`。只在竖屏、且只在显式带 `pixelFit=half` 时出现。
3. **contain 与 half 互斥**：`?pixelFit=` 只取一个值；竖屏方块底与画布 contain 不会同时开启。若将来要「画布 contain 进 4:3 盒 + 背景 0.5× 精确半倍」并存，需要另定合成规则（见拍板项）。
4. **只作用于 `data-classic-skin="v5"` + `data-stage="portrait"`**：其余皮肤、横屏、桌面完全不受影响；`data-pixel-fit` 只在 URL 带合法参数时写入。
5. **DPR2 下 0.5× = 1 物理像素/源像素**，在 DPR3（部分 412 档真机）下 0.5× 会略糊；探针只跑 DPR2。
6. **旧构建预演 ≠ 构建后实测**：`--inject-css` 只注入 classic-v5.css 片段并手写属性，没走 `viewport.ts` 的原生解析；W0 重建后必须按 §3 复跑。
7. 未动 `hud.ts`、`hud.responsive.css`、`mobile.css`、sim 与任何构建脚本。

## 5. 待产品拍板

| # | 项 | 选项 | 建议 |
| --- | --- | --- | --- |
| 1 | 竖屏 `#game canvas` 默认用 cover 还是 contain | A 保持 cover（现状：贴底、裁左右，满屏无留白）；B 默认 contain（整幅可见，底部留白）；C 保持默认 cover，仅 `?pixelFit=contain` 作为可选 | 先按 C 合入；若要默认 B，需先看 412 档截图（底部 ~250px 留白是否可接受） |
| 2 | `.classic-v5-bg` 在 390/412 是否默认降到 0.5× 半倍 | A 保持现状 contain 0.5417/0.5722（填满但非整半倍）；B 默认 half（右侧留 30/52px 深色条） | 先按 A；若玩家对「背景不锐」有感知再开 B，或等真机截图（P1436） |
| 3 | 是否要「画布 contain + 背景 0.5×」同时生效 | 需要新增组合模式与 CSS（如 `pixelFit=contain` 时也锁 bg 0.5×） | 证据不足，暂不做 |
| 4 | 真机（WebKit / DPR3）像素观感 | 属 P1436 | 不在本批 |

## 6. 产物清单

- `game/src/ui/pixelScale.ts`、`game/tools/mb109-p1433.test.ts`、`tools/gate/mb109_p1433_probe.py`
- `game/src/ui/viewport.ts`（6 行接线）、`game/src/ui/classic-v5.css`（末尾追加开关块）
- `runs/W0-mb109/p1433-before.json` / `.log`、`p1433-preinject.json` / `.log`、`before-shots/`、`preinject-shots/`、本文件
