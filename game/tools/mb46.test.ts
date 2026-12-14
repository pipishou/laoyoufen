/**
 * 批 MB46′（副窗3）：引导卡 `.guide` ↔ 恢复入口 `.guiderestore` 互斥守卫（P1124）。
 *
 * 为什么是源码级断言而不是渲染断言：本仓 `vite.config.ts` 没有 jsdom（全仓单测是纯函数/读源风格），
 * `mountGuide()` 直接 `document.createElement` 与 `innerHTML`。所以这里用「按行为读源码」的写法：
 * 把 `paint()` 的函数体切出来，逐行核对**每一条把某一边 `hidden` 设成 `false` 的语句，前面 4 行内
 * 必须先把另一边设成 `true`**。运行时那一面由 `tools/gate/mb46_probe.py` 的
 * `m2_i_guide_restore_exclusive_stateA/B/C` 在真 DOM 上三状态守。
 *
 * 判别力自证写在最后两例：喂一份「两边都 hidden=false」的伪造源码，解析器必须报出违例。
 */
import { readFileSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";

const HERE = dirname(fileURLToPath(import.meta.url));
const SRC = resolve(HERE, "..", "src", "ui", "guide.ts");
const guideTs = readFileSync(SRC, "utf-8");

/** 切出 `paint()` 的函数体（到下一个 `wrap.addEventListener` 为止） */
const paintBody = (src: string): string => {
  const at = src.indexOf("function paint(state: GameState): void {");
  if (at < 0) throw new Error("guide.ts 里找不到 paint()");
  const end = src.indexOf("wrap.addEventListener(", at);
  if (end < 0) throw new Error("guide.ts 里找不到 paint() 的结束锚点 wrap.addEventListener");
  return src.slice(at, end);
};

/**
 * 互斥不变量：paint() 里任何 `X.hidden = false` 的前 4 行（不跨分支边界）必须先有 `Y.hidden = true`。
 * 返回违例描述数组；空数组 = 互斥成立。
 */
export const exclusivityViolations = (body: string): string[] => {
  const lines = body.split("\n").map((l) => l.trim());
  const out: string[] = [];
  const PAIRS: Array<[RegExp, RegExp, string]> = [
    [/^wrap\.hidden = false;$/, /^restore\.hidden = true;$/, "展开引导卡前没先把恢复入口藏起来"],
    [/^restore\.hidden = false;$/, /^wrap\.hidden = true;$/, "展开恢复入口前没先把引导卡藏起来"],
  ];
  for (let i = 0; i < lines.length; i++) {
    for (const [on, off, why] of PAIRS) {
      if (!on.test(lines[i])) continue;
      let ok = false;
      for (let j = i - 1, k = 0; j >= 0 && k < 4; j--, k++) {
        const prev = lines[j];
        if (prev === "" || prev.startsWith("//")) continue;
        if (off.test(prev)) { ok = true; break; }
        // 回到分支边界/return 还没见到先手 ⇒ 不成立
        if (/^(return\b|if\b|else\b|\}|wrap\.addEventListener)/.test(prev)) break;
      }
      if (!ok) out.push(`paint() 行 ${i + 1}「${lines[i]}」缺互斥先手：${why}`);
    }
  }
  return out;
};

describe("MB46′ 引导卡 ↔ 恢复入口互斥守卫（P1124）", () => {
  it("例 1：当前 paint() 的展开分支互斥（引导卡可见 ⇒ 恢复入口先藏）", () => {
    const body = paintBody(guideTs);
    expect(body).toContain("wrap.hidden = false;");
    expect(body).toContain("restore.hidden = true;");
    expect(exclusivityViolations(body)).toEqual([]);
  });

  it("例 2：收起分支（save.hidden）里恢复入口展开、引导卡先藏", () => {
    const body = paintBody(guideTs);
    const at = body.indexOf("if (save.hidden) {");
    expect(at, "guide.ts 里应当保留 if (save.hidden) 分支").toBeGreaterThan(-1);
    const branch = body.slice(at, body.indexOf("return;", at) + 7);
    expect(branch).toContain("wrap.hidden = true;");
    expect(branch).toContain("restore.hidden = false;");
    // 分支内顺序：先藏卡、再亮恢复入口
    expect(branch.indexOf("wrap.hidden = true;")).toBeLessThan(branch.indexOf("restore.hidden = false;"));
  });

  it("例 3：done / 无剩余步的两条路都是双藏（两边都 true）", () => {
    const body = paintBody(guideTs);
    const done = body.slice(body.indexOf("if (save.done) {"), body.indexOf("return;", body.indexOf("if (save.done) {")) + 7);
    expect(done).toContain("wrap.hidden = true;");
    expect(done).toContain("restore.hidden = true;");
    const pairs = (body.match(/wrap\.hidden = true;/g) ?? []).length;
    const rests = (body.match(/restore\.hidden = true;/g) ?? []).length;
    expect(pairs, "paint() 里双藏分支至少两处（done + 无剩余步）").toBeGreaterThanOrEqual(2);
    expect(rests).toBeGreaterThanOrEqual(2);
  });

  it("例 4（判别力自证）：把展开分支改成两边都 hidden=false ⇒ 解析器必报违例", () => {
    const body = paintBody(guideTs);
    const broken = body.replace(
      /restore\.hidden = true;(\s+)wrap\.hidden = false;/,
      "restore.hidden = false;$1wrap.hidden = false;",
    );
    expect(broken, "伪造源码必须真的被替换过（否则这一例是空转）").not.toBe(body);
    const v = exclusivityViolations(broken);
    expect(v.length, "伪造「两边同时亮」后必须至少报 1 条违例").toBeGreaterThanOrEqual(1);
    expect(v.join("\n")).toContain("展开引导卡前没先把恢复入口藏起来");
    // 原样源码同一解析器必须零违例（对照）
    expect(exclusivityViolations(body)).toEqual([]);
  });

  it("例 5（判别力自证·反向）：把收起分支改成两边都 hidden=false ⇒ 解析器必报违例", () => {
    const body = paintBody(guideTs);
    const broken = body.replace(
      /wrap\.hidden = true;(\s+)restore\.hidden = false;/,
      "wrap.hidden = false;$1restore.hidden = false;",
    );
    expect(broken).not.toBe(body);
    const v = exclusivityViolations(broken);
    expect(v.length).toBeGreaterThanOrEqual(1);
    expect(v.join("\n")).toContain("展开恢复入口前没先把引导卡藏起来");
  });
});
