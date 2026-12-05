# 任务书 · 第二十五批 MB4′ · 次窗（fork25 / `batch/closing-fold`）

> 一句话：**打烊单在手机竖屏上要能一眼读完** —— 四宫格和「明天继续 ›」同时进视口，中段该滚的地方滚，toast 不许挡第一眼。
> 你只碰打烊单的**模板（hud.ts 288–306）+ `.day*` 的 CSS**。主窗在同一批里改 `sim/state.ts`（现金对账）、`ui/pillText.ts`（竖屏胶囊）和 `hud.ts` 的 **897–990 行**（renderDay）—— 那些行你一个字都别动。

---

## 一、开工三读（不读就动手 = 违规）

```powershell
cd D:\项目\REA\REA\重构\老友粉店
git log --oneline -3
code docs\ACCEPTANCE.md        # 第五节「还剩什么」里的 P### 与当期数字
code .junshi\ledger.md         # 只看最后一行（行 198）
```

再读这三份现成资料（**别重新发明**）：
1. `docs\laoyoufen-playtest-dev-report-2026-12-05.zip` 已解在 `game\.tmp_report\laoyoufen-playtest-dev-report-2026-12-05\` —— 你要看的原始问题是 `issues-for-dev-ai.md` 的 **M01 / M06 / P04** 三条，加上 `shots\` 里的手机截图（iPhone 16 CSS **393×852**）。
2. `tools\gate\framediff_probe.py` 里 `STATES` 的 `name="closing"` / `"closing-wait"` / `"closing-queue"` 三段 —— 那是现成的「把状态钉成打烊」的办法（`window.__laoyou.state` 改 `s.phase = "closing"` + 伪造 `dayReport` + `window.__laoyou.refresh()`）。你的探针照抄这套，不要另发明入口。
3. `game\src\ui\hud.ts:288-306`（模板）+ `game\src\ui\hud.css:1714-1860`（`.dayreport` 到 `.dayfoot` 那一片）+ `game\src\ui\hud.responsive.css` 尾部（IA′ 关于 `.dayfoot` 折行的注释在那儿，读一下前因）。

---

## 二、你要修的三条（报告原文照抄）

- **M01（高 · 展示 · 手机打烊单）**：「打烊单顶部四宫格与底部『明天继续』常超出视口（D1–D3），D4 更短能进屏。」日志原文：「营业额/卖出去/走了在视口上方（`boundingBox` y 为负），『明天继续 ›』在视口下方（y≈770，视口高 682）」。
- **M06（中 · 手机）**：「高流失日红『最要紧』+『今天走了 N 位』占满可见中段」—— 玩家看得到红字，看不到数字和按钮。
- **P04（中）**：「打烊第一眼常被成就/气价/顾客评价 toast 挡住」（`hud.css:2508-2512` 上一批加过 `.dayreport:not([hidden]) ~ #toasts{bottom:auto;top:16px}`，但 12-05 报告仍说挡 —— **先实测那条兄弟选择器到底有没有命中**，命中就改对，没命中就按真实 DOM 序修）。

---

## 三、设计方向（已定，别自创第二套）

1. `.daybox` 变成**纵向 flex + 封顶**：`display:flex; flex-direction:column; max-height:calc(100% - 16px); max-width:calc(100% - 16px)`（`.dayreport` 是 `position:absolute; inset:0` ⇒ 百分比就是舞台高度，与 P686 的 `.modalbox` 同一口径，注释里写明这条来历）。
2. `.dayhd`（日期）与 `.daygrid`（四宫格）**不滚、不被压**：`flex:0 0 auto`。
3. 中段三段 `.daynote` / `.dayhook` / `.daywhy` 外面包一层 **`.daybody`**：`flex:1 1 auto; overflow:auto; overscroll-behavior:contain`，滚动条细，滚动到底给一点淡出提示（上批 `.prefnote-more` 有现成写法可参考）。
4. `.dayfoot` **钉底**：`flex:0 0 auto` + `border-top:1px solid var(--sand)` + 纸底色（不能是透明，否则滚上来的字会透过去）。
5. M06 不靠缩红字解决：红字留在可滚中段，靠「数字与按钮先看见」自然解决。若实测红字仍然盖住 `.daygrid`，那是块级流排不下 —— 优先减行（`.daywhy` 顶多几条），别动字号地板。
6. P04：先量 `.daygrid` 首格与 `[data-day-next]` 的 `elementFromPoint` 是否落 toast 上；真命中就让它**不挡**（`visibility:hidden` 或按实际 DOM 序挪位置），**不许只调 `z-index`** —— z-index 只改层序，视觉遮挡不变。

