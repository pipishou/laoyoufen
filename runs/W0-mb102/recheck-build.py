# -*- coding: utf-8 -*-
"""Merge recheck-part-*.json -> recheck-after.json + recheck-after.md (UTF-8)."""
import json, sys, io, datetime
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
OUT = Path(r"D:\项目\REA\REA\重构\老友粉店\runs\W0-mb102")
D = json.loads((OUT / "recheck-part-desktop.json").read_text(encoding="utf-8"))
L = json.loads((OUT / "recheck-part-landscape.json").read_text(encoding="utf-8"))
P = json.loads((OUT / "recheck-part-portrait.json").read_text(encoding="utf-8"))
Y = json.loads((OUT / "recheck-part-daily.json").read_text(encoding="utf-8"))
NOW = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")


def lum(c):
    f = lambda v: v / 255 / 12.92 if v / 255 <= 0.03928 else ((v / 255 + 0.055) / 1.055) ** 2.4
    return 0.2126 * f(c[0]) + 0.7152 * f(c[1]) + 0.0722 * f(c[2])


def contrast(a, b):
    la, lb = lum(a), lum(b)
    hi, lo = max(la, lb), min(la, lb)
    return round((hi + 0.05) / (lo + 0.05), 2)


def blend(fg, bg, op):
    return tuple(op * f + (1 - op) * b for f, b in zip(fg, bg))


def eff_contrast(fg_rgb, bg_rgb, backdrop_rgb, op=1.0):
    """group opacity: text and its group-bg both composited over backdrop."""
    t = blend(fg_rgb, backdrop_rgb, op)
    b = blend(bg_rgb, backdrop_rgb, op)
    return contrast(t, b)


INK = (23, 24, 32); INK2 = (38, 48, 60); BROWN = (122, 74, 54); PAPER = (251, 240, 205); PAPER2 = (244, 228, 188); CREAM = (255, 248, 230)

eff = {
    "tcard_locked(desc)": eff_contrast(BROWN, PAPER, PAPER, 0.75),
    "mcell_lock_text(desc)": eff_contrast(BROWN, PAPER2, PAPER, 0.7),
    "nrow2_nbody(desc)": eff_contrast(INK2, PAPER, PAPER, 0.85),
    "sechint(desc)": contrast((215, 197, 159), PAPER),
    "tcard_locked_ignore_op": contrast(BROWN, PAPER),
    "mcell_mlock_ignore_op": contrast(BROWN, PAPER2),
}

pan = D["panes"]
rep = pan["ledger"]["items"][".report"][0]
resting = pan["staff"]["items"][".lrow.resting"][0]
beat_off = pan["recipe"]["items"][".beatbtn.off"]
sel = lambda pane, key, idx=0: pan[pane]["items"][key][idx]

def short(it):
    return {k: it[k] for k in ("path", "text", "color", "effBg", "contrast", "opacity", "borderBottom", "borderTop", "boxShadow", "fontSize", "disabled") if k in it}

screens = sorted(p.name for p in OUT.glob("recheck-*.png"))

