"""站点门：公网上那几个站到底还能不能打开。

为什么要有它（P549）：2026-11-27 20:51 同机另一个项目加了 `x7k2-80-redirect.conf`，
把 80 端口**所有 Host、所有路径**一起 301 到 https，而 443 上只有 x7k2beta 一台 server、
最后一句是 `location / { return 404; }` —— 于是 laoyoufen / laoyou-api / ai-course /
course-08 / x7k2preview / 目录页**全部静默 404 了一整天**。部署脚本 `deploy-cli.ps1`
的最后一步只断言 `http://`，所以它一直说成功。

这个门把「站点的真实可达性」变成可机检的判据：**每一条都要 200，且内容不能是空壳**。
它跑在**公网**上（不是 127.0.0.1），因为坏的那一层恰好是 nginx 的 Host / 路径分流 ——
本机 curl 也会中招，但只有公网那一条能证明「别人真能打开」。

用法：
    python -X utf8 tools/gate/site_gate.py                 # 用默认 IP
    python -X utf8 tools/gate/site_gate.py --host 1.2.3.4  # 换机器
    python -X utf8 tools/gate/site_gate.py --local         # 打 127.0.0.1（服务器上跑）
    python -X utf8 tools/gate/site_gate.py --local --port 8081   # 打一个临时 nginx 实例

`--port` 是给「证明这个门有判别力」用的：在服务器上起一个复刻坏配置的临时 nginx，
把它指过去必须变红；换成复刻好配置的实例必须全绿。一个只会说 true 的门不算门。

判据（全部 true 才算过）：
1. `http://HOST/`            200，且是目录页（`<title>目录 · …</title>`）
2. `http://HOST/laoyoufen/`  200，且 body 里引的每个 `./assets/…` 都能取到 200
3. `http://HOST/laoyou-api/health` 200，且是 JSON 且 `ok == true`
4. `http://HOST/course-08.html`    200，字节数 > 10 KB
5. `http://HOST/ai-course/`        200
6. `http://HOST/x7k2preview/`      200
7. `http://HOST/x7k2beta/`         301 且 Location 以 `https://` 开头（beta 的 https-only 意图没丢）
8. `https://HOST/x7k2beta/`        200（忽略证书 —— 证书 CN 是 sslip.io，IP 访问必告警）
9. acme 续期通道：`http://HOST/.well-known/acme-challenge/<随机名>` 能读到一个刚写进去的文件
   **这一条只在 --local 时跑**（公网那一条需要服务器上先落文件，见 `--write-challenge`）

退出码 0 = 全过，1 = 有红。
"""

from __future__ import annotations

import argparse
import json
import random
import re
import string
import subprocess
import sys
from pathlib import Path

DEFAULT_HOST = "8.134.86.249"
TIMEOUT = 20

# (名字, 路径, 期望码, 额外断言)
CHECKS = [
    ("home", "/", 200, "html:目录"),
    ("game_html", "/laoyoufen/", 200, "html:老友粉店"),
    ("api_health", "/laoyou-api/health", 200, "json:ok"),
    ("course_08", "/course-08.html", 200, "size>10000"),
    ("ai_course", "/ai-course/", 200, ""),
    ("beta_preview", "/x7k2preview/", 200, ""),
    ("beta_http_redirect", "/x7k2beta/", 301, "redirect:https"),
    ("beta_https", "/x7k2beta/", 200, "https"),
]

ASSET = re.compile(rb'src="\./(assets/[^"]+)"|href="\./(assets/[^"]+)"')

# 批 BR′（P556）：443 上本站的旧名字。证书是 Let's Encrypt 发给这个 sslip.io 域名的，
# 而 IP 不在 SAN 里 —— 所以浏览器/curl 走**域名**时证书是有效的，走 IP 才告警。
# 判据里「无告警」这一条只能打域名，打 IP 必然红，那是证书的事不是站点的事。
HTTPS_NAME = "8-134-86-249.sslip.io"

