# ②b 技术方案 · MB32′ 存档升级迁移（P1037）

> 阶段：②b 技术方案（不动代码）。产出判据给 ③开发，产物落 `docs/`，代码批派给副窗。
> 上游缺口：`docs/71. 档案：未解缺口与归属.md` §三 上线硬阻断前一条（存档能存能读），本方案把它拆成「老档读得回来」+「读不回来要有话说」。
> 一句话：**现在没有任何「升级迁移」这一步 —— 要么读进来当场改形状，要么判废重开；判废重开的时候，玩家一个字都看不到。**

---

## 一、代码事实（只写读到的，不写推测）

| 位置 | 事实 |
| --- | --- |
| `game/src/sim/state.ts:35` | `export const SAVE_VERSION = 37;` 单一常量 |
| `game/src/sim/save.ts:110-149` | 判废第一关是**手写白名单**：`v.saveVersion !== 37 && !== 36 && … && !== 5` → `return false`；60 行枚举，且顺序混乱（23 在 22 前、18/19 在 21 前、20 在 21 后），新增一版就要再补一行 |
| `game/src/sim/save.ts:301` | `deserialize(raw)` 先过 `isGameState` 形状校验，再在函数体里逐字段「补默认值」 |
| `game/src/sim/save.ts:706` | `const wasOlderSave = parsed.saveVersion !== SAVE_VERSION;` —— 旧档**没有专门的迁移函数**，全靠下游各处 `?? 默认值` 与条件分支 |
| `game/src/sim/save.ts:784` | 读成功后 `parsed.saveVersion = SAVE_VERSION;` —— 老档一读就**被改写成当前版本号**，原始版本信息当场丢失 |
| `game/src/main.ts:121-129` | `loadOrCreate()`：`if (loaded) return loaded;` 否则 `return createInitialState(...)` —— **读档失败＝无声新建一局**，不提示、不备份原串 |
| `game/src/sim/save.ts:817` | 注释自述「存档键名停在 v4：改键名等于让所有老档变成孤儿」—— 键名已经冻结，能动的只有「读进来怎么归一」 |

**结论**：这不是「没写迁移」，是**迁移被散落在 60 处 `?? 默认值` 里，而入口的版本闸是一张手写清单**。后果两条：
1. 白名单漏一版（比如将来 37→38 时忘了补 38）→ 所有 v37 档一夜判废；
2. 判废之后 `loadOrCreate()` 静默开新局 → 玩家三年存档无声消失，且**没有备份串可以捞回来**。

第二条才是这条缺口为什么进「上线硬阻断」的原因：小规模外测的玩家会真丢档，而且找不回来。

---

## 二、三个方案

### A（推荐）· 版本闸改成「地板 + 迁移链」，判废必须留话

1. **闸**：把 60 行白名单换成 `const MIN_READABLE_VERSION = 5;` + `v.saveVersion < MIN_READABLE_VERSION || v.saveVersion > SAVE_VERSION` → 判废。语义从「枚举哪些能读」变成「低于地板或高于当前（未来档）才拒」。
2. **迁移链**：`migrations: Array<{ from: number; to: number; apply(s: GameState): void }>`，从 `parsed.saveVersion` 逐级升到 `SAVE_VERSION`；**今天这一步是空的**（没有跨版本形状变化），先建骨架 + 一条 identity 迁移，证「链在跑、版本号逐级涨」，之后再加真迁移就有位置放。
3. **判废留话**：`loadOrCreate()` 分支改成
   - 读成功 → 正常；
   - 读失败但 `raw` 存在 → **先把原串存到 `laoyou.save.dead.<ts>`**，再返回新局，并把「上一份存档读不回来，已备份在本机」写进 HUD 存档位（`hud.ts:327` 已有 `data-save` 节点）；
   - 没有 `raw` → 真·新玩家，不提示。
4. **单测/探针**：白名单删掉后必须补「边界档」用例：`v5`（最老）能读、`v4` 判废、`v38`（未来）判废、`v37` 原样读；并加一条「读失败后 `dead` 键真的被写、内容与原文逐字节相同」。

**代价**：动 `save.ts` 的入档闸 + `main.ts` 的启动分支（两处，都小）。**风险**：闸写错会把能读的档判废 —— 用「边界档逐版夹具」钉住（见 §三 M3）。

### B · 只做「判废留话」，不动版本闸

只改 `loadOrCreate()`：判废时备份 + 提示。改动最小（一个文件），但**白名单还在**，将来加版本仍会漏；且老档读不回来的问题一点没解。

### C · 什么都不做，等上线前再说