# ---------------- summary object ----------------
summary = {
    "meta": {
        "title": "MB102′ classic-v5-deep.css 集成后复测（只读）",
        "at": NOW,
        "preview": "http://localhost:4266/?mode=classic&seed=11（dist 17:11:28，含 classic-v5-deep.css / classic-v5-portrait.css）",
        "tool": "Playwright Chromium headless；桌面 1440×900 dsf1；横屏 844×390 dsf2 is_mobile；竖屏/daily 390×844 dsf2 is_mobile",
        "readonly": "未改产品文件、未 build、未 commit",
        "note_build": "live build 的 recipe 面板不含 [data-recipe-sub]/[data-rsubpane]（工作树 recipe.ts 有、dist 无）；beat 控件直接渲染在 recipe 面板，本报告以 live DOM 为准",
    },
    "desktop_1440x900": {
        "skin": D["skin"], "guide_dismissed": D["guide_dismissed"],
        "tabs_opened": [t["tab"] for t in D["tabs"] if t["vis"]],
        "inject": D["inject"], "report_shown_after_inject": D["ledger_after_inject_has_report"],
        "pageerrors": D["pageerrors"],
        "D1_old_sand_borders": {
            "verdict": "STILL_GAP",
            "recipe_lrow": {"count": pan["recipe"]["counts"][".lrow"], "borderBottom": pan["recipe"]["items"][".lrow"][0]["borderBottom"]},
            "staff_lrow": {"count": pan["staff_before"]["counts"][".lrow"], "borderBottom": sel("staff_before", ".lrow")["borderBottom"]},
            "staff_empty2": {"count": pan["staff_before"]["counts"][".empty2"], "borderBottom": sel("staff_before", ".empty2")["borderBottom"]},
            "shop_lrow": {"count": pan["shop"]["counts"][".lrow"], "borderBottom": sel("shop", ".lrow")["borderBottom"]},
            "shop_empty2": {"count": pan["shop"]["counts"][".empty2"], "borderBottom": sel("shop", ".empty2")["borderBottom"]},
            "contest_lrow": {"count": pan["contest"]["counts"][".lrow"], "borderBottom": sel("contest", ".lrow")["borderBottom"]},
            "contest_empty2": {"count": pan["contest"]["counts"][".empty2"], "borderBottom": sel("contest", ".empty2")["borderBottom"]},
            "ledger_before_lrow": {"count": pan["ledger_before"]["counts"][".lrow"], "borderBottom": sel("ledger_before", ".lrow")["borderBottom"]},
            "ledger_before_empty2": {"count": pan["ledger_before"]["counts"][".empty2"], "borderBottom": sel("ledger_before", ".empty2")["borderBottom"]},
            "ledger_after_lrow": {"count": pan["ledger"]["counts"][".lrow"], "borderBottom": sel("ledger", ".lrow")["borderBottom"]},
            "staff_after_lrow": {"count": pan["staff"]["counts"][".lrow"], "borderBottom": sel("staff", ".lrow")["borderBottom"]},
            "collection_nrow2_locked": {"count": pan["collection"]["counts"][".nrow2.locked"], "borderBottom": sel("collection", ".nrow2")["borderBottom"]},
            "collection_mpage": {"count": pan["collection"]["counts"][".mpage"], "borderTop": sel("collection", ".mpage")["borderTop"]},
            "collection_tcard_border": sel("collection", ".tcard")["borderTop"],
        },
        "D2_report": {"verdict": "FIXED_V5", "selector": ".report", "count": pan["ledger"]["counts"][".report"], **short(rep),
                      "rt": short(pan["ledger"]["items"][".report .rt"][0]),
                      "rline": short(pan["ledger"]["items"][".report .rline"][0]),
                      "widebtn": short(pan["ledger"]["items"][".report .widebtn"][0]),
                      "expected": "bg #fff8e6 rgb(255,248,230); border 3px solid #171820 rgb(23,24,32); shadow rgb(53,34,36) 4px 4px 0px 0px",
                      "how": "window.__laoyou.state.pendingReport 注入 + refresh（账本无月份切换子按钮；ledger_buttons_before=[]）"},
        "D3_staff_resting": {"verdict": "FIXED_V5_bg (border 仍 old sand → D1)", "selector": ".lrow.resting", "count": pan["staff"]["counts"][".lrow.resting"], **short(resting)},
        "D4_sand_as_text": {
            "tgname": {"verdict": "FIXED", "counts": {"contest": pan["contest"]["counts"][".tgname"], "collection": pan["collection"]["counts"][".tgname"]}, "contest": short(sel("contest", ".tgname")), "collection": short(sel("collection", ".tgname"))},
            "tcard_locked": {"verdict": "COLOR_OK_BUT_OPACITY", "count": pan["collection"]["counts"][".tcard"], "item": short(sel("collection", ".tcard")), "eff_contrast_with_opacity": eff["tcard_locked(desc)"]},
            "tcard_on": short(sel("collection", ".tcard.on")),
            "mcell_lock": {"verdict": "COLOR_OK_BUT_OPACITY", "count": pan["collection"]["counts"][".mcell.lock"], "cell": short(sel("collection", ".mcell.lock")), "b": short(sel("collection", ".mcell.lock b")), "mlock": short(sel("collection", ".mcell.lock .mlock")), "eff_contrast_with_opacity": eff["mcell_lock_text(desc)"]},
            "trow2_twhat": {"verdict": "FIXED", "count": pan["collection"]["counts"][".trow2 .twhat"], "item": short(sel("collection", ".trow2 .twhat"))},
            "cchip": {"verdict": "FIXED", "count": pan["collection"]["counts"][".cchip"], "cchip_on_count": pan["collection"]["counts"][".cchip.on"], "item": short(sel("collection", ".cchip"))},
            "nrow2_locked": {"ntitle": short(sel("collection", ".nrow2.locked .ntitle")), "nbody": short(sel("collection", ".nrow2.locked .nbody")), "nbody_eff_contrast": eff["nrow2_nbody(desc)"]},
            "mgist": short(sel("collection", ".mpage .mgist")),
            "mbody": short(sel("collection", ".mpage .mbody")),
            "extra_sechint": {"verdict": "LOW_CONTRAST_REMNANT", "items": [short(x) for x in (pan["recipe"].get("sandText", []) + pan["collection"].get("sandText", []))], "contrast": eff["sechint(desc)"]},
        },
        "D5_shopmap_shadow": {"verdict": "STILL_PRESENT_RECORD_ONLY", **short(sel("shop", ".shopmap")), "sm_sample": short(sel("shop", ".shopmap .sm"))},
        "D6_lmeta": {"verdict": "FIXED", "count": pan["shop"]["counts"]['.lmeta[style*="color"]'], "inline_styles": D["shop_quote_inline_styles"], "items": [short(x) for x in pan["shop"]["items"]['.lmeta[style*="color"]'][:2]]},
        "D7_beatbtn_off": {"verdict": "FIXED_V5", "count": pan["recipe"]["counts"][".beatbtn.off"], "items": [short(x) for x in beat_off], "on_item": short(sel("recipe", ".beatbtn")),
                           "note": "disabled=true；无 [data-recipe-sub]；beat 控件在 recipe 面板直接可见"},
        "D8_ptree_pc_shadow": {"verdict": "STILL_D9C7A0_RECORD_ONLY", "ptree_cells": D["perk_pc"]["total"], "blk": D["perk_pc"]["blkCount"], "blk_sample": short(D["perk_pc"]["blk"][0]), "on_sample": D["perk_pc"]["on"], "can_sample": D["perk_pc"]["can"],
                               "shadows": pan["perk"]["shadows"]},
    },
    "portrait_landscape_844x390": {
        "skin": L["skin"], "body_class": L["body_class"],
        "dock_before": L["dock_before"], "dock_after": L["dock_after"],
        "dock_tabs": [{"tab": t["tab"], "text": t["text"], "right": t["right"], "bottom": t["bottom"]} for t in L["dock_tabs"]],
        "dock_has_perk": any(t["tab"] == "perk" for t in L["dock_tabs"]),
        "modal_open_measure": L["modal_open_measure"],
        "tab_clicks": {k: {"exists": v.get("exists"), "hit": v.get("hit"), "after": v.get("after")} for k, v in L["tab_clicks"].items()},
        "perk_ptree": L["perk_ptree"],
        "pageerrors": L["pageerrors"],
    },
    "portrait_390x844_classic_baseline": {
        "skin": P["skin"], "dims": P["dims"], "portrait_media": P["portrait_media"],
        "portrait_hits": P["portrait_hits"], "portrait_hits_modal": P["portrait_hits_modal"],
        "collection_baseline": P["collection_baseline"], "pageerrors": P["pageerrors"],
    },
    "daily_390x844": Y,
    "uncovered": [
        ".cchip.on 当前状态 0 个（无选中 chip）未实测其 V5 值",
        ".mpage .mread 当前状态 0 个（无已读手册条目）未实测",
        "账本月报为状态注入（pendingReport）触发，未走自然月底结算流程",
        "横屏 dock 只暴露 6 个入口（无手艺/perk）；perk 只能经 .mtabs 进入（本次经 dock→recipe→.mtabs→perk 实测可达）",
        "竖屏 P1–P4 由另一子智能体处理；本报告只记基线，不给结论",
        "D2/D3/D7 之外，其余 pane（配方/员工/店铺/比赛）中只抽了与 D1–D8 对应选择器，未逐元素普查全部旧色",
    ],
    "screenshots": screens,
}
(OUT / "recheck-after.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")

