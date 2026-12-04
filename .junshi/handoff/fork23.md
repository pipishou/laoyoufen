# fork23 · 批 MB′（-2 窗）任务书 —— 设置面板「小屏、长文案、读屏播报」

> 你是这一批的 **-2 窗**。主窗（我）在同一时间做 **MA′ = 内容侧：每个客人自己的口气**（`game/src/data/talk*.ts` / `game/src/sim/talk*.ts` / `tools/gate/{ka,jb,ma}_probe.py`）。
> 两个窗口互不改对方的文件，合并时主窗先合。
> 本批是第二十批（用户指令：「逐项检查当前项目的内容与设置和「开罗拉面店」之间的差距（gap）；通过两个窗口并行推进全部候选任务…需要拍板的内容一律依据开罗拉面店的设置来做」）。

---

## 一、开工三读（不读完别动手）

1. 仓库根 `AGENTS.md`（规矩：五门、数值纪律、八件交付物、机器坑表）
2. `docs/ACCEPTANCE.md`（当期验收口径；**§五 第 85–94 条**就是这次要挑的缺口）
3. `.junshi/ledger.md` 最后三行（行 190 / 191 / 192 是前三批）

再读两份**本批必读的既有证据**：
- `docs/弹窗按视口收口与焦点环两色LA′-2026-12-04.md`（上一批主窗做了什么、为什么 `.modalbox` 改成百分比）
- `docs/设置探针收口LB′-2026-12-04.md`（上一批 -2 窗做了什么、`kb_probe` 29 条怎么排的）

---

## 二、这一批你要做的三件（判据先定死，再动手）

### MB′-1 · P701「667×375 上关闭按钮只有 164.1 宽，没测过长文案」
原文（ACCEPTANCE §五 第 88 条）：「**P701** 667×375 上关闭按钮只有 164.1 宽，没测过长文案（高对比主题下「省电」那句更长）。判据：三档都测一次长文案（≥60 字）；现在不做：要造文案。」

- **要做**：造一段 **≥60 字**的解释句（内容用真事：省电三态 + 跟系统是什么意思，玩家看得懂的中文，别用开发术语），在三档视口（**375×667 / 667×375 / 320×640**）× 两主题（默认 + 高对比，`prefers-contrast: more` 或项目里既有的高对比开关）下各量一次：`.prefnote` 首屏可见行数、`scrollHeight / clientHeight`、关闭按钮是否仍完整在视口内且 `elementFromPoint` 命中自己。
- **判据（写进 `mb_probe.py`，全部 true 才算过）**：
  1. 三档 × 两主题共 6 组读数都落盘（`probe.json`），长文案实测字数 **≥60**；
  2. 每组「关闭按钮」四边在视口内 **且** 中心 `elementFromPoint` 命中它自己；
  3. 每组 `.prefnote` 首屏可见 **≥2 行**（若做不到，必须走 MB′-3 的滚动提示，并在 detail 里写清是哪一档做不到）；
  4. **判别力**：把注入的长文案删掉、改回原句 ⇒ 「长文案」那条判据必须变红（证明它真在量长文案，不是恒真）。

### MB′-2 · P702「`aria-describedby` 指向的音量档位会变，但没 `aria-live`」
原文（第 89 条）：「**P702** `aria-describedby` 指向的音量档位会变，但没 `aria-live`，读屏器不播报。判据：改档后读屏有播报；现在不做：属读屏体验，需真机。」

- **要做**：给**会变的那个值**加播报面 —— 推荐 `.prefval`（档位按钮）所在行加一个 `aria-live="polite"` 的 `role="status"` 元素（或给既有的 `.prefhint` 挂 `aria-live`，你选一种并写清为什么），改档后这个元素文本变化。**不许**给整个 `.prefbody` 挂 `aria-live`（读屏会把七行全念一遍）。
- **判据**：
  1. 源码：`aria-live` 出现在**行内**（不是容器），且 `role="status"`（或 `aria-atomic` 有明确取舍）；
  2. 运行时：用 `Tab` + `Enter` 改一次音量，`aria-live` 元素的 `textContent` **变化**（前后各读一次，必须不同且都非空）；
  3. 改档后 `aria-describedby` 指向的元素里档位文字也跟着变（防两处各写一份）；
  4. **判别力**：把 `aria-live` 属性摘掉 ⇒ 判据 1 必红（探针里改字符串跑一次 `check_src` 纯函数，别真改盘）。

