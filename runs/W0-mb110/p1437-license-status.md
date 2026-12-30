# MB110′ · P1437 许可 / 专业素材 / 生产图标替换状态核对

- 批次：MB110′
- 任务：P1437（只读核对；不采购、不改许可状态、不替换生产图标/产品文件）
- 仓库：`D:\项目\REA\REA\重构\老友粉店`，main 基线 `8901c328`
- 编写：MB110′ 子智能体 `mb110-device-license`，2026-12-30
- 审计日志：`runs/W0-mb110/p1437-audit.log`（本轮命令原始输出）
- 前置材料：`runs/W0-mb109/p1437-notes.md`、`runs/W0-mb109/p1437-license-checklist.md`

---

## 0. 一页结论

| 事项 | 本轮核对结果 | 结论 / 状态 |
| --- | --- | --- |
| 生成器 `make_pwa_icons.py` 与四张生产 PNG 的像素关系 | 四张图全部 RGBA 逐像素 0 差异；合计 **0 / 562,176** 像素不一致；alpha 0 差异；尺寸/格式相同 | **已验证像素一致** |
| 生成器自带测试 | 4 tests OK；含「无 `--out` 必须失败」「测试前后生产图标 SHA-256 不变」 | 通过（只读运行） |
| 生成文件字节 / SHA-256 | 四张全部不同（生成物比生产多 36–446 B）；SHA-256 四个全变 | 记录在案；**不能按文件哈希宣称相同** |
| 生产图标替换（只替换四张 PNG） | 图素层面可安全做；但 `assets.manifest.json` 为四张图固定了旧 `sha256`，**直接覆盖会让清单核对失败**，必须同一产品批同步更新 4 个 `sha256`（许可/审核字段保持不动） | **可安全做（有条件、未执行）**。本包没有替换任何文件 |
| 根目录 LICENSE / 代码许可文本 | 仓库根无 `LICENSE`/`LICENCE`/`COPYING`/`NOTICE`；README 第 52 行只写了一句「代码 MIT。」 | **blocked** |
| `assets.manifest.json` 10 条资产 | 10/10 `status=draft`、`license.spdx=unknown`、`license.file/commercial/territory` 为空、`review.*` 全空；`asset_manifest.py` PASS assets=10 errors=0 gaps=12 | **blocked** |
| 字体许可（Fusion Pixel 12px SC 子集 + 全量） | `source.type=unknown`、`license.spdx=unknown`；仓库未附上游许可文本；子集版经过本仓多次再子集化（属修改） | **blocked** |
| 专业美术素材 / 风格锚图 / 正式商用素材 | README 明言风格锚图仅内部参照、不作发布资产；无采购、无授权凭证、无正式替代素材 | **blocked** |
| 许可状态为 `approved` 的条目 | 0 条；本轮未修改任何许可/审核字段 | 未批准 |

> 一句话：**四张 PWA 图标是「同一幅画重新编码」——像素没变，文件哈希变了；许可与专业素材仍卡在法务/老板的书面授权，不能用「图标可复现」替代清权。**

---

## 1. 核对范围与只读证明

### 1.1 只读范围

- 读了：`tools/gate/make_pwa_icons.py`、`tools/gate/test_pwa_icons.py`、`game/public/assets.manifest.json`、`README.md`、`game/public/manifest.json`、`game/index.html`、`game/public/sw.js`、`game/public/icons/*.png`、`runs/W0-mb109/p1437-*`。
- 只用生成器把图写到系统临时目录（`%TEMP%\mb110_icons_<随机>\`），逐像素比对后已删除（日志 `temp_removed=True`）。
- 未写 `game/` 下任何文件；未打开编辑器、未 build、未 commit、未 deploy。
- 未购买任何东西；未创建/修改 `LICENSE`；未把任何资产改成 `approved`；未改 `assets.manifest.json`。

### 1.2 本轮实际执行的核对

```powershell
cd 'D:\项目\REA\REA\重构\老友粉店'
python -X utf8 tools/gate/test_pwa_icons.py
# Ran 4 tests in 0.505s / OK
# PIXEL_MATCH favicon-32.png 32x32 mismatches=0
# PIXEL_MATCH icon-192.png 192x192 mismatches=0
# PIXEL_MATCH icon-512.png 512x512 mismatches=0
# PIXEL_MATCH icon-512-maskable.png 512x512 mismatches=0

