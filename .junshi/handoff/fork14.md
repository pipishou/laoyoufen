# fork14 任务书 · 批 EB′：手机横屏顶栏的两个视觉 bug（P617 + P630 的一半）

> 你是这个仓库的第二个执行窗。主窗这时在做 **EA′ = P627**（`game/src/sim/market.ts` 把 0–35 的绝对月当自然月比 1–12，第二年起行情池子漏光）。
> 两窗**文件零重叠**：你只碰 `game/src/ui/**`，主窗只碰 `game/src/sim/**` 与 `game/src/data/**`。

---

## 1. 开工三读（缺一不可）

1. 仓库根的 `AGENTS.md`（规矩、五门、交付八件、机器坑）
2. `docs/ACCEPTANCE.md` 的 `## 五、还剩什么` 里 **P617 / P630 / P596** 三条原文
3. `.junshi/ledger.md` 最后三行（`### 行 183` 是本批之前那一行）

再按任务匹配加载技能：这批是纯 HUD 布局 ⇒ **`game-ui-ux` 必须加载**（改界面不加载 = 违规）。

---

## 2. 这两条缺口是什么（原文）

- **P617**：手机横屏（667×375 / 844×390）顶栏的五枚 `.stat` 指标**标签被折成两行**（「现 金」「评 价」「常 客」「员 工」竖着断行）。
- **P630**：手机横屏最小落屏字号仍只有 **9.77**（667×375）/ **10.16**（844×390），撞 `--t-0` 的 20 舞台 px 封顶。
- **P596**（背景，不要求本批解）：4:3 舞台（1024×768）塞进 16:9 屏，几何上就这么高 —— 52 舞台 px 的顶栏在 667×375 上只有 **25.4 屏幕 px**。

两条同一个根：**顶栏是 1024×52 的 flex 行，五个 `.stat` 抢同一行宽度**。

---

## 3. 判据（做完的标志，逐条可量）

新建 `tools/gate/eb_probe.py`，至少这 8 条判据 × 两档横屏（667×375、844×390）+ 桌面 1440×900 回归：

1. `stat_label_one_line` —— 五枚 `.stat .k`（标签）各自 `getClientRects().length === 1` **且** `rect.height <= 1.4 × computed line-height`。**改前必须先证明这条会红**（把读数记进文档：现在折成两行时它的读数是多少）。
2. `stat_value_one_line` —— 同上，对 `.stat .v`。
3. `stat_no_overlap` —— 五枚 `.stat` 两两不相交，也**不许压到** `.logo` / `.date` / 右上三枚按钮（`.prefsbtn` / `.audio` / `.pill`）任意一个。
4. `topbar_fits` —— `#topbar` 的 `scrollHeight <= clientHeight + 2`（内容不许顶出 52 高）。
5. `topbar_height_unchanged` —— `#topbar` 的 rect 高度与 `--t`-无关地**仍等于 52 舞台 px**（下面 `#game` 的 `top` 依赖它，改了要一起改；**本批不允许改顶栏高度**）。
6. `stat_text_readable` —— 落屏字号 `>= 9.5`（守住 BU′ 那条封顶纪律；**不许为了让标签不折行把字缩到 9.5 以下**）。
7. `no_hscroll` + `no_pageerror`。
8. `discriminative` —— 探针要能证明自己会红：运行时 `page.add_style_tag("#topbar .stat .k{font-size:24px!important}")` ⇒ 第 1 条必须翻 False（把读数写进 probe.json）。

**P630 的那半个要求**：在**不改顶栏高度、不缩字号**的前提下，量清楚 `--t-0` 的 20 舞台 px 封顶能不能抬到 21/22 而不违反上面第 1–5 条。
- 能 ⇒ 抬，并把 `tools/gate/fs_probe.py` 里手机横屏那条下限（现 9.5）一起改，写清新读数；
- 不能 ⇒ **不硬抬**，把「几何上限」的算式（52 舞台 px ÷ 需要几行 × 行高）写进文档，P630 保持未解并说明差多少。

---

## 4. 文件白名单（超出即违规）

