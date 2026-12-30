# MB107′（P1432 · S2 第二刀）· classic Workbench 右侧候餐 / 灶前 / 浇头改吃只读 VM

> 执行副窗：mb107-workbench（叶子节点）。只改 `game/src/ui/hud.ts`，新增 `game/tools/mb107-workbench-s2b.test.ts` 与本报告。
> 未改 `game/src/ui/classicWorkbench.ts`（既有导出语义原样）、未改任何 CSS / `index.html` / sim / 经济 / 菜谱 / 客流 / 存档 / schema / server。
> 未提交 commit、未部署。

## 0. 技能与范围

- 已加载 `laoyoufen-batch`（按仓内批次协议开工）。
- 技能目录里**没有** `game-ui-ux` / `create-game-assets` / `performance-optimization` / `input-systems`（`C:\Users\Mo\.dsh\skills` 下无这些目录）；如实说明，不假装加载；界面规矩按仓库 `AGENTS.md` 手工核对。本次只改取值来源、DOM 结构/CSS/文案/数值逐字不变，未新增任何界面元素。

## 1. 本刀做了什么

`game/src/ui/hud.ts`：

1. 在既有 `const wb = classicWorkbench(s);`（render 内）后面加四个局部只读绑定：
   `rightVm = wb.right`、`stoveVm = wb.stove`、`topVm = wb.toppings`、`hotVm = wb.left.hot`。
2. **候餐 / 满意 / 产能 / 段位牌 / 热卖**（原 2264–2380 左右）改从 VM 取值。
3. **顾客行**（`if (custKey !== lastCustKey)` 内）改从 `rightVm.customers` / `rightVm.emptyText` 取值。
4. **浇头**选中态与计数改从 `topVm.items` / `topVm.text`；熟练度 `syncChipXp` 改为吃 `ClassicToppingRow[]`（`wb.toppings.items`），不再经 `toppingXpOf(s, id)`。
5. **灶前**四步步骤格 / 进度条 / `hint` / 竖屏短句改从 `stoveVm` 取值。
6. 清理因此变成未使用的 import（`queueMaxOf`、`favorOf`、`tierBudgetPct`、`checkGrade`、`priceTolerance`、`SERVE_MINUTES`、`demandCapOf`、`FRENZY_MANUAL_MIN`、`frenzyActive`、`frenzyLeftMinutes`、`frenzyManualCheck`、`bowlMinutes`、`serveMultiplier`、`equipServeMultiplier`、`levelOf`、`toppingXpOf`、`xpWords`）；保留仍被引用的（`nextStep`、`tierById`、`alignMarks`、`slowestStation`/`stageMinutes`、`SHIFT_*`、`frenzyManualStart`、`shiftCheck`/`shiftStart`/`shiftUsedToday`、`ARCHETYPE_BY_ID`（1970 行另一处用））。
7. 每个改动处补一行「批 MB107′（P1432 · S2 第二刀）」出处注释；原注释保留。

## 2. 逐字段核对表（VM vs 旧 HUD 口径）

