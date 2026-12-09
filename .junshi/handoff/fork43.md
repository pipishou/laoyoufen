# 派活 · fork43 · P892 + P893：让内容接到数值上（新闻有乘数、事件留后续）

> 主窗（lead）在做 **P890：96 格选位**；另一窗 fork42 在做 **P891：营业期开热卖**。
> 你只做 P892 + P893。分支 `batch/news-events`，起点 `075d3f8`。**这一批会改经济**（四种子必须变）。

---

## 一、开工三读 + 必读代码

1. `AGENTS.md`（五门 / 数值纪律 / 坑）
2. `docs/ACCEPTANCE.md` §五 里 **P892**、**P893** 两条
3. `.junshi/ledger.md` 最后三行
4. 必读：`game/src/sim/news.ts`（全文）、`game/src/data/news.ts`、`game/src/sim/events.ts`（全文）、
   `game/src/data/events.ts`（结构 + 前 3 条）、`game/src/data/events-more.ts`（结构 + 前 3 条）、
   `game/src/sim/state.ts` 的 `news` / `events` 字段、`game/src/ui/panels/collection.ts` 的新闻那一段、
   `game/src/ui/panels/shop-sections-a.ts` 的行情/行情相关行。

---

## 二、P892：新闻至少三类要真的改数

**现状**：`sim/news.ts` 全文只有两处 `state.news =`（`:81` / `:102`），不带任何数值；开罗的报纸/信息是牵动客流与进货价的。

**要做**：挑 **3 类**新闻（自己定，建议「行情 / 政策 / 同行」），每类给一个**当日生效、次日失效**的乘数，并且**面板上要说人话**：

- 乘数出口只能挂在**已有**的经济入口上（客流 `demandPerDay` / 料钱 `costOf` / 进店 `attract` 三者选二，别新增第三层全局百分比）；
- 幅度建议 ±6%–12%，夹在现有范围内；
- 图鉴/新闻行后面追加一句「因为报上写了《X》，今天客流 +8%」——**句子由数据生成，不许写死**；
- 存档：乘数只按天存（今天），第二天自动过期，不许跨天累积。

**判据**（必须能跑出来）：
1. 探针里 `news_effect_applied`：构造一条该类新闻 ⇒ `state.newsEffect` 有值、`demandPerDay`（或料钱）相对基线变化 **≥6%**，并在面板文本里能看到那句话。
2. 探针里 `news_effect_expires`：过一天后乘数归零、面板那句消失。
3. 探针里 `news_no_effect_before`：**改动前**同一构造下 `demandPerDay` 不变（判别力的对照，改前读数先落 before.json）。

## 三、P893：事件选项要留下后续

**现状**：效果只有 `cash / 口碑 / 趋势`，268 个效果里 0 个产出状态；21 个选项 `effects: []`。

**要做**（最小可玩版）：

- 给 `EventDef` 加可选字段 `followUp?: { id: string; days: number; note?: string }`；
- `resolveEvent` 结算后把 follow-up 排进一个**只存 day+id 的小队列**（`state.events.queue`，或复用现有字段，别新开存档版本号）；
- 到日时优先弹队列里那条（同一天只弹一条；与已有 `tickEvents` 的 7 天随机掷不冲突：队列优先）；
- **至少 10 条事件带 follow-up**（从现有 83 条里挑，能写成「上次那件事后来怎么样了」的：赊账、食客投诉、房东、同行、供货商、街道办…），每条 follow-up 复用或新写 1 条事件正文（正文 ≤40 字，风格照 `events-more.ts`）；
- 队列事件被关掉（`dismissEvent`）时也要出队，不许卡住。

**判据**：
1. 探针里 `followup_scheduled`：选某个选项后 `state.events.queue` 多一条、day 正确。
2. 探针里 `followup_fires`：把日期推到那天 ⇒ 弹的是队列里那条（id 对得上），且不影响当天随机掷。
3. 探针里 `followup_dismiss_clears`：关掉后队列清空、第二天不会重复弹。
4. 代码里带 `followUp` 的事件数 **≥10**（源码计数）。

---

## 四、文件所有权（越界就是冲突）

**只许改 / 新建**：

- `game/src/sim/news.ts`、`game/src/data/news.ts`
- `game/src/sim/events.ts`、`game/src/data/events.ts`、`game/src/data/events-more.ts`
- `game/src/sim/state.ts` —— **只在 `news` / `events` 相关字段处**加字段（`slots` 与 `frenzy` 是另两窗的，一行都不许碰）
- `game/src/sim/save.ts` —— 只加默认值与非法值兜底
- `game/src/ui/panels/collection.ts`（新闻那句）、`game/src/ui/panels/shop-sections-a.ts`（行情那句）
- 新建 `game/tools/mb20c.test.ts`；可改 `game/src/sim/news.test.ts` / `events.test.ts`
- 新建 `tools/gate/mb20c_probe.py`
- 新建 `docs/新闻与事件接线MB20′-2026-12-09.md`
- 证据目录 `game/data/evidence/mb20c-2026-12-09/`
- 回执 `.junshi/handoff/fork43-DELIVER.md`

