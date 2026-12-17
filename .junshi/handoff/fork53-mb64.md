# 批 MB64′ 任务书（fork53）· 手机浏览器适配：把「成熟方案」落成可验证的清单 + 设备矩阵门

> 派活方：主窗｜日期：2026-12-17｜目标：老板原话「注意浏览器手机界面的适配，很多人会用手机浏览器打开游戏，这个给我成熟的解决方案」
> 形状：**存量改造**。不新造一套适配，先把「现在到哪一步」说清，再用成熟做法补齐、用真机档位钉住。

## 〇 工作树与分支

- 工作树：`D:\项目\REA\REA\重构\老友粉店\.agents\worktrees\fork53`（旧树已回收勿引用）
- 起手：`git checkout -B batch/mb64-mobile-matrix main`（main = `5340250c`）
- 端口：dev **4253** / preview **4254**（`--strictPort`，用完自停）
- 只许写：`game/src/ui/*.css`、`game/src/ui/*.ts`（只改手机适配相关，**不动 sim/render/main.ts 的玩法逻辑**；确需动 `main.ts` 只许接线类）、`game/index.html`（只许移动端 meta/link 行）、`game/tools/mb64.test.ts`、`tools/gate/mobile_probe.py`、`tools/gate/mb64*.py`、`docs/手机浏览器适配方案-2026-12-17.md`、`game/data/evidence/mobile-2026-12-17/`
- 不许写：`game/src/sim/**`、别的工作树、`docs/ACCEPTANCE.md`、`.junshi/ledger.md`、`runs/**`、别窗文件（MB62′ 动 `hud.ts`/`toast-clock.ts`/`guide.css` 的未读逻辑；MB63′ 动 `tools/gate/` 的旧探针——**你新增 `mobile_probe.py` 不在它们清单里，别改它们已有的探针**）
- 四种子必须**逐位不变** 69889 / 81324 / 85613 / 83044；不跑替身（改了 UI 不影响替身）
- 新缺口号从 **P1266** 起，最多 **P1270**

## 一 现状（主窗 12-17 已读过的底，先自己核实一遍再动手）

**别再新造一套。** 这个仓已经做过不少手机适配（BW′ / BR′ / BS′ / MB23′/MB24′/MB28c/…）：
- `game/index.html`：`<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">`、manifest（fullscreen）、apple-mobile-web-app 系列、theme-color、192/512 图标、字体 preload
- `game/src/ui/viewport.ts`：用 `window.visualViewport` 的 vw/vh（地址栏收起时 innerHeight 会滞后）；`--stage-scale/--stage-w/--stage-h/--stage-inv`；`resize` / `orientationchange` / `visualViewport.resize` 三个监听
- `game/src/ui/hud.responsive.css:14-17`：`--safe-top/right/bottom/left: env(safe-area-inset-*, 0px)`
- `hud.responsive.css:49-58`（`@media (pointer: coarse)`）：`touch-action: manipulation`、`-webkit-user-select:none`、`-webkit-tap-highlight-color: transparent`、`overscroll-behavior: none`、长按 `-webkit-touch-callout` 挡图像/文字
- `phoneDock.ts`（底栏/竖屏横屏切换）
- 现成探针：`tools/gate/h5_probe.py`（32 条：安装/手势/视口/真机形态）、`ios_probe.py`（WebKit 近似 iOS）、`iphone_flow_probe.py`（WebKit 全流程）
- 现有缺口（主窗扫出来的，供参考，别当结论）：`arena.css:21` 还有 `max-height: calc(100vh - 32px)`；**没有 `-webkit-text-size-adjust`**；输入框字号用 `var(--t-0)`（竖屏 `--stage-inv` 小的时候可能落屏 <16px → iOS Safari 聚焦会放大）；没有 dvh 兜底。

## 二 要交的三件东西

### A. `docs/手机浏览器适配方案-2026-12-17.md`（给老板看、也是判据源）

必须能被「不懂代码的人」读懂，又要逐条能核。至少包含：

1. **一句话结论**：手机浏览器现在能用到什么程度、这次补了什么、还剩什么（真机 iOS 未验）。
2. **采用的成熟做法表**（每条写：做什么 / 为什么 / 现行证据）：
   - 视口：`viewport-fit=cover` + `visualViewport` 读尺寸 + `env(safe-area-inset-*)`（刘海/圆角/底部手势条）
   - 动态视口：地址栏收起/展开——`visualViewport.resize` 时重算（已有），`100vh` 不宜裸用（改 `dvh` 并留 fallback）
   - 触控：`touch-action: manipulation` 关双击缩放、`-webkit-tap-highlight-color`、`-webkit-touch-callout`、`contextmenu` 拦（输入框放行）
   - 触控目标：≥44 屏幕 px 的地板（`hud.responsive.css` 的 tap-min 那套）
   - 输入：**iOS 聚焦输入框时若 font-size<16px 会自动放大** → 输入框字号必须 ≥16px（可只对 `input/textarea/select` 设 `font-size: max(16px, …)`）
   - 文本缩放：`-webkit-text-size-adjust: 100%`（替 iOS 横屏自动放大字号兜底）
   - 安装：manifest fullscreen + apple 系列 meta + 图标 + SW（`h5_probe` 已有）
   - 滚动：`overscroll-behavior`（防下拉刷新/回弹穿透）
   - 旋转：`orientationchange` / `resize` 重算（已有）
