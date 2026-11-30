# fork8 · 批 BV′：把 `panels.ts` 2,438 行拆开（解 P518）

> 你在 `.agents\worktrees\fork8`（分支 `batch/panels-split`，起点 `8f61285`）里干活。
> 主窗同时在改 `game/src/ui/hud.css` / `hud.responsive.css` / `hud.ts`，做 P590（全形态字号地板）。
> **你们的文件不许重叠**：你只碰 `panels.ts` 与新建的 `game/src/ui/panels/*`。

---

## 0. 开工三读（不读就别动手）

1. `AGENTS.md`（仓库根的规矩）
2. `docs/ACCEPTANCE.md` 第六项的 **P518** 原文（第五节点号 83），它已经写了解法：
   > `game/src/ui/panels.ts` **2,159 行**，其中 `mountPanels` 一个函数从 `:279` 铺到 `:1639`，**1,361 行**。最近 12 个 commit 里有 8 个动了它。
   > **解法定**：按页签拆成 `ui/panels/shop.ts` / `staff.ts` / `recipe.ts` / `ledger.ts`，`mountPanels` 只留装配。
   > **判据**：`panels.ts` < 400 行、每个页签文件 < 500 行，且 `be_probe` / `bc_probe` / `bd_probe` 三条一条不改就全绿。
3. `.junshi/ledger.md` 最后一行（行 177）。
4. **必须** `skill('laoyoufen-batch')`。本批**不要**加载 `game-ui-ux`（你不改视觉；如果发现必须改 CSS，写进 `gaps:` 别自己动）。

---

## 1. 现状（本任务书写的时候实测，别照抄旧数字）

- `game/src/ui/panels.ts` = **2,439 行 / 134,500 B**（P518 原文写 2,159 行，已经又长了 280 行）。
- 页签共 **7 个**，定义在 `const TABS`：
  `recipe` 配方 / `staff` 员工 / `shop` 店铺 / `perk` 手艺 / `contest` 比赛 / `collection` 图鉴 / `ledger` 账本。
- `mountPanels` 是唯一出口，从 `:12869`（字节偏移）往下一路铺到底；文件里还有一批模块级 helper：
  `escAttr` / `money` / `sliderRows` / `signatureRowsHtml` / `gradeBtn` / `gradesHtml` / `effectWords` /
  `flavorBoxHtml` / `qualityBoxHtml` / `pairBoxHtml` / `collectionHtml`。
- 面板 DOM 结构：`.modal > .modalbox.card > .modalhd(.mtitle + .mtabs[data-tab2] + .mclose)` +
  `.modalbody > section.pane[data-pane="<tab>"]`。**每个 `data-pane` 都要有一个 `data-tab2` 与之对应**，
  否则 `panels.ts` 里那套「点页签切 pane」的绑定会漏。
- 外部只通过 `mountPanels(root, opts)` 拿 `{ render, open, close, ... }`，`main.ts`、`hud.ts` 都按这个接口用。

---

## 2. 你要做的事（一条主线，别加功能）

把 `panels.ts` 拆成「装配 + 七个页签」，**行为零变化**：

```
game/src/ui/panels.ts            ← 只剩：接口类型、TABS、装配、页签切换、render 分发（< 400 行）
game/src/ui/panels/shared.ts     ← escAttr / money / icon 复用 / 通用小件（可叫别的名字）
game/src/ui/panels/recipe.ts
game/src/ui/panels/staff.ts
game/src/ui/panels/shop.ts
game/src/ui/panels/perk.ts
game/src/ui/panels/contest.ts
game/src/ui/panels/collection.ts
game/src/ui/panels/ledger.ts
```

每个页签模块导出一对最小的东西，形状你自己定，但**必须**满足：

1. `html()`（或 `build()`）产出与现在**逐字节相同**的 `section.pane` 标记；
2. `bind(ctx)` 只拿它自己那屏需要的回调/状态，不许再摸全局闭包；
3. 页签之间**不许互相 import**（共用东西下沉到 `shared.ts`），否则拆了等于没拆。

`mountPanels` 里保留：建 modal 壳、拼 `TABS`、切 pane、把 `render()` 分发给七个模块、关闭/打开/焦点恢复。

---

## 3. 判据（少一条都不算完）

### 3.1 硬指标
- `panels.ts` **< 400 行**；七个页签文件**每个 < 500 行**；`shared.ts` < 500 行。
- `cd game; npx tsc --noEmit` = **0**。
- `cd game; npx vitest run --no-file-parallelism` = 全过，用例数**不许少于 116 文件 1197 用例**（少了就是删了测试）。

### 3.2 行为零漂移（这一条最重要，别省）
重构**之前**先在 preview 上把七个页签的 DOM 存下来，重构之后再存一次，两份必须**逐字节相同**：

```powershell
# 你先写 tools/gate/.tmp_snap.py（不进仓库）：打开页面 → 建店 → 开门 → 点 [data-prefs] → 点 [data-tab2=<tab>]
# → 取 document.querySelector('.pane[data-pane=<tab>]').outerHTML → 写 game/.tmp_snap_before/<tab>.html
# 七个 tab 各一份。重构后再跑一次到 .tmp_snap_after/，然后逐文件比字节数 + SHA256。
```

