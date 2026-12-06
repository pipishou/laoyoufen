# fork28 · 批 MB7′ 次窗任务书（P672：打烊单按钮的 44 屏幕像素）

> 你负责**一条**缺口：**P672**。主窗同时在做 **P641 + P644**（顶栏矮屏腾位 + 紧档量测不再每秒回流），
> 它动的是 `hud.responsive.css` 与 `hud.ts`，**你一个字都不要碰那两个文件**。
> 分支 `batch/tap-daybtn`，worktree `.agents\worktrees\fork28`，起点 `5ea33a0`。

---

## 一、开工三读（先读，别先动手）

1. 仓库根 `AGENTS.md`（五门、数值纪律、交付物清单、机器坑表）
2. `docs/ACCEPTANCE.md` 第五节里 **P672** 那条（`:248` 附近），以及 §三当期数字
3. `.junshi/ledger.md` 最后两行（行 201 = MB6′，行 200 = MB5′）

技能：**必须**先 `skill("game-ui-ux")`（触屏热区、安全区、字号地板都在里面）；
需要批次协议就 `skill("laoyoufen-batch")`。

---

## 二、缺口原文（P672，试玩报告 2026-12-05 之外、我们自己量出来的）

> 打烊单「明天继续 ›」的触屏高度只有 **28.6 屏幕像素**：舞台缩放 0.651 把 44 舞台像素压成 28.6。
> 判据：**375×667 上命中区 ≥44 屏幕像素**。

### 为什么 coarse 那条规则救不了它

`hud.responsive.css:116-119` 已经有

```css
@media (pointer: coarse) {
  #hud .daybtn,
  #hud .evtbtn { min-height: var(--tap-min); }   /* --tap-min = 44px / --stage-scale */
}
```

问题在于**它不是无条件生效的**：

| 语境 | `pointer` | 按钮真实高度（1024×768 舞台、scale 0.651） |
| --- | --- | --- |
| 真手机 | coarse | 44 ✓ |
| 桌面窗口 1024×500 / 375×667 | fine | **8+8 内边距 + 行高 + 6 边框 ≈ 41 舞台 px ⇒ 26.7–15 屏幕 px** ✗ |

而 `hud.css:1957-1971` 的 `.daybtn` **根本没有 `min-height`** —— 它只有 `padding: 8px 16px`。
所以 P672 的正确修法是：**在 `hud.css` 里给按钮自己一条不依赖 `pointer` 媒体的地板**，而不是再加一个媒体查询。

---

## 三、怎么改（方向已定，别另发明）

`game/src/ui/hud.css` 的 `.daybtn`（以及同段的 `.evtbtn`，如果它在同一处）：

```css
/* 44 屏幕像素的地板。--tap-min 是「44px / --stage-scale」（`:root` 那条），
   舞台缩小时它 >44，放大时 <44，所以外面再套 max(44px, …)：
   小屏拿反算值（真实 44），大屏拿 44 舞台像素（够点、也不会把打烊单撑高）。
   为什么不能只靠 `@media (pointer: coarse)`：桌面窗口与 DevTools 是 fine，
   实测 375×667 上只剩 15 屏幕像素（P672）。 */
min-height: max(44px, var(--tap-min));
```

- `--tap-min` 已在 `hud.responsive.css:23` 定义；**先确认它在 `:root` 上**（不是 `#stage` 上），
  否则 `var(--stage-scale)` 解析不到、`--tap-min` 恒等于 44 —— 那就等于没修。
- 不要把 `.dayfoot` 改成别的布局：批 MB4′ 刚把它收成「两行 + `.dhint` 独占一行」。
- 打烊单的高度预算是 `.daybox{max-height:calc(100% - 16px)}` + `.daybody{overflow:auto}`，
  按钮长高 40 舞台 px 会吃掉正文高度 —— **这是可以接受的**（正文本来就能滚），
  但你要证明：375×667 上「明天继续」仍在视口内、`elementFromPoint` 命中它自己。

---

## 四、文件所有权

**只能改/新建这些：**

