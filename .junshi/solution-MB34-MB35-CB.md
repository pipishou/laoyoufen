# 技术方案：C 组（现代像素）+ B 组（本土化三拍）合批

> 路由：形态=存量改造 ｜ 阶段=②b 技术方案 → ③开发 → ④测试（T1/T2/T3）｜ 加载 5 件（workflow / design / product / test 正文 + 本仓 AGENTS）｜ 预取经验：KB-03「每加一个判据先问『故意造假能过吗』」、陷阱 #19「门过宽则永远红、会被绕过」｜ 依据「使用聚鲸AI工作流，C+B一起做，做好测试和验收」
> 写于 2026-12-13，main = `d22a5305`。上一批（MB32′ 月结）已上线。

## 一、一句话

**同一批交付两组改动，但必须拆成两个变因分开验收**：C 组（像素工程 + 评分表化）是**纯重构**，判据是「四种子逐位不变、界面读数不变」；B1（三拍做粉）是**玩法增量**，判据是「四种子必须变，且逐格能解释」。混在一次跑里，四种子一动就分不清是谁动的——那是验收事故，不是效率。

| 变因 | 批号 | 树 | 四种子 | 谁做 |
| --- | --- | --- | --- | --- |
| **C组**：C2 圆角清零 / C3 图标整数化 / C4 调色板单一真源 / B6 评分表化 + C1 决策卡 | **MB34′** | fork51 | **逐位不变**（121817/157120/152490/119529） | 副窗1 |
| **B1**：三拍做粉（煸→炒 5–6 秒→煮） | **MB35′** | fork52 | **必须变**，预先声明 + 逐格归因 | 副窗2（新开） |

依赖：B1 要接 `scoreOf()` 的输入位，而 B6 把评分系数搬进表——所以 **B1 先在 fork52 写「不碰 score.ts」的部分**（三拍的状态机、计时、单测、探针骨架），MB34′ 合入后再 rebase 接表。

## 二、C 组现状读数（本方案实测，不是估）

| 项 | 实测 | 判据源位置 |
| --- | --- | --- |
| `border-radius` | **19 处**：`ui/hud.css` 18 + `ui/pixel.css` 1 | `Select-String -Path game\src\ui\*.css -Pattern 'border-radius'` |
| 渐变 | **4 处**：`hud.css` 3 + `setup.css` 1 | 同上 `-Pattern 'linear-gradient\|radial-gradient'` |
| `shape-rendering` | `pixel.css:89` `crispEdges`（合规）、`pixel.css:150` **`auto`**（C3 要清） | `game/src/ui/pixel.css` |
| 两套调色板 | `render/palette.ts` 16 色（760 B，`VIEW_W=512 / VIEW_H=384 / PIXEL_SCALE=2`）；`ui/palette.ts` 12 色（2092 B，含 `PX=4`、`FONT_SIZE`）| 两文件都读过 |
| **色值冲突** | `ink` `#3b2b1d`(render) vs `#2f2118`(ui)；`wood` `#8a5a3b` vs `#8a6f52`；`paper` `#fff8e6`(render) vs ui 的 `paper=#fffdf6`／`paper2=#fff8e6`（**同名不同值、异名同值**） | 逐色表见 §三 |
| 竖屏舞台 | `stageSizeOf("portrait") = { w: 576, h: 1024 }`（9:16 零黑边，`viewport.test.ts:77`）；逻辑 512×384 ⇒ **576/512 = 1.125 非整数** | `game/src/ui/viewport.ts` |
| 评分入口 | `sim/dish.ts:63 scoreOf()` → `sim/score.ts:190 scoreRecipe()`；四维九档在 `data/tier.ts`（9 桶 + 36 句） | 五处调用 + `panels.ts:337` 缓存键 |

## 三、C1「整数缩放」：先拍板，不要偷着改

375×667 屏上要让 576 宽铺满，缩放必须 **0.651**。任何「整数倍」都只能取 **0.5**，那会左右各留 **87px** 黑边（23% 屏宽）——比现在的轻微插值更难看。所以 C1 不是「改个数字」，是产品取舍：

