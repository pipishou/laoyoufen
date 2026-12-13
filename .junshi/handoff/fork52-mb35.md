# 任务书 · 副窗2（fork52）· MB35′ 三拍做粉（B1）

> 读者：被派活的副窗2。**你的工作树是 `.agents\worktrees\fork52`，分支 `batch/mb35-beat`，起点 main@本任务书提交。**
> 方案原文：`.junshi/solution-MB34-MB35-CB.md` §六 §七 §十（先读，再动手）。
> 回哪个窗：主任务窗原生别名 **`cs_kyp8R8Qq09`**（用 `session_reply`）。

## 一、这批是**玩法增量**：四种子必须变，不变就是失败

判据源是地方标准《非物质文化遗产 南宁老友粉制作技艺》（ICS 67.020，2024-12-24）：**煸干水分 → 爆炒 5–6 秒 → 立即加热汤 → 汤保温 80–100℃**。

| 拍 | 玩家/替身要做的 | 成功 | 失败档 |
| --- | --- | --- | --- |
| ① 煸 | 酸笋煸干水分 | 火候条落 60–90% | <60% 水气重（味 −1 档）；>90% 焦（味 −2 档） |
| ② 炒 | 爆香窗口 | 落点 5.0–6.0 秒 | <5 秒 没爆香（镬 −1）；>6 秒 焦苦（镬 −2、满意度 −） |
| ③ 煮 | 汤温 80–100℃ | 出锅汤温 ≥80℃ | <80℃ 汤不滚（味降 1 档） |

`BeatResult{ blanch: 0|1|2, stir: 0|1|2, boil: 0|1|2 }`（0 失败档 / 1 及格 / 2 到位），存 `state.beat`，**进 `scoreOf()` 作为输入位**。

## 二、范围（本批**不碰界面**）

只许动这些：

| 文件 | 改动 |
| --- | --- |
| `game/src/data/beat.ts`（新） | 常量：三拍窗口（煸 60–90%、炒 5.0–6.0 秒、汤 ≥80℃）、默认耗时（总 6 游戏分钟，可调）、档位扣分系数 |
| `game/src/sim/beat.ts`（新） | 状态机 `idle→blanch→stir→boil→done` + `beginBeat / blanchAt / stirAt / boilAt / settleBeat`；时间一律用**游戏内分钟**（`DAY_MINUTES=120` 口径），**不许用真实毫秒当判据** |
| `game/src/sim/state.ts` | 加 `beat?: BeatResult`（可选字段，默认 `undefined`＝没做过，语义「老档/没做」）；三拍耗时进 `stageMinutes`（P1040） |
| `game/src/sim/save.ts` | 只加读取清洗与落盘：脏值（非 0/1/2、缺字段）⇒ 丢字段回 `undefined`；**不升 `SAVE_VERSION`**，靠默认值兜底 |
| `game/src/sim/score.ts` | 只加「三拍结果 → 四维的输入位」一处挂钩（`beat` 缺省时**恒等**，`undefined` 时必须与改动前逐值相同） |
| `game/src/sim/standin.probe.ts` | 替身必须会用三拍（按档位选目标落点，别写「永远满分」） |
| `game/tools/mb35.test.ts`（新） | 单测 ≥10 条：三拍各自成功/失败档、边界值（5.0 与 6.0 算成功、4.99/6.01 算失败）、`beat` 缺省时四维不变、脏档位被清、耗时进 `stageMinutes` |
| `tools/gate/mb35_probe.py`（新） | 见 §四 |
| `docs/三拍做粉MB35′-2026-12-13.md`（新） | 批文档：标准原文怎么写的 / 我们怎么实现的 / 判据 / 探针清单 / 新缺口 / 复现命令 / **逐格归因表** |

**不许碰**：`game/src/ui/**`（一个文件都不许）、`render/**`、`data/` 下除 `beat.ts` 的文件、`main.ts`（挂界面等 MB35b）、`.junshi/**`、`docs/ACCEPTANCE.md`。