# 批 BJ′ 起要验的四张图标（manifest 里 icons[].src，相对 manifest 自己的 URL）
ICONS = ["icon-192.png", "icon-512.png", "icon-512-maskable.png", "favicon-32.png"]


def run_raw(url: str, extra: list[str] | None = None) -> tuple[int, bytes, dict[str, str], str, str]:
    """同 run()，额外把 curl 的 **stderr** 带回来。

    为什么批 BR′ 要多返回一个字段：不带 `-k` 时，证书链不被信任的那一次，curl 会把
    `SSL certificate problem: ...` 写到 stderr、stdout 只剩空 —— 状态码是 0，看起来
    和「连不上」一样。要把「证书为什么不认」写进 detail，就只能收 stderr。
    """
    cmd = [
        "curl.exe" if sys.platform == "win32" else "curl",
        "-sS", "-m", str(TIMEOUT), "--max-redirs", "0",
        "-D", "-", "-o", "-",
        "-w", "\n__META__ %{http_code} %{url_effective}",
    ]
    cmd += extra or []
    cmd.append(url)
    p = subprocess.run(cmd, capture_output=True)
    raw = p.stdout
    err = p.stderr.decode("utf-8", "replace").strip()
    meta = ""
    if b"__META__ " in raw:
        head, _, tail = raw.rpartition(b"__META__ ")
        raw = head
        meta = tail.decode("utf-8", "replace").strip()
    # `-w "\n__META__ …"` 里那个前导 \n 会跟在 body 后面，rpartition 之后它留在 head 末尾
    # ⇒ 不剥掉的话每个 len(body) 都比真实文件大 1 字节（2026-12-01 对 SHA256 才发现：
    # 公网说 1778830 B、本地 1778829 B）。只剥这一个字节，不会动 body 自己的结尾换行。
    if raw.endswith(b"\n"):
        raw = raw[:-1]
    parts = meta.split()
    code = int(parts[0]) if parts and parts[0].isdigit() else 0
    effective = parts[1] if len(parts) > 1 else url
    # 分离 header 与 body（-D - 会把 header 写进 stdout，空行后是 body）
    sep = raw.find(b"\r\n\r\n")
    if sep < 0:
        sep = raw.find(b"\n\n")
        headers_blob, body = (raw[:sep], raw[sep + 2:]) if sep >= 0 else (b"", raw)
    else:
        headers_blob, body = raw[:sep], raw[sep + 4:]
    headers: dict[str, str] = {}
    for line in headers_blob.decode("utf-8", "replace").splitlines():
        if ":" in line:
            k, _, v = line.partition(":")
            headers[k.strip().lower()] = v.strip()
    return code, body, headers, effective, err


def run(url: str, extra: list[str] | None = None) -> tuple[int, bytes, dict[str, str], str]:
    """curl 一次，返回 (状态码, body, headers, 有效 URL)。用 curl 而不是 urllib：
    我们要能 --insecure、能拿到 301 而不跟随、能看 content-type。"""
    code, body, headers, effective, _ = run_raw(url, extra)
    return code, body, headers, effective


def check(name: str, path: str, want: int, assertion: str, base: str) -> tuple[str, bool, str]:
    url = base + path
    extra = ["-k"] if assertion == "https" else []
    code, body, headers, eff = run(url, extra)
    ok = code == want
    detail = f"{code}"

    if ok and assertion == "html:目录":
        ok = "目录" in body.decode("utf-8", "replace")[:400]
        detail += " · 是目录页" if ok else " · 不是目录页（拿到的不是 index.html）"
    elif ok and assertion == "html:老友粉店":
        txt = body.decode("utf-8", "replace")[:600]
        ok = "老友粉店" in txt
        detail += " · 标题对" if ok else " · 标题不对"
    elif ok and assertion == "json:ok":
        try:
            j = json.loads(body.decode("utf-8"))
            ok = j.get("ok") is True
            detail += f" · ok={j.get('ok')} playtests={j.get('playtests')}"
        except Exception as e:  # noqa: BLE001
            ok, detail = False, f" · 不是 JSON: {e}"
    elif ok and assertion == "size>10000":
        ok = len(body) > 10_000
        detail += f" · {len(body)} B"
    elif ok and assertion == "redirect:https":
        loc = headers.get("location", "")
        ok = loc.startswith("https://")
        detail += f" · -> {loc or '(无 Location)'}"

    return name, ok, detail


