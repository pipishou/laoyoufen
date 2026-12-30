# MB107′ · P1434 classic V5 残项 CSS-only 收口报告

> 执行者：执行子智能体 mb107-residual（叶子节点，未再委派）
> 仓库：`D:\项目\REA\REA\重构\老友粉店`，基准 `main @19bf81b0`（工作区有其它并行批次的改动，本批未碰）
> 技能自检：已加载 `laoyoufen-batch`；**本会话技能目录里没有 `game-ui-ux`**，按仓库 AGENTS.md 约定如实说明、未假装加载，按任务清单与既有 CSS 实测完成。

---

## 一、本批新增 / 修改的文件（仅这些）

| 文件 | 动作 | 说明 |
| --- | --- | --- |
| `game/src/ui/classic-v5-residual.css` | 新增 | 独立样式表，全部规则限定 `html[data-classic-skin="v5"]`；无 `!important`、无 `@media`、无 rgba 软影；只动颜色 / 边框 / 阴影 / 不透明度 / outline |
| `game/tools/mb107-residual.test.ts` | 新增 | 3 例静态契约与对比度测试（通过） |
| `runs/W0-mb107/before.json` | 实测基线 | preview 4275 注入前 computed 快照（含 recipe 首开横屏） |
| `runs/W0-mb107/after.json` | 实测收口后 | preview 4275 注入 `classic-v5-residual.css` 后的 computed 快照 |
| `runs/W0-mb107/measure_residual.py` / `_analyze_107.py` / `_diag_*.py` | 实测脚本 | 可复现：`python -X utf8 runs/W0-mb107/measure_residual.py --css game/src/ui/classic-v5-residual.css --out runs/W0-mb107/after.json` |
| `runs/W0-mb107/residual-report.md` | 新增 | 本报告 |

**未改**：`game/index.html`（由 W0 加 link）、`game/src/ui/classic-v5-deep.css`（保护 mb102/103/105 文本测试）、`hud.css`、sim / 经济 / 菜谱 / 客流 / 存档 / schema / server。

---

## 二、W0 需要做的一步接线

在 `game/index.html` 的样式表末尾（**必须在 `classic-v5-todaycards.css` 之后，最后一位**）加：

```html
<link rel="stylesheet" href="./src/ui/classic-v5-residual.css">
```

原因：本文件与 `classic-v5-deep.css` / `classic-v5-prefs.css` 的多条规则**特异度相同**（如 `.pane[data-pane] .nrow2.locked`），靠「后加载者胜出」覆盖旧的点线/虚线/inset 伪分隔线。加完需重新 `npm run -s build` 才会进入 dist（本次 preview 实测是用 Playwright `add_style_tag` 在 MB106 现有 dist 上注入样式表完成的，未改 dist）。

---

## 三、六项目标逐条对照（基线 → 收口后，均为 preview 实测 computed）

> 测试条件：`http://localhost:4275/`，1440×900 桌面进入 classic V5（`?mode=classic&seed=11` → 胡同铺 → 第一道配方 → 开档 → 关引导），预览为 MB106 现有 dist（其它并行批次尚未构建进 dist，未参与本次测量）。完整数据见 `before.json` / `after.json`。

### ① `.sechint`（弹窗内；区分深靛账册头与非头部）

| 位置 | 基线 | 收口后 | 对比度 |
| --- | --- | --- | --- |
| 非 `sechd` 头（recipe/staff/shop/perk 米纸 / 纸2 底） | `#5b4a31` on `#fbf0cd` = 7.47；on `#fff8e6` = 8.03 | `#26303c` on `#fbf0cd` = **11.75**；on `#fff8e6` = **12.62** | ≥4.5 ✅ |
| `sechd` 深靛头内（recipe 8 条、shop/collection 各 2 条） | `#d7c59f` on `#26303c` = 7.88 | `#f4e4bc` on `#26303c` = **10.61** | ≥4.5 ✅ |

- 全量扫七页签：收口后 `.sechint` 最低对比度 **10.61**（基线 7.47）；所有 `opacity: 1`。
- 说明：`runs/W0-mb103/gap-map.md` A1 记的 1.49:1 是旧值；`classic-v5.css:586` 已把非头 `.sechint` 改到 #5b4a31。本批 residual 仍将两类显式钉死为深靛 / 米金，依然 ≥4.5，并去掉任何依赖不透明度的写法（文件内 opacity 声明全部为 1）。

