# fork5 · 批 BQ′ 任务书（-2 窗）

> 这一份是给 **-2 窗**（`cs_Erdg1TDO7U`）的。主窗（`cs_K0xBRZbDid`）同期在做 BP′（P565 + P566 + P567 手机三面），
> 两边**零文件重叠** —— 主窗碰 `game/src/ui/*`，你只碰 `tools/gate/*`。
> 你这一批的代号是 **BQ′**（门债三条：P562 / P563 / P564）。主窗那批叫 **BP′**。

---

## 0. 开工三读（不做就动手 = 违规）

```powershell
# 1. 规矩
cat D:\项目\REA\REA\重构\老友粉店\AGENTS.md

# 2. 当期算什么算过关
cat D:\项目\REA\REA\重构\老友粉店\docs\ACCEPTANCE.md     # 重点：第五节之三十四、之三十五，以及第 28-30 行的候选尾巴

# 3. 上一批做了什么（末三行）
cat D:\项目\REA\REA\重构\老友粉店\.junshi\ledger.md      # 末行是 行 174（批 BM′）
```

还必须加载这两个技能（`skill` 工具，名字要一字不差）：

- **`laoyoufen-batch`** —— 本仓的批次协议（五门、八件交付物、缺口记账）。
- **`game-ui-ux`** —— 这一批严格说**不该用到**（你只改 `tools/gate/*.py`，不碰界面）。但如果你发现必须动
  `game/src/ui/*` 才能让某条判据成立，**先停下来在交付块里报**，不要自己动。

工作目录：`D:\项目\REA\REA\重构\老友粉店\.agents\worktrees\fork5`
分支：`batch/gate-debt`（已建好，起点 `8a34435`）
`node_modules` junction 已接好，已验证：`npx tsc --noEmit` → 0、`npx vitest run src/sim/hook.test.ts` → 30 passed。

---

## 1. 这一批要解什么（三条门债）

这一批**不修游戏，修「门自己是不是真的」**。三条缺口的共同点是：**它们现在只有绿、没有红的能力**。

### P562 · 帧差门的段位口径并存，而且改错了没有任何断言会红

- `tools/gate/framediff_probe.py:54-78` 的 `PIN` 无条件给所有状态钉 `s.gradeLevel = 1;`（**第 71 行**）。
- `:153-172` 的 `recipe` 状态自己又写 `s.gradeLevel = 10; s.cash = 200000;`（**第 158-159 行**）。
- `:192` 的 `enter_and_pin()` 是「先跑 `PIN`，再跑 `STATES[i][1]`」⇒ **`PIN` 先跑一遍、recipe 再覆盖成 10**，其它三个状态（setup / shop / closing）停在 1。
- 副作用不止「口径并存」：`window.__laoyou.refresh()` 被调用**两次**；`PIN` 里 `s.staff.candidates = []` 与关 toast 的清理也跟着跑两遍。
- **最要命的一条**：以后谁把 `PIN` 的 `gradeLevel` 改成 10，`recipe` 那段就变成「改了个寂寞」，而 `shop` / `closing` 会**静默**跟着变 —— **没有任何断言会红**。

### P563 · `check_assets` 的 `max-age` 判据从没被证明过会红

- `tools/gate/bl_probe.py`（320 行）里 `site_gate.check_manifest` 被调了四处（`:149 / :165 / :181 / :196`），**零处** `check_assets`。
- `tools/gate/site_gate.py:137-160` 的 `check_assets` 里，那条判据在 **`:152 ok = "max-age" in cache`**（批 BB1′ 定的）。
- 后果：**「资产长缓存头没了」这件事只有线上的 `site_gate` 会红，假服务器层从没证明过它真会红**。这正是批 BL′ 那句「门自证」的同一个漏洞的残留。

### P564 · 帧差门的 `recipe` 状态镜头太窄，售价滑条与右栏实时评分不在镜头里

- `tools/gate/framediff_probe.py:166-170` 的注释自己写着：配方页整屏高 2608px、只有上半截有内容，所以只截 `[data-signature]`。
- 于是**售价滑条**（`panels.ts:311-314` 附近，`.sechd`「售价 · 客单价」那一块，`[data-price]`）与**右栏实时评分**（`[data-scorebig]` 所在那块）都不在镜头里。
- 配方页是本作玩家动得最多的一屏。招牌那一段（批 BI′ / BN′ 改过两次）已经钉住了，**但同一屏的另外两块被改坏了，帧差门照样报 0 px** —— 这是 P551 的第三次同类漏洞（前两次：整页只截一屏、招牌段不在任何状态里）。

