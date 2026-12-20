# -*- coding: utf-8 -*-
"""批 P1-2026-12-14 探针（AI 玩家实测 · 副窗1）

判据（全 true 才算过）：

  z_tree_assert      本树与期望分支一致（LAOYOU_EXPECT_BRANCH > cwd 的 git > SKIP 放行）
  p_coarse@<vp>      **量几何的前提**：pointer:coarse 成立 + #phone-dock 的 data-mode（只打印，恒 true）
  z_fzbtn_hit@<vp>   营业期每一枚 .fzbtn 的**矩形中心点** elementFromPoint 必须命中自身
                     （不满足就打印命中的 tag/class 与按钮 rect —— 这是 P1-D09/P1091 的正照）
  m_discriminates    判别力自证：撤掉 `.fzacts` 那条 `position:sticky; bottom:0`
                     （`--right-reserve` 与 `#right` 的 padding-bottom 都不动），
                     576×432 必须至少 1 枚 `.fzbtn` 中心点打不中自己
  g_guide_hidden     landscape 档给 `.guide` 挂 hidden 后计算样式必须是 none（D01：靠
                     `.guide[hidden][hidden]` 抬权重赢过 `html[data-stage=landscape] .guide`）
  g_menu_repaint     拨滑杆后菜单卡数字跟着变（D05：renderMenu 缓存键含门槛分）
  g_contest_closed   非比赛月不渲染「报名（¥0）」（D13）

为什么中心点而不是「撞像素」：P1091 —— 44px 地板在 stage-scale ≤ ~0.37 的档位会顶穿容器，
区块之间重叠 0 px² 也照样点不到；「看得见」和「点得到」是两件事。

用法：
  python -X utf8 tools/gate/mb_p1_probe.py --url http://localhost:4247/ --tag p1
环境变量：
  LAOYOU_EXPECT_BRANCH=play/p1   （不给就从 cwd 的 git 取；再取不到就 SKIP 放行）
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time

from playwright.sync_api import sync_playwright  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import probe_watchdog  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
EVID = os.path.join(ROOT, "game", "data", "evidence", "play-p1-2026-12-14")
UA_IPHONE = ("Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 "
             "(KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1")
UA_ANDROID = ("Mozilla/5.0 (Linux; Android 14; {model}) AppleWebKit/537.36 (KHTML, like Gecko) "
              "Chrome/126.0 Mobile Safari/537.36")

rows = []


def check(key, ok, detail):
    rows.append({"key": key, "ok": bool(ok), "detail": detail})
    print(("  OK  " if ok else "  RED ") + "%s · %s" % (key, detail))
    return bool(ok)


# ---------------- 期望分支三档来源 ----------------
def expect_branch():
    env = (os.environ.get("LAOYOU_EXPECT_BRANCH") or "").strip()
    if env:
        return env, "env"
    try:
        out = subprocess.run(["git", "rev-parse", "--abbrev-ref", "HEAD"], cwd=os.getcwd(),
                             capture_output=True, text=True, timeout=10)
        br = out.stdout.strip()
        if out.returncode == 0 and br and br != "HEAD":
            return br, "git-cwd"
    except Exception:
        pass
    return "", "unknown"


def tree_assert():
    want, src = expect_branch()
    if src == "unknown":
        print("  SKIP z_tree_assert · 拿不到期望分支（env 没设、cwd 不是 git 仓库）——放行")
        return check("z_tree_assert", True, "SKIP（unknown，老包/裸目录复跑）")
    got = ""
    try:
        out = subprocess.run(["git", "rev-parse", "--abbrev-ref", "HEAD"], cwd=HERE,
                             capture_output=True, text=True, timeout=10)
        got = out.stdout.strip()
    except Exception:
        got = ""
    ok = got == want
    return check("z_tree_assert", ok, "期望 %s（%s） / 实到 %s —— %s"
                 % (want, src, got or "?", "对上" if ok else "对不上"))


# ---------------- 页面动作 ----------------
def click_text(pg, text, timeout=1500):
    try:
        h = pg.get_by_text(text, exact=False).first
        if h.count() and h.is_visible():
            h.click(timeout=timeout)
            return True
    except Exception:
        pass
    return False


def boot(pg, url):
    pg.goto(url, wait_until="load")
    pg.wait_for_timeout(700)
    # 开张：**先选铺面**（不选的话「开张营业」是禁用的，新手就是卡在这里）
    for shop in ("街边摊", "巷内小店", "临街铺面"):
        if click_text(pg, shop):
            pg.wait_for_timeout(300)
            break
    # 再点「开张营业」
    for _ in range(6):
        if click_text(pg, "开张营业"):
            pg.wait_for_timeout(500)
            break
        pg.wait_for_timeout(300)
    # 开场引导：能点「下一步」就点掉（不合格也不拦）
    for _ in range(8):
        if not click_text(pg, "下一步"):
            break
        pg.wait_for_timeout(200)
    # 进营业：药丸文字「开门营业」
    for _ in range(10):
        try:
            pg.eval_on_selector("[data-openpill]", "e => e.click()")
            pg.wait_for_timeout(500)
            break
        except Exception:
            pg.wait_for_timeout(300)


def close_event(pg):
    """选择型事件弹窗会暂停时钟 —— 点选项，不点「关闭」。"""
    try:
        if pg.eval_on_selector(".eventmodal", "e => e && getComputedStyle(e).display !== 'none'"):
            pg.eval_on_selector(".eventchoices button", "e => e && e.click()")
            pg.wait_for_timeout(400)
            return True
    except Exception:
        pass
    return False


def hit_test(pg):
    return json.loads(pg.evaluate("""() => {
      const out = [];
      document.querySelectorAll('.fzbtn').forEach((btn) => {
        const r = btn.getBoundingClientRect();
        const cx = r.left + r.width / 2, cy = r.top + r.height / 2;
        const hit = document.elementFromPoint(cx, cy);
        const own = !!hit && (hit === btn || btn.contains(hit));
        out.push({label: (btn.textContent || '').trim().slice(0, 12),
                  rect: [Math.round(r.left), Math.round(r.top), Math.round(r.width), Math.round(r.height)],
                  hitTag: hit ? hit.tagName.toLowerCase() : '(null)',
                  hitCls: hit ? String(hit.className || '').slice(0, 40) : '',
                  own});
      });
      return JSON.stringify(out);
    }"""))


def hide_bar(pg):
    """收起/展开底下那条手机操作栏。返回操作后 data-mode（取不到就给空串）。"""
    try:
        if pg.eval_on_selector_all("[data-dock-toggle]", "e => e.length"):
            pg.eval_on_selector("[data-dock-toggle]", "e => e.click()")
            pg.wait_for_timeout(450)
    except Exception:
        pass
    try:
        return pg.eval_on_selector("#phone-dock", "e => e.getAttribute('data-mode') || ''")
    except Exception:
        return ""


def coarse_readout(pg):
    coarse = pg.evaluate("() => matchMedia('(pointer:coarse)').matches")
    mode = ""
    try:
        mode = pg.eval_on_selector("#phone-dock", "e => e.getAttribute('data-mode') || ''")
    except Exception:
        mode = "(no #phone-dock)"
    return coarse, mode


def new_page(b, w, h, ua, dsf=2.0):
    ctx = b.new_context(viewport={"width": w, "height": h}, device_scale_factor=dsf,
                        is_mobile=True, has_touch=True, user_agent=ua)
    pg = ctx.new_page()
    pg.on("pageerror", lambda e: print("  [pageerror]", e))
    return ctx, pg


# ---------------- 主机 ----------------
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://localhost:4247/")
    ap.add_argument("--tag", default="p1")
    args = ap.parse_args()
    probe_watchdog.arm("mb_p1")
    os.makedirs(EVID, exist_ok=True)

    tree_assert()

    with sync_playwright() as p:
        b = p.chromium.launch()

        # ---- 档位 1/3：667×375 收起 + 展开（P1-D09 的正照档）----
        ctx, pg = new_page(b, 667, 375, UA_IPHONE)
        boot(pg, args.url)
        coarse, mode = coarse_readout(pg)
        check("p_coarse@667", True, "pointer:coarse=%s · #phone-dock data-mode=%s（前提读数，恒 true）"
              % (coarse, mode or "?"))
        hits = hit_test(pg)
        bad = [h for h in hits if not h["own"]]
        pg.screenshot(path=os.path.join(EVID, "%s-667-collapsed.png" % args.tag))
        check("z_fzbtn_hit@667", len(hits) > 0 and not bad,
              "按钮 %d 枚 · 中心点未命中 %d 枚%s" % (len(hits), len(bad),
                                            "：%s" % json.dumps(bad, ensure_ascii=False) if bad else ""))
        mode2 = hide_bar(pg)
        hits2 = hit_test(pg)
        bad2 = [h for h in hits2 if not h["own"]]
        pg.screenshot(path=os.path.join(EVID, "%s-667-dock.png" % args.tag))
        check("z_fzbtn_hit@667x", len(hits2) > 0 and not bad2,
              "点过 [data-dock-toggle] 后 data-mode=%s · 按钮 %d 枚 · 未命中 %d 枚%s"
              % (mode2 or "?", len(hits2), len(bad2),
                 "：%s" % json.dumps(bad2, ensure_ascii=False) if bad2 else ""))
        ctx.close()

        # ---- 档位 2/3：576×432（scale 最小的档，改前必红）----
        ctx, pg = new_page(b, 576, 432, UA_IPHONE)
        boot(pg, args.url)
        coarse, mode = coarse_readout(pg)
        check("p_coarse@576", True, "pointer:coarse=%s · #phone-dock data-mode=%s" % (coarse, mode or "?"))
        hits = hit_test(pg)
        bad = [h for h in hits if not h["own"]]
        pg.screenshot(path=os.path.join(EVID, "%s-576.png" % args.tag))
        check("z_fzbtn_hit@576", len(hits) > 0 and not bad,
              "按钮 %d 枚 · 中心点未命中 %d 枚%s" % (len(hits), len(bad),
                                            "：%s" % json.dumps(bad, ensure_ascii=False) if bad else ""))

        # 判别力：两条都在才算过 —— ①`#right` 用 padding-bottom 让出底栏那 100 舞台像素
        #   （`--right-reserve` 的值被 mb23/mb24 钉死，只能在这里让），②`.fzacts` 粘在滚动框底部。
        #   `d09-experiments.json` 五种写法里：只让空间不 sticky ⇒ 红；只 sticky 不让空间 ⇒
        #   命中自身但按钮 rect 落在 `#right` 框外（inRightBox=false）。这里撤掉 sticky 作读数。
        try:
            pg.evaluate("""() => {
              const s = document.createElement('style');
              s.id = '__discriminate';
              s.textContent = '#right > .frenzy > .fzacts { position: static !important; }';
              document.head.appendChild(s);
            }""")
            pg.wait_for_timeout(300)
            old = hit_test(pg)
            old_bad = [h for h in old if not h["own"]]
            pg.screenshot(path=os.path.join(EVID, "%s-576-no-sticky.png" % args.tag))
            check("m_discriminates", len(old_bad) > 0,
                  "撤掉 .fzacts sticky（让位空间不动）⇒ 未命中 %d/%d 枚%s（必须 >0）"
                  % (len(old_bad), len(old), "：" + json.dumps(old_bad[:1], ensure_ascii=False) if old_bad else ""))
        finally:
            pg.evaluate("() => { const e = document.getElementById('__discriminate'); if (e) e.remove(); }")
            pg.wait_for_timeout(200)

        # ---- 本批三条修复的回读（同页）----
        try:
            disp = pg.eval_on_selector(".guide", "e => e ? getComputedStyle(e).display : '(no .guide)'")
            hidden = pg.eval_on_selector(".guide", "e => e ? e.hasAttribute('hidden') : false")
        except Exception:
            disp, hidden = "?", False
        # D01 的正照：把 `hidden` 真的挂上去，量计算样式。
        # 原先这一条是「页面此刻正好 visible 就放行」，等于恒绿 —— 这里改成主动制造 red 条件：
        # 先把舞台切到 landscape（就是当年被 (0,2,1) 压过的那一档），再给 .guide 挂 hidden。
        try:
            forced = pg.evaluate("""() => {
              const el = document.querySelector('.guide'); if (!el) return null;
              const old = document.documentElement.dataset.stage;
              document.documentElement.dataset.stage = 'landscape';
              el.hidden = true;
              const disp = getComputedStyle(el).display;
              el.hidden = false;
              if (old === undefined) delete document.documentElement.dataset.stage;
              else document.documentElement.dataset.stage = old;
              return disp; }""")
        except Exception:
            forced = "?"
        check("g_guide_hidden", forced == "none",
              "landscape 档给 .guide 挂 hidden 后 display=%s（必须 none；"
              "修法是 `.guide[hidden][hidden]` 把权重抬到 (0,3,0)，不用 !important）" % forced)

        try:
            ev = pg.eval_on_selector_all(".eventmodal", "e => e.length")
            if ev:
                close_event(pg)
        except Exception:
            pass

        # 比赛页：非比赛月不许再给「报名（¥0）」按钮（D13）
        # 页签是 `[data-tab]` 按钮，按文字点不进去（采集器坑，不是产品缺陷）
        try:
            pg.eval_on_selector('[data-tab="contest"]', "e => e.click()")
        except Exception:
            click_text(pg, "比赛")
        pg.wait_for_timeout(500)
        closed = pg.evaluate("""() => {
          const t = document.body.innerText;
          const hasSignup = /报名（/.test(t) || /报名\\(/.test(t);
          const hasClosed = !!document.querySelector('[data-contest-closed]');
          return {hasSignup, hasClosed};
        }""")
        check("g_contest_closed", (not closed.get("hasSignup")) and bool(closed.get("hasClosed")),
              "比赛页 报名按钮=%s · 无赛事说明=%s（非比赛月两者必须 否/是）"
              % (closed.get("hasSignup"), closed.get("hasClosed")))
        ctx.close()

        # ---- 档位 3/3：393×844 竖屏对照组（不挂底栏，必须也绿）----
        ctx, pg = new_page(b, 393, 844, UA_IPHONE, dsf=3.0)
        boot(pg, args.url)
        coarse, mode = coarse_readout(pg)
        check("p_coarse@393", True, "pointer:coarse=%s · #phone-dock data-mode=%s（对照组）" % (coarse, mode or "?"))
        # MB78′（2026-12-20）起：手机竖屏把 候餐/热卖/动作按钮 收进「一行摘要 → 叠层」，
        # 三枚 .fzbtn 默认不挂。先点开摘要入口 [data-right-more]，再量三枚按钮中心点命中——
        # 判据原样保留（营业期每一枚都要点得到自己），只换打开方式；量完 Esc 收回。
        try:
            if not pg.eval_on_selector_all(".fzbtn", "es => es.some(e => e.getBoundingClientRect().width > 0)"):
                pg.eval_on_selector("[data-right-more]", "e => e && e.click()")
                pg.wait_for_timeout(450)
        except Exception as e:
            print("  [mb_p1] open right overlay:", e)
        hits = hit_test(pg)
        bad = [h for h in hits if not h["own"]]
        pg.screenshot(path=os.path.join(EVID, "%s-393.png" % args.tag))
        check("z_fzbtn_hit@393", len(hits) > 0 and not bad,
              "按钮 %d 枚 · 中心点未命中 %d 枚%s" % (len(hits), len(bad),
                                            "：%s" % json.dumps(bad, ensure_ascii=False) if bad else ""))
        ctx.close()
        b.close()

    ok = sum(1 for r in rows if r["ok"])
    print("\n%d 项 · %d 过 · %d 红" % (len(rows), ok, len(rows) - ok))
    out = os.path.join(EVID, "probe-%s.json" % args.tag)
    with open(out, "w", encoding="utf-8") as f:
        json.dump({"url": args.url, "tag": args.tag, "rows": rows}, f, ensure_ascii=False, indent=2)
    print("证据：%s" % out)
    return 0 if ok == len(rows) else 1


if __name__ == "__main__":
    sys.exit(main())
