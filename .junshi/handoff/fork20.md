# fork20 · 批 JB′（-2 窗）任务书 · 抱怨要有三张嘴（P659 + P660 的一半）

> 你在 `.agents\worktrees\fork20`，分支 `batch/talk-complain`，起点 `b1262fa`。
> 主窗同时在主检出里改**发布链路**（`game/public/sw.js` / `game/src/main.ts` / `game/src/ui/**`），
> **那些文件你一律不许碰**，碰了就会在合并时打起来。

---

## 一、开工三读（不做这三步就动手 = 违规）

1. `AGENTS.md`（本仓规矩：五门、数值纪律、这台机器的坑）
2. `docs/ACCEPTANCE.md` 的 **§一**（当期是哪一份）与 **§五**（还剩什么）：你要做的两条在 **56–63 条之间**（P659 / P660）
3. `.junshi/ledger.md` **最后一个 `### 行`**（行 189：上一批做了什么）

技能：`laoyoufen-batch`（批次协议）必须加载；这一批只改文案数据，`game-ui-ux` 不必加载。

---

## 二、这一批做哪两条（都来自批 GD′ 的取证，不是猜的）

- **P659 · 抱怨只有一张嘴**：`game/src/data/talk.ts` 的 `complain` 池现在 14 句里，新加的 4 句仍然只抱怨「汤腥 / 出餐慢」两类。判据原文：「`complain` 至少覆盖三类不同抱怨（味 / 等 / 价）」。
- **P660 · 台词与客人原型只绑一层**（**只做一半**）：`talkFor` 按 `archetypeId` 取池，同一原型所有客人共用一套；开罗 `talk.txt` 同场面按角色分多套。
  **这一批只做「至少两个原型各有专属句」**（不重排数据结构 —— 重排要动 `talkFor` 的键，会动四种子与存档语义）。
  做法：在 `complain` 池里给 `worker`（工地大哥）与 `student`（学生仔）各写 2 句**带身份口吻**的抱怨，并在数据里用注释标明「这三句是给谁的口吻」——**不要**改挑选逻辑。

**这一批不改任何数值、不改挑选逻辑、不动 `sim/**` 以外的任何 `.ts`。**

---

## 三、文件白名单（只许动这些）

| 文件 | 允许的动作 |
| --- | --- |
| `game/src/data/talk.ts` | 加句子（`complain` 三类各补到 ≥3 句；`worker` / `student` 各 2 句专属）；文件头注释补「三口径与专属句」的来源 |
| `game/src/sim/talk.test.ts` | 总数与每场下限跟着改（现在是 84 / 每场 14，会变） |
| `game/src/sim/talk-gift.test.ts` | 只许跟着改「池子条数」这类常量；**不许放宽「全可达」断言** |
| 新建 `tools/gate/jb_probe.py` | 你的探针（12 条，见第五节） |
| 新建 `docs/抱怨三口径JB′-2026-12-03.md` | 你的文档（含开罗取证引用） |

**禁碰**：`game/src/sim/**` 里除 `talk.ts` 测试以外的文件、`game/src/ui/**`、`game/src/main.ts`、`game/public/sw.js`、`game/src/data/` 里除 `talk.ts` 以外的任何表、`docs/ACCEPTANCE.md`、`.junshi/ledger.md`、`deploy/**`、`tools/gate/` 里已有的任何探针。

---

## 四、硬约束（违反任一条这一批算没交）

1. **不许跑** `npm run -s probe:standin`（四种子很贵，主窗统一跑；你把改动落盘就行）
2. **不许跑** `framediff_probe`、`build`、`eye_gate`、`ai_gate`、`playthrough_gate`、`deploy`
3. `cd fork20\game` 之后再跑 `npx tsc --noEmit`（在 worktree 根跑会假绿）
4. 每句台词 **≥12 个汉字**、**粤语口吻**、与池内既有句**不重复**（探针会查）
5. **不许出现别的作品名**（`copy_gate` 会扫到 `dist`，你只要不写就行）
6. **每 30 分钟必须落盘一次**（改文件或 commit 都算），别攒到最后
7. 新缺口号从 **P678** 起（P669–P677 已被主窗占掉）
8. 跑测试用 `npx vitest run src/sim/talk.test.ts src/sim/talk-gift.test.ts`（**别并行跑全量**，主窗在用 CPU）

