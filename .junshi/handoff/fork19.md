# 任务书 · fork19 / 批 IB′（-2 窗）：回礼当场就能看见（P657 + P658）

> 你是这个仓库的第二个窗口。**读完这一页再动手**，不要凭印象改。主窗（我）在同一时间改**另一批文件**，文件所有权写在第四节，越界就会合并冲突。

## 一、开工三读（不读就动手 = 违规）

1. `AGENTS.md`（仓库根）：技能表、五门、数值纪律、这台机器的坑。
2. `docs/ACCEPTANCE.md`：**第五节「还剩什么」第 44、45 条**就是你这批要解的两条（P657 / P658）。
3. `.junshi/ledger.md` 最后三条（行 186 / 187 / 188），看清上一批（HA′ + HB′）做了什么、新记了哪些 P###。

另外读这三份，里面是这一片的现场：
- `docs/回礼那句HA′-2026-12-02.md`（上一批主窗干的：回礼那句接上了，但只在打烊单出现）
- `docs/设置可达性HB′-2026-12-02.md`（上一批 -2 窗干的：设置面板）
- `game/src/ui/prefs.ts` / `game/src/ui/hud.ts` 里 `renderPrefs` 那一段（你要用的「设置里加一行」的现成写法）

## 二、这一批要解什么

### P657 · 回礼只在日结单出现，白天看不到

原文（ACCEPTANCE 第 44 条）：
> `flow.giftTodayYuan` 已逐笔累加，但只有打烊那一刻才念出来；白天收到回礼只能从现金变化里猜。
> 判据：有人回礼的那一分钟，底栏或店铺页出现一次**不打断操作**的读点（如「熟客回礼 +¥22」）。

### P658 · `flow.lastGift` 是死字段

原文（第 45 条）：
> 注释写「HUD 读完即消费」，全仓无人读、也无人清。判据：要么接上 UI 并消费（读完清空），要么连注释一起删。

**P657 与 P658 是一件事的两半**：接上 UI 的那个人顺手就能把 `lastGift` 变成「待播的读点」，读完清空 —— 两条一起解，别只解一半。

## 三、判据（先写下来，再动手）

做完之后，下列判据必须从「做不到」变成「能证明」：

1. **有人回礼的那一分钟**，界面上出现一次读点（底栏一行 / 店铺页一行 / 现有 `.toast` 容器），文字含「回礼」与金额，**不打断任何操作**（不弹模态、不抢焦点、不暂停时钟）。
2. **同一次回礼只念一次**：读点出现后 `flow.lastGift` 被清空（`undefined` 或空串），下一帧不再重复。
3. **两条回礼连着来**（同一分钟两位熟客）：金额相加或按最近一条念 —— 你在文档里写清选了哪种、为什么。
4. **老存档兼容**：`lastGift` 缺字段照常开局（`normalize`/`load` 不许炸）。
5. **不产数字**：这个读点只念 `cash` 真加了多少，不许自己算/预估行情。
6. **四种子逐位不变**：只改界面与「读一次就清」的字段，不许碰任何经济量。基线：
   `[1] ¥144,863 / 266.5 碗 / 29% / 期末 ¥373,585`、`[2] ¥139,036 / 247.7 / 29% / ¥553,492`、
   `[3] ¥150,944 / 262.3 / 29% / ¥545,995`、`[4] ¥102,917 / 210.9 / 35% / ¥438,065`
   （均值 ¥134,440 · 247.1 碗 · 30.5% · ¥477,784）。

## 四、文件所有权（**越界即冲突**）

**你可以改/新建：**

| 路径 | 用来干什么 |
| --- | --- |
| `game/src/ui/hud.ts` | 只动「回礼读点」相关的一小段（加一个小函数 + 在 `render` 里调一次）。**不许动 `renderPrefs` / `commitPrefs` / 设置弹窗那一段**（那是上一批的，已经稳了） |
| `game/src/sim/customer.ts` | 只许动回礼那一小段（`flow.lastGift` 的写法），不许动别的分支 |
| `game/src/ui/hud.ts` 里的 toast 调用点 | 复用现成的 `.toast` 机制，**不要新建 CSS 文件** |
| `game/src/ui/dayNote.ts` | 只在必要处动（打烊单已经不缺回礼句了，尽量别碰） |
| `tools/gate/ib_probe.py` | **新建**，你这批的探针 |
| `docs/回礼当场IB′-2026-12-03.md` | **新建**，你这批的文档 |

**绝对不许碰：**

