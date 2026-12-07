# 批 MB12′ 交付（WebKit 探针补强 · P813 + P815 + P816）

- 分支：`batch/webkit-tight`（worktree `fork33`），起点 `c4d1c63`
- commit：**17b2e74**（`batch/webkit-tight`，未 push）
- 文档：`docs/WebKit补强MB12′-2026-12-07.md`
- 证据：`game/data/evidence/mb12b-2026-12-07/`（trace 15 MB **未入库**）

## 1. 改了什么（逐文件带行号）

| 文件 | 改动 |
| --- | --- |
| `tools/gate/ios_probe.py` | `DEFAULT_VIEWPORTS` / `parse_viewports()` / `vp_tag()`（约 `:200-215`）；`main()` 多档循环 `:529-545`；`SCROLL_MAX_STEPS 40 → 56`；`SCROLL_PANEL` 改为 `(stepIn) => …` 并新增 `PANEL_GEOM`；`scan_panel` 按 `(sh−ch)/(cap−2)` 兜底步长；`CONSOLE_ALLOW` / `console_allowed()` / `console_split()` / `console_clean`；`--trace` 与 `ctx.tracing.start/stop`（`:383`、`:443`）；`--inject-404`；`shot_path` 改看「默认视口」 |
| `tools/gate/mb12b_probe.py` | 新建，14 条判据（A4 / B2 / C5 / D2 / E1） |
| `game/tools/mb12b.test.ts` | 新建，4 例结构契约；含手写 Python 注释剥离器（只剥 `#`、保留 `r"""…"""` 里的 JS） |
| `docs/WebKit补强MB12′-2026-12-07.md` | 新建，十一节 |

`game/src/**` **零改动**（`a_scope_ok`：45 个改动文件里 `game/src` 0 个）。

## 2. 判据读数（14/14 true）

```
a_viewport_flag      · [(320,640)] · 双档 True · 越界 SystemExit · 默认 [(393,852)]
a_trace_flag         · arg/start/stop/bytes 全有
a_console_whitelist  · 白名单 1 条且写了原因 · 未知判红 True · 接口放行 True
a_scope_ok           · 45 文件 · game/src 0 · 禁碰 0
b_mb12b_tests        · 4 passed · rc 0
b_tsc                · rc 0
c_shop_320           · 92 枚 · 不达标 0 · 滚 50 步 · 到底 True
c_recipe_320         · 43 枚 · 不达标 0 · 滚 13 步 · 到底 True
c_iphone_repeat      · rc 0/0 · shop 93/93 · recipe 45/45 · steps 32/32
c_unknown_404_red    · rc 1 · console_clean False · 判红 1 条
c_trace_written      · trace-320x640.zip · 15,246,966 B（>10 KB）
d_floor_removed      · 320 shop 不达标 0 → 70
d_scroll_from_top    · 不归零 90 类/46 步 vs 归零 92 类/50 步
e_probe_json         · 落盘 13 条（本轮此前 13）· 全 true
```

- `python -X utf8 tools/gate/mb12b_probe.py --url http://localhost:4247/` → **14 / 14 true**（154 s）
- `npx.cmd vitest run --no-file-parallelism tools/mb12b.test.ts` → **4 passed**
- `npx.cmd tsc --noEmit` → **rc 0**
- 回归：`python -X utf8 tools/gate/mb11b_probe.py` **全绿**（`上限 56` / `池 93 枚 · 不达标 0`），跑完已 `git checkout --` 还原它覆盖的上一批证据。

## 3. P813 改前 / 改后（320×640）

| | 控件数 | 不达标 | 滚 | 到底 | `scroll` |
| --- | --- | --- | --- | --- | --- |
| 改前（cap 40） | 48 | 0 | 40 | **False** | before 28,470 / top 29,200 / sh 37,059 / ch 859 |
| 改后（cap 56 + 兜底步长） | **92** | 0 | **50** | **True** | 每步 0.85×ch≈730，第 50 步到底 |

393×852 档没变：shop 93 / 32 步、recipe 45 / 8 步（与 MB11′ 基线一致）。

## 4. P815 自证

`--inject-404` → exit 1、`console_clean=False`、判红 1 条：
`{'text': 'iOS 探针自证：/__not_exist__.png 状态 200', 'url': ''}`。
状态是 200 说明 dev server 把未知路径回成 `index.html`；这档证明的是「白名单之外的 error 必判红」，
真 404 要在 preview 上验（记 P824）。

## 5. P816 trace

`trace-320x640.zip` 15,246,966 B，`sha256 29B561DC…B0B685B`；三次跑字节数 15,024,933 / 15,103,414 / 15,246,966
⇒ **trace 不逐位可复现**，判据只比「>10 KB 且结果里记的大小 == 磁盘大小」。15 MB 单文件**不入库**。

## 6. 判别力（注入前后）

1. `.pane button{min-height:0!important}` ⇒ `320 shop 不达标 0 → 70`
2. `scan_panel(..., reset_top=False)` 且先 `scrollTop=3000` ⇒ `90 类/46 步` vs 归零 `92 类/50 步`（差 2 类/4 步，偏钝，记 P827）

## 7. 新缺口

**P821** 判据名只在第一个视口不带后缀（单跑 320 档与 393 档同名，json 分不清档位）·
**P822** trace 15 MB 无入库/保留规矩 · **P823** 白名单按子串匹配（应 origin+path 精确）·
**P824** `--inject-404` 在 dev server 下是 200（真 404 要在 preview 验）·
**P825** 320 与 393 判据集合不同、跨档不可比 · **P826** 320 截图名双档位 `01-webkit-hud-393x852-320x640.png` ·
**P827** `d_scroll_from_top` 差异接近噪声。

## 8. 最容易被合并冲回去的两处

1. **`SCROLL_MAX_STEPS = 56` + 按页高兜底步长**：后人容易改回 40（393 档「也跑得通」）。守它的是
   `mb12b.test.ts`（>0 且 ≤60、必须有 `SCROLL_MAX_STEPS - 2` 兜底）与 `c_shop_320`。
2. **`shot_path` 的「默认视口」判定**：重构时把 `primary = i == 0` 一个变量两用，320 档截图又会顶 393 的名字，
   而机器判据全绿。守它的是文档第二节与证据文件名 `05-webkit-shop-320x640.png`。

## 9. 过程事故 / 环境

- 主窗当时在跑 `playthrough_gate.py --url 4246 --minutes 5`（17:59 起），CPU 被拉满，
  我的探针**卡在 `--inject-404` 那一步 10 分钟没输出**（不是报错，是挂住）。给 `sh()` 加超时返回 rc=-9、
  `run_ios()` 超时 600 s，等长跑门结束后重跑才干净 —— 与 AGENTS.md 记的「长跑门吃 CPU」同因。
- `write` 工具写 `.tmp_*.py` 时 PowerShell 重定向会把中文写坏 ⇒ 一律 `write` 落盘再 `python -X utf8` 跑。
- `e_probe_json` 首版读 `probe.json` 读到空（文件在 `main()` 末尾才写）⇒ 改成先 `dump()` 再跑 `part_e()`。