| 字段（旧 HUD） | 旧口径 | VM 字段 / 口径 | 结论 |
|---|---|---|---|
| `el.queue.textContent` | `${waitingList.length}/${queueMaxOf(s)}` | `right.queue.text = ${waiting}/${max}`（max=safe(queueMaxOf(g),QUEUE_MAX)） | 迁 ✓ 同值 |
| `el.queuebar.style.width` | `${Math.min(100, (queueLen/queueMaxOf(s))*100)}%` | `right.queue.pct = clampPct((waiting/Math.max(1,max))*100)`（clamp 0..100，不取整） | 迁 ✓ 同式（退化差异见 §4.1） |
| `el.sat.textContent` | `sat<0 ? "--" : String(sat)` | `right.satisfaction.display = known ? String(value) : "--"`，`known = value>=0` | 迁 ✓ 同值 |
| `el.satbar.style.width` | `sat<0 ? "0%" : \`${sat}%\`` | VM 有 `value`、`pct`（钳 0..100）、`known` | **只迁 value，不换 pct**：条宽仍 `${satVm.value}%`（未钳），保持旧行为；见 §3 |
| `el.satbar.className` | `sat<40?"hot":sat<60?"warm":""`（sat=-1 未知也落 `hot`） | VM `tone`：unknown/low/mid/ok（-1 → unknown） | **不迁 tone**：仍用 `satVm.value` 走旧三分支（-1 → `hot`），避免改旧语义；见 §3 |
| 座位·分/碗 chip | `${s.venue.seats}` + `bowlMinutes(s,SERVE_MINUTES,equipServeMultiplier(s)).toFixed(1)` | `capacity.seats` / `capacity.serveMinutesText`（safe 包裹，缺省 0 → "0.0"） | 迁 ✓ 正常同值 |
| 灶位上限 chip | `${s.capacity}` | `capacity.stoveCapacity = num(s.capacity,0)` | 迁 ✓ |
| 客流 chip | `demandCapOf(s)` | `capacity.demandCap = safe(demandCapOf(g),0)` | 迁 ✓ |
| 人情 chip | `favorOf(s)` | `capacity.favor = safe(favorOf(g),0)` | 迁 ✓ |
| gradeChip 文案 | `gc.ready && marks.hudGradeChip ? …可评定「${gc.next?.title ?? ""}」 : …${contest}`；`gc=checkGrade(s)`、`contest=isContestMonth/monthsToContest(s.month)` | `left.monthReport.grade = {ready, nextTitle, …}`（safe(checkGrade)）；**VM 无 contest / alignMarks** | 迁 `grade.ready` 与 `grade.nextTitle`；**contest 与 `alignMarks` 保留旧直读**；见 §3 |
| 热卖 `live` / `fzLeft` | `frenzyActive(s)` / `frenzyLeftMinutes(s)`（无条件调用） | `left.hot.live = safe(frenzyActive,false)`；`left.hot.leftMinutes = live ? safe(frenzyLeftMinutes,0) : 0` | 迁 ✓（非 live 时旧 fzLeft 不被任何输出用到，同值） |
| `el.rightSum.textContent` | `候餐 ${queueLen}/${queueMaxOf(s)} · 满意 ${sat<0?"--":sat} · 热卖 ${live?`中 ${fzLeft} 分`:`${Math.round(s.frenzy.gauge)}%`}` | `queue.text`、`satisfaction.display`、`hot.live/leftMinutes/gaugePct`；注意 `statusLabel` 是「热卖中 N 分」（无空格），旧摘要写「热卖 中 N 分」（有空格） | 迁 ✓ 用 VM 字段但**保留旧摘要拼串**（含空格），不换 `statusLabel` |
| `fzFull`（title / 横屏 textContent） | live ? `🔥 热卖中 · 还剩 N 分（人比平时多一倍）${actTag}` : `热卖槽 ${Math.round(s.frenzy.gauge)}%（有人排队且满意才涨）${actTag}` | `hot.live/leftMinutes/gaugePct`；`actTag` 不在 VM（HUD 用 shiftUsedToday/absDayOf 算） | 迁热卖数字；`actTag` 保留旧式 |
| `el.frenzytxt.textContent`（竖屏） | live ? `热卖中 N 分` : `热卖 N%` | `hot.statusLabel` 逐字同款 | 迁 ✓ |
| `el.frenzybar.style.width` | live ? `"100%"` : `${Math.round(s.frenzy.gauge)}%` | VM 有 `barPct = live ? 100 : clampPct(gaugePct)`（钳 100） | **只迁 live/gaugePct，不换 barPct**（旧式不钳，保持逐字）；见 §3 |
| `el.frenzy.className` | `frenzy${live?" live":""}` | `hot.live` | 迁 ✓ |
| `el.fzbtn.hidden` | `!fzOpenPhase \|\| block==="no-state"`；`fzOpenPhase = s.phase==="open"` | `hot.manual.visible = str(s.phase)==="open" && block!=="no-state"` | 迁 ✓ `hidden = !fzManual.visible` 与旧式等价（fzOpenPhase 仍留给 dataset/其它两钮） |
| `el.fzbtn.disabled` | `!fzCheck.ok` | `hot.manual.disabled = !ok` | 迁 ✓ |
| `el.fzbtn.textContent` | block 分支：ok/short/used/cooling/live/report/其它 | `hot.manual.label`：与旧分支逐字同款（buildHot 照抄 HUD） | 迁 ✓ |
| `el.fzbtn.title` | block 分支（含 ok 的 `Math.round(s.frenzy.gauge)%`、short 的 `FRENZY_MANUAL_MIN` 等） | `hot.manual.title`：逐字同款 | 迁 ✓（唯一退化差：`block==="no-state"` 时 VM 为 `""`、旧为默认句「事件弹窗关掉之后才能开」；此时按钮 `hidden`） |
| 顾客行 class / data-uid / title | `t-${tierDef.id}${short?" short":""}`、`data-uid=${c.id}`、`title=${tierDef.note}｜点一下听他说句话` | `row.tierId/wallet/short/id/name/status/regular/tag/detail/tierWord`；**VM 行无 `note`** | 迁行字段；`tierById(c.tierId).note` 保留旧查表（同值） |
| 顾客行内含 | tag=`${c.regular?"常":tag}`、`¥${wallet}`、`${short?"嫌贵":note}`、`tierDef.word` | `row.tag` / `row.wallet` / `row.detail` / `row.tierWord` | 迁 ✓ 同值（`wallet` 用 HUD render 传入的 `score` 与 VM 内部 `scoreOf(s)`：main.ts 每帧 `score = scoreOf(state)` 后 `hud.render(state, score)`，同值） |
| 空态 | `todayCustomers>0 ? 今日已接待 N 位 : 开门后顾客会排到这里` | `right.emptyText` 同式（`rows.length>0` 时为空串） | 迁 ✓ |
| 顾客行顺序/上限 | `[...eatingList,...waitingList].slice(0,6)` | VM `[...eatingList,...waitingList].slice(0,6)` | 迁 ✓ |
| 浇头 chip `on` | `new Set(s.recipe.toppings).has(id)` | `topVm.items[].selected = selectedSet.has(t.id)`，items 只含 TOPPINGS | 迁 ✓（正常同值；非法 id 差异见 §4） |
| 浇头计数 | `${new Set(s.recipe.toppings).size}/${TOPPINGS.length}` | `topVm.text = ${selectedCount}/${TOPPINGS.length}`，selectedCount=items.filter(selected).length | 迁 ✓（正常同值；重复 id 两边都去重；非法 id 旧会计入、VM 不计） |
| 浇头熟练度角标 | `level>0 ? `${level}` : ""` | `item.badge` 同式 | 迁 ✓ |
| 浇头 title 等级名 | `xpWords(level)` | `item.levelText` 同式 | 迁 ✓ |
| 浇头 title 其余 | `t.name/tags/cost/source/note` + `nextStep(xp)` + `（做过 ${xp} 碗` | VM item 有 name/tags/cost/levelText/xp（不重复给 source/note）；`nextStep` 仍从 sim 直接调 | 迁 xp/levelText/badge；静态文案仍用 `topById` 与 `nextStep(xp)` |
| 灶台步骤格 className | `st ? \`cstep ${st}\` : "cstep"`，st 由 cooking/half/done 推出 | `stove.steps[i].state ∈ idle/on/done`（cooking?[half?done:on, half?done:on, done?done:half?on:idle, done?on:idle] : 全 idle） | 迁 ✓ `idle→"cstep"`，on/done→`cstep ${state}`；`half=steps[0].state==="done"`、`done=steps[2].state==="done"` 反推与旧同值 |
| 灶台标签 span className | `lbl.className = st`（非 cooking 为 `""`） | `steps[i].state` | 迁 ✓ `idle→""` |
| 灶前进度条 | cooking ? `${Math.round(progress*100)}%` : `"0%"` | `stove.progressPct = Math.round(progress*100)`，非 cooking progress=0 → `"0%"` | 迁 ✓ `${stoveVm.progressPct}%` |
| 灶前说明句 `cookSentence` | 四分支（等客/盛装/合煮/双锅）+ `span = 一碗约 ${bowlSpan.toFixed(1)} 分` | `stove.hint`：同四分支逐字同款（`span` 由 `bowlMinutesText`） | 迁 ✓ `cookSentence = stoveVm.hint` |
| 竖屏 `cooknow.textContent` | !cooking→`等客 · 约${bowlSpan.toFixed(1)}分/碗`；done→`盛装 · ${s.venue.stoves}口灶`；half→`合煮 · 还要${left}分`；否则`双锅 · 还要${left}分` | `stove.cooking / bowlMinutesText / stoves / minutesLeft`，half/done 由 steps 反推 | 迁 ✓ 同值 |

