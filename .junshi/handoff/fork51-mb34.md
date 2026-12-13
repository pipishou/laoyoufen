# 任务书 · 副窗1（fork51）· MB34′ 像素工程 + 评分表化（C 组）

> 读者：被派活的副窗。**你的工作树是 `.agents\worktrees\fork51`，分支 `batch/mb34-pixel`，起点 main@本任务书提交。旧活（MB32′ 结算）已合入 main 并上线，勿引用。**
> 方案原文：`.junshi/solution-MB34-MB35-CB.md`（先读 §二 §三 §四 §五 §七，再动手）。
> 回哪个窗：主任务窗原生别名 **`cs_kyp8R8Qq09`**（用 `session_reply`）。

## 一、这批是纯重构，判据是「什么都没变」

C 组不许改任何一个经济数字。**四种子必须逐位不变**：`121817 / 157120 / 152490 / 119529`（期末现金 `627154 / 532921 / 502530 / 514468`）。任何一位变了 = 你动了经济，停下来回报，不要自己解释成「顺带修好了」。

## 二、范围（只许动这些）

| 文件 | 允许的改动 |
| --- | --- |
| `game/src/ui/hud.css` | 18 处 `border-radius` → 切角（`.pixel-cut` 的 2×2 小方块做法）；3 处渐变 → 纯色或 2 阶抖动（**不许新画渐变**） |
| `game/src/ui/pixel.css` | 1 处 `border-radius` 同上；`:150` 的 `shape-rendering: auto` 改 `crispEdges` 或删掉（C3） |
| `game/src/ui/setup.css` | 1 处渐变，同上 |
| `game/src/ui/palette.ts` | 12 个 key 改成**引用** `render/palette.ts` 的色值（§四 那张表，逐行照搬）；保留 `PX`、`FONT_SIZE`、`hex()`、`applyPalette()` 的对外签名 |
| `game/src/render/palette.ts` | 只许加导出（如 `UI_ALIAS` 映射表 / `PHASER_COLOR` 注释），**不许改任何色值**；4 个 UI 未用色标 `deprecated` 注释、不删 |
| `game/src/data/score-table.ts`（新） | 四维常量表：`dim / weight / cap / bucketBounds(9)`，一行一维 |
| `game/src/sim/score.ts` | 只许把常量改成读表，**算式与封顶顺序一字不动** |
| `game/src/data/tier.ts` | 桶边界改为从 `score-table.ts` 取（消除两处各写一份） |
| `game/tools/mb34.test.ts`（新） | 单测：①表里每维桶边界 9 个且单调递增 ②palette 两处色值一致（`ui` 的每个 key 都能在 render 里找到同值色）③`scoreOf()` 对默认新局的四维读数与改动前逐值相同（把旧读数写死在断言里） |
| `tools/gate/mb34_probe.py`（新） | 见 §四 |
| `docs/24. 规则：视口与缩放.md`（或同名现行文件） | 追加「两级非整数缩放：有意设计（C1 选 A）」一节，写清 576/512=1.125、舞台再乘 `--stage-scale`、为什么不用 0.5（23% 黑边） |
| `docs/美术规范-§14.2-调色板.md`（新，标题自拟） | 把 16 色板写成规范原文（P1046：原文档缺失） |
| `docs/像素工程与评分表化MB34′-2026-12-13.md`（新） | 批文档：开罗怎么做的 / 本作怎么做的 / 判据 / 探针清单 / 新缺口 / 复现命令 |

**不许碰**：`game/src/sim/` 下除 `score.ts` 任何文件、`game/src/main.ts`、`save.ts`、`ledger.ts`、`hud.ts`（逻辑层）、`panels/**`、`data/` 下除 `score-table.ts`/`tier.ts` 的文件。

## 三、C1 只允许做「记录 + 断言」，不许改视口

视口仍是 `stageSizeOf("portrait") = { w: 576, h: 1024 }`、`VIEW_W=512 / VIEW_H=384 / PIXEL_SCALE=2`。
唯一可做的是 canvas backing store：若 `<canvas>` 的 `width/height` 与 `clientWidth/Height` 之间是非整数比，允许按 `devicePixelRatio` 取整——**但改完必须 5 视口截图一致**（见 §五），不一致就退回不动。

