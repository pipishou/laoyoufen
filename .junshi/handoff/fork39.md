# fork39 任务书 · 批 MB18′ 副窗（P877 + P871）

> 你是这个仓库的**副窗**（开发窗口二）。主窗在同一时间做 **P870**（事件弹窗与引导卡的层序）。
> 你只做下面两条，**一行产品代码都不许改**。做完回一份九格交付摘要。

---

## 一、开工三读（先读，再动手）

1. `D:\项目\REA\REA\重构\老友粉店\AGENTS.md` —— 规矩（五门、数值纪律、坑）
2. `D:\项目\REA\REA\重构\老友粉店\docs\ACCEPTANCE.md` —— 只看第五节里 **P877** 与 **P871** 两行原文
3. `D:\项目\REA\REA\重构\老友粉店\.junshi\ledger.md` —— 只读**行 212**（上一批 MB17′ 那 12 条要点）

工作目录：`D:\项目\REA\REA\重构\老友粉店\.agents\worktrees\fork39`（分支 `batch/ports-posix`，起点 `471aaae`）。
`node_modules` 与 `game\node_modules` 两个 junction 已建好，`game\node_modules\.bin\vitest.cmd` 在。

---

## 二、两条缺口原文

### P877（ACCEPTANCE 第五节）
> `port_owners()` / `busy_neighbours()` 仍 Windows-only（`Get-NetTCPConnection` / `Get-CimInstance`）
> **判据**：非 Windows 用 `lsof -nP -i` / `ps` 取端口占用
> **为什么现在不做**：与 P866 同族但另一段代码，本批先修「残留浏览器」这条

### P871（ACCEPTANCE 第五节）
> 事件正文的「中位字数」口径未定：全表 83 条中位 31，只扫 `events.ts` 是 41.0
> **判据**：写清统计哪一层、按字符还是按折算行
> **为什么现在不做**：口径属内容判断，不在工具层

---

## 三、现状（HEAD `471aaae` 实测，别凭记忆）

### `tools/gate/playthrough_gate.py`（635 行）

| 行 | 是什么 |
| --- | --- |
| `:79` | `busy_neighbours()` —— **第 86 行 `if os.name != "nt": return []`**，非 Windows 直接返回空；Windows 走 `Get-CimInstance Win32_Process -Filter "Name='node.exe'"`，关键字 `("standin.probe", "probe:standin", "vitest")`，取前 4 条 |
| `:106` | `wait_quiet(seconds, step)` —— 消费 `busy_neighbours()`，别动 |
| `:165` | `port_owners(ports)` —— **第 171 行同样是 `if os.name != "nt": return []`**；Windows 用 `Get-NetTCPConnection -State Listen`，每行格式 `port=<n> pid=<n> name=<进程名>` |
| `:358` | `preflight_issues()` —— 消费 `port_owners()` 的行，判定靠 **`f"port={port} " in line`**（注意有尾随空格）与 `"端口被占 %s"` 拼句子 ⇒ **POSIX 输出的行必须长一个样**：`port=<n> pid=<n> name=<名>` |
| `:216`–`:341` | 批 MB17′ 已经修过的那半边（`stray_reason` / `parse_win_rows` / `parse_ps_rows` / `posix_name` / `stray_rows` / `stray_browsers`）—— **照着它的形状做**，别另发明 |

### `tools/gate/event_census.py`

上一次交付（批 MB17′ 副窗）已经在仓库里：扫 `game/src/data/events.ts` + `events-more.ts`，输出 83 条的 `chars` 等。
**先把它读一遍**，看清楚它现在**怎么数**、`--json` 输出什么字段，再决定 P871 怎么落。

---

## 四、判据（做完的标志，逐条可验）

### P877

1. `busy_neighbours()` 在非 Windows 上不再返回空：走 `ps -eo pid=,args=`，关键字同上，取前 4 条，
   **解析拆成纯函数** `parse_ps_procs(out) -> list[str]`（可单测，喂真 macOS `ps` 样本）。
2. `port_owners()` 在非 Windows 上走 `lsof -nP -iTCP -sTCP:LISTEN`（或等价的 `ps`+`lsof` 组合），
   **输出行与 Windows 同格式**：`port=4310 pid=123 name=node`；解析拆成纯函数 `parse_lsof_listen(out, ports) -> list[str]`。
   端口过滤只留 `ports` 里的；`name` 取进程名（`lsof` 的 `COMMAND` 列，去掉 `lsof` 自己的行）。