## 3. 没迁的字段与原因

1. **`satisfaction.pct` / `satisfaction.tone`（VM）**：VM `pct` 会 `clampPct` 到 0..100（旧 HUD 条宽不钳，`save.ts` 对 `lastSatisfaction` 只做 finite 校验）；VM `tone` 把 `sat=-1` 判为 `unknown`，而旧 HUD 的 `sat<40` 会把未知态也落成 `"hot"`。为逐字不变：只取 `value`/`display`，条宽与 class 继续用旧分支。sim 正常产出 `satisfactionOf` 已 clamp 0..100，但存档读入未钳。
2. **`hot.barPct`（VM）**：VM 把非 live 的 `gaugePct` 再 `clampPct(≤100)`；旧 HUD 不钳。保留 `${hotVm.gaugePct}%` 旧式（`gaugePct` 本身 = `Math.round(num(gauge,0))`）。
3. **gradeChip 的「本月比赛 / 比赛 N 个月后」与 `alignMarks(s)`**：VM `monthReport.grade` 只给 `ready`/`nextTitle`/`current` 等，未含 contest 串，也无 `hudGradeChip` 开关。HUD 保留 `isContestMonth/monthsToContest(s.month)` 与 `alignMarks(s)` 旧调用；只把 `checkGrade(s)` 换成 `monthReport.grade`、`gc.next?.title ?? ""` 换成 `gc.nextTitle`。
4. **顾客行 title 的 `tierDef.note`**：`ClassicCustomerRow` 有 `note`（原型备注）但无 `tierDef.note`；title 仍 `tierById(c.tierId).note`（与 VM 同源同值，未改 classicWorkbench 结构）。
5. **顾客行缓存键 `custKey` 与 `data-has-cust`**：仍用 raw `s.flow.customers`（缓存语义与「有没有人」的旧判断不动；VM `totalInShop` 只认 waiting/eating，语义不同）。
6. **`fzOpenPhase`、`rightCard.dataset.live`、`fzserve`/`fzpull`（`shiftCheck` 两动作）**：不在本刀三块内，原样保留。
7. **浇头静态文案 `topById` / `TOPPINGS`**：title 的 name/tags/cost/source/note 仍查静态表；`nextStep(xp)` 仍从 `sim/topping-xp` 取（VM item 未给下一步步长）。
8. **顶栏 datahud 的 `dataFrenzy`（`hud.ts:2231` `el.dataFrenzy.textContent = `${Math.round(s.frenzy.gauge)}%``）**：属顶栏 datahud 区，不在右侧候餐/灶前/浇头三块；MB106 第一刀未迁它，本刀也不动（避免越界扩大 diff）。
9. **`classicWorkbench.ts`**：未改任何导出或语义；未发现必须修的只读 bug（只读性已由测试证实）。