| 文件 | 说明 |
| --- | --- |
| `game/src/ui/hud.css` | **只许** `.daybtn`（必要时 `.evtbtn`）那几条规则的 `min-height` |
| `game/tools/mb7b.test.ts` | 新建：结构契约（`tsconfig` include 只有 `src`，所以放 `game/tools/`，用 `node:fs` 读源码） |
| `tools/gate/mb7b_probe.py` | 新建：探针 |
| `docs/打烊单按钮MB7′-2026-12-06.md` | 新建：本批文档 |
| `game/data/evidence/mb7b-2026-12-06/` | 新建：截图与 `probe.json` |

**禁碰（会撞车）：** `game/src/ui/hud.ts`、`game/src/ui/hud.responsive.css`（主窗在改）、
`game/src/ui/hud.responsive.css` 的 `--tap-min` 定义、`.gitignore`、`package.json`、
`sim/**`、`data/**`、`docs/ACCEPTANCE.md`、`.junshi/ledger.md`、`deploy/**`、`game/public/sw.js`、
`tools/gate/mb7_probe.py`、`game/tools/mb7.test.ts`。

---

## 五、硬约束（违反任何一条都算没做完）

1. **四种子必须逐位不变**（本批只改说法/尺寸，不碰经济）：144,863 / 139,036 / 150,944 / 102,917；
   现金 373,585 / 553,492 / 545,995 / 438,065。你**只跑 `npx tsc --noEmit` 与相关测试**，
   四种子与全量 vitest 由主窗合并后统一跑。
2. **字号地板不许降**：`--t-0` 与 `--pd-fs-*` 一个都不许改。
3. **热区只许变大不许变小**，也不许把按钮改成 `position: fixed`。
4. 不许引入依赖、不许改 tsconfig、不许加 `!important`（除非注释里写明为什么必须）。
5. 探针要连**真界面**：`npx vite --port 4247 --strictPort`（URL 写 `http://localhost:4247/`，
   preview/dev 都只听 IPv6），**并且**在构建产物上也要成立（`npx vite preview --port 4248`）。
6. 每 30 分钟落盘一次（写文件即可，**不要 commit**，主窗合并时统一提）。
7. **不要 push、不要动 4246**（主窗占着）。
8. 数值不手抄：探针里要用到的数字（视口、缩放、期望像素）**从页面里读**，不要写死。

---

## 六、必跑命令

```powershell
cd .agents\worktrees\fork28\game
npx tsc --noEmit
npx vitest run --no-file-parallelism tools/mb7b.test.ts
npx vite --port 4247 --strictPort      # 另开一个窗口跑
cd ..
python -X utf8 tools/gate/mb7b_probe.py --url http://localhost:4247/
```

---

## 七、`mb7b_probe.py` 判据表（≥12 条，全部 true 才算过）

| 组 | 判据 | 怎么算 |
| --- | --- | --- |
| A 源码 | `source_min_height_floor` | `hud.css` 的 `.daybtn` 规则里有 `max(44px` 与 `var(--tap-min)` |
| A | `source_no_pointer_dependency` | `.daybtn` 的地板不在 `@media (pointer: coarse)` 块里（那只是补充） |
| A | `source_tap_min_on_root` | `--tap-min` 定义在 `:root` 而不是 `#stage`（用正则取定义所在选择器） |
| B 行为 | `struct_test_green` | 真跑 `npx vitest run tools/mb7b.test.ts`，passed ≥3 |
| C 运行时 | `hit_44_375x667_fine` | 375×667（**无 touch**）：按钮 `getBoundingClientRect().height ≥ 44` |
| C | `hit_44_375x667_coarse` | 375×667（`hasTouch: true`）：同上 |
| C | `hit_44_393x852` | 393×852：≥44 |
| C | `hit_44_320x640` | 320×640：≥44 |
| C | `hit_44_1024x500` | 1024×500：≥44 |
| C | `element_from_point_self` | 每档在按钮中心 `document.elementFromPoint` 命中按钮自己或其子节点 |
| C | `inside_viewport` | 每档按钮四边都在视口内（`top ≥ 0 && bottom ≤ innerHeight`） |
| C | `body_still_scrolls` | `.daybody` 仍 `overflow` auto 且 `scrollHeight > clientHeight`（正文没被挤没） |
| D 判别力 | `discriminative_no_floor` | 页内注入 `.daybtn{min-height:auto}` ⇒ 375×667 上高度回落到 <44（实测应 ≈15–27） |
| D | `discriminative_fixed` | 断言源码里 `.daybtn` **没有** `position: fixed`（这条是「不改布局」的守卫） |
| E | `no_pageerror` | 全程 `pageerror` 0 条（console 里 `/laoyou-api/` 的 404 豁免） |

