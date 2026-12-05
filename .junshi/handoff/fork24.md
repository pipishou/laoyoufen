# fork24 · 批 MB3′（-2 窗）任务书 · 分支 `batch/gate-visible` · 起点 `3ac7f20`

> 这一批两窗并行：**主窗（我）做 P731 + P732**（那两支文案到底能不能出现 —— 全在 `ui/dayNote.ts` 与 `sim/`），**你做 P734 + P733**（门能不能看见 + 同一句话只许一个出处）。
> 你的工作树：`.agents\worktrees\fork24`，分支 `batch/gate-visible`，两个 `node_modules` 已经 junction 好。
> **preview 用 4247**，`cd fork24\game` 再跑 tsc。

---

## 0. 开工三读（不做就动手 = 违规）

1. `AGENTS.md`（规矩：五门、数值纪律、机器坑）
2. `docs/ACCEPTANCE.md` 第一节（当期是什么）与第五节 P731–P734（本批四条缺口）
3. `.junshi/ledger.md` 末三行（行 195 NA′ / 196 OA′ / 197 OA2′）

再 `skill` 加载 **`game-ui-ux`**（你要动打烊单的截图与文案呈现）与 **`laoyoufen-batch`**。

---

## 1. 你这一窗的两条缺口（原文照抄）

- **P734** 帧差门的 `closing` 夹具那天的流失不是「队满 / 等不及」主因 ⇒ 上一批（OA2′）新增的两句在帧差里**永远拍不到**，这条门对它们是盲的。
  **判据**：帧差状态里至少有一张 `closing` 变体的画面**含「等不及」那一支的句子**（探针能从 DOM 文本里读到），且增加的状态在基准里存在、复跑 0 px。
- **P733** `game/src/data/crew.ts:91` 的「不过今天卡的不是灶：座位和街上的人先顶着天花板，多开一口火也不会多卖。」与打烊单新句（`game/src/ui/dayNote.ts` 的 `waitClause`）是同义两处。
  **判据**：这一句事实只有**一个出处**（新模块），两处都从它取；`tools/crew-literal.test.ts` 的禁令表跟着改，且**改坏任一调用点 ⇒ 探针必红**。

---

## 2. 分工与文件所有权（硬边界）

**你的（可改/可建）**
- `tools/gate/framediff_probe.py`（P734：加 `closing` 变体状态 + 夹具）
- 新建 `game/src/data/bottleneck-words.ts`（P733 的唯一出处模块）
- `game/src/data/crew.ts`（只把 `crewWhyWords(false, …)` 那支改成调新模块）
- `game/tools/crew-literal.test.ts`（禁令表跟改）
- 新建 `tools/gate/mb3_probe.py`（你的探针）
- 新建 `docs/门能看见才算门MB3′-2026-12-05.md`（你的文档）

**我的（你一个字都别动）**
- `game/src/ui/dayNote.ts` / `dayNote.test.ts`（我在改 P731 / P732）
- `game/src/sim/**`、`game/src/data/**`（除上面列的）
- `docs/ACCEPTANCE.md`、`.junshi/ledger.md`、`deploy/**`、`game/public/sw.js`
- 主窗的探针 `tools/gate/oa2_probe.py`、`tools/gate/p73_probe.py`

**合并约定**：我先合，我合并时会把 `dayNote.ts` 的 `waitClause` 接到你的 `bottleneck-words.ts` 上（"打烊单"那一档语体）。所以你**必须**在模块里留下两个语体入口，签名写死成：

```ts
export type BottleneckRegister = "panel" | "night";
/**
 * 「灶不是那道闸」这一句事实的唯一出处（批 MB3′，解 P733）。
 * panel = 店面页/雇工面板的长句；night = 打烊单那一句（带两个读数）。
 * 数字由调用方给（AGENTS.md 三、数值纪律：文案不产数字）。
 */
export function stoveNotBindingWords(register: BottleneckRegister): string;
/** 「街上来的人就这么多，添什么都不多卖」的唯一出处（`demandBlocked` 那一档） */
export function demandBlockedWords(register: BottleneckRegister): string;
```

