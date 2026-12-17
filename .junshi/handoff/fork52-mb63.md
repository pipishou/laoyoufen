# 批 MB63′ 任务书（fork52）· 探针门面收尾（P1240 / P1242 / P1243 / P1250 / P1251 / P1253 / P1254 / P1255）

> 派活方：主窗（老友粉游戏 · 主任务窗）｜日期：2026-12-17｜目标：把上一轮两批留下的 8 条「门上的手尾」一次收完
> 形状：**只动探针/工具/测试**，产品源码零改动。

## 〇 工作树与分支

- 工作树：`D:\项目\REA\REA\重构\老友粉店\.agents\worktrees\fork52`（旧树已回收勿引用）
- 起手：`git checkout -B batch/mb63-gate-tail main`（main = `5340250c`）
- 端口：dev **4251** / preview **4252**（`--strictPort`，用完自停）
- 只许写：`tools/gate/**`、`game/package.json`（**只许改 `probe:standin` 这一行**）、`game/tools/*.test.ts`（仅补断言）、`docs/批MB63-探针门面收尾-2026-12-17.md`、`game/data/evidence/mb63-2026-12-17/`
- **硬边界：不动 `game/src/**`**——`git diff main -- game/src` 必须 0 行
- 四种子逐位不变 69889 / 81324 / 85613 / 83044（本批不动 sim）
- 新缺口号从 **P1261** 起，最多 **P1265**

## 一 八件事现在什么样

### P1240 · `mb27b_probe.py` 的 `ALLOWED` 白名单是硬编码（`:116-131`）

- 现状：MB59′ 在 worktree 模式把 `panels/types.ts`、`hud.ts`、`main.ts` 改了 → 不在 ALLOWED → `f_boundary_respected` 红（18/19）；合并到 main 后自动绿（main 上工作树无 diff）。每批都要手更这份清单。
- 要做：白名单**从任务书/登记表读**（照 `tools/gate/allow-sim.json` 的做法：`tools/gate/allow-edit.json` 或从 `probe_scope` 的机制引一份；注意别把 ALLOWED 变成「全放行」——要保留判别力）。
- 判据：`mb27b_probe` 在 main 上 19/19；再构造「白名单外文件被改」时 `f_boundary_respected` 仍能红（红样留证）。

### P1242 · `mb59_probe.py` 只有 2 条消融（compact / notelink）

- 现状：`--mutate compact|notelink` 只覆盖 P1219/P1220；`d_collection_regs_visible_375`（P1222）与 P1218/P1221 的静态断言没有消融红样。
- 要做：至少给 `d_collection_regs_visible_375` 加一条消融（把图鉴里那行 `常客 N 位` 相关文本拿掉 → 必红）；P1218（`main.ts` 的 `as` 断言）与 P1221（fixture）可各补一条源码级消融或说明为何不可消融。
- 判据：`mb59_probe` 11/11 不退；新消融红样落 `runs`… 不，落 `game/data/evidence/mb63-2026-12-17/`（`mutate-red-*.txt`）。

### P1243 · `mb55_probe.py` 仍内联 `SET_EXTREME_JS`

- 现状：`mb59` 与 `mb59.test` 已读 `game/tools/fixtures/extreme-topbar.json`，但 `mb55_probe.py` 自己还内联字面。
- 要做：`mb55_probe.py` 改读同一份 JSON（等价替换，行为不变）。
- 判据：`mb55_probe` 11/11；`grep 'collection.likes = \[\]' tools/gate/mb55_probe.py` 不再有硬编码字面。

### P1250 · `package.json` 的 `probe:standin` 还没接 wrapper

- 现状：`"probe:standin": "vitest run --config vitest.probe.config.ts -t 替身"`；`tools/gate/standin_wrapper.py`（MB61′）已有但没接。
- 要做：改成经 wrapper 起（`python -X utf8 ../tools/gate/standin_wrapper.py`，cwd=game；看 wrapper 的 CLI 参数怎么用——它可能要用 `--cmd` 或自带默认，读它的 argparse）。改之前确认 wrapper 能正确传 `-t 替身` 与 config。
- 判据：`npm run -s probe:standin` 能真的跑出四行替身读数并落 `standin-run.json`；**要么实跑一次（约 250s）**，要么把「改完后的命令」先用 `--check-load`/`--help` 验证再如实说明没跑全量（回执写清）。**别把四种子读坏了**。