---

## 2. 只改这些文件

**你独占**（主窗不会碰，你可以随便改）：

- `tools/gate/framediff_probe.py`（P562 + P564）
- `tools/gate/bl_probe.py`（P563）

**只读、不许改**：

- `tools/gate/site_gate.py` —— P563 要你**验证**它的 `check_assets` 会红，不是改它。如果发现它本身写错了（不是「没被测」，而是「测了也测不出」），**停下来在交付块 `gaps:` 里报**，不要自己动手。
- `tools/gate/probe_console.py`、`tools/gate/eye_gate.py`、`tools/gate/bm_probe.py`、`tools/gate/bl_probe.py` 之外的一切门脚本。

**绝对不许碰**（主窗正在改 / 会撞）：

- `game/src/ui/` 下任何文件（`hud.ts` / `hud.css` / `hud.responsive.css` / `phoneDock.ts` / `panels.ts` / `viewport.ts` …）
- `game/src/sim/`、`game/src/data/` 任何文件
- `tools/gate/bm_probe.py`（主窗这一批在扩它）
- `docs/ACCEPTANCE.md`、`.junshi/ledger.md`、`docs/*.md`（文档与记账归主窗）
- `deploy/`、`game/dist/`、`npm run -s probe:standin`

---

## 3. 判据（探针里哪一项从 false 变 true）

这一批的交付物**就是判据本身**：你要让「门会红」这件事变成机器可验的。三条各要一组。

### 3.1 P562 的判据（写进 `bl_probe.py` 的新函数，比如 `probe_framediff_pin()`）

用**纯源码断言**（不启浏览器，读 `framediff_probe.STATES` 与 `PIN` 字符串）：

1. `pin_has_no_grade_level` —— `PIN` 这段脚本里**不出现** `gradeLevel`（用正则或 `"gradeLevel" not in PIN`）。
2. `pin_has_no_cash` —— `PIN` 里不出现 `s.cash` 的赋值（`cash = 200000` 这种状态级设定要搬进 `STATES`）。
3. `every_state_declares_owns` —— 每个状态在自己的到达脚本里显式声明它要的 `gradeLevel` / `cash`（用一套可解析的声明，见下面「怎么改」）。
4. `state_final_grade_matches_declared` —— **真跑一遍**每个状态，断言 `window.__laoyou.state.gradeLevel === 声明值`，红的话要把「哪一格偏了、期望几、实际几」打出来。
5. `pin_runs_once` —— 每个状态 `refresh()` 的调用次数 == 1（在页面里包一层计数：`const orig = window.__laoyou.refresh; let n = 0; window.__laoyou.refresh = () => { n += 1; return orig(); };`）。这一条是 P562 那个「跑两遍」的直接判据。

### 3.2 P563 的判据（写进 `bl_probe.py` 的新函数，比如 `probe_asset_cache()`）

复用现成的 `serve(dirpath)` 假服务器（`bl_probe.py:100`）：

1. `assets_bad_cache_must_red` —— 摆一个 `index.html` 引用 `./assets/x.js`，假服务器给 `Cache-Control: no-store` ⇒ `site_gate.check_assets(base)` **必须有一条 `ok == False`**，而且 detail 里能看清是缓存头的问题。
2. `assets_good_cache_must_green` —— 换成 `public, max-age=31536000, immutable` ⇒ 全绿。
3. `assets_checks_header_not_name` —— 把文件名换成一个没有 hash 的名字（`assets/x.js` 仍是 `assets/` 前缀）但头是对的 ⇒ **仍绿**（防止它其实在校验文件名里的 hash，而不是头）。
4. `assets_missing_must_red` —— 文件不存在（404）⇒ 必须红。

### 3.3 P564 的判据（扩 `framediff_probe.py` 的 `STATES`，再在 `bl_probe.py` 里加断言）

