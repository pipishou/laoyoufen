# 任务书 · 副窗1（W1）· 批 MB25′ · P963 / P964 / P965（引导卡落点要稳）

## 一、你的工作树（旧树已回收勿引用）

```
D:\项目\REA\REA\重构\老友粉店\.agents\worktrees\fork51
分支：batch/mb25-guide-stability   起点：047420f（main 当期）
端口：4247（自己起 `npx vite preview --port 4247 --strictPort`；**不要碰 4346**，那是主窗的）
```

开工先跑只读自检，回报三行：`pwd; git worktree list; git status -sb; git log --oneline -3`

## 二、这批要解的三个缺口（`docs/ACCEPTANCE.md` §五 原文）

| 编号 | 是什么 | 判据 | 现在为什么不做的原话 |
| --- | --- | --- | --- |
| **P963** | 引导卡落点会随「面板内容高度」跳动（同一 phase 内可能挪位） | 同一 phase 内连跑两次落点一致 | 已做「布局签名稳两帧」；彻底稳要靠内容高度也有签名 |
| **P964** | 引导卡避让名单写死五块（`#right` / `#left` / `#cook` / `#float` / `#tray`），新浮层不会自动被让 | 新增浮层不改名单就被让开 | 自动发现浮层要遍历 DOM + 判 z-index，风险大于收益 |
| **P965** | 只挂 `resize` / paint 触发重算，缺 `ResizeObserver` 兜底「底栏自己变高」 | 底栏高度变化 200 ms 内卡片重算 | 底栏高度本批刚收敛（P962），下一批再补 |

**这一批就是把上一批（MB24′）留下的三个尾巴收掉。** P965 的前提已经成立（MB24′ 把底栏做到 55），不会再白做。

## 三、现状锚点（`game/src/ui/guide.ts`，516 行；`guide.css`）

| 位置 | 内容 |
| --- | --- |
| `guide.ts:111` | `avoid: GuideBox[]`（`placeGuide` 的入参） |
| `guide.ts:135-152` | `placeGuide(...)`：在 `area` 里扫格找不压 `avoid` 的落点（步长 8） |
| `guide.ts:255` | `const AVOID_SEL = ["#right", "#left", "#cook", "#float", "#tray"];` —— **P964 在这里** |
| `guide.ts:300-316` | 收集 avoid 盒子 + `layoutSignature` 拼接（`+ avoid.map(b => [b.x,b.y,b.w,b.h]…`）—— **P963 在这里** |
| `guide.ts:366` | `window.addEventListener("resize", () => relayout());` —— **P965 在这里** |
| `guide.ts:402` | `function paint(state: GameState)`：每帧/每次状态变化重画 |

## 四、怎么做（建议路线，不是命令）

1. **P963 先把「抖动」量出来**：写一个小量尺，同一 `phase` 连跑两次 `relayout()`，把每次落点 `(x, y, w, h)` 打出来。若两次一致 ⇒ 先证明「现在没抖」，再补**内容高度签名**（把 `.gbody` 的 `scrollHeight`、卡片自身 `h` 并进 signature），并用**人为改内容**（换一条更长的文案）演示「旧写法会挪、新写法不挪」。
2. **P964 换成「自动发现 + 白名单兜底」**：遍历 `#stage` 下 `position` 非 static、可见、`w*h ≥ 400 舞台 px²` 的元素（`getComputedStyle` 的 `position` / `zIndex`），排除 `.guide` 自身与它的祖先；`AVOID_SEL` 保留成**兜底名单**（不依赖它也能让开）。判据：新增一个 `data-probe-float` 的临时浮层，卡片自动避开。
3. **P965 加 `ResizeObserver`**：观察 `#phone-dock`、`#right`、`#left`、`#cook`、`#float`、`#tray` 与卡片自身容器；变化 200 ms 内重算一次（**节流，不要每帧**）。若 `matchMedia` 可用，`orientationchange` 也挂上。
4. 三条都要有**判别力**：把旧写法注回去，探针必须红。

## 五、文件所有权（越界即失败）

**只许改**
- `game/src/ui/guide.ts`
- `game/src/ui/guide.css`（若真要动）
- 新建 `game/tools/mb25b.test.ts`（单测）
- 新建 `tools/gate/mb25b_probe.py`（探针）
- 新建 `docs/引导卡落点稳定MB25′-2026-12-11.md`
- 新建证据目录 `game/data/evidence/mb25b-2026-12-11/`

