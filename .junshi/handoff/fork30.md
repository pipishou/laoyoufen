# fork30 任务书 · 批 MB9′ 次窗（P777 配方面板热区）

> 你是次窗。主窗在同一条路上做 **P782（热区地板脱离指针类型）+ P780（aria-label 搬回模板）**。
> 本批的主题是「**地板**」：看得见的大小 与 点得中的大小 都要够 44 屏幕像素。
> 开工三读（不许跳）：`AGENTS.md` → `docs/ACCEPTANCE.md` 第五节 → `.junshi/ledger.md` 末三行 `行 203`。
> 技能：先 `skill` 加载 `laoyoufen-batch` 与 `game-ui-ux`（本批改面板，后者必装）。

## 一、你只做一件事：P777

**原文（`docs/ACCEPTANCE.md:1074`）**：
> **P777**（次窗记）配方面板热区：普查 51 条里 **45 条不达标**（页签 40.2×24.4、`.mclose` 14.4×14.4、`.dhead` 142.4×21.1、`.dbtn` 69.6×23.3）。**判据**：`modal` 段 0 条不达标。

实测明细（我从 `game/data/evidence/mb8b-2026-12-06/mb8b_probe/tap-survey.json` 筛出来的，**屏幕像素**）：

| 控件 | 393×852 | 375×667 | 320×640 | 出现次数 |
| --- | --- | --- | --- | --- |
| `.mtabs button`（七枚页签：配方/员工/店铺/手艺/比赛/图鉴/账本） | 40.2×24.4 | 42.3×25.4 | 40.2×24.4 | 7 |
| `.mclose`（面板右上 ×） | 14.4×14.4 | 16.9×16.9 | 14.4×14.4 | 1 |
| `.dhead`（菜名行，点一下展开） | 142.4×21.1 | 166.9×20.8 | 142.4×21.1 | 1 |
| `.dbtn`（在架 / 转手） | 69.6×23.3 | 81.5×24.1 | 69.6×23.3 | 2 |
| `.mact`（火 / 料 / 碗 / 价 四枚小方块） | 10×10 | 11.7×11.7 | 10×10 | 4 |

合计 15 条 × 三档 = **45 条**，与普查一致。

## 二、判据（做完怎么算过）

1. **`modal` 段 0 条不达标**，且「不达标」的定义按**命中测试**：把控件中心与四边中点、四角各一点（9 点）拿去 `document.elementFromPoint`，每一点都必须命中**该控件自己或它的后代**；至少要有 **44×44 屏幕像素**的连续命中区（用二分/步进实测，不要只看 `getBoundingClientRect()`）。
2. **两个数字都要报**：`rect`（看得见的大小）与 `hit`（点得中的大小）。允许二者不等（用 `::after` 撑命中区合法），**但不许用 `transform: scale()` 假装变大**，也不许 `position: fixed`。
3. 三档（393×852 / 375×667 / 320×640）都过；**320 档**最容易破（面板最窄）。
4. 面板本体不许出现新的溢出：`.pane` 内容仍可滚、页签条仍可横滑（`scrollWidth > clientWidth` 允许，但不能有控件被裁掉一截点不到）、字号不许降到 9.5 屏幕像素以下。
5. `.mact` 四枚小方块在 320 档若**物理上放不进 44×44**（一行四枚 + 标签），你有两条路：
   - a) 把那一行改成两行 / 加行高，让每枚真有 44；
   - b) 撑命中区（`::after` 绝对定位 `width/height: var(--tap-floor)` 居中）——**但必须实测 9 点命中自己**，且相邻两枚的命中区不许互相抢（`elementFromPoint` 落在边界时是谁的更近就是谁的）。
   选 b 就在文档里写清为什么 a 不可行（给出那行可用宽度与四枚需求的账）。

## 三、地板变量（重要）

主窗正在 `hud.responsive.css` 的 `:root` 加一个统一地板：

```css
--tap-floor: max(44px, calc(44px / var(--stage-scale, 1)));
```

你的分支起点（`f9beb97`）里**还没有**它，所以你在 `hud.css` 里一律这样写，合并不打架：

```css
min-height: var(--tap-floor, max(44px, var(--tap-min)));
min-width: var(--tap-floor, max(44px, var(--tap-min)));
```

（`--tap-min` 是 `calc(44px / var(--stage-scale, 1))`，已在 `hud.responsive.css:23` 定义；本批主窗负责把它变成不依赖 `pointer: coarse` 的地板。）

## 四、文件所有权

**你可以改（只这些）**
- `game/src/ui/hud.css`：`.mtabs`（871-895 一段）、`.mclose`（893 起）、`.dhead`（1990）、`.dbtn`（1993-1994）、`.macts` / `.mact`（2292-2299），以及这些选择器在文件末尾的补充规则。**只许动这几段**，别整文件重排。
- `game/src/ui/panels/recipe.ts`：只有「不改语义、不动文案、只加容器/类名」时才许动。
- 新建 `tools/gate/mb9b_probe.py`、`game/tools/mb9b.test.ts`、`docs/配方面板热区MB9′-2026-12-07.md`。
- 证据目录 `game/data/evidence/mb9b-2026-12-07/`。

