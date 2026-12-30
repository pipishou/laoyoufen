#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""MB104 / P1437 · 素材清单校验门（asset manifest gate）

校验 game/public/assets.manifest.json：
  1. 每条必备字段齐全：id/kind/path/format/logicalSize/scales/palette/alpha/
     anchor/atlas/source/license/review/sha256/usage/status
  2. 路径存在、格式与后缀/魔数一致、声明尺寸与实际文件一致且为整数倍
  3. sha256 与文件实际哈希一致
  4. source / license 完整；第三方素材没有已知许可 + license.file 直接报红；
     status=approved 必须 source 已知、license.spdx 已知、commercial=true、
     license.file 存在、review 已签（by/date/noThirdPartyMarks）
  5. 禁止 REA/逆向、开罗原作（TheRamenSensei）路径进入 manifest
  6. 禁止 commercial=false 的 approved 项
  7. 扫描 game/public 与 game/src/ui/fonts 下的图片/字体，未登记的文件报红
  8. PNG/WebP 等位图：色板必须覆盖实际颜色、alpha 声明必须与实际透明像素一致
  9. kind=code 的源码条目：同样校验路径存在、后缀、sha256 与 scales；
     不做位图解码/色板逐像素核对（MB107′ 补三条 code 条目坏样本自测）

用法：
  python -X utf8 tools/gate/asset_manifest.py
  python -X utf8 tools/gate/asset_manifest.py --self-test   # 注入坏样本，必须全部报红
退出码：0 全部通过；1 有违规/自测失败。
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import re
import struct
import sys
from pathlib import Path

REQUIRED_FIELDS = [
    "id", "kind", "path", "format", "logicalSize", "scales", "palette", "alpha",
    "anchor", "atlas", "source", "license", "review", "sha256", "usage", "status",
]
KINDS = {"tile", "icon", "sign", "sprite", "card-art", "backdrop", "font", "code", "texture"}
FORMATS = {"png", "webp", "avif", "svg", "gif", "jpg", "jpeg", "ttf", "otf", "woff", "woff2", "ts", "js", "json"}
IMAGE_KINDS = {"tile", "icon", "sign", "sprite", "card-art", "backdrop", "texture"}
RASTER = {"png", "webp", "avif", "gif", "jpg", "jpeg"}
FONT_FORMATS = {"ttf", "otf", "woff", "woff2"}
SOURCE_TYPES = {"code", "original", "commission", "ai", "third-party", "unknown"}
STATUSES = {"approved", "draft", "rejected"}
UNKNOWN_LICENSES = {"", "unknown", "noassertion", "none"}

ID_RE = re.compile(r"^[a-z0-9][a-z0-9._-]*$")
SHA_RE = re.compile(r"^[0-9a-f]{64}$")
HEX_RE = re.compile(r"^#[0-9a-fA-F]{6}([0-9a-fA-F]{2})?$")
# 禁止进入产物的路径：REA 逆向素材、开罗原作
FORBIDDEN_PATH_RE = re.compile(r"(REA[/\\]逆向|逆向[/\\]_逆向上游|_逆向上游|TheRamenSensei)", re.I)

SCAN_DIRS = ("game/public", "game/src/ui/fonts")
SCAN_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".avif", ".gif", ".svg", ".ttf", ".otf", ".woff", ".woff2"}


def _is_int(v):
    return isinstance(v, int) and not isinstance(v, bool)


def _nonempty_str(v):
    return isinstance(v, str) and bool(v.strip())


def _norm_fmt(f):
    return "jpeg" if f in ("jpg", "jpeg") else f


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def magic_format(data: bytes):
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return "png"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "webp"
    if data[:6] in (b"GIF87a", b"GIF89a"):
        return "gif"
    if data[:2] == b"\xff\xd8":
        return "jpeg"
    if data[:4] == b"wOF2":
        return "woff2"
    if data[:4] == b"wOFF":
        return "woff"
    if data[:4] == b"OTTO":
        return "otf"
    if data[:4] in (b"\x00\x01\x00\x00", b"true"):
        return "ttf"
    if data[4:8] == b"ftyp" and b"avif" in data[8:20]:
        return "avif"
    head = data[:512].lstrip()
    if head.startswith(b"<svg") or (head.startswith(b"<?xml") and b"<svg" in head):
        return "svg"
    return None


