# fork3 · BI′ 任务书（-2 窗，2026-11-29）

> 你在 `D:\项目\REA\REA\重构\老友粉店\.agents\worktrees\fork3`，分支 `batch/bi-midgame`，起点 `76fdbd4`。
> 主检出（`D:\项目\REA\REA\重构\老友粉店`）同时由主窗在做另一批（**BL′「把三道门修成真门」= P551 + P552 + P558**，只改 `tools/gate/*.py`）。
> **两边改的文件一个都不重叠**：你的在 `game/src/data/` `game/src/sim/` `game/src/ui/panels.ts` `game/src/main.ts`；
> 主窗的在 `tools/gate/eye_gate.py` / `tools/gate/site_gate.py` / `tools/gate/framediff_probe.py`。
> 已给你建好 `node_modules` 两条 junction（root 与 game 各一条），`npx tsc` / `npx vitest` 直接能跑。

---

## 0. 开工三读（不做就动手 = 违规）

1. `AGENTS.md`（规矩：技能表、五门、数值纪律、坑）
2. `docs/ACCEPTANCE.md`（当期算什么算过关，**看第五节之三十三 + 第 28 行候选尾巴**）
3. `.junshi/ledger.md` 最后一行（行 172，批 BJ′）

再 `skill` 加载 **`laoyoufen-batch`**；本批要动面板，**必须再加载 `game-ui-ux`**。

---

## 1. 这一批要解什么（P—— 就是 B12）

ACCEPTANCE 里 B12 这条从 11-14 挂到现在：

> **B12「第 3 个月起没决策」** —— 早期真缺口是「第 3 个月后没事干」，现在形态变了：
> **段位在第 25 月左右打满（11 段）之后，连续 12 个月营收几乎不动**（种子 4 实测，
> 替身裁决 `[high/design] T3 有 12 个月营收几乎不动`）。

机制上的证据：`game/src/sim/hook.ts:61`

```ts
export type HookKind = "capacity" | "price" | "grade" | "gear" | "street" | "arena" | "none";
```

**六类钩子里没有「中期新决策」这一类。** 段位打满之后，`grade` 那一支再也进不去
（`checkGrade(state).next` 为 undefined），剩下能提的只有家当 / 街面 / 落场 —— 全是小钱，
于是玩家第 25 月之后每天看到的是同一句话。

**这一批加第七类：`"menu"`（上新一种招牌）。**

### 判据（做完之后哪一项从 false 变 true）

1. `nextHook` 在「段位已打满 + 有招牌可开 + 钱够」时返回 `kind: "menu"`，**排在家当 / 街面之前**。
2. 配方页多一段「招牌」，三条各自写着：名字 / 一句话 / 开通价 / 每天多卖多少碗 / 解锁段位；
   已开的写「已挂上」，段位不够的写「第 N 段才做」。
3. 开通之后 `signatureDailyBowls(state) > 0`，并且**只在主店所在区生效**（分店不算，写进注释）。
4. 替身四种子**必须变**（这是「替身会用到新系统」的批次）。变的方向：月均营收↑、期末现金↓（花在试做费上）。
   逐位不变 = 那套系统在替身里是死的，等于没做。

---

## 2. 只改这些文件（任务书外的一律标 `(EXTRA, 任务书外)`）

| 文件 | 干什么 |
| --- | --- |
| **新建** `game/src/data/signature.ts` | 三条招牌的定义（纯数据，不许有副作用、不许 import sim） |
| **新建** `game/src/sim/signature.ts` | `signatureViews(state)` / `openSignature(state, id)` / `signatureDailyBowls(state)` / `signatureDrawBonus(state)` |
| `game/src/sim/state.ts` | `GameState` 加 `signature: string[]`（**只加这一个字段**，起手 `[]`；顺手在 `sim/save.ts` 的兜底里判一次数组） |
| `game/src/sim/hook.ts` | `HookKind` 加 `"menu"`；`nextHook` 里加一段（见第 3 节的位置要求） |
| `game/src/sim/align.ts` | `FocusSec` 加 `"menu"`（不然 `todayFocus` 会把它落进 `none`，红标指错） |
| `game/src/ui/panels.ts` | 配方页加「招牌」一段 + `PanelActions` 加 `openSignature(id)` |
| `game/src/main.ts` | 实现 `openSignature(id)`（照 `buyGear` 的写法：调 sim、`toast` 用返回的 `reason`、`refresh()`） |
| **新建** `game/src/sim/signature.test.ts` | 至少 8 条单测 |
| `game/src/sim/hook.test.ts` | 加 2 条：段位打满时提 menu；钱不够时提「卖了钱先试做」 |

