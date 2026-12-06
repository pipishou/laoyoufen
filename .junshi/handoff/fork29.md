# 任务书 · 批 MB8′（次窗）

> 你是次窗。主窗（我）在做 M07 + P770 + P771（都在底栏/顶栏）。你做**触摸与无障碍**这三件：
> **P766 全站热区普查**、**P713 320 宽设置一键展开**、**P711 + P712 读屏档位的单一来源**。
> 读这份之前先读：`AGENTS.md`、`docs/ACCEPTANCE.md` §五、`.junshi/ledger.md` 最后两行（行 201、202）。
> 仓库：`D:\项目\REA\REA\重构\老友粉店`。你的工作树：`.agents\worktrees\fork29`（分支 `batch/gap-a11y`，起点 `0b6ea59`）。

---

## 一、开工三读

1. `AGENTS.md`（规矩：五门、数值纪律、八件交付物、坑表）
2. `docs/ACCEPTANCE.md` —— 只看 `## 五、还剩什么` 里这几条：P766 / P713 / P711 / P712 / P767 / P769 / P775
3. `.junshi/ledger.md` 的 `### 行 201` 与 `### 行 202`（上一批两窗做了什么、留了什么坑）

然后跑一次 `cd .agents\worktrees\fork29\game; npx tsc --noEmit` 确认你的工作树是绿的（应 0）。

---

## 二、三条缺口原文（逐字摘自 ACCEPTANCE，判据就在原文里）

- **P766**（行 1151，次窗记）全站热区普查只做了打烊单两枚按钮。**判据**：把「屏幕像素 ≥44」做成一条对全站可点元素通用的判据并在三档跑一遍。
- **P713**（行 293）320 宽设置要滚 1.26 屏。**判据**：320×640 上不滚动就能看到全部七个开关 + 关闭按钮。
- **P711**（行 291）读屏不念档位。**判据**：七个开关被聚焦时，读屏能念出「现在是第几档 / 共几档」。
- **P712**（行 292）播报与 hint 两处来源。**判据**：同一语义只有一个出处（结构测试守）。

留给你有余力时看的（**不要现在做**）：P767（帧差基准，主窗负责）· P769（`.evtbtn` 运行时判据）· P775（Shadow DOM 下的 `--tap-min`）。

---

## 三、文件所有权（严格）

| 你可以改 | 你绝对不要碰 |
| --- | --- |
| `game/src/ui/prefs.ts` / `prefs.test.ts` | `game/src/ui/hud.ts`（主窗在改顶栏量测与紧档） |
| `game/src/ui/setup.css`（P713 若要动） | `game/src/ui/hud.responsive.css`（主窗在改底栏） |
| `game/src/ui/hud.css` 里 **只许** `.prefmodal*` / `.prefbox*` / `.prefrow*` / `.prefnote*` / `.pref-help*` 这几段 | `game/src/ui/hud.css` 的其余任何段落 |
| `game/tools/gap-a11y.test.ts`（新建） | `game/src/sim/**` 与 `game/src/data/**`（数值） |
| `tools/gate/mb8b_probe.py`（新建）+ 证据 `game/data/evidence/mb8b-2026-12-06/` | `tools/gate/mb8_probe.py`（主窗在写） |
| `docs/手势与读屏MB8′-2026-12-06.md`（新建） | `docs/ACCEPTANCE.md`、`.junshi/ledger.md`、`deploy/**`、`game/public/sw.js` |

---

## 四、硬约束（八条，逐条都要能自证）

1. **四种子必须逐位不变**（你不跑它，但你的改动不许碰经济）：只改 UI 与文案。
2. 字号地板：真实像素 ≥ 14（`--pd-fs-xs` 就是它），不许为了塞下而缩字号。
3. **热区真实像素 ≥ 44**（这一批的总主题）—— 注意 `--stage-inv` 是 `1/scale`，写 `max(44px, calc(44px * var(--stage-inv, 1)))` 才等于 44 **屏幕**像素（参考 `game/src/ui/hud.css` 的 `.daybtn`，批 MB7′ 加的那行）。
4. 焦点环：两色（`outline: 3px solid var(--ink)` + `box-shadow: 0 0 0 2px var(--paper)`），**不许改回单色 mustard**（批 LA′ 解 P687，单色只有 2.89:1）。
5. 不许新增依赖、不许用 `position: fixed`、不许用 `:has()`（老安卓 WebView 90 不认）。
6. 禁跑 `npm run -s build` / `probe:standin` / `eye_gate` / `ai_gate` / `playthrough_gate` / `deploy` / `framediff --save-baseline`（这些是主窗合并后统一跑的）。
7. preview 只用 **4247**（主窗占 4246）。`vite preview` 只听 IPv6 ⇒ URL 必须写 `http://localhost:4247/`，写 `127.0.0.1` 会 `ERR_CONNECTION_REFUSED`。
8. PowerShell 里的 python 一律落 `game/.tmp_*.py` 再 `python -X utf8` 跑（`-c` 里的中文/引号/反引号会被吞）。**每 30 分钟落一次盘**，别攒到最后。**不要 push**，commit 到你的分支就行。

---

## 五、做法建议（不是命令，是判据导向）

### P766 全站热区普查

写 `tools/gate/mb8b_probe.py` 的一条：在 375×667 / 320×640 / 393×852 三档，扫**所有可见可点元素**
（`button`、`[role="button"]`、`[data-tab]`、`[data-speed]`、`[data-day-next]`、`input[type=range]`、`[data-prefs-close]`、
页签内的 `.chip`、`[data-open]` 之类），量 `getBoundingClientRect()` 的**屏幕**高宽（乘以 scale 前的真实值就是 rect 值本身，
因为 rect 已经是渲染后的 CSS px），列一张表：低于 44 的逐条列出，然后**只修你能安全修的**（你的白名单里能改的那些），
其余写进文档「留给谁」。判据用「白名单内元素 0 条 < 44；全站清单落盘，条数不许为 0（证明你真扫了）」。

