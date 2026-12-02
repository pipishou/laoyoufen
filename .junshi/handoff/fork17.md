# fork17 · 批 GD′（-2 窗）任务书 —— 内容侧取证：开罗有什么、我们有没有

> 你是我（主窗）派出去的第二个窗口。这一批是**第十三批之后的第十四批**，主题是「内容和设置的 gap」。
> 主窗做**设置**（设置面板对照开罗 + 补一条真落地）；你做**内容**（只读取证 + 一张能拍板的对照表 + 一个探针）。
> 开工前读这三份（缺一不可）：`AGENTS.md`、`docs/ACCEPTANCE.md` 第五节、`.junshi/ledger.md` 行 186。

---

## 一、你的工作树与硬约束

- worktree：`.agents\worktrees\fork17`，分支 `batch/content-audit`，起点 `a6ea551`。`node_modules` 与 `game\node_modules` 两个 junction 已建好。
- **跑 tsc / vitest / build 前必须 `cd fork17\game`**（在 worktree 根跑会假绿）。
- preview 用 **4247**：`npx vite preview --port 4247 --strictPort`（只听 IPv6，URL 写 `http://localhost:4247/`）。
- **禁止**：跑 `npm run -s probe:standin`（我在跑四种子）；跑 `framediff_probe --save-baseline`；`git checkout --` 任何文件；改 `game/src/sim/**`；改 `game/src/data/**`（**这一批你只读数据，不改**）；改 `docs/ACCEPTANCE.md`、`.junshi/ledger.md`、`deploy/**`、任何已有探针。
- 你只能新建/修改：`tools/gate/gd_probe.py`（新建）、`docs/内容对照GD′-2026-12-02.md`（新建）、`.junshi/handoff/fork17.md` 的 §9 交付块（追加）。
- 新缺口编号**从 P653 起**（P651/P652 我占了）。
- **每 30 分钟必须落一次盘**（`git add` + 本地 commit 到 `batch/content-audit`）。上一批的 -2 窗因为 55 分钟零落盘被收回，这一条是硬线。

## 二、这一批要回答的三个问题（按这个顺序做）

### 问题 1（P605 的判据原文：先量，再决定）

「台词量级差（我们 6 条 + 生成池 vs 开罗 244/1173/102）」——**判据是「先量『一局见到的不同台词数』」**，不是比行数。
你要做：
1. 在 `fork17\game` 里跑一局（或用现有探针的进店序列 + `window.__laoyou`），**统计一整天里出现过的不同台词条数**（`game/src/data/talk.ts` 的池子、`game/src/ui/` 里出现的台词、AI 回落句都算），至少给三档：第一天 / 前七天 / 一个月（可用 `__laoyou.state` 快进或直接调 `advanceMinute` 循环，**别真等**）。
2. 对照开罗：`D:\项目\REA\REA\逆向\_逆向上游\TheRamenSensei\取证\textassets\xls_out\English.lproj__talk.txt`（244 行）与 `...__text.txt`（1173 行）、`...__balloon.txt`（102 行）。**给出每一档「开罗一局大概见到多少条」的推算依据**（例如 talk 表按 day/progress 分桶的行数 × 我们一局的天数），并明确标注这是推算不是实测。
3. 结论一句话：**我们的台词是「量级不够」还是「分布不对」**（如果前七天就见完了全部 6 条 ⇒ 是分布不对；如果一天 1 条 ⇒ 是量级不够）。

### 问题 2（P604 剩下的两处「未取证」）

P604 原文四处，其中两处这一批必须收掉：
1. **奖杯 30 vs 39 缺的 9 条是哪 9 条**：开罗 `English.lproj__trophy.txt`（39 行）逐行读，把每行的条件列出来（`_model_report.md` 里有前 12 行的解码样例，格式是 `id \t 文案 \t …`）；我们的 `game/src/data/trophy.ts` 逐条对，**列出「开罗有我们没有」的 9 条**（或证明不是 9 条），每条给一句「为什么不抄 / 该抄成什么」。
2. **三个赛场权重是否逐场不同**：开罗 `English.lproj__contest.txt`（3 行，每行末尾有 `650&1000&150&153|…` 这样的阶梯串）与 `...__rally.txt`（54 行）；我们 `game/src/data/arena.ts` 的三个赛场（`:55 / :66 / :77` 附近有权重）。**结论要么「逐场不同，逐条列出差在哪」，要么「三个赛场只差门槛不差权重」**。

### 问题 3（这条决定这批有没有「落地」）