## 4. 已核出的退化口径差异（正常状态同值；记录不改）

1. **queue**：VM `max = safe(queueMaxOf(g), QUEUE_MAX)` 且 pct 用 `Math.max(1,max)` + `clampPct`；旧 HUD 直接除以 `queueMaxOf(s)` 后 `Math.min(100,…)`。`queueMaxOf` 正常恒 ≥1（FLOW.queueMax 默认 6）→ 同值；仅当外力把上限压到 <1（如 0）时不同（旧 0 除 → Infinity → 100%，VM → 0%）。VM 还会 `isObj` 过滤非对象顾客，旧 HUD 直接 filter 会因非对象项抛错（只在坏状态出现）。
2. **satisfaction**：见 §3.1（负值/超 100 的存档值、未知 -1 的 class）。
3. **hot**：VM `num(gauge,0)` 对 NaN/Infinity 回退 0（旧 `Math.round(NaN)` → `"NaN%"`）；`safe()` 包裹异常回退；`no-state` 时 `manual.title` 为 `""` 而旧为默认句（按钮 hidden）。
4. **stove**：`serveInterval` 旧用 `??`（仅 null/undefined 回退 `SERVE_MINUTES*serveMultiplier(s)`）；VM 只在 `typeof number && Number.isFinite` 时采用，否则回退（并把 `serveMultiplier` 包在 safe 里）。NaN/Infinity 的坏值才不同；`serveCooldown` 旧直接读 `s.flow.serveCooldown`，VM `num(…,0)`。
5. **capacity / customers**：VM 对 seats/capacity/demandCap/favor 用 `num/safe` 兜底（正常同值）；`price` VM `num(s.price, score?.price ?? 0)`（正常 = s.price）；`tol` VM `safe(priceTolerance,1)` 正常同；`id` VM `num(c.id,0)`；`c.tier` 非字符串走 `tierById(undefined)`。
6. **toppings**：写坏/非 `TOPPINGS` 的 id 旧 `new Set(...).size` 会计入，VM `selectedCount` 只数合法项（如 `["not-a-topping"]`：旧 `1/21`、VM `0/21`）。重复 id 两边都去重（`1/21` 对 `1/21`）。正常 recipe 只含合法、去重 id（`main.ts` onToggleTopping / defaults / runDay），同值。

