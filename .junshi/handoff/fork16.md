# fork16 · 批 GB′（-2 窗）任务书 · 顶栏「紧档」变成通用能力 + 平板竖屏 + 量测降频

> 你是 **-2 窗**，分支 `batch/tablet-stage`，worktree `.agents\worktrees\fork16`，起点 `8959309`。
> 主窗（我）这批做 **P638 / P639 / P640**（行情日产能 + 日结单），**改的是 `sim/` 与 `data/`，不碰界面 CSS**。
> 你只碰顶栏那一簇。文件所有权零重叠，各自 commit，我先合、我复跑、我部署。

---

## 一、开工三读（读完再动手）

1. `AGENTS.md`（仓库根）—— 五门、数值纪律、临时文件规矩。
2. `docs/ACCEPTANCE.md` §五 的 **P642 / P643 / P644 / P646** 四条（第 192–196 行附近）。
3. `.junshi/ledger.md` 最后一行（`### 行 185`）—— 上一批干了什么、为什么有些路被按死了。

另外必读（这一批的直接前情）：
- `docs/横屏顶栏FB′-2026-12-02.md`（上一批 FB′ 的完整交代，含 `data-live` / `data-tight` 的来历与两条被推翻的判定）
- `game/src/ui/hud.ts:130-148`（`topbarNeedsTight` 与 `TOPBAR_TIGHT_GIVES_UP`）
- `game/src/ui/viewport.ts:58-96`（`modeOf` / `stageKindFor` / `stageSizeOf`，注意 `stageKindFor` 的注释**明确说平板竖屏保持 1024×768 舞台是刻意的**）

---

## 二、四条缺口的原文（`docs/ACCEPTANCE.md` §五）

- **P642**：`data-tight` 整块在 `@media (max-height: 500px)` 里 ⇒ 平板 768×1024（`data-stage` = landscape、`max-height` 不命中）极端数值 `scrollWidth 1074` 溢出救不了。
- **P643**：`game/src/ui/viewport.ts:72` 的 `vw < 768` 是**严格小于** ⇒ 768 宽走桌面版、`.k` 实测折 **2.22 行**。
- **P644**：紧档量测每秒强制回流：`data-tight` 在 render 里量，而现金/客流几乎每秒变 ⇒ 每秒至少一次 `scrollWidth`/`clientWidth` 读取。
- **P646**：`TOPBAR_TIGHT_GIVES_UP` 与 CSS 没有机器对账：那张「紧档让出哪四样」的文案是给人读的，CSS 里那四条规则没有校验「恰好等于这四样」。

**四条其实是同一件事**：紧档现在是个「只在矮横屏里存在的补丁」，而它是一个**通用能力**——任何一档只要数值顶出容器就该紧。把它挪出高度媒体查询，平板竖屏与桌面自然都受益（P642 / P643），顺手把量测降频（P644）与「数据 ↔ CSS 对账」（P646）做完。

---

## 三、先量，再决定（禁止猜）

动手前先把这三组数打出来（写临时脚本，不要手算），**把读数贴进文档**：

| 要测什么 | 怎么测 | 今天的预期读数（你实测复核） |
|---|---|---|
| 768×1024（平板竖屏，DPR2）顶栏 | `.k` 每个标签的行数、`#topbar` 的 `scrollWidth` / `clientWidth`、`.pill` 宽、落屏最小字号 | `.k` **2.22 行**、极端数值 `scrollWidth 1074`（溢出 50）、正常数值不溢出 |
| 1440×900 顶栏 | 同上；确认 `.logo` / 星级 / 客流细条可见 | 不溢出、`data-tight` 不存在 |
| 667×375 / 844×390 | 紧档打上去后 `scrollWidth` 是否 = `clientWidth` | 1024 = 1024（上一批已解） |
| 每次 render 的强制回流次数 | 在页面里给 `Element.prototype.scrollWidth` 的 getter 打计数器（`Object.defineProperty`），跑 1 个游戏日 | 至少 **每 render 一次**（现金/客流每秒变） |

**为什么要测 `scrollWidth` 的读取次数**：`scrollWidth` 是 layout-dependent 属性，读它会强制同步布局。P644 说的就是这个。修法二选一（自己量了再选）：
- **A**：`ResizeObserver` 挂在 `#topbar` 上，只有尺寸真的变了才重量（最干净，但注意探针要能数到 observer 回调次数）；
- **B**：降到「量到分钟」—— 只在游戏内分钟变化时量一次（`lastMeasureMinute`），render 其余时间复用上次结论。
选哪个都要给出「改前 / 改后每游戏日的 `scrollWidth` 读取次数」两个数。

---