### MB′-3 · P698「320×640 上解释句 112 px，要滚才看得全，没有「还有下文」的提示」
原文（第 85 条）：「**P698** 320×640 上设置弹窗的解释句 112 px，要滚才看得全，没有「还有下文」的提示。判据：小屏首屏可见 ≥2 行，或出现滚动提示；现在不做：属交互设计，要动样式。」

- **要做**（二选一，先量再选）：① 让 `.prefnote` 在 320 宽下首屏可见 ≥2 行（缩字号要在 **9.5 舞台 px 地板**之上，别为了这个破地板）；② 给它加「⌄ 还有下文」类滚动提示（纯 CSS 渐隐遮罩 + 一行小字即可，别上 JS 监听）。选②时提示必须**滚到底就消失**（用 `scroll-timeline` 不行就退成静态小字，但要在文档里说清取舍）。
- **判据**：
  1. 320×640 上：`.prefnote` 首屏可见行数（MB′-1 的读数）**或** 滚动提示存在且可见；
  2. 若做提示：滚到底之后提示不可见（用 `scrollTop = scrollHeight` 再量一次）；
  3. 375×667 与 667×375 上**不许**出现「还有下文」提示（大屏不该有）；
  4. **判别力**：把提示元素删掉 ⇒ 判据 1 在 320 档必红。

### 可选 · P705（有余力再做，别为它推迟交付）
`la_probe.panelmodal_fits_viewports` 在 320 宽只验了 6/7 枚页签（第 7 枚滚在条子外被跳过）。判据：把条子滚到末尾再验那 1 枚。**这个探针是主窗的文件，你只能改你自己那份同名逻辑（在 `mb_probe.py` 里另写），别动 `la_probe.py`。**

---

## 三、文件所有权（白名单 / 禁碰）

**你可以改（也只能改这些）**
- `game/src/ui/prefs.ts`
- `game/src/ui/prefs.test.ts`
- `game/src/ui/hud.css` —— **只许动 `.prefmodal` 那一段**（第 2485–2495 行与 2835–2890 行附近，`.prefnote` / `.prefval` / `.prefbox` / `.prefbody` / `.prefhelp` / `.prefclose` / `.prefhint`）。这份文件别的地方（`.dayfoot` / `.pill` / `.modalbox` / `z-index`）一个字都不许动。
- `tools/gate/settings_probe.py`、`tools/gate/hb_probe.py`、`tools/gate/kb_probe.py`、`tools/gate/lb_probe.py`
- **新建** `tools/gate/mb_probe.py`
- **新建** `docs/设置小屏与读屏MB′-2026-12-04.md`
- 证据目录 `game/data/evidence/mb-2026-12-04/`

**禁碰（一个字都不许改，改了合并必冲突）**
- `game/src/data/**`、`game/src/sim/**`（主窗在改台词池与 `sim/talk.ts`）
- `game/src/ui/dayNote.ts`、`dayNote.test.ts`
- `tools/gate/ka_probe.py`、`jb_probe.py`、`la_probe.py`（主窗的探针）
- `docs/ACCEPTANCE.md`、`.junshi/ledger.md`、`.junshi/handoff/fork23.md`（主窗统一写）
- `deploy/**`、`game/public/sw.js`、`game/scripts/stamp-sw.mjs`
- `game/src/ui/hud.responsive.css`（焦点环那块是上一批主窗的，别动）
- `docs/弹窗按视口收口与焦点环两色LA′-2026-12-04.md`、`docs/设置探针收口LB′-2026-12-04.md`（历史文档 append-only，别改）

---

## 四、八条硬约束

