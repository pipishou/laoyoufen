# 任务书 · 副窗3（W3）· 批 MB28′ · P1008

> 你的工作树是 `D:\项目\REA\REA\重构\老友粉店\.agents\worktrees\fork53`，分支 `batch/mb28-shortfit`（起点 `ae80553`，旧树已回收勿引用）。
> 你只在这棵树里写。主检出与 fork51 / fork52 的树**不许碰**。

## 〇、开工先做（回报三行）

```powershell
cd D:\项目\REA\REA\重构\老友粉店\.agents\worktrees\fork53
pwd; git branch --show-current; git status -sb; git log --oneline -1
```

分支必须是 `batch/mb28-shortfit`；不对就停下来回报。

## 一、先读三份

1. `AGENTS.md`（§二 五门、§六 本机坑、§八 多窗口）
2. `docs/ACCEPTANCE.md` 里 **P1008** 这一行（`:621`）
3. `.junshi/ledger.md` 最后三行（批 MB27′ 就是你做的，P995/P992/P993 的口径还在你手上）

## 二、这条缺口原文（逐字）

> **P1008** 568×320 正文只有 41 px，44 px 按钮只能露半截｜判据：该档 `btnFitsBody` 为真、四档按钮全在首屏｜备注「要动 `.dayhd` / `.daygrid`，会改掉 MB25′ 定的底脚换行」

## 三、现场事实（我已核过）

- 判据出处：`tools/gate/mb27c_probe.py`（**你写的**）。
  - `:209 btnFitsBody: !!(br && btnR && br.h >= btnR.h + 8)`（正文高 ≥ 按钮高 + 8）
  - `:296-301 b_button_first_screen`：只对「正文放得下按钮」的档判绿，放不下的档只记读数
  - `VIEWPORTS` 那四档（含 **568×320**）
- `game/src/ui/hud.css` 里要动的：
  - `:1862 .daybox`（`display:block`，无 `max-height`）
  - `:1883 .dayhd`（头）、`:1904 .daygrid`、`:1918 .daybody`（`overflow:auto`）
  - `:1937 .daybody .daymore:not([hidden])`（**你上一批加的** `position:sticky; bottom:0; z-index:2`）
  - `:2034 .dayfoot`、`:2052 .dayfoot .dhint`、`:2130` 窄屏档、`:2140 .dayfoot .dslots`、`:2145 .dayfoot .dcashlab`
  - `:3272 #hud .daybody`、`:3281 #hud .daybody button`
- 实测（上一批你自己的读数）：568×320 正文 **41 px**、按钮 **44 px** ⇒ `btnFitsBody = False`；375×667 / 393×852 / 360×640 三档已绿。

## 四、怎么做（目标是「矮屏也不牺牲可读性」）

1. **先量再改**：四档各量一次现状（正文高 / 按钮高 / `btnFitsBody` / 头脚各占多少），把「头 88 px、脚 62 px、正文 41 px」这种拆账写进文档——不拆账就不知道省哪 11 px。
2. **改法候选（按这个顺序试，试一个量一个）**：
   - **A 头压缩**：`@media (max-height: 400px)` 下 `.dayhd` 标题与日期并成一行、`font-size` 只降到能读的下限（正文 ≥13.5 屏幕 px 是 P950 定的地板，别破）、上下 padding 各收 2–4 px；
   - **B 脚压缩**：同一档把 `.dayfoot` 的下内边距与 `.dhint` 行距收一点；`.dslots`/`.dcashlab` 在矮屏**本来就被你收过**（`:2140/:2145`），确认它没反弹；
   - **C 正文保底**：`.daybody { min-height: 60px }`（只在矮屏档），配合 A/B 让总高不超视口；
   - **不许**用「按钮缩到 40 px」过关（44 是触屏下限，破了 P910/P950 的口径）。
3. **判据（三条都要绿）**：
   - `568×320`：`btnFitsBody = True`（正文 ≥ 按钮 + 8）；
   - `b_button_first_screen`：**四档全绿**（现在只对放得下的档判，改完要四档都进 `fits`）；
   - 四档 `btnHit.self` 全真、`btnInBody` 全真、`hintOver` 为空。
4. **不许回退别人的口径**：
   - 320×640 / 360×640 / 375×667 / 393×852 四档上一批已绿，改完必须仍绿且读数不退（正文高不许变小）；
   - `568×320` 的「底脚换行」是你上一批定的——这次可以改，**但要在文档里写清改成什么、为什么**。
