# 批 MB13′ 交付九格（次窗 · P820）

> worktree `D:\项目\REA\REA\重构\老友粉店\.agents\worktrees\fork34` · 分支 `batch/flake-determinism` · 起点 `4053e6c`
> **未 commit、未 push**（任务书红线）；改动全在工作区，`game/src/**` 一个文件都没动。
> 探针：`python -X utf8 tools\gate\mb13b_probe.py --url http://localhost:4246/` → **12/12 true**（22–24 s）
> 文档：`docs/帧差可重复MB13′-2026-12-07.md`

## 一、一句话结论

**复现了，也定位了：不是字体、不是动画、不是截图时机 —— 是夹具里混进了 `Date.now()`。** 开页时用它做种子随机生成五个店名，只要有一个名字长到换行，`.namechips` 就从 58 px 涨到 90 px，把 `flex:1 1 auto` 的 `.sitegrid` 挤矮 32 px（286.13 → 254.13），元素截图就从 313×287 变成 313×255，门报「尺寸变了」。改前 20 次红 3 次（第 5/13/15，命中率 15%），改后 20 次全 0 px、全量 3 次 72 张全 0。

## 二、改了哪几行（`tools/gate/framediff_probe.py`，+157 / −3）

```python
# :104-105  常量区（INSERTIONS 的主体，带 22 行注释写清症状与诊断四步）
SEED_PIN_MS = 1765000000000
SEED_PIN = "Date.now = () => %d;" % SEED_PIN_MS

# :107  SETTLE_CSS —— 用 paused 不用 animation:none（后者会抹掉 animation-fill-mode 终态）
SETTLE_CSS = "*,*::before,*::after{animation-play-state:paused!important;transition:none!important;caret-color:transparent!important}"

# :524  新函数：fonts.ready → 双 rAF → 布局签名 w|h|x|y|scrollHeight → 连续两次相同才算稳（≤40 轮）
def settle(page, selector: str | None, timeout_ms: int = 4000) -> dict:

# :616  必须在 new_page() 之前 —— 晚一步模块已经读过时间了
ctx.add_init_script(SEED_PIN)
page = ctx.new_page()

# :681  截图前先静定，结果进 settle_rows
settle_row.update(settle(page, st.selector))

# :790  :822  只为判别力留的两个后门 + 一行夹具读数
ap.add_argument("--no-seed-pin", action="store_true", …)
ap.add_argument("--no-settle",   action="store_true", …)
```

新增文件：`game/tools/mb13b.test.ts`（6 例）、`tools/gate/mb13b_probe.py`（12 条）、本文件、`docs/帧差可重复MB13′-2026-12-07.md`、证据 `game/data/evidence/mb13b-2026-12-07/`（252 文件 / 1.7 MB：三批截图 + `*.log` + `before/after/noseed-runs.json` + `full-runs.json` + `diag/` + `settle-live.json` + `mb13b_probe/`）。

`git status`（去掉我的证据目录后）：
```
 M tools/gate/framediff_probe.py
?? .junshi/handoff/fork34.md          ← 任务书（不在 git 里，从主检出拷来）
?? .junshi/handoff/fork34-DELIVER.md  ← 本文件
?? docs/帧差可重复MB13′-2026-12-07.md
?? game/tools/mb13b.test.ts
?? tools/gate/mb13b_probe.py
```

## 三、20 次原始读数（量具读数，不重算）

改前（`--tag before`，证据 `flake/before-runs.json`）：

| 次 | 1 | 2 | 3 | 4 | **5** | 6 | 7 | 8 | 9 | 10 | 11 | 12 | **13** | 14 | **15** | 16 | 17 | 18 | 19 | 20 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| outside | 0 | 0 | 0 | 0 | **-1** | 0 | 0 | 0 | 0 | 0 | 0 | 0 | **-1** | 0 | **-1** | 0 | 0 | 0 | 0 | 0 |

- 三条红全部 `FAIL setup/375x667.png: 尺寸变了 (313, 287) → (313, 255)`；768/1440 两张一直绿。
- 单次 13.5–16.4 s，合计 283 s。

改后（`--tag after`）：**20 次 outside 全 0，红 0 次**，单次 13.8–18.7 s，合计 289 s。

## 四、全量 3 次（24 张逐张）

`full/full-runs.json`：3 次 × 24 张 = **72 张，非零 0，不稳 0**，rc 全 0；耗时 120.9 / 116.8 / 118.2 s（比改前的 ~96 s 多约 25 s，来自 `settle()` 的 1.3 s/张 → 记 P831）。

## 五、两条判别力（注入前 / 注入后 / 还原后）

| # | 注入 | 读数 |
| --- | --- | --- |
| 1（统计型） | `--no-seed-pin`（把种子钉死拿掉） | 20 次 **红 4 次（第 1/17/18/19）**，全部 `尺寸变了`；还原（带钉）20 次 **0 红** |
| 2（确定型） | 五个 `.namechips` 文字全改成「中山路口老友粉旗舰店」 | `.sitegrid` **286.12 → 190.12**（矮 96）· `.namechips` **58 → 154** · 元素截图 **191 px vs 基准 287 px** ⇒ 门必判红 |
| 3（确定型） | 注入每 30 ms 变高的 `#mb13-moving` | `settle()` **stable=False（rounds 40）**；撤掉后 **stable=True（rounds 2）** |

