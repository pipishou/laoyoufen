# JHC · MB34′（C 组像素工程 + B6 评分表化）

```yaml
id: JHC-MB34-20261213
from: 副窗1（fork51 / batch/mb34-pixel）
to: 主窗（W0 / lead）
goal: 让「像素感」有硬尺子（圆角清零、图标整数化、色板单一真源），并把散在两处的评分常量收成一张表
user: 玩家（老板）；判据来自 docs/开罗设置与内容深度对标与三条主线方案-2026-12-13.md 主线 C + B6
acceptance:
  - 7 个 CSS 里 border-radius 0 处（含 999px 胶囊）
  - 图标尺寸集合 ⊆ {24,48}，14 档消失
  - ui/palette.ts 12 色全部来自 render/palette.ts，字面值 0
  - 判别力自证：加回一处圆角探针必红（flipped=true）
  - 四种子逐位不变 121817/157120/152490/119529
  - 全量单测用例数只增不减（1936 → ≥1943）
scope:
  - game/src/ui/hud.css, hud.responsive.css, pixel.css, panels.css, setup.css, arena.css, story.css
  - game/src/ui/palette.ts
  - game/src/data/score-table.ts（新）+ score-table.test.ts（新）+ tier.ts
  - game/src/sim/score.ts
  - game/tools/mb23b.test.ts（口径收紧）
  - tools/gate/mb34_probe.py（新）+ game/data/evidence/mb34-2026-12-13/
not_doing:
  - 改参考分辨率/竖屏舞台 → C1 决策 A 案：375×667 要铺满须 0.651，整数只能 0.5 留 87px 黑边更丑；真改留 C5/MB40′
  - 48 档图标的实际使用点 → 当前只出 24，48 为 retina 预留，记 P1059
  - 画布 16 色全量进界面 → 界面只用 12 色，记 P1061
  - 三拍做粉 → 另一变因，副窗2 在 batch/mb35-beat 上做
basis:
  - 开罗取证（docs/13）：能抄机制骨架与数值刻度，不能抄界面布局，不许假装抄像素
  - 现代像素六类做法与 pixel-perfect 硬参数（整数倍、Nearest、PPU 一致、位图字只在整数倍清晰）
  - 本作实测：两级非整数缩放（576×432 ×1.125 → ×--stage-scale 0.488）、19 处圆角、图标 16/24=0.667、两套调色板
assumptions:
  - 圆角清零不损可读性（五视口截图已核；胶囊暗示变弱记 P1058）
  - bucketOf 与旧 tierOf 逐值等价 ⇒ 四种子不变（41 项单测 + 四种子实测双证）
open_questions:
  - 48 档图标什么时候真用上（retina？大图标？）
  - 12 色以外的 4 个画布色要不要上界面
artifacts:
  - runs/mb34/run.json, summary.json, 03-验收.md, evidence/
  - docs/像素工程与评分表化MB34′-2026-12-13.md（副窗写）
  - .junshi/solution-MB34-MB35-CB.md（主窗写，含 C1 决策卡 + 12 色映射表）
gate: conditional（13 pass / 0 fail / 1 not_run；只差合并后全量单测）
next: 合并 main 5f349855 → 补跑全量 → 等 B1 rebase → 全门 → 部署
```
