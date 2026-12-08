import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";

/**
 * 批 MB14′ 的结构契约（P838 / P832 + P839）。
 *
 * 这两条都不是玩法，而是「门自己的可信度」：
 * - P838：长跑门对同机残留的 preview / 浏览器敏感。批 MB13′ 首跑 `fps_min 18.0`，
 *   人工清掉多开的 preview 后 54.0 —— 那次是手动清的，这次做成开跑前自检。
 * - P832 + P839：帧差门的 `unstable` 原来只写进报告。真抖了、但两次像素恰好一样时，
 *   门仍然是绿的 —— 于是「静不下来」这件事在门里等于没有。
 *
 * 钉住写法是为了下一批别把这两条悄悄退回「只留痕」。
 */

const ROOT = new URL("../../", import.meta.url);
const read = (rel: string) => readFileSync(fileURLToPath(new URL(rel, ROOT)), "utf8");

const PLAYTHROUGH = read("tools/gate/playthrough_gate.py");
const FRAMEDIFF = read("tools/gate/framediff_probe.py");

describe("P838 · 长跑门开跑前自检端口与残留浏览器", () => {
  it("检测函数在，且端口范围就是门用的那四个", () => {
    expect(PLAYTHROUGH).toContain("GATE_PORTS = (4245, 4246, 4247, 4248)");
    for (const fn of ["port_owners", "stray_browsers", "url_port_of", "preflight_issues"]) {
      expect(PLAYTHROUGH, `缺 ${fn}`).toContain(`def ${fn}`);
    }
  });

  it("--url 自己那个端口不算问题，别的端口才算", () => {
    // 规则写在 preflight_issues 里：先按 url 端口挑出来，再跳过它
    expect(PLAYTHROUGH).toContain("def preflight_issues(url: str, owners: list[str] | None = None, strays: list[str] | None = None)");
    expect(PLAYTHROUGH).toContain("owners = port_owners() if owners is None else owners");
    expect(PLAYTHROUGH).toContain('same = [o for o in owners if port is not None and f"port={port} " in o]');
    expect(PLAYTHROUGH).toContain("if len(same) > 1:");
    expect(PLAYTHROUGH).toMatch(/不是 --url 那个端口/);
  });

  it("残留浏览器只认 Playwright 自己起的那些（不误杀玩家浏览器）", () => {
    expect(PLAYTHROUGH).toContain("remote-debugging-pipe");
    expect(PLAYTHROUGH).toContain("*playwright*");
  });

  it("自检在起浏览器之前跑，命中就 exit 4，--allow-busy 才照跑", () => {
    const i = PLAYTHROUGH.indexOf("issues = preflight_issues(args.url)");
    expect(i).toBeGreaterThan(0);
    // 早于证据目录与浏览器启动 —— 自检不许等到真起浏览器才发现连错了地方
    expect(i).toBeLessThan(PLAYTHROUGH.indexOf("EVIDENCE.mkdir"));
    expect(i).toBeLessThan(PLAYTHROUGH.indexOf("browser, name = launch(pw)"));
    const after = PLAYTHROUGH.slice(i, i + 1200);
    expect(after).toContain("return 4");
    expect(after).toContain("--allow-busy");
  });
});

describe("P832 + P839 · 静不下来就是判红", () => {
  it("--allow-unstable 默认 0（逃生门要人显式开口）", () => {
    expect(FRAMEDIFF).toMatch(/--allow-unstable"[\s\S]{0,120}?default=0/);
  });

  it("`unstable` 非空会被塞进 failed，并写进报告", () => {
    expect(FRAMEDIFF).toContain('report["allow_unstable"] = args.allow_unstable');
    expect(FRAMEDIFF).toMatch(/if len\(unstable_rows\) > args\.allow_unstable:/);
    expect(FRAMEDIFF).toContain('failed.append("unstable×%d" % len(unstable_rows))');
  });

  it("failed 的声明在那段判红之前（批 MB14′ 真踩过 UnboundLocalError）", () => {
    const decl = FRAMEDIFF.indexOf("failed: list[str] = []");
    const use = FRAMEDIFF.indexOf('failed.append("unstable×%d"');
    expect(decl).toBeGreaterThan(0);
    expect(use).toBeGreaterThan(decl);
    expect(FRAMEDIFF.match(/failed: list\[str\] = \[\]/g)?.length).toBe(1);
  });

  it("静定预算可从外面降（判别力用），默认仍是 40", () => {
    expect(FRAMEDIFF).toContain('SETTLE_ROUNDS = int(os.environ.get("FRAMEDIFF_SETTLE_ROUNDS", "40"))');
    expect(FRAMEDIFF).toContain('SETTLE_JS = SETTLE_JS.replace("rounds >= 40", "rounds >= %d" % SETTLE_ROUNDS)');
  });

  it("跳过静定（--no-settle）不算不稳：ran=False 的格子不进 unstable", () => {
    expect(FRAMEDIFF).toMatch(/r\.get\("ran"\) and not r\.get\("stable"\)/);
  });
});
