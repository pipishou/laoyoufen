# 任务书 · 副窗2（W2）· 批 MB28′ · P1005

> 你的工作树是 `D:\项目\REA\REA\重构\老友粉店\.agents\worktrees\fork52`，分支 `batch/mb28-loghistory`（起点 `ae80553`，旧树已回收勿引用）。
> 你只在这棵树里写。主检出与 fork51 / fork53 的树**不许碰**。

## 〇、开工先做（回报三行）

```powershell
cd D:\项目\REA\REA\重构\老友粉店\.agents\worktrees\fork52
pwd; git branch --show-current; git status -sb; git log --oneline -1
```

分支必须是 `batch/mb28-loghistory`；不对就停下来回报。

## 一、先读三份

1. `AGENTS.md`（§三 数值纪律、§六 本机坑、§八 多窗口）
2. `docs/ACCEPTANCE.md` 里 **P1005** 这一行（`:618`）
3. `.junshi/ledger.md` 最后三行

## 二、这条缺口原文（逐字）

> **P1005** 展开上限 20 条，满了更早的条目静默丢掉｜判据：段尾写「更早的 N 条没记」｜备注「要 `sim` 侧保留更多历史，是别的窗的地盘」

**要解决的真问题**：账本「街上听来的」展开到 20 条就没了，玩家看不出**还有多少条被丢了**。要让他看得见「更早的 N 条没记」——所以 `sim` 侧必须**记一个丢弃计数**，否则界面只能猜。

## 三、现场事实（我已核过）

- `game/src/sim/events.ts`（349 行）：
  - `:41 export const EVENT_LOG_LIMIT = 20;`
  - 裁断三处：`:168-169`、`:295-296`、`:344-345`（都是 `if (log.length > EVENT_LOG_LIMIT) log.length = EVENT_LOG_LIMIT;`）
- `game/src/ui/panels/ledger.ts`（230 行）：
  - `:14 const LEDGER_LOG_LIMIT = 20;`（注释写明与 sim 侧一致）
  - `:157-158 const shown = LEDGER_COLLAPSED; const limit = moreShown ? LEDGER_LOG_LIMIT : shown;`
  - `:163-165` `.slice().reverse().slice(0, limit)`
  - `:176-181` 段尾提示行（`data-evlog-more data-act="ledgermore"`，收起态写「只留最近 5 条 · 卷宗里还有 N 条」）
  - `:190` 重载提示 `data-evlog-reload`
- 上一批（MB27′，W2 自己做的）已经把展开接线做完：`ledgerMoreShown()` / `toggleLedgerMore()`，主窗在 `dispatch.ts` / `main.ts` 接的 `data-act="ledgermore"`。

## 四、怎么做

1. **sim 侧记丢弃数**（在 `game/src/sim/events.ts`）：
   - 三处裁断都改成「先算 `dropped = log.length - EVENT_LOG_LIMIT`，`logDropped` 累加，再截断」；
   - 状态字段名建议 `state.events.logDropped?: number`（可选字段，老存档没有就是 0 ⇒ 不破坏兼容）；
   - 提供一个出口 `export function eventLogDropped(state: GameState): number`（`Math.max(0, state.events.logDropped ?? 0)`），界面只认这个出口；
   - 单测：`game/src/sim/events.test.ts` 加 3 例（未满 = 0 / 刚好 20 = 0 / 塞 23 条 = 3；再塞到 25 条 = 5，即**累加**不是「最后一批」）。
2. **账本侧写出来**（在 `game/src/ui/panels/ledger.ts`）：
   - 段尾在现有提示行**下面**再加一行（`class="sechint"`），文案：`更早的 N 条没记`（N = `eventLogDropped(s)`，N=0 时**整行不出现**）；
   - 收起态与展开态**都要有**这一行（玩家不展开也该知道有东西丢了）；
   - 给这行一个稳定属性 `data-evlog-dropped`（探针要读）；
   - `ledger.test.ts` 加 3 例（0 条不出现 / 7 条时「更早的 0 条」不出现 / 塞 23 条后出现「更早的 3 条没记」）。