从上面两问的发现里挑**一条成本最低的**，做成能看见的东西 —— 但**不许动数据表**，只许动探针与文档。允许的落地形态：
- 在 `gd_probe.py` 里把它钉成一条判据（例如「我们的 trophy 条数 / 开罗条数 / 差额 = 文档里那 9 条」）。
- 若你判断某一条必须改数据才有意义，**只写进文档的「下一批建议」，不要动手**。

## 三、`tools/gate/gd_probe.py` 的写法（照 `tools/gate/ga_probe.py` 的结构）

必须是**能自证会红**的探针，不是打印脚本。建议 8–10 条：

| id | 判据 |
| --- | --- |
| `kairo_talk_rows` | 开罗 `talk.txt` 行数 = 244（从证据目录读；读不到就判红并写清路径） |
| `our_talk_pool_count` | 我们的台词池条数 = 文档里写的那个数（从源码数） |
| `lines_per_day_measured` | 一局第一天的不同台词数 = 文档里那个数（源码/运行两种取法任选，写清取法） |
| `trophy_gap_count` | 奖杯差额 = 文档里那个数，且**逐条点名**（每一条都要能在开罗 trophy.txt 里找到） |
| `trophy_text_matches` | 我们那 30 条的 id 与开罗对应行的 id 一一对上（对不上就列出差集） |
| `arena_weights_verdict` | 赛场权重的结论与 `game/src/data/arena.ts` 实际数字一致（写死数字，改了就红） |
| `docs_have_sources` | 文档里每条结论都带出处（`talk.txt:N` / `trophy.txt:N` 之类），**没有任何一条只有结论没有行号** |
| `discriminative_gap` | 判别力：把文档里那个差额改错 1，`trophy_gap_count` 必红（可只做注释级证明，写清怎么验的） |
| `no_data_files_touched` | `git -C .agents/worktrees/fork17 status --porcelain game/src/data` 必须为空（证明这一批没偷偷改数据） |

产物落 `game/data/evidence/gd-2026-12-02/gd_probe/probe.json`。

## 四、必跑命令（在你自己的 worktree 里）

```powershell
cd .agents\worktrees\fork17\game
npx tsc --noEmit
npx vitest run --no-file-parallelism          # 只允许你新增的测试文件，其它必须全绿
cd ..
python -X utf8 tools/gate/gd_probe.py         # 全 true
```

**不要跑** `npm run -s build`（我这边在跑）、不要跑 `eye_gate`/`ai_gate`/`playthrough_gate`/`framediff_probe`。

## 五、边界与坑（这台机器踩过的）

1. `Get-Content` 直接打印中文会变 GBK 乱码 ⇒ 读中文文件用 `read` 工具或 `python -X utf8`。
2. `python -X utf8 -c "…中文…"` 在 PowerShell **必坏** ⇒ 一律把脚本 `write` 到 `game/.tmp_*.py` 再跑。
3. `game/src/sim/customer.ts`、`state.ts` **是 CRLF**；改它们要用按行尾规范化的替换（你这一批不改它们，记着就行）。
4. 取证目录是**只读资料**：`D:\项目\REA\REA\逆向\_逆向上游\TheRamenSensei\取证\`（`textassets\xls_out\` 里是已解码的 `English.lproj__*.txt`；`dump\` 里有 `dump.cs` 10 MB / `stringliteral.json`）。**不要把大文件读进上下文**，用 `Select-String` 精确取行。
5. 开罗的数值单位是「kcu / 分」一类，**别直接换算成我们的元**，对照只给「条数、档位、有无」，换算留给我。
6. `English.lproj__trophy.txt` 的条件是**模板串**（`Get <0> customers!` 里的 `<0>` 是数值占位），解码样例在 `_model_report.md` §3。

## 六、DELIVER 九格（交回来我只认这九格）

```
branch: batch/content-audit
commits: <hash>[, <hash>]
files:
  - tools/gate/gd_probe.py（N 条）
  - docs/内容对照GD′-2026-12-02.md（行数）
  - game/data/evidence/gd-2026-12-02/gd_probe/probe.json
answers:
  1) 台词：我们一局第一天 X 条 / 前七天 Y 条 / 一个月 Z 条；开罗推算 A/B/C 条（依据：…）
     结论：量级不够 / 分布不对（一句话）
  2) 奖杯：开罗 39 条 - 我们 30 条 = 缺 <k> 条，逐条点名：…（每条带 trophy.txt 行号）
  3) 赛场权重：<结论>（带 contest.txt / arena.ts 行号）
