# -*- coding: utf-8 -*-
"""批 MB35′ · W2（B1 三拍做粉）探针 —— 煸干水分 → 爆炒 5–6 秒 → 汤温 80–100℃。

判据源：《非物质文化遗产 南宁老友粉制作技艺》（ICS 67.020，2024-12-24）。
本批只做 sim（界面按钮留 MB35b），所以探针**不点按钮**，走 dev server 动态 import
真的 sim 模块（`/src/sim/beat.ts` 等）来量：判档边界、恒等、耗时、存档清洗、替身会不会用。

为什么必须 dev 不能 preview：preview 只发 dist，页面里 `import('/src/sim/beat.ts')` 拿不到源码模块
（探针会「空跑」：页面起得来、模块 404、绿红都说不清）。开跑前先探一次 Content-Type。

跑法（两个窗都先起 dev）：
    cd game; npx vite --port 4249 --strictPort
    python -X utf8 tools/gate/mb35_probe.py --url http://localhost:4249/

文件头 `needs_dev_server = True` 是**声明式标记**：本探针的注入判据全部依赖 `/src/**` 源码模块。
"""
import argparse
import io
import json
import os
import sys
import urllib.request

from playwright.sync_api import sync_playwright

# --- 看门狗（P1055）：一支卡死不许静默挂住整批，详见 probe_watchdog.py ---
import probe_watchdog  # noqa: E402

if __name__ == "__main__":
    probe_watchdog.arm("mb35")

# 声明式标记：这个探针要 dev server（不是 preview）
needs_dev_server = True

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
GAME = os.path.join(ROOT, "game")
EVID = os.path.join(GAME, "data", "evidence", "mb35-2026-12-13")

# 改动前（main@1d2ab898）四维读数：开新局默认配方，**逐值写死** ——
# 这是 `f_default_identity` 的判据源：`beat` 缺省时一分都不许动。
OLD_DIMS = {"soup": 59, "noodle": 79, "charm": 30, "total": 68, "store": 66}

checks = {}
detail = {}
readings = {}


def ok(name, cond, note=""):
    checks[name] = bool(cond)
    detail[name] = note
    print(("  OK  " if cond else "  RED ") + name + ((" · " + str(note)) if note else ""))
    return bool(cond)


def read(rel):
    with io.open(os.path.join(ROOT, rel), encoding="utf-8") as f:
        return f.read().replace("\r\n", "\n")


def guard_dev(url):
    """dev server 才有的东西：`/src/sim/beat.ts` 能被编译成 JS 发回来。"""
    probe = url.rstrip("/") + "/src/sim/beat.ts"
    try:
        with urllib.request.urlopen(probe, timeout=8) as r:
            ctype = (r.headers.get("Content-Type") or "").lower()
            r.read(200)
    except Exception as err:  # noqa: BLE001 —— 连不上/404 都算「没有 /src」
        return "%s（%s: %s）" % (probe, type(err).__name__, err)
    if "javascript" not in ctype:
        return "%s（Content-Type=%s，不是源码模块）" % (probe, ctype)
    return None


