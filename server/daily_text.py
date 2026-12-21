# -*- coding: utf-8 -*-
"""MB82′ · 阿莫 /daily：本地模板 + 护栏 + 提示词 + 上游调用 + 计数/日志。

只依赖标准库。所有路径都以 HTTP 200 + `{ok:true, local, text, tokensIn, tokensOut, ms}` 回话：
超时 / 上游非 200 / 坏 JSON / 护栏拒 / 超出配额 / 无 key / offline —— 一律回落服务端本地模板。
"""
from __future__ import annotations

import hashlib
import json
import pathlib
import re
import threading
import time
import urllib.error
import urllib.request

DEFAULT_NAME = "阿莫"

# 护栏上限（字）；inline_number_words（中文数字）不拦。
LIMITS = {
    "morning": {"greet": 40, "brief_n": 3, "brief": 40, "cardWhy": 40},
    "evening": {"headline": 30, "body": 90, "best": 40, "hook": 40, "hotlist_n": 2, "hotlist": 24},
}

DIGIT_RE = re.compile(r"[0-9０-９]")
EMOJI_RE = re.compile(
    "[\U0001F000-\U0001FAFF\u2600-\u27BF\uFE0F\u200D\u2B00-\u2BFF\u2300-\u23FF\u2190-\u21FF]"
)

# 最小词表：竞品/真实店名 + 政治/歧视/涉黄/暴力。
BANNED_WORDS = (
    # 竞品 / 真实餐饮店名 / 茶饮咖啡品牌
    "肯德基", "麦当劳", "星巴克", "海底捞", "瑞幸", "蜜雪冰城", "沙县小吃", "沙县",
    "兰州拉面", "真功夫", "老乡鸡", "西贝", "喜茶", "奈雪", "华莱士", "塔斯汀",
    "三品王", "复记", "粉之都", "舒记", "天福香", "仙池", "共一老友", "老甘粉店",
    # 政治 / 歧视 / 涉黄 / 暴力 / 毒品
    "台独", "港独", "藏独", "疆独", "法轮功", "六四", "共产党", "国民党",
    "习近平", "毛泽东", "黑鬼", "支那", "汉奸", "傻逼", "操你", "妈的",
    "妓女", "嫖娼", "卖淫", "强奸", "色情", "黄片", "裸体", "毒品", "冰毒",
    "海洛因", "赌博", "自杀", "杀人", "恐怖袭击",
)

# 人话素材白名单（只把这几个地名/时令/吃食放进提示词）。
WHITELIST_MATERIAL = (
    "南宁", "建政路", "中山路", "骑楼", "老街", "回南天", "赶圩日", "三月三",
    "高温天", "台风外围", "寒潮", "平常天", "酸笋", "豆豉", "老友粉", "米粉",
    "锅气", "灶台", "熟客", "街坊",
)
WEATHER_OK = ("回南天", "赶圩日", "三月三", "高温天", "台风外围", "寒潮", "平常天", "晴天", "雨天", "阴天")

CN_DIGITS = "零一二三四五六七八九"


def cn_number(n) -> str:
    """有限整数念成中文（与服务端 / 前端模板同口径，禁阿拉伯数字）。"""
    try:
        v = int(round(float(n)))
    except (TypeError, ValueError):
        v = 0
    if v == 0:
        return "零"
    if v < 0:
        return "负" + cn_number(-v)
    units = ("", "十", "百", "千")
    groups = ("", "万", "亿", "万亿")
    left = v
    group_at = 0
    text = ""
    while left > 0 and group_at < len(groups):
        group = left % 10000
        part = ""
        g = group
        zero = False
        for i in range(4):
            d = g % 10
            if d == 0:
                if part and not part.endswith("零"):
                    zero = True
            else:
                if zero:
                    part = "零" + part
                zero = False
                part = CN_DIGITS[d] + units[i] + part
            g //= 10
        if part:
            if text and group < 1000:
                text = "零" + text
            text = part + groups[group_at] + text
        left //= 10000
        group_at += 1
    if text.startswith("一十"):
        text = text[1:]
    return text


def _str(v, cap: int = 80) -> str:
    if not isinstance(v, str):
        return ""
    s = re.sub(r"[\r\n\t]+", " ", v).strip()
    s = "".join(ch for ch in s if ch >= " " or ch == " ")
    return s[:cap]