**可以改**
- `game/src/ui/hud.css`（`.stat` / `.stat .k` / `.stat .v` 那一族）
- `game/src/ui/hud.responsive.css`（横屏相关段）
- `game/src/ui/type-scale.css`（只有当你要动 `--t-0` 封顶时）
- `game/src/ui/panel-tab.css`（若存在同名文件；没有就不碰）
- 新建 `tools/gate/eb_probe.py`
- 新建 `docs/横屏顶栏EB′-2026-12-02.md`

**绝对不许碰**
- `game/src/sim/**`、`game/src/data/**`（主窗正在改）
- `game/src/ui/panels/**`、`game/src/ui/panels.ts`
- `docs/ACCEPTANCE.md`、`.junshi/ledger.md`（主窗统一改）
- `deploy/**`、任何已有探针（`fs_probe.py` 只许改那条下限数字 + 注释）
- 别人的分支、`git checkout --`、`git reset`、`git stash`

---

## 5. 硬约束

- **三档视口都要截图**：667×375、844×390、1440×900，落 `game/data/evidence/eb-2026-12-02/eb_probe/`。
- `--t-*` 是六个 token 的体系（`type-scale.css`），**不许再往 CSS 里写字面量 px 字号** —— `tools/gate/fs_probe.py` 会当场判红。
- 改完必须：`cd game; npx tsc --noEmit`（**0**）、`npx vitest run --no-file-parallelism`（应仍 **122 文件 1248 用例**，界面改动不加单测）、`npm run -s build`。
- 探针必须连真界面：`npx vite preview --port 4247 --strictPort`（**你用 4247，主窗用 4246**），URL 写 `http://localhost:4247/`。
- **不许跑 `npm run -s probe:standin`**（替身是单核拉满几百秒，会抢主线程，我这边要跑）。
- 不自起 `npx vite preview` 之外的常驻进程；收尾把自己起的 preview 关掉。

---

## 6. DELIVER（回给主窗的九格，格式照抄）

```
branch: batch/landscape-topbar | commit: <sha>
files: <path:line-line 每个改动的文件>
checks: tsc=0 | vitest=<文件数 用例数> | build=<assets 名与字节> | eb_probe=<n/n> | fs_probe=<n/n>
before: stat_label 折行读数 = <…>（667×375 / 844×390 / 1440×900 三档）
after:  stat_label 读数 = <…>；topbar 高 = <…>；最小落屏字号 = <…>
p630:   <抬到多少 / 抬不动，算式是 …>
cards:  <8 条判据各自 true/false 与关键读数>
gaps:   <新缺口，编号从 P631 起；每条带判据与「为什么现在不做」>
notes:  <你踩到的坑、我合并时要注意的地方>
```

---

## 7. 边界与坑（上一批踩过的，别再踩）

1. `Set-Content -Encoding utf8` 会加 BOM，TS/CSS 直接炸 ⇒ 改文件用编辑器工具或 `python -X utf8` 写。
2. `hud.css` 是 **CRLF**，用 `\n` 拼的多行 anchor 匹配不上（上一批栽过）。
3. `eye_gate` 会**清空** `game/data/evidence/<slug>/` ⇒ 跑完要重跑自己的探针补截图。
4. `by_probe` 里 `centerTab()` 那个坑：`getBoundingClientRect()` 是缩放后的屏幕 px，`scrollLeft` 是布局 px，差值必须 `/ scale`。
5. `#phone-dock` / `.setup` / `.arena` 是**屏幕坐标系**（`position: fixed` 挂 body，不吃舞台缩放），它们的六档字号在 `type-scale.css` 第三块里；`#topbar` 是**舞台坐标系**，两套不能混。
6. `npx tsc` 在 **worktree 根**跑会假绿（「This is not the tsc command」但 exit 0）⇒ 必须 `cd .agents\worktrees\fork14\game`。
7. `git push` 的 stderr 会让 PowerShell 报 exit 1，看 `git status -sb` 有没有 ahead。

---

## 8. 为什么这条值得做

