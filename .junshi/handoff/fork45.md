# fork45 · 批 MB21′ 副窗2：选位做深（P901 / P902 / P903 / P904）

你在 `D:\项目\REA\REA\重构\老友粉店\.agents\worktrees\fork45`（分支 `batch/fixture-deep`，起点 `1c8599c`）里干活。
**主窗口**（`lead`）在做 P896 / P897 / P898 / P900 / P907；**副窗1** 在做营业期动作（P899/P905/P906/P908/P909/P910）；**副窗3** 做新闻与后续事件（P911–P915）。

# 开工三读（不做这三步就动手 = 违规）
1. `D:\项目\REA\REA\重构\老友粉店\AGENTS.md`
2. `D:\项目\REA\REA\重构\老友粉店\docs\ACCEPTANCE.md`（只看 §三 当期数字与 §五 还剩什么）
3. `D:\项目\REA\REA\重构\老友粉店\.junshi\ledger.md` 末三行
再 `skill` 加载 **`game-ui-ux`**（本窗动界面）与 **`laoyoufen-batch`**（批次协议）。

## 一、四条缺口原文（`docs/ACCEPTANCE.md` §五）

- **P901**：选位只覆盖三件，96 格里其余摆设仍不能动。判据：至少再给两件（雨棚 / 灯笼）可选位。
- **P902**：选位加成是固定 ±4%，不随店面大小、客流强度、段位变化。判据：加成随 `venue.expansion` 或段位缩放。备注：会改四种子与门槛。
- **P903**：选错位只能再点一次，没有「按中间摆」一键回默认。判据：面板给回默认动作且有探针。
- **P904**：手册 / 图鉴里没有「三件摆在哪」这一页。判据：`manual` 增加一页并有探针。

## 二、现状锚点（主窗实测）

- `game/src/data/slots.ts`（12,312 B）：`FixtureId = "sign" | "wok" | "prep"`；`FixturePos { id, name, short, side, x, y, attractPct, patiencePct, note }`；`FIXTURES`（三件 × 三位：招牌 sign 正门(4,7)/巷口(1,7)/街尾(10,7)；老灶 wok 居中(4,0)/靠门(0,0)/靠里(10,0)；案台 prep 中间(11,4)/门口(11,6)/贴灶(11,1)）；`FIXTURE_LINE_PCT = 0.02`（同边 +2%）；`fixtureById(id)` / `defaultFixturePos(id)`。
- 三件每件三个位子 `attractPct + patiencePct` 恒为 0 ⇒ **没动过手的玩家经济一格不变**（这条是老规矩，P902 的缩放也必须保住它）。
- `game/src/sim/slots.ts`（9,155 B）：`slotWant(state)`（`stove: stationCount(state,"wok")` / `table: min(12, venue.seats)` / `prep: equipment.bench` / `front: FRONT_GEAR ∩ gear`）、`fixturePlaced(state, id)`（没买就不占格不给加成）、`layoutOf` 里选位先落格（`pinnedCount` 计数，编号只发给没名字的灶）、`fixtureBonus(state)` 返回 `{ attractPct, patiencePct, line }`，两个出口 `1 + pct + fixtureBonus(...)`。
- 面板 `game/src/ui/panels/shop-sections-b.ts`：`layoutSec` 96 格（每格 `data-slot-cell data-x data-y`）+ 三行选位（`data-act="setfixture" data-id="sign|main"`，当前项带 `on`，`title` 用 `note`）+ 抬头 `data-fixture-summary`（「招牌在正门 · 老灶在居中那口 · 案台在摆在中间」）。
- 手册 `game/src/data/manual.ts`（187 行）：`interface ManualPage { id, title?, body, ... }`、`MANUAL_PAGES` 现 16 页（`m.traffic` / `m.wallet` / `m.seats` / `m.serve` / `m.taste` / `m.topping` / `m.favor` …）。
- 设置里 `keys.shop` 已含 `fixtures`（批 MB20′ 补的），**再加状态字段必须同步 key**。

## 三、判据

1. **P901**：`FIXTURES` 至少 **5 件**（新增「雨棚 awning」「灯笼 lantern」），每件 **3** 个位子，每件三位总和恒 0；新两件也必须「没买不占格」（走 `slotWant` + `fixturePlaced`）；96 格里能看到它们的格子被标成对应名字。
2. **P902**：加成随店面缩放：建议 `scale = 1 + 0.02 * (venue.expansion)` 之类，**但必须写清为什么是这个式子**，并且：
   - 未选位（默认中间）仍然是 **0**；
   - 每件三位在任意 expansion 下总和仍恒 0；
   - `mb21c_probe` 有一条判据：`expansion=0` 与 `expansion=4` 时同一选位的 `attractPct` 不同（真缩放）。
   - **四种子会变**，四行数字照贴，并写清「变是因为替身默认位仍是 0、所以理论上不变；若真变了，是谁在读缩放」。
