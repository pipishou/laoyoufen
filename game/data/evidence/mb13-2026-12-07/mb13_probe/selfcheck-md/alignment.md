# 开罗拉面店 46 张表 ↔ 本作对照（自动生成）

> 由 `tools/gate/selfcheck_kuailuo.py` 生成，映射表在 `tools/gate/kuailuo_map.json`；结论分布：**有 25 / 部分 16 / 刻意不做 6 / 缺 0**（共 47 行）。
> 数字是脚本现算的（字节 / 行 / `export`），表里只存路径。

| 开罗表 | 原表行数 | 是什么 | 结论 | 本作模块（行数 / 导出） | 说明 |
| --- | --- | --- | --- | --- | --- |
| `text` | 1173 | 全部界面文本 | 部分 | `src/data/dish-name.ts`（115 / 9）、`src/data/market.ts`（266 / 7）、`src/data/talk.ts`（416 / 7） | 文案分散在 data/*，没有单一大表；数量少于原表但不影响玩法 |
| `fixevent` | 500 | 固定条件事件 | 部分 | `src/data/events.ts`（988 / 7）、`src/data/events-more.ts`（602 / 1）、`src/sim/events.ts`（212 / 12） | 本作 40+ 条手写事件，原表 500 条是 26 年长线内容 |
| `talk` | 244 | 对白脚本 | 部分 | `src/data/talk.ts`（416 / 7）、`src/data/talk-kinds.ts`（67 / 5）、`src/sim/talk.ts`（94 / 4） | 顾客一句话 + AI 七落点，无长对白 |
| `mapchip` | 218 | 城镇地图图块 | 刻意不做 | `src/data/map.ts`（130 / 12）、`src/sim/map.ts`（101 / 6） | 16×16 小地图纯展示，明确不做可走地图 |
| `casket` | 14×227 | 陈设组合大表 | 部分 | `src/data/slots.ts`（266 / 18）、`src/sim/slots.ts`（236 / 13） | 槽位 + 组合简化成 96 格，不再是 227 列全组合 |
| `enemy_store` | 115 | 对手店 | 部分 | `src/data/rivals.ts`（363 / 14）、`src/sim/rivals.ts`（285 / 16） | 8 家对手店（带招牌菜） |
| `clerk` | 114 | 店员候选 | 部分 | `src/data/staff.ts`（107 / 14）、`src/sim/staff.ts`（319 / 18） | 12 名店员 |
| `investment` | 111 | 街区投资 | 部分 | `src/data/invest.ts`（445 / 9）、`src/sim/invest.ts`（383 / 26） | 12 件投资物 |
| `balloon` | 102 | 气泡对话 | 刻意不做 | — | 用 toast 提示代替气泡层（移动端 toast 不挡操作） |
| `customer` | 90 | 顾客原型 | 部分 | `src/data/customers.ts`（100 / 11）、`src/data/guest-tier.ts`（81 / 6）、`src/sim/customer.ts`（947 / 21） | 24 类顾客 + 常客分档 |
| `rally` | 54 | 赛事场次 | 有 | `src/data/rally.ts`（102 / 6）、`src/sim/rally.ts`（143 / 8）、`src/data/tourneys.ts`（363 / 10） | 14 场赛事 + 集市场次 |
| `ramen_skill` | 45 | 拉面技能 | 有 | `src/data/skill.ts`（224 / 10）、`src/sim/skill.ts`（169 / 17） | 技法树（含 node 消耗与解锁） |
| `itemdata` | 44 | 道具 | 刻意不做 | `src/data/favor.ts`（113 / 10）、`src/sim/favor.ts`（150 / 11） | 不做独立道具层，人情三样落在既有系统上 |
| `topping` | 44 | 浇头 | 有 | `src/data/mains.ts`（233 / 16）、`src/data/sides.ts`（321 / 18）、`src/sim/mains.ts`（90 / 10） | 主料 10 + 浇头 35 |
| `soupmaterial` | 41 | 汤料 | 部分 | `src/data/soupbase.ts`（173 / 12）、`src/data/ingredients.ts`（364 / 11） | 8 个汤参数滑块，无材料分级 |
| `trophy` | 39 | 成就 | 有 | `src/data/trophies.ts`（422 / 9）、`src/sim/trophies.ts`（160 / 12） | 30 条成就 |
| `topping_combo` | 38 | 配料组合 | 有 | `src/data/pairing.ts`（359 / 7）、`src/sim/pairing.ts`（128 / 14） | 相容 / 相冲矩阵 |
| `build_combo` | 38 | 摆件组合 | 有 | `src/data/combo.ts`（132 / 7）、`src/sim/combo.ts`（112 / 8） | 8 组摆件搭配 |
| `storeparts` | 34 | 店内构件 | 部分 | `src/data/style.ts`（150 / 10）、`src/sim/style.ts`（116 / 12） | 与店面风格合并成一套 |
| `store_data` | 30 | 店铺种类 | 有 | `src/data/branches.ts`（145 / 13）、`src/sim/branches.ts`（258 / 16）、`src/data/expansion.ts`（97 / 5） | 主店 4 档扩建 + 四种分店 |
| `soupaffinity` | 28 | 汤底协同 | 有 | `src/data/flavor.ts`（238 / 8）、`src/sim/flavor.ts`（137 / 14） | 四轴风味 + 协同/冲撞 |
| `economy` | 26 | 经济事件 | 部分 | `src/data/events.ts`（988 / 7）、`src/data/money.ts`（159 / 7） | 钱包升降并进事件系统，无独立经济层 |
| `storeequip` | 24 | 店内设施 | 有 | `src/data/gear.ts`（246 / 13）、`src/data/equipment.ts`（132 / 15）、`src/sim/equipment.ts`（187 / 14） | 12 件设施 + 设备档 |
| `news` | 24 | 报纸 | 有 | `src/data/news.ts`（67 / 7）、`src/sim/news.ts`（134 / 9） | 把教学伪装成简讯 |
| `instant_soup` | 22 | 速食汤 | 有 | `src/data/pack.ts`（146 / 7）、`src/sim/pack.ts`（145 / 15） | 并入袋装线 |
| `clerk_skill` | 21 | 店员技能 | 有 | `src/data/staff-skill.ts`（384 / 20）、`src/sim/staff-grow.ts`（206 / 14） | 店员成长树 |
| `instant_noodles` | 20 | 袋装面 | 有 | `src/data/pack.ts`（146 / 7）、`src/sim/retail.ts`（212 / 20） | 袋装线 + 零售渠道 |
| `ev_message` | 20 | 事件播报 | 部分 | `src/data/events.ts`（988 / 7）、`src/ui/hud.ts`（1343 / 7） | 播报走 toast，模板不如原表多 |
| `noodlesmaterial` | 14 | 面粉/碱水 | 部分 | `src/data/noodles.ts`（120 / 9） | 七种粉型，无材料分级 |
| `rank` | 17 | 升级奖励线 | 有 | `src/data/perk.ts`（273 / 14）、`src/data/unlocks.ts`（171 / 4） | 11 段奖励 |
| `region` | 7 | 区域 | 部分 | `src/data/nanning.ts`（204 / 18）、`src/data/streets.ts`（193 / 8） | 12 区县（更多）但不可走 |
| `hidearea` | 14 | 隐藏区 | 刻意不做 | — | 不做可走地图 ⇒ 无隐藏区 |
| `grade_review` | 11 | 评段 | 有 | `src/sim/grade.ts`（138 / 8）、`src/data/grades.ts`（148 / 12） | 11 级评定（费用/门槛/奖励） |
| `finishskill` | 11 | 收尾技能 | 有 | `src/data/skill.ts`（224 / 10） | 并入技法树 |
| `boiltime` | 9 | 煮制时间系数 | 有 | `src/sim/noodles.ts`（166 / 16） | 粉型 × 工序时间 |
| `topics` | 9 | 提示词条 | 有 | `src/data/manual.ts`（188 / 6）、`src/data/notebook.ts`（172 / 9） | 手册 + 手记 |
| `ramencalc` | 8 | 配方公式 | 有 | `src/data/ramen-calc.ts`（126 / 3） | 味/鲜/汤/韧 四轴打分 |
| `storepattern` | 6 | 店面风格 | 有 | `src/data/style.ts`（150 / 10） | 并入 style |
| `bowl` | 5 | 碗/器皿 | 有 | `src/data/bowl.ts`（202 / 9）、`src/sim/bowl.ts`（138 / 13） | 各 boost 一轴 |
| `custom` | 4×5 | 研究改良 | 有 | `src/data/custom.ts`（187 / 14）、`src/sim/custom.ts`（173 / 10） | 四类 × 五级 |
| `eat_comment` | 4×9 | 吃完评语 | 部分 | `src/data/talk.ts`（416 / 7）、`src/data/dish-name.ts`（115 / 9） | 五档评语，少于 4×9 |
| `compatibility` | 12 | 兼容矩阵 | 有 | `src/data/flavor.ts`（238 / 8） | 并入 flavor 的相冲表 |
| `contest` | 3 | 赛事评分 | 有 | `src/data/contest.ts`（150 / 12）、`src/sim/contest.ts`（220 / 9） | 三种评分口径 |
| `softkey` | 63 | 软键 | 部分 | `src/ui/setup.css`（271 / 0）、`src/ui/hud.ts`（1343 / 7） | 键位不同（触屏 + 键盘），不是抄软键盘 |
| `help` | 1 | 帮助文字 | 有 | `src/data/manual.ts`（188 / 6）、`src/ui/guide.ts`（289 / 3） | 手册 + 五步引导 |
| `master` | 0 | 空表 | 刻意不做 | — | 原表为空，无需对应 |
| `review` | 0 | 空表 | 刻意不做 | — | 原表为空，无需对应 |
