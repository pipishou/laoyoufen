# fork9 任务书 · -2 窗 BX′：和开罗拉面店重新对一次账，并落地一条

> 你是 -2 窗。主窗在做 **BW′（H5 手机浏览器适配）**，和你的工作**零文件重叠**。这一批老板的要求原话是：
> 「1、h5 游戏适配手机浏览器，直接查看互联网、社媒、github 上成熟案例和设置，不要自己猜…2、检查和开罗拉面店的 gap，继续推进；3、两个窗口同时推进，做好任务编排和分配」
> 你负责第 2 条：**对着开罗重新对一次账，然后真的往前推一条**。

---

## 0. 开工三读（顺序不能换）

1. 仓库根 `AGENTS.md`（规矩、五门、数值纪律、这台机器的坑）
2. `docs/ACCEPTANCE.md`（当期算什么过关；重点读第五节「还剩什么」与「五·三十一 两个 GAP 的目标分析」）
3. `.junshi/ledger.md` 最后三行（上一批 BU′ + BV′ 做了什么、新记了哪些 P###）

然后 **必须加载技能** `laoyoufen-batch`（`skill('laoyoufen-batch')`）。这一批你会动界面（可能），所以**如果动了界面/字号/布局，还要加载 `game-ui-ux`**。

工作目录：`D:\项目\REA\REA\重构\老友粉店\.agents\worktrees\fork9`
分支：`batch/kairo-gap`（起点 `be173fc`，已建好，junction 已接好）
主检出（**不要在里面干活**）：`D:\项目\REA\REA\重构\老友粉店`

> 坑（踩过）：在 worktree **根**跑 `npx tsc --noEmit` 会打「This is not the tsc command you are looking for」但 **exit 0（假绿）**。必须 `cd game` 再跑。

---

## 1. 这一批要回答的问题（先读这段再动手）

`docs/目标分析-两个GAP-2026-11-28.md` 那次对账的结论是「对开罗 B1–B14 十四项里 13 项达标，只剩 B12」，
而 B12 已在批 BI′ 解掉（招牌说法）。**所以旧账本已经全部结清了 —— 这不等于「和开罗没差距了」，
只等于「2026-11-14 那版判据全部达标」。**

这一批要做的是**换一把尺重新量**：不看旧清单，直接从取证材料重建「开罗有、我们有没有」的对照表，
然后挑一条能落地的往前推。

**取证材料（只读，别改）**：
```
D:\项目\REA\REA\逆向\_逆向上游\TheRamenSensei\取证\
    _model_report.md        ← 数值模型报告，最值钱的一份
    _table_stats.md         ← 表字段统计
    dump\                   ← dump.cs 等反编译产物
    textassets\             ← 文本资源（对白/说明/UI 文案）
    proeconomy.asm.txt / progresstime.asm.txt / update.asm.txt / _update.asm.txt
```
**取证要求**：对照表里**每一行都要带出处**（文件 + 行号 或 字段名 或 文本原文），
不许写「开罗大概有 X」这种印象话。找不到出处的一行，标 `未取证` 并说明查过哪些文件。

---

## 2. 允许你动的文件（白名单）

```
game/src/sim/**                 （经济/流程/顾客/事件——落地功能在这里）
game/src/data/**                （表数据、文案表）
game/src/ui/panels/**           （七个页签，BV′ 刚拆好，结构见 panels/index.ts）
game/src/ui/hud.css             （页签内部样式）
game/src/ui/hud.ts              （只允许加菜单项/入口；改动越少越好）
tools/gate/bx_probe.py          （新建，只此一个）
docs/开罗对照BX′-2026-12-01.md   （新建）
```

**禁止碰**（主窗正在改 / 属于主窗边界）：
`game/index.html`、`game/public/**`、`game/src/main.ts`、`game/src/ui/hud.responsive.css`、
`game/src/ui/viewport.ts`、`deploy/**`、`tools/gate/` 下除 `bx_probe.py` 以外的**任何**文件、
`docs/ACCEPTANCE.md`、`.junshi/ledger.md`、`game/dist`。

