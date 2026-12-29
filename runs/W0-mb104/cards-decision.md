# MB104′ · P1445 决策卡：classic 的「今日牌」要不要上、怎么上

- 日期：2026-12-29 · 树：`main c149abe0`（只读 spike，无 commit / 无 build / 无 deploy）
- 实测对象：`http://localhost:4268/?mode=classic&seed=11`（4268 端口上的 `vite preview`，构建 `branch=main sha=68174b30 dirty builtAt=2026-12-29T18:17:12+08:00`；本批没 build，所以预览里没有本批新文件）
- 产物（只新增了这四个）：
  - `game/src/ui/classicCards.ts` — classic 今日牌只读适配器
  - `game/tools/mb104-cards.test.ts` — 单测 5 例
  - `runs/W0-mb104/cards-spike.py` — 真界面只读实测脚本
  - `runs/W0-mb104/cards-decision.md` — 本文件
- 状态：**P1445 仍开放**，等产品拍板；本批未碰 `hud.ts / flow / sim / index.html`，未上任何 UI。

---

## 一句话

**牌的数据是真的**：classic 营业中（`open`）能稳定读到 3 张牌（照常开门 / 酸笋发酵拨到 60 / 跟料商多留一筐）和每张能不能打、为什么打不了，纯函数、不动局面；**但 classic 的日循环里没有「打牌」这一步**，所以本批只落了数据底座 + 证据，界面上一个牌都没放。

## 核实了什么（全部实测，不是推断）

### 1）源函数与关卡：`game/src/flow/cards.ts`

| 入口 | 行 | 是什么 |
| --- | --- | --- |
| `CARDS` | :82 | 12 张牌（1 稳 + 11 赌），牌面 `id/name/stake/do/why/kind`；`effects(state)` 只吐动作、返回 `null` = 今天打不了 |
| `baseOk(state)` | :40-43 | `!!state && !!state.menu && !state.finished && !state.dayReport && state.phase !== "setup"` |
| `cardAvailable(state,id)` | :250 | `cardById(id).effects(state) !== null` |
| `pickCards(state)` | :294-320 | `CARDS.filter(cardAvailable)` → 稳牌在前 + 赌牌按 `pickWeight` 降序取到 3 张；**无 `Math.random`，同 state 同结果** |
| `cardLockText(state,id)` | :360-400 | 与 `cardAvailable` 同源；能打返回空串，不能打返回一句玩家话 |

classic 相位只有 `"setup" | "prep" | "open" | "closing"`（`sim/state.ts:529`）；`pickCards` 全仓只在 V5 的 `flow/shell.ts:364` 用，classic 的 `hud.ts` 不 import 它。

### 2）实测结果（`python -X utf8 runs/W0-mb104/cards-spike.py`）

脚本流程：Chromium（1440×900）→ 开 `?mode=classic&seed=11` → 选铺 `alley` → 点店名 chip → 点「开张营业」→ 读 `window.__laoyou.state` 快照 → 点 `[data-openpill]`「● 开门营业」→ 再读快照 → 用 Node（Vite SSR 在内存里加载 `src/ui/classicCards.ts`，不打包不落盘）把快照喂给适配器。

**① 开张营业后 = `prep`（准备阶段）**

- `phase:"prep"`，`day:1`，`site:"alley"`，`cash:15000`，`finished:false`，`dayReport:null`，`menu` 有值
- `baseOk` 的四个条件：`hasMenu=true / finished=false / hasDayReport=false / phase!="setup"` → **baseOk = true**（prep 也能抽牌）
- 适配器：`ok:false`，`reason:"还没开门营业，今日牌只在营业中（open）可见"`，`cards:[]`（本批口径：只在 open 出数）
- 牌库一览 `classicDeckRows`：12 行，当时 9 张可打、3 张打不了
- 界面：此时 HUD 顶栏按钮是「● 开门营业」

**② 点「● 开门营业」后 = `open`（营业中）**

