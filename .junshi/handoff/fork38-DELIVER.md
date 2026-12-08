# 批 MB17′（副窗 · fork38）交付摘要

分支 `batch/event-census` · worktree `.agents/worktrees/fork38` · 起点 `2880cbd` · 只做 P852。

## 心跳（主窗 `dispatch_watch.py` 看本文件 mtime）

- 18:33 开工；读任务书 `fork38.md`、确认 worktree 干净、无 `game/dist`
- 18:34 写好 `tools/gate/event_census.py`（纯读 + `--file/--json/--quiet`），跑通：全表 **83 条**（`events.ts` 32 + `events-more.ts` 51），min 20 / 中位 31 / max **73**（`standard`）
- 18:35 复现主窗口径：只扫 `events.ts` = 32 条 / min 25 / 中位 **41.0** / max 73（任务书写 44，差 3 字 ⇒ P871）
- 18:36 写好 `tools/gate/mb17b_probe.py`（19 条）
- 18:37 首跑 17/18：`close_btn_tap_floor` 红 —— 实测 43.9965×43.9965，硬写 `>=44` 假红
- 18:38 诊断真因：320 上引导卡（`z-index:72`）盖住事件弹窗关叉（`z-index:50`），中心点命中 `.guide` ⇒ **P870**；判据改成「被 `.guide` 挡=已知、被别的挡=红」，几何读数在关掉引导卡之后量；44 加 0.6 亚像素容差
- 18:40 探针 **19/19 true**；`game/tools/mb17b.test.ts` 4 例全过；`tsc --noEmit` 0
- 18:42 取证与文档写完（开罗 `ev_message` 20 行：日文最长 29 / 英文最长 63，无「事件正文」这一层）

## 九格

### 1. 做了什么
- 新建 `tools/gate/event_census.py`：纯读 `events.ts` + `events-more.ts`，按字段正则切条，输出每条 `id/title/bodyChars/choices/longestLabel` + 分布（min/中位/max/均值/七档直方图）+ `--json`；`--file` 可换单文件，`--quiet` 给别的脚本抠。
- 新建 `tools/gate/mb17b_probe.py`（19 条）：普查 6 条 + 320×640 运行时 8 条 + 判别力 4 条 + `no_pageerror`。
- 新建 `game/tools/mb17b.test.ts`（4 例）。
- 新建文档 `docs/事件正文普查MB17′-2026-12-08.md`（十一节）。
- **没有改任何产品代码**（`game/src/**` 零改动）。

### 2. 读数
- 全表 **83 条**：min 20 / 中位 31 / max **73** / 均值 34.5；直方图 1–30:39、31–40:28、41–50:5、51–60:5、61–70:4、71–80:2、81+:0。
- 32 条口径（只 `events.ts`）：min 25 / 中位 **41.0** / max 73。
- 最长五条：`standard` 73 / `wuming_orange` 72 / `kaihai` 68 / `cane_season` 67 / `suan_ye_stall` 65。
- 320×640 真实最长那条：正文 sh/ch **181/181**（不需滚）、正文底 324.4 ≤ 盒底 **479.1**、盒 160.9–479.1 / 视口 640、关叉 **44.00×44.00** 命中、两个选项 351–399 / 403–447 命中、`.evtnote` 可见、页面错 0。

### 3. 判据表
见文档第七节（19 条 + 4 例结构测试），全 true。

### 4. 判别力（真注入，改前/改后）
- 注入 900 句：73 字时 sh **181** / ch 181（不需滚）→ 28,800 字时 sh **61,748** / ch **707**，`scrollTop` 61,041 = max，滚到底正文底 470.3 ≤ 625.0。
- 摘掉 `max-height`：盒 **160.9–479.1** → **−16,942.3 – 17,582.3**（视口 640）⇒ 越界 True。

### 5. 没做什么
- 没改产品代码（P870 只记不做）；没量 375/393/1440 的真实最长（P873）；没造 ≥200 字真实事件（P874）；没碰 `.evtnote` 长正文场景（P875）。

### 6. 新缺口
**P870**（引导卡盖住事件关叉，320）· **P871**（中位口径 41 vs 44）· **P872**（普查只认单行 `body`）· **P873**（只量 320 一档）· **P874**（真实数据永不滚 ⇒ 滚动路径只被假样本覆盖）· **P875**（`.evtnote` 长正文下没量）· **P876**（`choices` 数是数 `label:` 次数）。

### 7. 复现命令
```
python -X utf8 tools\gate\event_census.py
python -X utf8 tools\gate\event_census.py --file game\src\data\events.ts --quiet
cd game; npx vite --port 4247 --strictPort      # 另开
python -X utf8 tools\gate\mb17b_probe.py --url http://localhost:4247/
cd game; npx vitest run tools/mb17b.test.ts; npx tsc --noEmit
```

### 8. 文件清单
新增：`tools/gate/event_census.py`（11,057 B）· `tools/gate/mb17b_probe.py` · `game/tools/mb17b.test.ts` · `docs/事件正文普查MB17′-2026-12-08.md` · `game/data/evidence/mb17b-2026-12-08/{census.json,probe/probe.json,probe/long-320x640.png,probe/long-320x640-injected.png,probe/no-maxheight-overflow.png}` · 本文件。

### 9. commit
见本文件最后一行（`git log --oneline -1`）。

commit **4917bc0**（	est(gate): batch MB17' - event body census and 320x640 real longest reading (P852)，未 push）。
