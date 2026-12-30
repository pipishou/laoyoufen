# W0-MB107′ · P1437 资产清单与审计

- 仓库：`D:\项目\REA\REA\重构\老友粉店`（main @`19bf81b0`）
- 日期：2026-12-30
- 范围：只做 P1437 资产清单与审计；不改 UI / 玩法 / sim，不新增第三方图，不伪造许可。
- 本批只改三个文件：`game/public/assets.manifest.json`、`tools/gate/asset_manifest.py`（仅文档串 + 自测用例）、本文件。
- 前置：`laoyoufen-batch` 技能已加载（批次口径：许可不编造、数字以机检为准）。

## 一句话结论

清单从 **8 条 → 10 条**（全部 `draft`）；原 8 条里 4 图标、2 代码绘制、2 字体本就齐，本批补齐 2 条遗漏的代码绘制渲染器（`liveFx.ts`、`posterCanvas.ts`），修一处字体子集体积表述，给校验器补 3 条 `kind=code` 坏样本自测。校验 `PASS assets=10 errors=0 gaps=12`，自测 `20/20`，旧单测 `8/8`。许可全部未拍板：**专业素材采购、授权拍板仍需老板/法务，不本批伪造。**

## 二、逐条清单（10 条）

| # | id | 是什么 | 来源 | 许可 | 状态 | 缺口 |
|---|---|---|---|---|---|---|
| 1 | `pwa-icon-favicon-32` | `game/public/icons/favicon-32.png`，32×32 PNG（233 B，6 色全不透明，sha256 `f59e9b6f…9e03`） | 代码生成：PIL 16 格像素网格（`docs/手机BJ′-2026-11-28.md` §2.1）；commit `76fdbd41`（2026-11-29 01:14 +0800，提交者 pipishou，批 BJ′ P550）；生成脚本 `game/.tmp_make_icons.py` 已不在仓库 | `unknown`（file=null，commercial=null）；仓库无 LICENSE/授权文件，批文档只写生成方式、未写许可条款 | draft | 无书面许可；生成脚本缺失；未签审 |
| 2 | `pwa-icon-192` | `game/public/icons/icon-192.png`，192×192（672 B，同 6 色，sha256 `41821583…2104`） | 同上 | 同上 | draft | 同上 + 未签审 |
| 3 | `pwa-icon-512` | `game/public/icons/icon-512.png`，512×512（2041 B，同 6 色，sha256 `a8beeb47…e449`） | 同上 | 同上 | draft | 同上 |
| 4 | `pwa-icon-512-maskable` | `game/public/icons/icon-512-maskable.png`，512×512（2037 B，同 6 色，sha256 `c9be900a…294b`） | 同上 | 同上 | draft | 同上 |
| 5 | `code-pixel-v5-art` | `game/src/ui/pixelV5Art.ts`（TS 绘制模块，kind=code；sha256 `97357a8f…0f1a`） | 项目内代码，`source.type=code`，`review` 未签（MB104′ 已建条目） | `unknown`（项目自有源码；仓库根无 LICENSE 文件，见第四节） | draft | 许可文件与签审 |
| 6 | `code-pixel-v5-binding` | `game/src/ui/pixelV5.ts`（TS 绑定/入口，kind=code；sha256 `612b2db2…3b3b`） | 同上 | 同上 | draft | 同上 |
| 7 | `code-livefx-particle` **（本批新增）** | `game/src/render/liveFx.ts`（683 行 Canvas 2D 粒子：默认逻辑 360×480，运行时按舞台 CSS×DPR 适配；粒子池 80、环形复用；5 色；sha256 `8e0e22df…755a`） | 项目内代码 `source.type=code`；头注「批 MB91′ 看得见的锅气」；git `19843efd`（2026-12-25，pipishou）；接线 `game/src/flow/shell.ts:43,1052`（`canvas[data-live-fx]`，只读 state，失败降级 noop） | `unknown`（同上；按 unknown 记账） | draft | 许可文件与签审 |
| 8 | `code-poster-canvas` **（本批新增）** | `game/src/render/posterCanvas.ts`（280 行纯 Canvas 2D 晚报小报，1080×1440，只用 fillRect/strokeRect/fillText，无渐变/阴影/随机/时钟；色板取自 `posterModel.POSTER_COLORS` 共 14 色；sha256 `4d8e30ca…4873`） | 项目内代码 `source.type=code`；头注「批 MB94′ 晚报小报纯 Canvas 1080×1440」；git `31af0eac`（2026-12-26，pipishou）；`render/posterView.ts:137-138,498` 调用，`flow/shell.ts:1622` `openPoster` 动态 import | `unknown`（同上） | draft | 许可文件与签审 |
| 9 | `font-fusion-pixel-12px-sc-subset` | `game/src/ui/fonts/fusion-pixel-12px-proportional-sc.woff2`，**69,404 B**（sha256 `ffbfa672…7bc9`），主用子集 | 上游 TakWolf/fusion-pixel-font（2026.11.10，12px-proportional-otf.woff2，zh_hans 子集）；`source.type=unknown`（上游再加工）；`5097e539`（MB48b′ 首次再子集，68,028 B）→ 后续扩字，最近 `15d575a9`（MB95′） | `unknown`：仓库未随附上游 OFL 等许可文本；此前离线复核上游许可 404，未确认 | draft | `license.file=null`；未签审；版本随文案漂移，需定期复核 |
| 10 | `font-fusion-pixel-12px-sc-full` | `game/src/ui/fonts/fusion-pixel-12px-proportional-sc.full.woff2`，694,824 B（sha256 `4f0ccc75…301d`），全量备份 | 同上上游，`5097e539`（2026-12-15，MB48b′）入库；`source.type=unknown` | 同 #9 | draft | `license.file=null`；未签审 |

