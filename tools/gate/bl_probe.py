# -*- coding: utf-8 -*-
"""批 BL′ 的探针：证明「三道门」真的会红（P551 / P552 / P558）。

## 为什么探针要考「门会不会红」，而不是考「游戏对不对」

批 BJ′ 收尾时暴露了一件事：三道门当时都报 ok，但**它们报 ok 的理由不成立**。

- 帧差门 `0 px` —— 它只拍了「店铺页」一个状态，而那一批改的是建店卡与日结单（P551）；
- 眼睛绿里「控制台干净」那一行 —— 它只 `print()` 不返回失败，而每次跑必有 10 条
  `/laoyou-api/` 的 404 噪声（P552）；
- 站级门 15/15 —— 它验的是「文件 200 + content-type」，验不了「Chrome 认为可安装」（P558）。

所以这一批的探针**不测游戏**，只测门：每一条判据都必须是「喂它一个已知的坏输入，
它必须红；喂它好输入，它必须绿」。只会说 true 的门不算门 —— 这句是本仓库从 BF′ 起的老话，
这一批把它变成了可机检的东西。

## 三种「喂坏输入」的手法是

1. **纯函数层**：`probe_console.is_noise` 的三种入口（dict 噪声 / dict 真错 / 老式字符串）。
2. **假服务器层**：起一个本地 `http.server`，在临时目录里摆「声明 192×192 实际 96×96」
   的 manifest，`site_gate.check_manifest` 必须红；换成逐张对得上的，必须绿。
3. **改一像素层**：把基准图复制一份、只戳一个像素，`framediff_probe.diff` 必须报非零。

第 2、3 条都不需要浏览器，跑起来是秒级；只有第 4 条（eye_gate 的真跑）要浏览器。

## 用法

    python -X utf8 tools/gate/bl_probe.py

产物落 `game/data/evidence/bl-2026-11-29/probe.json`，全 true 才算过。
"""

from __future__ import annotations

import json
import shutil
import sys
import tempfile
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
GATE = ROOT / "tools" / "gate"
EVIDENCE = ROOT / "game" / "data" / "evidence" / "bl-2026-11-29"

sys.path.insert(0, str(GATE))

import framediff_probe  # noqa: E402
import probe_console  # noqa: E402
import site_gate  # noqa: E402

checks: list[dict] = []


def ok(name: str, passed: bool, detail: str = "") -> None:
    checks.append({"name": name, "ok": bool(passed), "detail": detail})
    print(f"  {'true ' if passed else 'FALSE'}  {name:<44}  {detail}")


# ---------------------------------------------------------------- P552 纯函数层
def probe_console_noise() -> None:
    """噪声必须只认来源，不认文字（三种错写法都记在 probe_console 的文件头）。"""
    noisy = {"kind": "http", "text": "Failed to load resource: the server responded with a status of 404", "url": "http://localhost:4246/laoyou-api/line"}
    real = {"kind": "http", "text": "http 404", "url": "http://localhost:4246/assets/index-abc.js"}
    page = {"kind": "pageerror", "text": "TypeError: x is not a function", "url": ""}
    legacy = "http 404: http://localhost:4246/laoyou-api/line"  # 老写法（字符串）认不出来源

    ok("p552_noise_api_404_is_noise", probe_console.is_noise(noisy), "来源 /laoyou-api/ 的 404 = 噪声")
    ok("p552_asset_404_is_red", not probe_console.is_noise(real), "来源 assets 的 404 = 真错（第三种错写法会把它吞掉）")
    ok("p552_pageerror_is_red", not probe_console.is_noise(page), "pageerror 无来源 = 真错")
    ok(
        "p552_legacy_string_is_red",
        not probe_console.is_noise(legacy),
        "老式字符串认不出来源 → 保守当真错，不放过",
    )
    # 关键：这段判定真的被 eye_gate 用上了，而不是只活在 probe_console 里
    src = (GATE / "eye_gate.py").read_text(encoding="utf-8")
    ok("p552_eye_gate_imports_it", "from probe_console import" in src and "is_noise" in src, "eye_gate 已 import is_noise")
    ok(
        "p552_eye_gate_returns_4_on_noisy",
        "if noisy:" in src and "return 4" in src,
        "真红时返回 4（不是只 print）",
    )
    ok(
        "p552_noise_still_reported",
        "console_noise" in src and "console_errors" in src,
        "run.json 里噪声与真红分开记，噪声仍可见",
    )