- `game/src/ui/hud.css`（**我在改**，`.dayfoot` / `.dhint` 那一块）
- `tools/gate/framediff_probe.py`（**我在改**，`closing` 夹具补 `cash`）
- `tools/gate/ia_probe.py`（**我新建的**）
- `game/src/sim/state.ts` 里 `DayRecord` / `endDay` / `recordDay` 三块（**我在动**；`FlowState.lastGift` 的注释你可以改，但那三块不许动）
- `game/src/data/**`（对话池 `talk.ts` 是上一批的，这一批不需要新词）
- `docs/ACCEPTANCE.md`、`.junshi/ledger.md`、`deploy/**`、`game/src/main.ts`、任何既有探针（`gc_probe` / `hb_probe` / `settings_probe` 等）

## 五、必跑命令（跑完把数字贴进 DELIVER）

```powershell
cd .agents\worktrees\fork19\game
npx tsc --noEmit                                  # 必须 0
npx vitest run --no-file-parallelism              # 现在是 129 文件 1298 用例，你只会往上加
npx vitest run src/ui/hud.test.ts                 # 你要用的现成用例，先跑一遍看写法
npm run -s build                                  # 必须过
cd ..
python -X utf8 tools/gate/ib_probe.py             # 你的探针，必须全 true
```

preview 用 **4247**（**别用 4246**，那是我的）：

```powershell
cd .agents\worktrees\fork19\game; npx vite preview --port 4247 --strictPort
```

## 六、`ib_probe.py` 至少要有这些判据

| 判据 | 管什么 |
| --- | --- |
| `readout_exists` | 源码里能找到那个读点（文案含「回礼」+ 金额） |
| `readout_clears` | 读一次后 `flow.lastGift` 被清空 |
| `no_modal` | 读点不新建模态（`classList` 里不含 `modal`），不抢焦点（`document.activeElement` 不变） |
| `clock_not_paused` | 读点出现前后 `flow.minuteOfDay` 继续走（不暂停） |
| `old_save_ok` | `loadGame(JSON.stringify(无 lastGift 的老档))` 不抛 |
| `no_econ_touch` | 经济常量指纹：`balance.ts` 的 `queueMax: 12` / `patienceScale: 1.5`、`market.ts` 的 `MARKET_CHANCE = 0.34` / `MARKET_CAP = 0.35` |
| `discriminative_*` | **至少两条判别力**：把读点摘掉 ⇒ 必红；把清空摘掉 ⇒ 必红 |
| `only_own_files` | 本批 commit 只碰第四节白名单里的文件 |

**探针必须自己也被证明会红**（本仓纪律：判据自己也要被证明会红，否则它只是另一种「看起来在管」）。

## 七、DELIVER（照这九格回）

```
branch: batch/gift-live     commit: <sha>
files:    <逐行列出改了什么，每行一句为什么>
checks:   tsc=0 | vitest=<文件数> 文件 <用例数> 用例 | build=<产物名> <字节> | ib_probe=<通过数>/<总数>
seeds:    四行逐位对比（必须与第四节基线一字不差）
readout:  读点长什么样（原文一句话）· 出现在哪儿 · 同分钟两次回礼怎么处理
clear:    清空逻辑写在哪一行 · 什么条件下不清
old_save: 老档实测结果
gaps:     新缺口 P669 起（主窗已占 P667 / P668），每条带「判据 / 为什么现在不做」
```

## 八、坑（这台机器上踩过的）

1. **`game/src/ui/hud.ts` 是 LF，`game/src/sim/customer.ts` 与 `game/src/sim/state.ts` 是 CRLF** —— 用 `edit` 工具改，别用 python 拼 `\n` 去匹配 CRLF 文件（会 0 命中）。
2. **PowerShell 里 `python -X utf8 -c "…中文…"` 必坏**，heredoc 也坏 ⇒ 脚本落 `game/.tmp_*.py` 再用 `python -X utf8` 跑。
3. **`Set-Content -Encoding utf8` 会加 BOM** ⇒ 一律用 `edit`/`write` 工具。
4. **`npx vite preview` 只听 IPv6** ⇒ URL 写 `http://localhost:4247/`。
5. **别跑 `npm run -s probe:standin`**（我在跑四种子，两个一起跑会把机器抢爆、fps 门会假红）。
6. **别跑 `framediff_probe --save-baseline`**（基准由我统一重存）。
7. **改了 `state` 的新字段就同步 `renderX` 的缓存键**（本仓踩过 13 次，界面不重画）。
8. **每 30 分钟必须落盘一次**（`git commit` 到 `batch/gift-live`），上一批 -2 窗 55 分钟零落盘被收回了任务。

## 九、为什么值得做

