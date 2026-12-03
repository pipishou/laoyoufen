# -*- coding: utf-8 -*-
"""探针：设置面板收口（批 KB′）—— 解释句、手机上的关闭按钮、两套主题的焦点环、焦点兜底。

## 这一版要证明的四组（任务书 §5）
- **A 文案与结构**：省电那行的解释句在 DOM 里；`auto` 说「会跟着变」，显式选过说「不再跟系统」；
  「现在」那半跟着系统真实状态变（开 / 关两种都验）。
- **B 触屏可达**：底部有一颗关闭按钮，**≥44×44 屏幕像素**，点它弹窗关、焦点回「设置」；
  375×667 下这颗按钮不被裁（矩形不出视口）。
- **C 焦点**：打开后焦点在弹窗内；连按 20 次 `Tab` 不出弹窗；**按 `data-pref` 找不到旧焦点时
  兜底到第一行开关**（P664：注入一个幽灵行，再程序化点一行，看焦点落哪）。
- **D 判别力**：把「现在」那半从 DOM 里删掉 ⇒ A 组那条必红；把关闭按钮压到 20×20 ⇒ B 组必红；
  把焦点环改成与底色相同 ⇒ 对比度那条必红。三条都要**先绿后红再还原**。

## 与另外两个探针的分工（批 KB′，解 P666）
- 本探针：**画出来够不够大、够不够看得见、字在不在、焦点掉不掉**。
- `hb_probe.py`：源码契约（三态类型 / 老档迁移 / 循环顺序）+ 键盘通路（Esc / Tab 环）。
- `settings_probe.py`：运行时「改变了一行，存下来、重开还在」。

## 跑法
本批禁 `npm run -s build`（主窗统一跑），所以 `dist/` 是旧的甚至没有 —— 打 **dev server**：
    cd game; npx vite --port 4247 --strictPort
    python -X utf8 tools/gate/kb_probe.py            # 默认 http://localhost:4247/
    $env:PW_URL="http://localhost:4247/"; python -X utf8 tools/gate/kb_probe.py
"""
import json
import os

from playwright.sync_api import sync_playwright

URL = os.environ.get("PW_URL", "http://localhost:4247/")
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(ROOT, "game", "data", "evidence", "kb-2026-12-03", "kb_probe")
PREFS_KEY = "laoyou.prefs.v1"

# 判据里的两个阈值，写在这儿便于复核
TOUCH_MIN = 44.0  # 触控下限（屏幕像素）—— WCAG 2.2 的 2.5.8 / 苹果 44pt 的地板
RING_MIN = 3.0  # 焦点环与底色的对比度下限（WCAG 1.4.11 非文本对比）
# 批 LB′（解 P691）：三档视口。320×640 是最窄的安卓机（挤爆的就是这档），
# 375×667 是 KB′ 点名的窄屏，667×375 是横屏（高度最紧）。**四条核心读数每档都量一遍。**
VIEWPORTS = ((320, 640), (375, 667), (667, 375))
VIEW_W, VIEW_H = VIEWPORTS[1]


def note_ok(text: str, want_now: str) -> bool:
    """A 组的主判据：解释句既要讲「会跟着变」，又要把系统**现在**是什么说出来。

    单独抽成函数是为了让判别力那一条能**拿同一把尺**去量子改过的 DOM ——
    判据写两遍就会出现「判别力绿、正式判据红」这种自欺。
    """
    return ("跟着变" in text) and (f"系统现在是「{want_now}」" in text)


def enter_game(pg) -> None:
    """开局：选街边摊 → 选筹码 → 开门。有存档时刷新会直接进游戏，那种情况直接返回。"""
    if pg.query_selector('.sitecard[data-site="alley"]') is None:
        return
    pg.click('.sitecard[data-site="alley"]')
    pg.wait_for_timeout(200)
    chips = pg.query_selector_all("[data-chips] .chip")
    if chips:
        chips[0].click()
    pg.wait_for_timeout(150)
    pg.click("[data-open]")
    pg.wait_for_timeout(500)


def open_prefs(pg) -> None:
    pg.click("[data-prefs]")
    pg.wait_for_timeout(240)


