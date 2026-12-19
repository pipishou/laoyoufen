# 批 MB74′ 任务书（fork51）· 手机主界面（HUD）重做：一屏一事、信息分级、卡片不裁字

> 派活方：主窗｜日期：2026-12-19｜来源：老板 m18491「手机端界面还是有问题…界面相互挤压…我的目标是简便的操作、简洁直观的界面，让人舒服的 UI」
> 先读（只读）：`docs/研究-游戏UI与人机交互-2026-12-19.md`、`docs/设计/手机UI重做-2026-12-19/design.json`、`docs/产品/手机UI重做-2026-12-19/product.json`、`.junshi/decision-cards/2026-12-19-手机UI重做方向.md`
> 主树 `game/.tmp_ui_diag.py`（临时诊断脚本，可读/可拷去改）在 360×800 上量出的原始读数见研究文档 §一。

## 〇 工作树与分支

- 工作树：`D:\项目\REA\REA\重构\老友粉店\.agents\worktrees\fork51`（旧树已回收勿引用）
- 起手：`git checkout -B batch/mb74-hud-mobile main`（main 已含本批方案提交：研究文档 + design.json + product.json + 决策卡 + 三份任务书）
- 端口：dev **4249** / preview **4250**（`--strictPort`；preview 只听 IPv6，URL 写 `http://localhost:4250/`；**用完自停**）
- **只许写**：`game/src/ui/hud.ts`、`game/src/ui/hud.css`、`game/src/ui/hud.responsive.css`、`game/src/ui/mobile.css`、`game/src/ui/phoneDock.ts`、新探针 `tools/gate/mb74_probe.py`、新单测 `game/tools/mb74.test.ts`、`docs/批MB74-手机主界面重做-2026-12-19.md`、`game/data/evidence/mb74-2026-12-19/`
- **不许写**：`game/src/ui/guide.ts`、`guide.css`（W3 的）、`panels*`（W2 的）、`index.html`、`game/src/sim/**`、`game/src/main.ts`、其它批探针（mb52…旧的都不许改）、别的 worktree、`docs/ACCEPTANCE.md`、`.junshi/ledger.md`、`runs/**`
- 四种子逐位不变 **69 889 / 81 324 / 85 613 / 83 044**（`git diff main -- game/src/sim` 必须 0 行）
- 新缺口号从 **P1324** 起（本批最多记 P1324–P1328 五条）

## 一 实测现状（360×800 CSS px，dsf2 is_mobile，2026-12-19 16:53，main@c5dbb10f + dist ceb7bb2b05）

| 位置 | 读数 | 问题 |
| --- | --- | --- |
| `.guiderestore`（`? 引导`） | rect x=296.1..355, y=96.3..140.2（58.9×44） | 与 `[data-openpill]`「● 开门营业」x=215..355, y=95.6..139.6 **重叠 59×44**，把主按钮压掉半截 |
| `#topbar .stat` ×5 | 每格 70 宽；常客/喜好折 4 行（格高 64.4）、今日客流折 3 行（48.3） | 五格挤成字堆；现金/评价这些一眼级信息没有优先级 |
| `#cook` | 175×80.6；`.cooknow` 高 43.9 放「等客落座 · 一碗约 6.0 分钟」22.4px 字 | 末行被裁（只见「一碗约 6.0」） |
| `#float`（老友粉分数卡） | 卡 175×80.6；内部内容实际高 **209.3**（含 `.mktrow.on` 市场行情 56.7） | 溢出 128.7px 被裁：只露前两行，四维/口碑看不到 |
| `#right`（候餐顾客） | 卡 350×109.7（y 496.3..606）；custlist 522.3..562.2、queue 562.4..588.7、queue sat 588.6..614.9、`.frenzy` 581.6..604.1 | **frenzy 与 queue sat 重叠 22.5px**；卡底 606 把两行裁掉 |
| `#tray` | 卡 350×68.9；`.trayttl` 338.8×23.8 里「浇头 · 点一下加进这碗 + 0/21」 | 标题被截（只看到半句） |
| `#toasts` | 两枚 toast 在 y 588..720 居中（90..270 宽） | 盖住候餐区、浇头盘与底栏页签 |
| `#bottombar` | y 674.9..800：6 个 `.btn` 56.3×44 + `.speedbox` 232.5×44 + `.status` 115×36.4 | 占 125px 高；页签能点（44 地板已在） |
| 场景区 | `#topbar` 底 145.7 → `#cook/#float` 顶 415.7，中间 ~270px 是场景 | 卡片挤掉太多场景 |

