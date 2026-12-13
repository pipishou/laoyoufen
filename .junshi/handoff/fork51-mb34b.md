# 任务书 · MB34b（建树指纹：把「验空」变成「验对」· P1069 ①）

> 派给：副窗1（W1）· 工作树 `.agents\worktrees\fork51` · 分支 `batch/mb34b-buildtree` · dev 端口 **4247** · 2026-12-13
> 起点：`git fetch origin` → `git rebase origin/main`（到 `129857b4` 或更新）→ `git switch -c batch/mb34b-buildtree`
> 本批**只做一件事**：给产物加一个**构建期写死的「这包是哪棵树」指纹**，让探针能自证「我量的就是这棵树」。**不碰界面（`hud.css`/`hud.responsive.css` 一概不动，副窗2 正在改）、不碰三拍与替身、不动任何数值。**

---

## 一、为什么要做（P1069 ①，原话）

副窗2 的原话：「并集为空只能证明**没连错端口**，证明不了**连对了树** —— server 起在另一棵树、端口却对，探针一样全 true。」今天已经踩过一次：4243 只绑 `[::1]`、4251 被主树占着。目前只能靠「curl 一个本批独有串」人工对账，靠人记不住。

**判据一句话**：探针启动时能读到「这个包是从哪棵树、哪个提交构建的」，并与期望值比对；不一致 ⇒ **当场红，不许继续跑**。

---

## 二、要做的东西（四处，别扩散）

### 1. `game/vite.config.ts`：构建期注入
- 用 `define` 注入一个常量（名字自定，建议 `__BUILD_INFO__`），值在**构建/dev 启动那一刻**从 git 取：
  - `branch`：`git rev-parse --abbrev-ref HEAD`（detached 时写 `HEAD@<sha>`）
  - `sha`：`git rev-parse --short=8 HEAD`
  - `dirty`：`git status --porcelain` 是否非空（布尔）
  - `builtAt`：ISO 时间
- **禁止把绝对路径打进包**（`D:\项目\...` 会进生产包、也会被 `copy_gate`/红线盯上）。只许 branch/sha/dirty/builtAt 四个字段。
- git 取不到时（比如打包机没 git）**不许崩**，写 `{branch:"unknown",sha:"unknown",dirty:null}`，这是可接受降级，探针遇到 unknown 记 S2 而不是红。

### 2. `game/src/main.ts`：只读出口
在 `window.__laoyou` 上加 `build: __BUILD_INFO__`（只读常量，不参与任何游戏逻辑）。**`declare global` 里同步加类型**，否则 tsc 红。

### 3. `tools/gate/probe_tree.py`（新建，公共件）
一个 30 行内的公共模块，给所有探针复用：
- `read_build(pg)` → 返回页面里的 `__laoyou.build`
- `assert_tree(pg, expect_branch=None, allow=("unknown",))` → 比对 branch（或 sha），返回 `(ok: bool, detail: str)`；detail 里带「期望 / 实到 / 这棵树的 `git rev-parse HEAD`」三样。
- **自带 `main` 自检**：`python tools/gate/probe_tree.py --selftest` 用假数据跑 3 个反例（branch 不符 / unknown / 缺字段），必须三红一绿。

### 4. `tools/gate/mb34b_probe.py`（新建，本批探针）
至少 6 项全 true：
- `a_dev_reports_branch`：起 dev（4247）后 `__laoyou.build.branch == "batch/mb34b-buildtree"`；
- `b_dev_reports_sha`：sha 等于 `git -C fork51 rev-parse --short=8 HEAD`；
- `c_preview_matches_dev`：`npm run -s build` + preview（4246）读到的 sha 与 dev 一致（同一次构建）；
- `d_wrong_branch_red`：把期望 branch 故意写成 `batch/not-this-one` ⇒ `assert_tree` 必须返回 False（**判别力自证，必须真有这条**）；
- `e_no_abs_path_in_bundle`：`game/dist` 全文件扫 `D:\\`、`项目\REA`、`/home/` 零命中（防止把机器路径打进包）；
- `f_gate_still_green`：`python -X utf8 tools/gate/debug_exit_gate.py` 与 `copy_gate.py` 都还是 ok（新增字段不许把它们弄红）。

---

## 三、不做（写了就是越界）

- 不动 `game/src/ui/**`（尤其 `hud.css` / `hud.responsive.css`：副窗2 正在这上面改 MB35b）。
- 不动 `game/src/data/beat.ts`、`game/src/sim/**`、替身（`probe:standin`）——**本批四种子必须逐位不变**（基线 124 013 / 153 095 / 152 470 / 118 831，现金 604 222 / 476 515 / 560 885 / 521 109；如 main 已有新基线，以 `runs/mb35` 里那份为准，并在回执写清用哪份）。
- 不 commit / push / build 以外的门（`eye`/`ai`/`playthrough`/`framediff`/`deploy` 全在主窗做；build 你可以跑，本批本来就要 build 验 preview）。
- 不改 `deploy/**`、不建会话、不动别的树。

---

## 四、验收（你自测，主窗全亲跑）

1. `mb34b_probe.py` **6/6 true**，且 `d_wrong_branch_red` 是真红过一次（把输出贴回执）。
2. `python -X utf8 tools/gate/probe_tree.py --selftest` 三红一绿。
3. 三绿：`npx tsc --noEmit` 0 错 · `npx vitest run --no-file-parallelism` 全过（本批不加单测也要跑，证明没弄坏）· `npm run -s build` 成功。
4. **四种子逐位不变**（`npm run -s probe:standin`），四条数字贴回执。
5. `debug_exit_gate.py` / `copy_gate.py` 仍 ok。

---

## 五、回执五段（缺一段打回）

1. 这批做了什么（一句话）。
2. 数字怎么动的（四种子四行；本批应当**一位不变**，变了就是越界）。
3. 探针多少（逐项读数 + `d_wrong_branch_red` 的红样原文）。
4. 还剩什么 + 下一步建议（例如：把 `probe_tree` 接进其它 11 支探针要不要单开一批）。
5. **我不放心哪条读数**（必写，并给「怎么才能验真」）。

另附：`git status -sb` 原文、`node_modules` 的 `LinkTarget + LastWriteTime`（开工/收工各一次）、`netstat -ano | Select-String ':4247'` 并集结果、`curl -s http://localhost:4247/` 里本批独有串 **`mb34b-2026-12-13`** 的命中回显。
