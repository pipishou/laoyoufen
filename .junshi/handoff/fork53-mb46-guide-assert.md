# fork53 · MB46′ 任务书（引导卡三件结案：旧断言定性 / 互斥守卫 / 576×432 命中口径）

> 派给：副窗3（老友粉模拟器-副窗3，原生别名 `cs_4Tb0olY0tV`）
> 工作树：`D:\项目\REA\REA\重构\老友粉店\.agents\worktrees\fork53`（旧分支 `batch/mb39-extreme` 已合并回收，勿引用）
> 分支：`batch/mb46-guide-assert`，从 `main` 新建（起点以派活时 `git log -1` 为准）
> 端口：dev **4249**、preview **4248**；收工不留端口
> 状态：**可开工**（2026-12-14 22:2x 主窗发放）

---

## 零、这批的性质：先定性，再决定要不要改产品

本批三条都围绕**引导卡**（`.guide` / `.guiderestore`）。**先量后改**：M1 定性结论出来之前，
`game/src/**` 一行都不要动。若 M1 定性为「产品真的不挡了（回归）」，才允许动 `game/src/ui/guide.css`
或 `game/src/ui/guide.ts`，且**必须在回报里先说明改法与实测差值**，由主窗裁定。

## 一、M1：`mb23b_probe c_guide_is_the_old_blocker` 为什么红（本批核心）

现状（主窗抄的原文，`tools/gate/mb23b_probe.py:272-286`）：

```python
hit_guide = all("DIV.guide" in b["hitChain"] for b in d_guide["btns"])
...
self_after = all(b["hitSelf"] for b in d_after["btns"])
check("c_guide_is_the_old_blocker", hit_guide and self_after, ...)
```

它断言：1440×900 **引导卡可见时**，底栏按钮 `elementFromPoint` 的命中链里都有 `DIV.guide`；
点 `[data-guide-skip]` 收起后，每颗按钮 `hitSelf === true`。

要做：用**两个独立通道**定性，写进文档：

1. **几何通道**：1440×900 下 `.guide` 可见时的 `rect`、`computed display`、`hidden`、`z-index`、`pointer-events`，
   与三颗按钮的 `rect` 求交叠面积（不是「有没有重叠」，是**面积**）。
2. **命中通道**：逐颗按钮 `elementFromPoint(中心)` 的完整 `hitChain`（≥3 层）+ 同时刻 `hitSelf`，
   并给出「引导卡收起后」的同一组读数。
3. 另加**一次真机可复现的判定口径**：`document.querySelector('.guide').checkVisibility?.()`（或等价：
   `!hidden && computed display !== 'none'`）与命中结果**必须一致** —— 若「卡可见但它不挡（`pointer-events:none`）」，
   那就不是回归，而是**断言前提过时**（判 `attribution=test`）。

**三种结论，写死是哪一种**：
- (a) 断言过时（如今引导卡不覆盖底栏 / 有 `pointer-events` 区别）⇒ 改断言：把判据改成
  「可见时命中链**要么**含 `.guide` **要么** `pointer-events:none` 且命中自身」，并保留 `self_after` 那条；
- (b) 产品回归（卡可见却没挡、或收起后仍挡）⇒ 报回归 + 给出最小修法，**等主窗裁定再改**；
- (c) 环境假红（视口/字体/时序）⇒ 写清触发条件，探针加**显式前置等待**（不许 `sleep` 猜）。

禁止：直接把那条 `check` 删掉、改成恒 `True`、或注释掉。

## 二、M2：P1124 `.guide` 与 `.guiderestore` 互斥守卫

现状：`game/src/ui/guide.ts` 里 `paint()` 同段 if/else（`:676-710` 一带）分别设 `wrap.hidden` 与
`restore.hidden`，**没有任何断言**保证两者不会同时可见。

要做：
1. 单测（新建 `game/tools/mb46.test.ts`）至少 3 例：引导卡可见 ⇒ `guiderestore` 不可见；收起 ⇒ 反之；
   全关（`done`）⇒ 两者都不可见。用 `buildGuide()` 一类的纯函数出口或 DOM 夹具，别起浏览器。
2. **判别力自证**：临时把 `paint()` 的一个分支改成两边都 `hidden=false` ⇒ 至少一条必红；还原必绿。
3. 探针侧加一项 `i_guide_restore_exclusive`：三种状态下各读一次 `checkVisibility`，两两互斥。

## 三、M3：P1123 定口径「576×432 收起引导后命中 `canvas`」

