# 任务书 · -2 窗 LB′（第十九批，2026-12-04）

> 你（-2 窗）负责**「设置弹窗那一簇的收尾」**：四条已记账的缺口 **P688 / P689 / P690 / P691**。
> 主窗（我）同时在改**发布链路 + 全站焦点环 + `.modalbox` 高度**（P696 / P687 / P686），
> 所以**所有 CSS 都归我**，你**不要碰任何 `.css`**。

---

## 0. 开工三读（不做就动手 = 违规）

```powershell
cd 'D:\项目\REA\REA\重构\老友粉店\.agents\worktrees\fork22'
Get-Content AGENTS.md | Select-Object -First 120
Select-String -Path docs\ACCEPTANCE.md -Pattern 'P688|P689|P690|P691' -Encoding utf8
Get-Content .junshi\ledger.md -Encoding utf8 | Select-Object -Last 12
```

工作树：`.agents\worktrees\fork22`，分支 **`batch/ring-and-probes`**，起点 `a1cc19d`。
两个 junction 已建（`node_modules`、`game\node_modules`），`game\node_modules\.bin\vitest.cmd` 在。
技能：**`laoyoufen-batch`**（批次协议）+ **`game-ui-ux`**（焦点 / 每屏初始焦点 / 无障碍那几节）必须真调 `skill` 工具。

---

## 1. 四条缺口原文与判据

### P688 · 其它探针还在用程序化 `focus()` 量焦点环 ⇒ 读到兜底规则，**假绿**

实测：Chromium 里 `el.focus()` **不命中** `:focus-visible`（只吃 `.prefmodal …:focus` 那条兜底规则）。
所以任何「focus 一下再读 outline」的判据量的都不是键盘玩家真正看到的环。

现场（`git grep -n 'focus('  tools/gate/*.py`，我核过）：

| 文件 | 处数 | 说明 |
| --- | --- | --- |
| `tools/gate/hb_probe.py` | 5 | 设置弹窗焦点入/回/顺序，其中**量环**的那几处必须换真 Tab |
| `tools/gate/kb_probe.py` | 2 | KB′ 已把环改成真 `Tab`，剩两处要逐个核是「量环」还是「打开弹窗」 |
| `tools/gate/p577_probe.py` | 2 | 已在注释里写明「改由真按 Tab 驱动」，核一遍再确认 |

**判据**（要**机器可查**，不要只写注释）：
1. 新建 `tools/gate/lb_probe.py` 里加一条 `no_programmatic_focus_for_ring`：扫全部 `tools/gate/*_probe.py`，
   凡「`.focus(` 之后 12 行内出现 `outline` / `ring` / `focusVisible` / `focus-visible` 字样」的记红（附文件名+行号）。
2. `hb_probe` 里量环的判据改成真实 `Tab` / `Shift+Tab` 驱动（`page.keyboard.press("Tab")`），**读数要贴出来**。
3. 判别力：把 `hb_probe` 里某一处改回 `.focus()` ⇒ `lb_probe` 必红（脚本里临时改，跑完还原）。

### P689 · `leanWord()` 与 `leanNote()` 两处各写一次同一套映射（开 / 关 / 跟系统）

`game/src/ui/prefs.ts` 里有 `leanWord(p)` 与 `leanNote(p)`，两个函数各自 `switch`/三元一遍同一套三态映射。
「跟系统」这一支要读 `matchMedia` 实况，两处实现早晚漂。

**判据**：只留一处权威（建议 `leanWord(p, system)` 收 `system: boolean` 参数，`leanNote` 调它）；
`lb_probe.py` 加 `lean_mapping_single_source`：源码里 `"跟系统"` 字面量出现 **≤1 次**、
`leanNote` 函数体里 **不含** `"开"`/`"关"` 的字面量分支（用正则判，词表写在 `prefs.ts` 一处）。
判别力：把两处改回各写一遍 ⇒ 必红。

### P690 · `.prefnote` 只用颜色与竖条区分，没有 `aria-describedby` 关联

设置弹窗每行下面那句说明（`.prefnote`，KB′ 加的 `leanNote()` 就渲染在这里）与对应开关**没有无障碍关联**，
读屏念到开关时听不到那句解释。

**判据**：每个开关（`.prefval`）有 `aria-describedby` 指向同一行 `.prefnote` 的 `id`（`id` 必须唯一、存在）；
`lb_probe.py` 加 `prefnote_described`：真实 Tab 到每个开关，读 `aria-describedby` → `getElementById` 存在且文案含关键值
（`lean` 那行要含「系统现在是」四个字）。判别力：抹掉属性 ⇒ 必红。