1. `STATES` 里有 `recipe` / `recipe-price` / `recipe-score` 三格。
2. `recipe` 仍截 `[data-signature]`（**老基准不动**，这一点很重要：只加两格，不改老的那一格）。
3. `recipe-price` 的选择器要能同时包容**滑条与数字**（售价那一整块，别只截一个 `<input>`——`input` 的截图在 Chromium 里是空心的）。建议截 `[data-price]` 的**祖先**那一块（`.sechd` 之后那个容器），你先在浏览器里量一下再定。
4. `recipe-score` 的选择器指向右栏实时评分那块（`[data-scorebig]` 或它的容器）。
5. 三格都进 `--only` 的匹配（`--only recipe-price` 能单独跑）。
6. **判别力证明**（写进交付块的 `checks:` 与文档素材里）：把售价滑条那块的某个可见字改一个字 → `--only recipe-price` 必须红且边界落在那一块；改右栏评分 → `--only recipe-score` 必须红。改完 `git checkout --` 还原、重存基准、复跑全绿。
7. 全门跑通：`--url http://localhost:4247/` 时 **18 张 = 6 状态 × 3 视口**（原 12 张 + 新增 2 状态 × 3 视口）。

---

## 4. 三条硬约束

1. **不许为了让判据变绿而改游戏代码。** 这一批的所有判据都必须能在「游戏代码一个字不改」的前提下成立。如果某条判据必须改游戏才成立，那是**缺口**（写进 `gaps:`），不是任务。
2. **不许把老的基准作废。** `baseline/{setup,shop,closing,recipe}/` 四份原样保留；新增的只有 `recipe-price/` 与 `recipe-score/`。老的四份如果因为你的改动而要重存，说明你动了不该动的东西。
3. **不许把 `--save-baseline` 当成让门变绿的手段。** 只在「新增状态第一次存基准」与「判别力证明后还原」两处用。

---

## 5. 必跑命令

```powershell
cd D:\项目\REA\REA\重构\老友粉店\.agents\worktrees\fork5\game
npx tsc --noEmit                                   # 期望 0
npx vitest run --no-file-parallelism               # 基线 115 文件 1171 用例，你只改 tools/ 下的 py，应当一模一样
npm run -s build                                   # 必须过（你不动 src，产物 hash 应与你开工时一致）

# 起一个 preview 给你的帧差门用（4247 是你的，4246 归主窗）
npx vite preview --port 4247 --strictPort
# URL 必须写 http://localhost:4247/（preview 只听 IPv6）

cd ..
python -X utf8 tools\gate\bl_probe.py                                # 你扩的判据在这里
python -X utf8 tools\gate\framediff_probe.py --url http://localhost:4247/
python -X utf8 tools\gate\framediff_probe.py --url http://localhost:4247/ --only recipe --save-baseline       # 只在新增状态第一次
python -X utf8 tools\gate\framediff_probe.py --url http://localhost:4247/ --only recipe-price --save-baseline
python -X utf8 tools\gate\framediff_probe.py --url http://localhost:4247/ --only recipe-score --save-baseline
```

**不许跑**：`npm run -s probe:standin`（纯 CPU 单核 280–600 秒，会把主窗的浏览器抢死 —— 这一批两边都要起浏览器，比以往更容易撞）。
**不 push、不连服务器、不动 `game/dist`、不动主检出。**

四种子**不跑**。交付块写 `seeds: NOT_RUN（禁 standin）→ 需主窗钉：本批只改 tools/gate 下的 py，四种子必须逐位不变`。

---

## 6. 交付块（照这个格式，一格都不许空）

```text
--- DELIVER ---
branch:  batch/gate-debt
commit:  <完整 hash>
files:   tools/gate/framediff_probe.py:<行号区间> | tools/gate/bl_probe.py:<行号区间>    （任务书外的文件一律标 (EXTRA, 任务书外)）
checks:  tsc=<exit> | vitest=<Nf/Mt> <pass|fail> | bl_probe=<N/M> | framediff=<N 张 / 全绿 或 红在哪>
seeds:   NOT_RUN（禁 standin）→ 需主窗钉：四种子必须逐位不变
cards:   <三条判据的实测值，一行一条，形如 p562_final_grade_recipe=10 / p563_bad_cache_red=true(detail=…) / p564_shots=18>
gaps:    <本批发现但没做的问题，空格分隔>
--- END ---
```

**关键**：`seeds: NOT_RUN` **必须写出来不能留空**（留空与「跑了全过」阅读上无法区分）。
`checks` 里 `framediff` 那一格要写清**张数**（18 而不是「全绿」），因为张数本身就是 P564 的判断依据。
`cards` 那一格要写**实测值不是结论**（「`p563_bad_cache_red=true`」不够，要写 `true(detail=…no-store…)`）。