| 项 | 实测值 |
| --- | --- |
| `phase` / `day` / `finished` / `dayReport` | `open` / 1 / `false` / `null` |
| `baseOk`（4 条件） | `hasMenu=true`、`finished=false`、`hasDayReport=false`、`phase!="setup"` → **true（全过）** |
| `classicTodayCards(state)` | `source:"pickCards"`、`ok:true`、`reason:""`、**3 张** |
| 3 张牌 | ① `open_regular`「照常开门」· 不赌什么，只图稳当 → 可打<br>② `sour_up`「酸笋发酵拨到 60」· 赌多这一口发酵 → 可打<br>③ `supplier_basket`「跟料商多留一筐」· 赌灶台用得上 → 可打 |
| 两次调用 | `twiceEqual:true`（含顺序） |
| 调用前后 state | `stateUnchanged:true`（整份 JSON 序列化前后一致） |
| 每张牌 `available` vs `cardAvailable` | 3/3 一致（全 `true`） |
| 每张牌 `lockText` vs `cardLockText` | 3/3 一致（全 `""`） |
| 牌库一览 12 行 | `deckTotal:12`、`deckAvailable:9`；打不了的 3 张与锁因：`one_less_yuan`「昨天流失主因不是价高，让利不对症」、`signature_yajiao`「招牌等级还不够」、`lunch_frenzy`「灶温还没攒到二十五，再等等」 |
| 界面里有没有「今日牌」痕迹 | `#hud` 全文检索 `今日牌 / 今日手牌 / 照常开门 / 酸笋发酵拨到 60` → **0 命中**（classic 没接过） |
| 报错 | `pageerror 0`；console 1 条 404（静态资源，不影响游戏） |
| 打开后的顶栏按钮 | 「● 营业中 · 06:04（还剩 119 分）」 |

**结论：`baseOk` 在 classic `open` 下全为真，不存在「守卫失败要改 sim」的情况。** 数据层已可落地；缺的是「谁来显示、显示了玩家能不能点」。

> 口径说明：适配器只在 `phase === "open"` 出数。`prep` 其实也过 `baseOk`、`pickCards` 同样返回那 3 张（已实测）；若产品希望「开张前先看牌」，只需把 `SHOW_PHASE` 放宽到 `prep`，并重写 `whyNoCards` 的文案——这是文案/口径决定，不是数据问题。

### 3）单测（`game/tools/mb104-cards.test.ts`，5 例）

命令：`cd game; npx vitest run tools/mb104-cards.test.ts --no-file-parallelism` → **5 passed**（37ms），`npx tsc --noEmit` → **exit 0**。

| # | 用例 | 断言要点 |
| --- | --- | --- |
| 1 | 固定 open state 调两次一致、3 张、source=pickCards、不改 state 深拷贝 | `structuredClone` 深比对；`a==b`；ids 与 `pickCards` 一致；第一张 `open_regular` |
| 2 | 可用性与 `cardAvailable` 一致、lockText 与 `cardLockText` 一致、牌面与牌库一致 | 逐张比对 name/stake/available/lockText；可打 → lockText 为空串 |
| 3 | 非 open 状态返回空并说明原因 | setup「还没开张…」/ prep、closing「…营业中（open）…」/ finished「这局已经收摊了」/ dayReport「先把今天的日结单收下」；每种都深比对 state 未变 |
| 4 | open 但现金只剩 5 元：抽出的都是可打牌；牌库一览标出打不了的与原因 | `supplier_basket` 不可打且锁因含「手头还差」；与源函数逐字一致 |
| 5 | 牌库一览 12 行顺序/名/赌性/可用性/锁因与牌库逐项一致；setup 下 12 张全不可打 | 12 行；setup 锁因统一「还没开张，开档以后才能打牌」 |

## 数字怎么动的

**没动。** 没改 `sim/`、经济、客流、存档结构；适配器只读 `GameState`、只在内存里被调用；**四种子未重跑**（`probe:standin` 不在本批范围，本批也没有任何会改变模拟的改动；`git status` 只有 4 个新增文件）。

## 决策卡 A / B / C：要不要让玩家看见「今日牌」