`night` 档的句子我会拼读数（`灶一天能出 N 碗，座位只坐得下 M 碗`），你只要给**骨架**（例：`灶不是瓶颈 —— 加座比加灶管用`，不带数字）。**骨架里出现的任何字都要能在 `crew-literal.test.ts` 里被认出来**，禁令表按你的新写法改。

---

## 3. P734 怎么做（我给了量尺结论，你照做即可）

上一批 OA2′ 的 `closing` 夹具在 `tools/gate/framediff_probe.py` 里，那天流失的主因是 `price` 或 `queue`，所以 `dayNote` 的「等不及」支永远不出现。做法建议：

1. 先读 `tools/gate/framediff_probe.py` 里 `closing` 那一段（`s.dayReport = { … }` 的手写对象），确认它现在写了哪些字段（`served` / `lost` / `lostQueue` / `lostPrice` / `lostWait` / `cash` / `avgSat` …）。
2. 加 **1–2 个** `closing` 变体状态（名字自定，建议 `closing-wait` 与 `closing-gift` 之类），把 `lostWait` 写成主因（`lostWait > lostQueue && > lostPrice`，例如 `lost: 14, lostWait: 9, lostQueue: 3, lostPrice: 2`，`served` 30 左右），并**保证那一天不带行情**（`marketId: undefined`）以免行情句插进来。
3. 跑 `--save-baseline`（只重存你新增的那几个状态：`--only <state1>,<state2>`）→ 再跑一次全量要 **0 px**。
4. 探针要能从**截图对应的页面文本**里读到「等不及」那句；最稳的做法是像 `la_probe` / `oa2_probe` 那样用 Playwright 打开同一状态、读 `.daynote` 的 `textContent` 并断言含「等不及」。

---

## 4. P733 怎么做

1. 新建 `game/src/data/bottleneck-words.ts`（纯字符串，无 import 副作用），两个语体各自的句子：
   - `panel`：「不过今天卡的不是灶：座位和街上的人先顶着天花板，多开一口火也不会多卖。」（**保留现在的原文**，别改字，它被 `crew-literal.test.ts` 与既有快照钉着）
   - `night`：骨架 `灶不是瓶颈 —— 加座比加灶管用`（不带数字）
   - `demandBlockedWords`：`panel` 用现在 `crewWhyWords` / 其它地方的现成说法（先 `grep` 确认有没有，有就照抄），`night` 给骨架 `灶和座位都不是瓶颈 —— 街上今晚就这么些人`
2. `game/src/data/crew.ts` 的 `crewWhyWords(false, …)` 改成 `return stoveNotBindingWords("panel");`
3. `game/tools/crew-literal.test.ts`：禁令表里凡是指向 `src/data/crew.ts` 的句子，**自处改成新模块**；再补一条断言「`crew.ts` 里不许再出现那句话的字面量」。
4. 你**不要**在 `dayNote.ts` 里加 import（那是我的活），但要在探针里断言 `dayNote.ts` 的 `waitClause` **将来**能接上（别断言现在就接 —— 那会红）。

---

## 5. 你的探针 `tools/gate/mb3_probe.py`（12–16 条）

| 组 | 判据 | 怎么量 |
| --- | --- | --- |
| A P734 | `closing_variants_exist` | `framediff_probe.py` 里 `closing` 变体 ≥ 2 个，且每个都有 `lostWait` 字段 |
|  | `wait_is_dominant_in_fixture` | 至少一个变体满足 `lostWait > lostQueue && lostWait > lostPrice` 且 `lost > 0` |
|  | `no_market_on_wait_variant` | 那个变体没有 `marketId`（否则行情句会插进来） |
|  | `wait_closing_renders`（**运行时**） | 起 preview，进那个状态，读 `.daynote` 含「等不及」 |
|  | `baseline_has_variant` | `game/data/evidence/framediff/baseline/<新状态>/<某个视口>.png` 存在 |
| B P733 | `words_module_exists` | 新模块有两个导出、签名含 `BottleneckRegister` |
|  | `crew_reads_module` | `crew.ts` 的 `crewWhyWords` 体内出现 `stoveNotBindingWords("panel")` |
|  | `literal_banned_moved` | `crew.ts` 里那句话 0 处；禁令表指向新模块 |
|  | `night_skeleton_has_no_number` | `night` 档句子不含数字（`\d`） |
| C 判别力 | `discriminative_fixture` | 把 `lostWait` 改回 0 ⇒ `wait_is_dominant_in_fixture` 必假 |
|  | `discriminative_crew` | 把 `crewWhyWords(false)` 改回手写句 ⇒ `crew_reads_module` 必假 |
| D | `no_econ_touch` | `queueMax: 12` / `patienceScale: 1.5` / `MARKET_CHANCE = 0.34` / `MARKET_CAP = 0.35` 仍在 |

