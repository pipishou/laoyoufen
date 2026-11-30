# -*- coding: utf-8 -*-
"""批 BR′ 的探针：线上到底是不是「手机能装」的站点（解 P556）。

## 这一批要证明的一件事
`http://8.134.86.249` 不是安全上下文 —— Chrome 只给「添加到主屏幕」的快捷方式，
manifest 的 `display` / `orientation` 都不生效。iOS 走 `apple-mobile-web-app-*`，
所以 iOS 那边一直是好的，问题只在 Android。

2026-11-30 查清的真因**不是**「证书没有 IP SAN」，而是 **443 上根本没有本站的 location**：
`/etc/nginx/conf.d/x7k2beta-ssl.conf` 是 443 上唯一的 server 块、兜底
`location / { return 404; }`，于是 `https://8-134-86-249.sslip.io/laoyoufen/` 实测 404。
把 `default.d/laoyoufen.conf` include 进那个块之后，域名就是安全上下文。

## 为什么这些断言只能打线上
`site_gate.py` 的 19 条证明「文件取得到」，本探针证明「浏览器**在这个源上**拿得到
安全上下文 + manifest 可解析 + 图标可取」—— 这些只有真 https 源上才有意义。
所以本探针**不开 preview**（4246 归主窗），直连线上，且
`new_context(ignore_https_errors=False)`：证书不被信任时 `goto` 会抛，
那本身就是「有告警」的证据。

## 跑法（仓库根，不需要本地服务）
    python -X utf8 tools/gate/br_probe.py
    python -X utf8 tools/gate/br_probe.py --name 8-134-86-249.sslip.io

产物落 `game/data/evidence/br-2026-11-30/`（`probe.json` + 两张截图）。

## 第 13 条（`ip_cert_or_gap`）：IP 证书是第二条腿
域名进得来之后还有一半人从 IP 进（80 上 beta 的 301 目标就是 `https://8.134.86.249/`），
而那张证书的 SAN 只有 DNS ⇒ 浏览器报 `SEC_E_WRONG_PRINCIPAL`。2026-11-30 实测：LE 的
**默认 profile 拒绝 IP 标识符**（`rejectedIdentifier`），要 `--cert-profile shortlived`
才发得下来，且有效期只有 6 天，靠 acme.sh 按 ARI 续。
这条用真浏览器进 IP（仍然 `ignore_https_errors=False`）+ curl 状态码双向确认：
两者都过 = 证书被系统信任且 SAN 里有这个 IP。
**只有**「证书不被信任」这一种失败写成 `skipped`（新机器还没配 IP 证书时的正常态）；
站点本身 404 / 502 之类照旧算红 —— 那是不许用 skipped 藏起来的。
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import urllib.parse

from playwright.sync_api import sync_playwright

NAME = os.environ.get("BR_NAME", "8-134-86-249.sslip.io")
URL = f"https://{NAME}/laoyoufen/"
# 腿 B 的对象：IP 地址不做 SNI，nginx 只能按 443 的 default_server 选块，
# 所以这是「另一张证书 + 另一个 server 块」，必须单独验。
IP_URL = os.environ.get("BR_IP_URL", "https://8.134.86.249/laoyoufen/")
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(ROOT, "game", "data", "evidence", "br-2026-11-30", "br_probe")
os.makedirs(OUT, exist_ok=True)

# 页面里要拿的东西一次取回：协议 / 安全上下文 / SW / manifest 链接 / 两个 meta
INFO = """() => {
  const link = (rel) => {
    const el = document.querySelector(`link[rel="${rel}"]`);
    return el ? el.href : null;
  };
  const meta = (name) => {
    const el = document.querySelector(`meta[name="${name}"]`);
    return el ? el.getAttribute('content') : null;
  };
  return {
    href: location.href,
    protocol: location.protocol,
    secure: window.isSecureContext,
    sw: 'serviceWorker' in navigator,
    manifest: link('manifest'),
    apple: link('apple-touch-icon'),
    theme: meta('theme-color'),
    title: document.title,
  };
}"""

FETCH_TEXT = """async (url) => {
  try {
    const r = await fetch(url, { cache: 'no-store' });
    const t = await r.text();
    return { status: r.status, text: t };
  } catch (e) {
    return { status: 0, text: String(e) };
  }
}"""

FETCH_STATUSES = """async (urls) => {
  const out = [];
  for (const u of urls) {
    try {
      const r = await fetch(u, { cache: 'no-store' });
      out.push({ url: u, status: r.status });
    } catch (e) {
      out.push({ url: u, status: 0 });
    }
  }
  return out;
}"""


def curl_code(url: str, insecure: bool = False) -> tuple[str, str]:
    """curl 一次拿状态码。insecure=False 时证书不被信任会得到 000 + stderr 原文 ——
    那是第 13 条要的证据，不是异常。"""
    cmd = [
        "curl.exe" if sys.platform == "win32" else "curl",
        "-sS", "-m", "15", "-o", "NUL" if sys.platform == "win32" else "/dev/null",
        "-w", "%{http_code}",
    ]
    if insecure:
        cmd.append("-k")
    cmd.append(url)
    p = subprocess.run(cmd, capture_output=True)
    return p.stdout.decode("utf-8", "replace").strip(), p.stderr.decode("utf-8", "replace").strip()


def main() -> int:
    checks: dict[str, bool] = {}
    notes: dict[str, str] = {}
    skipped: dict[str, str] = {}
    errors: list[str] = []

    def ok(name: str, cond: bool, note: str = "") -> None:
        checks[name] = bool(cond)
        if note:
            notes[name] = note

    with sync_playwright() as pw:
        browser = pw.chromium.launch()

        # ---------- 桌面 1440×900 ----------
        # ignore_https_errors=False 是这一批的前提：证书不被信任时 goto 会抛，
        # 第 11 条就红；改成 True 再看，等于把「有告警」藏起来。
        ctx = browser.new_context(
            viewport={"width": 1440, "height": 900},
            device_scale_factor=1,
            ignore_https_errors=False,
        )
        page = ctx.new_page()
        page.on("pageerror", lambda e: errors.append(f"desktop: {e}"))

        goto_err = ""
        try:
            page.goto(URL, wait_until="networkidle", timeout=45_000)
        except Exception as e:  # noqa: BLE001
            goto_err = str(e)
        ok("no_cert_warning", not goto_err, goto_err or "goto 成功（证书被信任）")

        page.wait_for_timeout(1200)
        info = page.evaluate(INFO)
        notes["info"] = json.dumps(info, ensure_ascii=False)

        ok("pages_https", info["protocol"] == "https:", f'{info["href"]}')
        ok("is_secure_context", info["secure"] is True, f'isSecureContext={info["secure"]}')
        ok("sw_available", info["sw"] is True, f'serviceWorker in navigator = {info["sw"]}')
        ok("manifest_link", bool(info["manifest"]) and info["manifest"].startswith("https://"),
           f'manifest href={info["manifest"]}')

        manif: dict = {}
        if info["manifest"]:
            got = page.evaluate(FETCH_TEXT, info["manifest"])
            ok("manifest_fetch_ok", got["status"] == 200 and got["text"].lstrip().startswith("{"),
               f'status={got["status"]} · {len(got["text"])} B')
            if got["status"] == 200:
                try:
                    manif = json.loads(got["text"])
                except Exception as e:  # noqa: BLE001
                    notes["manifest_parse_error"] = str(e)
        else:
            ok("manifest_fetch_ok", False, "页面里没有 link[rel=manifest]")

        disp = str(manif.get("display") or "")
        ok("manifest_display_ok", disp in ("fullscreen", "standalone", "minimal-ui"),
           f'display={disp or "(空)"}')

        # 图标：每个 src 解析后都是 https，且 192 / 512 真能取到 200
        icons = manif.get("icons") or []
        base_url = info["manifest"] or URL
        icon_urls = [urllib.parse.urljoin(base_url, str(i.get("src") or "")) for i in icons]
        https_all = bool(icon_urls) and all(u.startswith("https://") for u in icon_urls)
        sizes = {str(i.get("sizes") or "") for i in icons}
        want = [u for i, u in zip(icons, icon_urls) if str(i.get("sizes") or "") in ("192x192", "512x512")]
        got_icons = page.evaluate(FETCH_STATUSES, want) if want else []
        icons_200 = all(g["status"] == 200 for g in got_icons) and len(got_icons) >= 2
        ok("manifest_icons_https", https_all and icons_200,
           f'{len(icon_urls)} 张 · 全 https={https_all} · 192/512 取到={[(g["status"]) for g in got_icons]} · sizes={sorted(sizes)}')

        start = urllib.parse.urljoin(base_url, str(manif.get("start_url") or "./"))
        scope = urllib.parse.urljoin(base_url, str(manif.get("scope") or "./"))
        ok("start_url_in_scope",
           start.startswith(URL) and scope.startswith(URL),
           f"start_url={start} · scope={scope}")

        theme = (info["theme"] or "").strip()
        ok("theme_color", bool(theme) and theme.startswith("#") and len(theme) == 7, f"theme-color={theme or '(无)'}")

        apple = info["apple"] or ""
        apple_status = 0
        if apple.startswith("https://"):
            apple_status = page.evaluate(FETCH_STATUSES, [apple])[0]["status"]
        ok("apple_touch_icon_https", apple.startswith("https://") and apple_status == 200,
           f"href={apple or '(无)'} · status={apple_status}")

        page.screenshot(path=os.path.join(OUT, "01-desktop-1440x900.png"))

        # ---------- 手机 375×667（同一份代码，窄屏下再看一次） ----------
        ctx2 = browser.new_context(
            viewport={"width": 375, "height": 667},
            device_scale_factor=2, has_touch=True, is_mobile=True,
            ignore_https_errors=False,
        )
        p2 = ctx2.new_page()
        p2.on("pageerror", lambda e: errors.append(f"mobile: {e}"))
        try:
            p2.goto(URL, wait_until="networkidle", timeout=45_000)
        except Exception as e:  # noqa: BLE001
            errors.append(f"mobile goto: {e}")
        p2.wait_for_timeout(900)
        p2.screenshot(path=os.path.join(OUT, "02-mobile-375x667.png"))
        ctx2.close()

        ok("no_pageerror", not errors, "；".join(errors) or "0 条 pageerror")
        ctx.close()

        # ---------- 第 13 条的前半：真浏览器进 IP（证书不被信任时 goto 会抛） ----------
        ctx3 = browser.new_context(
            viewport={"width": 900, "height": 600},
            device_scale_factor=1,
            ignore_https_errors=False,
        )
        p3 = ctx3.new_page()
        ip_goto_err = ""
        try:
            p3.goto(IP_URL, wait_until="load", timeout=45_000)
        except Exception as e:  # noqa: BLE001
            ip_goto_err = str(e)
        ip_href = "" if ip_goto_err else p3.evaluate("() => location.href")
        ip_title = "" if ip_goto_err else p3.title()
        ctx3.close()
        browser.close()

    # ---------- 第 13 条：IP 证书（腿 B） ----------
    # 两条独立证据：curl 不带 -k 的状态码 + 真浏览器（同样不跳过证书校验）。
    # 「证书不被信任」⇒ skipped（新机器还没配 IP 证书的正常态）；站点本身坏 ⇒ 红。
    ip_code, ip_err = curl_code(IP_URL)
    if ip_code == "200" and not ip_goto_err and ip_href.startswith("https://8.134.86.249/"):
        ok("ip_cert_or_gap", True,
           f"curl 200 · 浏览器也进去了（未跳过证书校验）· title={ip_title!r} · {ip_href}")
    elif ip_code == "200" or ip_goto_err:
        if "certificate" in ip_goto_err.lower() or "SSL" in ip_goto_err:
            lines = [ln.strip() for ln in (ip_goto_err or ip_err).splitlines() if ln.strip()]
            why = next((ln for ln in lines if "certificate" in ln.lower() or "SSL" in ln), lines[0] if lines else "无原文")
            skipped["ip_cert_or_gap"] = (
                f"腿 B 未配：{IP_URL} 证书不被信任 → curl {ip_code or '000'} · {why[:200]}"
            )
        else:
            ok("ip_cert_or_gap", False,
               f"curl {ip_code or '000'} · 浏览器 {ip_href or '(没进去)'} · goto_err={ip_goto_err[:160] or '无'}")
    else:
        lines = [ln.strip() for ln in ip_err.splitlines() if ln.strip()]
        why = next((ln for ln in lines if "certificate" in ln or "SSL" in ln), lines[0] if lines else "无 stderr")
        ok("ip_cert_or_gap", False, f"{IP_URL} 未加 -k → {ip_code or '000'} · {why}")

    payload = {
        "url": URL,
        "checks": checks,
        "notes": notes,
        "skipped": skipped,
        "page_errors": errors,
    }
    with open(os.path.join(OUT, "probe.json"), "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)

    width = max(len(k) for k in list(checks) + list(skipped))
    red = 0
    for name, val in checks.items():
        if not val:
            red += 1
        note = notes.get(name, "")
        print(f"  {'true ' if val else 'FALSE'}  {name.ljust(width)}  {note}")
    for name, why in skipped.items():
        print(f"  SKIP  {name.ljust(width)}  {why}")
    total = len(checks) + len(skipped)
    print(f"\n{len(checks) - red} / {len(checks)} true · {len(skipped)} skipped · 共 {total} 条")
    return 0 if red == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
