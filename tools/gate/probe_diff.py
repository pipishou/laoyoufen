# -*- coding: utf-8 -*-
"""判别力公用件（批 MB6′，解 P757）。

## 为什么要有这个文件

探针里的「判别力」判据通常是：把产品代码临时改回坏的样子，再跑一次，断言变红。
可是如果**注入的不是当年那个病**，产物不会变，判据却照样「红了」——于是绿得毫无意义。

批 MB5′ 就踩过两次：
- `grid-template-rows: auto auto 1fr` 这一句在 375×667 上已经不是病根（真病根是顶栏份额 0.275），
  注进去前后量出来一模一样；
- 给 `#float` 注 `align-items:center`，可它此时已经是 `flex-direction: column`，
  `align-items` 管的是横轴，注了也不动。

两次都是「注入前后读数完全一样」，却因为断言写成了「应该变红」而报绿。
这个模块就是拿来堵这个洞：**注入前后必须有可见差，否则直接判「注入的不是那个病」**。
"""

from __future__ import annotations

from typing import Iterable, Mapping


class InjectionNotFound(AssertionError):
    """注入前后没有可见差 ⇒ 注入的不是那个病，判别力不成立。"""


def _numbers(obj) -> Iterable[float]:
    if isinstance(obj, bool):
        return
    if isinstance(obj, (int, float)):
        yield float(obj)
    elif isinstance(obj, Mapping):
        for v in obj.values():
            yield from _numbers(v)
    elif isinstance(obj, (list, tuple)):
        for v in obj:
            yield from _numbers(v)


def diff_summary(before, after, eps: float = 1.0) -> list[str]:
    """列出所有「差得超过 eps」的数值字段，形如 `hud.0.slider.h: 10.9 → 44.0`。"""
    out: list[str] = []
    _walk(before, after, "", eps, out)
    return out


def _walk(a, b, path: str, eps: float, out: list[str]) -> None:
    if isinstance(a, Mapping) and isinstance(b, Mapping):
        for k in a:
            if k in b:
                _walk(a[k], b[k], f"{path}.{k}" if path else str(k), eps, out)
        return
    if isinstance(a, (list, tuple)) and isinstance(b, (list, tuple)):
        for i, (x, y) in enumerate(zip(a, b)):
            _walk(x, y, f"{path}[{i}]", eps, out)
        return
    if isinstance(a, (int, float)) and not isinstance(a, bool) \
            and isinstance(b, (int, float)) and not isinstance(b, bool):
        if abs(float(a) - float(b)) > eps:
            out.append(f"{path}: {a} → {b}")


def assert_injection_changes(before, after, eps: float = 1.0, what: str = "") -> list[str]:
    """断言注入前后有可见差；返回差异清单（方便探针打印出来当证据）。

    没有差就抛 `InjectionNotFound` —— 这不是产品的问题，是**判别力本身不成立**。
    """
    diffs = diff_summary(before, after, eps)
    if not diffs:
        raise InjectionNotFound(
            "注入前后读数完全一致 —— 注入的不是那个病"
            + (f"（{what}）" if what else "")
        )
    return diffs
