# -*- coding: utf-8 -*-
"""P3 · 粗暴玩家 + 坏环境：真 Chromium 点击取证（只读，不改产品代码）。

跑法：
    cd <fork53>
    python -X utf8 tools/gate/p3_play_probe.py --url http://localhost:4251/
产物：
    game/data/evidence/play-p3-2026-12-14/*.png
    runs/play-p3-2026-12-14/raw.json      # 原始读数（人写 run.json 的事实来源）
"""
import argparse
import json
import os
import sys

from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
EVID = os.path.join(ROOT, "game", "data", "evidence", "play-p3-2026-12-14")
RUNS = os.path.join(ROOT, "runs", "play-p3-2026-12-14")
os.makedirs(EVID, exist_ok=True)
os.makedirs(RUNS, exist_ok=True)

OUT = {"phases": {}}


def snap(pg, name):
    pg.screenshot(path=os.path.join(EVID, name + ".png"))


def save_state(pg):
    return pg.evaluate("""() => {
      const s = window.__laoyou && window.__laoyou.state;
      if (!s) return null;
      const ls = {};
      for (const k of Object.keys(localStorage)) ls[k] = (localStorage.getItem(k) || "").length;
      return {day: s.day, month: s.month, year: s.year, minute: s.minute, phase: s.phase,
              cash: s.cash, shop: s.shopName || (s.site && s.site.name) || null,
              lsKeys: Object.keys(localStorage), lsLens: ls,
              raw: JSON.stringify(s).length};
    }""")


def toasts(pg):
    return pg.evaluate("""() => [...document.querySelectorAll('.toast,[data-toast]')]
        .filter(e => e.offsetParent !== null).map(e => (e.innerText||'').trim()).filter(Boolean)""")


def body_text(pg, n=1200):
    return pg.evaluate("(n) => document.body.innerText.slice(0, n)", n)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://localhost:4251/")
    a = ap.parse_args()
    url = a.url

    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(viewport={"width": 393, "height": 844}, device_scale_factor=2,
                            has_touch=True, is_mobile=True,
                            user_agent=("Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) "
                                        "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1"))
        pg = ctx.new_page()
        errs = []
        pg.on("pageerror", lambda e: errs.append("pageerror: %s" % e))
        pg.on("console", lambda m: errs.append("console.%s: %s" % (m.type, m.text)) if m.type == "error" else None)
        pg.goto(url, wait_until="load")
        pg.wait_for_timeout(2500)

        # ---------- P3-A 连点「开张营业」3 次 ----------
        pre = save_state(pg)
        pg.click("[data-site] >> text=街边摊")
        pg.wait_for_timeout(120)
        clicked = pg.evaluate("""() => {
          const b = document.querySelector('[data-open]');
          if (!b || b.disabled) return {ok: false, disabled: b && b.disabled};
          for (let i = 0; i < 3; i++) b.click();     // 真·同帧三连点，不给重绘机会
          return {ok: true};
        }""")
        pg.wait_for_timeout(900)
        after = save_state(pg)
        OUT["phases"]["open-triple-click"] = {
            "pre": pre, "clicked": clicked, "after": after,
            "toasts": toasts(pg),
            "setup_still_visible": pg.evaluate("() => !!document.querySelector('[data-open]') && document.querySelector('[data-open]').offsetParent !== null"),
            "cash_delta": (after["cash"] - pre["cash"]) if (after and pre) else None,
            "text": body_text(pg, 700), "errors": list(errs),
        }
        snap(pg, "01-after-triple-open")

        # ---------- P3-B 引导「下一步」连点 3 次 ----------
        nb = pg.evaluate("() => !!document.querySelector('[data-guide-next]')")
        OUT["phases"]["guide-triple-next"] = {"button_present": nb}
        if nb:
            pg.evaluate("""() => { const b = document.querySelector('[data-guide-next]');
                for (let i = 0; i < 3; i++) b.click(); }""")
            pg.wait_for_timeout(600)
            OUT["phases"]["guide-triple-next"].update({
                "toasts": toasts(pg), "state": save_state(pg), "text": body_text(pg, 500),
                "errors": errs[-5:],
            })
            snap(pg, "02-after-guide-next-x3")

        # ---------- P3-D 刷新中断 ----------
        before_reload = save_state(pg)
        pg.reload(wait_until="load")
        pg.wait_for_timeout(2500)
        after_reload = save_state(pg)
        OUT["phases"]["reload"] = {
            "before": before_reload, "after": after_reload,
            "text": body_text(pg, 700), "toasts": toasts(pg), "errors": errs[-5:],
            "same_cash": bool(before_reload and after_reload and before_reload["cash"] == after_reload["cash"]),
        }
        snap(pg, "03-after-reload")

        # ---------- P3-E localStorage 被清后刷新 ----------
        pg.evaluate("() => { localStorage.clear(); }")
        pg.reload(wait_until="load")
        pg.wait_for_timeout(2500)
        cleared = save_state(pg)
        OUT["phases"]["storage-cleared"] = {
            "state": cleared, "text": body_text(pg, 800), "toasts": toasts(pg),
            "setup_screen": pg.evaluate("() => !!document.querySelector('[data-open]')"),
            "mentions_lost": pg.evaluate("""() => {
              const t = document.body.innerText;
              return ['存档','丢失','新开','重新','不过','抱歉'].filter(w => t.includes(w));
            }"""),
            "errors": errs[-5:],
        }
        snap(pg, "04-after-storage-cleared")

        # ---------- P3-G 窄横屏 568×320 与竖屏 393×844 溢出 ----------
        outg = {}
        for name, (w, h) in (("568x320", (568, 320)), ("393x844", (393, 844))):
            pg.set_viewport_size({"width": w, "height": h})
            pg.wait_for_timeout(500)
            outg[name] = pg.evaluate("""() => {
              const de = document.documentElement;
              return {sw: de.scrollWidth, cw: de.clientWidth, iw: window.innerWidth,
                      overflow_x: de.scrollWidth > window.innerWidth + 1,
                      visible_buttons: [...document.querySelectorAll('button')].filter(e => e.offsetParent !== null).length,
                      text_len: document.body.innerText.length};
            }""")
            snap(pg, "05-viewport-" + name)
        OUT["phases"]["viewports"] = outg

        OUT["errors_all"] = errs
        b.close()

    with open(os.path.join(RUNS, "raw.json"), "w", encoding="utf-8") as f:
        json.dump(OUT, f, ensure_ascii=False, indent=1)
    print(json.dumps({k: (v if k != "phases" else {kk: {kkk: vv for kkk, vv in v.items() if kkk != "text"} for kk, v in v.items()}) for k, v in OUT.items()}, ensure_ascii=False, indent=1)[:5000])


if __name__ == "__main__":
    main()
