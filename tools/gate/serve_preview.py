# -*- coding: utf-8 -*-
"""起一个 preview，并且**把端口冲突说出来**（批 BT′ / P524）。

以前的做法是手敲：

    npx vite preview --port 4246 --strictPort

两个窗口同时起时，第二条只会被 vite 自己打一行错然后退出；日志里看不出「谁占了 4246」，
探针随后连到**第一个窗口**的实例，绿了也说明不了自己这一份。

现在：

    python -X utf8 tools/gate/serve_preview.py --port 4246            # 占了就顺延并打印
    python -X utf8 tools/gate/serve_preview.py --slug bt --port 4246  # 端口 = 哈希(slug) 起算

规则（与 P520 的判据对齐）：

* 端口按 `slug` 哈希到 **4300+** 区间时就不与历史探针的 41xx/42xx 撞车；
* 传了 `--port` 就**从这个端口起算**，被占就 +1 顺延（不会静默退出）；
* 打印三行：`PW_URL=…`、`[serve_preview] 实际端口 …`、`[serve_preview] 为什么不是 …`；
* 进程活到被 kill 为止（在 pwsh 里用 `run_in_background: true` 起，别用 `Start-Job`）。

不用这个脚本也照样能跑探针 —— 探针只认 `PW_URL`。
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
import zlib

from probe_env import DEFAULT_PORT, LOOPBACK, ROOT, pick_port, port_is_free

GAME = os.path.join(ROOT, "game")


def slug_port(slug: str) -> int:
    """slug → 4300..4499 的稳定端口（不同 slug 撞车概率 1/200）。"""
    return 4300 + (zlib.crc32(slug.encode("utf-8")) % 200)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=0, help="从哪个端口起算（默认 4246）")
    ap.add_argument("--slug", default="", help="按 slug 哈希出一个端口（4300+）")
    ap.add_argument("--host", default=LOOPBACK, help="绑定地址（默认回环）")
    args = ap.parse_args()

    if args.port:
        start = args.port
    elif args.slug:
        start = slug_port(args.slug)
    else:
        start = DEFAULT_PORT

    port = pick_port(start)
    url = "http://localhost:%d/" % port
    print("[serve_preview] PW_URL=%s" % url, flush=True)
    if port != start:
        print(
            "[serve_preview] 实际端口 %d（起点 %d 被占 —— 另一个窗口的 preview？）" % (port, start),
            flush=True,
        )
    else:
        print("[serve_preview] 实际端口 %d（起点空闲）" % port, flush=True)

    npx = "npx.cmd" if os.name == "nt" else "npx"
    cmd = [npx, "vite", "preview", "--port", str(port), "--strictPort", "--host", args.host]
    print("[serve_preview] " + " ".join(cmd), flush=True)
    try:
        return subprocess.call(cmd, cwd=GAME)
    except KeyboardInterrupt:
        return 0


if __name__ == "__main__":
    sys.exit(main())
