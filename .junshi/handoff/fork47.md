# 任务书 · fork47（副窗 · 批 MB22′ · P928 + P927）

> 你是这个仓库的**开发副窗**。主窗（`cs_K0xBRZbDid`）负责验收、门、记账与上线；你只做下面这一件事，做完按第九节的九格回摘要。
> 分支 **`batch/fixture-quota`**、worktree **`.agents\worktrees\fork47`**、起点 **`a19dab4`**、dev 端口 **4251**。

---

## 一、开工三读（不读不许动手）

1. `AGENTS.md`（仓库规矩：五门、数值纪律、坑表、交付八件）
2. `docs/ACCEPTANCE.md` 的 §五「还剩什么」里 `P927` / `P928` 两行
3. `.junshi/ledger.md` 最后一行（行 215，批 MB21′ 收尾）

再读两份跟你这活直接相关的：
- `docs/选位做深MB21′-2026-12-09.md`（你自己的上一批交付，P901–P904 的口径都在这）
- `game/src/sim/slots.ts` 的 `slotWant` / `fixtureGateOpen` / `fixturePlaced` 三段注释

---

## 二、这两条缺口原文

**P928**（`docs/ACCEPTANCE.md` §五）：
> 同类名额不够时面板缺第三种说法（只有「还没到手 / 门没开」）· 判据：补「桌位不够」并有探针 · 备注：探针得先能造这种局面

**P927**（同一张表）：
> 雨棚 / 灯笼占桌位格，抬头「桌 N/12」把它们算成桌 · 判据：面板写清「占一张桌位」· 备注：文案，先让格子对

---

## 三、病因（主窗已核实，2026-12-09 23:10 读码）

`game/src/ui/panels/shop-sections-b.ts:237-243`：

```ts
const why = !gateOpen
  ? `门还没开：${fx.gate?.why ?? ""}`
  : !placed
    ? "还没到手，先选好位子也不给加成"
    : "";
```

**只有两种说法**。而 `fixturePlaced`（`game/src/sim/slots.ts:104-120`）有三种「没上场」：

| 情况 | `want[kind]` | `fixtureGateOpen` | `fixturePlaced` | 面板现在说 | 应该说 |
| --- | --- | --- | --- | --- | --- |
| 门没开（扩建/段位不够） | 任意 | false | false | 门没开 | 门没开 |
| 同类名额不够（桌位 1 张，雨棚 + 灯笼两件都开门） | 1 | true | 后到的那件 false | **还没到手**（错） | **桌位不够** |
| 真没到手（桌上没这件） | 0 | true | false | 还没到手 | 还没到手 |

玩家看到「还没到手」会去扩建 / 买桌位 —— 方向对，但**理由是错的**：他已经有这件了，是名额不够。

名额的夹值在 `slots.ts:75`：

```ts
const tables = Math.max(1, Math.min(12, state.venue?.seats ?? 2));
```

⇒ **座位 0 也夹成 1**，所以「桌位不够」只会在 `want.table === 1` 且雨棚与灯笼两件门都开时出现。判据不许写成「任意 seats 都能触发」。

---

## 四、做法（照这个做，别自己另设计）

### 4.1 `game/src/sim/slots.ts` 只增一个出口

```ts
/**
 * 这件摆设「为什么没上场」—— 只读，不改状态（批 MB22′ / P928）。
 *
 * 与 `fixturePlaced` 同一套判断，只是把「为什么」说出来：门没开 / 同类名额不够 / 没这回事。
 * 名词口径：`quota` 只能说「名额」（桌位、灶口、案台、门面件都可能是这一类），
 * 面板再按 `fx.kind` 换成玩家看得懂的说法（现在只有「桌」这一类的件会撞名额）。
 */
export function fixtureBlocked(state: GameState, id: FixtureId): "none" | "gate" | "quota";
```

- **既有出口一个都不许改名或改语义**：`fixturePlaced` / `fixtureGateOpen` / `fixturePos` / `setFixturePos` / `fixtureBonus` / `fixtureSummary` / `slotWant` 全保持。
- 顺序必须与 `fixturePlaced` 一致：先 `want[kind] <= 0`（⇒ `"none"`，因为「没这回事」不是「被挡住」）、再 `!gateOpen`（⇒ `"gate"`）、最后走 quota 循环（先到先得，后到的 `"quota"`）。
- **`fixturePlaced` 与 `fixtureBlocked` 不许各写一套循环**：抽一个内部函数（例如 `const quotaLeft = (state, def) => …`）两边共用，注释里写明「改一处两处生效」——老规矩，判据会查这一点。

### 4.2 `game/src/ui/panels/shop-sections-b.ts` 三种说法

`const gateOpen = …` 那段换成 `const blocked = fixtureBlocked(s, fx.id);`：