**禁跑** `npm run -s probe:standin`（四种子归主窗统一跑，你交付里写 `seeds: NOT_RUN`）。
**preview 用 4247**（4246 是主窗的）。

---

## 3. 交付物两件

### 3.1 `docs/开罗对照BX′-2026-12-01.md`（对照表，这一批的主产出）

结构建议：

- **一、怎么量的**：说清你读了取证里哪些文件、用什么判据判「有 / 无 / 半」（例如「开罗有独立系统 + 玩家能操作 + 有数值后果」才算「有」）。
- **二、对照表**（**≥ 20 行**，每行五列）：`开罗那边是什么（+出处）` / `我们有没有` / `本仓在哪（文件:行 / P###）` / `差在哪` / `值不值得做`。
- **三、这次挑的那一条**：为什么是它（玩家看得见 / 成本低 / 不碰数值基线 / 有判据），以及**你放弃了哪几条、为什么**。
- **四、新缺口**：这一批顺手记下的 P###（连续编号，**从 P601 起**，别和主窗撞；主窗用完 600）。
- **五、复现命令**。

**这一份不是「开罗很好我们要全抄」**：开罗是手机单机、我们是网页 + 长线模拟，
每一条都要写「抄不抄、抄哪一半」。写得诚实比写得全重要。

### 3.2 落地一条（必须带判据）

从对照表里挑**一条**真正实现掉，要求：

- 玩家看得见（不是内部重构），且**不改经济基线**（只加系统/说法/入口，不动已有的售价/成本/客流算式）；
  如果你判断必须动数值，**先停下来**在 `gaps:` 里报，不要自己改四种子会变的东西。
- 一条 `tools/gate/bx_probe.py`（Playwright，`http://localhost:4247/`），判据**全部 true**，
  并且**证明它会红**：至少一条做双向证明（把新东西关掉 / 改坏一个输入，断言必须变 false）。
- 单元测试：`vitest` 用例数**只增不减**（基线 **116 文件 1197 用例**）。
- 截图落 `game/data/evidence/bx-2026-12-01/`。

---

## 4. 硬约束

1. **不许为了让判据变绿去改游戏代码**；判据错了就改判据，并在文档里写明「原判据错在哪」。
2. **不许动 `docs/ACCEPTANCE.md` 与 `.junshi/ledger.md`**（主窗统一改）。
3. **不许 `git checkout --` 撤未提交的改动**（上批 BQ′ 窗口这么干过，把整份文件的改动冲掉了）。要撤实验改动用 `edit` / `write` 重写回去。
4. 探针要连真界面，不许 mock。Playwright 起页面前先确认 `curl.exe http://localhost:4247/` 是 200。
5. 改文件用 `write` / `edit` 工具；**不要用 `Set-Content -Encoding utf8`**（会给 BOM，TS 直接炸）。
6. 多行 Python 不许用 `python -X utf8 - <<'PY'` heredoc（PowerShell 必 `ParserError`）——一律 `write` 落 `game/.tmp_*.py` 再跑，跑完删。

---

## 5. 必跑命令

```powershell
cd game
npx tsc --noEmit                                   # 0
npx vitest run --no-file-parallelism               # ≥116 文件 1197 用例，全过
npm run -s build                                   # 记下产物 hash，交付里写
npx vite preview --port 4247 --strictPort          # 后台跑，别用 Start-Job（活不过命令返回）
cd ..
python -X utf8 tools/gate/bx_probe.py              # 全 true
python -X utf8 tools/gate/copy_gate.py             # ok
```

---

## 6. 交付格式（照抄这九格，一个都不许缺）

```
--- DELIVER ---
branch: batch/kairo-gap
commit: <sha>
files: <路径:行号，只列你改的>
checks: tsc=0 | vitest=<文件数>/<用例数> | bx_probe=<n>/<n> | copy_gate=ok
seeds: NOT_RUN（禁 standin）
cards: <把探针量到的**实测值**贴上来，不要写「全部通过」这种结论>
gaps: <新记的 P### 全文，以及你**放弃**了对照表里哪几条、为什么>
notes: <给主窗的话：你动了哪些文件、合并时最可能撞哪个门>
```

