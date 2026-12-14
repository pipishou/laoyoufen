# fork51 · MB45′ 任务书（P1130 账外清单单一真源 + P1129 取整口径）

> 派给：副窗1（老友粉模拟器-副窗，原生别名 `cs_x5qcfOrCiN`）
> 工作树：`D:\项目\REA\REA\重构\老友粉店\.agents\worktrees\fork51`（旧树 `batch/mb42-offbook-bind` 已合并回收，勿引用）
> 分支：`batch/mb45-offbook-sim`，从 `main` 新建（起点以派活时 `git log -1` 为准，应是 `22530111`）
> 端口：dev **4247**、preview **4246**；收工不留端口
> 状态：**可开工**（2026-12-14 22:1x 主窗发放）

---

## 零、本批唯一一次「允许动 `game/src/sim/**`」

你要动的两件都在「真源位置」上，所以本批**破例允许改 `sim`**。但只许动**清单与校验**，
**不许动任何计算**：

- `game/src/sim/offbook.ts`：只许**新增导出**（搬进来的清单 + 校验函数），`EMPTY_OFF_BOOK` 与
  `noteOffBook()` **一个字不许改**（`noteOffBook` 里有取整 `Math.round(x*100)/100`，那是记账，不是显示）。
- `game/src/sim/ledger.ts` 的 `closeMonth()`、`game/src/sim/state.ts` 的 `MonthRecord`、
  `game/src/sim/save.ts` 的 `SAVE_VERSION`（仍 38）**一个字节不许动**。
- 判据里的硬红线：四种子**逐位不变**（见 §四）。只要四种子动了，立刻停手回报，不许自己找理由。

---

## 一、P1130：`OFF_BOOK_KEYS` 搬到 sim（断言只搬不减）

现状（主窗已核过的原文）：

- `game/src/ui/panels/ledger.ts:137-143` `export const OFF_BOOK_KEYS = [...] as const satisfies readonly (keyof MonthRecord)[]`
- `:145` `export type OffBookKey = (typeof OFF_BOOK_KEYS)[number]`
- `:148-151` `export const MONTH_SPLIT_KEYS = ["branchRevenue", ...OFF_BOOK_KEYS]`
- `:154-160` `const OFF_BOOK_LABELS: Record<OffBookKey, string>`（**私有**，只在界面用）
- `:163-165` `export const MONTH_OFF_BOOK_ROWS = OFF_BOOK_KEYS.map(...)`
- `:171-180` `export function checkRowsBinding(rows, keys)`
- `:400` 合计行文案里写死「账外五笔」

问题：这份清单同时被**模拟层**（`sim/offbook.ts` 记的 `MonthOffBook` 七格、`closeMonth` 写的六个
`MonthRecord` 字段）与**界面层**（月报五行）使用，却住在 `ui/` 里 ⇒ 将来加一笔账外收入，
`sim` 侧的人不会想到去翻界面文件。

要做：

1. 把 `OFF_BOOK_KEYS` / `OffBookKey` / `MONTH_SPLIT_KEYS` 搬到 `game/src/sim/offbook.ts`
   （与 `MonthOffBook`、`noteOffBook` 同一文件，注释里写清「为什么住在 sim」）。
2. `game/src/ui/panels/ledger.ts` 改成 **re-export**（`export { ... } from "../../sim/offbook"`），
   保证 `mb38.test.ts` / `mb40.test.ts` / `mb42.test.ts` / `tools/gate/*_probe.py` 的 import 路径
   **一处都不用改**。
3. **断言只搬不减**：`game/tools/mb42.test.ts` 现有 8 例一条都不许删、不许放宽。新增 sim 层守卫
   （写在新文件 `game/tools/mb45.test.ts` 或 `game/tools/mb45-offbook.test.ts`）：
   - `OFF_BOOK_KEYS` 每一项都能从一份**真跑出来的** `MonthRecord` 上读到有限数（现成样本：
     `game/tools/mb42.test.ts` 里那份真月结记录，或复用 `ledger-recon.test.ts` 的构造方式）；
   - `MONTH_SPLIT_KEYS` 的去重/顺序断言：`[0] === "branchRevenue"`、其余按 `OFF_BOOK_KEYS` 顺序；
   - 判别力自证（**必须有**）：往 `OFF_BOOK_KEYS` 临时塞一个 `MonthRecord` 上不存在的字段名
     （`as const satisfies` 会在编译期挡住 ⇒ 用 `as unknown as` 绕过做运行时断言），
     `checkRowsBinding` 与「每项都是真字段」两条里**至少一条必须红**；还原后绿。
4. 顺手清死计数：`:400` 的「账外五笔」改成由清单长度派生（`账外${中文数字}笔`），
   **渲染出来的字必须与今天逐字节相同**（5 笔仍是「账外五笔」）——这是本批唯一允许的文案来源改造，
   不许顺手改其它字。

## 二、P1129：取整口径（只改算法不改印钱格式）

现状与坑：

- `game/src/ui/panels/shared.ts:38` `money(n) => ¥${Math.round(n).toLocaleString("zh-CN")}` —— 每处都按元取整。
- `monthOffBookSum` / `monthGrandTotalOf`（`ledger.ts:193/218`）用的是**未取整原值**求和
  ⇒ 五行分别取整之和与合计取整**可能差 1 元**（副窗1 在 MB42′ 自报过：`b_sum_equals_rows` 用带 `.5` 的种子会假红）。
