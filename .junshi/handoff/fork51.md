# 任务书 · 副窗1（W1）· 批 MB28′ · P1001

> 你的工作树是 `D:\项目\REA\REA\重构\老友粉店\.agents\worktrees\fork51`，分支 `batch/mb28-oldimpl`（起点 `ae80553`，旧树已回收勿引用）。
> 你只在这棵树里写。主检出（`…\老友粉店` 根）与 fork52 / fork53 的树**不许碰**。

## 〇、开工先做（三段式第一段，回报三行）

```powershell
cd D:\项目\REA\REA\重构\老友粉店\.agents\worktrees\fork51
pwd; git branch --show-current; git status -sb; git log --oneline -1
```

若 `pwd` 不存在或分支不是 `batch/mb28-oldimpl`，**停下来回报**，不要硬跑。

## 一、先读三份（别跳）

1. `AGENTS.md`（仓库根，八节都读，尤其 §三 数值纪律、§六 本机坑、§八 多窗口）
2. `docs/ACCEPTANCE.md` 第五节里 **P1001** 这一行（`:614`）
3. `.junshi/ledger.md` 最后三行（批 MB27′ 做了什么）

## 二、这条缺口原文（逐字）

> **P1001** 判别力是反事实断言，没真跑旧实现｜判据：用 esbuild 把旧版 `people.ts` 编成临时模块，跑同一套断言必须红｜备注「会往仓里引入一次性构建脚本，未批」

**要解决的真问题**：`game/tools/mb27.test.ts` 里那些「判别力」用例，现在的做法是**源码字符串断言**（比如「旧实现里 `INLINE_ID` 的替换那一段不存在」）——这只能证明文字变了，**不能证明旧实现在跑的时候真的会印出 id**。这条要的是：**把旧实现真的执行一遍，让它在同一套断言下变红。**

## 三、现场事实（我已核过，别重复找）

- `game/src/data/people.ts` 93 行（提交 `ae80553` 时点）：
  - `:29-35` 批 MB27′（解 P991）加的 `INLINE_ID = /[A-Za-z][A-Za-z0-9]*(?:_[A-Za-z0-9]+)+/g`
  - `:45-60` `personName()`：整串 id 形状就查表，查不到给 `FALLBACK_NAME`（不把 id 抛给玩家）
  - `:70-93` 句子里夹 id 的逐个 token 替换（这就是 P991 修的那一段）
- 老测试：`game/tools/mb27.test.ts`（W1 自己的文件，可改）。
- **esbuild 不在这台机器上**：`game/node_modules/esbuild`、`node_modules/esbuild`、`game/node_modules/.bin/esbuild`、`vite` 的 `node_modules/esbuild` 全部 **False**；`vite` 的 `devDependencies.esbuild` 写的是 `^0.28.2` 但没装。
- **`typescript` 装了**：`game/node_modules/typescript` 存在（`Test-Path` = True）。

## 四、怎么做（判据不变，实现换工具，但必须写明）

1. **建「旧实现」夹具**：把 `people.ts` 的**旧版**（批 MB27′ 之前那一版：没有 `INLINE_ID` 替换、`personName` 只做整串查表）原文写成一份测试内常量 `OLD_PEOPLE_SRC`（就在测试文件里，**不要**往 `game/src` 里塞 `.old.ts`）。
   - 旧源码从 `git show ef2f2f5~1:game/src/data/people.ts` 取（若那次提交的父版本已是新版，就用 `git log --oneline -- game/src/data/people.ts` 找到 P991 之前那次提交）。**取不到就自己按 P991 的描述重写一个最小旧版**，并在测试注释里说明来源。
2. **真执行它**：用 TypeScript 自带的编译器 API 把它转成 JS 再跑（**不加新依赖**）：
   ```ts
   import ts from "typescript";
   const js = ts.transpileModule(OLD_PEOPLE_SRC, {
     compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2020 },
   }).outputText;
   ```
   然后在 `new Function("exports","require","module", js + "\nreturn exports;")` 里拿到 `personName`。
   旧源码里若 `import` 了别的东西，用最小 `require` 桩（返回 `{ CUSTOMER_ARCHETYPES: [] , EVENT_PEOPLE: [] }` 之类）—— **同一个夹具下新旧两版拿到同一份桩**，这样比较才公平。
   - 如果 `transpileModule` 这条路走不通（比如旧源码语法不被接受），**先回报**，不要私自 `npm i -D esbuild`（那会改 `package.json` 与锁文件）。
3. **同一套断言跑两遍**（这才是「判别力」）：
   - 新实现（`import { personName } from "../src/data/people"`）⇒ **全过**；
   - 旧实现（夹具）⇒ **必须红**，且红在**具体那一条**（断言里要能看出「旧版把 `npc_chen` 印出来了」）。
   - 至少覆盖 3 条：句子里夹 id（`"明天 npc_chen 来"`）、整串 id（`"npc_chen"`）、表里没有的下划线 id（`"fu_night_crowd"`）。
