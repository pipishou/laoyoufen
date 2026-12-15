# JHC · MB48′（上线试玩就绪）

```yaml
id: JHC-MB48-20261215
from: 副窗1（MB48a′ / fork51）+ 副窗2（MB48b′ / fork52）+ 主窗（MB48c′ WebKit 接手写）
to: 主窗（W0 / lead）
goal: 把「上线试玩就绪」五道缺口一次补齐 —— 坏档不静默覆盖（P1038）、反馈入口够得到（G5）、首屏字体子集体积（G2）、数据回收链路可读（G4）、WebKit 引擎走满 30 天（G1）
user: 老板（m09340「推进老友粉模拟器游戏，先告诉上线试玩的 gap」→ m09505「做」→ MB48 就绪批次）
acceptance:
  - 坏档三种（非法 JSON / 校验失败 / 版本不认）：首屏有提示、原文备份到 .bad（不覆盖、落 .2）、可导出原文、正常档零提示
  - 设置弹窗：两枚导出按钮 ≥44px、「试玩须知」四行无别作品名、导出试玩记录 JSON 含 days
  - 字体子集：覆盖全部源码用字（缺 0）、注入生僻字必红、逐像素 0 差、子集 ≤150 KB
  - 数据回收：本地 e2e 全过（POST → 带 token 读回 → /stats n=1；无 token 401）；线上 /health 200 playtests=97、带 token 97 条已回收
  - WebKit 无头走满 30 天且无 pageerror，消融（空转）必红
  - 四种子逐位不变 124013/153095/152470/112108；tsc 0；vitest 全绿（≥2065）；build×2 逐字节同
  - 全门：探针全套、帧差 30/30、眼门真红 0、AI 4 落点、长跑 9/9、小门；上线 site_gate 28/28、五文件 SHA256 逐字节同
scope:
  - game/src/sim/save-io.ts, game/src/main.ts, game/src/ui/hud.ts, game/src/ui/hud.css
  - game/src/ui/fonts/fusion-pixel-12px-proportional-sc.woff2（子集 67 892 B 起，主窗重切成 67 892 B 后进 main）
  - game/src/ui/fonts/fusion-pixel-12px-proportional-sc.full.woff2（全量留档 694 824 B）
  - game/scripts/subset-font.py, game/tools/font-coverage.test.ts, game/tools/mb48a.test.ts, game/tools/mb48b.test.ts
  - game/index.html（preload 字体）
  - tools/gate/mb48a_probe.py, mb48b_probe.py, mb48c_webkit_run.py
  - tools/ops/fetch_playtests.py
not_doing:
  - 真机 iOS 手点一局 → 无实机；引擎层用 Playwright WebKit 无头代替，dpr=3 无头 ~17 fps 记 P1170
  - 价格弹性为零的机制修复（P1150）→ 会动全部四种子，须单独一批重立基线
  - 弱网首屏 ≤3 s（JS 拆包）→ 瓶颈是 JS 571 935 B，记 P1163
  - 回收的定时归档入口 → 人工走 RunCommand 取 token，记 P1164
basis:
  - 开罗取证 / 前批结论：存档读取失败分支与「没有存档」同路是 P1038 根因（game/src/sim/save.ts）
  - 聚鲸测试 schema 2（run.json 唯一判定源；S0/S1 须 ≥2 通道 + E2；pass 须无未收敛 S0/S1）
  - 主窗实测：弱网 150 ms/1.6 Mbps 前后对比；WebKit dpr=1 vs dpr=3 时钟对照
assumptions:
  - 「首屏可点时间 after ≤ before」是 T1 计划期的估计，实测不成立（瓶颈是 JS）→ IT-07 如实 fail（S2）
  - mb48c 用 dpr=1 只因无头 WebKit 在 dpr=3 下极慢（4.6 分/秒），不是产品行为改变
open_questions:
  - P1170：MAX_FRAME_MS=250 在真低端机（<4 fps）会不会让游戏时钟变慢
  - P1171：月报「已结账」与「报表现」口径拆分
  - P1172：副窗3 11:57–14:15 卡住零产出（会话纪律，非产品）
  - P1173：WebKit 里试玩记录上传未单独验（preview 无后端 404 只记噪声）
artifacts:
  - runs/mb48/run.json + summary.json + 03-验收.md + 04-JHC.md
  - game/data/evidence/mb48a-2026-12-15/（探针 JSON、mutate-red、settings 截图）
  - game/data/evidence/mb48b-2026-12-15/（探针 JSON、weaknet-before/after.json、playtest-report.md、before/after 截图）
  - game/data/evidence/mb48c-2026-12-15/（探针 JSON、mutate JSON、01/02/03 截图）
  - docs/批MB48a-坏档提示与反馈入口-2026-12-15.md · 批MB48b-首屏与回收-2026-12-15.md · 批MB48c-WebKit全流程-2026-12-15.md
gate:
  G-T0: pass
  G-T1: pass（runs/mb48/01-计划.md）
  G-T2: pass（runs/mb48/run.json：17 pass / 1 fail S2）
  G-T3: pass（03-验收.md + 04-JHC.md + test_gate 绿）
next:
  - 下一批候选：P1161 字体自动重切（构建前钩子）/ P1163 弱网 JS 拆包 / P1171 月报口径拆分 / P1150 价格弹性（需老板拍板）
  - 线上五文件 SHA256 逐字节比对待部署后回填（IT-18）
```