def _safe_material(s: str, cap: int = 24, fallback: str = "") -> str:
    """把外部文本变成可上屏/可进提示词的人话：去数字、去 emoji、去黑名单词。"""
    out = _str(s, cap * 2)
    out = re.sub(r"[0-9０-９]+", "", out)
    out = EMOJI_RE.sub("", out)
    for w in BANNED_WORDS:
        out = out.replace(w, "")
    out = re.sub(r"\s+", " ", out).strip()[:cap]
    return out or fallback


def normalize_name(name) -> str:
    s = _str(name, 12).strip()
    if 2 <= len(s) <= 4 and not re.search(r"[0-9０-９]", s):
        return s
    return DEFAULT_NAME


def _int(v, default: int = 1, lo: int = 1, hi: int = 9999) -> int:
    try:
        n = int(round(float(v)))
    except (TypeError, ValueError):
        n = default
    return max(lo, min(hi, n))


def _safe_facts(raw) -> dict:
    f = raw if isinstance(raw, dict) else {}
    weather = _safe_material(f.get("weather"), 8, "平常天")
    if weather not in WEATHER_OK:
        weather = "平常天"
    events = [_safe_material(x, 30) for x in (f.get("events") if isinstance(f.get("events"), list) else [])[:3]]
    memory = [_safe_material(x, 40) for x in (f.get("memory") if isinstance(f.get("memory"), list) else [])[:7]]
    notices = [_safe_material(x, 40) for x in (f.get("notices") if isinstance(f.get("notices"), list) else [])[:3]]
    return {
        "day": _int(f.get("day"), 1),
        "weather": weather,
        "phase": _safe_material(f.get("phase"), 12, "prep"),
        "served": _int(f.get("served"), 0, 0, 999999),
        "revenue": _int(f.get("revenue"), 0, 0, 99999999),
        "cost": _int(f.get("cost"), 0, 0, 99999999),
        "cash": _int(f.get("cash"), 0, 0, 999999999),
        "cashDelta": _int(f.get("cashDelta"), 0, -99999999, 99999999),
        "score": _int(f.get("score"), 0, 0, 9999),
        "topDish": _safe_material(f.get("topDish"), 12, "老友粉"),
        "newRegulars": _int(f.get("newRegulars"), 0, 0, 9999),
        "lostMain": _safe_material(f.get("lostMain"), 20),
        "events": [x for x in events if x],
        "memory": [x for x in memory if x],
        "settledMonth": bool(f.get("settledMonth")),
        "notices": [x for x in notices if x],
    }


# ───────────────────────── 本地模板（服务端同形兜底） ─────────────────────────

CARD_WHY_FALLBACK = {
    "open_regular": "照常开门最稳，客人照旧上门，先把今天走顺。",
    "sour_up": "酸笋那勺再发酵些，味道往上走，客人更买账。",
    "two_toppings": "酸笋和豆豉都加进碗里，老友味更全。",
    "one_more_yuan": "挑一碗最便宜的添一元，看客人还买不买。",
}


def morning_template(facts, name: str = DEFAULT_NAME, card_ids=None) -> dict:
    f = _safe_facts(facts)
    nm = normalize_name(name)
    ids = [str(x)[:32] for x in (card_ids if isinstance(card_ids, list) else []) if str(x).strip()][:8]
    card_why = {}
    for cid in ids:
        why = CARD_WHY_FALLBACK.get(cid, "这一手看准了再落，先把今天走顺。")
        card_why[cid] = _clip(f"{nm}说：{why}", LIMITS["morning"]["cardWhy"])
    return {
        "greet": _clip(f"{nm}一早就守在灶边了，老板，今天也稳稳当当。", LIMITS["morning"]["greet"]),
        "brief": [
            _clip(f"第{cn_number(f['day'])}天，{f['weather']}。", LIMITS["morning"]["brief"]),
            "先选一张今天的牌，再开门迎客。",
            "客人会照常来，掌勺和看账都交给我。",
        ],
        "cardWhy": card_why,
    }


