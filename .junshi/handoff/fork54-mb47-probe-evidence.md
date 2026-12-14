# fork54 · MB47′ 任务书（探针证据面统一：dev 守卫 + 替身读数落 UTF-8 JSON）

> 派给：**下一个空出来的副窗**（副窗1 / 副窗2 谁先回执就派谁；本批不动界面，与 MB45′/MB44′ 都不撞面）
> 工作树：优先复用空出来的那棵树，从 `main` 新建分支 **`batch/mb47-probe-evidence`**
> 端口：preview **4250**；收工不留端口
> 状态：**排队中（QUEUED，2026-12-14 22:2x 主窗登记）** —— 等第一棵副窗树空出来再开工，**不要提前抢**。

---

## 一、P1131：`mb42_probe` 判别力那项在 preview 上不可跑

现状：`tools/gate/mb42_probe.py` 的判别力项（`--mutate` 自证）依赖 Vite dev 热更新；在 `vite preview`
（服务构建产物）下必红/假红。同型问题已有两处解法：

- `tools/gate/mb38_probe.py` 的 `_serves_source(url)`：`urllib` 取 `/src/...`，须含某标识符；
  **注意**：vite 只监听 IPv6 ⇒ 先试 `localhost` 再试 `//[::1]`；读 **30 000** 字节（4 000 不够，目标串在 5 KB 之后）。
- `tools/gate/mb39_probe.py` 的 `ErrLog`：把「API 404 引起的 console error」算噪声。

要做：
1. 抽公共模块 `tools/gate/dev_guard.py`，提供 `serves_source(url, needle) -> bool` 与
   `ok_or_skip(check_name, cond, reason)`（SKIP 也必须 `ok(...)` 记绿并在 detail 写明原因，**不许静默跳过**）。
2. `mb42_probe` 的 `c` 项接它：dev ⇒ 真判；preview ⇒ SKIP 且 detail 打印「服务的是构建产物，判别力另在 dev 上验」。
3. `mb38_probe` 的 `_serves_source` 改成调用公共模块（**行为不变**，`mb38_probe` 9/9、`mb38_dev` 9/9）。
4. 判据：`mb42_probe` 在 preview 上 **11/11 全绿**（含 SKIP 说明），在 dev 上 `c` 真判红/绿有一次留痕。

## 二、P1128：替身读数落 `.txt` 是 UTF-16，读回按 utf-8 会乱码成 `[]`

现状：`npm run -s probe:standin` 的输出由 PowerShell `Tee-Object` 落盘 = UTF-16LE；任何按 utf-8 读它的脚本
会得到乱码/空数组，**看起来像「经济被动了」**（MB42′ 真踩过）。当前靠「依次试 utf-8/utf-16/gbk + 读不出不静默返回空」绕过。

要做：
1. 替身读数落 **UTF-8 JSON**（例如 `game/data/standin-latest.json`：四个种子的营收/现金/日均/流失/日期/commit），
   由替身脚本自己 `write`（不经 PowerShell 重定向）。
2. 保留/删除 `.txt` 由你定，但**判据必须满足**：删掉 `.txt` 后仍能读出四行，且每行带 `git rev-parse --short HEAD`
   证明是哪份源码跑出来的。
3. 读不出时**必须显式报错**（非零退出 + 人话），不许返回空数组。
4. 既有消费者（`mb36_probe e_seeds_unchanged`、`mb37_probe e_seeds_run`）改成读新 JSON，**判据语义不变**。

## 三、硬边界

- 只许写：`tools/gate/dev_guard.py`（新建）、`tools/gate/mb42_probe.py`、`tools/gate/mb38_probe.py`、
  `game/src/sim/standin.probe.ts`（**只许改输出面**，模拟逻辑一行不许动）、`tools/gate/mb36_probe.py`、`tools/gate/mb37_probe.py`、
  `docs/探针证据面MB47′-2026-12-14.md`、`game/data/evidence/mb47-2026-12-14/`、`game/data/standin-latest.json`。
- **不许**：动 `docs/ACCEPTANCE.md`、`.junshi/ledger.md`、`.junshi/handoff/**`、帧差基准、界面、`sim/` 的模拟逻辑
  （`standin.probe.ts` 只改打印/落盘）、commit、push、deploy、跑 `eye_gate`/`ai_gate`/`playthrough_gate`、`session_create`。
- **替身资源**：本批**允许**跑一次 `probe:standin` 验证（这是唯一需要替身的一步），跑前**必须问主窗**拿到独占许可，
  跑完报「本次替身跑了 X 秒、四行数值」。
- 新缺口从 **P1140** 起（P1136–P1139 归副窗1 那批，别撞）。

## 四、判据

| 编号 | 判据 |
|---|---|
| M1 | `dev_guard.serves_source` 在 dev 上 True、在 preview 上 False（两次实测留痕） |
| M2 | `mb42_probe` preview **11/11**（`c` 走 SKIP 且 detail 有原因）；dev 上 `c` 真判一次 |
| M3 | `mb38_probe` 9/9 + `mb38_dev` 9/9（改公共模块后行为不变） |
| M4 | 替身读数落 UTF-8 JSON；删 `.txt` 后仍读得出四行且带 commit 短哈希 |
| M5 | 读不出时显式非零退出（构造一次坏文件自证） |
| M6 | `mb36_probe` 9/9、`mb37_probe` 9/9（读新 JSON，语义不变） |
| M7 | `tsc` 0；`vitest` 用例数 ≥ 2 051 |
| M8 | 新缺口 P1140 起；文档写清「SKIP ≠ 通过」的口径 |

## 四·五、主窗已登记但本批**不做**（别扩范围）

主窗 22:23 盘点：`tools/gate/` 下共 **201 支** `*_probe.py`，而全门扫描名单是**手抄的 22 支**（`mb42/mb38/mb40/mb39/mb32/mb30/mb27c/mb28c/mb35c/mb37/mb31/p1075/mb35/mb35b/mb28b/mb28_old/mb34b/iphone_flow/bl/mb_p1` 等）。
`mb23b` 恰恰**不在名单里**，所以它红着没人看见（这就是 MB46′ 那条的来源）。

- 本批**只登记**，不改扫描流程：写一条 **P1140**「扫描名单是手抄的，201 支探针里哪些仍有效没有单一真源」，
  判据给「`tools/gate/sweep.json` 列明在役探针 + 一条断言：名单里每支文件存在；不在名单的探针必须在文件头标 `HISTORICAL`」。
- MB48′ 再决定要不要落地。**不要在本批顺手做。**


## 五、回执五段

1. 这批做了什么（文件 + 行号）
2. 一句话是什么
3. 数字怎么动（各探针项数、替身四行、JSON 字段）
4. 探针多少（逐支）
5. 还剩什么 + 下一步建议 + **一条我不放心的读数**

回信：原生 `session_reply` 回主窗 `cs_kyp8R8Qq09`。
