# JHC · batch mb81 MB81′ 日循环壳

## J（判断）

- 这批解决的问题：MB81′ 日循环壳——方案 A（docs/设计/AI轻量化-2026-12-21/02-成稿.html + docs/产品/AI轻量化-2026-12-21/product.json）五批中的 mb81。
- 为什么现在做：老板 m20885 拍板「按照最新方案A 五批全做执行，做好测试和验收」——主线换成「晨报 → 三张牌选一张 → 阿莫自动开档 → 收晚报」，必做 3 下、含可选 ≤5 下；旧手作面板保留在「自己看店」/`?mode=classic`；sim 不改。
- 判定依据：runs/mb81/01-计划.md 用例表与退出条件；产品判定源 product.json 的验收口径。

## H（怎么做）

五门：tsc 0 · vitest 252 文件 / 2561 例全过 · build×2 686c08e118 · copy ok · 眼门 0 真红 · AI 门 4 ok · 长跑 9/9 · 帧差 30/30 · 四种子 69,889/81,324/85,613/83,044 逐位不变；旧探针扫批 34 支中 29 支 rc=0；红：mb71_probe,mb46_probe,mb23b_probe,mb34b_probe,mobile_probe。

## C（确认）

- 机器判定：`runs/mb81/run.json` → 15/15 pass；`test_gate.py runs\mb81` → PASS。
- 主窗亲跑：见 `runs/mb81/evidence/it-probe.txt` 与 `gates.txt`。
- 探针：`python -X utf8 tools/gate/mb81_probe.py --url http://localhost:4250/?mode=classic（另 ops_probe 走默认无参）`。

## 不做什么（not_doing）

- 真机（iOS Safari / 微信 X5）走查与读屏 —— 本机只有 Chromium 桌面模拟视口；真机需老板在微信里点开截图（P1359 延续）
- 真模型线上生成（真实 Ollama 回调） —— 验收环境无可用模型时如实记 offline；AI 文案一律可回落本地模板，不伪造（P1373 系）
- 旧手作面板（HUD/配方/浇头/开门）默认入口 —— MB85′ 翻转后留在「自己看店」/ ?mode=classic；classic 探针全部带 ?mode=classic 复跑

## 相关文档

- 批文档：`docs/批MB81-日循环壳-2026-12-21.md`
- 计划：`runs/mb81/01-计划.md`
- 任务书：`.junshi/handoff/fork51-mb81.md`
- 设计 / 产品判定源：`docs/设计/AI轻量化-2026-12-21/02-成稿.html`、`docs/产品/AI轻量化-2026-12-21/product.json`