---

## 四、文件所有权（越界即打回）

**你可以改：**
- `game\src\ui\hud.ts` —— **只有 288–306 行那段模板**（`.daybox` 里加 `.daybody`）。若模板里要加属性（如 `data-day-body`），只能加在这段之内。
- `game\src\ui\hud.css` —— 只有 `.dayreport` / `.daybox` / `.dayhd` / `.daygrid` / `.dcell` / `.daynote` / `.dayhook` / `.daywhy` / `.dayfoot` / `.dcash` / `.dslots` / `.dhint` / `.daybtn` 这些选择器所在的块，新增 `.daybody` 也写在这片里。**别的选择器一个都别碰**（尤其 `#hud button:focus-visible` 那段焦点环、`.modalbox`、`.prefbox`）。
- `game\src\ui\hud.responsive.css` —— **只在文件末尾追加** `html[data-stage="portrait"] .day*` 的新块；已有规则别改。
- 新建 `tools\gate\mb4b_probe.py`。
- 新建 `docs\打烊单一眼读完MB4′-2026-12-05.md`。
- `game\data\evidence\mb4b-2026-12-05\`（截图与 `probe.json` 落这儿）。

**禁碰（主窗领域或全局）**：`game\src\sim\**`、`game\src\data\**`、`game\src\ui\pillText.ts`、`game\src\ui\hud.ts` 的 897–990 行、`game\src\ui\dayNote.ts`、`game\src\ui\panels\**`、`game\src\ui\prefs.ts`、`docs\ACCEPTANCE.md`、`.junshi\ledger.md`、`deploy\**`、`game\public\sw.js`、`tools\gate\{p73,mb3,oa2,oa,ja,ka,jb,kb,lb,la,hb,settings,fs,ma,mb,na,ia}_probe.py`、任何 `*.test.ts`（你只写探针，不改单测）。

---

## 五、八条硬约束

1. **不许动数值**：四种子基线必须逐位不变（144,863 / 139,036 / 150,944 / 102,917；现金 373,585 / 553,492 / 545,995 / 438,065）。你本来就碰不到 sim，但别顺手改。
2. **字号地板**：屏幕上任何玩家要读的字不许小于 `9.5` 舞台 px（`--t-0` 档）。找不到位置就减行、减留白，别降字号。
3. **焦点环仍是两色**（outline ink + box-shadow paper），对比度 ≥3:1 两套主题 —— 你的改动不许让打烊单里的按钮掉回单色。
4. **不许引入依赖**，不许加 `position:fixed`（舞台是缩放容器，fixed 会飞出画面）。
5. **每屏要有初始焦点**：打烊单出现时焦点落在「明天继续」上；你若改了 DOM 结构，确认这条还成立（`hud.ts` 里有现成逻辑，别删）。
6. **禁跑**：`npm run -s build`、`probe:standin`、`eye_gate`、`ai_gate`、`playthrough_gate`、`framediff --save-baseline`、`deploy-cli.ps1`（这些是主窗收尾时才跑的；你跑了会污染基准与产物）。
7. **preview 用 4247**：`npx vite preview --port 4247 --strictPort`（**只听 IPv6，URL 写 `http://localhost:4247/`**）。预览要读 `dist`，而 dist 是当前主线的构建产物；如果你需要新构建，`cd game; npm run -s build -- --outDir .tmp\dist-b` 之类**别覆盖 `game\dist`**，或者干脆用 `npx vite --port 4247 --strictPort` 起 dev server（改 CSS 即热）。
8. **不要 push**。每 30 分钟把改动落成一次本地 commit（`git add -A; git commit -m "wip(mb4b): ..."`），我最后合并时会 squash 说明。

---

## 六、必跑命令

```powershell
cd D:\项目\REA\REA\重构\老友粉店\.agents\worktrees\fork25\game
npx tsc --noEmit                       # 0 错
npx vitest run --no-file-parallelism src\ui   # 只跑 ui 目录，全量归主窗
cd ..
python -X utf8 tools\gate\mb4b_probe.py      # 你要新建的那个，必须全 true
```

