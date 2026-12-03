# 批 KB′ 任务书 · 设置收口（P661 / P662 / P663 / P664 / P665 / P666）

> 你（-2 窗）这一批只做**设置面板与两个探针**这六条。主窗（我）在做台词口径（`game/src/data/talk*.ts` / `game/src/sim/talk*.ts`），**你一个字都不许碰**，碰了必冲突。

## 0. 开工三读（不做就动手 = 违规）
1. `D:\项目\REA\REA\重构\老友粉店\AGENTS.md`（规矩、五门、坑）
2. `docs\ACCEPTANCE.md`（当期算过关的口径；第五节看 P661–P666 的原文）
3. `.junshi\ledger.md` 最后一行（行 190）

工作树：`D:\项目\REA\REA\重构\老友粉店\.agents\worktrees\fork21`（分支 `batch/talk-kinds`，起点 `1888e19`）。两个 junction 已建，`fork21\game\node_modules\.bin\vitest.cmd` 存在。
**跑 tsc/vitest 必须 `cd .agents\worktrees\fork21\game`**，在 worktree 根跑会假绿。

## 1. 六条缺口原文与判据（先在纸上写判据，再动手）

| # | 缺口 | 判据（做完探针里哪一项要从 false 变 true） |
| --- | --- | --- |
| **P661** | 省电三态（`auto`/`on`/`off`）的语义玩家看不懂：`auto` 时行里只写「跟系统」，玩家不知道「系统」现在是什么、也不知道游戏中途切省电模式会跟着变 | ① `auto` 时行面写「跟系统（现在：开）」或「（现在：关）」；② 弹窗里有一句解释「手机切到省电模式，游戏中会跟着变」；③ 判据函数化：把「现在」那一半去掉 ⇒ 探针必红 |
| **P662** | 设置弹窗在手机上**没有关闭按钮**：`Esc` / `Tab` 只有键盘才有，触屏目前只能点遮罩缝 | 弹窗底部有一个 ≥44×44 屏幕像素的「关闭」按钮（`data-prefs-close` 或新 `data-prefs-dismiss`，两者都认也行）；点它 `modal_closes` 为真；窄屏 375×667 下按钮不被裁 |
| **P663** | 焦点环颜色只在深色底上验过：`outline:3px solid` 用主题色，`prefs-contrast`（高对比）与浅底主题下可能看不见 | 两种主题（默认 / `html.prefs-contrast`）下，焦点环与背景的**亮度差**都 ≥ 阈值（用 `getComputedStyle` 读 `outline-color` 或 `box-shadow`，自己定一个可复算的阈值并写进注释）；判别力：把环改成与底色相同 ⇒ 必红 |
| **P664** | `renderPrefs` 重绘后按 `data-pref` 找旧焦点，行被条数改动（比如以后加行）时会找不到 ⇒ 焦点掉到 `body` | 找不到时兜底到**第一个开关**（`[data-prefs-body] .prefrow button` 之类），且 `document.activeElement` 仍在弹窗内；判据：注入一个不存在的 `data-pref` 焦点源 ⇒ 仍留在弹窗内 |
| **P665** | `hb_probe.py:25` 的 `HB_COMMITS = ("4c61b0f","e75b492")` 把「本批改了哪些文件」钉死在那两个 commit 上 —— 下一批改动一进来这两条元判据就废了 | 改成**不依赖某一批 commit**的判据：例如「本次工作树里，`game/src/ui/**` 之外的文件被改 = 0」或「只允许白名单前缀」；并且把「判定依据是什么」写进判据 detail，别写成恒真 |
| **P666** | `settings_probe.py`（运行时交互）与 `hb_probe.py`（源码契约 + 判别力）有重叠：都查六行、都查持久化 | 划清职责并**在两个文件头各写一段「我管什么 / 不管什么」**；重叠的那几条只留在一处（建议：运行时行为归 `settings_probe`，源码契约与「修法注入回去必红」归 `hb_probe`）；删掉重复后两个探针仍全绿 |

## 2. 文件白名单（只许动这些）
- `game/src/ui/prefs.ts`、`game/src/ui/hud.ts`（**只许动 `renderPrefs` / `commitPrefs` / 设置弹窗的键盘与点击分发那一段，约 `:526-626`**）、`game/src/ui/hud.css`（`.prefmodal` / `.prefrow` / 焦点环那几块）
- `game/src/ui/prefs.test.ts`（用例数只增不减）
- `tools/gate/hb_probe.py`、`tools/gate/settings_probe.py`
- 新建 `tools/gate/kb_probe.py`
- 新建 `docs/设置收口KB′-2026-12-03.md`

## 3. 禁碰清单（碰了必冲突 / 必炸）
- `game/src/data/**`、`game/src/sim/**`（主窗在改台词与取句）
- `docs/ACCEPTANCE.md`、`.junshi/ledger.md`、`deploy/**`（主窗统一改）
- 已有探针（除了白名单里的那两个）
- 不许 `git checkout --` / `git reset --hard` / 改别的窗口的 worktree