3. 两条都要**查不到就当没有**（`except` 里返回 `[]`，与 Windows 分支一致）—— 门不许因为查不到就崩。
4. 本机（Windows）跑一遍 `python -X utf8 -c "…"` 不许抛；`preflight_issues()` 的既有行为**一位不变**
   （行 382/386 那两处 `f"port={port} "` 依赖尾随空格）。
5. 新增 `game/tools/mb18b.test.ts`（≥6 例）：用**真 macOS 样本字符串**钉住两个解析器
   （至少含：一行 `node` 监听、一行 `lsof` 自己的 `COMMAND PID`、一个不在端口表里的端口、一个空格很多的命令行）。
6. 新增 `tools/gate/mb18b_probe.py`（≥12 条，全 true）：
   - A 源码 4 条：两个 `os.name` 分叉都在、两个 `parse_*` 纯函数在、`preflight_issues` 拼句没变、`DEFAULT_GATE_PORTS` 仍是 `4245-4248`
   - B 真跑 vitest 1 条（`mb18b.test.ts` 通过，正则取 `Tests\s+(\d+) passed`）
   - C 运行时 3 条：本机 `port_owners()` 不抛且返回 list、`busy_neighbours()` 不抛、`preflight_issues()` 用**注入的 owners** 拼出的句子仍是老样子
   - D 判别力 3 条（每条都要真改读数）：
     a. 把 `parse_lsof_listen` 的端口过滤去掉 ⇒ 不在表里的端口也进来（条数变多）
     b. 把输出行的尾随空格去掉（`port=%d pid=…`）⇒ `preflight_issues` 认不出「自家端口」，多报一条 issue
     c. 把 `busy_neighbours` 的关键字删一个（`vitest`）⇒ 同一份样本命中数变少
   - E 1 条：`game/data/entry-counts.json` 之类不被这轮改动影响（挑一个现成只读文件比一比即可）

### P871

7. **口径写死成一句话**（写进文档与 `event_census.py` 的 docstring）：
   > 事件正文长度一律报 **`chars`（去标记后的字符数，含标点、不含 HTML/标签）**；
   > 「折算行」只作旁证 —— 它随字体与宽度漂，跨作品比较**不用**它。
8. `event_census.py` 的 `--json` 里**同时**给出：`chars`（主口径）、`cjk`（中日韩字符数）、
   `lines320`（按 320×640 实测的字号/宽度折算行数，**只作旁证**），并在输出里打印一行口径说明。
   折算规则写清（例：320 档正文宽 286 CSS px、字号 13 px ⇒ 每行 ~22 全角字；不足一行按一行算）。
9. `--check` 子命令（或 `--assert`）：断言 **83 条 · chars min 20 · 中位 31 · max 73**，
   并断言 `cjk ≤ chars`；不符则 exit 1 并打印差在哪。这样下一批改文案时会当场翻红。
10. 文档里给出**一张对照小表**：`chars` 中位 31 / max 73 与「按 320 折行」中位 X / max Y（你真算出来的数），
    并写一句「为什么主口径用字符数」。
11. 至少 2 条判别力（进 `mb18b_probe`）：把 `chars` 换成「按折行」⇒ `--check` 翻红；
    把标记剥除去掉（数原文）⇒ 中位变大 ⇒ `--check` 翻红。

---

## 五、文件所有权（只许动这些）

**可以改 / 新建**
- `tools/gate/playthrough_gate.py`（**只**改 `busy_neighbours()` 与 `port_owners()` 及其新增的 `parse_*` 纯函数、以及它们的注释）
- `tools/gate/event_census.py`
- 新建 `tools/gate/mb18b_probe.py`
- 新建 `game/tools/mb18b.test.ts`
- 新建 `docs/端口与口径MB18′-2026-12-09.md`
- 证据落到 `game/data/evidence/mb18b-2026-12-09/`
- 新建 `.junshi/handoff/fork39-DELIVER.md`（九格交付）

