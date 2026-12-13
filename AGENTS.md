# AGENTS.md · 开工协议（老友粉店）

> 这份文件是**给任何接手这个仓库的 AI 看的**。你是新来的开发者，玩家不可能用游戏开发术语向你描述问题，所以「按规矩办事」这件事必须写在仓库里、不靠记性。
> 每次开新会话，**先读这三份**，再动手（想省上下文就直接读 `docs/00. 顶层：老友粉店知识库索引与阅读协议.md`，它是这 277 份文档的索引，8 KB 就能定位到该读哪一份）：
> 1. 本文件（规矩）
> 2. `docs/ACCEPTANCE.md`（当期算什么算过关 —— 唯一入口，别再新开验收文档）
> 3. `.junshi/ledger.md` 最后三行（上一批做了什么、新记了哪些缺口 P###）

---

## 一、开工前必须加载的技能（按任务匹配，不是每次都全装）

| 技能 | 什么时候必须加载 |
| --- | --- |
| **`game-ui-ux`** | 任何**面板 / HUD / 弹窗 / 页签 / 字号 / 焦点 / 安全区 / 布局**改动。它给的是：锚点+容器不用绝对像素、参考分辨率缩放、安全区 inset、每屏要有初始焦点、屏幕栈、HUD 事件驱动、字号地板 26px@1080p。**改界面不加载它 = 违规**。 |
| **`create-game-assets`** | 要出**新美术**（图标、贴图、招牌字、包装贴纸、风格锚）时。 |
| **`performance-optimization`** | 掉帧、卡顿、GC 尖峰、绘制太多、包体变大时。 |
| **`input-systems`** | 键位、手柄、触屏、输入缓冲这类改动。 |
| **`office-docx` / `office-xlsx` / `office-pptx`** | 要交 Word / Excel / PPT 交付件时（先用 `office` 技能解锁工具）。 |
| **`project-memory`** | 想不起来「这条以前定过什么」时先查，别重新发明。 |

**关于「rea」和「Claude Game Studio」**：这两样**不是可加载的技能**。
- `REA` 是本机的逆向素材目录（`D:\项目\REA`），开罗拉面店的原始资源与取证都在里面；要对照「开罗怎么做的」就去翻 `REA/逆向/_逆向上游/TheRamenSensei/取证/`，**那是资料，不是工具**。
- 「Claude Code Game Studios」只在 `docs/评估-Claude-Code-Game-Studios-2026-11-09.md` 里评估过，没有装进本仓。真正装了、能用的是上表那四个。
- 外部插件 `dsh-game-studio` 的评估在 `docs/dsh-game-studio评估-2026-11-25.md`：**抄它的试玩契约，不要装它**。

> 如果某个技能名在这台机器上不存在，**直说「没有这个技能」，然后用手上的工具做完** —— 不要假装加载了，也不要因为没技能就停手。

---

## 二、五门（提交底线，一道都不能跳）

```powershell
cd D:\项目\REA\REA\重构\老友粉店\game
npx tsc --noEmit                              # 1. 类型
npx vitest run --no-file-parallelism          # 2. 全量测试（并行跑会假红！）
npm run -s build                              # 3. 构建
cd ..
python -X utf8 tools/gate/copy_gate.py        # 4. 文案红线（不许出现别的作品名）
python -X utf8 tools/gate/eye_gate.py shot --slug <本批slug>
python -X utf8 tools/gate/ai_gate.py          # 5. AI 落点在线体检 —— 跑完必须 npm run -s build
```

- `eye_gate` 会**清空** `game/data/evidence/<slug>`，所以**跑完要重跑本批探针**补截图。
- 本批如果动了界面，必须配套一个 `tools/gate/<本批>_probe.py` 探针，**全部 true 才算过**。
- 探针要连真界面（Playwright + `npx vite preview --port 424x --strictPort`，注意 preview **只听 IPv6**，URL 写 `http://localhost:PORT/`）。

### 二·五、另四道新门（批 AL′ 起，改到了才跑）

```powershell
python -X utf8 tools/gate/playthrough_gate.py --url http://localhost:4246/ --minutes 5   # 长跑：≥20 天、fps、堆、4xx 全在 /laoyou-api/、一天最多 3 次一句话接口
python -X utf8 tools/gate/framediff_probe.py --url http://localhost:4246/               # 帧差：同状态逐点比对（先 --save-baseline 存基准）
python -X utf8 tools/gate/debug_exit_gate.py                                            # 发布包：只许挂白名单里的 window.__ 出口
cd game; npm run -s gen:server                                                          # 条目清单：代码条数写进 game/data/entry-counts.json
```