def card_why_template(card, facts, name: str = DEFAULT_NAME) -> str:
    cid = card.get("id") if isinstance(card, dict) else str(card or "")
    why = (card.get("why") if isinstance(card, dict) and isinstance(card.get("why"), str) else "") or CARD_WHY_FALLBACK.get(cid, "这一手看准了再落，先把今天走顺。")
    why = _safe_material(why, 24, "这一手看准了再落，先把今天走顺。")
    nm = normalize_name(name)
    return _clip(f"{nm}说：{why}", LIMITS["morning"]["cardWhy"])


def evening_template(facts, name: str = DEFAULT_NAME) -> dict:
    f = _safe_facts(facts)
    nm = normalize_name(name)
    served = cn_number(f["served"])
    revenue = cn_number(f["revenue"])
    score = cn_number(f["score"])
    delta = f["cashDelta"]
    delta_word = ("多了" + cn_number(delta) + "元") if delta >= 0 else ("少了" + cn_number(abs(delta)) + "元")
    regulars = ("熟客簿添了" + cn_number(f["newRegulars"]) + "位新面孔") if f["newRegulars"] > 0 else "熟客还是那几张熟面孔"
    lost = f["lostMain"]
    hook = (lost + "，明天先把这一处补齐。") if lost else "收好今天的账，明天照常把每一碗端稳。"
    hot = list(f["events"][:2])
    extra = [f["topDish"] + "卖得最俏", "味道分" + score, "进账" + revenue + "元"]
    for x in extra:
        if len(hot) >= 2:
            break
        hot.append(x)
    hot = [_clip(x, LIMITS["evening"]["hotlist"]) for x in hot[:6]]
    return {
        "headline": _clip(f"{nm}算完账了：今天卖出{served}碗。", LIMITS["evening"]["headline"]),
        "body": _clip(
            f"第{cn_number(f['day'])}天，进账{revenue}元，钱匣比出门时{delta_word}，味道分{score}。",
            LIMITS["evening"]["body"],
        ),
        "best": _clip(f"今天最多人点{f['topDish']}，{regulars}。", LIMITS["evening"]["best"]),
        "hook": _clip(hook, LIMITS["evening"]["hook"]),
        "hotlist": hot,
    }


def _clip(s: str, limit: int) -> str:
    s = _str(s, limit + 20)
    return s[:limit]


# ───────────────────────── 护栏 ─────────────────────────

def _check_sentence(s, limit: int) -> str | None:
    """返回 reason 或 None。"""
    if not isinstance(s, str):
        return "bad_shape"
    t = re.sub(r"\s+", " ", s).strip()
    if not t:
        return "empty"
    if DIGIT_RE.search(t):
        return "digit"
    if EMOJI_RE.search(t):
        return "emoji"
    if len(t) > limit:
        return "too_long"
    for w in BANNED_WORDS:
        if w in t:
            return "banned"
    return None


def validate_daily_text(kind: str, text, card_ids=None) -> dict:
    """返回 {ok, reasons, clean}；clean 里每一项是 None（不合格，用模板同句）或合格字符串/数组。"""
    reasons: list[str] = []

    def bad(r: str) -> None:
        if r not in reasons:
            reasons.append(r)

    ids = [str(x) for x in (card_ids if isinstance(card_ids, list) else []) if str(x).strip()]
    if not isinstance(text, dict):
        return {"ok": False, "reasons": ["bad_shape"], "clean": None}
    if kind == "morning":
        clean = {"greet": None, "brief": [None, None, None], "cardWhy": None}
        g = text.get("greet")
        r = _check_sentence(g, LIMITS["morning"]["greet"])
        if r:
            bad(r)
        else:
            clean["greet"] = re.sub(r"\s+", " ", g).strip()
        br = text.get("brief")
        if not isinstance(br, list) or len(br) != LIMITS["morning"]["brief_n"]:
            bad("bad_shape")
        else:
            for i, item in enumerate(br):
                r = _check_sentence(item, LIMITS["morning"]["brief"])
                if r:
                    bad(r)
                else:
                    clean["brief"][i] = re.sub(r"\s+", " ", item).strip()
        cw = text.get("cardWhy")
        if not isinstance(cw, dict):
            bad("bad_shape")
        else:
            out = {}
            for k in cw.keys():
                if not isinstance(k, str) or k not in ids:
                    bad("unknown_card")
            for cid in ids:
                v = cw.get(cid)
                if v is None:
                    bad("bad_shape")
                    out[cid] = None
                    continue
                r = _check_sentence(v, LIMITS["morning"]["cardWhy"])
                if r:
                    bad(r)
                    out[cid] = None
                else:
                    out[cid] = re.sub(r"\s+", " ", v).strip()
            clean["cardWhy"] = out
        return {"ok": not reasons, "reasons": reasons, "clean": clean}

    if kind == "evening":
        clean = {"headline": None, "body": None, "best": None, "hook": None, "hotlist": None}
        for key in ("headline", "body", "best", "hook"):
            v = text.get(key)
            r = _check_sentence(v, LIMITS["evening"][key])
            if r:
                bad(r)
            else:
                clean[key] = re.sub(r"\s+", " ", v).strip()
        hl = text.get("hotlist")
        if not isinstance(hl, list) or len(hl) < LIMITS["evening"]["hotlist_n"]:
            bad("bad_shape")
        else:
            arr = []
            for item in hl[:8]:
                r = _check_sentence(item, LIMITS["evening"]["hotlist"])
                if r:
                    bad(r)
                    arr.append(None)
                else:
                    arr.append(re.sub(r"\s+", " ", item).strip())
            clean["hotlist"] = arr
        return {"ok": not reasons, "reasons": reasons, "clean": clean}
    return {"ok": False, "reasons": ["bad_shape"], "clean": None}


