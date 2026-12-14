# 任务书 · 副窗1（fork51）· 批 MB41′ · P1109 帧差门补两屏

> 状态：**可开工**（主窗已发开工令）。一行摘要：帧差门只截 `.pane[data-pane='shop']` 一类「钉死快照」，于是**账本页月报与打烊单改了它照样报 0 px** —— 把这两屏纳入镜头，并证明它真能红。
> 上批（MB38′）已合入 main（`a9232770`），你的批提交 `2ff587ab` 在 origin 里；本批从 `origin/main` = **`9567af0e`** 切新分支。

## 〇、开工自检（三步，回报三行）

```
pwd            # D:\项目\REA\REA\重构\老友粉店\.agents\worktrees\fork51
git fetch
git switch -c batch/mb41-framecover origin/main
git status -sb && git log --oneline -1
```
`pwd` 不是 fork51 就停，回报「树不对」。树里若有上批未清的 `.tmp_*`，先删。

## 一、为什么做这条（P1109 原文）

- 上批 MB38′ 改了两处界面（账本页月报插五行、打烊单营业额旁注），**帧差门 24/24 · 0 px、没重存基准**。
- 原因：`tools/gate/framediff_probe.py` 的 `STATES` 只有 7 个（`setup / shop / closing / closing-wait / closing-queue / recipe / recipe-price / recipe-score`），**账本页与「有零售的打烊单」都不在里面**。
- 后果：只要改动落在这两屏，帧差门这一列**没有判别力**，不能当「界面没被改坏」的证据（这是你自己回执里点出来的）。

## 二、范围（只许动这三样）

| 文件 | 允许改什么 |
| --- | --- |
| `tools/gate/framediff_probe.py` | 给 `STATES` 增两条状态；必要的辅助函数；`PANE_OF` 增映射（若整页截图则不加） |
| `game/data/evidence/framediff-*/baseline/`（新子目录） | 只为**新增的两条状态**落基准 |
| `docs/批MB41-帧差补两屏-2026-12-14.md`（新建） | 现象 / 做法 / 判据 / 探针清单 / 新缺口 / 复现命令 |

**不许动**：`game/src/**` 一个字节（本批是验证层的活，动了就要重跑全门且四种子会变）、既有 7 条状态的选择器与脚本、既有基线子目录（一条都不许重存）、`docs/ACCEPTANCE.md`、`.junshi/ledger.md`。

## 三、两条新状态怎么做

### 3.1 `ledger`（账本页 · 有月报 + 账外五行）

- 用 `window.__laoyou.state` 注入：`s.months` push **两条** `MonthRecord`（一条当期口径、一条**缺 `offBook` 的老记录**，用来把「老档画 —、不画 ¥0」也钉进画面），每条给齐 `month/year/revenue/customers/satisfaction/profit/rivalGift/rent/branchCost/upkeep` 与 `offBook` 五项（`retailNet/packNet/contestPrize/eventGift/returnGift`）。
- 进页方式照现有 `enter_and_pin()` 的范式（`document.querySelector('[data-tab2="ledger"]')?.click()`），**不能用 `page.click` 判成功**（P1 批教训：`page.click` 会被遮挡层骗过）。
- 截图选择器：`.pane[data-pane='ledger']`；只截那一屏，别整页（整页会把底栏与接续码带进来，那两格是夹具不是画面）。
- 若 `renderLedger` 的缓存键不吃 `s.months.push()`（面板按 key 缓存），**注入后必须 `__laoyou.refresh()`**（`capture()` 已统一刷一次，别自己再刷第二遍，那条判据 `refresh_once` 会红）。

### 3.2 `closing-retail`（打烊单 · 今天有零售）

- `s.phase = "closing"`，`s.dayReport` 里给 `retailNet > 0`（其余字段照现有 `closing` 状态的脚本，**直接复用**，别另写一套）。
- 选择器同 `closing` 状态用的那个（`.daybox` 或既有 `.pane[data-pane='closing']`），**沿用现成的**，不要新造。
- 判据要求：截图里必须能看到「营业额 … （含零售 ¥X）」那一行 —— 若看不到，说明 `dayRevenueNote` 的节点没进镜头，改选择器而不是改产品。

