# 副窗1 任务书 · 批 MB30′ · 窄横屏档 + WebKit 矮屏量尺 + 长标题（P1017 / P1018 / P1019）

> 你是**开发副窗1（W1）**。工作树 `.agents\worktrees\fork51`，分支 `batch/mb30-narrow`，dev 端口 **4247**。
> 本批编制：主窗 1 + 副窗 3（W1 就是你 + W2 fork52 + W3 fork53），备用树 fork54/fork55 不绑。
> **本窗只做这三条**，别的缺口看到了写进回报，不自己动手。

## 一、开工三读（读完再动手，读完回报三行）

1. `AGENTS.md`（规矩；第六节是这台机器的坑表）
2. `docs/00. 顶层：老友粉店知识库索引与阅读协议.md`（8 KB 索引，定位用）+ `docs/71. 档案：未解缺口与归属.md`
3. `.junshi/ledger.md` **最后三行**（行 223 / 224 / 225 —— 上一批做了什么、新缺口怎么记）

## 二、缺口原文与判据（ACCEPTANCE §五，逐字）

- **P1017** 矮屏块只在 `max-height: 400px` 生效，401–480 px 的「窄横屏」没档｜**判据**：该区间按钮也不露半截｜备注「先把 400 以下做扎实」
- **P1018** 矮屏量尺只量 Chromium，没上 WebKit｜**判据**：WebKit 568×320 同判据全绿｜备注「与 P949 同族」
- **P1019** 矮屏块把标题字距收了一点，长标题可能换行｜**判据**：长标题在 568×320 仍单行｜备注「要有长标题夹具」

三条**同族**（矮屏/窄屏的排版与量尺），所以一个窗做。判据要能**自己跑一遍**：探针里必须有「注回旧写法 ⇒ 变红」的反事实验证。

## 三、现场锚点（开工前先核，数字不对就回报）

- `game/src/ui/hud.css:3272` 附近 `#hud .daybody`；`:1862 .daybox`、`:1883 .dayhd`、`:1904 .daygrid`、`:1918 .daybody`、`:1937 .daybody .daymore`（sticky）、`:2034 .dayfoot`、`:2130` 窄屏档。
- 批 MB28′ 副窗3 新增的矮屏块在 **`game/src/ui/hud.css` 末尾 `@media (max-height: 400px)`**（23 行：`.daybox` 宽 `min(720px, calc(100% - 16px))`、`.dayhd` padding `6px 14px 4px` + margin `0 4px 6px`、`.daybody { min-height: calc(56px / var(--stage-scale, 1)) }`）。
- **`game/src/ui/hud.responsive.css` 本批归你**（已从 W3 划过来，见 `tools/gate/OWNERS.md`）——新档优先写在这里，不要把 `hud.css` 越写越长；`hud.css` 本批归 W3，你不要动。
- 现有判据实现：`tools/gate/mb27c_probe.py:209 btnFitsBody: !!(br && btnR && br.h >= btnR.h + 8)` 与 `:296-301 b_button_first_screen`；`mb28c_probe.py` 已有 568×320 的读数（正文 41 → 107 px）。
- Chromium 探针起法：`npx vite preview --port 4247 --strictPort`（**只听 IPv6**，URL 写 `http://localhost:4247/`）；dev 用 `npx vite --port 4247 --strictPort --host 127.0.0.1`。

## 四、怎么做（建议路径，可调整但要写理由）

