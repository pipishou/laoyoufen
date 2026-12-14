# -*- coding: utf-8 -*-
"""`judged_at` 公共采集（判据·7 的落地件，批 MB44′ 抽出）

为什么要有这个模块
------------------
`docs/23` §六 `判据·7`：凡判「点得到 / 可见 / 不被遮挡」，必须写清 **视口 + 屏 + 滚动位置 +
判前是否把目标滚进视口**。批 MB43′ 第一次把这四样写成证据字段时，`scrolled_into_view_before_judging`
是**直接写 `true`** 的（只要调过 `scrollIntoView` 就算）—— 实测两个视口 `scroll=0`，那个字段没有判别力。
本模块把它改成**由前后两次 `scrollTop` 差值推出**：差值 ≠ 0 才算「真滚过」，否则 `false`，并在 detail
里写「目标本来就在视口内（`scrollTop` 前后都是 0）」。

用法
----
    import judged_at
    ja = judged_at.collect(pg, ".fzbtn", label="mb30/720x405", expect="none")
    print(judged_at.suffix(ja))          # @720x405 landscape scroll=0
    payload["judged_at"] = [ja, ...]

`container` 的取值（**优先级写死，别猜**）：
    ".modalbody"        —— 面板正文真的可滚时
    "<最近的祖先选择器>" —— 目标的祖先里第一个可滚的
    "body" / "html"     —— 逐层往上
    "none"              —— 全链路都不可滚（= 内容不超出视口，判在当前位置）
探针自己声明期望值（`EXPECT_CONTAINER = ".modalbody"` 之类），模块回 `container_matches`；
**不许**写成「有可滚容器就算过」。
"""
from __future__ import annotations

JS = r"""
(sel) => {
  const tagOf = (n) => {
    if (!n || n.nodeType !== 1) return "?";
    const cls = typeof n.className === "string"
      ? n.className.trim().split(/\s+/).filter(Boolean).join(".") : "";
    return n.tagName.toLowerCase() + (cls ? "." + cls : "") + (n.id ? "#" + n.id : "");
  };
  // `key`：给期望值用的选择器形状（#id → .首个类 → 标签名）。
  // 探针里写死的是 `.modalbody` / `body` / `none` 这种，所以 key 必须短且稳定，
  // 不能带标签前缀（`.modalbody` 不是 `div.modalbody`）。
  const keyOf = (n) => {
    if (!n || n.nodeType !== 1) return "?";
    if (n.id) return "#" + n.id;
    const cls = typeof n.className === "string"
      ? n.className.trim().split(/\s+/).filter(Boolean) : [];
    if (cls.length) return "." + cls[0];
    return n.tagName.toLowerCase();
  };
  const boxOf = (n) => ({
    sel: tagOf(n),
    key: keyOf(n),
    scrollTop: Math.round(n.scrollTop || 0),
    scrollHeight: Math.round(n.scrollHeight || 0),
    clientHeight: Math.round(n.clientHeight || 0),
    scrollable: (n.scrollHeight || 0) > (n.clientHeight || 0) + 1,
  });
  const rectOf = (n) => {
    if (!n) return null;
    const b = n.getBoundingClientRect();
    return { x: +b.x.toFixed(1), y: +b.y.toFixed(1), w: +b.width.toFixed(1), h: +b.height.toFixed(1) };
  };

  const target = sel ? document.querySelector(sel) : null;

  // 候选容器：.modalbody → 目标祖先（由近到远）→ body → html，去重保序
  const cands = [];
  const add = (n) => { if (n && cands.indexOf(n) < 0) cands.push(n); };
  add(document.querySelector(".modalbody"));
  let a = target;
  let guard = 0;
  while (a && guard < 14) { add(a); a = a.parentElement; guard++; }
  add(document.body);
  add(document.documentElement);

  const readTops = () => cands.map((n) => Math.round(n.scrollTop || 0));
  const before = readTops();
  const beforeRects = { target: rectOf(target), inView: target ? (() => {
    const r = target.getBoundingClientRect();
    return r.y >= -1 && r.y + r.height <= innerHeight + 1;
  })() : null };

  let invoked = false;
  if (target) {
    try { target.scrollIntoView({ block: "nearest", inline: "nearest" }); invoked = true; } catch (e) {}
  }
  const after = readTops();
  const delta = cands.map((n, i) => after[i] - before[i]);
  const scrolledBy = delta.reduce((s, d) => s + Math.abs(d), 0);

  const boxes = cands.map(boxOf);
  const pick = (pred) => { for (let i = 0; i < boxes.length; i++) if (pred(boxes[i])) return boxes[i]; return null; };
  const firstScrollable = pick((b) => b.scrollable);
  const modal = boxes.find((b) => b.sel.indexOf("modalbody") >= 0 && b.scrollable);
  const body = boxes.find((b) => b.key === "body" && b.scrollable);
  const html = boxes.find((b) => b.key === "html" && b.scrollable);
  // 期望值口径：容器用 `key`（#id / .首个类 / 标签名），与探针里写死的 `.modalbody` / `body` / `none` 一致
  let container = "none";
  if (modal) container = modal.key;
  else if (firstScrollable) container = firstScrollable.key;
  else if (body) container = "body";
  else if (html) container = "html";

  const prim = firstScrollable || null;
  // 「文档级能不能滚」不能看 html/body 的 scrollHeight 猜（body 544 > 320 但被 html 裁掉，
  // 视口其实滚不动）。**实测**：试着把窗口滚 50px，看 scrollY 动不动，然后滚回原位。
  let viewportScrollable = false;
  try {
    const y0 = window.scrollY || window.pageYOffset || 0;
    window.scrollTo(0, y0 + 50);
    const y1 = window.scrollY || window.pageYOffset || 0;
    viewportScrollable = Math.abs(y1 - y0) > 0;
    window.scrollTo(0, y0);
  } catch (e) {}
  return {
    viewport: innerWidth + "x" + innerHeight,
    stage: document.documentElement.getAttribute("data-stage"),
    target: target ? tagOf(target) : null,
    target_rect_before: beforeRects.target,
    target_in_view_before: beforeRects.inView,
    invoked_scroll_into_view: invoked,
    scroll_top_before: before,
    scroll_top_after: after,
    scroll_delta: delta,
    scroll_moved_by: scrolledBy,
    // 判据·7：只由前后差值推出，禁止直接写 true
    scrolled_into_view_before_judging: scrolledBy !== 0,
    container: container,
    scrollTop: prim ? prim.scrollTop : 0,
    scrollHeight: prim ? prim.scrollHeight : (window.innerHeight || 0),
    clientHeight: prim ? prim.clientHeight : (window.innerHeight || 0),
    any_scrollable: !!firstScrollable,
    // 视口级是否可滚（实测 scrollTo 试滚）。打烊单那种 `.daybody` 属**格内**滚动，不算。
    viewport_scrollable: viewportScrollable,
    // 兼容旧名：语义同 viewport_scrollable（实测值，不是 box 推断）
    document_scrollable: viewportScrollable,
    boxes: boxes,
  };
}
"""

