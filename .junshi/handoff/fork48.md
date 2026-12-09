# 任务书 · fork48 · 批 MB23′ 副窗1 —— P910（横屏 `.fzbtn` 从没量过）

## 0. 开工三读（不做这三步就动手 = 违规）
1. `AGENTS.md`（仓库根）：五门、数值纪律、坑表
2. `docs/ACCEPTANCE.md`：**只读 §五「还剩什么」**，找到 `| **P910** |` 那一行
3. `.junshi/ledger.md` 末三行（批 MB22′ 行 216）

## 1. 这一条原文（`docs/营业期动作MB20′-2026-12-09.md` §八）
> `| **P910** | `.fzbtn` 只量了三档竖屏，**横屏（1440×900）没量** | 横屏也 ≥44 且不遮住倍速键 | 本批口径只要求三档竖屏；横屏在 MB10′ 已被指出是另一条线 |`

## 2. 现状（主窗 06:20 实测，667×375 触屏上下文）
- `#phone-dock` 在横屏是 `data-mode="strip"`，**当前有 P921 的环路 bug**（dock 高 456 > 视口 375，body padding-bottom 456，`--stage-scale` 掉到 0.2）——**主窗正在修 hud.responsive.css 的 dock 段，你不要碰 `#phone-dock` 任何规则**。
- 那一档三个营业期按钮实测：`x=400 y=60/105/150 w=34 h=44`，`hitSelf=False`（被底栏的 `.pill` / `.chip` 盖住）。
- 1440×900 一档：`scale=1.0`，三按钮 `w=170 h=44`，但 `hitSelf=False`，命中的是 `.guide` / `.gbody`（**引导卡盖着 —— 那是 P870 的旧账，已修但这一档没重测；你要重测**）。
- `.fzbtn` 的 CSS 在 `game/src/ui/hud.css:3405` 起（`.fzbtn` / `.fzbtn:hover:not(:disabled)` / `.fzbtn:disabled`）；容器 `#right` 在 `hud.css:389`（`left:840px; top:62px; width:176px`）。
- `#right` 里三枚按钮的 DOM 见 `game/src/ui/hud.ts:285-287`（`data-frenzy-open` / `data-shift="serve"` / `data-shift="pull"`）。

## 3. 做完的标志（**9 条，逐条给读数**）
1. **1440×900**：三枚 `.fzbtn` 各 `w ≥ 44 && h ≥ 44`（**屏幕像素**，`getBoundingClientRect` 就是屏幕像素），且 `elementFromPoint(中心) === 自身`（先按 Esc 关掉引导卡再量；关不掉就记一条新缺口，别改引导卡代码）。
2. **667×375**：同上两条（**等主窗把 dock 环路修完再量这一档**；如果主窗还没合，就先只做 1、3–9，把这一条留成 `pending`，并在交付里写清）。
3. **1280×720**：同上两条。
4. 三档里 `.fzbtn` 的 `font-size` **≥ 13.5 屏幕像素**（读 computed，别估）。
5. 三档里三枚按钮**互不重叠**（两两 rect 交集面积 = 0）。
6. 三档里三枚按钮**不被底栏 / 引导卡 / toast 盖住**（`elementFromPoint` 命中自身或自己的子节点）。
7. 判别力：把 `.fzbtn` 的 `min-height` 改成 `0`（注入 `style` 覆盖）后，**至少一条判据必须翻红**，并把这句读数写进交付。
8. `npx tsc --noEmit` = 0；你自己新建的测试 `npx vitest run --no-file-parallelism tools/mb23b.test.ts` 全过（**≥ 3 例**：`.fzbtn` 有高度地板 / 三枚按钮都在 `#right` 里 / 横屏断点规则存在——用读源码 + 读 CSS 的方式钉住，别只写快照）。
9. `tools/gate/mb23b_probe.py` 全 true（≥ 8 条：A 源码 3 / B 真跑测试 1 / C 运行时三档命中 3 / D 判别力 1）。