def inspect_file(path: Path) -> dict:
    """返回实际文件信息：size/sha256/format/w/h/colors/has_alpha（PIL 缺失时后四项为 None）。"""
    info = {"size": path.stat().st_size, "sha256": sha256_file(path), "format": None,
            "w": None, "h": None, "colors": None, "has_alpha": None}
    data = path.read_bytes()
    info["format"] = magic_format(data)
    if data[:8] == b"\x89PNG\r\n\x1a\n" and len(data) >= 24:
        info["w"], info["h"] = struct.unpack(">II", data[16:24])
    # 只有位图才交给 PIL 解码；代码/字体/文本不按图片读
    if info["format"] not in RASTER:
        return info
    try:
        from PIL import Image  # type: ignore
    except Exception:
        return info
    try:
        with Image.open(path) as im:
            im.load()
            info["w"], info["h"] = im.size
            has_alpha = im.mode in ("RGBA", "LA", "PA") or ("transparency" in im.info)
            if has_alpha:
                rgba = im.convert("RGBA")
                cols = rgba.getcolors(maxcolors=rgba.size[0] * rgba.size[1] + 1) or []
                colors = set()
                semi = False
                for _n, (r, g, b, a) in cols:
                    if a == 0:
                        semi = True
                        continue
                    if a < 255:
                        semi = True
                        colors.add("#%02x%02x%02x%02x" % (r, g, b, a))
                    else:
                        colors.add("#%02x%02x%02x" % (r, g, b))
                info["has_alpha"] = semi
                info["colors"] = colors
            else:
                rgb = im.convert("RGB")
                cols = rgb.getcolors(maxcolors=rgb.size[0] * rgb.size[1] + 1) or []
                info["colors"] = {"#%02x%02x%02x" % (r, g, b) for _n, (r, g, b) in cols}
                info["has_alpha"] = False
    except Exception as exc:  # 损坏的图片也要能报出来
        info["pil_error"] = repr(exc)
    return info


def _check_path_syntax(path_str: str):
    """返回 (ok, reason)。"""
    if not isinstance(path_str, str) or not path_str.strip():
        return False, "path is empty"
    if "\\" in path_str:
        return False, "path must use forward slashes (repo-relative)"
    if path_str.startswith("/") or re.match(r"^[A-Za-z]:", path_str):
        return False, "path must be repo-relative, not absolute"
    if ".." in path_str.split("/"):
        return False, "path must not contain '..'"
    return True, ""


def _resolve_under(root: Path, rel: str):
    """解析仓库内相对路径；逃出仓库返回 None。"""
    try:
        target = (root / rel).resolve()
        target.relative_to(root.resolve())
        return target
    except Exception:
        return None