## 四、这一批要交的两件（外加一件你自己的选择）

### 交付 1（必做）：紧档出媒体查询 + 平板竖屏进判据

1. 把 `hud.responsive.css` 里 `data-tight` 那一族规则**从 `@media (max-height: 500px)` 块里搬出来**，改成 `#topbar[data-tight] …` 的选择器（块外）。搬的时候按语义拆：
   - **本来就该跟着紧的**（年份、时钟、`.k` 的间距与内边距）：搬出去，属性驱动。
   - **只在矮横屏才该藏的**（`.logo`、星级、客流细条）：**留在媒体查询里**，别顺手扩大 —— 上一批 P635 已经证伪过「桌面也被藏了」，别把它做成真的。
2. `hud.ts` 里量测的顺序要保证「判据与属性无关」：**先摘属性 → 量 → 再决定打不打**（上一批已是这个写法，别退回去）。
3. 平板竖屏（768×1024）纳入判据：正常数值下不许出现 `data-tight`；极端数值下必须紧、且 `#topbar` `scrollWidth ≤ clientWidth + 2`、落屏最小字号 ≥13.5。
4. **`stageKindFor` 的判定不许动**，除非你能给出「768×1024 竖屏走 576 宽舞台」的完整证据（stage 尺寸、dock 两行能不能放下、`bp_probe` 里 16:9 与 4:3 的几何算式）。判定本身是刻意的（`viewport.ts:64-70` 有注释），**你这一批的目标是让顶栏在这个判定下不折行，不是改判定**。

### 交付 2（必做）：`TOPBAR_TIGHT_GIVES_UP` 与 CSS 机器对账（P646）

现在那张表是散文。改成机器能对的形式，二选一：
- **A**：把四样做成数据（`[{ key: "year", sel: ".date .y", prop: "display", off: "none" }, …]`），CSS 仍手写，但探针按这四样逐条去 CSS 里找「紧档下确实把它关掉了」；
- **B**：从 CSS 里解析出「`#topbar[data-tight]` 这一族规则一共动了哪几样」，与常量逐条比对，多一样少一样都红。

**验收口径**：探针必须能在「CSS 里多关了一样东西」和「常量里多写了一样东西」两种情况下各自报红（自己注入一次证明会红）。

### 交付 3（你自己判断要不要做）：量测降频（P644）

见第三节的 A / B。**如果你判断风险大于收益**（比如 `ResizeObserver` 在某些内核上回调时机与首帧竞态），可以**只量不改**：把「改前每游戏日 N 次」写进文档，记成新缺口留给我拍板。但**不许既不修也不量**。

---

## 五、判据（`tools/gate/gb_probe.py`，新建，十条起）

探针要连真界面（`npx vite preview --port 4247 --strictPort`，URL 写 `http://localhost:4247/`，preview 只听 IPv6）。

| # | 判据 | 怎么判 |
|---|---|---|
| 1 | `tight_not_height_gated` | 解析 `hud.responsive.css`，`#topbar[data-tight]` 的规则**不在任何 `@media (max-height` 块内**（要算块深度，不是 grep 行号） |
| 2 | `tablet_portrait_labels_one_line` | 768×1024 正常数值：`.k` 每个标签 **≤1.05 行**、`#topbar` 不溢出 |
| 3 | `tablet_portrait_extreme_tightens` | 768×1024 极端数值（`¥1,234,567` / `1,234/1,234` / 常客 999）：`data-tight` 存在、`scrollWidth ≤ clientWidth+2`、`.pill` 宽 ≥120 舞台 px |
| 4 | `desktop_untouched` | 1440×900 正常数值：`data-tight` 不存在、`.logo` 与星级 `display` 不是 `none` |
| 5 | `no_tight_flapping` | 连续 20 次 render 后 `data-tight` 的取值序列不含「紧→松→紧」的往返（打一次就该稳定） |
| 6 | `measure_cost` | 每游戏日 `scrollWidth` 读取次数；改了降频就写「≤ 改前的 1/10」，没改就写实测值并说明 |
| 7 | `gives_up_matches_css` | `TOPBAR_TIGHT_GIVES_UP` 与 CSS 实际让出的项**逐条对得上**（多了少了都红） |
| 8 | `portrait_rect_unchanged` | 375×667 与 390×844 的 `#topbar` rect 与上一批逐项相同（±1 舞台 px） |
| 9 | `discriminative_height_gate` | 把紧档规则塞回 `@media (max-height: 500px)` ⇒ 判据 1 **必红**（注入—复跑—复原） |
| 10 | `discriminative_gives_up` | 从 CSS 里删掉「时钟」那条 ⇒ 判据 7 **必红** |