### P713 320 宽设置一键展开

320×640 上设置弹窗七个开关 + 关闭按钮现在要滚 1.26 屏。方向二选一（自己量完选）：
A. 把 `.prefbody` 的每行压到两条信息以内（标题 + 值 + 说明各占一行 → 说明折进 `aria-describedby`，视觉上只留 hint 末句）；
B. 把「解释句」收成一行可点展开（`details/summary` 式的自实现，`aria-expanded` 要跟着写）。
判据：320×640 上 `.prefbox` 的 `scrollHeight <= clientHeight`，且七个开关与关闭按钮**全部 `elementFromPoint` 命中自己**。
**注意**：`.prefbox` 的 `max-height: calc(100% - 12px)` 是批 KB′ 为了别的 bug 加的，别删。

### P711 + P712 读屏档位与单一来源

现在七行只有 `aria-describedby`（批 LB′ 解 P690），被聚焦时读屏念的是 hint，**不念「第几档/共几档」**。
做法：`prefs.ts` 里给每行算一个 `aria-valuetext`（或 `aria-label` 拼接）——「音效，开，第 2 档，共 2 档」这种；
文案从**同一个函数**出（这就是 P712 的单一来源），结构测试守「同一句只在一处拼」。

---

## 六、必跑命令（只跑这些）

```powershell
cd .agents\worktrees\fork29\game
npx tsc --noEmit
npx vitest run src/ui/prefs.test.ts tools/gap-a11y.test.ts
npx vite --port 4247 --strictPort          # 另开一个 job
cd ..; python -X utf8 tools/gate/mb8b_probe.py --url http://localhost:4247/
```

`mb8b_probe.py` 判据表（12–18 条，自己排布）：

| 组 | 条数 | 内容 |
| --- | --- | --- |
| A 源码 | 4 | 热区写法 `max(44px, calc(44px * var(--stage-inv` 在；档位文案只有一个出处；`aria-valuetext` 或等价属性在；不许 `:has(` / `fixed` |
| B 行为 | 2 | `npx vitest run` 你新建的结构测试 + `prefs.test.ts` 全绿（读 stdout 的 `Tests  N passed`） |
| C 运行时 | 5 | 三档热区普查表（白名单 0 违规）；320 设置不滚；七个开关与关闭按钮全命中；聚焦第 1 与第 7 个开关时读屏文本含「共 N 档」；控制台 0 非白名单错误 |
| D 判别力 | 3 | 把某条 `max(44px, …)` 注掉 ⇒ 该元素 <44 必红；把档位文案注掉 ⇒ 读屏文本不含「共」必红；把 `.prefbox` 高度注成 `auto` ⇒ 320 不滚那条必红 |
| E | 1 | `sw_cleared`（preview 上别被 Service Worker 缓住旧页面） |

**判别力的纪律（上一批记账的 P757）**：注入的必须是**当年那个真值**，注完必须**有可见差**；没有差就说明「注入的不是那个病」，
要报错而不是放过。

---

## 七、七条坑（这一批特别容易踩）

1. `elementFromPoint` 在目标**滚出视口**时返回 `null`，不是「没点中」——先 `scrollIntoView({block:"center"})` 再量。
2. `vite preview` 只听 IPv6；`npx vite` dev server 也是。
3. `game/src/ui/hud.css` 是 CRLF；`edit` 工具写回 LF 会让你之后的 `\r\n` 锚点全 miss —— 你若不按行改整份文件，用 `write` 整份重写。
4. 注释里出现 `/* … /* … */` 嵌套会让**后面整条规则被吃掉**，症状是「改完没效果」。改完数一遍 `open/close` 是否配平。
5. `.prefbox` 里 `.prefrow` 的 DOM 由 `prefs.ts` 拼字符串生成，改结构要同步 `prefs.test.ts` 的逐字断言。
6. `--stage-inv` 只在 `html` 上由 `viewport.ts` 写；探针里若手动改 `data-stage` 要等一帧再量。
7. 你改的 `.prefmodal` 段落会被 `eye_gate` 的五张截图照到（`settings_probe` 也照）—— 改完自己跑一次 `npx vitest src/ui/prefs.test.ts` 与你的探针就够，五门由主窗合并后统一跑。

---

## 八、交付（九格，缺一格算没做完）

1. 代码（尽量小，只改白名单里那几处）
2. 单元/结构测试（`game/tools/gap-a11y.test.ts`，用例数只增不减）
3. `tools/gate/mb8b_probe.py`（全 true）+ 证据落 `game/data/evidence/mb8b-2026-12-06/mb8b_probe/`
4. 文档 `docs/手势与读屏MB8′-2026-12-06.md`（开罗怎么做的 / 本作怎么做的 / 判据表 / 读数 / 新缺口 / 复现命令）
5. `tsc 0` 与 `vitest` 的读数（写进文档）
6. commit 到 `batch/gap-a11y`（`feat(ui): batch MB8′ (次窗) - …`），**不要 push**
7. 在文档末尾写「最容易被下一次合并冲回去的两处」
8. 新缺口从 **P777** 起（主窗占到 P776）
9. 回一条消息给主窗：改了什么、读数、新缺口、哪条没做完

---

## 九、为什么值得一批

这三件是「上线前可以带着、但一到真机就骂人」的一类：热区不足会让玩家觉得「点了没反应」，读屏不念档位会让用读屏的人
根本不知道自己在第几档。它们都在同一块界面（设置弹窗 + 全局热区），改一处就要连带量三档，凑一批做最省。