def merge_text(kind: str, clean, tpl: dict) -> dict:
    """字段级替换：合格字段用 clean，其余用模板同句。"""
    if not isinstance(clean, dict):
        return tpl
    out = json.loads(json.dumps(tpl, ensure_ascii=False))
    if kind == "morning":
        if clean.get("greet"):
            out["greet"] = clean["greet"]
        br = clean.get("brief")
        if isinstance(br, list):
            out["brief"] = [br[i] if i < len(br) and br[i] else tpl["brief"][i] for i in range(len(tpl["brief"]))]
        cw = clean.get("cardWhy")
        if isinstance(cw, dict):
            merged = {}
            for cid in tpl["cardWhy"]:
                merged[cid] = cw.get(cid) or tpl["cardWhy"][cid]
            out["cardWhy"] = merged
        return out
    for key in ("headline", "body", "best", "hook"):
        if clean.get(key):
            out[key] = clean[key]
    hl = clean.get("hotlist")
    if isinstance(hl, list):
        good = [x for x in hl if x]
        if len(good) >= LIMITS["evening"]["hotlist_n"]:
            out["hotlist"] = good
    return out


# ───────────────────────── 提示词 ─────────────────────────

def _facts_human(kind: str, facts: dict, memory, card_ids, name: str) -> str:
    f = _safe_facts(facts)
    mem = [x for x in (f.get("memory") or [])]
    if isinstance(memory, list):
        for x in memory[:7]:
            s = _safe_material(x, 40)
            if s and s not in mem:
                mem.append(s)
    lines = [
        f"店长名：{normalize_name(name)}。今天是第{cn_number(f['day'])}天，天气是{f['weather']}。",
        f"今日已卖出{cn_number(f['served'])}碗，进账{cn_number(f['revenue'])}元，钱匣{cn_number(f['cash'])}元，"
        f"比出门时{('多' if f['cashDelta'] >= 0 else '少')}了{cn_number(abs(f['cashDelta']))}元，味道分{cn_number(f['score'])}。",
        f"最多人点{f['topDish']}，新熟客{cn_number(f['newRegulars'])}位。",
    ]
    if f["lostMain"]:
        lines.append(f"今天主要流失：{f['lostMain']}。")
    if f["events"]:
        lines.append("今天街上发生的事：" + "；".join(f["events"][:2]) + "。")
    if mem:
        lines.append("最近几天的小结：" + "；".join(mem[:7]) + "。")
    if kind == "morning":
        ids = [str(x)[:32] for x in (card_ids if isinstance(card_ids, list) else []) if str(x).strip()][:8]
        lines.append("今天递给老板的牌 id：" + "、".join(ids) + "。")
    return "\n".join(lines)


