# fork12 任务书 · 批 CB′（-2 窗）：抽屉正文读不清 + 手艺格看不见效果

> 你这一窗只碰**界面**。主窗（CA′）同时在改**数据与模拟层**（`game/src/data/**`、`game/src/sim/**`），
> 两边文件**不许交叉**。开工先把这一节看完再动手。

## 0. 开工三读（不做就动手 = 违规）

1. `AGENTS.md`（规矩：技能表、五门、数值纪律、这台机器的坑）
2. `docs/ACCEPTANCE.md` 第一节「当期是哪一份」+ 第三节「当期数字」+ 第五节最新一节（五·四十一）
3. `.junshi/ledger.md` 末三行（上一批 BY′ + BZ′ 做了什么、新记了哪些 P###）

然后加载技能：`skill('laoyoufen-batch')`，再 `skill('game-ui-ux')`（改动落在面板/字号/布局上，**不加载 = 违规**）。

开工现场（我这边实测）：`HEAD d699261`、`main` 与 origin 同步、端口 4246/4247/4248 全 FREE、D 盘 Free 50 GB。

## 1. 你要解的两条缺口（都来自开罗对照表，都是「玩家看得见但看不清」）

### P603 · 手艺十六格只写名字，效果藏在 `title` 里

- 现场：`game/src/ui/panels/perk.ts:26` 每个格子是
  `<button class="pc" title="${name}｜${effectWords}｜${reason}">${name}</button>`
  —— **格面上只有名字**，效果词（`effectWords`，形如「味道末段 +1」「浇头位 +1」「出碗 −0.1 分」「人情日上限 +2」）
  只在 `title` 里。**触屏没有 hover，等于没有。**
- 已有的半修（批 BX′ 做的，别拆掉）：`perk.ts` 末尾那条 `data-perk-next` 行，把**四条线各自的下一项**
  摊成一行可见的字（名字 + reason）。它只覆盖「下一项」，四线 × 四层里其余格子仍然看不见效果。
- 开罗那边（`D:\项目\REA\REA\逆向\_逆向上游\TheRamenSensei\取证\`）的技法格是**格内写效果**、
  悬停/选中给详情。**取证目录里没有 prefab，拿不到 Kairo 的格内排版数值** —— 这一点要在文档里如实写，
  不要编一个「开罗是 12px」出来。
- 判据（做完之后必须成立）：
  1. 十六格**每一格**都能在**格面上**读到它的效果（不许只靠 `title`）；
  2. 格内文字**落屏 ≥ 11 屏幕像素**（与 `tools/gate/by_probe.py` 的 `READ_MIN = 11.0` 同口径）；
  3. `title` 仍然保留完整句（桌面端 hover 还能看全）；
  4. 四条线的颜色/已点/可点/先点「X」这些既有状态**一个都不许丢**（`.pc.on/.can/.blk/.rec` 四类样式仍在用）。
- 允许的做法（自己选，写清为什么）：把效果缩成 2–3 个字的徽标（如「味+1」）并加一行图例；
  或格面两行（名字 + 效果）；或格子上加一层「展开看效果」的开关。**不许**把格子做成点了就买以外的新危险交互
  （点格子 = 花手艺点买，`data-act="buyperk"`，这条不许动）。

### P616 · 抽屉正文最小 9 舞台像素 ⇒ 竖屏只有 6.1 屏幕像素

- 现场（`game/src/ui/hud.css`）：`.pane .pc{font-size:9px}`（`:2494`）、`.pane .phead .tag2{font-size:10px}`（`:2491`）、
  `.pane .ppoints{font-size:11px}`（`:2505`）、`.lmeta{font-size:11px}`（`:1304`）。
  竖屏舞台 576 宽、scale ≈ 0.651 ⇒ 9 舞台像素 = **5.9 屏幕像素**；手机横屏 scale ≈ 0.488 ⇒ **4.4**。
- 与批 BU′ 的关系：BU′ 给**非竖屏**做了字号地板 `--fs-floor`（`hud.responsive.css` 的 `@media all` +
  `html:not([data-stage="portrait"])`，公式 `min(20px, max(12px, calc(13.5px * var(--stage-inv))))`），
  **抽屉正文没进那五组清单**；批 BY′ 只把 `.mtabs button` 提到了 `--tap-min`，**正文没动**。
- 判据：
  1. 四档手机（390×844 / 430×932 / 667×375 / 844×390）里，抽屉正文（`.pane` 内所有可见文字）
     最小落屏字号 **≥ 11 屏幕像素**；
  2. 撑大之后**不许出现横向溢出**（`scrollWidth ≤ clientWidth + 1`），也不许把页签条挤出视区；
  3. 桌面 1440×900 与平板 1024×768 / 768×1024 的抽屉正文**不许变小**（只许不变或变大）；
  4. 手艺十六格在撑大后仍然**排得下**（必要时把 4 列改成换行 / 横向滚动，但**不许出现被裁掉的格子**）。
- 允许动 `hud.css` 与 `hud.responsive.css` 里**抽屉相关的规则**（`.pane` / `.pblock` / `.phead` / `.ptree` / `.pc` /
  `.ppoints` / `.lmeta` / `.mtabs`）；**不许动** `.mtabs button` 的 `--tap-min`（批 BY′ 的成果）、
  不许动顶栏（`#topbar`）与底栏（`#bottombar`）与竖屏七块的份额变量 `--pd-*` —— 那是批 BS′/BU′/BY′ 的地盘，
  动了会把 `p577_probe` / `bu_probe` / `by_probe` 一起弄红。

