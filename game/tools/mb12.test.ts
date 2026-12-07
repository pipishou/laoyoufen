import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";

/**
 * 批 MB12′ 的结构契约（P807 / P808 / P809 / P810）。
 *
 * 这四条都不是「玩法」而是「收尾与尺子」：打烊单脚注离卡片底边多远、
 * 普查能不能出图、普查看的是不是整个世界、同一档连跑两次数不数得一样。
 * 它们最容易在下次改样式或重构工具时被悄悄改回去，所以钉在源码上。
 */

const ROOT = new URL("../../", import.meta.url);
const read = (rel: string) => readFileSync(fileURLToPath(new URL(rel, ROOT)), "utf8");
const noComments = (src: string) => src.replace(/\/\*[\s\S]*?\*\//g, "");

const HUD_CSS = noComments(read("game/src/ui/hud.css"));
const SURVEY = noComments(read("tools/gate/tap_survey.py"));
const FLOOR = noComments(read("tools/gate/tap_floor.py"));

/** 取某选择器的规则体；`at` 给了就在所有同名 @media 里找第一个真有这条规则的。 */
function ruleOf(css: string, selector: string, at = ""): string {
  const scopes: string[] = [];
  if (!at) {
    scopes.push(css);
  } else {
    let from = 0;
    for (;;) {
      const idx = css.indexOf(at, from);
      if (idx < 0) break;
      scopes.push(css.slice(idx));
      from = idx + at.length;
    }
  }
  expect(scopes.length, `找不到 ${at || "根作用域"}`).toBeGreaterThan(0);
  for (const scope of scopes) {
    const hit = scope.match(new RegExp(`${selector.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}\\s*\\{`));
    if (!hit || hit.index === undefined) continue;
    const open = scope.indexOf("{", hit.index);
    let depth = 0;
    for (let i = open; i < scope.length; i += 1) {
      if (scope[i] === "{") depth += 1;
      else if (scope[i] === "}") {
        depth -= 1;
        if (depth === 0) return scope.slice(open + 1, i);
      }
    }
  }
  throw new Error(`找不到规则 ${selector}${at ? `（在 ${at} 里）` : ""}`);
}

describe("P807 · 打烊单脚注不许压在卡片边框上", () => {
  it("基样式给脚注留了底部内边距，卡片自身只留 6", () => {
    expect(ruleOf(HUD_CSS, ".daybox")).toMatch(/padding:\s*0\s+0\s+6px/);
    expect(ruleOf(HUD_CSS, ".dayfoot")).toMatch(/padding:\s*6px\s+14px\s+12px/);
  });

  it("窄屏覆盖也留了内边距（MB10′ 那次把它打回 0，正是 P807 的根因）", () => {
    const narrow = ruleOf(HUD_CSS, ".dayfoot", "@media (max-width: 420px)");
    expect(narrow).toMatch(/padding:\s*6px\s+10px\s+16px/);
  });

  it("没有任何一条 .dayfoot 自身的规则把下内边距写成 0", () => {
    const blocks = [...HUD_CSS.matchAll(/([^{}]*\.dayfoot)\s*\{([^}]*)\}/g)]
      .filter((m) => m[1].trim() === ".dayfoot")
      .map((m) => m[2]);
    expect(blocks.length).toBeGreaterThanOrEqual(2);
    for (const b of blocks) {
      const pad = b.match(/padding:\s*([^;]+);/);
      if (!pad) continue;
      const parts = pad[1].trim().split(/\s+/);
      const bottom = parts.length >= 3 ? parts[2] : parts[0];
      expect(bottom, `.dayfoot 的下内边距被写成了 ${pad[1]}`).not.toMatch(/^0(px)?$/);
    }
  });
});

describe("P808 · 普查能给每个视图出图", () => {
  it("有 --shots 开关，也有建目录", () => {
    expect(SURVEY).toContain('"--shots"');
    expect(SURVEY).toMatch(/os\.makedirs\(shots_dir/);
  });

  it("六个视图都接上了截图回调（dayreport 真跑 + 合成两条路，批 MB13′ 又加事件一屏 ⇒ 8 处）", () => {
    expect(SURVEY.match(/shot_of\("/g)?.length).toBe(8);
    // 账本 / 图鉴 / 赛事三屏走同一个页签循环，所以是 `shot_of(pane)` 而不是字面量
    expect(SURVEY).toContain("shot_of(pane)");
  });
});

describe("P809 · 普查范围要说得清、越界要报错", () => {
  it("有一段可读的范围声明，且写进了报告", () => {
    expect(SURVEY).toContain("SURVEY_SCOPE_NOTE");
    expect(SURVEY).toMatch(/report\["scope_note"\]/);
  });

  it("运行时真的去数 shadow root 与 iframe，越界以 exit 5 结束", () => {
    expect(SURVEY).toMatch(/el\.shadowRoot/);
    expect(SURVEY).toMatch(/querySelectorAll\('iframe'\)/);
    expect(SURVEY).toMatch(/return 5/);
  });
});

describe("P810 · 同一档连跑两次要数得一样", () => {
  it("去重键看 DOM 序号，不看尺寸也不看文字里的数字", () => {
    const body = FLOOR.slice(FLOOR.indexOf("def key_of"), FLOOR.indexOf("def violations"));
    expect(body).toContain('row.get("id")');
    expect(body).not.toContain('row.get("w"');
    expect(body).not.toContain('row.get("h"');
    expect(FLOOR).toContain("data-tap-id");
  });

  it("不达标按最坏读、枚数按最好读", () => {
    const viol = FLOOR.slice(FLOOR.indexOf("def violations"), FLOOR.indexOf("def dedupe"));
    expect(viol).toMatch(/<\s*\(cur\["w"\]\s*\*\s*cur\["h"\]\)/);
    const ded = FLOOR.slice(FLOOR.indexOf("def dedupe"));
    expect(ded).toMatch(/>\s*\(cur\["w"\]\s*\*\s*cur\["h"\]\)/);
  });

  it("普查报的枚数是去重后的元素数，不是采集次数", () => {
    expect(SURVEY).toMatch(/from tap_floor import[\s\S]*dedupe/);
    expect(SURVEY).toMatch(/uniq = dedupe\(rows\)/);
    expect(SURVEY).toMatch(/"total": len\(uniq\)/);
  });
});