**禁碰**：`game/src/main.ts`、`game/src/ui/hud.ts`、`game/src/ui/hud.css`、`game/src/ui/panels*`、`game/src/sim/**`、`docs/ACCEPTANCE.md`、`.junshi/ledger.md`、`.junshi/handoff/*`。

## 六、硬约束

1. **不 commit、不 push、不 build、不跑** `eye_gate` / `ai_gate` / `playthrough_gate` / `framediff_probe` / `deploy` / `probe:standin`（四种子归主窗）。这些门由主窗统一跑。
2. 自己的 preview 端口 **4247**；跑完自己关掉。**不许杀 4346**。
3. 探针必须连真界面（Playwright），且**必须带判别力段**（把旧写法注回去 ⇒ 红）。
4. 探针的「病在不在」要写成**状态判据**：底栏/浮层将来变了，判据自动跟着转，不要写死「118」这类历史数字做门槛。
5. 不新增存档字段、不动 `state` 形状；本批**不许**改经济（四种子必须逐位不变，主窗会验）。
6. 交付时附两个探针读数：`node D:/项目/skill/_eval/session_discipline_probe.mjs --days 0` 与 `node D:/项目/skill/_eval/plugin_doctor.mjs`（恒 exit 0，数字贴进回执）。

## 七、必跑命令（在你自己的树里）

```powershell
cd D:\项目\REA\REA\重构\老友粉店\.agents\worktrees\fork51\game
npx tsc --noEmit
npx vitest run --no-file-parallelism tools/mb25b.test.ts src/ui/guide*.test.ts
Start-Process npx.cmd -ArgumentList 'vite','preview','--port','4247','--strictPort'
cd ..
$env:PYTHONPATH='tools\gate'; python -X utf8 tools/gate/mb25b_probe.py --url http://localhost:4247/
```

## 八、坑（都踩过）

- `python -X utf8 -c "…中文…"` 在 PowerShell 必坏 ⇒ 落 `game/.tmp_*.py` 再跑。
- `Set-Content -Encoding utf8` 会加 BOM ⇒ 用 `edit` / `write` 工具改文件。
- preview **只听 IPv6**，URL 写 `http://localhost:4247/`，不要写 `127.0.0.1`。
- `elementFromPoint` 用**屏幕**坐标；判「有没有被盖住」要用真点击或 `elementFromPoint`，不要只看 `getBoundingClientRect`。
- `getComputedStyle` 读自定义属性拿不到计算值 ⇒ 要量尺寸就量元素宽度。
- 网格扫描会慢：`placeGuide` 现在的步长 8 在 1024×768 是一万出头，加 `ResizeObserver` 后**必须节流**。
- 面板/浮层缓存键：只读判断不要依赖「上次渲染的 DOM」。

## 九、九格交付（少一格算没做完）

1. 改了哪些文件 + 每个文件字节数（前后）
2. 单测：文件名 + 例数 + 全过
3. 探针：`tools/gate/mb25b_probe.py` **全 true**，条数要贴出来（含判别力条数）
4. 证据：`game/data/evidence/mb25b-2026-12-11/` 下截图清单（至少：改前摇/改后稳 各一张、新增浮层被让开一张、判别力红一张）
5. 文档：`docs/引导卡落点稳定MB25′-2026-12-11.md`（开罗取证 / 病根 / 逐字改动 / 判据表 / 探针清单 / 新缺口 / 复现命令）
6. 读数表：量尺前后对照（落点坐标、重算次数、卡片与各浮层的重叠 px²）
7. 判据表：每条缺口 → `probe 项名 = true`
8. **新缺口号段：P977–P979**（写进文档「新缺口」小节，并回报给主窗；号码不许越界）
9. 复现命令（含端口）

## 十、验收口径（主窗怎么判你）

- `tsc` 0、你的单测全过、探针全 true 且**至少一条判别力**
- 改完之后 **667×375 / 375×667 / 1024×768 / 1440×900** 四档：引导卡**不压** `#right`、卡片自己三枚按钮可点（`elementFromPoint` 命中自身）
- 四种子**逐位不变**（主窗验；你不用跑）
- 你的改动面**只在本文件所有权内**（主窗会 `git show --name-only` 数）