| 选项 | 做法 | 代价 | 好处 | 推荐 |
| --- | --- | --- | --- | --- |
| **A 记录现状 + 只清可清的** | 视口不动 576×1024；把「两级缩放」写进 `docs/24` 当**有意设计**（同 P1020 体例）；只做 `canvas` backing store 按 `devicePixelRatio` 取整这一件可测的事 | 视觉不变（本来也没人抱怨） | 零风险、不动五视口与 all 探针；欠账明写 | ✅ **本批采用** |
| B 竖屏舞台改 384×683 | 375/384≈0.977 ⇒ 缩放≈1，几乎真像素 | 5 视口 + `mb27/mb28/mb30` 全系列读数重测、`eye_gate` stamp 重拍、framediff 基准重存；`phoneDock/panels` 全部要重排 | 工程上「真像素」 | 留 MB40′ 的 C5 决策，本批不做 |
| C 只做 backing store | 同 A 的第二步，但不写文档 | 欠账继续隐形 | 改动最小 | 不足，A 已含 |

**本批判据（C1）**：`docs/24` 有「两级缩放」条目 + `pixel_probe.py` 断言 `canvas.width / canvas.clientWidth` 与 `devicePixelRatio` 的关系恒为整数或 1/整数；**5 视口截图与 `--stage-scale` 读数一字不变**。

## 四、C4 调色板单一真源：谁是真源、冲突怎么裁

真源 = `render/palette.ts`（它自己首行就写着「美术规范 §14.2：16 色板」，且 canvas 用它）。

`ui/palette.ts` 的 12 个 key 全部改成**引用真源**，冲突按下表裁（**颜色会变，这是有意的**，必须进 framediff 基准与 eye stamp）：

| ui key | 现值 | 改为（render 真源） | 变化 |
| --- | --- | --- | --- |
| ink | `#2f2118` | `ink` `#3b2b1d` | 深褐更暖，正文稍浅 |
| ink2 | `#5a4632` | `douchi` `#4a3324` | 更深 |
| wood | `#8a6f52` | `wood` `#8a5a3b` | 偏红 |
| sand | `#c9b28f` | `shadow` `#c3ad84` | 略灰 |
| cream | `#e8dcc4` | `paperDark` `#f5e9cc` | 更亮 |
| paper2 | `#fff8e6` | `paper` `#fff8e6` | 同值（改名） |
| paper | `#fffdf6` | `riceWhite` `#fdf6e3` | 略暖 |
| red | `#b5493a` | `brick` `#d05b4f` | 更亮 |
| orange | `#d97b52` | `warmOrange` `#f2a33c` | 更黄 |
| green | `#2f7d4f` | `bamboo` `#5fa34f` | 更亮 |
| gold | `#b8912f` | `mustard` `#ffc845` | 明黄 |
| blue | `#4a6f8a` | `sky` `#3f8bc9` | 更蓝 |

`render` 里 UI 未用的 4 色（`chili` `#c8442f`、`sourSauce` `#7fa650`、`porkOffal` `#e0a08a`、`concrete` `#b8b3a6`）先逐色 grep 引用；**未引用者标 `deprecated` 注释、不删**（P1043）。

**副作用**：`pixel.css` / `hud.css` 里若已写死色值，也要改 `var(--xxx)`——这条用 `pixel_probe` 的源码判据守（UI CSS 里形如 `#rrggbb` 的字面量命中数只许减不许增，基线记在探针里）。

## 五、B6 评分表化：搬什么、不搬什么

- **搬**：`sim/score.ts` 里四维的权重、封顶、档位边界 → 新建 `game/src/data/score-table.ts`，一行一维（`dim / weight / cap / bucketBounds`），`tier.ts` 的 9 桶边界也从这里取，消除两处各写一份。
- **不搬**：任何「加成相乘」的现算逻辑（`perkTaste`、`customCharm`、`ingredientXp`）留代码，表里只放常量。
- **不改行为**：判据＝四种子逐位不变 + `score.test`/`tier.test`/`score-dims.test` 全绿。表化后加一条单测：表里每维的桶边界必须**单调递增且 9 个**（防「故意造假」：把边界写成 8 个也能过旧测试）。

## 六、B1 三拍做粉（MB35′）：玩的是什么

照《非物质文化遗产 南宁老友粉制作技艺》（ICS 67.020，2024-12-24）：

| 拍 | 玩家要做的 | 成功窗口 | 失败档 |
| --- | --- | --- | --- |
| ①**煸** | 酸笋下锅煸干水分 | 火候条进入 60–90% 区间 → 干香 | 不足 → 水气重（味 −）；过头 → 焦（味 −−） |
| ②**炒** | 爆香 5–6 秒窗口 | 落点落在 5.0–6.0 秒 | 提前 → 没爆香（镬 −）；超时 → 焦苦（镬 −−、客人不满） |
| ③**煮** | 汤温 80–100℃，离火越久越掉档 | 出锅时汤温 ≥80℃ | <80℃ → 汤不滚（味降级） |

