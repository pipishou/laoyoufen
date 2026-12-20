# -*- coding: utf-8 -*-
"""帧差回归门（批 AL′，2026-11-25；批 BL′ 扩成状态矩阵，解 P551；批 BQ′ 解 P562/P564）。

来历：`eye_gate` 数的是「这一屏用了多少种颜色」（五视口 727 · 778 … 色 + 一个 stamp），
它挡得住「把配色改崩」，**挡不住「颜色数没变、但东西整块挪了」**：
把一个按钮从左边移到右边、把一行字换成另一行字，色数照样是对的。
读 DSGS 的 `/grow`（`replay --as reference|copy` 做帧对帧比较、`match yes/no` 是硬判据）
时发现，这正是我们缺的那把尺子。

**批 BL′ 修的漏洞（P551）**：AL′ 版只截**一个**状态 ——「开门 → 关引导 → 面板切到
`[data-tab2="shop"]` 的 `.pane[data-pane='shop']`」。于是批 BG′+BH′ 改了建店卡（`phase ===
"setup"`）与日结单（`phase === "closing"`）时，帧差门照样报 `0 px`：**那两个状态它根本没拍**。
「0 px」只证明「店铺页没变」，不证明「这批没弄坏界面」。

现在改成**状态矩阵**：每个状态各自一份基准，逐个比。新增状态就是往 `STATES` 里加一项，
`--save-baseline` 会按状态建子目录（`baseline/<state>/<w>x<h>.png`）。

**批 BQ′ 修的两件事（P562 / P564）**：

一、**一格一份说法**。原来一屏的段位与现金有两份来源：
- `PIN` 里写死 `s.gradeLevel = 1; s.cash = 30000;`（所有状态共用）；
- `recipe` 的到达脚本里又写 `s.gradeLevel = 10; s.cash = 200000;`。
两处不一致时门照样绿，而且谁也不知道某一屏实际被钉在第几段（要读两段脚本、按执行顺序心算）；
`PIN` 里那次 `refresh()` 与状态脚本那次 `refresh()` 又让一屏刷了**两遍**。

现在：`PIN` 只钉「与状态无关的公共帧」（月份、客流、座位、候选人…），每个状态在自己的到达
脚本里声明它要的 `gradeLevel` / `cash`，同一份声明**同时**写进 `State.own`（机器可读）。
`capture()` 每屏只 `refresh()` 一次，跑完把「声明的值 vs 真跑出来的值」逐格比
（`pin_mismatches`），差一格就红 —— 红的报告里写清哪一格、期望几、实际几。
判据落盘：`game/data/evidence/framediff/pin.json`（每屏的实际值 + 差异清单）。
判红发生在 `--save-baseline` **之前**：偏了就不存基准，不让基准照着错的那一屏落盘。

二、**把同一屏的另外两块也框进镜头**（P564）。`recipe` 那格只截 `[data-signature]`，
售价滑条就在它下面 6 px、右栏实时评分在另一列 —— 两块都不在画面里，被删了也照样 0 px。
新增 `recipe-price` / `recipe-score` 两格，老 `recipe` 那格的镜头与基准**一个字没动**。
全门现在 6 状态 × 3 视口 = 18 张。

**批 MB41′ 修的两个洞（P1109）**：状态矩阵补的是「同一屏的其它块」，但它**仍然只覆盖四屏**
——建店卡 / 店铺页 / 日结单 / 配方页。于是批 MB38′ 在**账本页月报**里插了「账外五笔 + 合计」、
在**日结单营业额**旁边加了「（含零售 ¥X）」，帧差门照样报 `24/24 · 0 px`：
账本页压根不在 `STATES` 里，日结单那一格也不是「今天有零售的那一单」。
现在加 `ledger` 与 `closing-retail` 两屏（8 状态 × 3 视口 = 24 张）。

判据不是「图能拍出来」，而是**它必须能红**：把月报里「账外五笔」改成「账外六笔」，
新状态必须当场红；改回必须绿。拍得出来但红不了的基准，只是多了一张没人知道为什么在的图。

怎么用：

    # 1) 先存基准（只在「改了外观且确认没问题」的批次之后做）
    python -X utf8 tools/gate/framediff_probe.py --url http://localhost:4246/ --save-baseline

    # 2) 以后每批拿它当门：逐状态 × 逐视口比像素，差出界就红
    python -X utf8 tools/gate/framediff_probe.py --url http://localhost:4246/

    # 3) 只看某个状态（改文案的批次常用）
    python -X utf8 tools/gate/framediff_probe.py --url http://localhost:4246/ --only setup

判据（默认最严）：**除了 `--allow` 给出的矩形，任何一个像素不同就算不通过。**
只改了一句文案的批次，用 `--allow "x,y,w,h"`（CSS 像素，可重复）把那一段圈出来，
其余像素必须逐点相同 —— 这就是 P417（只改说法的批次缺一个不靠经济数字的回归锁）的答案。

为了「同一状态截两张一定一样」，脚本先把状态钉死：
开局走完 → 把所有会自己动的字段（营业额、客流、时间）写成固定值 → 只截**面板 / 浮层**，
不截会动的画布（店里小图与客人踏步在 canvas 上，那部分归 `playthrough_gate` 管）。
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
from datetime import datetime
from pathlib import Path
from typing import NamedTuple

from build_stamp import read as read_stamp
from build_stamp import words as stamp_words
from probe_env import pw_url
# 批 MB41′（P1109 / F6）：期望分支走 env > git > SKIP 三档，**这里不许写死分支名**（P1076）——
# 写死 `batch/mb41-framecover` 之后，同一支门在 main 上跑就永远「期望不符」，
# 人会学会忽略这行提示，于是它连提示的作用都没了。
from probe_tree import expected_branch, head_of

ROOT = Path(__file__).resolve().parents[2]
GAME = ROOT / "game"
EVIDENCE = GAME / "data" / "evidence" / "framediff" / "framediff_probe"
BASELINE = EVIDENCE / "baseline"
LAST_RUN = EVIDENCE / "last-run.json"

# 三个视口：手机、平板、桌面。与 eye_gate 的取法一致，便于两把尺子对得上。
VIEWPORTS = [(375, 667), (768, 1024), (1440, 900)]

# ── 批 MB13′ / P820：`setup/375x667` 偶发「尺寸变了」的病根与两把新尺子 ────────────
#
# 症状：连跑 20 次 `--only setup`，其中 3 次报
#   `FAIL setup/375x667.png: 尺寸变了 (313, 287) → (313, 255)`
# 不是像素漂移，是**元素截图的尺寸本身变了 32 px**。全量跑偶尔撞上、单跑又常常绿，
# 所以一直被当成「随机抖动」。
#
# 定位过程（`game/.tmp_mb13_diag.py` / `_diag2.py` / `_pick.py` 三支诊断脚本）：
#   ① 三张铺位卡的高度在两种情况下**逐像素相同**（168.19 / 166.19 / 166.19）；
#   ② 变的是 `.sitegrid` 自己的高度（286.13 vs 254.13）—— 它是 `flex:1 1 auto; min-height:0`
#      的滚动容器，会把兄弟节点多出来的高度**全吃掉**；
#   ③ 把 `.setupbox` 的直接子节点全量一遍，只有 `.namechips` 在变：**58 px ↔ 90 px**；
#   ④ `.namechips` 里五个店名来自 `ui/setup.ts:50 const seed = \`${Date.now()}\`` ——
#      每次开页都是新种子，五个名字里只要有一个长到换行，就多一行（32 px）。
# 结论：不是字体、不是动画、不是截图时机，是**夹具里混进了随机数**（跟批 DA′ 的接续码同源问题）。
#
# 修法照老规矩：钉死夹具，不拿 `--allow` 抹平。
#   · `SEED_PIN`：把 `Date.now()` 钉成常数 ⇒ 名字固定 ⇒ chips 行数固定。
#     选 `1765000000000` 是因为它生成的名字与**现有基准同一行数**（chipsH 58 / grid 286.13），
#     所以不必为一个夹具改动去重存八份基准。`--no-seed-pin` 只为判别力留的后门。
#   · `settle()`：截图前的三条纪律（字体就绪 → 暂停动画/过渡 → 连续两次布局签名一致），
#     任何一条不满足都记进报告。它**不是**这次 32 px 的修法（那是种子），但同一批里
#     这两类病以前混在一起分不清 —— 现在分开归因、分开记账。
SEED_PIN_MS = 1765000000000
SEED_PIN = "Date.now = () => %d;" % SEED_PIN_MS

SETTLE_CSS = (
    "*,*::before,*::after{animation-play-state:paused!important;"
    "transition:none!important;caret-color:transparent!important}"
    # 批 MB58′ 收口（主窗补，2026-12-17）：元素截图走 captureBeyondViewport，Chromium 会把
    # 布局宽度临时改成 clip 宽度 → 顶栏量出 `data-tight` → hud.ts 的 announceTight 掉一条
    # 「窄屏：年份、常客与喜好先收起…」toast → 若这时弹窗正开着，MB54′ 的未读标记
    # （`[data-toast-unread]`）就会出现，实测 shop/1440x900 多 2023 px（边界 1011,755–1048,810，
    # 标记被 pane 右边缘裁一半）。这是截图机制自身的伪影，不是画面变化：
    # 在静定 CSS 里把未读标记按住（数值上===清掉那条随机 toast）。
    " [data-toast-unread],[data-toast-unread-view]{display:none!important}"
)

# 布局签名：截图目标的盒子（×100 取整，避免亚像素噪声）+ 文档总高。
# 连续两次相同才算稳 —— 一次的「看起来没动」可能正卡在两帧之间。
SETTLE_JS = r"""
(sel) => new Promise((resolve) => {
  const el = sel ? document.querySelector(sel) : document.body;
  const target = el || document.body;
  const sig = () => {
    const r = target.getBoundingClientRect();
    return [
      Math.round(r.width * 100), Math.round(r.height * 100),
      Math.round(r.x * 100), Math.round(r.y * 100),
      document.documentElement.scrollHeight,
    ].join("|");
  };
  const twoRaf = () => new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(() => r())));
  let last = sig();
  let same = 0;
  let rounds = 0;
  const step = async () => {
    rounds += 1;
    await twoRaf();
    const now = sig();
    if (now === last) { same += 1; } else { same = 0; last = now; }
    if (same >= 2 || rounds >= 40) {
      resolve({ sig: now, rounds: rounds, stable: same >= 2, sel: sel || null });
      return;
    }
    setTimeout(step, 40);
  };
  step();
})
"""

# 批 MB14′ / P832：静定预算默认 40 轮（与批 MB13′ 一致），但**可以从外面降** ——
# 判别力要回答的是「预算耗尽时门认不认」，而不是「能不能伪造一次抖动」。
# `FRAMEDIFF_SETTLE_ROUNDS=0` ⇒ 每张都 `stable=False` ⇒ 门必须 exit 1（不靠像素）。
SETTLE_ROUNDS = int(os.environ.get("FRAMEDIFF_SETTLE_ROUNDS", "40"))
SETTLE_JS = SETTLE_JS.replace("rounds >= 40", "rounds >= %d" % SETTLE_ROUNDS)


class State(NamedTuple):
    """一个要截的状态。

    `own`（批 BQ′ / P562）：这一屏**自己声明**的、直接决定屏幕内容的两个字段
    `gradeLevel` 与 `cash`。`PIN` 里不许再出现这两样 —— 一屏是第几段、多少钱只能有
    一份说法，而且必须落在「这一屏自己的到达脚本」里，才能被 `capture()` 逐格核对。
    声明与脚本写岔了（例如脚本写 10、own 写 9）时门会红，红的报告里写清哪一格偏了。
    """

    name: str
    script: str
    selector: str | None  # None = 整页
    own: dict[str, int]


# 钉死状态：**只钉与「是哪一屏」无关的公共帧**（批 BQ′ / P562 把这层剥出来了）。
# 这些字段都只影响面板上的字，不会引起模拟推进（phase 停在 prep）。
# 段位 / 现金**不在这里** —— 它们是每一屏自己的事，见下面每个状态的脚本与 `own`。
PIN = r"""
(() => {
  const s = window.__laoyou && window.__laoyou.state;
  if (!s) return false;
  s.phase = "prep";
  s.month = 3; s.day = 12;
  s.reputation = 62; s.price = 10;
  s.totalCustomers = 420; s.todayCustomers = 12;
  s.flow.minuteOfDay = 8 * 60;
  s.flow.servedToday = 7; s.flow.lostToday = 3;
  s.flow.revenueToday = 70;
  s.flow.customers = [];
  s.dayReport = null;
  s.venue.seats = 6; s.venue.stoves = 2;
  // 灶 2 口、掌勺 1 个人 → 会多出「灶位」那一块。候选人是开局随机挑的（姓名与日薪都不同），
  // 不清掉这一块里的价钱句每跑都不一样 —— 清空候选后它固定说「今天没有煮粉的来问工」。
  s.staff.candidates = [];
  s.shopName = "老友粉店";
  // 接续码是由 playerId 派生的（`state.ts:770 makeConnectCode`），playerId 是开局
  // 随机 UUID ⇒ 每跑都是新码，底栏那格每次都不一样。批 BR′ 换成 576×1024 竖版舞台后，
  // 面板整元素截图第一次把底栏纳进镜头（旧基准 226×90 根本没截到它），于是 shop/375x667
  // 每次差 (333,473)-(359,480) 那 6 个字符。跟 `staff.candidates` 同理：钉死它，
  // 不拿 --allow 抹平 —— 那一格是**测试夹具**，不是画面的一部分。
  s.playerId = "framediff-fixture-player";
  s.connectCode = "TESTCD";
  // 批 MB58′ 收口（主窗补，2026-12-17）：这九个瞬态信号被 main.ts 的 tickFeedback
  // 消费成 showToast（`hud.showToast(s.flow.lastLikeFound)` 等）。它们什么时候被置上
  // 取决于「PIN 之前那几百毫秒走过了几个游戏分钟」——时机不定。一旦在**弹窗已经打开**
  // 之后被消费，MB54′ 的未读标记（`[data-toast-unread]`）就会出现在这一屏的截图里：
  // 实测 shop/1440x900 在 1011,755–1048,810 多出 2023 px（标记被 pane 右边缘裁掉一半）。
  // 清掉它们，截图才不含这条随机 toast；要留的 toast（如开张那句）由状态脚本自己触发。
  s.flow.lastLikeFound = null;
  s.flow.lastGift = null;
  s.flow.lastLostReason = null;
  s.flow.lastFrenzy = null;
  s.flow.lastFavor = null;
  s.flow.lastStreet = null;
  s.flow.lastSides = null;
  s.flow.lastFlavor = null;
  s.flow.lastTier = null;
  return true;
})()
"""

# 只 `refresh()` 一次（P562 判据 5）。原来 PIN 里刷一次、状态脚本里又刷一次，
# 一屏刷两遍 —— 第一遍把「半成品状态」画出来，第二遍才是最终画面，白屏/闪烁的余量
# 全压在这一步上。现在由 capture() 在「PIN + 状态脚本」都摆完之后统一刷一次。
REFRESH_ONCE = "() => { window.__laoyou.refresh(); }"

# 计数包装：把 refresh 换成会计数的壳（原函数挂在 __blOrigRefresh 上）。
# 每个状态开工前把计数清零，跑完读回来 —— 这一条就是「一屏刷两遍」的直接证据。
COUNT_REFRESH = r"""
(() => {
  const app = window.__laoyou;
  if (!app || typeof app.refresh !== "function") return false;
  if (!app.__blOrigRefresh) {
    app.__blOrigRefresh = app.refresh;
    app.refresh = function () {
      window.__blRefreshCount = (window.__blRefreshCount || 0) + 1;
      return app.__blOrigRefresh.apply(this, arguments);
    };
  }
  window.__blRefreshCount = 0;
  return true;
})()
"""

# 刷完之后收尾（与状态无关、都必须发生）：
#   ① 开场那条 toast 上的店名是开局随机取的（秀灵／中山路…），不清掉画面每跑都不一样；
#   ② 日结单的遮罩本来是 rgba(36,28,20,.46)，底下是有动画的 canvas，元素截图会带上
#      边界那 1–2 px 的「边框色 × 遮罩 × 画面」混色（实测 closing/1440x900 差 166 px）。
#      现在放在 refresh 之后执行，避免被重绘覆盖。
AFTER_REFRESH = r"""
(() => {
  const box = document.getElementById("toasts");
  if (box) { box.innerHTML = ""; box.style.display = "none"; }
  const m = document.querySelector(".dayreport");
  if (m) m.style.background = "#241c14";
  return true;
})()
"""

# 读回「这一屏真跑出来是什么样」：段位、现金、刷了几遍。
READ_PIN = r"""
(() => {
  const s = window.__laoyou && window.__laoyou.state;
  return {
    gradeLevel: s ? s.gradeLevel : null,
    cash: s ? s.cash : null,
    refresh: window.__blRefreshCount || 0,
  };
})()
"""

# 配方页三格（招牌 / 售价 / 实时评分）共用同一份状态：第 10 段、20 万，
# 三块招牌全部「够段位 + 买得起」，行上有价钱、有按钮、段头有抬头，是信息最全的一屏。
RECIPE_PIN = r"""
(() => {
  const s = window.__laoyou && window.__laoyou.state;
  if (!s) return false;
  s.gradeLevel = 10;
  s.cash = 200000;
  return true;
})()
"""
RECIPE_OWN = {"gradeLevel": 10, "cash": 200000}


def pin_mismatches(own: dict[str, int], actual: dict, refresh_count: int) -> list[str]:
    """把「声明的值」与「真跑出来的值」逐格比，返回人话的差异清单（空 = 对上）。

    纯函数，不碰浏览器：`capture()` 每跑一屏调一次；`bl_probe.py` 也拿它喂一组
    「故意写错」的数据，证明它真的会红（只会说 true 的判据不算判据）。
    """
    out: list[str] = []
    for key in sorted(own):
        want = own[key]
        got = actual.get(key)
        if got != want:
            out.append(f"{key}: 声明 {want} · 实际 {got}")
    if refresh_count != 1:
        out.append(f"refresh 次数: 声明 1 · 实际 {refresh_count}")
    return out


STATES: list[State] = [
    State(
        # ① 建店卡：三张铺位卡（批 BH′ 在这一屏加了「一天最多约 N 碗」）
        #
        # 只截 `.sitegrid` 而不是整个 `.setupbox`：名字候选是用 `Date.now()` 做种子生成的
        # （`ui/setup.ts:55 const seed = `${Date.now()}``），每跑一次 chips 上的字都不一样。
        # 整屏截会因为「换一批」那几个名字而永远红 —— 那是随机数，不是回归。
        # 这一屏要钉的是三张卡（座位/灶/月租/日产能/起步档），名字区与它无关。
        #
        # `own` 是空的：这一屏在「开张」之前，游戏状态还没进店（段位 0、现金是起始的
        # ¥30,000），卡片上也没有段位/现金两行字 —— 它不宣告、也不该被 PIN 塞值。
        #
        # 但**接续码要钉**（批 DA′ 才暴露）：`.sitegrid` 的矩形右下角压着底栏那一格
        # 「接续码 XXXXXX」，而它由 `playerId` 派生（`state.ts:771 makeConnectCode`），
        # playerId 是开局随机 UUID ⇒ 每跑都是新码，实测每次差 176–195 px、边界恒在
        # `(287,627)-(309,638)`（第二个铺位卡说明行右侧）。跟 shop 状态一样：钉死夹具，
        # 不拿 `--allow` 抹平 —— 那 6 个字符是测试夹具，不是画面的一部分。
        name="setup",
        script=r"""
        (() => {
          const box = document.getElementById("toasts");
          if (box) { box.innerHTML = ""; box.style.display = "none"; }
          const api = window.__laoyou;
          const s = api && api.state;
          if (s && s.connectCode !== "TESTCD") {
            s.playerId = "framediff-fixture-player";
            s.connectCode = "TESTCD";
            if (typeof api.refresh === "function") api.refresh();
          }
          return !!document.querySelector(".sitegrid");
        })()
        """,
        selector=".sitegrid",
        own={},
    ),
    State(
        # ② 店铺页：AL′ 原来的那一个状态，原样保留（否则老基准全废，看不出「只多了两个状态」）
        name="shop",
        script=r"""
        (() => {
          document.querySelector('.sitecard[data-site="alley"]')?.click();
          const s = window.__laoyou && window.__laoyou.state;
          if (!s) return false;
          s.gradeLevel = 1;
          s.cash = 30000;
          return true;
        })()
        """,
        selector=".pane[data-pane='shop']",
        own={"gradeLevel": 1, "cash": 30000},
    ),
    State(
        # ③ 日结单：批 BG′ 把流失原因从一句字符串改成三条计数，这一屏是它的唯一出口
        name="closing",
        script=r"""
        (() => {
          const s = window.__laoyou && window.__laoyou.state;
          if (!s) return false;
          const q = 6, p = 3, w = 2;
          s.phase = "closing";
          s.dayReport = {
            month: 3, day: 12, served: 41, lost: q + p + w, revenue: 410,
            satSum: 41 * 78, satCount: 41, avgSat: 78,
            lostQueue: q, lostPrice: p, lostWait: w,
            // 批 IA′（解 P668）：`.dayfoot` 直接念 `rep.cash`，缺这个字段就印 `¥NaN`。
            // 真玩不会（`recordDay()` 写它），但**夹具不完整会掩盖真问题** —— 以后凡是
            // 打烊单新读一个字段，这里都要跟着补，`pin.json` 里能读到实读值。
            cash: 30000,
          };
          s.flow.lostQueue = q; s.flow.lostPrice = p; s.flow.lostWait = w;
          s.gradeLevel = 1;
          s.cash = 30000;
          return true;
        })()
        """,
        selector=".daybox",
        own={"gradeLevel": 1, "cash": 30000},
    ),
    State(
        # ③b 日结单 · 「等不及」为主因（批 MB3′，解 P734）
        #
        # 为什么必须单列：上面那个 `closing` 夹具的流失主因是 `price`（6/3/2 里 p 与 q 打平但
        # `top` 先判 price），`top === "wait"` 那一支**永远走不到** ⇒ 批 OA2′ 新增的
        # 「N 位是等不及 —— …」与它后面的 `waitClause` 在帧差里一张都拍不到，18 张全 0 px 是
        # 「门对那一支是盲的」，不是「改得好」。这一格把 `lostWait` 写成主因。
        #
        # 口径：`dayNoteBody()` 要先过 `lost / (served + lost) > 0.3`，再按
        # `top = p >= q && p >= w ? "price" : q >= w ? "queue" : "wait"` 分流 ⇒ 这里
        # served 30 / lost 14（31.8%）、w 9 > q 3 > p 2 才落在 wait 那一支。
        # 不带 `marketId`：行情句会插在「等不及」后面，让这一格同时测两件事，红的时候分不清。
        name="closing-wait",
        script=r"""
        (() => {
          const s = window.__laoyou && window.__laoyou.state;
          if (!s) return false;
          const q = 3, p = 2, w = 9;
          s.phase = "closing";
          s.dayReport = {
            month: 5, day: 8, served: 30, lost: q + p + w, revenue: 300,
            satSum: 30 * 72, satCount: 30, avgSat: 72,
            lostQueue: q, lostPrice: p, lostWait: w,
            cash: 30000,
          };
          s.flow.lostQueue = q; s.flow.lostPrice = p; s.flow.lostWait = w;
          s.gradeLevel = 1;
          s.cash = 30000;
          return true;
        })()
        """,
        selector=".daybox",
        own={"gradeLevel": 1, "cash": 30000},
    ),
    State(
        # ③c 日结单 · 「门口站满了」为主因（批 MB3′，解 P734）
        #
        # 与 ③b 成对：`queue` 那一支同样从来拍不到（老夹具主因是 price）。两格一起加，
        # 流失主因的三个分支里就有两个在门里有画面了；`price` 那支由老 `closing` 覆盖。
        # 口径：q 11 > w 3 ⇒ `top === "queue"`；served 34 / lost 16 = 32% > 30%。
        name="closing-queue",
        script=r"""
        (() => {
          const s = window.__laoyou && window.__laoyou.state;
          if (!s) return false;
          const q = 11, p = 2, w = 3;
          s.phase = "closing";
          s.dayReport = {
            month: 7, day: 21, served: 34, lost: q + p + w, revenue: 340,
            satSum: 34 * 74, satCount: 34, avgSat: 74,
            lostQueue: q, lostPrice: p, lostWait: w,
            cash: 30000,
          };
          s.flow.lostQueue = q; s.flow.lostPrice = p; s.flow.lostWait = w;
          s.gradeLevel = 1;
          s.cash = 30000;
          return true;
        })()
        """,
        selector=".daybox",
        own={"gradeLevel": 1, "cash": 30000},
    ),
    State(
        # ④ 配方页 · 招牌段：批 BI′ 在这一屏加了「招牌 · 门口立一块」
        #    （`panels.ts:346-348` 的 `.sechd[data-sigsum]` + `[data-sigscope]` + `[data-signature]`）
        #
        # 为什么必须单列一个状态：P551 的教训原话是「帧差 0 px 只在没动界面时才算证据」。
        # BI′ 改的正是这一屏，而 setup / shop / closing 三屏都不含那一段 ——
        # 只跑那三个，招牌那段被改坏了也照样 0 px（那就是又写了一次假绿）。
        #
        # **这一格的选择器一个字都不许动**：它是老基准 `baseline/recipe/` 的镜头。
        # 批 BQ′ 解 P564（同一屏的另外两块也在动）走的是**加两格**，不是改这一格。
        name="recipe",
        script=RECIPE_PIN,
        # 只截招牌那一段本身（`[data-signature]`），不截整个 `.pane[data-pane='recipe']`：
        # 配方页整屏高 2608px，但只有上半截有内容，招牌与售价那两块落在
        # `.pane` 的不可见区域里 —— 截整屏会得到一大片空白，招牌被改坏了也看不出来。
        # Playwright 的元素截图会先把目标滚进视口，所以这一段能被拍到。
        selector="[data-signature]",
        own=dict(RECIPE_OWN),
    ),
    State(
        # ⑤（批 BQ′ 新增，解 P564）配方页 · 售价块：`每碗 [滑条] 12`
        #
        # 为什么不接着用 ④：④ 的镜头只框住招牌那一段（`[data-signature]`），
        # 售价滑条就在它下面 6 px 处，却完全在画面外 —— 有人把滑条删了、把「每碗」
        # 改成别的字、把数字 `<b data-pricev>` 拿掉，④ 都照样 0 px。
        #
        # 为什么截 `label.sl` 而不是 `input[data-price]`：Chromium 里截一个
        # `<input type=range>` 元素，落盘常常是**空心的**（原生控件画在合成层，
        # 元素截图拿不到轨道与滑块）。它的外层 `<label class="sl">` 把「每碗」、
        # 轨道、数字 `<b data-pricev>` 包在一起，是一块能独立说清的区域。
        # `:has()` 只挑「里面含 data-price 的那个 .sl」，因为汤底/米粉的滑条也用 `.sl`。
        name="recipe-price",
        script=RECIPE_PIN,
        selector="label.sl:has(input[data-price])",
        own=dict(RECIPE_OWN),
    ),
    State(
        # ⑥（批 BQ′ 新增，解 P564）配方页 · 右栏实时评分：大分数 + 段位字母
        #
        # `.scorebig` 里是 `<b data-scorebig>` 与 `<span data-grade>`；它是整页里
        # 唯一会因为「改配方」而变的一块，也是玩家判断「这碗值不值」的依据。
        # 截它的容器而不是 `<b data-scorebig>` 单个节点：段位字母不在 `<b>` 里面。
        name="recipe-score",
        script=RECIPE_PIN,
        selector=".scorebig",
        own=dict(RECIPE_OWN),
    ),
    State(
        # ⑦（批 MB41′ 新增，解 P1109）账本页 · 有月报（当期口径 + 老档口径各一条）
        #
        # 为什么必须进镜头：批 MB38′ 在这一屏的每条月报下面插了「账外五笔」一行与「合计」一行
        # （`panels/ledger.ts` 的 `monthSplitHtml`），而这一屏**从来不在 STATES 里** ——
        # 于是「把五行删掉」「把合计算错」「把老档的 — 画成 ¥0」三种改法，帧差门一张都拍不到。
        #
        # 为什么塞**两条**记录：当期口径那条有 `offBook` 五项（画钱），老档那条没有
        # （画「—」）。只放一条当期记录，`yuanOrDash(null)` 那一支在门里永远没有画面，
        # 而它正是「老档看起来像亏了/像零」这类回归的落点。
        #
        # 确定性：`s.months` 整个换掉（不是 push），面板缓存键里有 `s.months.length`，
        # 所以长度从 0 → 2 必然重画；金额、客流、满意度全是常数，没有 `Date.now()` 派生值。
        # `gradeLevel` / `cash` 照 P562 的规矩由这一屏自己声明（不写进 PIN）。
        name="ledger",
        script=r"""
        (() => {
          const s = window.__laoyou && window.__laoyou.state;
          if (!s) return false;
          s.gradeLevel = 1;
          s.cash = 30000;
          // 顺序：老记录在前、当期在后 —— 账本页是 `slice(-8).reverse()`，后塞的排最上。
          s.months = [
            {
              // 老档口径：`offBook` 那五个字段**根本不存在**（模拟里 P1097 之前记的月报就这样）
              month: 2, revenue: 12000, customers: 300, lost: 40, avgSat: 70,
              wages: 2000, rent: 1500, profit: 4000, target: 12000, grade: "C",
            },
            {
              month: 3, revenue: 20000, customers: 420, lost: 33, avgSat: 78,
              wages: 3000, rent: 1500, branchCost: 3000, branchRevenue: 3000,
              rivalGift: 120, upkeep: 180, profit: 8100, target: 18000, grade: "B",
              packRevenue: 813, retailRevenue: 431, contestPrize: 1200,
              eventCash: 350, giftReceived: 97,
            },
          ];
          return true;
        })()
        """,
        selector=".pane[data-pane='ledger']",
        own={"gradeLevel": 1, "cash": 30000},
    ),
    State(
        # ⑧（批 MB41′ 新增，解 P1109）日结单 · 今天**有零售**
        #
        # 为什么必须单列：批 MB38′ 在营业额后面加了「（含零售 ¥431）」这句旁注
        # （`hud.ts` 的 `dayRevenueNote`，节点 `[data-day-rev-sub]`）。它只在
        # `dayReport.retailNet > 0` 时出字，而老的 `closing` / `closing-wait` /
        # `closing-queue` 三个夹具都没有 `retailNet` ⇒ 这句旁注在门里**一个字都没拍到过**。
        # 有人把它删了、把脉络接错、或者让它变成天天的「（含零售 ¥0）」，24 张全 0 px。
        #
        # 数值口径照真实现：`recordDay()` 里 `rec.revenue = Math.round(rec.revenue + rt.net)`
        # （`sim/state.ts`），所以营业额 410 + 零售 431.25 记成 841，旁注写 ¥431。
        # 其余字段与老 `closing` 逐字相同（流失主因仍是 price），改坏了才好归因。
        # 镜头沿用 `closing` 的 `.daybox`，不另造选择器。
        name="closing-retail",
        script=r"""
        (() => {
          const s = window.__laoyou && window.__laoyou.state;
          if (!s) return false;
          const q = 6, p = 3, w = 2;
          s.phase = "closing";
          s.dayReport = {
            month: 3, day: 12, served: 41, lost: q + p + w, revenue: 841,
            satSum: 41 * 78, satCount: 41, avgSat: 78,
            lostQueue: q, lostPrice: p, lostWait: w,
            cash: 30000,
            // 这句旁注的唯一来源（`dayRevenueNote` 直接读它，界面不算数）
            retailNet: 431.25,
          };
          s.flow.lostQueue = q; s.flow.lostPrice = p; s.flow.lostWait = w;
          s.gradeLevel = 1;
          s.cash = 30000;
          return true;
        })()
        """,
        selector=".daybox",
        own={"gradeLevel": 1, "cash": 30000},
    ),
]

# 哪些状态活在面板里（要先把面板打开才截得到）。值是**面板页签 id**，不是状态名 ——
# `recipe-price` / `recipe-score` 与 `recipe` 同在配方页（`data-tab2="recipe"`），
# 只是镜头各自框一小块。写错这里的话截图会落在一张没画的空面板上（整块透明），
# 而基准也会照着那张空图存下来 —— 那种假绿正是这一批要堵的。
#
# 批 MB41′（P1109）加了 `ledger`：账本页是面板里的一页（`panels.ts:100`
# `<section class="pane" data-pane="ledger" hidden>`），不进这张表，`capture()` 就不会去切页签，
# 截到的是**仍然 hidden 的空白 pane** —— 空图照样能存成基准，而且以后每次都绿。
PANE_OF: dict[str, str] = {
    "shop": "shop",
    "ledger": "ledger",
    "recipe": "recipe",
    "recipe-price": "recipe",
    "recipe-score": "recipe",
}


def enter_and_pin(page, state: str) -> None:
    """走到某个状态。建店那一屏必须在选铺位**之前**截，所以它不点 sitecard。

    批 BQ′ / P562：这个函数**不再**钉状态了（原来它末尾 `page.evaluate(PIN)`）。
    「开门」是一件事，「这屏钉在第几段、多少钱」是另一件事 —— 后者搬回 `capture()`，
    紧挨着各状态自己的脚本，才能被逐格核对（见 `pin_mismatches`）。
    """
    if state == "setup":
        page.wait_for_timeout(1200)
        page.evaluate(STATES[0].script)
        page.wait_for_timeout(300)
        return

    # 其余状态都要先开门：选巷内小店 → 选配菜 → 开张 → 关引导
    page.evaluate("() => document.querySelector('.sitecard[data-site=\"alley\"]')?.click()")
    page.wait_for_timeout(250)
    page.evaluate("() => document.querySelector('[data-chips] .chip')?.click()")
    page.wait_for_timeout(250)
    page.evaluate("() => document.querySelector('[data-open]')?.click()")
    page.wait_for_timeout(400)
    page.evaluate("() => document.querySelector('.gbtn.ghost')?.click()")
    page.wait_for_timeout(600)


def wait_fonts(page, timeout_ms: int = 4000) -> bool:
    """等像素字体真的上屏（批 BL′，这一条是「帧差门有 51–108 px 抖动」的真正病根）。

    来历：把状态矩阵加进去之后，`closing/1440x900` 同一次构建连跑两遍差 51 个像素，
    `setup/*` 差 451–5207。抓对比图看，差的全是**文字边缘**（最大通道差 52/255），
    字形轮廓没变、抗锯齿的灰阶变了 —— 典型的「截图时字体还在换」。

    `index.html` 里的是 `@font-face`（`fusion-pixel-12px-proportional-sc` 694 KB woff2），
    首次加载是异步的：第一遍跑要下载、第二遍走缓存，落盘时机不同，截到的就是
    「换字体前」与「换字体后」两张图。`document.fonts.ready` 就是等这件事的钩子。

    为什么不用「把 `--stage-scale` 钉成 1」那条更粗暴的写法：实测钉成 1 之后
    `shop` 那屏的元素截图变成 **894×13047**（面板在全尺寸下真的很长），
    跨视口就不再是同尺寸可比 —— 那是另一种假绿。等字体才是对症的。
    """
    try:
        page.wait_for_function(
            "() => document.fonts && document.fonts.status === 'loaded'",
            timeout=timeout_ms,
        )
        return True
    except Exception:  # noqa: BLE001 - 字体超时不该让整个门崩，但要在报告里留痕
        return False


def settle(page, selector: str | None, timeout_ms: int = 4000) -> dict:
    """截图前的静定纪律（批 MB13′ / P820）：字体 → 动画 → 布局连读两次一致。

    三件事分别对应一类「以前分不清的抖动」：

    1. `document.fonts.ready`：像素字体（694 KB woff2）是**异步**上屏的。`wait_fonts()`
       查的是 `document.fonts.status === 'loaded'`，但那个状态在**字体还没被请求**时也是
       `loaded` —— 于是有窗口期：先判绿、再上字、再重排。这里直接 await `fonts.ready`，
       并且真的**等 promise**（`page.evaluate` 会等返回的 Promise）。
    2. `animation-play-state: paused` + `transition: none`：把「还在动」这种不确定性按住。
       这里用 paused 而不是 `animation: none` —— 后者会把 `animation-fill-mode` 的收尾状态
       一起抹掉（某些屏靠 keyframes 定终态），那是另一种假绿。
    3. **布局签名连读两次相同**（中间隔双 rAF）：`.sitegrid` 这类 `flex:1 1 auto` 容器，
       高度取决于兄弟节点 —— 兄弟还在长的时候，一次读到的「高度」只是那一刻的快照。
       两次一致才算稳；预算轮（默认 40，`FRAMEDIFF_SETTLE_ROUNDS` 可降）还不稳就
    `stable=False` —— 批 MB14′ / P832 起它**不再是留痕，而是判红**。

    返回 `{"fonts": bool, "stable": bool, "rounds": int, "sig": str, "selector": str|None}`。
    """
    out = {"fonts": False, "stable": False, "rounds": 0, "sig": "", "selector": selector}
    try:
        page.evaluate("() => (document.fonts ? document.fonts.ready.then(() => true) : true)")
        out["fonts"] = True
    except Exception:  # noqa: BLE001 - 字体等不到不该让门崩，但要留痕
        out["fonts"] = False
    try:
        page.add_style_tag(content=SETTLE_CSS)
    except Exception:  # noqa: BLE001
        pass
    try:
        res = page.evaluate(SETTLE_JS, selector) or {}
        out.update({"stable": bool(res.get("stable")), "rounds": int(res.get("rounds") or 0),
                    "sig": res.get("sig") or ""})
    except Exception as exc:  # noqa: BLE001
        out["error"] = str(exc)
    return out


def capture(
    url: str,
    out: Path,
    states: list[State],
    seed_pin: bool = True,
    use_settle: bool = True,
) -> tuple[str, list[dict], list[dict]]:
    from playwright.sync_api import sync_playwright

    out.mkdir(parents=True, exist_ok=True)
    browser_name = ""
    font_ready: list[dict] = []
    pin_rows: list[dict] = []
    settle_rows: list[dict] = []
    with sync_playwright() as pw:
        browser = None
        # 批 BL′：这三条启动参数是「帧差门跨 run 不稳」的第二个病根。
        #
        # 症状：同一份构建连跑两遍，`closing` 的日结单右上角「第 1 年 · 4 月 · 12 日」
        # 那行字会差 29–163 个像素（最大通道差 53–110/255），字形轮廓没变、灰阶变了。
        # 排查过程（`game/.tmp_jitter*.py` 两轮实验）：同页连拍三张 0 px、关掉所有动画
        # 0 px、重载 0 px —— 说明不是动画、不是内容；但只要换成 framediff 的跑法
        # （一个 browser 里先跑 375 与 768 再跑 1440）就复现。
        #
        # 原因：Chromium 默认对这些字号用 LCD 次像素抗锯齿，而 `#stage` 是
        # `transform: scale(1.1719)` 的非整数缩放 —— 次像素相位取决于该字形在
        # GPU 光栅缓存里的落点，跨进程/跨视口复用时相位会变。
        # 关掉次像素与 hinting 之后，字形只用灰度抗锯齿，落点变得确定。
        for kwargs in (
            {
                "args": [
                    "--force-device-scale-factor=1",
                    "--disable-lcd-text",
                    "--disable-font-subpixel-positioning",
                    "--font-render-hinting=none",
                ]
            },
            {"channel": "msedge"},
            {"channel": "chrome"},
        ):
            try:
                browser = pw.chromium.launch(**kwargs)
                browser_name = kwargs.get("channel", "bundled-chromium")
                break
            except Exception:  # noqa: BLE001 - 逐个候选试
                continue
        if browser is None:
            raise RuntimeError("无可用浏览器")

        for w, h in VIEWPORTS:
            for st in states:
                ctx = browser.new_context(viewport={"width": w, "height": h}, device_scale_factor=1)
                if seed_pin:
                    # 批 MB13′ / P820：名字种子钉死（必须**在 new_page/goto 之前**注册，
                    # 否则 `ui/setup.ts:50` 那行 `Date.now()` 已经取到真时间了）。
                    ctx.add_init_script(SEED_PIN)
                page = ctx.new_page()
                page.goto(url, wait_until="load", timeout=30000)
                # 批 MB50′ 起：新档首屏要等玩家第一次点按才拉 Phaser（canvas 随之出现）；这里模拟这次交互信号。
                page.evaluate("window.dispatchEvent(new PointerEvent('pointerdown', { bubbles: true }))")
                page.wait_for_selector("#game canvas", timeout=15000)
                page.wait_for_timeout(1200)
                # 批 BL′：先等像素字体真上屏，再走状态 —— 见 wait_fonts 的注释
                ready = wait_fonts(page)
                font_ready.append({"state": st.name, "viewport": f"{w}x{h}", "fonts_loaded": ready})
                enter_and_pin(page, st.name)

                if st.name == "setup":
                    # 建店那一屏在开张之前，没有「第几段 / 多少钱」可钉（`own` 是空的），
                    # 它也不该被刷新 —— 记一行 skipped，让报告里能看出「这一格是跳过的，
                    # 不是对上了」。
                    page.evaluate(st.script)
                    page.wait_for_timeout(450)
                    pin_rows.append(
                        {
                            "state": st.name,
                            "viewport": f"{w}x{h}",
                            "skipped": True,
                            "own": st.own,
                            "actual": None,
                            "refresh": None,
                            "mismatches": [],
                        }
                    )
                else:
                    # 顺序（批 BQ′ / P562）：装计数器 → 公共帧 → 这一屏自己的声明 →
                    # **刷一次** → 收尾（清 toast / 压平日结单遮罩）→ 读回实际值。
                    page.evaluate(COUNT_REFRESH)
                    page.evaluate(PIN)
                    page.wait_for_timeout(200)
                    page.evaluate(st.script)
                    page.wait_for_timeout(200)
                    page.evaluate(REFRESH_ONCE)
                    page.wait_for_timeout(300)
                    page.evaluate(AFTER_REFRESH)
                    got = page.evaluate(READ_PIN) or {}
                    row = {
                        "state": st.name,
                        "viewport": f"{w}x{h}",
                        "skipped": False,
                        "own": st.own,
                        "actual": {"gradeLevel": got.get("gradeLevel"), "cash": got.get("cash")},
                        "refresh": got.get("refresh"),
                        "mismatches": pin_mismatches(st.own, got, int(got.get("refresh") or 0)),
                    }
                    pin_rows.append(row)

                    pane = PANE_OF.get(st.name)
                    if pane:
                        # 面板里的状态：数据已经摆好，现在开面板切到那一页（面板打开时才画）。
                        page.evaluate("() => document.querySelector('[data-tab=\"recipe\"]')?.click()")
                        # 批 MB58′ 收口（主窗补，2026-12-17）：面板是动态 import（MB50′），
                        # 冷启动时第一次点击后 300ms 未必已挂上 —— 曾偶发「点完 tab 没开面板，
                        # 截图变成整页 375x667 而不是 pane（尺寸变了 (349,20533)→(375,667)）」。
                        # 等面板真的开了再点页签、再等目标 pane 出现。
                        try:
                            page.wait_for_selector(".modal:not([hidden]) [data-tab2]", timeout=5000)
                        except Exception:  # noqa: BLE001
                            pass
                        page.wait_for_timeout(300)
                        page.evaluate(f"() => document.querySelector('[data-tab2=\"{pane}\"]')?.click()")
                        # 批 MB79′（2026-12-20，主窗收口补）：手机配方页改成四个子页签
                        # `[data-recipe-sub]`（调味/火候/粉型/售价），售价滑条在「售价」子页、
                        # 招牌 `[data-signature]` 收在折叠 `<details data-rfold="signature">` 里；
                        # 桌面版没有子页签。按镜头目标所在的子页/折叠切过去再拍——只动「怎么走到这一格」，
                        # 镜头选择器一个字没改（`recipe` 仍是 `[data-signature]`，`recipe-price` 仍是
                        # `label.sl:has(input[data-price])`，`recipe-score` 仍是 `.scorebig`）。
                        page.evaluate(
                            """(sel) => {
                              const t = document.querySelector(sel);
                              if (!t) return;
                              const sub = t.closest('[data-rsubpane]');
                              const name = sub && sub.dataset ? sub.dataset.rsubpane : '';
                              if (name) {
                                const btn = document.querySelector('[data-recipe-sub="' + name + '"]');
                                if (btn) btn.click();
                              }
                              const det = t.closest('details');
                              if (det && !det.open) det.open = true;
                            }""",
                            st.selector,
                        )
                        try:
                            page.wait_for_selector(st.selector, timeout=5000)
                        except Exception:  # noqa: BLE001
                            pass
                        page.wait_for_timeout(450)

                # 换完面板文字会再触发一次排版，字体状态可能又变了 —— 再等一次（便宜）
                wait_fonts(page, 1500)
                # 批 MB13′ / P820：截图前过一遍静定纪律（字体 → 暂停动画 → 布局连读两次一致）。
                # 记进 settle_rows：`stable=False` 的格子即使像素相同也要在报告里留痕 ——
                # 「这次碰巧拍到了静止的一帧」不等于「这一屏是稳的」。
                settle_row = {"state": st.name, "viewport": f"{w}x{h}", "ran": use_settle}
                if use_settle:
                    settle_row.update(settle(page, st.selector))
                settle_rows.append(settle_row)
                target = (page.query_selector(st.selector) if st.selector else None) or page
                sub = out / st.name
                sub.mkdir(parents=True, exist_ok=True)
                target.screenshot(path=str(sub / f"{w}x{h}.png"))
                ctx.close()
        browser.close()
    (out.parent / "fonts.json").write_text(
        json.dumps(font_ready, ensure_ascii=False, indent=1), encoding="utf-8"
    )
    (out.parent / "settle.json").write_text(
        json.dumps(
            {
                "seed_pin": SEED_PIN_MS if seed_pin else None,
                "use_settle": use_settle,
                "rows": settle_rows,
                "unstable": [r for r in settle_rows if r.get("ran") and not r.get("stable")],
            },
            ensure_ascii=False,
            indent=1,
        ),
        encoding="utf-8",
    )
    return browser_name, pin_rows, settle_rows


def diff(now: Path, base: Path, boxes: list[tuple[int, int, int, int]]):
    from PIL import Image, ImageChops

    a = Image.open(now).convert("RGB")
    b = Image.open(base).convert("RGB")
    if a.size != b.size:
        return {"size_mismatch": True, "now": a.size, "baseline": b.size, "outside": -1, "total": -1}
    d = ImageChops.difference(a, b)
    gray = d.convert("L")
    # 把允许矩形涂黑（等于「这一块不算」）
    for x, y, w, h in boxes:
        for yy in range(max(0, y), min(gray.height, y + h)):
            for xx in range(max(0, x), min(gray.width, x + w)):
                gray.putpixel((xx, yy), 0)
    hist = gray.histogram()
    total_changed = sum(hist[1:])
    outside = total_changed
    bbox = gray.getbbox()
    return {
        "size_mismatch": False,
        "now": a.size,
        "baseline": b.size,
        "outside": outside,
        "total": sum(ImageChops.difference(a, b).convert("L").histogram()[1:]),
        "bbox": bbox,
    }


def state_redness(report: dict) -> dict:
    """把报告折成「每个状态有几张视口全红」（批 BT′ / P442）。

    「全红」= 这张图的所有变化像素都在允许框**外面**且总变化 > 0 —— 那不是「改了几个字」，
    那是「整张图对不上」，最可能的原因是基准已经过期（例如舞台比例改了、基准还是旧的）。
    """
    out: dict = {}
    for name, r in report.get("shots", {}).items():
        state = name.split("/")[0]
        slot = out.setdefault(state, {"viewports": 0, "fully_red": 0, "red": 0})
        slot["viewports"] += 1
        if r.get("size_mismatch"):
            slot["fully_red"] += 1
            slot["red"] += 1
            continue
        total = r.get("total") or 0
        outside = r.get("outside") or 0
        if outside > 0:
            slot["red"] += 1
        if total > 0 and outside == total:
            slot["fully_red"] += 1
    return out


def unique_prev_dir() -> Path:
    """这一轮要备份到哪个目录（批 MB21′，解 P897）。

    **病根**：名字带的是秒级时间戳，一批里连着重存两次（本仓批 MB20′ 真发生）
    会算出同一个名字 —— 第二次就落进同一个目录，第一份旧基准被覆盖；
    `--only setup` 再存一次也照样撞。备份是「老基准唯一的一份」，名字必须唯一。

    做法：撞名就加 `-2` / `-3`……；**不删任何旧备份**（要清理由人决定）。
    """
    base = "baseline.prev." + datetime.now().strftime("%Y%m%d%H%M%S")
    out = EVIDENCE / base
    n = 1
    while out.exists():
        n += 1
        out = EVIDENCE / (base + "-%d" % n)
    return out

def stale_states(now: dict, prev: dict) -> list:
    """连续两次都「所有视口全红」的状态 —— 基准可能该重存了（P442）。

    只提醒、不改判定：红还是红，判定权在 `--allow` 与重存基准这两步人手里。
    """
    out = []
    for state, info in now.items():
        p = prev.get(state) or {}
        if not p.get("viewports") or not info.get("viewports"):
            continue
        if info["fully_red"] == info["viewports"] and p.get("fully_red") == p.get("viewports"):
            out.append(state)
    return out


def load_last_run() -> dict:
    try:
        return json.loads(LAST_RUN.read_text(encoding="utf-8")).get("states", {})
    except Exception:  # noqa: BLE001 —— 第一次跑没有这份文件
        return {}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default=pw_url())
    ap.add_argument("--save-baseline", action="store_true", help="把这次截图存成基准（改了外观且确认没问题时才用）")
    ap.add_argument("--allow", action="append", default=[], help='允许变化的矩形："x,y,w,h"（CSS 像素），可重复')
    ap.add_argument("--only", action="append", default=[], help="只跑这些状态（可重复，也可写 --only a,b）")
    # 批 MB13′ / P820：两个后门只为判别力（`mb13b_probe.py` 要用它们把病注回去）。
    # 正常跑门不要带 —— 不带就是「种子钉死 + 静定纪律」都在。
    ap.add_argument("--no-seed-pin", action="store_true", help="（判别力用）不钉名字种子 —— 恢复 P820 那 32 px 抖动")
    ap.add_argument("--no-settle", action="store_true", help="（判别力用）跳过截图前的静定纪律")
    # 批 MB14′ / P832 + P839：`unstable` 从「留痕」升级成「判红」。
    # 允许几张由人显式开口 —— 默认 0，因为「没等到静止」的截图不能用；
    # 真在慢机器上跑出 1–2 张，用 --allow-unstable 2 并把数字写进提交信息。
    ap.add_argument(
        "--allow-unstable",
        type=int,
        default=0,
        help="允许几张「没在预算内静定」的格子（默认 0：静不下来就是不能用）",
    )
    args = ap.parse_args()

    # 批 BT′ / P527：两个窗口共享一个 game/dist，先报清「这次比的是哪一份包」。
    stamp = read_stamp()
    print(f"[framediff] 包：{stamp_words(stamp)}")
    print(f"[framediff] 目标：{args.url}")
    # 批 MB41′（F6）：期望分支 env > 当前目录的 git > SKIP，三档都报出来。
    # 用**当前目录**而不是 ROOT：换目录跑就能演示 SKIP 那一档（从别处跑不会误报成「期望不符」）。
    # 它**只是提示，不判红**：这一支门常被拿来对照另一棵树的 dist（preview 服的是构建产物），
    # 树不一致是环境常态、不是回归；真红在这里会教人天天 --allow 忽略。
    want_branch, want_from = expected_branch()
    print(
        "[framediff] 建树：期望分支 %s · 来源 %s · 本树 HEAD %s"
        % (want_branch or "SKIP（env 与 git 都没给，不猜分支）", want_from, head_of())
    )

    boxes: list[tuple[int, int, int, int]] = []
    for spec in args.allow:
        parts = [int(p) for p in spec.replace(" ", "").split(",")]
        if len(parts) != 4:
            print(f"[framediff] --allow 写法不对：{spec}（应为 x,y,w,h）")
            return 2
        boxes.append(tuple(parts))  # type: ignore[arg-type]

    # 批 MB41′：`--only` 接受逗号写法（`--only ledger,closing-retail`）。
    # 旧写法 `action="append"` 只认「一个 --only 一个状态」，于是任务书里那种逗号写法
    # 会被当成**一个叫 "ledger,closing-retail" 的状态**，直接报「没有匹配的状态」并
    # return 2 —— 而它的 exit code 与「跑绿了」不同、与「跑红了」相同（都是 1/2 里的 2），
    # 很容易被读成「门红了」或干脆被 `| Tee-Object` 吞掉后当成跑过。这里拆开，两种写法都认。
    only_names = [n.strip() for spec in args.only for n in spec.split(",") if n.strip()]
    states = [s for s in STATES if not only_names or s.name in only_names]
    if not states:
        print(f"[framediff] --only 没有匹配的状态；可选：{[s.name for s in STATES]}")
        return 2

    shots = EVIDENCE / "shots"
    if shots.exists():
        shutil.rmtree(shots)
    browser, pin_rows, settle_rows = capture(
        args.url, shots, states, seed_pin=not args.no_seed_pin, use_settle=not args.no_settle
    )
    print(f"[framediff] 浏览器 {browser} · 状态 {[s.name for s in states]} × 视口 {len(VIEWPORTS)} → {shots}")
    print(
        "[framediff] 夹具：名字种子 %s · 静定 %s · 不稳的格子 %d"
        % (
            "已钉 (%d)" % SEED_PIN_MS if not args.no_seed_pin else "未钉（--no-seed-pin）",
            "已过" if not args.no_settle else "跳过（--no-settle）",
            sum(1 for r in settle_rows if r.get("ran") and not r.get("stable")),
        )
    )

    # 批 BQ′ / P562：段位与现金由每一屏自己声明，这里核对「真跑出来的值 == 声明」，
    # 顺便核对每屏只 `refresh()` 一次。偏一格就**不存基准、不判绿** ——
    # 否则基准会照着「与声明不符的那一屏」存下去，下一次跑就是绿的假象。
    pin_bad = [r for r in pin_rows if r["mismatches"]]
    (EVIDENCE / "pin.json").write_text(
        json.dumps(
            {
                "url": args.url,
                "states": [s.name for s in states],
                "declared": {s.name: s.own for s in states},
                "rows": pin_rows,
                "mismatches": [
                    {"state": r["state"], "viewport": r["viewport"], "detail": r["mismatches"]} for r in pin_bad
                ],
                "ok": not pin_bad,
            },
            ensure_ascii=False,
            indent=1,
        ),
        encoding="utf-8",
    )
    if pin_bad:
        for r in pin_bad:
            print(f"[framediff] PIN 偏了 {r['state']}/{r['viewport']}：" + "；".join(r["mismatches"]))
        print(f"[framediff] 声明与真跑不一致（细目 {EVIDENCE / 'pin.json'}）—— 门红，基准未动")
        return 1
    print(f"[framediff] PIN 逐格对上（{len(pin_rows)} 行 = 状态 × 视口，setup 那格 skipped）")

    if args.save_baseline:
        # 批 BT′ / P525：重存基准是**不可挽回**的一步（老基准一删，「昨天什么样」就没了），
        # 所以先把它整套挪到 baseline.prev.<时间戳>/，再把「谁在这一步覆盖了谁」写在台面上。
        old_owner: dict = {}
        subset = len(states) < len(STATES)
        if BASELINE.exists():
            try:
                old_owner = json.loads((BASELINE / "owner.json").read_text(encoding="utf-8"))
            except Exception:  # noqa: BLE001 —— 老基准没有 owner.json 是常态
                old_owner = {}
            prev = unique_prev_dir()
            # 批 DA′（新记 P628）：`--only setup --save-baseline` 以前会把 BASELINE 整套 mv 走、
            # 再只写回 setup 一个状态 —— 其余五份基准当场消失（实测：目录里只剩 setup/ 与
            # owner.json）。重存是「不可挽回」的一步，误传一个 --only 就丢五份，这个口子必须堵。
            # 现在：**先整套复制**到 baseline.prev.*（可回滚），再就地只覆盖本次挑中的状态；
            # 只有「本次就是全部状态」时才走 mv（那是语义上的整份换代）。
            if subset:
                shutil.copytree(str(BASELINE), str(prev))
            else:
                shutil.move(str(BASELINE), str(prev))
            who = old_owner.get("cwd") or "（没写 owner.json 的旧基准）"
            action = "已备份（只覆盖本次挑中的状态）" if subset else "已挪走"
            print(f"[framediff] 旧基准{action} → {prev.name}")
            # 累积而不覆盖（P897）：把这一轮之前的备份数报出来，玩家/开发者一眼看得出没丢东西
            kept = sorted(p.name for p in EVIDENCE.glob("baseline.prev.*") if p.is_dir())
            print(f"[framediff]   现存旧基准备份 {len(kept)} 份：{kept[-1]}（最新）")
            print(f"[framediff]   上一份是 {who} 在 {old_owner.get('at', '?')} 存的；要退回去：")
            print(f"[framediff]   rm -rf {BASELINE} && mv {prev} {BASELINE}")
        BASELINE.mkdir(parents=True, exist_ok=True)
        for st in states:
            src = shots / st.name
            dst = BASELINE / st.name
            if dst.exists():
                shutil.rmtree(dst)
            shutil.copytree(src, dst)
        # 状态清单**在复制之后**按目录实况重算（`kept` 那一步按 `is_dir()` 过滤，
        # 整份换代时目录已被挪走、过滤完是空的 —— 第一版就是这么把 owner.json 写成
        # `states: []` 的，实测打印「目录里共 0 个」）。
        names = sorted(p.name for p in BASELINE.iterdir() if p.is_dir())
        owner = {
            "at": datetime.now().isoformat(timespec="seconds"),
            "cwd": os.getcwd(),
            "url": args.url,
            "states": names,
            "build": stamp,
        }
        (BASELINE / "owner.json").write_text(json.dumps(owner, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"[framediff] 基准已更新 → {BASELINE}（本次重存 {len(states)} 个状态，目录里共 {len(names)} 个）")
        return 0

    if not BASELINE.exists():
        print(f"[framediff] 还没有基准：先跑一次 --save-baseline（基准目录 {BASELINE}）")
        return 2

    report: dict = {
        "url": args.url,
        "allow": boxes,
        "states": [s.name for s in states],
        "shots": {},
        "cheatsheet": "eye_gate 数颜色，这一份逐状态比像素",
        # 批 MB13′ / P820：把「这次截图前静定了没有」一起落盘。
        # 批 MB14′ / P832 + P839：它**不再只是留痕** —— 下面 `failed` 段会把
        # `unstable` 非空直接判红（默认允许 0 张），因为「碰巧拍到静止的一帧」
        # 不等于「这一屏是稳的」。要区分两种情况看这里：
        #   `unstable` 非空 ⇒ 没等到静止（读数不可信）；空但红了 ⇒ 静了还是差（真回归）。
        "settle": {
            "seed_pin": None if args.no_seed_pin else SEED_PIN_MS,
            "use_settle": not args.no_settle,
            "rows": settle_rows,
            "unstable": [r for r in settle_rows if r.get("ran") and not r.get("stable")],
        },
    }
    failed: list[str] = []

    # 批 MB14′ / P832 + P839：静不下来的格子直接算失败 —— 之前只写进报告，
    # 于是「真抖了、但两次像素恰好一样」时门还是绿的（P832 的原话）。
    unstable_rows = report["settle"]["unstable"]
    report["allow_unstable"] = args.allow_unstable
    if len(unstable_rows) > args.allow_unstable:
        for row in unstable_rows[:10]:
            print(
                "  UNSTABLE %s/%s：轮数 %s 仍没静定 ⇒ 这张不能用（像素相同也不算过）"
                % (row.get("state"), row.get("viewport"), row.get("rounds"))
            )
        print(
            "[framediff] 不通过：%d 张没在预算内静定（--allow-unstable 现在是 %d）"
            % (len(unstable_rows), args.allow_unstable)
        )
        print("[framediff]   先看 settle.json 的 rows：rounds 打满预算且 sig 一直在变的那一张就是它")
        failed.append("unstable×%d" % len(unstable_rows))

    checked = 0
    for st in states:
        for w, h in VIEWPORTS:
            # 报告键与基准路径都按「状态名/视口」排：红了第一眼就知道是哪一屏
            # （`bl_probe.py` 的 p551_report_names_state / p551_baseline_per_state
            #  是照这两行字面查的 —— 别把它们改成 f-string 内联，否则门会假红）
            state = st.name
            name = f"{state}/{w}x{h}.png"
            now = shots / name
            base = BASELINE / state / f"{w}x{h}.png"
            if not base.exists():
                print(f"[framediff] 基准里没有 {name}（基准是旧的？重跑一次 --save-baseline）")
                return 2
            r = diff(now, base, boxes)
            report["shots"][name] = r
            checked += 1
            if r["size_mismatch"]:
                print(f"  FAIL {name}: 尺寸变了 {r['baseline']} → {r['now']}")
                failed.append(name)
                continue
            mark = "ok  " if r["outside"] == 0 else "FAIL"
            if r["outside"] != 0:
                failed.append(name)
            print(f"  {mark} {name}: 允许外变化 {r['outside']} px · 总变化 {r['total']} px · 边界 {r['bbox']}")

    report["failed"] = failed
    report["build"] = stamp

    # 批 BT′ / P442：把「这次每个状态红了几张」留下来，下一次跑才有东西可对照。
    # 连续两次「所有视口全红」= 整张图对不上，最可能是基准过期（不是这次改坏了），
    # 这时给出**一步到位**的提示，而不是让人自己去猜该不该重存基准。
    now_red = state_redness(report)
    prev_red = load_last_run()
    stale = stale_states(now_red, prev_red)
    report["states_redness"] = now_red
    report["stale"] = stale
    LAST_RUN.parent.mkdir(parents=True, exist_ok=True)
    LAST_RUN.write_text(
        json.dumps(
            {"at": datetime.now().isoformat(timespec="seconds"), "url": args.url, "states": now_red},
            ensure_ascii=False,
            indent=1,
        ),
        encoding="utf-8",
    )
    (EVIDENCE / "framediff-report.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    if stale:
        print(f"[framediff] 注意：{', '.join(stale)} 连续两次「所有视口全红」—— 基准可能过期了。")
        print("[framediff]   先确认是基准旧了还是这次改坏了；确认是基准旧了才重存：")
        print(f"[framediff]   python -X utf8 tools/gate/framediff_probe.py --url {args.url} --only {stale[0]} --save-baseline")
    if failed:
        print(f"[framediff] 不通过：{', '.join(failed)} —— 要么把变化圈进 --allow，要么确认后重存基准")
        return 1
    print(f"[framediff] 全通过（{checked} 张 = {len(states)} 状态 × {len(VIEWPORTS)} 视口，允许外逐点相同）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