### ② 锁定态 `.mcell.lock` / `.tcard`（不用 opacity 压暗）

| 元素 | 基线 | 收口后 | 对比度 |
| --- | --- | --- | --- |
| `.mmap .mcell.lock` 本体 | opacity 1、bg `#f4e4bc`、color `#171820`、`1px dashed #7a4a36` | opacity **1**、bg `#f4e4bc`、color `#171820`、**1px solid #7a4a36**、shadow none | 14.03（文字） |
| `.mcell.lock b` / `.mlock` | `#7a4a36` on `#f4e4bc`，op 1 | 同色显式钉死、op 1 | **5.83** ✅ |
| `.tcard:not(.on)` | op 1（deep 已置 1）、color `#7a4a36`、bg `#fbf0cd`、`2px dashed #c9a26b`、shadow none | op **1**、color `#7a4a36`、bg `#fbf0cd`、**2px solid #7a4a36**、`inset 0 0 0 1px #c9a26b` | **6.45** ✅ |
| `.tcard.on`（对照组） | 2px solid #171820 / color #171820 on #fff8e6、硬影 2px | 未动（16.69） | 不受影响 |

- 锁定语义：不靠压暗；靠「`?` + `第 N 段` + 未达成无星」文案 + 米纸/木色 + 实线木框，与点亮的 `.tcard.on`（墨框 + 硬影 + 星）区分。
- 文件内全部 `opacity` 声明恒为 `1`（测试第三例断言集合 = {1}）。

### ③ 点线 / 虚线 / inset 伪线 → V5 实线

| 选择器 | 基线 computed | 收口后 computed |
| --- | --- | --- |
| `.lrow`（recipe/staff/shop/contest/ledger 各 pane；计数 2+2+2+2+2 可达项） | `border-bottom: 1px dotted rgba(0,0,0,0)` + `box-shadow: inset 0 -1px 0 #c9a26b` | `border-bottom: 1px solid #c9a26b` + `box-shadow: none` |
| `.empty2`（shop/contest/ledger） | dotted transparent + inset 伪线 | `1px solid #c9a26b` + none；文字 `#7a4a36` on `#fbf0cd` 6.45 |
| `.nrow2` / `.nrow2.locked`（collection，2 条） | `1px dashed transparent` + inset 伪线 | `1px solid #c9a26b` + none（`:last-child` 为 `none`，由 `.nrow2:last-child` 显式保留无底线） |
| `.mpage`（collection，2 个分组头） | `border-top: 1px dashed transparent` + inset 伪线 | `border-top: 1px solid #c9a26b` + none |
| `.tcard:not(.on)`（2 张） | `2px dashed #c9a26b` | `2px solid #7a4a36` |

### ④ `.shopmap` / `.ptree .pc` / `#topbar` / `#bottombar` 硬影硬边

| 元素 | 基线 | 收口后 |
| --- | --- | --- |
| `.shopmap` | 已是 V5：border `2px solid #171820`、shadow `inset 0 0 0 2px #7a4a36, 4px 4px 0 #352224`（mb103 deep 已做） | residual 以同值再钉一次（幂等），实测不变 |
| `.shopmap .sm`（2 个） | shadow `inset -2px -2px 0 rgba(90,70,50,0.18)`（旧沙色软影） | `inset -2px -2px 0 #7a4a36`（V5 木色硬内边） |
| `.smlegend .smk`（2 个） | 同上旧 rgba 软影 | 同上 `inset -2px -2px 0 #7a4a36`（仅换阴影，色值/对比见风险 D） |
| `.ptree .pc`（shop / perk 各测到 `pc blk red`、`pc rec red`；需玩到更多节点可复现 `pc blk/rec × 12`，见 `_diag_ptree.py`） | `pc blk *`：op 1（deep 已置）、`3px dotted #c9a26b`、bg `#fbf0cd`、color `#7a4a36`、硬影 3px；`pc rec *`：同上但 `3px dashed` + `outline: 2px dashed #7a4a36` | 未点亮节点（`:not(.can):not(.on)`）：op **1**、`3px solid #7a4a36`、bg `#f4e4bc`、color `#7a4a36`（cr **5.83**）、shadow `3px 3px 0 #352224`；`.rec` 同款实体 + `outline: 2px solid #171820`（宽度仍 2px，只改 style/color） |
| `.pc.can` / `.pc.on` | 原有点亮/可用态（实线彩色边、金底） | **未触碰**（residual 选择器 `:not(.can):not(.on)` 排除；测试断言文件不含 `.pc.can`/`.pc.on`） |
| `#topbar` | 已是 V5：border-bottom `3px solid #090d12`、shadow `0 3px 0 #7a4a36`（classic-v5.css 已修） | residual 同值再钉（幂等），实测不变；非 classic V5 不命中 |
| `#bottombar` | 已是 V5：border-top `3px solid #171820`、shadow `0 -3px 0 #d7a343` | 同上 |