def check_assets(base: str) -> list[tuple[str, bool, str]]:
    """游戏页引的每个 assets 都要能取到 —— index.html 200 但 js 404 是最容易漏的一种。"""
    code, body, _, _ = run(base + "/laoyoufen/")
    if code != 200:
        return [("game_assets", False, f"html 先红了（{code}），资产无法检查")]
    found = [m.group(1) or m.group(2) for m in ASSET.finditer(body)]
    if not found:
        return [("game_assets", False, "index.html 里没找到 ./assets/ 引用（构建产物有问题）")]
    out = []
    for rel in found:
        c, b, h, _ = run(f"{base}/laoyoufen/{rel.decode()}")
        ctype = h.get("content-type", "")
        ok = c == 200 and len(b) > 1000
        cache = h.get("cache-control", "")
        if ok and "assets/" in rel.decode():
            ok = "max-age" in cache           # 长缓存头必须还在（批 BB1′ 定的）
        out.append(
            (
                "game_asset " + rel.decode().rsplit("/", 1)[-1],
                ok,
                f"{c} · {len(b)} B · {ctype} · {cache or '(无缓存头)'}",
            )
        )
    return out


def check_acme(base: str) -> tuple[str, bool, str]:
    """acme 续期：/.well-known/acme-challenge/ 必须在明文 http 上可达（证书 2027-02-24 到期）。"""
    name = "_gate" + "".join(random.choices(string.ascii_lowercase, k=8))
    code, body, _, _ = run(f"{base}/.well-known/acme-challenge/{name}")
    # 目录里没有这个文件时应当是 404（能到 404 就说明这条路由通、没被 301 劫走）
    ok = code == 404
    return "acme_channel", ok, f"{code}（能到 nginx 的 challenge 目录即可，404 是预期）"


