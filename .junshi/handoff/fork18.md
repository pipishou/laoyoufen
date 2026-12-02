# fork18 · 批 HB′ 任务书（设置面板：把「跟系统」说出来 + 弹窗真的能只用键盘用）

> 你是 -2 窗。主窗同时在改 **内容侧**（`game/src/data/talk.ts`、`game/src/sim/talk.ts`、`game/src/sim/customer.ts`）。
> **那些文件你一个字都不许碰**，碰了合并必冲突。

## 0. 开工三读（不许跳）

1. `AGENTS.md`（本仓规矩：五门、数值纪律、每批交付物）
2. `docs/ACCEPTANCE.md` **第一节**（当期是哪一份）与**第五节**（还剩什么）
3. `.junshi/ledger.md` **最后一行**（行 187，上一批做了什么）

再读这两份，它们就是这一批的地基：
- `docs/设置面板对照GC′-2026-12-02.md`（上一批：开罗六项设置逐行取证 + 本作五项「抄/不抄/抄一半」+ 省电这一档）
- `game/src/ui/prefs.ts`（254 行，文件头把开罗六项与出处写在注释里）

## 1. 这一批你解哪两条

### P652 —— 省电「跟系统」，但玩家看不出来

现在 `Prefs.lean` 是 `boolean`，默认值来自 `systemPrefersLessMotion()`（`prefers-reduced-motion`）。
问题是：**玩家看不出这个默认是哪来的** —— 一个从来不改系统设置的人，打开面板看到「省电 关」，
他会以为这是我们推荐的默认，而不是「你系统没开减弱动效」。

**判据**：面板上「省电」这一行要能表达**三态**：`开` / `关` / `跟系统（现在：关）`。
- 点一下在**三态间循环**：跟系统 → 开 → 关 → 跟系统；
- 选「跟系统」时，行尾要显示系统现在是什么（`现在：开` / `现在：关`），并且在系统设置变化时（`matchMedia` 的 `change`）跟着变；
- `localStorage` 里存的是 `"auto" | "on" | "off"`，**老存档的 `true/false` 要能读进来**（`normalizePrefs` 里转成 `on/off`，不许判废）；
- 应用逻辑不变：`applyPrefs` 最终只关心「这一局到底要不要关动画」。

> 开罗那边对应的是 `ｽﾋﾟｰﾄﾞ Perf.`（普通/高速），它没有「跟系统」这一档 —— 这一档是**我们加的**，
> 理由是「系统级减弱动效」是 iOS/Android 都有的无障碍开关，重复问一次玩家很烦。
> 这一点要写进你的文档，标成「不抄开罗，理由如下」。

### 设置弹窗的可达性（game-ui-ux 的硬要求）

现在设置弹窗是 `hud.ts` 里的 `renderPrefs()` 手搓的 DOM。**用键盘/读屏的人打开它之后没有落点**：
- 打开后**焦点没有落在弹窗里**（还在 `设置` 按钮上）；
- `Esc` 不关；
- 关掉之后焦点不回到 `设置` 按钮；
- `Tab` 会跑出弹窗到背后的 HUD 上。

**判据**（每一条都要能被探针证明）：
1. 打开后 `document.activeElement` 是弹窗里**第一个可操作控件**；
2. `Esc` 关闭，且关闭后 `document.activeElement` 是顶栏那颗 `设置` 按钮；
3. 弹窗开着时按 `Tab` / `Shift+Tab` 在弹窗内的控件之间循环，**不出弹窗**；
4. 弹窗内的按钮有可见焦点环（`outline` 或 `box-shadow`，≥2px，与背景对比够）；
5. 鼠标点「关闭」也走同一条收尾路径（焦点回按钮）。

> 参考做法：WAI-ARIA APG 的 Dialog (Modal) 模式 —— 焦点移入、焦点困在内部、`Esc` 关闭、关闭后焦点回到触发者。
> 只抄这四条，不抄 `<dialog>` 元素（我们的弹窗是 `div.modal`，换元素会牵动 CSS 与既有探针）。