### ⑤ `#hud .prefmodal` 设置弹窗整体 V5

| 元素 | 基线 / 收口后实测 | 来源 |
| --- | --- | --- |
| `.prefbox` | bg `#fbf0cd`、border `3px solid #171820`、shadow `4px 4px 0 #352224`（不变；residual 显式钉住） | classic-v5.css `.card` + prefs.css；residual `#hud .prefmodal .prefbox` 幂等 |
| `.prefrow`（body 10 条 + prefhelp 4 条） | **基线：`border-bottom: 2px dotted #c9a26b`** → **收口后：`2px solid #c9a26b`**；`.prefrow:last-child` 无底线 | `prefs.css:41` 原样是 dotted，本批唯一需补的项 |
| `.prefval` | `#171820` on `#fff8e6` cr **16.69**、`2px solid #171820`、硬影 `2px 2px 0 #352224` | prefs.css（已覆盖，未重复写） |
| `.prefval.off` | `#5b4a31` on `#f4e4bc` cr **6.75** | prefs.css |
| `.prefval.step` | `#171820` on `#d7a343` cr **7.75** | prefs.css |
| `.prefhelp` / `.prefhd2` | `#26303c` on `#f4e4bc` cr **10.61**；prefhelp inset shadow #c9a26b 2px | prefs.css |
| `.prefreset .prefval` | `#ffe6a9` on `#9d2f31` cr **5.94**、硬影 | prefs.css |
| `.prefclose` | `#171820` on `#d7a343` cr **7.75**、`2px solid #171820`、硬影 3px | prefs.css |
| `.prefhd` / `.prefhint` / `.preffoot` / `.prefnote` | 10.61 / 7.47 / 7.47 / 16.69，op 全 1 | prefs.css |

> 这些项在 baseline 已由既有文件覆盖，residual 不重复堆叠；只对 `.prefbox` 钉一条幂等规则、对 `.prefrow` 补实线。

### ⑥ 手机横屏 844×390 `recipe` 首开横向溢出

- 基线（`classic-v5-landscape-fix.css` 已在 dist）：首开 `recipe` pane `w=643`，`scrollWidth 1474 / clientWidth 1474`，**offenderCount 0**；`modalbody overflowX 0`；body `sw 1494 / cw 1494`（模态外层有自身的滚动容器，body 不横向溢出）；其余六个页签 `ox` 均 0。
- 结论：**原 +4px 溢出已被 `classic-v5-landscape-fix.css`（`@media (orientation:landscape) and (max-width:1023px) and (max-height:500px) and (pointer:coarse)`，`.rcol.narrow .subrow` 的 84px/minmax(0,1fr)/50px 列模板）修掉**。本批未新增媒体查询、未改任何宽度/布局；只能在报告标注「已由既有文件覆盖，实测 0 溢出」。
- 注入 residual 后复测：同样 offenderCount 0、overflowX 0，无回归。

---

## 四、测试与类型检查

```
cd game
npx vitest run tools/mb107-residual.test.ts --no-file-parallelism
 ✓ tools/mb107-residual.test.ts (3 tests) 14ms
 Test Files  1 passed (1) / Tests  3 passed (3)

npx tsc --noEmit
 exit 0
```