> 注：上面这些是 360×800 读数；375×667 / 390×844 也要自己量（MB64′ 的 mobile_probe 117/117 与 MB66′ 8/8 都只量「不横向溢出 / 触控地板 / 输入框字号」——它们没量「卡片内子元素溢出裁切」「两两重叠」「toast 挡按钮」，所以旧门是绿的）。

## 二 要你做的（改法自定，判据见 §三；下面给方向）

1. **信息分级（顶栏）**：
   - 一眼级：现金、评价（数字+星）、日期——常驻、**不折行、不被裁**；
   - 在场级：今日客流——压成短行（如「客流 0/200」）；
   - 收起级：常客 / 喜好 / 员工——**不再各占一格折 3–4 行**；合并成一条小字（如「常客 0 · 喜好 0/72 · 员工 0」）或可点展开的详情；总高度要省出来。
   - 不许丢信息（玩家还能看到这些数），只许改排布/层级。
2. **行动行**：`设置 / 音乐 / 热潮 / ● 开门营业`。主行动「● 开门营业」= 唯一主按钮：**文字完整不折行不被裁、命中中心返回自身或子节点、宽 ≥120 屏 px、高 ≥44**；次级按钮可缩成图标/更窄（保持 ≥44×44 命中区 + `aria-label`/`title`，文案红线 copy_gate 照旧）。别让 `? 引导` 再压任何东西。
3. **`? 引导` 恢复按钮落位（归你）**：W3 正在重写 `guide.ts/guide.css`，所以**你不要改 guide.css**；在 `game/src/ui/mobile.css` 里用更高特异性（如 `#hud .guiderestore{...}`，mobile.css 在 index.html 最后加载）覆盖手机位置。要求：360×800 / 375×667 / 390×844 / 360×640 下 `.guiderestore`（先点 `[data-guide-hide]` 让它出现）**与任何 button、`[data-tab]`、`[data-top]`、`[data-openpill]`、`.mtabs button` 的相交面积为 0**、≥44×44、完整在视口内。位置你定（顶栏第一行空白处、场景区角落、底栏某处都行——只要探针量得到零重叠）。
4. **`#float` 菜品卡不许裁**：卡内内容（老友粉 · 味道 68 / 汤·粉·魅·门店 / 售价·成本·毛利 / 四维 / 市场行情行）重排：只留「一眼能读的」两行（招牌 + 味道分/等级 + 四维压成 mini 条或一行）；`.mktrow` 行情不要塞这张小卡（移到 toast/详情/不显示——你自己定，信息仍可达即可）；保证 `scrollHeight<=clientHeight+2` 且子 rect 都落在卡内。
5. **`#right` 候餐卡**：`.frenzy` 与 `queue sat` 不得重叠、内容全部落在卡内；准备阶段（无顾客）可收成一条细行「开门后顾客会排到这里」；营业中要有：顾客列表、排队条、满意条、热卖槽（>0 时）。高度自己算，别溢出到 `#tray`。
6. **`#cook`**：「等客落座 · 一碗约 6.0 分钟」完整显示（或两行）不裁；4 个 stage 字不折。
7. **`#tray`**：标题一行能读全（可缩字/缩写，别让「点一下加进这碗」变成半句）；chips 横向滑动保留、可点、44 高；`.trayttl` 里的 `0/21` 可见。
8. **`#toasts`**：toast 不得与 `[data-openpill]`、`[data-tab]`、`[data-top]`、`#tray`、`#bottombar` 相交（屏幕里那道「南铁老友粉 开张了…」和「气价上调…」两枚都算）；挪到场景区顶部/目标条下方之类都行；两枚同时出现也不叠出屏；要保留可读（别把字缩到 12px 以下）与原有行为。
9. **`#bottombar`**：6 页签 44 地板不动；`.speedbox` `.spd` ≥44；`.status`（存档/接续码）完整可读；整块不溢出屏底。
10. **桌面/平板不回归**：1440×900 与 768×1024 下你改的判据也全过，且顶栏/行动行/底栏关键 rect 与改前差 ≤2px（在探针里写死改前读数对照）。手机规则写在 `@media` 手机块或 `#hud[data-…]` 里，别把桌面改了。