## 2. 文件白名单 / 禁碰清单

**你可以改**：
- `game/src/ui/prefs.ts`、`game/src/ui/prefs.test.ts`
- `game/src/ui/hud.ts` —— **只许动 `renderPrefs()` / `commitPrefs()` / 设置弹窗的开关与键盘事件那几段**（现在大约在 `:526-626`），
  别的地方一个字都不许动（主窗不碰这个文件，但你动多了会把别批的东西带坏）
- `game/src/ui/hud.css` —— 只许加焦点环那几条（追加到文件末尾，别改既有规则）
- `tools/gate/settings_probe.py`（口径要跟着改）
- 新建 `tools/gate/hb_probe.py`
- 新建 `docs/设置可达性HB′-2026-12-02.md`

**禁碰**：
- `game/src/data/**`、`game/src/sim/**`（主窗正在改 `data/talk.ts` / `sim/talk.ts` / `sim/customer.ts`）
- `game/src/ui/dayNote.ts`、`game/src/ui/type-scale.css`、`game/src/ui/hud.responsive.css`
- `docs/ACCEPTANCE.md`、`.junshi/ledger.md`、`deploy/**`
- 别的批次建的探针（`gc_probe.py` / `gd_probe.py` / `eb_probe.py` / `fb_probe.py` / `fs_probe.py` …）

## 3. 硬约束

1. **preview 用 4247**（`npx vite preview --port 4247 --strictPort`），别占 4246（主窗在用）。
2. **不许跑** `npm run -s probe:standin`（主窗在跑四种子，两个一起跑会把 CPU 抢干净）。
3. **不许跑** `framediff_probe.py --save-baseline`（要重存基准我先统一做）。
4. `cd .agents\worktrees\fork18\game` 之后再跑 `npx tsc --noEmit`（在 worktree 根跑会假绿）。
5. 改 `.ts` / `.css` 一律用 `edit` / `write` 工具；**不要**用 PowerShell 里 `python -X utf8 -c "…"`（中文引号必坏）。
6. 每 30 分钟必须落盘一次（`git status` 里能看到改动），别攒到最后。
7. 新缺口编号**从 P657 起**（主窗占 P653 / P655，P654 已存在）。
8. 四种子：你只改界面 ⇒ **必须逐位不变**，但**你不用跑**（主窗统一跑）。你在文档里写清「本批只动 `ui/`，四种子由主窗统一验」。

## 4. 必跑命令

```powershell
cd .agents\worktrees\fork18\game
npx tsc --noEmit
npx vitest run src/ui/prefs.test.ts
npx vite preview --port 4247 --strictPort      # 另开一个窗口
cd ..\..
python -X utf8 tools/gate/hb_probe.py
python -X utf8 tools/gate/settings_probe.py    # 口径已改，要复跑
python -X utf8 tools/gate/copy_gate.py
```

## 5. `tools/gate/hb_probe.py` 要测什么（建议 12–16 条，每条都要能红）

分四组：

**A. 三态省电（源码 + 行为）**
1. `prefs_type_is_tristate` —— `Prefs.lean` 的类型是 `"auto" | "on" | "off"`（不是 `boolean`）；
2. `legacy_bool_migrates` —— `normalizePrefs({lean:true})` → `"on"`、`false` → `"off"`；
3. `auto_reads_system` —— `lean:"auto"` 且系统 `reduce` 时，`applyPrefs` 之后 `document.documentElement` 有 `prefs-lean`；
4. `explicit_off_beats_system` —— `lean:"off"` 且系统 `reduce` 时**没有** `prefs-lean`（玩家显式关掉要能压过系统）；
5. `row_shows_system_state` —— 面板上「省电」行文本包含 `跟系统` 与 `现在：`；
6. `cycle_order` —— 连点三次回到原值（`auto → on → off → auto`）。

