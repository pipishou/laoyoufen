# 任务书 · fork10 / 分支 `batch/market-season` / 批 **BZ′ = P601**

> 你是 -2 窗。主窗同时在做 **BY′ = P602（手机端手艺页签入口）**，它只动 `game/src/ui/**`。
> 你这批**一行 `game/src/ui/**` 都不许碰** —— 这是两窗零重叠的硬边界。

## 1. 开工三读（按顺序，别跳）

1. `docs/ACCEPTANCE.md` 第五节里 **P601 那条原文**（约第 668 行）：
   > **P601** 16 条行情没有月份闸（`when` 只是文案）。**判据**：≥5 条行情带 `months` 且 `market.test.ts` 钉死「清明只可能在 3–4 月抽到」。**为什么现在不做**：会动四种子（替身 36 个月都吃这些事件），要单独一批标定。
2. `.junshi/ledger.md` 最后三行。
3. `game/src/data/market.ts`（16 条 `MARKETS`，字段 `id / name / when / line / effect / pair? / why / kairo`）与 `game/src/sim/market.ts`（`MARKET_CHANCE = 0.34`、`hasMarketAt(month, day, seed)` 纯哈希、`pickMarketAt`、`marketOnDay` / `todayMarket` / `marketOf` / `pairedMarketOf` / `tomorrowMarketOf`）。

## 2. 这一批要做什么

**给行情加「季节闸」：`when` 从纯文案变成真约束。**

现状的荒谬处（自己复现一遍再动手）：`清明` 那条 `when` 写着「四月初那几天」，但 `hasMarketAt` 每月每天同一个哈希 ⇒ 玩家可能在**腊月**被「出城扫墓的人多」砸中。同理「九月一号开学」「五六月龙舟」「发薪日每月十号」全都不认月份。

要求：

1. `game/src/data/market.ts` 的 `MarketDef` 加 **`months?: readonly number[]`**（1–12，闭区间排列；不写 = 全年可来）。16 条**逐条判断**该给什么范围，并**在 `why` 里补一句为什么是这个范围**（有的抄开罗，有的按中国节令常识，要写清是哪一种）。
2. 抽出**纯函数**（放 `game/src/sim/market.ts`，不碰 UI）：
   - `export function isMarketInSeason(def: MarketDef, month: number): boolean`
   - `export function seasonMonthsOf(def: MarketDef): readonly number[]`（没写 `months` 时返回 1..12）
3. `hasMarketAt` / `pickMarketAt` / `todayMarket` / `tomorrowMarketOf` 四个入口**都要尊重季节**。注意 `pickMarketAt` 现在是从全表里挑 —— 若某天命中「有行情」但当年这个月没有任何在季的行情，必须**干净地返回 `null`**，不许硬塞一条不在季的。
4. **对冲配对（`pair`）不能跨季**：`pairedMarketOf` 挑的那条如果不在季，就不配对（比硬配一条在季的更好，理由写进注释）。
5. **单测**（`game/src/sim/market.test.ts`，若已存在就追加，不许删旧用例）：至少钉死
   - `清明`（`qingMing` 一类 id，以代码为准）在 month 4 命中、在 month 12 不命中；
   - `发薪日`（`payDay` 一类）12 个月全命中；
   - 「不定的」那几条（`when` 里写「说不准」的，如 `pigPrice` / `waterCut` / `roadWork`）全年可来；
   - 遍历 12 个月 × 31 天 × 4 个种子：**抽到不在季行情的次数 = 0**（这条是这一批的总判据）；
   - `seasonMonthsOf` 对没写 `months` 的返回 1..12。
6. **`tools/gate/bz_probe.py`（新建）**：不是浏览器探针，是**纯数据自证**。要求能证明「判据会红」：
   - 打印 16 条行情的 `months` 与季节判定；
   - 遍历 12×31×4 种子统计每条被抽中的月份分布，**断言每条都只落在自己的 months 里**；
   - 加一个「把 `isMarketInSeason` 换成恒真」的**模拟红**（用 `importlib.reload` 或直接复制逻辑跑一遍对照）证明第一条不是恒真 —— 写清你怎么做的；
   - 产物落 `game/data/evidence/bz-2026-12-01/bz_probe/probe.json`。

