# fork52 · MB85′ 制作简化 + 收口（方案 A · 批 5/5）

> 起点 = **合并了 MB81′–MB84′ 之后的 main**。先读 `docs/设计/AI轻量化-2026-12-21/02-成稿.html`（表 3-1、3-2、6-1、9-2、10-1）与 `docs/设计/AI轻量化-2026-12-21/01-方向.md`，以那里的三臂定义、默认三件、次数上限为准。分支 `batch/mb85-simplify`；dev **4251**、preview **4252**（`Start-Process cmd /c 'npx vite --port 4251 --strictPort --host 127.0.0.1 > ..\runs\.tmp_dev4251.log 2>&1'`）。

## 1. 一句话目标

**把轻量主线变成默认**：新玩家不带参数打开就是「晨报 → 点一张牌 → 阿莫开档 → 收晚报」，`?mode=classic` 一键回旧手作主线（旧面板原样）；默认路径只留「跟教练调（一键到 70+）/ 默认价 ¥10 / 酸笋+豆豉两样浇头」三件，滑杆收进「老手艺」深层；「自己看店」与「交给阿莫」双向入口；店长改名（MB82 已有）在新手默认路径与离线模板里生效；三臂实验按事先规则落地可分组、可统计；全量回归，交付可试玩的线上版。

## 2. 只许改这些

- `game/src/flow/**`（shell 默认分流、新手首日「跟教练调」一键、arm 分组、dialect/rename 入口整合、`shell.css`）
- `game/src/main.ts`（默认 mode 翻转：无参数/无本地 flag → daily；`?mode=classic` 或 `laoyou.ai.arm` 无 → 旧主线；旧主线的「交给阿莫」入口按钮、旧主线行为其余不动）
- `game/index.html` 仅当必需
- 新 `game/tools/mb85.test.ts`、`tools/gate/mb85_probe.py`、`game/data/evidence/mb85-2026-12-21/**`、`docs/批MB85-制作简化与收口-2026-12-21.md`
- **禁止**：`game/src/sim/**`、旧 UI 文件（hud/panels/guide 的布局与样式尽量不动；若必须为「老手艺」折叠改 `panels/recipe.ts`/`panels-mobile.css`，先回报主窗并写明改动面，不破坏 mb74–mb84 断言）、`server/app.py`（除非只是读已有字段）、ACCEPTANCE、ledger、runs、他人探针、`--save-baseline`。

## 3. 要点

### 3.1 默认翻转（关键）
- `resolveMode()`：`?mode=classic` → 旧主线；`?mode=daily` → 新壳；无参数 → **新壳 daily**（老存档若 `laoyou.daily.v1` 不存在也进新壳的晨报页，并把旧档 state 带过来——MB81 的 shell 已能读旧 save；若旧档天数与 daily 存档不一致按 MB81 的重置规则处理，不能吞玩家存档）。
- `?mode=classic` 下与 MB80 收口后的旧主线**逐字节一致**（旧探针就是靠它回归）。
- **回执里写清**：旧探针（mobile_probe、mb74–mb84、mb66/68/69/70/72/73、framediff 等 30+ 支）无参数打开会落到新壳 → 这些旧探针统一由**主窗收口时补 `?mode=classic`**（你在本批不要批量改旧探针；只需保证 classic 路径完全旧行为，并在回执列清单给主窗）。

### 3.2 默认三件 + 老手艺
- 新手首日（新档、无 `laoyou.daily.v1` 且无 guided 记录）：晨报/选牌幕只突出三件：① **跟教练调**：一键把配方调到 70+（复用 `guide.ts` 的 `bestSlider`/调味子页逻辑或 sim 既有滑杆动作，只动默认「调味」子页的滑杆；**不改 sim**），按钮 `[data-flow-coach]` + `data-act="flow-coach"`（可选，非必做；点了就味觉≥70，卡片/模板里体现）；② **默认价 ¥10**（新档默认价已是 ¥10，本批确保默认路径不教改价、不改价）；③ **酸笋 + 豆豉两样浇头**：默认路径一键/自动备齐两样（`two_toppings` 牌或首日自动）；——「默认三件」在 DOM 上有可见的一屏说明卡 `[data-flow-defaults]`（三行：调味道/定价/浇头，各写当前值），文案不堆术语。
- **滑杆收进「老手艺」**：新壳里不出现 17 根滑杆；选牌/晨报页放可选入口 `[data-flow-cta="craft"]`「老手艺（自己调）›」→ 打开既有配方面板（旧 `panels.ts` 的面板在 daily 模式下也可被复用为深层弹层）或跳 `?mode=classic#recipe`；要求：默认晨报/选牌/晚报**不出现任何滑杆**，滑杆只在该深层里出现；入口是非必做。
- 与三臂联动：见 3.4。