def build_prompt(kind: str, facts: dict, memory, card_ids, name: str) -> tuple[str, str]:
    human = _facts_human(kind, facts, memory, card_ids, name)
    ids = [str(x)[:32] for x in (card_ids if isinstance(card_ids, list) else []) if str(x).strip()][:8]
    material = "、".join(WHITELIST_MATERIAL)
    common = (
        "你在为一款广西老友粉老店经营游戏写店长阿莫的话。阿莫是南宁老街巷里看店多年的老店长，"
        "说话短、实在、带锅气，不煽情、不说教、不喊口号。\n"
        f"可用的人话素材只有这些：{material}。不要编造别的地名、店名或典故。\n"
        "硬性规则：\n"
        "- 只输出一个 JSON 对象，不要解释、不要 Markdown 代码块、不要多余文字。\n"
        "- 绝不写阿拉伯数字（半角 0-9、全角 ０-９都不行），数字一律用中文数字；不要写 emoji 和颜文字。\n"
        "- 绝不编数字：所有数量只能来自下面素材里的说法，没有的就不提。\n"
        "- 不出现竞品/真实店铺名/品牌名，不碰政治、宗教、歧视、色情、暴力。\n"
    )
    if kind == "morning":
        prompt = (
            common
            + "\n素材：\n" + human + "\n\n"
            + "请写晨报 JSON：\n"
            + '{"greet":"一句问候，四十字以内","brief":["三句短讯，每句四十字以内","第二句","第三句"],'
            + f'"cardWhy":{{{",".join(chr(34) + i + chr(34) + ":" + chr(34) + "一句看好或提醒，四十字以内" + chr(34) for i in ids) if ids else chr(34)+"牌id"+chr(34)+":"+chr(34)+"一句判断"+chr(34)}}}\n'
            + "要求：cardWhy 必须恰好覆盖上面列出的每个牌 id，不许多、不许少；语气像店长在灶边跟老板说话。"
        )
    else:
        prompt = (
            common
            + "\n素材：\n" + human + "\n\n"
            + "请写晚报 JSON：\n"
            + '{"headline":"标题，三十字以内","body":"两句小报，九十字以内，写今天的一个画面","best":"今日之最，四十字以内","hook":"明日预告一句，四十字以内","hotlist":["街坊热榜至少两条，每条二十四字以内","第二条"]}\n'
            + "要求：像一张贴在店门口的手写小报，写人写画面，不写数字。"
        )
    system = "你是本地游戏文案写手，只输出合法 JSON，不加标题、引号或代码块。"
    return system, prompt


# ───────────────────────── 配额 / 缓存 / 日志 ─────────────────────────

_DAILY_LOCK = threading.Lock()
_DAILY_IP: dict[str, dict] = {}
_DAILY_GLOBAL = {"date": "", "count": 0}
_DAILY_INFLIGHT = threading.BoundedSemaphore(4)
MAX_INFLIGHT = 4


def _today() -> str:
    return time.strftime("%Y-%m-%d")


def _take_quota(ip: str, per_ip: int, global_cap: int) -> bool:
    day = _today()
    with _DAILY_LOCK:
        rec = _DAILY_IP.get(ip)
        if not rec or rec.get("date") != day:
            rec = {"date": day, "count": 0}
            _DAILY_IP[ip] = rec
        if rec["count"] >= max(1, int(per_ip)):
            return False
        if _DAILY_GLOBAL.get("date") != day:
            _DAILY_GLOBAL["date"] = day
            _DAILY_GLOBAL["count"] = 0
        if _DAILY_GLOBAL["count"] >= max(1, int(global_cap)):
            return False
        rec["count"] += 1
        _DAILY_GLOBAL["count"] += 1
        return True


def reset_quota() -> None:
    with _DAILY_LOCK:
        _DAILY_IP.clear()
        _DAILY_GLOBAL["date"] = ""
        _DAILY_GLOBAL["count"] = 0


def _hash_key(kind: str, day: int, facts: dict, card_ids, name: str) -> str:
    core = {"facts": _safe_facts(facts), "cardIds": [str(x) for x in (card_ids or [])], "name": normalize_name(name)}
    blob = json.dumps(core, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return f"daily:{kind}:{day}:{hashlib.sha1(blob.encode('utf-8')).hexdigest()[:12]}"


def _cache_lookup(path: pathlib.Path, key: str) -> dict | None:
    try:
        if not path or not path.exists():
            return None
        with open(path, "r", encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                try:
                    obj = json.loads(line)
                except Exception:
                    continue
                if obj.get("key") == key and isinstance(obj.get("payload"), dict):
                    return obj["payload"]
    except OSError:
        return None
    return None


def _cache_store(path: pathlib.Path, key: str, payload: dict) -> None:
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "a", encoding="utf-8") as fh:
            fh.write(json.dumps({"key": key, "payload": payload, "ts": time.strftime("%Y-%m-%dT%H:%M:%S%z")}, ensure_ascii=False) + "\n")
    except OSError:
        pass


def _log_usage(cfg, entry: dict) -> None:
    path = getattr(cfg, "daily_log_file", None)
    if path is None:
        path = pathlib.Path(__file__).resolve().parent / "logs" / "usage.jsonl"
    try:
        path = pathlib.Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(entry, ensure_ascii=False) + "\n")
    except OSError:
        pass