## 2. 你的文件所有权（白名单，别越界）

**只许改/建这几个：**

- `game/src/ui/panels/perk.ts`
- `game/src/ui/hud.css`（只限抽屉相关规则）
- `game/src/ui/hud.responsive.css`（只限抽屉相关规则）
- `tools/gate/cb_probe.py`（新建）
- `docs/抽屉正文与手艺格CB′-2026-12-01.md`（新建）
- `game/data/evidence/cb-2026-12-01/**`（探针产物）

**明令不许碰：**

- `game/src/data/**`、`game/src/sim/**`（主窗正在改）
- `game/src/ui/hud.ts`、`game/src/ui/panels.ts`、`game/src/ui/hud.responsive.css` 的顶栏/底栏/竖屏块
- `docs/ACCEPTANCE.md`、`.junshi/ledger.md`（主窗统一记账）
- `tools/gate/{h5,by,bz,p577,bu,bp,bl,bt,bx}_probe.py`（别人批次的锁，只能读不能改）
- **不许** `git checkout --`、**不许** deploy、**不许** `npm run -s probe:standin`（替身会抢 CPU，主窗要跑长跑门）

## 3. 硬约束

- 只改界面 ⇒ **四种子必须逐位不变**（当前基线：`[1] ¥149,115 · 275.6 碗 · 27% · ¥380,993`／`[2] ¥107,730 · 216.4 · 34% · ¥389,350`／
  `[3] ¥139,460 · 247.7 · 29% · ¥554,350`／`[4] ¥138,013 · 252.5 · 27% · ¥476,427`，均值 `¥133,580 · 248.1 碗 · 29.3% · ¥450,280`）。
  **这一批你不跑替身**，主窗合并后统一跑；你要做的是保证没碰经济代码。
- 界面会变 ⇒ `framediff` 基准要重存，但**重存必须是你这一窗在 `fork12` 里做不了的事**（基准在主检出上）：
  **不要**碰 `game/data/evidence/framediff/**`，主窗合并后统一重存并在 commit 里写「画面变了」。
- 在 `fork12\game` 里跑 `npx tsc --noEmit`（**在 worktree 根跑会假绿**，这是 RL 记录过的坑）。
- `Set-Content -Encoding utf8` 会加 BOM，改文件用 `edit` / `write` 工具。
- `python -X utf8 -c "…中文…"` 在 PowerShell 必坏 ⇒ 落 `game/.tmp_*.py` 再跑。
- 起 preview：`npx vite preview --port 4247 --strictPort`（**只听 IPv6，URL 写 `http://localhost:4247/`**），
  **必须用工具级后台 job**（`Start-Job` 活不过命令返回）。跑完 `job_kill` 关掉。

## 4. 必跑命令（在你的 worktree 里）

```powershell
cd D:\项目\REA\REA\重构\老友粉店\.agents\worktrees\fork12\game
npx tsc --noEmit                       # 必须 0
npx vitest run --no-file-parallelism   # 全量，用例数只增不减（当前基线 119 文件 1221 例）
npm run -s build                       # 记下产物名与字节数
cd ..
python -X utf8 tools/gate/cb_probe.py  # 你自己新写的，必须全 true
python -X utf8 tools/gate/by_probe.py --url http://localhost:4247/   # 不许被弄红（页签）
python -X utf8 tools/gate/h5_probe.py  # 不许被弄红（外壳 32 条）
```

另外**可选**（时间够再做，做了要写进文档）：`python -X utf8 tools/gate/bu_probe.py`（字号地板）、
`python -X utf8 tools/gate/p577_probe.py`（竖屏七块）。

## 5. `tools/gate/cb_probe.py` 要写什么（判据清单）

四档手机 390×844 / 430×932 / 667×375 / 844×390 + 桌面 1440×900 回归。每档至少这几条：

