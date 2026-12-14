# fork51 · MB42′ 任务书（P1119 绑定断言 + P1120 口径定案）

> 派给：副窗1（老友粉模拟器-副窗，原生别名派活时现查）
> 工作树：`D:\项目\REA\REA\重构\老友粉店\.agents\worktrees\fork51`（旧树已回收勿引用）
> 分支：`batch/mb42-offbook-bind`，从 `main`（起点 `5698b100`）新建
> 端口：dev **4247**（preview 4243 备用）；改完不留端口
> 状态：**开**（本批唯一变因＝账本页月报的「账外五笔」绑定断言）

---

## 一、两条要做的

### P1119 `MONTH_OFF_BOOK_ROWS` 与账外字段没有绑定断言（主窗号）

**现象**：`game/src/ui/panels/ledger.ts` 里 `MONTH_OFF_BOOK_ROWS`（约 :126）是一张手写表，每行 `{ key, label }` 指向 `MonthRecord` 上的账外字段。**没有任何机制保证「表里的 key 一定存在、状态里的账外字段一定在表里」**——将来加一笔账外收入（例如「外卖小费」）忘了进表，月报会**全绿但静默少算**。

**要做**：
1. 在 `ledger.ts` 或 `game/tools/mb42.test.ts` 里建立**双向绑定断言**（编译期做不到就用单测 + 探针双保险）：
   - 表里每个 `key` 必须是 `MonthRecord` 上真实存在的字段（`keyof` 或运行时白名单）；
   - `MonthRecord` 上每一笔「账外」字段都必须在表里出现——判定方式是**显式清单**：在 `ledger.ts` 里写一个 `OFF_BOOK_KEYS = ["retailNet","packNet","contestBonus","eventGift","returnGift"] as const`（以实际字段名为准），`MONTH_OFF_BOOK_ROWS` 由它派生，`MonthRecord` 若新增账外字段而没进 `OFF_BOOK_KEYS`，单测必须红。
2. 单测（`game/tools/mb42.test.ts`）至少 5 条：
   - `off_book_rows_cover_all_keys`：表行数 === `OFF_BOOK_KEYS.length`，逐 key 对齐；
   - `off_book_keys_are_monthrecord_fields`：每个 key 在 `MonthRecord` 类型上存在（可用 `satisfies` 或运行时读一条真 `MonthRecord` 断言 `key in rec`）；
   - `off_book_sum_equals_total`：五行之和 === `monthOffBookSum()`；
   - `off_book_labels_are_human`：标签文字不含驼峰/下划线/`[a-z]_[a-z]` 形状；
   - `new_key_without_row_fails`：构造一条「表里少一行」的假表 ⇒ 断言必须失败（**判别力自证**，别只测绿的）。
3. 探针 `tools/gate/mb42_probe.py`（新建，≥6 项）：
   - `a_rows_match_keys`：DOM 上 `[data-off]` 个数 === `OFF_BOOK_KEYS.length`（**剥标签后比文字**，不要只数属性——`data-off` 的值本身就是字段名，上批已踩）；
   - `b_sum_equals_rows`：合计行 === 五行之和（读 DOM 文本再算）；
   - `c_binding_discriminative`：临时把一行注掉（`state` 注入或运行时删 DOM 不算，要**改源码后重建**）⇒ `a` 必须红，还原 ⇒ 绿。**这条必须写明在哪个构建产物上判**；
   - `d_no_camel_on_screen`：屏上不出现 `[a-z][A-Z]` 形状的字段名；
   - `e_pageerror` / `f_sim_untouched`（对批起点 diff `game/src/sim/` 必须 0 行）。
4. **不许动 `game/src/sim/**`**、不许动 `MonthRecord` 结构、不许加新账外字段。

### P1120 恒 0 五格收不收行（主窗已定口径，你只落文档 + 不改代码）

**主窗口径（照此写进文档，不要改产品）**：**五行固定保留，恒 0 照画 `¥0`**。
理由三条：
1. 恒 0 是「确实是 0」，不是「没记」——「没记」画 `—`（上批已定），两者不能混；
2. 算式行是玩家拿计算器对账用的，**行数会变**等于让玩家每次重找位置；
3. 收行会让「本月没有维护费」与「维护费为 0」看起来一样，反而更难解释。

**要做**：在批文档里写清这条口径 + 反例（若改成「0 就收行」会发生什么：算式行错位、`mb38`/`mb40` 判据与帧差 `ledger` 三屏基准全部要重存）。**P1120 本批不改代码，只结案成文档结论。**

---

## 二、硬边界

- 只写 `game/src/ui/panels/ledger.ts`、`game/tools/mb42.test.ts`、`tools/gate/mb42_probe.py`、`docs/` 本批文档、`game/data/evidence/mb42-2026-12-14/`、`game/data/standin-mb42.txt`。
- **不许**：动 `game/src/sim/**`、动 `MonthRecord`、动帧差基准（`tools/gate/framediff_probe/baseline/**` 归主窗，主窗合并后重存）、改 `docs/ACCEPTANCE.md`、改 `.junshi/ledger.md`、commit、push、build 后部署、跑 `eye_gate`/`ai_gate`/`playthrough_gate`/`deploy`、`session_create`。
- 新缺口从 **P1126** 起（P1119–P1125 已占）。
- 判据凡涉及「点得到 / 可见 / 不被遮挡」，**必须写明在哪个视口、哪个滚动位置上判**（新规矩，副窗2 在 `docs/23` 落地）。

## 三、验收（全部要真跑，数字写进回执）

| 编号 | 判据 |
|---|---|
| M1 | `npx tsc --noEmit` = 0 |
| M2 | `npx vitest run --no-file-parallelism` 全过，用例数 **≥ 2 043 + 本批新增** |
| M3 | `mb42_probe` 全绿，含 `c_binding_discriminative` 的**红样**（贴注掉一行后的失败原文） |
| M4 | `mb38_probe` 9/9、`mb40_probe` 11/11 复跑仍绿（你没动它们，但月报 DOM 结构变了要复核） |
| M5 | 四种子逐位不变 **124 013 / 153 095 / 152 470 / 112 108**，现金 **605 758 / 477 551 / 561 822 / 454 827** |
| M6 | `f_sim_untouched`：对 `5698b100` diff `game/src/sim/` = 0 行 |
| M7 | 新缺口从 P1126 起，文档 §五 写清现象/判据/为什么现在不做 |

## 四、回执五段（缺段打回）

1. 这批做了什么（文件 + 行号）
2. 一句话是什么
3. 数字怎么动（四种子逐位、用例数）
4. 探针多少（逐项 + 红样）
5. 还剩什么 + 下一步建议 + **一条我不放心的读数**

回信：用原生 `session_reply` 回主窗（派活时现查别名，别抄旧的）。
