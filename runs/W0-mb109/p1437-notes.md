# P1437 资产可复现与许可边界（MB109′）

- 日期：2026-12-30
- 开工基线：`main@4a7413c8`（本批没有 commit / build / deploy）
- 写入范围：仅新增本说明、`p1437-license-checklist.md`、`tools/gate/make_pwa_icons.py`、`tools/gate/test_pwa_icons.py`；未改产品 UI、sim、PWA manifest、`assets.manifest.json` 或四张原 PNG。

## 一句话结论

四张 PWA 图标已能从同一份文档化 16×16 网格和固定色板重复生成，**解码后的 RGBA 与现存四张 PNG 逐像素完全一致（0 个不一致像素）**；但这只证明“画得回来”，不等于拿到许可。资产清单仍是 **10 条全部 `draft`、10 条许可 `unknown`**，签审和商业授权字段全空，专业素材采购也仍待拍板。

## 二、可复现脚本与用法

新增 `tools/gate/make_pwa_icons.py`（Pillow，Python 3.9 本机实测）。

```powershell
# 只输出到临时目录；--out 必填，没有默认输出目录
python -X utf8 tools/gate/make_pwa_icons.py --out <临时目录>

# 逐像素验收（4 个用例）
python -X utf8 tools/gate/test_pwa_icons.py
```

脚本边界：

- `--out` 为必填参数，缺少时 argparse 直接拒绝；脚本不会默认写入或覆盖 `game/public/icons`。本批实测只写临时目录，四个原文件 SHA-256 前后不变。
- 生成时只读脚本内的网格、色板、尺寸/覆盖规格，不读取现有 PNG。
- 网格与色板来自对现存 PNG 的实测；“能重建”不等于“有权发布”。许可状态见下。

### 文档记载与实测补充

依据 `docs/手机BJ′-2026-11-28.md` §2.1（第 60–61 行）：

- 原 `game/.tmp_make_icons.py` 用 PIL、16 格像素网格生成四图；该临时脚本已不在仓库；
- `icon-512-maskable.png` 主体占画布 **0.66**，其余 **0.94**；
- 文档点名的颜色是墨底、米白、红汤、绿酸笋、金豆豉。

对现存 PNG 实测后固定进脚本的完整色板（都是不透明 RGBA）：

| 符号 | 用途 | RGBA | 十六进制 | 来源 |
| --- | --- | --- | --- | --- |
| `b` | 墨底 | `(47, 33, 24, 255)` | `#2f2118` | 文档 + 原图 |
| `w` | 米白 | `(255, 253, 246, 255)` | `#fffdf6` | 文档“米白”的实际像素值 |
| `r` | 红汤 | `(181, 73, 58, 255)` | `#b5493a` | 文档 + 原图 |
| `s` | 沙色（碗脚、两处小点） | `(201, 178, 143, 255)` | `#c9b28f` | **文档未点名，四图实测均有，缺它无法逐像素吻合** |
| `g` | 绿酸笋 | `(47, 125, 79, 255)` | `#2f7d4f` | 文档 + 原图 |
| `y` | 金豆豉 | `(184, 145, 47, 255)` | `#b8912f` | 文档 + 原图 |

几何规则：画布填满墨底；16×16 网格居中，覆盖系数为 `c`，则

```text
origin = size × (1 − c) ÷ 2
step   = size × c ÷ 16
第 i 条边界 = floor(origin + i × step)，i = 0..16
```

脚本用 `fractions.Fraction` 精确计算 `0.94 = 47/50`、`0.66 = 33/50`，不依赖浮点舍入；每个非底色的逻辑格填满 `[x_i, x_{i+1}) × [y_j, y_{j+1})`。四张图共用同一网格，差异只在 `size × coverage`。

## 三、四张 PNG 对比结果

验收口径：Pillow 打开后用 `.convert("RGBA")` 解码，对全部像素的 RGBA 四通道逐字节比较（`test_pwa_icons.py` 的 `diff_rgba_pixels`），**不是比较文件名、PNG 压缩字节或 ICC 元数据**。

| 图标 | 尺寸 | purpose | 覆盖系数 | 不一致 RGBA 像素 | 不一致占比 |
| --- | --- | --- | --- | --- | --- |
| `game/public/icons/favicon-32.png` | 32×32 | `any` | 0.94 | **0 / 1,024** | 0% |
| `game/public/icons/icon-192.png` | 192×192 | `any` | 0.94 | **0 / 36,864** | 0% |
| `game/public/icons/icon-512.png` | 512×512 | `any` | 0.94 | **0 / 262,144** | 0% |
| `game/public/icons/icon-512-maskable.png` | 512×512 | `maskable` | 0.66 | **0 / 262,144** | 0% |
| **合计** | — | — | — | **0 / 562,176** | **0%** |