### P691 · `kb_probe` 只量 375×667 一档，没有 320 宽（最窄安卓）与横屏

**判据**：`kb_probe.py` 补 **320×640** 与 **667×375** 两档，四条核心读数（关闭按钮 ≥44 屏幕像素、焦点环对比度、
`.prefbox` 不出视口、`.prefnote` 整句可见）在**三档**下都成立；`lb_probe.py` 加 `kb_probe_three_viewports`：
读 `kb_probe.py` 源码里 `VIEWPORTS` 列表长度 ≥3 且含 320 与 667×375 两个宽度。
判别力：删一档 ⇒ 必红。

---

## 2. 文件白名单（**只许改这些**）

```
tools/gate/hb_probe.py
tools/gate/kb_probe.py
tools/gate/settings_probe.py
tools/gate/lb_probe.py           ← 新建
game/src/ui/prefs.ts
game/src/ui/prefs.test.ts
game/src/ui/hud.ts               ← 只许动 renderPrefs()/commitPrefs() 里给 .prefval/.prefnote 挂属性的那几行
docs/设置探针收口LB′-2026-12-04.md  ← 新建（你的交付文档）
```

**禁碰**：任何 `*.css`（含 `hud.css` / `hud.responsive.css`）、`game/src/sim/**`、`game/src/data/**`、
`docs/ACCEPTANCE.md`、`.junshi/ledger.md`、`deploy/**`、`game/package.json`、别人的探针（`ka_probe.py` / `ja_probe.py` / `ia_probe.py` / `fs_probe.py` …）。

---

## 3. 八条硬约束

1. **四种子必须逐位不变**：`144,863 / 139,036 / 150,944 / 102,917`，现金 `373,585 / 553,492 / 545,995 / 438,065`。
   （你只改探针、a11y 属性与一处纯函数 ⇒ 必须一字不差；**但你没权限跑替身**，由我统一验。）
2. `cd fork22\game; npx tsc --noEmit` 必须 **0**；`npx vitest run --no-fail-fast src/ui` 全绿（你只跑 ui 那一片）。
3. **禁跑**：`npm run -s build`、`probe:standin`、`framediff_probe.py`、`eye_gate.py`、`ai_gate.py`、`playthrough_gate.py`、`deploy-cli.ps1`（这些是我的）。
4. 探针要连真界面：`cd fork22\game; npx vite preview --port 4247 --strictPort`（**只听 IPv6**，URL 写 `http://localhost:4247/`），跑完 kill 掉。
5. 每条判据都要有**判别力**（改坏源码必红），判别力读数写进文档，别只写「已实现」。
6. **不许把 `discriminative` 写成恒真**：判别力要在脚本里真的改一处源码、跑、还原，并把「改前/改后」两个结果都打出来。
7. 中文文件写入用 `edit`/`write` 工具；`Set-Content -Encoding utf8` 会加 BOM（会炸 TS）；PowerShell 里 `python -X utf8 -c "…中文…"` 必坏 ⇒ 落 `game/.tmp_*.py` 再跑。
8. 每 30 分钟必须落盘（`git add -A && git commit`，commit message 中文）。**新缺口从 P697 起**。

---

## 4. 必跑命令

```powershell
cd 'D:\项目\REA\REA\重构\老友粉店\.agents\worktrees\fork22\game'
npx tsc --noEmit
npx vitest run --no-fail-fast src/ui
npx vite preview --port 4247 --strictPort      # 另一个窗口/后台
cd ..
python -X utf8 tools\gate\lb_probe.py           # 你新建的，全 true
python -X utf8 tools\gate\kb_probe.py           # 三档
python -X utf8 tools\gate\hb_probe.py           # 真 Tab 之后仍全 true
python -X utf8 tools\gate\settings_probe.py     # 仍全 true
```

---

## 5. `lb_probe.py` 判据表（至少这 8 条）

