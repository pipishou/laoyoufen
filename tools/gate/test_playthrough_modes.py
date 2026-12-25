# -*- coding: utf-8 -*-
"""MB90 P1421: offline CLI/pure-helper checks for the shared playthrough gate."""
from __future__ import annotations

import contextlib
import io
import subprocess
import sys
import unittest
from pathlib import Path
from unittest import mock

import playthrough_gate as gate

HERE = Path(__file__).resolve().parent
SCRIPT = HERE / "playthrough_gate.py"


def cli(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-X", "utf8", str(SCRIPT), *args],
        cwd=str(HERE.parents[1]),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=15,
    )


class PlaythroughModesTest(unittest.TestCase):
    def test_help_lists_both_modes_and_threshold(self) -> None:
        got = cli("--help")
        self.assertEqual(got.returncode, 0, got.stderr)
        self.assertIn("--mode {classic,daily}", got.stdout)
        self.assertIn("--min-days", got.stdout)

    def test_invalid_mode_fails_cleanly(self) -> None:
        got = cli("--mode", "not-a-mode")
        self.assertEqual(got.returncode, 2)
        self.assertIn("invalid choice", got.stderr)
        self.assertNotIn("Traceback", got.stderr)

    def test_missing_mode_value_fails_cleanly(self) -> None:
        got = cli("--mode")
        self.assertEqual(got.returncode, 2)
        self.assertIn("expected one argument", got.stderr)
        self.assertNotIn("Traceback", got.stderr)

    def test_classic_is_default_and_preflight_does_not_launch_browser(self) -> None:
        out = io.StringIO()
        with mock.patch.object(sys, "argv", [str(SCRIPT), "--preflight-only", "--gate-ports", "4245"]), \
             mock.patch.object(gate, "busy_neighbours", return_value=[]), \
             mock.patch.object(gate, "preflight_issues", return_value=[]), \
             mock.patch.object(gate, "port_owners", return_value=[]), \
             mock.patch.object(gate, "stray_browsers", return_value=[]), \
             contextlib.redirect_stdout(out):
            rc = gate.main()
        self.assertEqual(rc, 0)
        self.assertIn("只做自检", out.getvalue())
        self.assertNotIn("playwright", out.getvalue().lower())

    def test_existing_pure_url_and_port_parsers(self) -> None:
        self.assertEqual(gate.parse_ports("4245-4247,4300"), (4245, 4246, 4247, 4300))
        self.assertEqual(gate.ports_spec((4245, 4246, 4247, 4300)), "4245-4247,4300")
        self.assertEqual(gate.url_port_of("http://localhost:4250/"), 4250)
        self.assertEqual(gate.url_port_of("https://example.invalid/"), 443)
        self.assertEqual(gate.url_port_of("http://example.invalid/"), 80)
        with self.assertRaises(ValueError):
            gate.parse_ports("4245-x")


if __name__ == "__main__":
    unittest.main()