## 5. 测试文件（新增 `game/tools/mb107-workbench-s2b.test.ts`，16 例）

- 静态接线（2）：render 内出现 VM 取值的新行 + 四段迁移区（候餐/热卖、顾客行、浇头、灶前）旧直读清空；旧 import 已删、`syncChipXp` 不再吃 state。
- VM 只读（3）：完整状态前后深拷逐位相等；缺 `ingredientXp` 老态 VM 不补写 `{}`（旁证：旧 `toppingXpOf` 会写）；空对象退化输入不抛错不改对象。
- 候餐/满意/产能/段位牌/热卖（6）：满意度档位 -1/0/35/39/40/58/59/60/100；队列 0/1/2/3/5 人条宽；顾客行 6 行截断/先吃后等/常客/嫌贵/空态两分支；热卖 live / 非 live / gauge 0/62.5/100；手动开热卖 block short/ok/used/cooling/live/report 六种 label/title/visible/disabled；缺 frenzy 退化态隐藏一致 + title 已知差异。
- 灶前（2）：8 个 serveCooldown 点（空闲 -1/0、0.1/0.5/0.7/0.96/0.99 进度）四步 class/进度条/hint/竖屏短句；`serveInterval` 缺省回退。
- 浇头（3）：正常选中集合（空/单/双/全选）chip on 与计数；xp=0/40/160/420 的角标/等级/等级名/title；非法 id 与重复 id 退化留证。

## 6. 命令与结果

工作目录 `D:\项目\REA\REA\重构\老友粉店\game`：

```
npx tsc --noEmit
→ exit 0（无输出）

npx vitest run tools/mb107-workbench-s2b.test.ts
→ Test Files 1 passed (1) · Tests 16 passed (16) · 1.19s
  （首跑 4 failed / 12 passed 是测试自身笔误：FRENZY_MANUAL_MIN 实际为 25 不是 100、
   重复 id 旧 Set 也会去重应为同值、静态行断言需内嵌整行、缺 frenzy 的旧 helper 会抛；
   已按真实口径修正测试，未放宽任何产品断言。）

npx vitest run tools/mb107-workbench-s2b.test.ts tools/mb106-workbench-s2.test.ts tools/mb106-cards-ui.test.ts \
  tools/mb104-cards.test.ts tools/mb104-cook.test.ts tools/mb104-deep.test.ts tools/mb104-probes.test.ts \
  tools/mb104-workbench.test.ts tools/mb105-browser.test.ts tools/mb105-deep.test.ts tools/mb105-scroll.test.ts \
  --no-file-parallelism
→ Test Files 11 passed (11) · Tests 93 passed (93) · 6.43s
  分文件：mb107-workbench-s2b 16、mb106-workbench-s2 13、mb106-cards-ui 10、mb104-workbench 8、
  mb104-cards 5、mb104-cook 6、mb104-deep 8、mb104-probes 16、mb105-browser 4、mb105-deep 4、mb105-scroll 3。
```

未跑：全量 vitest（`npx vitest run --no-file-parallelism`）、`npm run -s build`、`tools/gate/*_probe.py`、commit、部署——不在本副窗任务范围，留给主窗/收口批。

## 7. 改动清单与工作区状态

- 改：`game/src/ui/hud.ts`（+ ~110 / - ~140 行，仅取值来源与 import 清理，无 DOM/CSS/文案改动；第 2231 行 dataFrenzy 不在本刀）。
- 增：`game/tools/mb107-workbench-s2b.test.ts`、`runs/W0-mb107/workbench-s2b.md`。
- 观察（非本副窗所改，未触碰）：`game/public/assets.manifest.json`、`tools/gate/asset_manifest.py` 在工作区已有改动（疑似其它窗口并发跑资源清单脚本），本副窗的提交/收口请主窗注意分离。

## 8. 剩余与建议

- P1432 S2 剩余区（左卡其余 / 右卡其它字段 / S3–S5）按原计划继续；本刀不扩范围。
- 若要彻底统一 `gradeChip` contest 串、顾客 tier note、`sat` 未知态语义：需要给 VM 增字段或改 `save.ts` 钳制，均属改 `classicWorkbench.ts`/其它文件，不在本刀（按任务约束未动）。
- 已知退化差（§4）均只在存档被写坏/手改状态时出现，建议后续在 `save.ts` 校验层统一处理，而不是 HUD 里分叉。
