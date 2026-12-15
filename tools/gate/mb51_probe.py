# -*- coding: utf-8 -*-
"""批 MB51′ 探针：价格弹性（P1150）—— 钱包地板拆掉之后 `lostPrice` 活起来。

用法（纯模拟批，不需要 dev/preview 服务器）:
    cd game
    python -X utf8 ../tools/gate/mb51_probe.py

判据（六项全 true 才算过）:
  a_price_elasticity    五档价表（9/10/11/12/15）每档有值；最贵那档相对最便宜那档
                        「碗数掉 ≥5%」或「流失率涨 ≥2pt」——涨价有代价
  b_mutate_red          消融自证：把 walletFloor 改回「抬到最便宜那款」重跑，
                        a_price_elasticity 判据必须翻红；还原后源码逐字节复原
  c_rng_stream          c_rng_stream 用例过：每次来客固定 3 个 nextFloat（Proxy 数 rng.s 写入）
  d_lost_price_alive    d_lost_price_alive 两条用例都过：¥9（售价顶住构造态）流失 0、¥12 流失 >0，
                        且 lastLostReason 说的是「看价牌走了」
  e_seeds_changed       四种子逐位变了（对照本批前基线 124013/153095/152470/112108），
                        且 standin-latest.json 的 commit == 当前 HEAD（读数新鲜）
  f_tree                建树断言（env > cwd git > SKIP，不写死分支名）

三条防假绿：
  ① 价表的判据**自己算**（从 rows 里取 9 与 15 两档比较），不写死「15 一定比 9 少」的常量；
  ② 消融必须**真的改源码重跑**，不是看源码里有没有那句注释；红样落盘 b-mutate-red.txt；
  ③ 四种子新鲜度看 standin-latest.json 的 commit 字段，不看文件 mtime。
"""
import argparse
import io
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
GAME = os.path.join(ROOT, "game")
EVID = os.path.join(GAME, "data", "evidence", "mb51-2026-12-15")

sys.path.insert(0, HERE)
import probe_watchdog  # noqa: E402
import probe_tree as _T  # noqa: E402
import probe_scope as _S  # noqa: E402  批 MB51′ 收口：seed_fresh（收口提交后 HEAD 变，commit==HEAD 必假）

BASE_COMMIT = "3ac6e491"          # 本批分支点（MB51′ 任务书写的起点）
CUSTOMER = os.path.join(GAME, "src", "sim", "customer.ts")
STANDIN_JSON = os.path.join(GAME, "data", "standin-latest.json")
PRICE_JSON = os.path.join(EVID, "price-table.json")
REPORT_JSON = os.path.join(EVID, "mb51-vitest.json")
MUTATE_PRICE_JSON = os.path.join(EVID, "mutate-price-table.json")
MUTATE_REPORT_JSON = os.path.join(EVID, "mutate-vitest.json")
MUTATE_LOG = os.path.join(EVID, "b-mutate-red.txt")

PRICE_POINTS = [9, 10, 11, 12, 15]
BOWL_DROP_MIN = 0.05               # ≥5% 碗数下降即可算「涨价有代价」
LOST_RATE_DELTA_MIN = 2.0          # 或流失率（百分点）涨 ≥2pt
OLD_SEEDS_REVENUE = [124013, 153095, 152470, 112108]
OLD_SEEDS_CASH = [605758, 477551, 561822, 454827]

WALLET_PAT = re.compile(
    r"export function walletFloor\(_state: GameState, raw: number\): number \{\s*return raw;\s*\}"
)
WALLET_MUT = (
    "export function walletFloor(state: GameState, raw: number): number {\n"
    "  return Math.max(raw, cheapestPrice(state));\n"
    "}"
)

checks = {}
detail = {}


def ok(name, cond, note=""):
    checks[name] = bool(cond)
    detail[name] = note
    print("%s %-24s · %s" % ("PASS" if cond else "FAIL", name, note), flush=True)


def decode(raw):
    for enc in ("utf-8", "utf-16", "gbk"):
        try:
            return raw.decode(enc)
        except Exception:
            continue
    return raw.decode("utf-8", "replace")