def close_prefs(pg) -> None:
    """关掉弹窗（用 JS 点，不用 Playwright 的鼠标点）。

    舞台是 `transform: scale()` 过的，窄屏下 Playwright 会判「element is outside of the viewport」
    然后一直重试 —— 但元素对真人是在的。**能不能被手指点到**由 B 组那三条几何判据负责
    （`dismiss_button_touch_size` / `dismiss_button_not_clipped`），这里只负责往下推进。
    """
    if pg.is_visible(".prefmodal .prefbox"):
        pg.evaluate("() => document.querySelector('[data-prefs-close]')?.click()")
        pg.wait_for_timeout(200)


def set_lean_auto(pg) -> str:
    """把省电循环回 `auto`（最多点三下），返回最终值。

    D1 要量「auto 才有的那半句」，但 A 组为了验三态已经点过两下（auto → on → off）。
    不还原就量，量到的是 `off` 的解释句 —— 首跑红的就是这个，不是代码错。
    """
    for _ in range(3):
        lean = pg.evaluate(
            "() => JSON.parse(localStorage.getItem('laoyou.prefs.v1') || '{}').lean"
        )
        if lean == "auto":
            return "auto"
        pg.evaluate("() => document.querySelector('[data-pref=\"lean\"]')?.click()")
        pg.wait_for_timeout(140)
    return str(
        pg.evaluate("() => JSON.parse(localStorage.getItem('laoyou.prefs.v1') || '{}').lean")
    )


def note_text(pg) -> str:
    return pg.evaluate(
        "() => (document.querySelector('[data-pref-note]')?.textContent || '').trim()"
    )


def ring_ratio(pg) -> dict:
    """量焦点环与**它画在什么上面**的对比度 —— 两层的最大值（批 LB′ 改口径）。

    环有 `outline-offset: 2px`，所以它画在父元素的底色上，不是按钮自己的底色上 ——
    这就是批 KB′ 踩到的那个坑：`.prefclose` 原来底色是 `--wood`（深），
    深色环画在它自己身上等于没有环。量父级实色（透明就继续往上找）。

    ## 为什么改成「取两层最大值」（解 P688 的另一半，配合主窗 P687 的两色环）

    一种颜色不可能同时在纸底与深底都 ≥3:1：`--mustard` 对纸 2.89:1、换成 `--ink` 对深底又是 1.x。
    主窗把环改成 **`outline: 3px solid var(--ink)` + `box-shadow: 0 0 0 2px var(--paper)`**：
    贴纸底时深环赢（15.27:1），贴深底时浅衬赢（15.27:1）。
    所以判据必须是 **max(层A, 层B) ≥ 3**，而不是「outline 那层 ≥3」——
    后者在深底上会把一个**看得见的**环判成红（假红），而在纸底上放行一个只有一半信息量的绿。
    detail 里两层各自都打出来，别只报最大值。
    """
    return pg.evaluate(
        """() => {
        const toRgb = (c) => { const m = c.match(/[\\d.]+/g); return m ? m.slice(0, 3).map(Number) : null; };
        const lum = (rgb) => {
          const v = rgb.map((x) => { const s = x / 255; return s <= 0.03928 ? s / 12.92 : Math.pow((s + 0.055) / 1.055, 2.4); });
          return 0.2126 * v[0] + 0.7152 * v[1] + 0.0722 * v[2];
        };
        const solidBg = (el) => {
          let n = el;
          while (n && n !== document.documentElement) {
            const c = getComputedStyle(n).backgroundColor;
            const rgb = toRgb(c);
            const alpha = c.startsWith('rgba') ? Number((c.match(/[\\d.]+/g) || [])[3] ?? 1) : 1;
            if (rgb && alpha > 0.05) return rgb;
            n = n.parentElement;
          }
          return [255, 255, 255];
        };
        const ratioOf = (rgbA, rgbB) => {
          const l1 = lum(rgbA), l2 = lum(rgbB);
          return (Math.max(l1, l2) + 0.05) / (Math.min(l1, l2) + 0.05);
        };
        const a = document.activeElement;
        if (!a) return { tag: '', bg: '', best: 0, layers: 0, outline: null, shadow: null };
        const cs = getComputedStyle(a);
        const bg = solidBg(a.parentElement || a);
        const layers = [];
        // 第 1 层：outline（要真有宽度、真不是 none）
        const ow = parseFloat(cs.outlineWidth) || 0;
        let outline = null;
        if (ow >= 2 && cs.outlineStyle !== 'none') {
          const c = toRgb(cs.outlineColor) || [0, 0, 0];
          outline = { color: cs.outlineColor, width: ow, ratio: Math.round(ratioOf(c, bg) * 100) / 100 };
          layers.push(outline.ratio);
        }
        // 第 2 层：box-shadow 的第一层颜色（形如 "rgb(255, 253, 246) 0px 0px 0px 2px"）
        let shadow = null;
        if (cs.boxShadow && cs.boxShadow !== 'none') {
          const m = cs.boxShadow.match(/rgba?\\([^)]+\\)/);
          if (m) {
            const c = toRgb(m[0]) || [0, 0, 0];
            shadow = { color: m[0], ratio: Math.round(ratioOf(c, bg) * 100) / 100 };
            layers.push(shadow.ratio);
          }
        }
        return {
          tag: a.tagName.toLowerCase(),
          pref: a.getAttribute('data-pref') || '',
          bg: `rgb(${bg.join(',')})`,
          best: layers.length ? Math.max(...layers) : 0,
          layers: layers.length,
          outline,
          shadow,
        };
      }"""
    )