## 三 探针 `tools/gate/mb74_probe.py`（新建；全 true 才算过）+ 消融红样

- 设备档（自建 ctx，参照 `tools/gate/mobile_probe.py` 的 `ctx_for/boot/enter_game` 写法，可复制那段思路但不要改 mobile_probe.py）：**360×800、375×667、390×844、360×640、430×932** + 桌面 **1440×900**、768×1024。
- 屏态：`hud_prep`（enter_game 后点 `[data-guide-skip]`，准备阶段）与 `hud_open`（点 `[data-openpill]` 进营业后等 2–4s 有客/有滚动）；每档至少两张截图到 `game/data/evidence/mb74-2026-12-19/`（e.g. `360x800-prep.png`、`360x800-open.png`）。
- 判据（每条一个 probe 行，名字自定，失败时把 rect 数字打到行里）：
  - `card_fit`：`#cook`、`#float`、`#right`、`#tray`（可见时）各自 `scrollHeight<=clientHeight+2` 且其内可见子元素 rect 落在卡片 rect 内（±2px）；顶栏每个 `.stat` 文本不溢（scrollWidth<=clientWidth+1）。
  - `overlap`：可见、可交互的元素（button / input / `[data-tab]` / `[data-top]` / `.pill` / cards）两两相交面积 > **2px×2px** 记为红；允许白名单（写 `game/data/evidence/mb74-2026-12-19/overlap-allow.json`，每条带理由，只能放「同一组件内部的设计性叠放」如 chips 容器内、描边阴影不算）；**`.guiderestore` 与任何按钮相交一律不在白名单内**。
  - `cta_openpill`：`[data-openpill]` 宽≥120、高≥44、`scrollWidth<=clientWidth+1`、`getClientRects().length==1`、`elementFromPoint(中心)` ∈ 自身或子节点、在视口内。
  - `restore_free`：先点 `[data-guide-hide]` → `.guiderestore` 可见、≥44×44、在视口内、与所有 button/[data-tab]/[data-top]/[data-openpill] 相交 0。
  - `toast_free`：触发 toast（如开场那句 / 或调 `window.__laoyou` 有 toast 接口就用；没有就自然等开张 toast 出现），在 `.toast` 可见时量它（.toast 容器 `#toasts` 也行）与 `[data-openpill]`、`[data-tab]`、`[data-top]`、`#tray`、`#bottombar` 相交 0；toast 自身在视口内。
  - `tap_floor`：所有可见 `button`、`[role=button]`、`input[type=range]` 的 rect ≥44×44（沿用 mobile_probe 口径）。
  - `no_overflow_x`：`document.documentElement.scrollWidth<=innerWidth+1`。
  - `desktop_same`：1440×900 与 768×1024 上：判据全过 + `#topbar`、`[data-openpill]`、`#bottombar` 关键 rect 与改前差 ≤2px（探针里写死改前数：1440 下 #topbar 高 145.7? 以你实测 main 改前为准，先在 main 读一份写进探针常量）。
  - `pageerror`：0。