**不要动**：`customer.ts`（到店率）、`bottleneck.ts`、`telemetry.ts`、`hud.css` / `hud.responsive.css` / `hud.ts`、
`setup.*`、**`tools/gate/` 下任何文件**（`eye_gate.py` / `site_gate.py` / `framediff_probe.py` 主窗正在改）、
`docs/ACCEPTANCE.md`、`.junshi/ledger.md`、`deploy/`。撞了就是事故。

---

## 3. 三条招牌怎么定（数值纪律：小、正面、可解释）

数据放 `data/signature.ts`，形状照 `data/expansion.ts`：

```ts
export interface SignatureDef {
  id: SignatureId;            // "chaofen" | "yajiao" | "niunan"
  name: string;               // 「老友炒粉」
  pitch: string;              // 一句话（不含数字、不含别家作品名）
  kairo: string;              // 开罗对应哪一类（有就写，没有就写「开罗的菜单只有主碗，这一条是本作加的」）
  minGrade: number;           // 解锁段位：8 / 9 / 10
  openCostYuan: number;       // 试做费：18,000 / 26,000 / 34,000
  extraBowls: number;         // 每天多卖几碗（含复购）：12 / 16 / 20
  drawBonus: number;          // 到店加成（乘在 spawnChanceAt 上）：0.03 / 0.04 / 0.05
}
```

**为什么是「多卖几碗」而不是「改价」**：改价会撞 `price-war` / `market` 那一族，
`spawnChanceAt` 已经有 17 个因子，再加一个乘数要极其小心。所以：

- `extraBowls` **不进 `spawnChanceAt`**，而是在 `sim/signature.ts` 里算一个
  `signatureDailyBowls(state)`，由**调用方**决定怎么用 —— 本批只让它在
  **钩子的判据**与**面板的文案**里出现（也就是「说了但没生效」是**不可接受**的，
  所以你必须真的接一处模拟：建议接在 `state.capacity` 的日上限兜底上，
  或接在 `customer.ts` 的 `demandCapOf` 之后 —— 但 `customer.ts` 不许动，
  那就接在 `sim/bottleneck.ts` 之外的地方：`recordDay` 里把 `served` 加上迷你值不行。

**这一条你自己判断，但必须满足**：`signatureDailyBowls(state) > 0` 时，
**替身四种子必须变**，并且你能说清「变在哪一行代码」。如果一天之内接不进去，
就退回更保守的接法：`drawBonus` 乘进 `spawnChanceAt`（改 `customer.ts` 的那一行
**允许**，但要写在交付块的 `files` 里并标 `(EXTRA, 任务书外：接了 customer.ts 的一个乘数)`）。

### 钩子那一段插在哪（`hook.ts:275 nextHook`）

插在 **① 段位之前、⓪ 产能之后**（产能是「今天要出事」的优先级，比上新高）：

```ts
// ⓪ 产能 …
// ⓪.5 上新（批 BI′）：段位打满之后，唯一还能改结构的事
const sig = signatureViews(state).find((v) => v.canOpen);
if (sig && !capacityGain(state).demandBlocked) {
  const head = state.cash >= sig.def.openCostYuan
    ? `试做一道「${sig.def.name}」`
    : `卖了钱试做「${sig.def.name}」`;
  return { text: `${head}（${yuan(sig.def.openCostYuan)}）`, kind: "menu", key: `menu:${sig.def.id}`, urgency: "normal", ref: { cost: sig.def.openCostYuan, gain: sig.def.extraBowls } };
}
// ① 段位 …
```

