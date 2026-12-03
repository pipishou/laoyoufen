# -*- coding: utf-8 -*-
"""探针：设置页的**运行时交互契约**（批 G′ 建，批 GC′ 同步成六项，批 KB′ 划清职责）。

## 我管什么（批 KB′，解 P666）
**「点下去之后值对不对」** —— 六行在不在、行名叫什么、点一下 localStorage 变没变、
重开还在不在、刷新之后还在不在、恢复默认回没回到该有的值、高对比色板真的换没换、
大字真的变没变大、存档版本没被带跑、控制台干净。

## 我不管什么
- **代码写对没有**（三态类型、老档迁移、循环顺序）与**键盘走不走得通**（焦点/Esc/Tab/焦点环）
  —— 归 `hb_probe.py`。
- **画出来的东西够不够大、够不够看得见、解释句在不在** —— 归 `kb_probe.py`。

批 KB′ 删掉了 `modal_closes`：它量的是「点 × 之后弹窗关没关」，而这件事 `hb_probe` 的
`click_close_returns_focus`（连同焦点回触发者）与 `kb_probe` 的关闭按钮三条已经在管，
三处各量一遍只会在将来某次改动后三处一起漂。这里保留点击动作（下一行要用），只不再断言。

用法：
    npx vite preview --port 4223
    $env:PW_URL="http://localhost:4223/"; python -X utf8 tools/gate/settings_probe.py
"""
import json
import os
import re

from playwright.sync_api import sync_playwright
from probe_version import SAVE_VERSION
from probe_env import pw_url

URL = pw_url()
EVID = os.path.join("game", "data", "evidence", "settings")


