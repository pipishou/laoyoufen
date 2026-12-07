# fork33 任务书 · 批 MB12′（次窗）：WebKit 探针补强（P813 + P815 + P816）

> 你是 -2 窗。分支 `batch/webkit-tight`，worktree `.agents\worktrees\fork33`，起点 `c4d1c63`。
> 主窗（`lead`）在做 P807（打烊单脚底边）+ P808/P809/P810（普查工具）。**两边文件完全不重叠。**

## 一、开工三读

1. 仓库根 `AGENTS.md`（规矩、五门、坑表）
2. `docs/ACCEPTANCE.md` 第五节「还剩什么」里 `P813` / `P815` / `P816` 三条原文
3. `.junshi/ledger.md` 最后三行

再读 `docs/WebKit两屏MB11′-2026-12-07.md`（上一批你已经写过的那份，26 KB，里面有 WebKit 扫描的全部纪律）。

## 二、三条缺口原文（`docs/ACCEPTANCE.md` §五，P811–P816 那张表）

- **P813**：WebKit 探针只量 iPhone 16 一档（393×852），**320×640 没在 WebKit 上量过**。上一批的探针只覆盖 375 宽，最窄档发生在 WebKit 上的表现未知。判据：`ios_probe.py` 支持 `--viewport` 多档，320×640 在 WebKit 上 `shop` 与 `recipe` 两屏不达标 0 且滚到底。
- **P815**：console 白名单只按 `/laoyou-api/` 放行，将来任何新资源 404 都会被静默吞掉。判据：白名单改成「已知资源 + 忽略原因」的清单，未知 404 必须判红。
- **P816**：`ios_probe` 没有 `--trace`，WebKit 出问题时无法回溯。判据：`--trace <dir>` 落 Playwright trace 包（`context.tracing.start/stop`）。

## 三、文件所有权（只许动这些）

**可以改/新建：**

- `tools/gate/ios_probe.py`（唯一产品无关的工具文件，主窗不动它）
- 新建 `tools/gate/mb12b_probe.py`
- 新建 `game/tools/mb12b.test.ts`
- 新建 `docs/WebKit补强MB12′-2026-12-07.md`
- 新建 `game/data/evidence/mb12b-2026-12-07/`（截图 / json / trace 都放这里）
- 新建 `.junshi/handoff/fork33-DELIVER.md`（交付九格）

**禁碰（一个字都不要改）：**

- `game/src/**` 全部（本批一行产品代码都不许动）
- `tools/gate/tap_floor.py`、`tap_survey.py`、`mb11_probe.py`、`mb11b_probe.py`、`mb12_probe.py`
- `docs/ACCEPTANCE.md`、`.junshi/ledger.md`、`deploy/**`、`game/src/sw.js`、`.gitignore`

## 四、为什么值得一批

`ios_probe.py` 现在是「iOS Safari 的替身」。它只量了一档屏、只放行一类 404、出问题没法回溯 —— 这三条都会让**下一次真机反馈变成猜谜**。老板已经明确不做真机实测，那么这个替身就是唯一能替他看 iPhone 的东西，它必须可信。

## 五、硬约束

1. **一行产品代码都不改**。本批的价值是「尺子」，不是「画」。
2. 不许跑：`npm run -s build`、`eye_gate`、`ai_gate`、`playthrough_gate`、`framediff_probe`、`deploy-cli.ps1`、`npm run -s probe:standin`（替身只许主窗跑，会和长跑抢 CPU）。
3. 端口只用 **4247**（`npx vite --port 4247 --strictPort`；主窗占 4246）。preview **只听 IPv6**，URL 写 `http://localhost:4247/`。
4. WebKit 浏览器已装（`python -X utf8 -m playwright install webkit`，`webkit-2287`）。
5. 不要 push。做完只报交付摘要。
6. 新缺口从 **P817** 起编号。
7. 量出来的缺陷**只记缺口，不修**（产品代码归主窗）。
8. 判别力必须真的改读数（P757 纪律）：注入前后没变化就是「注入的不是那个病」，要报红。
9. `.py` 一律落盘再跑，**不要**用 `python -X utf8 -c "…中文…"`（PowerShell 会吞引号）。
10. 不要用 `Get-Content` 看中文文件（默认 GBK 会显示乱码）；用 `read` 工具或 python。

## 六、必跑命令