> 判别力 1 每次取样只 15% 命中，所以我在 **20 次**里取（4 次红）；判别力 2/3 是确定型，每次跑都红，不受取样次数影响。

## 六、`mb13b_probe` 名单（12 条，12/12 true）

`source_seed_pin_before_page` · `source_settle_three_parts` · `source_settle_before_shot` · `source_flags_wired` · `no_product_code_touched` · `flake_before_reproduced` · `flake_after_green` · `full_after_green` · `live_setup_green` · `struct_tests_green`（6 passed）· `d_long_name_shrinks_grid` · `d_settle_catches_moving`

关键 detail：`add_init_script` 第 16191 字符 < `new_page` 第 16237 字符；`settle` 第 18955 字符 < `screenshot` 第 19229 字符；`git diff` 里 `game/src/` 下面 **0** 个文件。

## 七、新缺口（P828 起）

| 号 | 是什么 | 判据 | 为什么现在不做 |
| --- | --- | --- | --- |
| P828 | `unstable` 只写报告、没做成判红：真抖了但像素恰好一样时门仍然绿 | `unstable` 非空即失败 | 要先定「允许抖几轮」，否则慢机器全判红 |
| P829 | 只钉了 `Date.now`；`game/src/main.ts:116` 的 `newPlayerId()` 还有一次 `Math.random()` | `src/**` 的 `Math.random(` 只剩 `sim/rng.ts` 注释那一处 | 现在 playerId 不上画面，20 次逐像素相同 |
| P830 | `SEED_PIN_MS` 是「与现有基准同一行数」挑出的偶然值，换基准/换字号后可能落到 90 px ⇒ 全红但红的不算回归 | 提供 `--repin` 并在文档点名重存流程 | 需要动 CLI 语义 |
| P831 | `settle()` 1.3 s/张，全量从 ~96 s 涨到 ~120 s | 只对声明 `settle: true` 的状态跑 | 24 s 还不值得拆 |
| P832 | 20 次实验串行（每次新建浏览器）≈5 分钟；并行会抢 CPU 让 settle 更慢 | `--jobs 2` 且 20 次读数不变 | 本批先要稳，速度是后话 |
| P833 | `--no-settle` 在本机**注不出红**（32 px 真因不是 settle）⇒ 这开关只自证 `settle()` 本身 | 拿一个真会抖的状态证明不带 settle 会红 | 八状态里没有这种状态，硬造等于改产品代码 |

## 八、最容易被合并冲回去的一处

`SEED_PIN` / `SEED_PIN_MS` 与那行 `ctx.add_init_script(SEED_PIN)`。它长得像「测试凑数值」，注释又长，最容易被「清理注释 + 简化上下文创建」的人删掉；删了**门不会立刻红**（15% 命中），要等下一次全量偶发红才发现。守它的是 `game/tools/mb13b.test.ts` 第 1、2 例（`add_init_script` 必须在 `new_page()` 之前 + 常量形状与注释里的历史读数），只要这两例还在，删的人会立刻看到 CI 红。
第二名是 `settle()` 里的 `animation-play-state: paused`（会被「`animation: none` 更彻底」的人改掉），测试第 3 例钉住它。

## 九、我自己没通过的事（如实）

1. **`--no-settle` 判别力注不出红**。我原本计划用它证明「去掉静定纪律，门就会红」，但本机八状态里没有任何一个靠动画抖动（真因是 32 px 布局差），所以 `--no-settle` 跑出来仍然全 0 px。这条开关目前只能自证 `settle()` 本身（判别力 3 就是干这个的），**不能**证明门依赖它 —— 记 P833。
2. **第一次写 D2 判别力写错了对象**：我拿 `.sitegrid`（`flex:1 1 auto` 的弹性项）当「会动的元素」，写死 `style.height` 也被 flex 算法拉回容器高度，`settle()` 误判 `stable=True rounds=2`，判据当场红（11/12）。改成注入自己的 `#mb13-moving` 绝对定位小方块后才真红（`rounds 40`）。这条坑已写进探针注释与文档。
3. **`--extra` 参数写法**：`argparse` 的 `nargs="*"` 会把裸 `--no-seed-pin` 当未知选项（exit 2），必须写 `--extra=--no-seed-pin`。第一次跑就栽在这，浪费了约 5 分钟。
4. **证据目录里有 252 个文件 / 1.7 MB**（三批各 20×3 张截图 + 日志）。我没删，因为它们是「红过 / 绿了」的唯一原始凭据；但合并时如果嫌重，只保留 `*-runs.json` + `flake/before-05/-13/-15-375x667.png` 三张红图即可。
5. **`framediff_probe.py` 有 4 个 tracked 证据 JSON（`fonts.json`/`pin.json`/`last-run.json`/`framediff-report.json`）与 `shots/` 会被每次运行改写/清空**；我用 `git checkout -- game/data/evidence/framediff/` 把它们还原成 HEAD，避免把「跑过的痕迹」混进别人的合并 diff。这一点也值得写进 P828 那个「门的自产物算不算交付物」的讨论里。
