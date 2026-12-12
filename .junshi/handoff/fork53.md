# 副窗3 任务书 · 批 MB30′ · 真界面塞 id + 夹具 sha 守门 + tsc 缓存（P1011 / P1012 / P1013）

> 你是**开发副窗3（W3）**。工作树 `.agents\worktrees\fork53`，分支 `batch/mb30-evidence`，dev 端口 **4251**。
> 本批编制：主窗 1 + 副窗 3（W1 fork51 + W2 fork52 + **你**），备用树 fork54/fork55 不绑。
> **本窗只做这三条**（同族：**验证的可信度**——不是产品功能，是「凭什么说验过了」）。别的缺口写进回报。

## 一、开工三读（读完再动手，读完回报三行）

1. `AGENTS.md` —— 重点：第二节「五门」与「探针是证据不是自查」、第六节坑表
2. `docs/00. 顶层…` + `docs/71. 档案…` + `docs/42. 指南：门与命令与通过标准.md`
3. `.junshi/ledger.md` 最后三行；另**必读** `docs/逻辑补三件MB28′-2026-12-12.md`（P1001 那套「真编译旧实现」的做法就是你要接着做的基础）

## 二、缺口原文与判据（ACCEPTANCE §五，逐字）

- **P1011** 名字替换只验了 dev 产物含 `INLINE_ID`，没在真界面塞 id 走一遍｜**判据**：真界面点出事件，正文里不出现 id｜备注「需要可控事件注入」
- **P1012** 旧实现夹具的真伪只在探针里比对，没有测试守住「夹具没被改」｜**判据**：夹具 sha 进单测｜备注「工程债」
- **P1013** 名字测试每次起一次 `tsc`（110–180 ms）｜**判据**：缓存编译产物或只测一次｜备注「用例少，先记着」

## 三、现场锚点（开工前先核）

- 夹具与旧实现编译：`tools/gate/mb28_old_build.mjs`、`tools/gate/mb28_old_probe.py`、`game/tools/mb28_old.test.ts`（批 MB28′ 副窗1 交付；**变红现场**在 `game/data/evidence/mb28-2026-12-12/old-impl-readout.txt`）。
- TS7 无 `transpileModule` ⇒ 现在是 `node node_modules/typescript/bin/tsc --ignoreConfig --target es2020 --module commonjs --skipLibCheck --outDir <tmp> <entry>` 真编译；**有 tsconfig 时必须 `--ignoreConfig`，否则 TS5112 不 emit**（这条别丢）。
- 名字替换实现：`game/src/data/people.ts`（`INLINE_ID` 在 `:35`、`personName` `:60`、句中替换 `:84`）；界面落点 `game/src/ui/dayNote.ts`。
- 可控事件注入的现成范式：`tools/gate/mb28b_probe.py`（`set_log` 式注入）、`mb26d_probe.py`（`--commit` + dev 守卫）。

## 四、怎么做（建议路径，可调整但要写理由）

1. **P1011**：在**真界面**里塞一条带 id 的事件（例如把队列里推进一条 `{ id: "npc_chen" }` 或直接写 `state.events.queue`），点开当日打烊单/事件弹窗，**读 DOM 正文文本**断言：① 不出现 `npc_chen` 这种 `_[a-z]` 形状的 id；② 出现了人话（如「隔壁陈姨」）。要能证伪：把替换注回旧写法 ⇒ 红。
2. **P1012**：给夹具加 **sha256 单测**（`game/tools/mb30c.test.ts`）：夹具文件内容 hash 与常量比对，改了夹具就红；并附一句「为什么不是探针里比」的理由（单测跑在每次 `vitest`，探针只在刻意跑时）。
3. **P1013**：给「旧实现编译」加缓存：产物按**源码 sha + tsc 参数**为键落 `game/.tmp_oldimpl/<sha>/`，命中就不重编；读数要求：首次 ≥ 110 ms、命中 ≤ 20 ms（实测写进回报）。缓存目录必须被 gitignore（`game/.tmp*` 已被忽略，确认一下）。

## 五、文件所有权（**只许改这些**）

- `game/tools/mb28_old.test.ts`、`tools/gate/mb28_old_probe.py`、`tools/gate/mb28_old_build.mjs`
- 新建：`game/tools/mb30c.test.ts`、`tools/gate/mb30c_probe.py`
- 证据：`game/data/evidence/mb30-2026-12-12/`（文件名带 `w3-` 前缀）
- **不许动**：`game/src/**`（三条都在验证层，一条产品代码都不用改；**若你判断必须改产品代码，停下来回报**）、`docs/ACCEPTANCE.md`、`.junshi/ledger.md`

## 六、硬约束

1. **本任务在当前会话内完成**；需要并行时回报请求，主窗统一开窗，**不得自行 `session_create`**。
2. 不 commit / push / build / `eye_gate` / `ai_gate` / `playthrough_gate` / `framediff_probe` / 部署 / 替身。改动留工作树，主窗代提交。
3. 四种子必须逐位不变：121 817 / 157 120 / 152 490 / 119 529。
4. **不许为了绿而降判据**：可以改口径（例如从「产物含 INLINE_ID」升级到「真界面不出现 id」），但只能在回报里写「强度不降，因为……」，且要有反事实证据。
5. dev 只用 4251；4346 只读。跑 WebKit/Chromium 两条通道时注意两者浏览器实例别抢端口。

## 七、必跑命令

```powershell
cd .agents\worktrees\fork53\game
npx tsc --noEmit
npx vitest run tools/mb30c.test.ts tools/mb28_old.test.ts tools/mb27.test.ts --no-file-parallelism
npx vite --port 4251 --strictPort --host 127.0.0.1
cd ..; python -X utf8 tools\gate\mb30c_probe.py --url http://localhost:4251/
python -X utf8 tools\gate\mb28_old_probe.py --url http://localhost:4251/
```

## 八、坑表（都真踩过）

- 改完不重启 dev，页面像没改（vite CSS/TS 变换缓存）；抓源文件读到新内容**不能**当「服务已新」的证据。
- 面板按页签缓存 HTML ⇒ 注入状态后要切页签逼重画。
- PowerShell 里 `git show :2:path > file` 会写出 **0 字节**；用 `git checkout <sha> -- <path>`。
- 探针在 preview 上与 dev 上行为不同（preview 供 dist）⇒ 需要源码注入的判据必须在 dev 上跑，并在探针里加 `needs_dev_server()` 守卫。
- 单测别用 `--config vitest.probe.config.ts`（include 只有 `src/**/*.probe.ts`，会报 `No test files found`）。

## 九、收工回报（九格，缺格算没做完）+ 新缺口号段

1. 这批做了什么（P1011/P1012/P1013 逐条）
2. 一句话是什么
3. 数字怎么动的（真界面正文样本、hash 值、编译耗时改前/改后）
4. 探针多少（`mb30c_probe` N/N、`mb28_old_probe` N/N，附反事实读数）
5. 还剩什么 + 下一步建议
6. 改了哪些文件（`git status --porcelain` 逐条）
7. `tsc` / 单测读数
8. 判别力证据（注回旧写法 ⇒ 红；恢复 ⇒ 绿）
9. 机检两行：`session_discipline_probe.mjs --days 0` 与 `plugin_doctor.mjs` 的数字

**新缺口号段：P1027 – P1029**。
