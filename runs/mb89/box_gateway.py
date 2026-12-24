#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""MB89′ A 段扫批的本地盒口径跳板（只做 302，不改产品/探针/阈值）。

背景：ai_text 的 guard_dev 将 base 当无 query 的基础串去 fetch `/src/...`，
无法直接以 `?daily=box&z=/` 作为 --url。此小跳板让探针仍收到干净 base：

  GET /（无文档 query 也可）       → 302 到 Vite 同路径并补 daily=box
  GET /src/flow/narrative.ts ...  → 302 到 Vite 原路径（urllib 跟随）

浏览器最终落在 Vite 源端口，HMR/字体/接口请求不经过跳板。仅本机测试设施。
"""
from __future__ import annotations

import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit


def make_handler(upstream: str):
    up = urlsplit(upstream)

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:  # noqa: N802
            req = urlsplit(self.path)
            q = dict(parse_qsl(req.query, keep_blank_values=True))
            if req.path in ("", "/"):
                q["daily"] = "box"
            target = urlunsplit((up.scheme, up.netloc, req.path or "/", urlencode(q), req.fragment))
            self.send_response(302)
            self.send_header("Location", target)
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            print(f"302 {self.path} -> {target}", flush=True)

        def do_POST(self) -> None:  # noqa: N802
            self.send_response(404)
            self.end_headers()

        def log_message(self, fmt: str, *args) -> None:
            return

    return Handler


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--listen", type=int, default=4255)
    ap.add_argument("--upstream", default="http://127.0.0.1:4249")
    a = ap.parse_args()
    server = ThreadingHTTPServer(("127.0.0.1", a.listen), make_handler(a.upstream))
    print(f"box_gateway listen={a.listen} upstream={a.upstream}", flush=True)
    server.serve_forever()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