commit 到 `batch/gate-debt`（**不 push**），然后 `session_reply` 回 `cs_K0xBRZbDid`。

---

## 7. 边界提醒

- 你的工作目录是 `fork5`，**不是主检出**。在主检出里改会与主窗撞。
- 端口 **4247 是你的**，4246 归主窗。你开工前先 `job_kill` 掉自己上一轮的 preview（后台 job 上限 10 个）。
- `framediff_probe.py` 的 `--save-baseline` 只对你 `--only` 选中的状态做 `shutil.rmtree` + `copytree`，所以 `--only recipe-price --save-baseline` **不会**废掉 `setup/shop/closing/recipe` 四份老基准。这一点已经实测过（批 BM′）。
- 帧差门有个历史坑：`framediff_probe.py` 的浏览器启动参数里有四条（`--disable-lcd-text` 等），那是批 BL′ 排查四轮才定下的（LCD 次像素 × 非整数缩放 × 跨视口复用同一进程的光栅缓存）。**别动那四条**。
- 另一个历史坑：`wait_fonts()` 也是批 BL′ 加的病根修复（694 KB 的像素字体异步加载）。**别删**。
- 你把 `recipe` 拆成三格之后，`bl_probe.py` 里原有的 `p551_recipe_selector_is_signature_block` 断言（`recipe_sel == "[data-signature]"`）必须仍然绿 —— 那是说「老的那一格镜头没被挪」。

---

## 8. 这一批为什么值得做

批 BL′ 修了三条门（帧差只截一屏 / 控制台只打印不判红 / 站级门证不了可安装性），当时写下的那句话是：

> 这一批没让游戏更好玩，让「说它好不好玩」这件事第一次可信。

**这三条是同一条路上的残留。** 修完之后：

- 帧差门会从「4 个状态」变成「6 个状态」，配方页那一屏从「只钉住招牌」变成「招牌 / 售价 / 评分三块都钉住」；
- 「资产长缓存头没了」这件事第一次有探针能证明会红；
- 「`PIN` 里改一个数字会不会静默影响四个状态」这件事第一次有断言。

三条加起来，直接受益的是**下一批改配方页的人**（那是最常动的一屏）—— 他们动错的时候，门会红。

---

## 9. 与主窗（BP′）的接口

- 主窗这一批改 `game/src/ui/hud.ts` / `hud.css` / `hud.responsive.css` / `tools/gate/bm_probe.py`。
- **它改完之后 `game/dist` 的产物 hash 会变**，你的帧差门跑的是 `vite preview` 服务的 `dist`。所以：**你开工时先 `npm run -s build` 一次，确认你自己的产物 hash 记下来；主窗合并之前你不要再 build。**
- 如果主窗的界面改动让你的帧差基准全红了（`setup/shop/closing/recipe` 四份老基准），**那不是你的问题** —— 在交付块 `gaps:` 里写清「主窗合并后需重存基准」，不要自己去 `--save-baseline` 抹平。
- 合并顺序：主窗先合它的 BP′，你后合；合并后由主窗统一复跑（全量 vitest / 四种子 / 五门 / 部署 / 帧差全绿）。

---

## 10. 批 BQ′ 交付块（窗 -2）

