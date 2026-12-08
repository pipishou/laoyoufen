# 副窗任务书 · 批 MB17′ · P852（事件正文普查 + 320×640 真实最长正文量尺）

> 读这份之前先做三读：`AGENTS.md`（规矩/五门/坑）、`docs/ACCEPTANCE.md`（当期）、`.junshi/ledger.md` 末三行（批 MB16′ 记了什么）。
> 技能：本批**不动界面**（只量尺 + 只读普查脚本），`game-ui-ux` 可以不加载；但**要动 `game/src/**` 就是违规**。

## 一、你负责的唯一一条缺口

`docs/事件弹窗关闭与自检配置MB15′-2026-12-08.md:162`：

| 号 | 原文 | 判据 |
| --- | --- | --- |
| **P852** | 长正文只有注入样本（900 句）验过，真实最长事件没量 | **真实事件里最长正文在 320×640 上不必滚或滚得动**；「需要先统计 32 个事件正文长度分布，属量尺工作」 |

它的来历：批 MB15′ 给事件弹窗加了 `max-height` + `overflow-y: auto`（P844），但当时仓库里**没有一条真实事件的长正文**，所以判据只能靠探针往 DOM 里注入 900 句来验。也就是说：**「长正文能滚」这条，从来没在真实数据上验证过。**

## 二、主窗先替你量了一眼（你要自己复现，别照抄）

`game/src/data/events.ts`（33 645 B / 987 行）：`id:` 命中 **32** 条；正文字段 `body:` 命中 32 条，字符长度 **min 25 / 中位 44 / max 73**。
⇒ 真实最长正文只有 **73 字**。这条本身就说明：**「长正文」这个场景在本作数据里几乎不存在**，结论要么是「73 字在 320×640 上不必滚（并给出余量）」，要么是「73 字已经要滚了，说明字号/行高有问题」。两条都能收口 P852，但**必须是量出来的**。

## 三、做完的标志（判据，先写再动手）

1. 新建 `tools/gate/event_census.py`（**纯读**）：扫 `game/src/data/events.ts`，输出每个事件的 `id / body 字符数 / 选项数 / 最长选项 label`，以及分布（min/中位/max/直方图），`--json` 可落盘。**必须能对任意 `--file` 跑**（便于判别力：喂一份假数据）。
2. 新建 `tools/gate/mb17b_probe.py`（Playwright，`http://localhost:4247/`）：在 **320×640**（`is_mobile=True, has_touch=True`）上，用 `window.__laoyou` 把**真实最长那条事件**摆到 pending（复用 `mb15b_probe.py` 的 `PIN` 思路，但事件 id 从普查结果取，不写死），量：
   - `.eventbody` 的 `scrollHeight / clientHeight`（**不必滚** = sh ≤ ch + 1；**滚得动** = sh > ch 且能 `scrollTop > 0`）
   - 正文最后一行是否在 `.eventbox` 内（`bodyBottom ≤ boxBottom`）
   - 选项（`[data-evt-choice]`）与关叉（`aria-label` 那个）是否仍完整可见、关叉 ≥44×44
   - 页面错 0
3. **判别力两条**（这是本批的重点，别省）：
   - 往 `.eventbody` 注入 900 句 ⇒ 必须变成「要滚」（证明量尺真的能分辨长/短）
   - 摘掉 `.eventbox` 的 `max-height` ⇒ 盒子必须顶出视口（证明判据不是恒真）