5. **测试**：`game/tools/mb28c.test.ts`（你认领的新文件）钉住：矮屏档存在 `@media (max-height: 400px)` 段、`.dayhd` 在该段里有 row 化或 padding 收缩、`.daybody` 矮屏段有 `min-height`、按钮 `min-height: 44px` 不许被改小。
6. **探针**：新建 `tools/gate/mb28c_probe.py`（≥10 项全 true），继承 `mb27c_probe` 的做法（**直接 import 它的测量函数，或复制它的 `READ_MORE2`**，别另写一套）：
   - `a_short_btn_fits`：568×320 `btnFitsBody=True`（贴读数：正文 x px ≥ 按钮 y px + 8）；
   - `b_first_screen_all`：四档 `b_button_first_screen` 全绿；
   - `c_no_regress`：另外三档正文高 ≥ 上一批读数（把上一批读数写死在探针里作为下限）；
   - `d_btn_hit`：四档按钮命中自身；
   - `e_min44`：按钮高 ≥44（**不许靠缩小按钮过关**）；
   - `f_hint_over`：四档末条提示不压正文；
   - `g_tests`：`npx vitest run tools/mb28c.test.ts tools/mb27c.test.ts` rc=0；
   - `h_discriminative`：把矮屏那段 `@media (max-height: 400px)` 临时注成 `display:none`（或删掉 `.dayhd` 的收缩）⇒ `a_short_btn_fits` **必须红**，跑完还原；
   - `i_scope`：只动认领文件；
   - `j_econ`：`queueMax 12 / patienceScale 1.5 / MARKET_CHANCE 0.34 / MARKET_CAP 0.35` 未动。
7. **截图**：四档各一张（`game/data/evidence/mb28-2026-12-12/`），568×320 那张要能看出按钮完整。

## 五、文件所有权（只许写这些）

- `game/src/ui/hud.css`、`game/src/ui/hud.responsive.css`
- `game/tools/mb28c.test.ts`（新建）、`game/tools/mb27c.test.ts`（**只许在口径变化时同步，不许削弱**）
- `tools/gate/mb28c_probe.py`（新建）、`tools/gate/mb27c_probe.py`（同上）
- `tools/gate/OWNERS.md`（若本批新文件要登记，只加自己那几行）
- `game/data/evidence/mb28-2026-12-12/`
- `docs/矮屏正文放得下按钮MB28′-2026-12-12.md`（可选过程文档）

**不许**：`game/src/ui/hud.ts`（**P1007 已拍板归 W0**）、`game/src/ui/dayNote.ts`、`game/src/sim/**`、`game/src/ui/panels/**`、`docs/ACCEPTANCE.md`、`.junshi/ledger.md`、`deploy/`。

## 六、硬约束

- 端口 **4251**。4346 是主窗的，只读不杀。
- 不许 `npm run -s build` / `eye_gate` / `ai_gate` / `playthrough_gate` / `framediff_probe`（**主窗会跑**；你这批会改画面，帧差基准由主窗重存）/ 替身 / `deploy`。
- 不许 `git commit` / `push` / `checkout -b` / `worktree`。
- 只跑自己的测试文件。
- 数值纪律：只改 CSS/排版，四种子应当**逐位不变**；若变了说明你碰了别的。

## 七、必跑命令

```powershell
cd D:\项目\REA\REA\重构\老友粉店\.agents\worktrees\fork53\game
npx tsc --noEmit
npx vitest run tools/mb28c.test.ts tools/mb27c.test.ts
cd ..
npx vite preview --port 4251 --strictPort   # 另开一个窗口/后台起，别占着主命令
python -X utf8 tools/gate/mb28c_probe.py --url http://localhost:4251/
```

## 八、坑

| 坑 | 应对 |
| --- | --- |
| preview 只听 IPv6 | URL 写 `http://localhost:4251/`，别写 127.0.0.1 |
| 引导卡盖住按钮 | 量之前先 `[data-guide-skip]`/`[data-guide-hide]` 关掉（P948 之后它是「让位」的，但矮屏仍可能压） |
| 面板/卡片按状态缓存 | 改视口后要 `wait_for_timeout(260)` 再量，塞队列后再等 160 ms |
| 探针自己重写证据图 | 判别力段 try/finally 还原 CSS，跑完 `git status` 干净 |
| 帧差 | 你这批会红，**别自己重存**（主窗统一） |
| PowerShell + python 内联 | 落 `game/.tmp_*.py` 再跑 |

## 九、交付九格

1. 一句话：568×320 现在正文多高、按钮放得下没有
2. 改了什么（文件 + 行号 + 字节）
3. 拆账：改前 头/正文/脚 各多少，改后各多少（四档表）
4. 真界面读数：四档 `正文高 / 按钮高 / btnFitsBody / btnHit / btnInBody / hintOver` 全表
5. 探针：多少项 / 全 true / 判别力怎么红的
6. 单测：几例全过
7. 必跑命令输出（tsc / vitest / 探针）
8. 有没有改你自己上一批定的口径（底脚换行 / sticky 脚注）——改了就写清改成什么
9. 新缺口（号段 **P1017–P1019**）+ 还剩什么 + 给主窗的合并提示（会与谁冲突）

回执**直接回给 `cs_dM0g00RHUY`**（主任务窗）。
