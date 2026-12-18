# 批 MB71′ 任务书（fork51）· 探针卫生：命中多点 / 证据目录 / 默认 URL / watchdog / 长跑解码

> 派活方：主窗｜日期：2026-12-18｜来源：MB66′–MB70′ 收口时开的缺口（P1279、P1280、P1298、P1292、P1261、P1300、P1301）。这批**只动探针与门脚本**，不改产品代码（`game/src/**` 一个字节都不改）。

## 〇 工作树与分支

- 工作树：`D:\项目\REA\REA\重构\老友粉店\.agents\worktrees\fork51`（旧树已回收勿引用）
- 起手：`git checkout -B batch/mb71-probe-hygiene main`（main = `30419b86`，先 `git fetch` 不够就本地 main）
- 端口：dev **4249** / preview **4250**（`--strictPort`，用完自停）
- 只许写：`tools/gate/mobile_probe.py`、`tools/gate/mb66_probe.py`、`tools/gate/mb59_probe.py`、`tools/gate/mb68_probe.py`、`tools/gate/playthrough_gate.py`、`game/tools/mb71.test.ts`、`docs/批MB71-探针卫生-2026-12-18.md`、`game/data/evidence/mb71-2026-12-18/`
- 不许写：`game/src/**`、别的工作树、`docs/ACCEPTANCE.md`、`.junshi/ledger.md`、`runs/**`
- 新缺口号从 **P1303** 起，最多 **P1307**

## 一 要做的七条（先读源码核实现状，别照抄）

1. **P1279 · 命中检测只测中心点**：`tools/gate/mb66_probe.py` 的命中断言只看控件中心一点 —— 被压住的只是边缘 15px 时中心仍在可点区，命中断言不会红（MB66 那批靠 `m66_overlap` 才抓到）。改：每个可见控件取多点（≥5 点：中心 + 四角内缩 15% 或四边中点），任一点 `elementFromPoint` 不是自身/子节点就报；并加 `--mutate hit`（注入只盖住非中心区域的一条覆盖层）→ 必红。
2. **P1280 · 旧证据目录被新探针覆盖**：`tools/gate/mobile_probe.py` 的 `EVID` 写死 `game/data/evidence/mobile-2026-12-17/`，每跑一次就重写旧批的 32 个 tracked 文件。改：`--slug`（或 env）决定目录，默认 `game/data/evidence/mobile-2026-12-18/`；跑一次后旧目录 mtime 不变。
3. **P1298 · 探针默认 URL 写死在别批端口**：`tools/gate/mobile_probe.py:50` 默认 `http://localhost:4254/`。改：默认 `http://localhost:4250/`，并支持 `PW_URL`/`--url` 覆盖；在 4250 上有服务时不传参数就能跑。
4. **P1292 · mb68_probe 没接 watchdog**：`tools/gate/mb68_probe.py` 接 `probe_watchdog.arm("mb68")`（同别批写法）。
5. **P1261 · mb59_probe --mutate 红样写死旧目录**：`tools/gate/mb59_probe.py` 的 `--mutate` 红样落到旧目录 `game/data/evidence/mb59-2026-12-17/`。改：跟 `--evid`/批次目录一致，不覆盖旧批证据。
6. **P1300 · 长跑脚本 GBK 解码炸**：`tools/gate/playthrough_gate.py` 的 `busy_neighbours()` 用 `text=True` 读 powershell 输出；cmd 包装下 GBK 字节 → `UnicodeDecodeError` → stdout 为 None → `'NoneType' has no attribute 'splitlines'`。改：`errors="replace"`（或 bytes 解码）并失败兜底（读不到就返回空表 + 明确提示，不抛 AttributeError）；`game/tools/mb71.test.ts` 至少钉住「无异常、空值不崩」。
7. **P1301 · 长跑自检端口 4245–4248 撞残留 4246**：现在 exit 4 只写 `port=4246 pid=…`。改：提示里带占用命令（可读），并给 `--allow-busy`（跳过自检继续）或自动挑空闲端口之一；默认行为不变（仍保护端口冲突）。

## 二 交付判据

- 在 main（`30419b86` + 本批改动）上：`mobile_probe` 仍 117/117（条数不降）、`mb66_probe` 全绿（含新多点命中判据）；`--mutate hit` 红样落证据（文本 + 说明）
- 旧证据目录跑后 mtime 不变（留截图/日志）
- `mb68_probe` 在 4250 上跑通 13/13（或至少接上 watchdog 后不报错）
- `mb59_probe` 红样落新目录
- `playthrough_gate.py` 不再抛 UnicodeDecodeError / AttributeError（用 GBK 字节模拟或直接说明）
- tsc 0 · vitest 全量（新增例 +2 以上）· 不改产品源码（`git diff main -- game/src` 为空）
- 新探针 mb71（如需）全 true；新缺口记 P1303 起

## 三 交付物

- 改动 + `game/tools/mb71.test.ts` + 红样/日志落 `game/data/evidence/mb71-2026-12-18/`
- `docs/批MB71-探针卫生-2026-12-18.md`（现状 / 改法 / 判据 / 探针清单 / 红样 / 新缺口 / 复现命令）
- 分支 commit（别 push main）；回执五段式 + commit sha + 树是否干净 + 端口是否已停

## 四 别做的事

- 不改 `game/src/**`、不改 `docs/ACCEPTANCE.md` / `.junshi/ledger.md`、不跨窗、不自建窗
- 不把旧批证据目录里已有文件删掉（只改路径逻辑）