---

## 五、`tools/gate/jb_probe.py` 判据（12 条，全 true 才算完）

写法照抄 `tools/gate/ia_probe.py` 的骨架（只读源码的那种探针，不开浏览器最快）：

| # | 判据 | 判定 |
| --- | --- | --- |
| 1 | `complain_has_three_kinds` | `complain` 池里三类关键词各自 ≥3 句（味：腥/咸/淡/汤；等：等/慢/迟；价：贵/加价/几多钱 —— 关键词表写在探针里，别藏） |
| 2 | `every_line_min_length` | `complain` 每句 ≥12 汉字 |
| 3 | `no_duplicate_lines` | 六个场面合并后无重复句 |
| 4 | `pool_grew` | 总句数 ≥ 90（现在 84） |
| 5 | `archetype_flavored` | `complain` 池里有 ≥2 句注释标明属于 `worker` / `student`，且探针能按注释定位到具体句 |
| 6 | `no_logic_touched` | `game/src/sim/talk.ts` 的 `talkKindOf` / `talkFor` 函数体与本批基线**逐字符相同**（探针里嵌入基线片段比对） |
| 7 | `tests_green` | 跑 `src/sim/talk.test.ts` 通过，且用例数 ≥ 原数 |
| 8 | `gift_still_reachable` | 跑 `src/sim/talk-gift.test.ts` 通过（全可达断言还在） |
| 9 | `kairo_note_present` | `data/talk.ts` 文件头仍写着开罗出处（`talk.txt` 244 行那条注记没被删） |
| 10 | `econ_untouched` | 用经济常量指纹（`balance.ts` 的 `queueMax: 12` / `patienceScale: 1.5`、`market.ts` 的 `MARKET_CHANCE = 0.34` / `MARKET_CAP = 0.35`）证明没动数值 |
| 11 | `discriminative_kind` | 把某一类关键词全删掉（脚本内临时改内存字符串）⇒ 判据 1 必红 |
| 12 | `discriminative_dup` | 复制一句塞进池子 ⇒ 判据 3 必红 |

产物落 `game/data/evidence/jb-2026-12-03/jb_probe/probe.json`。

---

## 六、必跑命令（依次）

```powershell
cd .agents\worktrees\fork20\game
npx tsc --noEmit
npx vitest run src/sim/talk.test.ts src/sim/talk-gift.test.ts
python -X utf8 ..\..\..\..\tools\gate\jb_probe.py      # 路径以实际相对关系为准，报错就换绝对路径
```

`jb_probe.py` 里定位仓库根要**用 `__file__` 推三层**（`tools/gate/x.py` → 仓根），**不要靠当前工作目录**（上一批就栽在这）。

---

## 七、DELIVER（九格，最后一轮回复必须逐格给）

```
branch: batch/talk-complain · commit: <sha>
files: <逐条列>
checks: tsc=<0> · vitest=<文件数 用例数> · jb_probe=<n/12>
pool_before: 84（complain 14；三类分布：味 x / 等 y / 价 z）
pool_after:  <新总数>（complain <n>；三类分布：味 x / 等 y / 价 z）
new_lines:   <列出你加的每一句，标注属于哪一类 / 哪个原型>
seeds: 没跑（按任务书禁令），主窗统一验
gaps: P678–P68x
red_proof: <判据 11 / 12 各自红时的读数>
```

---

## 八、为什么值得做（别只当填空题）

批 GD′ 量出来的事实：开罗 `talk.txt` **244 行**、按场面与角色分多套；我们一局只见到 **28 句**（池子 60 句时）、`complain` 新加 4 句仍只有两种抱怨口径。玩家重复听到同一句抱怨，比听到「没听过」更伤 —— 这是「内容 gap」里唯一不用改经济就能补的一块。做完这一批，`complain` 会从「一张嘴」变成「三张嘴」，且 `worker` / `student` 各有一句只有他们会说的话。

---

## 九、合并口径（主窗先合）

主窗先合，然后把你整体 rebase 到主窗之后（由主窗做）。冲突处置：`docs/ACCEPTANCE.md`、`.junshi/ledger.md` 主窗独占；`talk.ts` 若与主窗的文件重叠（不该有），以主窗为准重打一次。缺口号若撞车，主窗先占，你的整体后移。

---