- `--mutate` 至少两档（改 CSS 临时注入/替换再还原，跑完还原必须干净）：
  - `--mutate clip`：还原 `#float` 旧高度/overflow 让它再裁 → `card_fit` 必红；
  - `--mutate restore`：把 `.guiderestore` 放回压 `[data-openpill]` 的位置 → `restore_free`/`overlap` 必红。
  - 红样日志写 `game/data/evidence/mb74-2026-12-19/mutate-red-*.txt`；探针正常跑（无 mutate）全绿 exit 0；mutate 下 exit 1。
- 接 `tools/gate/probe_watchdog.py`（`probe_watchdog.arm("mb74")`），探针自己打印每行 ok/fail 并落 `game/data/evidence/mb74-2026-12-19/mb74-probe.json`。

## 四 回归（在 dev 4249 / preview 4250 都起着时跑）

- `tools/gate/mobile_probe.py --url http://localhost:4250/` **117/117**
- `tools/gate/mb65_probe.py` 35/35（preview 4250）；`mb69_probe.py` 29/29（preview）；`mb66_probe.py --url http://localhost:4249/` 8/8（dev）；`mb70_probe.py --url http://localhost:4249/` 36/36（dev）；`mb72_probe.py --url http://localhost:4249/` 20/20（dev）；`mb68_probe.py` 13/13（preview）；`mb52 18`、`mb53 18`、`mb54 21`、`mb55 11`、`mb62 18`、`mb27b 19`、`mb40 11`、`iphone_flow` 30/30、`h5` 32（preview 4250）、`mb28c` 14/14、`mb30` 21/21、`framediff_probe --url http://localhost:4250/` **30/30 · 0 px**。
  - 某支红：先判「真回归 or 旧判据写死了改前几何」。真回归必须修；旧判据过期**不许改旧探针**，在回报里列清单（哪支哪条、旧断言写了什么、你改后是多少、为什么新设计更合理）交主窗拍。
- 五门自跑：`npx tsc --noEmit` 0；`npx vitest run --no-file-parallelism` 全绿（报 文件数/用例数；你新增 `game/tools/mb74.test.ts` ≥8 例：如「手机块里有 .guiderestore 覆盖」「stat 收起级规则存在」「卡片 card_fit 相关 token」等可断言的源码/纯函数）；`npm run -s build` 两次记 build id；`python -X utf8 tools/gate/copy_gate.py` OK；`npm run -s gen:server` 可跑可跳过。eye_gate/ai_gate/playthrough/四种子 由主窗收口时跑（你只保证 sim 0 改动）。

## 五 交付物 & 回报

- 文档 `docs/批MB74-手机主界面重做-2026-12-19.md`：① 开罗/外部资料怎么做的（引研究文档）② 本作改前改后对照表（每块：改前 rect/问题 → 改后 rect/做法）③ design tokens 落地 ④ 探针清单（每条判据一句话）⑤ 消融红样读数 ⑥ 回归读数表 ⑦ 新缺口 **P1324–P1328**（写「判据是什么 / 为什么这次不做」）⑧ 复现命令 ⑨ 末尾留 `## 收口读数（主窗补）` 空节。
- 证据目录 `game/data/evidence/mb74-2026-12-19/`（mb74-probe.json、截图、mutate 红样、overlap-allow.json）。
- commit（在 fork51 分支上）：`feat(ui): batch MB74' - 手机主界面重做（一屏一事/信息分级/卡片不裁字）`，**不 push**。
- 回报五段式：这批做了什么 → 一句话是什么 → 数字怎么动的（改前→改后关键 rect）→ 探针多少（mb74 几/几 + 回归各支数字）→ 还剩什么 + 下一步建议 + 新缺口号 + commit sha。