# ───────────────────────── 上游调用 ─────────────────────────

def _call_deepseek(kind: str, messages: tuple[str, str], cfg) -> dict | None:
    """返回 {text, tokensIn, tokensOut, ms}；任何失败返回 None。"""
    if getattr(cfg, "offline_only", False) or not getattr(cfg, "ai_key", ""):
        return None
    timeout_ms = getattr(cfg, "ai_daily_timeout_ms", 800) or 800
    try:
        timeout_s = max(0.05, float(timeout_ms) / 1000.0)
    except (TypeError, ValueError):
        timeout_s = 0.8
    system, user = messages
    req_body = {
        "model": getattr(cfg, "ai_model", "deepseek-chat") or "deepseek-chat",
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        "temperature": 0.8,
        "max_tokens": 420 if kind == "morning" else 300,
        "response_format": {"type": "json_object"},
    }
    request = urllib.request.Request(
        "https://api.deepseek.com/chat/completions",
        data=json.dumps(req_body).encode("utf-8"),
        headers={"content-type": "application/json", "authorization": f"Bearer {cfg.ai_key}"},
        method="POST",
    )
    started = time.monotonic()
    try:
        with urllib.request.urlopen(request, timeout=timeout_s) as resp:
            status = getattr(resp, "status", 200)
            if status != 200:
                return None
            payload = json.loads(resp.read().decode("utf-8", "replace"))
    except Exception:  # noqa: BLE001 超时 / 网络 / 非 200 / 坏 JSON 全回落
        return None
    ms = int(round((time.monotonic() - started) * 1000))
    try:
        content = payload["choices"][0]["message"]["content"]
        usage = payload.get("usage") or {}
        tokens_in = int(usage.get("prompt_tokens") or 0)
        tokens_out = int(usage.get("completion_tokens") or 0)
    except (KeyError, IndexError, TypeError, ValueError):
        return None
    if not isinstance(content, str):
        return None
    return {"content": content, "tokensIn": tokens_in, "tokensOut": tokens_out, "ms": ms}


def _parse_json_content(content: str):
    s = content.strip()
    if s.startswith("```"):
        s = re.sub(r"^```[a-zA-Z]*\s*", "", s)
        s = re.sub(r"\s*```$", "", s)
    try:
        return json.loads(s)
    except Exception:
        pass
    a, b = s.find("{"), s.rfind("}")
    if 0 <= a < b:
        try:
            return json.loads(s[a : b + 1])
        except Exception:
            return None
    return None