> 界面按钮本批**不做**：探针通过 dev server 注入 `window.__laoyou.state` 调 sim 接口来验证，动作按钮留 MB35b。这样两窗零文件重叠。

## 三、依赖与 rebase

MB34′（评分表化）会在你之后合入 main，把 `score.ts` 的常量搬进 `data/score-table.ts`。
你在 fork52 先写**不依赖表**的部分：hooks 找 `scoreOf` 的四维出口等价位置，`beat` 缺省时恒等。
主窗合并 MB34′ 后通知你 `rebase`，你再把挂钩改成读表。**不要自己去动 `score-table.ts`。**

## 四、探针 `mb35_probe.py`

**必须跑在 dev server 上**（要 `import('/src/sim/beat.ts')` 之类）：`npx vite --port 4249 --strictPort`，URL `http://localhost:4249/`，文件头写 `needs_dev_server = True` 守卫（照抄 `mb28b_probe.py` 的写法）。

| key | 断言 |
| --- | --- |
| `a_machine_exists` | dev 下能 import 到 `sim/beat.ts`，导出五个函数 |
| `b_three_beats_ok` | 三拍都在窗口内 ⇒ `BeatResult` 三个 2、四维分比全失败档高 |
| `c_blanch_fail` | 煸 <60% ⇒ blanch=0 且味分低于及格档（**差值写进断言**） |
| `d_stir_window` | 落点 4.99 / 5.0 / 6.0 / 6.01 四值分别 0/1/1/0（边界判据） |
| `e_boil_temp` | 79 / 80 / 100 / 101 四值分别 0/1/1/0 |
| `f_default_identity` | `state.beat === undefined` 时四维读数与改动前逐值相同（把旧读数写死） |
| `g_stage_minutes` | 做一次三拍后 `stageMinutes` 增加 = 常量值（不许加 0） |
| `h_standin_uses_it` | 替身跑 30 天后 `state.beat` 出现过三个 2 且出现过失败档（证明它会用、也会犯错） |
| `i_dirty_clean` | 存档里塞 `beat:{blanch:9,stir:"x"}` ⇒ 读回后字段被丢，不崩 |
| `j_flip_identity`（判别力） | 把 `beat` 缺省分支临时改成「恒等失效」（如默认按全 2 算）⇒ `f_default_identity` 必红，结果里打 `flipped=true` |

## 五、四种子：必须变，且逐格解释

基线（唯一）：`121817 / 157120 / 152490 / 119529`，期末现金 `627154 / 532921 / 502530 / 514468`。

回执里给一张**逐格归因表**：哪一格变了、变多少、为什么（例：「种子2 月均营收 +1.8%：替身现在煸到位时味档 +1，满意度上升 → 客流上限没变但流失率降 0.6pt」）。
**若四种子逐位不变 ⇒ 直接判失败**（说明三拍没进模拟），不要解释成「设计得当所以没影响」。

## 六、门（你自己跑）

```powershell
cd D:\项目\REA\REA\重构\老友粉店\game
npx tsc --noEmit
npx vitest run --no-file-parallelism src/tools/mb35.test.ts
npx vitest run --no-file-parallelism
npm run -s probe:standin     # 约 6 分钟，独跑，别与长跑门同时
```

## 七、硬边界

- 不 commit / push / build / deploy；不跑 eye/ai/playthrough/framediff；不改账本与 ACCEPTANCE。
- 不新建会话、不自建工作树；临时脚本 `game/.tmp_*` 交付前删。
- 不许为了「让四种子变好看」改 `data/` 里已有数字；只许加 `beat.ts`。

## 八、回执五段（缺一段打回）

1. 这批做了什么（文件清单 + 一句话）
2. 一句话是什么（给老板，不用术语）
3. 数字怎么动的（四种子四行 before/after + **逐格归因表** + 用例数）
4. 探针多少（键数/绿数 + `j_flip_identity` 的 flipped 读数）
5. 还剩什么 + 下一步建议 + **一条「我自己不放心哪条读数」**（真写，不许写「无」）
