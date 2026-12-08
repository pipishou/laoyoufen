# 任务书 · 分支 `batch/gate-evidence`（批 MB16′ 副窗：P853）

> 你负责**一件**事：320×640 上事件弹窗离视口顶只剩 **6.7 屏幕 px**，把它抬到 ≥12，且不许把别的读数弄坏。
> 主窗（我）在做另外两条（P854 / P855，改的是 `tools/gate/playthrough_gate.py`，与你零文件重叠）。

## 0. 开工三读（不做就动手 = 违规）

1. `AGENTS.md`（规矩 / 五门 / 数值纪律 / 坑表）
2. `docs/ACCEPTANCE.md`（当期算什么算过关）
3. `.junshi/ledger.md` 末三行（**行 210** 就是上一批）

再加载技能：**`game-ui-ux`**（本批动的是弹窗布局，必须加载；`skill` 工具点名它）。

## 1. 缺口原文（`docs/事件弹窗关闭MB15′-2026-12-08.md:165`，P853）

> **P853** | 320 档盒子顶到 6.7 屏幕 px，`.evtsrc` + `.evtnote` 都常驻，再加一行说明就会挤正文 | 现在只有两行，先记着

你这一批要把它记成**已解**，判据见第 4 节。

## 2. 当前实现（HEAD `df8edf9`，实测锚点）

`game/src/ui/hud.css`：

- `.eventbox` **:1584-1598** —— `position: relative; max-height: calc(100% - 24px); display:flex; flex-direction:column; overflow:hidden; width:520px; border:3px solid var(--ink); padding: 0 0 12px;`
- `.eventbody` **:1619-...** —— `flex: 1 1 auto; min-height: 0;`（**`min-height:0` 不许删**，删了正文就顶出视口，界面「看起来正常」）
- `.eventchoices` **:1643** / `.eventclose` **:1653** / `.evtnote` **:1677** / `.evtsrc` **:1631**
- 窄屏覆盖 **:3357-3370** —— `@media (max-width: 420px){ .eventbox{width: calc(100% - 16px)} .eventtitle{padding-right:54px} .eventbody{line-height:1.7} }`

实测（批 MB15′ 副窗读数）：320×640 盒高 **626.7**、盒顶 **6.7**、盒底 633.4、视口 640；`.eventclose` **44.0×44.0**（右下 310.6, 233.7）；注入 900 句后 `.eventbody` sh/ch = **30 858 / 737**、滚到底 30 121。

**病根**：`max-height: calc(100% - 24px)` 把上下合计只留 24 px，内容是满的 ⇒ 上下各 6.7（边框 3 px 另算）。改法大概率是把这个 cap 改成更紧的值（例如 `calc(100% - 40px)`），让上下各 20 px —— 但**必须复量**，别照着我的猜写。

## 3. 文件所有权

**只许动**：

- `game/src/ui/hud.css` —— 仅限 `.eventbox` / `.eventbody` / `.eventchoices` / `.eventclose` / `.evtnote` / `.evtsrc` 这六段（含 :3357-3370 的窄屏块）。**改前先把要动的锚点抄下来**，别凭记忆。
- 新建 `game/tools/mb16b.test.ts`
- 新建 `tools/gate/mb16b_probe.py`
- 新建 `docs/事件弹窗顶上MB16′-2026-12-08.md`
- 证据目录 `game/data/evidence/mb16b-2026-12-08/`
- 新建 `.junshi/handoff/fork37-DELIVER.md`（九格交付摘要）

**禁碰**：`game/src/ui/hud.ts`、`game/src/sim/**`、`game/src/data/**`、`game/src/main.ts`、`tools/gate/playthrough_gate.py`、`tools/gate/mb16_probe.py`、`tools/gate/mb15*.py`、`tools/gate/tap_*.py`、`docs/ACCEPTANCE.md`、`.junshi/ledger.md`、`deploy/**`、`game/public/sw.js`、`game/src/pwa*`、主窗文档 `docs/*MB16*`（我写的那份）。

## 4. 判据（做完之后这些必须为 true）