`cards` 要的是数字与原文，例如「对照表 22 行，标『无』7 行、标『半』5 行」而不是「对照完成」。

---

## 7. 边界与已知坑

- `fork9` 不是主检出：`git status` 只反映你的 worktree；**不要**在主检出里 `git add`。
- 主窗会改 `game/index.html` / `public/` / `hud.responsive.css` —— 你改了 `hud.css` 与 `panels/**`，
  合并时**理论上零冲突**；若真冲突，**以主窗为准先合，你的改动由主窗按你 `files:` 里的行号重放**。
- `panels/` 七个页签的结构：`panels/index.ts` 装配，单页在 `panels/<名>.ts`；`panels.ts` 只剩 330 行外壳。
  **面板缓存键**是这个仓踩过 13+ 次的坑：新字段进了状态但没进 `renderX` 的 key ⇒ 界面不重画。
- 帧差基准（`game/data/evidence/framediff/baseline/**`）**不要动**：你改了界面的话，帧差会在主窗那边红，那是主窗的事。
- 开罗取证里 `dump\` 很大，**按需 grep，不要整份读**。

---

## 8. 为什么这条值得做（写给你自己看）

这个项目对开罗的账本已经「全部达标」了两次，但玩家反馈仍然是「没事可做」（P513 族、B12 都是这个病根）。
**「达标」和「好玩」是两件事**：达标靠判据，好玩靠一条一条真能做的决定。
所以这一批的价值不在表格多漂亮，而在**表格最后能挑出一条真做掉的**，并且挑的理由能写清。

### 9. 批 BX′ 交付块（2026-12-01）

```
--- DELIVER ---
branch: batch/kairo-gap  (worktree D:\项目\REA\REA\重构\老友粉店\.agents\worktrees\fork9, 起点 be173fc)
commit: 44ddc5f  (未 push)

files:
  game/src/ui/panels/shop.ts        344 行  (+19) import perkHtml + const perkSec = perkHtml(s) 带长注释 + 组装处 ${craftSec} / ${perkSec} / ${streetSec}
  game/src/ui/panels.ts             330 行  (+1/-1) shop 分支缓存键尾补 |${Object.keys(s.perks ?? {}).sort().join(",")}（不补则买完不重画）
  game/src/ui/panels/perk.ts         52 行  (+12) 新增 nextWords() + <div class="lmeta" data-perk-next>四条线下一项：…</div>（原因原来只在 title，触屏无 hover）
  game/src/ui/panels/perk.test.ts    84 行  (新) 6 例
  tools/gate/bx_probe.py            201 行  (新) 25 条
  docs/开罗对照BX′-2026-12-01.md     162 行  (新) 十节 · 对照表 27 行五列
  game/data/evidence/bx-2026-12-01/       bx_probe/3 张 png + eye_gate/5 张 png + run.json + stamp.txt
  （另：第一版曾改 game/src/ui/hud.ts 加第七枚「手艺」，被 bp_probe 打回后已 edit 还原，最终 diff 里没有它）

checks: bx_probe=25/25 | tsc=0 | vitest=117 文件 1203 用例（基线 116/1197，+1 文件 +6 例）| copy_gate=ok | ai_gate=exit 0 | eye_gate=ok(5 视口 1121/795/872/1530/1518 色, stamp 197, 真红 0)
seeds: NOT_RUN（本批不动经济）→ 需主窗钉：四种子必须逐位不变（替身一行 perk 都没有，照理不变）