| # | 判据 | 怎么判 |
| --- | --- | --- |
| 1 | `no_programmatic_focus_for_ring` | 扫全部探针源码：`.focus(` 后 12 行内有 outline/ring/focus-visible ⇒ 红 |
| 2 | `lean_mapping_single_source` | `prefs.ts` 里 `"跟系统"` ≤1 次；`leanNote` 体里无开/关字面分支 |
| 3 | `lean_word_three_states` | 运行时：三态各点一次，`leanWord` 出来的字是 跟系统/开/关，且「跟系统」那行含「系统现在是」 |
| 4 | `prefnote_described` | 真实 Tab 到每个开关，`aria-describedby` 指向存在的 `id` 且文案非空 |
| 5 | `kb_probe_three_viewports` | `kb_probe.py` 的视口列表 ≥3 且含 320 与 667×375 |
| 6 | `hb_uses_real_tab` | `hb_probe.py` 里量环的段落含 `keyboard.press("Tab")` |
| 7 | `discriminative_lean_dup` | 临时把 `leanNote` 改回手写映射 ⇒ 判据 2 必红 |
| 8 | `discriminative_aria` | 临时抹掉 `aria-describedby` ⇒ 判据 4 必红 |

---

## 6. 这台机器的坑（本批相关）

- `npx vite preview` 只听 **IPv6**；后台 job 上限 10 个，旧的先 `job_kill`。
- 探针里的 Playwright 打 `http://localhost:4247/`；**先确认端口真的起了**（`Get-NetTCPConnection -LocalPort 4247`）。
- `:focus-visible` 只有**真实键盘**才命中；`page.keyboard.press("Tab")` 之前要先点一下页面（否则焦点不在 body/文档里）。
- `prefs.ts` 里色板是**内联**写进根节点的（`applyContrastPalette`），改配色要连内联一起改 —— **但你这批不改配色**。
- 别动 `.prefnote` 的 CSS（那是我的）；你只挂属性。
- 改 TS 后 `tsc` 一次，别等最后。

---

## 7. DELIVER（九格，缺一格算没做完）

1. 四条缺口各自「改前 / 改后」的**读数**（探针原始输出贴进文档）
2. `lb_probe.py` 8 条判据表 + **两条判别力的改前改后**
3. `kb_probe.py` 三档覆盖率（320×640 / 375×667 / 667×375）
4. `hb_probe.py` 真 Tab 之后的读数
5. `tsc` 0 / `vitest src/ui` 全绿（用例数）
6. `docs/设置探针收口LB′-2026-12-04.md`（九节：四条缺口 / 开罗对照（**取证里没有焦点环这回事，如实写**） / 改法 / 判据表 / 读数 / 新缺口 P697 起 / 复现命令 / 玩家看到什么 / 给老板一句话）
7. commit（`fix(a11y): batch LB' - …`）+ 在你的分支上 push？**不用 push**，我会合并
8. 交付块追加到本文件 §9
9. 一句话：这四条里哪条你觉得**最容易被下一次合并冲回去**

---

## 8. 为什么值得做

P688 是**假绿**——探针说「焦点环看得见」，而玩家看不到；这比没有探针更危险，因为它让人放心。
P691 是**覆盖不足**——只量一档的手机宽度，320 那档是最窄的安卓机，正好是最容易挤爆的那档。
P689 / P690 是**说得清与听得见**：一条映射写两处早晚要漂；说明句挂在空气里，读屏用户永远听不到。

---

## 9. DELIVER（批 LB′ 交付块 · 2026-12-04）

**branch / commit**：`batch/ring-and-probes`，commit **`a16cdbd`**（代码/探针/文档/证据一体；**未 push**，主窗合并）。

**files（7 改 3 增）**
- 改：`game/src/ui/prefs.ts`（`LEAN_LABELS` + `leanBoolWord`，`leanWord`/`leanNote` 全从词表取）、`game/src/ui/prefs.test.ts`（+1 例，14 例）、`game/src/ui/hud.ts`（`renderPrefs` 挂 `aria-describedby`/`id`）、`tools/gate/hb_probe.py`（`focus_ring_visible` 改真 Tab）、`tools/gate/kb_probe.py`（`VIEWPORTS` 三档 + `ring_ratio` 两层取最大 + 三档 B 组）
- 增：`tools/gate/lb_probe.py`（13 条）、`docs/设置探针收口LB′-2026-12-04.md`（九节）、`game/data/evidence/lb-2026-12-04/lb_probe/`、`game/data/evidence/kb-2026-12-03/kb_probe/04-…/05-…`（两色环 + 三档截图）

**1. 四条缺口 改前 / 改后**

