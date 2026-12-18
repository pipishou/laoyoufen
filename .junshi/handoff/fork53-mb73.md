# 批 MB73′ 任务书（fork53）· 视口与监听卫生：visualViewport / aria 尊重 / observer 断连 / 软键盘与安全区模拟

> 派活方：主窗｜日期：2026-12-18｜来源：MB62′–MB70′ 收口仍开的缺口（P1295、P1296、P1297、P1258、P1259、P1260、P1267、P1268）。**只改 `game/src/ui/hud.ts`、`panels.ts`、`guide.css`、`toast-clock.ts`、探针与单测**，不改 `hud.css` / `hud.responsive.css`（那是 fork52 本批的范围）。

## 〇 工作树与分支

- 工作树：`D:\项目\REA\REA\重构\老友粉店\.agents\worktrees\fork53`（旧树已回收勿引用）
- 起手：`git checkout -B batch/mb73-viewport-a11y main`（main = `30419b86`）
- 端口：dev **4253** / preview **4254**（`--strictPort`，用完自停）
- 只许写：`game/src/ui/hud.ts`、`game/src/ui/panels.ts`、`game/src/ui/guide.css`、`game/src/ui/toast-clock.ts`、`tools/gate/mb73_probe.py`、`tools/gate/mb62_probe.py`、`game/tools/mb73.test.ts`、`docs/批MB73-视口监听卫生-2026-12-18.md`、`game/data/evidence/mb73-2026-12-18/`
- 不许写：`game/src/ui/hud.css`、`game/src/ui/hud.responsive.css`、`game/src/sim/**`、别的工作树、`docs/ACCEPTANCE.md`、`.junshi/ledger.md`、`runs/**`
- 新缺口号从 **P1315** 起，最多 **P1321**

## 一 要做的八条

1. **P1295 · 只监听 window.resize**：`panels.ts` 的 resize 重算不看 `visualViewport`（软键盘、部分移动端旋转后的延迟尺寸变化）。改：监听 `window.visualViewport?.addEventListener("resize", …)`（与 window.resize 共用同一重算）；判据：模拟 visualViewport 高度减半 → 重算被触发（探针或单测）。
2. **P1296 · 标题 `aria-label` 无条件同步成全文**：`[data-mtitle]` 有专属描述时不能被覆盖。改：当 `[data-mtitle]` 带 `data-aria-label` 时优先用它，否则用全文。
3. **P1297 · MutationObserver 不 disconnect**：每次 `mountPanels` 新建 observer，重挂/卸载不断开。改：旧实例卸载时 disconnect（或单例复用）；判据：连续开关面板 50 次后观察者数量不增（可测口径写清）。
4. **P1258 · `guide.css` 的 `--z-guide` / `--z-guide-restore` 没有回退值**：单独加载 guide.css 会落 `z-index:auto`。改：加回退值（如 `var(--z-guide, 96)`）。
5. **P1259 · 旧实例残留 Esc 监听**：旧实例断开后 `onUnreadEsc` 的残留段没测。改/补测：卸载时解绑，或 `!isConnected` 自清并在单测/探针里钉住。
6. **P1260 · `mb62_probe --mutate` 只覆盖 P1235/P1236**：补 P1237（三视口展开判据）、P1238（层序）、P1239（监听）的消融红样（新目录，不覆盖旧批证据）。
7. **P1267 · 软键盘顶起未量**：用 visualViewport 高度减半（模拟键盘）验证输入框仍可见、不溢出、面板/按钮不被盖（探针）。
8. **P1268 · safe-area 真值在 Chromium 恒为 0**：注入 40px 安全区（在页面加 padding/margin 模拟 env）后再跑四屏：无溢出、舞台仍装得下；把这种做法写进文档（这是模拟，不是真机，真机仍记 P1266）。

## 二 交付判据

- 新 `tools/gate/mb73_probe.py` 全 true（至少覆盖 1–8 的可测部分）；`--mutate` 至少 1 档红样
- 旧探针不退：`mb62_probe` 18/18（按你树上的可跑性）、`mobile_probe` 117/117、`mb69_probe` 29/29、`mb65_probe` 35/35
- tsc 0 · vitest 全量（新例 ≥3）· 四种子不变（不改 sim）
- 新缺口记 P1315 起；改动只在允许文件内

## 三 交付物

- 改动 + `game/tools/mb73.test.ts` + 探针 + 红样落 `game/data/evidence/mb73-2026-12-18/`
- `docs/批MB73-视口监听卫生-2026-12-18.md`（现状 / 改法 / 判据 / 探针清单 / 红样 / 新缺口 / 复现命令）
- 分支 commit（别 push main）；回执五段式 + commit sha + 树干净 + 端口已停

## 四 别做的事

- 不改 `hud.css` / `hud.responsive.css` / `sim/**`、不改 ACCEPTANCE/ledger、不跨窗
- 不把「模拟」说成真机已验证（P1266 真机 L5 仍是开的）
