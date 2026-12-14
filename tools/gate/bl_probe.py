# -*- coding: utf-8 -*-
"""批 BL′ 的探针：证明「三道门」真的会红（P551 / P552 / P558）。
批 BQ′ 追加三组（P562 / P563 / P564）：帧差门的「一屏一份说法」、站级门的资产缓存头、
配方页那两块没人看着的地方。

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
# 批 BQ′ 起单独一个目录：BL′ 那份 `bl-2026-11-29/probe.json` 是上一批的证据，别再覆盖它。
EVIDENCE = ROOT / "game" / "data" / "evidence" / "bq-gate-debt" / "bl_probe"

sys.path.insert(0, str(GATE))

import framediff_probe  # noqa: E402
import probe_console  # noqa: E402
import site_gate  # noqa: E402
from probe_env import LOOPBACK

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
    srv = ThreadingHTTPServer((LOOPBACK, 0), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, f"http://{LOOPBACK}:{srv.server_address[1]}"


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
# 批 MB41′（P1109）：矩阵从 6 格长到 10 格。`closing-retail` 与 closing 族共用 `.daybox` ——
# 它们本来就是同一块地、靠内容区分。原判据写「选择器全表唯一」，本意是
# 「别用同一块地截两次互相掩盖」；口径改成「共用只许发生在下面这一族里」，
# 新状态偷偷复用别人的镜头仍然会红，不必每加一格就回来改这条。
SAME_SELECTOR_FAMILY = {"closing", "closing-wait", "closing-queue", "closing-retail"}


def _share_violations(pairs) -> dict:
    """pairs = [(name, selector)] → 越出共用族的选择器 → 用它的状态名。"""
    share: dict = {}
    for name, sel in pairs:
        share.setdefault(sel, []).append(name)
    return {sel: ns for sel, ns in share.items() if len(ns) > 1 and set(ns) - SAME_SELECTOR_FAMILY}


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
    p551_share = _share_violations(list(zip(names, selectors)))
    ok(
        "p551_selectors_distinct",
        not p551_share,
        f"共用镜头只许在打烊族内（{sorted(SAME_SELECTOR_FAMILY)}）· 违规 {p551_share or '无'} · 共 {len(selectors)} 格",
    )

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


# ------------------------------------------------ P562 声明与真跑的一致性
def probe_framediff_pin() -> None:
    """P562：一屏的段位与现金只能有**一份说法**，而且那份说法要能被逐格核对、偏了要红。

    修之前：`PIN` 里写死 `s.cash = 30000` / `s.gradeLevel = 1`，`recipe` 的到达脚本里又写
    `gradeLevel = 10` / `cash = 200000`；两处都 `refresh()` ⇒ 一屏刷两遍。想知道「这一屏
    到底钉在第几段」得读两段脚本、按执行顺序心算，改了一处忘了另一处**门照样绿**。
    """
    pin = framediff_probe.PIN
    ok("p562_pin_has_no_grade_level", "gradeLevel" not in pin, "PIN 里不写段位（原来写死 1，与 recipe 的 10 是两份说法）")
    ok("p562_pin_has_no_cash", "cash" not in pin, "PIN 里不写现金（原来写死 30000，与 recipe 的 200000 是两份说法）")
    ok("p562_pin_has_no_refresh", "refresh" not in pin, "PIN 里不刷新（原来 PIN 刷一次 + 状态脚本刷一次 = 一屏刷两遍）")

    states = framediff_probe.STATES
    need = {"gradeLevel", "cash"}
    silent = [s.name for s in states if s.name != "setup" and not need.issubset(s.own)]
    ok("p562_every_state_declares_owns", not silent, f"没声明自己段位/现金的状态 = {silent or '（无）'}")

    # 声明必须**写进这一屏自己的到达脚本**（只写在 Python 那侧测不出「脚本与声明写岔」）
    not_in_script = [s.name for s in states if s.name != "setup" and "s.gradeLevel" not in s.script]
    ok("p562_declared_in_arrival_script", not not_in_script, f"脚本里没有 s.gradeLevel 的状态 = {not_in_script or '（无）'}")

    # 纯函数会红：喂一组「段位差一段 + 刷了两遍」
    bad = framediff_probe.pin_mismatches(
        {"gradeLevel": 10, "cash": 200000}, {"gradeLevel": 9, "cash": 200000, "refresh": 2}, 2
    )
    ok(
        "p562_mismatch_names_cell",
        any("gradeLevel" in b and "10" in b and "9" in b for b in bad),
        "差异里点名哪一格、声明几、实际几：" + "；".join(bad),
    )
    ok("p562_mismatch_counts_refresh", any("refresh" in b for b in bad), "刷两遍也会被点名")
    ok(
        "p562_matching_is_quiet",
        framediff_probe.pin_mismatches(
            {"gradeLevel": 10, "cash": 200000}, {"gradeLevel": 10, "cash": 200000, "refresh": 1}, 1
        )
        == [],
        "对上了就一条不报（否则每次都是红的，门就没人看了）",
    )

    # 门真的会用它：capture() 读回、main() 在「存基准」之前判红
    src = (GATE / "framediff_probe.py").read_text(encoding="utf-8")
    ok("p562_capture_reads_back", "READ_PIN" in src and "pin_mismatches(st.own" in src, "capture() 每屏读回实际值并逐格比")
    ok(
        "p562_gate_red_before_baseline",
        "if pin_bad:" in src and src.find("if pin_bad:") < src.find("if args.save_baseline:"),
        "main() 先判 PIN 再存基准 —— 偏了就不存（不让基准照着错的那一屏落盘）",
    )
    ok("p562_pin_report_written", '"pin.json"' in src, "每跑一次都落 pin.json（每屏声明值 / 实际值 / 刷新次数）")


# ------------------------------------------------ P564 配方页三格镜头
def probe_recipe_split() -> None:
    """P564：同一张配方页上，「招牌 / 售价 / 实时评分」三块各有一格镜头。

    修之前只有 `recipe` 一格，镜头只框住 `[data-signature]`；售价滑条就在它下面几像素，
    却完全在画面外 —— 有人把滑条删了、把「每碗」改成别的字，帧差照样 0 px。
    """
    by = {s.name: s for s in framediff_probe.STATES}
    for name in ("recipe", "recipe-price", "recipe-score"):
        ok(f"p564_has_{name.replace('-', '_')}", name in by, f"STATES 里有 {name}")

    old_sel = by["recipe"].selector if "recipe" in by else None
    ok(
        "p564_recipe_still_signature",
        old_sel == "[data-signature]",
        f"老的 recipe 那格镜头一个字没动（老基准仍然有效）：{old_sel!r}",
    )
    price_sel = by["recipe-price"].selector if "recipe-price" in by else ""
    ok(
        "p564_price_selector_has_slider",
        "data-price" in (price_sel or ""),
        f"售价格 = {price_sel!r}（框住「每碗」+ 滑条 + 数字，不是空心的 <input>）",
    )
    score_sel = by["recipe-score"].selector if "recipe-score" in by else ""
    ok("p564_score_selector_is_scorebig", "scorebig" in (score_sel or ""), f"评分格 = {score_sel!r}")
    sels = [s.selector for s in framediff_probe.STATES]
    p564_share = _share_violations([(s.name, s.selector) for s in framediff_probe.STATES])
    ok(
        "p564_selectors_distinct",
        not p564_share,
        f"共用镜头只许在打烊族内（同一块地截两次会互相掩盖）· 违规 {p564_share or '无'} · 共 {len(sels)} 格",
    )
    # 批 MB41′：原判据把张数写死 18（6 状态 × 3 视口），加两条状态后必然过期。
    # 口径改成「矩阵 = 全部状态 × 3 视口，且每个状态每个视口都有基准图」——
    # 以后加状态不用回来改数字，但少存一张基准仍然会红。
    missing = [
        f"{s.name}/{w}x{h}"
        for s in framediff_probe.STATES
        for (w, h) in framediff_probe.VIEWPORTS
        if not (framediff_probe.BASELINE / s.name / f"{w}x{h}.png").exists()
    ]
    shots = len(framediff_probe.STATES) * len(framediff_probe.VIEWPORTS)
    ok(
        "p564_matrix_covers_all_states",
        len(framediff_probe.VIEWPORTS) == 3 and len(framediff_probe.STATES) >= 10 and not missing,
        f"{len(framediff_probe.STATES)} 状态 × {len(framediff_probe.VIEWPORTS)} 视口 = {shots} 张 · 缺基准 {missing or '无'}",
    )
    pane = framediff_probe.PANE_OF
    ok(
        "p564_panel_states_have_pane",
        pane.get("recipe-price") == "recipe" and pane.get("recipe-score") == "recipe" and pane.get("shop") == "shop",
        f"面板里的状态都有页签映射：{pane}（写错会截到一张没画的空面板）",
    )


# ------------------------------------------------ P563 资产长缓存头
def serve_assets(dirpath: Path, cache: str | None) -> tuple[ThreadingHTTPServer, str]:
    """带 `Cache-Control` 的假服务器。

    `serve()`（BL′ 那份）只会发 `Last-Modified`，够不着 `check_assets` 里那句
    `ok = "max-age" in cache` —— 要证明那条断言有判别力，必须能自己发缓存头。
    """

    class Quiet(SimpleHTTPRequestHandler):
        def log_message(self, *a, **k):  # noqa: ANN001, D401
            pass

        def end_headers(self):  # noqa: D102
            if cache and self.path.endswith((".js", ".css")):
                self.send_header("Cache-Control", cache)
            super().end_headers()

    handler = partial(Quiet, directory=str(dirpath))
    srv = ThreadingHTTPServer((LOOPBACK, 0), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, f"http://{LOOPBACK}:{srv.server_address[1]}"


def write_asset_site(root: Path, asset: str, *, html_asset: str | None = None) -> None:
    """摆一个最小的站：`/laoyoufen/index.html` 引用 `./assets/<html_asset>`，文件落 `asset`。"""
    d = root / "laoyoufen"
    (d / "assets").mkdir(parents=True, exist_ok=True)
    ref = html_asset or asset
    (d / "index.html").write_text(
        "<!DOCTYPE html><html lang=\"zh-CN\"><head><meta charset=\"utf-8\">"
        "<title>老友粉店</title>"
        f'<script type="module" src="./assets/{ref}"></script></head>'
        '<body><div id="game"></div></body></html>',
        encoding="utf-8",
    )
    # >1000 B：`check_assets` 的另一条断言是 len(body) > 1000，太短会先被它拦下
    (d / "assets" / asset).write_text("const a = 1;\n" * 200, encoding="utf-8")


def probe_asset_cache() -> None:
    """P563：`check_assets` 的「长缓存头」那条断言从来没人喂过坏输入。

    现状（BL′ 之前）：`bl_probe` 只在四处验 `check_manifest`，**零处** `check_assets`。
    于是把 nginx 的 `expires`/`Cache-Control` 改没了，站点门照样 27/27 —— 而线上表现是
    「每次打开都重新下 1.7 MB 的 js」。
    """

    def rows_for(cache: str | None, asset: str = "index-abc123.js", html_asset: str | None = None) -> dict:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_asset_site(root, asset, html_asset=html_asset)
            srv, base = serve_assets(root, cache)
            try:
                return {n: (o, det) for n, o, det in site_gate.check_assets(base)}
            finally:
                srv.shutdown()

    def first_asset(rows: dict) -> tuple[bool, str]:
        for name, (passed, detail) in rows.items():
            if name.startswith("game_asset "):
                return passed, detail
        return False, "（一条 game_asset 都没产出）"

    bad_ok, bad_detail = first_asset(rows_for("no-store"))
    ok(
        "p563_bad_cache_is_red",
        bad_ok is False and "no-store" in bad_detail,
        f"Cache-Control: no-store ⇒ 必须红，且 detail 看得见是缓存头：{bad_detail[-70:]}",
    )

    good_ok, good_detail = first_asset(rows_for("public, max-age=31536000, immutable"))
    ok("p563_good_cache_is_green", good_ok is True, f"public, max-age=31536000, immutable ⇒ 绿：{good_detail[-70:]}")

    plain_ok, plain_detail = first_asset(rows_for("public, max-age=31536000, immutable", asset="bundle.js"))
    ok(
        "p563_checks_header_not_name",
        plain_ok is True,
        f"没有 hash 的文件名 + 正确缓存头仍是绿（证明它验的是头不是名字）：{plain_detail[-70:]}",
    )

    miss_ok, miss_detail = first_asset(
        rows_for("public, max-age=31536000, immutable", asset="present.js", html_asset="missing.js")
    )
    ok("p563_missing_file_is_red", miss_ok is False and "404" in miss_detail, f"引用一个不存在的资产 ⇒ 红：{miss_detail[-70:]}")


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
    print("[bq] P562 · 一屏一份说法：段位 / 现金 / 刷新次数（纯函数 + 源码层）")
    probe_framediff_pin()
    print("[bq] P564 · 配方页三格镜头（源码层）")
    probe_recipe_split()
    print("[bq] P563 · 资产长缓存头（假服务器层）")
    probe_asset_cache()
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