3. **设备矩阵与判据**（见 B）。
4. **遗留**：真机 iOS 未验（L5）等。

### B. `tools/gate/mobile_probe.py`（设备矩阵门，**新**）

用 Playwright 的**设备描述符**（`pw.devices` 里有 iPhone SE / iPhone 12/13/14 / Pixel 7 / Galaxy S8 / iPad 等；挑 4–6 档）+ `is_mobile=True/True has_touch` + 视口尺寸，**横竖两向**跑关键屏：
- 档位建议：`iPhone SE 375×667 dpr2`、`iPhone 13 390×844 dpr3`、`Pixel 7 412×915`、`Galaxy S8 360×740`、`iPad Mini 768×1024`；横屏再加 667×375 / 844×390（至少 2 档）。
- 屏：建店卡 / 经营主屏 / 店铺面板 / 打烊单（能复用到现成探针的步骤就复用）
- 判据（每条可判、写进 probe，含 `--mutate` 至少 1 条判别力自证）：
  1. **无横向溢出**：`documentElement.scrollWidth ≤ innerWidth+1`，主容器不超出
  2. **舞台装得下**：`#stage` 的实际占位容在视口内（允许安全区余量）
  3. **触控目标**：屏上可见可点元素 ≥44×28（粗指针口径，参考 `ios_probe.py` 的 tap_floor 逻辑）
  4. **输入框字号 ≥16**（对 `input`/`select`/`textarea` 的 computed font-size；重点 `shopname` / `drename` 的 input）
  5. **旋转**：同设备 390×844 ↔ 844×390 切换后 stage 类型（portrait/landscape）正确、无溢出
  6. **地址栏收缩**：把视口高度减 80px 模拟地址栏 → stage 仍装得下、无溢出
  7. **控制台**：pageerror 0
  8. **可玩**：能在该档位内完成「开张」并打开一个面板（不要求全套）
- 另：`--url` 默认 `http://localhost:4254/`（preview），`probe_watchdog.arm("mobile")`。

### C. 该修的修（以 probe 红项为准）

先跑现有 `h5_probe.py` / `ios_probe.py` / `iphone_flow_probe.py` 看有没有已经红的，再跑新 `mobile_probe.py`，按红项改。**至少检查并处理**：
- `arena.css:21` 的 `100vh` → `dvh`（带 `100vh` fallback，WebKit 老版本兼容）
- `input/textarea/select` 的 `font-size` → ≥16px（`max(16px, …)`），别把桌面观感改坏
- 缺 `-webkit-text-size-adjust: 100%` 就补

## 三 必须不退

- `h5_probe.py` 32 条 ALL PASS、`ios_probe.py` 全绿、`iphone_flow_probe.py` 全绿（若本批改动让它变红，要么改回要么说明）
- `mb58 15/15`、`mb59 11/11`、`mb60 9/9`、`mb52 18/18`、`mb54 21/21`、`mb46 11/11`、`mb23b`、`mb30/30b/30c`、`mb28c 14/14`、`framediff 30/30`（**改了 CSS 很可能会动帧差**：变了就重存基准，在 `runs`… 不，在回执写清「画面变了哪些状态」）
- `npx tsc --noEmit`、`npx vitest run --no-file-parallelism`（≥228 文件 / ≥2240 例）、`npm run -s build`、`copy_gate`、字体缺 0
- 旧证据被扫过之后 `git checkout -- game/data/evidence`，只留 `mobile-2026-12-17/`

## 四 交付前自检（回执逐条贴数字）

`cd game; npx tsc --noEmit` · `npx vitest run --no-file-parallelism` · `npm run -s build` · `python -X utf8 tools/gate/mobile_probe.py --url http://localhost:4254/`（含 `--mutate`）· `h5_probe` / `ios_probe` / `iphone_flow` 复跑 · `mb59_probe 11/11` / `mb52_probe 18/18` 等关键旧探针 · `framediff`（如变重存）· `git status -sb` 干净

## 五 回报五段式

① 做了什么（文件 + 行号） ② 一句话 ③ 数字怎么动 ④ 探针读数 + 消融红样原文 + 旧探针不退 ⑤ 还剩什么 + 新缺口（P1266 起最多 5 个）+ 下一步建议

**你是叶子节点，不要再往下委派。** 做不完就回报做到哪、卡在哪。