def check_manifest(data, root: Path):
    """返回 (errors, gaps, rows)。errors 非空即失败。"""
    errors, gaps, rows = [], [], []
    if not isinstance(data, dict):
        return ["manifest root must be a JSON object"], [], []
    if data.get("schemaVersion") != 1:
        errors.append("schemaVersion must be 1")
    assets = data.get("assets")
    if not isinstance(assets, list) or not assets:
        errors.append("assets must be a non-empty list")
        return errors, gaps, rows

    seen_ids = {}
    seen_paths = {}
    for idx, a in enumerate(assets):
        aid = str(a.get("id")) if isinstance(a, dict) and a.get("id") else f"assets[{idx}]"
        if not isinstance(a, dict):
            errors.append(f"{aid}: entry must be an object")
            continue

        missing = [f for f in REQUIRED_FIELDS if f not in a]
        if missing:
            errors.append(f"{aid}: missing required field(s): {', '.join(missing)}")
            continue

        # id
        if not isinstance(a["id"], str) or not ID_RE.match(a["id"]):
            errors.append(f"{aid}: id must match ^[a-z0-9][a-z0-9._-]*$")
        if a["id"] in seen_ids:
            errors.append(f"{aid}: duplicate id (also at assets[{seen_ids[a['id']]}])")
        seen_ids[a["id"]] = idx

        # kind / format / status
        kind, fmt, status = a["kind"], a["format"], a["status"]
        if kind not in KINDS:
            errors.append(f"{aid}: unknown kind '{kind}' (allowed: {sorted(KINDS)})")
        if fmt not in FORMATS:
            errors.append(f"{aid}: unknown format '{fmt}' (allowed: {sorted(FORMATS)})")
        if status not in STATUSES:
            errors.append(f"{aid}: status must be one of {sorted(STATUSES)}")

        # path
        path_str = a["path"]
        is_forbidden = isinstance(path_str, str) and bool(FORBIDDEN_PATH_RE.search(path_str))
        if is_forbidden:
            errors.append(f"{aid}: forbidden path (REA/逆向/TheRamenSensei 不得进产物): {path_str}")
        ok, reason = _check_path_syntax(path_str)
        if not ok:
            errors.append(f"{aid}: bad path ({reason}): {path_str!r}")
            target = None
        else:
            target = _resolve_under(root, path_str)
            if target is None:
                errors.append(f"{aid}: path escapes repository root: {path_str}")
            elif not target.is_file():
                errors.append(f"{aid}: file not found: {path_str}")
                target = None
        if isinstance(path_str, str):
            if path_str in seen_paths:
                errors.append(f"{aid}: duplicate path (also at assets[{seen_paths[path_str]}])")
            seen_paths[path_str] = idx

        # 文件实际信息
        actual = None
        if target is not None:
            suffix = _norm_fmt(target.suffix.lower().lstrip("."))
            if fmt in FORMATS and suffix != _norm_fmt(fmt):
                errors.append(f"{aid}: format '{fmt}' does not match file suffix '.{target.suffix.lstrip('.')}'")
            actual = inspect_file(target)
            if actual.get("format") and _norm_fmt(actual["format"]) != _norm_fmt(fmt):
                errors.append(f"{aid}: format '{fmt}' does not match file content '{actual['format']}'")
            if "pil_error" in actual:
                errors.append(f"{aid}: image cannot be decoded: {actual['pil_error']}")
            # sha256
            if not isinstance(a["sha256"], str) or not SHA_RE.match(a["sha256"]):
                errors.append(f"{aid}: sha256 must be 64 lowercase hex chars")
            elif a["sha256"] != actual["sha256"]:
                errors.append(f"{aid}: sha256 mismatch (declared {a['sha256'][:12]}…, actual {actual['sha256'][:12]}…)")

        # logicalSize / scales
        is_font = kind == "font" or fmt in FONT_FORMATS
        ls, scales = a["logicalSize"], a["scales"]
        if is_font:
            if ls is not None and not (isinstance(ls, dict) and _is_int(ls.get("w")) and _is_int(ls.get("h"))
                                       and ls["w"] > 0 and ls["h"] > 0):
                errors.append(f"{aid}: logicalSize must be null or {w,h} for font")
            if not isinstance(scales, list):
                errors.append(f"{aid}: scales must be a list")
        else:
            if not (isinstance(ls, dict) and _is_int(ls.get("w")) and _is_int(ls.get("h"))
                    and ls["w"] > 0 and ls["h"] > 0):
                errors.append(f"{aid}: logicalSize must be {{w,h}} positive ints")
                ls = None
            if not isinstance(scales, list) or not scales:
                errors.append(f"{aid}: scales must be a non-empty list")
                scales = []
            declared_sizes = set()
            for si, s in enumerate(scales):
                if not isinstance(s, dict) or not _is_int(s.get("factor")) or not _is_int(s.get("w")) \
                        or not _is_int(s.get("h")) or s["factor"] < 1 or s["w"] < 1 or s["h"] < 1:
                    errors.append(f"{aid}: scales[{si}] must be {{factor>=1, w, h}} positive ints")
                    continue
                declared_sizes.add((s["w"], s["h"]))
                if ls is not None and (s["w"] != ls["w"] * s["factor"] or s["h"] != ls["h"] * s["factor"]):
                    errors.append(f"{aid}: scales[{si}] {s['w']}x{s['h']} is not an integer multiple "
                                  f"of logicalSize {ls['w']}x{ls['h']} (factor {s['factor']})")
            if actual and actual.get("w") and declared_sizes and (actual["w"], actual["h"]) not in declared_sizes:
                errors.append(f"{aid}: actual file size {actual['w']}x{actual['h']} does not match "
                              f"any declared scale {sorted(declared_sizes)}")

        # palette / alpha（位图逐像素核对）
        if kind in IMAGE_KINDS and fmt in RASTER:
            pal = a["palette"]
            if not isinstance(pal, list) or not pal:
                errors.append(f"{aid}: palette must be a non-empty list for raster images")
            else:
                norm_pal = set()
                for c in pal:
                    if not isinstance(c, str) or not HEX_RE.match(c):
                        errors.append(f"{aid}: palette color {c!r} must be #rrggbb or #rrggbbaa")
                    else:
                        norm_pal.add(c.lower())
                if len(pal) > 64:
                    errors.append(f"{aid}: palette has {len(pal)} colors (max 64)")
                if actual and actual.get("colors") is not None:
                    missing_colors = sorted(actual["colors"] - norm_pal)
                    if missing_colors:
                        errors.append(f"{aid}: palette missing actual colors: {missing_colors}")
            if not isinstance(a["alpha"], bool):
                errors.append(f"{aid}: alpha must be boolean for raster images")
            elif actual and actual.get("has_alpha") is not None and a["alpha"] != actual["has_alpha"]:
                errors.append(f"{aid}: alpha declared {a['alpha']} but file has_alpha={actual['has_alpha']}")
        else:
            if a["alpha"] not in (None, True, False):
                errors.append(f"{aid}: alpha must be bool or null")
            if a["palette"] is not None and not isinstance(a["palette"], list):
                errors.append(f"{aid}: palette must be a list or null")

        # anchor / atlas
        anchor = a["anchor"]
        if anchor is not None:
            if not (isinstance(anchor, dict) and all(isinstance(anchor.get(k), (int, float)) and not isinstance(anchor.get(k), bool)
                                                     for k in ("x", "y", "ox", "oy"))):
                errors.append(f"{aid}: anchor must be null or {{x,y,ox,oy}} numbers")
        atlas = a["atlas"]
        if atlas is not None:
            if not (isinstance(atlas, dict) and _nonempty_str(atlas.get("file")) and atlas.get("frame") is not None):
                errors.append(f"{aid}: atlas must be null or {{file, frame}}")
            else:
                if FORBIDDEN_PATH_RE.search(str(atlas["file"])):
                    errors.append(f"{aid}: forbidden atlas path: {atlas['file']}")
                at = _resolve_under(root, atlas["file"])
                if at is None or not at.is_file():
                    errors.append(f"{aid}: atlas file not found: {atlas['file']}")

        # source
        src = a["source"]
        stype = None
        if not isinstance(src, dict):
            errors.append(f"{aid}: source must be an object")
        else:
            for k in ("type", "author", "model", "date"):
                if k not in src:
                    errors.append(f"{aid}: source missing key '{k}'")
            stype = src.get("type")
            if stype not in SOURCE_TYPES:
                errors.append(f"{aid}: source.type '{stype}' must be one of {sorted(SOURCE_TYPES)}")
            elif stype in ("code", "original", "commission", "third-party") and not _nonempty_str(src.get("author")):
                errors.append(f"{aid}: source.type={stype} requires source.author")
            if stype == "unknown" and status == "approved":
                errors.append(f"{aid}: source.type=unknown cannot be approved")

        # license
        lic = a["license"]
        spdx, lfile, commercial = None, None, None
        if not isinstance(lic, dict):
            errors.append(f"{aid}: license must be an object")
        else:
            for k in ("spdx", "file", "commercial", "territory"):
                if k not in lic:
                    errors.append(f"{aid}: license missing key '{k}'")
            spdx = lic.get("spdx")
            if not isinstance(spdx, str) or not spdx.strip():
                errors.append(f"{aid}: license.spdx must be a non-empty string (use 'unknown' if unknown)")
            lfile = lic.get("file")
            commercial = lic.get("commercial")
            if commercial not in (True, False, None):
                errors.append(f"{aid}: license.commercial must be true|false|null")
            if lfile is not None:
                if not _nonempty_str(lfile):
                    errors.append(f"{aid}: license.file must be null or a repo-relative path")
                elif FORBIDDEN_PATH_RE.search(lfile):
                    errors.append(f"{aid}: forbidden license.file path: {lfile}")
                else:
                    lt = _resolve_under(root, lfile)
                    if lt is None or not lt.is_file():
                        errors.append(f"{aid}: license.file not found: {lfile}")
            if status == "approved":
                if isinstance(spdx, str) and spdx.strip().lower() in UNKNOWN_LICENSES:
                    errors.append(f"{aid}: approved requires a known license.spdx (got '{spdx}')")
                if commercial is not True:
                    errors.append(f"{aid}: approved requires license.commercial=true (got {commercial!r})")
                if not _nonempty_str(lfile):
                    errors.append(f"{aid}: approved requires license.file")
                if commercial is False:
                    errors.append(f"{aid}: approved item with license.commercial=false is forbidden")

        # third-party / ai 红线
        if stype == "third-party":
            if not isinstance(spdx, str) or spdx.strip().lower() in UNKNOWN_LICENSES:
                errors.append(f"{aid}: third-party with unknown license is forbidden (license.spdx={spdx!r})")
            if commercial is not True:
                errors.append(f"{aid}: third-party requires license.commercial=true (got {commercial!r})")
            if not _nonempty_str(lfile):
                errors.append(f"{aid}: third-party requires license.file (许可文本/采购凭证)")
        if stype == "ai":
            rev0 = a["review"]
            if not isinstance(rev0, dict) or rev0.get("aiHumanChecked") is not True:
                errors.append(f"{aid}: source.type=ai requires review.aiHumanChecked=true")

        # review
        rev = a["review"]
        if not isinstance(rev, dict):
            errors.append(f"{aid}: review must be an object")
        else:
            for k in ("by", "date", "noThirdPartyMarks", "aiHumanChecked"):
                if k not in rev:
                    errors.append(f"{aid}: review missing key '{k}'")
            if status == "approved":
                if not _nonempty_str(rev.get("by")):
                    errors.append(f"{aid}: approved requires review.by")
                if not _nonempty_str(rev.get("date")):
                    errors.append(f"{aid}: approved requires review.date")
                if rev.get("noThirdPartyMarks") is not True:
                    errors.append(f"{aid}: approved requires review.noThirdPartyMarks=true")

        # usage
        usage = a["usage"]
        if not isinstance(usage, list) or not usage or not all(_nonempty_str(u) for u in usage):
            errors.append(f"{aid}: usage must be a non-empty list of strings")

        # 待办 gaps（不判红，只登记）
        if status != "approved":
            gaps.append(f"{aid}: status={status}（source.type={stype}, license.spdx={spdx}, "
                        f"commercial={commercial}, license.file={lfile}）尚未签审")
        if isinstance(spdx, str) and spdx.strip().lower() in UNKNOWN_LICENSES and status != "draft":
            gaps.append(f"{aid}: license 仍为 unknown")
        if is_font and not _nonempty_str(lfile):
            gaps.append(f"{aid}: 字体未随附许可文本（license.file=null）")

        rows.append({
            "id": a["id"], "kind": kind, "path": path_str, "status": status,
            "actual": actual, "declared_sha": a["sha256"],
            "source_type": stype, "spdx": spdx, "commercial": commercial,
        })

    # 覆盖扫描：game/public、game/src/ui/fonts 下所有图片/字体必须登记
    registered = set()
    for a in assets:
        if isinstance(a, dict) and isinstance(a.get("path"), str):
            registered.add(a["path"])
    for rel_dir in SCAN_DIRS:
        d = root / rel_dir
        if not d.is_dir():
            continue
        for p in sorted(d.rglob("*")):
            if not p.is_file():
                continue
            if p.suffix.lower() not in SCAN_EXTS:
                continue
            rel = p.relative_to(root).as_posix()
            if rel not in registered:
                errors.append(f"[coverage] unregistered asset file: {rel}")

    return errors, gaps, rows


