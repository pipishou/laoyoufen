# -*- coding: utf-8 -*-
"""批 BU′ 留下的一把通用量尺：横屏 / 平板 / 桌面 / 竖屏六档的「真实像素最小字号」分布。

只读，不改任何文件。输出每个视口下：
  - 可见文字节点数
  - 最小 / 中位 真实像素字号（computed font-size × --stage-scale）
  - 低于 13.5 的条目（按字号升序，最多 25 条），带选择器路径
"""
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools", "gate"))
import probe_env as env  # noqa: E402

from playwright.sync_api import sync_playwright  # noqa: E402

URL = env.pw_url()
VIEWPORTS = [
    (667, 375, "landscape-phone"),
    (844, 390, "landscape-phone-wide"),
    (1024, 768, "landscape-tablet"),
    (768, 1024, "portrait-tablet"),
    (1440, 900, "desktop"),
    (375, 667, "portrait-phone"),
]

ENTER = """async () => {
  document.querySelector('.sitecard[data-site="alley"]').click();
  await new Promise(r => setTimeout(r, 250));
  document.querySelector('[data-chips] .chip').click();
  await new Promise(r => setTimeout(r, 200));
  document.querySelector('[data-open]').click();
  await new Promise(r => setTimeout(r, 400));
  document.querySelector('#topbar [data-openpill]').click();
  await new Promise(r => setTimeout(r, 800));
}"""

MEASURE = """() => {
  const stage = document.getElementById('stage');
  const sr = stage.getBoundingClientRect();
  const scale = sr.width / parseFloat(getComputedStyle(stage).width);
  const out = [];
  const walk = (el) => {
    for (const n of el.childNodes) {
      if (n.nodeType === 3) {
        const t = (n.textContent || '').trim();
        if (t.length >= 1) {
          const p = n.parentElement;
          if (!p) continue;
          const cs = getComputedStyle(p);
          if (cs.display === 'none' || cs.visibility === 'hidden' || cs.opacity === '0') continue;
          const r = p.getBoundingClientRect();
          if (r.width < 1 || r.height < 1) continue;
          const fs = parseFloat(cs.fontSize);
          const path = (p.id ? '#' + p.id : '') + (p.className && typeof p.className === 'string'
            ? '.' + p.className.trim().split(/\\s+/).slice(0, 2).join('.') : '') + (p.tagName ? '/' + p.tagName.toLowerCase() : '');
          out.push({ path: path.slice(0, 60), text: t.slice(0, 14), stagePx: fs, real: +(fs * scale).toFixed(2) });
        }
      } else if (n.nodeType === 1) {
        const cs = getComputedStyle(n);
        if (cs.display === 'none' || cs.visibility === 'hidden') continue;
        walk(n);
      }
    }
  };
  walk(document.body);
  const real = out.map(o => o.real).sort((a, b) => a - b);
  const low = out.filter(o => o.real < 13.5).sort((a, b) => a.real - b.real);
  return {
    scale: +scale.toFixed(4),
    count: out.length,
    min: real.length ? real[0] : null,
    median: real.length ? real[Math.floor(real.length / 2)] : null,
    lowCount: low.length,
    low: low.slice(0, 25),
  };
}"""


def main() -> int:
    report = {}
    with sync_playwright() as p:
        browser = p.chromium.launch()
        for vw, vh, tag in VIEWPORTS:
            ctx = browser.new_context(viewport={"width": vw, "height": vh}, device_scale_factor=1)
            page = ctx.new_page()
            page.goto(URL, wait_until="load")
            page.wait_for_timeout(700)
            try:
                page.evaluate(ENTER)
            except Exception as exc:  # noqa: BLE001
                print(f"[{tag}] 进店失败：{exc}")
            page.wait_for_timeout(400)
            data = page.evaluate(MEASURE)
            report[tag] = data
            print(f"[{tag}] scale={data['scale']} 文本 {data['count']} 处 · 最小 {data['min']} · 中位 {data['median']} · 低于 13.5 有 {data['lowCount']} 处")
            for row in data["low"][:12]:
                print(f"          {row['real']:>5} px  {row['stagePx']:>5} 舞台px  {row['path']:<44} {row['text']}")
            ctx.close()
        browser.close()
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "game", "data",
                       "evidence", "bu-2026-11-30", "font_scan.json")
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    with open(out, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(report, fh, ensure_ascii=False, indent=1)
    print("[scan] →", out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