# ---------------- markdown ----------------
def cs(it):
    return f"`{it['color']}` on `{it['effBg']}` = **{it['contrast']}:1**"

md = []
A = md.append
A("# MB102′ · classic-v5-deep.css 集成后复测（只读）\n")
A(f"- 时间：{NOW}　|　preview：`http://localhost:4266/?mode=classic&seed=11`（dist 17:11:28；含 classic-v5-deep.css / classic-v5-portrait.css）")
A("- 工具：Playwright Chromium headless；桌面 1440×900 dsf1；横屏 844×390 dsf2 is_mobile；竖屏 / daily 390×844 dsf2 is_mobile")
A("- 边界：只写 `runs/W0-mb102/recheck-*`；未改产品文件、未 build、未 commit。上次审计截图仅作旧基线，本报告全部数字来自当前 preview。")
A("- ⚠ live build 的 recipe 面板**没有** `[data-recipe-sub]`/`[data-rsubpane]`（工作树 recipe.ts 有、dist 无）：beat 控件直接渲染在 recipe 面板，报告以 live DOM 为准。\n")

A("## 一句话结论\n")
A("deep CSS 的**核心 V5 项已生效**（D2 报告卡、D3 resting 行底色、D4 四维/图鉴文字色、D6 lmeta、D7 禁用火候按钮）；**D1 旧沙色点线/边框仍在多个 pane**（`.lrow`、`.empty2`、`.nrow2.locked`、`.mpage`、`.tcard` 边框），D5 `.shopmap` 与 D8 手艺树 `#d9c7a0` 阴影按要求只记录。手机横屏 `.modalbox` 在屏内、`.mtabs` 7 键均可点不溢出；daily 未命中任何 deep 规则。\n")