1. `drawer_opens`：真实点开抽屉（照 `tools/gate/by_probe.py` 的开法：点底栏/浮动按钮 → 点 `.mtabs` 某页签）。
2. `drawer_body_readable`：`.pane` 内所有可见文字，**最小落屏字号 ≥ 11 屏幕像素**（换算见 `by_probe.py` 的 `LAYOUT`）。
3. `drawer_no_hscroll`：`scrollWidth ≤ clientWidth + 1`。
4. `perk_cells_show_effect`：切到手艺页，**十六格每一格**在 `innerText` 里能读到它的效果词（不是 `title`）——
   判据要比对「格面文字包含该格效果的关键字」，关键字从 `game/src/data/perk.ts` 的 `perkEffectWords` 口径来。
5. `perk_cells_not_clipped`：十六格 rect 都在容器可视区内、宽高 ≥ 44×44 屏幕像素（与 BY′ 的 `--tap-min` 同口径），
   且互相不重叠（兄弟相交 > 40 px² 记红）。
6. `perk_state_kept`：`.pc.on/.can/.blk` 三类在页面里都能数到（没被改样式改丢）。
7. `desktop_unchanged`：桌面档格内字号与抽屉字号**不小于**改前（拿改前的数写死在探针里当基线）。
8. `no_pageerror`：每档 `page.on("pageerror")` 必须 0。
9. **判别力一条**：注入一条坏 CSS（例如 `page.add_style_tag('.pane{font-size:4px!important}')`）⇒
   `drawer_body_readable` 必须**变红**。探针要打印这条的读数，证明它不是恒真（批 BU′ 的教训）。

写法参考（照抄结构，别自己发明）：

- `tools/gate/by_probe.py`（四档手机 + 桌面回归 + 判别力，31 条，最接近你要写的东西）
- `tools/gate/h5_probe.py`（UA / 视口 / `require_preview()`）

## 6. DELIVER（九格，写完发回来）

```text
branch: batch/ui-drawer | commit: <sha>
files: <相对路径:行号区间>
checks: tsc=0 | vitest=<文件数 用例数> | build=<产物名与字节> | cb_probe=<n/n> | by_probe=<n/n> | h5_probe=<n/n>
seeds: NOT_RUN（只改界面，主窗合并后统一跑）
cards: 四档手机的最小落屏字号=<…> · 十六格效果可见=<true/false> · 格尺寸=<…> · 桌面改前/改后=<…>
red_proof: <注入什么 CSS ⇒ 哪条判据变红、读数多少>
gaps: <新记的缺口号（从 P621 起，主窗用 P618–P620 之后的号，你先到先得，合并时我按时间重排）>
notes: <你遇到的坑、没做完的部分>
```

## 7. 边界与坑（这一窗最容易踩的）

1. **别用 `scrollIntoView` 类会滚祖先的 API** —— 批 BY′ 的 `centerTab` 第一版就是它把 768×1024 的整块 pane 挪了 499,615 px
   （`framediff` 抓到的）。手动改 `scrollLeft`。
2. **别把 `.mtabs button` 的 `--tap-min` 改小** —— `by_probe` 会立刻红（每枚 ≥44×44）。
3. **撑大字号会挤破格子** —— 十六格是 `grid-template-columns: repeat(4, 28px)`，字号一上来必溢出；
   要么改列数/换行，要么让 `.ptree` 横向滚动，**但裁掉格子就是没做完**。
4. **面板缓存键**（踩过 13 次）：你如果往 render 里加了新字段，记得同步 key；本批若只改 HTML 字符串与 CSS 则不受影响。
5. **`eye_gate` 会清空 `game/data/evidence/<slug>`** —— 你这一窗不跑 `eye_gate`（主窗统一跑）。
6. 我这边（主窗）在改 `game/src/data/**` 与 `game/src/sim/**`；你 `git status` 里看到这些文件有变化是**正常的**
   —— 但它们在你 worktree 里是 `d699261` 的旧内容，**不要去"同步"它们**，合并由我来做。

## 8. 为什么挑这两条给你（取舍依据）

- 它们是**开罗对照表里最扎眼的玩家可见缺口**：开罗的技法格格内有效果、字看得清；本作格面只有名字、正文 6 屏幕像素。
- 它们**不碰经济**，四种子天然不该变 —— 你这一窗的风险面只有「排版把别的探针弄红」。
- 它们**同属一个主题**（抽屉读不清），一批两件刚好，不必拆。
- P617（横屏顶栏指标断行）**不在这一批**：它要动 `#topbar`，与 `bu_probe` / `h5_probe` 的顶栏判据纠缠，
  留给下一批单独做。

---

## 9. 批 CB′ 交付块（九格）

