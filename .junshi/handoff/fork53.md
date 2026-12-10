# fork53 · 批 MB24′ 任务书（副窗3）：账本页「街上听来的」两条

## 零、开工三读（不做就动手 = 违规）

1. `D:\项目\REA\REA\重构\老友粉店\AGENTS.md`
2. `docs/ACCEPTANCE.md` 第五节里 **P958 / P959** 两行
3. `.junshi/ledger.md` **末三行**（行 217 是批 MB23′）

## 一、两条缺口的原文

| 编号 | 原文 | 判据 |
| --- | --- | --- |
| **P958** | 账本只列最近 5 条，日志里最多还有 15 条（`EVENT_LOG_LIMIT = 20`）没入口 | 那一段能展开 / 翻页，或明写「只留最近 5 条」并给总量 |
| **P959** | 行首「第 N 天」跨年以后读不出是哪个月 | 同时给「第 X 年 Y 月」或「M 月 D 日」 |

## 二、现状（批 MB23′ 交付）

- `game/src/ui/panels/ledger.ts`：`:50` 附近渲染「街上听来的」（读 `state.events.log`，倒序最多 5 条），`:66` 有截断/空态。
- `game/src/ui/panels.ts:357` 的账本 key 已包含 `(s.events.log ?? []).map(r => …)`。
- 日志上限 `EVENT_LOG_LIMIT = 20`（`game/src/sim/events.ts`）；`dismissEvent`（让位）也写日志。
- 批 MB23′ 探针 `tools/gate/mb23d_probe.py` 9/9，**别改它的判据**（它数的是「有这一段 + 有让位行」）。

## 三、两件怎么做

### P958：要么能展开，要么说清只有 5 条
- **首选**：默认列 5 条，下面一行「还有 N 条 · 展开」（`N = log.length - 5`，为 0 时不显示）；点一下展开到全部（最多 20）。展开状态放**本面板内**（局部变量或 `PanelState`），不要新增存档字段。
- 次选：明写「只留最近 5 条（共 N 条在卷宗里）」——**没有交互也能过判据**，但要写清为什么不做展开。
- 判据：`log.length = 12` 时，展开后**第 6 条可见**；折叠时那一行写「还有 7 条」；`log.length = 3` 时那一行消失。
- 坑：**面板缓存键**。若新增「展开状态」，它必须进 `panels.ts` 的 key（已踩 21 次），否则点了不重画。

### P959：日期要有绝对口径
- 行首现在是「第 N 天」。判据允许两种：**「第 X 年 Y 月」** 或 **「M 月 D 日」**。选一种，**别两种都写**（一行放不下）。
- 先 `grep` 已有日历函数（`absDay` / `dayToDate` / `MONTH_DAYS` / `formatDate` 之类）；**禁止自己造第二套日历**。
- 判据：有一条日志落在第 400 天（跨年），单测断言它显示的年月/月日正确；跨年在闰年边界（第 366 天）也要有断言。
- 若日历函数不存在，**记成新缺口**并只做 P958，把「日期口径要拍板」写进诚实声明 —— 不许自己发明月份长度。

## 四、文件所有权（只许动这些）

| 允许 | 说明 |
| --- | --- |
| `game/src/ui/panels/ledger.ts` | 主要改动 |
| `game/src/ui/panels.ts` | **只许**在账本 key 里加展开状态那一段（别动别的面板） |
| `game/tools/ledger.test.ts` | 加用例（既有断言不许删） |
| `game/tools/mb24d.test.ts` | 新建 |
| `tools/gate/mb24d_probe.py` | 新建（运行时：账本页截图 + 读数） |
| `docs/账本日志展开MB24′-2026-12-10.md` | 新建 |
| `game/data/evidence/mb24d-2026-12-10/` | 截图与 json |
| `.junshi/handoff/fork53-DELIVER.md` | 交付摘要 |

**禁碰**：`game/src/sim/**` · `game/src/data/**` · `game/src/ui/dayNote.ts` · `game/src/ui/guide.ts` · `game/src/ui/guide.css` · `game/src/ui/type-scale.css` · `game/src/ui/hud.responsive.css` · `game/src/ui/phoneDock.ts` · `game/src/main.ts` · `game/src/ui/panels/` 下除 `ledger.ts` 的任何文件 · `docs/ACCEPTANCE.md` · `.junshi/ledger.md` · `deploy/**` · `tools/gate/mb24_probe.py`。

## 五、硬约束

1. **一行模拟/数值都不许改**；只改显示与展开。
2. 不许跑 build / eye / ai / playthrough / framediff / deploy / 替身。
3. 端口只用 **4247**；4346 是主窗 preview，不许杀（可只读访问）。
4. 不许 commit / push。
5. 新缺口编号从 **P973** 起（P963–P972 已被别窗占）。
6. `npx tsc --noEmit` 必须 0；`npx vitest run --no-file-parallelism tools/ledger.test.ts tools/mb24d.test.ts` 全绿。

## 六、必跑命令

```powershell
cd D:\项目\REA\REA\重构\老友粉店\game
npx tsc --noEmit
npx vitest run --no-file-parallelism tools/ledger.test.ts tools/mb24d.test.ts
cd ..
$env:PYTHONPATH='tools\gate'
python -X utf8 tools/gate/mb24d_probe.py --url http://localhost:4346/
```

## 七、这台机器的坑

1. `python -X utf8 -c "…中文…"` 必坏 ⇒ 落 `game/.tmp_*.py`。
2. `Set-Content -Encoding utf8` 加 BOM ⇒ 用 `edit` / `write`。
3. **面板缓存键漏字段 21 次**：加状态就同步 key（这是本窗最容易翻车的地方）。
4. 账本页在舞台坐标系里（吃 `transform: scale()`），尺寸用舞台 px；屏幕判据要乘 `--stage-scale`。
5. `vitest` 并行会假红 ⇒ 一律 `--no-file-parallelism`。
6. Windows 上 dev server 跑着时别原子替换 `game/` 里的文件（`EBUSY`）。
7. 文案不许出现别的作品名（`copy_gate`）。

## 八、交付九格

1. 改前读数（5 条 / 12 条时的可见条数与总高）
2. 改后读数（同表，含「还有 N 条」那一行的文案）
3. 判别力：把展开去掉 ⇒ 判据红；把日期改回「第 N 天」⇒ 跨年用例红
4. 单测与探针条数
5. 改了哪些文件（字节数，尤其 `panels.ts` 只加了几行）
6. 新缺口 P973–P975
7. 诚实声明（若日历函数不存在，说明只做了哪一半）
8. 一句话结论（P958/P959 各算不算解掉）
9. 截图路径

## 九、验收怎么算过

- 12 条日志：折叠时「还有 7 条」、展开后第 6 条可见、3 条时那行消失；
- 跨年第 400 天的日期口径正确且有单测；
- `tsc 0` + 两份测试全绿 + `mb24d_probe` 全 true；
- 主窗合并后 `mb23d_probe` 仍 9/9（旧判据不许坏）。
