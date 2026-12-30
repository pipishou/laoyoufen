# MB110′ · P1433 整数倍缩放档可用 —— 实施与实测记录

- 批次：MB110′（子智能体 mb110-p1433），基线 main `8901c328`（干净基线；共享树里其他批的改动不是本批的）
- 日期：2026-12-30
- 结论：**走方案 A（设备物理像素整数档）**。`?pixelFit=integer` 在 DPR2 / DPR3 / DPR2.625 的 360–412 竖屏下**真的有可用档**（每源像素 = 1 个物理像素），但标签如实写「设备像素整数档 1×：1 物理像素/源像素，DPR N」，**不写「整数倍」**；DPR1 与非竖屏如实回退 contain。默认（不带 `?pixelFit`）零变化。
- 注意：**真 preview（4278 旧 dist）尚未重建**。本批已用临时 Vite dev（源码直出，4291，已停）跑通 `--require-native`；W0 重建后仍需不带 `--inject` 复跑 4278 的 dist 版本，才算发布包实测。

## 一、为什么不是 CSS ≥1× 整数档（方案 B 的物理边界）

- classic V5 背景位图 720×450。竖屏 CSS 盒宽 = 舞台 576 逻辑 px × 缩放：360 / 390 / 412 CSS px（对应 360×740 / 390×844 / 412×915 视口）。
- contain fit = min(boxW/720, boxH/450) = **0.5 / 0.5417 / 0.5722**，全部 < 1。
- CSS ≥1× 整数档至少要 720 CSS px 宽，竖屏盒只有 360–412 CSS px，**物理上放不下**。所以旧的 `integer` 只能回退，截图「整数倍缩放无可用档」是真实结论，不是 bug。
- 设备物理像素口径：每个源像素占 k 个物理像素（k 为正整数），CSS 倍数 = k / dpr。约束 `k / dpr ≤ fit`，即 `k ≤ fit × dpr`。取 `k = floor(fit × dpr + ε)`；`k ≥ 1` 才有档。k=1 即「1 源像素 = 1 物理像素」，是真整数像素映射，不是把小数倍改个名字。

| 视口 / DPR | contain fit | fit×dpr | k | CSS 倍数 | CSS 宽 | 右留白（CSS px） |
|---|---|---|---|---|---|---|
| 360×740 @ DPR2 | 0.5 | 1.0 | 1 | 0.5 | 360 | 0 |
| 390×844 @ DPR2 | 0.5417 | 1.0833 | 1 | 0.5 | 360 | 30 |
| 412×915 @ DPR2 | 0.5722 | 1.1444 | 1 | 0.5 | 360 | 52 |
| 360×740 @ DPR3 | 0.5 | 1.5 | 1 | 1/3 ≈ 0.3333 | 240 | 120 |
| 390×844 @ DPR3 | 0.5417 | 1.625 | 1 | 1/3 | 240 | 150 |
| 412×915 @ DPR3 | 0.5722 | 1.7167 | 1 | 1/3 | 240 | 172 |
| 412×915 @ DPR2.625 | 0.5722 | 1.502 | 1 | 1/2.625 ≈ 0.3810 | 274.2857 | 137.71 |
| 360×740 @ DPR1 | 0.5 | 0.5 | 0 | 回退 contain 0.5 | 360 | — |

- DPR3 的 2/3× CSS = 2 物理 px/源 px（k=2）要 480 CSS px 宽（1440 物理 px），360/390/412 的竖屏盒都放不下 → **不采用**；探针有 `two_thirds_not_used` 断言。
- 更大 DPR（如 4）下 k=2 仍要 480 CSS 宽，竖屏 360–412 依然放不下；k=1 仍是 0.25× CSS。本批没为 DPR>3 做特殊处理，公式自然给出 k=1。
- 代价（如实记录）：这是「contain + 向下吸附」的档位，不是铺满。390/412 @ DPR2 右侧留 30/52 CSS px；DPR3 下 CSS 宽只有 240，右侧留 120–172 CSS px。留白处露出 `#stage` 深色底与下层画布（背景图不拉伸、不裁切，整幅 720×450 仍完整可见：`fullFrameVisible=true`）。CSS 锚点 `inset: 0 auto auto 0` + `object-position: left top`，左/上贴齐舞台原点。