| `blocked` | 行尾 `lmeta` 的 why | `tag2` 小标 |
| --- | --- | --- |
| `"gate"` | `门还没开：${fx.gate?.why ?? ""}` | 门没开 |
| `"quota"` | `桌位不够（现有 N 张）：先摆表里靠前的那件` | 桌位不够 |
| `"none"` 且 `!placed` | `还没到手，先选好位子也不给加成` | 还没到手 |
| `"none"` 且 `placed` | 空 | 无 |

- **N 用 `slotWant(s)[fx.kind]`**，不许写死。
- 只改这一段：**不许碰 96 格图、不许碰成套行、不许碰 `setfixture` 动作、不许动 `main.ts` / `dispatch.ts` / `state.ts` / `save.ts`**。

### 4.3 P927：抬头旁多一句，数字不变

`shop-sections-b.ts:231` 那条 `data-fixture-summary` 之后，紧跟一条 `data-fixture-seats-note`：

```
雨棚与灯笼算「桌」这一类：摆上场就占一张桌位（抬头「桌 N/12」里的 N 已经含它们）。
```

**抬头数字一个都不许改**（`layoutSum` / `filledCount` 不动）。这一条只是把口径说出来。

---

## 五、文件所有权

**只许动这些**：

| 文件 | 允许的改动 |
| --- | --- |
| `game/src/sim/slots.ts` | 加 `fixtureBlocked` + 内部共用函数（其余一字不改） |
| `game/src/ui/panels/shop-sections-b.ts` | §4.2 那一段 + §4.3 一行说明 |
| `game/tools/mb21c.test.ts` | 加用例（老断言只许「换对象不降强度」） |
| `tools/gate/mb21c_probe.py` | 加判据（38 → 40） |
| `docs/名额说法与抬头口径MB22′-2026-12-09.md` | 新建（十二节，照 MB21′ 那两份的样子） |
| `game/data/evidence/mb22-2026-12-09/` | 你的截图与 json |
| `.junshi/handoff/fork47-DELIVER.md` | 九格交付 + 心跳 |

**禁碰**：`game/src/ui/hud.ts` / `hud.css` / `main.ts` / `ui/panels/dispatch.ts` / `types.ts` / `sim/state.ts` / `sim/save.ts` / `sim/frenzy*.ts` / `sim/customer.ts` / `data/**` / `tools/gate/mb20*.py` / `mb21*.py` / `playthrough_gate.py` / `framediff_probe.py` / `docs/ACCEPTANCE.md` / `.junshi/ledger.md` / `deploy/**` / `game/dist/**`。

---

## 六、硬约束

1. **一行产品逻辑都不许改**：`fixtureBlocked` 是纯查询，`fixturePlaced` 必须行为不变（拿老测试与 `mb21c_probe` 的 38 条自证）。
2. **不加存档字段、不改存档格式**。
3. **不许跑**：`npm run -s build`、`eye_gate`、`ai_gate`、`playthrough_gate`、`framediff_probe`、`probe:standin`（替身 8–10 分钟）、`deploy`。
4. **dev 端口只用 4251**（4246/4247/4346/4250 都有主窗的进程，不许抢占、不许杀）。preview 只听 IPv6 ⇒ URL 写 `http://localhost:4251/`。
5. **不许 commit、不许 push**：留在工作树里，主窗合并时替你提交（上一批你自提也行，但这一批主窗要先跑全门）。
6. 新缺口号从 **P936** 起。
7. 帧差基准**不许碰**：店面页文案会变，重存基准是主窗的事（`framediff_probe` 的 `--save-baseline` 只有主窗能跑）。
8. UI 改动按 `AGENTS.md` 必须已加载 `game-ui-ux` 技能（面板文案与「说法」属于 UI 口径）。

---

## 七、判据（12 条，全部要能跑出数）