## 四、探针 `mb34_probe.py`（全部 true 才算过）

连真界面（`npx vite preview --port 4243 --strictPort`，URL **写 `http://localhost:4243/`**，preview 只听 IPv6）。至少这些键：

| key | 断言 | 故意造假能过吗 |
| --- | --- | --- |
| `a_radius_zero` | `game/src/ui/*.css` 里 `border-radius` 命中数 **= 0**（源码判据） | 不能：改成 `border-radius :` 带空格仍被抓（正则留 `\s*:`） |
| `b_shape_auto_zero` | `shape-rendering:\s*auto` 命中 **= 0** | 不能：`AUTO` 大小写也抓（`(?i)`） |
| `c_icon_sizes` | UI 里图标尺寸集合 ⊆ `{14? 24, 48}`——**先量出现在的集合，把「14 必须消失」写死** | 不能：只允许缩集合，不允许扩 |
| `d_palette_single_source` | 运行时读 `getComputedStyle(document.documentElement).getPropertyValue('--ink')` 等 12 个变量，必须等于 `render/palette.ts` 里的真值 | 不能：运行时值来自 CSS，改 TS 不改 CSS 就红 |
| `e_no_hex_literal` | UI CSS 里 `#[0-9a-f]{3,6}` 字面量命中数 **只许减不许增**（基线数写进探针常量） | 不能：新增字面色值立刻超基线 |
| `f_canvas_ratio` | 5 视口下 `canvas.width / canvas.clientWidth` ∈ 整数或 1/整数 | 不能：非整数比直接红 |
| `g_five_viewports` | 375×667 / 393×844 / 667×375 / 1024×768 / 1440×900 五档都渲染成功、无 pageerror、`.hud` 可见 | 不能：白屏会红 |
| `h_flip_radius`（判别力） | 探针**临时**把一处 `border-radius: 6px` 注回 CSS 后 `a_radius_zero` 必须变红 | 这是判别力自证，必须在结果里打 `flipped=true` |

## 五、五视口截图（C4 改色会动画面，必须留证据）

`game/data/evidence/mb34-2026-12-13/`，命名 `w1-<视口>.png`（375x667 / 393x844 / 667x375 / 1024x768 / 1440x900）。
另存 `w1-colors-before.txt` / `w1-colors-after.txt`：12 个变量改动前后的色值对照表（探针 `d` 会复核 after）。

## 六、门（你自己跑，跑到全绿再回执）

```powershell
cd D:\项目\REA\REA\重构\老友粉店\game
npx tsc --noEmit                                   # 必须 0 错
npx vitest run --no-file-parallelism src/tools     # 本批单测（含 mb34.test.ts）
npx vitest run --no-file-parallelism               # 全量不并跑，用例数只增不减（现 1936）
npm run -s probe:standin                           # 四种子逐位不变，四行都要贴进回执
```

`probe:standin` 大约 6 分钟，**不要与别的长任务同时跑**。

## 七、硬边界

- **不 commit、不 push、不 build、不 deploy**；不跑 `eye_gate`/`ai_gate`/`playthrough_gate`/`framediff`（主窗合并后统一跑）。
- 不改 `.junshi/ledger.md`、`docs/ACCEPTANCE.md`（主窗落账）。
- 不新建会话；不自建工作树。
- 临时脚本一律 `game/.tmp_*`，交付前删干净。
- 面板有缓存键：C4 换色后若某处不重画，先查 `panels.ts:337` 那个大 key（本批按说不该动它，动了就是越界）。

## 八、回执五段（缺一段打回）

1. 这批做了什么（文件清单 + 每个文件一句话）
2. 一句话是什么（给老板看，不用术语）
3. 数字怎么动的（四种子四行 + 期末现金 + 用例数 before/after）
4. 探针多少（`mb34_probe` 键数/绿数 + 判别力 `h_flip_radius` 的 flipped 读数 + 五视口截图清单）
5. 还剩什么 + 下一步建议，**并写一条「我自己不放心哪条读数」**（必须真写，不许写「无」）