---

## 七、`mb4b_probe.py` 判据表（12–18 条，缺一条都算没做完）

**A 源码（4–6 条）**
1. `.daybox` 有 `max-height` 且是**相对值**（含 `%` 或 `calc(`），不是写死像素。
2. 存在 `.daybody` 且带 `overflow` 滚动；它**不包含** `.dayfoot`（用 `body_of()` 划块核对）。
3. `hud.ts` 模板里 `.daybody` 包住 `.daynote` / `.dayhook` / `.daywhy` 三段。
4. `.dayfoot` 有 `flex` 与底部边框/底色（钉底证据）。
5. P04 的修法在源码里能看出来（要么删了那条兄弟选择器并改成真实 DOM 序的规则，要么 `visibility` 真的关掉了 toast）。

**B 运行时（5–8 条，三个视口 393×852 / 375×667 / 667×375，状态用 `phase="closing"` + 高流失 `dayReport`）**
6. `.daygrid` **首格**与 `[data-day-next]` 的 `getBoundingClientRect()` 四边全在视口内（`top>=0 && bottom<=vh`）。
7. `.daybox` 自己四边也在视口内。
8. `elementFromPoint`：`[data-day-next]` 的中心命中它自己（不被 toast/遮罩挡住）；`.daygrid` 首格中心同理。
9. `.daybody` 的 `scrollHeight > clientHeight` 时能滚（`scrollTop` 变大于 0 且内容真的动了）。
10. M06 场景（`lost` 高、`hook.urgency="high"`）：红字「最要紧」与 `.daygrid` **几何不相交**。
11. 667×375（横屏矮屏）与 393×852 都过以上判据。

**C 判别力（2–3 条，必须真跑一遍证明会红）**
12. 把 `.daybox` 的 `max-height` 临时去掉 ⇒ 判据 6 必红。
13. 把 toast 恢复默认（摘掉你那条规则）⇒ 判据 8 必红（若 393×852 上本来就不重叠，就换一个真的会重叠的状态/视口做这条，并在文档里写清是哪一档）。
14. 把 `.daybody` 的 `overflow` 摘掉 ⇒ 判据 9 必红。

**D 一条**：`no_pageerror`（探针全程 console error / pageerror 为 0）。

---

## 八、七条坑（这台机器上踩过的）

1. `python -X utf8 -c "…中文…"` 必炸 ⇒ 一律 `write` 一个 `.py`（首行 `# -*- coding: utf-8 -*-`）再跑；**PowerShell 的 here-doc `python - <<'PY'` 在这台机器上也不认**。
2. PowerShell `>` 重定向写成 **UTF-16LE**；读日志先 `raw.decode('utf-16')`，vitest 输出还要剥 `\x1b\[[0-9;]*[A-Za-z]`。
3. `vite preview` 只听 IPv6 ⇒ URL 写 `localhost`，写 `127.0.0.1` 会 `ERR_CONNECTION_REFUSED`。
4. `edit` 工具对 **CRLF** 多行 `old_string` 常匹配失败 ⇒ 用 python 按 `\r\n` 自适应替换，写完 `git diff` 核对行尾没混。
5. `Set-Content -Encoding utf8` 会加 BOM，TS 直接炸 ⇒ 改文件只用 `edit`/`write` 或 python 显式 `encoding='utf-8'`。
6. 面板/弹窗缓存键：`renderX` 的 key 没带新字段 → 界面不重画。你改的是模板不是面板，但仍要确认 `refresh()` 会重写 `dayWrap.innerHTML`。
7. 探针别把**注释里的字**当玩家文案：先 `strip_comments()`（`la_probe.py` / `oa2_probe.py` 都有现成实现，抄）。

---

## 九、交付（DELIVER，九格，缺一格算没做完）