- 这句说明**不能常驻**（会把所有月报行都改成两行，帧差基准全废）：见判据 M6。

要做（**只这一种做法，A 案**；`B 每行保留 2 位小数` / `C 合计按逐行取整值相加` 都已否）：

1. 算法保持「合计 = 未取整原值求和」；**新增**一个纯函数（名字自取，建议 `monthRoundNote(m): string | null`），
   只在「`Math.round(逐行取整后之和) !== Math.round(合计原值)`」时返回一句人话，
   建议文案：`合计按未取整累加，与逐行相加差 ¥1`（差值真算出来，不许写死 1）。
2. 渲染：`data-month-total` 那行**只在非 null 时**追加 `<span class="lmeta-sub" data-month-round>` 或
   紧跟一句；`null` 时**一个字符都不许多**。
3. 单测（三条，缺一条打回）：
   - 整数样本（营收 20 000 + 五行 431/813/1 200/350/97）⇒ note **必须是 null**；
   - 构造 `.5` 样本（例如五行各 `x.5` 使逐行取整之和 ≠ 合计取整）⇒ note 非 null 且差值写对；
   - 判别力：把 note 改成常驻返回固定句 ⇒ 第一条必须红。

## 三、硬边界

- 只许写：`game/src/sim/offbook.ts`、`game/src/ui/panels/ledger.ts`、`game/tools/mb45*.test.ts`（新建）、
  `tools/gate/mb45_probe.py`（新建）、`docs/账外单一真源与取整口径MB45′-2026-12-14.md`（新建）、
  `game/data/evidence/mb45-2026-12-14/`。**`game/src/ui/panels/shared.ts` 的 `money()` 不许动。**
- **不许**：动 `docs/ACCEPTANCE.md`、动 `.junshi/ledger.md`、动 `.junshi/handoff/**`、动帧差基准、
  动 `game/src/sim/ledger.ts` / `state.ts` / `save.ts`、commit、push、deploy、跑 `eye_gate`/`ai_gate`/`playthrough_gate`、
  `session_create`。**替身（`npm run -s probe:standin`）本批由主窗独占跑**，你不要跑。
- 老探针会覆写别批已提交的证据：跑完 `git checkout -- game/data/evidence` 还原，本批证据只落 `mb45-2026-12-14/`。
- 新缺口从 **P1136** 起（P1120–P1135 已占/已排；副窗2 那批用 P1132–P1135，别撞）。

## 四、判据（缺一条不算完）

| 编号 | 判据 |
|---|---|
| M1 | `game/src/sim/offbook.ts` 是唯一真源；`ui/panels/ledger.ts` 里**不再出现** `= [` 形式的 `OFF_BOOK_KEYS` 字面量数组（只有 re-export） |
| M2 | `mb38.test.ts` / `mb40.test.ts` / `mb42.test.ts` **一例不删**，全绿；全量 `npx vitest run --no-file-parallelism` 用例数 **≥ 2 051**（只增不减） |
| M3 | sim 层新增守卫：清单每项都是真 `MonthRecord` 上的有限数字段；判别力自证（塞不识字段必红、还原必绿） |
| M4 | `npx tsc --noEmit` = 0 |
| M5 | 屏上「账外五笔」渲染**逐字节不变**（`mb38.test.ts:133` 的 `合计 ¥22,890（营收 ¥20,000 + 账外五笔 ¥2,890）` 断言原样通过） |
| M6 | 整数样本下 `data-month-round` **不出现**；`.5` 样本下出现且差值对 |
| M7 | `npm run -s build` 通过；`index-*.css` 与改动前**同名同哈希**（本批不加类名样式；若必须加 `lmeta-sub` 样式，先在回报里说明，主窗决定是否重存帧差） |
| M8 | 本批探针 `tools/gate/mb45_probe.py` ≥8 项全 true，含：①`a_single_source`（扫 `ui/panels/ledger.ts` 无字面量清单）②`b_rows_match_keys`（DOM 五行 `data-off` 与清单逐项对上）③`c_round_note_absent_on_integer` ④`d_round_note_present_when_off_by_one`（注入 `.5` 月报）⑤`e_total_text_intact`（合计行原文含「账外五笔 ¥2,891」）⑥`f_sim_untouched`（`git diff --stat -- game/src/sim/ledger.ts game/src/sim/state.ts game/src/sim/save.ts` 为空）⑦`g_no_pageerror` ⑧判别力项（注掉 re-export 或改 note 必红，`--mutate` 自证） |
| M9 | 文档写清：为什么清单住 sim / P1129 三种做法与为什么选 A / 探针清单 / 复现命令 / 新缺口（P1136 起） |
| M10 | 开工自检三行 + `session_discipline_probe --days 0` + `plugin_doctor.mjs` 数字写进回执 |

## 五、回执五段（缺段打回）

1. 这批做了什么（文件 + 行号，`git diff --stat` 原文）
2. 一句话是什么
3. 数字怎么动（vitest 用例数、探针项数、`game/src/sim` 改了几行、TSC）
4. 探针多少（逐项 true/false + 判别力那项的红/绿原话）
5. 还剩什么 + 下一步建议 + **一条我不放心的读数**（例如「M7 的 CSS 同名同哈希我只在 xxx 上验过」）

回信：原生 `session_reply` 回主窗 `cs_kyp8R8Qq09`。