4. 新建 `game/tools/mb17b.test.ts`：钉住「普查脚本读的是 `events.ts` 而不是硬编码数字」「探针里的事件 id 来自普查、不写死」「两条判别力开关都在」。
5. 文档 `docs/事件正文普查MB17′-2026-12-08.md`：十一节（一句话 / 玩家看到什么 / 病史 / 开罗取证与诚实声明 / 32 条正文分布表 / 320×640 实测读数 / 判据表 / 判别力 / 新缺口 / 复现命令 / 结论）。
   - **开罗取证**去 `D:\项目\REA\REA\逆向\_逆向上游\TheRamenSensei\取证\textassets\xls_out\` 翻 `English.lproj__talk.txt` / `text.txt` 里事件类文案长度，写清「开罗事件正文平均多少字、最长多少字」，并**诚实声明**「本作的 73 字比它短/长」。翻不到就直说翻不到。
6. 证据 `game/data/evidence/mb17b-2026-12-08/`（普查 json + 320 档截图 `long-320x640.png` + 注入版 `long-320x640-injected.png`）。
7. **不许改产品代码**：`game/src/**` 一个字节都不许动（改了就四种子/构建都失去「逐位不变」这个硬证据）。发现缺陷只记缺口（**从 P870 起**，P866/P868 是主窗的）。
8. 交付摘要写 `.junshi/handoff/fork38-DELIVER.md`（九格：做了什么 / 读数 / 判据表 / 判别力 / 没做什么 / 新缺口 / 复现命令 / 文件清单 / commit hash）。
9. commit 在你自己的分支 `batch/event-census` 上，**不要 push**。

## 四、文件所有权（白名单之外的都别碰）

**你可以改/新建**：
- `tools/gate/event_census.py`（新）
- `tools/gate/mb17b_probe.py`（新）
- `game/tools/mb17b.test.ts`（新）
- `docs/事件正文普查MB17′-2026-12-08.md`（新）
- `game/data/evidence/mb17b-2026-12-08/**`（新）
- `.junshi/handoff/fork38-DELIVER.md`（新）

**禁碰**：`game/src/**` 全部 · `game/tools/` 下除 `mb17b.test.ts` 以外 · `tools/gate/` 下除上面两个以外（尤其 `playthrough_gate.py`、`mb15b_probe.py`、`tap_floor.py`、`mb16*.py`）· `docs/ACCEPTANCE.md` · `.junshi/ledger.md` · `deploy/**` · `game/public/sw.js` · `.gitignore`。

## 五、硬约束

- **只跑** `npx tsc --noEmit`、`npx vitest run tools/mb17b.test.ts`（在你的 worktree 里）、你自己的探针。
- **不许**跑 `npm run -s build` / `eye_gate` / `ai_gate` / `playthrough_gate` / `framediff_probe` / `probe:standin` / 部署 —— 这些是主窗的活，同时跑会互相踩。
- 端口**只用 4247**（`npx vite preview --port 4247 --strictPort`），跑完自己关。
- 别 push、别动 `main` 分支、别 `git add -A` 到主检出。
- 中文一律用 `write`/`edit` 工具写文件；`python -X utf8 -c "…"` 在 PowerShell 里必坏，落 `game/.tmp_*.py` 再跑，**收尾删掉**。

## 六、现成的可复用件（别重写）

- `tools/gate/mb15b_probe.py`：`PIN`（摆出事件弹窗的 JS）、`open_page()`、`MINUTE`、`read()`/`code_only()`/`rule_body()`；它的 `URL` 是**模块全局**，复用时要先 `M.URL = "http://localhost:4247/"`。
- `tools/gate/mb16b_probe.py`：`import mb15b_probe as M` 的写法、经济四常量检查、`--url` 参数化。
- `tools/gate/tap_floor.py`：`strip_comments()`、`COLLECT`。

## 七、七条坑（都是真踩过的）

1. PowerShell 里 `python -X utf8 -c "中文/引号/括号"` 必报 `ParserError` ⇒ 落 `.py` 文件。
2. `.ts` 测试文件里不要留 Python 习惯（`# -*- coding`、三引号文档串）⇒ vitest 报 `PARSE_ERROR: Invalid Character`、0 例。
3. 探针等「元素存在」会量到隐藏态假几何 ⇒ 必须查 `height ≥ 20 / width ≥ 40`、`closest('[hidden]')`、`display:none`。
4. 事件 id 写死会在数据改动后静默失效（批 MB14′ 踩过）⇒ 从普查结果取。
5. `eventbody` 的滚动要 `scrollTop > 0` 才算「滚得动」，只比 `scrollHeight > clientHeight` 可能是盒子坏了。
6. Windows 上 dev server 跑着时别用原子替换改 `game/` 里的文件（会留 `.tmpdir`，vite `EBUSY` 崩）。
7. 截图会占地方：证据目录只留 2–3 张关键图，别把 12 个事件全截一遍。

## 八、交付九格（回给小窗就说这九条）

做了什么 / 32 条正文分布读数 / 320×640 真实最长那条的读数（不必滚 or 滚得动，附数字）/ 判据表几条 true / 判别力两条读数 / 没做什么 / 新缺口（P870 起）/ 复现命令 / commit hash。

## 九、为什么这条值得单独做

P852 是**唯一一条「判据本身没在真实数据上跑过」的缺口**。批 MB15′ 的 900 句注入证明的是「盒子能滚」，不是「玩家的长正文能读」。这两件事差着一个量级：前者由样式决定，后者由**内容**决定。做完之后，事件弹窗的阅读体验才算在真实数据上有了底。

## 十、心跳（本批新增，主窗用 P868 的工具盯你）

每完成一块（普查跑通 / 探针首跑 / 判别力 / 文档），在 `.junshi/handoff/fork38-DELIVER.md` 里**追加一行**（`- hh:mm 做了什么`）。主窗的 `tools/gate/dispatch_watch.py` 会看这个文件的 mtime；**超过 20 分钟没有任何文件变化**会被判 `stalled` 并来问你。