**判别力那两条是你最重要的交付**：一条证明「没有这个修法就会出现那个高度」，一条证明「没把按钮改成 fixed」。
批 MB6′ 的教训是「注错病 ⇒ 判别力恒绿」，所以 `discriminative_no_floor` 要
**先量改后的高度，再把地板注掉重量同一按钮**，两次读数都要写进 `probe.json`。

---

## 八、七条坑（这台机器上踩过的）

1. `python -X utf8 -c "…中文/引号…"` 在 PowerShell 里必被吞或 `ParserError` ⇒ **一律落 `game/.tmp_*.py` 再跑**。
2. `Set-Content -Encoding utf8` 会给文件加 BOM，TS 直接炸 ⇒ 改文件用 `edit`/`write`，或 python `utf-8-sig` 读、`utf-8` 写。
3. `hud.css` 是 **CRLF**：用 `edit` 工具写完会变 LF，之后按 `\r\n` 拼的锚点全 miss ⇒ 用 python 自适应换行打补丁，或将就 LF 全文匹配。
4. 注释嵌套会吃规则：**往 CSS 里插注释前先数 `/*` 与 `*/` 是否平衡**。
5. `window.__laoyou.state` 是**对象本身**（不是函数）；`refresh()` 才会重画。
6. 打烊单要靠状态伪造：`s.phase = "closing"` + 造 `s.dayReport`（`sold / lost / ...` 字段照 `game/src/sim/state.ts` 的 `DayReport`），再 `__laoyou.refresh()`。
7. Playwright 里 `hasTouch: true` **不等于** `pointer: coarse` —— 要量「真手机」就把 `isMobile: true` 也带上；两档都要量（这正是 P672 的核心区别）。

---

## 九、交付（九格，缺一件都算没做完）

1. `game/src/ui/hud.css` 的 `.daybtn`（+ `.evtbtn`）地板
2. `game/tools/mb7b.test.ts`（≥3 例，结构契约）
3. `tools/gate/mb7b_probe.py`（≥12 条，全 true）
4. `game/data/evidence/mb7b-2026-12-06/probe.json` + 5 档截图（含「明天继续」特写）
5. `docs/打烊单按钮MB7′-2026-12-06.md`：**开罗怎么做的 / 本作怎么做的 / 判据 / 探针清单 / 新缺口 / 复现命令**
6. 读数表（改前 / 改后，每档按钮真实高度）
7. 新缺口：从 **P766** 起编号，写进文档与本文件末尾
8. 一句「最容易被合并冲回去的一处」（下次有人清规则就会掉回去的那条）
9. 收尾：`game/.tmp_*` 删干净，`git status` 里不留非交付文件

---

## 十、为什么值得一批

打烊单是**每天都过的一道门**（36 个月 × 每天一次）。手机上点不中它，老板只能竖着划两下再点，
而这一屏恰好是「今天赚了多少」的收尾瞬间 —— 热区不够，等于每天让人在收尾时绊一下。
这也是一条**可以被量出来的**判据（真实像素），做完就能写死在门里，以后谁清规则都掉不回去。

---

## 十一、开工记录（主窗填）

- [x] worktree `.agents\worktrees\fork28` / 分支 `batch/tap-daybtn` / 起点 `5ea33a0` 已建
- [x] 两个 junction（`node_modules`、`game/node_modules`）已建，`game\node_modules\.bin\vitest.cmd` 存在
- [ ] 你落盘后在这里追加一行交付摘要：commit（不要 push）/ 判据条数 / 改前改后读数 / 新缺口号