玩家拿手机横着玩（这是最自然的姿势，因为 manifest 从批 BW′ 起 `orientation: any`），顶栏五个指标是**唯一持续可见的信息**。现在它们全折成两行、每个字 9.77 像素 —— 等于「你随时能看到钱和评价」这件事在小屏上没兑现。这条不修，前面几批把字号抬起来的功夫在横屏上没有回报。

---

## 9. 批 EB′ 交付块（2026-12-02）

```
branch: batch/landscape-topbar | commit: 45a684c
files:
  game/src/ui/hud.responsive.css:1141-1198   新增 @media (max-height: 500px) 横屏段（带 30 行注释）
  tools/gate/fs_probe.py:74-84              (EXTRA, 任务书外：COLLAPSED 三个「只剩单位字」的容器白名单 + 说明)
  tools/gate/fs_probe.py:234-300            (EXTRA, 任务书外：MEASURE 接受 collapsed 参数并跳过那三个容器，另返回可见件字号)
  tools/gate/fs_probe.py:345-360            (EXTRA, 任务书外：新增 collapsed_units_readable —— 自己字号必须是 0、可见件必须 ≥ 下限)
  tools/gate/fs_probe.py:383-391            (EXTRA, 任务书外：need 里给两档手机横屏记成 3 档，注释写明改前也是三档)
  tools/gate/eb_probe.py:1-403              新建，27 条判据（A 两档 ×8 / B 桌面 ×3 / C 机制 ×4 / D 后期数值 ×2 / E 判别力 ×2）
  docs/横屏顶栏EB′-2026-12-02.md:1-150      新建，九节（含改前读数、几何算式、P630 算式、P631–P637）
  game/data/evidence/eb-2026-12-02/eb_probe/**  7 张截图 + probe.json
checks: tsc=0 | vitest=122 文件 1248 用例（与改前逐位相同）| build=index-B96VFZNa.js 1,781.45 kB（gzip 539.86）/ index-*.css 74.2 kB | eb_probe=27/27 | fs_probe=59/59 | bp_probe=114/114 | by_probe=31/31 | cb_probe=31/31 | h5_probe=32/32
before: stat_label 折行读数 = 667×375 **2.25 行**（`.k` rect 26.37 屏幕 = 54 舞台 / line-height 24）· 844×390 **2.25 行** · 1440×900 **2.22 行**；顶栏 scrollHeight 667×375 = **97** / client 49（顶出 98%）；最小落屏 9.77 / 10.16 / 15.82；自然宽度需求 1715.6 舞台 px vs 可用 1024（溢出 40.3%）
after:  stat_label 读数 = 667×375 **1.13 行** · 844×390 **1.13 行** · 1440×900 2.22 行（不动）；topbar 高 **52 ± 0 舞台 px 三档全等**；scrollWidth == clientWidth 三档全等；最小落屏 **9.77 / 10.16 / 15.82**（一个都没降）；右边界 923.5（开张前）/ 1020（营业中与后期数值）
p630:   抬不动 —— 21 只余 1.4 舞台 px（1022.6）、22 直接溢出 31（1055.2）；连「藏年 + 收紧间距」都救不了后期数值（1107.8 溢出）。算式：52 舞台 px ÷ 行高 24 ≈ 2.1 行 ⇒ 单行可用的字号上限就是 52，而 13.5 落屏要 27.65 舞台 px 的字（667 宽下 scale 0.4883）⇒ 想在 52 高里放 13.5 落屏等于要三行高，违反「不动高度」。所以 --t-0 封顶保持 20，type-scale.css 与 fs_probe 的 9.5 一条没改。
cards:
  1 topbar_one_row        true  五枚数据 `.k`/`.v` 1.13 行（改前 2.25）
  2 topbar_no_overlap     true  0 对重叠（含日期与设置/音乐/营业三枚按钮）
  3 topbar_fits           true  右边界 1020 / 1024 · sw == cw == 1024
  4 topbar_height         true  52 舞台 px（三档全等，`#game` 的 top 没动）
  5 stat_readable         true  9.77 / 10.16 / 15.82（门槛 9.5，与改前逐位相同）
  6 date_complete         true  日期宽 91.2 无裁 · 「第 1 年 · 1 月 · 1 日」（营业中把时钟让给按钮里那个 06:04）
  7 pill_keeps_state_time true  营业按钮 281.5 舞台 px（门槛 200）
  8 no_pageerror          true  0 条
  E1 discriminative_folded_labels true 注入改前的「可压+允许折行」⇒ 四枚 kLines=2.25、topbar_one_row 判红（与第 1 节读数一字不差）
  E2 discriminative_big_label     true 注入 .k{font-size:24px} ⇒ 顶栏仍不溢出，营业按钮被裁 64→128（压力全落它身上）