## 二、代码改动（只改允许的 3 个文件 + 新增 3 个文件）

### 1. `game/src/ui/pixelScale.ts`

- 新导出：`PixelIntegerBasis = "css" | "device"`；`normalizeDevicePixelRatio(dpr)`（非数字/≤0/非有限 → 1）；`deviceIntegerScaleSteps(srcW, srcH, boxW, boxH, dpr = 1)`（返回 ≤ fit 的 k/dpr 列表）。
- `PixelFitPlan` 增补字段（旧字段不动）：`devicePixelRatio`、`deviceScale`（= scale×dpr）、`deviceKind`、`integerBasis`（`"css"` / `"device"` / `null`）、`available`（integer 模式 = integerBasis !== null；其它模式 = scale > 0）。
- `planPixelScale(srcW, srcH, boxW, boxH, mode = "contain", devicePixelRatio = 1)`：**第 6 参可省略，旧 5 参调用行为逐位不变**。
  - `integer` 模式：`k = Math.floor(fit * dpr + EPS)`；`k ≥ 1` → `scale = k / dpr`、`integerBasis = classifyPixelScale(scale) === "integer" ? "css" : "device"`；否则保持 `fit`、`integerBasis = null`、`available = false`。
  - 标签：`css` 口径沿用旧文本（dpr≠1 时追加设备像素说明）；`device` 口径固定写 `"0.5× CSS（设备像素整数档 1×：1 物理像素/源像素，DPR 2）"` 这类文案（DPR3 写 `0.3333× CSS（设备像素整数档 1×：1 物理像素/源像素，DPR 3）`），吸附时追加 `；自 0.5417× 向下吸附`；回退写旧文案 `"…；无 ≥1× 整数档，保持 contain"`，dpr≠1 再追加 `（DPR N：contain 每源像素 X 物理像素，无设备像素整数档）`。
  - **任何小数 CSS 倍数下都不出现「（整数倍）」**；「整数档」只以「设备像素整数档」出现。
- `contain` / `half` 模式不读 dpr 做吸附，结果与旧版一致（仅新增字段）。

### 2. `game/src/ui/viewport.ts`

- 引入 `CLASSIC_BG_SRC_W/H`、`planPixelScale`；新增 `applyPixelFitTier(info)`，在 `apply()` 中**每次**调用（放在 `lastKey` 早退之前，DPR/换屏变化也能同步）。
- 仅 `pixelFit === "integer"` 时执行：
  - 非竖屏：删 `data-pixel-fit-tier`，写 `data-pixel-fit-fallback="1"`、`data-pixel-fit-label="非竖屏：整数档不生效，保持默认"`，移除 `--pixel-fit-css-w`。
  - 竖屏：`dpr = window.devicePixelRatio > 0 ? window.devicePixelRatio : 1`；`boxW = info.stageW * info.scale`；`boxH = boxW * (450/720)`；`plan = planPixelScale(720, 450, boxW, boxH, "integer", dpr)`。
    - 有档：`data-pixel-fit-tier = plan.integerBasis`（`css`/`device`），清 fallback，写 `--pixel-fit-css-w = (720 * plan.scale).toFixed(4) + "px"`。
    - 无档：删 tier，写 `data-pixel-fit-fallback="1"`，移除 `--pixel-fit-css-w`。
  - 两种都写 `data-pixel-fit-label = plan.label`。
- 默认 / contain / half 的 DOM 属性、CSS 变量与样式**零变化**（不调用 tier 逻辑）。

### 3. `game/src/ui/classic-v5-pixelfit.css`

- 旧 contain / half 规则逐字未动。新增一条只挂 `[data-pixel-fit-tier]` 的规则（无档回退不写该属性 → 不命中）：

```css
html[data-classic-skin="v5"][data-stage="portrait"][data-pixel-fit-tier] #hud > .classic-v5-bg {
  inset: 0 auto auto 0 !important;
  width: calc(var(--pixel-fit-css-w) * var(--stage-inv, 1)) !important;
  max-width: none !important;
  height: auto !important;
  object-fit: contain !important;
  object-position: left top !important;
}
```

