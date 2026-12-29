# MB104 · P1437 像素资产边界 & 素材清单报告

- 日期：2026-12-29
- 范围：只新增 `game/public/assets.manifest.json`、`tools/gate/asset_manifest.py`、`runs/W0-mb104/test_asset_manifest.py`、`runs/W0-mb104/assets-*`；未改产品源码/图片/字体，未 build/commit。
- 结论：**边界工具已落地并真跑通过；专业素材本身仍未引入**（清单内 8 条全是 `draft`，无一条 `approved`）。

## 一、清单里有什么（8 条）

| id | kind | path | 真实尺寸/格式 | sha256（前 12 位） | source.type | license | status |
|---|---|---|---|---|---|---|---|
| pwa-icon-favicon-32 | icon | game/public/icons/favicon-32.png | 32×32 RGBA png | f59e9b6f071e | code | unknown | draft |
| pwa-icon-192 | icon | game/public/icons/icon-192.png | 192×192 RGBA png | 41821583462c | code | unknown | draft |
| pwa-icon-512 | icon | game/public/icons/icon-512.png | 512×512 RGBA png | a8beeb47b143 | code | unknown | draft |
| pwa-icon-512-maskable | icon | game/public/icons/icon-512-maskable.png | 512×512 RGBA png | c9be900aad22 | code | unknown | draft |
| code-pixel-v5-art | code | game/src/ui/pixelV5Art.ts | 代码（逻辑画布 720×450） | 97357a8ff242 | code | unknown | draft |
| code-pixel-v5-binding | code | game/src/ui/pixelV5.ts | 代码（逻辑画布 720×450） | 612b2db2f6bd | code | unknown | draft |
| font-fusion-pixel-12px-sc-subset | font | game/src/ui/fonts/fusion-pixel-12px-proportional-sc.woff2 | WOFF2 | ffbfa6725057 | unknown | unknown | draft |
| font-fusion-pixel-12px-sc-full | font | game/src/ui/fonts/fusion-pixel-12px-proportional-sc.full.woff2 | WOFF2 | 4f0ccc75b874 | unknown | unknown | draft |

完整 64 位 sha256、色板、scales、usage 都在 `game/public/assets.manifest.json`。

### 四条 png 是什么

- 都是 **PWA / 应用图标**，由提交 `76fdbd41`（pipishou，2026-11-28，批 BJ′ P550）一次性加入；生成方式记录在 `docs/手机BJ′-2026-11-28.md` §2.1：用仓库内的临时脚本 `game/.tmp_make_icons.py` 以 PIL 在 16 格像素网格上绘制「老友粉碗」图形，再按 32/192/512 缩放导出。该脚本已不在仓库，无法复跑。
- 逐像素核查：四张都是 8-bit RGBA（colortype 6），**实际全部不透明**（无 alpha 透明像素），都只有 **6 个颜色**：`#2f2118`（墨/轮廓）、`#fffdf6`（碗/高光）、`#b5493a`（汤/红）、`#c9b28f`（粉/米色）、`#2f7d4f`（绿/葱）、`#b8912f`（金/点缀）。清单里按实测填了 palette 与 `alpha: false`，校验脚本会逐像素比对，改色改 alpha 都会报红。
- 用途：`index.html` 的 `apple-touch-icon` 指向 `icons/icon-192.png`；`game/public/manifest.json` 列出四个图标；`game/public/sw.js` 的 SHELL 预缓存 icon-192 与 icon-512。

### 来源与许可能否核实

- **图本身是「项目内代码生成」**：git 历史、生成文档、像素配色都对得上，所以 `source.type=code`，author 只写提交者 pipishou（不代表设计归属），并在 `source.evidence` 写明生成脚本已不存在。
- **许可不可核实**：仓库里没有 `LICENSE`/授权文件，也没有作者签署的原创归属声明；生成脚本不在，无法从代码侧复跑或验证归属。因此 `license.spdx="unknown"`、`license.file=null`、`license.commercial=null`、`review` 三项全空、`status="draft"`——**没有编造任何许可**。
- **字体**：文档（`docs/ABC三批-2026-11-18.md` §三 B1）记录取自 TakWolf/fusion-pixel-font 2026.11.10 的 12px-proportional-otf.woff2（zh_hans 子集），后经本仓再子集化。但上游许可文本未随仓入库；本次离线核对上游 raw LICENSE 也失败（404）。所以 `source.type="unknown"`、`license.spdx="unknown"`、`license.file=null`、`status="draft"`，**没有替它写 OFL 或任何 SPDX**。
- **代码绘制主资产**：`pixelV5Art.ts` 是仓库自有源码（HEAD 可追溯），按 `source.type=code` 入清单；许可同为 unknown/draft，避免把「代码在仓库」误当成「已有对外授权」。

## 二、校验门做了什么

`tools/gate/asset_manifest.py`（纯标准库 + 可选 PIL 逐像素核对），对 `game/public/assets.manifest.json`：