| # | 判据 | 怎么验 |
| --- | --- | --- |
| 1 | `fixtureBlocked` 存在且签名是 `(state: GameState, id: FixtureId): "none" \| "gate" \| "quota"` | 读源码（字符串断言） |
| 2 | 纯查询：函数体内没有 `state.` 赋值（`state.x =` / `state.x.y =`） | 读源码正则 |
| 3 | 三态都对：默认档（seats 4、扩建 0、段位 0）⇒ 招牌/老灶/案台都 `"none"`（门开着且名额够） | 跑 python 调纯函数 |
| 4 | `gate`：扩建 0 ⇒ 雨棚 `"gate"`；段位 0 ⇒ 灯笼 `"gate"` | 同上 |
| 5 | `quota`：`seats = 1` + 扩建 3 + 段位 5（两件门全开）⇒ 雨棚 `"none"`、灯笼 `"quota"`（表顺序先到先得） | 同上 |
| 6 | 与 `fixturePlaced` 同源：上面第 5 条里 `fixturePlaced(雨棚) === true`、`fixturePlaced(灯笼) === false` | 同上（同一组 state 两个函数对账） |
| 7 | 面板真的说「桌位不够」：`seats=1` + 两门开 ⇒ `[data-fixture="lantern"]` 行里出现「桌位不够」，且**不出现**「还没到手」 | 真界面（Playwright，375×667） |
| 8 | 反过来不误报：默认档 ⇒ 五件行里「桌位不够」出现 **0** 次 | 真界面 |
| 9 | P927 的说明在场：`[data-fixture-seats-note]` 文本含「占一张桌位」；且抬头「桌 N/12」的数字与改前一致 | 真界面 + 源码 |
| 10 | 96 格不变：`[data-slot-cell]` 仍是 96 个，`data-x/data-y` 分布与改前一致 | 真界面 |
| 11 | `npx tsc --noEmit` = 0；`mb21c.test.ts` 老 21 例 + 新 ≥1 例全绿；`sim/slots.test.ts` 18 例全绿 | 真跑 |
| 12 | 四种子**逐位不变**：121 817 / 157 120 / 152 490 / 119 529（只改说法，不许动到经济） | 主窗统一跑；你可以在 `mb21c_probe` 里读 `game/data/evidence/standin/*.json` 的旧值做「没动经济面」的静态判据（**不许自己跑替身**） |

判别力（探针里必须有，改坏就要红）：
- **D1**：把 `fixtureBlocked` 的 quota 分支注成直接 `return "none"` ⇒ 第 5、7 条红；
- **D2**：把面板 `"quota"` 那句注回旧的两说法 ⇒ 第 7 条红（「桌位不够」出现 0 次）。

---

## 八、必跑命令

```powershell
cd D:\项目\REA\REA\重构\老友粉店\game
npx tsc --noEmit
npx vitest run --no-file-parallelism tools/mb21c.test.ts src/sim/slots.test.ts
$env:PYTHONPATH='tools\gate'
# 起 dev（4251），然后：
python -X utf8 tools\gate\mb21c_probe.py --url http://localhost:4251/
```

跑完把 dev 关掉（`job_kill` 或 `Stop-Process`），别把 4251 挂着。

---

## 九、九格交付（回摘要时一格不许少）

1. **commit hash**：不许 commit ⇒ 写 `未 commit（工作树 .agents\worktrees\fork47，分支 batch/fixture-quota）`
2. **改了什么**：逐文件 + 行数增减
3. **`fixtureBlocked` 的三态表**：把 §4.1 的表按你实测填
4. **面板三种说法的原文**：把四行 HTML 片段抠出来
5. **读数**：tsc / vitest 例数 / `mb21c_probe` 多少条全 true
6. **判别力**：D1、D2 各改坏一次，红了哪几条，怎么还原
7. **P927 的口径**：说明句原文 + 抬头数字改前改后（必须相同）
8. **新缺口**（P936 起）+ 你发现的、主窗该知道的事
9. **一句话**：这一批玩家能感觉到什么变化

心跳：开跑先写 `.junshi/handoff/fork47-DELIVER.md` 第一行 `status: 开工`，每完成一格追加一行；主窗用 `tools/gate/dispatch_watch.py --worktree .agents\worktrees\fork47 --handoff .junshi\handoff\fork47-DELIVER.md` 看你是不是还活着。**超过 20 分钟没有任何文件变化会被判 stalled**，长任务请分段落盘。

---

## 十、坑（这一批最容易踩的）

1. **副窗 dev 跑着的时候别用原子替换改 `game/` 里的文件** —— Windows 会留 `xxx.<pid>.tmpdir`，vite watcher 直接 `EBUSY` 崩（批 MB21′ 就是这么掉的）。
2. **`python -c "…中文…"` 在 pwsh 里必被吞** ⇒ 一律落 `game/.tmp_*.py` 再 `python -X utf8` 跑；`python - <<'PY'` heredoc 也不支持。
3. **补丁脚本要幂等或带「锚点唯一」断言**，重复跑会插两遍（批 MB20′ 踩过：`slots.ts` 从 7 846 B 变 16 128 B）。
4. **面板缓存键**：这次只改文案、不加状态字段 ⇒ 不用动 `panels.ts` 的 `keys.shop`；但如果你忍不住加了字段而没进 key，界面会停在旧值（这坑踩过 21 次）。
5. **探针要判「不出现」时，别只查一处** —— `还没到手` 同时出现在 `tag2` 与 `lmeta` 两处，第 7 条要两处都不出现。
6. **`seats = 0` 会被夹成 1**，别写「seats=0 也能触发」这种判据。
7. **`mb21c_probe` 的 38 条别为了加两条把老的改软** —— 老断言只许换对象，不许降强度。