- 头部注释更新为设备像素整数档口径（旧的「只登记属性、不写规则」说明已替换）。

### 4. 新增测试 `game/tools/mb110-p1433.test.ts`（20 例）

- 纯函数：DPR2/3 的 360/390/412 取 1× 设备档（CSS 0.5 / 1/3）、DPR3 不出 2/3、DPR2.625 取 1/2.625、DPR1 回退且 `available=false`、DPR1.5/1.25 回退、非法 dpr 归一到 1、旧 5 参调用与 6 参 dpr=1 逐位相等、contain/half 不受 dpr 影响、标签永不含假「（整数倍）」、`deviceIntegerScaleSteps` 列表正确。
- 静态接线：CSS 含 `[data-pixel-fit-tier]` 规则且保留旧 half 规则；viewport.ts 在 `pixelFit === "integer"` 才调用 `planPixelScale` 且读 `devicePixelRatio`。

### 5. 新增探针 `tools/gate/mb110_p1433_probe.py`

- 9 个 tier：7 个设备档（360/390/412 × DPR2、360/390/412 × DPR3、412 × DPR2.625）+ 2 个回退档（360×740 DPR1、横屏 844×390 DPR2）；另在 390×844 DPR2 上跑 `?pixelFit=half` 守旧（`halfGuard`）。
- 每个 tier 都跑默认（无参数）与 `?pixelFit=integer`，Playwright Chromium 真页面；`--inject` 用于旧 dist 预演（注入整份 CSS + 复算 JS 写 dataset/var/label），**native 模式不注入**，用 `--require-native` 强制 nativeOk。
- 断言的要点：
  - 默认：无 `data-pixel-fit*` 属性、无 `--pixel-fit-css-w`；背景 canvas 采样与基线一致（360/390/412 的 contain 几何 0.5 / 0.5417 / 0.5722）；7 个 UI 盒与主画布 rect 与基线逐项一致（≤0.05px）；无横向溢出；无 pageerror / 非 `/laoyou-api/` 控制台错误；横屏背景几何不变。
  - integer 设备档：`data-pixel-fit-tier="device"`；`--pixel-fit-css-w` 等于 720×scale；标签含「设备像素整数档 1×」「1 物理像素/源像素」「DPR N」，且**不含**「（整数倍）」「保持 contain」；背景 rect 宽 = 720×scale（±0.05）、高宽比 16:10、x/y 贴舞台原点、`contentScale×dpr≈1`（0.001）、`deviceScaleKind="integer"`、`fullFrameVisible=true`；右侧留白 = 盒宽 − CSS 宽；7 个 UI 盒与主画布 rect 与默认逐项一致；DPR3 时 `two_thirds_not_used`。
  - integer 回退档：无 tier、`fallback="1"`、无 CSS 变量；标签如实（DPR1 与 MB109′ 旧文本逐字一致；DPR>1 追加「DPR N」「无设备像素整数档」）；背景几何与默认逐项一致；不写「（整数倍）」。
- 输出：`--out` JSON、`--shots` 截图目录、`--only` 单 tier、`--seed`、`--url`。exit 1 条件：defaultOk / variantsOk 假，或 `--require-native` 下 nativeOk 假。

## 三、实测结果

### 1. 类型 + 定向单测（本树当前状态）

```
cd game
npx tsc --noEmit
→ exit 0（日志 runs/W0-mb110/mb110-tsc.log）

npx vitest run tools/mb110-p1433.test.ts tools/mb109-p1433.test.ts --no-file-parallelism
→ Test Files 2 passed (2) · Tests 26 passed (26)（mb110 20 + mb109 6，日志 runs/W0-mb110/mb110-vitest.log）
```

### 2. 旧 dist 预演（注入 CSS+公式，4278，只证明几何/文案效果）

```
python -X utf8 tools/gate/mb110_p1433_probe.py --url http://localhost:4278/ --inject \
  --out runs/W0-mb110/p1433-inject.json --shots runs/W0-mb110/shots-inject
```

