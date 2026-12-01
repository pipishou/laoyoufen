# -*- coding: utf-8 -*-
"""探针的统一入口：URL、端口、本机回环地址（批 BT′ / P520 · P524 · P496）。

**为什么要有这个文件**：批 BR′ 那次「门说成功、可能根本没做」的教训里，有一条是
「探针验的是旧实例」—— 88 个探针里有 41 个把 `127.0.0.1:41xx` 写死在代码里，端口散在
27 个值上。两个窗口各起一个 preview 时，探针会静默连到**对方**的实例，绿了也说明不了
什么。所以从这一批起：

* 探针**只认 URL**：`pw_url()` 先看环境变量 `PW_URL`，没给才退回自己的历史默认端口；
* 写死的主机名一个字都不许留在探针里，全部走 `LOOPBACK` / `pw_url()`；
* 端口被占要**说话**：`pick_port()` 顺延并打印实际用的端口，`require_preview()` 连不上就
  明确报「连不上」并 exit 2 —— 不许再用一个 Playwright 超时冒充「探测失败」。

`tools/gate/bt_probe.py` 里有机器可读的断言（`no_hardcoded_host` / `every_probe_reads_pw_url`），
谁再写死一个 `127.0.0.1`，那条会红。
"""
from __future__ import annotations

import os
import re
import socket
import subprocess
import sys
import time
from urllib.parse import urlparse

# 仓库根（tools/gate/probe_env.py → 上两级）
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
GATE = os.path.join(ROOT, "tools", "gate")

# 本机回环地址只在这一个地方出现（其它探针一律 import LOOPBACK）
LOOPBACK = "127.0.0.1"

# preview 的公共默认端口（批 BT′ / P496：原来 4173 / 4180..4246 散在 27 个值上）
DEFAULT_PORT = 4246
DEFAULT_URL = "http://localhost:%d/" % DEFAULT_PORT

# 「本机地址」的正则：`debug_exit_gate` 要拿它查发布包里有没有写死 localhost
LOCAL_HOST_RE = re.compile(r"(?:https?://)?(?:localhost|%s)(?::\d+)?" % re.escape(LOOPBACK))


def pw_url(port: "int | str | None" = None) -> str:
    """探针要连的地址。

    优先 `PW_URL`（跨窗口时由调用方指定），否则用调用方给的端口/地址，再否则用公共默认。
    传 int 当端口、传 str 当完整地址（老探针里有 `URL = "http://…:4187/"` 这种写法，
    批 BT′ 的 codemod 把它们统一成 `pw_url()`；留 str 分支是为了「想指别处」时不用改签名）。
    返回值一定以 `/` 结尾，方便直接拼 `laoyou-api/health`。
    """
    # 顺序：**显式参数赢**，`PW_URL` 只是默认值。
    # 批 BS′ 改：原来是 `PW_URL` 在前，于是 `pw_url("http://localhost:4301/")`
    # 在 `PW_URL` 被设时会返回 `PW_URL` —— 调用方说「我要这个地址」，拿回来的是另一个，
    # 而且 `bt_probe` 的 p520 断言刚好要求「显式参数赢」，两者自相矛盾（它自己跑绿，
    # 是因为它跑的时候没设 PW_URL）。跨窗口覆盖请只调不带参数的 `pw_url()`。
    if isinstance(port, str) and "://" in port:
        return port if port.endswith("/") else port + "/"
    if port:
        return "http://localhost:%s/" % port
    env = os.environ.get("PW_URL", "").strip()
    if env:
        return env if env.endswith("/") else env + "/"
    return DEFAULT_URL


def port_of(url: str) -> int:
    """URL 里的端口（没写端口时按协议退 80/443）。"""
    p = urlparse(url)
    if p.port:
        return p.port
    return 443 if p.scheme == "https" else 80


def port_is_free(port: int) -> bool:
    """这个端口现在能不能绑（能绑 = 空闲）。"""
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        s.bind((LOOPBACK, port))
        return True
    except OSError:
        return False
    finally:
        s.close()


