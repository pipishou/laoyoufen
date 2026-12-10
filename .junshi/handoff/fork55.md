# 任务书 · 副窗3（W3）· 批 MB25′ · P973 / P972 / P974（日历反算 + 账本能翻历史）

## 一、你的工作树（旧树已回收勿引用）

```
D:\项目\REA\REA\重构\老友粉店\.agents\worktrees\fork55
分支：batch/mb25-calendar   起点：047420f
端口：4251（自己起 `npx vite preview --port 4251 --strictPort`；**不要碰 4346**）
```

开工先跑只读自检，回报三行：`pwd; git worktree list; git status -sb; git log --oneline -3`

## 二、这批要解的三个缺口（`docs/ACCEPTANCE.md` §五 原文）

| 编号 | 是什么 | 判据 | 原话「为什么现在不做」 |
| --- | --- | --- | --- |
| **P973** | 日历只有正向 `dayIndex`，没有绝对日反算 ⇒ P959（「第 N 天」读不出月份）做不了 | 有反向函数且跨年单测过 | 要动 `sim/calendar`，上一批本窗禁改 sim |
| **P972** | 让位只有当天一句，跨天就没了 | 账本页能翻到历史让位 | 属账本页，与 P960 同族 |
| **P974** | 旧测试 `panels/ledger.test.ts` 钉死「恰好 5 行」 | 展开/翻页时它仍绿 | 它在 `panels/`，上一批本窗只许动 `ledger.ts` |

**P973 是这一批的钥匙**：它通了，下一批才能把打烊单的「第 N 天」写成「X 年 M 月 D 日」（P959）。

## 三、现状锚点

| 位置 | 内容 |
| --- | --- |
| `game/src/sim/calendar.ts`（41 行） | `DAYS_PER_MONTH = 30` · `MONTHS_PER_YEAR = 12` · `dayIndex(month, day) = month*30 + day-1` · `CONTEST_MONTHS_OF_YEAR = [6,12]` · `isContestMonth` / `monthsToContest` / `contestRoundOf` |
| `game/src/ui/panels/ledger.ts:67-95` | `streetLogSec(s)`：读 `s.events.log`，`.slice(-8)` 后倒序 `.slice(0, shown)`（`shown = 5`），多于 5 条时补 `data-evlog-more` 那行「只留最近 5 条 · 卷宗里还有 N 条」 |
| `game/src/ui/panels/ledger.ts:82` | 注释里写着「日志上限 20 条」 |
| `game/src/ui/panels/ledger.test.ts:35-45` | 造 7 条 ⇒ `expect(rows).toHaveLength(5)`（**P974 就是这条**） |

## 四、怎么做（建议路线）

1. **P973**：在 `game/src/sim/calendar.ts` 加反算出口（建议签名，主窗会按它接线，**别改名**）：
   ```ts
   export interface CalendarDay { index: number; year: number; month: number; day: number }
   /** 绝对日 → { 第几年(1 起) / 月(1–12) / 日(1–30) }；与 dayIndex 互逆 */
   export function dayParts(absDay: number): CalendarDay
   ```
   要求：`dayParts(dayIndex(m, d))` 对 0 ≤ m ≤ 35、1 ≤ d ≤ 30 全域互逆（单测遍历 36×30=1080 组）；负数与超界给出**确定行为**（建议 `Math.floor` 折回并写测试，不要抛异常，因为老存档可能有脏数据）。
2. **P972**：账本页「街上听来的」这一节加「让位」历史：`s.events.log` 里 `result.includes("让位")` 的那些行，**跨天也在**（它本来就一直在 `log` 里，P972 的病只是当日那句在打烊单上会消失）。判据：造 3 天前 + 今天各一条让位 ⇒ 账本两条都在，且**今天那条标注「今天」**。日期用 P973 的反算写成「M 月 D 日」。
3. **P974**：`ledger.test.ts` 那条改形状 —— `shown = 5` 的**收起态仍是 5 行**，但断言改成「≤ 5 且 = 收起上限」+「提示行存在且写明还剩几条」，不要写死魔法数 5 之外的语义。若你顺手做了展开态，再补一条「展开后行数 = 全部」。
4. **给主窗留的接口（只声明，不接线）**：`ledger.ts` 里导出
   ```ts
   /** 只读：账本日志区现在是展开还是收起（主窗把它并进 panels.ts 的缓存键） */
   export function ledgerMoreShown(): boolean
   /** 切换展开/收起（主窗从 dispatch 的 data-act="ledgermore" 调它） */
   export function toggleLedgerMore(): void
   ```
   展开态下：行数 = 全部（上限 20），提示行改成 `data-evlog-more data-act="ledgermore"` 且文字变成「收起（只留最近 5 条）」。**按钮的点击由主窗接**，你只负责属性与渲染。展开态存哪儿自定（模块级变量即可，**不要进存档**），但必须让 `ledgerMoreShown()` 读得到。

