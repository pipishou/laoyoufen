# 任务书 · W3 副窗3 · MB32′（P1037 + P1038 存档升级迁移）

> 状态：**锁定 · DO NOT START**（等 MB31′ 与 MB33′ 合并进 `main` 之后由主窗解锁）
> 你是唯一执行窗。整篇读完再动手；JHC 字段在本文末节。

## 一句话

让老存档**能读回来**（版本闸从手写白名单改成「地板 5 / 未来档拒」＋迁移链骨架），并且**读不回来的时候有话说、有备份**（现在无声开新局，玩家三年存档凭空消失）。

## 树与分支

- 树：`.agents/worktrees/fork53`
- 分支：`batch/mb32-savemigrate`（从解锁时的 `main` 切，起点写在主窗派活消息里）
- dev 端口：**4251**
- 旧树（`batch/mb30-evidence`）已回收，勿引用

## 领两条缺口

- **P1037** 没有升级迁移：`game/src/sim/save.ts:110-149` 是 60 行手写白名单（37,36,…,5，顺序混乱），`deserialize` 读完 `save.ts:784` 直接把版本号改写成 37。
- **P1038** 读档失败无声开新局：`game/src/main.ts:121-129` `loadOrCreate()` 判废 → `createInitialState`，不提示不备份。

**方案与判据唯一源**：`.junshi/solution-MB32-存档升级迁移.md`（M1–M6）。按它做，不要另起设计。

## 必须做的事（缺一件算没做完）

1. `save.ts`：删白名单，改 `MIN_READABLE_VERSION = 5` + 上界 `SAVE_VERSION`；加迁移链骨架 `migrations`（本批只放一条 identity，用来证明链在跑、版本号逐级涨）。
2. `main.ts`：`loadOrCreate()` 判废分支 —— 有 `raw` 时先 `localStorage.setItem('laoyou.save.dead.' + Date.now(), raw)`，再开新局并让 HUD 存档位说一句；无 `raw` 时**不出任何提示**。
3. 单测（新建/扩充 `save.test.ts`、`save-tamper.test.ts`）：v5 读得回 / v4 判废 / v38 判废 / v37 原样 / 迁移链计数 = 1 / 判废备份逐字节相同。
4. 新建 `tools/gate/mb32_probe.py`（Playwright，走真界面）：写坏串 → reload → 断言备份键存在且内容相同 + HUD 有那句话；清空 localStorage → reload → 断言**没有**提示。全 true 才算过。
5. 文档：`docs/存档升级迁移MB32′-<日期>.md`（开罗怎么做的 / 本作怎么做 / 判据 / 探针清单 / 新缺口 / 复现命令）。

## 边界（越界即打回）

- 只写 `fork53` 这棵树；不碰 `fork51/52/54/55` 与 `main`；不改 `.junshi/ledger.md`、`docs/ACCEPTANCE.md`、`docs/71`（单写口归主窗）。
- **不升 `SAVE_VERSION`**（仍 37）—— 本批不引入形状变化；也不写真正的 v→v 转换（今天没有跨版本形状变化，写空转换是死代码）。
- 不动 `sim/` 的经济数值、不动存档主键名（`save.ts:817` 已冻结 v4）、不动打烊单/HUD 版式（除 `data-save` 那一行文案）。
- 不 commit、不 push、不 build、不 eye/ai/playthrough/framediff/deploy、不跑替身；不 `session_create`、不给自己派活。
- 三绿只跑到：`npx tsc --noEmit` 0 错 + `npx vitest run --no-file-parallelism` 全过（用例只增不减）+ 探针全 true。build 与全门归主窗。

## 开工自检（先回报三行）

```powershell
pwd; git worktree list; git status -sb; git log --oneline -3
```

树脏或 `pwd` 指不到就停下回报。

## 收工回执（五段，缺一段算没做完）

1. 这批做了什么
2. 一句话是什么（不带术语）
3. 数字怎么动（四种子四个数必须**逐位不变**：121817 / 157120 / 152490 / 119529）
4. 探针多少（`mb32_probe` N/N 贴末行）
5. 还剩什么 + 下一步建议，并且**必须写一条「我自己不放心哪条读数」**——主窗会专门反证那一条

## JHC

- `id`: MB32′ · `from`: W0 主窗 · `to`: W3 副窗3
- `goal`: 老档读得回来；读不回来有备份有话说
- `user`: 玩家（小规模外测前）
- `acceptance`: 方案 §三 M1–M6
- `scope`: `sim/save.ts` 入档闸与迁移链、`main.ts` 启动分支、存档相关单测、`tools/gate/mb32_probe.py`
- `not_doing`: 升版、真 v→v 转换、云备份/多设备、键名变更、HUD 版式
- `gate`: tsc 0 · vitest 全过 · 探针全 true（build/全门归主窗）
- `next`: 主窗验收后合并、跑全门、部署