summary：`defaultOk=true, variantsOk=true, injectedOk=true, nativeOk=false, failures=[]`，9 tiers / 9 integerVariants / 1 halfGuard。`nativeOk=false` 是预期（4278 是 W0 重建前的旧 dist，没有本批源码）。日志 `runs/W0-mb110/p1433-inject.log`。

### 3. 源码级 native 实测（临时 Vite dev 4291，已停）

```
# 临时起：npx vite --port 4291 --strictPort（pid 16980 / listener 29872，跑完已 kill，端口已关）
python -X utf8 tools/gate/mb110_p1433_probe.py --url http://localhost:4291/ --require-native \
  --out runs/W0-mb110/p1433-dev-native.json --shots runs/W0-mb110/shots-dev-native
```

summary：`defaultOk=true, variantsOk=true, nativeOk=true, injectedOk=false, failures=[]`，9 tiers / 9 integerVariants / 1 halfGuard；所有 tier 无 pageerror、无非 API 控制台错误。日志 `runs/W0-mb110/p1433-dev-native.log`，截图 `runs/W0-mb110/shots-dev-native/`。

实测测量表（来自 `p1433-dev-native.json`，rect 单位 CSS px；浮点误差 ±0.02）：

| tier | 默认背景（scale, rect） | integer tier | CSS 宽变量 | integer 背景 rect | 标签 |
|---|---|---|---|---|---|
| portrait-360x740-dpr2 | 0.5, {0,0,360,225} | device | 360.0000px | {0,0,360,225} | 0.5× CSS（设备像素整数档 1×：1 物理像素/源像素，DPR 2） |
| portrait-390x844-dpr2 | 0.5417, {-0.005,0.167,390.01,243.756} | device | 360.0000px | {-0.005,0.167,359.995,224.988} | …；自 0.5417× 向下吸附 |
| portrait-412x915-dpr2 | 0.5722, {-0.006,0.066,412.013,257.508} | device | 360.0000px | {-0.006,0.066,360.019,225.007} | …；自 0.5722× 向下吸附 |
| portrait-360x740-dpr3 | 0.5, {0,0,360,225} | device | 240.0000px | {0,0,240,150} | 0.3333× CSS（设备像素整数档 1×：1 物理像素/源像素，DPR 3）；自 0.5× 向下吸附 |
| portrait-390x844-dpr3 | 0.5417, 同上 | device | 240.0000px | {-0.005,0.167,240,149.999} | …DPR 3；自 0.5417× 向下吸附 |
| portrait-412x915-dpr3 | 0.5722, 同上 | device | 240.0000px | {-0.006,0.066,240.006,150.001} | …DPR 3；自 0.5722× 向下吸附 |
| portrait-412x915-dpr2.625 | 0.5722, 同上 | device | 274.2857px | {-0.006,0.066,274.295,171.426} | 0.381× CSS（设备像素整数档 1×：1 物理像素/源像素，DPR 2.625）；自 0.5722× 向下吸附 |
| portrait-360x740-dpr1 | 0.5, {0,0,360,225} | fallback=1 | （无） | {0,0,360,225}（=默认） | 0.5×（精确半倍）；无 ≥1× 整数档，保持 contain |
| landscape-844x390-dpr2 | 0.7444, {198.662,0,446.669,335.002} | fallback=1 | （无） | {198.662,0,446.669,335.002}（=默认） | 非竖屏：整数档不生效，保持默认 |

- 人工看截图：`shots-dev-native/portrait-390x844-dpr2_integer.png` 与 `…_default.png` 对比，integer 下背景左对齐、右 30 CSS px 露出深色底/下层画布；UI 盒与主画布位置不变。DPR3 的 `portrait-390x844-dpr3_integer.png` 背景只占左侧 240 CSS px，右侧留白更大（如实反映 1/3 档的代价）。
- 默认口径零变化的机器证据：9 个 tier 的 default 检查全 PASS（属性缺席、背景几何与旧版一致、7 盒 + 主画布 rect 逐项不变、无溢出、无报错）；390×844 DPR2 的 half 守旧 PASS。

### 4. W0 重建后必须复跑（待做，不伪造 pass）

