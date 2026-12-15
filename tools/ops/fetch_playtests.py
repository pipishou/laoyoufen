#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""运营回收试玩数据的命令行（批 MB48b′）。

子命令
  list     GET {base}/playtest  → 最近 200 条摘要，打表（--limit N 默认 20，--json 原样输出）
  stats    GET {base}/stats     → 人数化均值（n / minutes / bowls / lost / lost_rate / avg_price / avg_taste / bowls_per_day）
  report   GET 两者 → 一段可贴进日报/文档的 Markdown（--out 写文件）

token 规矩
  · 只从环境变量 `LAOYOU_ADMIN_TOKEN` 读；不接命令行参数（会进 shell 历史）、不写进日志/文件。
  · 线上取值（在你自己机器上执行，token 不进聊天/文档）：
      ssh -i deploy/ecs_ed25519 root@8.134.86.249
        grep -E '^LAOYOU_ADMIN_TOKEN=' /etc/laoyoufen/api.env | cut -d= -f2-
      # Windows PowerShell：$env:LAOYOU_ADMIN_TOKEN = "<value>"
  · 本地自测（离线服务，data 用临时目录，别用线上库）：
      $env:LAOYOU_ADMIN_TOKEN = "mb48b-local"
      python -X utf8 server/app.py --port 8790 --data <tmp> --offline
      python -X utf8 tools/ops/fetch_playtests.py stats --base http://127.0.0.1:8790
      python -X utf8 -c "import json,urllib.request; r=urllib.request.Request('http://127.0.0.1:8790/playtest', data=json.dumps({'device':'mb48b-selftest','summary':{'bowls':30},'days':[{'d':1}]}).encode(), headers={'content-type':'application/json'}); print(urllib.request.urlopen(r).read())"