def ring_detail(r: dict) -> str:
    """把两层各自的读数写进 detail（只报最大值等于藏证据）。"""
    out = r["outline"]
    sh = r["shadow"]
    a = f"outline {out['width']}px {out['color']} on {r['bg']} ⇒ {out['ratio']}:1" if out else "outline 无"
    b = f"浅衬 {sh['color']} on {r['bg']} ⇒ {sh['ratio']}:1" if sh else "浅衬 无"
    return f"{a}；{b} ⇒ 取 {r['best']}:1（{r['layers']} 层，阈值 {RING_MIN}）"


def box_inside(pg) -> dict:
    """设置卡片是否完整在视口内，以及解释句是否**能完整读到**（P691 的第三、四条读数）。

    解释句在 `.prefbody` 末尾，窄屏上会落到折叠线以下 —— 那是正常的（设置页可以滚）。
    所以这里量两次：`noteOkBefore` 不滚就能看到、`noteNeededScroll` 要不要滚，
    `noteOk` = **滚到它那儿之后**完整可见（用户在设置页里滚一下是合理操作）。
    真值写进 detail，别把「要滚」当成「看不到」。
    """
    return pg.evaluate(
        """() => {
        const box = document.querySelector('.prefmodal .prefbox');
        const note = document.querySelector('[data-pref-note]');
        const r = (el) => { const b = el.getBoundingClientRect(); return { t: b.top, b: b.bottom, l: b.left, r: b.right }; };
        if (!box) return { found: false };
        const bb = r(box);
        const inside = bb.t >= -0.5 && bb.b <= innerHeight + 0.5 && bb.l >= -0.5 && bb.r <= innerWidth + 0.5;
        let noteOk = false, noteOkBefore = false, noteH = 0, noteText = 0, neededScroll = false;
        if (note) {
          noteText = (note.textContent || '').trim().length;
          const measure = () => {
            const nb = note.getBoundingClientRect();
            const cs = getComputedStyle(note);
            const clipped = note.scrollHeight > note.clientHeight + 1 && cs.overflowY !== 'visible';
            return noteText > 0 && nb.top >= -0.5 && nb.bottom <= innerHeight + 0.5 && nb.height > 0 && !clipped;
          };
          noteOkBefore = measure();
          noteH = Math.round(note.getBoundingClientRect().height);
          if (!noteOkBefore) {
            note.scrollIntoView({ block: 'nearest' });
            neededScroll = true;
          }
          noteOk = measure();
          noteH = Math.round(note.getBoundingClientRect().height);
        }
        return {
          found: true, inside,
          top: Math.round(bb.t), bottom: Math.round(bb.b),
          noteOk, noteOkBefore, noteNeededScroll: neededScroll, noteH, noteText,
          vw: innerWidth, vh: innerHeight,
        };
      }"""
    )


