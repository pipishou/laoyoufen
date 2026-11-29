# fork4 · 批 BN′ 任务书（-2 窗）

> 你这一批是**主窗第二轮并行**的第二条线。主窗同时在做 **BM′（手机专用 HUD，解 P555）**，只碰 `hud.ts` / `hud.css` / `hud.responsive.css` / `viewport.ts` / `tools/gate/bm_probe.py`。**你一个文件都别碰那些。**

---

## 0. 开工三读（不做就动手 = 违规）

1. `D:\项目\REA\REA\重构\老友粉店\AGENTS.md`
2. `D:\项目\REA\REA\重构\老友粉店\docs\ACCEPTANCE.md` —— 第五节之三十四（P559 / P560 / P561 原文）+ 第三节当期数字
3. `D:\项目\REA\REA\重构\老友粉店\.junshi\ledger.md` **行 173**（末行）

然后**必须** `skill` 加载 `laoyoufen-batch`；这一批动面板与文案，**还要加载 `game-ui-ux`**。

**你不在主检出里干活**：

```
工作目录：D:\项目\REA\REA\重构\老友粉店\.agents\worktrees\fork4
分支：    batch/bn-signature-copy
起点：    d61d248（批 BL′+BI′ 之后）
```

`node_modules` 两条 junction 已建好并验证过（`npx tsc --noEmit` = 0、`npx vitest run src/sim/signature.test.ts` = 11 passed）。

---

## 1. 这一批要解什么

上一批（BI′）把招牌做成了真的会多卖的系统，但留下三条**「机制对、说法不诚实」**的缺口。这一批**只修说法 + 补一条测试**，**不改任何数值通道**。

### P559（编号 125）—— 「每天多卖约 N 碗」是三块合计的摊分，但面板没说

原文：*「招牌承诺的「每天多卖约 N 碗」是三块合计的摊分（6/7/8），不是单块独立可加的：面板与钩子都没说这件事，玩家挂第二块时会以为「再 +7」。」*

**事实**（`game/src/sim/signature.ts:129-141`）：真正起作用的是 `signatureTakeawayEvery`，一块 8 / 两块 6 / 三块 4（每 N 位客人里有 1 位端走、不占座）。四种子实测：三块全挂，日均碗数 235.7 → 256.1，**合计只多 20.4 碗**，摊到三档是 6 / 7 / 8。所以 6/7/8 是**摊分**，不是边际。

**要做的事**（判据写在下面第 3 节）：
- 面板那一段的**段头**（`data-sigsum` 那一格）说清口径：一块都没挂时写「三块合计约 21 碗」这种话；挂了一块之后写「已挂 N 块 · 合计多卖约 M 碗」。
- 每行**不再只报一个数就算完**，要么改成「这一块摊到 X 碗（三块合计 21 碗）」，要么在段头把「合计」二字说死、行里保留单块数。
- **不要**改成边际算法（那是重跑四种子做标定，不在这一批）。**只改说法**。

### P560（编号 126）—— 招牌只在主店所在区生效，界面没有一句「开分店不算」

原文：*「机制上是 `signatureTakeawayEvery` 读的是主店 `venue.seats`，分店走 `runBranchDay` 那套。」*

`game/src/sim/signature.ts:9-11` 的文件头注释已经写明这件事，但**玩家看不到**。分店是第 8–11 段才解锁的（`data/branches.ts` 的 `minGrade` 8/9/10/11），而线上现在 0 人到达 —— 所以现在只需要**一句诚实的说明**，不需要改机制。

**要做的事**：配方页招牌那一段里加一句（写在段头 hint 里最省地方），说清「只算本店这一间，分店另算」。**不要**新增 CSS 类，用现成的 `.sechint` / `.lmeta`。

### P561（编号 127）—— 没有「老档 + 已挂招牌」的读档往返测试

原文：*「`save.ts` 已把 `signature` 兜底成 `[]`，但没有一条测「存三块 → 读回 → 仍是三块、`signatureTakeawayEvery` 仍是 4」。」*

**要做的事**：`game/src/sim/save.test.ts` 补一条往返测试。要点：
- 摆一局、`state.signature = ["chaofen","yajiao","niunan"]`、`gradeLevel` 摆到 10（不然 `openSignature` 走不通，但这条测试**不必走 openSignature**，直接写字段 + `serialize()` → `deserialize()` 更干净）。
- 断言：读回后 `state.signature` 仍是那三个（顺序也一致）；`signatureTakeawayEvery(读回) === 4`；`signatureDailyBowls(读回) === 21`；`signatureDrawBonus(读回)` 等于三个 `drawBonus` 之和。
- 再补一条「**老档没有这个字段**」：`serialize()` 出来的 JSON 里手动 `delete obj.signature`，`deserialize()` 后 `signature` 是 `[]` 且 `signatureTakeawayEvery === 10`（不比没挂时更紧）。

