// 批 MB18′ / P877：把 `parse_lsof_listen()` 与 `parse_ps_procs()` 钉在真 macOS 样本上。
//
// 为什么要在 TS 里跑 python：这两个解析器是 `tools/gate/playthrough_gate.py` 里的纯函数，
// 本机是 Windows，`os.name != "nt"` 那条分支**永远走不到**。唯一能在 CI 与本机都证明
// 「换到 macOS 也认得出」的办法，就是喂真样本、让 python 真跑一遍再把结果 JSON 回来。
// 只断言「返回了东西」是假绿 —— 每条都断言**逐字内容**。
import { execFileSync } from "node:child_process";
import { fileURLToPath } from "node:url";

import { describe, expect, it } from "vitest";

const GATE_DIR = fileURLToPath(new URL("../../tools/gate", import.meta.url));
const PY = process.env.PYTHON || "python";

const DRIVER = [
  "import sys, json",
  "sys.path.insert(0, sys.argv[1])",
  "import playthrough_gate as g",
  "mode = sys.argv[2]",
  "data = sys.stdin.read()",
  'if mode == "lsof":',
  '    ports = tuple(int(x) for x in sys.argv[3].split(","))',
  "    print(json.dumps(g.parse_lsof_listen(data, ports), ensure_ascii=False))",
  'elif mode == "ps":',
  '    keys = tuple(k for k in sys.argv[3].split(",") if k)',
  "    print(json.dumps(g.parse_ps_procs(data, keys), ensure_ascii=False))",
  'else:',
  '    raise SystemExit("mode?")',
].join("\n");

function run(mode: "lsof" | "ps", arg: string, sample: string): string[] {
  const out = execFileSync(PY, ["-X", "utf8", "-c", DRIVER, GATE_DIR, mode, arg], {
    input: sample,
    encoding: "utf8",
  });
  return JSON.parse(out) as string[];
}

// 真 `lsof -nP -iTCP -sTCP:LISTEN` 的表头 + 一行 node（IPv6 通配）。
const LSOF_BASIC = [
  "COMMAND   PID  USER   FD   TYPE             DEVICE SIZE/OFF NODE NAME",
  "node    27432  user   23u  IPv6 0x1234567890      0t0  TCP *:4247 (LISTEN)",
].join("\n");

// 同一端口同一进程的 IPv4 + IPv6 两行（lsof 真的会这么报）。
const LSOF_DUAL = [
  "COMMAND   PID  USER   FD   TYPE DEVICE SIZE/OFF NODE NAME",
  "node    27432  user   23u  IPv6 0x11      0t0  TCP *:4247 (LISTEN)",
  "node    27432  user   24u  IPv4 0x12      0t0  TCP *:4247 (LISTEN)",
].join("\n");

// 表外端口（4310）+ lsof 自己（4246）+ 无关浏览器（9999）。
const LSOF_MIXED = [
  "COMMAND   PID  USER   FD   TYPE DEVICE SIZE/OFF NODE NAME",
  "node    27432  user   23u  IPv6 0x11      0t0  TCP *:4247 (LISTEN)",
  "node    31001  user   23u  IPv4 0x13      0t0  TCP 127.0.0.1:4310 (LISTEN)",
  "lsof    40001  user    3u  IPv4 0x14      0t0  TCP 127.0.0.1:4246 (LISTEN)",
  "Google  41002  user   10u  IPv4 0x15      0t0  TCP 127.0.0.1:9999 (LISTEN)",
].join("\n");

// 真 `ps -eo pid=,args=` 的四种行：vitest、带空格的 .app 路径、替身、无关 node。
const PS_SAMPLE = [
  "  123 node /Users/x/node_modules/.bin/vitest run --no-file-parallelism",
  "  456 /Applications/Google Chrome.app/Contents/MacOS/Google Chrome --remote-debugging-port=9333",
  "  789 node /Users/x/game/standin.probe.js --seed 2",
  "  790 node something-else.js",
].join("\n");

describe("parse_lsof_listen（P877 · POSIX 端口）", () => {
  it("认出 node 监听行，输出与 Windows 同形状（含 port=… 的尾随空格）", () => {
    expect(run("lsof", "4245,4246,4247,4248", LSOF_BASIC)).toEqual(["port=4247 pid=27432 name=node"]);
    // preflight_issues() 是按 f"port={port} " 做子串匹配的，尾随空格丢了自家 preview 就会被当成占用。
    expect(run("lsof", "4245,4246,4247,4248", LSOF_BASIC)[0]).toContain("port=4247 ");
  });

  it("表头行不产出结果，表外端口（4310 / 9999）一律滤掉", () => {
    expect(run("lsof", "4245,4246,4247,4248", LSOF_MIXED)).toEqual(["port=4247 pid=27432 name=node"]);
    expect(run("lsof", "4245,4246,4247,4248,4310", LSOF_MIXED)).toEqual([
      "port=4247 pid=27432 name=node",
      "port=4310 pid=31001 name=node",
    ]);
  });

  it("lsof 自己那行（4246）不算监听者 —— 否则门永远报「端口被占」", () => {
    const onlySelf = [
      "COMMAND   PID  USER   FD   TYPE DEVICE SIZE/OFF NODE NAME",
      "lsof    40001  user    3u  IPv4 0x14      0t0  TCP 127.0.0.1:4246 (LISTEN)",
    ].join("\n");
    expect(run("lsof", "4245,4246,4247,4248", onlySelf)).toEqual([]);
  });

  it("同一端口同一进程的 IPv4/IPv6 两行合成一行（否则「2 个监听」误报）", () => {
    expect(run("lsof", "4245,4246,4247,4248", LSOF_DUAL)).toEqual(["port=4247 pid=27432 name=node"]);
  });
});

describe("parse_ps_procs（P877 · POSIX 邻居进程）", () => {
  it("vitest 与替身两行都算命中，返回整行命令行（与 Windows 分支同形状）", () => {
    expect(run("ps", "standin.probe,probe:standin,vitest", PS_SAMPLE)).toEqual([
      "node /Users/x/node_modules/.bin/vitest run --no-file-parallelism",
      "node /Users/x/game/standin.probe.js --seed 2",
    ]);
  });

  it("带空格的 .app 路径整行保留（`partition(' ')` 之后不再切）", () => {
    const hits = run("ps", "remote-debugging-port", PS_SAMPLE);
    expect(hits).toHaveLength(1);
    expect(hits[0]).toBe(
      "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome --remote-debugging-port=9333",
    );
  });

  it("少一个关键字命中就该变少 —— 判据不是「返回了东西」", () => {
    const all = run("ps", "standin.probe,probe:standin,vitest", PS_SAMPLE);
    const noVitest = run("ps", "standin.probe,probe:standin", PS_SAMPLE);
    expect(all).toHaveLength(2);
    expect(noVitest).toEqual(["node /Users/x/game/standin.probe.js --seed 2"]);
  });

  it("pid 不是数字的行直接跳过，不抛", () => {
    const bad = ["PID ARGS", "  abc node vitest run", "  791 node vitest run"].join("\n");
    expect(run("ps", "vitest", bad)).toEqual(["node vitest run"]);
  });
});
