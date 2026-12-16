# 批 MB55′ 任务书（fork52）· 「去店铺」直达扩店 + 极端值下的常客/喜好入口

> 派活方：主窗｜日期：2026-12-16｜目标：P1205 + P1202
> 形状：存量改造，只动界面层。

## 〇 工作树与分支

- 工作树：`D:\项目\REA\REA\重构\老友粉店\.agents\worktrees\fork52`（旧树已回收勿引用）
- 起手：`git checkout -B batch/mb55-shop-goto main`（main = `444457ef`）
- 端口：dev **4251** / preview **4252**（`--strictPort`，用完自停；别用 4249/4250，那两给 fork51）
- 只许写：`game/src/ui/panels.ts`、`game/src/ui/panels/shop.ts`、`game/src/ui/panels/collection.ts`、`game/src/ui/hud.ts`、`game/src/ui/main.ts`（仅透传调用点）、`game/src/ui/hud.css`/`hud.responsive.css`（如需要）、新测试 `game/tools/mb55.test.ts`、`tools/gate/mb55_probe.py`、`docs/批MB55-去店铺直达-2026-12-16.md`、`game/data/evidence/mb55-2026-12-16/`
- 不许写：`game/src/sim/**`、`tools/gate/mb52_probe.py` 的期望值（`data-tight` 隐藏 `.stat[data-regs-stat]` 的 CSS 字面被 `mb52.test.ts:87-90` 钉着 —— **只许增不许改这两条字面**）、别的工作树、`docs/ACCEPTANCE.md`、`.junshi/ledger.md`、`runs/mb53|52/**`
- 四种子逐位不变：69889 / 81324 / 85613 / 83044；不跑替身；SAVE_VERSION 不改
- 新缺口号从 **P1218** 起，最多用到 **P1222**

## 一 现场（主窗 12-16 23:00 实测）

### P1205 「去店铺 ↳」开了店铺页但不定位

- 已经做好的（MB52′，别回退）：`hud.ts:483` 打烊单按钮 `[data-day-goto-shop]`「去店铺 ↳」；点击委托在 `hud.ts:607-609`；`main.ts:287-296` 调用 `p.open("shop")` 然后 `refresh()`。
- `panels.ts:246-249` `open(tab)` 只做 `wrap.hidden=false; show(tab)`。
- `panels.ts:204-244` `show(tab)` 会把 `paneEl.scrollTop = 0` 且所有 `[data-body]` 的 `scrollTop = 0`；然后（`lastState && lastScore` 时）`renderPane(...)` 重画该页。
- `shop.ts:281-285` 扩店段是 `<div class="sec">`，抬头 `<div class="sechd${hotSeat}">店面 · 座位 N · 灶位 M</div>`，**没有 data 锚点**；扩店行 `data-act="buildexpand"`（205 行）。
- 问题：点「去店铺 ↳」到达的是店铺页**顶部**（换招牌 / 今日 / 门面），而打烊单说的是「店铺页的『打通隔墙，多摆两张桌』随时能买」「座位 +2」——在 375×667 / 390×844 上扩店段在首屏之下，玩家得自己往下翻（AI 玩家实测 30 天从未找到）。
- 要做：
  - 在 `shop.ts` 的扩店段加一个锚点（如 `<div class="sec" data-shop-expand>`），或给抬头加 `data-anchor="shop-expand"`（命名自定，写进文档）。
  - `panels.ts` 加「带锚点打开」能力：`open(tab, anchor?)` / `show(tab, anchor?)`，打开后滚动容器到该锚点位置（**只动滚动容器的 `scrollTop`，不许用 `scrollIntoView`** —— `panels.ts:212-219` 注释写着：scrollIntoView 首帧差门 768×1024 抓到整块位移；参照 `panels.ts:269-279` 是反例要知道它为什么在那里）。
  - 时机：`main.ts` 先 `p.open("shop")` 再 `refresh()`，`renderPane` 会重写 innerHTML 也会把滚动归零 ⇒ 锚点滚动必须发生在渲染之后（建议：在 panels 里记一个「pending anchor」，`renderPane` 完成后（或 rAF）按锚点算 `scrollTop`；不要靠调用方碰运气）。
  - 若锚点在首屏可见（1440×900），scrollTop 可以很小/0，但 375×667 / 390×844 必须 `scrollTop > 0` 且抬头在可视区上部（`rect.top` 落在 pane 顶部 ~40% 内）。
  - 手动切页签 / 关闭再开（不带锚点）时仍回到顶部（`show()` 原行为）。
- 判据（`tools/gate/mb55_probe.py`，`probe_watchdog.arm("mb55")`，可 `--mutate`）：
  - `a_goto_opens_shop`：打烊单点 `[data-day-goto-shop]` → 店铺 pane 可见、打烊单消失（mb52 已有，别退）。
  - `b_anchor_in_view_375`：375×667 → `scrollTop > 0` 且扩店段抬头 `rect.top` 在 pane 顶 40% 内、`rect.bottom` 在 pane 内。
  - `c_anchor_in_view_390`：390×844 同上（或 768×1024）。
  - `d_tab_switch_resets_top`：手动切到别的页签再切回店铺 → `scrollTop == 0`（原行为）。
  - `e_no_scroll_into_view`：源码断言 panels.ts 没用 `scrollIntoView`（新代码里；`data-beat-open` 老的那处不算）。
  - 消融红：`--mutate anchor`（把 scrollTop 归零 / 不滚）必须红。

