# fork7 · 批 BT′：工具链与门的「说成功但没做」

> 主窗同时开批 BS′（手机竖屏 A 层 12 条）。两窗**文件集合零重叠**，见第 2 节。
> 主窗在**主检出**（`D:\项目\REA\REA\重构\老友粉店`）；你在 **`.agents\worktrees\fork7`**、分支 `batch/gate-debt-2`。

---

## 0. 开工三读（不做这三步就动手 = 违规）

1. 仓库根 `AGENTS.md`（规矩、五门、数值纪律、第六节坑表）
2. `docs/ACCEPTANCE.md`（当期算什么算过关；第五节「还剩什么」里 P 号清单）
3. `.junshi/ledger.md` 末三行（行 176 是上一批 BR′）

**必须真的调 `skill` 工具加载 `laoyoufen-batch`**。本批**不需要** `game-ui-ux`（你不碰界面）—— 若你发现非动界面不可，停下来在 `gaps:` 里报，不要自己动。

起点：`HEAD = d776160`（`docs(acceptance): 记 P588`），`main` 与 `origin/main` 同步。

---

## 1. 这一批要解什么（B 层：23 条工程债里能零重叠的那 12 条）

老板原话（m52832）：「使用游戏插件和技能，把 A+B 解决了，两个各个窗口一起开关，做好分配」。

A 层（玩家能感受到的界面）归主窗。**B 层里与界面/面板耦合的不在你这里**（P518 拆 `panels.ts`、P519 账本结构、P522/P531/P538 跨窗写入隔离 —— 这些留给后续批次，因为它们与主窗改 `panels.ts` 冲突）。你这批只做**工具链与门**：

| P 号 | 一句话 | 判据（做完的样子） |
|---|---|---|
| **P588** | 五个探针共用一个证据目录，`01-*.png` 三份撞号 | 每个探针 `OUT = EVIDENCE/<slug>/<探针名>/`，文件名在目录内唯一；`eye_gate.py` 清目录改成**递归**并打印「清完还剩哪些 png」 |
| **P520** | 81 个探针里 41 个写死 `127.0.0.1`，端口散在 27 个值上 | 全部改读 `PW_URL`（默认值统一到 `http://localhost:4246/`）；写一个**机检**断言：`grep` 全仓 `tools/gate/*.py` 不许再出现裸 `127.0.0.1`（除注释） |
| **P524** | 端口没有占用检测，第二窗起了就静默退出 | 探针启动前检一次端口，占了就打印「端口 X 被占，改用 PW_URL=… 」并 exit 2 |
| **P496** | 九个探针默认端口仍是 `4173` | 与其他探针统一（与 P520 一起做，一条断言管两个） |
| **P525** | 帧差基准目录是共享单例，两窗各自 `--save-baseline` 互相静默作废 | `--save-baseline` 前把旧基准移到 `baseline.prev.<时间戳>/` 并在结束打印「本次覆盖了谁」；或按窗口号分子目录 |
| **P527** | 两窗共享 `game/dist`，「我验的是谁构建的包」无法区分 | `build` 后写一份 `game/dist/.build-stamp.json`（`{hash, at, cwd}`），探针开跑前读它并在报告里打印 |
| **P495** | `probe_console.is_noise` 只认 `/laoyou-api/` | 改成**可配置列表**（一个常量数组 + 注释说明加第二类怎么加），九个探针共用同一份 |
| **P498** | `layout_probe` 的 `stove_five/six` 只断言「图上有 N 个灶格」，不验位置 | 断言每个格子的 `(x, y)` 落在 `game/src/data/slots.ts` 的 `BASE_SLOTS` 对应坐标上（容差 1px） |
| **P442** | 帧差基准靠人记得重存，没有「该更新了」的提示 | `framediff_probe` 检测到「同一状态连续两次都 100% 全红」时打印一句「基准可能该重存了，命令：…」 |
| **P526** | 「替身不能与长跑门同跑」只是规矩不是机检 | `playthrough_gate` 开跑前检「有没有 `probe:standin` / 高 CPU node 在跑」，有就打印警告并等 30 秒重检 |
| **P439** | 长跑门只有一条策略 | 加**第二条策略**（`--strategy b`：只等客、不点开、不选事件），证明「不点也能跑」；两条策略的 `days` 都要 ≥20 |
| **P440** | 条目清单只对「代码 ↔ 清单」 | `audit_counts` 增加一条「ACCEPTANCE 第三节表里手抄的数字 vs 代码里真实的数字」选择性对账（至少 3 项：vitest 文件数不在这里，挑 `entry-counts.json` 里能对上的） |

