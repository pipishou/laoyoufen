"""眼睛绿（eye gate）：把「改完了」变成「改完并看见过」。

规矩来自 CCGS `.claude/docs/run-and-observe.md` 与本项目 `docs/gates.md` §3–§4：

  1. 玩家可见的改动，关闭前必须在真实视口里启动、截图、看图。
  2. 只有截图，没有 stamp 的，算「没评估」不算「通过」。
  3. 截图之后源文件又被改过，证据就旧了 —— 报 CHANGED / GONE，回落 NOT_ASSESSED。
  4. 截图是空白（纯色）说明这一跑其实没渲染，也必须报出来，不能当成「页面很干净」。
  5. **控制台 error 要真判红**（批 BL′，解 P552）—— 见下。

批 BL′ 之前，第 5 条是假的：本文件 `if console_errors: print(...)` 只打印不返回失败，
而每一次跑都必然有 10 条（`vite preview` 里没有后端，前端那句 `GET /laoyou-api/line`
必然 404）—— 于是「控制台干净」这条验收项其实从来没有被检查过。

现在改成看**来源**：只有真的红（来源不是 `/laoyou-api/`）才让整条门失败，
判定逻辑复用 `probe_console.py` 的 `is_noise`（那份文件是批 BB1′ 为这件事写的，
注释里把三种错写法都记下来了）。用 `--allow-console` 显式给一条白名单，
白名单之外仍然红 —— 白名单必须写在命令行上，不能藏在代码里。

用法（仓库根目录）：
    python tools/gate/eye_gate.py shot --slug dualend-skeleton --build
    python tools/gate/eye_gate.py check game/data/evidence/dualend-skeleton/stamp.txt
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from probe_env import LOOPBACK, port_of, pw_url

# 批 BL′（解 P552）：控制台那条从「只打印」改成「真判红」。来源判定复用 probe_console，
# 它就是为了这件事写的（`is_noise` = 来源是 /laoyou-api/ 的 404 才算噪声）。
sys.path.insert(0, str(Path(__file__).resolve().parent))
try:
    from probe_console import is_noise, texts  # noqa: E402
except ImportError:  # pragma: no cover - 单独拷走本文件时退化成保守判定
    def is_noise(entry) -> bool:  # type: ignore[misc]
        return "/laoyou-api/" in str(entry.get("url", "") if isinstance(entry, dict) else entry)

    def texts(entries) -> list:  # type: ignore[misc]
        return [e.get("text", "") if isinstance(e, dict) else str(e) for e in entries]

ROOT = Path(__file__).resolve().parents[2]
GAME = ROOT / "game"
EVIDENCE = ROOT / "game" / "data" / "evidence"
SHOT_SUBDIR = "eye_gate"  # 批 BT′ / P588：截图落 EVIDENCE/<slug>/eye_gate/，stamp 仍在 slug 根
# 批 BT′ / P520：地址统一走 `probe_env.pw_url()`（原来写死 4173）；`PW_PORT` 只在
# 「想临时换一个端口」时用，`PW_URL` 仍然优先。
URL = pw_url(int(os.environ["PW_PORT"]) if os.environ.get("PW_PORT") else None)

# 四档视口对应 hud.responsive.css 的断点：手机小/手机标准/平板竖/桌面
VIEWPORTS = [
    ("375x667", 375, 667, True),
    ("667x375", 667, 375, True),  # 手机横屏：真正的主用形态
    ("390x844", 390, 844, True),
    ("768x1024", 768, 1024, True),
    ("1440x900", 1440, 900, False),
]

SOURCE_SUFFIXES = {".ts", ".css", ".html"}


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    h.update(path.read_bytes())
    return h.hexdigest()


def git(*args: str) -> str:
    return subprocess.run(
        ["git", *args], cwd=ROOT, capture_output=True, text=True, check=False
    ).stdout.strip()


def app_files() -> list[Path]:
    """眼睛绿要盖戳的文件集＝「会改变玩家所见」的全部源文件。

    为什么不用「当前 git 改动」：提交之后工作区就干净了，改动集变成空集，
    stamp 写成 0 条 —— 于是 check 永远报 RECEIPT: NONE，门看着在用，其实什么都没护
    （本文件第一次提交后立刻踩到：`stamp 0 条 / RECEIPT: NONE`）。
    改为全量源文件清单：任何一个被改，旧截图就作废，这才是想要的行为。
    """
    files: list[Path] = []
    skip_dirs = {"node_modules", "dist", ".vite", "evidence"}
    for p in (ROOT / "game").rglob("*"):
        if not p.is_file() or p.suffix not in SOURCE_SUFFIXES:
            continue
        if skip_dirs & set(p.parts) or p.name.endswith(".test.ts"):
            continue
        files.append(p)
    return sorted(files)


def wait_port(deadline: float = 40.0) -> bool:
    end = time.time() + deadline
    while time.time() < end:
        try:
            with urllib.request.urlopen(URL, timeout=2) as r:
                if r.status < 500:
                    return True
        except (urllib.error.URLError, ConnectionError, TimeoutError):
            time.sleep(0.4)
    return False


def is_blank(png: Path) -> tuple[bool, str]:
    """纯色截图＝这一跑没渲染，必须报出来（否则「零缺陷」是假的）。"""
    try:
        from PIL import Image
    except ImportError:
        return False, "PIL 缺失，未检测空白（本条未执行）"
    with Image.open(png) as im:
        colors = im.convert("RGB").getcolors(maxcolors=1 << 20)
    if colors is None:
        return False, "颜色过多，未判定"
    if len(colors) <= 2:
        return True, f"仅 {len(colors)} 色，疑未渲染"
    return False, f"{len(colors)} 色"


def launch_browser(pw):
    """优先用 Playwright 自带 Chromium；没下好就退回本机 Edge/Chrome。

    退回逻辑是必须的：装 Chromium 要 130MB 下载，而这台机器自带 Edge，
    门不该因为下载失败就变成「跳过」——跳过的门等于没有门。
    """
    errors = []
    for kwargs in (
        {"args": ["--force-device-scale-factor=1"]},
        {"channel": "msedge", "args": ["--force-device-scale-factor=1"]},
        {"channel": "chrome", "args": ["--force-device-scale-factor=1"]},
    ):
        try:
            return pw.chromium.launch(**kwargs), kwargs.get("channel", "bundled-chromium")
        except Exception as e:  # noqa: BLE001 - 逐个候选试，失败原因要留证
            errors.append(f"{kwargs.get('channel', 'bundled')}: {type(e).__name__}")
    raise RuntimeError("无可用浏览器：" + "; ".join(errors))


def prune_pngs(out_dir: Path) -> tuple[int, list[str]]:
    """递归清掉某一批证据目录下的所有 png；返回（删了几张，还剩哪些）。

    批 BT′（P588）：抽成函数是为了让 `bt_probe.py` 能**真的跑一次**验证「递归」这件事
    （造一个子目录、塞一张图、看它被清掉），而不是只 grep 源码里有没有 `rglob`。
    """
    removed = 0
    for old in out_dir.rglob("*.png"):
        old.unlink()
        removed += 1
    left = sorted(p.relative_to(out_dir).as_posix() for p in out_dir.rglob("*.png"))
    return removed, left


def cmd_shot(args: argparse.Namespace) -> int:
    slug = args.slug
    out_dir = EVIDENCE / slug
    out_dir.mkdir(parents=True, exist_ok=True)
    # 截图的落点（批 BT′ / P588）：探针改成 `EVIDENCE/<slug>/<探针名>/` 之后，四张视口图
    # 也搬进自己的子目录，别和别的窗抢 `01-`/`02-` 这两个前缀。
    shot_dir = out_dir / SHOT_SUBDIR
    shot_dir.mkdir(parents=True, exist_ok=True)
    # 先清旧图：视口增删后残留的 NN-*.png 会变成「看着有证据、其实不是这次拍的」。
    # 清理是**递归**的 —— 只清顶层的话，子目录里的旧图会一直留着冒充本批证据。
    # 清完必须把「还剩哪些 png」打出来，否则松绑之后没人知道哪张是上一批的。
    removed, left = prune_pngs(out_dir)
    print(
        f"[eye] 清完 {slug}/ 下的旧图（递归，删了 {removed} 张）；还剩 {len(left)} 张 png"
        + (f"：{left[:6]}" if left else "")
    )

    if args.build:
        print("[eye] vite build …")
        r = subprocess.run(["npx", "vite", "build"], cwd=GAME, capture_output=True, text=True)
        print(r.stdout.strip().splitlines()[-1] if r.stdout else "", r.stderr.strip()[:300])
        if r.returncode != 0:
            print("[eye] build 失败，门不执行 → NOT_ASSESSED")
            return 2

    server = None
    if args.url:
        url = args.url
    else:
        npx = "npx.cmd" if sys.platform == "win32" else "npx"
        log = out_dir / "preview.log"
        fh = open(log, "w", encoding="utf-8")
        server = subprocess.Popen(
            # 批 BT′ 把写死的 `PORT = 4173` 换成了上面的 `URL = pw_url(...)`（P520），
            # 这处 `str(PORT)` 当时漏改 ⇒ 不带 `--url` 时 `NameError: name 'PORT' is not defined`
            # （三份文档写的正是 `eye_gate shot --slug X` 这种跑法）。
            # 批 GC′ 合并后复现了一次：BL′ 改本文件（P552 控制台真判红）时基于旧版，
            # 把这一行又冲回去了。口径钉住：端口一律从 URL 反推，别再引入 PORT 常量。
            [npx, "vite", "preview", "--port", str(port_of(URL)), "--strictPort", "--host", LOOPBACK],
            cwd=GAME,
            stdout=fh,
            stderr=subprocess.STDOUT,
        )
        if not wait_port(60.0):
            tail = log.read_text(encoding="utf-8", errors="replace")[-400:] if log.exists() else ""
            print(f"[eye] preview 起不来 → 门未执行\n{tail}")
            if server:
                server.terminate()
            fh.close()
            return 2
        url = URL

    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("[eye] 缺 playwright：python -m pip install playwright && python -m playwright install chromium")
        if server:
            server.terminate()
        return 2

    results = []
    # 每条形如 {"text": ..., "url": ..., "kind": "console|pageerror|http"}
    # —— 带 url 是批 BL′ 的关键：`probe_console.is_noise` 只认来源，不认文字。
    console_errors: list[dict] = []
    browser_name = "?"
    try:
        with sync_playwright() as pw:
            browser, browser_name = launch_browser(pw)
            print(f"[eye] browser: {browser_name}")
            for i, (name, w, h, touch) in enumerate(VIEWPORTS, 1):
                ctx = browser.new_context(
                    viewport={"width": w, "height": h},
                    device_scale_factor=1,
                    is_mobile=touch,
                    has_touch=touch,
                )
                page = ctx.new_page()

                def on_console(m, _name=name):  # noqa: ANN001 - playwright 的 ConsoleMessage
                    if m.type != "error":
                        return
                    loc = getattr(m, "location", None) or {}
                    url = loc.get("url", "") if isinstance(loc, dict) else ""
                    console_errors.append({"kind": "console", "text": m.text, "url": url, "viewport": _name})

                def on_pageerror(e, _name=name):  # noqa: ANN001
                    console_errors.append({"kind": "pageerror", "text": str(e), "url": "", "viewport": _name})

                def on_response(r, _name=name):  # noqa: ANN001
                    if r.status >= 400:
                        console_errors.append(
                            {"kind": "http", "text": f"http {r.status}", "url": r.url, "viewport": _name}
                        )

                page.on("console", on_console)
                page.on("pageerror", on_pageerror)
                # 只记「哪条资源 404」：控制台只说 status 404，不说 URL，等于没报
                page.on("response", on_response)
                page.goto(url, wait_until="load", timeout=30000)
                # 批 MB50′ 起：新档首屏要等玩家第一次点按才拉 Phaser（canvas 随之出现）；这里模拟这次交互信号。
                page.evaluate("window.dispatchEvent(new PointerEvent('pointerdown', { bubbles: true }))")
                page.wait_for_selector("#game canvas", timeout=15000)
                page.wait_for_timeout(1200)  # 等首帧与 HUD 首渲染
                png = shot_dir / f"{i:02d}-{name}.png"
                page.screenshot(path=str(png))
                blank, note = is_blank(png)
                results.append({"viewport": name, "png": png.name, "blank": blank, "note": note})
                print(f"[eye] {name:<10} {'空白!' if blank else 'ok':<6} {note}")
                ctx.close()
            browser.close()
    finally:
        if server:
            server.terminate()
            try:
                server.wait(timeout=5)
            except subprocess.TimeoutExpired:
                server.kill()

    files = [ROOT / f for f in args.files.split(",") if f.strip()] if args.files else app_files()
    stamp = out_dir / "stamp.txt"
    lines = [f"{sha256(f)}  {f.relative_to(ROOT).as_posix()}" for f in files if f.is_file()]
    head = git("rev-parse", "HEAD")
    stamp.write_text("\n".join(lines + [f"# HEAD {head}", f"# slug {slug}"]) + "\n", encoding="utf-8")

    noisy = [e for e in console_errors if not is_noise(e)]
    allowed: list[dict] = []
    if args.allow_console:
        keep: list[dict] = []
        for e in noisy:
            if any(a in e["text"] or a in e["url"] for a in args.allow_console):
                allowed.append(e)
            else:
                keep.append(e)
        noisy = keep

    (out_dir / "run.json").write_text(
        json.dumps(
            {
                "slug": slug,
                "url": url,
                "browser": browser_name,
                "head": head,
                "stamped": [f.relative_to(ROOT).as_posix() for f in files if f.is_file()],
                "shots": results,
                # 三条分开记：噪声（/laoyou-api/ 的 404）、命令行白名单放过的、真红
                "console_noise": [f"{e['kind']}: {e['text']} ({e['url']})" for e in console_errors if is_noise(e)],
                "console_allowed": [f"{e['kind']}: {e['text']} ({e['url']})" for e in allowed],
                "console_errors": [f"{e['kind']}: {e['text']} ({e['url']})" for e in noisy],
                "blank_shots": [r["viewport"] for r in results if r["blank"]],
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )

    bad = [r["viewport"] for r in results if r["blank"]]
    noise_n = sum(1 for e in console_errors if is_noise(e))
    print(f"[eye] 证据 {len(results)} 张 → {shot_dir}")
    print(f"[eye] stamp {len(lines)} 条 → {stamp.name}")
    print(f"[eye] 控制台：噪声 {noise_n} 条（/laoyou-api/ 的 404，preview 没后端）· 白名单 {len(allowed)} · 真红 {len(noisy)}")
    if noisy:
        print("[eye] 真红那几条（来源不是 /laoyou-api/）：")
        for e in noisy[:8]:
            print(f"       [{e['viewport']}] {e['kind']}: {e['text']}  ← {e['url'] or '(无来源)'}")
    if bad:
        print(f"[eye] 空白视口 {bad} → 整格 NOT_ASSESSED")
        return 3
    if noisy:
        print(f"[eye] 控制台真红 {len(noisy)} 条 → 门不过（要么修，要么 --allow-console 写进命令行，见文件头第 5 条）")
        return 4
    return 0


def cmd_check(args: argparse.Namespace) -> int:
    stamp = Path(args.stamp)
    if not stamp.is_file():
        print("RECEIPT: NONE")
        return 2
    lines = [l for l in stamp.read_text(encoding="utf-8").splitlines() if l and not l.startswith("#")]
    changed, gone = [], []
    for line in lines:
        try:
            digest, rel = line.split("  ", 1)
        except ValueError:
            continue
        fp = ROOT / rel
        if not fp.is_file():
            gone.append(rel)
        elif sha256(fp) != digest:
            changed.append(rel)
    for rel in changed:
        print(f"CHANGED: {rel}")
    for rel in gone:
        print(f"GONE: {rel}")
    if not lines:
        print("RECEIPT: NONE")
        return 2
    if not changed and not gone:
        print(f"OK: {len(lines)} 个文件与截图一致")
        return 0
    print(f"STALE: {len(changed) + len(gone)}/{len(lines)} 个文件已和截图不一致 → NOT_ASSESSED")
    return 2


def main() -> int:
    ap = argparse.ArgumentParser(description="眼睛绿：截图 + 哈希戳 + 过期检测")
    sub = ap.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("shot", help="启动、四视口截图、生成 stamp")
    s.add_argument("--slug", required=True)
    s.add_argument("--url", default="", help="已有服务则直接给 URL，否则自己起 vite preview")
    s.add_argument("--build", action="store_true", help="先跑 vite build（对 dist 预览）")
    s.add_argument("--files", default="", help="逗号分隔的要盖戳文件；默认取 git 改动的前端源文件")
    s.add_argument(
        "--allow-console",
        action="append",
        default=[],
        help="控制台真红的白名单（子串匹配 text 或 url），可重复。必须写在命令行上，不许藏进代码",
    )
    s.set_defaults(fn=cmd_shot)

    c = sub.add_parser("check", help="检查 stamp 是否过期")
    c.add_argument("stamp")
    c.set_defaults(fn=cmd_check)

    args = ap.parse_args()
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())