| 档 | 做法 | 玩家看到什么 | 要改什么 | 代价 | 风险 / 硬伤 |
| --- | --- | --- | --- | --- | --- |
| **A 只读展示** | 把 `classicTodayCards` 接进 classic HUD / 面板：3 张牌名 + 赌什么 + 能不能打 + 锁因，**不可点** | 3 张真牌但点不动 | `ui/hud.ts`（+ CSS、缓存 key、文案）+ 探针；**0 sim** | ≈0.5–1 天；四种子逐位不变 | 踩「不造假不可点的牌」红线：牌是真牌，但玩家第一反应是「为什么点不了 / 为什么不能打」；除非把定位从「牌」改叫「今日行情预告」并写明不可点 |
| **B 只读 + 点击解释** | A 再加：点牌弹说明「这是 V5 的决策牌玩法，classic 暂不提供打牌」 | 同上 + 一个解释弹窗 | A + 弹窗/文案 + 探针 | ≈1–1.5 天；四种子逐位不变 | 要专门向 classic 玩家解释另一套玩法，割裂感更重（gap-map 原判「推荐度低」）；解释文字本身就是「这块点不动」的自白 |
| **C 真正接入玩法** | classic 日循环加「抽 3 张 → 选 1 张 → 生效」：牌对应 `PlanAction`（请人/留料/改发酵/加浇头/改价/招呼熟客/挂招牌/押午市），要接到 classic 的经济与客流上 | 牌能点，点了有真效果 | 改 `sim/` 日循环（或加 classic 分支执行器）+ 存档结构（记今日已选牌）+ HUD 选牌交互 + 引导/文案 + 单测 + 探针 + **四种子重跑定新基线** + 数值平衡（牌效果会改经济） | ≈3–5 天 + 平衡评审；**四种子必变**，要重立长期基线 | 新玩法立项：改变经济/体感与长期基线，牵着 `sim/` 与存档一起动，超出「只读」边界 |

### 推荐

1. **本批就停在「只读适配器 + 证据」（即现在这样），不上 UI。** 数据底座已经能跑，随时可被将来的 HUD/决策卡消费，零数值风险。
2. **如果产品拍板「玩家要看得见今日牌」，推荐 C。** 它是唯一同时满足「牌是真的 + 点了有效果」的选项，不碰「不造假不可点牌」的红线；但要按新玩法立项走（改 sim、重跑四种子新基准、过五门）。
3. **如果只想最小成本先看看样子，选 A，但必须改口径**：别叫「今日牌」（会让人以为能打），叫「今日行情 / 今日风向」并明说「只看不点」；0 数值风险，代价是 ~0.5–1 天 UI + 探针 + 可能被玩家问「为什么不能打」。**不建议 B**（专门解释另一套玩法，投入产出最差）。

> 一句话给拍板：「**数据已经能读，三张牌是真的是稳定的；要不要给玩家看、看了能不能点，是产品决策——本批没在界面上放任何牌。**」

## 复现命令

```powershell
cd D:\项目\REA\REA\重构\老友粉店\game
npx vitest run tools/mb104-cards.test.ts --no-file-parallelism   # 5 passed
npx tsc --noEmit                                                 # exit 0
cd ..
python -X utf8 runs/W0-mb104/cards-spike.py                      # 真界面只读实测（需 4268 预览在跑）
# 看重跑结果里的 SUMMARY：
# {"prep_phase":"prep","prep_ok":false,"open_phase":"open","open_ok":true,
#  "open_cards":["open_regular","sour_up","supplier_basket"],"open_cards_all_available":true,
#  "open_checks_pure_and_consistent":true,"classic_dom_today_cards_hits":[],"page_errors":0}
```

## 边界与遗留

- **没改**：`ui/hud.ts`、`flow/`、`sim/`、`index.html`、`pixelV5.ts`、其他 agent 文件；**没** build / commit / deploy；没跑替身（只读批次，四种子无变化可言）。
- **P1445 仍 open**：等产品在 A/B/C 里拍板。若拍 A 或 C，另开批次走完整五门（C 额外要重跑替身定新基线）。
- **口径待确认**：`classicTodayCards` 只在 `open` 出数（prep 的 `baseOk` 其实也过，`pickCards` 同样出那 3 张）；要开 prep 展示只改一行 `SHOW_PHASE` + 文案。
- **真界面实测用的是 MB103 的 preview 构建**（`68174b30 dirty`）：本批没 build，所以 `classicCards.ts` 不在预览包里；spike 是在 Node 里用 Vite SSR 内存加载同一份 TS 源后对真实 state 快照调用的，没有改页面、没有写 localStorage。
