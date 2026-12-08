# fork35 任务书 · 批 MB14′ 次窗：P828 事件弹窗普查补全

> 你在这个 worktree 里干活：`D:\项目\REA\REA\重构\老友粉店\.agents\worktrees\fork35`（分支 `batch/gate-preflight`，起点 `c942ac4`）。
> 主窗（我）同时在做 P838（长跑门开跑前自检）与 P832/P839（帧差 `unstable` 判红）。**文件零重叠**。

---

## 一、开工三读（不做就动手 = 违规）

1. `AGENTS.md`（仓库根）—— 规矩、五门、坑表
2. `docs/ACCEPTANCE.md` —— 当期算什么算过关
3. `.junshi/ledger.md` 末三行（行 208 是上一批）

技能：`game-ui-ux` 必须加载（本批量的是手机视口里的弹窗热区）。

---

## 二、这一批你要解的缺口（原文）

`docs/ACCEPTANCE.md` §五：

| 编号 | 原文 | 判据 | 备注 |
| --- | --- | --- | --- |
| **P828** | 十屏里的 `events` 只量了三条选项按钮，对话框外的关闭叉 / 事件列表没量 | 事件弹窗里全部可点元素进普查 | 弹窗可点元素少，先量主路径 |

**你要交的判据（自定，写进文档与探针）**：

1. `tap_survey.py` 的 `events` 视图里，`.eventmodal` 内**全部**可点元素都进采集：`button, [role="button"], [data-evt-choice], [data-act], [data-tab]` —— 而不是只有 3 条选项按钮。
2. 采集范围收在 `.eventmodal:not([hidden]) .eventbox` 内（不要把 HUD 的按钮混进来）。
3. 弹窗内容若超过 `.eventbox` 高度，要能滚到底再采（`scrollTop` 归零 → 采 → 推 → 最多 N 步 → `atBottom` 为真）。
4. 报告里既有 `raw`（采集到几条）也有 `total`（去重后几枚），且 **两次连跑枚数一致**。
5. 「关闭叉」这件事要**给出结论**：如果 `.eventmodal` 里根本没有关闭按钮（只能选一个选项），就在文档与 `probe.json` 里写明「没有关闭叉，弹窗只能通过选项关闭」——**不许假装量到了**。

---

## 三、现状（`c942ac4` 实测，别重新发现）

`tools/gate/tap_survey.py`：

- `VIEWS = ("guide", "hud", "prefs", "shop", "recipe", "dayreport", "events", "ledger", "collection", "contest")`（十屏）
- `PANE_VIEWS = ("ledger", "collection", "contest")`（走 `[data-tab2=...]`）
- `EVENT_IDS = ("bamboo_press", "food_blogger", "school_meet", "rice_price", ...)`，`open_event(pg)` 往 `state.events.pending = { id, absDay: s.day }` 里塞一个合法 id 再 `refresh`，返回真正打开的那个 id；`close_event(pg)` 点掉。
- 调用处：`out["views"]["events"] = measure(pg, "events", 3, shot_of("events"))` —— **`steps=3` 就是「只量了三条」的那三行**。

事件弹窗模板（`game/src/ui/hud.ts` 里 `evtWrap`）：

```html
<div class="modal eventmodal">
  <div class="eventbox card">
    <div class="eventtag">今日突发</div>
    <div class="eventtitle" data-evt-title></div>
    <div class="eventbody" data-evt-body></div>
    <div class="evtsrc" data-evt-src>街上听来的</div>
    <div class="eventchoices" data-evt-choices></div>   <!-- 选项按钮在这里，动态建 -->
  </div>
</div>
```

CSS：`.eventmodal { z-index: 60; background: rgba(36,28,20,.42) }`、`.eventbox { width: 520px; border: 3px solid var(--ink); padding: 0 0 12px }`（`game/src/ui/hud.css`「事件弹窗」段）。

口径常量在 `tools/gate/tap_floor.py`：`TOUCH_FLOOR = (43.5, 27.5)` / `FINE_FLOOR = (23.5, 23.5)`、`floor_for(touch)`、`violations(rows, floor=None, touch=None)`、`dedupe(rows)`、`key_of(row)`（身份 = `(cls, act, id or text)`，`data-tap-id` 是 DOM 序号）。**不许在这个文件里改任何东西**，也不许再定义一份地板。

---

## 四、文件所有权（只许动这些）

| 动作 | 路径 |
| --- | --- |
| 改 | `tools/gate/tap_survey.py` |
| 新建 | `tools/gate/mb14b_probe.py` |
| 新建 | `game/tools/mb14b.test.ts` |
| 新建 | `docs/事件弹窗普查MB14′-2026-12-08.md` |
| 新建 | `game/data/evidence/mb14b-2026-12-08/**` |
| 新建 | `.junshi/handoff/fork35-DELIVER.md`（九格交付摘要） |

**禁碰**：`game/src/**`（一行产品代码都不许改）、`tools/gate/tap_floor.py`、`tools/gate/playthrough_gate.py`、`tools/gate/framediff_probe.py`、`tools/gate/mb13*.py`、`tools/gate/mb14_probe.py`、`tools/gate/selfcheck_kuailuo.py`、`docs/ACCEPTANCE.md`、`.junshi/ledger.md`、`deploy/**`、`game/sw.js`、`.gitignore`。

---

## 五、硬约束（八条）

