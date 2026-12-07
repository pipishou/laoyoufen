# 任务书 · fork34（批 MB13′ 次窗）· P820 帧差可重复

> 你是**次窗**。主窗在做 P818（普查补四屏）与 P819（自检脚本入库）。你只做 **P820 一条**。

## 一、开工三读（不做这三步就动手 = 违规）

```
1. D:\项目\REA\REA\重构\老友粉店\AGENTS.md              ← 规矩（技能表、五门、数值纪律、坑）
2. D:\项目\REA\REA\重构\老友粉店\docs\ACCEPTANCE.md      ← 当期算什么算过关（看 §五 的 P820）
3. D:\项目\REA\REA\重构\老友粉店\.junshi\ledger.md 末三行
```

工作目录：`D:\项目\REA\REA\重构\老友粉店\.agents\worktrees\fork34`（分支 `batch/flake-determinism`，起点 `4053e6c`，两个 `node_modules` junction 已建好）。

## 二、P820 原文（`docs/ACCEPTANCE.md:1139`）

> **P820** 帧差 `setup/375x667` 偶发红（全量跑红、单跑绿），未定位。**判据**：连跑 20 次全绿。

已知线索（主窗上批实测）：

- 批 MB12′ 时全量 `framediff_probe.py` 跑出一张红 `setup/375x667`，同一份产物单独 `--only setup` 复跑就全绿；
- 那次红与 P807 的改动无关（setup 屏不打烊单）；
- 帧差脚本：`tools/gate/framediff_probe.py`（8 个状态 × 3 视口 = 24 张，基准在 `game/data/evidence/framediff/baseline/`）；
- 跑法：`python -X utf8 tools/gate/framediff_probe.py --url http://localhost:4246/`；单状态 `--only setup`（**`--only` 只收一个 token**，写逗号会报「没有匹配的状态」）。

## 三、你这一条要回答的问题

1. **能不能稳定复现**：`--only setup` 连跑 **20 次**，记录每次的 `changed` 像素数与边界；再全量连跑 **5 次**记录 `setup/375x667` 结果。把 20/5 次的原始读数落 `game/data/evidence/mb13b-2026-12-07/flake/*.json`（**不要只落结论**）。
2. **如果复现了，是哪一类不稳定**（逐个排除，别猜）：
   - 字体未就绪：`document.fonts.ready` 未 await、woff2 首帧缺字导致字宽不同；
   - 动画/过渡未停：`@keyframes`、`transition`、`.bump` 那类、`animation-timeline`；
   - 时间相关：页面里 `Date.now()` / 时钟刻度 / `requestAnimationFrame` 相位；
   - 随机：`Math.random()`（本作 RNG 是确定性的，但要确认 setup 屏没有用它）；
   - 截图时机：`screenshot()` 前没有等两帧（`rAF`）、没有等布局稳定（`scrollHeight` 连读两次一致）；
   - 服务器/缓存：preview 的 `sw.js` 缓存、`/laoyou-api/` 404 带来的 reflow。
3. **修法**（改 `tools/gate/framediff_probe.py`，**不许改产品代码**）：加一个 `settle(page)` 纪律 —— 例如
   ```python
   page.evaluate("() => document.fonts.ready")
   page.evaluate("() => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)))")
   page.add_style_tag(content="*,*::before,*::after{animation-play-state:paused!important;transition:none!important}")
   ```
   并在截图前断言「两次 `scrollHeight`/`getBoundingClientRect` 相同」；如果某状态本身带随机，就在夹具里把它钉死（seed / 固定文案 / 固定 `state`）。
4. **证明修好了**：修完 `--only setup` 连跑 **20 次全绿**、全量连跑 **3 次 24 张全 0 px**。20 次全绿的原始日志落证据目录。

## 四、文件所有权（只许动这些）

✅ 允许：

- `tools/gate/framediff_probe.py`（唯一产品外的改动点）
- 新建 `tools/gate/mb13b_probe.py`（你的探针，12–16 条，含判别力）
- 新建 `game/tools/mb13b.test.ts`（结构契约，放 `game/tools/` —— `tsconfig` 的 include 只有 `src`，放 `src/` 里 `import "node:fs"` 会 TS2591）
- 新建 `docs/帧差可重复MB13′-2026-12-07.md`
- 证据：`game/data/evidence/mb13b-2026-12-07/`
- 新建 `.junshi/handoff/fork34-DELIVER.md`

