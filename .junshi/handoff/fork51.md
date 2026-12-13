# 任务书 · W1 副窗 · 批 MB31′（P1034 + P1036）

> 派活方：W0 主任务窗（`cs_kyp8R8Qq09`，**回信时以 `session_list` 现查为准，别抄这串**）
> 编号：第五十批 **MB31′** ｜ 形态：存量演进（同仓同产品线）｜ 阶段：③开发 → ④测试（本窗只到「三绿 + 探针 + 单测」，合并与全门归主窗）
> JHC：`id=MB31-P1034-P1036` ｜ `from=W0` ｜ `to=W1`

---

## 0 开工三件（先跑，再动手）

```powershell
cd D:\项目\REA\REA\重构\老友粉店\.agents\worktrees\fork51
pwd; git worktree list; git status -sb; git log --oneline -3
```

- 你的工作树是 **`.agents\worktrees\fork51`**，分支 **`batch/mb31-saveiol`**，dev 端口 **4247**，起点 `main@HEAD`；**旧树（batch/mb30-narrow）已回收，勿引用**。
- 树脏或 `pwd` 指不到就停下回报，不许硬跑。
- **只写本树**：不碰 fork52/53/54/55，不改 `main`，不碰 `.junshi/ledger.md` 与 `docs/ACCEPTANCE.md`（单写口归主窗）。

## 1 这一批要什么（一句话）

玩家能把当前局面**导出成一个文件、再原样导回来**；量尺从「只量 iPhone 393 一档」扩成**可自动复跑的机型矩阵**。

## 2 范围

| 面 | 文件 | 说明 |
| --- | --- | --- |
| 存档进出 | `game/src/save.ts` | 导出/导入的序列化与校验 |
| 入口 | `game/src/ui/` 一处（默认：设置页一行两个按钮「导出存档 / 导入存档」） | 不新增子页面、不改版式 |
| 单测 | `game/tests/`（按现有命名习惯） | 往返、坏文件、幂等 |
| 探针 | **新建** `tools/gate/mb31_probe.py` | 全 true 才算过 |
| 量尺 | `tools/gate/iphone_flow_probe.py` | **扩档不改口径**：老 393×844 一档保留，新增 Android 360×800 / 412×915、iPhone 390×844 / 430×932 |

## 3 验收（每条都要能机检，逐条在回执里给读数）

| # | 判据 | 怎么算过 |
| --- | --- | --- |
| A1 | **往返一致** | 导出 → 导入 → `phase`、现金、天数、账本条数 **四项逐位相同** |
| A2 | **两次导出字节相同** | 连续导出两次，两个 JSON 文件 **SHA256 相同**（时间戳只准进文件名，**不许进 payload**；键顺序必须稳定） |
| A3 | **坏文件必须拒绝** | ① 截掉后半段 ② 改一位数字 ③ 把 `version` 改成未来版本 —— 三种都必须**拒绝并给出提示**，且 **`localStorage` 一个字节不变**（先校验、后写入，不许半截生效） |
| A4 | **不新增存档字段** | `SAVE_VERSION` 与字段集合**与 main 完全一致**（本批只做进出，字段归 MB32′）。用 `git diff main -- game/src/save.ts` 自证 |
| A5 | **四种子逐位不变** | 跑 `npm run -s probe:standin`，四组数与 main 上基线**完全一致**（本批不改经济，变了就是错） |
| A6 | **机型矩阵全绿** | `python -X utf8 tools/gate/iphone_flow_probe.py` 五档（老的 393 + 新增四档）全 true |
| A7 | **三绿** | `npx tsc --noEmit` 0 错 · `npx vitest run --no-file-parallelism` 全过（**不许并跑**，用例数只增不减）· 本窗**不跑 build**（归主窗） |

## 4 not_doing（越界即打回）

- 不做云备份、不做自动定时备份、不做多设备同步（P1035 留到上线前）；
- **不新增/不删除任何存档字段**，不改 `SAVE_VERSION`，不动 `sim/`、`data/` 任何数值；
- 不改打烊单、HUD、页签等版式（本批不动界面设计）；
- 不 `commit` / 不 `push` / 不 `build` / 不 `eye_gate` / 不 `ai_gate` / 不 `playthrough` / 不 `framediff` / 不 `deploy` / 不跑替身；
- 不 `session_create`、不给自己派活、不新建会话。

## 5 探针怎么写（照这个来）

- 起 `npx vite preview --port 4247 --strictPort`（preview **只听 IPv6**，URL 写 `http://localhost:4247/`）；
- `mb31_probe.py` 每条断言打印 `name / ok / 读数`，末行汇总 `N/N`，非全 true 退出码非 0；
- 导出/导入要**走真界面**（点真按钮；导入用 Playwright 的 `set_input_files`），不许只调内部函数；
- 临时脚本落 `game/.tmp_*`，交付前删掉。

## 6 回执（五段，缺一段算没做完）

1. **这批做了什么**（文件清单 + 每处为什么）
2. **一句话是什么**（给老板看的，不带术语）
3. **数字怎么动的**（A1–A7 的实际读数；四种子四个数照抄）
4. **探针多少**（`mb31_probe` N/N、`iphone_flow_probe` N/N，贴末行）
5. **还剩什么 + 下一步建议**，并**必须写一条「我自己不放心哪条读数」**（主窗会专门反证这一条）

回信：`session_reply` → **主窗原生别名（派活消息里给了，用前 `session_list` 现查）**。

## 7 参考

- 口径：`.junshi/plan-双窗推进MB31-MB32-2026-12-13.md`
- 缺口原文：`docs/71. 档案：未解缺口与归属.md` §三（P1034 / P1036）
- 上线硬阻断判断：`docs/ACCEPTANCE.md` §六·一
- 会话寻址（两套别名不通用）：`docs/52. 手册：三窗编制与派活.md` §三·二