---

## 6. 必跑命令（在你自己的工作树里）

```powershell
cd .agents\worktrees\fork24\game
npx tsc --noEmit
npx vitest run --no-file-parallelism tools/crew-literal.test.ts
cd ..
python -X utf8 tools\gate\mb3_probe.py
```

**不要跑**：`probe:standin`（四种子由主窗统一跑）、`npm run -s build`、`eye_gate`、`ai_gate`、`playthrough_gate`、`deploy`、`framediff --save-baseline`（除了你新增的 `closing` 变体，且必须 `--only` 限定）。
帧差基准文件在 `game/data/evidence/framediff/`，你只许动你自己新增状态的目录。

---

## 7. 坑（都是踩过的）

1. **`framediff_probe.py` 的 `closing` 夹具是手写对象** —— 少字段会让页面印 `¥NaN`（批 IA′ 的 P668 就是这么来的），加变体时把 `cash` 也写上。
2. `vite preview` 只听 IPv6：URL 写 `http://localhost:4247/`，写 `127.0.0.1` 会 `ERR_CONNECTION_REFUSED`。
3. `eye_gate` 会清 `game/data/evidence/<slug>` —— 你不需要跑它，但**别把证据写到别人的 slug 目录里**。
4. PowerShell 里 `python -X utf8 -c "…中文…"` 必坏；改文件用 `edit`/`write` 工具，脚本落 `game/.tmp_*.py`。
5. 行尾：`game/src/data/crew.ts` 与 `tools/crew-literal.test.ts` 是 **LF**；`game/src/ui/*` 是 LF 或 CRLF 混着 —— 改之前先确认。
6. `crew-literal.test.ts` 会把**注释**剥掉再扫，所以你写注释解释没问题；但**字符串字面量**里出现被禁的句子就红。
7. 新缺口号从 **P735** 起。

---

## 8. DELIVER（九格，缺一格算没做完）

1. 代码改动（两个文件 + 新模块）
2. 单测（`crew-literal.test.ts` 改好；如需新断言加在那里）
3. `tools/gate/mb3_probe.py` 全 true + 产物落 `game/data/evidence/mb3-2026-12-05/mb3_probe/`
4. `framediff` 新基准 + 复跑 0 px 的读数（贴给我）
5. `docs/门能看见才算门MB3′-2026-12-05.md`（八节：两条缺口原文 / 帧差为什么是盲的 / 加变体的做法与读数 / 同义句收成一处 / 12–16 条判据表 / 验收 / 新缺口 P735 起 / 复现命令）
6. `git commit`（`feat(gate): batch MB3' - …`）+ **不要 push**
7. 回话给我：commit hash / 探针条数 / 帧差读数 / 改了哪些文件 / 新缺口号
8. 每 30 分钟必须有一次落盘（哪怕只改一行）
9. 若发现我给的口径与代码不符 —— **以代码为准，写清哪里不符**

---

## 9. 为什么值得做

这两条是「门」与「文案」的两种腐烂：P734 是**门看不见自己该看的东西**（全绿但盲），P733 是**同一句话有两个出处**（改一处忘一处）。前者会让后面的批次误以为「画面没变」，后者是这个仓库最常见的复发型缺口（P451 → P462 → P467 → P733 已经第四次）。

