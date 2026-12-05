# 第二十六批 · 次窗任务书（MB5′ · 手机端引导与配方面板）

> 你是这一批的**次窗**。主窗（`lead`）在做 **P749 / P750 / P01**（顶栏日期、现炒卡与这一碗卡的内容溢出、红提示优先级），
> 你负责 **M02 / M03 / M05**（开张引导卡、开张对话框、配方面板）。
> 两个窗改的是**不同文件**（见第三节所有权表）。同一份工作树里的改动互相看得见，所以边界要守。
> 仓库根：`D:\项目\REA\REA\重构\老友粉店`；你的工作树：`.agents\worktrees\fork26`（分支 `batch/guide-recipe`，起点 `2ffde1e`）。

---

## 一、开工三读（不做这三步就动手 = 违规）

1. `AGENTS.md`（规矩：技能表、五门、数值纪律、机器坑）
2. `docs/ACCEPTANCE.md` 第五节 —— 你要收的三条原文在 **1081–1086 行**
3. `.junshi/ledger.md` 末三行（行 197 / 198 / 199）

已经替你加载过的技能：`laoyoufen-batch`、`game-ui-ux`。**界面改动必须按 `game-ui-ux` 的口径做**：
锚点+容器不用绝对像素、参考分辨率缩放、安全区、每屏要有初始焦点、焦点环两色、字号地板。

---

## 二、三条缺口原文与判据（逐字来自 ACCEPTANCE）

### M02（高·手机）开张引导卡正文只露半行，三键默认看不见

- 玩家原话：「开张引导卡正文只露半行，三键（先关掉 / 不用教了 / 下一步）默认看不见」。
- **已量到的根因**（主窗实测，写下来省你一步）：`game/src/ui/guide.css:112` 的
  `@media (max-width:520px)` 段把 `.guide` 压成 `max-height:70px` + `overflow:auto`。
  70 舞台像素 ≈ 2 行正文，`.gfoot`（三键那一行）被推到可视区之外 ⇒ 玩家看到的正是「半行 + 没有按钮」。
  这段的注释还写着「收成 stage 顶部一条窄横条：底边在 74px 以内」——那是**桌面上 520 窄窗**的解法，
  手机上这个前提不成立（393×852 的舞台高 852/1.4656 ≈ 581，按 70px 截断等于只剩 12% 的高度）。
- **判据（探针必须全 true）**：
  1. 393×852 上引导卡**正文至少 3 行可见**（`.gbody` 的 `clientHeight ≥ 3 × lineHeight`，用 Range 数不同 top ≥ 3 也行）；
  2. 三枚 `.gbtn`（含主按钮）**全部在视口内**且 `elementFromPoint` 命中自己；
  3. 引导卡**不遮住**「开张营业 / 配方 / 上一个下一步要点的那个目标」（用 `elementFromPoint` 逐个验，
     引导卡自己覆盖到的目标要排除——`guide-target` 那个呼吸描边的元素就是它要指的东西，**它必须可点**）；
  4. 375×667、320×640 两档同样成立（正文 ≥3 行这条在 320 上允许降到 ≥2 行，写进探针里说明）。

### M03（中·手机）开张对话框要竖滚才见店名与「开张营业」

- 玩家原话：「开张对话框要竖滚才见店名与『开张营业』」。
- **已量到的根因**：`game/src/ui/setup.css:198` 的 `@media (max-width:720px)` 把 `.sitegrid` 从
  三列换成 `1fr`（三张店卡竖着叠），`.setupbox` 又是 `max-height:92vh; overflow:auto` ⇒ 店名行
  （`.namerow`）与页脚（`.sfoot`，含「开张营业」）被推到滚动区之外。
- **判据**：
  1. 393×852 上 `.ninput`（店名输入框）与 `.sbtn.main`（开张营业）**一进页面就在视口内**，
     且 `elementFromPoint` 命中自己（不是被遮住）；
  2. `.setupbox` 的 `scrollTop === 0` 时两者都可见（即「不需要先滚」）；
  3. 375×667 与 320×640 也成立；
  4. 三张店卡仍然**都看得见或都可达**（不许为了塞进首屏把店卡砍成不能选）。

