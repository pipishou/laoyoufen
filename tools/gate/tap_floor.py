# -*- coding: utf-8 -*-
"""批 MB11′（P802）：触屏地板的**唯一口径**。

在这之前，同一个「点得中」判据在三处各写了一遍：
- `tools/gate/mb10_probe.py` 里 `TOUCH_FLOOR = (44.0, 28.0)` / `FINE_FLOOR = (24.0, 24.0)`；
- `tools/gate/ios_probe.py` 里 `tap_fail()` 用裸数字 `43.5 / 27.5`；
- 批 MB10′ 那次一次性普查脚本里一刀切 44×44（P802 就是这条）。

现在口径只在这里定义一次，谁要判「点得中」就 `from tap_floor import …`。
改口径只改这个文件，**且必须同时重算证据**（历史读数会变，文档里要写清）。

两层口径，按指针类型分开算：

| 指针 | 高 | 宽 | 依据 |
| --- | --- | --- | --- |
| 粗指针（触屏） | ≥ 43.5 屏幕像素 | ≥ 27.5 | 44×44 是本作 P662 立的地板（Apple HIG / Material 的最小可点尺寸），宽放宽到 28 是因为 320 宽屏上配方的 `.mbtn` 是 `repeat(3,1fr)` 的格子，硬塞 44 会横向溢出 |
| 细指针（鼠标） | ≥ 23.5 | ≥ 23.5 | WCAG 2.5.8 (AA) 的 24×24 地板；鼠标不需要胖手指 |

**为什么带 .5**：浏览器里 `44 * 0.999` 这种亚像素取整会把「正好 44」量成 `43.99`；
把门槛写成 43.5 表示「44 允许被取整误差削掉半像素」，而不是放水到 43。
"""
import re

# 粗指针（触屏）与细指针（鼠标）的地板，单位都是**屏幕**像素（不是舞台像素）。
TOUCH_FLOOR = (43.5, 27.5)   # (高, 宽)
FINE_FLOOR = (23.5, 23.5)    # (高, 宽)


def floor_for(touch):
    """按指针类型取地板；`touch=True` 表示粗指针。"""
    return TOUCH_FLOOR if touch else FINE_FLOOR


def strip_comments(src):
    """剥 `/* … */` 与 `// …`（后者要避开 `https://` 里的双斜杠）。"""
    src = re.sub(r"/\*.*?\*/", "", src, flags=re.S)
    return re.sub(r"(?<!:)//[^\n]*", "", src)


# 采集：只收「视口内、可见、且真的是可点元素」的那些。
# 与 `ios_probe.py` 的 `MEASURE.taps` 保持同一批选择器与同一套过滤，两边的数字才可比。
COLLECT = r"""
() => {
  const TAGS = new Set(['button','a','input','select','textarea']);
  const sel = 'button, [role="button"], a[href], input[type="range"], input[type="checkbox"], [data-act], [data-tab], [data-pref], [data-mact]';
  const out = [];
  let idx = 0;                       // 身份 = DOM 序号（P810：文字里的数字会变，序号不会）
  for (const el of document.querySelectorAll(sel)) {
    el.setAttribute('data-tap-id', String(idx));
    idx += 1;
    const r = el.getBoundingClientRect();
    if (r.width < 1 || r.height < 1) continue;
    const cs = getComputedStyle(el);
    if (cs.visibility === 'hidden' || cs.display === 'none' || cs.opacity === '0') continue;
    if (el.closest('[hidden]')) continue;
    if (!(r.bottom > 0 && r.top < innerHeight && r.right > 0 && r.left < innerWidth)) continue;
    const act = el.getAttribute('data-act') || el.getAttribute('data-tab') || el.getAttribute('data-pref') || el.getAttribute('data-mact') || '';
    if (!TAGS.has(el.tagName.toLowerCase()) && !act) continue;
    out.push({ id: el.getAttribute('data-tap-id'),
               cls: (el.className && el.className.toString ? el.className.toString() : '').split(/\s+/).slice(0,2).join('.'),
               act, w: Math.round(r.width*10)/10, h: Math.round(r.height*10)/10,
               text: (el.textContent||'').replace(/\s+/g,' ').trim().slice(0,16) });
  }
  return out;
}
"""

# 滚动：取「可滚且高度最大」的那个容器往下推一段。店铺页约 17,000 CSS px 高，
# 只看首屏等于没量；步数由调用方限制（本仓库统一 8 步）。
SCROLLER = r"""
() => {
  const cands = Array.from(document.querySelectorAll('.modalbody, .pane:not([hidden]), .prefbody, .body, .rgrid, .daybody'));
  const box = cands.map(el => ({ el, r: el.getBoundingClientRect() }))
    .filter(o => o.r.height > 40 && o.el.scrollHeight > o.el.clientHeight + 4)
    .sort((a, b) => b.r.height - a.r.height)[0];
  if (!box) return null;
  box.el.scrollTop += Math.max(140, (box.el.scrollHeight - box.el.clientHeight) / 5);
  return box.el.scrollTop;
}
"""


def key_of(row):
    """去重键：`(cls, act, id)` —— id 是 DOM 序号，**不带尺寸、也不带文字**。

    批 MB12′（解 P810）：原来键里有 `w`/`h`，可尺寸是会被动画取整、被悬停态改变的 ——
    同一枚按钮在同一档连跑两次，枚数会差 1–2（`c_survey_*` 那条判据因此不敢断言等值）。
    现在键只看「它是谁」，不看「它此刻多大」；同一枚在多次采集里尺寸不同，
    由下面两条按「取最坏 / 取最好」的规则收敛，读数才可重复。
    """
    # id 优先（DOM 序号）；老 dump 里没有 id 时退回 (cls, act, text)，仍可用。
    return (row.get("cls", ""), row.get("act", ""), row.get("id") or row.get("text", ""))


def violations(rows, floor=None, touch=None):
    """返回不达标的行（按元素去重，保留**最小**那一次读数）。

    保留最小读数是有意的：同一枚元素若在一次采集里量到 44、另一次量到 20，
    我们该按坏的报，而不是按碰巧量到的那次报。
    """
    if floor is None:
        floor = floor_for(bool(touch))
    hmin, wmin = floor
    bad = [r for r in rows if r["h"] < hmin - 0.01 or r["w"] < wmin - 0.01]
    worst = {}
    for r in bad:
        k = key_of(r)
        cur = worst.get(k)
        if cur is None or (r["w"] * r["h"]) < (cur["w"] * cur["h"]):
            worst[k] = r
    return list(worst.values())


def dedupe(rows):
    """整批去重（统计「采到多少枚」用）：同一元素保留**最大**那一次读数。

    取最大是为了让枚数与采集时机无关 —— 同一档跑两次得到同一个数（P810 的判据）。
    """
    best = {}
    for r in rows:
        k = key_of(r)
        cur = best.get(k)
        if cur is None or (r["w"] * r["h"]) > (cur["w"] * cur["h"]):
            best[k] = r
    return list(best.values())
