# MB89′ A 段 · 扫批口径与设施假红留痕

**基线：** `main@0809ed6b`（fork51 本分支 `batch/mb89-closeout` 从该 commit 起；`runs/mb89/01-计划.md` 先 cherry-pick 自恢复为 `e7760302`）。

**隔离：** 自建 detached 同 commit 工作树，仅用于运行旧探针，每次前/后 `reset --hard` + `clean -fd`，结果日志回写本仓 `runs/mb89/evidence/sweep/`。不污染主工作树，不改被测产品。

## P1410 续：mb82 盒口径（W0 2026-12-24 已核实授权）

- 首次全扫第 2 支 `mb82` rc=1；失败点 `wait_act(pg,"evening",timeout=9000)` 超时。不是新红、不新开缺口。
- 原因：`mb82_probe.py` 的 `url_with` 在 base 不以 `/` 结尾时在整串尾部补 `/`，把 `?daily=box` 吃成 `daily=box/`；`shell.ts` 严格等于 `"box"` 判定失败，落入 MB86 后默认 live 节奏，800ms 的等晚报口径自然超时。
- W0 选案 A：只把 `mb82_probe.py` 的 `enter_daily` 一行改为显式 `url_with(base, mode="daily", daily="box", runspeed=str(RUN_SPEED))`，固定盒口径；不改任何断言、阈值、产品。该修改在本分支随 MB89 交付，不推 main。
- 修前原始诊断：`mb82-url-caliber-red-preview.log`（4250）与 `mb82-url-caliber-red-dev.log`（本窗 dev4249）；两次均 `SOME RED 4/5`、pageerrors=[]。修后正式日志 `sweep/mb82.txt`、汇总 `sweep-summary.tsv` 为 rc=0。

## 同型调用口径：mb85 固定 `daily=box`

- `mb85_probe.py` 是 MB85 盒时代纸面/三臂探针，内部只补 `arm`/`runspeed`，默认打开会因 MB86 后默认 live 落不进 800/5000ms 盒节奏；初次以裸 dev URL 调用出现 evening 等待超时（旧代码/阈值未动）。
- 改用 W0 给的同型尾斜杠承载法：`--url http://localhost:4249/?daily=box&z=/`，脚本自己追加 `runspeed`/`arm`，实测页 URL 保留 `daily=box&z=%2F&runspeed=800`；mb85 **17/17 ALL OK**。仅在 `sweep-manifest.tsv` 记固定盒口径，不改 mb85 探针。
- `mb83` / `mb84` 同用 `?daily=box&z=/`，避免尾补 `/` 吃掉框择参数；实跑均绿（12/12、10/10）。`mb82` 因已按 W0 修订显式带 `daily=box`，清单保留 `?daily=box`。

## 归属纪律

- 现行/卫生口径要求 rc=0；旧债只按清单预登记 P1365（mobile classic 两条横屏 prefsbtn）、P1343（mb46/mb23b）、P1393（mb71）、P1394（mb34b）单列，绝不写成 pass。
- 超时/失败先查 URL 与运行口径；本段确认的只是调用设施问题，未改产品、阈值、旧断言。真正未入账红才停报 W0。
- 预览源：4250 实际返回仓库根 `game/dist/assets/index-B2BIiNxM.js`；本窗另起 dev4249 直接读基线源码，只供需要 Vite `/src` 的 ai_text / mb85 等。两路用途不同，不自称生产发布。

## 旧探针的 dev 声明与 classic 口径（非新红）

- 逐支实跑先遇到 `mb75` rc=2 `FAIL needs_dev_server`（0.4 秒守卫即退）；`mb75` 头部明写 `needs_dev_server = True`，只在 Vite dev 做源码判别。清单初版把全部旧支写 preview4250 不成立，不是产品红。
- 同一轮静态核查本名单另有 `mb78`、`mb79`、`mb70`、`mb72` 声明 `needs_dev_server = True`，`mb59` 明确用 `dev_guard.serves_source` 并检查 `needs_dev_server`；这些改由本窗已起的 dev4249 承载，`--url http://localhost:4249/?mode=classic`。其余旧支保持 preview4250 `?mode=classic`。mb75 单支实跑 **46/46 ALL PASS rc=0**（53.5 秒），无源码/断言/阈值改动；首次错误口径日志 `sweep-run-old.log` 与单支 `mb75-check.log` 保留事实。其余 dev 支的最终读数以 `sweep-summary.tsv` 与各自日志为准。

## 隔离树补预览构建（不是产品修复）

