| 开罗表 | 行数 | 本作模块（行数 / 导出） | 判定 | 说明 |
| --- | --- | --- | --- | --- |
| `text` | 1173 | `dish-name.ts` 115 行 / 9 导出；`market.ts` 266 行 / 7 导出；`talk.ts` 416 行 / 7 导出 | 部分 | 文案分散在 data/*，没有单一大表；数量少于原表但不影响玩法 |
| `fixevent` | 500 | `events.ts` 988 行 / 7 导出；`events-more.ts` 602 行 / 1 导出；`events.ts` 212 行 / 12 导出 | 部分 | 本作 40+ 条手写事件，原表 500 条是 26 年长线内容 |
| `talk` | 244 | `talk.ts` 416 行 / 7 导出；`talk-kinds.ts` 67 行 / 5 导出；`talk.ts` 94 行 / 4 导出 | 部分 | 顾客一句话 + AI 七落点，无长对白 |
| `mapchip` | 218 | `map.ts` 130 行 / 12 导出；`map.ts` 101 行 / 6 导出 | 刻意不做 | 16×16 小地图纯展示，明确不做可走地图 |
| `casket` | 14×227 | `slots.ts` 266 行 / 18 导出；`slots.ts` 236 行 / 13 导出 | 部分 | 槽位 + 组合简化成 96 格，不再是 227 列全组合 |
| `enemy_store` | 115 | `rivals.ts` 363 行 / 14 导出；`rivals.ts` 285 行 / 16 导出 | 部分 | 8 家对手店（带招牌菜） |
| `clerk` | 114 | `staff.ts` 107 行 / 14 导出；`staff.ts` 319 行 / 18 导出 | 部分 | 12 名店员 |
| `investment` | 111 | `invest.ts` 445 行 / 9 导出；`invest.ts` 383 行 / 26 导出 | 部分 | 12 件投资物 |
| `balloon` | 102 | — | 刻意不做 | 用 toast 提示代替气泡层（移动端 toast 不挡操作） |
| `customer` | 90 | `customers.ts` 100 行 / 11 导出；`guest-tier.ts` 81 行 / 6 导出；`customer.ts` 947 行 / 21 导出 | 部分 | 24 类顾客 + 常客分档 |
| `rally` | 54 | `rally.ts` 102 行 / 6 导出；`rally.ts` 143 行 / 8 导出；`tourneys.ts` 363 行 / 10 导出 | 有 | 14 场赛事 + 集市场次 |
| `ramen_skill` | 45 | `skill.ts` 224 行 / 10 导出；`skill.ts` 169 行 / 17 导出 | 有 | 技法树（含 node 消耗与解锁） |
| `itemdata` | 44 | `favor.ts` 113 行 / 10 导出；`favor.ts` 150 行 / 11 导出 | 刻意不做 | 不做独立道具层，人情三样落在既有系统上 |
| `topping` | 44 | `mains.ts` 233 行 / 16 导出；`sides.ts` 321 行 / 18 导出；`mains.ts` 90 行 / 10 导出 | 有 | 主料 10 + 浇头 35 |
| `soupmaterial` | 41 | `soupbase.ts` 173 行 / 12 导出；`ingredients.ts` 364 行 / 11 导出 | 部分 | 8 个汤参数滑块，无材料分级 |
| `trophy` | 39 | `trophies.ts` 422 行 / 9 导出；`trophies.ts` 160 行 / 12 导出 | 有 | 30 条成就 |
| `topping_combo` | 38 | `pairing.ts` 359 行 / 7 导出；`pairing.ts` 128 行 / 14 导出 | 有 | 相容 / 相冲矩阵 |
| `build_combo` | 38 | `combo.ts` 132 行 / 7 导出；`combo.ts` 112 行 / 8 导出 | 有 | 8 组摆件搭配 |
| `storeparts` | 34 | `style.ts` 150 行 / 10 导出；`style.ts` 116 行 / 12 导出 | 部分 | 与店面风格合并成一套 |
| `store_data` | 30 | `branches.ts` 145 行 / 13 导出；`branches.ts` 258 行 / 16 导出；`expansion.ts` 97 行 / 5 导出 | 有 | 主店 4 档扩建 + 四种分店 |
| `soupaffinity` | 28 | `flavor.ts` 238 行 / 8 导出；`flavor.ts` 137 行 / 14 导出 | 有 | 四轴风味 + 协同/冲撞 |
| `economy` | 26 | `events.ts` 988 行 / 7 导出；`money.ts` 159 行 / 7 导出 | 部分 | 钱包升降并进事件系统，无独立经济层 |
| `storeequip` | 24 | `gear.ts` 246 行 / 13 导出；`equipment.ts` 132 行 / 15 导出；`equipment.ts` 187 行 / 14 导出 | 有 | 12 件设施 + 设备档 |
| `news` | 24 | `news.ts` 67 行 / 7 导出；`news.ts` 134 行 / 9 导出 | 有 | 把教学伪装成简讯 |
| `instant_soup` | 22 | `pack.ts` 146 行 / 7 导出；`pack.ts` 145 行 / 15 导出 | 有 | 并入袋装线 |
| `clerk_skill` | 21 | `staff-skill.ts` 384 行 / 20 导出；`staff-grow.ts` 206 行 / 14 导出 | 有 | 店员成长树 |
| `instant_noodles` | 20 | `pack.ts` 146 行 / 7 导出；`retail.ts` 212 行 / 20 导出 | 有 | 袋装线 + 零售渠道 |
| `ev_message` | 20 | `events.ts` 988 行 / 7 导出；`hud.ts` 1343 行 / 7 导出 | 部分 | 播报走 toast，模板不如原表多 |
| `noodlesmaterial` | 14 | `noodles.ts` 120 行 / 9 导出 | 部分 | 七种粉型，无材料分级 |
| `rank` | 17 | `perk.ts` 273 行 / 14 导出；`unlocks.ts` 171 行 / 4 导出 | 有 | 11 段奖励 |
| `region` | 7 | `nanning.ts` 204 行 / 18 导出；`streets.ts` 193 行 / 8 导出 | 部分 | 12 区县（更多）但不可走 |
| `hidearea` | 14 | — | 刻意不做 | 不做可走地图 ⇒ 无隐藏区 |
| `grade_review` | 11 | `grade.ts` 138 行 / 8 导出；`grades.ts` 148 行 / 12 导出 | 有 | 11 级评定（费用/门槛/奖励） |
| `finishskill` | 11 | `skill.ts` 224 行 / 10 导出 | 有 | 并入技法树 |
| `boiltime` | 9 | `noodles.ts` 166 行 / 16 导出 | 有 | 粉型 × 工序时间 |
| `topics` | 9 | `manual.ts` 188 行 / 6 导出；`notebook.ts` 172 行 / 9 导出 | 有 | 手册 + 手记 |
| `ramencalc` | 8 | `ramen-calc.ts` 126 行 / 3 导出 | 有 | 味/鲜/汤/韧 四轴打分 |
| `storepattern` | 6 | `style.ts` 150 行 / 10 导出 | 有 | 并入 style |
| `bowl` | 5 | `bowl.ts` 202 行 / 9 导出；`bowl.ts` 138 行 / 13 导出 | 有 | 各 boost 一轴 |
| `custom` | 4×5 | `custom.ts` 187 行 / 14 导出；`custom.ts` 173 行 / 10 导出 | 有 | 四类 × 五级 |
| `eat_comment` | 4×9 | `talk.ts` 416 行 / 7 导出；`dish-name.ts` 115 行 / 9 导出 | 部分 | 五档评语，少于 4×9 |
| `compatibility` | 12 | `flavor.ts` 238 行 / 8 导出 | 有 | 并入 flavor 的相冲表 |
| `contest` | 3 | `contest.ts` 150 行 / 12 导出；`contest.ts` 220 行 / 9 导出 | 有 | 三种评分口径 |
| `softkey` | 63 | `setup.css` 271 行 / 0 导出；`hud.ts` 1343 行 / 7 导出 | 部分 | 键位不同（触屏 + 键盘），不是抄软键盘 |
| `help` | 1 | `manual.ts` 188 行 / 6 导出；`guide.ts` 289 行 / 3 导出 | 有 | 手册 + 五步引导 |
| `master` | 0 | — | 刻意不做 | 原表为空，无需对应 |
| `review` | 0 | — | 刻意不做 | 原表为空，无需对应 |