MSG_NO_SCROLL = "目标本来就在视口内（scrollTop 前后都是 0）"


def collect(page, sel, label="", expect=None, wait_ms=0):
    """量一次 `judged_at`。`expect` 是探针写死的期望容器（`.modalbody` / `none` / `body` …）。"""
    if wait_ms:
        page.wait_for_timeout(wait_ms)
    ja = page.evaluate(JS, sel)
    ja["label"] = label
    ja["container_expected"] = expect
    ja["container_matches"] = (expect is None) or (ja.get("container") == expect)
    ja["scroll_note"] = ("真滚过：scrollTop 前 %s → 后 %s（Δ %s）"
                         % (ja.get("scroll_top_before"), ja.get("scroll_top_after"), ja.get("scroll_moved_by"))
                         if ja.get("scrolled_into_view_before_judging") else MSG_NO_SCROLL)
    return ja


def suffix(ja):
    """输出行末后缀：`@375x667 portrait scroll=299`（判据·7 的形状）。"""
    return "@%s %s scroll=%s" % (ja.get("viewport"), ja.get("stage"), ja.get("scrollTop"))


def line(ja):
    """一行可读摘要（进 detail）。"""
    return ("视口 %s · 屏 %s · 容器 %s · scrollTop=%s · 判前%s · %s"
            % (ja.get("viewport"), ja.get("stage"), ja.get("container"),
               ja.get("scrollTop"), "真滚过" if ja.get("scrolled_into_view_before_judging") else "没滚",
               ja.get("scroll_note")))


def check_container(ja, expect, name_prefix=""):
    """给探针用：容器对不上时返回 (False, 说明)，对上了返回 (True, 说明)。"""
    got = ja.get("container")
    if got == expect:
        return True, "%s容器对上（%s）" % (name_prefix, expect)
    return False, "%s容器对不上：期望 %s、实测 %s" % (name_prefix, expect, got)