🚫 **禁碰**（主窗正在改，撞了必冲突）：

- `game/src/**` 全部（一行产品代码都不许改）
- `tools/gate/tap_survey.py` / `tap_floor.py` / `mb11*.py` / `mb12*.py` / `ios_probe.py` / `selfcheck_*.py`
- `tools/gate/mb13_probe.py`（主窗的）
- `docs/ACCEPTANCE.md` / `.junshi/ledger.md` / `deploy/**` / `game/src/sw.js` / `.gitignore`（要加忽略项先跟我说）
- 基线目录 `game/data/evidence/framediff/baseline/`（**可以重存 `--save-baseline`，但只许你一个人存**；存过要在交付里列出旧基准备份名 `baseline.prev.<时间戳>`）

## 五、硬约束

1. **一行产品代码都不改**；判据必须能用 `git diff --stat` 证明。
2. 端口只用 **4246**（主窗用 4248）。`npx vite preview --port 4246 --strictPort` 由你自己起；`npx vite preview` **只听 IPv6**，URL 写 `http://localhost:4246/`；dev server 用 4247。
3. **不许跑** `npm run -s build`、`eye_gate`、`ai_gate`、`playthrough_gate`、`deploy-cli.ps1`、`npm run -s probe:standin`（这些是主窗统一复跑的事）。
4. 跑 `npx tsc --noEmit`、只跑你新建的测试：`cd fork34\game && npx vitest run tools/mb13b.test.ts --no-file-parallelism`。
5. 判别力必须**真的改读数**：注入「去掉 `settle()`」或「去掉暂停动画」之后，20 次里必须出现 ≥1 次红；**注入前后读数一样就说明你注的不是那个病**（批 MB6′ 的 `probe_diff.py` 就是为这个写的，可以 `from probe_diff import assert_injection_changes`）。
6. 发现新问题记 **P828 起**（P817–P827 已占）。
7. **不要 `git commit`、不要 `git push`** —— 只把改动留在 worktree 里，用交付九格回报。

## 六、必跑命令

```powershell
cd D:\项目\REA\REA\重构\老友粉店\.agents\worktrees\fork34\game
npx tsc --noEmit
npx vitest run tools/mb13b.test.ts --no-file-parallelism
cd ..
python -X utf8 tools/gate/framediff_probe.py --url http://localhost:4246/ --only setup   # ×20
python -X utf8 tools/gate/framediff_probe.py --url http://localhost:4246/               # ×3 全量
python -X utf8 tools/gate/mb13b_probe.py --url http://localhost:4246/
```

## 七、本批的坑（省你时间）

- `python -X utf8 -c "…中文/引号…"` 在 PowerShell 里必被吞 ⇒ 一律 `write` 落 `game/.tmp_*.py` 再跑。
- `playwright install webkit` 已装好（`D:\项目\自媒体工具\easel\.playwright-browsers`），本批不需要 WebKit。
- `--only` 只收一个状态名；`--save-baseline` 会覆盖，旧基准自动备份成 `baseline.prev.<YYYYMMDDHHMMSS>`。
- 帧差默认连 **4246 的构建产物**；产物是主窗那版 `index-DjdZy3R7.js`（main 分支同一个 `dist`），别自己重建。
- 别在 4246 上同时开两个 Playwright —— 你的 20 次序列必须串行，中间不要跑别的浏览器任务。
- 报告格式参照 `.junshi/handoff/fork33-DELIVER.md`（上一批次窗的九格）。
- 20 次 × ~40 秒 = 十几分钟，**用 `--only setup`**；全量一次 ~2 分钟，3 次 ~6 分钟。别跑 20 次全量。

## 八、交付九格（缺一格算没做完）

1. 一句话结论（P820 是复现了还是没复现；根因是什么）
2. 改了什么（`framediff_probe.py` 的 diff 摘要，贴关键行）
3. 20 次 `--only setup` 的原始读数表（每次的 changed 像素数）
4. 全量 3 次的读数（24 张逐张 changed）
5. 判别力两条的注入方式与前后读数
6. `mb13b_probe` 的条数与结果（全 true 的名单）
7. 新缺口（P828 起，含判据与为什么现在不做）
8. 提醒主窗「最容易被合并冲回去的一处」
9. 你自己跑过但没通过的事（如实写，别藏）
