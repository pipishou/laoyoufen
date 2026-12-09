# 派活 · fork42 · P891：营业期给玩家一个动作（热卖从「只能等」变成「可攒可开」）

> 主窗（lead）在做 **P890：96 格选位**。你只做 P891。分支 `batch/frenzy-active`，起点 `075d3f8`。
> 这一批**会改经济**（四种子必须变），所以判据不是「数字不变」，而是「数字变，且变得有道理 + 探针能给因果」。

---

## 一、开工三读（按顺序，读不完别动手）

1. `AGENTS.md`（五门 / 数值纪律 / 坑）
2. `docs/ACCEPTANCE.md` §五 里 **P891** 那一条（本轮唯一目标）
3. `.junshi/ledger.md` 最后三行
4. 必读代码：`game/src/sim/frenzy.ts`（全文）、`game/src/data/balance.ts` 里 `FRENZY*` 常量、`game/src/sim/state.ts` 里 `frenzy` 字段与 `advanceMinute` 的调用点、`game/src/ui/hud.ts` 里热卖槽（搜 `frenzy`，约 `:251`/`:1179`）、`game/src/sim/save.ts` 里同字段的默认值/校验。

---

## 二、这一批要做什么（一句话）

**营业中给一个按钮：把攒着的热卖槽主动开掉；自动触发照旧保留。** 玩家因此第一次在营业期有一个「现在按/等一等」的决策。

### 口径（先定死，再写代码）

- **手动开**：消耗**全部**当前槽（不做半开），进入与自动触发**完全相同**的热卖状态（时长 ×1.5 客流照旧）。
- **代价**：当日只能手动开一次（`manualUsedDay`）；冷却（现有 `cooldown` 分钟）仍然生效，手动开也要吃。
- **门槛**：槽必须 ≥ `FRENZY_MANUAL_MIN`（自己定，建议 60% 满槽），不够时按钮置灰并写清「还差 N」。
- **不许**新增第三条乘数层：只复用现有热卖状态，不加新的全局百分比。
- 事件弹窗/落场/日结期间按钮不可用（与现有 `phase`/`pending` 一致）。

### 交付的定义（做完必须能跑出这三样）

1. 探针里 `open_phase_manual_click`：营业中点按钮 ⇒ `state.frenzy.active === true`、槽归零、当日再点无效。
2. 探针里 `revenue_lift`：同一 `seed` 的两次局（一次手动开、一次不开），当日 `dayReport.revenue` 差 **≥3%**（同种子、只差这一个动作）。
3. 四种子四行数字**变了**，且写进文档：改前 144,863 / 139,036 / 150,944 / 102,917（现金 373,585 / 553,492 / 545,995 / 438,065）→ 改后照实抄。若某一行**反而变小**，先查是不是把自动触发挤掉了，写清原因。

---

## 三、文件所有权（越界就是冲突）

**只许改 / 新建这些**：

- `game/src/sim/frenzy.ts`（主战场）
- `game/src/sim/state.ts` —— **只在 `frenzy` 相关字段与 `frenzyTick` 调用处**加字段；不许动 `slots` / `news` / `events` 区域（另两窗在改）
- `game/src/ui/hud.ts` —— **只加一个营业期按钮**（建议放 `#bottombar` 或热卖槽旁）与它的点击处理；不许动顶栏/打烊单/设置
- `game/src/ui/hud.css` —— 只在文件末尾追加该按钮样式
- `game/src/sim/save.ts` —— 只加字段默认值与非法值兜底
- `game/src/sim/frenzy.test.ts`（可改）、新建 `game/tools/mb20b.test.ts`
- 新建 `tools/gate/mb20b_probe.py`
- 新建 `docs/营业期动作MB20′-2026-12-09.md`
- 证据目录 `game/data/evidence/mb20b-2026-12-09/`
- 回执 `.junshi/handoff/fork42-DELIVER.md`

**禁止碰**：`game/src/data/slots.ts`、`game/src/sim/slots.ts`、`game/src/ui/panels/**`、`game/src/sim/news.ts`、`game/src/sim/events.ts`、`game/src/data/news.ts`、`game/src/data/events*.ts`、`game/src/main.ts`（真要接线就写进回执，让主窗接）、`docs/ACCEPTANCE.md`、`.junshi/ledger.md`、`deploy/**`、`game/src/sw.ts`、`.gitignore`、任何 `tools/gate/mb19*/mb20*/mb20c*`。

---

## 四、硬约束