维持现状。代价：外测一旦遇到一次字段变更，玩家存档静默归零，且事后无串可捞。

---

## 三、判据（做完怎么算过关）

| # | 判据 | 怎么查 |
| --- | --- | --- |
| M1 | 白名单删除，闸只剩「地板 5 / 未来档拒」两个判断 | `grep -c "saveVersion !==" game/src/sim/save.ts` → 0（或仅剩 1 处地板比较） |
| M2 | 迁移链骨架在位且真跑：读入 v36 档后 `saveVersion` 逐级涨到 37，identity 迁移被调用一次 | 单测断 `migrationsApplied` 计数 = 1 |
| M3 | 边界档全绿：`v5` 读得回、`v4` 判废、`v38` 判废、`v37` 原样（四项逐条单测） | `npx vitest run src/sim/save*.test.ts` |
| M4 | 判废留话：坏串读失败后 `localStorage` 多出 `laoyou.save.dead.<ts>`，内容与坏串**逐字节相同**；HUD `data-save` 位出现「读不回来，已备份」 | 探针点真界面（`mb32_probe.py`，Playwright 写坏串→reload→断文案与备份键） |
| M5 | **四种子逐位不变**：121 817 / 157 120 / 152 490 / 119 529；期末现金 627 154 / 532 921 / 502 530 / 514 468 | `npm run -s probe:standin` |
| M6 | 新局不受影响：真·新玩家（无 `raw`）不出现任何提示，`data-save` 仍是「已保存」 | 探针清空 localStorage 后断 |

---

## 四、not_doing（本批明确不做，逐条给理由）

- **不动 `SAVE_VERSION`（仍 37）**：M2 的骨架是 identity 迁移，不引入形状变化；升版留到真有字段变更时一次做，避免「为了升版而升版」。
- **不写真正的 v→v 转换**（如 34→35 渠道退还）：今天没有跨版本形状变化，写空转换就是死代码。等 MB33′ 加 `lastSettledMonth` 时若需要默认值 → 走「缺键补默认」，仍不需要真迁移。
- **不做云端备份 / 多设备同步**：那是 P1035，小规模外测阶段单机，明确不做。
- **不动存档键名**（`save.ts:817` 已冻结 v4），不动 `localStorage` 主键名。

---

## 五、新缺口（本方案顺手记下，不在本批做）

| 号 | 缺什么 | 判据 | 为什么现在不做 |
| --- | --- | --- | --- |
| **P1037** | 没有任何「升级迁移」入口，版本闸是手写白名单 | M1–M4 全绿 | 本方案批（MB32′）就是它 |
| **P1038** | 判废后没有「原串另存」之外的人工恢复路径（没有界面能贴回一份档） | 玩家能贴回一份 JSON 恢复 | 要等 P1034 导出/导入落地之后才有入口，顺序上在 MB31′ 之后 |

---

## 六、探针与复现

```powershell
cd D:\项目\REA\REA\重构\老友粉店\game
# 边界档（M3）
npx vitest run src/sim/save.test.ts src/sim/save-tamper.test.ts --no-file-parallelism
# 四种子（M5，先跑，别与长跑同跑）
npm run -s probe:standin
# 真界面（M4/M6）
npx vite preview --port 424x --strictPort
python -X utf8 ..\tools\gate\mb32_probe.py --url http://localhost:424x/
```

## 七、门（本批必须过的）

- 五门：`tsc` 0 · 全量 `vitest --no-file-parallelism`（用例只增不减）· `build` 连跑两次同名同长 · `copy_gate` · `eye_gate shot --slug mb32-<日期>`（跑完补跑 `mb32_probe.py` 补图）· `ai_gate`（之后必须 rebuild）
- 另四道：`framediff`（**若 HUD `data-save` 文案与版式动了 → 画面变了，先看红在哪再 `--save-baseline` 并写进提交信息**）· `playthrough_gate --minutes 5`（先替身、后长跑）· `debug_exit_gate` · `audit_counts` / `audit_pixel` · `gen:server`
- 四种子逐位不变（M5）—— 本批动的是读档路径，不该碰经济；变了就是改错了地方。

## 八、派工提示（给主窗）

- 树：`.agents/worktrees/fork53`（MB31′ 合并后从 `main` 切 `batch/mb32-savemigrate`），dev 端口 4251。
- 与 MB33′（fork52，P1033 月结）**互不冲突**：MB33′ 只加带默认值字段（不动闸、不升版），MB32′ 动闸与启动分支；若两批同时改 `save.ts`，**先合并 MB32′ 再让 MB33′ rebase**，避免闸的边界用例与新字段互相打架。
