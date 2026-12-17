# 批 MB61′ 任务书（临时窗 / 接哪棵树看派活消息）· 探针门治：P1225 / P1226 / P1233 / P1234

> 派活方：主窗（老友粉游戏 · 主任务窗）｜日期：2026-12-17｜目标：把「探针自己会假红 / 要手跑」这几条门上的事收完
> 形状：只动 `tools/gate/` 与 `game/tools/`；**不动任何 `game/src/**` 产品源码**（这是硬边界）。

## 〇 工作树与分支

- 工作树：接哪棵看派活消息（等 MB58′/MB59′/MB60′ 任一窗交回后派）；起手 `git checkout -B batch/mb61-gate-hardening main`（main = 本批派活时的最新 main）
- 端口：dev **4255** / preview **4256**（`--strictPort`，用完自停）——若被占，换 4257/4258 并在回执写
- 只许写：`tools/gate/*_probe.py`、`tools/gate/probe_*.py`、`tools/gate/standin*`、`game/tools/*.test.ts`（仅当需补断言）、新 `tools/gate/mb61_probe.py`（或等价自测脚本）、`docs/批MB61-探针门治-2026-12-17.md`、`game/data/evidence/mb61-2026-12-17/`
- 不许写：任何 `game/src/**`、`game/data/standin-*.txt`/`standin-latest.json`（可读不可写，除 P1234 需要的只读校验）、别的工作树、`docs/ACCEPTANCE.md`、`.junshi/ledger.md`、`runs/**`
- 新缺口号从 **P1250** 起，最多用到 **P1254**

## 一 四件事现在什么样（主窗 12-17 09:45 读码/跑批）

### P1225 老探针 `s_sim_untouched` 只豁免 `clock.ts` 的硬编码路径

- 现场：`tools/gate/mb52_probe.py` / `mb53_probe.py` / `mb54_probe.py` 各有 `s_sim_untouched`（MB49′ 起语义：不许改 sim；MB56′ 因为改 `sim/clock.ts` 做了硬编码豁免）。先 `Select-String 's_sim_untouched' tools\gate\*.py` 看三处原文，照实读再改。
- 要做：把「允许改的 sim 文件」改成**从基线/任务书读**（例如读 `docs/` 里本批任务书、或读 `.junshi/handoff/fork*.md` 的「允许清单」，或探针接一个 `--allow-sim` 参数 / 读 `tools/gate/allow-sim.json` 登记表）；**默认仍不许改 sim**，登记表为空时与旧行为一致。
- 判据：三支探针的 `s_sim_untouched` 在 main 上跑过；把允许清单清空时仍能红（说明不是变松）；`grep 'clock.ts' tools/gate/mb5[234]_probe.py` 不再把该路径写死在判断里（或改为登记表读取，回执写清）。

### P1226 多窗同时跑时替身会被抢 CPU 拉长

- 现场：`npm run -s probe:standin`（`game/package.json` 的 `probe:standin` → 看实际脚本）；替身 36 月 × 4 种子，CPU 单核拉满。曾 1189s 超 900s 超时。
- 要做：跑前**自动查负载并排队/告警**，或**探针记录耗时拆解**（墙钟/CPU/等锁）。最小实现：在替身入口（脚本或 `tools/gate/standin_probe.py` 之类）加 `--check-load` / 启动时读负载、写 `standin-run.json`（耗时、开始/结束时间、load average），超阈值打印「有别的进程在抢 CPU」警告。**别改替身的模拟逻辑**。
- 判据：`x` 秒内回执能读出「本次替身耗时 / 是否有竞争」；不清负载时能提示；文档写清用法。

### P1233 `mb49_probe s_sim_untouched` 拿 `git diff origin/main` 判 → 合并已提交未推送时假红

- 现场：`tools/gate/mb49_probe.py` 里 `s_sim_untouched` 用 `git diff origin/main -- ...`（主窗实测：合并已提交未推送时假红，push 后 13/13）。
- 要做：改按**基线提交**判（如 `git diff <基线提交> -- <路径>`；基线提交从 `probe_scope` / env / `main@<sha>` 读），不再依赖 `origin/main` 是否更新。
- 判据：在「已提交未推送」的本地 main 上跑 `mb49_probe.py` 不红；改动前后红样各留一份 txt 进证据。

### P1234 `mb40` 替身缓存指纹变了就红，需 `--run-seeds`（约 250s）

- 现场：`tools/gate/mb40_probe.py`（`SEED_CACHE=game/data/standin-mb40.txt`）有 `m_seeds_unchanged`，比对 sim 目录指纹（`1af2e9ef807d0c0d` vs `d78666a9bcb742` 这类）——指纹一变就红，得跑 `--run-seeds` 重跑。
- 要做：探针自带**过期提示**（红时输出「缓存来自 <commit> / 指纹 <old>，现在 <new>，请跑 `--run-seeds`」）或**自动重跑**（默认关，`--auto-reseed` 开或直接自动）。也可加 `--run-seeds` 是否已有的确认（`mb40_probe.py` 有 `--run-seeds` 参数——先读代码）。
- 判据：把 `game/data/standin-mb40.txt` 当作过期场景时，红样文案带过期提示；`--run-seeds` 后 11/11 过（`--run-seeds` 会真跑 250s，回执贴读数；若你不跑，就用过期红样 + 文案说明）。

## 二 必须不退

- 36 支扫批全绿（你可以只复跑你改过的：mb49、mb40、mb52、mb53、mb54、mb56、mb51、mb42——其余别碰）。
- `npx tsc --noEmit`、`npx vitest run --no-file-parallelism`（≥225 文件 / ≥2197 例）、`npm run -s build`（build id 写回）、`copy_gate.py`
- **不动 `game/src/**` 是硬边界**：`git diff main -- game/src | wc -l` 必须为 0（写进回执）
- 旧证据被覆盖后 `git checkout -- game/data/evidence`，只留 `mb61-2026-12-17/`

## 三 交付前自检（回执逐条贴数字）

`cd game; npx tsc --noEmit` · `npx vitest run --no-file-parallelism` · `npm run -s build` · 改动过的探针逐支复跑（读数回执）· `python -X utf8 tools/gate/copy_gate.py` · `git diff --stat main -- game/src` 为 0 · `git status -sb` 干净、未 commit main、未 push

## 四 回报五段式

① 这批做了什么（文件 + 行号） ② 一句话是什么 ③ 数字怎么动 ④ 探针多少（含红样原文：P1233 在本地未推送 main 上的红样、P1234 的过期提示） ⑤ 还剩什么 + 新缺口（P1250 起，最多 5 个）+ 下一步建议

**你是叶子节点，不要再往下委派。** 做不完就回报做到哪、卡在哪。