A("## 1. 桌面 1440×900 classic（开张后七页签均打开：配方 / 员工 / 店铺 / 手艺 / 比赛 / 图鉴 / 账本）\n")
A("| 项 | 选择器 | 实测 computed（当前 preview） | 是否仍缺口 | 截图 |")
A("|---|---|---|---|---|")
A(f"| D1 | `.lrow`（配方） | border-bottom `1px dotted rgba(195,173,132,0.75)` ×3 | **是** | recheck-desktop-recipe.png |")
A(f"| D1 | `.lrow`（员工，雇前） | border-bottom `1px dotted rgb(201,162,107)` ×3 | **是** | recheck-desktop-staff-before.png |")
A(f"| D1 | `.empty2`（员工） | border-bottom `1px dotted rgb(201,162,107)` ×1 | **是** | recheck-desktop-staff-before.png |")
A(f"| D1 | `.lrow`（店铺） | border-bottom `1px dotted rgb(201,162,107)` ×158 | **是** | recheck-desktop-shop-map.png |")
A(f"| D1 | `.empty2`（店铺） | border-bottom `1px dotted rgb(201,162,107)` ×1 | **是** | — |")
A(f"| D1 | `.lrow`（比赛） | border-bottom `1px dotted rgb(201,162,107)` ×35 | **是** | recheck-desktop-contest.png |")
A(f"| D1 | `.empty2`（比赛） | border-bottom `1px dotted rgb(201,162,107)` ×1 | **是** | — |")
A(f"| D1 | `.lrow.compact`（账本，注入前/后） | border-bottom `1px dotted rgb(201,162,107)` ×1 / ×8 | **是** | recheck-desktop-ledger-before.png / -months.png |")
A(f"| D1 | `.empty2`（账本） | border-bottom `1px dotted rgb(201,162,107)` ×3（注入前）/ ×1（注入后） | **是** | recheck-desktop-ledger-before.png |")
A(f"| D1 | `.lrow`（员工，注入后 ×9，含 resting） | border-bottom `1px dotted rgb(201,162,107)` | **是** | recheck-desktop-staff-resting.png |")
A(f"| D1 | `.nrow2.locked`（图鉴·贴士） | border-bottom `1px dashed rgb(201,162,107)` ×12 | **是** | recheck-desktop-collection-top.png |")
A(f"| D1 | `.mpage`（图鉴·手册） | border-top `1px dashed rgb(201,162,107)` ×17 | **是** | recheck-desktop-collection-manual.png |")
A(f"| D1 | `.tcard`（图鉴锁定态边框） | `2px dashed rgb(201,162,107)`（文字已 V5） | **是（仅边框）** | recheck-desktop-collection-legend.png |")
A(f"| D2 | `.report`（账本·年度结算） | bg `{rep['effBg']}` (`{rep['bg']}`)；border `{rep['borderTop']}`；shadow `{rep['boxShadow']}`；color `{rep['color']}`；cont {rep['contrast']}:1 | **否（已 V5 ✓）** | recheck-desktop-ledger-report.png |")
A(f"| D3 | `.lrow.resting`（员工） | bg `rgb(244,228,188)` `#f4e4bc`；color `{resting['color']}`；cont **{resting['contrast']}:1**；opacity 1；border-bottom `{resting['borderBottom']}` | **底色已 V5 ✓；border 仍 old sand（同 D1）** | recheck-desktop-staff-resting.png |")
A("")
A("- D2 补充：账本 pane **没有月份切换子按钮**（注入前 `ledger_buttons_before=[]`）；月报/年度结算只在 `state.pendingReport` 为真时渲染。本次用 `window.__laoyou.state` 注入 `pendingReport={year:1,rating:'A',revenue:52350,target:180000,customers:1235,avgSat:63.2,bonus:2000,final:false}` + `months`(3) + `years`(1) + `events.log`(3) 后 `__laoyou.refresh()`，`.report` 渲染成功（1 个），并同时注入 `staff.roster`（小陆 resting:true）+ `staff.rally` 以覆盖 D3。")
A(f"  - `.report .rt`：{cs(pan['ledger']['items']['.report .rt'][0])}，`.report .rline`：{cs(pan['ledger']['items']['.report .rline'][0])}，`.report .widebtn`：「收下奖金」bg `rgb(215,163,67)` / border 2px `rgb(23,24,32)` / shadow `rgb(53,34,36) 2px 2px 0`。")
A("- D3 补充：`.lrow.locked`（rallybox 内）bg `#fff8e6`、op .55、border-bottom 仍 dotted sand。")
A("")
A("### D4 沙色当正文色 — 对比度（WCAG 相对亮度公式；表中 contrast 为 SCAN_JS 实算值）\n")
A("| 选择器 | 实测 color / effBg | computed 对比度 | 计入 opacity 后有效对比度 | 判定 |")
A("|---|---|---|---|---|")
tg = sel("contest", ".tgname"); ttc = sel("collection", ".tgname")
A(f"| `.tgname`（比赛 ×5 / 图鉴 ×8） | `{tg['color']}` on `{tg['effBg']}` | {tg['contrast']}:1 (A) | — | **已改 V5（#26303c）✓ 达标** |")
cc = sel("collection", ".cchip")
A(f"| `.cchip`（×111） | `{cc['color']}` on `{cc['effBg']}`（border `{cc['borderTop']}`） | {cc['contrast']}:1 | — | **已改 V5 ✓ 达标**（`.cchip.on` 当前 0 个，未抽测） |")
tc = sel("collection", ".tcard")
A(f"| `.tcard`（锁定 ×42） | `{tc['color']}` on `{tc['effBg']}`；opacity **{tc['opacity']}**；border `{tc['borderTop']}` | {tc['contrast']}:1 | **{eff['tcard_locked(desc)']}:1** | 文字色已 V5（#7a4a36），但 op .75 拉低 → AA 正文 4.5 **未达**；边框仍 old sand |")
ml = sel("collection", ".mcell.lock"); mb = sel("collection", ".mcell.lock b"); mk = sel("collection", ".mcell.lock .mlock")
A(f"| `.mcell.lock`（×8）容器 | `{ml['color']}` on `{ml['effBg']}`；opacity **{ml['opacity']}**；border `{ml['borderTop']}` | {ml['contrast']}:1 | — | 边框已 V5 ✓；容器文字对比够 |")
A(f"| `.mcell.lock b` / `.mcell.lock .mlock`（「?」「第 N 段」） | `{mk['color']}` on `{mk['effBg']}` | {mk['contrast']}:1 | **{eff['mcell_lock_text(desc)']}:1**（父级 op .7） | 色已 V5，但 op .7 拉低 → AA 4.5 **未达** |")
tw = sel("collection", ".trow2 .twhat")
A(f"| `.trow2 .twhat`（×4） | `{tw['color']}` on `{tw['effBg']}` | {tw['contrast']}:1 | — | **已改 V5（#26303c）✓ 达标** |")
A(f"| `.trow2 .tdim2`（×4） | `{sel('collection','.trow2 .tdim2')['color']}` | {sel('collection','.trow2 .tdim2')['contrast']}:1 | — | ✓ |")
nb = sel("collection", ".nrow2.locked .nbody"); nt = sel("collection", ".nrow2.locked .ntitle")
A(f"| `.nrow2.locked .ntitle` / `.nbody` | `{nt['color']}` {nt['contrast']}:1 / `{nb['color']}` {nb['contrast']}:1（op {nb['opacity']}） | {nb['contrast']}:1 | {eff['nrow2_nbody(desc)']}:1 | 文字已 V5 ✓ |")
A(f"| `.mpage .mgist` / `.mbody` | `{sel('collection','.mpage .mgist')['color']}` {sel('collection','.mpage .mgist')['contrast']}:1 / `{sel('collection','.mpage .mbody')['color']}` {sel('collection','.mpage .mbody')['contrast']}:1 | ✓ | — | ✓ |")
A(f"| **额外** `.sechint`（题注小字，配方/图鉴） | `rgb(215,197,159)` `#d7c59f` on `rgb(251,240,205)` | **{eff['sechint(desc)']}:1** | — | **旧沙色当正文色仍在（很低对比，不在 D4 清单；建议记缺口）** |")
A(f"| `.tcard.on`（×1） | `{sel('collection','.tcard.on')['color']}` on `{sel('collection','.tcard.on')['effBg']}`，border `{sel('collection','.tcard.on')['borderTop']}`，shadow `{sel('collection','.tcard.on')['boxShadow']}` | {sel('collection','.tcard.on')['contrast']}:1 | — | ✓ V5 |")
A("")
A("- 截图：recheck-desktop-collection-top.png / -legend.png / -map.png / -manual.png")
A("")
A("| 项 | 选择器 | 实测 computed | 结论 | 截图 |")
A("|---|---|---|---|---|")
A(f"| D5 | `.shopmap`（只记录） | bg `{sel('shop','.shopmap')['bg']}`；border `{sel('shop','.shopmap')['borderTop']}`；shadow **`{sel('shop','.shopmap')['boxShadow']}`**（含旧软投影 `rgba(47,33,24,0.35) 4px 4px 0`） | **仍明显（只记录，不修）** | recheck-desktop-shop-map.png |")
LMSEL = '.lmeta[style*="color"]'
lm = sel("shop", LMSEL)
A(f"| D6 | `.lmeta[style*=\"color\"]`（×25） | inline `color:#8a7a63` → computed **`{lm['color']}`**（`#7a4a36`），on `{lm['effBg']}`，cont {lm['contrast']}:1 | **否（已改 ✓）** | recheck-desktop-shop-quote.png |")
A(f"| D7 | `.beatbtn.off`（配方·火候三拍，×2「起锅/加汤」） | color `{beat_off[0]['color']}`；bg `{beat_off[0]['bg']}`；border `{beat_off[0]['borderTop']}`；shadow `{beat_off[0]['boxShadow']}`；fs `{beat_off[0]['fontSize']}`；disabled={beat_off[0]['disabled']}；cont {beat_off[0]['contrast']}:1 | **否（已改 V5 ✓）** | recheck-desktop-recipe-beat.png |")
A(f"| D8 | `.ptree .pc`（手艺树 ×16，含 .rec/.blk） | shadow **`{D['perk_pc']['blk'][0]['shadow']}`**；.pc.blk border `{D['perk_pc']['blk'][0]['border']}` | **仍是 `#d9c7a0`（只记录）** | recheck-desktop-perk.png |")
A("")
A(f"- D5 补充：`.sm` 格 bg `{sel('shop','.shopmap .sm')['effBg']}`，shadow `{sel('shop','.shopmap .sm')['boxShadow']}`；`.smk` 图例色块 bg `rgb(215,163,67)` / `rgb(191,58,57)` 等。")
A(f"- D8 补充：`.pc` 共 {D['perk_pc']['total']} 个；`.pc.blk` {D['perk_pc']['blkCount']} 个（border `{D['perk_pc']['blk'][0]['border']}`，color `#7a4a36`、op .62）；`.pc.can`/`.pc.on` 当前 0 个。\n")