十条全 `true` 才算过。**每条都要在 `probe.json` 里留下读数**（不是只留 true/false）。

---

## 六、硬约束（越界就算没做完）

1. **竖屏顶栏一个字都不许动**：375×667 / 390×844 的 rect、字号、`.k` 行数要与今天逐项相同（判据 8 守）。
2. **落屏最小字号不许再降**：`fs_probe` 的六档视口门槛一条都不能松（手机横屏仍按 9.5 记）。
3. **顶栏高度仍 52 舞台 px**，不许靠加高解决折行。
4. **`fs_probe.py` 的白名单（`COLLAPSED`）不许为了让自己绿而扩大**。真要动，先在交付块里说明「为什么这是判据的错而不是代码的错」，并给出注入证明。
5. **不许改 `game/src/sim/**`、`game/src/data/**`、`game/src/ui/dayNote.ts`**（那是主窗的）。
6. **不许 `git checkout --` 任何文件**，不许改 `docs/ACCEPTANCE.md`、`.junshi/ledger.md`、`deploy/**`、别的探针（只许改 `eb_probe.py` / `fb_probe.py` 并说明原因）。
7. **不许跑 `npm run -s probe:standin`**（我在跑，两个会互相拖慢，四种子会假红）。
8. **不许跑 `python -X utf8 tools/gate/framediff_probe.py --save-baseline`** —— 你这批**一定会碰到 768×1024 那三张**（平板竖屏真的变了），把差异**报告给我**，我统一重存，避免两窗抢基准。
9. commit 只在自己的 worktree 里做，**不许 push**，不许动主检出。

---

## 七、必跑命令（`<fork16>` = `D:\项目\REA\REA\重构\老友粉店\.agents\worktrees\fork16`）

```powershell
cd <fork16>\game
npx tsc --noEmit                                   # 必须 0
npx vitest run --no-file-parallelism               # 只许绿；新增纯函数要有单测
npm run -s build                                   # 记录产物名与字节
cd <fork16>
npx vite preview --port 4247 --strictPort          # 起在 4247，别占 4246
python -X utf8 tools/gate/gb_probe.py              # 新探针，十条全 true
python -X utf8 tools/gate/fb_probe.py              # 45 条，不许少
python -X utf8 tools/gate/eb_probe.py              # 40 条，不许少
python -X utf8 tools/gate/fs_probe.py              # 59 条，不许少
python -X utf8 tools/gate/bp_probe.py              # 114 条（横屏几何，最容易被紧档碰坏）
python -X utf8 tools/gate/h5_probe.py              # 32 条
python -X utf8 tools/gate/bu_probe.py              # 51 条
```

踩过的坑：
- PowerShell 里 `python -X utf8 -c "…中文…"` 必被吞引号 ⇒ **一律写 `game/.tmp_*.py` 再跑**。
- `Set-Content -Encoding utf8` 会加 BOM ⇒ 改文件用 `edit` / `write` 工具。
- `hud.css` 是 **CRLF**，`hud.ts` / `hud.responsive.css` 是 **LF**（改多行 anchor 时注意）。
- `npx vite preview` 只听 IPv6，URL 用 `http://localhost:4247/`。
- `vitest` 必须 `--no-file-parallelism`，并行跑会假红。

---

## 八、DELIVER 九格（做完把这张表填满贴回来，我要拿它写进台账）

1. **branch / commit**：`batch/tablet-stage` / `<sha>`
2. **files**：逐文件 + 一句话改了什么（含 `game/.tmp_*` 已删的清单）
3. **checks**：tsc / vitest 用例数 / build 产物名与字节 / 每个探针的条数
4. **measure**：第三节那四组「改前」读数（表），以及改后的同表
5. **judgement**：十条判据的读数（不是只写 true）
6. **discriminative**：判据 9 / 10 各自怎么注入、红成什么样、怎么复原
7. **regressions**：`framediff_probe`（**不重存**）哪几张变了、差多少、你认为该不该重存
8. **gaps**：新缺口 **从 P647 起**（主窗这批占 P638–P640，P641–P646 已被占）
9. **not done**：这批明确没做的事 + 为什么

---

## 九、为什么值得做

紧档现在是个「只在矮横屏里活着」的补丁：手机横屏能用，平板竖屏用不上（P642 / P643），而且它每次 render 都强制回流一次（P644），它的账还是散文（P646）。这四条合起来是一个**能力缺口**：顶栏没有「数值一长就自动收」的通用机制，只有一条给 667×375 开的小门。把它做成通用能力，后面所有「后期数值变长」的账（P641 营业按钮被裁 211 px 那种）才有地方接。
