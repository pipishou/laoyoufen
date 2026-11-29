# -*- coding: utf-8 -*-
"""帧差回归门（批 AL′，2026-11-25；批 BL′ 扩成状态矩阵，解 P551）。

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
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
GAME = ROOT / "game"
EVIDENCE = GAME / "data" / "evidence" / "framediff"
BASELINE = EVIDENCE / "baseline"

# 三个视口：手机、平板、桌面。与 eye_gate 的取法一致，便于两把尺子对得上。
VIEWPORTS = [(375, 667), (768, 1024), (1440, 900)]

# 钉死状态：这些字段都只影响面板上的字，不会引起模拟推进（phase 停在 prep）
PIN = r"""
(() => {
  const s = window.__laoyou && window.__laoyou.state;
  if (!s) return false;
  s.phase = "prep";
  s.month = 3; s.day = 12;
  s.cash = 30000; s.reputation = 62; s.price = 10;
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
  s.gradeLevel = 1;
  s.shopName = "老友粉店";
  window.__laoyou.refresh();
  // 开场那条 toast 上的店名是开局随机取的（秀灵／中山路…），不清掉画面每跑都不一样。
  const box = document.getElementById("toasts");
  if (box) { box.innerHTML = ""; box.style.display = "none"; }
  return true;
})()
"""

# 建店那一步没法用 PIN（它发生在选铺位之前），所以状态自带一段「怎么到达这里」的脚本。
# 每一项：(状态名, 到达脚本, 截图目标选择器 / None 表示整页)
STATES: list[tuple[str, str, str | None]] = [
    (
        # ① 建店卡：三张铺位卡（批 BH′ 在这一屏加了「一天最多约 N 碗」）
        #
        # 只截 `.sitegrid` 而不是整个 `.setupbox`：名字候选是用 `Date.now()` 做种子生成的
        # （`ui/setup.ts:55 const seed = `${Date.now()}``），每跑一次 chips 上的字都不一样。
        # 整屏截会因为「换一批」那几个名字而永远红 —— 那是随机数，不是回归。
        # 这一屏要钉的是三张卡（座位/灶/月租/日产能/起步档），名字区与它无关。
        "setup",
        r"""
        (() => {
          const box = document.getElementById("toasts");
          if (box) { box.innerHTML = ""; box.style.display = "none"; }
          return !!document.querySelector(".sitegrid");
        })()
        """,
        ".sitegrid",
    ),
    (
        # ② 店铺页：AL′ 原来的那一个状态，原样保留（否则老基准全废，看不出「只多了两个状态」）
        "shop",
        r"""
        (() => {
          document.querySelector('.sitecard[data-site="alley"]')?.click();
          return true;
        })()
        """,
        ".pane[data-pane='shop']",
    ),
    (
        # ③ 日结单：批 BG′ 把流失原因从一句字符串改成三条计数，这一屏是它的唯一出口
        "closing",
        r"""
        (() => {
          const s = window.__laoyou && window.__laoyou.state;
          if (!s) return false;
          const q = 6, p = 3, w = 2;
          s.phase = "closing";
          s.dayReport = {
            month: 3, day: 12, served: 41, lost: q + p + w, revenue: 410,
            satSum: 41 * 78, satCount: 41, avgSat: 78,
            lostQueue: q, lostPrice: p, lostWait: w,
          };
          s.flow.lostQueue = q; s.flow.lostPrice = p; s.flow.lostWait = w;
          window.__laoyou.refresh();
          const box = document.getElementById("toasts");
          if (box) { box.innerHTML = ""; box.style.display = "none"; }
          // 遮罩改成不透明：`.dayreport` 的 background 本来是 rgba(36,28,20,.46)，
          // 底下是有动画的 Phaser canvas。元素截图会带上元素边界那 1–2 px 的
          // 「边框色 × 遮罩 × 画面」混色，画面每帧都在动 ⇒ 那条边每次都不同
          // （实测：1440×900 的 `closing` 只差 166 个像素，全在这一圈上，最大通道差 53）。
          // 截「这张单子」时遮罩本来就该是背景，不是内容。
          const m = document.querySelector(".dayreport");
          if (m) m.style.background = "#241c14";
          return true;
        })()
        """,
        ".daybox",
    ),
    (
        # ④ 配方页：批 BI′ 在这一屏加了「招牌 · 门口立一块」那一段
        #    （`panels.ts:346-347` 的 `.sechd[data-sigsum]` + `[data-signature]`）
        #
        # 为什么必须单列一个状态：P551 的教训原话是「帧差 0 px 只在没动界面时才算证据」。
        # BI′ 改的正是这一屏，而 setup / shop / closing 三屏都不含那一段 ——
        # 只跑那三个，招牌那段被改坏了也照样 0 px（那就是又写了一次假绿）。
        #
        # 段位摆到第 10 段、钱摆到 20 万：三块全部「够段位 + 买得起」，
        # 行上有价钱、有按钮、段头有抬头，是信息最全的一屏。
        # 停在第 1 段的话三行全是「第 N 段才做」，也稳，但稳得没有信息。
        "recipe",
        r"""
        (() => {
          const s = window.__laoyou && window.__laoyou.state;
          if (!s) return false;
          s.gradeLevel = 10;
          s.cash = 200000;
          window.__laoyou.refresh();
          const box = document.getElementById("toasts");
          if (box) { box.innerHTML = ""; box.style.display = "none"; }
          return true;
        })()
        """,
        # 只截招牌那一段本身（`[data-signature]`），不截整个 `.pane[data-pane='recipe']`：
        # 配方页整屏高 2608px，但只有上半截有内容，招牌与售价那两块落在
        # `.pane` 的不可见区域里 —— 截整屏会得到一大片空白，招牌被改坏了也看不出来。
        # Playwright 的元素截图会先把目标滚进视口，所以这一段能被拍到。
        "[data-signature]",
    ),
]


def enter_and_pin(page, state: str) -> None:
    """走到某个状态。建店那一屏必须在选铺位**之前**截，所以它不点 sitecard。"""
    if state == "setup":
        page.wait_for_timeout(1200)
        page.evaluate(STATES[0][1])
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
    page.evaluate(PIN)
    page.wait_for_timeout(300)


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


def capture(url: str, out: Path, states: list[tuple[str, str, str | None]]) -> str:
    from playwright.sync_api import sync_playwright

    out.mkdir(parents=True, exist_ok=True)
    browser_name = ""
    font_ready: list[dict] = []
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
            for state, script, selector in states:
                ctx = browser.new_context(viewport={"width": w, "height": h}, device_scale_factor=1)
                page = ctx.new_page()
                page.goto(url, wait_until="load", timeout=30000)
                page.wait_for_selector("#game canvas", timeout=15000)
                page.wait_for_timeout(1200)
                # 批 BL′：先等像素字体真上屏，再走状态 —— 见 wait_fonts 的注释
                ready = wait_fonts(page)
                font_ready.append({"state": state, "viewport": f"{w}x{h}", "fonts_loaded": ready})
                enter_and_pin(page, state)
                if state in ("shop", "recipe"):
                    # 这两个状态都在面板里：先跑状态脚本摆好数据，再开面板切页
                    page.evaluate(script)
                    page.wait_for_timeout(250)
                    page.evaluate("() => document.querySelector('[data-tab=\"recipe\"]')?.click()")
                    page.wait_for_timeout(300)
                    page.evaluate(f"() => document.querySelector('[data-tab2=\"{state}\"]')?.click()")
                    page.wait_for_timeout(450)
                else:
                    page.evaluate(script)
                    page.wait_for_timeout(450)

                # 换完面板文字会再触发一次排版，字体状态可能又变了 —— 再等一次（便宜）
                wait_fonts(page, 1500)
                target = (page.query_selector(selector) if selector else None) or page
                sub = out / state
                sub.mkdir(parents=True, exist_ok=True)
                target.screenshot(path=str(sub / f"{w}x{h}.png"))
                ctx.close()
        browser.close()
    (out.parent / "fonts.json").write_text(
        json.dumps(font_ready, ensure_ascii=False, indent=1), encoding="utf-8"
    )
    return browser_name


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


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://localhost:4246/")
    ap.add_argument("--save-baseline", action="store_true", help="把这次截图存成基准（改了外观且确认没问题时才用）")
    ap.add_argument("--allow", action="append", default=[], help='允许变化的矩形："x,y,w,h"（CSS 像素），可重复')
    ap.add_argument("--only", action="append", default=[], help="只跑这些状态（可重复），默认全跑")
    args = ap.parse_args()

    boxes: list[tuple[int, int, int, int]] = []
    for spec in args.allow:
        parts = [int(p) for p in spec.replace(" ", "").split(",")]
        if len(parts) != 4:
            print(f"[framediff] --allow 写法不对：{spec}（应为 x,y,w,h）")
            return 2
        boxes.append(tuple(parts))  # type: ignore[arg-type]

    states = [s for s in STATES if not args.only or s[0] in args.only]
    if not states:
        print(f"[framediff] --only 没有匹配的状态；可选：{[s[0] for s in STATES]}")
        return 2

    shots = EVIDENCE / "shots"
    if shots.exists():
        shutil.rmtree(shots)
    browser = capture(args.url, shots, states)
    print(f"[framediff] 浏览器 {browser} · 状态 {[s[0] for s in states]} × 视口 {len(VIEWPORTS)} → {shots}")

    if args.save_baseline:
        for state, _, _ in states:
            src = shots / state
            dst = BASELINE / state
            if dst.exists():
                shutil.rmtree(dst)
            shutil.copytree(src, dst)
        print(f"[framediff] 基准已更新 → {BASELINE}（{len(states)} 个状态）")
        return 0

    if not BASELINE.exists():
        print(f"[framediff] 还没有基准：先跑一次 --save-baseline（基准目录 {BASELINE}）")
        return 2

    report: dict = {
        "url": args.url,
        "allow": boxes,
        "states": [s[0] for s in states],
        "shots": {},
        "cheatsheet": "eye_gate 数颜色，这一份逐状态比像素",
    }
    failed: list[str] = []
    checked = 0
    for state, _, _ in states:
        for w, h in VIEWPORTS:
            name = f"{state}/{w}x{h}.png"
            now = shots / name
            base = BASELINE / name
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
    (EVIDENCE / "framediff-report.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    if failed:
        print(f"[framediff] 不通过：{', '.join(failed)} —— 要么把变化圈进 --allow，要么确认后重存基准")
        return 1
    print(f"[framediff] 全通过（{checked} 张 = {len(states)} 状态 × {len(VIEWPORTS)} 视口，允许外逐点相同）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
