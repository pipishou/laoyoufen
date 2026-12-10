# fork51 · 批 MB24′ 任务书（副窗1）：P948 引导卡别压在营业按钮上 + P949 WebKit 横屏量尺

## 零、开工三读（不做就动手 = 违规）

1. `D:\项目\REA\REA\重构\老友粉店\AGENTS.md`
2. `docs/ACCEPTANCE.md` 第五节「还剩什么」里 **P948 / P949** 两行
3. `.junshi/ledger.md` **末三行**（行 217 是批 MB23′）

你是这个仓库的第四个窗口，只做下面两件，**不许碰别人的文件**。

## 一、两条缺口的原文（照抄，判据以它为准）

| 编号 | 原文 | 判据 | 备注 |
| --- | --- | --- | --- |
| **P948** | 横屏首屏引导卡盖住营业动作（956.7–1308.3 × 575.4–787.5 压住按钮） | 横屏首屏引导卡不盖 `#right`；按掉后按钮本来命中自身 | 修法在 `guide.css` / 层序（与 P870 同族） |
| **P949** | 667×375 只在 Chromium 触屏上下文量过，真机 iOS 横屏没量 | WebKit 档同判据全绿 | `ios_probe.py` 有骨架 |

## 二、主窗刚量到的现场（2026-12-10，构建产物在 4346，基线文件在 `game/data/evidence/mb24-2026-12-10/before.json`）

| 档 | 引导卡盒子 | `.frenzy` 盒子 | 重叠 | 三枚 `.fzbtn` 命中自身 |
| --- | --- | --- | --- | --- |
| 667×375 touch | 401.1–501.5 × 109.6–224.9 | 444.3–501.1 × 23.4–189.6 | **6 722 px²** | True / **False** / **False** |
| 1024×768 touch | 714–1014 × 491–672 | 843–1013 × 70–259 | 26 187 px² | 全 True（按钮在卡上方，没被挡） |
| 1440×900 fine | 956.7–1308.3 × 575.4–787.5 | 1107.9–1307.1 × 499.7–721.2 | **30 442 px²** | **全 False** |
| 375×667 touch | 5.2–369.8 × 145.4–271.3 | 7.2–367.8 × 482–527.9 | 0 | 全 True |

**结论（你复量时应当看到同样的数）**：P948 不止横屏 —— **1440×900 桌面三枚按钮也被引导卡压住**（点击中心落到 `.guide` 上）。判据要一并覆盖桌面档。

引导卡当前是 `position:absolute; right:10px; bottom:96px; z-index:72; width:min(300px,56%)`（`game/src/ui/guide.css:2-22`）。`#right` 是候餐/营业区（`html[data-stage="landscape"]` 下 `max-height: calc(100% - 70px)`），营业期三枚按钮 `.fzbtn` 在 `#right > .frenzy` 里。

## 三、你要做的两件

### P948：让引导卡永远不压住 `#right`
可选方向（自己挑并复量，不限于这些）：
1. **纯 CSS 让位**：`html:has(.guide:not([hidden])) #right { … }` 之类 —— 但 `#right` 是玩家要点的东西，缩小它不好。
2. **给引导卡换角**：横屏与桌面把它放到**左下/左上**那块不承载动作的区域（先量出哪块真的空着）。
3. **JS 夹位（推荐）**：`guide.ts` 在显示与 resize 时量出 `#right` 盒子，把引导卡夹在 `#right` 之外的最大空白矩形里；夹不下就缩 `max-width`，再不行就落在 `#right` 的对侧。**要点：把「夹位」写成纯函数**（输入：引导卡尺寸、`#right` 盒子、视口；输出：`{left, top, width}`），单测钉住，别把算式埋在事件处理里。
无论选哪种，**验收判据统一**：四档（667×375 / 375×667 / 1024×768 / 1440×900）里 `overlap(guide, #right) == 0`，且引导卡自己的「知道了」按钮 `elementFromPoint` 命中自身；`#right` 里三枚 `.fzbtn` 命中自身（引导卡在场时）。
**注意**：引导卡是首局引导，压着「操作区」本来也不该发生；但也别把它挪到 `#cook` / 配方滑条上 —— 先量再定，量到的空区写进文档。

### P949：WebKit 横屏量尺
- 复用 `tools/gate/ios_probe.py` 的骨架（读它，看 `--viewport`、`CONSOLE_ALLOW` 那些怎么写的）；Playwright 的 `webkit` 引擎在本机可用（`npx playwright install webkit` 若缺）。
- 判据：**同一套** P948 的判据在 WebKit 667×375 上全绿；另量一次 375×667 与 1024×768。
- 诚实声明：WebKit 的 Chromium 差异（子像素、`elementFromPoint` 对 `transform` 的处理）写进文档；**量不到就写量不到**，不许拿 Chromium 的数字冒充。

## 四、文件所有权（只许动这些）

