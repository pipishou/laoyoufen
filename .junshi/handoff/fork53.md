# 任务书 · 第四十七批 MB27′ · 副窗3（fork53 / `batch/mb27-probe-own`）

> 你干三条：**P995（探针 `--commit` 归属口径）+ P992（展开按钮首屏可见）+ P993（滚动暗示极矮档）**。
> 前一条是门的基础设施，后两条是 CSS 量尺 —— **都不许碰别人的文件**。

## 一、开工三读

```
1. AGENTS.md
2. docs/ACCEPTANCE.md §五（P995 在 `:566`、P992 在 `:563`、P993 在 `:564`）
3. .junshi/ledger.md 最后三行（末行 = 行 221）
```

开工自检三段式，回报三行。你的工作树是 `.agents\worktrees\fork53`，分支 `batch/mb27-probe-own`（起点 `70a5520`），旧树已回收勿引用。

## 二、缺口原文

- **P995**：探针的 `--commit` 判据只认「本窗那一次提交」：拿别的窗的提交号去跑会报越界（实测 `mb25d_probe --commit bfedd13` ⇒ 17/18，因为它数到了副窗3 的 `mb26d*`）｜判据：**判据里写清「谁的口径」，或按一张「窗位↔文件」表过滤**｜备注：归属表要随窗位维护。
- **P992**：展开按钮在正文末尾，20 条时在折叠线以下，不滚就看不到｜判据：**收起态下按钮首屏可见（不滚也能点）**｜备注：挪到底脚要动 `hud.css` 的 `.dayfoot` 段与底脚三件排布（MB25′ 刚定过换行规则）。
- **P993**：滚动暗示只量了 375×667 与 667×375，极矮档没量｜判据：**568×320 与 320×568 上暗示可见且不挡文字**｜备注：要另起一档量尺。

## 三、现状锚点（已核）

- `game/src/ui/hud.css:1918 .daybody {`（滚动容器，`:1925/:1928/:1932` 是三条 `::-webkit-scrollbar` 规则）· `:2019 .dayfoot {` · `:2037 .dayfoot .dhint {` · `:2047 .dayfoot .dhint:empty` · `:2115 .dayfoot {`（窄屏档）· `:2125 .dayfoot .dslots` · `:2130 .dayfoot .dcashlab` · `:3257 #hud .daybody {`。
- 打烊单展开键：`game/src/ui/dayNote.ts:351 dayNoteMoreShown()` / `:356 setDayNoteMoreShown` / `:361 toggleDayNoteMore()` / `:380 dayNoteCanExpand`；按钮落在正文末尾（**该文件归副窗1，你只能读不能改**）。
- 现有探针里带 `--commit` 的：`tools/gate/mb24b_probe.py`、`mb24c_probe.py`、`mb24d_probe.py`、`mb25c_probe.py`、`mb26c_probe.py`、`mb26d_probe.py`（各窗一份，口径不一）。

## 四、怎么做（建议路径）

1. **P995（先做，它是门）**：
   - 建 `tools/gate/OWNERS.md`：一张 **「窗位 ↔ 文件（目录）」** 表，写清 W1/W2/W3 各自的 `game/src/**` 面与 `tools/gate/<批>*` 面，并写明「`--commit` 只认本窗提交；跨窗必须用归属表过滤」。
   - 建 `tools/gate/probe_owner_check.py`：只读，扫 `tools/gate/*_probe.py` 里 `--commit` 的用法，报「哪些探针拿别人的提交号会误红」并给出可用过滤（按 OWNERS.md 的目录名单）。
   - 把 `mb25d_probe.py` / `mb26c_probe.py` / `mb26d_probe.py` 的越界判据改成**按归属表过滤**（拿别人提交号只统计本窗目录，别的窗目录不算越界），并在文件头注释写明口径。
   - 判据：`mb25d_probe --commit bfedd13` 从 17/18 变全绿，同时**拿一个真越界的假提交仍要红**（判别力）。
2. **P992（CSS-only）**：让「展开全部 / 收起」那一行在收起态**首屏可见**。首选把该行放进 `.dayfoot`（`position: sticky; bottom: 0` + 背景遮住滚上来的正文）；**若必须改 `dayNote.ts` 的 DOM**，停下来在回报里写清改法，由主窗合并后做（该文件归副窗1）。
3. **P993**：量 568×320 与 320×568 两档的滚动暗示（元素、可见性、是否遮字），需要就修 CSS。

## 五、文件所有权

- 可改：`game/src/ui/hud.css`（只许 `.daybox` / `.daybody` / `.dayfoot` / `#hud .daybody` 四段，**改前先 `grep` 确认选择器只打烊单用**）。
- 可改（门）：`tools/gate/mb25d_probe.py`、`tools/gate/mb26c_probe.py`、`tools/gate/mb26d_probe.py`（只许越界判据那一段）。
- 可建：`tools/gate/OWNERS.md`、`tools/gate/probe_owner_check.py`、`tools/gate/mb27c_probe.py`、`game/tools/mb27c.test.ts`、`docs/探针归属与底脚可见MB27′-2026-12-12.md`、`game/data/evidence/mb27c-2026-12-12/`。
- **禁改**：`game/src/ui/dayNote.ts`、`game/src/ui/dayNote.test.ts`、`game/src/data/**`、`game/src/sim/**`、`game/src/ui/panels/**`、`game/src/main.ts`、`.junshi/ledger.md`、`docs/ACCEPTANCE.md`。

## 六、硬约束

1. 端口 **4251**（`npx vite preview --port 4251 --strictPort`，URL `http://localhost:4251/`）。不许碰 4346 / 4247 / 4249。
2. **不 commit、不 push、不 build、不跑 eye/ai/playthrough/framediff/替身**。
3. 只做这三条；看到别的记缺口，别顺手改。
4. 判据先写、后动手；每条要有判别力（注回旧写法要变红）。
5. `hud.css` 是四批共用：**只许在你那四段里改**，改完 `git diff --stat` 贴在回报里。

## 七、必跑命令

```
cd .agents/worktrees/fork53/game
npx tsc --noEmit
npx vitest run --no-file-parallelism tools/mb27c.test.ts
cd ..\..
python -X utf8 tools/gate/probe_owner_check.py
python -X utf8 tools/gate/mb27c_probe.py --url http://localhost:4251/
python -X utf8 tools/gate/mb25d_probe.py --commit bfedd13 --url http://localhost:4251/
```

## 八、坑

- `tools/gate/*` 里有的文件是 **CRLF**：按 `"\n"` 数锚点会得 0 ⇒ 读时 `io.open(..., encoding="utf-8")`（universal newlines），写时 `newline="\n"`。
- 探针要连真界面时：`sys.path.insert(0, "tools/gate")` + `import mb15b_probe as _M` + `pg.evaluate(_M.ENTER)`。
- 触屏档要 `has_touch=True, is_mobile=True, device_scale_factor=1` 才会命中 `pointer: coarse`。
- 面板/提示注入前先切页签再切回（缓存键 `delete` 才重画）。

## 九、九格交付

1. 判据（三条各一行）｜2. 改前读数（P992 按钮位置像素、P993 两档暗示情况）｜3. 改了什么（逐文件逐段 + `git diff --stat`）｜4. 单测（文件名 + 例数）｜5. 探针（项数 + 全 true 输出）｜6. 真界面读数（两档截图 + 数字）｜7. 新缺口（**P1007 起**，带「判据 / 为什么现在不做」）｜8. 复现命令｜9. 还剩什么 + 下一步建议

> 新缺口号段：**P1007–P1010**。