### M05（中·手机）配方面板滑杆与实时评分不同屏；浇头排要横滑

- 玩家原话：「配方面板滑杆与实时评分不同屏；浇头排要横滑」。
- **结构事实**（`game/src/ui/panels/recipe.ts:70-112`）：`.rgrid` 两列 ——
  左 `.rcol`（菜单 / 汤底 / 8 参滑杆 / 主料 / 份量 / 粉型 / 5 参滑杆 / 进货 / 招牌 / 售价），
  右 `.rcol.narrow`（`实时评分`：`[data-scorebig]` + 等级 + 四维 `[data-flavors]` + `[data-pairs]`）。
  竖屏下 `.rgrid` 变成单列 ⇒ 右列排到左列**之后**，玩家要滚过十几个区块才看见评分。
- **判据**：
  1. 393×852 上配方页「任一 `input[type=range]`（滑杆）」与「`[data-scorebig]`」**同屏可见**
     （两者 bbox 都在视口内，且 `elementFromPoint` 命中自己）；
  2. 滚到汤底 8 参、米粉 5 参、售价三处滑杆时，评分那一块**仍在视口内**（sticky 或吸顶摘要条都行）；
  3. 评分块的四个数字（总分 / 等级 / 四维）**一个都不许删**（信息不许砍，只许换位置）；
  4. 375×667 与 320×640 上「滑杆与评分同屏」这条允许退一步为「滚到任一滑杆时评分可见」，写进探针说明。

---

## 三、文件所有权（越界即冲突，主窗会拒收）

### 你可以改

| 文件 | 允许范围 |
| --- | --- |
| `game/src/ui/guide.css` | 整个文件 |
| `game/src/ui/guide.ts` | 整个文件（若为了「三键钉底」需要包一层容器，只许加 wrapper + class，**不许改引导的步骤逻辑与文案**） |
| `game/src/ui/setup.css` | 整个文件 |
| `game/src/ui/setup.ts` | 整个文件（同上：只许动结构与 class，不许改建店规则与文案） |
| `game/src/ui/panels/recipe.ts` | 结构/顺序/class，**不许删任何读数与文案** |
| `game/src/ui/panels/recipe-boxes.ts` | 仅在需要给评分块加 wrapper 时 |
| `game/src/ui/hud.css` | **只许配方那两段**：`/* 配方页 */`（915 行起）到 `.portions`（约 1220 行）之间与 `.rcol .qbox`（2435–2448）之间的规则；新加规则请写在这两段附近 |
| 新建 `tools/gate/mb5b_probe.py` | 你的探针 |
| 新建 `docs/引导与配方同屏MB5′-2026-12-05.md` | 你的文档 |
| `game/data/evidence/mb5b-2026-12-05/**` | 你的截图与探针产物 |

### 你**不许**碰

- `game/src/ui/hud.responsive.css`（主窗独占：顶栏日期、`#cook`、`#float` 都在里面）
- `game/src/ui/hud.ts`（主窗独占）
- `game/src/ui/hud.css` 除上面那两段之外的任何一行（`.date` / `#cook` / `#float` / `.frenzy` / `.sechd.hot` 全是主窗的）
- `game/src/ui/panels/shop.ts`、`shop-sections-a.ts`、`shop-sections-b.ts`（P01 在主窗）
- `game/src/sim/**`、`game/src/data/**`（数值与文案表一律不许动）
- `docs/ACCEPTANCE.md`、`.junshi/ledger.md`、`deploy/**`、`game/public/sw.js`、`tools/gate/*` 里已有的其它探针
- `package.json` / `vite.config.*` / 任何依赖

新发现的缺口从 **P751** 起编号，写进你自己的文档「新缺口」一节，**不要**去改 ACCEPTANCE。

---

## 四、硬约束（八条，逐条都被门验过）