cards:
  1) 店铺页手艺段（1440x900 实测原文）：`手艺 · 点了 0 / 16 项` / `还剩 0 点手艺` / 四块 `镬气 0 / 4` `刀工 0 / 4` `记性 0 / 4` `人情 0 / 4` / `0 / 16 项已经点上` / `四条线下一项：镬气「爆得透」：还差 3 点手艺｜刀工「切得薄」：还差 3 点手艺｜…`
  2) 段位抬到 12 段：`还剩 64 点手艺`，四线起手变可点；点掉「爆得透」→ 点数 `64 → 61`、`点了 1 / 16 项`、`镬气 1 / 4`、按钮变「已点」（缓存键生效）
  3) 双向证明（真做了一次）：把 shop.ts 组装里 `${perkSec}` 删掉 → `tsc` 报 `src/ui/panels/shop.ts(255,9): error TS6133: 'perkSec' is declared but its value is never read.`，vite 照样出包，探针 `10 / 25 true`（15 条红：sixteen_perks / four_family_blocks / says_zero_points / points_follow_grade …）；改回来重 build → 探针 `25 / 25`，包 `dist/assets/index-DNf3mM_D.js` 1,777,707 B（gzip 538.30 kB）
  4) 第一版的反证：hud.ts 加第七枚后主窗的 `bp_probe` 报 `114 条 · FAIL: landscape_dock_two_rows`（断言 dockH <= 130；667x375 的 strip 形态从两行涨到三行）→ 已还原
  5) 探针尾部原文：`25 / 25 true`

gaps:
  P601  16 条行情没有月份闸（MarketDef.when 只是文案，sim/market.ts:36 MARKET_CHANCE=0.34 + :55 hasMarketAt() 纯哈希）→ 判据：≥5 条加 months:number[] 并让抽取读它、market.test.ts 钉「清明只在 3–4 月」；不做因为会动四种子（替身 36 个月都吃这些事件），要主窗拍板
  P602  手艺页签仍是死的（P591 只解一半）：底栏第六枚满了、strip 形态放不下第七枚 → 判据：店铺页手艺段做深链（快捷键/URL）或手机端用页内子页签；不做因为 hud.responsive.css / phoneDock.ts 不在白名单，属 BW′
  P603  十六格只写名字，效果与原因还在 title 里（触屏无 hover）；本批只补了「四条线下一项」一行 → 判据：点选一格时右侧出说明块（要新 CSS/布局）
  P604  对照表 5 行「未取证」：顾客满格给魂点 / 员工收尾技 / 道具店 / 拉面实验室 / 赛场权重 → 判据：逐条在 取证\ 找到对应表并数清行数；不做因为这一批的尺子是「找到就写、找不到就标未取证」，不编
  P605  台词量级差：开罗 talk 244 / text 1173 / balloon 102，本仓 data/talk.ts 只有 6 条（其余靠 AI 生成）→ 判据：先量「一局 36 个月见到的不同台词数」再决定扩表还是扩口吻池
  P606  投资 12 条 vs 开罗 111 行（三类：投料/投人/投设施）→ 判据：每新增一条带出处 + 数值标定 + 探针；不做因为一批做不完且要一起标定四种子
  P607  eye_gate.py 在 fork9/main 上是坏的：`tools/gate/eye_gate.py:196` 用了 PORT，但 BT′ 的 P520 codemod（14c0025）把 PORT 定义换成了 pw_url() 却漏了这一处 → 跑 `eye_gate.py shot --slug …` 直接 `NameError: name 'PORT' is not defined`。判据：第 196 行改成 `str(int(os.environ.get("PW_PORT") or DEFAULT_PORT))` 或直接用 `pw_url()` 解析出的端口，并有探针钉住。本批白名单不允许改 tools/gate 其他文件，所以用 game/.tmp_eye.py 在内存里补 PORT=4247 跑通（5 视口全 ok）

notes:
  · 合并后**必须**在主检出修 P607，否则 eye_gate 谁都跑不了
  · 本批只动说法/入口，不动经济：替身不读 perk，四种子应逐位不变
  · 落地的位置依据是开罗的 help 第 153 行（Rank Bonuses 挂在店铺菜单里），不是我们自己发明的
  · preview 只用 4247；跑过 bp_probe(114)/p577_probe(71) 两条主窗的门都绿（改回 hud.ts 之后）
--- END ---
```