**B. 焦点与键盘**
7. `focus_enters_modal` —— 打开后 `activeElement` 在 `[data-prefs-body]` 之内；
8. `esc_closes` —— `Esc` 后弹窗 `display:none`（或从 DOM 移除）；
9. `focus_returns_to_button` —— 关闭后 `activeElement` 是 `.prefsbtn`；
10. `tab_stays_inside` —— 从最后一个控件 `Tab` 回到第一个（或至少不出弹窗）；
11. `shift_tab_stays_inside` —— 反向同理；
12. `focus_ring_visible` —— 聚焦的控件 `outline-width` 或 `box-shadow` 非 none。

**C. 判别力（证明上面几条会红）**
13. `discriminative_lean_off` —— 把 `applyPrefs` 里 `lean` 的判定临时改成恒真 ⇒ `explicit_off_beats_system` 必红；
14. `discriminative_no_esc` —— 临时摘掉 `Esc` 监听 ⇒ `esc_closes` 必红。

**D. 没动别的东西**
15. `only_ui_files_touched` —— `git diff --name-only 94b980f` 里出现的路径全部落在白名单内（`game/src/ui/` + `tools/gate/settings_probe.py` + `tools/gate/hb_probe.py` + `docs/`）；
16. `no_econ_touch` —— `game/src/sim/` 与 `game/src/data/` 改动 0 个文件。

## 6. 七条坑（都是本仓踩过的）

1. **面板缓存键**：设置弹窗是整块重绘（`renderPrefs()`），改状态后要确保重绘，不然点了没反应。
2. `localStorage` 键名是 `laoyou.prefs.v1` —— **不许改键名**（改了老玩家的设置全丢）。加了 `lean` 三态仍用同一个键。
3. 老档迁移要在 `normalizePrefs` 里做，**不要**在 `applyPrefs` 里做（`applyPrefs` 每次 render 都跑）。
4. `matchMedia` 在 node 环境（vitest 默认 environment）**不存在** ⇒ 所有用到它的地方都要 `typeof matchMedia === "function"` 守卫，否则 `prefs.test.ts` 直接炸。
5. 焦点环别用 `outline: none` 收掉——探针要量到宽度。
6. `Esc` 监听要挂在**弹窗自己的**容器上或 `document` 上并在关闭时摘掉，别全局常驻（会跟别的弹窗抢键）。
7. 探针里量「焦点在不在弹窗内」用 `el.closest("[data-prefs-body]")`，别用坐标判断。

## 7. DELIVER（九格，缺一格算没交）

```
branch: batch/settings-a11y
commit: <sha>
files: <逐条列，含新增>
checks: tsc=0 | vitest=src/ui/prefs.test.ts N 例 | hb_probe=N/N | settings_probe=ok | copy_gate=ok
lean_tristate: auto→on→off 循环实测读数
focus: 打开后 activeElement=… | Esc 后=… | Tab 循环=…（写实测值）
legacy: {lean:true}→…  {lean:false}→…  老档读进来不判废
red_proof: discriminative_lean_off=… | discriminative_no_esc=…
gaps: P657–P…
```

## 8. 为什么值得做

上一批（GC′）把「开罗六项设置」逐行取证摆平了，并且落地了第 6 项**省电**。
但那一档现在是**哑的**：默认跟系统、玩家看不出来；而设置弹窗是全局唯一的「系统级界面」，
它如果键盘用不了，等于整作的 HUD 都只对鼠标友好 —— `game-ui-ux` 的「每屏要有初始焦点」这条，
在 HUD 主界面一直有人守（批 BS′ 的焦点环），**只有弹窗漏了**。这一批把最后这块补上。

## 9. 批 HB′ 交付块（-2 窗，2026-12-02 22:45）