1. **四种子必须逐位不变**（只改界面 ⇒ 数值不许动）：144,863 / 139,036 / 150,944 / 102,917；
   现金 373,585 / 553,492 / 545,995 / 438,065。你不许跑替身（主窗统一跑），但**不许改任何 `sim/**`** —— 这就是保证。
2. **字号地板**：竖屏真实像素 ≥ 9.5（`--pd-fs-xs` 一档已经在地板上，别再往下压）。
3. **焦点环走产品自带的两色环**（`outline: 3px solid var(--ink)` + `box-shadow: 0 0 0 2px var(--paper)`），
   新加的按钮不许自己发明颜色；`prefers-contrast: more` 下也要能看清。
4. **每屏要有初始焦点**：开张对话框打开时焦点落在第一个可选店卡或店名输入框；引导卡出现时不许抢走页面焦点。
5. 不许用 `position: fixed`（本作 HUD 是 stage 缩放布局；`setup` 那个 `.setup` 已经是 fixed，沿用可以，别新增）。
6. 不许把 `#tray .chips` 的横滚改成换行（它是手机端唯一的浇头入口；横滚已经能用，M05 只需要保证**滑杆与评分同屏**）。
7. **禁跑**：`npm run -s build`、替身（`probe:standin`）、`eye_gate`、`ai_gate`、`playthrough_gate`、
   `framediff --save-baseline`、`deploy`。跑 `cd game; npx tsc --noEmit` 与
   `cd game; npx vitest run --no-file-parallelism src/ui/...` 就够；全量 vitest 与五个门主窗跑。
8. **每 30 分钟落盘一次**（commit 到你自己的分支，**不要 push**）。

---

## 五、必跑命令

```powershell
cd D:\项目\REA\REA\重构\老友粉店\game
npx tsc --noEmit
npx vitest run --no-file-parallelism src/ui        # 只跑你在动的目录
cd ..
npx vite preview --port 4247 --strictPort          # 另起一个 job；preview 只听 IPv6，URL 写 http://localhost:4247/
python -X utf8 tools\gate\mb5b_probe.py            # 全 true
```

- 探针要连**真界面**（Playwright）。进店套路（照抄，别自己发明）：
  `.sitecard[data-site="alley"]` → 关对话框前先把 store 选好 → `[data-chips] .chip` → `[data-open]` → 关引导。
- 截图落 `game/data/evidence/mb5b-2026-12-05/<probe>/`。

---

## 六、`mb5b_probe.py` 建议判据表（12–16 条，够用就好）

| # | 判据 | 类型 |
| --- | --- | --- |
| 1 | `guide_body_three_lines` | 运行时（393×852） |
| 2 | `guide_three_buttons_visible` | 运行时 |
| 3 | `guide_does_not_cover_target` | 运行时（`elementFromPoint`） |
| 4 | `guide_ok_two_more_viewports` | 运行时（375×667 / 320×640） |
| 5 | `guide_css_has_no_seventy_cap` | 源码（`max-height:70px` 不许再出现在窄屏段） |
| 6 | `setup_name_and_button_first_screen` | 运行时（393×852，`scrollTop === 0`） |
| 7 | `setup_ok_two_more_viewports` | 运行时 |
| 8 | `setup_all_three_sites_reachable` | 运行时（三张店卡都能点/滚动可达） |
| 9 | `recipe_slider_and_score_same_screen` | 运行时（393×852） |
| 10 | `recipe_score_sticky_while_scrolling` | 运行时（滚到 8 参 / 5 参 / 售价三处，评分仍在视口） |
| 11 | `recipe_readouts_not_removed` | 源码（`data-scorebig` / `data-grade` / `data-flavors` 三处仍在 recipe.ts） |
| 12 | `no_pageerror` | 运行时（console error 0，按来源 URL 白名单 `/laoyou-api/`） |
| 13–15 | 三条**判别力**（把修法撤回，探针必须变红） | 源码/运行时 |

判别力是这一批的重点：每条门都要能证明自己会红（上一批我们踩过「`visibility:hidden` 让几何判据假绿」）。

