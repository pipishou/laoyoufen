# fork39 交付摘要 · 批 MB18′（P877 + P871）

- 10:02 改 `playthrough_gate.py`：`busy_neighbours()` 非 Windows 走 `ps`，新增 `parse_ps_procs()`；`port_owners()` 非 Windows 走 `lsof`，新增 `parse_lsof_listen()`
- 10:05 改 `event_census.py`：口径写死 chars，加 `cjk`/`bytes`/`lines320` 三列、`--metric`、`--check`
- 10:07 `game/tools/mb18b.test.ts` 8 例全过；`mb17b.test.ts` 4 例仍过（兼容没破）
- 10:09 `tools/gate/mb18b_probe.py` 20/20 true（首跑 19/20，红的是 `a_preflight_format` 把 docstring 里的字符串也数进去了）
- 10:11 文档 `docs/端口与口径MB18′-2026-12-09.md` 十一节落盘
- 10:12 tsc rc=0；准备 commit

## ① 开工现场

- worktree `D:\项目\REA\REA\重构\老友粉店\.agents\worktrees\fork39`，分支 `batch/ports-posix`，起点 `471aaae`
- `game/node_modules` junction 在、**无 `game/dist`**；本批不需要 dev server（判据都在纯函数与源码层面）
- 改动文件：`tools/gate/playthrough_gate.py`（M）、`tools/gate/event_census.py`（M）
- 新建：`tools/gate/mb18b_probe.py`、`game/tools/mb18b.test.ts`、`docs/端口与口径MB18′-2026-12-09.md`、`game/data/evidence/mb18b-2026-12-09/mb18b_probe/{probe,census}.json`、本文件
- **`game/src/**` 改动 0 个**（探针 `g_no_product_code` 钉着）

## ② 改了什么（逐文件逐函数带行号）

### `tools/gate/playthrough_gate.py`

| 行 | 内容 |
| --- | --- |
| `:79 busy_neighbours()` | 删掉 `if os.name != "nt": return []`，改成 `ps -eo pid=,args=`（`PS_FORMAT`）→ `parse_ps_procs(out)`；Windows 分支只把 `keys` 换成 `BUSY_KEYS` |
| `:295 BUSY_KEYS` | `("standin.probe", "probe:standin", "vitest")` —— 两个平台共用一份 |
| `:384 parse_ps_procs(out, keys=BUSY_KEYS)` | 新增纯函数：复用 `parse_ps_rows()`，命中返回整行命令行，`hits[:4]` |
| `:178 parse_lsof_listen(out, ports)` | 新增纯函数：端口表过滤 + `name` 取 `COMMAND` + 去 `lsof` 自己 + `(port,pid)` 去重；输出 `port=%d pid=%d name=%s` |
| `:222 port_owners()` | 非 Windows 走 `lsof -nP -iTCP -sTCP:LISTEN`（`:236`）→ `parse_lsof_listen(out, ports)` |
| 未动 | `preflight_issues()`（`:358` 起）、`DEFAULT_GATE_PORTS = "4245-4248"`、`stray_*`、`wait_quiet()` |

### `tools/gate/event_census.py`

| 行 | 内容 |
| --- | --- |
| `:16-21` | 口径段（docstring）：chars 主口径 / 折算行只作旁证 / cjk 的用途 |
| `:45-49` | `METRICS`、`LINES320_FOLD = 22`、`CJK_RE`、`EXPECT = {"count": 83, "min": 20, "median": 31, "max": 73}` |
| `:57 cjk_count()` / `:62 lines320()` | 两个纯函数（`lines320` 向上取整、不足一行按一行算） |
| `:111 stats()` / `:121 build(files, metric)` | 四数一次给；`byMetric` 给全四种口径；`longest/top5` 按 `metric` 排序 |
| `:148 check(res)` | `--check` 判定本体（纯函数），返回差在哪；`cjk > chars` 也算差 |
| `:174 --metric` / `:176 --check` | 新参数；`:188` 打印口径行；`:216/:220` 打印不过/过 |
| 保留 | `bodyChars` 作 `chars` 别名（`mb17b` 探针与测试按老名字读）；`--quiet` 首行格式逐字不变 |