1. **320×640**：盒顶到视口顶 **≥ 12 屏幕 px**，盒底到视口底 **≥ 12 屏幕 px**（都要报出来）。
2. **375×667 与 393×852**：盒顶 ≥ 12，且**不比现在差**（现在是多少先量，写在文档里）。
3. `.eventclose` 仍然 **≥44×44 屏幕 px**、仍在视口内、仍能关（`pending → None`、`hidden → true`）。
4. 注入 900 句长正文：`.eventbody` 仍 `overflow-y:auto` 且能滚到底（`scrollTop` 接近 `scrollHeight - clientHeight`）。
5. `.eventchoices` 仍常驻可见（选项底 ≤ 盒底 ≤ 视口底）。
6. 停表不变：弹窗挂着 1.5 秒，分钟不动；`dismissEvent` 之后继续走。
7. `npx tsc --noEmit` **0**；`npx vitest run tools/mb16b.test.ts tools/mb15b.test.ts` 全过（`mb15b.test.ts` 里那条守 `.eventbox` / `.eventbody` 的 CSS 判据不许改弱）。
8. **回归**：`python -X utf8 tools/gate/mb15b_probe.py --url http://localhost:4247/` 仍 **20/20 true**（有红就说明你把上一批的成果弄坏了，先修再交）。
9. 你自己的 `tools/gate/mb16b_probe.py`：**≥12 条全 true**，含 **判别力**两条 ——
   - 把 cap 注回 `calc(100% - 24px)`（或把 `min-height:0` 摘掉）⇒ 盒顶判据必翻红；
   - 注入 `.eventbody{overflow:visible}` ⇒ 「能滚」判据必翻红。
   探针要写明它连的是哪个 URL，并把读数落 `game/data/evidence/mb16b-2026-12-08/probe.json`。

## 5. 硬约束

- **一行产品逻辑都不改**（只改 CSS 的这六段）。
- **不许**跑 `npm run -s build` / `eye_gate` / `ai_gate` / `playthrough_gate` / `framediff_probe` / `deploy-cli` / `probe:standin`（那些是我的活）。
- 端口**只用 4247**（`npx vite dev --port 4247 --strictPort`，浏览器 URL 写 `http://localhost:4247/`）。跑完把 dev server 关掉。
- **不要 push**；在本分支 commit 即可（commit message 用 `feat(ui): batch MB16′ - …`）。
- 新缺口从 **P861** 起（P849–P860 已被占）。
- 改了观感就要在 commit message 里写清「画面变了（有意）」，并说明哪几档变了。

## 6. 必跑命令

```powershell
cd D:\项目\REA\REA\重构\老友粉店\game
npx tsc --noEmit
npx vitest run tools/mb16b.test.ts tools/mb15b.test.ts --no-file-parallelism
cd ..
python -X utf8 tools/gate/mb15b_probe.py --url http://localhost:4247/      # 回归，必须 20/20
python -X utf8 tools/gate/mb16b_probe.py --url http://localhost:4247/      # 你自己那套
```

## 7. 这台机器的坑（本批特别相关）

1. `python -X utf8 -c "…中文/引号…"` 在 PowerShell 必坏 ⇒ 一律 `write` 落 `game/.tmp_*.py` 再跑（**不是我一个人的问题，你也一样**）。
2. `Set-Content -Encoding utf8` 加 BOM ⇒ 用 `edit` / `write` 工具改文件。
3. 量几何前必须确认弹窗**真的在屏**：`.eventbox` 隐藏时 rect 全是 0，只看「元素存在」会量到假数字（上一批主窗踩过：读到 −3 px 是假象）。要判 `height ≥ 20 && width ≥ 40`、不在 `[hidden]` 里、`display !== 'none'`。
4. 事件弹窗要**真触发**：`window.__laoyou.state.pending` 未必有值，走「点 `.pill` 开门 → `[data-speed=16]` 等事件」这条路最稳；必要时用探针注入长正文样本（照 `mb15b_probe.py` 的写法抄）。
5. 改 CSS 插注释前先确认落点在注释外（批 MB10′ 踩过一整段规则失效）。

## 8. 交付九格（回给主窗时按这个写）

① 一句话（玩家看到什么变了）
② 逐文件改了什么（带行号）
③ 三档几何读数（盒顶 / 盒底 / 盒高 / 视口），改前 vs 改后
④ 长正文读数（sh/ch、滚到底的 scrollTop、选项底 ≤ 盒底）
⑤ 单测（文件 + 例数 + 结果）
⑥ 探针（条数 + 全 true + 判别力两条的读数）
⑦ `mb15b_probe` 回归结果（20/20？）
⑧ 新缺口 P861 起（每条都要能回答「判据是什么 / 为什么现在不做」）
⑨ 环境（端口、是否 kill、`git status` 干净否）

## 9. 为什么这件事值得单独一批

「盒子顶到 6.7 px」看着像洁癖，但它是**信息密度已经到顶**的信号：`.evtsrc`（来源）+ `.evtnote`（关闭=不理会）两行常驻，再加任何一行就会挤正文。所以这一批不是把数字从 6.7 调到 12 就完 —— 要顺手量清「还剩多少余量」，写进文档，下一批加文案时才知道会不会挤爆。