单元测试实跑输出：

```text
PIXEL_MATCH favicon-32.png 32x32 mismatches=0
PIXEL_MATCH icon-192.png 192x192 mismatches=0
PIXEL_MATCH icon-512.png 512x512 mismatches=0
PIXEL_MATCH icon-512-maskable.png 512x512 mismatches=0
Ran 4 tests in 0.496s
OK
```

四个用例分别验证：① 命令行成功且临时目录恰好产出四个文件；② 解码 RGBA 逐像素 0 不一致；③ 输出确为不透明 RGBA PNG 且尺寸正确；④ 省略 `--out` 会失败且原图未被改动。

### 字节层差异（不影响逐像素结论，但不能忽略）

**像素一致 ≠ 文件字节一致。** 现存 PNG 与本机 Pillow 重新编码的 PNG 压缩字节不同；如果直接用生成文件替换原文件，manifest 里记录的 `sha256` 会变，必须走“授权决定 → 允许更新图标 → 同步更新 manifest 的 sha/bytes”的变更流程。本批没有替换、没有改清单。

| 图标 | 原文件大小 / SHA-256 前 16 位 | 新生成大小 / SHA-256 前 16 位 | 文件字节一致？ |
| --- | --- | --- | --- |
| `favicon-32.png` | 233 B / `f59e9b6f071edfdc` | 269 B / `2053bc592fabf315` | 否 |
| `icon-192.png` | 672 B / `41821583462c22cb` | 817 B / `213506a2bdf843eb` | 否 |
| `icon-512.png` | 2041 B / `a8beeb47b1435917` | 2487 B / `c912debfbb604dfc` | 否 |
| `icon-512-maskable.png` | 2037 B / `c9be900aad223abe` | 2480 B / `826e5d7ae8615014` | 否 |

原图完整 SHA-256 在 `game/public/assets.manifest.json` 中保持不变；重新生成文件的完整 SHA-256 可由脚本输出复算。

## 四、清单现状：10 条仍全部 draft / unknown

本批只读复跑：

```text
python -X utf8 tools/gate/asset_manifest.py
RESULT: PASS  assets=10 errors=0 gaps=12

python -X utf8 tools/gate/asset_manifest.py --self-test
SELFTEST RESULT: PASS  cases=20 caught=20
```

这里的 `PASS` 是**清单结构、文件存在性、SHA-256、尺寸/格式/色板覆盖和禁止路径自检通过**，不是许可通过。`gaps=12` 的来源是 10 条“尚未签审” + 2 条字体“未随附许可文本”。逐条现状：

| 类别 | id | `source.type` | `status` | `license.spdx` | `license.file` | `commercial` | `review.*` |
| --- | --- | --- | --- | --- | --- | --- | --- |
| PWA 图标（4） | `pwa-icon-favicon-32`、`pwa-icon-192`、`pwa-icon-512`、`pwa-icon-512-maskable` | `code` | `draft` | `unknown` | `null` | `null` | 四项全 `null` |
| 代码资产（4） | `code-pixel-v5-art`、`code-pixel-v5-binding`、`code-livefx-particle`、`code-poster-canvas` | `code` | `draft` | `unknown` | `null` | `null` | 四项全 `null` |
| 字体（2） | `font-fusion-pixel-12px-sc-subset`、`font-fusion-pixel-12px-sc-full` | `unknown` | `draft` | `unknown` | `null` | `null` | 四项全 `null` |

补充事实：

- 10 条全部 `license.territory=null`；`review.by`、`review.date`、`review.noThirdPartyMarks`、`review.aiHumanChecked` 全为 `null`。
- 仓库根**没有** `LICENSE` / `LICENCE` / `COPYING` / `NOTICE` 文件。`README.md` 的 License 段只有一句：“代码 MIT。美术风格锚图仅作内部风格参照，不作发布资产。” 这不是随附的正式许可文本，也没有版权人/年份，更不能当作字体或图标已获商业授权的凭证。
- 图标在 manifest 中的 `source.author` 写的是 `pipishou（提交者，commit 76fdbd41）`，只证明提交来源，不等于已确认职务作品/委托作品权属或商业授权。
- 两份字体的 `source.author` 指向上游 `TakWolf/fusion-pixel-font`（2026.11.10 的 12px-proportional-otf.woff2 包），但 `source.type` 仍为 `unknown`，仓库未随附上游许可证，商业许可、署名/再分发等义务未在本批离线核实。

## 五、转 `approved` 前缺什么（详表见 `p1437-license-checklist.md`）

