import { execFileSync } from "node:child_process";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";

/**
 * 批 MB16′ / P854 + P855 的结构契约：门的两只眼睛别再「疑神疑鬼」。
 *
 * P854 的病根不是漏报，是**误报**：老判据只要命令行里出现 `playwright` 这个子串就算残留浏览器。
 * 于是 `C:\tools\playwright-helper\x.exe`、`...\ms-playwright\...`（自己正在跑的门）、
 * 甚至玩家浏览器的一个插件目录，全都会被判成「上一个门没关干净」。
 * 门一旦开始误报，人就得去证明自己清白 —— 这比漏一次更伤。
 *
 * P855 的病根是**没留痕**：`--allow-busy` 放行了什么，只往 stdout 丢一句「注意」，
 * 报告里空空如也。事后翻证据，看不出那一轮 fps 是在几个邻居抢 CPU 的情况下量出来的。
 *
 * 这里钉住：四条硬证据规则、误杀用例、放行清单进报告。
 */

const ROOT = new URL("../../", import.meta.url);
const ROOT_PATH = fileURLToPath(ROOT);
const read = (rel: string) => readFileSync(fileURLToPath(new URL(rel, ROOT)), "utf8");

const PLAYTHROUGH = read("tools/gate/playthrough_gate.py");

function py(code: string): string[] {
  const out = execFileSync("python", ["-X", "utf8", "-c", code], {
    cwd: ROOT_PATH,
    encoding: "utf8",
  });
  return out.trim().split(/\r?\n/).map((line) => line.trim());
}

const PRELUDE = "import sys;sys.path.insert(0,'tools/gate');import playthrough_gate as g\n";

describe("P854 · 残留浏览器只认硬证据", () => {
  it("四条规则、四个 via，子串表已经不在", () => {
    expect(PLAYTHROUGH).toContain("STRAY_RULES: tuple[tuple[str,");
    for (const via of ["debug_port", "debug_pipe", "playwright_profile", "playwright_browsers"]) {
      // 长的那条规则换行写，所以只认 via 名本身
      expect(PLAYTHROUGH).toContain(`"${via}"`);
    }
    // 四条规则各有一个 re.compile
    const strayStart = PLAYTHROUGH.indexOf("STRAY_RULES: tuple[tuple[str,");
    const strayEnd = PLAYTHROUGH.indexOf("STRAY_VIAS");
    const block = PLAYTHROUGH.slice(strayStart, strayEnd);
    expect(block.split("re.compile(").length - 1).toBe(4);
    expect(PLAYTHROUGH).toContain("STRAY_VIAS = tuple(via for via, _ in STRAY_RULES)");
    // 老写法不许回来
    expect(PLAYTHROUGH).not.toContain("STRAY_PATTERNS");
    expect(PLAYTHROUGH).not.toContain('for pat in STRAY_PATTERNS');
  });

  it("调试口两种写法都认，并且报出端口", () => {
    const lines = py(
      PRELUDE +
        "print(g.stray_hits([(7,'chrome.exe','chrome --remote-debugging-port=9333')])[0]);" +
        "print(g.stray_hits([(8,'chrome.exe','chrome --remote-debugging-port 9334')])[0]);",
    );
    expect(lines[0]).toBe("pid=7 name=chrome.exe via=debug_port port=9333");
    expect(lines[1]).toBe("pid=8 name=chrome.exe via=debug_port port=9334");
  });

  it("调试管道、Playwright profile、ms-playwright 浏览器目录三条也认", () => {
    const lines = py(
      PRELUDE +
        "print(g.stray_reason('chrome --remote-debugging-pipe'));" +
        "print(g.stray_reason(r'--user-data-dir=C:\\Temp\\playwright_chromiumdev_profile-abc'));" +
        "print(g.stray_reason(r'--user-data-dir=C:\\Users\\u\\AppData\\Local\\ms-playwright\\chromium-1148'));",
    );
    expect(lines).toEqual(["debug_pipe", "playwright_profile", "playwright_browsers"]);
  });

  it("名字里带 playwright 但没有硬证据 ⇒ 一条都不报（这正是 P854）", () => {
    const lines = py(
      PRELUDE +
        "print(len(g.stray_hits([(9,'x.exe',r'C:\\tools\\playwright-helper\\x.exe --serve')])));" +
        "print(len(g.stray_hits([(10,'node.exe','node tools/gate/ios_probe.py')])));" +
        "print(g.stray_reason('') is None)",
    );
    expect(lines).toEqual(["0", "0", "True"]);
  });

  it("抓进程的 PowerShell 现在也看得见 brave / node 拉起的浏览器", () => {
    expect(PLAYTHROUGH).toContain("chromium|brave|node");
    // 但仍然只搬数据，不在 PS 里下判断
    const start = PLAYTHROUGH.indexOf("def stray_rows()");
    const body = PLAYTHROUGH.slice(start, PLAYTHROUGH.indexOf("def stray_browsers()", start));
    expect(body).not.toContain("-like");
    expect(body).toContain("CommandLine");
  });
});

describe("P855 · --allow-busy 放行了什么要留痕", () => {
  it("放行清单进报告，两处来源都要记", () => {
    expect(PLAYTHROUGH).toContain("busy_waived: list[str] = []");
    // 来源一：邻居占 CPU；来源二：开跑前自检没过
    expect(PLAYTHROUGH).toContain('busy_waived.extend("邻居占 CPU：%s" % (line[:200],) for line in busy)');
    expect(PLAYTHROUGH).toContain('busy_waived.extend("开跑前自检：%s" % (line[:200],) for line in issues)');
    expect(PLAYTHROUGH).toContain('"busy_waived": list(busy_waived),');
    // stdout 也要看得见，别只藏在 json 里
    expect(PLAYTHROUGH).toContain("本轮放行了 %d 条（已写进报告的 busy_waived）");
  });

  it("报告字段在 preflight-only 与正式跑两条路上都写", () => {
    const start = PLAYTHROUGH.indexOf("report = {");
    const body = PLAYTHROUGH.slice(start, PLAYTHROUGH.indexOf("(EVIDENCE / run_name)", start));
    expect(body).toContain('"busy_waived"');
    expect(body).toContain('"preflight_issues"');
    // preflight-only 早退之前就要把 waived 打出来
    const preIdx = PLAYTHROUGH.indexOf("if args.preflight_only:");
    const repIdx = PLAYTHROUGH.indexOf("busy_waived: list[str] = []");
    expect(repIdx).toBeGreaterThan(0);
    expect(preIdx).toBeGreaterThan(repIdx);
  });
});