1. 必备字段 16 个齐全；id 格式/唯一、path 唯一；kind/format/status 枚举合法；anchor/atlas 结构合法（atlas 文件须存在）。
2. 路径**存在**、仓库相对、无 `..`；**禁止**含 `REA/逆向`、`_逆向上游`、`TheRamenSensei` 的路径（含 atlas / license.file）。
3. 格式与后缀、文件魔数一致；`logicalSize`×`scales[i].factor == scales[i].w/h` 且实际文件尺寸必须是声明的某一档；sha256 与文件实际哈希一致。
4. 位图：palette 必须覆盖全部实际颜色、alpha 声明必须等于实际有无透明像素。
5. source/license 完整：`source.type` 为 code/original/commission/third-party 必须有 author；**third-party 必须同时有已知 SPDX、`commercial=true`、`license.file` 存在**；**ai 必须 `review.aiHumanChecked=true`**；`approved` 必须 source 已知、SPDX 已知、`commercial=true`、`license.file` 存在、`review.by/date/noThirdPartyMarks=true`；**明令禁止 `commercial=false` 的 approved 项**。
6. 覆盖扫描：`game/public` 与 `game/src/ui/fonts` 下出现的任何 png/jpg/webp/avif/gif/svg/字体文件若未登记在清单 → 报红（本轮因此把 4 icon + 2 字体都纳入；`game/src/ui` 下的其它 ts 不强制登记）。
7. 输出 `RESULT: PASS/FAIL  assets= errors= gaps=`；退出码 0/1。`gaps` 只登记待办不判红（draft 未签审、unknown 许可、字体缺许可文本）。

## 三、真跑记录

所有命令在 `D:\项目\REA\REA\重构\老友粉店` 下执行，`PYTHONIOENCODING=utf-8` + `python -X utf8`：

| 命令 | 退出码 | 结果 | 日志 |
|---|---|---|---|
| `python -X utf8 tools/gate/asset_manifest.py` | 0 | `RESULT: PASS assets=8 errors=0 gaps=10` | `runs/W0-mb104/assets-verify.log` |
| `python -X utf8 tools/gate/asset_manifest.py --self-test` | 0 | `SELFTEST RESULT: PASS cases=17 caught=17` | `runs/W0-mb104/assets-selftest.log` |
| `python -X utf8 runs/W0-mb104/test_asset_manifest.py` | 0 | `UNITTEST RESULT: PASS cases=8 passed=8` | `runs/W0-mb104/assets-unittest.log` |

- `--self-test` 的 17 个坏样本（内存注入，不碰真实清单）：缺 license 字段、坏 sha256、文件不存在、REA/逆向路径、TheRamenSensei 路径、`commercial=false` 的 approved、approved+unknown 许可、third-party+unknown 许可、格式错、尺寸对不上、scale 非整数倍、未登记资产、重复 id、缺色板颜色、alpha 误报、AI 无人工复核、approved 缺 license.file —— **17/17 判红**。
- `test_asset_manifest.py` 走真实 `main()` 入口并核对退出码：正常清单=0、`--self-test`=0、坏 sha256=1、缺 license=1、缺文件=1、`commercial=false` approved=1、REA 路径=1、manifest 不存在=1 —— **8/8**。

## 四、还缺什么（仍待拍板/补证）

1. **四张 PWA 图标的书面归属与许可**：需要仓库所有者确认「项目原创，可商用」并落一份授权/原创声明（补 `license.file` 与 `review`），否则永远只能停在 draft，不能进 approved。
2. **字体的上游许可文本与商用条款**：要么补 `OFL.txt` 入库并核对字体名/保留名与子集化合规（需可联网或老板提供许可文件），要么换用许可明确的自有/采购字体；当前两份 woff2 的来源链与许可都未闭环。
3. **专业美术素材采购**：角色/招牌/包装贴纸/场景贴图等仍然全部是代码绘制（pixelV5Art.ts），本批**没有引入任何新专业素材**，也不伪造。是否采购专业像素美术、预算/风格锚/验收人，需老板拍板；拍板后新素材按本清单 schema 入库（source/许可/审查齐全才能 approved），采购来的第三方素材还必须提供许可文件与商用授权。
4. **清单维护机制**：后续新增图片/字体文件若不登记会被校验门报红；建议把该脚本纳入 `tools/gate` 常跑（目前仅本批自测与日志）。
5. **字体是否单列为 approved**：本批因许可未闭环全为 draft；如果只把字体作为运行时依赖记录、不打算主张授权，也仍建议补一份上游许可文件以避免分发风险。

## 五、复现命令

```powershell
cd D:\项目\REA\REA\重构\老友粉店
$env:PYTHONIOENCODING='utf-8'
python -X utf8 tools/gate/asset_manifest.py
python -X utf8 tools/gate/asset_manifest.py --self-test
python -X utf8 runs/W0-mb104/test_asset_manifest.py
```