`tools/gate/asset_manifest.py` 的硬条件是：`status=approved`；`source.type` 不能是 `unknown`，`source.type=code/original/commission/third-party` 时 `source.author` 非空；`license.spdx` 不是 `unknown/noassertion/none`；`license.commercial=true`；`license.file` 是存在的仓库相对路径；`review.by`、`review.date` 非空且 `review.noThirdPartyMarks=true`。字体必须有 `license.file`；`source.type=third-party` 还要求已知 `spdx`、商业许可为 `true` 且有许可文本/采购凭证；`source.type=ai` 必须 `review.aiHumanChecked=true`。

但**填字段只是记录，不是授权本身**。转 approved 之前，老板/法务至少要拿到或确认：

1. **权属与正式许可文本**：确认代码、图标、字体各自的版权人/授权方；补正式 `LICENSE` 或逐资产许可文本，写明版权人、年份、许可名称与版本；确认美术风格锚图仍被排除在发布资产之外。
2. **商业授权范围**：是否允许商业使用、可使用的产品/版本、地域、期限、修改/再分发/署名义务；`license.territory` 目前虽然未被校验器列为 approved 硬条件，但法务记录不能留空就当作无地域限制。
3. **人工签审**：有资格的审阅人逐条确认并留下 `review.by`、`review.date`、`review.noThirdPartyMarks=true`；确认无第三方标识/来源不清素材混入；若有 AI 参与须如实标注并完成人工复核。
4. **字体单独处理**：先核实 TakWolf 上游许可证文本与商业条款，随仓库保存；若上游条款不满足需求，则采购商业字体授权或替换字体，再更新 `source.type`、许可字段与文件哈希。
5. **专业素材采购**：本批没有询价、采购或签收任何新素材；是否采购商业美术/字体、预算和范围仍待老板决定。

## 六、给老板/法务的决策选项（本批不拍板）

| 选项 | 做法 | 涉及范围 | 代价与风险 | 达到什么结果 |
| --- | --- | --- | --- | --- |
| **A：确认自有 + 补齐正式许可并签审** | 由权属人书面确认自有代码/图标权属；选择并加入正式 LICENSE（许可类型由权属人/法务定，例如是否 MIT）；法务确认商业使用与地域；指定审阅人签审。 | 主要可先覆盖 4 个代码资产 + 4 个 PWA 图标；README 已把美术风格锚图排除在发布资产外。 | 需要老板/法务投入核对与签审时间，可能有法务顾问费用；若提交者/外部协作者权属不清，or 字体不在自有范围内，不能只靠填字段过关。 | 权属清楚后，这 8 条可满足校验器条件转 approved（仍需人来做）；字体不因此自动获批。 |
| **B：取得第三方授权/采购授权或替换** | 对字体核实上游许可并落盘许可文本；对需要商业授权或来源不清的素材采购授权/正式字体授权，必要时替换后重新跑可复现与哈希。 | 2 份字体，以及若决定采购的专业美术/字体素材。 | 需要采购预算、询价/签约周期，替换会带来字体/图标/样式改动与重测；商业授权可能有地域、期限、署名、分发限制。 | 字体/第三方资产具备 `license.file`、明确商业许可和签审证据后可转 approved；采购部分是新增范围，仍待选型。 |
| **C：维持 draft/unknown，暂不作为已获授权资产发布** | 不做新的法务确认和采购，清单原样保留，继续只按未清权素材做内部开发/验证。 | 全部 10 条。 | 不新增费用，但“可商业发布/可公开上线”的结论继续缺位，发布审批被卡；技术债保留，以后仍要回到 A 或 B。 | 状态透明、不造假；但不会新增 approved 条目，也不应在对外发布时宣称已清权。 |

技术侧不替老板/法务选：A 与 B 可以并行、互不替代（A 处理自有内容，B 处理第三方字体/采购），C 是暂缓。推荐先让法务确认权属边界和字体上游条款，再决定预算与是否采购；“脚本可复现”只解决技术证据，不解决授权。

## 七、仍缺什么 / 下一步

- 缺正式 `LICENSE` 与版权人/年份；缺有权签审人的确认；缺商业使用/地域的书面依据。
- 缺两份字体上游许可证文本与商业条款核实；`source.type` 仍是 `unknown`。
- 缺专业素材是否采购、预算与供应商的决策；本批没有采购动作。
- 若以后决定用重建结果替换原图：记住当前只是解码像素 0 差异，PNG 文件 SHA-256 与字节数不同，需同步改 manifest，不能直接覆盖。
- 本批未 build、未 commit、未 deploy；产品代码、UI、sim、PWA manifest 和 `assets.manifest.json` 均未改。

配套逐项打勾表：`runs/W0-mb109/p1437-license-checklist.md`。