3. **P903**：面板给「都按中间摆」一键（**不许新增 `main.ts` 动作**——用现有的 `setfixture` 按钮发三次，或加 `data-act="setfixture" data-id="sign|main"` 这类逐个回中；判据：`mb21c_probe` 点一下之后抬头回到三个「默认」词）。
4. **P904**：`manual` 增加一页（`m.fixtures`），正文写「三件摆设各三个位子、总和为 0、往门口换来客、往后头换耐心」，数字**从 `FIXTURES` 表里取**（不许手写）；探针断言这页存在且正文含占比与位子名。
5. 全窗通用：`tsc` 0；全量 vitest 全绿且用例数只增；新表/新出口必须有单测。

## 四、文件所有权（只许改这些）

- `game/src/data/slots.ts`
- `game/src/sim/slots.ts`
- `game/src/ui/panels/shop-sections-b.ts`
- `game/src/data/manual.ts`
- 新建：`game/tools/mb21c.test.ts`、`tools/gate/mb21c_probe.py`、`docs/选位做深MB21′-2026-12-09.md`、证据 `game/data/evidence/mb21c-2026-12-09/`、`.junshi/handoff/fork45-DELIVER.md`
- **禁碰**：`game/src/main.ts`、`game/src/ui/panels.ts`、`game/src/ui/panels/dispatch.ts`、`game/src/ui/hud.ts`、`game/src/ui/dayNote.ts`、`game/src/sim/customer.ts`、`game/src/sim/news.ts`、`game/src/data/news.ts`、`game/src/data/events*.ts`、`game/src/sim/events.ts`、`game/src/sim/standin.probe.ts`、`tools/gate/mb20*.py`、`docs/ACCEPTANCE.md`、`.junshi/ledger.md`、`deploy/**`

## 五、硬约束

- 只做这四条；`sim/slots.ts` 的既有出口名字不许改（别的窗与老探针都在用）。
- 不许跑 build / eye / ai / playthrough / framediff / 四种子全跑（主窗统一跑）。
- dev server 只用 **4249**（`npx vite --port 4249 --strictPort`）。**不许杀 4246 / 4247 / 4346 / 4250。**
- 不许 commit / push；不许在主检出里改任何文件。
- 新缺口号段 **P926–P930**。

## 六、必跑命令

```powershell
cd D:\项目\REA\REA\重构\老友粉店\.agents\worktrees\fork45\game
npx tsc --noEmit
npx vitest run --no-file-parallelism tools/mb21c.test.ts src/sim/slots.test.ts tools/mb20.test.ts
npx vite --port 4249 --strictPort        # 另开
cd ..
python -X utf8 tools/gate/mb21c_probe.py --url http://localhost:4249/   # 自己实现，全 true
```

## 七、这台机器的坑

1. `python -X utf8 -c "…中文…"` 必坏 ⇒ 落 `.tmp_*.py`。
2. 补丁脚本插反（`anchor + block` 是插在后面）会把块插两遍 —— 批 MB20′ 真踩过，`slots.ts` 一度 7,846 → 16,128 B。**先 `assert s.count(old) == 1`**。
3. 面板缓存键漏字段已踩 21 次。
4. 96 格 DOM 属性是 `data-slot-cell data-x data-y`（批 MB20′ 加的），别用 `data-pos`（不存在）。
5. `FIXTURES` 数组结尾是 `] as const;`，正则别写成 `];`。
6. 中文排序按 UTF-16 码位（招 < 案 < 老），断言别按拼音想。

## 八、交付九格

1. 本窗 commit hash
2. 四条逐条：做完 / 没做完 + 一句为什么
3. `FIXTURES` 新表（件 × 位 × 两轴百分比 × 总和是否 0）
4. `tsc` 读数、`mb21c.test.ts` 例数、`mb21c_probe.py` 条数与真假
5. 四种子四行（**预期不变**，若变了说清谁在读缩放）
6. 判别力：至少两条「改坏 ⇒ 变红」实测
7. 新缺口（P926–P930）
8. 手册新页的正文（贴原文）
9. 一句话：玩家现在能在店里「摆」什么