默认 base = http://8.134.86.249/laoyou-api（见 server/README.md）。无 token 时服务端返回 401，本脚本印一声
"unauthorized（409）"并退出 3。
"""
import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request

DEFAULT_BASE = "http://8.134.86.249/laoyou-api"


def get_json(base, path, token, timeout=15):
    url = base.rstrip("/") + path
    req = urllib.request.Request(url, headers={"x-admin-token": token, "accept": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def fmt_rate(v):
    try:
        return "%.1f%%" % (float(v) * 100.0)
    except (TypeError, ValueError):
        return str(v)


def cmd_list(base, token, limit, as_json):
    data = get_json(base, "/playtest", token)
    items = data.get("items") or []
    if as_json:
        print(json.dumps(items, ensure_ascii=False, indent=2))
        return 0
    show = items[-limit:] if limit else items
    if not show:
        print("（还没有试玩记录）")
        return 0
    print("%-22s %-14s %4s %6s %6s %6s %8s %6s %6s %6s  %s" % (
        "id", "device", "天", "分钟", "碗", "流失", "流失率", "均价", "均味", "峰值等", "主要流失原因"))
    for it in show:
        print("%-22s %-14s %4s %6s %6s %6s %8s %6s %6s %6s  %s" % (
            str(it.get("id", ""))[:22], str(it.get("device", ""))[:14], it.get("days", 0),
            it.get("minutes", 0), it.get("bowls", 0), it.get("lost", 0),
            fmt_rate(it.get("lost_rate", 0)), it.get("avg_price", 0), it.get("avg_taste", 0),
            it.get("peak_waiting", 0), str(it.get("top_reason", ""))[:40]))
    print("共 %d 条，显示最近 %d 条" % (len(items), len(show)))
    return 0


def cmd_stats(base, token, as_json):
    data = get_json(base, "/stats", token)
    st = data.get("stats") or {}
    if as_json:
        print(json.dumps(st, ensure_ascii=False, indent=2))
        return 0
    if not st or st.get("n", 0) == 0:
        print("试玩记录 0 条（stats: %s）" % json.dumps(st, ensure_ascii=False))
        return 0
    print("试玩记录 %d 条" % st.get("n", 0))
    print("  总时长   %s 分钟" % st.get("minutes", 0))
    print("  总碗数   %s" % st.get("bowls", 0))
    print("  流失人数 %s（总流失率 %s）" % (st.get("lost", 0), fmt_rate(st.get("lost_rate", 0))))
    print("  日均碗数 %.1f" % float(st.get("bowls_per_day", 0)))
    print("  均价     ¥%.2f" % float(st.get("avg_price", 0)))
    print("  平均味道 %.1f" % float(st.get("avg_taste", 0)))
    return 0


def build_report(st, items, base):
    lines = []
    lines.append("## 试玩数据回收（%s）" % time.strftime("%Y-%m-%d %H:%M"))
    lines.append("")
    lines.append("来源：`%s/stats` + `%s/playtest`（x-admin-token 从环境变量读，不落盘）" % (base, base))
    lines.append("")
    lines.append("### 汇总")
    lines.append("")
    if not st or st.get("n", 0) == 0:
        lines.append("- 试玩记录 **0 条**（`/stats` 返回 `%s`）。" % json.dumps(st, ensure_ascii=False))
    else:
        lines.append("| 条数 | 总分钟 | 总碗数 | 流失人数 | 总流失率 | 日均碗数 | 均价 | 平均味道 |")
        lines.append("|---|---|---|---|---|---|---|---|")
        lines.append("| %s | %s | %s | %s | %s | %.1f | ¥%.2f | %.1f |" % (
            st.get("n", 0), st.get("minutes", 0), st.get("bowls", 0), st.get("lost", 0),
            fmt_rate(st.get("lost_rate", 0)), float(st.get("bowls_per_day", 0)),
            float(st.get("avg_price", 0)), float(st.get("avg_taste", 0))))
    lines.append("")
    lines.append("### 最近 %d 条（共 %d 条）" % (min(len(items), 20), len(items)))
    lines.append("")
    if not items:
        lines.append("（无）")
    else:
        lines.append("| 时间 | 设备 | 天 | 分钟 | 碗 | 流失 | 流失率 | 均价 | 均味 | 峰值等待 | 主要流失原因 |")
        lines.append("|---|---|---|---|---|---|---|---|---|---|---|")
        for it in items[-20:]:
            lines.append("| %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s |" % (
                str(it.get("ts", ""))[:19], str(it.get("device", ""))[:20], it.get("days", 0),
                it.get("minutes", 0), it.get("bowls", 0), it.get("lost", 0),
                fmt_rate(it.get("lost_rate", 0)), it.get("avg_price", 0), it.get("avg_taste", 0),
                it.get("peak_waiting", 0), str(it.get("top_reason", ""))[:40]))
    lines.append("")
    return "\n".join(lines)


def cmd_report(base, token, out_path):
    st = (get_json(base, "/stats", token).get("stats") or {})
    items = (get_json(base, "/playtest", token).get("items") or [])
    md = build_report(st, items, base)
    if out_path:
        d = os.path.dirname(os.path.abspath(out_path))
        if d and not os.path.isdir(d):
            os.makedirs(d, exist_ok=True)
        with open(out_path, "w", encoding="utf-8") as f:
            f.write(md + "\n")
        print("written:", out_path)
    print(md)
    return 0


def main():
    ap = argparse.ArgumentParser(description="老友粉店试玩数据回收（token 读 LAOYOU_ADMIN_TOKEN）")
    ap.add_argument("cmd", choices=["list", "stats", "report"])
    ap.add_argument("--base", default=os.environ.get("LAOYOU_API_BASE", DEFAULT_BASE))
    ap.add_argument("--limit", type=int, default=20, help="list 显示最近 N 条（默认 20）")
    ap.add_argument("--json", action="store_true", help="list/stats 原样输出 JSON")
    ap.add_argument("--out", default="", help="report 写到这个文件（Markdown）")
    args = ap.parse_args()

    token = os.environ.get("LAOYOU_ADMIN_TOKEN", "").strip()
    if not token:
        print("缺少环境变量 LAOYOU_ADMIN_TOKEN（线上从 /etc/laoyoufen/api.env 取，见本文件头部）", file=sys.stderr)
        return 2
    try:
        if args.cmd == "list":
            return cmd_list(args.base, token, args.limit, args.json)
        if args.cmd == "stats":
            return cmd_stats(args.base, token, args.json)
        return cmd_report(args.base, token, args.out)
    except urllib.error.HTTPError as e:
        if e.code == 401:
            print("unauthorized（401）：LAOYOU_ADMIN_TOKEN 不对，或服务端没配 token", file=sys.stderr)
            return 3
        print("HTTP %d: %s" % (e.code, e.reason), file=sys.stderr)
        return 4
    except urllib.error.URLError as e:
        print("连不上 %s：%s" % (args.base, e.reason), file=sys.stderr)
        return 5


if __name__ == "__main__":
    sys.exit(main())
