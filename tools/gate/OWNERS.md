# 窗位 ↔ 文件归属表（批 MB30′ · 续 P995）

> 这张表是**探针越界判据的唯一口径**（批 MB27′ 起）。
>
> 批 MB26′ 之前，每个探针的 `--commit <sha>` 只认「本窗那一次提交」—— 拿别的窗的提交号去跑，
> 就会把别人的文件数成越界（实测 `mb25d_probe --commit bfedd13` ⇒ 17/18，因为它数到了副窗3 的 `mb26d*`）。
> 现在改成**按本表过滤**：
>
> 1. 改动面里**属于本窗写入面**（探针自己在表里的那一窗）的路径 ⇒ 不算越界；**别的窗**的写入面 ⇒ 越界（红）；
> 2. **表外**（没有任何窗认领）的路径 ⇒ 越界（红）；探针自己 `own=` 里列的路径算本窗；
> 3. **单写口**（只有 W0 能写）⇒ 任何副窗探针里出现即越界（红）；
> 4. **共享**（证据图 / 临时脚本 / 批次文档 / 探针与测试目录）⇒ 不判。
>
> 判据强度不降：表是**白名单** —— 没写进来的路径一律算表外，所以「自己越界改了没人认领的产品文件」
> 照样红。同一窗的后一批提交不再误红：`mb25d_probe --commit bfedd13` ⇒ 全绿（副窗3 自己的 MB26′ 提交）。复验：`mb25d_probe --commit b58c3b0` ⇒ 红（它改了 `game/src/sim/customer.ts`，表里没人认领）；
> `mb25d_probe --commit ecf8c84` ⇒ 红（它动了单写口 `.junshi/ledger.md` 与 `docs/ACCEPTANCE.md`）。
>
> **表要随窗位维护**：每批开工/收工时改这一段；`tools/gate/probe_owner_check.py` 会扫出
> 「带 `--commit` 却没按本表过滤」的门，并列出表里已经找不到的路径。

## 一、窗位

| 窗位 | 树 | 本批分支 | 本批任务 |
| --- | --- | --- | --- |
| W0 主任务窗 | 仓库根 `老友粉店`（main） | main | 只调度、落账、发公告、收窗 |
| W1 副窗1 | `.agents/worktrees/fork51` | batch/mb30-narrow | P1017 / P1018 / P1019 |
| W2 副窗2 | `.agents/worktrees/fork52` | batch/mb30-archivemig | P1015 / P1016 |
| W3 副窗3 | `.agents/worktrees/fork53` | batch/mb30-evidence | P1011 / P1012 / P1013 |

## 二、写入面（探针读的就是这一段，`OWNERS:BEGIN/END` 之间）

<!-- OWNERS:BEGIN -->
[window W0]
game/src/main.ts
game/src/ui/panels.ts
game/src/ui/panels/dispatch.ts
game/src/ui/panels/types.ts
game/src/ui/hud.ts
[window W1]
game/src/data/people.ts
game/src/data/events.ts
game/src/data/events-more.ts
game/src/ui/dayNote.ts
game/src/ui/dayNote.test.ts
game/tools/mb27.test.ts
tools/gate/mb27_probe.py
game/tools/mb28_old.test.ts
tools/gate/mb28_old_probe.py
tools/gate/mb28_old_build.mjs
game/src/ui/hud.responsive.css
game/tools/mb30.test.ts
tools/gate/mb30_probe.py
[window W2]
game/src/ui/panels/ledger.ts
game/src/ui/panels/ledger.test.ts
game/src/ui/panels/panels.css
game/tools/mb27b.test.ts
tools/gate/mb27b_probe.py
tools/gate/mb26c_probe.py
game/src/sim/events.ts
game/src/sim/events.test.ts
game/tools/mb28b.test.ts
tools/gate/mb28b_probe.py
game/src/sim/save.ts
game/src/sim/save.test.ts
game/src/sim/state.ts
game/tools/mb30b.test.ts
tools/gate/mb30b_probe.py
[window W3]
game/src/sim/calendar.ts
game/src/sim/calendar.test.ts
game/src/ui/hud.css
game/tools/mb25d.test.ts
game/tools/mb26d.test.ts
game/tools/mb27c.test.ts
tools/gate/mb25d_probe.py
tools/gate/mb26d_probe.py
tools/gate/mb27c_probe.py
tools/gate/OWNERS.md
tools/gate/probe_owner_check.py
game/tools/mb28c.test.ts
tools/gate/mb28c_probe.py
game/tools/mb30c.test.ts
tools/gate/mb30c_probe.py
[single-writer]
.junshi/ledger.md
docs/ACCEPTANCE.md
deploy/
[shared]
game/data/evidence/
.tmp_
docs/
tools/gate/
game/tools/
[gate-probes]
tools/gate/mb25d_probe.py
tools/gate/mb26c_probe.py
tools/gate/mb26d_probe.py
tools/gate/mb27c_probe.py
<!-- OWNERS:END -->

## 三、口径细则（探针实现里照这个写）

- **认领**：路径 `p` 命中某条前缀 `a`（`p == a` 或 `p.startswith(a)`）即算命中；`a` 以 `/` 结尾表示目录。
- **越界** = 改动面里有路径满足其一：不在本窗写入面（`own=` 之外）、属于**别的窗**的写入面、属于**单写口**、或**表外**（没人认领）；
  命中 [gate-probes] / [shared] 不算越界。探针调用 `_OWN.judge(paths, own=…, drop=…, window="Wx")` 时按这个口径判。
- **共享**不判越界，但它不是「谁的都行」：证据图、临时脚本、批次文档、探针与测试目录
  只说明「这些路径不参与归属判定」，跨窗改动仍要在评审里看。
- **`game/src/ui/hud.ts` 目前无主**（MB20′ 热卖键 / MB23′ 营业期 / MB26′ 打烊单三批共用，
  本批谁都不许动）⇒ 它在表外，谁动它探针就红；要动就先在本表认领（见新缺口 P1007）。
- **门（`[gate-probes]`）**：这四个探针的越界判据必须引用本表；
  `probe_owner_check.py` 发现它们没引用就判红。历史门（mb24b / mb24c / mb24d / mb25c …）
  只报不改 —— 不在本窗写入面里。