def run_vitest(report_json, price_out, title=None):
    cmd = 'npx vitest run tools/mb51.test.ts --no-file-parallelism --reporter=json --outputFile="%s"' % report_json
    if title:
        cmd += ' -t "%s"' % title
    env = dict(os.environ)
    env["MB51_PRICE_OUT"] = price_out
    r = subprocess.run(cmd, cwd=GAME, shell=True, capture_output=True, env=env)
    return r.returncode, decode(r.stdout or b"") + decode(r.stderr or b"")


def judge_elasticity(rows):
    """把价表判成 (ok, 说明)。rows 是 priceTable() 写出的数组。"""
    if not isinstance(rows, list) or len(rows) != len(PRICE_POINTS):
        return False, "rows 不是 5 档：%r" % (rows,)
    by = {}
    for r in rows:
        by[r.get("price")] = r
    if sorted(by) != PRICE_POINTS:
        return False, "价档 %r ≠ %r" % (sorted(by), PRICE_POINTS)
    for p in PRICE_POINTS:
        r = by[p]
        if r.get("days") != 30 or not (r.get("bowls") or 0) > 0 or not (r.get("revenue") or 0) > 0:
            return False, "¥%s 档不成立：%r" % (p, r)
    cheap, dear = by[9], by[15]
    bowl_drop = 1.0 - float(dear["bowls"]) / float(cheap["bowls"])
    lost_delta = float(dear["lostRatePct"]) - float(cheap["lostRatePct"])
    elastic = bowl_drop >= BOWL_DROP_MIN or lost_delta >= LOST_RATE_DELTA_MIN
    note = ("¥9→¥15 碗数 %.0f→%.0f（%.1f%% 下降）· 流失率 %.1f→%.1f（%+.1fpt）· ¥9 的 lostPrice=%s"
            % (cheap["bowls"], dear["bowls"], bowl_drop * 100.0, cheap["lostRatePct"],
               dear["lostRatePct"], lost_delta, cheap.get("lostPrice")))
    return elastic, note


def load_report(report_json):
    """返回 {标题: 状态}。"""
    out = {}
    try:
        data = json.load(io.open(report_json, encoding="utf-8"))
    except Exception as e:
        print("读 vitest 报告失败 %s：%s" % (report_json, e), flush=True)
        return out
    for f in data.get("testResults", []):
        for a in f.get("assertionResults", []):
            out[a.get("title", "")] = a.get("status")
    return out


def head_short():
    r = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT,
                       capture_output=True, text=True)
    return (r.stdout or "").strip()