1. **P1017**：在 `hud.responsive.css` 里补 `@media (min-height: 401px) and (max-height: 480px)` 档（只调 `.daybox` 宽 / `.dayhd` 密度 / `.daybody` 的 `min-height`，**不许动按钮 44 px 地板与字号地板**）。量四个姿态：**480×320 / 568×320 / 720×405（16:9 窄横）/ 812×375**，逐个读 `btnFitsBody` 与按钮是否 `elementFromPoint` 命中自身。
2. **P1018**：把矮屏量尺抽成一份可复用判据，Chromium 与 **WebKit** 双引擎各跑一遍（`playwright` 的 `webkit` 已可用，`tools/gate/iphone_flow_probe.py` 是现成范式）。判据同一套，读数两列并排落 `probe.json`。
3. **P1019**：做一个**长标题夹具**（把当日一句话换成长标题，例如「隔壁陈姨说她侄子明天要带三个同事来吃老友粉」，走可控注入，不改产品文案），量 568×320 下 `.dayhd` 标题行数 = 1，且 `.daygrid` 不被压。若确实换行，就在窄高档收字距/降一级字号（**仍不许破字号地板**）。

## 五、文件所有权（**只许改这些**，越界探针会红）

- `game/src/ui/hud.responsive.css`
- `game/src/ui/hud.css` —— **不许动**（本批归 W3）
- 新建：`game/tools/mb30.test.ts`、`tools/gate/mb30_probe.py`
- 证据：`game/data/evidence/mb30-2026-12-12/`（共享目录，文件名带 `w1-` 前缀，避免与别的窗撞名）
- **不许动**：`game/src/sim/**`、`game/src/data/**`、`game/src/ui/dayNote.ts`、`game/src/ui/panels/**`、`game/src/main.ts`、`docs/ACCEPTANCE.md`、`.junshi/ledger.md`

## 六、硬约束

1. **本任务在当前会话内完成**；需要并行时回报请求，由主窗统一开窗，**不得自行 `session_create`**。
2. 不 commit、不 push、不 build、不跑 `eye_gate` / `ai_gate` / `playthrough_gate` / `framediff_probe` / 部署 / 替身（`probe:standin`）。收工时把改动留在工作树，主窗代提交。
3. 四种子必须**逐位不变**（你这批只动 CSS 与量尺，跑了产品逻辑就是错）：121 817 / 157 120 / 152 490 / 119 529。
4. dev server 只用 4247；4346 是主窗的，只读不占。
5. 探针**必须全部 true 才算过**；红就是红，不许改判据来变绿（可以改判据的**口径**，但要在回报里写清「强度没降」在哪）。

## 七、必跑命令

```powershell
cd .agents\worktrees\fork51\game
npx tsc --noEmit
npx vitest run tools/mb30.test.ts src/ui/../ui/*.test.ts --no-file-parallelism
npx vite --port 4247 --strictPort --host 127.0.0.1
cd ..; python -X utf8 tools\gate\mb30_probe.py --url http://localhost:4247/
```

## 八、坑表（这几条都真踩过）

- `npx vite preview` 只听 IPv6 ⇒ URL 必须写 `http://localhost:PORT/`。
- 改完 CSS 不重启 dev，浏览器像没改（vite CSS 变换缓存）；**直接抓 `/src/ui/hud.responsive.css` 读到磁盘新内容，不能当「服务已新」的证据**。
- PowerShell 读 UTF-8 中文会乱码 ⇒ 用 `python -X utf8` 读，或 `write`/`edit` 工具。
- 先看红在哪再动手：探针红不等于实现错，可能是判据钉了旧写法。

## 九、收工回报（九格，缺格算没做完）+ 新缺口号段

1. 这批做了什么（逐条 P1017/P1018/P1019）
2. 一句话是什么（给玩家听的说法）
3. 数字怎么动的（改前/改后读数：四姿态 × 两引擎）
4. 探针多少（`mb30_probe` N/N 全 true，附反事实那一项的读数）
5. 还剩什么 + 下一步建议
6. 改了哪些文件（逐条 `git status --porcelain`）
7. `tsc` / 单测读数
8. 判别力证据（注回旧写法 ⇒ 红；恢复 ⇒ 绿）
9. 机检两行：`node D:/项目/skill/_eval/session_discipline_probe.mjs --days 0` 与 `node D:/项目/skill/_eval/plugin_doctor.mjs` 的数字

**新缺口号段：P1021 – P1023**（本窗专用，按出现顺序用；写明判据与「为什么现在不做」）。
