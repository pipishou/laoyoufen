# -*- coding: utf-8 -*-
"""长跑试玩门（批 AL′，2026-11-25）—— 从「评估脚本」硬化成「门」。

来历：读三个「游戏工作室」移植版时，bullish0x 的 `/soak-test` 协议点破一件事 ——
我们的门里**没有一条是「连着跑很久」**：`eye_gate` 只看一帧的颜色数，探针各管一处 DOM，
替身四种子跑的是模拟层（不碰界面）。界面层能不能连着跑二十个游戏日、堆会不会一直长，
从来没人量过。`tools/gate/autoplay_probe.py` 是那次评估的实验脚本，它只打印数字、不判真假。

这一份判六件事，任何一件不达标就 exit 1：

  1. `days_reached`    连着开店至少 `--min-days` 个游戏日（默认 20）
  2. `phase_playing`   全程没掉出 playing（报账单挂着、现金没见底）
  3. `fps_min`         采样里最差那一帧不低于 `--min-fps`（默认 30）
  4. `fps_avg`         平均帧率不低于 `--min-fps-avg`（默认 45）
  5. `errors_clean`    控制台 error 与 pageerror 全在白名单里（只许接口 404 那类）
  6. `http_only_api`   所有 4xx/5xx 请求都落在 `/laoyou-api/`（本作没有别的外部依赖）
  7. `heap_bounded`    末段堆相对首段的增长不超过 `--heap-growth`（默认 0.6）

第 0 步（批 MB14′ / P838）：**开跑前自检** —— 门用的端口（默认 4245–4248，可用 `--gate-ports` 改）被谁占着、
同机还有没有上一个 Playwright 留下的浏览器。任一条命中就打印明细并 exit 4（`--allow-busy` 才照跑）。
批 MB13′ 踩过：4246 挂了两个 preview、4248 还挂着上一批，首跑 `fps_min 18.0`，收成一个再跑 54.0。

堆采样只有在浏览器暴露 `performance.memory` 时才算数（Chromium 有，Firefox 没有）；
拿不到就记 `heap_bounded: null`，**不判失败**（宁可不判，也不假装量过）。

跑法（在仓库根；先起预览服务）：
    npx vite preview --port 4246 --strictPort          # 另一个窗口 / 后台 job
    python -X utf8 tools/gate/playthrough_gate.py --url http://localhost:4246/ --minutes 5
输出：`game/data/evidence/playthrough/{run.json,01-start.png,02-mid.png,03-end.png}`
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
GAME = ROOT / "game"
EVIDENCE = GAME / "data" / "evidence" / "playthrough"

# 复用评估脚本里的契约注入（同一份 INIT，免得两处走散）
sys.path.insert(0, str(HERE))
from autoplay_probe import INIT  # noqa: E402  —— 路径要先插进去
from probe_env import pw_url

# 控制台噪音白名单：预览环境没有后端，接口 404 是良性的；别的 error 一律算账
ERROR_ALLOW = (
    "Failed to load resource",
    "net::ERR",
    "/laoyou-api/",
    "favicon",
    "the server responded with a status of 404",
)


def heap_now(page) -> int:
    try:
        return int(page.evaluate("() => (performance.memory ? performance.memory.usedJSHeapSize : 0)"))
    except Exception:  # noqa: BLE001 - 拿不到就当没量到
        return 0


def launch(pw):
    for kwargs in ({"args": ["--force-device-scale-factor=1"]}, {"channel": "msedge"}, {"channel": "chrome"}):
        try:
            return pw.chromium.launch(**kwargs), kwargs.get("channel", "bundled-chromium")
        except Exception:  # noqa: BLE001 - 逐个候选试
            continue
    raise RuntimeError("无可用浏览器")


def _run_capture_text(cmd: list[str], timeout: float) -> str:
    """P1300：子进程 stdout 容错壳（坏字节不抛 UnicodeDecodeError，stdout=None 不抛 AttributeError）。"""
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, errors="replace", timeout=timeout)
    except Exception as exc:  # noqa: BLE001
        print("[playthrough] 进程输出读不到（按空表继续）：%s" % exc)
        return ""
    out = getattr(proc, "stdout", None)
    if out is None:
        print("[playthrough] 进程输出 stdout 为空（按空表继续）")
        return ""
    if isinstance(out, (bytes, bytearray)):
        out = out.decode("utf-8", errors="replace")
    return out


def busy_neighbours() -> list[str]:
    """批 BT′ / P526：找会抢主线程的邻居进程（替身就是最典型的那一个）。

    批 BD′ 踩过：替身是纯 CPU 单核拉满 8–10 分钟，同时跑长跑门首跑就是 `fps_min 29.0`（门槛 30），
    替身一停单跑 56.0 —— 假红一次要重跑 5 分钟，所以要**开跑前**先看一眼。
    只认命令行里的关键字（`probe:standin` / `standin.probe` / `vitest`），不认进程名。

    批 MB18′ / P877：原来这里 `if os.name != "nt": return []` —— 在 macOS / Linux 上
    长跑门**永远**看不见替身，`fps_min 29.0` 那种假红只能靠人肉发现。现在两边都能看见，
    解析与判定都走 `parse_ps_procs()`（纯函数，可拿真 macOS 样本单测）。
    """
    if os.name != "nt":
        return parse_ps_procs(_run_capture_text(["ps", "-eo", PS_FORMAT], 30))
    script = (
        "Get-CimInstance Win32_Process -Filter \"Name='node.exe'\" | "
        "Select-Object -ExpandProperty CommandLine"
    )
    out = _run_capture_text(["powershell", "-NoProfile", "-NonInteractive", "-Command", script], 20)
    keys = BUSY_KEYS
    hits = [line.strip() for line in out.splitlines() if line.strip() and any(k in line for k in keys)]
    return hits[:4]


def wait_quiet(seconds: float, step: float = 5.0) -> list[str]:
    """等邻居跑完；返回等完之后还赖着的那些。"""
    left = busy_neighbours()
    waited = 0.0
    while left and waited < seconds:
        print(f"[playthrough] 有 {len(left)} 个占 CPU 的邻居在跑，等 {step:g} 秒再看：{left[0][:120]}")
        time.sleep(step)
        waited += step
        left = busy_neighbours()
    return left


DEFAULT_GATE_PORTS = "4245-4248"


def parse_ports(spec: str) -> tuple[int, ...]:
    """端口表可配置（批 MB15′ / P840）：`4245-4248`、`4300,4302`、混写都认。

    批 MB14′ 把 4245–4248 硬写在常量里：换一个端口起 preview，门就完全看不见它，
    多开的那个进程照样抢主线程，而自检还会打印「干净」。
    """
    out: list[int] = []
    for chunk in str(spec).replace("，", ",").split(","):
        part = chunk.strip()
        if not part:
            continue
        if "-" in part:
            a, b = part.split("-", 1)
            lo, hi = int(a), int(b)
            if lo > hi:
                lo, hi = hi, lo
            out.extend(range(lo, hi + 1))
        else:
            out.append(int(part))
    ports = tuple(dict.fromkeys(p for p in out if 1 <= p <= 65535))
    if not ports:
        raise ValueError("端口表是空的：%r" % spec)
    return ports


GATE_PORTS = parse_ports(DEFAULT_GATE_PORTS)


def ports_spec(ports: tuple[int, ...] | list[int]) -> str:
    """把端口表打印成区间：`4245-4300` 比 56 个数字好读（批 MB15′ / P840）。"""
    items: list[str] = []
    run: list[int] = []
    for p in sorted(set(int(x) for x in ports)):
        if run and p == run[-1] + 1:
            run.append(p)
            continue
        if run:
            items.append(str(run[0]) if len(run) == 1 else "%d-%d" % (run[0], run[-1]))
        run = [p]
    if run:
        items.append(str(run[0]) if len(run) == 1 else "%d-%d" % (run[0], run[-1]))
    return ",".join(items)


def parse_lsof_listen(out: str, ports: tuple[int, ...] | list[int]) -> list[str]:
    """纯函数：`lsof -nP -iTCP -sTCP:LISTEN` 的输出 → 与 Windows 同形状的行（批 MB18′ / P877）。

    三件必须做对的事（少一件门就撒谎）：
      1. **只留端口表里的**端口 —— `lsof` 会把整机的监听都倒出来，不过滤就等于「什么都算问题」；
      2. 输出必须是 `port=<n> pid=<n> name=<名>`，且 `port=… ` **带尾随空格**
         （`preflight_issues()` 拿 `f"port={port} "` 做子串匹配，少一个空格自家 preview 就被当成占用）；
      3. 同一端口同一进程的 IPv4/IPv6 两行要合成一行 —— 不然「2 个监听」这条会误报。
    `name` 取 `lsof` 的 `COMMAND` 列（它本来就截断到 9 字符，够打印用；判定不看它）。
    """
    want = {int(p) for p in ports}
    rows: list[str] = []
    seen: set[tuple[int, int]] = set()
    for line in (out or "").splitlines():
        s = line.strip()
        if not s or s.upper().startswith("COMMAND"):
            continue
        parts = s.split()
        if len(parts) < 3:
            continue
        name = parts[0]
        if name.lower().startswith("lsof"):
            continue  # lsof 自己也可能出现在表里
        try:
            pid = int(parts[1])
        except ValueError:
            continue
        port = None
        for tok in reversed(parts[2:]):
            if ":" not in tok:
                continue
            tail = tok.rsplit(":", 1)[-1].strip("()")
            if tail.isdigit():
                port = int(tail)
                break
        if port is None or port not in want:
            continue
        if (port, pid) in seen:
            continue
        seen.add((port, pid))
        rows.append("port=%d pid=%d name=%s" % (port, pid, name))
    return rows


def port_owners(ports: tuple[int, ...] = GATE_PORTS) -> list[str]:
    """批 MB14′ / P838：这几个门端口上现在是谁在听。

    端口被占时浏览器会连到**别人那份产物**上 —— 量到的不是这次构建，
    而且多一份 preview 就多一个进程抢主线程（批 MB13′ 首跑 fps_min 18.0 就是这个）。

    批 MB18′ / P877：原来这里也 `return []` —— macOS / Linux 上自检永远报「干净」，
    换个端口起 preview 门也看不见。现在走 `lsof`，输出行形状与 Windows **逐字相同**
    （`port=<n> pid=<n> name=<名>`，含 `port=… ` 的尾随空格），因为 `preflight_issues()`
    是按 `f"port={port} "` 做子串匹配的。
    """
    if os.name != "nt":
        return parse_lsof_listen(_run_capture_text(["lsof", "-nP", "-iTCP", "-sTCP:LISTEN"], 30), ports)
    script = (
        "$p=@(" + ",".join(str(p) for p in ports) + ");"
        "Get-NetTCPConnection -State Listen -ErrorAction SilentlyContinue |"
        " Where-Object { $p -contains $_.LocalPort } |"
        " ForEach-Object {"
        " $n=(Get-Process -Id $_.OwningProcess -ErrorAction SilentlyContinue).ProcessName;"
        ' "port=$($_.LocalPort) pid=$($_.OwningProcess) name=$n" }'
    )
    out = _run_capture_text(["powershell", "-NoProfile", "-NonInteractive", "-Command", script], 30)
    return [line.strip() for line in out.splitlines() if line.strip()]


# 批 MB16′（解 P854）：从「命令行里出现 playwright 这个子串」改成**硬证据**四条。
# 原来的写法会被任何路径里带 playwright 的进程命中（例如 `C:\tools\playwright-helper\x.exe`），
# 而它跟本项目的门没有半点关系 —— 误报比漏报更伤信任：门说「院子里有人」，人就得去证明自己清白。
#
# 只认这四样：
#   1. 起了调试口（`--remote-debugging-port=<端口>`）—— Playwright 与手工调试都这么起；
#   2. 起了调试管道（`--remote-debugging-pipe`）—— Playwright 默认就是这个；
#   3. Playwright 自己的 profile 目录（`playwright_chromiumdev_profile-…` / `playwright-artifacts`）；
#   4. Playwright 自带的浏览器目录（`ms-playwright` / `.local-browsers`）。
# 四条都是**路径或参数**，不是普通单词，所以玩家自己的浏览器不会被误杀。
STRAY_RULES: tuple[tuple[str, "re.Pattern[str]"], ...] = (
    ("debug_port", re.compile(r"--remote-debugging-port(?:=|\s+)\d{2,5}\b", re.I)),
    ("debug_pipe", re.compile(r"--remote-debugging-pipe\b", re.I)),
    (
        "playwright_profile",
        re.compile(r"playwright[_-](?:chromium|firefox|webkit)[\w-]*profile|playwright-artifacts", re.I),
    ),
    ("playwright_browsers", re.compile(r"ms-playwright|\.local-browsers\b", re.I)),
)

# 兼容老调用方：以前这里是子串表，现在给的是四条规则的 via 名。
STRAY_VIAS = tuple(via for via, _ in STRAY_RULES)

# 批 MB17′ / P866：`stray_rows()` 原来只认 Windows（`Get-CimInstance Win32_Process`），
# 在 macOS / Linux 上直接 `return []` —— 门在那边永远是「干净」的，等于看不见残留浏览器。
# 现在两边都能看见：Windows 走 PowerShell，其余走 POSIX 的 `ps`。
# 判定仍然只由 `stray_reason()` 的四条硬证据做，抓到什么进程不影响结论。
PS_FORMAT = "pid=,args="

# 批 MB18′ / P877：替身与测试跑起来时命令行里一定有这三个词之一 —— Windows 与 POSIX
# 两个分支共用这一份，别各写一套（写歪了就会出现「Windows 看得见、macOS 看不见」）。
BUSY_KEYS = ("standin.probe", "probe:standin", "vitest")


def stray_reason(cmd: str) -> str | None:
    """纯函数：一行命令行命中了哪条规则；一条都不命中返回 None（批 MB16′ / P854）。"""
    low = cmd or ""
    for via, pat in STRAY_RULES:
        if pat.search(low):
            return via
    return None


def stray_hits(rows: list[tuple[int, str, str]]) -> list[str]:
    """纯函数：只有**硬证据**才算出残留浏览器（批 MB15′ / P840 起，批 MB16′ / P854 收紧）。

    返回行的形状保持 `pid=… name=… via=…`（老探针按这个读），端口能拿到时再补 `port=`。
    """
    hits: list[str] = []
    for pid, name, cmd in rows:
        via = stray_reason(cmd)
        if not via:
            continue
        extra = ""
        m = re.search(r"--remote-debugging-port(?:=|\s+)(\d{2,5})\b", cmd or "")
        if via == "debug_port" and m:
            extra = " port=%s" % m.group(1)
        hits.append("pid=%s name=%s via=%s%s" % (pid, name, via, extra))
    return hits


def parse_win_rows(out: str) -> list[tuple[int, str, str]]:
    """纯函数：PowerShell 那三条 tab 分隔的行 → `(pid, name, cmdline)`（批 MB17′ / P866）。

    抓回来的行形状是 `pid\tName\tCommandLine`；解析不出来就跳过，不抛。
    """
    rows: list[tuple[int, str, str]] = []
    for line in (out or "").splitlines():
        parts = line.split("\t")
        if len(parts) < 3:
            continue
        try:
            pid = int(parts[0].strip())
        except ValueError:
            continue
        rows.append((pid, parts[1].strip(), " ".join(parts[2:]).strip()))
    return rows


def posix_name(args: str) -> str:
    """纯函数：从一行 POSIX 命令行里取进程名（批 MB17′ / P866）。

    两件麻烦事都在 macOS 上：
      * GUI 程序的路径带空格 —— `/Applications/Google Chrome.app/Contents/MacOS/Google Chrome --x`；
      * 直接取 basename 会把名字切成 `Google`。
    做法：先认 `.app/Contents/MacOS/<名>` 这一段，认不出再退回 `basename(args[0])`。
    名字只用来打印（判定只看 `stray_reason` 的四条硬证据），所以这里宁可粗糙也不抛。
    """
    text = (args or "").strip()
    if not text:
        return "?"
    m = re.search(r"\.app/Contents/MacOS/(.+?)(?= --|$)", text)
    if m:
        return m.group(1)
    first = text.split(" ", 1)[0]
    return os.path.basename(first.replace("\\", "/")) or "?"


def parse_ps_rows(out: str) -> list[tuple[int, str, str]]:
    """纯函数：`ps -eo pid=,args=` 的输出 → `(pid, 进程名, 命令行)`（批 MB17′ / P866）。

    为什么不用 `comm` 列：macOS 上它会被截断/带空格（`Google Chrome Helper`），按空格切必然切歪。
    只取 pid + 整行 args，进程名用 `basename(args[0])` —— 它是可执行文件，稳定且够打印用。
    """
    rows: list[tuple[int, str, str]] = []
    for line in (out or "").splitlines():
        s = line.strip()
        if not s:
            continue
        head, _, args = s.partition(" ")
        try:
            pid = int(head)
        except ValueError:
            continue
        args = args.strip()
        name = posix_name(args)
        rows.append((pid, name, args))
    return rows


def parse_ps_procs(out: str, keys: tuple[str, ...] = BUSY_KEYS) -> list[str]:
    """纯函数：`ps -eo pid=,args=` 的输出 → 命中的整行命令行（批 MB18′ / P877）。

    返回形状与 Windows 分支**完全一致**（整行命令行、最多 4 条），所以 `wait_quiet()` /
    调用方一行都不用改。`keys` 可传，专门留给判别力用：少一个关键字命中就该变少。
    """
    hits: list[str] = []
    for _pid, _name, args in parse_ps_rows(out):
        if args and any(k in args for k in keys):
            hits.append(args)
    return hits[:4]


def stray_rows() -> list[tuple[int, str, str]]:
    """把进程的 (pid, 名字, 完整命令行) 抓回来；判定交给 `stray_hits`。"""
    if os.name != "nt":
        # 批 MB17′ / P866：macOS / Linux 走 ps。`-o pid=,comm=,args=` 的 `=` 是「不要表头」。
        return parse_ps_rows(_run_capture_text(["ps", "-eo", PS_FORMAT], 30))
    script = (
        "Get-CimInstance Win32_Process |"
        # 批 MB16′ / P854：Playwright 在 Windows 上可能直接用 node 拉起浏览器，
        # 也可能把浏览器藏在 ms-playwright 目录里跑（名字还是 chrome.exe）—— 两种都要能看见。
        ' Where-Object { $_.Name -match "^(msedge|chrome|headless_shell|chromium|brave|node)\\.exe$" -and $_.CommandLine } |'
        ' ForEach-Object { "$($_.ProcessId)`t$($_.Name)`t$($_.CommandLine)" }'
    )
    out = _run_capture_text(["powershell", "-NoProfile", "-NonInteractive", "-Command", script], 30)
    return parse_win_rows(out)


def stray_browsers() -> list[str]:
    return stray_hits(stray_rows())


def url_port_of(url: str) -> int | None:
    from urllib.parse import urlparse

    try:
        p = urlparse(url)
    except Exception:  # noqa: BLE001
        return None
    if p.port:
        return p.port
    return 443 if p.scheme == "https" else 80


def preflight_issues(
    url: str,
    owners: list[str] | None = None,
    strays: list[str] | None = None,
    ports: tuple[int, ...] | list[int] | None = None,
) -> list[str]:
    """批 MB14′ / P838：开跑前自检的判定本体（纯函数，可单测）。

    三条规则，各自对应批 MB13′ 真实踩到的一件事：
      1. `--url` 那个端口**允许**有人听（那就是我们的 preview）；同一端口上有两个以上
         监听才算问题 —— 浏览器连到哪一份产物就说不清了。
      2. 端口表（默认 4245–4248，可用 `--gate-ports` 改）里**别的**端口有人听
         ⇒ 多开的 preview 也在抢主线程。
      3. 命令行有**硬证据**（调试口 / 调试管道 / Playwright profile 目录 / ms-playwright
         浏览器目录）的进程 ⇒ 上一个门没关干净。批 MB16′ / P854 把「出现 playwright 子串」
         这条换掉了：子串会被无关进程命中，误报比漏报更伤信任。
      4. 端口表永远并上 `--url` 自己的端口 —— 否则换个端口起 preview，自检就看不见它。
    """
    issues: list[str] = []
    port = url_port_of(url)
    table = tuple(GATE_PORTS if ports is None else ports)
    checked = tuple(dict.fromkeys(([port] if port is not None else []) + list(table)))
    owners = port_owners(checked) if owners is None else owners
    strays = stray_browsers() if strays is None else strays
    same = [o for o in owners if port is not None and f"port={port} " in o]
    if len(same) > 1:
        issues.append("%d 上有 %d 个监听（%s）—— 连到哪一份产物说不清" % (port, len(same), "; ".join(same)))
    for line in owners:
        if port is not None and f"port={port} " in line:
            continue
        issues.append("端口被占 %s（不是 --url 那个端口）" % line)
    for line in strays:
        issues.append("残留浏览器 %s" % line)
    return issues


def port_conflict_commands(issues: list[str]) -> list[str]:
    """P1301：把 preflight_issues 里的 port/pid 变成可直接粘贴的查看/清理命令。"""
    pairs: list[tuple[int, int]] = []
    for line in issues:
        for m in re.finditer(r"port=(\d+)\s+pid=(\d+)", line):
            key = (int(m.group(1)), int(m.group(2)))
            if key not in pairs:
                pairs.append(key)
    out: list[str] = []
    for port, pid in pairs:
        if os.name == "nt":
            out.append("看 %d 端口：Get-NetTCPConnection -LocalPort %d -State Listen | Select-Object LocalAddress,LocalPort,OwningProcess" % (port, port))
            out.append("清进程 %d：Get-Process -Id %d | Stop-Process" % (pid, pid))
        else:
            out.append("看 %d 端口：lsof -nP -iTCP:%d -sTCP:LISTEN" % (port, port))
            out.append("清进程 %d：kill %d" % (pid, pid))
    return out


def run_daily(pw, args, issues, busy_waived: list[str], gate_ports: tuple[int, ...]) -> int:
    """MB90′ / P1421：日循环新壳的真 DOM 长跑，沿用 classic 的九项尺子。

    这里不读 __autoplay、不改 runspeed、不注游戏状态。只点玩家看得见的四个真按钮，
    从 DOM 读日号/晚报；rAF 自己计秒，首尾不完整的两个桶不计。缺省 5 天是下限，
    到了仍继续跑到 --minutes，和 classic 一样看后段堆与帧率。
    """
    from playwright.sync_api import sync_playwright  # noqa: F401 - 与 classic 同源
    errors: list[str] = []
    bad_http: list[str] = []
    actions: dict[str, int] = {}
    heaps: list[int] = []
    day_rows: list[dict] = []
    action_error: str | None = None
    browser_name = ""
    browser = None
    landed = False
    started = time.time()
    budget = args.minutes * 60
    mid_done = False

    def count(label: str) -> None:
        actions[label] = actions.get(label, 0) + 1

    report = {
        "mode": "daily", "url": args.url, "minutes": args.minutes, "min_days": args.min_days,
        "report_path": str(EVIDENCE / "daily-run.json"),
        "gate_ports": list(gate_ports), "preflight_issues": list(issues),
        "busy_waived": list(busy_waived), "checks": {}, "actions": actions,
        "days_completed": 0, "day_rows": day_rows,
    }
    try:
        browser, browser_name = launch(pw)
        report["browser"] = browser_name
        ctx = browser.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=1)
        page = ctx.new_page()
        page.on("console", lambda m: errors.append(m.text[:300]) if m.type == "error" else None)
        page.on("pageerror", lambda e: errors.append(f"pageerror: {e}"[:300]))
        page.on("response", lambda r: bad_http.append(f"{r.status} {r.url}") if r.status >= 400 else None)
        # 真用户开局：选址 → 挑风格 → 开门；之后每个日循环动作都用真 click。
        page.goto(args.url, wait_until="load", timeout=30000)
        page.wait_for_selector(".sitecard", timeout=25000)
        page.locator('.sitecard[data-site="alley"]').first.click(timeout=5000)
        count("site_alley")
        page.wait_for_selector("[data-chips] .chip", timeout=8000)
        page.locator("[data-chips] .chip").first.click(timeout=5000)
        count("style_first")
        page.wait_for_function("()=>{const b=document.querySelector('[data-open]');return !!b&&!b.disabled}", timeout=15000)
        page.locator("[data-open]").first.click(timeout=5000)
        count("open_shop")
        page.wait_for_function("()=>document.querySelector('[data-flow=\"daily\"]')?.dataset.act==='morning'", timeout=15000)
        landed = True
        page.screenshot(path=str(EVIDENCE / "daily-01-start.png"))
        page.evaluate("""() => {
          const s = window.__mb90DailyRaf = {start: performance.now(), last: 0, frames: 0, bins: [], worst: 0};
          function tick(t) {
            if (s.last) {
              const sec = Math.floor((t - s.start) / 1000);
              s.bins[sec] = (s.bins[sec] || 0) + 1;
              s.frames += 1;
              s.worst = Math.max(s.worst, t - s.last);
            }
            s.last = t;
            requestAnimationFrame(tick);
          }
          requestAnimationFrame(tick);
        }""")
        started = time.time()
        deadline = started + budget
        next_heap = started
        while time.time() < deadline:
            now = time.time()
            if now >= next_heap:
                h = heap_now(page)
                if h > 0:
                    heaps.append(h)
                next_heap = now + max(15.0, budget / 12.0)
            if not mid_done and now - started >= budget / 2:
                page.screenshot(path=str(EVIDENCE / "daily-02-mid.png"))
                mid_done = True
            st = page.evaluate("""() => {
              const r=document.querySelector('[data-flow="daily"]');
              const act=r?.dataset.act || '';
              const stat={}; for(const k of ['revenue','served','cash','score']) stat[k]=(document.querySelector('[data-flow-stat="'+k+'"]')?.textContent || '').trim();
              return {act, day:r?.dataset.day || '', flowLive:r?.dataset.flowLive || '', stat,
                      canvas:!!document.querySelector('#game canvas')};
            }""")
            act = st.get("act")
            try:
                if act == "morning":
                    page.locator('[data-flow-cta="to-cards"]').first.click(timeout=1500)
                    count("to_cards")
                elif act == "cards":
                    page.locator("button[data-card-id]").first.click(timeout=1500)
                    count("pick_card")
                elif act == "evening":
                    day = int(st.get("day") or 0)
                    known = {int(row.get("day") or 0) for row in day_rows}
                    if day > 0 and day not in known:
                        stat = st.get("stat") or {}
                        day_rows.append({"day": day, "stats": stat,
                                         "complete": all(str(stat.get(k, "")).strip() for k in ("revenue", "served", "cash", "score"))})
                        count("day_closed")
                    if time.time() >= deadline - 0.8:
                        break
                    page.locator('[data-flow-cta="next-day"]').first.click(timeout=1500)
                    count("next_day")
                elif act not in ("running",):
                    action_error = f"unknown daily act: {act!r}"
                    break
            except Exception as exc:  # noqa: BLE001 - 写进报告，不伪装正常红
                action_error = f"{type(exc).__name__}: {exc}"[:500]
                break
            page.wait_for_timeout(100)
        page.screenshot(path=str(EVIDENCE / "daily-03-end.png"))
        landed = True
        raf = page.evaluate("""() => {
          const s=window.__mb90DailyRaf, b=(s?.bins || []).slice(1,-1);
          return {frames:s?.frames || 0, seconds:s ? (performance.now()-s.start)/1000 : 0, worst_gap_ms:s?.worst || 0,
                  fps_min:b.length ? Math.min(...b) : 0,
                  fps_avg:b.length ? b.reduce((a,x)=>a+x,0)/b.length : 0, bins:b.length};
        }""")
    except Exception as exc:  # noqa: BLE001 - 开档/浏览器故障也出可读报告
        action_error = action_error or f"{type(exc).__name__}: {exc}"[:500]
        raf = {"frames": 0, "seconds": 0, "worst_gap_ms": 0, "fps_min": 0, "fps_avg": 0, "bins": 0}
    finally:
        if browser is not None and not args.keep_open:
            try:
                browser.close()
            except Exception:  # noqa: BLE001
                pass

    fps_min = round(float(raf.get("fps_min", 0)), 1)
    fps_avg = round(float(raf.get("fps_avg", 0)), 1)
    completed = len(day_rows)
    bad_errors = [e for e in errors if not any(a in e for a in ERROR_ALLOW)]
    off_api = [r for r in bad_http if "/laoyou-api/" not in r]
    line_calls = [r for r in bad_http if "/laoyou-api/line" in r]
    per_day = round(len(line_calls) / max(1, completed), 2)
    heap_growth = None
    if len(heaps) >= 4:
        head = sorted(heaps[:3])[0]
        tail = sorted(heaps[-3:])[0]
        if head > 0:
            heap_growth = round((tail - head) / head, 3)
    checks = {
        "hud_alive": landed and bool(raf.get("frames", 0) > 0),
        "days_reached": completed >= args.min_days,
        "phase_playing": action_error is None,
        "fps_min": fps_min >= args.min_fps,
        "fps_avg": fps_avg >= args.min_fps_avg,
        "errors_clean": len(bad_errors) == 0,
        "http_only_api": len(off_api) == 0,
        "api_budget": per_day <= args.max_api_per_day,
        "heap_bounded": None if heap_growth is None else heap_growth <= args.heap_growth,
        "daily_cycles": completed >= 1 and all(row.get("complete") for row in day_rows),
    }
    failed = [k for k, v in checks.items() if v is False]
    report.update({
        "checks": checks, "failed": failed, "days": completed,
        "fps": {"min": fps_min, "avg": fps_avg, "n": int(raf.get("bins", 0)), "frames": int(raf.get("frames", 0)),
                "seconds": round(float(raf.get("seconds", 0)), 2), "worst_gap_ms": round(float(raf.get("worst_gap_ms", 0)), 2)},
        "heap": {"samples": heaps, "growth": heap_growth}, "errors": errors[:20], "bad_errors": bad_errors[:20],
        "http_4xx": bad_http[:20], "off_api": off_api[:20], "line_calls": len(line_calls), "line_per_day": per_day,
        "action_error": action_error,
    })
    (EVIDENCE / "daily-run.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"[playthrough:daily] 跑了 {args.minutes:g} 分钟 · 到第 {completed} 天（门槛 {args.min_days}）· 动作 {actions}")
    print(f"[playthrough:daily] fps min {fps_min} / avg {fps_avg}（桶 {report['fps']['n']} · 帧 {report['fps']['frames']}）")
    print(f"[playthrough:daily] 堆采样 {len(heaps)} 次 · 增长 {heap_growth if heap_growth is not None else '未量到'}")
    print(f"[playthrough:daily] console error {len(errors)} 条（红 {len(bad_errors)}）· 4xx {len(bad_http)} 条（接口外 {len(off_api)}）· action_error={action_error}")
    for k, v in checks.items():
        print(f"  {'—' if v is None else ('ok' if v else 'FAIL'):5} {k}")
    if failed:
        print(f"[playthrough:daily] 不通过：{', '.join(failed)} · 证据 → {EVIDENCE / 'daily-run.json'}")
        return 1
    print(f"[playthrough:daily] 全通过 · 证据 → {EVIDENCE / 'daily-run.json'}")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default=pw_url())
    ap.add_argument("--minutes", type=float, default=5.0)
    ap.add_argument("--mode", choices=("classic", "daily"), default="classic",
                    help="classic = 原 HUD 自动动作；daily = 真 DOM 走日循环新壳（默认门槛 5 天）")
    ap.add_argument("--min-days", type=int, default=None,
                    help="到期游戏日；缺省 classic 20、daily 5，显式值不被 mode 改写")
    ap.add_argument("--min-fps", type=float, default=30.0)
    ap.add_argument("--min-fps-avg", type=float, default=45.0)
    ap.add_argument("--max-api-per-day", type=float, default=3.0, help="一天最多打几次一句话接口（P429 的判据）")
    ap.add_argument("--heap-growth", type=float, default=0.6)
    ap.add_argument("--keep-open", action="store_true")
    ap.add_argument(
        "--strategy",
        choices=("a", "b"),
        default="a",
        help="a = 每一拍都按量尺动手（现状）；b = 只等客：只在掉出 playing 或每 25 拍才动一次手（P439）",
    )
    ap.add_argument("--wait-seconds", type=float, default=30.0, help="有邻居占 CPU 时先等多久再重检（P526）")
    ap.add_argument("--allow-busy", action="store_true", help="邻居还赖着也照跑（P526 的逃生门，日志里会记一笔）")
    ap.add_argument(
        "--gate-ports",
        default=os.environ.get("DS_GATE_PORTS", DEFAULT_GATE_PORTS),
        help="自检要盯的端口表（批 MB15′ / P840）：`4245-4248` 或 `4300,4302`，默认 %s" % DEFAULT_GATE_PORTS,
    )
    ap.add_argument("--preflight-only", action="store_true", help="只跑开跑前自检就退出（探针不必等满 5 分钟）")
    args = ap.parse_args()
    if args.min_days is None:
        args.min_days = 5 if args.mode == "daily" else 20

    try:
        gate_ports = parse_ports(args.gate_ports)
    except ValueError as exc:  # noqa: BLE001
        print(f"[playthrough] --gate-ports 看不懂：{exc}")
        return 2
    print("[playthrough] 自检端口表 %s（%d 个）" % (ports_spec(gate_ports), len(gate_ports)))

    # 批 BT′ / P526：先看有没有替身在跑 —— 否则量到的 fps 是**邻居的**，不是游戏的。
    # 批 MB16′（解 P855）：`--allow-busy` 放行了什么，必须留痕。
    # 以前只往 stdout 丢一句「注意：N 条没清」，报告里空空如也 —— 事后看证据不知道那一轮
    # 是在「院子里有人」的状态下跑出来的。现在逐条进 `busy_waived`。
    busy_waived: list[str] = []

    busy = busy_neighbours()
    if busy:
        busy = wait_quiet(args.wait_seconds)
    if busy:
        if args.allow_busy:
            busy_waived.extend("邻居占 CPU：%s" % (line[:200],) for line in busy)
            print(f"[playthrough] 注意：仍有 {len(busy)} 个邻居在跑，fps 会被拉低（--allow-busy）")
        else:
            print(f"[playthrough] 还有占 CPU 的邻居没跑完：{busy[0][:160]}")
            print("[playthrough] 长跑门量的是 fps，邻居会把主线程抢走（批 BD′ 出过 fps_min 29.0 的假红）")
            print("[playthrough] 等它跑完再来；确实要现在就跑，加 --allow-busy")
            return 4

    # 批 MB14′ / P838：端口与残留浏览器。这两样不会像替身那样明着占 CPU，
    # 但会让门连错产物、或者多一个进程跟你抢主线程（批 MB13′ 首跑 fps_min 18.0）。
    issues = preflight_issues(args.url, ports=gate_ports)
    if issues:
        print("[playthrough] 开跑前自检没通过：")
        for line in issues:
            print(f"[playthrough]   {line}")
        if not args.allow_busy:
            print("[playthrough] 先清掉再来：")
            for hint in port_conflict_commands(issues):
                print("[playthrough]   " + hint)
            if os.name == "nt":
                print("[playthrough]   看端口 Get-NetTCPConnection -State Listen | Where-Object { @(%s) -contains $_.LocalPort }" % (",".join(str(p) for p in gate_ports)))
            print("[playthrough]   清残留 Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -like '*remote-debugging-pipe*' -or $_.CommandLine -like '*remote-debugging-port*' } | ForEach-Object { Stop-Process -Id $_.ProcessId }")
            print("[playthrough] 确实要现在就跑，加 --allow-busy")
            return 4
        busy_waived.extend("开跑前自检：%s" % (line[:200],) for line in issues)
        print(f"[playthrough] 注意：{len(issues)} 条没清（--allow-busy）")

    if busy_waived:
        print("[playthrough] 本轮放行了 %d 条（已写进报告的 busy_waived）：" % len(busy_waived))
        for line in busy_waived:
            print(f"[playthrough]   · {line}")

    if args.preflight_only:
        print("[playthrough] 只做自检（--preflight-only）：端口表 %s · 问题 %d 条" % (ports_spec(gate_ports), len(issues)))
        if busy_waived:
            print("[playthrough] 放行（--allow-busy）%d 条：%s" % (len(busy_waived), "；".join(busy_waived)[:400]))
        return 0

    EVIDENCE.mkdir(parents=True, exist_ok=True)
    # 批 BT′ / P439：两条策略的截图与 run.json 分开留，否则后跑的那条会把前一条的证据盖掉。
    tag = "" if args.strategy == "a" else "b-"
    run_name = "run.json" if args.strategy == "a" else f"run-{args.strategy}.json"
    # MB90′：只清 classic 策略自己的三张；旧 glob("*.png") 会误删 daily 的第一/中/尾图。
    for suffix in ("01-start.png", "02-mid.png", "03-end.png"):
        old = EVIDENCE / f"{tag}{suffix}"
        if old.exists():
            old.unlink()

    from playwright.sync_api import sync_playwright

    errors: list[str] = []
    bad_http: list[str] = []
    report = {
        "mode": "classic",
        "min_days": args.min_days,
        "report_path": str(EVIDENCE / run_name),
        "url": args.url,
        "minutes": args.minutes,
        "strategy": args.strategy,
        "gate_ports": list(gate_ports),
        "preflight_issues": list(issues),
        # 批 MB16′ / P855：被 `--allow-busy` 放行掉的每一条（空表 = 这一轮院子是干净的）
        "busy_waived": list(busy_waived),
        "checks": {},
    }

    with sync_playwright() as pw:
        if args.mode == "daily":
            return run_daily(pw, args, issues, busy_waived, gate_ports)
        browser, name = launch(pw)
        report["browser"] = name
        ctx = browser.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=1)
        page = ctx.new_page()
        page.on("console", lambda m: errors.append(m.text[:300]) if m.type == "error" else None)
        page.on("pageerror", lambda e: errors.append(f"pageerror: {e}"[:300]))
        page.on("response", lambda r: bad_http.append(f"{r.status} {r.url}") if r.status >= 400 else None)
        page.add_init_script(INIT)
        page.goto(args.url, wait_until="load", timeout=30000)
        # 批 MB50′ 起：新档首屏要等玩家第一次点按才拉 Phaser（canvas 随之出现）；这里模拟这次交互信号。
        page.evaluate("window.dispatchEvent(new PointerEvent('pointerdown', { bubbles: true }))")
        page.wait_for_selector("#game canvas", timeout=15000)
        page.wait_for_timeout(1200)

        # 开局三连（与各探针同序：选地址 → 挑风格 → 开门 → 上工）
        page.evaluate("() => document.querySelector('.sitecard[data-site=\"alley\"]')?.click()")
        page.wait_for_timeout(250)
        page.evaluate("() => document.querySelector('[data-chips] .chip')?.click()")
        page.wait_for_timeout(250)
        page.evaluate("() => document.querySelector('[data-open]')?.click()")
        page.wait_for_timeout(400)
        page.evaluate("() => document.querySelector('.gbtn.ghost')?.click()")
        page.wait_for_timeout(600)
        page.screenshot(path=str(EVIDENCE / f"{tag}01-start.png"))

        fps: list[float] = []
        heaps: list[int] = []
        actions: dict[str, int] = {}
        days = 0
        stuck = 0
        tick = 0
        started = time.time()
        next_heap = started
        mid_done = False
        budget = args.minutes * 60

        while time.time() - started < budget:
            state = page.evaluate("() => window.__gameState()")
            if isinstance(state.get("fps"), (int, float)):
                fps.append(float(state["fps"]))
            # `phase` 不是 playing 有两种：报账单挂着（正常的、下一拍就被点掉）、真卡住。
            # 前者只会持续一两拍，所以只有「连续 40 拍（约 4 秒）都不是 playing」才算掉出去。
            stuck = stuck + 1 if state.get("phase") != "playing" else 0
            left_playing = stuck >= 40
            days = max(days, int(state.get("time") or 0))
            # 批 BT′ / P439：策略 b 只等客 —— 只在「不是 playing」（报账/升级/事件弹窗挡着）
            # 或每 25 拍（约 2.5 秒）时才动手，其余时间让客人自己排队、吃、走。
            # 两种策略都要跑到 `--min-days`，否则「只等客」这条就等于没验。
            tick += 1
            if args.strategy == "a" or state.get("phase") != "playing" or tick % 25 == 0:
                act = page.evaluate("() => window.__autoplay(window.__gameState())")
                actions[act] = actions.get(act, 0) + 1
            else:
                actions["(等客)"] = actions.get("(等客)", 0) + 1
            now = time.time()
            if now >= next_heap:
                h = heap_now(page)
                if h > 0:
                    heaps.append(h)
                next_heap = now + max(15.0, budget / 12.0)
            if not mid_done and now - started > budget / 2:
                page.screenshot(path=str(EVIDENCE / f"{tag}02-mid.png"))
                mid_done = True
            page.wait_for_timeout(100)

        page.screenshot(path=str(EVIDENCE / f"{tag}03-end.png"))
        hud = page.evaluate(
            """() => ({
              cash: document.querySelector('[data-cash]')?.textContent ?? '',
              date: document.querySelector('.date')?.textContent ?? '',
              canvas: !!document.querySelector('#game canvas'),
            })"""
        )
        if not args.keep_open:
            browser.close()

    fps_min = min(fps) if fps else 0
    fps_avg = round(sum(fps) / len(fps), 1) if fps else 0
    bad_errors = [e for e in errors if not any(a in e for a in ERROR_ALLOW)]
    off_api = [r for r in bad_http if "/laoyou-api/" not in r]
    # 一句话通道被打了多少次：这一项守的是 P429（失败无冷却会让它一天十几次）
    line_calls = [r for r in bad_http if "/laoyou-api/line" in r]
    per_day = round(len(line_calls) / max(1, days), 2)

    heap_growth = None
    if len(heaps) >= 4:
        head = sorted(heaps[:3])[0]
        tail = sorted(heaps[-3:])[0]
        if head > 0:
            heap_growth = round((tail - head) / head, 3)

    checks = {
        "hud_alive": bool(hud.get("canvas")) and str(hud.get("cash", "")).strip() != "",
        "days_reached": days >= args.min_days,
        "phase_playing": not left_playing,
        "fps_min": fps_min >= args.min_fps,
        "fps_avg": fps_avg >= args.min_fps_avg,
        "errors_clean": len(bad_errors) == 0,
        "http_only_api": len(off_api) == 0,
        # 一天最多打几次一句话接口：冷却修好之后应当是「几次」，不是一个游戏日十几次
        "api_budget": per_day <= args.max_api_per_day,
        "heap_bounded": None if heap_growth is None else heap_growth <= args.heap_growth,
    }
    failed = [k for k, v in checks.items() if v is False]

    report.update(
        {
            "checks": checks,
            "failed": failed,
            "days": days,
            "fps": {"min": fps_min, "avg": fps_avg, "n": len(fps)},
            "heap": {"samples": heaps, "growth": heap_growth},
            "errors": errors[:20],
            "bad_errors": bad_errors[:20],
            "http_4xx": bad_http[:20],
            "off_api": off_api[:20],
            "actions": actions,
            "line_calls": len(line_calls),
            "line_per_day": per_day,
            "hud": hud,
        }
    )
    (EVIDENCE / run_name).write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")

    print(f"[playthrough] 跑了 {args.minutes:g} 分钟 · 策略 {args.strategy} · 到第 {days} 天 · 动作 {actions}")
    print(f"[playthrough] fps min {fps_min} / avg {fps_avg}（采样 {len(fps)} 次）")
    print(f"[playthrough] 堆采样 {len(heaps)} 次 · 增长 {heap_growth if heap_growth is not None else '未量到'}")
    print(f"[playthrough] 一句话接口 {len(line_calls)} 次（{per_day} 次/天，上限 {args.max_api_per_day}）")
    print(f"[playthrough] console error {len(errors)} 条（其中不在白名单 {len(bad_errors)} 条）· 4xx {len(bad_http)} 条（不在接口 {len(off_api)} 条）")
    for k, v in checks.items():
        mark = "—" if v is None else ("ok" if v else "FAIL")
        print(f"  {mark:5} {k}")
    if failed:
        print(f"[playthrough] 不通过：{', '.join(failed)}")
        print(f"[playthrough] 证据 → {EVIDENCE}")
        return 1
    print(f"[playthrough] 全通过 · 证据 → {EVIDENCE}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