1. **四种子必须逐位不变**：本批只该动设置面板的文案/播报/滚动提示，**不许碰经济**。基线（`cd game; npx vitest run --config vitest.probe.config.ts -t 替身`，约 575 s）：`[1] ¥144,863 · 267.3 碗 · 29% · 期末 ¥373,585`／`[2] ¥139,036 · 247.7 · 29% · ¥553,492`／`[3] ¥150,944 · 262.3 · 29% · ¥545,995`／`[4] ¥102,917 · 210.9 · 35% · ¥438,065`，均值 **¥134,440 · 247.1 碗 · 30.5% · ¥477,784**。**你不用跑**（主窗统一跑），但改完自己确认没碰 `sim/**` / `data/**`。
2. **字号地板**：落屏字号不许低于 **9.5** 舞台 px（`bu_probe` 的口径），`fs_probe` 必须仍 **59/59**。
3. **焦点环不许回退**：默认主题 ≥3:1、高对比 ≥3:1（两色环，量 `max(outline, box-shadow 衬)`）。`kb_probe` 必须仍 **29/29**、`lb_probe` **13/13**、`hb_probe` 全绿、`settings_probe` `ok: true`。
4. **每屏要有初始焦点**：打开设置后焦点必须落在弹窗内第一枚控件（既有行为，别破坏）；`Esc` 关、关掉焦点回「设置」按钮。
5. **不许改版式基准**：`.prefbox` 的 `max-height: calc(100% - 12px)` 与 flex 滚动结构是上一批刚定的，别改回固定高度。
6. **不许引入新依赖**（`package.json` 不动）。
7. **不许跑**：`npm run -s build`、`probe:standin`、`framediff --save-baseline`、`eye_gate`、`ai_gate`、`playthrough_gate`、`deploy-cli.ps1`（这些主窗统一跑；你跑 build 会把 dist 与证据搅乱）。
8. **每 30 分钟必须落盘一次**（`git status` 有东西、文件真写进盘）。**上一批有窗口 55 分钟零落盘被收回任务**。

---

## 五、必跑命令（在 `fork23` 工作树里）

```powershell
cd D:\项目\REA\REA\重构\老友粉店\.agents\worktrees\fork23\game
npx tsc --noEmit
npx vitest run --no-file-parallelism src/ui/prefs.test.ts
npx vite --port 4247 --strictPort            # 探针要它（后台）
cd ..
python -X utf8 tools/gate/mb_probe.py        # 你新建的，必须全 true
python -X utf8 tools/gate/kb_probe.py        # 29/29
python -X utf8 tools/gate/lb_probe.py        # 13/13
python -X utf8 tools/gate/hb_probe.py
python -X utf8 tools/gate/settings_probe.py  # {"ok": true}
```

- 探针一律连 `http://localhost:4247/`（`vite` 只听 IPv6，写 `127.0.0.1` 必 `ERR_CONNECTION_REFUSED`）。
- `eye_gate` 会清空 `game/data/evidence/<slug>` —— 所以你**别跑**它；主窗跑完会重跑你的探针补图。
- 改了界面就要有自己的探针 + 截图落 `game/data/evidence/mb-2026-12-04/mb_probe/`。

---

## 六、`mb_probe.py` 判据表（12 条，照这个排）

| # | 判据 | 组 | 说明 |
|---|---|---|---|
| 1 | `long_note_is_long` | 源码/夹具 | 注入的长文案 ≥60 字，且有出处注释（哪句话给玩家看） |
| 2 | `long_note_in_three_viewports` | 运行时 | 6 组（3 档 × 2 主题）读数齐、每组关闭按钮四边在视口内 |
| 3 | `close_button_hit_test` | 运行时 | 每组中心 `elementFromPoint` 命中关闭按钮自己 |
| 4 | `note_first_screen_lines` | 运行时 | 每组 `.prefnote` 首屏可见 ≥2 行（做不到的档必须在 detail 写明，并让 #6 顶上） |
| 5 | `note_scroll_ratio` | 运行时 | `scrollHeight / clientHeight` 落盘（不判红，只留证据） |
| 6 | `small_screen_hint_present` | 运行时 | 320×640 有「还有下文」提示（或 #4 达标） |
| 7 | `hint_gone_after_scroll` | 运行时 | 滚到底后提示不可见（`scrollTop = scrollHeight`） |
| 8 | `hint_absent_on_big` | 运行时 | 375×667 与 667×375 不出现提示 |
| 9 | `aria_live_on_value_row` | 源码 | `aria-live` 在行内（不是 `.prefbody` 容器），`role="status"` 有取舍说明 |
| 10 | `aria_live_text_changes` | 运行时 | `Tab`+`Enter` 改档后 `aria-live` 元素文本前后不同且都非空 |
| 11 | `discriminative_no_aria_live` | 判别力 | 纯函数里摘掉 `aria-live` ⇒ #9 必红 |
| 12 | `no_econ_touch` | 守门 | `queueMax: 12` / `patienceScale: 1.5` / `MARKET_CHANCE = 0.34` / `MARKET_CAP = 0.35` 四个常量指纹不变 |