### P1251 · `mb52/53/54` 的 `s_sim_untouched` 仍拿 `git diff main` 判

- 现状：MB61′ 把这三支改成了读 `sim_outside_allowed(changed)`（登记表），但**基线**还是 `git diff main`（`mb52_probe.py:720`、`mb53_probe.py:456`、`mb54_probe.py:691` 附近；先读原文确认）。在 main 上 diff=0 恒绿、本地 main 前进时会失真。
- 要做：改用 `probe_scope.sim_baseline_ref()`（mb49 那套）当基线 + 登记表判断。
- 判据：三支在 main 上仍分别 18/18、18/18、21/21；把 `LAOYOU_SIM_BASELINE` 指到一个含 sim 改动的旧基点时能如实红（红样留证）。

### P1253 · `standin_wrapper` 的竞争检测只认 node/python，没有真双跑验证

- 现状（MB61′）：`standin_wrapper.py` 认进程名 node/python；`--fail-on-load` 默认关；没做真双跑。
- 要做：至少一次**真实竞争**验证（例如起一个占 CPU 的 python 忙循环，同时 `--check-load` → 应告警/`--fail-on-load` exit 3）；如果 npm/cmd 壳漏检，补上（如同时看 `npm`/`cmd`/`powershell`，或用 CPU 总量/load 而非只进程名）。
- 判据：红样与绿样都留证（`mb63` evidence）。

### P1254 · `mb40_probe.py` 的 `d_sim_untouched` 没接登记表豁免

- 现状：`mb40_probe.py` 的 `d_sim_untouched`（约 :159-178）改成 sim 基线判之后，仍按「sim 一字节不许改」判；MB56′ 那种已登记改动在非 main 分支上会红。
- 要做：接 `sim_outside_allowed`（与 mb52/53/54 同一套），保持一致。
- 判据：main 上 `mb40` 11/11；构造工作分支上单改 `clock.ts` 时 不红（登记表里允许），改别的 sim 文件仍红。

### P1255 · `mb18_probe.py` 的 D 判别力两条过时（`d_zindex_back_breaks` / `d_overlap_back`）

- 现状：`mb18_probe.py` 13 条 check；D 组注回旧 CSS（`INJECT_BACK`）期待 `.guide` 与 `.eventmodal` 重叠、关叉命中 False；现在几何早已不重叠（baseline overlap 已是 0）→ 两条恒红。
- 要做：按**现几何**重立判别力（注回什么能让它真的坏：比如注入 `.eventmodal{z-index:60!important}` + 让 guide display:flex 显示并给个重叠 ？先读 mb18_probe 的 D 段与 run_viewport 的测量逻辑），让「坏 → 红」成立且「好 → 绿」。
- 判据：`mb18_probe` 恢复全绿（13/13 或按实际条数）；红样原文留证。

## 二 必须不退

- `mb49 13/13`、`mb40 11/11`、`mb52 18/18`、`mb53 18/18`、`mb54 21/21`、`mb55 11/11`、`mb56 6/6`、`mb57 25/25`、`mb58 15/15`、`mb59 11/11`、`mb60 9/9`、`mb61 14/14`、`framediff 30/30`、`mb42 12/12`、`mb51 6/6`
- `npx tsc --noEmit`、`npx vitest run --no-file-parallelism`（≥228 文件 / ≥2240 例）、`npm run -s build`、`copy_gate`
- 旧证据被扫过之后 `git checkout -- game/data/evidence`，只留 `mb63-2026-12-17/`

## 三 交付前自检（回执逐条贴数字）

`cd game; npx tsc --noEmit` · `npx vitest run --no-file-parallelism` · `npm run -s build` · 以上探针逐支复跑 · `copy_gate` · `git diff --stat main -- game/src` 为 0 · `git status -sb` 干净

## 四 回报五段式

① 做了什么（文件 + 行号） ② 一句话 ③ 数字怎么动 ④ 探针读数 + 红样原文 ⑤ 还剩什么 + 新缺口（P1261 起最多 5 个）+ 下一步建议

**你是叶子节点，不要再往下委派。** 做不完就回报做到哪、卡在哪。
