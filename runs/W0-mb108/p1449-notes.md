# P1449 · classic V5 店铺图例色块可读性（MB108′）

日期：2026-12-30
基线：`main` `c8983f71`（开工时工作区干净）
边界：只改 `game/src/ui/classic-v5-residual.css` 末尾、新增 `game/tools/mb108-p1449.test.ts` 与本文；未改 HTML / `hud.ts` / 旧规则，未 build、未 commit。

## 改了什么

在 `game/src/ui/classic-v5-residual.css` 末尾追加「⑥ 店铺图例」两条仅 `html[data-classic-skin="v5"] #hud .modal .pane[data-pane="shop"] .smlegend` 作用域内的规则（原有规则一行未动）：

```css
html[data-classic-skin="v5"] #hud .modal .pane[data-pane="shop"] .smlegend {
  color: #7a4a36;
}
html[data-classic-skin="v5"] #hud .modal .pane[data-pane="shop"] .smlegend .smk {
  box-shadow: 0 0 0 2px #171820, inset -2px -2px 0 #7a4a36;
}
```

做法与理由：

- **7 类统一 2px 不透明靛墨硬框**：选择器是不按类别收窄的 `.smlegend .smk`，因此 `sm-seat / sm-kitchen / sm-wall / sm-counter / sm-decor / sm-cust / sm-staff` 七类全部命中；`#171820` 是纯色 hex，不用半透明、渐变或软影。
- **保留木色内硬影**：把 MB107 原本给 `.smk` 的 `inset -2px -2px 0 #7a4a36` 合并进新 `box-shadow`，不丢失原像素内影。
- **用 `box-shadow` 而不是 border/width/height**：外扩 2px 是视觉描边（10px 色块视觉上为 14px），不占布局盒、不改变 `.smlegend` 的 flex 尺寸/行高/换行；现有 6px 左边距、10px 列 gap、4px 行 gap 足以容纳外扩环。也避免改动现有 residual 测试只允许颜色/风格/阴影的白名单。
- **文字颜色不动底层变量，只显式钉住**：`.smlegend` 设 `#7a4a36`，与 V5 木棕 token 同值，`opacity` 不压暗。对米纸 `#fbf0cd` 对比度 **6.449:1（≥4.5:1）**。

## 七类色块与边界依据

色块底色沿用 `hud.css` 的现有映射（本次不做重配色）：

| 类别 | class | V5 底色 | 底色 vs 米纸 `#fbf0cd` | 底色 vs 靛墨 `#171820` |
| --- | --- | --- | --- | --- |
| 座位 | `sm-seat` | `#d7a343` 金 | 2.00:1 | 7.75:1 |
| 后厨 | `sm-kitchen` | `#bf3a39` 红 | 4.75:1 | 3.27:1 |
| 墙面 | `sm-wall` | `#1e4e59` 蓝 | 8.06:1 | 1.93:1 |
| 柜台 | `sm-counter` | `#3d7d50` 绿 | 4.34:1 | 3.58:1 |
| 摆设 | `sm-decor` | `#7a4a36` 木 | 6.45:1 | 2.41:1 |
| 客人 | `sm-cust` | `#d7a343` 金 | 2.00:1 | 7.75:1 |
| 店员 | `sm-staff` | `#3d7d50` 绿 | 4.34:1 | 3.58:1 |

- 外框 `#171820` 与米纸 `#fbf0cd` 的对比度为 **15.53:1**，七类色块外缘对纸面统一有强边界；原来最弱的 seat/cust 金色（对纸 2.00:1）对靛墨框为 7.75:1，counter/staff 绿色对靛墨框为 3.58:1，也明显拉开。
- 边界是「色块/靛墨外框/米纸」的双层边：暗色块（wall/decor）靠外框与米纸的 15.53:1 分出轮廓，亮色块靠与外框的对比分出内部。

## 新增测试与结果

新增 `game/tools/mb108-p1449.test.ts`，4 例（字符串/结构契约，不启浏览器）：

1. 新规则只落在 classic V5 + shop + `.smlegend` 作用域，旧分组规则保留，`index.html` 中 residual 仍晚于 `hud.css` 及 classic-v5 系列加载。
2. `panels/shop.ts` 的真实图例 DOM 恰好输出七类 `smk`，且 `.smk` 规则没有按类别收窄，覆盖率完整。
3. `.smk` 只写 `box-shadow`，值精确为 `0 0 0 2px #171820, inset -2px -2px 0 #7a4a36`，不含半透明/布局属性/`!important`。
4. `.smlegend` 颜色为 `#7a4a36`，与 `#fbf0cd` 对比度 ≥4.5（实测 6.45:1）；靛墨框对纸面 ≥4.5。

执行（`D:\项目\REA\REA\重构\老友粉店\game`）：

```text
npx vitest run tools/mb108-p1449.test.ts --no-file-parallelism
 ✓ tools/mb108-p1449.test.ts (4 tests) 8ms
 Test Files  1 passed (1)
      Tests  4 passed (4)
```

另回归旧的 residual 契约：

```text
npx vitest run tools/mb107-residual.test.ts --no-file-parallelism
 ✓ tools/mb107-residual.test.ts (3 tests) 15ms
 Test Files  1 passed (1)
      Tests  3 passed (3)
```

## 实测建议（待 W0 构建/集成后做）

1. 构建后在 classic V5 下打开 `data-pane="shop"` 的店面面板，滚到 `.shopmap` 下方图例；确认 7 个 `.smk` 的 DevTools computed `box-shadow` 同时含 `rgb(23, 24, 32) 0px 0px 0px 2px` 与木色 inset 影，computed `color` 为 `rgb(122, 74, 54)`。
2. 对比改动前后 `.smk` 的 `offsetWidth/offsetHeight`（应仍为 10×10）及 `.smlegend` 的 `clientHeight` / 换行行数（应不变）；外扩 2px 仅画在现有间距内。
3. 在桌面 1440×900、竖屏 390×844、横屏 844×390 各截一张店面图例；肉眼检查 7 类色块是否都有硬边、金/绿一类浅色不再融进纸面、暗色块外轮廓清楚、没有与相邻文字或上下行贴住。
4. 若做像素验收，建议截取 `.smlegend` 局部图，确认四边 2px 靛墨环连续、未被子元素 overflow 裁切；并确认 classic 其它面板与非 V5 皮肤不受影响。

## 风险与边界

- 本次只跑离线契约测试与对比度计算，**未**启动预览/截图，也**未** build；因为改动未进 `dist`，像素级实测留给 W0 集成后执行。
- 2px 是 `box-shadow` 外扩而非布局 border：在高对比度/强制颜色模式（forced-colors）下可能被系统抑制，本批未覆盖该模式；若以后要兼容，需要在允许布局白名单下另评估。
- 只强化边界，没有重配七类的底色；`sm-seat`/`sm-cust` 同为金色、`sm-counter`/`sm-staff` 同为绿色是原有图例语义，未在本次范围改。
- 本机 skill 目录无 `game-ui-ux`（skill 查询返回 unknown），按仓库现有 V5 规则与任务边界执行，未改任何布局/尺寸/字体/事件；`.smlegend` 无 overflow hidden，外扩环预计不会被裁，仍以上面的真界面检查为准。