- 跑测试偶发假红先看 `docs/FLAKY.md`，**不许靠重跑过关**。
- 帧差门只截 `.pane[data-pane='shop']` 且状态钉死；改文案后要重存基准，并在提交信息里写清「画面变了」。
- **长跑门不能与替身（`npm run -s probe:standin`）同时跑**（批 BD′ 踩到）：替身是纯 CPU 单核拉满 500–600 秒，会把浏览器主线程抢走 —— 首跑 `fps_min 29.0`（门槛 30）、替身一停单跑就是 56.0。顺序：先替身，等它出完四行，再跑长跑门。

---

## 三、数值纪律（最容易犯的错）

- **四种子是唯一基线**：`npm run -s probe:standin`，36 个月 × 4 个种子，取月均营收 / 日均碗数 / 总流失率 / 期末现金。
- **只改说法、只改界面、只加诊断**的批次：四种子必须**逐位不变**。变了就是偷偷动了经济。
- **改了「替身会不会用某个系统」**的批次（例如替身开始开袋装线）：四种子**必须变** —— 不变说明那个系统在替身里还是死的。
- **替身不是玩家**：它只按量尺行动。替身的数字好不代表玩家体感对；体感要看试玩报告与探针。
- 一条老规矩：**AI 不产数字**（数值只来自确定性模拟，AI 只产文字），**事件弹窗必须暂停时钟**。

---

## 四、每批交付物（缺一件都算没做完）

1. 代码 + 单元测试（新表/新出口都要有测试；`vitest` 用例数只增不减）
2. 探针 `tools/gate/<批>_probe.py`（全 true）+ 截图落 `game/data/evidence/<slug>/`
3. 文档 `docs/<这一批的名字>-<日期>.md`（**写清：开罗怎么做的 / 本作怎么做的 / 判据 / 探针清单 / 新缺口 / 复现命令**）
4. `docs/ACCEPTANCE.md` 改三处：日期、当期数字、当期文档链接
5. 账本 `.junshi/ledger.md` 追加一行 `### 行 N · 日期 · 标题` + 项目符号（**append-only，不许改旧行**）
6. commit（`feat(<范围>): batch <X>' - <一句话>`）+ push（`git push` 的 stderr 会让 PowerShell 报 exit 1，看 `git status -sb` 有没有 ahead）
7. 部署：`& .\deploy\deploy-cli.ps1 -SkipBuild`，**同时只能有一个 deploy job 在跑**（两个会撞远端 `/tmp/sb/NNN.b64`）
8. present（文档 + 一张最能说明问题的截图；**用绝对路径**，文件名含 `′` 时相对路径会找不到）

---

## 五、缺口怎么记、怎么挑

- 任何「知道但这次没做」的事，立刻记成 **P###**，写进本批文档的「新缺口」小节 + 账本。号码连续，不复用。
- 下一批从 `docs/ACCEPTANCE.md` 第五节「还剩什么」里挑，**优先带 bug 性质的那条**，其次「玩家看得见但说不清」的那条。
- 只改说法/界面的批次也要挑缺口 → 否则界面会停在「能点但看不懂」。
- 缺口清单里要能回答：**判据是什么**（怎么算做完）、**为什么现在不做**。

---

## 六、这台机器上的坑（踩过多次，别再踩）

| 坑 | 应对 |
| --- | --- |
| PowerShell 里 `python -X utf8 -c "…中文/引号/括号…"` | 引号必被吞或 `ParserError`。**一律** `write` 落 `game/.tmp_*.py`（首行 `# -*- coding: utf-8 -*-`，路径写绝对前缀）再 `python -X utf8` 跑 |
| `Set-Content -Encoding utf8` | 会给文件加 **BOM**，TS 直接炸。改文件用 `edit`/`write` 工具；已加 BOM 用 python `encoding='utf-8-sig'` 读、`utf-8` 写回 |
| `[IO.File]::ReadAllText("相对路径")` | 按**进程 CWD**（`D:\项目\REA`）解析，不认 `cd` |
| `npx vite preview` | 只听 IPv6；后台 job 上限 10 个，旧的先 `job_kill` |
| 面板缓存键 | 新字段进了状态但没进 `renderX` 的 key → 界面不重画（**已踩 13 次**）。加字段时同步 key |
| `let` 的 TDZ | 模板字符串里调读闭包变量的函数，那个变量必须在上方已声明（白屏且无报错） |
| 批量改数字 | 全局替换 `toBe(36)` → 会误伤「技法节点 36」「四档九档 36 句」。**按语义逐条核** |
| `git push` | stderr 让 PowerShell 报 exit 1；看输出里 `OLD..NEW HEAD -> main` 或 `git status -sb` |
| 后台 job 跑探针 / 部署（`run_in_background`） | **流读不到真假**：`job_output` 会一直回「no new output」，进程挂死了也看不出来。**一律「自设超时 + 落日志文件 + 看文件 mtime 前进」**，不许只靠 `job_output` 读流。踩过：2026-12-13 `iphone_flow_probe.py`（WebKit）挂死，白等 **107 分钟**（进程 CPU 只有 0.9 秒，`job_output` 三次全回 no new output） |
| 长任务卡死三件套（缺一条必炸） | ①**超时**：探针接 `tools/gate/probe_watchdog.py`（`probe_watchdog.arm("mbXX")`，默认 420s，超时打栈并 `exit 97`）；②**落盘**：PowerShell 侧 `*>&1 \| Tee-Object <log>`，跑批脚本把每支结果写进固定 log；③**进度可观测**：每支跑完的证据目录 mtime 必须能看出「前面几支过完了」 |