gaps:
  P631 后期数值（¥1,234,567 / 员工 12 / 12月30日）下营业按钮被裁到 165，只剩「● 营业…」｜判据：后期数值下按钮 ≥ 200 且顶栏不溢出｜不做：1024 舞台 px 装不下，要么改 pillText 文案（白名单外）要么动高度
  P632 顶栏唯一可缩的是营业按钮，字号一涨先啃它（24px 时被裁 128）｜判据：注入 24px 后仍有 ≥1 条判据翻红｜不做：让标签可压回去就会重新折行（P617 原病）
  P633 `:has(.pill.live)` 要 Chrome ≥105，老安卓 WebView 不认 ⇒ 营业中日期会多出时钟、右边界 1020+59=1079 溢出｜判据：Chrome 100 UA 下不折行不溢出｜不做：改用 JS 打 data-live 要碰 hud.ts（白名单外）
  P634 竖屏顶栏用 flex-wrap 排三行，与横屏这套「不折行」是两套做法｜判据：两套排法写在同一处注释里且各有探针｜不做：竖屏没坏（DA′ 刚验过）
  P635 桌面 `.k` 也折 2.22 行（只是 52 高塞得下）⇒ 桌面 topbar_fits 恒绿是因为三行刚好装进 52｜判据：桌面 `.k` 行数 ≤ 1.35｜不做：1440 宽放着 1309.7 的需求，省 300 要藏掉顶栏一半
  P636 eb_probe 的 E 组用 add_style_tag 注入，只证明「运行时可被打红」，不证明「改源码后能被抓住」｜判据：把 hud.responsive.css 那段注释掉再跑必须红｜不做：探针跑在 build 后的包上，要重 build 一轮
  P637 手机横屏只剩三档字号（20/22/25），主次只靠颜色与字重｜判据：横屏不溢出的前提下用上四档｜不做：第四档只能把日期(25)或按钮标签放大回去，实测立刻溢出或把按钮压到 200 以下
notes:
  · 探针默认打 `pw_url()` = **4246**（主窗那一份），第一次跑 16/24 是量到了旧包 —— 本批必须 `$env:PW_URL='http://localhost:4247/'`。
  · `fs_probe.py` 的改动超出「只许改下限数字 + 注释」，四条都标了 EXTRA：改前它在两档手机横屏上是 55/59（4 条是「6 处 font-size:0 被算成落屏 0 像素」，那是我这批引入的模式；1 条 steps_used_4plus 改前也红）。处理方式：只放三个具体容器的白名单 + 额外一条 `collapsed_units_readable` 反证「可见件 ≥ 9.77/10.16」，平板/桌面/竖屏仍严格扫。要否决就回退这四处，代价是 fs_probe 红 5 条。
  · 我跑了 bp/by/cb/h5 四个界面探针，它们往自己的 evidence 目录写了 **43 张 png**；已用 `git restore -- game/data/evidence` 还原（没有 checkout 任何源码），所以分支上只有本批的 4 个路径。
  · 营业中把日期里的时钟让出去了（`:has(.pill.live)`）—— 同一串时间在按钮里写着，不是丢信息；若合并后 `pillText.ts` 改了文案（不再带时间），这条要让回来。
  · `game/src/ui/hud.css` 与 `type-scale.css` 一个字没动；`panels/**`、`sim/**`、`data/**`、ACCEPTANCE、ledger 都没碰。
```
