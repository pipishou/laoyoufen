# JHC · batch MB89′ 日循环 2.0 收口

## J（判断）

- 本批不新增产品：把 MB81′–MB88′ 合在最终 main 候选上做整机验收，决定“哪些机器事实可以信、哪些只能留给 W0 上线和真人”。
- 判定依据：`runs/mb89/01-计划.md` A1–A15、H-01…H-03、PRE-01…06 与退出条件；W0 任务书及后续范围授权。
- 结论（W0 收口更新）：**条件放行（已上线可玩，conditional）**。生产 22acfe7af9 三绿、帧差、四种子、daily 长跑和 43 支扫批主体支持；W0 部署后 site_gate 29/29、线上 16/16 SHA SAME、真实 Chromium 线上开档 running，IT-14 转 pass。仍剩真人试玩未收（IT-15）与最终候选全量消融工具稳健性（IT-19），不能报全面收口。

## H（怎么做）

- 工作树 fork51 `batch/mb89-closeout`；main@18f3aa7f 合入 merge `7541e8fbb72310b3d6336a9c9ec35b9fcb559b1d`。产品源码、sim、服务端不改；diff main 仅 W0 授权的 `tools/gate/mb82_probe.py` 一行盒 URL 口径。
- A 段：43 支清单/顺序运行器/隔离 clean tree/自动归属；真人模板、线上核对清单与填空；`run.json` 骨架。
- B 段：最终候选逐门复核；四种子先跑、全停后长跑；MB88 眼门补证与 AI 门后恢复重建；旧证据写脏后 checkout；临时脚本和进程收尾。

## C（确认）

- 最终源：tsc exit0；vitest **255 文件/2596 例全过**；生产 build **22acfe7af9 ×2**，AI 还原后再建同 id，9 assets。
- 门：framediff classic 30/30、0px、不重存；四种子营收 **69889/81324/85613/83044**、期末现金 **128937/119205/161907/110839** 逐位不变；copy_gate 0 竞品；debug_exit rc0；gen:server rc0；ai_gate rc0；MB88 eye_gate 5 图正常；sim 空 diff。
- 性能：先完成 standin 271.26s 后，classic playthrough 5min 到第40天，9项全绿、fps min52/avg59.9、越界0；daily_soak 213.55s 五天一局，12813帧、min60/avg60.0047、pageerrors=[]、仅允许 API 404 噪声。通用 playthrough 的 daily 模式因仍用 classic HUD 假设而两红，原日志保留，不拿它盖章。
- 43 支：**36 rc0、7 rc1 全归既有债**（MB86/MB87 旧 z_tree 白名单 P1412 类；mb71 P1393；mb46/mb23b P1343；mb34b P1394；mobile P1365）。MB86 行为 75/76、MB87 22/23、MB84 10/10、MB85 17/17、MB81 13/13、MB82 8/8、MB83 12/12、ops、ai_text 12/12 均有读数。
- 最终候选 MB88 行为 11/12，唯一红旧 z_tree；truth 消融有效红；offline 由等待修正包装取得有效红。MB87 all-ok 有效红；no-arm 为超时假红，不能计判别力；MB86/MB84 只有历史证据。因此 **IT-19 fail（test）**，不把测试设施债洗成产品失败或 pass。
- `test_gate.py runs/mb89`：W0 更新 run.json 后复跑 PASS，最终读数见证据 `test-gate-final.log`；release **conditional**、owner W0。IT-14 已 pass（W0 线上回执见 03-验收 §四）；IT-15 仍 not_run。

## 不做什么（not_doing）

- W1 不写 ACCEPTANCE/ledger，不 push，不 deploy，不填真人结论。
- 不改 sim 或经济阈值来凑长跑/探针数字。
- 不把旧债、历史消融证据、本地 SHA 或旧 HUD 探针误用写成最终候选通过。

## 相关文件

- 交付文档：`docs/批MB89-收口-2026-12-24.md`
- 判定源：`runs/mb89/run.json`；验收：`runs/mb89/03-验收.md`；派生：`runs/mb89/summary.json`
- 扫批：`runs/mb89/sweep.py`、`runs/mb89/sweep-manifest.tsv`、`runs/mb89/evidence/sweep-summary.tsv`
- 线上：`runs/mb89/03-线上核对清单.md`、`runs/mb89/03-线上核对清单填空.md`（W0 已填实值）、`runs/mb89/evidence/deploy.txt`、`online-site-gate-server.txt`、`online-site-gate-retry.txt`、`online-sha256.txt`、`online-browser.json`、`online-01-start.png`…`online-04-live.png`、`online_browser_check.py`
- 真人：`runs/mb89/02-真机试玩记录模板.md`（空白，待三名真人）
