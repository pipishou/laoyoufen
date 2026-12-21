# fork52 · MB82′ 阿莫上线（方案 A · 批 2/5）

> 起点 = **合并了 MB81′ 之后的 main**（`flow/` 日循环壳已存在）。先按 `fork51-mb81.md` §4 的契约读合并后的 `game/src/flow/**` 实际实现，再动手。预期分支 `batch/mb82-amo`；dev **4251**、preview **4252**（`Start-Process cmd /c 'npx vite --port 4251 --strictPort --host 127.0.0.1 > ..\runs\.tmp_dev4251.log 2>&1'`，预览 `npx vite preview --port 4252 --strictPort`）。

## 1. 一句话目标

**阿莫开口**：晨报、每张牌一句、晚报三处都由「本地模板 → 缓存 → 远程 `/daily`」的 NarrativeStore 供给；远程文案过护栏（阿拉伯数字/emoji/黑名单/超长/坏 JSON 一律丢弃回落本地），800ms 超时回落，每人每日 2 次上限，断网可离线通关；店长名可改 **2–4 字**（默认「阿莫」，空/超长回落「阿莫」），模板与远程提示一起跟随。

## 2. 只许改这些

- `server/app.py`（及 `server/` 下你新建的小模块/测试）：新增 `POST /daily`
- `game/src/flow/**`：新 `narrative.ts`（NarrativeStore / 护栏 / 缓存 / 计数 / 改名）；改 `shell.ts`、`template.ts`、`shell.css`（接远程、方言钩子不做）
- `game/src/main.ts` 仅当必需；`game/index.html` 仅当新增 css
- 新 `game/tools/mb82.test.ts`（+ 可选 `game/src/flow/narrative.test.ts`）、`tools/gate/ai_text_probe.py`、`tools/gate/mb82_probe.py`
- 新 `game/data/evidence/mb82-2026-12-21/**`、`docs/批MB82-阿莫上线-2026-12-21.md`
- **禁止**：`game/src/sim/**`、旧 UI 文件（hud/panels/guide 等）、`docs/ACCEPTANCE.md`、`.junshi/**`、`runs/**`、改别人探针、`--save-baseline`。

## 3. 契约（在 MB81′ §4 的骨架上加）

### 3.1 服务端 `POST /daily`（`server/app.py`）
- 入参 `{kind:"morning"|"evening", day, facts, memory[], cardIds[], seed}`；出参 HTTP 200 一律为 `{ok:true, local:boolean, text:{...}, tokensIn, tokensOut, ms}`；**任何异常都不许回 500**：超时/上游错/非 200/坏 JSON → 200 + `{ok:true, local:true, text: 服务端本地模板同形}`。
- 上游 key 走服务端环境变量（沿用 `server/app.py` 现有 `/event` 的 key 读取方式，**不写死、不进前端**）；上游超时预算 800ms（`AI_DAILY_TIMEOUT_MS` 可配）；并发/每人每日上限 2（按 IP 兜底）+ 全局日封顶；每次调用把 tokens/耗时/是否回落追加进 `server/logs/usage.jsonl`（不记个人信息）。
- 文本形状全为字符串（禁阿拉伯数字、禁 emoji）：
  `morning`: `{greet, brief:[3 条], cardWhy:{<cardId>: 一句}}`；`evening`: `{headline, body, best, hook, hotlist:[≥2 条]}`。
- 服务端也要过同一套护栏再决定 `local`；提示词里把 `facts` 数字转成中文量词说法、只给「人话素材白名单」（南宁/回南天/赶圩日/三月三/酸笋/豆豉/老友粉等），指示「不写阿拉伯数字、不写 emoji、不编数字、不出现竞品/真实店名」。