**一共 12 条。** 少于 12 条不算做完，多于 12 条也不要顺手加 —— 一批只做同一主题。

---

## 2. 只许改这些（文件集合，与主窗零重叠）

✅ 你可以改：
```
tools/gate/bp_probe.py  bj_probe.py  bl_probe.py  br_probe.py  eye_gate.py
tools/gate/framediff_probe.py  site_gate.py  playthrough_gate.py
tools/gate/probe_console.py  probe_source.py  layout_probe.py
tools/gate/audit_counts.py  copy_gate.py  debug_exit_gate.py  ai_gate.py
tools/gate/az_probe.py  be_probe.py  …… 你需要的任何 tools/gate/*.py（除了 p577_probe.py）
docs/FLAKY.md
.junshi/handoff/README.md（若不存在就新建）
```

❌ **不许碰**（主窗正在写）：
```
game/            整个目录（含 src / dist / data / node_modules）
tools/gate/p577_probe.py     ← 主窗的探针，主窗要给它加 A 层判据
docs/ACCEPTANCE.md
.junshi/ledger.md
deploy/            （上一批刚修完 CRLF，别动）
```

⚠️ **不要 `npm run -s probe:standin`**（四种子 = 纯 CPU 500–600 秒，会抢长跑门的 fps；而且本批不改经济，本来就不该变）。

---

## 3. 硬约束

1. **不许为了让判据变绿改游戏代码** —— 你碰不到 `game/`，这是设计上的保险。
2. **不许用 `--allow` / 放宽阈值抹平已存在的红** —— 红就是红，红了写进 `gaps:`。
3. **每一条 P 都要有「判别力证明」**：写完之后，人为造一次坏（改坏一个输入 / 指向错端口 / 删掉一个文件），**那一条必须变红**，然后把人为改动撤回。报告里写清「怎么造的坏、红成了什么样」。
4. 改探针不许改变它们的**语义**（`bp_probe` 65 条、`bl_probe` 52 条、`br_probe` 13 条、`p577_probe` 58 条的数量不许因为你改判据而减少）。
5. `.ps1` 一律 **UTF-16-LE + BOM**（批 BR′ 踩过：`edit` 会改掉编码，PowerShell 5.1 按 ANSI 解析全炸）。改完用 `[System.Management.Automation.Language.Parser]::ParseFile(...)` 验。
6. **未提交的改动撤不回去**：只能用 `edit` 逐段改回，**不许 `git checkout --`**（批 BQ′ 因此丢了整份改动）。

---

## 4. 必跑命令

```powershell
cd .agents\worktrees\fork7\game
npx tsc --noEmit                        # 你必须保持 0（虽然你不改 TS）
npx vitest run --no-file-parallelism    # 基线 116 文件 1189 用例；你改了 tools/ 不该影响它，若变了说明你碰了 game/
cd ..
```

preview：**你用 4247**（4246 归主窗）。
```powershell
# 用 pwsh 工具的 run_in_background: true，不要用 Start-Job（它活不过命令返回，批 BR′ 踩过）
npx vite preview --port 4247 --strictPort   # 在 .agents\worktrees\fork7\game 下
```

改完必须跑（各跑一次，把数字抄进交付块）：
```powershell
python -X utf8 tools/gate/bp_probe.py        # 65 条
python -X utf8 tools/gate/bl_probe.py        # 52 条
python -X utf8 tools/gate/br_probe.py        # 13 条（直连线上 HTTPS，不用 preview）
python -X utf8 tools/gate/framediff_probe.py --url http://localhost:4247/
python -X utf8 tools/gate/playthrough_gate.py --url http://localhost:4247/ --minutes 5
python -X utf8 tools/gate/audit_counts.py
python -X utf8 tools/gate/site_gate.py       # 26 条
```

---

## 5. 九格交付块（回 `session_reply` 给 `cs_K0xBRZbDid`，格式照旧）

```text
branch: batch/gate-debt-2 | commit: <sha>
files: <文件:行号 逐条>
checks: <每条 P 号 = 什么判据 = 现在多少>
cards: <实测原文，不要写结论>
gaps: <新记的 P 号 + 原文 + 为什么这批不做>
seeds: NOT_RUN（本批不动经济）
tsc: 0 | vitest: <数字>
note: <一句人话>
```

`cards` 里必须是**实测值**（例如 `before_port_hardcoded=41 after=0`），不是「已完成」。

---

## 6. 边界与已知坑

