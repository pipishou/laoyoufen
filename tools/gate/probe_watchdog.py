# -*- coding: utf-8 -*-
"""探针看门狗（P1055）：一支探针卡死，不许让整批静默挂住。

背景（2026-12-13 MB32′ 收口实测）：
  `iphone_flow_probe.py`（Playwright WebKit）在 12:50:06 起跑后挂死，
  进程累计 CPU 只有 0.9 秒 —— 也就是说它没在算，是在**等**某个调用返回；
  而我当时用后台 job 拿输出，`job_output` 一直回「no new output」，
  于是一直以为「还在跑」，直到 14:36 才发现，白等 **107 分钟**。

怎么用（每支探针两行，放在 import 之后、主体之前）：

    import probe_watchdog
    probe_watchdog.arm("mb32")

行为：
  · 默认 420 秒；环境变量 `PROBE_WATCHDOG_SECONDS` 可覆盖（`0` = 关掉）；
  · 到点打印**当前栈**（卡在哪个函数、哪一行），然后 `os._exit(97)`；
  · 退出码 **97 = 超时自杀**，与 0（全绿）/ 1（有红）区分开 ——
    扫批脚本据此单独报警，不用人盯着看。

注意：看门狗只解决「卡死不说话」，不解决「慢」。单支探针正常 20–90 秒，
      真超过 420 秒基本就是卡住了（等元素 forever、等 dev server 起不来、
      等某个 promise 永不到齐）。要么改判据的等待上限，要么认它坏了。
"""
import faulthandler
import os
import sys
import tempfile
import threading
import time

DEFAULT_SECONDS = 420.0
_started = {}
_timer = None


def arm(name, seconds=None):
    """给当前探针上表。返回实际生效的秒数（0 = 没上表）。"""
    global _timer
    raw = os.environ.get("PROBE_WATCHDOG_SECONDS")
    try:
        sec = float(raw) if raw not in (None, "") else float(seconds or DEFAULT_SECONDS)
    except ValueError:
        sec = float(seconds or DEFAULT_SECONDS)
    _started[name] = time.time()
    if sec <= 0:
        print("[watchdog] %s 关着（PROBE_WATCHDOG_SECONDS=0）" % name, flush=True)
        return 0.0
    print("[watchdog] %s 上表 %.0fs：超时打栈并 exit 97" % (name, sec), flush=True)
    t = threading.Timer(sec, _fire, args=(name, sec))
    t.daemon = True
    t.start()
    _timer = t
    return sec


def disarm():
    """（可选）主动撤表；不撤也行，进程正常退出时 daemon 线程跟着走。"""
    global _timer
    if _timer is not None:
        try:
            _timer.cancel()
        except Exception:
            pass
        _timer = None


def _fire(name, sec):
    used = time.time() - _started.get(name, time.time())
    head = "\n[watchdog] %s 跑了 %.0fs 还没完（上限 %.0fs），下面是卡住的位置：\n" % (name, used, sec)
    sys.stderr.write(head)
    sys.stderr.flush()
    try:
        faulthandler.dump_traceback(file=sys.stderr)
    except Exception as exc:  # 栈打不出来也要说一声，别静默
        sys.stderr.write("[watchdog] 栈打印失败：%r\n" % (exc,))
    sys.stderr.flush()
    # 顺手落一份到磁盘，后台 job 读不到流的时候还能看文件。
    # 落系统临时目录（不进仓库，免得判据/工作树被脏文件干扰）；要指到别处用
    # 环境变量 PROBE_WATCHDOG_LOG_DIR。
    try:
        log_dir = os.environ.get("PROBE_WATCHDOG_LOG_DIR") or tempfile.gettempdir()
        os.makedirs(log_dir, exist_ok=True)
        with open(os.path.join(log_dir, "probe_watchdog_%s.log" % name), "a", encoding="utf-8") as fh:
            fh.write(head)
            fh.write("[watchdog] 退出码 97（超时自杀）\n")
    except Exception:
        pass
    os._exit(97)