checks: tsc=<0> | vitest=<N 文件 M 例> | gd_probe=<n/n>
gaps: <P653 起的新缺口，每条带判据与「为什么现在不做」>
not_done: <你判断该做但没做的，一句话一条>
```

## 七、为什么这件事值得做（别只当作业）

`docs/ACCEPTANCE.md` 里有一整类缺口写着「**未取证**」（P604）与「**先量再决定**」（P605）。这类缺口会一直挂着，因为**没人愿意去读 244 行英文台词**。但它们是唯一能回答「这个游戏到底像不像开罗」的地方 —— 我们的表比开罗少了 80% 的内容，是**刻意少**还是**漏了**，只有对照表能说清。你交回来的那张表，下一批做内容的人会直接拿去用。


---

## 九、批 GD′ 交付块（2026-12-02）

```
branch: batch/content-audit
commits: e30b626
files:
  - tools/gate/gd_probe.py（17 条判据，含 1 条判别力 + 1 条 no_data_files_touched 自证）
  - docs/内容对照GD′-2026-12-02.md（190 行）
  - game/data/evidence/gd-2026-12-02/gd_probe/probe.json
answers:
  1) 台词：我们一局第一天 28 条 / 前七天 44 条 / 一个月 47 条（池子 6 场面 × 10 句 = 60 句 / 1,522 字符）。
     开罗推算 150–346 条 / 29,697 字符（依据：talk.txt 244 行 = 734 句 = 29,697 字符、平均 40.5 字符/句，
     stage 只有 1/2 两档 ⇒ 一个 story 档能见到的就是该档全部行；balloon.txt 102 条短感叹 / 1,025 字符；
     上限 244+102=346、下限只走 stage1 ≈ 150。**推算不是实测**）
     结论：**量级不够**（条数差 3–7 倍、字数差约 20 倍）；但更扎眼的是**分布**——第 7 天就见掉 44/60（73%），
     第 2 天起每天 24–33 条全是重复，`gift` 那 10 句整个月 0 次触发。
  2) 奖杯：**「缺 9 条」不成立**。开罗 39 行 = 11 个模板家族，我们 30 条 = 六组；按族对齐 = 23 + 16 = 39。
     整族没有 6 族 / 23 行：`Get <0> total customer level!`(trophy.txt:5–8) · `Get <0> regulars!`(:9–12) ·
       `Make noodles <0> times!`(:13–15) · `Make soup <0> times!`(:16–18) · `Get at least <1> <0>!`(:19–22) ·
       `Make ramen <0> times!`(:23–27)。
     有但不够 / 语义不同 5 族 / 16 行：`Get <0> customers!`(:1–4，我们 2/4 档) · `Get <0>G!`(:28–30，我们记单日营收而非累计) ·
       `Get <0> people in line!`(:31–33，我们 1/3 档) · `Get manager rank <0>!`(:34–36，我们记段位) ·
       `Get <0> total victories!`(:37–39，我们 1/3 档)。
     另：我们 30 条里 12 条是开罗 trophy 表外的动作型成就（借 Item Shop / Rank up / Investment 等表）；
     3 处注记对不上（`Trophy: Earn <0>` ×2、`Trophy: Serve <0>`，trophy.txt 查无此模板）。
  3) 赛场权重：**逐场不同**。我们 `game/src/data/arena.ts:58/69/80` 三组四维权重两两不等
     （0.40/0.15/0.30/0.15 · 0.25/0.40/0.10/0.25 · 0.30/0.20/0.20/0.30，各自和为 1，`gd_probe` 钉住）；
     开罗的「按场不同」**不在** `contest.txt`（3 行 × 5 档阶梯，无任何权重字段），
     而在 `ramencalc.txt` 的门号 0–3 常数里（同一公式换门号常数就变，如 30/50 → 40/60）。
checks: tsc=0 | vitest=127 文件 1281 例 | gd_probe=17/17
gaps:
  P653 `gift` 场面 10 句在整个营业循环里 0 次触发（判据：一局 30 天内 gift 台词 ≥1 次；不做：要改 sim/talk.ts 的场面判定，本批只读）
  P654 3 处 `kairo:` 注记指向 trophy.txt 不存在的模板（Trophy: Earn <0> ×2 / Serve <0>；判据：30 条注记全部能落地或标注「借自别的表」）
  P655 台词池第 7 天饱和（44/60），第 2 天起每天全是重复（判据：第 14 天仍 ≥3 条/天是「首次出现」）
  P656 ramencalc 的门号 0–3 与赛场/评委的映射未解出（判据：能用表达式复算出三档权重表与 arena.ts 并列）
not_done: 没在开罗里实跑一局量「一局到底见多少条」；没解 ramencalc 的求值（只到「门号换常数」这一层）；没建次数型计数器（要改数据）
```
