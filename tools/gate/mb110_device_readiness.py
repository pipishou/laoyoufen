#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""MB110' / P1436: 只读探测本机的真机调试链路与 Playwright 引擎可用性。

边界（必须如实读）
------------------
* 本脚本只回答三件事：本机有没有 adb（能找到哪些设备 / 是否可用）、
  有没有 iOS 调试工具链、Playwright 三个本机引擎能不能启动并报版本。
* 它**不执行**任何真机检查、不打开产品页面、不发网络请求、不修改产品文件；
  唯一写入是 ``--out`` 指定的 JSON 报告（默认 runs/W0-mb110/device-readiness.json）。
* adb 未安装时，物理 Android 设备数量是 **unknown**（不能写成 0 台已确认没有）；
  Windows 主机枚举 iOS 设备 / Safari Web Inspector 不可用，写 unavailable。
* Playwright Chromium / Firefox / WebKit 都是**本机桌面引擎**，不是真机 iOS Safari、
  不是 Android Chrome、不是微信 XWeb/WKWebView，不能用来把真机项标成 pass。
* 退出码：0 = 报告已生成（不代表任何真机项通过）；2 = 报告写入失败或脚本异常。

用法::

    python -X utf8 tools/gate/mb110_device_readiness.py
    python -X utf8 tools/gate/mb110_device_readiness.py --out runs/W0-mb110/device-readiness.json
    python -X utf8 tools/gate/mb110_device_readiness.py --no-browser