```powershell
cd D:\项目\REA\REA\重构\老友粉店\.agents\worktrees\fork33\game
npx tsc --noEmit                                   # 期望 0 错
npx vitest run tools/mb12b.test.ts                 # 你自己的结构契约
cd ..
npx vite --port 4247 --strictPort                  # 起 dev（另开窗口或 Start-Process）
python -X utf8 tools/gate/ios_probe.py --url http://localhost:4247/ --viewport 320x640
python -X utf8 tools/gate/mb12b_probe.py --url http://localhost:4247/
```

## 七、`mb12b_probe` 判据表（12–16 条，全 true 才算过）

**A 源码（4 条）**

- `a_viewport_flag`：`ios_probe.py` 有 `--viewport` 且解析成 `(w, h)` 列表
- `a_trace_flag`：有 `--trace`，且调用了 `tracing.start` / `tracing.stop`
- `a_console_whitelist`：console 判定不是「只按 `/laoyou-api/`」，而是读一份**具名清单**（每项带 `reason`）
- `a_scope_ok`：`ios_probe.py` 里 `MEASURE` / `SCAN` 的采集范围仍是 `.modal:not([hidden])` 内的面板（上一批三条纪律不许被改回去）

**B 行为（2 条）**

- `b_mb12b_tests`：`game/tools/mb12b.test.ts` 真跑，`passed ≥ 4`
- `b_tsc`：`npx tsc --noEmit` 退出码 0

**C WebKit 运行时（5 条）**

- `c_shop_320`：320×640 WebKit，`shop` 屏不达标 **0**，`scanned > 60`，`bottom == True`
- `c_recipe_320`：320×640 WebKit，`recipe` 屏不达标 **0**，`scanned > 30`，`bottom == True`
- `c_iphone_repeat`：393×852 与 320×640 两档都能跑完（同一脚本两次调用都 exit 0）
- `c_unknown_404_red`：注入一个假 404（`fetch('/__not_exist__.png')`）⇒ 探针必须判红（这条证明白名单真的在管）
- `c_trace_written`：`--trace <dir>` 之后 `<dir>` 里有 `trace.zip` 且 > 10 KB

**D 判别力（2 条）**

- `d_floor_removed`：WebKit 里注入 `.pane button{min-height:0!important}` ⇒ 320 档 `shop` 不达标 **≥8**
- `d_scroll_from_top`：把 `scan_panel` 的 `b.scrollTop = 0` 去掉（或从中间开始）⇒ `scanned` 或 `bottom` 变化可测（说明那条纪律在起作用）

**E 自证（1 条）**

- `e_probe_json`：`probe.json` 落盘且 `ok` / `fail` 两栏完整，`len(ok) == 条数`

## 八、七条坑（都踩过）

1. `git worktree add` 的 stderr 是正常输出，不是失败。
2. WebKit 慢：单屏 30–60 秒，两档两屏约 3–5 分钟，探针里别开 `--headed`。
3. `[data-open]` 只是**开张**；**真开门是点 `.pill`**（上一批踩过）。
4. 面板页签被内容挡住 ⇒ Playwright `click` 报 `intercepts pointer events`，一律改 `pg.evaluate("… .click()")`。
5. 切页签后必须 `scrollTop = 0`，`SCROLL_MAX_STEPS = 40`，`step = 0.85 * clientHeight`。
6. 采集范围必须在 `.modal:not([hidden])` 里，否则混进 HUD 的钮（枚数虚高但判据仍绿，是「绿着错」）。
7. `python -X utf8 -c "…"` 里出现中文/引号/括号 ⇒ PowerShell 吞掉，落 `.py` 再跑。

## 九、交付九格（写进 `.junshi/handoff/fork33-DELIVER.md`）

1. 分支 + commit 号
2. 改了哪几个文件、各多少字节
3. `tsc` 结果
4. 你自己的测试文件与例数
5. `mb12b_probe` 条数与 true 数（附关键读数：320 档 shop / recipe 的 `scanned` / `bad` / `bottom`）
6. `--trace` 产出的 `trace.zip` 大小
7. 新缺口 P817 起（编号 + 一句原文 + 判据）
8. 最容易被合并冲回去的两处（写成「文件:行 · 症状」）
9. 本批没做的、留给下批的

做完把这份文件写到 worktree 里，然后回一条摘要给 `cs_K0xBRZbDid`。