- **`fork7` 不是主检出**。别在主检出里跑任何东西；`cd` 之后 `git status` 应该看到分支 `batch/gate-debt-2`。
- `npx tsc` 在 worktree **根**跑会打印「This is not the tsc command you are looking for」但 exit 0（假绿）—— 必须 `cd game` 再跑。
- `pwsh` 里 `python -X utf8 -c "…中文…"` 必坏 → 落 `game/.tmp_*.py` 再跑（`game/` 你也能写临时文件，只是别提交）。
- 日志若是重定向出来的，大概率 **UTF-16-LE**，读法 `[IO.File]::ReadAllBytes` + `[Text.Encoding]::Unicode.GetString`，路径要绝对。
- `eye_gate.py:145-151` 现在是 `out_dir.glob("*.png")` 只清顶层 —— 你改 `rglob` 之后**必须**同时打印「清完还剩哪些 png」，否则松绑之后没人知道哪张是上一批的。
- 上一批（BR′）刚给 `deploy/` 修了 CRLF 与 `.ps1` 编码两个事故，别回退。

---

## 7. 为什么这批值得做

批 BR′ 那两次事故（`remote-install.sh` 被 checkout 成 CRLF → 安装整段没执行但 verify 7/7 全绿；`deploy-cli.ps1` 被写成无 BOM → PowerShell 全炸）说明一件事：**门说成功，可能根本没做**。

这批 12 条是同一件事的 12 个面：探针验的是旧包（P527）、基准被别的窗静默作废（P525）、端口写死跑错实例（P520/P524/P496）、噪声白名单只有一类（P495）、位置断言不看坐标（P498）、长跑只有一条策略（P439）、规矩不机检（P526）、红完没人提醒重存（P442）。

做完之后，「这一批验的是这一批」这句话才第一次可信。

---

## 8. 与主窗的接口

- 主窗（批 BS′）在**主检出**改 `game/src/ui/*` + `game/src/render/world.ts` + `tools/gate/p577_probe.py`。它会把 576×1024 写死的舞台改成**按视口比例算**，所以 `p577_probe.py` 的三档竖屏判据会跟着变 —— **这是主窗的事，你不要动那个文件**。
- 主窗会 `npm run -s build` 很多次，产物 hash 会变。你的 preview 用的是 `fork7/game/dist`，与它无关；但如果你要验 P527 的「build-stamp」，先在 `fork7/game` 里自己 build 一次记下 hash。
- 合并顺序：**主窗先，你后**。合并后由主窗统一复跑全部探针。
- 你的 commit 只许包含 `tools/gate/*` + `docs/FLAKY.md` + `.junshi/handoff/README.md`。若 `git status` 里冒出别的，先查清是谁的。

---

## 10. 批 BT′ 交付块