- 第一次全扫在 mb86 停：`75/76`，唯一 `RED j_first_paint` 为 `expected one main index-*.js, got []`；同轮其余 75 条及三档实跑、经典隔离、控制台全绿。4250 实际由仓库根 `dist` 提供，VP 隔离树 reset/clean 后没有 gitignore 的 `dist`，所以体积哈希检查读空目录；不是页面故障或缺包回归。
- 扫批器只在隔离树的每支开跑前，把仓库根这份预置 `game/dist` 原样拷入（不改 tracked 源、不重建、不写回根），重测 mb86 **76/76** rc0。首次缺失诊断文本随 `--only mb86` 写同名日志被成功日志覆盖，事实保留于本注记与 `mb86-check.log`；失败归因是测试装置，不立新 P。
- 初版失败/成功日志均属临时运行记录，最终以全扫 `sweep-summary.tsv` 的逐支 rc 为准。

## 隔离树缺 `node_modules`：mb36 盒内单测体假红（不是产品修复）

- 首轮续扫到 `mb36`：rc=1，`6/9`，`c_taste_clamp`/`d_total_still_108` 均「无输出」、`g_discriminative` 拆夹子与还原均无单测输出；而页面项 `a/b/h/i` 与四种子 `e` 全 PASS。原因：mb36 不只做浏览器项，还从 cwd 调 `npx vitest run src/sim/score-cap.test.ts`；临时 detached 树没有 gitignore 的 `game/node_modules`，故子命令没有运行，不是 `score.ts`/单测回归。
- runner 只在单支存活期间为隔离树 `game/node_modules` 建 junction → 本窗树 `game/node_modules`，运行后只摘掉该链接，绝不递归碰真实依赖；`reset` 前后都清理，已验证运行后 `junction_left=False`。这是测试设施，不改探针、单测、产品代码或阈值。
- 修后 `mb36` 单跑 **9/9 rc0**，`g_discriminative` 真红（拆夹子后 ①/③ failed）且还原全绿；完整日志 `sweep/mb36.txt`，单支复验 `mb36-check.log`。首次无依赖错误日志事实保留于本文及 `mb36-check` 前一轮被覆盖说明；不立新缺口。

## W0 归类：mb87 的 P1412 旧树守卫债

- 最终全扫 mb87 `rc=1`，实测 **22/23 行为/布局/控制台全 PASS**；唯一红 `z_tree_assert bad=['tools/gate/mb81_probe.py','tools/gate/ops_probe.py']`。
- 原因：MB87 探针把 `START` 硬钉在 `da398ae8`；基线 main 后续合法收口与 P1410/P1411 两个祖先探针的卫生改动，被旧守卫算作批外。**不是产品红，不新开号、不改断言、不改阈值。**
- W0 2026-12-24 明确归属 **P1412 旧账**；汇总表 expected 标 `P1412类`，归因写「旧债P1412—已入账，不计新红」，读数保留 `22/23; FAIL行=1`，不写成全绿。

## ai_text 的盒口径（同型调用参数）

- 裸 dev4249 首跑：`7/8` 后 `wait_act(pg,"evening",timeout=8000)` 超时；前七条远程/守卫/缓存行为均 PASS，pageerrors 非红因。旧探针 `enter_daily` 自带 `runspeed=800` 并假定盒节奏，MB86 后裸默认 live；未改探针、阈值或产品。
- `ai_text` 还要求直接读取 `/src/flow/narrative.ts` 源码模块。若给 `args.url` 带 query（即使加 `z=/` 承载尾斜杠），其 `guard_dev` 会把模块路径直接拼在 query 后，实际 URL 成 `?daily=box&z=/src/flow/narrative.ts`（路径仍是 `/`，返回 HTML），于是 rc=2 `needs_dev_server`；这是调用设施限制，不是 AI/产品红。
- W0 的语义原则仍为显式盒口径。因此新增只在 localhost 的本地说辞跳板 `runs/mb89/box_gateway.py`（listen 4266 → upstream 127.0.0.1:4249）：根路径请求补 `daily=box` 后 302，`/src/...` 原样 302；浏览器跟随落回 Vite，HMR/接口不经过它。探针零改动，manifest `ai_text` 的 base 改 `http://localhost:4266/`。核验：根 302 → `http://127.0.0.1:4249/?daily=box` HTTP 200；`/src/flow/narrative.ts` 302 → Vite 源码 HTTP 200 `text/javascript`；日志 `evidence/box-gateway.log`。重测 `ai_text` **12/12 ALL OK rc=0**，日志 `sweep/ai_text.txt`，无产品/阈值/旧断言修改。
