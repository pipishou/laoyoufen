# fork52 · MB43′ 任务书（判据写法·7 落地 + `p1075_probe` 的 `judged_at`）

> 派给：副窗2（老友粉模拟器-副窗2，原生别名派活时现查）
> 工作树：`D:\项目\REA\REA\重构\老友粉店\.agents\worktrees\fork52`（旧树已回收勿引用）
> 分支：`batch/mb43-judged-at`，从 `main`（起点 `5698b100`）新建
> 端口：dev **4248**（preview 4245 备用）；改完不留端口
> 状态：**开**（本批唯一变因＝判据写法规则 + 一支探针的证据字段；**零产品代码**）

---

## 一、编号答复（你问的「这条规矩的编号请你定」）

**不占 P 号。** 缺口号留给「知道但没做的事」；这条是**判据写法规则**，进 `docs/23` 当规矩。
定名：**`判据·7`「点得到类判据必须写明判定位置」**（`docs/23` 现有六条硬规则之后接第 7 条；若那六条不是编号制，就写成一节 `## 七、判据写法：点得到必须写明在哪个滚动位置上判`，内部编号 `判据·7` 便于引用）。

## 二、要做三件

### 1. `docs/23` 落 `判据·7`（正文，不是索引）

必须写清五样：
- **规则**：凡判「点得到 / 可见 / 不被遮挡」，必须写明 **视口（宽×高）+ 屏（面板/打烊单/页签）+ 滚动位置（顶部/底部/指定 scrollTop）+ 判前是否把目标滚进视口**；
- **根因（真实案例）**：2026-12-14 `mb28b c_narrow_375` 在 375×667 红 —— 该行 `rect.y=757 > innerHeight=667`，`document`/`.pane` 都不可滚（`overflow:hidden` / `scrollHeight==clientHeight`），真正滚动容器是 `.modalbody`（`scrollHeight 1015 > clientHeight 716`）；滚到底 `scrollTop=299` 后 `y=562`、命中 True。定性＝**判据隐含「不滚也必须可见」**，不是产品坏；
- **反例句式**：❌「按钮点得到」→ ✅「在 375×667、账本页、`.modalbody` 滚到底（`scrollTop=299`）时，`.daymore` 的 `elementFromPoint` 命中自身」；
- **失败信息要求**：打 `y / h / vh`（或 `scrollTop / scrollHeight / clientHeight`）三样，让人一眼看出是「内容变长」还是「被盖住」；
- **禁止**：用「内容变长」当「被遮挡」的证据；用 `querySelector` 抓到隐藏模态里的同名节点就下结论。

### 2. `tools/gate/p1075_probe.py` 加 `judged_at`（你提的落地形态，照你自己写的做）

- 新增前置采集：`viewport`（宽×高）+ `stage`（portrait/landscape）+ `scroll`（判之前把目标滚进视口后读回的 `scrollTop`）+ `scrollHeight vs clientHeight`；
- `probe.json` 落 `judged_at` 字段；
- 每条命中类判据的输出行末带 `@1280x800 landscape scroll=0` 形状的后缀；
- 原有 13 项**判据语义一字不改**，只补证据字段；改后必须仍 **13/13**。

### 3. 顺手把 `mb35b_probe.py:102-103` 的过时注释改对（**P1125**，你已让号）

只改注释，不改判据；改完 `mb35b_probe` 仍 **14/14**。

## 三、硬边界

- 只写 `docs/23. 参考：界面硬规则与真事故.md`、`tools/gate/p1075_probe.py`、`tools/gate/mb35b_probe.py`（仅注释）、`docs/` 本批文档、`game/data/evidence/mb43-2026-12-14/`。
- **零产品代码**：`game/src/**` 一行都不许动（`git diff --stat` 必须为空）。
- **不许**：动 `docs/ACCEPTANCE.md`、动 `.junshi/ledger.md`、动帧差基准、commit、push、deploy、跑 `eye_gate`/`ai_gate`/`playthrough_gate`、`session_create`。
- 新缺口从 **P1126** 起（与副窗1 撞号就回报，别自己改号）。

## 四、验收

| 编号 | 判据 |
|---|---|
| M1 | `p1075_probe` **13/13**（带 `judged_at`） |
| M2 | `mb35b_probe` **14/14**（只改注释） |
| M3 | `game/src/**` diff **0 行** |
| M4 | `npx tsc --noEmit` = 0（你没动 TS，但树要干净） |
| M5 | `docs/23` 里 `判据·7` 五样齐全，且反例句式在 |

## 五、回执五段（缺段打回）

1. 这批做了什么（文件 + 行号）
2. 一句话是什么
3. 数字怎么动（探针项数、`game/src` diff 行数）
4. 探针多少（逐项）
5. 还剩什么 + 下一步建议 + **一条我不放心的读数**

回信：原生 `session_reply` 回主窗（派活时现查别名）。
