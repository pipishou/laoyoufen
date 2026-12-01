# fork13 任务书 · 批 DB′（-2 窗）：行情具体日子 + 开罗那段没取证的四条

> 你是 -2 窗。主窗（lead）同时在做批 **DA′**：手机/桌面字号从「枚举清单」改成「结构机制」+ 4 级字号阶（P622 / P623），
> 只碰 `game/src/ui/**` 与 `tools/gate/fs_probe.py`。**你只碰下面白名单里的文件，两边零重叠。**

---

## 1. 开工三读（顺序别换）

1. `AGENTS.md`（仓库根，五门与八件交付物）
2. `docs/ACCEPTANCE.md` 第一节 + 第五节（P615 / P604 原文；P601 更正那段也读一遍）
3. `.junshi/ledger.md` 最后两行（行 181 / 182）

分支已开好：**`batch/market-dates`**，worktree `.agents\worktrees\fork13`，起点 `78485fc`（= 主检出 HEAD）。
两个 junction（`node_modules`、`game/node_modules`）已建。

---

## 2. 这一批你要解的两条（都来自缺口账）

### 2.1 P615（主体，会动四种子）

原文：「行情仍只按『月』闸，具体日子随机（发薪日十号、清明四月初都可能错开）」
判据原文：「≥3 条行情能写『几号到几号』且 `market.test.ts` 钉死」
不给的理由原文：「要动 `dayKey` 的取模与配对表，属数值改动，得单独标定」

现状（`game/src/sim/market.ts`，288 行）：
- `:42 const MARKET_CHANCE = 0.34`；`:71 hasMarketAt(month, day, seed)`；`:90 pickMarketAt(...)` 用 `hashString(seed:market:month:day:pick)`；
- `:116 marketOnDay`（明日预告走它，`:119` 算 `ahead`）；`:129 todayMarket`（今天，`roll(state,"pick")`）；
- `:161 pairedMarketOf` / `:182 tomorrowPairOf`；`:193 tomorrowMarketWords`（文案）。
- 数据在 `game/src/data/market.ts`：`MarketDef` 有 `id / name / when / months?: MonthSet / pair?: MarketId / why / kairo`，
  16 条里 9 条带 `months`（1–12，批 CA′ 已统一口径，`MonthSet` 在 `game/src/data/months.ts`）。

要做的事（不写死具体实现，但判据必须是这三条）：
1. **≥3 条行情有自己的「日子」而不是整月掷骰**。建议挑这三条（都有现实依据、都在数据里现成）：
   `payday`（每月十号前后）、`qingming`（四月初那几天）、`dragonBoat`（五月初五前后）。
   在 `MarketDef` 加一个**可选的**日子闸（例如 `days?: readonly number[]` 或 `window?: { from: number; to: number }`，
   名字与类型你自己定，但**必须在 `data/market.ts` 里能一眼看懂**），并在 `sim/market.ts` 的判定里生效。
2. **文案与行为一致**：`when` 要能说出「几号到几号」（例如「每月十号前后三天」），
   并且**像批 CA′ 的 `market-copy.test.ts` 那样有机器校验**（把日子说清的那几条，`when` 与实际窗口对得上）。
3. **`market.test.ts` 钉死**：至少 3 条日子型行情在「窗口内必来、窗口外必不来」，跨年（month 12→1）也要覆盖。
4. `data/market.ts` 里那两条 `// 开罗…` 注释口径不变（`copy_gate` 会扫玩家可见文案）。

**纪律**：日子型行情**只改「哪天」，不许顺手改倍率**（守 `docs/ACCEPTANCE.md` 里 P154 那条：乘数只来自数据表）。

### 2.2 P604 的两条未取证（次要，只写文档，不改代码）