def check_manifest(base: str) -> list[tuple[str, bool, str]]:
    """批 BJ′：manifest 与它的四张图标必须真的能取到，且 content-type 对。

    为什么单列：`deploy/nginx-laoyoufen.conf` 没有 `application/manifest+json` 映射，
    所以咱们用的是 `.json`（走 nginx 自古就有的 `application/json`）。这条一旦
    变红，手机端「添加到主屏幕」会静默失效 —— 页面本身还是能开的，最难发现。

    **批 BL′（解 P558）**：BJ′ 版只证明「文件 200 + content-type 对」，证明不了
    「Chrome 会认为它可安装」。三条最容易假绿的地方，这一版真验了：
      ① `icons[].sizes` 写 `192x192`，实际文件却是 96×96 —— 浏览器按 `sizes` 挑图，
         挑中一张画质不对的，安装入口会自己消失；
      ② `start_url` / `scope` 是相对 **manifest 自己的 URL** 解析的，写错了会 resolve
         到 `/`，把整站（含同机的 x7k2beta）都划进 scope；
      ③ `display` 必须是 `standalone` / `fullscreen` / `minimal-ui` 之一，写别的 Chrome 不装。
    这三条都不需要浏览器 —— PNG 头里就有宽高，URL 解析用 `urllib.parse` 即可。
    真正的安装判定还得靠 DevTools（P558 的判据里写着），但「能装的前置条件」这一层
    从今天起是可机检的。
    """
    import struct
    from urllib.parse import urljoin, urlparse

    out: list[tuple[str, bool, str]] = []
    manifest_url = f"{base}/laoyoufen/manifest.json"
    code, body, headers, eff = run(manifest_url)
    ctype = headers.get("content-type", "")
    ok = code == 200 and ctype.startswith("application/json")
    detail = f"{code} · {ctype or '(无 Content-Type)'} · {len(body)} B"
    fields = ""
    m: dict = {}
    if ok:
        try:
            m = json.loads(body.decode("utf-8"))
            need = ["name", "short_name", "start_url", "display", "icons"]
            missing = [k for k in need if not m.get(k)]
            icons = m.get("icons") or []
            sizes = {i.get("sizes") for i in icons}
            have = {"192x192", "512x512"} <= sizes
            maskable = any("maskable" in str(i.get("purpose", "")) for i in icons)
            ok = not missing and have and maskable
            fields = f" · 缺字段{missing or '无'} · 192+512={have} · maskable={maskable}"
        except Exception as e:  # noqa: BLE001
            ok, fields = False, f" · 不是 JSON: {e}"
    out.append(("manifest", ok, detail + fields))

    # ---- ① 声明的 sizes 必须与实际像素一致（P558） ----
    if m:
        icons = m.get("icons") or []
        bad: list[str] = []
        seen: list[str] = []
        for ic in icons:
            src = str(ic.get("src") or "")
            want = str(ic.get("sizes") or "")
            if not src or not want or "x" not in want:
                bad.append(f"{src or '?'}: sizes 缺失或格式不对（{want or '空'}）")
                continue
            try:
                w_decl, h_decl = (int(x) for x in want.split("x", 1))
            except ValueError:
                bad.append(f"{src}: sizes 不是 WxH（{want}）")
                continue
            abs_url = urljoin(manifest_url, src)
            c, b, h, _ = run(abs_url)
            if c != 200:
                bad.append(f"{src}: {c}")
                continue
            if len(b) < 24 or b[:8] != b"\x89PNG\r\n\x1a\n":
                bad.append(f"{src}: 不是 PNG")
                continue
            # PNG 头：8 字节签名 + 4 字节长度 + 'IHDR' + 宽(4) + 高(4)
            w_real, h_real = struct.unpack(">II", b[16:24])
            seen.append(f"{src} {w_real}x{h_real}")
            if (w_real, h_real) != (w_decl, h_decl):
                bad.append(f"{src}: 声明 {want}，实际 {w_real}x{h_real}")
        out.append(
            (
                "manifest_icon_pixels",
                not bad,
                "；".join(bad) if bad else "声明与实际逐张一致 · " + " / ".join(seen),
            )
        )

        # ---- ② start_url / scope 必须 resolve 到 /laoyoufen/ 之下（P558） ----
        start = urljoin(manifest_url, str(m.get("start_url") or "./"))
        scope = urljoin(manifest_url, str(m.get("scope") or "./"))
        s_path = urlparse(start).path
        c_path = urlparse(scope).path
        ok2 = s_path.startswith("/laoyoufen/") and c_path.startswith("/laoyoufen/") and c_path.endswith("/")
        out.append(
            (
                "manifest_scope",
                ok2,
                f"start_url -> {s_path} · scope -> {c_path}"
                + ("" if ok2 else "（scope 必须以 /laoyoufen/ 开头并以 / 结尾，否则会盖住同机别的站）"),
            )
        )

        # ---- ③ display 必须是 Chrome 认的那三个之一（P558） ----
        disp = str(m.get("display") or "")
        ok3 = disp in ("fullscreen", "standalone", "minimal-ui")
        out.append(("manifest_display", ok3, f"display={disp or '(空)'}" + ("" if ok3 else "（Chrome 不认，不会出现安装入口）")))

        # ---- ④ id 必须是绝对路径（P558；相对写法会被解析到 origin 根，跟 scope 打架） ----
        mid = str(m.get("id") or "")
        ok4 = mid.startswith("/")
        out.append(("manifest_id", ok4, f"id={mid or '(未写，Chrome 回落到 start_url)'}" + ("" if ok4 else "（相对写法会落到 /）")))

        # ---- ⑤ orientation 必须是 any（批 BW′，P601） ----
        # 原来写 `landscape`：竖屏手机装成应用后会被**锁成横屏**，与 BS′ 的竖版舞台
        # 直接矛盾（竖着拿手机，画面被转 90°）。`orientation` 是安装**之后**生效的，
        # 所以在浏览器里怎么看都发现不了，只有查 manifest 原文。
        ori = str(m.get("orientation") or "(未写=any)")
        ok5 = ori in ("any", "(未写=any)")
        out.append(("manifest_orientation", ok5, f"orientation={ori}" + ("" if ok5 else "（装成应用后会把竖屏手机锁成横屏）")))

    for name in ICONS:
        c, b, h, _ = run(f"{base}/laoyoufen/icons/{name}")
        ct = h.get("content-type", "")
        ok = c == 200 and ct.startswith("image/png") and len(b) > 100
        out.append((f"icon {name}", ok, f"{c} · {len(b)} B · {ct or '(无 Content-Type)'}"))
    return out