| 缺口 | 改前 | 改后 |
| --- | --- | --- |
| P688 | `hb_probe:354-367` 在 `openPrefs()` 后直接读 `activeElement` 的环（程序化焦点） | 先真按 `Tab`：`:focus-visible=True`、`outline 3px solid rgb(47,33,24)`、**15.27:1**；源码扫描 113 个探针 **0 违规** |
| P689 | 去注释 `"跟系统"` **5 处**（`leanNote` 体内 4 处） | **1 处**（`LEAN_LABELS`），`leanNote` 体内 **0** |
| P690 | `aria-describedby` **0 处** | 7/7 开关连得上；lean 行 `['pref-hint-lean','pref-note-lean']` |
| P691 | `VIEWPORTS` **0 档**（旧单档常量） | **3 档** `[(320,640),(375,667),(667,375)]`，每档四条读数全绿 |

**2. `lb_probe` 13 条（全 true）+ 两条判别力**
`no_programmatic_focus_for_ring`（113 文件 0 违规）/ `hb_uses_real_tab`（`hb_probe.py:377` 前 20 行有 Tab）/ `kb_probe_three_viewports` / `discriminative_scanner_detects`（假违规被扫出 `['<fake-bad>:2（后面 12 行里有 outline）']`，合法写法误报 `[]`）/ `lean_mapping_single_source`（1 处、体内无）/ `lean_word_three_states`（「跟系统（现在：关）」→「开」→「关」）/ `prefnote_described`（7/7）/ `lean_uses_note_id` / `keyboard_tab_matches_focus_visible` / `discriminative_aria`（True→False→True）/ `discriminative_lean_dup`（**真改 `prefs.ts`** True→False→True）/ `sw_cleared` / `no_pageerror`。
★ 判别力实测：`discriminative_lean_dup` 与 `discriminative_scanner_detects`；四个运行时的：`discriminative_aria`、`discriminative_ring_maxlayer`（深底单色 **1.0:1** vs 两色取最大 **15.27:1**）、`discriminative_dismiss_shrunk`（44→9.8）、`discriminative_note_without_now`（True→False（剩 54 字）→True）。

**3. `kb_probe` 三档覆盖**

| 视口 | 关闭按钮 | 右下角 | `.prefbox` 顶/底 | 解释句高 | 需滚 |
| --- | --- | --- | --- | --- | --- |
| 320×640 | **150.2 × 44** | (235,458) | 3 / 637 | 112 | **要** |
| 375×667 | **209 × 44** | (292,453) | 4 / 663 | 92 | 不要 |
| 667×375 | **164.1 × 44** | (416,272) | 3 / 372 | 50 | 不要 |

**4. `hb_probe` 真 Tab 读数**：`真实 Tab 后 data-pref=「sfx」:focus-visible=True；outline 3px solid；box-shadow=none`。

**5. 门**：`tsc` **0**；`vitest run src/ui` **7 文件 87 例**（`prefs.test.ts` 14）；`kb_probe` **29/29**、`hb_probe` **19/19**、`lb_probe` **13/13**、`settings_probe` **20/20**、`fs_probe` **59/59**。
> 本批禁 build ⇒ 探针打 dev server（`npx vite --port 4247 --strictPort`）；`vitest --no-fail-fast` 这版不认（`CACError: Unknown option --failFast`），按 `npx vitest run src/ui` 跑。

**6. 文档**：`docs/设置探针收口LB′-2026-12-04.md`（九节；**开罗对照如实写「取证里没有焦点环这回事」**）。

**7. 两色环口径（主窗 P687 追加要求，已写进文档判据表）**：`ratio = max(contrast(outline,bg), contrast(box-shadow 第一层,bg))`；改前只量 outline ⇒ 纸底 15.27 / 深底 **1.0**；改后取最大 ⇒ 两处 **15.27**。

**8. 新缺口 P697–P702**（P697 两色环待主窗合并后复量 / P698 320 屏解释句要滚无提示 / P699 `:focus-visible` 与 `:focus` 同块 ⇒ 运行时分不出模态 / P700 扫描器只认四关键词 / P701 横屏没测长文案 / P702 `aria-describedby` 无 `aria-live`）。

**9. 最容易被下次合并冲回去的**：`lb_probe` 的 `no_programmatic_focus_for_ring` —— 它靠「四个关键词 + Tab 豁免看前 20 行」，谁把 `hb_probe` 那段测量顺序挪一挪，它不会变红，只会变成假绿。第二脆的是 `prefs.ts` 的 `lean_mapping_single_source`：再有人手写一次「跟系统」它会红，而红的时候最容易被当成「判据太严」放过去。

**没做什么**：四种子（主窗统一验，基线 `144,863 / 139,036 / 150,944 / 102,917`）、build、framediff/eye_gate/ai_gate/playthrough、任何 `.css` 改动、ACCEPTANCE 与 ledger。