## 十、DELIVER（批 JB′ · -2 窗 · 2026-12-03）

```
branch: batch/talk-complain · commit: 337ff18（代码+测试+探针+证据）/ f76fe14（文档）
files:
  game/src/data/talk.ts        加 9 句（等 ×2 / 价 ×3 / worker ×2 / student ×2）+ 文件头补「三口径与专属句」说明
  game/src/sim/talk.test.ts    84→≥90、每场 14→≥14（等号改下限）+ 新增「三口径各 ≥3」1 例（共 9 例）
  tools/gate/jb_probe.py       新建，12 条（源码 10 + 判别力 2）
  game/data/evidence/jb-2026-12-03/jb_probe/probe.json
  docs/抱怨三口径JB′-2026-12-03.md（新建，含开罗 talk.txt 取证与 P678–P683）
checks: tsc=0 · vitest=13 例（talk 9 + talk-gift 4）· jb_probe=12/12
pool_before: 84（complain 14；三类分布：味 3 / 等 2 / 价 0 —— 按关键词计；按语义味 11 / 等 2 / 价 0）
pool_after:  93（complain 23；三类分布：味 4 / 等 6 / 价 4）
new_lines:
  等 · 我等咗成半个钟，你连水都唔递一杯，慢都要有个谱。
  等 · 你出碗太慢，我坐喺度等到电话都响咗两次。
  价 · 你上个礼拜仲卖八蚊，今日就九蚊，加价都要讲句声啊。
  价 · 我食咗咁多年，你一碗粉贵过隔篱间面店，你叫我点同人讲。
  价 · 十几蚊一碗粉我唔系俾唔起，但你落料要跟得上，唔好净系识加价。
  worker · 我喺工地搬咗成日砖，收工就想食碗热嘅，你碗粉冻咗，我食完仲要赶返去。
  worker · 我地成班工友一齐收工，你出得咁慢，成排人坐喺度等你一碗一碗煮。
  student · 我放学得半个钟食饭，你碗粉贵咗两蚊，我零用钱唔够，下次唯有食少一碗。
  student · 我啱啱补习完赶过来，你汤淡咗少少，不过我赶住返去交作业，都系照食。
seeds: 没跑（按任务书禁令），主窗统一验；本批只改台词数据，理论上经济一格不动
gaps: P678 关键词表两处硬编码 · P679 专属口吻不进取句（1/23 概率）· P680 关键词宽匹配 · P681 池子不均（complain 23 vs 其余 14）· P682 下限散两处 · P683 探针跑两次 vitest
red_proof:
  11 discriminative_kind：删掉「价」那一类（内存）⇒ 味 4 / 等 6 / 价 0 ⇒ 判据 1 变红
  12 discriminative_dup：复制一句（内存）⇒「重复：我唔系想讲你，不过今日个汤真系寡」⇒ 判据 3 变红
  额外（磁盘文本级，临时脚本）：抠掉 4 行价句 ⇒ (False, '味 4 句 · 等 6 句 · 价 0 句')；复制真句 ⇒ (False, '重复：…')
```

### 合并提示（给主窗）

- 本批只碰 `game/src/data/talk.ts`、`game/src/sim/talk.test.ts`、`tools/gate/jb_probe.py`、`game/data/evidence/jb-2026-12-03/**`、`docs/抱怨三口径JB′-2026-12-03.md` —— 与 JA′ 的 `public/sw.js` / `main.ts` / `ui/**` **零重叠**。
- `talk.test.ts` 的 `toBe(84)` / `toBe(14)` 改成了下限：合并后任何邻批加句都不会再把它撞红。
- 需要主窗跑：四种子（应逐位不变，本批不碰经济）、全量 vitest、`copy_gate`（我只加了中文句子，没写别的作品名）。

### 过程事故（如实记）

- 我为了改本文件里的一个 commit sha，用了 `Get-Content -Raw` + `Set-Content -Encoding utf8` 的 PowerShell 5.1 流水，
  **把这整份任务书双重编码写坏了**（原 UTF-8 字节被按 cp936 解码再写成 UTF-8），且本文件未跟踪、无备份。
  已按写坏前读过的原文**逐字重写**本文件（1–9 节为原文），并把这次事故记成 **P684**（这台机器上改写中文文件必须用 `edit`/`write`，不许走 PowerShell 5.1 的文本流水）。
