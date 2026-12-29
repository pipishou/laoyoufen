# -*- coding: utf-8 -*-
"""
MB104′ · P1445 spike：classic 无「今日牌」真实数据源 —— 真界面只读核实

做什么（全程只读，不改存档/不写 localStorage/不碰 sim）：
  1. Chromium 打开 http://localhost:4268/?mode=classic&seed=11（vite preview，MB103 构建）
  2. 选铺面「alley」→ 点店名 chip → 点「开张营业」→ 进入 classic prep（从 window.__laoyou.state 读回快照）
  3. 在 prep 上调一次 classicTodayCards（期望：空 + 原因）
  4. 点 [data-openpill]「● 开门营业」→ phase 变 open → 读回快照
  5. 把 open 快照交给 Node（Vite SSR 内存加载 src/ui/classicCards.ts，不 build、不落文件）
     调 classicTodayCards / classicDeckRows，并核对：
       - 两次调用一致（纯性）
       - 调用前后 state 序列化不变
       - 每张 available/lockText 与 flow/cards.ts 的 cardAvailable/cardLockText 一致
       - baseOk 的三个条件在 classic open 下是否成立
  6. 把全部结果打到 stdout（cards-decision.md 的记录来源）

用法：
  cd D:\\项目\\REA\\REA\\重构\\老友粉店
  python -X utf8 runs/W0-mb104/cards-spike.py
依赖：python playwright（chromium）、node 24、game/ 下 vite（createServer → ssrLoadModule）。
不新增/不修改其它文件；不 build、不 commit。
"""
import json
import subprocess
import sys

from playwright.sync_api import sync_playwright

URL = "http://localhost:4268/?mode=classic&seed=11"
GAME_DIR = r"D:\项目\REA\REA\重构\老友粉店\game"

# Node 侧：内存里用 Vite 的 SSR 加载器读 TS 源（不打包、不写盘），把快照喂给 classicTodayCards。
NODE_PROBE = r"""
import { createServer } from "vite";

const chunks = [];
for await (const c of process.stdin) chunks.push(c);
const state = JSON.parse(Buffer.concat(chunks).toString("utf8"));

const srv = await createServer({
  server: { middlewareMode: true },
  appType: "custom",
  logLevel: "error",
  optimizeDeps: { noDiscovery: true },
});
let out;
try {
  const mod = await srv.ssrLoadModule("/src/ui/classicCards.ts");
  const flow = await srv.ssrLoadModule("/src/flow/cards.ts");
  const before = JSON.stringify(state);
  const r1 = mod.classicTodayCards(state);
  const r2 = mod.classicTodayCards(state);
  const rows = mod.classicDeckRows(state);
  const after = JSON.stringify(state);
  out = {
    phase: state.phase,
    ok: r1.ok,
    source: r1.source,
    reason: r1.reason,
    cards: r1.cards,
    twiceEqual: JSON.stringify(r1) === JSON.stringify(r2),
    stateUnchanged: before === after,
    guards: {
      hasMenu: !!state.menu,
      finished: state.finished,
      hasDayReport: !!state.dayReport,
      phase: state.phase,
      baseOk: !!state.menu && !state.finished && !state.dayReport && state.phase !== "setup",
    },
    flowCheck: r1.cards.map((c) => ({
      id: c.id,
      availableMatches: c.available === flow.cardAvailable(state, c.id),
      lockTextMatches: c.lockText === flow.cardLockText(state, c.id),
    })),
    deckTotal: rows.length,
    deckAvailable: rows.filter((r) => r.available).length,
    deckRows: rows,
  };
} catch (e) {
  out = { fatal: String((e && e.stack) || e) };
} finally {
  await srv.close();
}
process.stdout.write("@@MB104@@" + JSON.stringify(out) + "\n");
"""


def node_classic_cards(state: dict) -> dict:
    """把真实 state 快照交给 Node（Vite SSR 读 src/ui/classicCards.ts），返回适配器结果。"""
    proc = subprocess.run(
        ["node", "--input-type=module", "-e", NODE_PROBE],
        cwd=GAME_DIR,
        input=json.dumps(state, ensure_ascii=False),
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=180,
    )
    if proc.returncode != 0:
        return {"fatal": f"node exit {proc.returncode}", "stderr": (proc.stderr or "")[-2000:]}
    for line in (proc.stdout or "").splitlines():
        if line.startswith("@@MB104@@"):
            return json.loads(line[len("@@MB104@@"):])
    return {"fatal": "node 没有输出 @@MB104@@", "stdout": (proc.stdout or "")[-1000:], "stderr": (proc.stderr or "")[-1000:]}


def snapshot(pg) -> dict:
    """只读取一份 window.__laoyou.state 的 JSON 快照（不写回、不调用任何 action）。"""
    return pg.evaluate("() => JSON.parse(JSON.stringify(window.__laoyou.state))")