A("## 2. 手机横屏 844×390 classic（shop / contest / perk 补齐）\n")
mb = L["modal_open_measure"]; box = mb["box"]; tb = mb["tabs"]
A("| 检查 | 实测 | 结论 |")
A("|---|---|---|")
A(f"| data-classic-skin | `{L['skin']}`；body `{L['body_class']}` | ✓ |")
A(f"| dock 初始 | mode `{L['dock_before']['mode']}`，`{L['dock_before']['w']}×{L['dock_before']['h']}`，y {L['dock_before']['y']}，bottom {L['dock_before']['bottom']} | 折叠条 |")
A(f"| dock 点开后 | mode `{L['dock_after']['mode']}`，`{L['dock_after']['w']}×{L['dock_after']['h']}`，y {L['dock_after']['y']}，bottom {L['dock_after']['bottom']} | ✓ 在屏内 |")
A(f"| dock 页签 | {len(L['dock_tabs'])} 个：{ '、'.join(t['text']+'('+t['tab']+')' for t in L['dock_tabs']) }；最右 `ledger` right {L['dock_tabs'][-1]['right']} ≤ 844 | **dock 只有 6 个入口，没有「手艺」**（`.mtabs` 内才有 7 个） |")
A(f"| `.modalbox`（经 dock→配方 打开） | x {box['x']} / y {box['y']} / w {box['w']} / h {box['h']} / right **{box['right']}** ≤ 844 / bottom **{box['bottom']}** ≤ 390 | ✓ fits=true |")
A(f"| `.mtabs` | n=**{tb['n']}**（recipe/staff/shop/perk/contest/collection/ledger）；overflow={tb['overflow']}（sw {tb['sw']} = cw {tb['cw']}）；right {tb['right']} ≤ 844；每键 61.6×44、字号 29.8px、inViewport 全 true、hitSelf 全 true | ✓ 不溢出、7 键可点 |")
A("| 七键逐个点击 | 每次点击后 `visiblePane` 依次为 recipe→staff→shop→perk→contest→collection→ledger，fits 全 true | ✓ |")
A(f"| modalbody 横向 | recipe 首次打开 sw {mb['body']['sw']} vs cw {mb['body']['cw']} → **+4px**（ox=true）；其余 6 个 pane 点击后 ox=false | recipe 轻微 4px 横向溢出，记一笔 |")
A("| 截图 | recheck-landscape-01-entered.png / -02-dock-open.png / -tab-shop.png / -tab-contest.png / -tab-perk.png / -perk-top.png | ✓ |")
A("")
pt = L["perk_ptree"]; tr = pt["tree"]
A(f"- **perk `.ptree`（844×390）**：4 列（`grid-template-columns: {tr['cols']}`，换算后每格 {pt['minCellW']}×{pt['sample'][0]['h']}），cells {pt['cells']}，行 {pt['rows']}；树宽 {tr['w']}（sw {tr['sw']} = cw {tr['cw']}），**overflowX={tr['overflowX']}，anyCellOutOfTree={pt['anyCellOutOfTree']}，cellOverflowRight={pt['cellOverflowRight']}，cellOverflowLeft={pt['cellOverflowLeft']}** → 不溢出。")
A(f"- shop / contest 打开的截图见上；modalbox 与 `.mtabs` 测量与 recipe 一致（after.fits=true, tabsOverflow=false, bodyOx=false）。\n")