**禁止碰**：`game/src/data/slots.ts`、`game/src/sim/slots.ts`、`game/src/sim/frenzy.ts`、`game/src/ui/hud.ts`、`game/src/ui/hud.css`、`game/src/ui/panels/shop-sections-b.ts`、`game/src/main.ts`（要接线就写进回执）、`docs/ACCEPTANCE.md`、`.junshi/ledger.md`、`deploy/**`、`game/src/sw.ts`。

---

## 五、硬约束

1. 改前先落读数（`game/data/evidence/mb20c-2026-12-09/before.json`），改后再落 `after.json`；两个数写进文档。
2. **探针要能翻红**：至少两条判别力（把乘数注成 0 ⇒ `news_effect_applied` 红；把队列注成空 ⇒ `followup_fires` 红），并打印注入前后的数。
3. 不许跑：`npm run -s build` / `eye_gate` / `ai_gate` / `playthrough_gate` / `framediff_probe` / `deploy` / `probe:standin`。自己的探针用 **4249** 端口起 dev。
4. 不 push。commit message：`feat(sim): batch MB20′ - 新闻接上乘数、事件留下后续（解 P892 / P893）`。
5. 新缺口号段 **P911–P915**（主窗 P896–P905、fork42 P906–P910，别越界）。
6. 面板缓存键：新字段必须进对应 `renderX` 的 key（踩过 13 次）。
7. 事件必须**仍然暂停时钟**（这条红线在 README 与 AGENTS 里各写了一遍）；队列弹窗同样暂停。

---

## 六、必跑命令

```powershell
cd D:\项目\REA\REA\重构\老友粉店\.agents\worktrees\fork43\game
npx tsc --noEmit
npx vitest run --no-file-parallelism tools/mb20c.test.ts sim/news.test.ts sim/events.test.ts
Start-Process npx.cmd -ArgumentList 'vite','dev','--port','4249','--strictPort'
cd ..
python -X utf8 tools/gate/mb20c_probe.py --url http://localhost:4249/
```

---

## 七、判据表（≥12 条，全 true 才算完）

| 类 | 判据 |
| --- | --- |
| A 源码 | 三类新闻各有一个乘数出口，且都挂在已有入口上（无新全局层） |
| A 源码 | 面板那句是数据拼出来的（源码里搜不到硬编码的「+8%」） |
| A 源码 | `followUp` 字段类型 + 结算处排期 + 到日优先弹 + dismiss 出队，四处都在 |
| A 源码 | 带 `followUp` 的事件 ≥10 条 |
| B 行为 | `mb20c.test.ts` 全过（≥8 例） |
| C 运行时 | 新闻乘数生效（≥6%）· 次日过期 · 面板句子出现/消失 |
| C 运行时 | 后续事件排期 → 到日弹的是它 → 关掉不重复 |
| D 判别力 | 乘数注 0 ⇒ 红；队列注空 ⇒ 红；（两条都打印前后读数） |
| E 经济 | `queueMax 12 / patienceScale 1.5 / MARKET_CHANCE 0.34 / MARKET_CAP 0.35` 未动 |
| F 页面 | 无 pageerror（`/laoyou-api/` 白名单） |

---

## 八、七条坑

1. 中文一律走 `.tmp_*.py`，不要 `python -c`。
2. `new URL(...).pathname` 在中文路径下会百分号编码 → `fileURLToPath`。
3. 事件正文是**数据**，别把逻辑写进模板字符串。
4. `tickEvents` 里 `ev.pending` 存在时直接 return —— 排期事件要在这条早退**之前**处理，否则永远轮不到。
5. 存档旧档没有新字段时必须能读（默认值 + 非法值兜底），别让老档白屏。
6. 探针起 dev 前先 `Get-NetTCPConnection` 看 4249。
7. 数字一律实测后再写文档。

---

## 九、交付九格（`fork43-DELIVER.md`）

1. 改了什么（逐文件 + 行号）
2. P892 改前/改后读数（乘数、面板句子）
3. P893 队列读数（排期日、到日命中、关掉后清空）
4. 带 `followUp` 的事件条数与清单（id）
5. 四种子四行（改前 → 改后）+ 因果解释（若某行变小，查是不是乘数把客流压掉了）
6. 探针条数与结果 / 单测条数
7. 判别力两条的注入值与前后的数
8. 新缺口 P911–P915（判据 + 为什么现在不做）
9. 诚实声明（哪些没验、哪些是模仿而非实测）

---

## 十、为什么值得一批

P892/P893 解决的是「内容很多，但都不连接到痛处」：报纸不疼、选择不留痕。做完之后，玩家第一次会因为「报上写了什么」改今天的备料，也会记得「上次那件事后来怎样了」。