| # | 交付物 | 判据 |
| --- | --- | --- |
| 1 | 代码 | 模板 + CSS + 响应式追加，`tsc` 0 错 |
| 2 | `tools\gate\mb4b_probe.py` | 12–18 条全 true，判别力真跑过 |
| 3 | 截图 | `game\data\evidence\mb4b-2026-12-05\` 下 393×852 / 375×667 / 667×375 各一张「第一眼」与一张「滚到底」 |
| 4 | `docs\打烊单一眼读完MB4′-2026-12-05.md` | 六节：报告原文三条 / 改前改后逐字 / 判据表 / 验收读数 / 新缺口 / 复现命令 |
| 5 | 本地 commit | `wip(mb4b): …`，不要 push |
| 6 | `mb4b_probe` 的 `probe.json` | 与截图同目录 |
| 7 | 新缺口 | 从 **P743** 起，写进文档第六节 + 你的 commit message |
| 8 | 给主窗的一句话 | 合并要注意什么（哪几行最容易被冲回去） |
| 9 | 关闭你起的 dev server / preview | 别留着占 4247 |

---

## 十·五、交付记录（DELIVER 九格，批 MB4′，2026-12-05）

| # | 交付物 | 落地情况 |
| --- | --- | --- |
| 1 | 代码 | `game/src/ui/hud.ts:298-303` 加 `.daybody[data-day-body]` 包裹层；`game/src/ui/hud.css` 五条（`.daybox` max-height/max-width/flex、`.dayhd`+`.daygrid` `flex:0 0 auto`、`.daybody` 滚动 + `min-height:0`、`.dayfoot` 钉底 + 纸底 + border-top、`.dayreport:not([hidden]) ~ #toasts{display:none}`）。`hud.responsive.css` 未动（不需要追加）。`npx tsc --noEmit` = **0**；`npx vitest run src/ui` = **7 文件 102 例全过**。 |
| 2 | `tools\gate\mb4b_probe.py` | **67 条全 true**（A 源码 6 + B 运行时 57 + C 判别力 3 + D 1）。首版 61 条，交付后对着截图复核「按钮像压住座位行」，独立脚本量出三档重叠 **0 px²**（座位行 bottom 308.6 vs 按钮 y 310.6 = 挨着不是叠着）⇒ 追加 6 条 `foot_items_not_overlapping[*]`。判别力**真跑过**（61 条版本）：去 max-height ⇒ **57/61**；toast 改回 `display:flex` ⇒ **54/61**；`overflow:visible` ⇒ **59/61**；三次都还原并复跑到全绿，`TMP-MB4-RED` 残留 0。 |
| 3 | 截图 | `game/data/evidence/mb4b-2026-12-05/mb4b_probe/`：三档视口 × normal/bad 首屏 6 张、bad 滚到底 3 张、`red-no-maxheight-667x375.png` / `red-toast-back-393x852.png` / `red-no-overflow-667x375.png` 3 张。 |
| 4 | 文档 | `docs/打烊单一眼读完MB4′-2026-12-05.md` 九节（报告三条原文 / 开罗取证边界 / 改前改后逐字 / 判据 / 读数 / 新缺口 / 复现命令 / 给老板一句话 / 没做什么）。 |
| 5 | 本地 commit | 见下一条 `wip(mb4b): …`，**未 push**。 |
| 6 | `probe.json` | 与截图同目录，`{"ok":61,"total":61}`（含每条 detail 读数）。 |
| 7 | 新缺口 | **P743**（中段滚到底无提示）/ **P744**（667×375 四宫格压到 52 px）/ **P745**（打烊单无帧差基准）/ **P746**（打烊时连 error toast 也不显示）/ **P747**（`dayReport` 与 `phase` 两套开关）/ **P748**（探针没测极长文案状态）。 |
| 8 | 给主窗的一句话 | **最容易被冲回去的是 `hud.css` 那五条里最不起眼的两条**：`.daybody{min-height:0}`（少了它 `overflow:auto` 只裁不滚）与 `.dayreport:not([hidden]) ~ #toasts{display:none}`（下次谁再加 toast 规则、或把这条挪到 `#toasts` 自身之后，P04 就复发）；其次是 `hud.ts` 的 `.daybody` 包裹层 —— 主窗若在 `renderDay`（897–990 行）里重写模板字符串，这一层会被整体覆盖。`hud.responsive.css` 里没有本批的规则，合并时不必担心那段。 |
| 9 | dev server | 已 `job_kill`（4247 释放）。 |

---

## 十、为什么值得做

打烊单是玩家**每局唯一必然看一眼**的界面：一天卖了多少、走了几位、明天做什么。报告里 M01/M06/P04 三条全是「这一眼被切掉了」—— 数字看不见、按钮点不到、toast 盖住。三条一起修才叫「一眼读完」，只修其中一条，玩家仍然要在手机上来回滑。