4. **测试文件**：新建 `game/tools/mb28_old.test.ts`（你自己认领的文件），不要塞进 `mb27.test.ts` 里搅。
5. **探针**：新建 `tools/gate/mb28_old_probe.py`（≥8 项，全 true 才算过），至少包含：
   - `a_fixture_is_old`：测试文件里能读到「旧版没有 INLINE_ID 替换」的证据（常量内容断言）；
   - `a_old_runs`：`npx vitest run tools/mb28_old.test.ts` **rc=0**（新实现过 + 旧实现在同一断言下被捕获，用「反转断言」写法：`expect(oldRun()).not.toBe(newRun())`）；
   - `b_new_passes`：同一套断言对新实现全过；
   - `c_discriminative`（**判别力**）：把 `game/src/data/people.ts` 的 `INLINE_ID` 替换逻辑**临时注回旧写法**（备份 → 改 → 跑 → 还原），`mb28_old.test.ts` **必须变红**；
   - `d_no_new_deps`：`game/package.json` 的 `dependencies` + `devDependencies` 里**没有** `esbuild`，且 `game/package-lock.json` 未被改（`git status --porcelain game/package-lock.json` 为空）；
   - `e_scope`：本窗只动了自己认领的文件（`git status --porcelain` 里没有 `game/src/**` 之外的产品代码，除了 C 段临时改动必须已还原）。
   - 探针必须能把失败原因说人话（每条一个 `ok` + `detail`）。
6. **在任务书里给我（主窗）留一段「口径变更说明」**：本批把「用 esbuild」换成「用 typescript.transpileModule」，理由（esbuild 未安装、不加新依赖），以及**判据没降**的证据。这段要写进你的交付回执。

## 五、文件所有权（只许写这些）

- `game/src/data/people.ts`（只在 C 段临时改，必须还原）
- `game/tools/mb28_old.test.ts`（新建）
- `tools/gate/mb28_old_probe.py`（新建）
- `tools/gate/mb28_old_build.mjs`（**只有**你真需要一个独立构建脚本时才建；能放测试里就别建）
- `game/data/evidence/mb28-2026-12-12/`（你的证据落这里）

**不许**：改 `game/src/sim/**`、`game/src/ui/**`、`docs/ACCEPTANCE.md`、`.junshi/ledger.md`、`deploy/`、`game/package.json`、`game/package-lock.json`。

## 六、硬约束

- 端口：**4247**（`npx vite preview --port 4247 --strictPort`，只听 IPv6，URL 用 `http://localhost:4247/`）。4346 是主窗的，**只读不杀**。
- **不许** `npm run -s build`、`eye_gate`、`ai_gate`、`playthrough_gate`、`framediff_probe`、`npm run -s probe:standin`（替身 5–10 分钟且抢 CPU）、`deploy`。
- **不许** `git commit` / `git push` / `git checkout -b` / `git worktree`。改完留在工作区，主窗来收。
- 单测只跑自己那几个文件（`npx vitest run tools/mb28_old.test.ts` + `game/tools/mb27.test.ts` 两条命令），**不要**跑全量（那是主窗合并后的活）。
- 数值纪律：本批不碰经济。若你发现四种子口径被影响，**停下来回报**。

## 七、必跑命令（把输出贴进回执）

```powershell
cd D:\项目\REA\REA\重构\老友粉店\.agents\worktrees\fork51\game
npx tsc --noEmit
npx vitest run tools/mb28_old.test.ts tools/mb27.test.ts
cd ..
python -X utf8 tools/gate/mb28_old_probe.py --url http://localhost:4247/
```

## 八、坑（本仓踩过的）

| 坑 | 应对 |
| --- | --- |
| PowerShell 里 `python -X utf8 -c "…中文/引号…"` | 引号必被吞。落 `game/.tmp_*.py` 再跑（首行 `# -*- coding: utf-8 -*-`） |
| `Set-Content -Encoding utf8` | 加 BOM，TS 炸。改文件用 `edit`/`write` 工具或 python `encoding='utf-8'` 写 |
| vitest 并行 | 只跑两个文件可以并行；**全量**必须 `--no-file-parallelism`（主窗的活） |
| 面板缓存键 | 本批不碰面板，但你若顺手改了任何 `s.xxx` 渲染，必须同步 key（已踩 24 次） |
| 探针自己重写证据 | 判别力段里临时改产品代码，**必须** try/finally 还原，跑完 `git status` 干净（证据目录除外） |
| `git push` | 你不 push，别管 |

## 九、交付九格（回执按这九格写，缺一格算没做完）

1. 一句话：这条缺口现在是什么状态
2. 改了什么（文件 + 行号 + 字节数变化）
3. 旧实现夹具怎么来的（哪次提交 / 怎么取）
4. 真执行的证据：旧实现在哪三条断言上红、红成什么样（贴断言输出）
5. 探针：多少项 / 全 true / 判别力那条怎么红的
6. 口径变更说明（esbuild → typescript.transpileModule，判据没降的理由）
7. 必跑命令的输出（tsc / vitest / 探针）
8. 新缺口（用 **P1011–P1013** 这个号段，号码连续、每条写判据与为什么现在不做）
9. 还剩什么 + 给主窗的合并提示（哪些文件会冲突、需要主窗补哪个 key）

回执**直接回给 `cs_dM0g00RHUY`**（主任务窗），不要发别人。
