# fork46 · 批 MB21′ 副窗3：新闻与后续事件做厚（P911 / P912 / P913 / P914 / P915）

你在 `D:\项目\REA\REA\重构\老友粉店\.agents\worktrees\fork46`（分支 `batch/news-followup`，起点 `1c8599c`）里干活。
**主窗口**（`lead`）在做 P896 / P897 / P898 / P900 / P907；**副窗1** 做营业期动作（P899/P905/P906/P908/P909/P910）；**副窗2** 做选位深化（P901–P904）。

# 开工三读（不做这三步就动手 = 违规）
1. `D:\项目\REA\REA\重构\老友粉店\AGENTS.md`
2. `D:\项目\REA\REA\重构\老友粉店\docs\ACCEPTANCE.md`（只看 §三 当期数字与 §五 还剩什么）
3. `D:\项目\REA\REA\重构\老友粉店\.junshi\ledger.md` 末三行
再 `skill` 加载 **`game-ui-ux`**（本窗动界面）与 **`laoyoufen-batch`**（批次协议）。

## 一、五条缺口原文（`docs/ACCEPTANCE.md` §五）

- **P911**：后续事件只有 10 条（83 条事件里带 followUp 的）。判据：≥20 条带后续。
- **P912**：玩家看不到「约了几天后」。判据：事件弹窗或打烊单写出「几天后会有人来」。
- **P913**：新闻的 `attract` 那条没接（只接了 spawnChance 与料钱）。判据：attract 也进乘数并有探针。
- **P914**：让位剧本幕无日志（谁让位给谁查不出来）。判据：事件日志记一条。
- **P915**：新闻句子没写口径（长度/语气无约束）。判据：写进口径并加一条 `--check`。

## 二、现状锚点（主窗实测）

- `game/src/data/news.ts`（168 行）：`NewsEffect`（注释 `:22` 写清「只挂已有出口：`line: "demand"` 走客流…」）、`NewsDef { id, … }`，22 条新闻。
- `game/src/sim/news.ts`（204 行）：`newsDemandMult(state)` `:165`、`newsCostFactor(state)` `:171`、`activeNewsEffect(state)` `:158`、`newsEffectWords(state)` `:182`、`pushNews` `:104`、`pushSkillNews` `:120`、`todayNews` `:82`、`newsKindOf` `:55`、`newsList` `:136`、`latestNews` `:140`、`newsSummary` `:145`、`newsDate` `:202`；`state.newsEffect` 在 `:108-109` 写入。
- 客流链在 `game/src/sim/customer.ts:235 spawnChanceAt()`（`:264` `frenzySpawnBoost(state) *`、`:268` `newsDemandMult(state) *`）—— **这个文件归主窗**，你只改 `sim/news.ts` 给出的乘数，别动 `customer.ts`。
- `game/src/sim/events.ts`（306 行）：`ev.queue`（`:125-131` 取 `q.day <= today`）、`ev.pending`（`:134`/`:171`/`:206`）、`tickEvents` 里 `:148-157` 注释写明「后续事件排在 `if (ev.pending) return` 之前（批 MB20′，解 P893）」、`followUpOnly` 在 `:187`、`resolveEvent` `:232` 之后（无 pending / 越界返回 null）。
- 事件表：`game/src/data/events.ts`（32 条 id）+ `game/src/data/events-more.ts`（51 条正文）；带 `followUp` 的现共 **10** 条。
- 弹窗渲染 `game/src/ui/hud.ts`：模板段 `:295-310`（`.eventbox` / `.eventtitle[data-evt-title]` / `.eventbody[data-evt-body]` / `.evtsrc[data-evt-src]` / `.eventchoices[data-evt-choices]` / `.eventclose[data-evt-close]`）、渲染段 `:1280-1320`（`eventKey = pending ? \`${pending.id}:${pending.absDay}\` : null`，`!def` 时 `evtWrap.hidden = true`）。
- 事件日志：`state.events.log`（`sim/events.ts` 里 dismissEvent 写过「没理会，街上的人散了」）。**存档字段不许新增**是硬约束，`followUp` 队列已经在 `ev.queue` 里（MB20′ 加的），你只用。

## 三、判据

1. **P911**：带 `followUp` 的事件 ≥ **20** 条；每条后续的 `id` 必须是**真实存在**的事件 id（探针里断言 `EVENTS_BY_ID.has(followUp.id)`），`days` 在 1–10。
2. **P912**：玩家能看见「几天后有人来」：
   - 事件弹窗在**这一条会引发后续**时多一行（用 `.evtsrc` 或新加一个 `data-evt-followup` 行，**只改弹窗那一段**）；
   - 或者打烊单（`game/src/ui/dayNote.ts` 归主窗，**不许碰**）——所以走弹窗；
   - 探针：塞一条带 followUp 的 pending ⇒ 弹窗里出现「N 天后」字样；不带 followUp 的 ⇒ 不出现。
