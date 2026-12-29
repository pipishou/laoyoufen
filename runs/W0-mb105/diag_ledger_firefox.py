# -*- coding: utf-8 -*-
"""MB105′ diagnostic only: reproduce ledger_expand_sticks under Firefox and record
state-key changes, ledger innerHTML rewrites, DOM replacement and scrollTop over time.
Read-only on product code. Writes JSON diagnostics under runs/W0-mb105/.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools", "gate"))
import iphone_flow_probe as probe  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402

INSTRUMENT = r"""
() => {
  const d = window.__diag = {start: performance.now(), samples: [], mutations: [], innerhtml: [], marks: []};
  const keyOf = () => {
    const s = window.__laoyou && window.__laoyou.state;
    if (!s) return null;
    const ev = s.events && Array.isArray(s.events.log) ? s.events.log : [];
    const off = s.offBook || {};
    const el = document.querySelector('[data-evlog-scroll]');
    if (!d.firstEl && el) d.firstEl = el;
    return {
      t: Math.round(performance.now() - d.start),
      phase: s.phase, month: s.month, day: s.day,
      flowMinute: s.flow ? s.flow.minuteOfDay : null,
      revenueToday: s.flow ? s.flow.revenueToday : null,
      servedToday: s.flow ? s.flow.servedToday : null,
      cash: s.cash, cash100: Math.floor((s.cash || 0) / 100),
      days: (s.days || []).length, months: (s.months || []).length, years: (s.years || []).length,
      pendingYear: s.pendingReport ? s.pendingReport.year : -1,
      finished: s.finished, gradeLevel: s.gradeLevel, invest: JSON.stringify(s.investments || {}),
      monthRevenue: Math.round((s.monthRevenue || 0) * 100),
      monthWages: Math.round((s.monthWages || 0) * 100),
      monthServed: s.monthServed, monthLost: s.monthLost,
      off: ["pack", "retail", "contest", "event", "gift", "branchRevenue"].map(k => Math.round((off[k] || 0) * 100)).join(","),
      logLen: ev.length, logSig: ev.map(r => r.day + ":" + r.title + ":" + r.result).join("~").slice(0, 800),
      logDropped: s.events ? s.events.logDropped : null,
      logFirst: s.events ? s.events.logDroppedFirstDay : null,
      logLast: s.events ? s.events.logDroppedLastDay : null,
      logLegacy: s.events ? s.events.logDroppedLegacy : null,
      elExists: !!el, rows: document.querySelectorAll('[data-evlog-row]').length,
      scrollTop: el ? el.scrollTop : null,
      maxScroll: el ? Math.max(0, el.scrollHeight - el.clientHeight) : null,
      elSame: el === d.firstEl, rowsSame: document.querySelectorAll('[data-evlog-row]').length,
      moreText: (() => { const m = document.querySelector('[data-act="ledgermore"]'); return m ? (m.textContent || '').trim().slice(0, 30) : null; })(),
    };
  };
  d.firstEl = document.querySelector('[data-evlog-scroll]');
  d.keyOf = keyOf;
  d.lastJson = JSON.stringify(keyOf());
  d.samples.push(keyOf());
  d.timer = setInterval(() => {
    const k = keyOf();
    const j = JSON.stringify(k);
    if (j !== d.lastJson) { d.lastJson = j; d.samples.push(k); }
  }, 20);
  d.observer = new MutationObserver((muts) => {
    for (const m of muts) {
      if (m.type !== 'childList') continue;
      const name = (n) => n.nodeType === 1
        ? ((n.matches && n.matches('[data-evlog-scroll]')) ? '[data-evlog-scroll]' : n.tagName)
        : '#text';
      d.mutations.push({
        t: Math.round(performance.now() - d.start),
        removed: Array.from(m.removedNodes).slice(0, 8).map(name),
        added: Array.from(m.addedNodes).slice(0, 8).map(name),
        addedCount: m.addedNodes.length, removedCount: m.removedNodes.length,
        target: m.target && m.target.dataset ? (m.target.dataset.body || m.target.className || m.target.tagName) : null,
        rowsNow: document.querySelectorAll('[data-evlog-row]').length,
      });
    }
  });
  d.observer.observe(document.documentElement, {childList: true, subtree: true});
  const desc = Object.getOwnPropertyDescriptor(Element.prototype, 'innerHTML');
  if (desc && desc.set) {
    Object.defineProperty(Element.prototype, 'innerHTML', {
      configurable: true,
      get: desc.get,
      set: function(v) {
        if (this.getAttribute && this.getAttribute('data-body') === 'ledger') {
          const sv = String(v);
          d.innerhtml.push({
            t: Math.round(performance.now() - d.start), len: sv.length,
            hasScroll: sv.includes('data-evlog-scroll'),
            rowsInHtml: (sv.match(/data-evlog-row/g) || []).length,
          });
        }
        return desc.set.call(this, v);
      }
    });
  }
  return {ok: true, el: !!d.firstEl, html: document.querySelector('[data-body="ledger"]') ? document.querySelector('[data-body="ledger"]').innerHTML.length : null};
}
"""

MARK = r"""
(label) => {
  const d = window.__diag;
  const k = d.keyOf();
  d.marks.push({label, t: k.t, rows: k.rows, scrollTop: k.scrollTop, elSame: k.elSame});
  return {t: k.t, rows: k.rows, scrollTop: k.scrollTop, maxScroll: k.maxScroll, elSame: k.elSame};
}
"""

DUMP = r"""
() => {
  const d = window.__diag;
  clearInterval(d.timer);
  d.observer.disconnect();
  d.final = d.keyOf();
  delete d.keyOf;
  return d;
}
"""


def one_attempt(pg, url, dev_id, dev_name, target_tag, hold_ms):
    probe.enter(pg, url)
    pg.wait_for_timeout(600)
    before = pg.evaluate("() => window.__laoyou && window.__laoyou.state ? window.__laoyou.state.phase : null")
    pg.reload(wait_until="load")
    pg.wait_for_timeout(1600)
    after = pg.evaluate("() => window.__laoyou && window.__laoyou.state ? window.__laoyou.state.phase : null")
    inst = pg.evaluate(INSTRUMENT)
    probe.click(pg, '[data-tab="ledger"]')
    pg.wait_for_timeout(600)
    seeded = pg.evaluate(probe.SEED_LOG)
    probe.click(pg, '[data-tab="shop"]')
    pg.wait_for_timeout(300)
    probe.click(pg, '[data-tab="ledger"]')
    pg.wait_for_timeout(650)
    l1 = pg.evaluate(probe.READ_LEDGER)
    m1 = pg.evaluate(MARK, "before-click-more")
    clicked = probe.click(pg, '[data-act="ledgermore"]')
    m2 = pg.evaluate(MARK, "clicked-more")
    pg.wait_for_timeout(650)
    l2 = pg.evaluate(probe.READ_LEDGER)
    m3 = pg.evaluate(MARK, "after-650ms")
    target = min(240, l2["maxScroll"] or 0)
    pg.evaluate(
        "(t) => { const el = document.querySelector('[data-evlog-scroll]')"
        " || document.querySelector('.modalbody'); if (el) el.scrollTop = t; }", target)
    m4 = pg.evaluate(MARK, "just-set-scroll")
    pg.wait_for_timeout(500)
    l3 = pg.evaluate(probe.READ_LEDGER)
    m5 = pg.evaluate(MARK, "after-500ms")
    lhold = None
    if hold_ms > 0:
        pg.wait_for_timeout(hold_ms)
        lhold = pg.evaluate(probe.READ_LEDGER)
        pg.evaluate(MARK, "after-extra-hold")
    dump = pg.evaluate(DUMP)
    got = l3["scrollTop"] if l3["scrollTop"] is not None else 0
    stuck = abs(got - target) <= 2
    return {
        "tier": dev_id, "name": dev_name, "at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "before": before, "after": after, "instrument": inst,
        "seeded": seeded, "clicked": clicked, "target": target,
        "l1": l1, "l2": l2, "l3": l3,
        "hold_ms": hold_ms, "lhold": lhold,
        "marks": dump["marks"],
        "stuck": stuck,
        "pass": bool(seeded > 0 and l2["rows"] > l1["rows"] and stuck),
        "innerhtml": dump["innerhtml"], "mutations": dump["mutations"],
        "samples": dump["samples"], "final": dump["final"],
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://localhost:4274/?mode=classic")
    ap.add_argument("--dev", default="iphone390")
    ap.add_argument("--attempts", type=int, default=1)
    ap.add_argument("--hold-ms", type=int, default=0)
    ap.add_argument("--out", default="")
    args = ap.parse_args()
    dev = next(d for d in probe.DEVICES if d[0] == args.dev)
    dev_id, dev_name, ctx_args = dev
    out_dir = os.path.dirname(os.path.abspath(__file__))
    out = args.out or os.path.join(out_dir, "diag-ledger-%s-%s.json" % (dev_id, time.strftime("%H%M%S")))
    results = []
    with sync_playwright() as pw:
        browser = probe._launch_browser(pw, "firefox")
        try:
            for i in range(args.attempts):
                ctx = browser.new_context(**probe._context_args("firefox", ctx_args))
                pg = ctx.new_page()
                errors = []
                pg.on("pageerror", lambda e: errors.append(str(e)))
                try:
                    r = one_attempt(pg, args.url, dev_id, dev_name, out, args.hold_ms)
                    r["attempt"] = i + 1
                    r["pageerrors"] = errors
                except Exception as exc:  # noqa: BLE001
                    r = {"attempt": i + 1, "error": "%s: %s" % (type(exc).__name__, str(exc)), "pageerrors": errors}
                try:
                    ctx.close()
                except Exception:
                    pass
                results.append(r)
                print("attempt %d: pass=%s stuck=%s error=%s" % (
                    r.get("attempt"), r.get("pass"), r.get("stuck"), r.get("error")), flush=True)
                if "marks" in r:
                    print("  marks=" + json.dumps(r["marks"], ensure_ascii=False), flush=True)
        finally:
            try:
                browser.close()
            except Exception:
                pass
    with open(out, "w", encoding="utf-8") as fh:
        json.dump({"url": args.url, "engine": "firefox", "dev": dev_id, "results": results}, fh, ensure_ascii=False, indent=2)
    print("wrote " + out, flush=True)


if __name__ == "__main__":
    main()