def main() -> int:
    report: dict = {"url": URL, "steps": []}
    page_errors = []
    console_errors = []

    with sync_playwright() as pw:
        br = pw.chromium.launch(headless=True)
        ctx = br.new_context(viewport={"width": 1440, "height": 900})
        pg = ctx.new_page()
        pg.on("pageerror", lambda e: page_errors.append(str(e)))
        pg.on("console", lambda m: console_errors.append(m.text) if m.type == "error" else None)

        pg.goto(URL, wait_until="load", timeout=45000)
        pg.wait_for_selector(".sitecard", timeout=30000)
        pg.locator('[data-site="alley"]').click()
        pg.wait_for_selector("[data-chips] .chip", timeout=10000)
        pg.locator("[data-chips] .chip").first.click()
        pg.wait_for_function(
            "() => { const b = document.querySelector('[data-open]'); return !!b && !b.disabled; }",
            timeout=15000,
        )
        pg.locator("[data-open]").click()
        pg.wait_for_function("() => !document.querySelector('.sitecard')", timeout=15000)
        pg.wait_for_timeout(700)

        build = pg.evaluate("() => window.__laoyou && window.__laoyou.build ? window.__laoyou.build : null")
        report["build"] = build

        # ---- ① 开张营业 → classic prep ----
        prep_state = snapshot(pg)
        report["prep_state"] = {
            "phase": prep_state.get("phase"),
            "day": prep_state.get("day"),
            "site": prep_state.get("site"),
            "shopName": prep_state.get("shopName"),
            "finished": prep_state.get("finished"),
            "dayReport": prep_state.get("dayReport") is not None,
            "cash": prep_state.get("cash"),
            "hasMenu": bool(prep_state.get("menu")),
        }
        report["prep_result"] = node_classic_cards(prep_state)
        pill_text_prep = pg.evaluate(
            "() => { const b = document.querySelector('[data-openpill]'); return b ? b.textContent : null; }"
        )
        report["prep_openpill_text"] = pill_text_prep

        # ---- ② 点「● 开门营业」→ phase open ----
        pg.wait_for_function(
            "() => { const b = document.querySelector('[data-openpill]');"
            " return !!b && !b.disabled && b.getBoundingClientRect().width > 0; }",
            timeout=15000,
        )
        pg.locator("[data-openpill]").first.click()
        pg.wait_for_function("() => window.__laoyou && window.__laoyou.state.phase === 'open'", timeout=15000)
        pg.wait_for_timeout(700)

        open_state = snapshot(pg)
        report["open_state"] = {
            "phase": open_state.get("phase"),
            "day": open_state.get("day"),
            "site": open_state.get("site"),
            "shopName": open_state.get("shopName"),
            "finished": open_state.get("finished"),
            "dayReport": open_state.get("dayReport") is not None,
            "cash": open_state.get("cash"),
            "hasMenu": bool(open_state.get("menu")),
            "hudOpen": pg.evaluate("() => document.documentElement.dataset.hudOpen || null"),
            "openpillText": pg.evaluate(
                "() => { const b = document.querySelector('[data-openpill]'); return b ? b.textContent : null; }"
            ),
        }
        report["open_result"] = node_classic_cards(open_state)

        # 打开 HUD 后 DOM 上有没有任何「今日牌」痕迹（只读核实 classic 路线现状）
        report["classic_dom_today_cards"] = pg.evaluate(
            """() => {
              const txt = (document.querySelector('#hud') || document.body).innerText || '';
              const hits = ['今日牌', '今日手牌', '照常开门', '酸笋发酵拨到 60'];
              return hits.filter((k) => txt.includes(k));
            }"""
        )

        report["page_errors"] = page_errors
        report["console_errors"] = console_errors
        br.close()

    print(json.dumps(report, ensure_ascii=False, indent=1))

    ok_open = report["open_result"].get("ok") is True
    ok_checks = (
        report["open_result"].get("twiceEqual") is True
        and report["open_result"].get("stateUnchanged") is True
        and all(c.get("availableMatches") and c.get("lockTextMatches") for c in report["open_result"].get("flowCheck", []))
    )
    summary = {
        "prep_phase": report["prep_state"]["phase"],
        "prep_ok": report["prep_result"].get("ok"),
        "open_phase": report["open_state"]["phase"],
        "open_ok": ok_open,
        "open_cards": [c.get("id") for c in report["open_result"].get("cards", [])],
        "open_cards_all_available": all(c.get("available") for c in report["open_result"].get("cards", [])),
        "open_checks_pure_and_consistent": ok_checks,
        "classic_dom_today_cards_hits": report["classic_dom_today_cards"],
        "page_errors": len(page_errors),
    }
    print("\n===SUMMARY===")
    print(json.dumps(summary, ensure_ascii=False))
    return 0 if (ok_open and ok_checks and report["prep_result"].get("ok") is False) else 1


if __name__ == "__main__":
    sys.exit(main())