## 4. 硬约束
1. **只改界面与探针 ⇒ 四种子必须逐位不变**。基线：`[1] ¥144,863 · 267.3 碗 · 29% · ¥373,585`／`[2] ¥139,036 · 247.7 · 29% · ¥553,492`／`[3] ¥150,944 · 262.3 · 29% · ¥545,995`／`[4] ¥102,917 · 210.9 · 35% · ¥438,065`（均值 ¥134,440 · 247.1 碗 · 30.5% · ¥477,784）。**你不用自己跑替身**（和我的会抢 CPU），由主窗统一验。
2. 不许跑 `npm run -s build`、`framediff_probe --save-baseline`、`eye_gate`、`ai_gate`、`playthrough_gate`、`node scripts/stamp-sw.mjs`（主窗统一跑）。
3. preview 用 **4247**（`npx vite preview --port 4247 --strictPort`，URL 写 `http://localhost:4247/`）；`kb_probe.py` 里读 `os.environ.get("PW_URL", "http://localhost:4247/")`。
4. `localStorage` 键仍是 `laoyou.prefs.v1`；老档 `{lean:true}` → `on`、`{lean:false}` → `off` 的兼容不许破。
5. `lean` 的语义：**显式 `on`/`off` 压过系统**，`auto` 跟随（`matchMedia("(prefers-reduced-motion: reduce)")`）—— 这条 HB′ 已经定了，别改。
6. 新缺口号从 **P686** 起。
7. 每 30 分钟必须落盘一次（`git add -A && git commit`），别攒到最后。

## 5. `kb_probe.py` 至少 12 条（4 组）
- **A 文案与结构（3–4 条）**：`auto` 行含「跟系统」与「现在」；解释句在 DOM 里；「现在」与实际 `effectiveLean` 一致（开 / 关两种都验）。
- **B 触屏可达（3 条）**：弹窗里有 `≥44×44` 屏幕像素的关闭按钮；点它弹窗消失；375×667 下不被裁（矩形不出视口）。
- **C 焦点（3 条）**：打开弹窗焦点在弹窗内；`Tab` 循环不出弹窗（≥16 个控件后仍在内）；重绘后焦点仍在弹窗内（P664 的兜底）。
- **D 判别力（2–3 条）**：把「现在」那半去掉 ⇒ A 组必红；把关闭按钮尺寸改小 ⇒ B 组必红；把焦点环改成与底色相同 ⇒ P663 那条必红。

## 6. 必跑命令
```powershell
cd D:\项目\REA\REA\重构\老友粉店\.agents\worktrees\fork21\game
npx tsc --noEmit
npx vitest run --no-file-parallelism          # 现基线：129 文件 1299 用例
cd ..
python -X utf8 tools/gate/kb_probe.py         # 12+ 条全 true
python -X utf8 tools/gate/settings_probe.py   # 21 条
python -X utf8 tools/gate/hb_probe.py         # 20 条
python -X utf8 tools/gate/fs_probe.py         # 59 条（你改了 hud.css，跑一遍防回归）
```

## 7. 七条坑
1. `python -X utf8 -c "…中文…"` 在 PowerShell 必坏 ⇒ 落 `game\.tmp_*.py` 再跑。
2. **不要用 `Get-Content -Raw` + `Set-Content -Encoding utf8` 改中文文件**（会把文件双重编码写坏，上一批你踩过）⇒ 用 `edit`/`write` 工具。
3. `game/src/ui/hud.css` 是 **CRLF**；`game/src/ui/prefs.ts` / `hud.ts` 是 LF。用 `edit` 工具时注意 old_string 要能真匹配。
4. `document.activeElement` 在 Playwright 里要 `evaluate` 读，别用 locator 猜。
5. `outline` 不一定被 `getComputedStyle` 报成你写的那个值（`outline-color` 可能回 `rgb()`）；用 `getComputedStyle(el).outlineColor` 或 `boxShadow`，并把它打印到 detail 里。
6. 探针别用「点遮罩关闭」当唯一路径 —— 那是 P662 要修的东西。
7. 改完 `hud.ts` 的设置弹窗那段，**面板缓存键**别漏（这个仓库踩过 13 次）。

## 8. DELIVER（九格，缺一格算没做完）
1. 分支 `batch/talk-kinds` 上的 commit（建议拆 2 个：代码+探针 / 文档）
2. `npx tsc --noEmit` = 0
3. `npx vitest run --no-file-parallelism` 总数（≥1299 用例）
4. `kb_probe.py` 条数 + 全 true
5. `settings_probe.py` / `hb_probe.py` / `fs_probe.py` 读数
6. `docs/设置收口KB′-2026-12-03.md`（开罗设置六项取证带行号 → 我们这六条逐条「抄·不抄·抄一半」→ 判据 → 实测 → 新缺口 P686 起）
7. 两条判别力的**实测读数**（不写「已验」，写「注入 X ⇒ 第 N 条变红，detail 是 …」）
8. 新缺口编号范围
9. 一段给自己人看的话：这六条里哪条最容易被下一次合并冲回去，为什么

## 9. 为什么值得做
设置面板是**唯一一块「玩家会主动打开、并且期待它像别的手机应用」**的界面。上一批把它做成了「能用」；这一批要让它**在手机上关得掉、在两种主题下看得见焦点、在省电模式下说得清现在是什么状态** —— 这三件都是「别人家的 App 一定会做对」的地方。探针那两条（P665/P666）则是**把上一批临时凑的元判据换成长期可用的**，不做的话下一批一动就会红一片。