## ③ 判据读数

P877：① `busy` 样本 4 行 → 命中 2 行（vitest、standin.probe）；② `lsof` 样本 `4245-4248` → 1 条
`port=4247 pid=27432 name=node`，加 4310/9999 → 3 条，lsof 自己 → 0 条，v4+v6 → 1 条；
③ `[]` 兜底在（本机触发不到）；④ 本机 `port_owners()`/`busy_neighbours()` 都返 `[]` 不抛，
注入 owners 时 `preflight_issues` → 0 条；⑤ 测试 8 例；⑥ 探针 20/20。

P871：⑦ 口径句在 `event_census.py:16-21`；⑧ `--json` 每条四列齐、`cjk ≤ chars` 全满足；
⑨ `--check` rc=0，`83 · min 20 · 中位 31 · max 73 · 均值 34.5`；⑩ 对照表（chars 31/73 · cjk 27/64 ·
bytes 93/217 · lines320 2/4）；⑪ 两条判别力都翻红。

## ④ 判别力（注入前后两个数）

| 判别力 | 前 | 后 |
| --- | --- | --- |
| `d_no_port_filter` | 1 条 | 4 条（+4310 / +4246 / +9999） |
| `d_no_trailing_space` | `preflight_issues` 0 条 | 1 条「端口被占 port=4247,pid=1 name=node（不是 --url 那个端口）」 |
| `d_drop_vitest_key` | 2 条 | 1 条 |
| `f_check_red_lines320` | rc 0 | rc 1 · `median 2 ≠ 基线 31` |
| `f_check_red_bytes` | rc 0 | rc 1 · `median 93 ≠ 基线 31` |

## ⑤ 测试与探针

- `npx tsc --noEmit` **rc=0**
- `npx vitest run tools/mb18b.test.ts --no-file-parallelism` → **8 passed**
- 回归：`tools/mb17b.test.ts` → **4 passed**（census 改了还兼容）
- `python -X utf8 tools/gate/mb18b_probe.py` → **20/20 true**（A4 · B1 · C3 · D3 · E1 · F7 · G1）
- 证据：`game/data/evidence/mb18b-2026-12-09/mb18b_probe/probe.json` + `census.json`

## ⑥ 没做什么

- 没跑 build / eye_gate / ai_gate / playthrough_gate / framediff / deploy / 替身（任务书禁）
- 没起 dev server（本批判据不需要界面，端口 4247 全程没占）
- 没碰 `game/src/**`、`mb18_probe.py`、`tap_*.py`、`mb17*.py`、`mb16*.py`、ACCEPTANCE、ledger、deploy、sw.js、.gitignore
- 没 push

## ⑦ 新缺口（P880 起）

P880 `chars` 不剥标签（当前 0 条含 `<`，将来失真）· P881 `parse_ps_procs` 子串匹配仍会误报路径里带
`vitest` 的进程 · P882 `lsof` 的 `COMMAND` 截断 9 字符（`name=Google`）· P883 探针里的反事实函数是抄的、
生产解析器加规则它不跟 · P884 口径句没进 ACCEPTANCE · P885 `LINES320_FOLD = 22` 与字号地板耦合。

每条判据与「为什么现在不做」写在文档 §九。

## ⑧ 诚实声明

1. POSIX 分支**没有在 macOS / Linux 上真跑过** —— 本机 Windows，只喂了真 macOS 样本字符串验两个纯函数；
   `ps`/`lsof` 的调用行与 `except` 兜底**未被执行**。
2. 「剥标记」当前是空操作（83 条正文 `<` 出现 0 次），已记 P880，没假装验过。
3. `lsof` 样本是我按真实输出形状手写的（表头、`(LISTEN)`、`*:PORT`、IPv4/IPv6 两行），不是从 macOS 机器上抓的。
4. `--check` 的「不过」块打印在最长正文之后，按 `tail` 读日志会先看到正文。

## ⑨ commit 与分支

- 分支 `batch/ports-posix`，**未 push**
- commit：`1583193`（`feat(gate): batch MB18' - POSIX 端口/邻居进程 (P877) 与事件正文口径 (P871)`）