# ---------------------------------------------------------- P558 假服务器层
def make_png(path: Path, w: int, h: int, rgb: tuple[int, int, int] = (47, 33, 24)) -> None:
    from PIL import Image

    Image.new("RGB", (w, h), rgb).save(path)


def serve(dirpath: Path) -> tuple[ThreadingHTTPServer, str]:
    class Quiet(SimpleHTTPRequestHandler):
        def log_message(self, *a, **k):  # noqa: ANN001, D401 - 别把 404 日志混进探针输出
            pass

    handler = partial(Quiet, directory=str(dirpath))
    srv = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, f"http://127.0.0.1:{srv.server_address[1]}"


def write_manifest(root: Path, *, icons: list[dict], display: str = "fullscreen", start_url: str = "./", scope: str = "./") -> None:
    d = root / "laoyoufen"
    (d / "icons").mkdir(parents=True, exist_ok=True)
    (d / "manifest.json").write_text(
        json.dumps(
            {
                "name": "老友粉店",
                "short_name": "老友粉店",
                "id": "/laoyoufen/",
                "start_url": start_url,
                "scope": scope,
                "display": display,
                "icons": icons,
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )


def probe_manifest_pixels() -> None:
    """声明 192 实际 96 —— 浏览器按 sizes 挑图，挑中一张画质不对的就自己撤掉安装入口。"""
    good_icons = [
        {"src": "icons/icon-192.png", "sizes": "192x192", "type": "image/png", "purpose": "any"},
        {"src": "icons/icon-512.png", "sizes": "512x512", "type": "image/png", "purpose": "any"},
        {"src": "icons/icon-512-maskable.png", "sizes": "512x512", "type": "image/png", "purpose": "maskable"},
    ]
    bad_icons = [dict(good_icons[0], sizes="192x192"), *good_icons[1:]]

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        write_manifest(root, icons=bad_icons)
        d = root / "laoyoufen" / "icons"
        make_png(d / "icon-192.png", 96, 96)      # ← 声明 192，实际 96（病灶）
        make_png(d / "icon-512.png", 512, 512)
        make_png(d / "icon-512-maskable.png", 512, 512)
        srv, base = serve(root)
        try:
            rows = {n: (o, det) for n, o, det in site_gate.check_manifest(base)}
        finally:
            srv.shutdown()
        px = rows.get("manifest_icon_pixels", (True, ""))
        ok("p558_wrong_icon_size_is_red", not px[0], px[1][:110])
        ok("p558_manifest_itself_still_green", rows.get("manifest", (False, ""))[0], "字段级那条照旧绿（两层判据不互相顶替）")

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        write_manifest(root, icons=good_icons)
        d = root / "laoyoufen" / "icons"
        make_png(d / "icon-192.png", 192, 192)
        make_png(d / "icon-512.png", 512, 512)
        make_png(d / "icon-512-maskable.png", 512, 512)
        srv, base = serve(root)
        try:
            rows = {n: (o, det) for n, o, det in site_gate.check_manifest(base)}
        finally:
            srv.shutdown()
        ok("p558_right_icon_size_is_green", rows.get("manifest_icon_pixels", (False, ""))[0], rows.get("manifest_icon_pixels", (False, ""))[1][:110])
        ok("p558_scope_green_when_relative", rows.get("manifest_scope", (False, ""))[0], rows.get("manifest_scope", (False, ""))[1])

    # scope 写错：start_url 落到根 —— 会把同机的 x7k2beta 一起圈进来
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        write_manifest(root, icons=good_icons, start_url="/", scope="/")
        d = root / "laoyoufen" / "icons"
        make_png(d / "icon-192.png", 192, 192)
        make_png(d / "icon-512.png", 512, 512)
        make_png(d / "icon-512-maskable.png", 512, 512)
        srv, base = serve(root)
        try:
            rows = {n: (o, det) for n, o, det in site_gate.check_manifest(base)}
        finally:
            srv.shutdown()
        ok("p558_scope_escapes_subpath_is_red", not rows.get("manifest_scope", (True, ""))[0], rows.get("manifest_scope", (True, ""))[1])

    # display 写 Chrome 不认的值
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        write_manifest(root, icons=good_icons, display="browser")
        d = root / "laoyoufen" / "icons"
        make_png(d / "icon-192.png", 192, 192)
        make_png(d / "icon-512.png", 512, 512)
        make_png(d / "icon-512-maskable.png", 512, 512)
        srv, base = serve(root)
        try:
            rows = {n: (o, det) for n, o, det in site_gate.check_manifest(base)}
        finally:
            srv.shutdown()
        ok("p558_bad_display_is_red", not rows.get("manifest_display", (True, ""))[0], rows.get("manifest_display", (True, ""))[1])


# ---------------------------------------------------------- P551 改一像素层
def probe_state_matrix() -> None:
    names = [s[0] for s in framediff_probe.STATES]
    ok("p551_has_three_states", len(names) >= 3, f"状态 = {names}")
    ok("p551_has_setup_state", "setup" in names, "建店卡（批 BH′ 改过的那一屏，AL′ 版没拍）")
    ok("p551_has_closing_state", "closing" in names, "日结单（批 BG′ 改过的那一屏，AL′ 版没拍）")
    ok("p551_has_shop_state", "shop" in names, "AL′ 原来那一个，保留（老基准不用全废）")
    # 批 BI′ 加了「招牌」那一段之后发现的第四个漏洞：状态矩阵里没有配方页，
    # 于是招牌被改坏了也照样 0 px（与 P551 是同一类错，只是发生在下一批）。
    ok("p551_has_recipe_state", "recipe" in names, "配方页（批 BI′ 改过的那一屏，镜头必须对准 [data-signature]）")
    recipe_sel = dict((s[0], s[2]) for s in framediff_probe.STATES).get("recipe")
    ok(
        "p551_recipe_selector_is_signature_block",
        recipe_sel == "[data-signature]",
        f"recipe 选择器 = {recipe_sel!r}；整页 .pane 高 2608px，招牌落在不可见区域，截整屏是一片空白",
    )
    selectors = [s[2] for s in framediff_probe.STATES]
    ok("p551_selectors_distinct", len(set(selectors)) == len(selectors), f"{selectors}")

    # 真判别力：把基准复制一份、只戳一个像素，diff 必须报非零
    with tempfile.TemporaryDirectory() as tmp:
        from PIL import Image

        base = Path(tmp) / "a.png"
        now = Path(tmp) / "b.png"
        Image.new("RGB", (300, 200), (250, 248, 240)).save(base)
        shutil.copyfile(base, now)
        same = framediff_probe.diff(now, base, [])
        ok("p551_identical_is_zero", same["outside"] == 0, f"outside={same['outside']}")

        im = Image.open(now).convert("RGB")
        im.putpixel((150, 100), (0, 0, 0))
        im.save(now)
        one = framediff_probe.diff(now, base, [])
        ok("p551_one_pixel_is_red", one["outside"] == 1, f"outside={one['outside']} bbox={one.get('bbox')}")

        # --allow 圈住那一个点之后必须回到 0（否则「只改一句文案」的批次永远过不了）
        allowed = framediff_probe.diff(now, base, [(140, 90, 30, 30)])
        ok("p551_allow_box_absorbs_it", allowed["outside"] == 0, f"outside={allowed['outside']}")

        # 尺寸变了必须单独报，不能算成「差了几个像素」
        im.crop((0, 0, 300, 199)).save(now)
        sized = framediff_probe.diff(now, base, [])
        ok("p551_size_change_is_loud", sized["size_mismatch"] is True, f"{sized['baseline']} → {sized['now']}")

    # 一个状态红了不能被别的状态的绿盖掉：报告里 failed 按状态名记账
    src = (GATE / "framediff_probe.py").read_text(encoding="utf-8")
    ok("p551_report_names_state", 'name = f"{state}/{w}x{h}.png"' in src, "报告键带状态名，红了知道是哪一屏")
    ok("p551_baseline_per_state", 'BASELINE / state' in src, "基准按状态分目录")


# ------------------------------------------------- P552 真跑层（要浏览器）
def probe_eye_gate_real(port: int) -> None:
    """起一个本地静态页：一个只有噪声（必须绿）、一个带真错（必须红）。"""
    import subprocess

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / "index.html").write_text(
            """<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8"><title>bl</title>
<style>html,body{height:100%;margin:0;background:linear-gradient(135deg,#f4efe3,#c9b28f 40%,#b5493a)}
#game canvas{width:320px;height:240px;display:block}</style></head>
<body><div id="game"><canvas width="320" height="240"></canvas></div><div id="hud"></div>
<script>
if (location.search.indexOf("boom") >= 0) { throw new Error("bl probe: deliberate break"); }
fetch("./laoyou-api/line").catch(() => {});
</script></body></html>""",
            encoding="utf-8",
        )
        srv, base = serve(root)
        try:
            def run_eye(tag: str, url: str) -> int:
                p = subprocess.run(
                    [sys.executable, "-X", "utf8", str(GATE / "eye_gate.py"), "shot", "--slug", f"_bl_{tag}", "--url", url],
                    cwd=ROOT,
                    capture_output=True,
                    text=True,
                )
                tail = [ln for ln in (p.stdout or "").splitlines() if "控制台" in ln or "真红" in ln]
                print(f"       [{tag}] exit={p.returncode} · {' / '.join(tail[-2:])[:150]}")
                return p.returncode

            good = run_eye("noise", base + "/")
            bad = run_eye("boom", base + "/?boom=1")
            ok("p552_eye_gate_green_on_noise_only", good == 0, f"exit={good}（只有 /laoyou-api/ 的 404）")
            ok("p552_eye_gate_red_on_real_error", bad == 4, f"exit={bad}（页内 throw，来源不是 /laoyou-api/）")
        finally:
            srv.shutdown()
            for slug in ("_bl_noise", "_bl_boom"):
                shutil.rmtree(ROOT / "game" / "data" / "evidence" / slug, ignore_errors=True)


def main() -> int:
    EVIDENCE.mkdir(parents=True, exist_ok=True)
    print("[bl] P552 · 控制台噪声判定（纯函数层）")
    probe_console_noise()
    print("[bl] P558 · manifest 可安装前置条件（假服务器层）")
    probe_manifest_pixels()
    print("[bl] P551 · 帧差状态矩阵（改一像素层）")
    probe_state_matrix()
    print("[bl] P552 · 眼睛绿真跑（要浏览器，慢一些）")
    probe_eye_gate_real(0)

    passed = sum(1 for c in checks if c["ok"])
    (EVIDENCE / "probe.json").write_text(
        json.dumps({"checks": checks, "passed": passed, "total": len(checks)}, ensure_ascii=False, indent=1),
        encoding="utf-8",
    )
    print(f"\n[bl] {passed} / {len(checks)} true → {EVIDENCE / 'probe.json'}")
    if passed != len(checks):
        bad = [c["name"] for c in checks if not c["ok"]]
        print(f"[bl] 红了这些：{bad}")
        return 1
    print("[bl] 三道门都证明了自己会红 —— 这一批的判据成立")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