```
branch: batch/settings-a11y
commit: 4c61b0f（代码+探针）· e75b492（文档 + 探针硬化），未 push
files: game/src/ui/prefs.ts（LeanPref 三态 + effectiveLean + leanWord + cycleLean + normalizeLean）
       game/src/ui/prefs.test.ts（8 → 12 例：三态/老档/effectiveLean/循环/leanWord）
       game/src/ui/hud.ts（openPrefs/closePrefs/onPrefsKey/focusablesInPrefs + commitPrefs 保焦点
                          + matchMedia change 监听 + .prefbox 的 role=dialog，只在弹窗那几段）
       game/src/ui/hud.css（末尾追加 .prefmodal 焦点环 outline 3px，没改既有规则）
       tools/gate/settings_probe.py（新增 lean_row_tristate、reset_lean_auto，21 条 ok）
       tools/gate/hb_probe.py（新建，20 条）
       game/data/evidence/hb-2026-12-02/hb_probe/{01-open-focus,02-esc-back-to-button,03-phone-390x844}.png + probe.json
       docs/设置可达性HB′-2026-12-02.md（新建）
checks: tsc=0 | vitest=src/ui/prefs.test.ts 12 例（全量 127 文件 1287 例全过）| hb_probe=20/20 |
        settings_probe=21/21 ok | copy_gate=ok | build=index-FCAlLuxl.js 1,784.57 kB / css 74.97 kB
lean_tristate: 连点三次的存储值 auto → on → off → auto；reduce+auto ⇒ 根节点有 prefs-lean，
               reduce+off ⇒ 没有，no-preference+on ⇒ 有
focus: 打开后 activeElement=<button>「开」（inBody=True）| Esc 后=<button>「设置」（isTrigger=True）|
       Tab 循环=16 个控件，从最后一个 Tab ⇒「×」（inModal=True），从第一个 Shift+Tab ⇒「翻一下」|
       焦点环 outline-width=3px style=solid | 按 Enter 翻「音乐」后 activeElement 的 data-pref 仍是 music
legacy: {lean:true}→ 行「开」/ 存储 on；{lean:false}→ 行「关」/ 存储 off；键名仍是 laoyou.prefs.v1，不判废
red_proof: discriminative_lean_off=临时把 applyPrefs 判定改恒真 ⇒ 18/20，
             explicit_off_beats_system 与 discriminative_lean_off 同时红（off+reduce 时根节点出现了 prefs-lean）|
           discriminative_no_esc=把 ev.key==="Escape" 改成 "EscapeTMP" ⇒ 16/20，
             esc_closes / focus_returns_to_button / discriminative_no_esc / phone_modal_opens_and_esc 四条红
             （读数为「Esc 后 .prefbox 可见=True」「activeElement=<button>「关」」）；
           改回后重跑 20/20，TMP-HB-RED 残留 0 处
gaps: P657 aria-labelledby 缺失（只有 aria-label）· P658 Tab 环第一站是 ×（打开时靠 JS 跳第一行）·
      P659 系统 change 只更新 class 与那一行，已开的动画靠 CSS 自己跟 · P660 commitPrefs 保焦点只认
      [data-pref]，[data-how] 行重绘后仍丢焦点 · P661 弹窗开着时鼠标能点背后 HUD（没有 inert/遮罩）·
      P662 settings_probe 的 modal_closes 只看 .prefbox 可见性，不看 prefsWrap.hidden
```

**没做什么**：没跑四种子（本批只动 `ui/`，由主窗统一验，必须逐位不变）；没跑 `probe:standin` / `framediff --save-baseline` /
`eye_gate` / `ai_gate`（主窗在跑四种子，基准统一由主窗重存）；没碰 `game/src/data/**` 与 `game/src/sim/**`；
没改 `localStorage` 键名与 `SAVE_VERSION`；没碰 `docs/ACCEPTANCE.md` 与 `.junshi/ledger.md`。

**一条给主窗的提醒**：`hb_probe` 默认 `pw_url()` 是 4246，跑自己那份必须 `$env:PW_URL="http://localhost:4247/"`；
合并后若要重跑，先 `cd game` 再 build（worktree 根跑 `npx tsc` 是假绿）。