# 生成到独立临时目录（不改生产文件）
$tmp = Join-Path $env:TEMP ('mb110_icons_' + [guid]::NewGuid().ToString('N'))
python -X utf8 tools/gate/make_pwa_icons.py --out $tmp
# 用 Get-FileHash 取生产/生成两侧 SHA-256 与字节数；用 Pillow 解码 RGBA 比较
# 最后 Remove-Item -Recurse -Force $tmp

python -X utf8 tools/gate/asset_manifest.py
# RESULT: PASS assets=10 errors=0 gaps=12
python -X utf8 tools/gate/asset_manifest.py --self-test
# cases=20 caught=20
```

`test_pwa_icons.py` 四个用例全部 `ok`：

1. `test_generation_succeeds_and_writes_exact_four_files` — 生成成功且只产出四个指定文件名；
2. `test_generated_icons_match_reference_pixels` — 与生产图逐 RGBA 像素比较为 0 差异；
3. `test_generated_icons_are_opaque_rgba_pngs` — 生成物为 PNG、RGBA、对应尺寸、全不透明；
4. `test_cli_requires_out_and_leaves_originals_untouched` — 无 `--out` 必须报错且不写任何文件；测试前后四张生产图标 SHA-256 相同（原图未被测试改动）。

### 1.3 对比口径说明

`test_pwa_icons.py` 文件头写明：比较口径是 **Pillow 解码后的 RGBA 字节（含 alpha）**，不是文件 SHA-256；PNG 编码器/元数据可能让文件字节不同，但像素必须完全一致。本审计按同一口径复核了文件字节、SHA-256 与 alpha 极值。

---

## 2. 四张图标逐项对比

### 2.1 像素 / alpha / 尺寸

| 文件 | 生产/生成尺寸、模式 | RGBA 像素数 | RGBA 不一致像素 | alpha 不一致 | 生产 alpha 范围 | 生成 alpha 范围 | 结论 |
| --- | --- | ---: | ---: | ---: | --- | --- | --- |
| `game/public/icons/favicon-32.png` | 32×32 / RGBA，两侧相同 | 1,024 | **0** | 0 | (255, 255) | (255, 255) | 逐像素一致 |
| `game/public/icons/icon-192.png` | 192×192 / RGBA，两侧相同 | 36,864 | **0** | 0 | (255, 255) | (255, 255) | 逐像素一致 |
| `game/public/icons/icon-512.png` | 512×512 / RGBA，两侧相同 | 262,144 | **0** | 0 | (255, 255) | (255, 255) | 逐像素一致 |
| `game/public/icons/icon-512-maskable.png` | 512×512 / RGBA，两侧相同 | 262,144 | **0** | 0 | (255, 255) | (255, 255) | 逐像素一致 |
| **合计** | — | **562,176** | **0** | **0** | — | — | 四张均完全一致 |

补充：`equal_rgba=True` 四张全为真；两侧每个像素的 alpha 都是 255（与 `assets.manifest.json` 里四张图 `"alpha": false` 的登记一致），不存在透明边/半透明像素差异。生成器参数：favicon-32 / icon-192 / icon-512 为 `purpose=any coverage=0.94`，icon-512-maskable 为 `purpose=maskable coverage=0.66`。

### 2.2 文件字节与 SHA-256（明确不同）

| 文件 | 生产字节 | 生成字节 | 字节差 | 生产 SHA-256 | 生成 SHA-256 |
| --- | ---: | ---: | ---: | --- | --- |
| `favicon-32.png` | 233 | 269 | +36 | `f59e9b6f071edfdc2a5af267565616b7d9452343ba08567ed9038668852e9e03` | `2053bc592fabf315ebe7044eafde4be21885606f2f2e78b74c5d7523d2701930` |
| `icon-192.png` | 672 | 817 | +145 | `41821583462c22cbaa0e7dafa6bf2280737c86ca78c29c2c9607feb6709e2104` | `213506a2bdf843ebf83a91cab97825be6c833f80eba8b9b43cde8153ca65024c` |
| `icon-512.png` | 2,041 | 2,487 | +446 | `a8beeb47b143591786cb1e68becf70332ba4276d3dfb11bd8b38408cb2deb449` | `c912debfbb604dfc57bb0e49de8c262ddd6a8fa9660e4f840477ec3927e456ba` |
| `icon-512-maskable.png` | 2,037 | 2,480 | +443 | `c9be900aad223abec2e8a2d5c5f47e61e76640591d9e77b6630b4c9f9479294b` | `826e5d7ae86150146130c2d7ad5ea66e4795b698c5561bd725a5fc1436942bed` |

- 解释：解码后的画布完全一样，差异只在 PNG 编码后的字节（生成物略大；很可能是编码参数/块差异，本包未进一步归因）。**视觉、尺寸、alpha 安全**；但**任何按文件 SHA-256 对齐的地方都会看到变化**。
- `assets.manifest.json` 的四张图标当前 `sha256` 恰好等于上表的**生产 SHA-256**（`f59e9b6f…`、`41821583…`、`a8beeb47…`、`c9be900a…`）。这是替换时必须一起处理的硬约束。

---

## 3. 生产图标替换：是否可安全做？

### 3.1 结论

**仅就「用现有 `tools/gate/make_pwa_icons.py` 重新生成并替换 `game/public/icons/` 下四张 PNG」这一动作：图素层面可安全做；但必须同一产品批一起更新 `assets.manifest.json` 的四个 `sha256`，否则不安全（清单校验会红）。本包未执行替换。**

- 可安全的部分：四张图逐像素、逐 alpha 与生产现状完全一致；尺寸、文件名、`purpose`、无透明通道的约定都不变；`game/public/manifest.json`、`game/index.html`（`apple-touch-icon` 指 `./icons/icon-192.png`；favicon 的 `data:,` 链接不涉及这些文件）、`game/public/sw.js` 的 `SHELL` 路径都不用改；`sw.js` 的缓存名含 `BUILD`，正式构建变更后自动换新缓存。
- 不可直接做的部分：生成字节与生产字节不同 → 四个文件 SHA-256 全部改变；而 `game/public/assets.manifest.json` 每个图标条目都固定了旧 `sha256`。若只覆盖 PNG 不动 manifest，`asset_manifest.py` 对四张图的哈希核对会失败（当前是 PASS、gaps=12）。
- 因此「安全替换」的最小范围是：**4 张 PNG + `assets.manifest.json` 的 4 个 `sha256`（以及必要且属实的说明字段）**；不要动 `status`（保持 `draft`）、`license.*`（保持 unknown/null）、`review.*`（保持 null）。替换图标不产生任何清权效果。
- 如果主窗的约束是「本轮绝不碰 manifest、绝不产生字节变化」：那就**不要替换**；现状与生成器已经是同一幅图，替换只带来文件哈希变化，没有视觉收益（除非目的是让仓库内可由脚本重建并同步记录）。

### 3.2 若另开产品批执行，建议步骤（本包未做）

1. 确认改的是四张生产 PNG，不用生成器碰任何字体/许可/审核字段。先记录替换前 SHA-256（本文件 §2.2 生产列）。
2. `python -X utf8 tools/gate/make_pwa_icons.py --out game/public/icons`（或先生成到临时目录核对再覆盖）。
3. 用生成后的 SHA-256 更新 `game/public/assets.manifest.json` 里 `pwa-icon-favicon-32`、`pwa-icon-192`、`pwa-icon-512`、`pwa-icon-512-maskable` 四个条目的 `sha256`；`status` 仍 `draft`、许可/审核字段不变。`source.author` 仍写历史来源；如要补「现由 tools/gate/make_pwa_icons.py 可重建」只写事实，不改许可结论。
4. 验证：`python -X utf8 tools/gate/test_pwa_icons.py`（4 ok）；`python -X utf8 tools/gate/asset_manifest.py`（PASS，gaps 不应被人为清零）；`--self-test`（20/20）；构建后确认 `manifest.json` 四图标路径/尺寸未变；真机/PWA 安装图标缓存刷新（换 `BUILD` 后 SW 缓存名变化）。
5. 若任何一步无法同时改 manifest：停止替换，不要留下 PNG 与清单哈希不一致的中间态。

### 3.3 引用面登记（若替换需回归的位置）

- `game/public/manifest.json`：icons 四项 → `icons/favicon-32.png`（32×32，any）、`icons/icon-192.png`（192×192，any）、`icons/icon-512.png`（512×512，any）、`icons/icon-512-maskable.png`（512×512，maskable）。
- `game/index.html`：`apple-touch-icon` → `./icons/icon-192.png`；favicon 为内联 `data:,`，不指向这四张文件。
- `game/public/sw.js`：`SHELL` 预缓存 `./icons/icon-192.png`、`./icons/icon-512.png`；缓存名 `laoyoufen-` + `BUILD`。
- `game/public/assets.manifest.json`：四条 `pwa-icon-*` 的 `sha256`（替换必改）、`usage` 文字（只作说明）。

---

## 4. 许可 / 专业素材：仍 blocked 的清单

### 4.1 现状盘点（只读）

- 仓库根目录没有 `LICENSE`、`LICENCE`、`COPYING`、`NOTICE` 文件。
- `README.md` 第 52 行只有一句：「代码 MIT。美术风格锚图仅作内部风格参照，不作发布资产。」——**这不等同于合规的许可文件**：没有版权人、年份、完整条款文本，也与资产清单里 `license.spdx=unknown`/`draft` 对不上；本包不据此认定代码已清权。
- `game/public/assets.manifest.json`：`asset_count=10`（4 个 icon + 4 个 code + 2 个 font），**10/10 `draft`**；每条 `license.spdx=unknown`、`license.file=null`、`commercial=null`、`territory=null`、`review.by/date/noThirdPartyMarks/aiHumanChecked` 全为 `null`。资产清单自己的 `note` 写明：`draft` 表示来源或许可尚未全部核实，**不得当作已授权素材对外发布**；`approved` 必须同时满足 `source` 已知、`license.spdx` 已知、`license.commercial=true`、`license.file` 存在、`review` 已签。
- `python tools/gate/asset_manifest.py` 结果：`PASS assets=10 errors=0 gaps=12`——PASS 只是清单结构/哈希/字段一致性通过，**12 个 gaps 正是未清权的登记**，不是清权通过。
- 4 个 icon 的 `source.type=code`（PIL 16 格网格绘制，历史提交 `pipishou`，旧生成脚本已不在仓库）；4 个 code 资产是 `game/src/ui/pixelV5Art.ts`、`pixelV5.ts`、`game/src/render/liveFx.ts`、`posterCanvas.ts`；2 个 font 是：
  - `font-fusion-pixel-12px-sc-subset` → `game/src/ui/fonts/fusion-pixel-12px-proportional-sc.woff2`（约 69,404 B，运行时 `@font-face` 使用；来源记为 TakWolf/fusion-pixel-font 上游 2026.11.10 的 12px proportional OTF woff2，zh_hans 子集并经本仓多次再子集化）；
  - `font-fusion-pixel-12px-sc-full` → `game/src/ui/fonts/fusion-pixel-12px-proportional-sc.full.woff2`（约 694,824 B，离线备份，当前 `@font-face` 未引用）。
  - 两条字体登记均为 `source.type=unknown`、`license.spdx=unknown`，`license.note` 写明仓库未随附上游许可文本、离线环境未核实条款。
- 无任何采购记录、授权书、发票、第三方素材授权凭证。

### 4.2 blocked 清单与需要老板/法务提供什么

| # | blocked 项 | 现在缺什么 | 需要老板提供 | 需要法务提供/签署 | 解除 blocked 的判据 |
| --- | --- | --- | --- | --- | --- |
| L-1 | 仓库/LICENSE 正式许可文本 | 根目录无 LICENSE 文件；README 只有「代码 MIT。」一句 | 确认版权人/权利人主体、年份、发布形态（对外商业发布还是内部）；是否同意代码采用 MIT | 出具或签审完整 LICENSE 文本（版权人行、年份、许可范围、免责声明）；明确是否覆盖美术/字体/音频，还是只覆盖代码 | 仓库落下正式 LICENSE 文件并通过法务签审；资产清单 license 字段与之对应，而不是仅 README 一句 |
| L-2 | `assets.manifest.json` 全部 10 条资产的清权与审核 | 10/10 `draft`、`license.spdx=unknown`、`commercial/territory/file` 空、`review.*` 全空 | 逐条确认来源与可商用意图；提供预算/采购授权（若走采购） | 逐条核实来源；给出 SPDX、许可文件路径、是否可商业使用、地域范围；完成 `review.by/date/noThirdPartyMarks/aiHumanChecked` 实质审核后签署；确认第三方商标/字体名/形象无冲突 | 资产清单 `note` 的 approved 条件逐条满足（source 已知、license.spdx 已知、commercial=true、file 存在、review 已签）；本轮不代填、不预签 |
| L-3 | 字体 Fusion Pixel 12px SC（subset + full）商用许可 | 未附上游许可文本；`source.type=unknown`；子集版经过修改（多次再子集化）；未核实的 Reserved Font Name（保留字体名）/署名要求 | 决定是否商业发布、是否接受该字体、若不可接受则批预算采购可商用字体替换 | 核实上游版本（2026.11.10）与仓库许可原文（许可证类型、是否允许修改/子集化/再分发/商用/地域、是否保留字体名、需附哪些版权与许可声明）；就「已修改子集」给书面结论；若不允许则明确「必须替换」 | 法务书面结论 + 许可全文与署名落档；manifest 两条 font 的 license/source/review 真实更新；若替换字体，走独立产品批并重新核验渲染 |
| L-4 | 专业美术 / 风格锚图 / 正式发布素材 | README 写明风格锚图仅内部风格参照、不作发布资产；无正式授权素材与采购凭证 | 明确是否要发布、发布范围与预算；决定「自制原创」还是「购买商业授权」；提供采购授权 | 明确风格锚图只作内部参考的法律口径；审查拟用正式素材（插画、图标、音效、BGM 等）的授权链条与署名要求；审查是否需避让第三方作品名/形象 | 取得可覆盖实际发布方式（端、地域、期限、渠道）的授权文件并归档，或全部替换为有完整原创/职务作品/采购凭证的资产；在此之前保持「内部参照、不作发布资产」 |
| L-5 | 采购/第三方授权凭证 | 未购买任何东西；无授权书/发票/许可 key | 批预算、指定采购主体与可接受的授权类型 | 审阅 EULA/授权范围（是否含商业、分发、修改、地域、期限）并签收 | 授权书/发票/许可文件入档且与 manifest 条目一一对应；缺任一项仍 blocked |
| L-6 | `approved` 状态与对外宣称 | 当前 0 条 approved；本轮禁止改状态 | 明确谁有权批准 | 完成实际审核并签字（AI 不能自审自批） | 全部前置完成前，对外只能表述「许可核实中 / draft」；不得宣称已清权 |

### 4.3 需要明确区分的两件事

1. **图标可复现 ≠ 图标已清权**：图标是代码绘制（`source.type=code`），像素可被生成器重建只说明可复现/可回归；`license.spdx` 仍是 `unknown`、根目录仍无 LICENSE、没有审核签署。替换图标不会把 status 变成 approved，也不能消除 gaps。
2. **代码可用 ≠ 字体/美术可商用**：README 的「代码 MIT」不能外推到字体文件和美术风格锚图。字体是独立第三方（或需核实）来源，必须单独拿许可文本或替换；风格锚图当前只允许内部参考。

---

## 5. 复现命令（只读）

```powershell
cd 'D:\项目\REA\REA\重构\老友粉店'