事实（MB43′/P1075 实测）：576×432 下引导卡收起后，`elementFromPoint` 落到 `canvas`（576×432 的舞台），
1280×800 落到 `body`。缺口是**口径没定**，不是 bug。

要做：给出**判据句**（写进 `docs/23` 或本批文档），并从两种里挑一种，**推荐 A**：

- **A（推荐）**：`container` 命中 `canvas` 或 `body` 或 `.stage` 一律算「正常内容区」；
  判据写成「命中元素的 `tagName` ∈ {CANVAS, BODY} 或 `closest('.stage, .pane')` 非空」。
  理由：这两个都是「空白处」，而「点空白处」在小竖屏上本来就没有别的容器可落。
- B：必须命中某个显式容器（`.pane`/`.stage`）⇒ 576×432 上会**永远红**，且它不是缺陷是布局事实。

落了口径后，`p1075_probe` 的 `b4`/相关项把 `container` 判定换成正则里这条（**判据语义不许放宽到「随便命中什么都算」**：
`BUTTON`/`A`/`INPUT` 命中就说明点到了别人，仍必须红）。

## 四、M4：顺手改 `tools/gate/mb35b_probe.py:102-103` 的过时注释（P1125）

原文说「收起后仍占 313×209」，实测已证明那是**可见时**的盒子、收起后归零（由 `p1075_probe` 守卫）。
改成正确结论并注明「守卫在哪」。

## 五、硬边界

- 只许写：`tools/gate/mb23b_probe.py`、`tools/gate/p1075_probe.py`、`tools/gate/mb35b_probe.py`、
  `game/tools/mb46.test.ts`（新建）、`tools/gate/mb46_probe.py`（新建）、`docs/引导卡结案MB46′-2026-12-14.md`（新建）、
  `game/data/evidence/mb46-2026-12-14/`；**只有当 M1 定性为 (b) 且主窗裁定后才可动** `game/src/ui/guide.css` / `guide.ts`。
- **不许**：动 `docs/ACCEPTANCE.md`、`.junshi/ledger.md`、`.junshi/handoff/**`、帧差基准、`sim/**`、
  `ui/panels/**`（副窗1 正在改）、`tools/gate/mb28b_probe.py` / `mb30_probe.py` / `mb35b` 的 `judged_at` 部分
  （副窗2 正在改，你只许改 `mb35b_probe.py:102-103` 的注释）、commit、push、deploy、跑 `eye_gate`/`ai_gate`/`playthrough_gate`、
  `session_create`。替身（`probe:standin`）本批由主窗独占，你不要跑。
- 老探针会覆写别批已提交的证据：跑完 `git checkout -- game/data/evidence` 还原，本批证据只落 `mb46-2026-12-14/`。
- 新缺口从 **P1132** 起（用 P1132–P1135 这一段，副窗1 用 P1136 起）。

## 六、判据

| 编号 | 判据 |
|---|---|
| M1 | `mb23b_probe` 的 `c_guide_is_the_old_blocker` 有**定性结论**（a/b/c 三选一）+ 两通道读数（几何交叠面积 + `hitChain`）写进文档；探针 9/9 或按定性改后的项数全绿 |
| M2 | `mb46.test.ts` ≥3 例互斥守卫 + 判别力自证；探针 `i_guide_restore_exclusive` 绿 |
| M3 | 576×432 命中口径写死成一等判据句并落进 `p1075_probe`；`p1075_probe` 13/13（或加上新项后全绿） |
| M4 | `mb35b_probe.py:102-103` 注释改正；`mb35b` 14/14 |
| M5 | `npx tsc --noEmit` = 0；全量 `npx vitest run --no-file-parallelism` 用例数 **≥ 2 051** |
| M6 | `game/src/**` diff：若 M1 定性为 (a)/(c) 则 **必须为空**；为 (b) 则只许 guide 两文件且须主窗先裁定 |
| M7 | 新缺口 P1132–P1135 写清「现象/判据/为什么现在不做」 |
| M8 | 开工自检三行 + `session_discipline_probe --days 0` + `plugin_doctor.mjs` 数字进回执 |

## 七、回执五段（缺段打回）

1. 这批做了什么（文件 + 行号）
2. 一句话是什么（**M1 的定性结论单独一行写**）
3. 数字怎么动（交叠面积/`hitChain`/探针项数/vitest 用例数）
4. 探针多少（逐支逐项 true/false；判别力那项红绿原话）
5. 还剩什么 + 下一步建议 + **一条我不放心的读数**

回信：原生 `session_reply` 回主窗 `cs_kyp8R8Qq09`。