回礼是这个游戏里**唯一一笔「不是你赚的、是熟客给的」钱**。上一批把它接进了打烊单 —— 但玩家白天在忙，打烊那一刻才看到「原来有人给过我钱」，等于**钱到账时没有反馈**。反馈缺一环，玩家就学不会「对熟客好是有回报的」这件事，整条人情线（`addFavorFree` / 回礼 / 熟客）就只剩数字。

做完之后玩家会说的一句话是：「刚才那碗端过去，老陈塞了我二十块。」—— 这一句，就是这一批的全部目的。

---

## 十、DELIVER（批 IB′ 交付回执 · 2026-12-03）

```
branch: batch/gift-live     commit: e67c262（代码 + 探针）/ 文档 commit 见下
files:
  game/src/sim/customer.ts:767-775  —— 同一分钟两笔回礼并成一条（`；` 连接、60 字封顶）；原写法后一笔盖掉前一笔
  tools/gate/ib_probe.py            —— 新建，20 条判据（源码 7 + 运行时 13），含 1 条运行时判别力
  game/data/evidence/ib-2026-12-03/ib_probe/{01-gift-toast,02-merge-two,03-old-save}.png + probe.json
  docs/回礼当场IB′-2026-12-03.md    —— 本批文档（开罗取证 / 前提纠正 / 判据 / 缺口 / 复现）
  （game/src/ui/hud.ts 最终 git diff 为空 —— 第一版加了读点，查明前提后撤掉，理由见文档 3.3）
checks:   tsc=0 | vitest=129 文件 1298 用例（84.87s） | build=dist/assets/index-*.js 约 1,787 kB | ib_probe=20/20
seeds:    NOT_RUN —— 任务书禁 `probe:standin`（主窗统一验）；本批只改一次性提示字符串的拼接，不碰经济常量（`no_econ_touch` 钉住四个数）
readout:  「老陈回礼：+22 元」→ `.toast.like`（右下角，2.8 秒淡出，最多 3 条）；由 main.ts:938-941 的 tickFeedback 在下一个游戏分钟念出（实测 984ms）；同分钟两笔并成「老陈回礼：+22 元；阿珍回礼：+18 元」
clear:    game/src/main.ts:940 `s.flow.lastGift = null`（念完同帧清空）；不清的条件只有一个——打烊/时钟不走时 tick 不跑，字段留着等开张
old_save: 存档里删掉 flow.lastGift ⇒ reload 后 `null`，0 条 pageerror（save.ts:265 的老档兜底生效）
gaps:     P669 读点最多迟 1 游戏分钟（判据：回礼当帧出现；不做：要动 main.ts，不在白名单）
          P674 同分钟 3 笔以上仍丢（判据：lastGift 改队列；不做：要同步 save.ts 迁移与 state.ts）
          P675 合并文本读屏当一句念、金额只报一次（判据：分条 toast 或 aria；不做：要改 showToast 签名）
          P676 public/sw.js 缓存旧包（实测 1 个注册 + `laoyoufen-v1`），build 完可能跑旧代码（判据：版本号 + skipWaiting；不做：属发布链路）
          P677 state.ts:174 注释写「HUD 读完即消费」，实际消费者在 main.ts 的 tickFeedback（判据：改注释；不做：避与主窗撞车）
```

### 前提纠正（这一批最重要的产出）

**P657 / P658 不成立。** `game/src/main.ts:937-941` 从首个提交 `bd121a2`（2026-11-08）起就在做：

```ts
// 熟客回礼同理：sim 层写信号，UI 消费
if (s.flow.lastGift) {
  hud.showToast(s.flow.lastGift, "like");
  s.flow.lastGift = null;
}
```

取证：`git log -S 'lastGift' -- game/src/main.ts` 只有 `bd121a2` 一条；运行时逐 100ms 采样，注入后 **984ms（下一游戏分钟）** toast 出现、同帧字段变 `null`；打烊前注入 2.4 秒则**不出现**（tick 不跑）。⇒ 白天就有读点、念完就清空，两条都不缺。

写 HA′ 时只看 `sim/customer.ts` 的写入点与 `state.ts` 的注释，没往 `main.ts` 的 tick 追一步 —— 这是「判有没有人读」的方法错，已写进文档教训。

### 没做什么

- 没跑四种子（任务书禁）。
- 没给 `hud.ts` 加第二个消费者（会让两条路径互相偷话，理由见文档 3.3）。
- 没给「合并」做运行时判别力（要 sim 测试钩子，超白名单）—— 证据是「源码契约 + 一条 toast 装得下两段」，不假装有。
- 没改 `state.ts:174` 的注释（P677，避撞车）。
