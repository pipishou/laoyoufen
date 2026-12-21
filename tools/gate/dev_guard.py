# -*- coding: utf-8 -*-
"""批 MB47′（解 P1131）：dev / preview 判别力的公共件。

为什么要有这个文件：同一条「改源码 → 看效果」的判别力判据，放在 Vite dev 上是真判，
放在 `vite preview`（服务 `dist/` 构建产物）上永远看不到源码变化 ⇒ 必须**显式 SKIP**，
且「SKIP ≠ 通过」—— 它记的是绿，但 detail 里要看得出「这一项没判」。

两个来源（2026-12-14 各踩一次）：
  · 判在哪份产物上：`tools/gate/mb42_probe.py` 的 c 项（改 `ledger.ts` 注掉一行 → dev 重建 → a 红）；
  · 怎么看服务器是不是 dev：`tools/gate/mb38_probe.py` 的 `_serves_source()`（原来只在 mb38 里）。
本模块把后者提公共，前者接上。
"""
import urllib.request
from urllib.parse import urlsplit, urlunsplit

# 默认探的面板模块与标识符：ledger.ts 由 Vite dev 现编译、`monthSplitHtml` 在文件 5 KB 之后
DEFAULT_PATH = "/src/ui/panels/ledger.ts"
DEFAULT_NEEDLE = "monthSplitHtml"
DEFAULT_LIMIT = 30000


def source_urls(url, path=DEFAULT_PATH):
    """`--url` 可能带 query（如 `/?mode=classic`，批 MB85′ 默认翻到 daily 后旧探针都这么传）。

    拼 `/src/...` 时 query / fragment 必须与 path 分开：
      - 以前 `url.rstrip("/") + path` → `http://host/?mode=classic/src/ui/...`（路径拼坏，判定永远 False）；
      - 现在 path 接在 base path 后，query 原样保留（`/?mode=classic` 仍请求 `/?mode=classic` 页面、源码连带 query），fragment 不上送。
    `localhost` 额外给一个 `[::1]` 候选（Vite 只听 IPv6 时 `127.0.0.1` 连不上）。
    """
    p = urlsplit(url)
    full_path = p.path.rstrip("/") + path
    netlocs = [p.netloc]
    if (p.hostname or "") == "localhost":
        netlocs.append("[::1]" + (":" + str(p.port) if p.port else ""))
    return [urlunsplit((p.scheme, n, full_path, p.query, "")) for n in netlocs]


def serves_source(url, needle=DEFAULT_NEEDLE, path=DEFAULT_PATH, limit=DEFAULT_LIMIT):
    """服务器是不是 Vite dev（会不会把 `.ts` 源码直接发出来）。

    Vite 只监听 IPv6（`::1`），urllib 把 `localhost` 解析成 `127.0.0.1` 会直接连不上 ⇒
    两个写法都试（2026-12-14 踩到：dev 明明是 dev，却被判成 preview）。
    读 30 000 字节而不是 4 000：ledger.ts 约 49 KB，资产串在 5 KB 之后。
    URL 带 query（`/?mode=classic`）时由 `source_urls` 把 query 与 path 分开，不再拼坏。
    """
    for cand in source_urls(url, path):
        try:
            with urllib.request.urlopen(cand, timeout=5) as r:
                body = r.read(limit).decode("utf-8", "replace")
            if needle in body:
                return True
        except Exception:  # noqa: BLE001  连不上 / 404 都算「不是 dev」
            continue
    return False


def ok_or_skip(name, verdict, reason, ok=None):
    """记一条判据，但**不许静默跳过**：verdict == "skip" 时记绿并在 detail 打 `SKIP：…`。

    用法：
        dev_guard.ok_or_skip("c_binding_discriminative", "skip", "服务的是构建产物（preview）…", ok=ok)
        dev_guard.ok_or_skip("c_binding_discriminative", red_ok and green_ok, "红样…", ok=ok)
    注意「记绿」= checks[name] is True，但那只是「这一项没判」，**不是通过**；
    detail 一律以 `SKIP：` 开头，让报告与回执里一眼看得出。
    """
    if verdict == "skip":
        note = "SKIP：" + reason
        if ok is not None:
            ok(name, True, note)
        else:
            print("PASS %s · %s" % (name, note), flush=True)
        return True
    passed = bool(verdict)
    if ok is not None:
        ok(name, passed, reason)
    else:
        print("%s %s · %s" % ("PASS" if passed else "FAIL", name, reason), flush=True)
    return passed