## 3. 四种子（这一批的核心账，必须做）

**这一批是「改了替身会不会用某个系统」的批次 ⇒ 四种子必须变，而且变化要能解释。**

改前基线（HEAD `b324645`，已跑过）：
```
[替身 1] ¥145,008 · 工资 ¥6,451 · 256.1 碗 · 28% · 热卖 411 · 加购 ¥125,688(2.4%,27862) · 换底 1 · ¥645,969
[替身 2] ¥130,192 · 8,036 · 227.6 · 30% · 409 · ¥110,041(2.3%,24321) · 2 · ¥654,696
[替身 3] ¥139,866 · 5,129 · 249.8 · 28% · 414 · ¥118,244(2.3%,24413) · 3 · ¥318,031
[替身 4] ¥144,704 · 5,512 · 267.3 · 29% · 415 · ¥123,996(2.3%,27609) · 4 · ¥406,168
均值 ¥139,942 · 250.2 碗 · 28.8% · ¥506,216
```
改完跑 `cd game; npm run -s probe:standin`（约 5–8 分钟，**不许和其它重活同时跑**），把四行贴进交付，**逐项对比 + 解释方向**：例如「在季行情变少 ⇒ 好行情次数下降 ⇒ 营收略降」这种要能被数据验证，不能只说「数字变了」。

日志编码两种都可能（UTF-16-LE 或 UTF-8 BOM）—— 读法：
`[Text.Encoding]::Unicode.GetString(...)` 和 `[Text.Encoding]::UTF8.GetString(...)` 都试一遍。

## 4. 硬约束（踩过的坑）

- **不许 `git checkout --` / `git reset --hard`**（会把别人正在编的东西冲掉）。
- preview 用 **4247**（4246 归主窗）、`npx vite preview --port 4247 --strictPort`，必须 `run_in_background: true` 起（`Start-Job` 活不过命令返回）。
- worktree 根跑 `npx tsc` 会打「This is not the tsc command」但 **exit 0（假绿）** ⇒ 必须 `cd fork10\game` 再跑。
- 改文件用 `write`/`edit` 工具（`Set-Content -Encoding utf8` 会加 BOM，TS 直接炸）。
- 不许动 `game/src/ui/**`（主窗在用）；不许改 `docs/ACCEPTANCE.md` / `.junshi/ledger.md`（主窗统一收口）；不许跑 `deploy`。
- 只加不删：现有 16 条行情的 `id` / `effect` / `pair` **一个都不许改**，除非季节语义必须改（改了就在交付里逐条说明）。

## 5. 必跑命令

```powershell
cd D:\项目\REA\REA\重构\老友粉店\.agents\worktrees\fork10\game
npx tsc --noEmit
npx vitest run --no-file-parallelism src/sim/market.test.ts
npx vitest run --no-file-parallelism            # 全量，用例数只许增
npm run -s build
npm run -s probe:standin                        # 四种子，单独跑
cd ..
python -X utf8 tools\gate\bz_probe.py
python -X utf8 tools\gate\copy_gate.py
```

## 6. 交付格式（DELIVER 九格，原文照抄填）

```text
branch: batch/market-season | commit: <sha>
files: <路径:段落> ...
checks: tsc=… | vitest=… | build=… | bz_probe=… | copy_gate=…
seeds_before: 1/¥145,008 · 2/¥130,192 · 3/¥139,866 · 4/¥144,704 · 均值 ¥139,942/250.2 碗/28.8%/¥506,216
seeds_after:  1/… · 2/… · 3/… · 4/… · 均值 …
seeds_explain: <哪一条行情的变化驱动了哪个数字，要能被数据验证>
cards: months_16=<16 条各自的月份范围，一行一条> | out_of_season_hits=0 | pair_cross_season=0 | red_proof=<怎么证明判据会红>
gaps: <新缺口 P615 起，一条一行「P### 一句话 + 判据 + 为什么现在不做」>
```

