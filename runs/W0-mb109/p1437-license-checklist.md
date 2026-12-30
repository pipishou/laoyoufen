# P1437 许可与签审清单（给老板 / 法务）

日期：2026-12-30　批次：MB109′　基线：`main@4a7413c8`

本清单只列“还缺什么、由谁给证据”，**不是授权书，也没有任何一项被本批代填**。当前清单仍是 10 条 `draft`、许可 `unknown`、签审字段全空。

## 一、先看结论

- [x] 技术证据：四张 PWA 图标可由 `tools/gate/make_pwa_icons.py` 重建，与现存 PNG 解码 RGBA 逐像素 0 差异（`test_pwa_icons.py` 4/4 通过）。
- [x] 清单现状已核对：`RESULT: PASS assets=10 errors=0 gaps=12`；`--self-test` 20/20。PASS 只表示结构与证据规则通过，不是许可通过。
- [ ] 仓库根正式 `LICENSE` / 逐资产许可文本：**缺**（无 LICENSE/LICENCE/COPYING/NOTICE 文件）。
- [ ] 商业授权、权属确认、人工签审：**缺**（全部 `commercial=null`、`review.*=null`）。
- [ ] 字体上游许可文本与商业条款核实：**缺**（两份字体 `source.type=unknown`、`license.file=null`）。
- [ ] 专业素材采购决策：**仍待老板拍板**（本批未询价、未采购、未签收）。

> `README.md` 的“代码 MIT。美术风格锚图仅作内部风格参照，不作发布资产。”不是正式许可文本：没有版权人/年份，也没给图标、字体商业授权。不要拿它直接填 `license.file` 当成已清权。

## 二、`game/public/assets.manifest.json` 字段清单

| 字段 | 当前值 | 转 `approved` 的校验条件 | 谁提供 / 应留证据 |
| --- | --- | --- | --- |
| `status` | 10 条全 `draft` | 最终才改 `approved` | 法务/指定审阅人签审后由授权人改；本批不改 |
| `source.type` | 4 图标+4 代码=`code`；2 字体=`unknown` | 不能为 `unknown`，且必须如实 | 逐资产确认；字体先核实上游身份/许可，不能靠猜改成 `third-party` |
| `source.author` | 图标：`pipishou（提交者，commit 76fdbd41）…`；代码：项目/提交者记录；字体：TakWolf 上游 | `code/original/commission/third-party` 时非空 | 提交者≠已确认权利人；需权属/雇佣/委托/上游来源证据 |
| `license.spdx` | 10 条全 `unknown` | 不能是 `unknown` / `noassertion` / `none`，且要真实 | 权属人/法务选定或确认的 SPDX 标识；不得凭空填 MIT/OFL |
| `license.commercial` | 10 条全 `null` | 必须 `true`（`false` 不得 approved） | 书面商业授权/许可条款；仅填 `true` 不是授权 |
| `license.file` | 10 条全 `null` | 非空仓库相对路径且文件存在；**字体必填**；第三方需许可文本/采购凭证 | 把正式 LICENSE、上游许可证、授权书/采购凭证放进仓库；校验器只查存在，法务必须核对内容 |
| `license.territory` | 10 条全 `null` | 校验器未把非空列为 approved 硬条件 | 建议必录：授权地域/全球/指定渠道；不要用空白暗示无限制 |
| `review.by` | 全 `null` | 非空 | 真正完成审阅的负责人，不是 AI 代签 |
| `review.date` | 全 `null` | 非空 | 实际审阅日期 |
| `review.noThirdPartyMarks` | 全 `null` | 必须 `true` | 人工逐项核对无第三方商标/版权标识或来源不明元素 |
| `review.aiHumanChecked` | 全 `null` | 仅 `source.type=ai` 时必须 `true` | 如资产有 AI 参与须如实标注并留人工复核；没有就不伪造该项 |

校验器的已知许可拒绝名单与硬条件见 `tools/gate/asset_manifest.py`；本清单不更改校验器。