### 3.2 客户端 `game/src/flow/narrative.ts`
```ts
export interface NarrativeCtx { kind:"morning"|"evening"; day:number; facts:DailyFacts; cardIds:string[]; memory:string[]; name:string; }
export interface NarrativeStoreApi { morning(...): Promise<MorningText>; evening(...): Promise<EveningText>; }
export function validateDailyText(text: unknown, kind: "morning"|"evening", facts: DailyFacts, cardIds: string[]): { ok: boolean; reasons: string[]; clean: unknown };
export function aiNameOf(storage?: Storage): string; // 读 laoyou.ai.name：trim 后 2–4 个字符，否则 "阿莫"
export function setAiName(name: string, storage?: Storage): string; // 存并返回生效名（不合格回落阿莫并保存为 "" 或删键）
```
- 护栏 reason 至少：`digit`（半角/全角阿拉伯数字 0-9０-９）、`emoji`（扩展 pictographic 范围与非文字符号）、`too_long`（greet≤40 / brief 每条≤40 / cardWhy≤40 / headline≤30 / body≤90 / best≤40 / hook≤40 / hotlist 每条≤24 字）、`empty`、`bad_shape`（缺字段/非字符串/数组长度不对）、`banned`（竞品名/真实店名/政治歧视涉黄，用最小词表即可并写清）、`unknown_card`（cardWhy 键不在当日三张牌里）、`inline_number_words` 不拦（中文数字允许）。
- 清洗策略：整句丢弃回落模板同句（字段级替换）；只要有一处 reason 就 `local=true` 的标记记在 cache 元数据里。缓存键 `day:kind:factsHash`（factsHash = facts+cardIds+name 的短哈希，如 FNV-1a），存 `laoyou.amo.cache`（同日同 kind 不再请求，命中即用，不再耗调用次数）。
- 调用计数 `laoyou.ai.calls = {day, morning:0|1, evening:0|1}`：每天最多 2 次（晨 1 晚 1）；超过/已用 → 直接本地模板。**远程返回失败/超时/被护栏拒 → 不重试、当次回落模板，不计成功**。
- 浏览器端 fetch `VITE_API_BASE` 拼 `/daily`（沿用旧 `/event` 的前缀约定；离线/网络错 → `local=true`）；`AbortController` 800ms 超时。
- 根元素 `[data-flow="daily"]` 暴露 `data-ai-offline="0|1"`（任一次回落即 1 可累计；全远程成功 0）与 `data-ai-local="0|1"`（当前渲染是否本地模板）。沿用 MB81′ 的 `data-ai-voice="<slot>"` 槽位；本地填的 slot 带 `data-ai-local="1"`，远程成功渲染的不带（或 `="0"`）。
- **不挡操作**：渲染文案走原地替换（不弹层、不自锁按钮）；晨报 CTA 在远程未回来时就可点（文案到了再填）；`elementFromPoint` 中心仍命中主 CTA。
- 改名：`laoyou.ai.name`。晨报页放一个小入口 `button[data-flow-rename]`「店长：阿莫 ✎」→ 点开 inline `input[data-flow-ai-name]`（`maxlength=4`）+ `button[data-flow-ai-name-save]`「就叫这个」；保存即写 `laoyou.ai.name` 并重渲模板/请求参数（`name` 进模板与 factsHash）；空或非 2–4 字符 → 回落「阿莫」并提示。改名入口是**可选**控件，不计入 ops 必做；ops_probe 不点它。
- 已渲染的 morning/evening 文案在远程到达后替换；若用户已切到下一幕则不回填上一幕（避免抖动）。

### 3.3 模板与名字
- `template.ts` 全部接受 `name` 参数（默认 `aiNameOf()`），句子里出现「阿莫」的地方换成 name；方言钩子留给 MB84′。

## 4. 12 条留出评测 + 探针

- `game/data/evidence/mb82-2026-12-21/ai-eval.json`：12 条评测集（前 6 开发：四种子 × 关键日的真实 facts 快照：开业日/回南天/三月三或赶圩日/月结/低谷日/高峰日；后 6 留出：空状态、极端亏损、事件弹窗中、断网、超长输入、坏 facts 缺字段）。每条记录：输入摘要、走的路径（remote 200 / timeout / http-error / offline / guard-reject）、是否回落、原因列表、输出文本、S0–S2 失败判定。**若本机没有可用的上游 key 或网络**：如实记 `not_run`/`offline` 并在回执里点名，不许伪造远程输出；回落路径照样逐条验。
- `tools/gate/ai_text_probe.py`（watchdog `arm("mb82")`）：用 Playwright 路由拦截或本地 stub（`page.route`/临时假上游开关）注入：① 正常远程 JSON → 渲染远程文本、`data-ai-local="0"`；② 含阿拉伯数字 → 该句回落模板、`data-ai-local="1"`、`data-ai-offline="1"`；③ 坏 JSON → 回落、不白屏、pageerror 0；④ 超时（stub 延迟 >800ms）→ 800ms 量级回落；⑤ 500 → 回落；⑥ 缓存命中第二次不发请求（数请求次数）；⑦ 每日上限 2 次（晨晚各 1，第二天重置）；⑧ 改名 2–4 字生效、1 字/5 字/空回落阿莫。输出 `ai-eval.json` 或 `ai-text-probe.json` 到 `game/data/evidence/mb82-2026-12-21/`。
- `tools/gate/mb82_probe.py`（真实 preview 4252，在**真 build**下走一遍 `?mode=daily` 3 天）：三处 `[data-ai-voice]` 均渲染非空；`data-ai-offline==="1"`（无代理时）时三处本地模板非空；主 CTA 中心命中；改名后晨报/晚报出现新名，断网模板也跟；仍满足 ops 口径（必做 3、总 ≤5——mb82 探针可复用 ops 逻辑或直接跑 ops_probe）；手机 360×800 无横溢无裁字；pageerror 0。
- `game/tools/mb82.test.ts`：护栏 ≥15 例（数字/全角数字/emoji/超长/空/缺键/未知 cardId/黑名单/合法通过）、缓存/计数/改名/回退顺序各若干例；原 MB81 的 `mb81.test.ts` 仍全过（若契约变了先回报）。

## 5. 门与回执（同 MB81′ §8/§10）

五门 + eye_gate `--slug mb82-2026-12-21`（跑完重跑 mb82/ai_text 补证据）+ 旧探针回归（mobile 117、mb74–mb81、framediff 30/30 不重存、mb77/78/79/80）+ 四种子逐位不变 + `git diff main -- game/src/sim` 为空。新缺口接着记 **P1373–P1377**（写在批文档并回执）。分支提交不 push，五段式回执。