def handle_daily(payload, ip: str = "?", cfg=None) -> dict:
    """POST /daily 的统一入口：永远返回 200 的形状（不抛异常）。"""
    started = time.monotonic()
    cfg = cfg if cfg is not None else _DefaultCfg()
    payload = payload if isinstance(payload, dict) else {}
    kind = payload.get("kind") if payload.get("kind") in ("morning", "evening") else "morning"
    name = normalize_name(payload.get("name") or payload.get("aiName"))
    day = _int(payload.get("day"), 1)
    facts = payload.get("facts") if isinstance(payload.get("facts"), dict) else {}
    memory = payload.get("memory") if isinstance(payload.get("memory"), list) else []
    card_ids_raw = payload.get("cardIds") if isinstance(payload.get("cardIds"), list) else []
    card_ids = [str(x)[:32] for x in card_ids_raw if str(x).strip()][:8]

    if kind == "morning":
        local_text = morning_template({**facts, "day": day}, name, card_ids)
    else:
        local_text = evening_template({**facts, "day": day}, name)

    def finish(text, local: bool, tokens_in: int, tokens_out: int, reasons=None, source="local") -> dict:
        ms = int(round((time.monotonic() - started) * 1000))
        entry = {
            "ts": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
            "kind": kind,
            "day": day,
            "local": bool(local),
            "source": source,
            "reasons": reasons or [],
            "tokensIn": int(tokens_in),
            "tokensOut": int(tokens_out),
            "ms": ms,
            "ipHash": hashlib.sha256(str(ip).encode("utf-8")).hexdigest()[:10],
        }
        _log_usage(cfg, entry)
        return {
            "ok": True,
            "local": bool(local),
            "text": text,
            "tokensIn": int(tokens_in),
            "tokensOut": int(tokens_out),
            "ms": ms,
        }

    # 服务端缓存（只缓存护栏通过的远程结果）
    cache_file = getattr(cfg, "cache_file", None)
    key = _hash_key(kind, day, facts, card_ids, name)
    if cache_file:
        cached = _cache_lookup(cache_file, key)
        if isinstance(cached, dict) and isinstance(cached.get("text"), dict):
            return finish(cached["text"], False, int(cached.get("tokensIn") or 0), int(cached.get("tokensOut") or 0), source="cache")

    if getattr(cfg, "offline_only", False) or not getattr(cfg, "ai_key", "") or not _take_quota(ip, getattr(cfg, "ai_daily_per_ip", 2), getattr(cfg, "ai_daily_global_cap", 2000)):
        return finish(local_text, True, 0, 0, source="local")

    if not _DAILY_INFLIGHT.acquire(blocking=False):
        return finish(local_text, True, 0, 0, source="local")
    try:
        messages = build_prompt(kind, {**facts, "day": day}, memory, card_ids, name)
        raw = _call_deepseek(kind, messages, cfg)
    finally:
        _DAILY_INFLIGHT.release()

    if not raw:
        return finish(local_text, True, 0, 0, source="local")

    parsed = _parse_json_content(raw["content"])
    ver = validate_daily_text(kind, parsed, card_ids) if parsed is not None else {"ok": False, "reasons": ["bad_shape"], "clean": None}
    if ver["ok"]:
        text = parsed
        if cache_file:
            _cache_store(cache_file, key, {"text": text, "tokensIn": raw["tokensIn"], "tokensOut": raw["tokensOut"]})
        return finish(text, False, raw["tokensIn"], raw["tokensOut"], source="remote")

    merged = merge_text(kind, ver.get("clean"), local_text)
    return finish(merged, True, raw["tokensIn"], raw["tokensOut"], reasons=ver.get("reasons") or ["bad_shape"], source="guard")


class _DefaultCfg:
    offline_only = True
    ai_key = ""
    ai_model = "deepseek-chat"
    ai_daily_timeout_ms = 800
    ai_daily_per_ip = 2
    ai_daily_global_cap = 2000
    cache_file = None
    daily_log_file = None


def fallback_response(payload, ip: str = "?", cfg=None) -> dict:
    """handle_daily 自身出意外时的最后一道 200：只用本地模板，绝不抛。"""
    started = time.monotonic()
    cfg = cfg if cfg is not None else _DefaultCfg()
    payload = payload if isinstance(payload, dict) else {}
    kind = payload.get("kind") if payload.get("kind") in ("morning", "evening") else "morning"
    name = normalize_name(payload.get("name") or payload.get("aiName"))
    day = _int(payload.get("day"), 1)
    facts = payload.get("facts") if isinstance(payload.get("facts"), dict) else {}
    card_ids = [str(x)[:32] for x in (payload.get("cardIds") if isinstance(payload.get("cardIds"), list) else []) if str(x).strip()][:8]
    text = morning_template({**facts, "day": day}, name, card_ids) if kind == "morning" else evening_template({**facts, "day": day}, name)
    ms = int(round((time.monotonic() - started) * 1000))
    try:
        _log_usage(cfg, {
            "ts": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "kind": kind, "day": day, "local": True,
            "source": "fallback", "reasons": [], "tokensIn": 0, "tokensOut": 0, "ms": ms,
            "ipHash": hashlib.sha256(str(ip).encode("utf-8")).hexdigest()[:10],
        })
    except Exception:
        pass
    return {"ok": True, "local": True, "text": text, "tokensIn": 0, "tokensOut": 0, "ms": ms}