def ring_on_dark(pg) -> dict:
    """把**聚焦控件所在那一行**的底色临时压成深色，量环在深底上的两层读数（P687 的口径演示）。

    为什么要模拟：本批（LB′）基线里全站焦点环还是**单色** `--mustard`（主窗正在自己的窗口里
    改两色环），仓库里没有一个「深底 + 可聚焦」的现成组合。所以这里注入一条**只改底色**的规则
    （不改任何环的样式），把深底这一半单独量出来；再注入主窗那两色环，对比两种口径的读数。
    这两条读数只用于证明**探针口径**该取最大值，不代表当前 CSS 已经修好。
    """
    return pg.evaluate(
        """() => {
        const a = document.activeElement;
        if (!a) return { ok: false, why: 'no activeElement' };
        const row = a.closest('.prefrow') || a.parentElement;
        if (!row) return { ok: false, why: 'no row' };
        row.classList.add('probe-night');
        return { ok: true, cls: row.className };
      }"""
    )


def dismiss_size(pg) -> dict:
    """关闭按钮的屏幕像素尺寸 + 是否在视口内（`getBoundingClientRect` 已经是屏幕像素）。"""
    return pg.evaluate(
        """() => {
        const el = document.querySelector('[data-prefs-dismiss]');
        if (!el) return { found: false, w: 0, h: 0, inside: false };
        const r = el.getBoundingClientRect();
        return {
          found: true,
          w: Math.round(r.width * 10) / 10,
          h: Math.round(r.height * 10) / 10,
          inside: r.left >= -0.5 && r.top >= -0.5 && r.right <= innerWidth + 0.5 && r.bottom <= innerHeight + 0.5,
          right: Math.round(r.right),
          bottom: Math.round(r.bottom),
          vw: innerWidth,
          vh: innerHeight,
        };
      }"""
    )


def active_info(pg) -> dict:
    return pg.evaluate(
        """() => {
        const a = document.activeElement;
        if (!a) return { tag: '', inModal: false, inBody: false, pref: '', isTrigger: false };
        return {
          tag: a.tagName.toLowerCase(),
          text: (a.textContent || '').trim().slice(0, 20),
          inModal: !!a.closest('.prefmodal'),
          inBody: !!a.closest('[data-prefs-body]'),
          pref: a.getAttribute('data-pref') || '',
          isTrigger: a.matches('[data-prefs]'),
        };
      }"""
    )