### 3.3 「自己看店」↔「交给阿莫」
- 新壳晨报页放小入口 `[data-flow-effort="classic"]`「自己看店 ›」（非必做）→ 切到旧主线（URL `?mode=classic` 或内存切换，保持同一存档状态）。
- 旧主线 HUD 顶栏/设置处放一个「交给阿莫」`[data-openpill]` 旁或设置里（不要压徽章/主按钮、不动 mb77 断言）→ 切回 daily。
- ops 计数只数 flow 的 `data-act` 必做三件；这两个入口不计必做（ops_probe 不点）。

### 3.4 三臂实验（A / B / C）
- 按成稿表 3-1/3-2：A = 必做 3 下、无可选（添一把火关闭）；B = 必做 3 + 可选最多 2（默认）；C = 6 下档（按成稿定义：三件默认全开 + 可选，以表为准）。分组键 `laoyou.ai.arm`（首次进入确定性分配：随机或按日期+设备哈希，A/B/C 各 1/3；`?arm=A|B|C` 可覆盖便于探针），默认无覆盖时按分组走；probe 用 `?arm=A/B/C` 验各档上限：A 总=3、B 总≤5、C 总≤6。实验埋点只落本地 `laoyou.ai.experiment`（可选上报，不上外部）；**D3 回来率/秒选率/改选率/日营收波动 不上线后数字不编**，在文档写「待试玩补」。
- 若成稿表 3-2 的 C 档定义与上文不同，以成稿为准并在回执写明。

### 3.5 改名生效
- 复用 MB82 的 `laoyou.ai.name`（2–4 字，默认阿莫）：新手默认路径晨报/晚报模板/离线文案都出现当前名；空/超长回落「阿莫」；改名后 `laoyou.amo.cache` 的 factsHash 含 name（已含）→ 换名不会命中旧名缓存。
- `template.ts` 里任何写死「阿莫」都走 `aiNameOf()`。

## 4. 测试 / 探针 / 缺口

- `game/tools/mb85.test.ts`（≥15 例）：resolveMode（无参=daily、`?mode=classic`=classic、`?mode=daily`=daily）；新手默认三件状态（score≥70、price=10、toppings 含酸笋豆豉）；默认路径无滑杆（渲染后 `input[type=range]` 数=0，deep 层才有）；arm 分组 A/B/C 上限与确定性（同 seed 同组）；改名 2–4 字/回落在默认路径生效；旧档不丢。
- `tools/gate/mb85_probe.py`（watchdog `arm("mb85")`，preview `--url http://localhost:4252/`）：① 清存档、手机 360×800 打开**不带参数** URL → 出现 `[data-flow="daily"]` 晨报；② **素人 3 步**：只凭屏上文字（不读代码/说明）点「看今天的牌」→ 点一张牌 → 等自动开完 → 点「收下晚报」→ 到次日晨报，全程必做 pointerdown=3、总 ≤5（默认 B）；脚本把可见文案与命中元素记进 `game/data/evidence/mb85-2026-12-21/solo-walk.json`；③ 默认路径无 `input[type=range]`；`[data-flow-defaults]` 三行可见；点 `[data-flow-coach]` 后总分 ≥70（模板/状态可见）；④ `?mode=classic` 旧 HUD 出现 `[data-openpill]`、`[data-flow]` 不存在、旧探针可跑；`?mode=classic` 下点「交给阿莫」→ 回新壳；新壳点「自己看店」→ 旧壳；⑤ `?arm=A` 无 fire 可点/总=3，`?arm=B` 总 ≤5，`?arm=C` 总 ≤6（按成稿），`laoyou.ai.arm` 持久化；⑥ 改名：设为「阿明」后晨报/晚报模板与离线文案出现「阿明」不出现「阿莫」；设 1 字或 5 字回落「阿莫」；⑦ 360×800/375×667/390×844 无横溢、触控 ≥44（原生旧 HUD 的已知横屏小图标债不归本批）、字 ≥12、无裁字；pageerror 0；⑧ `--mutate` 两档红样（如 `default-classic` 无参落旧壳 → ①红；`arm` 把 C 档当 A 档 → ⑤红）。
- 回归：mb81–mb84、ops（`?mode=daily` 或默认）、ai_text、mb74–mb80（**主窗收口后统一带 `?mode=classic` 复跑**；W2 自测时手动给旧探针传 `--url http://localhost:4252/?mode=classic` 不能覆盖所有探针——照实列哪些过/哪些因默认翻转红）、mobile 117、framediff 30/30（不重存；如做 recipe 折叠改动需提前回报）、四种子逐位不变、`git diff main -- game/src/sim` 空。
- 新缺口 **P1388–P1392**（按实写：如 真机微信试玩未做（老板侧）、三臂 D3/秒选/改选/营收波动待上线数据、跟教练一键只覆盖默认子页、老手艺深层的面板复用尚未手机重排、旧探针默认 URL 依赖主窗补 `?mode=classic`）。
- 五门 + eye_gate `--slug mb85-2026-12-21` + 重建 + 补证据；commit 到分支不 push；五段式回执（含旧探针受影响清单）。