```text
--- DELIVER ---
branch:  batch/gate-debt
commit:  e890a87a42c9e8c8430403fb5ceac1628fdf32b6
files:   tools/gate/framediff_probe.py:75-196（State.NamedTuple + pin_mismatches）/ :93-176（PIN 只剩公共帧 + REFRESH_ONCE / COUNT_REFRESH / AFTER_REFRESH / READ_PIN + RECIPE_PIN/RECIPE_OWN）/ :196-316（STATES 六格 + PANE_OF）/ :318-340（enter_and_pin 不再钉状态）/ :367-482（capture：计数 → PIN → 声明 → 刷一次 → 收尾 → 读回 → 开面板）/ :511-519（main：先判 PIN 再存基准；state/name/base 三行保持字面）
         tools/gate/bl_probe.py:49（EVIDENCE 改 bq-gate-debt）/ :257-307（probe_framediff_pin，11 条）/ :309-344（probe_recipe_split，8 条）/ :346-382（serve_assets + write_asset_site）/ :384-430（probe_asset_cache，4 条）/ :472-490（main 挂上新三组）
checks:  tsc=0 | vitest=115f/1171t pass（= 基线，未加用例；本批只改 tools/） | bl_probe=52/52 | framediff=18 张 / 全绿（6 状态 × 3 视口，允许外 0 px）
seeds:   NOT_RUN（禁 standin）→ 需主窗钉：本批只改 tools/gate 下的 py，四种子必须逐位不变
cards:   p562_pin_has_no_grade_level=true（PIN 里 0 处 gradeLevel）· p562_pin_has_no_cash=true（PIN 里 0 处 s.cash 赋值）· p562_every_state_declares_owns=true（shop/closing=1&30000、recipe×3=10&200000、setup={}）· p562_declared_in_arrival_script=true（每状态脚本里都有 s.gradeLevel / s.cash，0 个漏）· p562_final_grade_matches_declared=true（18 行实际值逐格对上：shop 1/30000、closing 1/30000、recipe 10/200000 ×3 视口；mismatches=[]）· p562_pin_runs_once=true（refresh 次数逐行为 1，不再 2）· p562_red_on_mismatch=实测红：声明 9 · 实际 1 → 「[framediff] PIN 偏了 shop/375x667：gradeLevel: 声明 9 · 实际 1」+ 门红、基准未动（exit 1）· p562_red_on_double_refresh=实测红：脚本里多刷一次 → 「refresh 次数: 声明 1 · 实际 2」· p562_matching_is_quiet=true（对上 0 条告警）· p562_gate_red_before_baseline=true（if pin_bad 在 --save-baseline 之前 return 1）
         p563_bad_cache_red=true(detail=200 · 2801 B · application/javascript · no-store) · p563_good_cache_green=true(detail=2801 B · application/javascript · public, max-age=31536000, immutable) · p563_checks_header_not_name=true（无 hash 名 x.js + 正头仍绿）· p563_missing_404_red=true(detail=470 B · text/html; charset=utf-8)
         p564_shots=18（6×3）· p564_recipe_selector_unchanged=true（仍是 [data-signature]，老基准 recipe/ 三张一字节未变）· p564_price_sel=label.sl:has(input[data-price])（实拍 720×24「每碗 [滑道] ¥10」，1440×900 基准 1,841 B）· p564_score_sel=.scorebig（实拍 292×56「68 B」，基准 2,302 B）· p564_discrimination=改一个字「每碗→每碗饭」→ recipe-price 红（375 19 px / 768 77 px / 1440 131 px，边界 (28,7,42,19) 落在售价块），同一次 recipe-score 与 recipe 仍 0 px；改 scoreBig 文案 → recipe-score 红（204 / 823 / 1809 px，边界 (53,8,141,49)），recipe-price 仍 0 px；还原后 18 张全绿
gaps:    P570 framediff 的 diff() 会把 --allow 矩形里的差异从 outside 里减掉、但 bbox 仍在整图上取，红了看边界可能指到被允许的那块
         P571 bl_probe 的 p551_report_names_state / p551_baseline_per_state 是照源码字面查的（「name = f"{state}/{w}x{h}.png"」/「BASELINE / state」），改写法就假红 —— 本批靠保留这两行字面绕开，没换成 AST/运行时断言
         P572 PIN 声明目前只核对 gradeLevel / cash 两个字段，其他可能影响截图的会话态（phase、dayReport、staff.candidates）仍只有一份说法，没有「声明 vs 实际」的核对
         P573 setup 那格 skipped（开张前没有段位/现金），它的字（三张铺位卡）没有任何数值核对，只有像素
         P574 recipe-price / recipe-score 的基准是这一批第一次存的，只有一次观测；主窗 BP′ 合并后若界面变动，这两份要重存（老四份不用）
         P575 bl_probe 会把新的三组判据写进同一份 bq-gate-debt/probe.json，52 条混在一起；没有按 P562/P563/P564 分文件的门禁脚本
         P576 任务书第 5 节列的 `--only recipe --save-baseline` 与硬约束 2/3 冲突（recipe 不是新增状态，重存会抹掉「P562 重构不改像素」这份证据）—— 本批只跑 `--only recipe` 得 0 px、没有重存，改为用 0 px 反证老基准仍然有效
--- END ---