**绝对不许碰**
- `game/src/**`（**一行产品代码都不许改**）
- `game/src/ui/hud.css` / `hud.responsive.css` / `hud.ts` / `guide.ts`（主窗的）
- `tools/gate/mb18_probe.py`（主窗的，可能还不存在，别抢）
- `tools/gate/tap_floor.py` / `tap_survey.py` / `mb17*.py` / `mb16*.py`
- `docs/ACCEPTANCE.md`、`.junshi/ledger.md`、`deploy/**`、`game/dist/**`、`sw.js`、`.gitignore`

---

## 六、硬约束

1. **不跑**：`npm run -s build` / `eye_gate` / `ai_gate` / `playthrough_gate` 全跑 / `framediff_probe` / `deploy` / `probe:standin`。这些是主窗合并后统一跑。
2. **可以跑**：`npx tsc --noEmit`（只读类型）、`npx vitest run tools/mb18b.test.ts`、你自己的探针。
   若要量浏览器，用 `npx vite preview --port 4247 --strictPort`（**只用 4247**，别占 4245/4246/4248）。
3. **中文一律走文件**：`python -X utf8 -c "…中文…"` 在 PowerShell 里会被吞成 `SyntaxError` —— 落 `game/.tmp_*.py` 再跑。
4. 改文件用 `edit` / `write` 工具（不要 `Set-Content -Encoding utf8`，会加 BOM）。
5. **判别力必须真改读数**：注入/替换之后要打印前后两个数，别只断言「做了替换」。
6. **探针要能自证失败**：一条判据只在「该绿」时绿，`--check` 这类要能在被改坏时 exit 非 0。
7. **不要 push**、不要建 worktree、不要改别的分支。做完在自己分支 commit 一次即可。
8. 新缺口从 **P880** 起号（P870——P879 已被主窗与本批占）。
9. 探针 12 条以上全 true 才算完；有红就修到绿，**不许把判据改松**。

---

## 七、坑表（这几条上一批真的踩过）

| 坑 | 现象 | 应对 |
| --- | --- | --- |
| `python -X utf8 -c` 带中文 | `SyntaxError` / `ParserError` | 落文件再跑 |
| `open(..., "wb")` 写 append-only 文件 | 整本被截断 | 追加一律 `"ab"` |
| 正则用 `.*` 配 `re.S` 匹配整段 | 灾难性回溯，脚本挂死 | 用行首锚点 + 有限重复 |
| `new URL(...).pathname` 取中文路径 | 百分号编码，8 例全红 | 用 `fileURLToPath` |
| 测试里跑带时间的 CLI | 隔十分钟再跑就翻红 | 阈值放大到不可能触发 |
| 只断言「函数返回了东西」 | 解析错了也绿 | 用真样本字符串钉住逐字段 |
| 判据只看源码字符串在不在 | 注释里也有 ⇒ 假绿 | 先 `strip_comments` 再找 |

---

## 八、必跑命令

```powershell
cd D:\项目\REA\REA\重构\老友粉店\.agents\worktrees\fork39

# 1. 类型（只读）
cd game; npx tsc --noEmit; cd ..

# 2. 你新建的测试
cd game; npx vitest run tools/mb18b.test.ts; cd ..

# 3. 你新建的探针（要在 dev server 上跑；只许 4247）
cd game; Start-Process npx.cmd "vite preview --port 4247 --strictPort"; cd ..
python -X utf8 tools/gate/mb18b_probe.py --url http://localhost:4247/
```

---

## 九、交付（九格，写进 `.junshi/handoff/fork39-DELIVER.md` 并在回信里复述）

1. **开工现场**：`HEAD`、分支、`git status` 干净与否
2. **改了什么**：逐文件 + 逐函数（带行号）
3. **判据读数**：P877 五条、P871 五条，各给数字
4. **判别力**：每条注入前后的两个数
5. **测试与探针**：`mb18b.test.ts` 几例、`mb18b_probe` 几/几 true
6. **没做什么**：本批明确没碰的东西（产品代码、ACCEPTANCE、账本…）
7. **新缺口**：P880 起，每条带判据与「为什么现在不做」
8. **诚实声明**：哪些数是你真跑出来的、哪些是做不到（例如本机是 Windows，POSIX 分支只能喂样本）
9. **commit hash 与分支名**（不要 push）