| 允许 | 说明 |
| --- | --- |
| `game/src/ui/guide.ts` | 夹位/显示逻辑（若你选 JS 方案） |
| `game/src/ui/guide.css` | 引导卡样式（若你选 CSS 方案） |
| `game/tools/mb24b.test.ts` | 新建 |
| `tools/gate/mb24b_probe.py` | 新建（含 P948 四档 + P949 WebKit 两条） |
| `tools/gate/ios_probe.py` | 只在需要抽公共函数时改；**不许改判据口径** |
| `docs/引导卡让位与横屏WebKitMB24′-2026-12-10.md` | 新建 |
| `game/data/evidence/mb24b-2026-12-10/` | 截图与 json |
| `.junshi/handoff/fork51-DELIVER.md` | 交付摘要 |

**禁碰**：`game/src/ui/type-scale.css` · `game/src/ui/hud.responsive.css` · `game/src/ui/phoneDock.ts` · `game/src/ui/dayNote.ts` · `game/src/ui/panels/**` · `game/src/ui/panels.ts` · `game/src/sim/**` · `game/src/data/**` · `game/src/main.ts` · `docs/ACCEPTANCE.md` · `.junshi/ledger.md` · `deploy/**` · `tools/gate/mb24_probe.py`（主窗的）。

## 五、硬约束

1. **一行模拟/数值都不许改**；只改引导卡的位置与量尺。
2. 不许跑 `npm run -s build`（主窗统一跑）、`eye_gate`、`ai_gate`、`playthrough_gate`、`framediff_probe`、`deploy`、`npm run -s probe:standin`。
3. 端口只用 **4247**（`npx vite dev --port 4247 --strictPort`，或 preview 同一个端口），用完 `Stop-Process` 掉。
4. 端口 4346 是主窗的 preview（构建产物），**不许杀**；可以只读访问它来量。
5. 不许 commit / push（主窗合并）。
6. 新缺口编号从 **P966** 起（P963–P965 是主窗的，P969+ 是别的窗的）。
7. 交付前必须 `npx tsc --noEmit` 0，且 `npx vitest run --no-file-parallelism tools/mb24b.test.ts` 全绿。

## 六、必跑命令

```powershell
cd D:\项目\REA\REA\重构\老友粉店\game
npx tsc --noEmit
npx vitest run --no-file-parallelism tools/mb24b.test.ts
# 探针（先起 dev 或直接用 4346 的构建产物）
cd ..
$env:PYTHONPATH='tools\gate'
python -X utf8 tools/gate/mb24b_probe.py --url http://localhost:4346/
```

## 七、这台机器的坑（都踩过）

1. `python -X utf8 -c "…中文…"` 在 PowerShell 必坏 ⇒ **落 `game/.tmp_*.py` 再跑**。
2. `Set-Content -Encoding utf8` 会加 BOM ⇒ 用 `edit` / `write` 工具。
3. Playwright preview **只听 IPv6** ⇒ URL 写 `http://localhost:PORT/`，别写 `127.0.0.1`。
4. 触屏档要 `new_context(has_touch=True, is_mobile=True, device_scale_factor=1)`，否则 `pointer: coarse` 的规则一条都不生效（主窗这次就差点被它骗了）。
5. `elementFromPoint` 给的是**屏幕坐标**；`getBoundingClientRect()` 在 `transform: scale()` 下已经是屏幕坐标，别重复乘 `--stage-scale`。
6. 面板缓存键漏字段已踩 21 次：**加了状态字段就同步 renderX 的 key**（你若只动位置，不涉及）。
7. Windows 上 dev server 跑着时别用「写临时文件再替换」改 `game/` 里的文件 —— 会留 `*.tmpdir` 且 vite watcher `EBUSY` 崩；用 `edit` 工具就地改。
8. `npx vitest run` 并行会假红 ⇒ 一律加 `--no-file-parallelism`。

## 八、交付九格（回摘要时按这个顺序写）

1. 改前读数（四档表格）
2. 改后读数（同表）
3. 判别力：把夹位/让位注回旧行为 ⇒ 判据必须红（给出红的那几条）
4. WebKit 三档读数（P949）
5. 单测与探针条数（`mb24b.test.ts` N 例 · `mb24b_probe` N/M）
6. 改了哪些文件（列全，附字节数）
7. 新缺口 P966–P968（你自己发现的）
8. 诚实声明（没量到的、WebKit 差异、你放弃的方案与原因）
9. 一句话结论（P948/P949 算不算解掉）

## 九、验收怎么算过

- 四档 `overlap(guide, #right) == 0`、引导卡按钮命中自身、三枚 `.fzbtn` 命中自身；
- WebKit 三档同判据全绿；
- `tsc 0`、`mb24b.test.ts` 全绿、`mb24b_probe` 全 true；
- 主窗合并后 `mb24_probe` 与帧差仍绿（**画面若变要说明**：引导卡位置变了 ⇒ 首屏截图会变，这属预期）。