---

## 七、这台机器的坑（七条，全是踩出来的）

1. `python -X utf8 -c "…中文…"` 在 PowerShell 必坏 ⇒ 落 `game/.tmp_*.py` 再跑（首行 `# -*- coding: utf-8 -*-`）。
2. `Set-Content -Encoding utf8` 会加 BOM ⇒ 用 `edit`/`write`；已加 BOM 用 `encoding='utf-8-sig'` 读、`utf-8` 写回。
3. `vite preview` **只听 IPv6** ⇒ URL 写 `http://localhost:4247/`，写 `127.0.0.1` 报 `ERR_CONNECTION_REFUSED`。
4. `window.__laoyou.state` **不是函数**（别调它）；要设状态用既有探针里的 `__laoyou.set`/`refresh` 套路。
5. 面板缓存键：加了状态字段就同步 `renderX` 的 key（踩过 13 次）。
6. 后台 job 上限 10 个，旧的先 `job_kill`。
7. PowerShell 的 `>` 重定向写成 **UTF-16LE**，日志要 `decode('utf-16')` 再剥 `\x1b\[[0-9;]*[A-Za-z]` 才能 grep。

---

## 八、交付（九格，缺一件算没做完）

1. 代码（guide / setup / recipe）
2. 单元测试（若动了计算或判定；纯样式改动请至少补一条结构测试）
3. `tools/gate/mb5b_probe.py`（全 true，含 3 条判别力）
4. 截图落 `game/data/evidence/mb5b-2026-12-05/`
5. `docs/引导与配方同屏MB5′-2026-12-05.md`（写清：开罗怎么做的 / 本作怎么做的 / 判据 / 探针清单 / 新缺口 P751+ / 复现命令）
6. commit 到 `batch/guide-recipe`（**不要 push、不要合 main**），commit message 用 `feat(ui): batch MB5' (次窗) - …`
7. 回话给我（`session_send` 到 `cs_K0xBRZbDid` 或用回复通道）：**改了什么 / 三条判据的实测读数 / 探针多少条全 true / 新缺口号 / 你最怕被下一次改动冲回去的两处**
8. 临时文件（`game/.tmp_*`）在交付前删干净
9. **不要**改 ACCEPTANCE / ledger / 不要部署 —— 主窗合并后统一做

---

## 九、为什么这三条值得一批

报告里 M02/M03 是**玩家进游戏的头两屏**：引导卡看不见按钮 = 不知道下一步点哪；开张对话框要滚才知道怎么开张 =
第一次玩就卡住。M05 是**老玩家的高频操作**：调一碗粉的味道时要一边看评分一边推滑杆，现在得来回滚。
三条都在手机档，都不动数值，都能用「同屏可见」这一个量尺验 —— 一次量完，一次重存帧差。

---

## 十、交付块（MB5′ · 2026-12-05 · 次窗）

