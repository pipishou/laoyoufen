#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""P1437：验证 make_pwa_icons.py 可重建现有四张 PWA 图标且逐像素一致。

比较口径是 Pillow 解码后的 RGBA 字节（含 alpha），不是文件 SHA-256：
PNG 编码器/元数据可能让文件字节不同，但像素必须完全一致。

运行：
    python -X utf8 tools/gate/test_pwa_icons.py
    或 python -X utf8 -m unittest tools/gate/test_pwa_icons.py -v
"""

from __future__ import annotations

import hashlib
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Dict, List, Tuple

from PIL import Image


HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[1]
SCRIPT = HERE / "make_pwa_icons.py"
ICON_DIR = REPO_ROOT / "game" / "public" / "icons"

EXPECTED_NAMES = (
    "favicon-32.png",
    "icon-192.png",
    "icon-512.png",
    "icon-512-maskable.png",
)


def file_sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def diff_rgba_pixels(original: Path, generated: Path) -> Tuple[int, Tuple[int, int], Tuple[int, int]]:
    """返回 (不一致像素数, 原图尺寸, 生成图尺寸)；alpha 参与比较。"""

    with Image.open(original) as ref_image, Image.open(generated) as got_image:
        ref = ref_image.convert("RGBA")
        got = got_image.convert("RGBA")
        if ref.size != got.size:
            return -1, ref.size, got.size
        ref_raw = ref.tobytes()
        got_raw = got.tobytes()
        if len(ref_raw) != len(got_raw):
            return -1, ref.size, got.size
        mismatch = sum(
            1
            for offset in range(0, len(ref_raw), 4)
            if ref_raw[offset : offset + 4] != got_raw[offset : offset + 4]
        )
        return mismatch, ref.size, got.size


class PwaIconsReproTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls._tmp = tempfile.TemporaryDirectory(prefix="pwa-icons-p1437-")
        cls.out_dir = Path(cls._tmp.name)
        cls.before_hashes: Dict[str, str] = {
            name: file_sha256(ICON_DIR / name) for name in EXPECTED_NAMES
        }
        cls.generate = subprocess.run(
            [sys.executable, "-X", "utf8", str(SCRIPT), "--out", str(cls.out_dir)],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )

    @classmethod
    def tearDownClass(cls) -> None:
        cls._tmp.cleanup()

    def test_generation_succeeds_and_writes_exact_four_files(self) -> None:
        self.assertEqual(
            self.generate.returncode,
            0,
            "generator failed\nstdout:\n%s\nstderr:\n%s"
            % (self.generate.stdout, self.generate.stderr),
        )
        produced = sorted(p.name for p in self.out_dir.iterdir() if p.is_file())
        self.assertEqual(produced, sorted(EXPECTED_NAMES))

    def test_generated_icons_match_reference_pixels(self) -> None:
        failures: List[str] = []
        for name in EXPECTED_NAMES:
            original = ICON_DIR / name
            generated = self.out_dir / name
            self.assertTrue(original.is_file(), "missing reference icon: %s" % original)
            self.assertTrue(generated.is_file(), "missing generated icon: %s" % generated)
            mismatch, ref_size, got_size = diff_rgba_pixels(original, generated)
            if mismatch != 0:
                if mismatch < 0:
                    failures.append(
                        "%s: cannot compare pixel-for-pixel, sizes differ %s vs %s"
                        % (name, ref_size, got_size)
                    )
                else:
                    total = ref_size[0] * ref_size[1]
                    failures.append(
                        "%s: %d / %d RGBA pixels differ (%.6f%%)"
                        % (name, mismatch, total, mismatch * 100.0 / total)
                    )
            else:
                print("PIXEL_MATCH %s %dx%d mismatches=0" % (name, ref_size[0], ref_size[1]))
        self.assertEqual(failures, [], "RGBA pixel mismatches:\n" + "\n".join(failures))

    def test_generated_icons_are_opaque_rgba_pngs(self) -> None:
        expected_sizes = {
            "favicon-32.png": (32, 32),
            "icon-192.png": (192, 192),
            "icon-512.png": (512, 512),
            "icon-512-maskable.png": (512, 512),
        }
        for name, size in expected_sizes.items():
            path = self.out_dir / name
            self.assertTrue(path.is_file())
            with Image.open(path) as image:
                self.assertEqual(image.format, "PNG")
                self.assertEqual(image.mode, "RGBA")
                self.assertEqual(image.size, size)
                self.assertIsNone(
                    image.getchannel("A").point(lambda value: 255 if value != 255 else 0).getbbox(),
                    "%s contains non-opaque alpha" % name,
                )

    def test_cli_requires_out_and_leaves_originals_untouched(self) -> None:
        with tempfile.TemporaryDirectory(prefix="pwa-icons-no-out-") as empty_dir:
            result = subprocess.run(
                [sys.executable, "-X", "utf8", str(SCRIPT)],
                cwd=empty_dir,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
            )
            self.assertNotEqual(result.returncode, 0, "script must not have an implicit output dir")
            self.assertIn("--out", result.stderr)
            self.assertEqual(list(Path(empty_dir).iterdir()), [])
        after_hashes = {name: file_sha256(ICON_DIR / name) for name in EXPECTED_NAMES}
        self.assertEqual(after_hashes, self.before_hashes, "originals changed during test")


if __name__ == "__main__":
    unittest.main(verbosity=2)