def print_report(manifest_path, data, errors, gaps, rows, out=None):
    if out is None:
        out = sys.stdout
    print(f"== MB104/P1437 asset manifest check ==", file=out)
    print(f"manifest: {manifest_path}", file=out)
    n = len(data.get("assets", [])) if isinstance(data, dict) and isinstance(data.get("assets"), list) else 0
    print(f"assets: {n}", file=out)
    for r in rows:
        act = r.get("actual") or {}
        dims = f"{act.get('w')}x{act.get('h')}" if act.get("w") else "-"
        sha_ok = "sha-ok" if act.get("sha256") == r.get("declared_sha") else "sha-BAD"
        print(f"  [OK] {r['id']:<38} kind={r['kind']:<8} {dims:<10} {sha_ok:<6} status={r['status']:<8} "
              f"source={r['source_type']} license={r['spdx']} commercial={r['commercial']}", file=out)
    for g in gaps:
        print(f"  [GAP] {g}", file=out)
    for e in errors:
        print(f"  [FAIL] {e}", file=out)
    verdict = "PASS" if not errors else "FAIL"
    print(f"RESULT: {verdict}  assets={n} errors={len(errors)} gaps={len(gaps)}", file=out)
    return verdict == "PASS"


def run_self_test(data, root, manifest_path):
    """在内存里给正常清单注入坏样本，每一种都必须被 check_manifest 判红。"""
    base_errors, _gaps, _rows = check_manifest(data, root)
    print("== MB104/P1437 asset manifest --self-test ==")
    if base_errors:
        print("RESULT: FAIL  baseline manifest already has errors; fix it first")
        for e in base_errors:
            print(f"  [FAIL] {e}")
        return False

    def find(d, aid):
        for x in d["assets"]:
            if x["id"] == aid:
                return x
        raise KeyError(aid)

    def set_approved(entry):
        entry["status"] = "approved"
        entry["license"]["commercial"] = True
        entry["license"]["spdx"] = "MIT"
        entry["license"]["file"] = "AGENTS.md"  # 存在的仓库文件，仅用于通过 license.file 存在性
        entry["review"] = {"by": "selftest", "date": "2026-12-29",
                           "noThirdPartyMarks": True, "aiHumanChecked": True}

    cases = []

    def case(name, expect):
        def deco(fn):
            cases.append((name, expect, fn))
            return fn
        return deco

    @case("missing-field-license", "missing required field(s): license")
    def _(d):
        del find(d, "pwa-icon-192")["license"]

    @case("bad-sha256", "sha256 mismatch")
    def _(d):
        find(d, "pwa-icon-192")["sha256"] = "0" * 64

    @case("code-entry-bad-sha256", "sha256 mismatch")
    def _(d):
        find(d, "code-pixel-v5-art")["sha256"] = "0" * 64

    @case("code-entry-missing-file", "file not found")
    def _(d):
        find(d, "code-poster-canvas")["path"] = "game/src/render/does-not-exist.ts"

    @case("code-entry-bad-scale", "is not an integer multiple")
    def _(d):
        find(d, "code-livefx-particle")["scales"] = [{"factor": 2, "w": 360, "h": 480}]

    @case("missing-file", "file not found")
    def _(d):
        find(d, "pwa-icon-192")["path"] = "game/public/icons/does-not-exist.png"

    @case("forbidden-path-REA", "forbidden path (REA/逆向")
    def _(d):
        e = find(d, "pwa-icon-192")
        e["path"] = "../REA/逆向/_逆向上游/TheRamenSensei/sample.png"
        e["atlas"] = None

    @case("forbidden-path-cairo", "forbidden path (REA/逆向")
    def _(d):
        find(d, "pwa-icon-192")["path"] = "game/public/icons/TheRamenSensei-copy.png"

    @case("commercial-false-approved", "commercial=false")
    def _(d):
        e = find(d, "pwa-icon-192")
        set_approved(e)
        e["license"]["commercial"] = False

    @case("approved-unknown-license", "approved requires a known license.spdx")
    def _(d):
        e = find(d, "pwa-icon-192")
        set_approved(e)
        e["license"]["spdx"] = "unknown"

    @case("third-party-unknown-license", "third-party with unknown license is forbidden")
    def _(d):
        e = find(d, "pwa-icon-192")
        e["source"]["type"] = "third-party"
        e["license"]["spdx"] = "unknown"
        e["license"]["commercial"] = None

    @case("bad-format", "does not match file suffix")
    def _(d):
        find(d, "pwa-icon-192")["format"] = "webp"

    @case("bad-dimensions", "does not match any declared scale")
    def _(d):
        e = find(d, "pwa-icon-192")
        e["logicalSize"] = {"w": 191, "h": 192}
        e["scales"] = [{"factor": 1, "w": 191, "h": 192}]

    @case("bad-scale-factor", "is not an integer multiple")
    def _(d):
        e = find(d, "pwa-icon-192")
        e["scales"] = [{"factor": 3, "w": 192, "h": 192}]

    @case("unregistered-asset", "unregistered asset file: game/public/icons/favicon-32.png")
    def _(d):
        d["assets"] = [a for a in d["assets"] if a["id"] != "pwa-icon-favicon-32"]

    @case("duplicate-id", "duplicate id")
    def _(d):
        find(d, "pwa-icon-192")["id"] = "pwa-icon-favicon-32"

    @case("bad-palette", "palette missing actual colors")
    def _(d):
        find(d, "pwa-icon-192")["palette"] = ["#2f2118", "#fffdf6"]

    @case("bad-alpha", "alpha declared")
    def _(d):
        find(d, "pwa-icon-192")["alpha"] = True

    @case("ai-without-human-check", "review.aiHumanChecked=true")
    def _(d):
        e = find(d, "pwa-icon-192")
        e["source"]["type"] = "ai"
        e["review"] = {"by": None, "date": None, "noThirdPartyMarks": None, "aiHumanChecked": False}

    @case("approved-without-license-file", "approved requires license.file")
    def _(d):
        e = find(d, "pwa-icon-192")
        set_approved(e)
        e["license"]["file"] = None

    ok_all = True
    for name, expect, fn in cases:
        mutated = copy.deepcopy(data)
        fn(mutated)
        errs, _g, _r = check_manifest(mutated, root)
        hit = [e for e in errs if expect in e]
        if hit:
            print(f"  [SELFTEST PASS] {name}: caught -> {hit[0]}")
        else:
            ok_all = False
            print(f"  [SELFTEST FAIL] {name}: expected error containing {expect!r}, got {errs[:4]}")
    print(f"SELFTEST RESULT: {'PASS' if ok_all else 'FAIL'}  cases={len(cases)} "
          f"caught={len(cases) if ok_all else 'partial'}")
    return ok_all


def main(argv=None):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    ap = argparse.ArgumentParser(description="MB104/P1437 asset manifest gate")
    ap.add_argument("--root", default=None, help="仓库根（默认由脚本位置推断）")
    ap.add_argument("--manifest", default=None, help="清单路径（默认 <root>/game/public/assets.manifest.json）")
    ap.add_argument("--self-test", action="store_true", help="注入坏样本，必须全部判红")
    args = ap.parse_args(argv)

    root = Path(args.root).resolve() if args.root else Path(__file__).resolve().parents[2]
    manifest_path = Path(args.manifest).resolve() if args.manifest else root / "game" / "public" / "assets.manifest.json"

    try:
        data = json.loads(manifest_path.read_text(encoding="utf-8"))
    except Exception as exc:
        print(f"RESULT: FAIL  cannot read manifest {manifest_path}: {exc}")
        return 1

    errors, gaps, rows = check_manifest(data, root)
    passed = print_report(manifest_path, data, errors, gaps, rows)
    if args.self_test:
        st_ok = run_self_test(data, root, manifest_path)
        return 0 if (passed and st_ok) else 1
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