## 7. 边界（合并顺序）

- **主窗先合、你后合**（主窗做的是 UI，冲突面小）。
- 你的分支涉及经济数字 ⇒ 合并后主窗那一边的「四种子逐位不变」结论会失效，所以你**必须**把 `seeds_after` 报清楚，主窗会用你的数当新基线并写进 `docs/ACCEPTANCE.md` 第三节。
- 若你判断「季节闸会让经济掉太多」（比如某条行情从全年变成 2 个月后营收掉 >5%），**不许自己调 `MARKET_CHANCE` 去补**；把现象写进 `gaps`，让主窗拍板。

## 8. 为什么这一条值得做

`when` 现在只是一句话给玩家看，游戏行为完全不认它 —— 玩家看到「四月初」，腊月里却被这条砸中，会直接判定「这游戏在瞎编」。开罗那套（`_table_stats.md` 里的季节表）是**真按月份抽**的。这一条做完，行情从「随机事件」变成「日历」，也顺手给「本月热潮」侧栏（P582 退休掉的那块）留了复活的地基。

## 9. 取证位置（要用就读，只读）

`D:\项目\REA\REA\逆向\_逆向上游\TheRamenSensei\取证\` 下的 `_model_report.md` / `_table_stats.md` / `dump\` / `textassets\`。开罗有没有季节表、按月抽还是按天抽，**以那里的证据为准，别猜**；找不到就在 `why` 里写「按中国节令常识」。

## 10. 参考：已知的坑清单

- `game/src/sim/market.ts:36` `MARKET_CHANCE = 0.34`、`:8` `MARKET_CAP = 0.35` —— 改季节**不是**改这两个数。
- `hasMarketAt(month, day, seed)` 用 `hashString(\`${seed}:market:${month}:${day}:has\`)` —— 加 `months` 后**必须保持「同一天同一结果」的确定性**（关掉游戏再开，今天有没有行情不能变）。
- `pickMarketAt` 里若按「过滤后的候选表」取模，索引会随季节变化 ⇒ 同一天可能抽出不同行情；这可以接受，但要在注释里写清「确定性只保证『有没有』，不保证『是哪条』跨版本一致」。

---

## 11. 批 BZ′ 交付块

```text
branch: batch/market-season | commit: 80502a8
files:
  game/src/data/market.ts:62                MarketDef.months?: readonly number[]（新字段，含「以前在 sim 叫 SEASON」的长注释）
  game/src/data/market.ts:85/96/107/118/155/166/176/186/235
                                            9 条季节行情写入 months（回南天 2-3 / 台风 7-9 / 高温 6-8 / 寒潮 12-1-2 /
                                            开学 3-9 / 清明 4 / 端午 5-6 / 暑假 7-8 / 展销会 9）；其余 7 条不写（走默认全年）
  game/src/data/market.ts:60-250            每条 why 补一句月份依据；4 条 why 里的「开罗…」句挪成 // 注释（copy_gate 口径）
  game/src/sim/market.ts:11                 ALL_MONTHS
  game/src/sim/market.ts:22-35              seasonMonthsOf / isMarketInSeason（新出口，纯函数）
  game/src/sim/market.ts:37-44              SEASON 改成从 MARKETS 派生（保留导出名，别处引用不断）
  game/src/sim/market.ts:96-160             pickMarketAt / todayMarket 改用 isMarketInSeason 过滤
  game/src/sim/market.ts:161-190            pairedMarketOf / tomorrowPairOf：配对那条不在季就不配（删 PAIR_FALLBACK）
  game/src/sim/market.test.ts:182-260       describe「季节闸（批 BZ′ / P601 更正后）」6 例
  tools/gate/bz_probe.py                    新建，11 条纯数据自证 + 两条红证据
  docs/行情按月份来BZ′-2026-12-01.md        新建（九节）
  game/data/evidence/bz-2026-12-01/bz_probe/probe.json
checks: tsc=0 | vitest=119 文件 1221 用例全过（本批 +6 例，文件数不变） | build=index-CZGN-C-W.js 1,779.89 kB（gzip 539.17）/ index-CCgzIIMj.css 73.34 kB | bz_probe=11/11 true | copy_gate=ok
seeds_before: 1/¥145,008 · 2/¥130,192 · 3/¥139,866 · 4/¥144,704 · 均值 ¥139,942/250.2 碗/28.8%/¥506,216
seeds_after:  1/¥149,115·275.6 碗·27%·¥380,993 · 2/¥107,730·216.4·34%·¥389,350 · 3/¥139,460·247.7·29%·¥554,350 · 4/¥138,013·252.5·27%·¥476,427 · 均值 ¥133,580/248.1 碗/29.3%/¥450,280
seeds_explain: 做了 A/B 归因 —— 把「配对那条不在季」的两行临时改回兜底（// TMP-BZ-AB）重跑四种子，
               四行逐位回到基线（145,008 / 130,192 / 139,866 / 144,704，现金 645,969 / 654,696 / 318,031 / 406,168，一个不差）⇒
               ① 月份搬家行为等价、没偷偷改经济；② 全部差额只来自「配对不跨季」。
               直连通道只有 39/1440 天 × (28%×0.6 进店) ≈ 0.045%，实测均值 −4.5% 是**经由替身决策放大**的
               （少一次好事 → 当月现金/碗数变 → 定价与买设备阈值变化，种子 2 最敏感 −17%）。
               方向可解释：兜底把「修路 −35% 客流」那天洗成「−35%×+28%」再乘 0.6，等于把坏行情变没那么坏。
cards:
  months_16=回南天 2-3 ｜ 台风 7-9 ｜ 高温 6-8 ｜ 寒潮 12-1-2 ｜ 赶圩 全年 ｜ 检查 全年 ｜ 猪肉涨 全年 ｜
            开学 3、9 ｜ 清明 4 ｜ 端午 5-6 ｜ 暑假 7-8 ｜ 发薪日 全年 ｜ 停水 全年 ｜ 气价 全年 ｜ 修路 全年 ｜ 展销会 9
  out_of_season_hits=0（497 次抽中 · 12 个月 × 31 天 × 4 种子）
  pair_cross_season=0（候选配对 159 天 · 生效 120 天 · 跨季 0 天 · 因为配对那条不在季而不配 39 天）
  red_proof=① 把季节判定换成恒真 → 季节外抽中 226 次（>0 ⇒「季节外 = 0」不是恒真）；
            ② 把 schoolOpen.months 改成 [9] → 文案仍写「三月和九月」⇒「文案与 months 一致」必红
gaps:
  P615 回南天收益卡（cards 写进店 -25%、15 天里来三天）与 why（-20%、每 20 天一次）自相矛盾 ｜ 判据：两处一致且有单测钉住 ｜ 现在不做：cards 是玩家可见字符串，本批约束只许改 when
  P616 具体日期仍按月随机（发薪日说十号、清明说四月初，实际只按月闸）｜ 判据：加 days?: [number, number] 并让文案对齐 ｜ 现在不做：要动 16 条的文案与抽法，超出本批
  P617 months 与 data/events.ts:66 的 season 是同概念两个名字 ｜ 判据：二选一，另一个改成引用 ｜ 现在不做：events 那边归主窗
  P618 bz_probe.py 是第二份哈希实现（Python 复刻 rng.ts 的 FNV-1a）｜ 判据：改成调 TS 侧导出的中间产物，或加一条对拍 ｜ 现在不做：本批不许碰 game/ 的导出面
  P619 「配对日」两个口径（pair 159 / 生效 120 / 不配 39）｜ 判据：文档术语统一成「候选 / 生效」｜ 现在不做：纯文档
  P620 停掉兜底后均值 −4.5%（种子 2 −17%），是否接受由主窗拍板（替代方案：不在季时改配同月另一条好事）｜ 判据：拍板 + 新基线写进 ACCEPTANCE ｜ 现在不做：改方案是改经济设计
```