七个页签都要比。**只比「能打开」不算**：这次动的就是「渲染出来的东西从哪来」。
（如果你发现某页签在冷启动状态下渲染不全——比如账本要玩过才有数据——就把进入条件写进快照脚本的注释里，
并在 `cards:` 里如实写「这条快照是在什么状态下取的」。）

### 3.3 探针（一条都不许改）
`be_probe.py` / `bc_probe.py` / `bd_probe.py` 三条**一个字不改**必须全绿（P518 原文点名的三条）。
另外必须跑（它们都点面板）：
- `python -X utf8 tools/gate/bp_probe.py` → **114 / 114**
- `python -X utf8 tools/gate/p577_probe.py` → **71 / 71**
- `python -X utf8 tools/gate/bt_probe.py` → **22 / 22**

**探针红了先怀疑自己**：预览目录是 `dist/`，改完 TS **必须 `npm run -s build`** 再跑（批 BS′ 踩过：
只跑 `tsc` 没 build，7 条图标判据全红，看着像界面坏了，其实是旧 bundle）。

---

## 4. 硬约束

1. **不许改任何 CSS**（`hud.css` / `hud.responsive.css` / 其它）。需要改的地方写进 `gaps:`。
2. **不许改 `hud.ts` / `main.ts` / `panels` 之外任何 `src/` 文件**。`mountPanels` 的对外接口签名不许变。
3. **不许改文案**。拆完之后玩家看到的字、顺序、个数一个都不许变（`copy_gate` 会兜一层，但它只管作品名）。
4. **不许删测试、不许改测试**来凑绿。
5. 未提交时不许 `git checkout --`（批 BQ′ 把整份改动冲掉过一次）；撤实验用 `edit` 改回去。

---

## 5. 必跑命令（照抄，别自己发明）

```powershell
# 0) preview（必须 run_in_background: true；Start-Job 活不过命令返回）
cd D:\项目\REA\REA\重构\老友粉店\.agents\worktrees\fork8
npx vite preview --port 4247 --strictPort      # 背景跑，别占前台
# URL 一律 http://localhost:4247/（preview 只听 IPv6）

cd game
npx tsc --noEmit
npx vitest run --no-file-parallelism
npm run -s build

cd ..
$env:PW_URL='http://localhost:4247/'
python -X utf8 tools/gate/bc_probe.py
python -X utf8 tools/gate/bd_probe.py
python -X utf8 tools/gate/be_probe.py
python -X utf8 tools/gate/bp_probe.py
python -X utf8 tools/gate/p577_probe.py
python -X utf8 tools/gate/bt_probe.py
python -X utf8 tools/gate/copy_gate.py
```

- **禁** `npm run -s probe:standin`（四种子归主窗，你跑了会与主窗抢 CPU，长跑门会掉帧）。
- `PW_URL` 由 `tools/gate/probe_env.py` 统一读；**跨窗口覆盖只调不带参数的 `pw_url()`**（本批刚修过它的优先级）。
- 产物目录会被 `eye_gate` 清空 —— 你不跑 `eye_gate`，不用管。

---

## 6. 交付块（在回信末尾贴这一块，九格缺一不可）

```
--- DELIVER ---
branch: batch/panels-split
commit: <sha>
files: <path:行号> | <path:行号> ...       # 用 冒号行号，不要只写文件名
checks: tsc=0 | vitest=<N 文件 M 用例> | snapshots=<7/7 逐字节相同> | bc=<x/y> | bd=<x/y> | be=<x/y> | bp=<x/y> | p577=<x/y> | bt=<x/y> | copy_gate=ok
seeds: NOT_RUN（禁 standin；由主窗钉四种子逐位不变）
lines: panels.ts=<N> | recipe=<N> | staff=<N> | shop=<N> | perk=<N> | contest=<N> | collection=<N> | ledger=<N> | shared=<N>
cards: <实测值，不是结论。例：panels.ts 2439→312 行；mountPanels 12869 字节偏移起 1361 行 → 210 行；快照 7 份 SHA256 全等>
gaps: <P### 一条一行，含判据 + 为什么这次不做>
risk: <合并后哪条最可能红、怎么最快验证>
```

`checks` 里**不许写「全绿」**，要写计数（`bp=114/114` 这种）。

---

## 7. 边界与已知坑

- `fork8` 不是主检出：**子命令必须在 `fork8\game` 下跑**。在 worktree 根跑 `npx tsc` 会打印
  「This is not the tsc command you are looking for」但 **exit 0**（假绿）。
- 本仓 `.ps1` 一律 **UTF-16-LE + BOM**；`write`/`edit` 会改掉编码 ⇒ 改完转回并用
  `[System.Management.Automation.Language.Parser]::ParseFile` 验语法。你大概率不需要碰 `.ps1`。