| # | 交付件 | 内容 |
| --- | --- | --- |
| 1 | 代码 | `game/src/ui/guide.css`（窄屏 `.guide` 整段重写：`max-height:min(52%,420px)` + flex 列 + `.gbody{min-height:0;overflow:auto}` + `.gfoot{flex:0 0 auto}`）· `game/src/ui/setup.css`（窄屏 `.setupbox` flex 列不滚 + `.sitegrid` 自己滚 + `.namerow/.sfoot` 钉住）· `game/src/ui/hud.css`（配方段追加 `@media (max-width:520px){ .rcol.narrow{position:sticky;top:0;max-height:min(46vh,340px);overflow:auto} }`）。**未碰** `hud.ts` / `hud.responsive.css` / `panels/shop*.ts` / `sim/**` / `data/**`。 |
| 2 | 单元测试 | **新增 `game/tools/mobile-fold.test.ts`（3 例）**：读 CSS 源码钉住 guide/setup/hud 三段窄屏契约。放 `tools/` 是因为 tsconfig 的 include 只有 `src`，`src` 里 `import "node:fs"` 会让 tsc 报 TS2591。真改源码反证：把 `guide.css` 改回 `70px` ⇒ M02 用例红；还原后绿、`TMP-MB5-UNIT` 残留 0。 |
| 3 | 探针 | **新建 `tools/gate/mb5b_probe.py`，44 条全 true**（A 源码 7 / B 运行时 33 / C 判别力 3 / D `sw_cleared` 1）。三条判别力实测：`discriminative_guide_cap` 3/3→0/3（卡高 134.3→47.8）· `discriminative_setup_overflow` 按钮 y 575–614→790.4–829.4（375×667）· `discriminative_recipe_sticky` 总分 y 149.7→−3383.9。另做**真改源码**反证：`guide.css` 换回 70px ⇒ 39/44（三档 `guide_three_buttons_visible` `in=True hit=False` + C1），还原 44/44、`TMP-MB5-RED` 残留 0。 |
| 4 | 截图 | `game/data/evidence/mb5b-2026-12-05/mb5b_probe/`：`setup-{393x852,375x667,320x640}.png` · `guide-*.png` · `recipe-*.png` · `red-guide-70cap.png` · `red-setup-whole-scroll.png` · `red-recipe-not-sticky.png` · `probe.json`。 |
| 5 | 文档 | `docs/引导与配方同屏MB5′-2026-12-05.md`（八节：开罗取证对照 / 三处改法 / 三档读数表 / 探针清单 / 新缺口 P751–P756 / 最怕被冲回去的两处 / 复现命令；并写明「本批禁 build ⇒ 读数来自 dev server」「开罗侧无 UI prefab，像素级对照拿不到」）。 |
| 6 | commit | 见下（分支 `batch/guide-recipe`，**未 push、未合 main**）。 |
| 7 | 回话 | 已 `session_reply` 给 `cs_K0xBRZbDid`：改了什么 / 三条判据读数 / 44 条全 true / P751–P756 / 最怕被冲回去的两处。 |
| 8 | 临时文件 | 交付前删净（`.tmp_mb5_*` / `.tmp_guide_good.css` / `.tmp_dump.py` / `.tmp_dbg*.py` / `.tmp_mut_unit.py` / `.tmp_fix_test*.py` / `.tmp_move_test.py` / `.tmp_bom.py` / `mb5b_probe.py.bak`）。 |
| 9 | 边界 | 未改 ACCEPTANCE / ledger / deploy；未跑 build / 替身 / eye / ai / playthrough / framediff --save-baseline。 |

### 三条判据的读数（一句话版）

- **M02**：卡片高 47.8/45.6/38.9 → **134.3/133/149.9 屏幕 px**，三键 `inView` **0/3 → 3/3 且全部可点**。
- **M03**：三档「店名」与「开张营业」**全部落到首屏**（393 按钮 y760–799 / 375 y575–614 / 320 y548–587），三张店卡仍可达可选中。
- **M05**：滚到汤底/米粉/售价任一滑杆，总分都在视口内（245.7/242.4/260.3 与 149.7/163.4/105.3），四个读数一个没删。

### 新缺口

**P751** 滑杆热区 69.6×10.9 屏 px（要动 DOM）· **P752** 引导三键 18.9 屏 px 未到 44 · **P753** 店卡区无「还能往下滚」提示 · **P754** 探针只在 dev server 验过、dist 未回归 · **P755** `.gfoot` 按钮顺序无结构断言（需 jsdom/playwright 单测）· **P756** 窄屏焦点环是否被 `overflow:hidden` 裁掉未验。

### 最怕被下一次改动冲回去的两处

1. `hud.css` 里 `.rcol.narrow` 的 **`max-height:min(46vh,340px)`** —— 被人「统一评分列宽度/高度」时删掉，`sticky` 还在、看起来没坏，滚到售价那屏评分又被容器底边顶走（y = −3383.9）。
2. `guide.css` 的 **70px 封顶** —— 桌面窄窗曾需要它、旧注释还在，下一次「桌面窄窗适配」很可能加回来，而运行时只看得到「卡片还在」。
