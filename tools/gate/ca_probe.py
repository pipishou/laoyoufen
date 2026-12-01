# -*- coding: utf-8 -*-
"""批 CA′ 的探针：月份口径 + 赛季事件（P618 / P619 / P621）。

这一批改的是数据口径与判定，没有像素可量，所以探针走源码判据：
每一条都对应一个「改回旧写法就会红」的现场，判别力在本文档第六节逐条记过。

跑法：python -X utf8 tools/gate/ca_probe.py
产物：game/data/evidence/ca-2026-12-01/ca_probe/probe.json
"""

import io
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SRC = os.path.join(ROOT, "game", "src")
OUT = os.path.join(ROOT, "game", "data", "evidence", "ca-2026-12-01", "ca_probe")

EV = os.path.join(SRC, "data", "events.ts")
EVM = os.path.join(SRC, "data", "events-more.ts")
MK = os.path.join(SRC, "data", "market.ts")
MONTHS = os.path.join(SRC, "data", "months.ts")
SIM_EV = os.path.join(SRC, "sim", "events.ts")

CHECKS = []


def read(p):
    return io.open(p, encoding="utf-8").read()


def ok(name, verdict, detail):
    CHECKS.append({"name": name, "ok": bool(verdict), "detail": detail})
    print(("  ok   " if verdict else "  FAIL ") + name + " —— " + str(detail))


MONTHS_RE = re.compile(r"months:\s*\[([^\]]*)\]")


def month_lists(text):
    out = []
    for m in MONTHS_RE.finditer(text):
        body = m.group(1).strip()
        if not body:
            out.append([])
            continue
        out.append([int(x) for x in re.findall(r"-?\d+", body)])
    return out


def code_only(text):
    """去掉 // 行注释与 /* */ 块注释 —— 注释里出现旧写法不算残留。

    这一条是探针自己错过一次：第一版直接 count 全文，把 `sim/events.ts:91` 那句
    「这里原来写 def.season.includes(state.month)」的说明文字当成残留，误红。
    """
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    return "\n".join(line.split("//", 1)[0] for line in text.splitlines())


def main():
    ev = read(EV)
    evm = read(EVM)
    mk = read(MK)
    mo = read(MONTHS)
    sim_ev = read(SIM_EV)

    # 1. 事件层的 months 一律落在自然月 1..12（旧数据是 0..11，混进来就会红）
    lists = month_lists(ev) + month_lists(evm)
    lists = [l for l in lists if l]
    bad = [l for l in lists if any((not isinstance(m, int)) or m < 1 or m > 12 for m in l)]
    ok(
        "event_months_are_natural",
        len(lists) >= 19 and not bad,
        "带月份的赛季事件 %d 条（期望 ≥19），越界 %d 条 %s"
        % (len(lists), len(bad), bad[:3]),
    )

    # 2. 事件数据里不该再出现 season:（0 起）
    legacy = len(re.findall(r"\bseason\s*:", ev)) + len(re.findall(r"\bseason\s*:", evm))
    ok("no_legacy_season_field", legacy == 0, "events/events-more 里 season: %d 处（期望 0）" % legacy)

    # 3. 唯一的比较口径：calendarMonthOf(state.month)
    sim_code = code_only(sim_ev)
    uses = sim_code.count("calendarMonthOf(state.month)")
    stale = sim_code.count("def.season") + sim_code.count("season.includes")
    ok(
        "sim_uses_calendar_month",
        uses == 1 and stale == 0,
        "calendarMonthOf(state.month) %d 处（期望 1），旧写法残留 %d 处（期望 0）" % (uses, stale),
    )

    # 4. 不许再有「用 require 又写一遍月份」的第三份真相
    dup = len(re.findall(r"v\.month\s*===?", ev)) + len(re.findall(r"v\.month\s*===?", evm))
    ok("no_month_require", dup == 0, "v.month 出现在事件数据里 %d 处（期望 0）" % dup)

    # 5. 口径模块本身
    exports = [n for n in ("MonthSet", "calendarMonthOf", "inMonthSet", "monthSetWords") if n in mo]
    mod_ok = len(exports) == 4 and "% 12" in mo
    ok("months_module", mod_ok, "导出 %s；%s" % (",".join(exports), "含 % 12" if "% 12" in mo else "缺 % 12"))
    no_market_season = len(re.findall(r"\bseason\s*[?:]", mk)) == 0
    ok("market_uses_same_name", no_market_season and "months?: MonthSet" in mk,
       "market.ts 无 season 字段=%s，months?: MonthSet=%s" % (no_market_season, "months?: MonthSet" in mk))

    # 6. 行情侧月份也必须是自然月（9 条季节、7 条全年）
    mk_lists = [l for l in month_lists(mk) if l]
    mk_bad = [l for l in mk_lists if any(m < 1 or m > 12 for m in l)]
    ok(
        "market_months_are_natural",
        len(mk_lists) == 9 and not mk_bad,
        "带月份的行情 %d 条（期望 9），越界 %d 条" % (len(mk_lists), len(mk_bad)),
    )

    # 7. 三条回归测试在场（这批真正的仪器）
    need = {
        "game/src/sim/events-season.test.ts": ["base + 12", "san_yue_san"],
        "game/src/data/market-copy.test.ts": ["parseMonths", "schoolOpen"],
        "game/src/data/months.test.ts": ["calendarMonthOf"],
    }
    missing = []
    for rel, keys in need.items():
        p = os.path.join(ROOT, rel)
        if not os.path.exists(p):
            missing.append(rel + "（文件不在）")
            continue
        t = read(p)
        for k in keys:
            if k not in t:
                missing.append(rel + " 缺 " + k)
    ok("regression_tests_present", not missing, "缺 %s" % (missing or "无"))

    # 8. 读得出的结论（不是判据，写进产物便于对账）
    info = {
        "event_seasonal": len(lists),
        "event_months": sorted({m for l in lists for m in l}),
        "market_seasonal": len(mk_lists),
        "market_months": sorted({m for l in mk_lists for m in l}),
    }
    print("  读数", json.dumps(info, ensure_ascii=False))

    os.makedirs(OUT, exist_ok=True)
    payload = {
        "batch": "CA′",
        "date": "2026-12-01",
        "checks": CHECKS,
        "info": info,
        "all_ok": all(c["ok"] for c in CHECKS),
    }
    io.open(os.path.join(OUT, "probe.json"), "w", encoding="utf-8", newline="\n").write(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n"
    )
    passed = sum(1 for c in CHECKS if c["ok"])
    print("\n结果：%d / %d %s" % (passed, len(CHECKS), "ALL PASS" if passed == len(CHECKS) else "有红"))
    return 0 if passed == len(CHECKS) else 1


if __name__ == "__main__":
    sys.exit(main())