> 判别力那两条（#11 与 MB′-1 的「删长文案」）**必须真跑一次纯函数**并把 `before/after` 写进 `probe.json`，不要只写注释。

---

## 七、七条坑（都是这批人踩过的）

1. **PowerShell 里 `python -X utf8 -c "…中文…"`** 引号必被吞或 `ParserError` ⇒ 一律 `write` 落 `game/.tmp_*.py` 再 `python -X utf8` 跑。
2. **`Set-Content -Encoding utf8` 会加 BOM**，TS 直接炸 ⇒ 改文件用 `edit`/`write` 工具。
3. **`hud.css` 是 CRLF**：用 `edit` 改多行时若 old_string 用 `\n` 拼会匹配失败 ⇒ 单行匹配，或用 `game/.tmp_*.py` 按行尾自适应替换。
4. **`vite` 只听 IPv6** ⇒ URL 写 `localhost`。
5. **探针别用脚本 `el.focus()` 量 `:focus-visible`** —— 本机 Chromium 里它也命中，分不出模态（P688 的教训）。要量就走真实 `Tab`。
6. **改文案后 `hud.ts` 的渲染缓存键**：新字段进了状态但没进 `renderX` 的 key ⇒ 界面不重画（踩过 13 次）。你如果加字段，同步 key。
7. **`git status` 扫现场的元判据会被别人撞红**：`hb_probe` 上一批就因为这个改成本批 commit 差异。你写 `no_econ_touch` 时用**常量指纹**，不要用 `git status`。

---

## 八、DELIVER（九格，缺一格算没做完）

1. 代码：`prefs.ts`（+ 必要的 `hud.css` `.prefmodal` 段）
2. 单元测试：`prefs.test.ts` 至少 +2 例（长文案生成、`aria-live` 文本）
3. 探针 `tools/gate/mb_probe.py`（12 条全 true）+ `probe.json`
4. 截图 `game/data/evidence/mb-2026-12-04/mb_probe/`：320×640 小屏提示、375×667 长文案、667×375 长文案（三张起）
5. 文档 `docs/设置小屏与读屏MB′-2026-12-04.md`：缺口原文 / 开罗怎么做的（**查 `D:\项目\REA\REA\逆向\_逆向上游\TheRamenSensei\取证\textassets\xls_out\`，查不到就如实写「开罗取证里没有这一项，我们按 WCAG 与手机实操定」**）/ 判据表 / 读数表 / 新缺口
6. 自己的门全绿（见 §五）
7. commit（`feat(ui): batch MB' - <一句话>`）+ 不要 push
8. 交付说明：`session_send` 回给主窗（`cs_K0xBRZbDid` 或直接回我这个会话），写清 **commit 号、改了哪些文件、mb_probe 条数、读数三档表、新缺口号**
9. 把本任务书留在仓里（别删）

**新缺口号从 `P708` 起**（主窗那批将占 P708 之后，你先记就是你的）。

---

## 九、为什么值得做

设置面板现在是「能点、能看懂」的水平，但三件小事会让真实用户卡住：小屏上解释句要滚才看得全、长文案没量过（高对比主题那句更长，可能顶掉关闭按钮）、读屏器改档之后一声不响。这三件都不改经济、不改版式，改完是「手机上一眼能读完、读屏器会说话」—— 玩家不会夸，但会少骂一句。