---

## 七、和玩家（老板）怎么对话

- 他不用游戏开发术语。**你不要问「你要不要加 ECS」这种问题**，而是给「一句话是什么 + 一张表 + 我的建议 + 要不要现在做」。
- 拿不准的用**决策地图**：选项 A/B/C、各自代价、推荐哪个、推荐理由（`docs/决策地图-*.md` 是既有范式）。
- 每批交付后给一段**述职**：这批修了哪几条、数字怎么动的、还剩什么、下一步建议。**不要只报「已完成」。**

---

## 八、多窗口并行（会话纪律，2026-12-10 事故后新增）

> 事故：已有副窗1-3 闲置，主窗另开两窗跑 P932/P933；旧窗绑的 fork45/46 已回收 → 三窗空转一天。完整条款见 `laoyoufen-batch` 技能第 7 节，此处只列不可违反的四条。

> **编制（2026-12-10 拍板，玩家原话：「目前是主窗一个+副窗三个，以后就按照这个架构去编排和分配任务」）**：
> **主任务窗 1 + 开发副窗 3，固定不变。** 每批开工先让三窗各就位一棵树（`git worktree list` 核实），
> 收工时「一窗一树一活」全部回收；不再临时开第四窗，也不让副窗自建窗。决策卡见
> `.junshi/decision-cards/2026-12-10-三窗调度.md`（选项 A：fork51 就地 + fork54/55 换树）。

1. **调度只在主任务窗做**。副窗接活，不自建窗；需要并行时回报请求，由主窗统一开。
2. **先查后派**：派活前用**原生** `session_list` 看有无空闲窗；**有窗可复用就不许新建**。
   > ⚠️ DSH 0.3.0 起同一会话有**两套 `cs_` 别名**：原生 `session_*` 一套、插件 `cross_session_*` 一套，**互不通用**（用错一边直接报「找不到别名」）。规矩与实测见 `docs/52. 手册：三窗编制与派活.md` §三·二。**派活/回信/读进度一律走原生 `session_*`。**
3. **新窗必须带身份**：`session_create` 或 `cross_session_spawn` 都要说清窗位 + 工作树 + 批次号；跨工作区广播/重命名/归档才用插件（`cross_session_broadcast` / `cross_session_rename` / `cross_session_archive`）。
4. **一窗一树一活**：派活前 `git worktree list` 核实目标树；树没了先 `git worktree add .agents/worktrees/forkNN -b batch/P###-slug main`，派活消息开头必须写「你的工作树是 …，旧树已回收勿引用」。
5. **久未活动的窗先跑只读体检**：`pwd; git worktree list; git status -sb; git log --oneline -3`，报「cwd 已失效」即换树再派。
6. **完工即归档**：GUI 侧边栏归档，或 `cross_session_archive`（插件别名要先 `cross_session_list` 重取）；撞名用 `cross_session_rename` 改（别指望人脑区分「副窗2」与「开发副窗2」）。
7. **每批回执附探针输出**（机检，不是自查）：`node D:/项目/skill/_eval/session_discipline_probe.mjs --days 0`（会话纪律）+ `node D:/项目/skill/_eval/plugin_doctor.mjs`（插件可升/拒升）。两者恒 exit 0，是观测不是门；数字要贴进回执。
8. **窗位表（一窗一位一树，2026-12-10 定）**：W0 主任务窗＝仓库根 `老友粉店`(main)，只调度、落账、发公告，不领代码批；W1 副窗1＝`fork51`(batch/guide-fit)；W2 副窗2＝`fork52`(batch/daybook-more)；W3 副窗3＝`fork53`(batch/ledger-more)；`fork54`/`fork55` 为备用树，换树时才绑定。**绑定前必须 `git worktree list` 核实**，树不在就先 `worktree add`；窗位与树对不上就停下来回报，不许硬跑。
9. **交接三段式**（与玄学双版本窗同一套方法论，见全局方法论 `C:/Users/Mo/.dsh/AGENTS.md`）：开工自检（`pwd; git worktree list; git status -sb; git log --oneline -3`，回报三行）→ 执行边界（只写本窗这棵树与分支，不碰别人的树、不改账本）→ 收工回报（这批做了什么／数字怎么动／探针多少／还剩什么／下一步建议）。派活模板：`.junshi/templates/spawn-老友粉窗.md`。