### P1202 `data-tight` 时整格藏掉「常客 + 喜好」

- `hud.ts:327` 顶栏 `<div class="stat" data-regs-stat title="顾客的酸/辣/浓/淡偏好…"><span class="v" data-regs>0</span><span class="k">喜好</span><span class="v" data-likes>0/72</span>…`；`hud.ts:1619-1620` 写 `data-regs` / `data-likes` 的文本。
- `hud.ts:240` `topbarNeedsTight(...)`、`hud.ts:731-740` `measureTopbar()` 按量到的溢出打 `#topbar[data-tight]`；`hud.ts:279` `TOPBAR_TIGHT_GIVES_UP = ["年份","时钟","常客与喜好","间距 4→2","内边距 4→2"]`；`hud.ts:789` 注释：「窄屏：年份、常客与喜好先收起（时间在营业胶囊里，常客在图鉴里能看全）」。
- `hud.css` / `hud.responsive.css` 有 `#topbar[data-tight] .stat[data-regs-stat]{display:none}`（MB52′ 加进 `@media (min-height:501px)` 块；**这两条字面被 `game/tools/mb52.test.ts:87-90` 钉着，别改它们**）。问题是：真极端数值（长店名 + 现金 7 位 + 评价 999/999 + 客流 999 + 常客 15 + 喜好 72/72）触发 tight 后，屏幕**没有任何地方能看到常客数与喜好数**（`data-regs-stat` 整个 display:none；title 属性手机点不到；图鉴页 `collection.ts:222` 只有「口味喜好 X/Y」，没有「常客 N」）。
- 要做：在 `data-tight` 下，这两项**在别处仍有可点入口或一行汇总**。
  - 至少一条：顶栏里保留一个**可见**的小入口（文字含「常客 N」和「喜好 X/Y」或「常客/喜好」+ 两个数），可点 → 打开图鉴页（`collection`）；或在 `data-tight` 时给顶栏那格换成紧凑文字（不撑破顶栏）。若紧凑文字放不下（实测 long+max 溢出过 38–48 px），走「别处」：比如营业胶囊/设置菜单/图鉴页顶部一行。
  - **无论选哪条**，图鉴页 `collection.ts:222` 那一节加一行「常客 N」（`s.regulars` / `favoriteArchetypes(s)` 用现成纯函数，参考 `hud.ts:1619` 的取值 `favoriteArchetypes(s).length`）；图鉴本身已可打开，这算「别处入口」。
  - 顶栏**不许再溢出**：极端数据（长店名、现金 1,234,567、评价 999/999、客流 999、常客 15、喜好 72/72）在 1440×900 与 1280×720 下 `#topbar.scrollWidth <= clientWidth + 2`（**现在 tight 是靠藏格子才不溢出，你换紧凑入口后要重量**）。
  - 常态（不 tight）时顶栏外观不变（mb52 的 `a`/`b` 用例不许退）。
- 判据：
  - `f_tight_entry_visible`：极端数据 1440×900 → 有一枚 `checkVis` 的元素含「常客」数字（15）与「喜好」数字（72/72），且 `elementFromPoint` 命中（在顶栏或可见位置）。
  - `g_tight_entry_clickable`：点它 → 图鉴页打开，页面文本含「常客」与 15、含「喜好」与 72/72。
  - `h_no_topbar_overflow`：极端数据下 1440×900 与 1280×720 顶栏 `scrollWidth<=clientWidth+2`；375×667 竖屏不破（竖屏走另一套 CSS，`fb_probe` 有历史读数不必跑）。
  - `i_normal_unchanged`：常态（不 tight）时 `[data-regs-stat]` 可见（不 tight 数据），mb52_probe 18/18 不退。
  - 消融红：`--mutate regs`（把新入口藏掉）必须红。

## 二 必须不退

`mb52_probe.py` 18/18（a 顶栏日期不裁、b 弹窗藏 toast、c 去店铺按钮、d/e 月报文案、f 四种子）· `mb27b_probe.py` 19/19 · `mb27_probe.py` 14/14 · `mb30_probe` 21 · `framediff_probe` 30/30（你的改动动了 `panels.ts show()` 与店铺页面模板 —— **帧差基准里的 shop 状态会变**：`framediff_probe.py:341` 截 `.pane[data-pane='shop']`，若变了，重存那些状态并在回执写清「画面变了 + 哪些状态」；若没变，写明 30/30 通过）· `copy_gate` · 字体子集缺 0 · `tsc --noEmit` · 全量 `vitest run --no-file-parallelism`（用例只增不减）· `npm run -s build`。

## 三 交付前自检（回执逐条贴数字）

同 MB54′：tsc / 全量 vitest / build / mb55_probe 全 true / mb52 + mb27b + mb27 复跑 / framediff / copy_gate / subset-font --check / `git status -sb` 干净、未 commit main、未 push。

## 四 回报五段式

① 这批做了什么（文件 + 行号） ② 一句话是什么 ③ 数字怎么动 ④ 探针多少（mb55 真跑 + 消融红样 + 不退项） ⑤ 还剩什么 + 新缺口（从 P1218 起）+ 下一步建议。

**你是叶子节点，不要再往下委派。**