INJECT = r"""
async () => {
  const B = await import('/src/sim/beat.ts');
  const D = await import('/src/data/beat.ts');
  const S = await import('/src/sim/state.ts');
  const H = await import('/src/sim/dish.ts');
  const V = await import('/src/sim/save.ts');

  const five = ['beginBeat', 'blanchAt', 'stirAt', 'boilAt', 'settleBeat']
    .map((k) => (typeof B[k] === 'function' ? 'fn' : 'missing:' + k));

  const base = S.createInitialState('mb35', 1);
  const dims = (r) => ({ soup: r.soup, noodle: r.noodle, charm: r.charm, total: r.total, store: r.storeScore });
  const withBeat = (bt) => dims(H.scoreOf(Object.assign({}, base, { beat: bt })));

  const plain = dims(H.scoreOf(base));
  const goodBeat = B.judgeBeat({ blanch: 75, stir: 5.5, boil: 90 }, 1);
  const failBeat = B.judgeBeat({ blanch: 40, stir: 6.5, boil: 70 }, 1);
  // 及格档 vs 欠火候档：**只有煸这一格不同**，炒/汤都压到甜点 2 档，
  // 这样差值才是「煸的档位差」（1 档 −1 / 0 档 −3 ⇒ 2 分），不掺炒与汤的扣分。
  const passBeat = B.judgeBeat({ blanch: 64, stir: 5.5, boil: 90 }, 1);
  const underBeat = B.judgeBeat({ blanch: 59, stir: 5.5, boil: 90 }, 1);
  const overBeat = B.judgeBeat({ blanch: 96, stir: 5.5, boil: 90 }, 1);

  const stir = [4.99, 5.0, 6.0, 6.01].map((v) => D.beatGrade('stir', v));
  const boil = [79, 80, 100, 101].map((v) => D.beatGrade('boil', v));
  const blanch = [59, 60, 68, 82, 90, 91].map((v) => D.beatGrade('blanch', v));

  // 耗时账（MB35b 才接进 stageMinutes，P1059）：这里只量数据层的「一锅几碗、一轮几分钟」
  const account = {
    batch: D.BEAT_BATCH_BOWLS,
    minutes: D.BEAT_MINUTES,
    total: D.beatRoundMinutes(),
    perBowl: D.beatMinutesPerBowl(),
  };

  // 替身的手艺：30 天里既出全到位也出失败档（`standinBeatPlan` 就是替身那个函数）
  let st = S.createInitialState('mb35', 2);
  for (let d = 1; d <= 30; d += 1) {
    st = Object.assign({}, st, { day: d });
    st = B.settleBeat(st, B.standinBeatPlan(d));
  }

  // 存档：脏档位整格丢掉、正档位读回保留
  const raw = JSON.parse(V.serialize(base));
  raw.beat = { blanch: 9, stir: 'x' };
  let dirtyBeat = 'missing';
  let dirtyOk = false;
  try {
    const back = V.deserialize(JSON.stringify(raw));
    dirtyOk = true;
    dirtyBeat = back && back.beat === undefined ? 'dropped' : 'kept:' + JSON.stringify(back && back.beat);
  } catch (e) {
    dirtyBeat = 'throw:' + (e && e.message ? e.message : String(e));
  }
  const raw2 = JSON.parse(V.serialize(base));
  raw2.beat = { blanch: 2, stir: 1, boil: 2, atDay: 33 };
  const goodBack = V.deserialize(JSON.stringify(raw2));

  // 判别力：如果「缺省」被改成按全 2 算，`plain` 就不再是改动前那四个数
  const flipped = JSON.stringify(withBeat({ blanch: 2, stir: 2, boil: 2, atDay: 1 })) !== JSON.stringify(plain);

  return {
    five,
    plain,
    good: withBeat(goodBeat),
    fail: withBeat(failBeat),
    pass: withBeat(passBeat),
    under: withBeat(underBeat),
    over: withBeat(overBeat),
    grades: { stir, boil, blanch },
    judge: { good: goodBeat, fail: failBeat, under: underBeat, over: overBeat },
    account,
    beat30: { stats: st.beatStats, last: st.beat },
    save: { dirtyOk, dirtyBeat, kept: goodBack && goodBack.beat ? goodBack.beat : null },
    flipped,
  };
}
"""


