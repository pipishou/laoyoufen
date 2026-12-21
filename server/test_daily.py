# -*- coding: utf-8 -*-
"""MB82′ · /daily 服务端单测：python -X utf8 -m unittest server/test_daily.py -v"""
from __future__ import annotations

import json
import pathlib
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer

SERVER_DIR = pathlib.Path(__file__).resolve().parent
if str(SERVER_DIR) not in sys.path:
    sys.path.insert(0, str(SERVER_DIR))

import app  # noqa: E402
import daily_text as dt  # noqa: E402

FACTS = {
    "day": 3, "weather": "回南天", "phase": "prep", "served": 41, "revenue": 410,
    "cost": 120, "cash": 30000, "cashDelta": 290, "score": 78, "topDish": "老友粉",
    "newRegulars": 2, "lostMain": "座位太少", "events": ["赶圩日，街上人多"], "memory": ["昨天味道不错"],
}
CARDS = ["open_regular", "sour_up", "one_more_yuan"]


def good_morning():
    return {
        "greet": "阿莫一早就守着灶台，老板今天也稳稳当当。",
        "brief": ["今天回南天，地板潮得很。", "先挑一张牌，再开门迎客。", "客人照常来，火候交给我。"],
        "cardWhy": {
            "open_regular": "照常开门最稳当，街坊照旧上门。",
            "sour_up": "酸笋再发一分，味道能往上走。",
            "one_more_yuan": "添一元试试看，客人还认不认。",
        },
    }


def good_evening():
    return {
        "headline": "阿莫算完账：今天卖出四十一碗。",
        "body": "今天回南天，进账四百一十元，钱匣比出门时多了二百九十元，味道分七十八。",
        "best": "今天最多人点老友粉，熟客簿添了两位新面孔。",
        "hook": "座位太少，明天先把这一处补齐。",
        "hotlist": ["赶圩日街上人多", "老友粉卖得最俏"],
    }