`ref` 的形状要跟 `HookPlan.ref` 对齐（`{ gearId?, equipId?, cost, gain }`），
多出来的 id 放 `key` 里（`menu:chaofen`），不要去扩 `ref` 的类型。

---

## 4. 两条硬约束

1. **不加数值到「已经平衡过的地方」**：`BOWL` / `CAPITAL` / `LABOR` / `anchors.ts` 一行都不许改。
   招牌的价钱与碗数写在 `data/signature.ts` 里，并在文件头注释写清「按什么折算的」
   （照 `data/branches.ts` 的写法：`monthBowlsOf × BOWL.marginYuan` 反推回本月）。
2. **文案不许出现别的作品名**（`copy_gate` 会拦）。`kairo` 字段写「开罗的 X 是 Y」这类
   **描述性对照**是允许的（现有 `data/branches.ts` 就这么写），但**玩家可见的那几句**里不许有。

---

## 5. 必须跑的命令（跑完把数字填进交付块）

```powershell
cd D:\项目\REA\REA\重构\老友粉店\.agents\worktrees\fork3\game
npx tsc --noEmit
npx vitest run --no-file-parallelism     # 基线：114 文件 1155 用例，加了 signature.test.ts 应 +1 文件
npm run -s build                          # 只为确认能构建
npx vite preview --port 4247 --strictPort # 你的端口是 4247（4246 归主窗），URL 写 http://localhost:4247/
```

**禁止**：`npm run -s probe:standin`（282 秒纯 CPU，会把主窗的长跑门抢死）、
`npm run build` 之后再去动 `game/dist`（主窗部署读的是主检出）。
**四种子你不要跑**，写在交付块 `seeds: NOT_RUN（禁 standin）→ 需主窗钉`。

探针：本批**不新建** `tools/gate/*_probe.py`（`tools/gate/` 整个目录归主窗，这一批它的 BL′ 正在改那三个门脚本）。
合并后由主窗统一跑 `bl_probe.py` / `bi_probe.py`。但**必须**在交付块里写清「配方页那一段的文案实测值」，
格式见 `cards:` 那一格 —— 你在 4247 上用 Playwright 自己量出来填进去即可（不用写探针文件）。

---

## 6. 干完怎么交（照 `--- DELIVER ---` 九格，一格不许留空）

commit 到你自己的分支（**不要 push**），然后把下面这段填满，`session_reply` 回 `cs_K0xBRZbDid`：

```text
--- DELIVER ---
branch:  batch/bi-midgame
commit:  <完整 hash>
files:   game/src/data/signature.ts:1-<N> | game/src/sim/signature.ts:1-<N> | ...  （任务书外的标 (EXTRA, 任务书外)）
checks:  tsc=0 | vitest=<Nf/Mt> pass | probe=N/A（本批不出探针，主窗合并后统一跑）
seeds:   NOT_RUN（禁 standin）→ 需主窗钉：四种子**必须变**，方向：月均营收↑、期末现金↓
cards:   signature_row_1=「老友炒粉 · 第 8 段 · 试做 ¥18,000 · 每天多卖 12 碗」 | ...
gaps:    <本批发现但没做的问题，空格分隔>
--- END ---
```

`seeds: NOT_RUN` 与 `checks: probe=N/A` **必须写出来，不能留空** —— 留空与「跑了全过」读起来一样。

---

## 7. 边界（越界就是事故）

- 只写第 2 节列的文件；`panels.ts` 里**只加**「招牌」一段与 `PanelActions` 的一个方法，不许顺手改别段。
  「招牌」那一段插在配方页 `data-pane="recipe"` 的**左栏末尾**（`line 312` 那个「售价 · 客单价」滑条**之前**），
  用现成的 `.sechd` + `.lmeta` + `.lbtns` 三件套，**不要新增 CSS 类**（`hud.css` 归主窗，本批不许动）。
- `state.ts` 只加 `signature: string[]` 一个字段；`SAVE_VERSION` **不动**（仍 37），
  老存档 `parsed.signature` 缺失时兜底成 `[]`（放 `sim/save.ts`，加到已有的兜底块里）。