用例内容：
1. 规则全部以 `html[data-classic-skin="v5"]` 开头、只落在弹窗 pane / prefmodal / topbar / bottombar；声明属性白名单（color/background/opacity/border-style/border-color/border-bottom-style/border-bottom-color/border-top-style/border-top-color/outline-style/outline-color/box-shadow）；无 `!important`、无 `@media`、无 `rgba(`、无 `#d9c7a0`；opacity 恒 1；style 只用 solid/none；不碰 `.pc.can`/`.pc.on`。
2. 六组目标规则值逐条断言（sechint 双色、锁态、tcard、lrow/empty2/nrow2/mpage、shopmap/sm/pc/topbar/bottombar、prefbox/prefrow）。
3. 对比度函数：新配色全部 ≥4.5（#26303c on #fbf0cd 11.75；on #fff8e6 12.62；#f4e4bc on #26303c 10.61；#171820 on #f4e4bc 14.03；#7a4a36 on #f4e4bc 5.83；on #fbf0cd 6.45），并证明旧 opacity 压暗写法（#7a4a36 @.75 on #fbf0cd = 3.67；@.7 on #f4e4bc = 3.13；#5b4a31 @.72 on #fbf0cd = 3.77；#d7c59f @.72 on #fbf0cd = 1.33）均跌破 AA。

**未跑**：全量 vitest、`npm run build`、五门 / 截图探针——按任务分工留给 W0 集成时统一跑（本次并行工作区里有其它批次在改 `hud.ts` 等文件，全量结果不代表本批）。

---

## 五、风险与遗留

1. **加载顺序是硬依赖**：residual 与 deep/prefs 的同特异度规则靠「后加载胜出」。若 link 放在 `classic-v5-deep.css` 之前，`.nrow2`/`.lrow` 的透明边 + inset 伪线、`.tcard` 的虚线、`.prefrow` 的点线会回退。务必放在样式表最后并重新 build。
2. **选择器覆盖边界**：只作用于 `html[data-classic-skin="v5"]`，classic v1–v4 与默认皮肤完全不受影响（测试第一例逐条断言前缀）。
3. **手艺树 `.pc.rec` 的视觉变化**：原本是「虚线沙边 + 2px 虚线木色 outline」；收口后为「实线木色边 + 米金底 + 3px 墨硬影 + 2px 实线墨色 outline」，未点亮（`.blk`/`.rec`）与可用（`.can`，保留彩色实线边）/ 已点亮（`.on`，金底墨边）仍可区分。若后续测试对 `.pc rec` 的描边样式有旧断言（虚线），需要同步更新（当前定向 vitest 未发现冲突，deep 的 mb103 测试仍通过其自身文件片段判定，不扫新文件）。
4. **新发现、本批未修（越出 P1434 残项范围）**：`.smlegend .smk` 图例色块文字对比度不足——`sm-seat`：`#7a4a36` on `#d7a343` = **3.22**；`sm-kitchen`：`#7a4a36` on `#bf3a39` = **1.36**（基线即如此，本批只把它们旧 rgba 软影换成硬边，未改色）。建议记 P### 并后续按色块分别改字色（金底 `#171820`≈7.7、红底 `#fff8e6`≈5.0），或改为纯色无字块。
5. **横屏 recipe**：本批无新增规则；如果 W0 在集成中换了 `classic-v5-landscape-fix.css` 或改动 `.subrow` 列宽导致 +4px 复现，需要回看该文件而不是 residual。
6. **实测方式限制**：preview 4275 仍是 MB106 的 dist（未重建），residual 通过 `add_style_tag` 注入后量 computed；因此 `before.json` / `after.json` 的 DOM 是同一份 MB106 构建，只隔离了样式表差异。进入正式 dist 需 W0 改 `index.html` 并 build 后复测一次（重点看 `.prefrow` 实线、`.nrow2` 实线、`.pc.blk` 实线与 `ptree` 多节点状态）。

---

## 六、复现命令

```powershell
cd D:\项目\REA\REA\重构\老友粉店
# 1) 基线（不注入）
python -X utf8 runs/W0-mb107/measure_residual.py --out runs/W0-mb107/before.json
# 2) 收口后（注入 residual）
python -X utf8 runs/W0-mb107/measure_residual.py --css game/src/ui/classic-v5-residual.css --out runs/W0-mb107/after.json
# 3) 摘要对比
python -X utf8 runs/W0-mb107/_analyze_107.py
# 4) 单测与类型
cd game
npx vitest run tools/mb107-residual.test.ts --no-file-parallelism
npx tsc --noEmit
```

> 说明：`runs/W0-mb107/` 目录下还有其它并行批次的文件（p1431/p1433/p1437 等），不是本批产出，本批未改动它们。