3. **存档**：`state.events.logDropped` 必须能被存档带上。**你不要改 `game/src/sim/save.ts`**（这个文件没主，主窗合并时统一补白名单）；但你要在回执里**明确写出**「请主窗在 `save.ts` 的 events 清洗段加 `logDropped`（数字、≥0、默认 0）」，并写清字段类型。
4. **面板缓存键**：`game/src/ui/panels.ts` 的账本 key 是 **W0 的**，你也在回执里写明「请主窗在账本 key 里加上 `logDropped`」。
5. **探针**：新建 `tools/gate/mb28b_probe.py`（≥9 项全 true）：
   - `a_sim_drops`：源码层面三处裁断都累加 `logDropped`（定位到函数体再断言，别全文 contains）；
   - `b_export`：`eventLogDropped` 存在且被 ledger 引用；
   - `c_word`：塞 23 条事件日志后，真界面账本段出现「更早的 3 条没记」（Playwright，走真界面，别只跑单测）；
   - `d_zero_hidden`：0 条时该行不存在；
   - `e_collapsed_also`：收起态也看得到这行；
   - `f_tests`：`npx vitest run src/sim/events.test.ts src/ui/panels/ledger.test.ts` rc=0；
   - `g_discriminative`：把 `logDropped` 累加那三行注回旧写法（不累加）⇒ `c_word` 那条**必须红**，跑完还原；
   - `h_econ`：`queueMax 12 / patienceScale 1.5 / MARKET_CHANCE 0.34 / MARKET_CAP 0.35` 四常量未动（本批不该碰经济）；
   - `i_scope`：只动了自己认领的文件。
   **探针连真界面**要起 preview：`npx vite preview --port 4249 --strictPort`（只听 IPv6，URL `http://localhost:4249/`）。塞日志的办法：`page.evaluate` 里拿 `window.__laoyou.state`（若只在 debug 构建暴露，就用既有的注入手法，参考 `tools/gate/mb25d_probe.py` 怎么塞的），塞完触发一次 `refresh()` 或切页签。
6. **诚实声明**：如果「播放器看不到丢了多少」这件事只能靠估算，不要编数字；写成「sim 记账、界面直读」，并在文档里写清口径。

## 五、文件所有权（只许写这些）

- `game/src/sim/events.ts`、`game/src/sim/events.test.ts`
- `game/src/ui/panels/ledger.ts`、`game/src/ui/panels/ledger.test.ts`
- `game/tools/mb28b.test.ts`（新建）
- `tools/gate/mb28b_probe.py`（新建）
- `game/data/evidence/mb28-2026-12-12/`（证据）
- `docs/账本丢了多少MB28′-2026-12-12.md`（你自己的过程文档，可选）

**不许**：`game/src/sim/save.ts`、`game/src/ui/panels.ts`、`game/src/main.ts`、`game/src/ui/panels/dispatch.ts`、`game/src/ui/dayNote.ts`、`docs/ACCEPTANCE.md`、`.junshi/ledger.md`、`deploy/`。

## 六、硬约束

- 端口 **4249**。4346 是主窗的，只读不杀。
- 不许 `npm run -s build` / `eye_gate` / `ai_gate` / `playthrough_gate` / `framediff_probe` / 替身 / `deploy`。
- 不许 `git commit` / `push` / `checkout -b` / `worktree`。
- 只跑自己那两个测试文件；全量留给主窗。
- 数值纪律：这批**不该变四种子**。你若发现变了，停下来回报（说明你碰了经济）。

## 七、必跑命令

```powershell
cd D:\项目\REA\REA\重构\老友粉店\.agents\worktrees\fork52\game
npx tsc --noEmit
npx vitest run src/sim/events.test.ts src/ui/panels/ledger.test.ts tools/mb28b.test.ts
cd ..
python -X utf8 tools/gate/mb28b_probe.py --url http://localhost:4249/
```

## 八、坑

| 坑 | 应对 |
| --- | --- |
| 面板按页签缓存 HTML（`keys[current] !== key`） | 探针里注入状态前**先切走页签再切回**（DOM click，375 宽要横向滚动），再等 400–500 ms |
| 探针 `h.remove()` 删节点 | 删了再也回不来（缓存不重画）⇒ 用 `display:none` 量，量完还原 |
| 存档字段默认值 | 老存档没有 `logDropped` ⇒ 出口里必须 `?? 0`，`isGameState` 别把它当必填 |
| 证据目录被自己重写 | 判别力段必须 try/finally 还原产品代码，跑完 `git status` 干净 |
| PowerShell + python 内联 | 落 `game/.tmp_*.py` 再跑 |

## 九、交付九格

1. 一句话：现在账本会不会告诉玩家「更早的 N 条没记」
2. 改了什么（文件 + 行号 + 字节）
3. sim 侧怎么记的（三处裁断改成什么样，贴改动前后的两段代码）
4. 真界面读数：塞 23 条后的段尾文案原文 + 0 条时该行不存在
5. 探针：多少项 / 全 true / 判别力红成什么样
6. 单测：几个文件几例，全过
7. 必跑命令输出（tsc / vitest / 探针）
8. **给主窗的两条合并提示**（必须逐字写）：`save.ts` events 清洗段要加 `logDropped`（`number`、`>=0`、默认 0）；`panels.ts` 账本 key 要加 `logDropped`（写法：`${s.events?.logDropped ?? 0}`）
9. 新缺口（号段 **P1014–P1016**，每条带判据与为什么现在不做）+ 还剩什么

回执**直接回给 `cs_dM0g00RHUY`**（主任务窗）。