---

## 2. 只改这些文件

**允许改**：

| 文件 | 改什么 |
| --- | --- |
| `game/src/sim/signature.ts` | `signatureWords()` / `signatureSummary()` 的说法；文件头注释补一句「6/7/8 是摊分不是边际」 |
| `game/src/data/signature.ts` | `extraBowls` 的字段注释再收紧一点（**数值 6/7/8 一个都不许动**） |
| `game/src/ui/panels.ts` | 招牌那一段的段头 hint（`data-sigsum` 附近）+ 一句「只算本店这一间」 |
| `game/src/sim/save.test.ts` | 新增两条往返测试（P561） |
| `game/src/sim/signature.test.ts` | 若改说法导致旧断言里钉着字符串，跟着改 |

**禁止改**：

- `game/src/ui/hud.ts` / `hud.css` / `hud.responsive.css` / `viewport.ts` / `viewport.test.ts`（**主窗正在改**）
- `tools/gate/` 整个目录（主窗在改三个门、还要新建 `bm_probe.py`）
- `game/src/sim/customer.ts`、`bottleneck.ts`、`telemetry.ts`、`state.ts`、`save.ts`（**这一批一行数值逻辑都不许动**）
- `docs/ACCEPTANCE.md`、`.junshi/ledger.md`、`deploy/`、`docs/`（文档与部署归主窗）

---

## 3. 判据（探针里哪一项从 false 变 true）

主窗**不新建你的探针**（`tools/gate/` 归主窗），所以你的判据靠三样东西自证：

1. **单测**（`save.test.ts` 两条 + `signature.test.ts`）—— 这是 P561 的正式判据。
2. **DOM 实测**（你自己用 Playwright 量，把值写进交付块的 `cards:`）：
   - 配方页段头 `[data-sigsum]` 的文本：一块没挂时 = ？（要能读出「合计」口径）
   - 挂一块后 = ？（要能读出「已挂 1 块 · 合计…」）
   - 「只算本店这一间」那句话真的出现在 DOM 里（给出选择器与文本）
   - 375 宽下这一段没有横向溢出（`document.documentElement.scrollWidth === innerWidth`）
3. **四种子必须逐位不变**（这一批只改说法与测试）—— 但你**不用跑**（见下面第 5 节禁令），写 `seeds: NOT_RUN` 由主窗钉。

---

## 4. 两条硬约束

1. **数值一个字都不许动**：`data/signature.ts` 的 `extraBowls`（6/7/8）、`drawBonus`（0.03/0.04/0.05）、`openCostYuan`（18,000/26,000/34,000）、`minGrade`（8/9/10），以及 `sim/signature.ts` 的 `TAKEAWAY_EVERY_BASE/STEP/FLOOR`（10/2/4）—— 全部保持原值。**改说法不改数**。
2. **文案不许出现别的作品名**（`copy_gate.py` 会抓）。也不要出现阿拉伯数字以外的奇怪写法（这仓库的中文数字与阿拉伯数字混排有既有风格，跟着周围代码走）。

---

## 5. 必跑命令

```powershell
cd D:\项目\REA\REA\重构\老友粉店\.agents\worktrees\fork4\game
npx tsc --noEmit
npx vitest run --no-file-parallelism      # 基线 115 文件 1168 用例；你会 +2 到 +4
npm run -s build
npx vite preview --port 4247 --strictPort # 4247 是你的，4246 归主窗
```

**禁止**：
- `npm run -s probe:standin`（282 秒纯 CPU，会抢死主窗的长跑门）
- `git push`
- 连服务器 / 动 `deploy/`
- 动 `game/dist`（build 会写它，跑完就停；**不要**把 fork4 的 dist 部署出去）
- 新建 `tools/gate/*_probe.py`

---

## 6. 交付块（照这个格式，一格都不许空）

追加到本文件末尾，并用 `session_reply` 回 `cs_K0xBRZbDid`：