## 三、分组处理

### A. 4 个 PWA 图标 + 4 个代码资产（可走“确认自有”路线）

涉及 id：`pwa-icon-favicon-32`、`pwa-icon-192`、`pwa-icon-512`、`pwa-icon-512-maskable`、`code-pixel-v5-art`、`code-pixel-v5-binding`、`code-livefx-particle`、`code-poster-canvas`。

- [ ] 权属人确认这些代码与图标为自有/已取得完整处置权，列出版权人、年份、适用产品与版本。
- [ ] 在仓库根加入正式 `LICENSE`（许可类型由权属人/法务决定；本批不选、不写）。
- [ ] 确认 README 中“美术风格锚图仅作内部风格参照，不作发布资产”的边界仍成立，发布包不含未清权参考图。
- [ ] 法务确认商业使用、地域、期限、修改/再分发/署名义务；把结论写入授权/签审记录并落到 `license.territory` 等字段。
- [ ] 指定审阅人核对无第三方标识，补 `review.by`、`review.date`、`review.noThirdPartyMarks=true`，之后才可把状态改为 `approved`。
- [ ] 若决定用重建 PNG 替换原文件：重建文件解码 RGBA 一致，但文件字节/SHA-256 不同，需同步更新 manifest 的 `sha256`/字节数并重跑校验。

### B. 2 份字体（需先核上游，不够就买/换）

涉及 id：`font-fusion-pixel-12px-sc-subset`、`font-fusion-pixel-12px-sc-full`（`source.author` 记 TakWolf/fusion-pixel-font，上游版本 2026.11.10；当前文件大小约 69,404 B / 694,824 B）。

- [ ] 找到并核对上游许可证原文（具体版本、版权行、是否允许商业使用、对子集化/再分发/署名的要求）；本批未核实，不预填 SPDX。
- [ ] 把许可证原文随仓库保存（如 `licenses/<font>/LICENSE.txt`），填 `license.file`；字体不论来源都不得留空。
- [ ] 根据核实结果如实修 `source.type`、`license.spdx`、`license.commercial`；若上游不允许所需商业用途，则采购商业授权或替换字体。
- [ ] 指定审阅人签 `review.by`/`review.date`；确认无未授权第三方标识，才可改 `approved`。
- [ ] 若替换字体：更新文件路径/哈希/字体条目并重跑测试与 `asset_manifest.py`。

### C. 专业素材采购（仍待决策）

- [ ] 老板决定：是否采购商业字体/美术、预算上限、使用范围（仅图标？整套视觉？）、希望由谁验收。
- [ ] 若采购：法务/采购确认授权书或发票、商业使用与地域期限、是否需署名；资产和授权凭证一起入库并逐条登记。
- [ ] 若暂不采购：继续保留 draft/unknown，不用“待采购”替代许可证据；按决策选项 C 透明记录。

## 四、人工签审记录模板（有意留空，由有权人填写）

```text
资产 id / 路径：
提交/权利来源：
版权人或授权方：
许可/授权类型（SPDX 或合同名）：
是否允许商业使用：是 / 否
授权地域：
授权期限：
修改、再分发、署名等义务：
许可文本/授权书/采购凭证及其 SHA-256：
无第三方标识人工核对：是 / 否（核对人、日期）：
AI 参与及人工复核（如适用）：
审阅人（review.by）：
审阅日期（review.date）：
审阅结论：同意转 approved / 仍留 draft（原因）
```

## 五、签审后的技术核验（本批未执行）

待有权限的人完成文档、字段和状态变更后，再运行：

```powershell
python -X utf8 tools/gate/asset_manifest.py
python -X utf8 tools/gate/test_pwa_icons.py
```

验收口径是：没有 `draft` 误标 `approved`，所有 approved 条目的许可文本真实存在且人工核对过；`test_pwa_icons.py` 的 RGBA 对比仍 0 不一致。当前状态请以 `p1437-notes.md` 记录的 `assets=10 errors=0 gaps=12` 为准。