## 五、文件所有权（越界即失败）

**只许改**
- `game/src/sim/calendar.ts`
- `game/src/sim/calendar.test.ts`（若不存在就新建）
- `game/src/ui/panels/ledger.ts`
- `game/src/ui/panels/ledger.test.ts`
- 新建 `game/tools/mb25d.test.ts`
- 新建 `tools/gate/mb25d_probe.py`
- 新建 `docs/日历反算与账本历史MB25′-2026-12-11.md`
- 新建证据目录 `game/data/evidence/mb25d-2026-12-11/`

**禁碰**：`game/src/ui/panels.ts`、`game/src/ui/panels/dispatch.ts`、`game/src/main.ts`、`game/src/ui/hud*.ts|css`、`game/src/sim/**`（**除 `calendar.ts` 之外一行都不许动**）、`docs/ACCEPTANCE.md`、`.junshi/ledger.md`。

## 六、硬约束

1. **不 commit、不 push、不 build、不跑** `eye_gate` / `ai_gate` / `playthrough_gate` / `framediff_probe` / `deploy` / `probe:standin`。
2. 端口 **4251**，跑完自己关；**不许杀 4346**。
3. 加了反向函数**不能改任何现有行为**：`dayIndex` 一个字节都不许动（四种子必须逐位不变）。
4. 探针带判别力（把反算注成错的 `+1` ⇒ 必须红）。
5. 交付附两个探针读数：`node D:/项目/skill/_eval/session_discipline_probe.mjs --days 0` 与 `node D:/项目/skill/_eval/plugin_doctor.mjs`。

## 七、必跑命令

```powershell
cd D:\项目\REA\REA\重构\老友粉店\.agents\worktrees\fork55\game
npx tsc --noEmit
npx vitest run --no-file-parallelism tools/mb25d.test.ts src/sim/calendar.test.ts src/ui/panels/ledger.test.ts
Start-Process npx.cmd -ArgumentList 'vite','preview','--port','4251','--strictPort'
cd ..
$env:PYTHONPATH='tools\gate'; python -X utf8 tools/gate/mb25d_probe.py --url http://localhost:4251/
```

## 八、坑

- 面板按页签缓存 HTML（`keys[current] !== key` 才重画）——展开态若没进 key，点了不重画；**主窗会把 `ledgerMoreShown()` 并进 key**，你只要保证它读得到。
- 375 宽页签条要横向滚，Playwright 判「不可见」会超时 ⇒ 探针里用 DOM `click()` 或先滚到可见。
- `python -X utf8 -c "…中文…"` 必坏 ⇒ 落 `game/.tmp_*.py`。
- `Set-Content -Encoding utf8` 会加 BOM ⇒ 用 `edit`/`write`。
- preview 只听 IPv6 ⇒ `http://localhost:PORT/`。
- 你上一批把 P959 判成「做不了」，理由成立；这一批**只做反算函数**，不要顺手去改 `dayNote.ts`（那是 W2 的文件）。

## 九、九格交付

1. 改了哪些文件 + 字节数（前后）
2. 单测：`calendar.test.ts` 例数（含 1080 组遍历）+ `ledger.test.ts` 改动点 + `mb25d.test.ts` 例数
3. 探针 `tools/gate/mb25d_probe.py` 全 true + 判别力条数
4. 证据清单（账本两天的让位各一张、跨年日期一张）
5. 文档 `docs/日历反算与账本历史MB25′-2026-12-11.md`
6. 读数表：`dayParts` 与 `dayIndex` 互逆的抽样表（至少 6 组，含跨年与 12 月末）
7. 判据表：每条缺口 → `probe 项名 = true`
8. **新缺口号段：P983–P985**
9. 复现命令

## 十、验收口径

- `tsc` 0、单测全过、探针全 true 且至少一条判别力
- `dayIndex` 与 `dayParts` 全域互逆；`dayIndex` 自身行为零变化（四种子逐位不变，主窗验）
- 账本：今天与 3 天前的让位都能读到；`ledgerMoreShown()` / `toggleLedgerMore()` 已导出且能被探针调到
- 改动面只在本文件所有权内（主窗会 `git show --name-only` 数）