### 3.3 两条状态共同的硬要求

- **确定性**：注入完连跑两次 `--only ledger --save-baseline` 与不存基线复跑，读数必须逐格相同；任何 `Date.now()` 派生值（名字、接续码）走既有 `SEED_PIN` + `PIN`。
- **`own` 字段**：现有 `State.own` 声明的两格（`gradeLevel`/`cash`）照抄机制，**别把 `cash` 写进 `PIN`**（P562 判据：一屏多少钱只能有一种说法）。
- **`--only` 支持**：`--only ledger,closing-retail --save-baseline` 必须只写这两条子目录，**既有 7 条基线一个字节不动**（`stale_states()` 与 `owner.json` 会检查这件事）。

## 四、判据（全部要真跑，缺一条不算完）

| # | 判据 | 怎么判 |
| --- | --- | --- |
| F1 | 两条新状态各自 5 个视口都拍出来 | `--only ledger,closing-retail --save-baseline` 输出行数 = 2 × 视口数，`exit 0` |
| F2 | 复跑零差 | 存完再跑一次（不存基线）`0 px`，且 `PIN` 逐格对上 |
| F3 | **判别力**（最关键） | 把 `ledger` 那一屏的一处文案临时改坏（例如把「账外五笔」改成「账外六笔」）重建 → 必须红且红在新增状态；改回 → 绿。把红样与绿样两次输出贴回执 |
| F4 | 老档那格 | 老记录（无 `offBook`）那行画「—」，**画面里不出现 `¥0`**；这条要能从 `ledger` 基准图的读数里说出来 |
| F5 | 既有 7 条不受影响 | `--only setup,shop,closing,closing-wait,closing-queue,recipe,recipe-price,recipe-score` 复跑 `0 px`、没重存 |
| F6 | 建树 | 探针/脚本里若写期望分支，走 `LAOYOU_EXPECT_BRANCH` env > `git` > SKIP 三档（**不许写死 `batch/mb41-framecover`**，P1076） |
| F7 | 只读干净 | `git status -sb` 只许出现上面范围表里的东西；`game/src/**` diff 必须是 0 |

## 五、服务器与坑（照抄，别自己摸）

- preview：`npx vite preview --port 4247 --strictPort`（**只听 IPv6**，URL 写 `http://localhost:4247/`）。
- 跑一次前先确认 4247 只有**一个**监听者（`Get-NetTCPConnection -State Listen`），两个会撞。
- 后台跑长任务一律「自设超时 + `Tee-Object` 落日志 + 看证据目录 mtime 前进」，**不许只靠 `job_output` 读流**（P1056）。
- 改文件只走编辑工具；`Set-Content -Encoding utf8` 会加 BOM，`Get-Content | -replace | Set-Content` 会把中文写坏。
- `--save-baseline` 会把整套基准复制到 `baseline.prev.<时间戳>` 再就地覆盖；你这次只覆盖新状态，**备份必须是唯一一份**，别连存两次。

## 六、交付物

1. `tools/gate/framediff_probe.py` 改动（含注释写清为什么这两屏以前没进镜头）。
2. 两条新状态的基准图（`ledger/<w>x<h>.png`、`closing-retail/<w>x<h>.png`）。
3. `docs/批MB41-帧差补两屏-2026-12-14.md`（六节：现象 / 做法 / 判据 F1–F7 / 探针清单 / 新缺口从 **P1110** 起 / 复现命令）。
4. 回执五段：这批做了什么 → 一句话是什么 → 数字怎么动（应为 0，四种子不改、`game/src` 零改动）→ 探针多少（F1–F7 逐条）→ 还剩什么 + **我不放心哪条读数**。

## 七、不做（写进回执的 not_doing）

- 不动 `game/src/**`、不跑 `probe:standin`（本批不该影响四种子；跑了也别拿来当证据）。
- 不 commit / 不 push / 不 build 产品包 / 不跑 eye·ai·playthrough / 不 deploy。
- 不重存既有 7 条基线（真要动，先回报理由，由主窗决定）。
- 不 session_create、不改 `docs/ACCEPTANCE.md`、不改账本。
