"""探针共用：把「控制台干净」这一条从**字面过滤**改成**看来源**。

批 BB1′ 之前的三种写法都不对：

  ① `checks["console_clean"] = len(console) == 0`
     —— 预览服务（`vite preview`）里没有后端，前端那句 `GET /laoyou-api/...`
     必然 404，于是**每个探针都会红一条**。有的探针干脆整条不判，有的用
  ② `[e for e in errors if "404" not in e and "Failed to load resource" not in e]`
     —— 这会把「打包少了个 js / 图裂了」一起吞掉：那些也是 404，也是这句话。
  ③ 干脆不判。

这里改成看 `ConsoleMessage.location["url"]`：只有来源命中 `NOISE_URL_PATTERNS` 里那几段
才算噪声。真少了资源（来源是本目录的 assets）照样红。

批 BT′（P495）：这份名单原来是写死在 `is_noise` 里的一句 `"laoyou-api" in url`，
将来加第二类良性接口（埋点、第三方 CDN 的预期 404）要么改这一处、要么九个探针各写一遍。
现在它是**一个常量数组**，加一类就在这里加一行 —— 九个探针自动跟上。

用法：

    from probe_console import on_console, noisy, texts

    errors: list = []
    page.on("console", on_console(errors))
    …
    checks["console_clean"] = not noisy(errors)
    print("CONSOLE:", texts(noisy(errors))[:5])
"""

from __future__ import annotations

import typing

# 良性噪声的来源片段（**只按来源 URL 判，不许按文本判** —— 按文本会把「少了 js / 图裂了」
# 那些真 404 一起吞掉，批 BB1′ 踩过）。
#
# 加第二类的写法：把「来源 URL 里一定会出现的片段」加进来，一条一段，带日期与理由。
NOISE_URL_PATTERNS: tuple[str, ...] = (
    # 2026-11-27（批 BB1′）：vite preview 里没有后端，GET /laoyou-api/* 必然 404
    "/laoyou-api/",
)


def on_console(sink: list) -> typing.Callable:
    """`page.on("console", on_console(sink))` —— 只收 error 级，连来源一起记。"""

    def handle(m) -> None:  # noqa: ANN001 —— playwright 的 ConsoleMessage
        if m.type != "error":
            return
        loc = getattr(m, "location", None) or {}
        url = loc.get("url", "") if isinstance(loc, dict) else ""
        sink.append({"text": m.text, "url": url})

    return handle


def is_noise(entry) -> bool:  # noqa: ANN001
    """来源命中 `NOISE_URL_PATTERNS` 的那条（预览里没有后端，必然 404）。"""
    if isinstance(entry, dict):
        url = entry.get("url", "")
        return any(pat in url for pat in NOISE_URL_PATTERNS)
    # 老写法只存了字符串，认不出来源 —— 当成真错误，不放过
    return False


def noise_patterns() -> list:
    """给自检用：当前认哪些来源片段（bt_probe 会读它做「加第二类会不会生效」的证明）。"""
    return list(NOISE_URL_PATTERNS)


def noisy(entries: list) -> list:
    """真正的问题（已剔掉 `/laoyou-api/` 的 404）。"""
    return [e for e in entries if not is_noise(e)]


def texts(entries: list) -> list:
    """打日志用：把 entry 还原成字符串。"""
    return [e.get("text", "") if isinstance(e, dict) else str(e) for e in entries]