def tree_check():
    want, src = _T.expected_branch(cwd=ROOT)
    head = head_short()
    cur = subprocess.run(["git", "-C", ROOT, "branch", "--show-current"],
                         capture_output=True, text=True).stdout.strip()
    try:
        count = subprocess.run(["git", "-C", ROOT, "rev-list", "--count",
                                "%s..HEAD" % BASE_COMMIT],
                               capture_output=True, text=True).stdout.strip()
    except Exception:
        count = "?"
    if want is None:
        return True, "SKIP 无期望分支（env/git 都没有）· 本树 HEAD %s" % head
    why = "%s · 期望来源 %s · 期望 %s · 实到 %s/%s · 起点 %s 之后 %s 提交" % (
        "对上" if want == cur else "对不上", src, want, cur, head, BASE_COMMIT, count)
    return want == cur, why


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default=None, help="只跑某一项（调试用）")
    args = ap.parse_args()
    os.makedirs(EVID, exist_ok=True)
    probe_watchdog.arm("mb51")

    # ── f_tree（纯 git） ──
    f_ok, f_why = tree_check()
    ok("f_tree", f_ok, f_why)

    # ── 跑单测（同时落价表与 JSON 报告） ──
    rc, log = run_vitest(REPORT_JSON, PRICE_JSON)
    io.open(os.path.join(EVID, "a-vitest.log"), "w", encoding="utf-8").write(log)
    rep = load_report(REPORT_JSON)

    # ── a_price_elasticity ──
    try:
        table = json.load(io.open(PRICE_JSON, encoding="utf-8"))
        rows = table.get("rows") or []
        table_ok = True
        table_err = ""
    except Exception as e:
        rows, table_ok, table_err = [], False, "读价表失败：%s" % e
    if table_ok:
        a_ok, a_why = judge_elasticity(rows)
    else:
        a_ok, a_why = False, table_err
    ok("a_price_elasticity", a_ok and rc == 0,
       "%s · vitest exit=%s" % (a_why, rc))

    # ── c_rng_stream ──
    c_titles = [(t, s) for t, s in rep.items() if t.startswith("c_rng_stream")]
    c_ok = bool(c_titles) and all(s == "passed" for _, s in c_titles)
    ok("c_rng_stream", c_ok, "用例 %r" % c_titles)

    # ── d_lost_price_alive（两条都算） ──
    d_titles = [(t, s) for t, s in rep.items() if "d_lost_price_alive" in t]
    d_ok = len(d_titles) >= 2 and all(s == "passed" for _, s in d_titles)
    ok("d_lost_price_alive", d_ok, "用例 %d 条 %r" % (len(d_titles), d_titles))

    # ── b_mutate_red：改回「抬到最便宜那款」重跑，a 判据必须翻红 ──
    orig_bytes = io.open(CUSTOMER, "rb").read()
    orig_text = orig_bytes.decode("utf-8")
    m = WALLET_PAT.search(orig_text)
    if not m:
        ok("b_mutate_red", False, "找不到 walletFloor 原函数（源码形状变了？）")
    else:
        mutated = orig_text[:m.start()] + WALLET_MUT + orig_text[m.end():]
        try:
            io.open(CUSTOMER, "wb").write(mutated.encode("utf-8"))
            mrc, mlog = run_vitest(MUTATE_REPORT_JSON, MUTATE_PRICE_JSON, title="五档价签表")
            io.open(MUTATE_LOG, "w", encoding="utf-8").write(mlog)
            try:
                mtable = json.load(io.open(MUTATE_PRICE_JSON, encoding="utf-8"))
                mrows = mtable.get("rows") or []
                m_ok, m_why = judge_elasticity(mrows)
            except Exception as e:
                m_ok, m_why = False, "消融后没写出价表（用例在断言处就红了）：%s" % e
        finally:
            io.open(CUSTOMER, "wb").write(orig_bytes)
        restored = io.open(CUSTOMER, "rb").read() == orig_bytes
        # 消融要红：a 判据翻 False
        ok("b_mutate_red", (not m_ok) and restored,
           "消融后 a 判据=%s · %s · vitest exit=%s · 源码还原=%s"
           % ("红" if not m_ok else "绿（判别力不够）", m_why, mrc, restored))

    # ── e_seeds_changed ──
    try:
        sd = json.load(io.open(STANDIN_JSON, encoding="utf-8"))
        seeds = sd.get("seeds") or []
        revs = [s.get("avgRevenue") for s in seeds]
        cash = [s.get("cash") for s in seeds]
        fresh, why_f = _S.seed_fresh(sd.get("commit") or "")
        changed = (revs != OLD_SEEDS_REVENUE) or (cash != OLD_SEEDS_CASH)
        full = len(seeds) == 4 and all(s.get("months") == 36 for s in seeds)
        ok("e_seeds_changed", fresh and changed and full,
           "commit=%s/%s 新鲜=%s（%s）· 四种子变了=%s · 36个月=%s · 新营收 %r（旧 %r）· 新现金 %r"
           % (sd.get("commit"), head_short(), fresh, why_f, changed, full, revs, OLD_SEEDS_REVENUE, cash))
    except Exception as e:
        ok("e_seeds_changed", False, "读 %s 失败：%s" % (STANDIN_JSON, e))

    io.open(os.path.join(EVID, "mb51-probe.json"), "w", encoding="utf-8").write(
        json.dumps({"checks": checks, "detail": detail}, ensure_ascii=False, indent=1))
    bad = [k for k, v in checks.items() if not v]
    print("\n%d 项 %d 过 %d 红" % (len(checks), len(checks) - len(bad), len(bad)), flush=True)
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main())