3. **P913**：`NewsEffect.attract`（或同类字段）也进 `newsDemandMult`；探针：同一条新闻在 `attract` 不同取值下 `newsDemandMult` 不同，且 `newsEffectWords` 说得出来。
4. **P914**：让位剧本（`让位` 相关的事件 / 剧本幕）在 `state.events.log` 记一条，格式里带「谁让位给谁」（探针断言 log 末条含两个名字）。
5. **P915**：`game/src/data/news.ts` 顶部写一段**句子口径**（长度上限、不许出现的词、语气），并给 `tools/gate/news_check.py`（新文件）一个 `--check`：跑全 22 条新闻句子，越界 rc=1；正常 rc=0 且打印「22 条 · 最长 N 字」。
6. 全窗通用：`tsc` 0；全量 vitest 全绿；四种子**应按「该变/不变」判断**：你只接乘数与内容 ⇒ 若替身走的是同一条 spawnChance 链，乘数变了四种子就该变，**变了照贴四行并写清原因**。

## 四、文件所有权（只许改这些）

- `game/src/data/news.ts`、`game/src/sim/news.ts`
- `game/src/data/events.ts`、`game/src/data/events-more.ts`、`game/src/sim/events.ts`
- `game/src/ui/hud.ts`（**只改事件弹窗那两段**：模板 `:295-310` 与渲染 `:1280-1320`；热卖槽与营业期按钮那一段归副窗1，你一个字都不许动）
- 新建：`game/tools/mb21d.test.ts`、`tools/gate/mb21d_probe.py`、`tools/gate/news_check.py`、`docs/新闻与后续MB21′-2026-12-09.md`、证据 `game/data/evidence/mb21d-2026-12-09/`、`.junshi/handoff/fork46-DELIVER.md`
- **禁碰**：`game/src/sim/customer.ts`、`game/src/ui/dayNote.ts`、`game/src/main.ts`、`game/src/ui/panels/**`、`game/src/data/slots.ts`、`game/src/sim/slots.ts`、`game/src/sim/frenzy.ts`、`game/src/sim/standin.probe.ts`、`tools/gate/mb20*.py`、`tools/gate/mb21b*.py`、`tools/gate/mb21c*.py`、`docs/ACCEPTANCE.md`、`.junshi/ledger.md`、`deploy/**`

## 五、硬约束

- **不许新增存档字段**（`ev.queue` 已有 followUp 队列，够用）；不许改 `tickMinute` 的「事件弹窗暂停时钟」语义。
- 不许跑 build / eye / ai / playthrough / framediff / 四种子全跑。
- dev 只用 **4250**（`npx vite --port 4250 --strictPort`）。**不许杀 4246 / 4247 / 4249 / 4346。**
- 不许 commit / push；不许在主检出改文件。
- 新缺口号段 **P931–P935**。

## 六、必跑命令

```powershell
cd D:\项目\REA\REA\重构\老友粉店\.agents\worktrees\fork46\game
npx tsc --noEmit
npx vitest run --no-file-parallelism tools/mb21d.test.ts
npx vite --port 4250 --strictPort
cd ..
python -X utf8 tools/gate/news_check.py --check
python -X utf8 tools/gate/mb21d_probe.py --url http://localhost:4250/
```

## 七、这台机器的坑

1. `python -X utf8 -c "…中文…"` 必坏 ⇒ 落 `.tmp_*.py`。
2. `events.ts` 是**单行 body** 的大表；`event_census.py` 只认单行 `body:`（P872 已记）。
3. 弹窗渲染用 `lastEventKey` 判重：改了模板要确认 key 变化时真的重画。
4. `hud.ts` 与副窗1 共用：`git diff` 里出现 `frenzy`/营业期按钮的改动就说明越界。
5. `EVENT_IDS` 只有 6 个真实 id 走 UI（`inspect / caexpo / typhoon / heritage / standard / kaihai`）；探针塞 pending 时用 `inspect`。
6. 中文排序按 UTF-16 码位。

## 八、交付九格

1. 本窗 commit hash
2. 五条逐条：做完 / 没做完 + 一句为什么
3. followUp 表（≥20 条：源 id → 后续 id → 天数）
4. `tsc` 读数、`mb21d.test.ts` 例数、`mb21d_probe.py` 条数与真假、`news_check.py` 读数
5. 四种子四行（变/不变 + 原因）
6. 判别力：至少两条「改坏 ⇒ 变红」
7. 新缺口（P931–P935）
8. 弹窗那一行实际长什么样（贴文案）
9. 一句话：玩家现在能感觉到「新闻和事件有后手」吗