def pids_on_port(port: int) -> set[int]:
    """谁在 LISTEN 这个端口（只认 LISTENING，不管 TIME_WAIT）。"""
    pids: set[int] = set()
    if os.name == "nt":
        out = subprocess.run(
            ["netstat", "-ano", "-p", "tcp"], capture_output=True, text=True, encoding="utf-8", errors="replace"
        ).stdout
        for line in out.splitlines():
            parts = line.split()
            if len(parts) >= 5 and parts[0].upper() == "TCP" and parts[3].upper() == "LISTENING":
                if parts[1].endswith(":%d" % port):
                    try:
                        pids.add(int(parts[4]))
                    except ValueError:
                        pass
        return pids
    out = subprocess.run(
        ["sh", "-c", "command -v lsof >/dev/null && lsof -ti tcp:%d -sTCP:LISTEN || true" % port],
        capture_output=True,
        text=True,
    ).stdout
    for word in out.split():
        try:
            pids.add(int(word))
        except ValueError:
            pass
    return pids


def kill_port(port: int, timeout: float = 6.0) -> list[int]:
    """把占着这个端口的进程连子进程一起杀掉，返回杀掉的 PID。

    **为什么需要它**（批 BW′ 抓到，2026-12-01）：`subprocess.Popen(["npx.cmd", ...]).kill()`
    杀掉的只是 npx 包装，真正 LISTENING 的是它下面的 `node` —— 那个会活着，端口不释放。
    于是下一个 `--strictPort` 的 preview 根本起不来，而 `wait_port()` 看见端口还开着就认为
    「起好了」，**探针验的是上一个 stage 的 dist**。

    现场：`ai_gate.py` 三个 stage 各 build 一次再各起一个 preview，`02-online` 拿到的是
    `01-offline` 那份构建（代理地址指向一个没人听的端口），文案全是本地回落句，看起来
    像「AI 不通」，其实一份代码都没错。查的时候机器上同时挂着 4190/4246/4247 各两个孤儿。
    """
    before = pids_on_port(port)
    for pid in before:
        if pid == os.getpid():
            continue
        if os.name == "nt":
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(pid)], capture_output=True, text=True)
        else:
            try:
                os.kill(pid, 9)
            except OSError:
                pass
    end = time.time() + timeout
    while time.time() < end and not port_is_free(port):
        time.sleep(0.2)
    return sorted(before)


def pick_port(preferred: int | None = None, span: int = 40) -> int:
    """批 BT′ / P524：端口被占就顺延，并把「实际用哪个」说出来。

    以前第二窗起 `npx vite preview --port 4246 --strictPort` 只会直接退出（vite 自己打一行
    错），日志里看不出「谁占了」，探针随后连到第一窗的实例还以为验的是自己。现在由
    `serve_preview.py` 调这里：占了就 +1 继续找，找到就打印一行。
    """
    start = preferred or DEFAULT_PORT
    for port in range(start, start + span):
        if port_is_free(port):
            if port != start:
                print(
                    "[probe_env] 端口 %d 被占，改用 %d（另一个窗口的 preview？）" % (start, port),
                    file=sys.stderr,
                )
            return port
    raise SystemExit(
        "[probe_env] %d..%d 全被占：先关掉别的 preview（或设 PW_URL 指向已有的实例）" % (start, start + span - 1)
    )


def require_preview(url: str | None = None, timeout: float = 2.0) -> str:
    """连不上就明确说话（exit 2），不要留给 Playwright 一个 30 秒超时。

    只做一次 TCP 连接，不发请求 —— 目的是区分「没人监听」和「页面报错」。
    """
    target = url or pw_url()
    port = port_of(target)
    host = urlparse(target).hostname or "localhost"
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return target
    except OSError as exc:
        print(
            "[probe_env] 连不上 %s（%s:%d 没有 preview 在听）—— 先起 preview，"
            "或把 PW_URL 指到自己的那一份。底层错误：%s" % (target, host, port, exc),
            file=sys.stderr,
        )
        raise SystemExit(2)