class GuardTests(unittest.TestCase):
    def test_cn_number(self):
        self.assertEqual(dt.cn_number(0), "零")
        self.assertEqual(dt.cn_number(20), "二十")
        self.assertEqual(dt.cn_number(10020), "一万零二十")
        self.assertEqual(dt.cn_number(41), "四十一")
        self.assertEqual(dt.cn_number(205), "二百零五")

    def test_morning_template_shape_and_limits(self):
        t = dt.morning_template(FACTS, "阿莫", CARDS)
        self.assertEqual(set(t.keys()), {"greet", "brief", "cardWhy"})
        self.assertEqual(len(t["brief"]), 3)
        self.assertEqual(set(t["cardWhy"].keys()), set(CARDS))
        self.assertTrue(t["greet"].startswith("阿莫"))
        for s in [t["greet"], *t["brief"], *t["cardWhy"].values()]:
            self.assertNotRegex(s, dt.DIGIT_RE)
            self.assertNotRegex(s, dt.EMOJI_RE)
            self.assertLessEqual(len(s), 40)

    def test_evening_template_shape_and_limits(self):
        t = dt.evening_template(FACTS, "阿莫")
        self.assertEqual(set(t.keys()), {"headline", "body", "best", "hook", "hotlist"})
        self.assertLessEqual(len(t["headline"]), 30)
        self.assertLessEqual(len(t["body"]), 90)
        self.assertGreaterEqual(len(t["hotlist"]), 2)
        for s in [t["headline"], t["body"], t["best"], t["hook"], *t["hotlist"]]:
            self.assertNotRegex(s, dt.DIGIT_RE)
            self.assertNotRegex(s, dt.EMOJI_RE)
        self.assertLessEqual(len(t["hook"]), 40)

    def test_valid_morning_passes(self):
        v = dt.validate_daily_text("morning", good_morning(), CARDS)
        self.assertTrue(v["ok"], v["reasons"])

    def test_valid_evening_passes(self):
        v = dt.validate_daily_text("evening", good_evening())
        self.assertTrue(v["ok"], v["reasons"])

    def test_reject_digits_half_and_fullwidth(self):
        bad = good_morning()
        bad["greet"] = "今天卖出41碗。"
        v = dt.validate_daily_text("morning", bad, CARDS)
        self.assertFalse(v["ok"])
        self.assertIn("digit", v["reasons"])
        self.assertIsNone(v["clean"]["greet"])
        bad["greet"] = "今天卖出４１碗。"
        v = dt.validate_daily_text("morning", bad, CARDS)
        self.assertIn("digit", v["reasons"])

    def test_reject_emoji(self):
        bad = good_morning()
        bad["brief"][0] = "今天回南天😀"
        v = dt.validate_daily_text("morning", bad, CARDS)
        self.assertIn("emoji", v["reasons"])
        self.assertIsNone(v["clean"]["brief"][0])
        self.assertIsNotNone(v["clean"]["brief"][1])

    def test_reject_too_long(self):
        bad = good_evening()
        bad["headline"] = "店" * 31
        v = dt.validate_daily_text("evening", bad)
        self.assertIn("too_long", v["reasons"])

    def test_reject_empty_and_bad_shape(self):
        v = dt.validate_daily_text("morning", None, CARDS)
        self.assertIn("bad_shape", v["reasons"])
        bad = good_morning()
        bad["brief"] = ["只有一句"]
        v = dt.validate_daily_text("morning", bad, CARDS)
        self.assertIn("bad_shape", v["reasons"])
        bad = good_morning()
        bad["greet"] = "  "
        v = dt.validate_daily_text("morning", bad, CARDS)
        self.assertIn("empty", v["reasons"])
        bad = good_evening()
        bad["hotlist"] = ["只有一条"]
        v = dt.validate_daily_text("evening", bad)
        self.assertIn("bad_shape", v["reasons"])

    def test_missing_key_reason(self):
        bad = good_morning()
        bad["brief"] = bad["brief"][:2]
        v = dt.validate_daily_text("morning", bad, CARDS)
        self.assertIn("bad_shape", v["reasons"])
        bad = good_morning()
        del bad["cardWhy"]["sour_up"]
        v = dt.validate_daily_text("morning", bad, CARDS)
        self.assertIn("bad_shape", v["reasons"])
        self.assertIsNone(v["clean"]["cardWhy"]["sour_up"])

    def test_unknown_card_rejected(self):
        bad = good_morning()
        bad["cardWhy"]["mystery_card"] = "不存在的牌。"
        v = dt.validate_daily_text("morning", bad, CARDS)
        self.assertIn("unknown_card", v["reasons"])

    def test_banned_word_rejected(self):
        bad = good_morning()
        bad["greet"] = "隔壁肯德基也在排队。"
        v = dt.validate_daily_text("morning", bad, CARDS)
        self.assertIn("banned", v["reasons"])
        bad["greet"] = "今天聊点台独话题。"
        v = dt.validate_daily_text("morning", bad, CARDS)
        self.assertIn("banned", v["reasons"])

    def test_inline_chinese_number_words_pass(self):
        ok = good_evening()
        ok["body"] = "今天进账四百一十元，钱匣比出门时多了二百九十元。"
        v = dt.validate_daily_text("evening", ok)
        self.assertTrue(v["ok"], v["reasons"])

    def test_merge_field_level_fallback(self):
        bad = good_morning()
        bad["greet"] = "今天卖出41碗。"
        v = dt.validate_daily_text("morning", bad, CARDS)
        tpl = dt.morning_template(FACTS, "阿莫", CARDS)
        merged = dt.merge_text("morning", v["clean"], tpl)
        self.assertEqual(merged["greet"], tpl["greet"])
        self.assertEqual(merged["brief"], bad["brief"])

    def test_prompt_contains_whitelist_and_no_digits_in_material(self):
        system, prompt = dt.build_prompt("morning", FACTS, [], CARDS, "阿莫")
        self.assertIn("南宁", prompt)
        self.assertIn('"cardWhy"', prompt)
        for cid in CARDS:
            self.assertIn(cid, prompt)
        self.assertIn("JSON", system)
        # 素材里的数字已经转成中文
        self.assertNotRegex(prompt.split("素材：")[1], r"[0-9]")

    def test_name_normalize(self):
        self.assertEqual(dt.normalize_name("阿莫"), "阿莫")
        self.assertEqual(dt.normalize_name("阿"), "阿莫")
        self.assertEqual(dt.normalize_name("一二三四五"), "阿莫")
        self.assertEqual(dt.normalize_name(" 阿明 "), "阿明")

    def test_sanitize_external_facts(self):
        f = dt._safe_facts({"day": 2, "weather": "肯德基", "topDish": "螺42", "events": ["有😀数字3"]})
        self.assertEqual(f["weather"], "平常天")
        self.assertEqual(f["topDish"], "螺")
        self.assertNotIn("😀", f["events"][0])


class _FakeResp:
    def __init__(self, payload):
        self._payload = payload
        self.status = 200

    def read(self):
        return json.dumps(self._payload).encode("utf-8")

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


class DailyFlowTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.tmpdir = pathlib.Path(self.tmp.name)
        self._saved = (app.CFG.data, app.CFG.offline_only, app.CFG.ai_key, app.CFG.ai_model,
                       app.CFG.ai_daily_timeout_ms, app.CFG.ai_daily_per_ip, app.CFG.ai_daily_global_cap,
                       app.CFG.daily_log_file)
        app.CFG.data = self.tmpdir
        app.CFG.ai_key = "test-key"
        app.CFG.ai_model = "deepseek-chat"
        app.CFG.offline_only = False
        app.CFG.ai_daily_timeout_ms = 800
        app.CFG.ai_daily_per_ip = 2
        app.CFG.ai_daily_global_cap = 100
        app.CFG.daily_log_file = self.tmpdir / "usage.jsonl"
        dt.reset_quota()
        self._orig_call = dt._call_deepseek

    def tearDown(self):
        dt._call_deepseek = self._orig_call
        dt.reset_quota()
        (app.CFG.data, app.CFG.offline_only, app.CFG.ai_key, app.CFG.ai_model,
         app.CFG.ai_daily_timeout_ms, app.CFG.ai_daily_per_ip, app.CFG.ai_daily_global_cap,
         app.CFG.daily_log_file) = self._saved
        self.tmp.cleanup()

    def _payload(self, kind="morning"):
        return {"kind": kind, "day": 3, "facts": FACTS, "memory": ["昨天味道不错"], "cardIds": CARDS, "seed": 1}

    def test_remote_valid_used_and_logged(self):
        calls = []

        def fake(kind, messages, cfg):
            calls.append(kind)
            return {"content": json.dumps(good_morning(), ensure_ascii=False), "tokensIn": 120, "tokensOut": 80, "ms": 300}

        dt._call_deepseek = fake
        out = dt.handle_daily(self._payload(), "1.2.3.4", app.CFG)
        self.assertTrue(out["ok"])
        self.assertFalse(out["local"])
        self.assertEqual(out["text"]["greet"], good_morning()["greet"])
        self.assertEqual(out["tokensIn"], 120)
        self.assertEqual(out["tokensOut"], 80)
        self.assertEqual(len(calls), 1)
        log = (self.tmpdir / "usage.jsonl").read_text(encoding="utf-8").strip().splitlines()
        rec = json.loads(log[-1])
        self.assertEqual(rec["tokensIn"], 120)
        self.assertFalse(rec["local"])
        self.assertNotIn("1.2.3.4", json.dumps(rec))

    def test_remote_digit_falls_back_local_flag_and_merge(self):
        bad = good_morning()
        bad["greet"] = "今天卖出41碗。"
        dt._call_deepseek = lambda kind, m, cfg: {"content": json.dumps(bad, ensure_ascii=False), "tokensIn": 10, "tokensOut": 20, "ms": 5}
        out = dt.handle_daily(self._payload(), "1.2.3.4", app.CFG)
        self.assertTrue(out["ok"])
        self.assertTrue(out["local"])
        self.assertNotRegex(json.dumps(out["text"], ensure_ascii=False), r"[0-9]")
        self.assertEqual(out["tokensIn"], 10)
        self.assertEqual(out["tokensOut"], 20)
        # 合格字段保留远程（brief 原样），不合格 greet 回落模板
        self.assertEqual(out["text"]["brief"], bad["brief"])

    def test_timeout_or_none_falls_back(self):
        dt._call_deepseek = lambda kind, m, cfg: None
        out = dt.handle_daily(self._payload("evening"), "1.2.3.4", app.CFG)
        self.assertTrue(out["ok"])
        self.assertTrue(out["local"])
        self.assertEqual(out["tokensIn"], 0)
        self.assertEqual(set(out["text"].keys()), {"headline", "body", "best", "hook", "hotlist"})

    def test_bad_json_content_falls_back(self):
        dt._call_deepseek = lambda kind, m, cfg: {"content": "这不是 JSON", "tokensIn": 5, "tokensOut": 5, "ms": 1}
        out = dt.handle_daily(self._payload(), "1.2.3.4", app.CFG)
        self.assertTrue(out["local"])

    def test_cache_second_call_no_upstream(self):
        calls = []

        def fake(kind, messages, cfg):
            calls.append(1)
            return {"content": json.dumps(good_morning(), ensure_ascii=False), "tokensIn": 1, "tokensOut": 2, "ms": 1}

        dt._call_deepseek = fake
        a = dt.handle_daily(self._payload(), "1.2.3.4", app.CFG)
        self.assertFalse(a["local"])
        app.CFG.ai_daily_per_ip = 10
        b = dt.handle_daily(self._payload(), "5.6.7.8", app.CFG)
        self.assertFalse(b["local"])
        self.assertEqual(len(calls), 1)
        self.assertEqual(b["text"]["greet"], a["text"]["greet"])

    def test_per_ip_quota_two_then_local(self):
        calls = []

        def fake(kind, messages, cfg):
            calls.append(1)
            body = good_morning() if kind == "morning" else good_evening()
            return {"content": json.dumps(body, ensure_ascii=False), "tokensIn": 1, "tokensOut": 1, "ms": 1}

        dt._call_deepseek = fake
        a = dt.handle_daily(self._payload("morning"), "9.9.9.9", app.CFG)
        b = dt.handle_daily({**self._payload("evening"), "day": 4}, "9.9.9.9", app.CFG)
        c = dt.handle_daily({**self._payload("morning"), "day": 5}, "9.9.9.9", app.CFG)
        self.assertFalse(a["local"])
        self.assertFalse(b["local"])
        self.assertTrue(c["local"])
        self.assertEqual(len(calls), 2)
        # 另一个 IP 不受牵连
        d = dt.handle_daily({**self._payload("morning"), "day": 6}, "8.8.8.8", app.CFG)
        self.assertFalse(d["local"])

    def test_global_cap(self):
        dt._call_deepseek = lambda k, m, c: {"content": json.dumps(good_morning(), ensure_ascii=False), "tokensIn": 1, "tokensOut": 1, "ms": 1}
        app.CFG.ai_daily_global_cap = 1
        a = dt.handle_daily(self._payload(), "1.1.1.1", app.CFG)
        b = dt.handle_daily({**self._payload(), "day": 9}, "2.2.2.2", app.CFG)
        self.assertFalse(a["local"])
        self.assertTrue(b["local"])

    def test_offline_no_key_local(self):
        app.CFG.offline_only = True
        out = dt.handle_daily(self._payload(), "1.1.1.1", app.CFG)
        self.assertTrue(out["local"])
        app.CFG.offline_only = False
        app.CFG.ai_key = ""
        out = dt.handle_daily(self._payload("evening"), "1.1.1.1", app.CFG)
        self.assertTrue(out["local"])
        self.assertEqual(app.CFG.ai_daily_per_ip, 2)  # 配额没被无谓消耗


class HttpTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        tmpdir = pathlib.Path(cls.tmp.name)
        cls._saved = (app.CFG.data, app.CFG.offline_only, app.CFG.ai_key, app.CFG.ai_daily_timeout_ms,
                      app.CFG.daily_log_file)
        app.CFG.data = tmpdir
        app.CFG.ai_key = ""
        app.CFG.offline_only = True
        app.CFG.ai_daily_timeout_ms = 800
        app.CFG.daily_log_file = tmpdir / "usage.jsonl"
        dt.reset_quota()
        cls.srv = ThreadingHTTPServer(("127.0.0.1", 0), app.Handler)
        cls.port = cls.srv.server_address[1]
        cls.thread = threading.Thread(target=cls.srv.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()
        cls.srv.server_close()
        (app.CFG.data, app.CFG.offline_only, app.CFG.ai_key, app.CFG.ai_daily_timeout_ms,
         app.CFG.daily_log_file) = cls._saved
        cls.tmp.cleanup()

    def _post(self, path, body: bytes):
        req = urllib.request.Request(f"http://127.0.0.1:{self.port}{path}", data=body,
                                     headers={"content-type": "application/json"}, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=5) as resp:
                return resp.status, json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read().decode("utf-8"))

    def test_post_daily_offline_200_local(self):
        payload = {"kind": "morning", "day": 3, "facts": FACTS, "cardIds": CARDS, "seed": 1}
        code, body = self._post("/daily", json.dumps(payload, ensure_ascii=False).encode("utf-8"))
        self.assertEqual(code, 200)
        self.assertTrue(body["ok"])
        self.assertTrue(body["local"])
        self.assertEqual(set(body.keys()), {"ok", "local", "text", "tokensIn", "tokensOut", "ms"})
        self.assertEqual(set(body["text"].keys()), {"greet", "brief", "cardWhy"})
        self.assertEqual(set(body["text"]["cardWhy"].keys()), set(CARDS))

    def test_post_daily_bad_json_still_200(self):
        code, body = self._post("/daily", b"{not json")
        self.assertEqual(code, 200)
        self.assertTrue(body["ok"])
        self.assertTrue(body["local"])
        self.assertEqual(set(body["text"].keys()), {"greet", "brief", "cardWhy"})

    def test_post_daily_oversize_still_200(self):
        big = b'{"kind":"evening","pad":"' + b"x" * (app.MAX_BODY + 10) + b'"}'
        code, body = self._post("/daily", big)
        self.assertEqual(code, 200)
        self.assertTrue(body["ok"])
        self.assertTrue(body["local"])

    def test_unknown_path_still_404(self):
        code, body = self._post("/nope", b"{}")
        self.assertEqual(code, 404)

    def test_usage_log_written(self):
        payload = {"kind": "evening", "day": 5, "facts": FACTS}
        code, _ = self._post("/daily", json.dumps(payload, ensure_ascii=False).encode("utf-8"))
        self.assertEqual(code, 200)
        log = (app.CFG.daily_log_file).read_text(encoding="utf-8").strip().splitlines()
        self.assertGreaterEqual(len(log), 1)
        rec = json.loads(log[-1])
        for key in ("tokensIn", "tokensOut", "ms", "local"):
            self.assertIn(key, rec)


if __name__ == "__main__":
    unittest.main(verbosity=2)
