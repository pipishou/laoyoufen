# fork52 · MB44′ 任务书（P1126 中心口径 + `judged_at` 三支推广 + 真滚过判据）

> 派给：副窗2（老友粉模拟器-副窗2，原生别名派活时现查）
> 工作树：`D:\项目\REA\REA\重构\老友粉店\.agents\worktrees\fork52`（旧树已回收勿引用）
> 分支：`batch/mb44-judged-at-wide`，从 `main`（起点以派活时 `git log -1` 为准）新建
> 端口：dev **4248**、preview **4245**；收工不留端口
> 状态：**可开工**（2026-12-14 22:1x 主窗解锁发放；MB42′+MB43′ 已合并到 `22530111`；本批唯一变因＝判据证据字段，产品代码 0 行）
> 并行：副窗1 同时在 `fork51` 跑 MB45′（P1130+P1129，会动 `game/src/sim/offbook.ts` 与 `ui/panels/ledger.ts`）——**你不要碰这两个文件**，两边树互不影响

---

## 一、三件（顺序固定）

### 1. P1126 `p1075_probe b4` 的「原中心」口径

现状：`b4` 的 `center` 是**收起后**的 `rect` 算的（`0×0` ⇒ `center=(0,0)`），严格说应记「收起前那个中心」。
要做：`b4` 的 detail 同时给 `center_before` / `center_after`，并在 `judged_at.boxes[]` 里保留 `.guide` 收起前后的两套盒；**判据语义（13 项）不变**，仍 13/13。

### 2. `judged_at` 推广到三支有「点得到」判据的探针

`mb28b_probe.py`、`mb30_probe.py`、`mb35b_probe.py` 各接同一份采集（建议抽 `tools/gate/judged_at.py` 公共模块，别三处抄）。

**每支的 `container` 期望值不同，必须写死，不许写成「有可滚容器就算过」**：
| 探针 | 视口 | 期望 `container` |
| --- | --- | --- |
| `mb28b` | 375×667 | **`.modalbody`**（`scrollHeight 1015 > clientHeight 716`） |
| `mb30` | 568×320 / 720×405 | 窄横屏 `hud.responsive.css` 那档，**`document` 不可滚**（`overflow:hidden`），判据写明「不滚也在视口内」 |
| `mb35b` | 375×667 | **`body` 竖向可滚**（`scrollHeight ≈ 600+ > 432`；实测 `clip.h=7729`） |

### 3. 「真滚过」判据（本批的核心修正）

`judged_at.scrolled_into_view_before_judging` **禁止直接写 `true`**。改成：调 `scrollIntoView` **前/后各读一次 `scrollTop`**，差值 ≠ 0 才算「真滚过」；没滚就是 `false` 并在 detail 写「目标本来就在视口内（`scrollTop` 前后都是 0）」。
理由：MB43′ 实测两个视口都是 `scroll=0`，那个恒 `true` 字段**在本批没有判别力**——它只证明「我调过函数」。

## 二、硬边界

- 只写 `tools/gate/p1075_probe.py`、`tools/gate/mb28b_probe.py`、`tools/gate/mb30_probe.py`、`tools/gate/mb35b_probe.py`、可新建 `tools/gate/judged_at.py`、`docs/` 本批文档、`game/data/evidence/mb44-2026-12-14/`。
- **`game/src/**` 一行都不许动**（`git diff --stat -- game/src` 必须空）。
- **不许**：动 `docs/ACCEPTANCE.md`、动 `.junshi/ledger.md`、动帧差基准、commit、push、deploy、跑 `eye_gate`/`ai_gate`/`playthrough_gate`、`session_create`。
- 老探针会覆写别批已提交的证据：跑完 `git checkout -- game/data/evidence` 还原，本批证据只落 `mb44-2026-12-14/`。
- 新缺口从 **P1132** 起（P1120–P1131 已占；副窗1 那批用 P1136 起，别撞）。**注**：原任务书写「P1129 起」是笔误 —— P1129 是副窗1 本批要解的「取整口径」，不许再占。

## 三、验收

| 编号 | 判据 |
|---|---|
| M1 | `p1075_probe` 13/13（带 `center_before`/`center_after`） |
| M2 | `mb28b_probe` 13/13、`mb30_probe` 21/21、`mb35b_probe` 14/14（各自树上跑，`m_tree_is_*` 自检必须绿） |
| M3 | 三支 `probe.json` 里都有 `judged_at`，且 `container` 与上表**逐支对上**（写死，不是「有就行」） |
| M4 | `scrolled_into_view_before_judging` 由前后 `scrollTop` 差值推出；至少有一支能举出 `false` 的实例（目标本来就在视口内） |
| M5 | `game/src/**` diff 0 文件；`npx tsc --noEmit` = 0 |
| M6 | 新缺口从 P1132 起，文档写清现象/判据/为什么现在不做 |

## 四、回执五段（缺段打回）

1. 这批做了什么（文件 + 行号）
2. 一句话是什么
3. 数字怎么动（各支项数、`game/src` diff、`judged_at` 实例）
4. 探针多少（逐支 + 三支 `container` 实测值）
5. 还剩什么 + 下一步建议 + **一条我不放心的读数**

回信：原生 `session_reply` 回主窗（派活时现查别名）。