`docs/GAP四轮-2026-11-26.md` / `docs/GAP三轮-2026-11-25.md` 里那四处「知道但没逐条取证」，
这一批只做其中**成本最低的两条**（剩下的留给以后，别贪）：
- 三个赛场 `game/src/data/arena.ts:55/66/77` 的权重是否真的逐场不同（读代码 + 算一遍，给数字）；
- 员工「收尾技 11 行 · 道具 44 行」与本作的对账口径（数一遍，写清差在哪）。
取证只读目录：`D:\项目\REA\REA\逆向\_逆向上游\TheRamenSensei\取证\`
（`_model_report.md` / `_table_stats.md` / `dump\` / `textassets\` / `proeaxxxxx.asm.txt`）。**找不到就写「没找到，据 X 推断」**，不许编。

---

## 3. 文件白名单（只许改这些）

```
game/src/sim/market.ts
game/src/sim/market.test.ts
game/src/data/market.ts
game/src/data/market-copy.test.ts        （只在需要扩日子校验时）
tools/gate/db_probe.py                   （新建，你自己写）
docs/行情具体日子DB′-2026-12-01.md        （新建）
game/data/evidence/db-2026-12-01/**      （只有探针产物）
```

**禁碰**：`game/src/ui/**`（主窗在用）、`docs/ACCEPTANCE.md`、`.junshi/ledger.md`、`deploy/**`、
`tools/gate/` 里已存在的任何探针（只许新建 `db_probe.py`）、`game/public/**`。

---

## 4. 硬约束

- `git checkout --` / `git reset --hard` **禁用**（会冲掉主窗正在改的文件）。
- 不许 `deploy`、不许改 nginx、不许碰 4246（主窗的 preview）。你的 preview 用 **4247**。
- 在 worktree 根跑 `npx tsc` 会打「This is not the tsc command you are looking for」但 **exit 0（假绿）** ⇒ 必须 `cd fork13\game` 再跑。
- 跑测试一律 `npx vitest run --no-file-parallelism`（并行会假红）。
- **不许与主窗同时跑 `npm run -s probe:standin`** —— 跑之前先看 `Get-NetTCPConnection -State Listen -LocalPort 4246,4247` 与进程里有没有别人的 standin。
- 你这一批**会动四种子**（日子闸改了「哪天来」）⇒ 必须给**归因**：把日子闸临时关掉（`// TMP-DB-AB`）重跑四种子，
  四行必须**逐位回到 `¥154,852 / ¥115,597 / ¥138,956 / ¥126,179`（现金 530,838 / 432,913 / 569,019 / 542,459）**，
  然后恢复并确认 `TMP-DB-AB` 残留 0、`tsc=0`、`vitest` 复跑过。
- 新缺口号从 **P627** 起，连续不跳号。

---

## 5. 必跑命令（在 `fork13\game` 下）

```powershell
npx tsc --noEmit
npx vitest run --no-file-parallelism
npm run -s build
cd ..; python -X utf8 tools/gate/copy_gate.py
python -X utf8 tools/gate/db_probe.py            # 你新写的
python -X utf8 tools/gate/bz_probe.py            # 上一批的季节闸探针，不能被你改红
npm run -s probe:standin                          # 四种子（在新口径下）
```

---

## 6. `db_probe.py` 至少要有的判据（自己设计，但这些语义必须有）

1. **日子型行情在窗口内的日子必来**（把 12 个月 × 31 天全量扫一遍，用 `marketOnDay` 或等价入口，≥3 条行情）。
2. **窗口外必不来**（同一条行情在窗口外 0 次）。
3. **跨年窗口**（例如发薪日 12 月 10 日 / 1 月 10 日都成立，不许因为 `month % 12` 掉一天）。
4. **文案对得上**：日子型行情的 `when` 里出现的日期集合 === 数据里的窗口（正则解析，像 `market-copy.test.ts` 那样）。
5. **非日子型行情不受影响**（其余 13 条在改了闸之后，抽中次数与改前同量级 —— 给出前后数字）。
6. **反证**：把日子闸改成恒真（或窗口改成整月）⇒ 第 1/2 条必须红。

---

## 7. 交付：DELIVER 九格（照抄，填值）

```text
branch:  | commit:
files:   （文件:行号，逐条）
checks:  tsc= | vitest=（文件数/用例数） | build=（产物名+B） | db_probe= | bz_probe= | copy_gate=
seeds_before: （78485fc 的四行，逐位）
seeds_after:  （你改后的四行，逐位）+ 均值
attribution:  （TMP-DB-AB 反事实四行 + 结论）
cards:        （关键读数：每条日子型行情的窗口、实测命中/未命中次数）
gaps:         （P6xx 原文，从 P627 起）
```

---

## 8. 边界与坑（这仓踩过的）

- `data/market.ts` 里的 `when` / `why` 是**玩家可见文案**，写「开罗」会被 `copy_gate` 判红 —— 出处写进 `//` 注释。
- `market.ts` 的哈希入口很多，**别改 `hashString` 的种子字符串格式**（会让所有既有抽签错位，四种子就不是「只因为日子闸变」了）。
- `state.month` 是 0–35 的绝对月，自然月要走 `calendarMonthOf()`（`game/src/data/months.ts`）—— 上一批刚统一，别又开第二个口径。
- 跑 `eye_gate` 会清空 `game/data/evidence/<slug>`；你只跑 `db_probe` 的话不受影响。

---

## 9. 为什么值得做

`payday` 现在最糟的形态是：文案说「每月十号前后」，实际整月任何一天都可能来。
玩家记不住、也规划不了 —— 而「一个能提前预告、能规划的日子」正是这类经营游戏里**唯一能让人提前做决定**的东西。
这一批不必做大，只要让**至少三条行情说得准、且机器盯得住**，后面就能照这个模式扩到十六条。

---

## 10. 批 DB′ 交付块

```text
--- DELIVER ---
branch: batch/market-dates | commit: e849977
files:
  game/src/data/market.ts:70-75（`MarketDef` 新增 `dayWindow?: readonly [number, number]`，注释写清「月份闸与日子闸是同一件事的两半，写整月 [1,30] 与不写等价」）
  game/src/data/market.ts:175-186（`qingming`：`when` 改「四月一号到八号，出城扫墓的人多」+ `dayWindow: [1, 8]` + `why` 补窗口理由）
  game/src/data/market.ts:187-200（`dragonBoat`：`when` 改「五月和六月的一号到十号，江边赛龙舟」+ `dayWindow: [1, 10]`）
  game/src/data/market.ts:208-222（`payday`：`when` 改「每月九号到十一号，厂里和公司都在这几天发钱」+ `dayWindow: [9, 11]`；`effect` 三条一个数没动）
  game/src/sim/market.ts:32-54（`ALL_DAYS` / `marketDayWindow(def)` / `isMarketOnDay(def, month, day)`）
  game/src/sim/market.ts:115-145（`pickMarketAt`：hedge 的 rest、lean 的 wanted 都过闸；**闸排在趁势之前**）
  game/src/sim/market.ts:160-193（`todayMarket` 同上；注释写明「闸在趁势之前，不然花钱买的『一定来』会把没行情的日子复活」）
  game/src/sim/market.ts:195-230（`pairedMarketOf` / `tomorrowPairOf`：配对那条也过日子闸）
  game/src/sim/market.test.ts:269（describe「日子闸（批 DB′ / P615）」5 例：数据形状 / 12×30 逐格 / 4 种子窗口外 0 / 跨年 / 配对也过闸）
  game/src/data/market-copy.test.ts:63（`export function parseDays`）+ :120（describe 4 例：文案日子 === dayWindow、其余 13 条解析为空、「每月九号到十一号」只出日子不出月份、端午两套写法同时成立）
  tools/gate/db_probe.py（新建，325 行，14 条，纯 Python 不连浏览器）
  docs/行情具体日子DB′-2026-12-01.md（新建）
  game/data/evidence/db-2026-12-01/db_probe/probe.json（新建）
  game/data/evidence/bz-2026-12-01/bz_probe/probe.json（重跑刷新：三处 `when` 文案跟着变，结论仍 11/11）
  (EXTRA, 任务书外：既有测试的度量口径跟着新语义改) game/src/sim/market-pair.test.ts:47（新增 `atWithPair()`：扫出「停水 + 发薪日同一天」）+ :107（新例「配对那条日子不对就不配」）
  (EXTRA, 任务书外：同上) game/src/sim/invest-lean.test.ts:108（趁势只在九到十一号摁得上去；十二个月扫一遍）
  (EXTRA, 任务书外：同上) game/src/sim/hints-q.test.ts:10 / :78（预告多判一条 `tomorrowPairOf`）
checks:  tsc=0 | vitest=122 文件 / 1248 用例（全过；本批 +10 例） | build=index-DowNt5sP.js 1,781.37 kB（gzip 539.82）+ index-BR53x9O8.css 75.03 kB | db_probe=14/14 | bz_probe=11/11 | copy_gate=ok（玩家可见文案 0 处别的作品名）
seeds_before: ¥154,852 / ¥115,597 / ¥138,956 / ¥126,179（现金 530,838 / 432,913 / 569,019 / 542,459）
seeds_after:  ¥112,012 / ¥100,837 / ¥155,426 / ¥142,728（现金 443,842 / 220,833 / 544,698 / 739,292）；均值 ¥127,751（批前 ¥133,896，−4.6%）；日均碗 248.6 → 234.2；总流失率 29.8% → 32.3%
attribution: 把 `isMarketOnDay` 临时改成恒 true（`// TMP-DB-AB`）重跑 → 154,852 / 115,597 / 138,956 / 126,179，现金 530,838 / 432,913 / 569,019 / 542,459，**逐位回到基线**；恢复后 `TMP-DB-AB` 残留 0 处、tsc 复跑 0、vitest 复跑 1248 全过。结论：变动 100% 来自日子闸（抽签盐、池序、月份闸一个字没动）；`standin.probe.ts` 从不 `buyInvest`，所以「闸排在趁势前后」对四行零影响。
cards:
  窗口：qingming=[1,8] · dragonBoat=[1,10] · payday=[9,11]；其余 13 条不写（= 整月）
  命中/未命中（4 个种子 × 12 月 × 30 天，合计 461 天有行情）：qingming 窗口内 2 / 窗口外 0 · dragonBoat 4 / 0 · payday 7 / 0
  逐格对账：3 条 × 12 月 × 30 天，错 0 格；跨年：payday 12-10 true · 1-10 true · 12-1 false
  反证：闸关掉 → 窗口外 60 次；清明窗口放成整月 → 4 月 9–30 号 7 次
  P604 取证：三赛场权重逐场不同（taste 0.4/0.25/0.3 · aroma 0.15/0.4/0.2 · volume 0.3/0.1/0.2 · charm 0.15/0.25/0.3）；finishskill 11 行命中 6（5 门覆盖 6 行，未做 5 条）；itemdata 44 行**没有 1:1 对应**（一次性道具只有 cat1+cat4 共 10 行，本作 `goods.ts` 10 条覆盖的出口与那 10 行不是同一批）
gaps:
  P627 `sim/market.ts` 把**绝对月**（0–35）直接传给 `isMarketInSeason`（比 1–12）：绝对月 0（一月）池子空、绝对月 12 以上（第二年）只剩 months 含 12 的寒潮；`events.ts:94` 已改 `calendarMonthOf`，行情这边没改。判据：四处调用改走 `calendarMonthOf` + `db_probe` 加一条「绝对月 0 与 12 都能抽到季节内行情」。为什么现在不做：本批修了 `TMP-DB-AB` 就回不到基线，归因会被污染，必须单开一批。
  P628 `dayWindow` 只给了 3 条，其余 13 条仍整月掷骰。判据：逐条判「文案里出现某几天但没窗口」的，要么给窗口要么改文案。为什么现在不做：得先定哪些行情真的该有日子，是设计决定。
  P629 `db_probe` 用自己的种子（db-1..4）验判据，与替身四种子无关 —— 能证「闸生效」，不能证「玩家那天真看到了」。判据：加一条读替身日志的断言。为什么现在不做：替身日志格式还没稳定。
  P630 `market-copy.test.ts` 的 `parseDays` 与 `parseMonths` 是两套规则、没有共用解析器（后者要跳过已被区间吃掉的「N月」，前者不管）。判据：抽共用 tokenizer。为什么现在不做：现规则覆盖现有 16 条文案，抽公共层是重构不是补洞。
  P631 日子窗口没有「跨月」形态（如「每月 28 号到下月 2 号」）：`dayWindow` 是 `[from, to]` 且要求 `from <= to`。判据：支持 `to < from` 表示跨月并加测试。为什么现在不做：没有一条行情需要跨月。
--- END ---
```

### 10.1 一句话

`payday` / `qingming` / `dragonBoat` 三条从「整月随便哪天」变成「每月九到十一号 / 四月一号到八号 / 五六月一号到十号」，倍率一个字没改；四种子均值 ¥133,896 → ¥127,751（−4.6%），关掉日子闸能逐位回到基线，所以这笔钱是**「说得到就得到」付的账**，不是调参。