def runtime_checks(pg, url):
    pg.goto(url, wait_until="load")
    # 等页面把 sim 模块图加载起来（dev 下首次 import 要编译一遍）
    pg.wait_for_timeout(1200)
    r = pg.evaluate(INJECT)
    readings.update(r)

    # a 机器在：五个函数都导出了
    five = r.get("five") or []
    ok("a_machine_exists", len(five) == 5 and all(x == "fn" for x in five), "五个导出：%s" % five)

    # b 三拍都在窗口内 ⇒ 三个 2，且四维比全失败档高
    good = r["good"]
    fail = r["fail"]
    jg = r["judge"]["good"]
    three2 = jg["blanch"] == 2 and jg["stir"] == 2 and jg["boil"] == 2
    ok("b_three_beats_ok", three2 and good["soup"] > fail["soup"] and good["charm"] > fail["charm"],
       "三个 2=%s · 汤 %d>%d · 面子 %d>%d" % (three2, good["soup"], fail["soup"], good["charm"], fail["charm"]))

    # c 煸 <60% ⇒ blanch=0，味分低于及格档；差值写进断言
    #    ⚠ 这个差值是**表的函数**：批 MB35c2（P1084）把 `blanch.missLow.soup` 从 −3 调到 −6，
    #    于是「及格(−1) − 欠火候(−6)」由 2 变 5。改的是数据不是判据：仍然要求
    #    「欠火候必须比及格更差，且差值等于表里两格之差」。
    ju = r["judge"]["under"]
    ok("c_blanch_fail", ju["blanch"] == 0 and r["pass"]["soup"] - r["under"]["soup"] == 5,
       "blanch=%s（side=%s）· 及格汤 %d − 欠火候汤 %d = %d（应为 5：pass −1 对 missLow −6）"
       % (ju["blanch"], ju.get("side", {}).get("blanch"), r["pass"]["soup"], r["under"]["soup"],
          r["pass"]["soup"] - r["under"]["soup"]))

    # d 爆炒窗口 4.99 / 5.0 / 6.0 / 6.01 ⇒ 0 / 1 / 1 / 0
    got = r["grades"]["stir"]
    ok("d_stir_window", got == [0, 1, 1, 0], "4.99/5.0/6.0/6.01 ⇒ %s（应为 [0,1,1,0]）" % got)

    # e 汤温 79 / 80 / 100 / 101 ⇒ 0 / 1 / 1 / 0
    got = r["grades"]["boil"]
    ok("e_boil_temp", got == [0, 1, 1, 0], "79/80/100/101 ⇒ %s（应为 [0,1,1,0]）" % got)

    # f 缺省恒等：`beat` 没有时四维与改动前逐值相同
    plain = r["plain"]
    same = all(plain[k] == OLD_DIMS[k] for k in OLD_DIMS)
    ok("f_default_identity", same,
       "改动前 %s · 现在 %s" % (OLD_DIMS, plain))

    # g 耗时账在数据层，且是本批钉死的常量：一锅 6 碗 6 分钟 ⇒ 1 分钟/碗（不是随手一个数）
    ac = r["account"]
    ok("g_beat_minutes", ac["batch"] == 6 and ac["minutes"] == 6 and ac["total"] == 6 and abs(ac["perBowl"] - 1.0) < 1e-9,
       "一锅 %s 碗 / 一轮 %s 分钟 / 合计 %s / 每碗 %s（接进 stageMinutes 属 MB35b·P1064）"
       % (ac["batch"], ac["minutes"], ac["total"], ac["perBowl"]))

    # h 替身会用、也会犯错：30 天里三态都涨过 + 替身真的接了这条线（源码面）
    #    批 MB35c（P1068）：计数从 good/miss 两格改三态 good/pass/flunk，
    #    `miss` 这个键已经不存在（`stats.get("miss", 0)` 恒 0 会红）——
    #    同一提交内改成「三数各自 > 0 且三数之和 == 30」（总批数写死探针循环的 30）。
    src = read("game/src/sim/standin.probe.ts")
    wired = "standinBeatPlan(s.day)" in src and "settleBeat(s," in src
    stats = r["beat30"]["stats"] or {}
    three = (stats.get("good", 0), stats.get("pass", 0), stats.get("flunk", 0))
    ok("h_standin_uses_it",
       wired and all(v > 0 for v in three) and sum(three) == 30,
       "源码接线=%s · 30 天 good=%s / pass=%s / flunk=%s（和 %s）· 第 30 天 %s"
       % (wired, three[0], three[1], three[2], sum(three),
          json.dumps(r["beat30"]["last"], ensure_ascii=False)))

    # i 脏档位：读回丢字段、不崩；正档位保留
    sv = r["save"]
    kept = sv.get("kept") or {}
    ok("i_dirty_clean", sv["dirtyOk"] and sv["dirtyBeat"] == "dropped" and kept.get("blanch") == 2 and kept.get("atDay") == 33,
       "脏 beat ⇒ %s · 正 beat 读回 %s" % (sv["dirtyBeat"], json.dumps(kept, ensure_ascii=False)))

    # j 判别力：把「缺省」当成全 2 算，f 的读数会变（⇒ f 不是自证）
    fl = r["flipped"]
    ok("j_flip_identity", fl is True, "flipped=%s（把缺省改成按全 2 算，四维立刻不同）" % fl)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://localhost:4249/")
    ap.add_argument("--no-shot", action="store_true", help="不落截图（只跑判据）")
    args = ap.parse_args()

    miss = guard_dev(args.url)
    if miss is not None:
        print("[mb35] 这个探针要 dev server（vite）：取不到 %s" % miss)
        print("[mb35] 起一个：cd game; npx vite --port 4249 --strictPort，再指 --url http://localhost:4249/")
        return 2

    os.makedirs(EVID, exist_ok=True)
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={"width": 1280, "height": 800})
        runtime_checks(pg, args.url)
        if not args.no_shot:
            pg.screenshot(path=os.path.join(EVID, "mb35-page.png"))
        b.close()

    bad = [k for k, v in checks.items() if not v]
    print("\n%d 项 · %d 过 · %d 红" % (len(checks), len(checks) - len(bad), len(bad)))
    if bad:
        print("红：" + ", ".join(bad))
    with io.open(os.path.join(EVID, "probe.json"), "w", encoding="utf-8") as f:
        json.dump({"checks": checks, "detail": detail}, f, ensure_ascii=False, indent=2)
    with io.open(os.path.join(EVID, "readings.json"), "w", encoding="utf-8") as f:
        json.dump(readings, f, ensure_ascii=False, indent=2)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