"""

from __future__ import annotations

import argparse
import importlib.metadata
import json
import os
import platform
import shutil
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

SCRIPT_PATH = Path(__file__).resolve()
REPO_ROOT = SCRIPT_PATH.parents[2]
DEFAULT_OUT = REPO_ROOT / "runs" / "W0-mb110" / "device-readiness.json"

ENGINES = ("chromium", "firefox", "webkit")
DEVICE_CHECKS = (
    ("ios-safari", "真机 iOS Safari（含安全区/动态地址栏/旋转）"),
    ("android-chrome", "真机 Android Chrome（含工具栏/下拉刷新/返回键）"),
    ("wechat-builtin", "微信内置浏览器（iOS WKWebView / Android XWeb）"),
    ("ime-keyboard", "系统输入法 composition / 软键盘顶起与收起"),
    ("lockscreen-background", "锁屏 / 切后台 / 杀后台恢复"),
)


def _safe_reconfigure_stdout() -> None:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass


def _run(cmd: List[str], timeout: float = 10.0) -> Dict[str, Any]:
    """执行只读命令，返回 returncode / stdout / stderr / error。"""
    started = time.monotonic()
    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            timeout=timeout,
        )
        out = proc.stdout.decode("utf-8", errors="replace")
        err = proc.stderr.decode("utf-8", errors="replace")
        return {
            "command": cmd,
            "returncode": proc.returncode,
            "stdout": out.strip(),
            "stderr": err.strip(),
            "error": None,
            "elapsed_ms": int((time.monotonic() - started) * 1000),
        }
    except FileNotFoundError as exc:
        return {
            "command": cmd,
            "returncode": None,
            "stdout": "",
            "stderr": "",
            "error": "FileNotFoundError: %s" % exc,
            "elapsed_ms": int((time.monotonic() - started) * 1000),
        }
    except subprocess.TimeoutExpired as exc:
        return {
            "command": cmd,
            "returncode": None,
            "stdout": "",
            "stderr": "",
            "error": "TimeoutExpired after %.1fs" % timeout,
            "elapsed_ms": int((time.monotonic() - started) * 1000),
        }
    except Exception as exc:  # noqa: BLE001 - 报告如实记录任何异常
        return {
            "command": cmd,
            "returncode": None,
            "stdout": "",
            "stderr": "",
            "error": "%s: %s" % (type(exc).__name__, exc),
            "elapsed_ms": int((time.monotonic() - started) * 1000),
        }


def _adb_candidates() -> List[Path]:
    seen: List[Path] = []
    found = shutil.which("adb")
    if found:
        seen.append(Path(found))

    env_dirs: List[str] = []
    for key in ("ANDROID_HOME", "ANDROID_SDK_ROOT"):
        value = os.environ.get(key)
        if value:
            env_dirs.append(value)
    local_app = os.environ.get("LOCALAPPDATA")
    profile = os.environ.get("USERPROFILE") or os.environ.get("HOME")
    for base in (local_app, profile):
        if base:
            env_dirs.append(os.path.join(base, "AppData", "Local", "Android", "Sdk"))
            env_dirs.append(os.path.join(base, "Android", "Sdk"))
    env_dirs.extend(
        [
            r"C:\Android\platform-tools",
            r"C:\Android\Sdk\platform-tools",
            r"D:\platform-tools",
            r"D:\Android\platform-tools",
            r"D:\Android\Sdk\platform-tools",
            r"C:\Program Files\Android\platform-tools",
            r"C:\Program Files (x86)\Android\platform-tools",
        ]
    )
    exe_names = ("adb.exe", "adb") if os.name == "nt" else ("adb",)
    for directory in env_dirs:
        for name in exe_names:
            candidate = Path(directory) / name
            if candidate.is_file() and candidate not in seen:
                seen.append(candidate)
    return seen


def probe_adb() -> Dict[str, Any]:
    """只读探测 adb；找不到 / 没设备 / 未授权都如实分开记。"""
    result: Dict[str, Any] = {
        "available": False,
        "executable": None,
        "checked_candidates": [str(p) for p in _adb_candidates()],
        "version": None,
        "devices": [],
        "authorized_device_count": 0,
        "unauthorized_count": 0,
        "offline_count": 0,
        "enumeration": "unavailable",
        "status": "unavailable",
        "raw_devices_output": None,
        "error": None,
        "note": "",
    }
    candidates = [Path(p) for p in result["checked_candidates"]]
    found = next((p for p in candidates if p.is_file()), None)
    if found is None:
        result["error"] = (
            "adb not found in PATH, ANDROID_HOME/ANDROID_SDK_ROOT, "
            "%LOCALAPPDATA%\\Android\\Sdk or common install dirs"
        )
        result["note"] = "adb 未安装：无法枚举 Android 物理设备（数量 unknown，不是 0 台）。"
        return result

    result["executable"] = str(found)
    result["available"] = True
    result["status"] = "no_devices"

    version = _run([str(found), "version"], timeout=10.0)
    result["version"] = {
        "returncode": version["returncode"],
        "stdout": version["stdout"],
        "stderr": version["stderr"],
        "error": version["error"],
    }

    listing = _run([str(found), "devices", "-l"], timeout=12.0)
    result["raw_devices_output"] = listing["stdout"]
    if listing["error"] or listing["returncode"] not in (0, None):
        result["status"] = "error"
        result["enumeration"] = "error"
        result["error"] = listing["error"] or listing["stderr"] or (
            "adb devices exited %s" % listing["returncode"]
        )
        result["note"] = "adb 存在但 devices -l 执行失败，物理设备数量 unknown。"
        return result

    devices: List[Dict[str, Any]] = []
    for line in listing["stdout"].splitlines():
        text = line.strip()
        if not text or text.startswith("List of devices attached") or text.startswith("*"):
            continue
        tokens = text.split()
        if len(tokens) < 2:
            continue
        serial, state = tokens[0], tokens[1]
        extras: Dict[str, str] = {}
        for token in tokens[2:]:
            if ":" in token:
                key, value = token.split(":", 1)
                extras[key] = value
        devices.append({"serial": serial, "state": state, "fields": extras})

    result["devices"] = devices
    result["enumeration"] = "ok"
    result["authorized_device_count"] = sum(1 for d in devices if d["state"] == "device")
    result["unauthorized_count"] = sum(1 for d in devices if d["state"] == "unauthorized")
    result["offline_count"] = sum(1 for d in devices if d["state"] == "offline")
    if result["authorized_device_count"] > 0:
        result["status"] = "device_attached"
        result["note"] = (
            "adb 可用且枚举到 %d 台已授权物理设备；本脚本仅枚举，未做任何真机检查。"
            % result["authorized_device_count"]
        )
    else:
        result["status"] = "no_devices"
        result["note"] = "adb 可用，但未枚举到已授权（state=device）的物理设备。"
    return result


def probe_ios_tooling() -> Dict[str, Any]:
    """记录 iOS 真机调试链路是否具备（Windows 上必然 unavailable）。"""
    system = platform.system()
    safaridriver = shutil.which("safaridriver")
    xcrun = shutil.which("xcrun")
    idevice = shutil.which("idevice_id") or shutil.which("ideviceinfo")
    available = bool(system == "Darwin" and xcrun and safaridriver)
    return {
        "host_system": system,
        "xcrun": xcrun,
        "safaridriver": safaridriver,
        "libimobiledevice_tool": idevice,
        "macos_web_inspector_available": available,
        "enumeration": "available" if available else "unavailable",
        "status": "available" if available else "unavailable",
        "note": (
            "iOS 真机枚举与 Safari Web Inspector 需要 macOS；当前主机为 %s，"
            "本脚本不声称检测过任何 iPhone。" % system
        ),
    }


def probe_playwright(launch_browsers: bool) -> Dict[str, Any]:
    """探测 Playwright 包与三个本机引擎；逐引擎捕获错误，不因个别失败中断。"""
    out: Dict[str, Any] = {
        "package_version": None,
        "browsers_path_env": os.environ.get("PLAYWRIGHT_BROWSERS_PATH"),
        "engines": {},
        "engines_launched_ok": 0,
        "engines_requested": list(ENGINES),
        "note": (
            "Playwright 的 Chromium / Firefox / WebKit 是本机桌面引擎（无头启动探测），"
            "不是真机 iOS Safari、不是 Android Chrome、不是微信内置 WebView。"
        ),
        "error": None,
    }
    try:
        out["package_version"] = importlib.metadata.version("playwright")
    except Exception as exc:  # noqa: BLE001
        out["error"] = "cannot read playwright package version: %s" % exc

    for engine in ENGINES:
        out["engines"][engine] = {
            "ok": False,
            "version": None,
            "executable_path": None,
            "elapsed_ms": None,
            "error": None,
            "kind": "local-playwright-desktop-engine (NOT a real device)",
        }

    if not launch_browsers:
        out["note"] += " 本次以 --no-browser 运行，未启动引擎。"
        return out

    try:
        from playwright.sync_api import sync_playwright  # type: ignore
    except Exception as exc:  # noqa: BLE001
        out["error"] = "cannot import playwright.sync_api: %s: %s" % (type(exc).__name__, exc)
        return out

    playwright = None
    try:
        playwright = sync_playwright().start()
    except Exception as exc:  # noqa: BLE001
        out["error"] = "sync_playwright().start() failed: %s: %s" % (type(exc).__name__, exc)
        return out

    try:
        for engine in ENGINES:
            entry = out["engines"][engine]
            started = time.monotonic()
            browser = None
            try:
                browser_type = getattr(playwright, engine)
                try:
                    entry["executable_path"] = browser_type.executable_path
                except Exception as exc:  # noqa: BLE001
                    entry["executable_path_error"] = "%s: %s" % (type(exc).__name__, exc)
                browser = browser_type.launch(headless=True, timeout=20000)
                entry["version"] = browser.version
                entry["ok"] = True
            except Exception as exc:  # noqa: BLE001
                entry["error"] = "%s: %s" % (type(exc).__name__, exc)
            finally:
                entry["elapsed_ms"] = int((time.monotonic() - started) * 1000)
                if browser is not None:
                    try:
                        browser.close()
                    except Exception:
                        pass
    finally:
        try:
            playwright.stop()
        except Exception:
            pass

    out["engines_launched_ok"] = sum(1 for e in out["engines"].values() if e["ok"])
    return out


def build_report(launch_browsers: bool) -> Dict[str, Any]:
    now = datetime.now().astimezone()
    adb = probe_adb()
    ios = probe_ios_tooling()
    pw = probe_playwright(launch_browsers)

    if adb["enumeration"] == "ok":
        android_summary = "%d authorized device(s), %d unauthorized, %d offline" % (
            adb["authorized_device_count"],
            adb["unauthorized_count"],
            adb["offline_count"],
        )
    else:
        android_summary = "unknown (%s)" % adb["enumeration"]

    report: Dict[str, Any] = {
        "schema": "mb110-device-readiness/1",
        "batch": "MB110'",
        "generated_at": now.isoformat(timespec="seconds"),
        "repo_root": str(REPO_ROOT),
        "script": "tools/gate/mb110_device_readiness.py",
        "host": {
            "platform": platform.platform(),
            "system": platform.system(),
            "release": platform.release(),
            "version": platform.version(),
            "machine": platform.machine(),
            "python": platform.python_version(),
            "node": None,
            "is_windows": platform.system() == "Windows",
            "is_macos": platform.system() == "Darwin",
        },
        "adb": adb,
        "ios_tooling": ios,
        "playwright": pw,
        "physical_devices": {
            "android": {
                "enumeration": adb["enumeration"],
                "authorized_count": adb["authorized_device_count"] if adb["enumeration"] == "ok" else None,
                "devices": adb["devices"],
                "summary": android_summary,
            },
            "ios": {
                "enumeration": ios["enumeration"],
                "count": None,
                "summary": "unknown (requires macOS + Xcode/Safari tooling; not enumerated on %s)" % platform.system(),
            },
            "real_wechat": {
                "status": "not_run",
                "summary": "无法由本脚本判定或驱动真实微信客户端",
            },
        },
        "real_device_checks": [
            {"id": cid, "label": label, "status": "not_run"} for cid, label in DEVICE_CHECKS
        ],
        "real_device_verdict": {
            "status": "not_run",
            "passed": False,
            "note": (
                "本报告只做本机只读探测：adb 枚举、iOS 工具链、Playwright 本机引擎启动。"
                "P1436 的 iOS Safari / Android Chrome / 微信内置 / 输入法 / 锁屏切后台全部仍是 not_run，"
                "需要真机按 runs/W0-mb110/p1436-device-kit.md 执行并回收证据。"
            ),
        },
        "read_only": True,
        "product_files_modified": False,
        "exit_code_meaning": "0 = report generated (NOT a real-device pass); 2 = report write/internal failure",
    }

    node = shutil.which("node")
    if node:
        node_run = _run([node, "--version"], timeout=8.0)
        report["host"]["node"] = (node_run["stdout"] or node_run["error"] or "").strip() or None
    return report


def build_summary(report: Dict[str, Any]) -> List[str]:
    adb = report["adb"]
    ios = report["ios_tooling"]
    pw = report["playwright"]
    lines: List[str] = []
    lines.append("[mb110_device_readiness] generated_at=%s" % report["generated_at"])
    lines.append(
        "[host] %s | python %s | node %s"
        % (report["host"]["platform"], report["host"]["python"], report["host"]["node"])
    )
    lines.append(
        "[adb] available=%s status=%s enumeration=%s authorized=%s unauthorized=%s offline=%s"
        % (
            adb["available"],
            adb["status"],
            adb["enumeration"],
            adb["authorized_device_count"] if adb["enumeration"] == "ok" else "unknown",
            adb["unauthorized_count"] if adb["enumeration"] == "ok" else "unknown",
            adb["offline_count"] if adb["enumeration"] == "ok" else "unknown",
        )
    )
    if adb.get("error"):
        lines.append("[adb] error=%s" % adb["error"])
    if adb.get("executable"):
        lines.append("[adb] executable=%s" % adb["executable"])
    if adb.get("raw_devices_output"):
        lines.append("[adb] devices -l output: %s" % adb["raw_devices_output"].replace("\n", " | "))
    lines.append(
        "[ios] status=%s macos_web_inspector_available=%s xcrun=%s safaridriver=%s"
        % (ios["status"], ios["macos_web_inspector_available"], ios["xcrun"], ios["safaridriver"])
    )
    lines.append(
        "[playwright] package=%s browsers_path=%s engines_ok=%d/%d"
        % (
            pw["package_version"],
            pw["browsers_path_env"],
            pw["engines_launched_ok"],
            len(pw["engines_requested"]),
        )
    )
    for engine in ENGINES:
        e = pw["engines"][engine]
        lines.append(
            "[playwright:%s] ok=%s version=%s elapsed_ms=%s error=%s"
            % (engine, e["ok"], e["version"], e["elapsed_ms"], e["error"])
        )
    if pw.get("error"):
        lines.append("[playwright] error=%s" % pw["error"])
    lines.append(
        "[real-device] status=not_run passed=false | ios-safari=not_run android-chrome=not_run "
        "wechat-builtin=not_run ime-keyboard=not_run lockscreen-background=not_run"
    )
    lines.append(
        "[verdict] 本机探测完成，不代表任何真机检查通过；真机检查须按 runs/W0-mb110/p1436-device-kit.md 由测试者在真实设备执行。"
    )
    return lines


def main(argv: Optional[List[str]] = None) -> int:
    _safe_reconfigure_stdout()
    parser = argparse.ArgumentParser(
        description="Read-only local probe: adb / iOS tooling / Playwright engines (NOT a real-device test)."
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=DEFAULT_OUT,
        help="JSON report path (default: runs/W0-mb110/device-readiness.json)",
    )
    parser.add_argument(
        "--no-browser",
        action="store_true",
        help="skip launching Playwright engines (only report package metadata)",
    )
    args = parser.parse_args(argv)

    try:
        report = build_report(launch_browsers=not args.no_browser)
        lines = build_summary(report)
        out_path = args.out if args.out.is_absolute() else (REPO_ROOT / args.out)
        out_path = out_path.resolve()
        out_path.parent.mkdir(parents=True, exist_ok=True)
        # Python 3.9 的 Path.write_text 没有 newline 参数，用 open 显式写 LF。
        with out_path.open("w", encoding="utf-8", newline="\n") as handle:
            handle.write(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
        for line in lines:
            print(line)
        print("[written] %s" % out_path)
        return 0
    except Exception as exc:  # noqa: BLE001
        print("[fatal] %s: %s" % (type(exc).__name__, exc), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