缺口合计 **12** = 10 条未签审（每条 `status=draft`）+ 2 条字体未随附许可文本。

### 覆盖复核

- **`game/public/icons/` 4 个 PNG**：4/4 已在清单，sha256、尺寸、色板、alpha 全部经校验器 [OK]。
- **字体**：`game/public` 下**没有** woff2/ttf（只有清单、`sw.js` 等）；实际字体在 `game/src/ui/fonts/`，2 个 woff2 均已在清单（校验器扫描目录含此处）。仓库内其余图片为文档/证据截图（`.junshi/`、`docs/`、`game/data/evidence`、`game/shot-hud.png` 等），不在播放面、不入本清单。
- **代码绘制视觉**：除原 2 条（pixelV5Art / pixelV5），全仓 canvas 检索确认还有 2 个纯代码绘制模块 `render/liveFx.ts`、`render/posterCanvas.ts`，此前漏登，本批补入。
- **未登记的生成物**：无（校验器覆盖扫描零报错）。

## 三、校验器 `tools/gate/asset_manifest.py`

- 复核结论：**原校验器已原生支持 `kind=code`**（`KINDS` 含 `code`；路径存在性、后缀、sha256、scales 整数倍、coverage 全部适用；仅位图做 PIL 解码/色板/alpha 核对，code 条目跳过）。因此**无需**为支持 code 条目改校验逻辑。
- 微调（低风险）：
  1. 文档串补第 9 条：说明 `kind=code` 校验口径（不做位图解码/色板逐像素核对）。
  2. `run_self_test` 新增 3 条 code 条目坏样本，防支持面回退：
     - `code-entry-bad-sha256`：改 `code-pixel-v5-art` 哈希 → 期望 caught `sha256 mismatch`
     - `code-entry-missing-file`：改 `code-poster-canvas` 路径 → 期望 caught `file not found`
     - `code-entry-bad-scale`：改 `code-livefx-particle` 的 scales → 期望 caught `is not an integer multiple`

### 机检结果（2026-12-30）

| 项 | 命令 | 结果 |
|---|---|---|
| 清单校验 | `python -X utf8 tools/gate/asset_manifest.py` | `RESULT: PASS  assets=10 errors=0 gaps=12`，exit 0（10 条 `[OK] sha-ok status=draft`） |
| 校验器自测 | `python -X utf8 tools/gate/asset_manifest.py --self-test` | `SELFTEST RESULT: PASS  cases=20 caught=20`，exit 0（原 17 + 新 3） |
| 旧单测回归 | `python -X utf8 runs/W0-mb104/test_asset_manifest.py` | `UNITTEST RESULT: PASS  cases=8 passed=8`，exit 0 |

## 四、许可现状与需拍板事项

- **仓库根没有 LICENSE / LICENSE.* / COPYING**；`README.md` §License 只写「代码 MIT。美术风格锚图仅作内部风格参照，不作发布资产。」——属于声明性文字，未随附许可文本与版权行。按谨慎口径：项目内代码 `source.type=code`、`license.spdx=unknown`、`license.file=null`、`status=draft`，**不把 README 一句话写成 `MIT` 许可**；是否补正式 LICENSE 文件、以何名义与版权行签发，需老板/法务拍板。
- 4 个 PWA 图标：批文档与提交只证明「项目内用 PIL 脚本生成」，未写许可条款，生成脚本已不在库；保持 `unknown/draft`。
- 2 个字体：上游许可文本未随包、既往离线复核未成功；`source.type=unknown`、`license.spdx=unknown`、`license.file=null`、`draft`；一旦要转 `approved`，必须附上游许可文本并核对 OFL 条款。
- `commercial` / `territory` 全部未填（null）；`review` 全部未签。`status=approved` 的门槛（source 已知、spdx 已知、commercial=true、license.file 存在、review 已签）当前 0 条满足。
- **专业素材采购、授权拍板仍需老板/法务，不本批伪造。**

## 五、缺口与建议下一步

1. 许可文本与签审（10 条全 draft）：建议下一批单独立「许可落档」任务，由老板/法务出 LICENSE 文件与签审人；本批未越权补造。
2. `docs/ACCEPTANCE.md` 与旧报告里的资产数字（原 8/0/10、17/17）本批按边界未改，需主窗收口时同步为 10/0/12、20/20。
3. 字体子集随文案增长会漂移（当前 69,404 B，最近 `15d575a9`），建议后续批在改文案后顺带复核 sha256 与体积。
4. 图标生成脚本 `.tmp_make_icons.py` 缺失：若需可复现生成，建议补入 `tools/`（需另立批，本批不动）。

## 六、复现命令

```powershell
cd D:\项目\REA\REA\重构\老友粉店
python -X utf8 tools/gate/asset_manifest.py
python -X utf8 tools/gate/asset_manifest.py --self-test
python -X utf8 runs/W0-mb104/test_asset_manifest.py
git status -sb
```
