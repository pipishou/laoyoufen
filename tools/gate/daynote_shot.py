# -*- coding: utf-8 -*-
"""批 MB21′ / P896 量尺：把打烊单在真界面里渲染出来，读那句「产能顶到几碗 + 被挡多少人」。

为什么单开一个脚本：`mb21_probe` 要和浏览器解耦（它在没有 preview 的机器上也要能跑源码组），
而这一条必须**真浏览器**才作数 —— hud.ts 那行拼句子的是 `dayNoteOf`，纯函数测过了，
「渲染出来是不是这句话」只能看界面。

用法：
    python -X utf8 tools/gate/daynote_shot.py                 # 默认 http://localhost:4346/
    python -X utf8 tools/gate/daynote_shot.py --url http://localhost:4246/ [--tag after]

退出码：0 = 句子在、人数与天花板都在；1 = 缺东西（会把读到的文本打出来）。
"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
GATE = ROOT / "tools" / "gate"
EVID = ROOT / "game" / "data" / "evidence" / "mb21-2026-12-09"
sys.path.insert(0, str(GATE))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://localhost:4346/")
    ap.add_argument("--tag", default="after")
    ap.add_argument("--lost", type=int, default=37, help="造多少位被挡在门口")
    args = ap.parse_args()

    import mb15b_probe as M  # noqa: E402 —— 复用它的开局流程（选铺面 → 开门）
    from playwright.sync_api import sync_playwright  # noqa: E402

    M.URL = args.url
    EVID.mkdir(parents=True, exist_ok=True)

    with sync_playwright() as pw:
        b = pw.chromium.launch()
        ctx, pg = M.open_page(b, 375, 667)
        got = pg.evaluate(
            """(lost) => {
              const s = window.__laoyou.state;
              s.frenzy.until = (s.frenzy.until || 0) + 30;   // 开热卖：这是 P896 要解释的场景
              s.dayReport = { day: s.day, month: s.month, revenue: 1860, cost: 1240, wages: 210,
                served: 120, lost: lost, lostQueue: lost, lostPrice: 0, lostWait: 0,
                avgScore: 74, customers: 120 + lost, cash: 30200, margin: 4.2 };
              window.__laoyou.refresh();
              const el = document.querySelector('[data-day-note]');
              return { text: el ? el.textContent : null, phase: s.phase };
            }""",
            args.lost,
        )
        pg.wait_for_timeout(400)
        shot = EVID / ("daynote-gate-%s-375x667.png" % args.tag)
        pg.screenshot(path=str(shot))
        # 清掉后应该一句话都不多说（判别力）
        clean = pg.evaluate(
            """() => {
              const s = window.__laoyou.state;
              s.dayReport.lostQueue = 0; s.dayReport.lost = 0;
              window.__laoyou.refresh();
              const el = document.querySelector('[data-day-note]');
              return el ? el.textContent : null;
            }"""
        )
        ctx.close()
        b.close()

    text = (got or {}).get("text") or ""
    has_ceil = "顶到" in text
    has_lost = ("%d 位" % args.lost) in text
    has_boost = "热卖" in text
    quieter = "站在门口没进来" not in (clean or "") and "顶到" not in (clean or "")
    print("文本：", text[:220])
    print("天花板", has_ceil, "· 人数", has_lost, "· 点名热卖", has_boost, "· 没人被挡就不多说", quieter)
    print("shot", shot)
    (EVID / ("daynote-%s.json" % args.tag)).write_bytes(
        json.dumps(
            {"text": text, "clean": clean, "has_ceil": has_ceil, "has_lost": has_lost, "has_boost": has_boost,
             "quieter": quieter, "shot": str(shot.relative_to(ROOT)).replace("\\", "/")},
            ensure_ascii=False,
            indent=2,
        ).encode("utf-8")
    )
    return 0 if (has_ceil and has_lost and has_boost and quieter) else 1


if __name__ == "__main__":
    raise SystemExit(main())
