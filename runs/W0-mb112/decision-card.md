# 2027-01-01 · MB112′ 全链路打磨本地候选是否合并 / 上线

- 项目：老友粉店（`D:\项目\REA\REA\重构\老友粉店`）
- 提出人：W0 主任务窗（老友粉游戏·主任务窗）
- 状态：**已拍板**（2027-01-01 16:38，老板弹窗选择 A）

## 要拍什么

MB112′ 已在 W0 工作树完成：竖屏 classic 默认背景 `cover` 整屏像素餐厅（390×844 实测 390×843.7；改前仅顶部 390×243.8 + 下方裸画布）；宽屏顶栏 12/13px 单行可读、不重叠不溢出、营业胶囊不再挤成竖条；只改皮肤 CSS 与回退文案，不改 `sim/**`、经济、菜谱、客流、存档、schema、server。
验证：mb112_probe 10/10 errors=0；全量 vitest 296 文件 / 2929 例全过；五门 copy/debug/gen/ai/eye 全 rc0（真红 0、stamp 263）；旧探针 mb111 12/12、mb110 11/11、mb109 9/9、mb108 17/17、mb107 矩阵 54/54、mb104_deep 52/52、mb109/mb110 p1433 两探针 rc0；帧差 30/30；四种子逐位不变 69,889/81,324/85,613/83,044；daily 长跑 10/10（fps min 56.0 / avg 58.6，堆 0）。

按新版 `AGENTS.md` §6：本地通过不等于上线，未获确认不合并、不部署。因此请老板拍板候选去向。

## 选项

| 选项 | 内容 | 代价 | 风险 | 可逆性 |
|---|---|---|---|---|
| **A（推荐）** | 确认合并并部署上线：提交主批并 push，`deploy-cli.ps1 -SkipBuild`，做线上核对并回填文档/账本 | 需一个上线窗口 | 低；只改 CSS/文案，自动验证全过；竖屏 `cover` 裁左右为默认取舍 | 高（revert 后重部署即可） |
| B | 只合并、不部署 | 无需上线窗口；线上仍是 MB111 | 线上没有本次改进 | 高 |
| C | 暂不合并，保留本地候选 | 工作树持续带改动，后续批次需处理 | 改动仅本地 | 高 |

## 推荐理由

A：改动面窄且全部为表现层，前后对比明显（竖屏不再露裸画布、桌面顶栏不再挤竖条），全套门禁与回归通过，四种子经济逐位不变，回退成本低。

## 拍板结果

- 2027-01-01 16:38（老板弹窗选择）：**A 确认合并并部署上线**。
- 落地：主批提交与推送、部署、线上核对、文档/账本/SHA 清单回填结果见老友粉店仓库 `docs/批MB112-广西像素风-2026-12-31.md`、`docs/ACCEPTANCE.md` §五·一百三十二·四、`.junshi/ledger.md` 行 296 与 `runs/W0-mb112/`。

## 落地结果（2027-01-01 17:05 回填）

- 主批：**`b0dfb09c`** `feat(ui): batch MB112' - portrait full-screen pixel backdrop and desktop topbar single-line polish`（159 files），已推 `origin/main`（`b93e9b8c..b0dfb09c`）。
- 部署：`deploy/deploy-cli.ps1 -SkipBuild` exit 0（tar 0.81 MB、md5 `7f37602552cfe4ba3db48a0cc1aa2dc1`、chunks 282；static 23 files、service active、digest timer next 2027-01-02 03:13:40 CST；health ok ts 2027-01-01T16:47:11+0800；线上 `index-BQCfpqrJ.js` 与 dist 一致）。
- 线上核对：rc0 ok=true；23/23 sha256 相同；8/8 checks（daily V5；desktop 准备/营业中两态顶栏单行无重叠无溢出；portrait 390×843.7 cover 整屏；half 360 contain；daily 守卫）；错误 0。
- 归档：`runs/W0-mb112/`（对比图、决策卡/请求、线上截图/JSON/日志、`SHA256SUMS.txt`）；预览 4280 已停。