```
cd D:\项目\REA\REA\重构\老友粉店\game
npm run -s build
# 确认 4278 的 preview 在服务新 dist（必要时重启 preview）
cd ..
python -X utf8 tools/gate/mb110_p1433_probe.py --url http://localhost:4278/ --require-native \
  --out runs/W0-mb110/p1433-native.json --shots runs/W0-mb110/shots-native
```

期望 summary：`defaultOk=true, variantsOk=true, nativeOk=true, failures=[]`。本次交付里 **dist 实测仍是待复跑**，只有注入预演（4278）+ 源码 dev native（4291）两份结果。

## 四、未做边界 / 风险

1. **不是发布包实测**：4278 当前是旧 dist；源码 dev native 通过 ≠ 构建产物通过。W0 重建后必须复跑上面命令，并确认 preview 进程加载的是新 dist（preview 不热更新）。
2. **共享树并发**：`git status` 里还有别的批在改 `game/index.html`、`game/src/ui/panels.ts`、`game/src/ui/panels/recipe.ts`、`game/src/ui/classic-v5-a11y.css`、`game/src/ui/classic-v5-canvas-pilot.css`、`game/src/ui/classicCanvasPilot.ts`、`game/tools/mb110-canvas.test.ts`、`tools/gate/mb110_device_readiness.py` 等；本批没碰它们。源码 dev 实测跑的是含这些并发改动的当前树，W0 重建时需以最终树为准。
3. **只测 Chromium（Playwright）**：未测 WebKit/真机 iOS/Android；`deviceScaleFactor` 2.625 是 Playwright 模拟值，真机浏览器对 `window.devicePixelRatio` 的取整/四舍五入行为未验证（iOS 常见 2/3，部分安卓 2.625/2.75）。
4. **DPR 动态变化**：代码每次 `apply()` 重算，但未在真机做「缩放浏览器/拖窗换屏」实测；`resize`/`orientationchange` 之外若只有 DPR 变化不触发 `apply`，可能滞后到下一次 resize。
5. **DPR>3、DPR<1 的反常值**：公式自然处理（dpr=4 → 0.25× CSS 档，DPR0/NaN 归 1），未做专门探针 tier。
6. **背景右侧留白**：integer 档下 390/412@DPR2 留 30/52 CSS px、DPR3 留 120–172 CSS px 的 `#stage` 深色底；这是「不拉伸、不裁切、每源像素=1 物理像素」的必然代价，产品是否接受这种观感由主窗/老板拍板；不接受就退回 `?pixelFit=contain` 或 `half`（都不受影响）。
7. **标签的「整数档」限定**：DPR2/3/2.625 的 CSS 倍数分别是 0.5 / 0.3333 / 0.381，都不是 CSS 整数倍；代码与探针只在「设备像素整数档 N×」口径下称整数档，任何地方都不出现「（整数倍）」。若主窗认为「设备像素整数档」也算擦边，可改叫「物理像素 1:1 档」，语义相同（本批未改，等主窗口径）。
8. **未跑**：全量 vitest、`npm run -s build`、copy_gate / eye_gate / ai_gate / playthrough / framediff / debug_exit、账本/ACCEPTANCE/commit/push/deploy/present —— 这些不在本叶子节点的交付范围，由 W0 统一收口。
9. **`half` 守旧只测了 390×844 DPR2**（探针 halfGuard 1 例）；`half` 的其它视口旧行为依赖 mb109 既有探针与单测（本批未改 half 规则/逻辑）。

## 五、决策地图（一句话）

- **A（已选）**：设备物理像素整数档，DPR2/3/2.625 有真 1× 档（1 源像素 = 1 物理像素），代价是 CSS 宽 360 或 240/274 CSS px，右侧留白。诚实、可测、默认零变化。
- **B**：保持旧回退（无整数档），只写决策卡说明 CSS ≥1× 放不下；或做「1× 整像素裁切/平移」可选开关——1× CSS 需 720 CSS 宽，要放大 1.5–2 倍再裁掉 50%–69% 画面，观感与收益都不如 A，未实现。
- 推荐 A；需要老板/主窗确认的只有一点：integer 档右侧留白（DPR2 30/52 CSS px，DPR3 120–172 CSS px）是否接受；不接受就保持默认或 `?pixelFit=contain`，A 的代码不影响它们。