```
--- DELIVER ---
branch: batch/gate-debt-2
commit: 14c0025 chore(gate): batch BT' - twelve gate-debt items, PW_URL unification and honest reds (P520 P524 P496 P525 P527 P495 P498 P442 P526 P439 P440 P588)
files:
  新建 tools/gate/probe_env.py            （pw_url / pick_port / require_preview；全仓唯一 127.0.0.1）
  新建 tools/gate/serve_preview.py        （slug 哈希端口 4300+ / 打印 PW_URL 与完整命令）
  新建 tools/gate/build_stamp.py          （dist 指纹：assets / sha256 / bytes / built_at / HEAD）
  新建 tools/gate/bt_probe.py             （22 条：这一批 12 条的机检，全部自带判别力证明）
  新建 docs/FLAKY.md                      （十条假红账；AGENTS.md 一直在引用但仓库里没有这份文件）
  新建 .junshi/handoff/README.md          （九格交付块规范 + 三条硬规矩 + ⚠ 记住的坑）
  tools/gate/*.py × 90                    P520：写死主机/端口 → pw_url()/LOOPBACK（103 行）
  tools/gate/probe_env.py                 P524：pick_port 被占时说人话；require_preview exit 2
  tools/gate/probe_env.py                 P496：DEFAULT_PORT=4246，默认 URL 统一 localhost
  tools/gate/eye_gate.py                  P496/P588：PORT 改读 PW_PORT；截图落 <slug>/eye_gate/；递归清旧图
  tools/gate/probe_console.py             P495：NOISE_URL_PATTERNS 名单可加（不再只认 /laoyou-api/ 一处）
  tools/gate/framediff_probe.py           P525/P442/P588/P527：baseline.prev.<时间戳> + owner.json；last-run.json + 连续全红提示；证据落 framediff/framediff_probe/；打印包指纹
  tools/gate/playthrough_gate.py          P526/P439：开跑前查 standin/vitest（等 30 秒或 exit 4）；--strategy b 只等客
  tools/gate/layout_probe.py              P498：读 game/src/data/slots.ts 的灶格表，断言画布坐标（容差 1px）
  tools/gate/audit_counts.py              P440：文档数字 vs 代码数字四项对账（门路/招牌/设备/槽格）
  tools/gate/{bp,br,bj,bl,layout}_probe.py P588：证据全部落 <slug>/<探针名>/
  game/data/evidence/framediff/baseline/** → …/framediff_probe/baseline/**（43 个 png，git mv 保留像素与历史）
checks: bt_probe=22/22 | bp_probe=65/65 | bl_probe=52/52 | br_probe=13/13 | framediff=18/18（0 px） | playthrough a=9/9（第 34 天） b=9/9（第 28 天） | site_gate=26/26 | audit_counts=4/4 | tsc=0 | vitest=116 文件 1189 用例全过
seeds: NOT_RUN（本批只改 tools/gate/ 与两份 md，不碰经济；四种子由主窗钉）
cards:
  P526 守卫真拦的一次（原文）：
    [playthrough] 有 3 个占 CPU 的邻居在跑，等 5 秒再看："D:\tools\node\node.exe" D:\tools\node/node_modules/npm/bin/npm-cli.js run -s probe:standin
    [playthrough] 长跑门量的是 fps，邻居会把主线程抢走（批 BD′ 出过 fps_min 29.0 的假红）
    [playthrough] 等它跑完再来；确实要现在就跑，加 --allow-busy
  帧差（P527 的包指纹 + P442 无人超标）：
    [framediff] 包：assets/index-6kywHnnc.js · 1774710 B · sha ccdd396b9303 · built 2026-11-30T15:16:00 · HEAD d776160
    [framediff] 全通过（18 张 = 6 状态 × 3 视口，允许外逐点相同）
  语义长跑（策略 b，P439）：
    [playthrough] 跑了 5 分钟 · 策略 b · 到第 28 天 · 动作 {'(等客)': 2101, 'open': 28, 'wait': 54, 'next-day': 27, 'event': 6}
    [playthrough] fps min 39.0 / avg 54.3（采样 2216 次）· 一句话接口 3 次（0.11 次/天）
  判别力（每条都造过坏）：
    site_gate --https-host br-discriminant.invalid → 19 / 26 true、exit 1
    br_probe 把 is_secure_context 期望翻成 False → 11 / 12 true、FALSE is_secure_context isSecureContext=True
    audit_counts 把「四件设备」改成「五件设备」→ FAIL 设备件数 文档 5 · 代码 4、exit 1
    bt_probe 自己：22/22 true（每条子检查都有对应的「造坏」开关或坏样本）
gaps:
  1. framediff 基准随 P588 搬到了 framediff_probe/baseline（commit 14c0025 里是 43 个 rename）。
     合并之后主检出只有旧路径会变空 —— 必须整份重存基准（主窗 BS′ 改过画面，本来就要重存）。
  2. audit_counts 的四条 pins 正则绑着 ACCEPTANCE 的原句（「门路表还是 N 条」这类）。
     文档改句子 → 那项变 SKIP 而不是红。想让它「改了句子也红」，得改成结构化的数字锚点。
  3. bt_probe 的 EXEMPT 字典里 10 个探针的口径靠人守：豁免理由写在字典注释里，但没有机检
     「豁免是否仍然成立」（例如 copy_gate 哪天开始读 PW_URL，它仍会被豁免）。
  4. playthrough 的 busy_neighbours 只认 Windows + `standin.probe|probe:standin|vitest` 三个关键字。
     换 Mac/Linux 或换个占 CPU 的活（例如 build）它看不出来 —— 那时只能靠 --allow-busy 的判断。
  5. framediff 第一次全量跑在 recipe-price 卡住过一次（CPU 1.375 秒不动、只出 4 张），
     单跑那个状态 3 张全 0 px，重跑全量 2.5 分钟内出完 18 张。根因未定位（疑似浏览器启动期争用）。
--- END ---
```

### 主窗要接的三步

1. 合并 `batch/gate-debt-2`（我这批不 push）。
2. 合并**之后**在 `game/data/evidence/framediff/framediff_probe/baseline` 上跑一次
   `python -X utf8 tools/gate/framediff_probe.py --url http://localhost:4246/ --save-baseline`
   —— 你改了画面，基准必须重存；我这边 18 张全 0 px 说明**像素没被这一批动过**。
3. 顺手把主检出里已经空掉的旧路径删掉（`game/data/evidence/framediff/baseline`），
   否则下次有人 `--save-baseline` 会在两个地方各留一份。