## 4. 文件所有权（**只许动这些**）
- 许改：`game/src/ui/hud.css`（**只许 `.fzbtn` 那一组规则**，不许碰 `#phone-dock` / `#right` 的定位规则；真要动 `#right` 先回信问主窗）
- 许新建：`game/tools/mb23b.test.ts`、`tools/gate/mb23b_probe.py`、`docs/横屏按钮P910-2026-12-10.md`、`game/data/evidence/mb23b-2026-12-10/**`、`.junshi/handoff/fork48-DELIVER.md`
- **禁碰**：`game/src/ui/hud.responsive.css`、`game/src/ui/phoneDock.ts`、`game/src/**`（除上面那一处 CSS）、`tools/gate/mb2*_probe.py`（旧探针）、`docs/ACCEPTANCE.md`、`.junshi/ledger.md`、`deploy/**`、`game/dist/**`

## 5. 硬约束
- **不新增缺口号**（主窗占 P939–P943，你从 **P948** 起；先别急着记，交付里列出来由主窗统一编号也行）。
- **不跑** `npm run -s build`、`eye_gate`、`ai_gate`、`playthrough_gate`、`framediff_probe`、`probe:standin`、`deploy`。只跑 `tsc` + 你自己的测试 + 你的探针。
- dev server 端口只用 **4247**（`npx vite --port 4247 --strictPort`，在 `game/` 下起）。**不许 push**。
- 改完 `hud.css` 后**必须**把改动前后的量尺读数都留在交付里（`before` / `after`）。
- 如果发现「不改产品代码就已经达标」，**也要如实写**：P910 可能是「只是没量过」而不是「真的坏」。那种情况下你要给出**量尺探针**（把这三档钉进 `mb23b_probe.py`），代码可以一行不改。

## 6. 必跑命令
```powershell
cd D:\项目\REA\REA\重构\老友粉店\.agents\worktrees\fork48\game
npx tsc --noEmit
npx vitest run --no-file-parallelism tools/mb23b.test.ts
# 另开一个窗口起 dev：
cd D:\项目\REA\REA\重构\老友粉店\.agents\worktrees\fork48\game
npx vite --port 4247 --strictPort
# 探针（在主检出跑也行，URL 指 4247）：
cd D:\项目\REA\REA\重构\老友粉店
python -X utf8 tools\gate\mb23b_probe.py --url http://localhost:4247/
```

## 7. 五条坑
1. **`python -X utf8 -c "…中文…"` 在 PowerShell 里必坏** ⇒ 落 `game/.tmp_*.py` 再跑。
2. **Playwright 里 `#phone-dock` 只在 `has_touch=True, is_mobile=True` 的 context 里存在**（桌面指针下没有这个元素）；量 dock 相关一定要带这两个参数。
3. `elementFromPoint` 取的是**中心点**；按钮宽度不到 44 时中心点可能落在兄弟节点上 —— 先判断 rect 再判断命中，别只判命中。
4. `vitest run` 一定要 `--no-file-parallelism`（并行会假红）。
5. 中文路径：`fileURLToPath(import.meta.url)` 取目录，别用 `__dirname` 手拼。

## 8. 交付（九格，按这个顺序回）
1. 一句话结论（P910 是「没量过」还是「真坏」）
2. 三档读数表（1440×900 / 1280×720 / 667×375，各三枚按钮的 w×h、命中、字号）
3. 改了什么（文件:行 + 改前改后）
4. 判别力读数
5. 测试与探针条数
6. 没做什么 / 做不了什么（含 667×375 是否因主窗未合而 pending）
7. 新发现（要不要记 P948+）
8. commit hash（**只提交你自己的文件**，不要 `git add -A`）
9. 一句话给老板的说法（不用术语）

## 9. 为什么这条值得单独一窗
营业期三枚按钮是**玩家每一分钟都要按的东西**（开热卖 / 亲自端碗 / 招呼熟客）。它们在竖屏三档量过，横屏从没量 —— 而横屏恰好是「高度受限」那一档。**没量过的判据等于没有判据。**