- 面板缓存键：**加了字段就同步 `renderX` 的 key**（这个仓库踩过 13 次，见 AGENTS.md 第六节）。
  「招牌」这一段如果是新 pane 的一段，就把 `state.signature.length` 与各条的 `canOpen` 一起进 key。
- 不碰 `docs/ACCEPTANCE.md`、`.junshi/ledger.md`、`deploy/`、`tools/gate/site_gate.py`。
- 不跑 standin，不连服务器，不 push。

---

### 7-bis. 批 BI′ 交付块（fork3 / BI′）

```text
--- DELIVER ---
branch:  batch/bi-midgame
commit:  72d88f0f533471cc01be117172cbd415fee9d0b2
files:   game/src/data/signature.ts:1-80 | game/src/sim/signature.ts:1-120 | game/src/sim/state.ts:651-659,951 | game/src/sim/save.ts:21,678-686 | game/src/sim/hook.ts:31,62,350-370,462 | game/src/sim/align.ts:46,103,141 | game/src/ui/panels.ts:6,256,290-300,347-352,506-509,2280-2310,2354-2362 | game/src/main.ts:76,308-315 | game/src/sim/signature.test.ts:1-164 | game/src/sim/hook.test.ts:16-17,106-166 | (EXTRA, 任务书外：接了 customer.ts 的一个乘数) game/src/sim/customer.ts:32,266-270 | (EXTRA, 任务书外：替身会挂招牌，不接则四种子不可能变) game/src/sim/standin.probe.ts:21,247-250,388-399,530 | (EXTRA, 任务书外：给「招牌」加了 hook 口吻池，否则副行会把招牌说成灶台的事) game/src/ai/lines.ts:191-200 | game/data/evidence/bi-midgame/{01-bi-signature.png,02-bi-opened.png,03-bi-locked.png,bi.json}
checks:  tsc=0 | vitest=115f/1167t pass（基线 114f/1155t ⇒ +1 文件 +12 例）| probe=N/A（本批不出探针，主窗合并后统一跑）
seeds:   NOT_RUN（禁 standin）→ 需主窗钉：四种子**必须变**，方向：月均营收↑、期末现金↓
cards:   signature_row_1=「老友炒粉｜镬气足、出锅快，专治「今天不想等」的人｜每天多卖约 12 碗 · 进店多 3% · 管一辈子｜评到第 8 段才能挂｜¥18,000」 | row_2=「酸笋鸭脚粉 … 每天多卖约 16 碗 · 进店多 4% … 第 9 段｜¥26,000」 | row_3=「牛腩粉 … 每天多卖约 20 碗 · 进店多 5% … 第 10 段｜¥34,000」 | opened=标签「已挂上」+ 按钮消失 + 右端「挂在门口」+ 段头「招牌 · 门口立一块 老友炒粉 · 每天多卖约 12 碗」 | locked(grade7)=标签「第 9 段才做」「第 10 段才做」+ 按钮「段位不够」(disabled) | click=现金 200,000→182,000、capacity 200→212、toast「「老友炒粉」挂到门口了：镬气足、出锅快，专治「今天不想等」的人」 | mobile375=docScroll 375 == innerW 375（无横向溢出），section 缩放后宽 225
gaps:    ① 招牌写「每天多卖约 N 碗」是「日上限 +N」的口径（与 expansion 的 capacity 同一道闸），实际能不能卖到 N 还要看位子/来客/最慢那一环 —— 玩家可能读成承诺（与 BH′「一天最多约 N 碗」同型的措辞风险）② `drawBonus` 与 `extraBowls` 是两个通道服务同一个承诺，没有单一出口核对它们等比例（改一个忘一个不会有测试红）③ 招牌只在主店生效，但界面上没有一句「开分店不算」 ④ `signature: string[]` 是可选字段，`save.ts` 兜底成 `[]`，但没有针对「老档 + 已挂招牌」的读档往返测试 ⑤ 替身守卫 ¥40,000 是拍的（不是跑出来的），四种子要等主窗用真跑校准
--- END ---
```