```text
--- DELIVER ---
branch:  batch/bn-signature-copy
commit:  <完整 hash>
files:   <路径:行号区间> | ...    （任务书外的文件一律标 (EXTRA, 任务书外)）
checks:  tsc=<exit> | vitest=<Nf/Mt> <pass|fail> | probe=N/A（tools/gate 归主窗）
seeds:   NOT_RUN（禁 standin）→ 需主窗钉：四种子必须逐位不变
cards:   sigsum_empty=<文案原文> | sigsum_one=<文案原文> | sigsum_three=<文案原文> | mainshop_only=<选择器 + 文本> | no_overflow_375=<true/false>
gaps:    <本批发现但没做的问题，空格分隔>
--- END ---
```

**`seeds: NOT_RUN` 与 `checks: probe=N/A` 必须写出来**（上一批证明过：留空与「跑了全过」在阅读上无法区分 —— P553）。

---

## 7. 边界提醒

- **`panels.ts` 是每批必中的文件**，主窗这一批碰不到它，但下下批会。你改它的时候把改动范围压到最小（只碰招牌那一段与它的缓存键）。
- **面板缓存键**：你改的是**文本**不是字段，`sigKey`（`panels.ts:2351`）不用动；但如果段头文本变成依赖「挂了几块」以外的状态（比如「合计」要随 `extraBowls` 变），那它已经在键里了（`s.signature.join(",")`），确认一下就好。
- **`signatureSummary()` 被面板与打烊单共用**（`grep` 一下调用点）。改它的返回文本会影响两处，**两处都要看得过去**。
- 接不进去就退回更保守的做法（只改段头一句），**不要交一个死系统**：如果某个断言怎么都过不了，把它写进 `gaps` 说清为什么，比硬造一个假绿强。

---

## 8. 这一批为什么值得做

上一批的四种子涨了 6%，但**面板上的数字是摊分、玩家会读成边际**。分店那句「只算本店这一间」是同类问题：机制写在注释里，玩家看不见。这个项目已经因为「机制对了、数字编的」栽过一次（48 碗 → 实测 20.4 碗），这一批是把同一条纪律推到底 —— **凡是玩家会据此花钱的数字，界面必须说清它是什么口径**。

---

### 9. 批 BN′ 交付块

```text
--- DELIVER ---
branch:  batch/bn-signature-copy
commit:  d72d63b
files:   game/src/data/signature.ts:43-50,98-104 | game/src/sim/signature.ts:12,13-20,155-184 | game/src/ui/panels.ts:6,346-348 | game/src/sim/save.test.ts:3,48-77 | game/src/sim/signature.test.ts:16-17,61-63,104-108,143-156 | game/data/evidence/bn-copy/{01-bn-empty.png,02-bn-one.png,03-bn-three.png,04-bn-375.png,bn.json}
checks:  tsc=0 | vitest=115f/1171t pass（基线 115f/1168t ⇒ +3 例：save 两条 P561 + signature 一条说法口径）| probe=N/A（tools/gate 归主窗）| copy_gate=ok（0 处别的作品名，跑的是 fork4 自己那份脚本）
seeds:   NOT_RUN（禁 standin）→ 需主窗钉：四种子必须逐位不变
cards:   sigsum_empty=「一块都没挂 · 3 块可选 · 三块合计约 21 碗」 | sigsum_one=「已挂 1 块 · 合计多卖约 6 碗 · 三块挂满约 21 碗」 | sigsum_three=「已挂 3 块 · 合计多卖约 21 碗」 | mainshop_only=[data-sigscope] =「只算本店这一间，分店另算（分店的账在街面那边算）」 | row_meta=「镬气足、出锅快，专治「今天不想等」的人｜摊分约 6 碗（三块合计 21 碗） · 进店多 3% · 管一辈子｜评到第 8 段才能挂」（鸭脚 7 碗 / 牛腩 8 碗 同形） | no_overflow_375=true（scrollW 375 == innerW 375）
gaps:    ① 6/7/8 仍是「一次标定出来的摊分」（BI′ 那份 20.4 碗的实测），面板写「约」但没人再做第二次标定 —— 若以后改 TAKEAWAY_EVERY 的 step/floor，21 与 6/7/8 会一起失真 ② 打烊单那行仍走 `signatureWords`，现在会多出「（三块合计 21 碗）」这一截，日结单那一行比原来长 12 个字（我没截日结单的图，主窗合并后跑探针时看一眼会不会折行）③ 段头不再罗列已挂哪几块（名字在下面行里），如果有人习惯从抬头读名字会少一条信息 ④ 「只算本店这一间」是静态一行，分店真解锁时（第 8–11 段）没有随状态变化，也没测过分店界面 ⑤ 画面变了：招牌行的文案改过，主窗跑 `framediff_probe` 必须重存基准（它只截 `[data-signature]`）
--- END ---
```