- `python -X utf8 -c "…"` 传长中文/引号必炸；多行脚本用 `write` 落 `game/.tmp_*.py` 再跑，跑完删。
- 判 exit code **不许** `| Select-Object`（管道早关会杀进程，`$LASTEXITCODE` 变成 1 假红）。
- `game/dist` 是你我共享的**同一份磁盘目录吗**——不是：worktree 有自己的一份。所以你的 build 不影响主窗。
  但主窗合并前进 `game/dist` 的产物 hash 会变，你的探针只认自己 `fork8\game\dist`，互不干扰。

---

## 8. 与主窗的接口

- 主窗改：`game/src/ui/hud.css` / `hud.responsive.css` / `hud.ts` + `tools/gate/p577_probe.py`。
- 你改：`game/src/ui/panels.ts` + `game/src/ui/panels/**`。
- **合并顺序：主窗先，你后。** 合并后由主窗统一复跑（`p577_probe` 与 `bp_probe` 会同时量两边的东西）。
- 如果主窗的改动让你的快照某一条变了（比如字号进了 DOM 的 inline style），**不要自己改判据**，写进 `gaps:` 说明。

---

## 9. 为什么值得做

这 2,439 行里 1,361 行是同一个函数，最近 12 个 commit 有 8 个动它。**它不是「丑」，它让每一批都变慢**：
改一个页签要读整份，冲突永远落在同一个文件，探针红了分不清是哪个页签坏的。
拆开之后，下一批只碰一个文件 300 行——那时候「一批 1–3 件」才真的做得到。

---

### 10. 批 BV′ 交付块（P518 · panels.ts 拆七页）

```
--- DELIVER ---
branch: batch/panels-split
commit: 29962e7
files: game/src/ui/panels.ts:1-330（装配+页签切换+render 分发） | game/src/ui/panels/types.ts:1-117 | game/src/ui/panels/shared.ts:1-81 | game/src/ui/panels/dispatch.ts:1-190 | game/src/ui/panels/recipe.ts:1-396 | game/src/ui/panels/recipe-boxes.ts:1-125 | game/src/ui/panels/staff.ts:1-113 | game/src/ui/panels/shop.ts:1-325 | game/src/ui/panels/shop-sections-a.ts:1-249 | game/src/ui/panels/shop-sections-b.ts:1-353 | game/src/ui/panels/perk.ts:1-40 | game/src/ui/panels/contest.ts:1-118 | game/src/ui/panels/collection.ts:1-226 | game/src/ui/panels/ledger.ts:1-75 | game/data/evidence/bv-panels-split/snapshots.json:1-70
checks: tsc=0 | vitest=116 文件 1197 用例 | snapshots=7/7 逐字节相同 | bc=23/23 | bd=21/21 | be=29/29 | bp=114/114 | p577=71/71 | bt=22/22 | copy_gate=ok
seeds: NOT_RUN（禁 standin；由主窗钉四种子逐位不变）
lines: panels.ts=330 | recipe=396 | recipe-boxes=125 | staff=113 | shop=325 | shop-sections-a=249 | shop-sections-b=353 | perk=40 | contest=118 | collection=226 | ledger=75 | shared=81 | types=117 | dispatch=190
cards: panels.ts 2439→330 行（134,500 B→15,800 B）；mountPanels 原 312–2438 行（2,127 行）→ 现 48–330 行（283 行）；dist js 1,775,889 B→1,777,412 B（+1,523 B，模块边界开销）、css 68,819 B **逐字节不变**（没碰 CSS）；七个 pane outerHTML SHA256 全等：recipe b1e34c2f6d59(24793 B) · staff 2f9250b21de1(1971 B) · shop d0c536c76cd1(105808 B) · perk dc598672998b(87 B) · contest f95aea61098c(17813 B) · collection c34da1be1018(28572 B) · ledger 000b67e6205f(713 B)；两侧 pageerrors 均 []（同一份存档 laoyou.save.v4、phase=prep 下比）
gaps: P591 `perk` 页签在 HUD 里没有入口（hud.ts MENU_ITEMS 只有 6 项、panels.ts TABS 有 7 项，panels.open("perk") 无人调用）⇒ 手艺页永远是 87 B 空壳，它的零漂移只靠整段搬运+tsc，不靠快照；判据「界面能打开手艺页并看到三块」，这次不做因为要动 hud.ts（白名单外，且主窗正在改它） | P592 帧差基准未重存：本批零漂移已由 7 份 DOM + CSS 字节相同证明，但 framediff_probe 只截 shop 页，合并后需主窗复跑确认 0 px；不做因为基准目录归 BT′/主窗 | P593 `shop.ts` 的局部 `mapCells` 遮蔽了 `sim/map` 的同名导出（拆前就有），判据「改名或加注释」；不做因为改名会动 96 格那段布局代码 | P594 `shop-sections-a/b` 是两个「大礼包」函数（各返回 7 / 13 个字符串），页签内部仍偏胖（353 行），判据「按块再切到每个 <200 行」；不做因为再切就要动组装顺序，留给下一批
risk: 合并后最可能红的是 p577_probe 与 bp_probe（主窗在改 hud 字号/布局）；最快验证：`cd game; npm run -s build` 后跑 `python -X utf8 tools/gate/bp_probe.py` 与 `p577_probe.py`，若只有尺寸类断言红，先看 hud 侧 diff 而不是 panels
--- END ---
```