实现边界（写进任务书，不改就是不改）：
- 新增 `sim/beat.ts`：三拍状态机 `idle→blanch→stir→boil→done`，计时用**游戏内分钟**（不许用真实毫秒当判据，`DAY_MINUTES=120` 的口径不变）；
- 三拍结果产出一个 `BeatResult{ blanch:0|1|2, stir:0|1|2, boil:0|1|2 }` 存进 `state.beat`，**进 `scoreOf()` 作为输入位**（B6 表化后的入口）；
- **耗时要进 `stageMinutes`**（否则排队会炸，P1040）——一段三拍默认 6 分钟，可调常量放 `data/score-table.ts` 邻近的 `data/beat.ts`；
- 替身（`sim/standin.probe.ts`）必须会用三拍，否则四种子「不变」＝系统是死的（这条是判据，不是建议）。

**四种子必变**是预先声明的：要给出「变在哪格、为什么」的逐格解释；若四种子**逐位不变**，说明三拍没进模拟——直接判失败，不判通过。

## 七、测试与验收（聚鲸测试口径，run.json 为唯一判定源）

两个 run，各自 T1 计划 → T2 执行 → T3 验收：

| run | 用例数（预估） | S0/S1 用例 | 证据等级要求 |
| --- | --- | --- | --- |
| `runs/mb34/` | 12–14 条 | 四种子逐位不变（S0）、圆角/图标/色板源码判据可红（S1）、评分表化不改行为（S1） | S0/S1 至少两条独立通道（源码判据 + 运行探针），其中一条到 E2 |
| `runs/mb35/` | 12–16 条 | 三拍失败档真的扣分（S1）、四种子变了且逐格可解释（S0）、排队不溢出（S1） | 同上 |

**每条 S0/S1 必须带一条「故意破坏它会不会变红」的反证记录**（`game/.tmp_flip_*` 脚本跑完即删，读数写进 `run.json` 的 `attribution_evidence`）。

## 八、门与部署

- 每窗自测：`tsc 0` → 本批单测 → 本批探针全 true（`mb34_probe.py` / `mb35_probe.py`）。
- 主窗合并后全门：tsc / vitest 全量不并跑 / build 两次逐字节 / 四种子 / mb27·27b·27c·28b·28c·30·30b·30c·32·iphone_flow / framediff（C4 改色 ⇒ **必须重存基准**并在提交信息写明）/ eye_gate 重拍 stamp / ai_gate 后 rebuild / playthrough 5min / copy_gate / debug_exit_gate / audit_counts / audit_pixel / gen:server。
- 部署：`deploy\_retry.ps1`（分块 439 自愈）→ `site_gate` 28 → 线上四文件 SHA256 比对 → 回填 §九·二。

## 九、not_doing（本批不做，逐条给理由）

1. **C1 改视口尺寸**（选项 B）——会重测 5 视口与全部读数，收益只是「工程洁癖」，留 MB40′ 的 C5 决策。
2. **C5 层级分工**（世界层低分 + UI 原生）——同上是架构级改动。
3. **不删 render 里 4 个未用色**——先 grep 引用，标 deprecated（P1043）。
4. **不做 B2/B3/B4/B5**（外卖分装、价目带、本地钩子、非遗三段）——各自一批。
5. **不升 `SAVE_VERSION`**——三拍结果落 `state.beat` 用默认值兜底；真要升版等 MB32′ 的迁移链一起做。
6. **不动 `closeMonth` / `settleOnce` / 存档导出**——MB32′ 刚上线的东西本批一个字不碰。

## 十、风险与退出条件

| 风险 | 退出条件（触发就停手回报） |
| --- | --- |
| C4 改色后 5 视口排版错位（对比度掉了、文字看不清） | 任一视口 `mb27` 系列红 → 退回只改 `hud.css` 的引用、不换值，并把「色值合并」列为独立批 |
| B6 表化后四种子任一位变动 | 立即停，回滚表化，只在单测里保留新表（不改运行时） |
| B1 三拍导致排队溢出 / 替身不会用 | 先补量尺（P1040），三拍默认耗时可调；替身不会用 ⇒ 判失败，不许豁免 |
| 两窗同时改 `ui/palette.ts` | 明确 B1 **不许碰 ui/render 下任何文件**；违反即打回 |
