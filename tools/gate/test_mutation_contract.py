# -*- coding: utf-8 -*-
"""P1420 公共件纯单测；不启动 dev、不改源码、不冒充产品断言。"""
from __future__ import annotations

import unittest
from pathlib import Path

from mutation_contract import MutationContractError, build_mutation, module_url, sha256


class MutationContractTest(unittest.TestCase):
    def test_crlf_anchor_and_restore_roundtrip(self) -> None:
        raw = b"one\r\ntwo\r\nthree\r\n"
        got = build_mutation(raw, [("two\n", "TWO\n")])
        self.assertEqual(got, b"one\r\nTWO\r\nthree\r\n")
        self.assertNotEqual(sha256(got), sha256(raw))

    def test_lf_style_preserved(self) -> None:
        self.assertEqual(build_mutation(b"one\ntwo\n", [("two", "TWO")]), b"one\nTWO\n")

    def test_missing_anchor_fails_closed(self) -> None:
        with self.assertRaisesRegex(MutationContractError, "count=0"):
            build_mutation(b"abc\n", [("missing", "x")])

    def test_duplicate_anchor_fails_closed(self) -> None:
        with self.assertRaisesRegex(MutationContractError, "count=2"):
            build_mutation(b"x\nx\n", [("x", "y")])

    def test_noop_fails_closed(self) -> None:
        with self.assertRaisesRegex(MutationContractError, "changed no bytes"):
            build_mutation(b"abc\n", [("abc", "abc")])

    def test_module_url_keeps_only_origin(self) -> None:
        base = Path(__file__).resolve().parents[2] / "game/src/flow/shell.ts"
        self.assertEqual(module_url("http://127.0.0.1:4249/?seed=1#x", base), "http://127.0.0.1:4249/src/flow/shell.ts")


if __name__ == "__main__":
    unittest.main()