1. **一行产品代码都不许改**（`game/src/**` 零改动）。改了就说明方向错了：这一批只改尺子。
2. 不许跑 `npm run -s build` / `eye_gate` / `ai_gate` / `playthrough_gate` / `framediff_probe` / `deploy` / `npm run -s probe:standin`（那些是主窗合并后统一跑）。
3. **不许 push**。做完 commit 在分支上，写交付摘要。
4. 端口只用 **4247**（`Start-Process npx.cmd -ArgumentList 'vite','dev','--port','4247','--strictPort'`；preview 听 IPv6，URL 写 `http://localhost:4247/`）。
5. 所有带中文/引号/括号的 python 一律 `write` 落 `game/.tmp_*.py` 再 `python -X utf8` 跑；用完删。
6. 判别力判据必须**真的改读数**：例如把采集范围从 `.eventmodal` 改成 `document` ⇒ 枚数必须变多；把 `.eventbox` 的选项 `min-height` 注入成 0 ⇒ 不达标数必须变多。注不进去就报明细，**不许静默绿**（批 MB11′ 的 P783 就这么来的）。
7. 新缺口从 **P843** 起（主窗已占 P840–P842）。
8. `game/tools/mb13.test.ts` / `mb12.test.ts` / `mb11.test.ts` 里有对 `tap_survey.py` 的结构断言（十屏名单、`shot_of(` 计数、`SURVEY_SCOPE_NOTE`）。你改文件后**先跑一遍它们**，别把别人的契约弄红；如果确实必须改断言，只在「数值」上改（例如 `shot_of(` 从 10 处变 11 处），并在交付摘要里点名。

---

## 六、必跑命令

```powershell
cd D:\项目\REA\REA\重构\老友粉店\.agents\worktrees\fork35\game
npx tsc --noEmit
npx vitest run tools/mb14b.test.ts tools/mb13.test.ts tools/mb12.test.ts tools/mb11.test.ts --no-file-parallelism
cd ..
python -X utf8 tools/gate/tap_survey.py --url http://localhost:4247/ --views events --viewport 375x667 --shots --out-dir game/data/evidence/mb14b-2026-12-08/survey-375
python -X utf8 tools/gate/tap_survey.py --url http://localhost:4247/ --views events --viewport 320x640 --shots --out-dir game/data/evidence/mb14b-2026-12-08/survey-320
python -X utf8 tools/gate/mb14b_probe.py --url http://localhost:4247/
```

---

## 七、坑表（这一批最容易踩的七条）

1. **面板/弹窗里的元素点不到**：`fixed` 层或兄弟节点会 intercept。一律 `pg.evaluate("... .click()")` 走 DOM，不用 Playwright 的 `click()`。
2. **切屏后 `scrollTop` 不归零**：上一屏滚到 5,000 再开事件，采集从半中间开始 ⇒ 假绿。每次 `measure` 开头 `b.scrollTop = 0`。
3. **滚动步长**：`step = 0.85 * ch`，上限 `SCROLL_MAX_STEPS`（≥ 24）；步长太小会误报 `atBottom False`。
4. **事件弹窗会暂停时钟**：别在事件屏里等 `dayReport` / 等时间推进，会挂死。量完就 `close_event(pg)`。
5. **`raw` 与 `total` 要分开报**：`total = len(dedupe(rows))`，`raw = len(rows)`。只报一个数就分不清「少采集」和「多重复」。
6. **`data-tap-id` 是采集器打的**：每轮采集会覆盖；别把它当持久身份跨屏比较。
7. **两次连跑枚数必须一致**：`events` 屏的内容里有活数字（金额/天数）——如果枚数飘，先查是不是 `key_of` 又吃到文字了。

---

## 八、你的探针（`mb14b_probe.py`）判据表（12–16 条，全部 true 才算过）

| 段 | 判据 | 怎么判 |
| --- | --- | --- |
| A1 | `a_event_scope` | 源码里采集范围收在 `.eventmodal`（`EVENT_SCOPE` 常量在） |
| A2 | `a_choices_selector` | 采集选择器含 `[data-evt-choice]` 或按钮全集 |
| A3 | `a_scroll_reset` | `measure` 里有 `scrollTop = 0` |
| A4 | `a_two_numbers` | 报告里同时有 `raw` 与 `total` |
| B1 | `b_mb14b_tests` | 真跑 vitest，`mb14b.test.ts` 用例数 ≥ N（自己定） |
| C1 | `c_events_375` | 375×667 事件屏 `bad == 0` 且 `total ≥ 8` |
| C2 | `c_events_320` | 320×640 同上 |
| C3 | `c_events_stable` | 同档连跑两次 `total` 一致 |
| C4 | `c_events_at_bottom` | 滚到底 `atBottom == True` |
| C5 | `c_no_close_x` | `.eventmodal` 内没有关闭按钮这件事被写进报告（布尔 + 说明） |
| D1 | `d_scope_breaks` | 把采集范围改成 `document` ⇒ `total` 变多（判别力） |
| D2 | `d_floor_injected` | 注入 `.eventchoices button{min-height:0!important}` ⇒ `bad > 0` |
| E1 | `e_econ_untouched` | `queueMax 12 / patienceScale 1.5 / MARKET_CHANCE 0.34 / MARKET_CAP 0.35` 原样 |
| F1 | `f_no_pageerror` | console 里除 `/laoyou-api/` 之外 0 条 |

---

## 九、交付（九格，写进 `fork35-DELIVER.md`）

1. 一句话结论（P828 解了没有）
2. 改了哪个文件的哪几处（行号）
3. 事件弹窗里到底有几个可点元素（375 / 320 两个数）+ 有没有关闭叉
4. `mb14b_probe` 多少条 / 多少条 true（贴关键读数）
5. 真跑 vitest 的用例数（`mb14b.test.ts` + 四个旧测）
6. 判别力两条的实测差值
7. 新缺口（P843 起）
8. commit hash（分支 `batch/gate-preflight`，不 push）
9. 你踩到的坑（至少一条，给下一批看）