A("## 3. 手机竖屏 390×844 classic（只记基线；P1–P4 另派，本任务不碰）\n")
ph = P["portrait_hits"]; cb = P["collection_baseline"]
A("| 检查 | 实测 |")
A("|---|---|")
A(f"| skin / 媒体查询 | `data-classic-skin={P['skin']}`；`(orientation: portrait) and (max-width: 640px)` = {P['portrait_media']}；doc {P['dims']['docW']}×{P['dims']['docH']} |")
A(f"| deep/portrait 命中（主界面） | `.cstep`「{ph['cstep'][0]['text']}」bg `{ph['cstep'][0]['bg']}` / color `{ph['cstep'][0]['color']}` / border `{ph['cstep'][0]['border']}` / shadow `{ph['cstep'][0]['shadow']}`；`.dishmore` 同；`.chip`「{ph['chip'][0]['text']}」同（44×44，fs {ph['chip'][0]['fs']}） |")
A(f"| deep 命中（modal `.mtabs`） | gap {P['portrait_hits_modal']['tabsGap']}，padL {P['portrait_hits_modal']['tabsPadL']}，fs {P['portrait_hits_modal']['tabFs']}，minW {P['portrait_hits_modal']['tabMinW']}，sw {P['portrait_hits_modal']['tabsSW']} = cw {P['portrait_hits_modal']['tabsCW']}（容器 w {P['portrait_hits_modal']['tabsW']}） |")
A(f"| 图鉴·四维行 | modalbody sw {cb['body']['sw']} vs cw {cb['body']['cw']} → **横向溢出 {cb['body']['sw']-cb['body']['cw']}px**；`.trow2` right {cb['trow']['right']} vs body right {cb['body']['right']} → **溢出 +{cb['trow']['overflowRight']}px**；`.twhat` w {cb['twhat']['w']} right {cb['twhat']['right']}（body 内，nowrap） |")
A(f"| 图鉴·手册 | `details.mpage` ×{cb['summaryCount']}；summary 高 **{cb['summaryFirst'][0]['h']}px**（字号 {cb['summaryFirst'][0]['fs']}，cursor {cb['summaryFirst'][0]['cursor']}）→ 触控高度偏小；mpage border-top `1px rgb(201,162,107)` 旧沙 |")
A(f"| 图鉴 deep 取值基线 | `.cchip` bg `{cb['deepHits']['cchip']['bg']}` color `{cb['deepHits']['cchip']['color']}` / `.tcard` `{cb['deepHits']['tcard']['bg']}` `{cb['deepHits']['tcard']['color']}` / `.mcell.lock` bg `{cb['deepHits']['mcellLock']['bg']}` / `.mlock` `{cb['deepHits']['mlock']['color']}` / `.tgname` `{cb['deepHits']['tgname']['color']}` / `.tWhat` `{cb['deepHits']['tWhat']['color']}` |")
A("")
A("- 截图：recheck-portrait-01-entered.png / -02-recipe.png / -03-collection-top.png / -04-collection-legend.png / -05-collection-manual.png\n")

