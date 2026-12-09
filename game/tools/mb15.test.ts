import { execFileSync } from "node:child_process";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";

/**
 * 批 MB15′ / P840 的结构契约：长跑门的两只眼睛要能调、也要看得见调试口。
 *
 * 这条缺口不是玩法，是「门自己的视野」：
 * - 批 MB14′ 把门端口硬写成 4245–4248。换个端口起 preview，门完全看不见它，
 *   多开的进程照样抢主线程，而自检照旧打印「干净」。
 * - 残留浏览器的判据只认 `remote-debugging-pipe` 与 `playwright`。
 *   拿 `--remote-debugging-port=9333` 起的那只，一个都抓不到。
 *
 * 钉住写法 + 钉住行为（真的把 python 叫起来跑一遍），下一批别把它退回「只认那四个端口」。
 */

const ROOT = new URL("../../", import.meta.url);
const ROOT_PATH = fileURLToPath(ROOT);
const read = (rel: string) => readFileSync(fileURLToPath(new URL(rel, ROOT)), "utf8").replace(/\r\n/g, "\n");

const PLAYTHROUGH = read("tools/gate/playthrough_gate.py");

/** 跑一段 python（仓库根为 cwd，`tools/gate` 进 sys.path），把 stdout 按行返回。 */
function py(code: string): string[] {
  const out = execFileSync("python", ["-X", "utf8", "-c", code], {
    cwd: ROOT_PATH,
    encoding: "utf8",
  });
  return out.trim().split(/\r?\n/).map((line) => line.trim());
}

const PRELUDE = "import sys;sys.path.insert(0,'tools/gate');import playthrough_gate as g\n";

describe("P840 · 端口表可配置", () => {
  it("端口表只有一处定义，默认值就是门用的那四个", () => {
    expect(PLAYTHROUGH).toContain('DEFAULT_GATE_PORTS = "4245-4248"');
    expect(PLAYTHROUGH).toContain("GATE_PORTS = parse_ports(DEFAULT_GATE_PORTS)");
    expect(PLAYTHROUGH).toContain("def parse_ports(spec: str) -> tuple[int, ...]:");
    // 老写法不许回来（硬写的四元组）
    expect(PLAYTHROUGH).not.toContain("GATE_PORTS = (4245, 4246, 4247, 4248)");
  });

  it("parse_ports 认区间、逗号、混写与倒序", () => {
    const lines = py(
      PRELUDE +
        "print(g.parse_ports('4245-4248'));" +
        "print(g.parse_ports('4300, 4302'));" +
        "print(g.parse_ports('4245-4247,4300'));" +
        "print(g.parse_ports('4247-4245'))",
    );
    expect(lines).toEqual([
      "(4245, 4246, 4247, 4248)",
      "(4300, 4302)",
      "(4245, 4246, 4247, 4300)",
      "(4245, 4246, 4247)",
    ]);
  });

  it("空表要报错，不许静悄悄当成空表（那等于自检全关）", () => {
    const lines = py(
      PRELUDE +
        "try:\n g.parse_ports('  ')\n print('NO-RAISE')\nexcept ValueError:\n print('ValueError')",
    );
    expect(lines).toEqual(["ValueError"]);
  });

  it("ports_spec 把一串端口压成区间（56 个数字没人看得下去）", () => {
    const lines = py(
      PRELUDE +
        "print(g.ports_spec([4245,4246,4247,4248]));" +
        "print(g.ports_spec([4245,4246,4300,4301,4302]))",
    );
    expect(lines).toEqual(["4245-4248", "4245-4246,4300-4302"]);
  });

  it("端口表永远并上 --url 自己的端口，别的端口照样报", () => {
    const lines = py(
      PRELUDE +
        "print(g.preflight_issues('http://localhost:4300/',owners=['port=4300 pid=9 name=node'],strays=[],ports=(4245,)));" +
        "print(len(g.preflight_issues('http://localhost:4246/',owners=['port=4300 pid=9 name=node'],strays=[],ports=(4245,4300))))",
    );
    expect(lines[0]).toBe("[]");
    expect(lines[1]).toBe("1");
    // 源码里要能看见这条规矩
    expect(PLAYTHROUGH).toContain(
      "checked = tuple(dict.fromkeys(([port] if port is not None else []) + list(table)))",
    );
  });
});

describe("P840 · 残留浏览器认调试口", () => {
  it("判据都在，且判定搬进了纯函数（批 MB16′ 起由 STRAY_RULES 四条规定）", () => {
    // 批 MB16′ / P854：子串表换成四条硬证据规则。这里只守「判定在纯函数里」这一层，
    // 四条规则的细节（含不误杀）由 tools/mb16.test.ts 守。
    expect(PLAYTHROUGH).toContain("STRAY_RULES: tuple[tuple[str,");
    expect(PLAYTHROUGH).toContain('("debug_port", re.compile(');
    expect(PLAYTHROUGH).toContain('("playwright_browsers", re.compile(');
    expect(PLAYTHROUGH).toContain("def stray_hits(rows: list[tuple[int, str, str]]) -> list[str]:");
    expect(PLAYTHROUGH).toContain("def stray_rows() -> list[tuple[int, str, str]]:");
    expect(PLAYTHROUGH).toContain("return stray_hits(stray_rows())");
  });

  it("--remote-debugging-port 命中，干净命令行不误杀", () => {
    const lines = py(
      PRELUDE +
        "print(len(g.stray_hits([(1,'msedge.exe','chrome --remote-debugging-port=9333')])));" +
        "print(len(g.stray_hits([(2,'msedge.exe','chrome --user-data-dir=x')])));" +
        "print(len(g.stray_hits([(3,'chrome.exe','chrome --remote-debugging-pipe')])))",
    );
    expect(lines).toEqual(["1", "0", "1"]);
  });

  it("抓进程的 PowerShell 只负责搬数据，不自己下判断", () => {
    const start = PLAYTHROUGH.indexOf("def stray_rows()");
    const body = PLAYTHROUGH.slice(start, PLAYTHROUGH.indexOf("def stray_browsers()", start));
    // 老的写法把 -like 过滤塞在 PS 里；现在只认命令行全文
    expect(body).not.toContain("-like");
    expect(body).toContain("CommandLine");
  });
});

describe("P840 · 命令行与报告", () => {
  it("--gate-ports / DS_GATE_PORTS / --preflight-only 都在", () => {
    expect(PLAYTHROUGH).toContain('ap.add_argument(\n        "--gate-ports",');
    expect(PLAYTHROUGH).toContain("os.environ.get(\"DS_GATE_PORTS\", DEFAULT_GATE_PORTS)");
    expect(PLAYTHROUGH).toContain('"--preflight-only"');
    // 看不懂的端口表要 exit 2，不许当成干净
    expect(PLAYTHROUGH).toContain('print(f"[playthrough] --gate-ports 看不懂：{exc}")');
    expect(PLAYTHROUGH).toContain("        return 2");
  });

  it("报告要记下这一轮盯了哪些端口、自检看上什么", () => {
    expect(PLAYTHROUGH).toContain('"gate_ports": list(gate_ports),');
    expect(PLAYTHROUGH).toContain('"preflight_issues": list(issues),');
    // 自检提示里给的是真端口表，不是硬写的 4245–4248
    expect(PLAYTHROUGH).toContain("@(%s) -contains $_.LocalPort");
    expect(PLAYTHROUGH).not.toContain("$_.LocalPort -ge 4245");
  });
});