# 1) 生成器自带测试（会自行在临时目录生成并清理；测试内校验生产图标 SHA 前后未变）
python -X utf8 tools/gate/test_pwa_icons.py

# 2) 手动生成到临时目录，避免覆盖生产；比对后删除
$tmp = Join-Path $env:TEMP ('mb110_icons_' + [guid]::NewGuid().ToString('N'))
python -X utf8 tools/gate/make_pwa_icons.py --out $tmp
foreach ($n in 'favicon-32.png','icon-192.png','icon-512.png','icon-512-maskable.png') {
  $p = Join-Path 'game/public/icons' $n
  $g = Join-Path $tmp $n
  "$n prod=$((Get-FileHash -Algorithm SHA256 -LiteralPath $p).Hash.ToLower()) gen=$((Get-FileHash -Algorithm SHA256 -LiteralPath $g).Hash.ToLower())"
}
# 用 Pillow 解码 RGBA 逐像素比较（口径同 test_pwa_icons.py）；本轮结果见 §2
Remove-Item -Recurse -Force -LiteralPath $tmp

# 3) 资产清单结构/锁文件核对（只读）
python -X utf8 tools/gate/asset_manifest.py
python -X utf8 tools/gate/asset_manifest.py --self-test
```

本轮原始输出已落 `runs/W0-mb110/p1437-audit.log`；`device-readiness.json` 与本文件互不依赖。

---

## 6. 本包边界复述

- 未购买、未联系任何供应商；未创建或修改 `LICENSE`；未将任何资产/许可状态改为 `approved`。
- 未替换 `game/public/icons/*.png`，未改 `assets.manifest.json`、`manifest.json`、`index.html`、`sw.js` 或任何产品/UI/sim 文件。
- 未 build、未 commit、未 deploy。
- 图标结论仅针对「现有生成器的四张图与现生产四张图的 RGBA 一致」及「替换时必须同步更新清单 sha256」；不构成法律意见，许可结论以法务签署为准。