A("## 4. daily 390×844（deep/portrait 不应命中）\n")
r = Y["rules"]
A("| 检查 | 实测 |")
A("|---|---|")
A(f"| `data-classic-skin` | `{r['skinDataset']}`（null）；attr `{r['skinAttr']}` |")
A(f"| 全部样式表含 `data-classic-skin` 的规则数 | **{r['rules']}** 条，其中位于当前命中媒体查询内 **{r['rulesInMatchingMedia']}** 条；portrait media = {r['mediaPortrait']} |")
A(f"| 这些规则在 daily 页命中的元素数 | **{r['matchedElements']}**（matchedRuleSamples 空） |")
A(f"| 抽样 | `.lrow/.empty2/.report/.cchip/.beatbtn.off/.lmeta[style*=\"color\"]/.cstep/.mtabs` 全部不存在（null）；#hud 存在 ×1；body class `{r['bodyClass']}` |")
A(f"| pageerrors | {Y['pageerrors']} |")
A("| 截图 | recheck-daily-390.png |")
A("")

A("## 5. 未覆盖 / 说明\n")
for u in summary["uncovered"]:
    A(f"- {u}")
A("")
A("## 6. 产物\n")
A("- 汇总 JSON：`runs/W0-mb102/recheck-after.json`（含每个 D 项完整 computed 值、raw 片段、对比度）")
A("- 复测脚本：`recheck-after.py`（`desktop|landscape|portrait|daily|all`）→ `recheck-part-*.json`；`recheck-build.py` 合并出本报告")
A("- 截图（" + str(len(screens)) + " 张，全部 `runs/W0-mb102/recheck-*.png`）：")
for s in screens:
    A(f"  - `{s}`")
A("")
(OUT / "recheck-after.md").write_text("\n".join(md), encoding="utf-8")
print("WROTE", (OUT / "recheck-after.md").stat().st_size, (OUT / "recheck-after.json").stat().st_size)
print("eff=", eff)