def main() -> None:
    os.makedirs(EVID, exist_ok=True)
    checks: dict[str, bool] = {}
    errors: list[str] = []

    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={"width": 1440, "height": 900})
        pg.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        pg.goto(URL, wait_until="load")
        pg.wait_for_timeout(700)

        # 开局：选街边摊 → 起名 → 开门
        pg.click('.sitecard[data-site="alley"]')
        pg.wait_for_timeout(200)
        chips = pg.query_selector_all("[data-chips] .chip")
        if chips:
            chips[0].click()
        pg.wait_for_timeout(150)
        pg.click("[data-open]")
        pg.wait_for_timeout(500)

        # 1) 顶栏有「设置」，点开有六行（批 GC′ 起：音乐/音效/音量/高对比/大字/省电）+ 恢复默认
        btn = pg.query_selector("[data-prefs]")
        checks["button_present"] = bool(btn and btn.is_visible())
        btn.click()
        pg.wait_for_timeout(220)
        rows = pg.query_selector_all("[data-prefs-body] .prefrow")
        checks["rows_6_plus_reset"] = len(rows) == 7
        names = [r.query_selector(".prefname").inner_text() for r in rows]
        checks["names_cn"] = names == ["音乐", "音效", "音量", "高对比", "大字", "省电", "恢复默认"]
        # 批 HB′：省电那一行现在是三态的字（开 / 关 / 跟系统（现在：X）），
        # 不再只是「开/关」—— 这一条把口径跟着改过来，别让它退化成二态。
        lean_word = pg.inner_text('.prefmodal [data-pref="lean"]').strip()
        checks["lean_row_tristate"] = bool(
            re.match(r"^(开|关|跟系统（现在：(开|关)）)$", lean_word)
        )
        pg.screenshot(path=os.path.join(EVID, "01-settings-open.png"))

        # 2) 关音乐 → localStorage 立刻变
        pg.click('.prefmodal [data-pref="music"]')
        pg.wait_for_timeout(120)
        raw = pg.evaluate("() => localStorage.getItem('laoyou.prefs.v1')")
        prefs = json.loads(raw) if raw else {}
        checks["music_off_saved"] = prefs.get("music") is False
        checks["music_row_says_off"] = pg.inner_text('.prefmodal [data-pref="music"]').strip() == "关"

        # 3) 音量两下 → 高
        pg.click('.prefmodal [data-pref="volume"]')
        pg.wait_for_timeout(120)
        prefs = json.loads(pg.evaluate("() => localStorage.getItem('laoyou.prefs.v1')"))
        checks["volume_cycles"] = prefs.get("volume") == "high"
        checks["volume_row_cn"] = pg.inner_text('.prefmodal [data-pref="volume"]').strip() == "高"

        # 4) 高对比 → 根节点 class，色板真的换了
        pg.click('.prefmodal [data-pref="contrast"]')
        pg.wait_for_timeout(150)
        cls = pg.evaluate("() => document.documentElement.className")
        token = pg.evaluate(
            "() => getComputedStyle(document.documentElement).getPropertyValue('--ink').trim()"
        )
        checks["contrast_class"] = "prefs-contrast" in cls
        checks["contrast_token_dark"] = token in ("#000000", "#000")
        pg.screenshot(path=os.path.join(EVID, "02-settings-contrast.png"))

        # 5) 大字也开，顶栏数字变大
        before = pg.evaluate(
            "() => parseFloat(getComputedStyle(document.querySelector('#hud .stat .v') || document.querySelector('#float .v')).fontSize)"
        )
        pg.click('.prefmodal [data-pref="bigText"]')
        pg.wait_for_timeout(180)
        after = pg.evaluate(
            "() => parseFloat(getComputedStyle(document.querySelector('#hud .stat .v') || document.querySelector('#float .v')).fontSize)"
        )
        checks["bigtext_bigger"] = after > before

        # 6) 关掉再开，设置还在
        # （批 KB′：`modal_closes` 那条删了 —— 关没关由 hb_probe / kb_probe 管，这里只借这一步翻页）
        pg.click("[data-prefs-close]")
        pg.wait_for_timeout(150)
        pg.click("[data-prefs]")
        pg.wait_for_timeout(200)
        checks["persist_on_reopen"] = pg.inner_text('.prefmodal [data-pref="music"]').strip() == "关"
        pg.screenshot(path=os.path.join(EVID, "03-settings-reopen.png"))

        # 7) 刷新页面后仍然生效（存在本机）
        pg.reload(wait_until="load")
        pg.wait_for_timeout(600)
        cls2 = pg.evaluate("() => document.documentElement.className")
        checks["survives_reload"] = "prefs-contrast" in cls2

        # 7b) 恢复默认：点一下回到「全开 + 音量中 + 高对比关」（P281）
        pg.click("[data-prefs]")
        pg.wait_for_timeout(200)
        checks["reset_row_present"] = pg.query_selector('.prefmodal [data-pref="reset"]') is not None
        pg.click('.prefmodal [data-pref="reset"]')
        pg.wait_for_timeout(150)
        checks["reset_back_to_mid"] = pg.inner_text('.prefmodal [data-pref="volume"]').strip() == "中"
        checks["reset_music_on"] = pg.inner_text('.prefmodal [data-pref="music"]').strip() == "开"
        checks["reset_contrast_off"] = "prefs-contrast" not in pg.evaluate("() => document.documentElement.className")
        # 批 HB′：恢复默认之后省电回到「跟系统」（不是回到某个布尔值）
        checks["reset_lean_auto"] = "跟系统" in pg.inner_text('.prefmodal [data-pref="lean"]')
        pg.click("[data-prefs-close]")

        # 8) 存档版本没被这一改动带跑
        pg.wait_for_timeout(200)
        ver = pg.evaluate(
            """() => { try { const s = JSON.parse(localStorage.getItem('laoyou.save.v4') || '{}'); return s.saveVersion ?? 0; } catch (e) { return -1; } }"""
        )
        checks["save_version"] = ver == SAVE_VERSION

        clean = [e for e in errors if "laoyou-api/line" not in e and "Failed to load resource" not in e]
        checks["console_clean"] = not clean

        b.close()

    ok = all(checks.values())
    print(json.dumps({"ok": ok, "checks": checks, "errors": errors[:5]}, ensure_ascii=False))
    raise SystemExit(0 if ok else 1)


if __name__ == "__main__":
    main()