---

## 10. 交付记录（批 MB3′，-2 窗）

| 格 | 内容 |
| --- | --- |
| `branch` | `batch/gate-visible`（worktree `.agents\worktrees\fork24`，起点 `3ac7f20`，**未 push**） |
| `commit` | 见本条末尾 `sha`（一次性提交：代码 + 夹具 + 基准 + 探针 + 文档） |
| `files` | 新增 `game/src/data/bottleneck-words.ts`、`tools/gate/mb3_probe.py`、`docs/门能看见才算门MB3′-2026-12-05.md`；改 `game/src/data/crew.ts`、`game/tools/crew-literal.test.ts`、`tools/gate/framediff_probe.py`（+ 两格夹具）、帧差基准（`baseline/closing-wait/`、`baseline/closing-queue/` 各 3 张 + `shots/` 各 3 张 + 五份元数据）、`game/data/evidence/mb3-2026-12-05/mb3_probe/` |
| `fixtures` | `closing-wait`（q3/p2/w9、served 30 = 31.8%、month 5/day 8）与 `closing-queue`（q11/p2/w3、served 34 = 32%、month 7/day 21），都带 `cash: 30000`、都**不带 `marketId`**；`--only` 只重存这两格（工具自动备份 → `baseline.prev.…`，备份已删） |
| `framediff` | 全量 **24 张 = 8 状态 × 3 视口，允许外 0 px 全通过**（改前 18 张 = 6 状态） |
| `checks` | `mb3_probe` **19 / 19 true**（任务书写 12–16，多的三条是「每个变体都写了 lostWait」「原文逐字」「禁令表已搬」）；`tsc` **0**；`vitest` **130 文件 1338 用例全过**（基线 1337，+1 本批新例）；`crew-literal.test.ts` **15 passed** |
| `red_proof` | ① `closing-wait` 的 `lostWait: w → 0` ⇒ **16/19**，`wait_is_dominant_in_fixture` 打印「主因是 wait 的变体：**无**」、`wait_closing_renders` 的 `.daynote` 变成「3 位是门口站满了没进来」；② `crew.ts` 那支改回手写字面量 ⇒ **16/19**（`crew_reads_module` / `literal_single_home` / `discriminative_crew` 三条红，`literal_single_home` 打印 `['data/bottleneck-words.ts', 'data/crew.ts']`），单测同时 1 failed：`crew.ts 里还留着那句话的字面量`。两处都已还原，`TMP-MB3-RED` 残留 **0** |
| `untouched` | `game/src/ui/dayNote.ts`、`dayNote.test.ts`、`game/src/sim/**` 一个字都没动（`git status` 里没有它们）；没跑 `build` / `probe:standin` / `eye_gate` / `ai_gate` / `playthrough_gate` / `deploy` |
| `gaps` | **P735** 帧差只截 `.pane[data-pane='shop']`，打烊单没有像素基准（这次靠读 DOM 文本证明）· **P736** 老 `closing` 注释写「主因 price」，实测打出来是 queue（`q=6 > w=2`）· **P737** `demandBlockedWords("night")` 还没人接（`dayNote.ts` 是主窗的）· **P738** 基准 18 → 24 张，主窗合并后要重存一次 · **P739** `state_blocks()` 按「下一个 `name="` 」切块，以后 State 里出现别的 `name="` 会切错 · **P740** 「判据读实参而不是同名常量」只写在注释里，没固化 |
| `note` | 两条本批踩出来的教训：① 探针第一版读的是 `const q = 3, p = 2, w = 9;` 那行，把夹具改成 `lostWait: 0` 它照样报「主因是 wait」（假绿）—— 判据必须读 `dayReport` 的**实参行**；② `rb[dominant[0]] = X if dominant else ""` 会先求下标 ⇒ `IndexError`，空列表要先判再取 |

`sha`：**`70bef90`**（`feat(gate): batch MB3' - framediff sees the wait-in-line branch, stove sentence has one home (P734, P733)`，未 push；本行是随后那次 `docs(mb3)` 提交补的，不改前面的号）。
