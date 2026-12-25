"""MB90′ / P1420：源码消融的可复算契约。

只做四件事：确认连的是 Vite dev；按原始字节改写且锚点必须恰一次；等到 dev
真正返回含改写的新模块才允许开跑；finally 写回原字节并核对 SHA-256。
它不创造红、不判断断言是否有效——有效红 / 设施红仍由各探针据原始读数区分。
"""
from __future__ import annotations

import hashlib
import time
from pathlib import Path
from typing import Iterable
from urllib.parse import urlsplit, urlunsplit
from urllib.request import Request, urlopen


class MutationContractError(RuntimeError):
    """设施不满足契约（不是产品断言红）。"""


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _origin(base: str) -> str:
    u = urlsplit(base)
    if u.scheme not in ("http", "https") or not u.netloc:
        raise MutationContractError(f"bad dev url: {base!r}")
    return urlunsplit((u.scheme, u.netloc, "/", "", ""))


def _get(url: str, timeout: float = 12.0) -> tuple[str, bytes]:
    req = Request(url, headers={"Cache-Control": "no-cache"})
    with urlopen(req, timeout=timeout) as r:  # noqa: S310 - caller explicitly gave local dev URL
        ctype = r.headers.get("content-type", "")
        return ctype, r.read()


def module_url(base: str, path: Path) -> str:
    game = Path(__file__).resolve().parents[2] / "game"
    rel = path.resolve().relative_to(game / "src").as_posix()
    return _origin(base) + "src/" + rel


def assert_dev(base: str) -> None:
    """dev 必须真的在服务源码；preview 的 SPA fallback 不能冒充。"""
    url = module_url(base, Path(__file__).resolve().parents[2] / "game/src/flow/shell.ts")
    try:
        ctype, body = _get(url + "?mb90_probe=dev")
    except Exception as exc:  # noqa: BLE001
        raise MutationContractError(f"dev source unavailable: {exc}") from exc
    if "javascript" not in ctype.lower() or b"data-flow" not in body:
        raise MutationContractError(f"not a Vite dev module: {url} ctype={ctype!r} bytes={len(body)}")


def _transformed(base: str, path: Path, nonce: str) -> bytes:
    ctype, body = _get(module_url(base, path) + "?mb90_probe=" + nonce)
    if "javascript" not in ctype.lower() or not body:
        raise MutationContractError(f"dev module response invalid ctype={ctype!r} bytes={len(body)}")
    return body


def _eol_text(raw: bytes, force_crlf: bool | None = None) -> str:
    text = raw.decode("utf-8")
    # 源文件决定换行风格；锚点与替换文本都跟随它，不按各自的换行猜。
    norm = text.replace("\r\n", "\n").replace("\r", "\n")
    crlf = ("\r\n" in text) if force_crlf is None else force_crlf
    return norm.replace("\n", "\r\n") if crlf else norm


def build_mutation(raw: bytes, replacements: Iterable[tuple[str, str]], name: str = "source") -> bytes:
    """纯字节变换：锚点必须各恰一次，保留原换行风格，且至少改变一个字节。"""
    crlf = b"\r\n" in raw
    text = _eol_text(raw, crlf)
    for old, new in replacements:
        old2 = _eol_text(old.encode("utf-8"), crlf)
        new2 = _eol_text(new.encode("utf-8"), crlf)
        count = text.count(old2)
        if count != 1:
            raise MutationContractError(f"anchor count={count} in {name}: {old[:70]!r}")
        text = text.replace(old2, new2, 1)
    mutated = text.encode("utf-8")
    if mutated == raw:
        raise MutationContractError("mutation changed no bytes")
    return mutated


class SourceMutation:
    """with 块内源码已改、dev 已加载；离开时无论红/异常都按原字节还原并自证。"""

    def __init__(self, base: str, path: Path, replacements: Iterable[tuple[str, str]]):
        self.base, self.path = base, path
        self.replacements = list(replacements)
        self.original = b""
        self.mutated = b""
        self.before_sha = ""
        self.after_sha = ""
        self.baseline_transform_sha = ""
        self.mutated_transform_sha = ""
        self.restored = False

    def __enter__(self) -> "SourceMutation":
        assert_dev(self.base)
        self.original = self.path.read_bytes()
        self.before_sha = sha256(self.original)
        self.mutated = build_mutation(self.original, self.replacements, self.path.name)
        self.after_sha = sha256(self.mutated)
        nonce = f"{time.time_ns()}"
        before = _transformed(self.base, self.path, "before_" + nonce)
        self.baseline_transform_sha = sha256(before)
        self.path.write_bytes(self.mutated)
        try:
            deadline = time.monotonic() + 35.0
            after = before
            while time.monotonic() < deadline:
                after = _transformed(self.base, self.path, str(time.monotonic_ns()))
                if after != before:
                    break
                time.sleep(0.2)
            else:
                raise MutationContractError("dev transform still equals pre-mutation module after 35s")
            self.mutated_transform_sha = sha256(after)
            return self
        except BaseException:
            self.restore()
            raise

    def restore(self) -> bool:
        if not self.original:
            return False
        self.path.write_bytes(self.original)
        self.restored = sha256(self.path.read_bytes()) == self.before_sha
        if not self.restored:
            raise MutationContractError(f"restore SHA mismatch for {self.path}")
        return True

    def __exit__(self, exc_type, exc, tb) -> bool:
        restored = self.restore()
        # 只等原模块可再次被 dev 返回；不为了绿补任何等待。
        deadline = time.monotonic() + 15.0
        while time.monotonic() < deadline:
            try:
                body = _transformed(self.base, self.path, str(time.monotonic_ns()))
                if sha256(body) == self.baseline_transform_sha:
                    break
            except Exception:  # noqa: BLE001
                pass
            time.sleep(0.2)
        print(f"MUTATION-CONTRACT {self.path.name} sha {self.before_sha[:12]}->{self.after_sha[:12]} "
              f"transform {self.baseline_transform_sha[:12]}->{self.mutated_transform_sha[:12]} "
              f"dev-loaded=true restored={restored} sha={sha256(self.path.read_bytes())[:12]}", flush=True)
        return False

    def witness(self) -> dict:
        return {
            "file": str(self.path), "before_sha256": self.before_sha, "mutated_sha256": self.after_sha,
            "baseline_transform_sha256": self.baseline_transform_sha,
            "mutated_transform_sha256": self.mutated_transform_sha,
            "dev_loaded": bool(self.mutated_transform_sha and self.mutated_transform_sha != self.baseline_transform_sha),
            "restored": self.restored, "restored_sha256": sha256(self.path.read_bytes()) if self.path.exists() else "",
        }