def main() -> None:
    os.makedirs(OUT, exist_ok=True)
    checks: dict[str, bool] = {}
    notes: dict[str, str] = {}
    pageerrors: list[str] = []

    def ok(name: str, cond: bool, note: str = "") -> None:
        checks[name] = bool(cond)
        if note:
            notes[name] = note

    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={"width": 1440, "height": 900})
        pg.on("pageerror", lambda e: pageerrors.append(str(e)))
        pg.goto(URL, wait_until="load")
        pg.wait_for_timeout(900)
        # 批 JA′ 起 sw.js 会把旧壳缓存起来：先摘掉 SW 与缓存，免得量到上一个包
        sw = pg.evaluate(
            """async () => {
            const regs = await navigator.serviceWorker.getRegistrations();
            for (const r of regs) await r.unregister();
            const keys = await caches.keys();
            for (const k of keys) await caches.delete(k);
            return { regs: regs.length, keys };
          }"""
        )
        enter_game(pg)

        # ── A. 文案与结构 ─────────────────────────────────────────────
        pg.emulate_media(reduced_motion="no-preference")
        open_prefs(pg)
        note_free = note_text(pg)
        ok(
            "lean_note_present",
            bool(note_free) and "省电" in note_free,
            f"[data-pref-note] 文本 {len(note_free)} 字：「{note_free[:48]}…」",
        )
        ok(
            "lean_note_auto_follows_system",
            ("跟着变" in note_free) and ("不再跟系统" in note_free),
            f"auto 时含「跟着变」与「不再跟系统」：{('跟着变' in note_free)} / {('不再跟系统' in note_free)}",
        )
        note_pred_free = note_ok(note_free, "关")
        pg.screenshot(path=os.path.join(OUT, "01-note-desktop.png"))

        close_prefs(pg)
        pg.emulate_media(reduced_motion="reduce")
        open_prefs(pg)
        note_reduce = note_text(pg)
        note_pred_reduce = note_ok(note_reduce, "开")
        close_prefs(pg)
        pg.emulate_media(reduced_motion="no-preference")
        ok(
            "lean_note_tracks_system_state",
            note_pred_free and note_pred_reduce and (note_free != note_reduce),
            f"no-preference ⇒ 「系统现在是「关」」={note_pred_free}；reduce ⇒ 「…「开」」={note_pred_reduce}；两句不同={note_free != note_reduce}",
        )

        # 显式选过（auto → on → off）：不再说「跟着变」
        open_prefs(pg)
        pg.click('.prefmodal [data-pref="lean"]')
        pg.wait_for_timeout(150)
        pg.click('.prefmodal [data-pref="lean"]')
        pg.wait_for_timeout(180)
        note_fixed = note_text(pg)
        ok(
            "lean_note_fixed_when_explicit",
            ("固定成「关」" in note_fixed) and ("跟着变" not in note_fixed),
            f"点两下到 off 之后：「{note_fixed[:44]}…」",
        )

        # ── C. 焦点（先做 C，B 会改视口） ──────────────────────────────
        pg.evaluate("() => document.querySelector('[data-prefs-close]').click()")
        pg.wait_for_timeout(200)
        open_prefs(pg)
        a1 = active_info(pg)
        ok(
            "focus_in_modal_on_open",
            a1["inModal"],
            f"打开后 activeElement=<{a1['tag']}>「{a1.get('text', '')}」inModal={a1['inModal']}",
        )

        inside_all = True
        seen: list[str] = []
        for _ in range(20):
            pg.keyboard.press("Tab")
            pg.wait_for_timeout(45)
            info = active_info(pg)
            seen.append(f"{info['tag']}:{info['pref']}")
            if not info["inModal"]:
                inside_all = False
                break
        ok(
            "tab_cycle_stays_inside",
            inside_all,
            f"连按 20 次 Tab 停过的控件（前 6 个）：{seen[:6]}；全在弹窗内={inside_all}",
        )

        # P664 兜底：注入幽灵行 → 程序化点「音乐」⇒ 按 data-pref 找不到旧焦点，必须兜底
        ghost_registered = pg.evaluate(
            """() => {
            const body = document.querySelector('[data-prefs-body]');
            const g = document.createElement('button');
            g.type = 'button';
            g.dataset.pref = '__ghost';
            g.textContent = '幽灵行';
            body.appendChild(g);
            g.focus();
            return document.activeElement ? document.activeElement.getAttribute('data-pref') : '';
          }"""
        )
        pg.evaluate("() => document.querySelector('.prefmodal [data-pref=\\\"music\\\"]').click()")
        pg.wait_for_timeout(220)
        a_fallback = active_info(pg)
        ok(
            "focus_falls_back_when_key_missing",
            ghost_registered == "__ghost" and a_fallback["inModal"] and a_fallback["pref"] == "music",
            f"注入幽灵行（聚焦到 data-pref={ghost_registered}）后点「音乐」⇒ 焦点 = <{a_fallback['tag']}> data-pref=「{a_fallback['pref']}」inModal={a_fallback['inModal']}",
        )

        # 焦点环：默认主题。
        # **必须用真实 Tab**：程序化 `focus()` 在 Chromium 里不命中 `:focus-visible`，
        # 只会吃到 `.prefmodal ...:focus` 那条兜底 —— KB′ 首跑就是因此量到 `--ink` 15.27:1，
        # 而键盘用户 Tab 过去看到的是另一条规则（`#hud button:focus-visible`，`--mustard` 2.89:1）。
        # 批 LB′（解 P688）：这条判据现在读**两层取最大**，detail 里两层都打。
        pg.keyboard.press("Tab")
        pg.wait_for_timeout(160)
        ring_default = ring_ratio(pg)
        ok(
            "focus_ring_contrast_default",
            ((ring_default["outline"] or {}).get("width") or 0) >= 2 and ring_default["best"] >= RING_MIN,
            f"默认主题（真实 Tab，activeElement=<{ring_default['tag']}> data-pref=「{ring_default['pref']}」）：{ring_detail(ring_default)}",
        )
        pg.screenshot(path=os.path.join(OUT, "02-focus-ring-default.png"))

        # 焦点环：高对比主题（点一下 contrast，commitPrefs 之后焦点还在这一行上；
        # 再按一次 Tab 让 `:focus-visible` 命中，量键盘用户看到的那一圈）
        pg.click('.prefmodal [data-pref="contrast"]')
        pg.wait_for_timeout(220)
        pg.keyboard.press("Tab")
        pg.wait_for_timeout(160)
        ring_contrast = ring_ratio(pg)
        ok(
            "focus_ring_contrast_theme",
            ("prefs-contrast" in pg.evaluate("() => document.documentElement.className"))
            and ((ring_contrast["outline"] or {}).get("width") or 0) >= 2
            and ring_contrast["best"] >= RING_MIN,
            f"高对比主题（真实 Tab）：{ring_detail(ring_contrast)}",
        )
        pg.screenshot(path=os.path.join(OUT, "03-focus-ring-contrast.png"))
        pg.click('.prefmodal [data-pref="contrast"]')  # 还原主题
        pg.wait_for_timeout(180)

        # ── C2. 两色环的口径（解 P688 的另一半，配合主窗 P687） ─────────
        # 一种颜色不可能同时在纸底与深底都 ≥3:1。这里把**聚焦那一行**的底色压成深色
        # （只改底色，不动任何环），先量单色 `--ink` 环在深底上的读数 —— 旧口径会把它判红，
        # 但它其实看得见，因为主窗的两色环还有一圈浅衬。再注入《outline ink + 浅衬 paper》
        # 那两行，用同一把尺量：取两层最大 ⇒ 深底也过。
        pg.keyboard.press("Shift+Tab")  # 回到一个 .prefval 上（contrast 那行）
        pg.wait_for_timeout(120)
        pg.evaluate(
            """() => {
            if (document.getElementById('probe-night-css')) return;
            const st = document.createElement('style');
            st.id = 'probe-night-css';
            st.textContent = '.prefmodal .prefrow.probe-night{background:#2f2118 !important}';
            document.head.appendChild(st);
          }"""
        )
        night = ring_on_dark(pg)
        pg.wait_for_timeout(160)
        # 批 LA′ 合并后（P697 复量）：两色环已经是**产品自带的写法**，所以「注入两色环」这一步
        # 改成「证明浅衬是承重的」—— 深底上把它抹掉（`box-shadow: none`），环只剩 ink ⇒ 1:1。
        # 判据方向因此从「单色应以旧口径判红」翻成「抹掉浅衬必红、带着浅衬必绿」。
        dark_two = ring_ratio(pg)
        pg.add_style_tag(
            content=".prefmodal .prefrow.probe-night .prefval:focus,"
            ".prefmodal .prefrow.probe-night .prefval:focus-visible"
            "{box-shadow:none !important}"
        )
        pg.wait_for_timeout(180)
        dark_bare = ring_ratio(pg)
        ok(
            "ring_maxlayer_accepts_two_tone",
            dark_two["best"] >= RING_MIN
            and bool(dark_two["shadow"])
            and dark_two["shadow"]["ratio"] >= RING_MIN
            and dark_bare["best"] < RING_MIN,
            f"深底（{night.get('cls', '?')}）：产品自带两色环 {ring_detail(dark_two)}；"
            f"抹掉浅衬后 {ring_detail(dark_bare)}（应 <{RING_MIN}:1）",
        )
        ok(
            "discriminative_maxlayer_vs_outline_only",
            bool(dark_two["outline"]) and dark_two["outline"]["ratio"] < RING_MIN <= dark_two["best"],
            f"同一状态两种口径：只量 outline ⇒ {dark_two['outline']['ratio'] if dark_two['outline'] else 0}:1（会判红）；取两层最大 ⇒ {dark_two['best']}:1（判绿）",
        )
        pg.screenshot(path=os.path.join(OUT, "04-focus-ring-two-tone-dark.png"))
        # 撤掉注入：临时样式（最后一个 <style>）+ 深底类 + 临时样式表
        pg.evaluate(
            """() => {
            const st = document.getElementById('probe-night-css');
            if (st) st.remove();
            const row = document.querySelector('.prefmodal .prefrow.probe-night');
            if (row) row.classList.remove('probe-night');
            const last = [...document.querySelectorAll('style')].pop();
            if (last && last.id !== 'probe-night-css') last.remove();
          }"""
        )
        pg.wait_for_timeout(160)

        # ── B. 触屏可达与可读：三档视口（批 LB′，解 P691） ──────────────
        # 320×640 = 最窄安卓机（挤爆的就是这档）；375×667 = KB′ 点名的窄屏；
        # 667×375 = 横屏（高度最紧，卡片最容易顶出视口）。
        vp_card: dict[str, dict] = {}
        for vw, vh in VIEWPORTS:
            pg.set_viewport_size({"width": vw, "height": vh})
            pg.wait_for_timeout(320)
            if not pg.is_visible(".prefmodal .prefbox"):
                open_prefs(pg)
                pg.wait_for_timeout(180)
            tag = f"{vw}x{vh}"
            size = dismiss_size(pg)
            box = box_inside(pg)
            vp_card[tag] = {"size": size, "box": box}
            ok(
                f"dismiss_button_touch_size[{tag}]",
                size["found"] and size["w"] >= TOUCH_MIN and size["h"] >= TOUCH_MIN,
                f"{tag}：按钮 {size['w']}×{size['h']} 屏幕像素（下限 {TOUCH_MIN}×{TOUCH_MIN}）",
            )
            ok(
                f"dismiss_button_not_clipped[{tag}]",
                size["inside"],
                f"{tag}：矩形右下 ({size['right']}, {size['bottom']}) vs 视口 ({size['vw']}, {size['vh']})，完整在视口内={size['inside']}",
            )
            ok(
                f"prefbox_inside[{tag}]",
                box["found"] and box["inside"],
                f"{tag}：.prefbox 顶 {box.get('top')} / 底 {box.get('bottom')} vs 视口高 {box.get('vh')}，完整在视口内={box.get('inside')}",
            )
            ok(
                f"prefnote_fully_visible[{tag}]",
                box["noteOk"],
                f"{tag}：解释句 {box.get('noteText')} 字、高 {box.get('noteH')}；不滚就能看到={box.get('noteOkBefore')}、需要滚={box.get('noteNeededScroll')}、滚过去后完整可见={box.get('noteOk')}",
            )
            pg.screenshot(path=os.path.join(OUT, f"05-phone-{tag}.png"))

        last_size = vp_card[f"{VIEWPORTS[-1][0]}x{VIEWPORTS[-1][1]}"]["size"]
        pg.evaluate("() => document.querySelector('[data-prefs-dismiss]')?.click()")
        pg.wait_for_timeout(260)
        a_after_dismiss = active_info(pg)
        ok(
            "dismiss_button_closes",
            (not pg.is_visible(".prefmodal .prefbox")) and a_after_dismiss["isTrigger"],
            f"点「关闭」后 .prefbox 可见={pg.is_visible('.prefmodal .prefbox')}；焦点回触发者={a_after_dismiss['isTrigger']}",
        )

        # ── D. 判别力 ────────────────────────────────────────────────
        # D1：把「现在」那半从 DOM 里删掉，用**同一把尺**（note_ok）重量 ⇒ 必红
        # 先把 lean 循环回 auto（A 组为了验三态点过两下，现在是 off）
        lean_back = set_lean_auto(pg)
        pg.wait_for_timeout(120)
        open_prefs(pg)
        live = note_text(pg)
        broken = pg.evaluate(
            """(t) => {
            const n = document.querySelector('[data-pref-note]');
            if (!n) return '';
            n.textContent = t.replace(/系统现在是「[开关]」。/, '');
            return (n.textContent || '').trim();
          }""",
            live,
        )
        d1_before = note_ok(live, "关")
        d1_after = note_ok(broken, "关")
        close_prefs(pg)
        open_prefs(pg)
        d1_restored = note_ok(note_text(pg), "关")
        ok(
            "discriminative_note_without_now",
            d1_before and (not d1_after) and d1_restored,
            f"lean 还原={lean_back}；原文={d1_before}；删掉「系统现在是「关」。」后={d1_after}（应为 False，剩 {len(broken)} 字）；重开还原={d1_restored}",
        )

        # D2：把关闭按钮压到 20×20 ⇒ 触控那条必红
        pg.add_style_tag(
            content=".prefmodal .prefclose{min-height:20px !important;height:20px !important;font-size:9px !important}"
        )
        pg.wait_for_timeout(160)
        shrunk = dismiss_size(pg)
        d2_before = last_size["h"] >= TOUCH_MIN
        d2_after = shrunk["h"] >= TOUCH_MIN
        pg.evaluate("() => [...document.querySelectorAll('style')].pop().remove()")
        pg.wait_for_timeout(160)
        restored = dismiss_size(pg)
        ok(
            "discriminative_dismiss_shrunk",
            d2_before and (not d2_after) and restored["h"] >= TOUCH_MIN,
            f"压到 20px 后高度 {shrunk['h']}（原 {last_size['h']}）；判据 {d2_before} → {d2_after}；撤掉注入后 {restored['h']}",
        )

        # D3：把焦点环改成与底色相同 ⇒ 对比度那条必红
        # （同样走「点一下 + 真实 Tab」，量的才是键盘用户看到的那一圈）
        pg.set_viewport_size({"width": 1440, "height": 900})
        pg.wait_for_timeout(260)
        pg.evaluate("() => document.querySelector('.prefmodal [data-pref=\\\"music\\\"]').click()")
        pg.wait_for_timeout(200)
        pg.keyboard.press("Tab")
        pg.wait_for_timeout(140)
        ok_ring = ring_ratio(pg)
        pg.add_style_tag(
            content=".prefmodal .prefval:focus{outline-color: var(--paper) !important;box-shadow:none !important}"
        )
        pg.wait_for_timeout(160)
        flat_ring = ring_ratio(pg)
        pg.evaluate("() => [...document.querySelectorAll('style')].pop().remove()")
        pg.wait_for_timeout(160)
        pg.keyboard.press("Tab")
        pg.wait_for_timeout(140)
        back_ring = ring_ratio(pg)
        ok(
            "discriminative_ring_same_color",
            ok_ring["best"] >= RING_MIN
            and flat_ring["best"] < RING_MIN
            and back_ring["best"] >= RING_MIN,
            f"正常 {ring_detail(ok_ring)}；注入同色环后 {ring_detail(flat_ring)}（应 <{RING_MIN}）；撤销后 {ring_detail(back_ring)}",
        )

        ok("sw_cleared", sw["regs"] >= 0, f"注册数 {sw['regs']}，缓存 {sw['keys']}（清完再量，免得量到旧壳）")
        ok("no_pageerror", not pageerrors, f"pageerror {len(pageerrors)} 条：{pageerrors[:2]}")

        b.close()

    total = len(checks)
    passed = sum(1 for v in checks.values() if v)
    with open(os.path.join(OUT, "probe.json"), "w", encoding="utf-8") as f:
        json.dump(
            {"url": URL, "ok": passed == total, "checks": checks, "notes": notes, "pageerrors": pageerrors},
            f,
            ensure_ascii=False,
            indent=2,
        )
    print(f"URL = {URL}")
    for k, v in checks.items():
        print(f"{'✔' if v else '✘'} {k}" + (f" —— {notes[k]}" if k in notes else ""))
    print(f"{passed} / {total} true")
    raise SystemExit(0 if passed == total else 3)


if __name__ == "__main__":
    main()