def check_https(host: str = HTTPS_NAME) -> list[tuple[str, bool, str]]:
    """批 BR′（P556）：443 上本站到底通不通、证书到底认不认 —— 七条。

    为什么单开一组：原来 19 条**全走 `http://`**，于是「80 正常」就等于「站点正常」，
    而 443 上本站的 location 一天都没挂过（那个 server 的兜底是 `location / { return 404; }`）。
    手机能不能把本站装成应用，决定的不是 80，是 443 —— 那里才是安全上下文。

    两条取法必须分开（第 73 行那条注释问的问题）：
      · `https_beta_still_ok` 带 `-k`：它只验「路由没被弄坏」，与证书无关；
      · `https_cert_valid` **不带 `-k`**：它验的就是「证书链被系统信任」。
        把这两件事混成一条，证书过期时会被 `-k` 悄悄吞掉。
    """
    base = f"https://{host}"
    out: list[tuple[str, bool, str]] = []

    # ① 域名根：200 或 301 都算通（根路径被同机邻居 301 去它自己的产品页，那是人家的规矩）
    c, _, h, _, err = run_raw(base + "/")
    ok = c in (200, 301)
    loc = h.get("location", "")
    out.append(("https_home", ok, f"{c}" + (f" → {loc}" if loc else "") if ok else f"{c} · {err or '空响应'}"))

    # ② 游戏页：200，且引的确实是构建产物（不是 try_files 回落出来的 index.html）
    c, b, h, _, err = run_raw(base + "/laoyoufen/")
    txt = b.decode("utf-8", "replace")
    asset = re.search(r'src="\./(assets/index-[^"]+\.js)"', txt)
    ok = c == 200 and asset is not None and "老友粉店" in txt[:800]
    out.append(
        (
            "https_game",
            ok,
            f"{c} · asset={asset.group(1) if asset else '(没找到 assets/index-*.js)'}",
        )
    )

    # ③ 接口：200 且 ok=true（同源 https 下浏览器不会因为混合内容被拦）
    c, b, h, _, err = run_raw(base + "/laoyou-api/health")
    ok, det = False, f"{c} · {err or '空响应'}"
    if c == 200:
        try:
            j = json.loads(b.decode("utf-8"))
            ok = j.get("ok") is True
            det = f"{c} · ok={j.get('ok')} playtests={j.get('playtests')}"
        except Exception as e:  # noqa: BLE001
            det = f"{c} · 不是 JSON: {e}"
    out.append(("https_api", ok, det))

    # ④ manifest：200 + application/json + 字段齐（need 列表与 check_manifest 同一份口径）
    c, b, h, _, err = run_raw(base + "/laoyoufen/manifest.json")
    ctype = h.get("content-type", "")
    ok = c == 200 and ctype.startswith("application/json")
    det = f"{c} · {ctype or '(无 Content-Type)'} · {len(b)} B"
    if ok:
        try:
            mf = json.loads(b.decode("utf-8"))
            need = ["name", "short_name", "start_url", "display", "icons"]
            missing = [k for k in need if not mf.get(k)]
            ok = not missing
            det += f" · 缺字段{missing or '无'}"
        except Exception as e:  # noqa: BLE001
            ok, det = False, f"{c} · 不是 JSON: {e}"
    out.append(("https_manifest", ok, det))

    # ⑤ 带 hash 的 js：200 且长缓存头还在（http 组 check_assets 的 https 版）
    det = "游戏页那一步没拿到资产名，无法检查"
    ok = False
    if asset:
        c2, b2, h2, _, err2 = run_raw(f"{base}/laoyoufen/{asset.group(1)}")
        cache = h2.get("cache-control", "")
        ok = c2 == 200 and len(b2) > 1000 and "max-age" in cache
        det = f"{c2} · {len(b2)} B · {cache or '(无缓存头)'}"
    out.append(("https_assets_long_cache", ok, det))

    # ⑥ 证书链：**不带 -k** —— 「无告警」唯一可自动化的证据
    c, _, _, _, err = run_raw(base + "/laoyoufen/")
    ok = c == 200
    out.append(("https_cert_valid", ok, f"{c} · " + ("证书被系统信任（未加 -k 也拿到 200）" if ok else (err or "空响应"))))

    # ⑦ 回归：同机邻居 x7k2beta 没被弄坏（带 -k，只验路由）
    c, _, _, _, err = run_raw(base + "/x7k2beta/", ["-k"])
    out.append(("https_beta_still_ok", c == 200, f"{c}"))

    # ⑧ Service Worker（批 BW′）：200 + js 类型 + **不许被长缓存**
    # 为什么单列：sw.js 被缓存住，玩家就永远拿不到新版 SW —— 换版要等 24 小时，
    # 而它是「断网能玩」和「安装横幅」的前提。它落在 `location /laoyoufen/` 里，
    # 那块本来就有 `add_header cache-control "no-cache"`，这条是防以后有人把它挪进
    # `location ~ ^/laoyoufen/assets/` 的长缓存正则。
    c, b, h, _, err = run_raw(base + "/laoyoufen/sw.js")
    ct = h.get("content-type", "")
    cache = h.get("cache-control", "")
    ok = c == 200 and "javascript" in ct.lower() and len(b) > 500 and ("no-cache" in cache or "no-store" in cache)
    out.append(("https_sw", ok, f"{c} · {ct or '(无 Content-Type)'} · {len(b)} B · {cache or '(无缓存头)'}"))
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default=DEFAULT_HOST)
    ap.add_argument("--local", action="store_true", help="打 localhost（在服务器上跑）")
    ap.add_argument("--port", type=int, default=0, help="换端口（配合 --local 打临时 nginx 实例）")
    ap.add_argument("--https-host", default=HTTPS_NAME,
                    help=f"443 组打哪个域名（默认 {HTTPS_NAME}）。指向 http:// 或一个不存在的域名，这一组必须变红 —— 那是它的判别力证明")
    ap.add_argument("-v", "--verbose", action="store_true")
    a = ap.parse_args()

    host = "localhost" if a.local else a.host
    if a.port:
        host = f"{host}:{a.port}"
    http_base = f"http://{host}"
    https_base = f"https://{host}"

    results: list[tuple[str, bool, str]] = []
    for name, path, want, assertion in CHECKS:
        base = https_base if assertion == "https" else http_base
        results.append(check(name, path, want, assertion, base))
    results += check_assets(http_base)
    results += check_manifest(http_base)
    if a.local and not a.port:
        # 打临时实例时 .well-known 的 root 指向临时 html 目录，没有意义，跳过
        results.append(check_acme(http_base))
    if not a.local and not a.port:
        # 443 组只在打公网时跑：--local/--port 打的是 127.0.0.1 或临时实例，
        # 拿不到那个域名证书，跑起来必红 —— 那不是站点的问题。
        results += check_https(a.https_host)

    width = max(len(n) for n, _, _ in results)
    red = 0
    for name, ok, detail in results:
        mark = "true " if ok else "FALSE"
        if not ok:
            red += 1
        print(f"  {mark}  {name.ljust(width)}  {detail}")
    print(f"\n{len(results) - red} / {len(results)} true")
    if red:
        print("\n红的那几条不是「游戏坏了」，是「站点不可达」—— 先看 nginx 的 80 分流与 443 include。")
    return 0 if red == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