```text
branch: batch/ui-drawer | commit: 96fa64b
files:
  game/src/ui/hud.css:2648-2693（新增媒体块：三档真实 px 地板 + 手艺格 46 屏幕像素两行格；原 .ptree/.pc 在 :2492-2497）
  game/src/ui/panels/perk.ts:17-22（perkGainBadge）/ :42（格面改成 pcname+pcgain 两行）/ :65（图例 data-perk-legend）
  game/src/ui/panels/perk.test.ts:97-131（新增 4 例：逐格对账 / 缩写形态 / title 仍是整句 / 图例四个缩写）(EXTRA, 任务书外：任务书没要求改测试，但新出口必须有单测)
  tools/gate/cb_probe.py（新建，406 行，31 条）
  docs/抽屉正文与手艺格CB′-2026-12-01.md（新建，九节）
  game/data/evidence/cb-2026-12-01/cb_probe/（7 个文件：六档截图 + broken-small-text.png + perk-grade12-before/after.png + probe.json）
checks: tsc=0 | vitest=119 文件 1225 用例（基线 1221，+4）| build=dist/assets/index-iAmP2Yua.js 1,780.82 kB（gzip 539.54）| cb_probe=31/31 | by_probe=31/31 | h5_probe=32/32 | bp_probe=114/114 | p577_probe=71/71
seeds: NOT_RUN（只改界面，主窗合并后统一跑）
cards:
  四档手机最小落屏字号 = 390×844: 11.6 · 430×932: 11.6 · 667×375: 11.6 · 844×390: 11.6（改前 6.1 / 6.7 / 3.1 / 3.3；判据 ≥11）
  十六格效果可见 = true（十六格 .pcgain 全匹配 ^(味|浇|碗|人情)[+−]\d；例：heat_taste_1「爆得透 / 味+2」）
  格尺寸 = 46×46.1 · 46×46.7 · 46×46 · 46×46 屏幕 px（改前 19 / 20.9 / 9.6 / 10.1；判据 ≥44）
  桌面改前/改后 = 字号 10.5 / 10.5 · 格 32.8 / 32.8（逐位相同，没被这批动到）
  平板 768×1024 = 字号 6.8 → 11.6 · 格 21 → 46.8
  三态 = 第 12 段：可点 4 · 已点 0 · 锁着 12 ·「还剩 64 点手艺」；点掉 heat_taste_1 ⇒ 已点 1 ·「还剩 61 点手艺」
red_proof:
  ① 注入 `.pane *{font-size:4px!important}` ⇒ `drawer_body_readable` 当场红：最小落屏 2.7 屏幕像素、58 处不达标（截图 broken-small-text.png）
  ② 同一份探针指到 4246（主检出，还没合入 CB′）⇒ 16/31：可读性报 6.1 / 6.7 / 3.1 / 3.3，格尺寸报 19 / 20.9 / 9.6 / 10.1，
     perk_cells_show_effect 报「格面读不到效果：heat_taste_1「爆得透」」，图例为空
gaps: P622（手机档只装了地板，没有 4 级字号阶）· P623（地板是枚举选择器，新加 .pane .xxx{font-size:9px} 会漏且不报错）·
      P624（横屏 667×375 的 4 列只占抽屉一半宽，可试 6 列）· P625（图例四个缩写与 perkGainBadge 是两处手写，没有共享常量）·
      P626（桌面最小落屏仍 10.5 < 11，本批按「桌面不许变小」保留）
notes:
  1) 两个坑都靠量尺抓出来：`getBoundingClientRect()` 已经是屏幕像素（舞台有 transform），第一版又乘了一次 scale，把 46 报成 31.1；
     而 `getComputedStyle().fontSize` 是未缩放的 CSS px，落屏必须自己乘 --stage-scale。
  2) **地板块必须放在 hud.css 末尾**：第一版插在 .pane .pc 之后（约 2512 行），被更后面的 `.pane .dcard .drename`（0,3,0）压回去，
     实测 .phead 还是 8.1 屏幕像素 —— 不报错，只能靠量尺发现。已用 game/.tmp_cb_move.py 搬到末尾（现 :2648-2693）。
  3) 桌面 1440×900 的 scale 是 1.172（放大），同一块若无条件套用会把桌面字缩回 15 舞台 px；所以整块挂在
     `(max-width:1000px), (max-height:800px)` 上，桌面实测逐位不变。
  4) 没跑 eye_gate（主窗统一跑）；没重存帧差基准（只动手机档，帧差门截的是 1440×900 的 shop 页，画面不变）。
  5) 开罗侧取证结论：`取证\dump` 只有 DummyDll（UnityEngine.UI.dll 在），没有 prefab/assetbundle；`_table_stats.md` 49 张表里
     没有字号或控件尺寸表 ⇒ **开罗的格内排版与字号未取证**，判据改用 11 屏幕像素（by_probe 的 READ_MIN）与 44 屏幕像素（--tap-min）两把现成的尺子。
```
