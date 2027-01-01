# 决策卡 · 2027-01-01 · MB113′ 全链路打磨候选是否合并上线

- 状态：**已拍板 · 选择 A（合并并部署）**
- 拍板人：老板
- 请求人：W0 主任务窗
- 候选基线：main `6e1bad87`（MB112 收口）；候选构建 id `c5f8493313`
- 请求文件：`runs/W0-mb113/decision-request.md`

## 问题

MB113′ 全链路打磨候选已完成全部本机验证（只改 classic V5 皮肤与桌面味道卡文本包装，不动玩法/数值/存档）：桌面味道卡 4/3 列小表 + 四维档位条（260.4→223.0px）、竖屏新手引导去重/平衡换行/无孤字/≥44px、账本中文词组不再拆开。是否合并并部署？

## 选项

| 选项 | 含义 | 代价/风险 | 可逆性 |
|---|---|---|---|
| **A（推荐）** | 合并并部署上线 | 几分钟部署；静态新包，无数据迁移 | 可回滚上一版 |
| B | 只合并不部署 | 线上仍旧版，老板暂时看不到 | 高 |
| C | 只保留本地候选 | 不提交不部署，后续易覆盖或遗失 | 高但维护成本最高 |

## 推荐与理由

推荐 **A**：纯表现层小步改动；全量 297 文件 / 2937 例、真界面探针 9/9、帧差 30/30、文案/调试/AI/眼门五门全过；四种子营收 69,889 / 81,324 / 85,613 / 83,044 与日均、流失、现金逐位不变；daily 5 分钟长跑 10/10、fps 最低 52.0、堆增长 0。风险主要在不可见的 CSS 作用域串扰：已用帧差抓到并修正一次（配方面板 in-pane 教练卡 1px 位移），最终 30/30，账本三张有意换行已目检并更新基准。

## 边界

本机 Chromium（含 390 竖屏模拟）实测，不是真机/真实 Safari/微信内置/输入法/锁屏（P1436）；面板内嵌教练卡未改；新记 P1452（768×1024 平板顶栏/布局与 844×390 横屏底部 market 行既有挤压/裁切，只记录未修）；P1432/P1433/P1437/IT-15 仍开。真人验收未做，不冒充。

## 拍板结果

- 老板选择：**A 合并并部署**（通过 DSH `ask_user_question` 弹窗询问，2027-01-01 20:54:23 收到选择）
- 时间：2027-01-01 20:54（+08:00）
- 决策后动作：写回本决策卡并归档副本 → 提交主批并推送 → `deploy/deploy-cli.ps1 -SkipBuild` 部署 → 逐文件哈希与真页面线上核对 → 回填文档/验收/账本/清单 → 收口提交推送 → 停本地预览 → 述职。
- 主批提交：**`f22ebfd3`** `feat(ui): batch MB113' - desktop taste grid, portrait guide polish and ledger phrase wrap`（127 files / +7095 / −81），已推 `origin/main`（`6e1bad87..f22ebfd3`；前两次 GitHub 443 失败后重试成功）。
- 部署：`deploy/deploy-cli.ps1 -SkipBuild` **exit 0**（`runs/W0-mb113/deploy.log`）：tar 0.81 MB、md5 `04ffb3ff204516c80af8663b98cd7aa2`、chunks 282；static 23 files、service active、digest timer active next `Sat 2027-01-02 03:18:34 CST`、nginx reloaded；health ok=true ts=`2027-01-01T21:07:51+0800`；线上 `assets/index-CHJW0cSq.js` 与本地 dist 一致。
- 线上核对：`runs/W0-mb113/online_check_mb113.py` **rc0 / ok=true**（Chromium 148.0.7778.96，21:09:16–21:09:45，`online-check.log`、`W0-online-mb113.json`）：dist/线上 **23/23** sha256 相同；**7/7** 检查全过（daily V5 选牌未回归、桌面引导去重、桌面味道卡 4/3 列无溢出、四维档位条吃满整行/档位词右对齐、竖屏引导 1 行+平衡换行+44px 触控、账本 9 中文词组内跨行 0/无溢出、daily 守卫）；page_errors 0、非 API console 0、非 API 4xx 0、API 非 2xx 0（API 5、总请求 50）；线上截图 4 张 `W0-online-mb113-{daily-select,desktop-guide,desktop-taste,portrait-guide,portrait-ledger}.png` 已目检。首跑 KeyError('checked') 留档 `online-check-fail1.log`，修脚本内部变量后复跑，未放宽判据。
- 收口：回填文档/验收/账本/决策卡并重算 `runs/W0-mb113/SHA256SUMS.txt`，提交 `docs(mb113)` 并推送；停本地预览 4281；本卡之外线上截图/日志留在 `runs/W0-mb113/`（对比图与决策记录进 SHA 清单）。
