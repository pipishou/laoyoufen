# -*- coding: utf-8 -*-
"""验收用：像素 UI 的四条硬不变量 + 布局证据。"""
import io
import os
import re
from pathlib import Path

ROOT = Path(r"D:\项目\REA\REA\重构\老友粉店")
UI = ROOT / "game" / "src" / "ui"
HEX = re.compile(r"#[0-9a-fA-F]{3,8}\b")


def lit_hex(path):
    s = io.open(path, encoding="utf-8").read()
    # 去掉 /* :root ... */ 那一段后统计字面色值
    body = re.sub(r"(?s)/\*[^*]*12 色板.*?\*/", "", s)
    root = re.search(r"(?s):root\s*\{.*?\n\}", body)
    if root:
        body = body.replace(root.group(0), "")
    return HEX.findall(body)


print("== 1. 字面色值（应当只剩像素阴影 rgba/0）==")
total = 0
for f in sorted(os.listdir(UI)):
    if not f.endswith(".css"):
        continue
    hits = lit_hex(UI / f)
    if hits:
        total += len(hits)
        print("  %-22s %d %s" % (f, len(hits), sorted(set(hits))[:6]))
print("  合计", total)

pal = io.open(UI / "hud.css", encoding="utf-8").read()
root = re.search(r"(?s):root\s*\{(.*?)\n\}", pal)
print("\n== 2. 12 色板唯一真源 ==")
tokens = re.findall(r"--([a-z0-9\-]+):\s*#[0-9a-fA-F]{6}", root.group(1)) if root else []
print("  hud.css :root 色 token", len(tokens), tokens)

print("\n== 3. 图标图集 ==")
ic = io.open(UI / "icons.ts", encoding="utf-8").read()
names = re.findall(r'^\s*\|\s*"([a-z]+)"', ic, re.M)
print("  IconName 条目", len(names), names)
print("  <symbol", ic.count("<symbol"), " mountIcons", "mountIcons" in ic)

print("\n== 4. 像素字体与动效 ==")
px = io.open(UI / "pixel.css", encoding="utf-8").read()
print("  @font-face", "@font-face" in px, "| woff2 引用", "fusion-pixel" in px)
print("  image-rendering: pixelated", px.count("pixelated"))
css_all = "".join(io.open(UI / f, encoding="utf-8").read() for f in os.listdir(UI) if f.endswith(".css"))
print("  @keyframes 条数", len(re.findall(r"@keyframes\s+([a-zA-Z0-9_-]+)", css_all)))
print("  prefers-reduced-motion", css_all.count("prefers-reduced-motion"))
print("  steps( 硬切帧", css_all.count("steps("))

print("\n== 5. 面板与页签 ==")
# 批 BV′ 把 panels.ts 拆成 panels.ts（装配）+ panels/*.ts（七个页签）之后，
# 只读 panels.ts 会让下面三条**静默归零**（本次实测 sechd 62→0、icon( 58→0、data-act 50→0）。
# 归零不是「变好了」，是「看不见了」——必须连拆出来的目录一起读。
PN_FILES = [UI / "panels.ts"] + sorted((UI / "panels").glob("*.ts")) if (UI / "panels").is_dir() else [UI / "panels.ts"]
# 批 BW′：`*.test.ts` 不是面板代码。批 BX′ 加了 `panels/perk.test.ts` 之后这里从 14 个文件
# 变 15 个 —— 计数没变，但「读数来源」的口径被测试文件稀释了，等于给下一次静默归零留了口子。
PN_FILES = [p for p in PN_FILES if not p.name.endswith(".test.ts")]
pn = "".join(io.open(p, encoding="utf-8").read() for p in PN_FILES)
print("  读数来源", len(PN_FILES), "个文件", [p.name for p in PN_FILES])
print("  sechd 段数", pn.count('class="sechd'), "| icon( 调用", pn.count("icon("))
print("  data-act 种类", len(set(re.findall(r'data-act="([a-z]+)"', pn))))