1. **一行都不能靠猜**：改前先量（写 `game/.tmp_*.py` 量尺，别用 `python -c` 传中文）。
2. **探针要能翻红**：至少一条判别力判据（例如把 `FRENZY_MANUAL_MIN` 注成 0 ⇒ 门槛判据必须变红；或把按钮 handler 注成空函数 ⇒ 点击判据必须红），并且**证明注入真的改了读数**。
3. build 模式下注不进源码时，改 **DOM 自检**并报明细，**不许静默绿**。
4. 不许跑：`npm run -s build` / `eye_gate` / `ai_gate` / `playthrough_gate` / `framediff_probe` / `deploy` / `probe:standin`（替身只许主窗跑）。你的探针用 `npx vite dev --port 4247 --strictPort`（dev 或 preview 都行，端口只用 **4247**）。
5. 不 push。commit 用自己的分支，commit message：`feat(sim): batch MB20′ - 营业期可以主动开热卖（解 P891）`。
6. 新缺口号段：**P906–P910**（主窗占 P896–P905，另一窗占 P911–P915，别越界）。
7. 面板缓存键（踩过 13 次）：`state.frenzy` 有任何新字段 ⇒ 同步 `renderX` 的 key，否则界面不重画。

---

## 五、必跑命令

```powershell
cd D:\项目\REA\REA\重构\老友粉店\.agents\worktrees\fork42\game
npx tsc --noEmit
npx vitest run --no-file-parallelism tools/mb20b.test.ts sim/frenzy.test.ts
# 探针（自己起 dev）
Start-Process npx.cmd -ArgumentList 'vite','dev','--port','4247','--strictPort'
cd ..
python -X utf8 tools/gate/mb20b_probe.py --url http://localhost:4247/
```

---

## 六、判据表（至少 10 条，全 true 才算完）

| 类 | 判据 |
| --- | --- |
| A 源码 | 按钮只在 `phase === "open"` 可用；门槛常量只定义一处；手动开走的是同一个 `startFrenzy`（不许复制一份效果） |
| A 源码 | 存档字段有默认值与非法值兜底；`renderX` key 带上了新字段 |
| B 行为 | 真跑 `mb20b.test.ts` 全过，用例数 ≥6 |
| C 运行时 | 营业中点按钮 ⇒ active=true / 槽归零 / 再点无效（三档视口各一次） |
| C 运行时 | 不点按钮的那一局，自动触发仍在（回归） |
| D 判别力 | 阈值注 0 ⇒ 门槛判据翻红；handler 注空 ⇒ 点击判据翻红 |
| E 经济 | `queueMax 12 / patienceScale 1.5 / MARKET_CHANCE 0.34 / MARKET_CAP 0.35` 未被动过 |
| F 页面 | 无 pageerror（`/laoyou-api/` 白名单） |

---

## 七、七条坑（都踩过）

1. `python -X utf8 -c "…中文…"` 在 PowerShell 必坏 → 落 `game/.tmp_*.py`。
2. `new URL(...).pathname` 在中文路径下会被百分号编码 ⇒ 测试里用 `fileURLToPath`。
3. `let` 的 TDZ：模板里调读闭包变量的函数，变量必须在上方已声明（白屏无报错）。
4. `--only` 类参数一次只收一个 token（本批你不用跑帧差）。
5. Playwright 真点击被固定层挡住时用 `pg.evaluate("el.click()")`。
6. 探针别假设端口空：先 `Get-NetTCPConnection` 看 4247。
7. 数字一律**实测**后再写文档；改前读数先落 `game/data/evidence/mb20b-2026-12-09/before.json`。

---

## 八、交付九格（回执 `fork42-DELIVER.md` 按这九格写）

1. 改了什么（逐文件 + 行号）
2. 改前/改后读数（含三档视口）
3. 四种子四行（改前 → 改后）+ 一句因果解释
4. 探针条数与逐条结果
5. 单测条数
6. 判别力两条的注入值与翻红读数
7. 没能做到 / 有争议的地方（诚实写）
8. 新缺口 P906–P910（判据 + 为什么现在不做）
9. 合并注意（哪些行最容易被冲回去）

---

## 九、为什么值得一批

P891 是本轮三件里**唯一能改变「营业期间玩家在干什么」**的一件。它很小（一个按钮 + 一个字段），但它把「看着数字跳」变成「我要不要现在开」。做完之后，闭测里「开着店没事干」这条吐槽才有得答。