**禁碰**
`game/src/ui/hud.ts` · `hud.responsive.css` · `prefs.ts`（这三样主窗在改）· `tools/gate/mb9_probe.py` · `game/tools/mb9.test.ts` · `game/src/sim/**` · `game/src/data/**` · `docs/ACCEPTANCE.md` · `.junshi/ledger.md` · `deploy/**` · `game/public/sw.js`。
**禁跑**：`npm run -s build`、`npm run -s probe:standin`、`eye_gate`、`ai_gate`、`playthrough_gate`、`deploy-cli.ps1`、`framediff_probe --save-baseline`。

## 五、硬约束

1. 只改界面 ⇒ **四种子必须逐位不变**（主窗统一跑；你不要跑替身）。
2. 字号地板 **9.5 屏幕像素**（`game/tools/` 里有旧测试在守）。
3. 焦点环两色不许改；面板每屏初始焦点仍在（MB8′ 次窗做过 Focus 顺序，别弄丢）。
4. 不许加依赖、不许 `position: fixed`、不许 `!important` 压别处规则（本批修的就是「靠一层层盖」）。
5. 你这个窗口用 **4247** 端口；`npx vite --port 4247 --strictPort`（dev），别占 4246/4248。
6. PowerShell 里**不要** `python -X utf8 -c "…中文…"`：一律 `write` 落 `fork30\game\.tmp_*.py` 再跑。
7. `Set-Content -Encoding utf8` 会写 BOM ⇒ 改文件用 `edit`/`write` 工具。
8. **不要 push**，交付到分支 `batch/tap-floor` + 在交付块里写清 commit。

## 六、必跑命令

```powershell
cd 'D:\项目\REA\REA\重构\老友粉店\.agents\worktrees\fork30\game'
npx tsc --noEmit
npx vitest run src/ui --no-file-parallelism
npx vite --port 4247 --strictPort            # 另开一个后台
python -X utf8 ..\tools\gate\mb9b_probe.py --url http://localhost:4247/
```

探针至少要这几类（条数你定，12–20 条）：
- **A 源码**：地板写法统一（`var(--tap-floor` 出现、`transform: scale` 没被用来假装放大）；`.mclose` / `.dbtn` / `.mact` / `.mtabs button` 都有地板。
- **B 行为**：真跑 `npx vitest run src/ui`（解析 `passed`）。
- **C 运行时**：三档 × 五类控件的 `rect` 与 `hit` 两套数字；9 点命中；`.pane` 仍可滚；页签条仍可横滑；字号 ≥9.5。
- **D 判别力**：把地板注回旧值（`min-height: 0` / 删掉 `::after`）⇒ 命中必须从「过」翻「不过」（用 `tools/gate/probe_diff.py` 的 `assert_injection_changes`，P757 教训：**注入前后没有可见差就是注入错了病**）。构建产物上不许静默绿（P783：build 模式只能做 DOM 自检）。
- **E 数值**：`econ_untouched`（`queueMax 12 / patienceScale 1.5 / MARKET_CHANCE 0.34 / MARKET_CAP 0.35`）。

## 七、坑（前几批踩过，别重踩）

1. `elementFromPoint` 在控件不在视口里时返回 `null` —— 先 `scrollIntoView({block:"center"})` 再点（P754 踩过）。
2. `.mact` 在折叠行里，未展开时压根不在 DOM/不可见 ⇒ 先把那一行展开再量。
3. 面板页签 `.mtabs` 是横滑条：`scrollWidth > clientWidth` 是**正常**，别当成溢出错误。
4. 判别力注入要注「当年那个真值」（`min-height: 0`、`width: 18px`），不是随便注一条等价的 CSS。
5. preview/dev 的 console 有 `/laoyou-api/` 404，探针的 `no_pageerror` 要按 `m.location.url` 白名单（P783 同族）。
6. 合并不冲突的前提是**只动你那一份**：`.mtabs button` 的**尺寸**在 `hud.responsive.css` 里另有一份（主窗的），你只改 `hud.css` 那份时要想清楚哪个赢（本文件后加载与否），在文档里写清层叠顺序。

## 八、交付（九格）

1. 改了什么（逐文件逐段，带行号）
2. 三档 × 五类控件的 **rect / hit 两套数字**（改前 → 改后）
3. 9 点命中结果（哪几个点原本命中别人/落空）
4. `.mact` 那四枚你选了 a 还是 b，以及那笔宽度账
5. 探针读数（多少 / 多少）与判别力两条的注入前后数字
6. `tsc` / `vitest src/ui` 读数
7. 新缺口（从 **P787** 起，写清判据与「现在不做」的理由）
8. 最容易被下一次改动冲回去的一处 + 守它的测试
9. commit 号与 `git status` 是否干净

## 九、新缺口起号

**P787 起**（P777–P786 已被本批/上批占用；撞号会让账本对不上）。
