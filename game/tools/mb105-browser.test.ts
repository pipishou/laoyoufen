import { spawnSync } from "node:child_process";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";

/**
 * MB105′ · P1433/P1436 Firefox 引擎覆盖的静态 + 纯解析检查。
 * 不启动浏览器：真实 Firefox 五档结果看 runs/W0-mb105/firefox-run/readings.json 与 firefox-report.md。
 */

const read = (rel: string) => readFileSync(fileURLToPath(new URL(rel, import.meta.url)), "utf8");
const IPHONE = read("../../tools/gate/iphone_flow_probe.py");
const GATE_DIR = fileURLToPath(new URL("../../tools/gate", import.meta.url));
const PY = process.env.PYTHON || "python";

function pyProbe(code: string, args: string[] = []) {
  const r = spawnSync(PY, ["-X", "utf8", "-c", code, ...args], {
    encoding: "utf8",
    env: { ...process.env, MB_GATE_DIR: GATE_DIR, PYTHONIOENCODING: "utf-8" },
    timeout: 20000,
  });
  return { status: r.status, stdout: (r.stdout || "").trim(), stderr: r.stderr || "" };
}

const PARENT_PARSER = [
  "import os, sys",
  'sys.path.insert(0, os.environ["MB_GATE_DIR"])',
  "import iphone_flow_probe as p",
  "print(p._build_parent_parser().parse_args(sys.argv[1:]).engine)",
].join("\n");

const CHILD_PARSER = [
  "import os, sys",
  'sys.path.insert(0, os.environ["MB_GATE_DIR"])',
  "import iphone_flow_probe as p",
  "print(p._build_child_parser().parse_args(sys.argv[1:]).engine)",
].join("\n");

describe("MB105′ · iphone_flow_probe.py 的 Firefox 引擎适配", () => {
  it("--engine 真解析：父/子解析器默认 webkit，显式可选 firefox，非法引擎 exit 2", () => {
    expect(pyProbe(PARENT_PARSER).stdout).toBe("webkit");
    expect(pyProbe(PARENT_PARSER, ["--engine", "firefox"]).stdout).toBe("firefox");

    const childDefault = pyProbe(CHILD_PARSER, [
      "--url", "http://localhost:4274/?mode=classic", "--tag", "t",
      "--out-dir", "out", "--dev", "iphone393",
    ]);
    expect(childDefault.status).toBe(0);
    expect(childDefault.stdout).toBe("webkit");

    const childFirefox = pyProbe(CHILD_PARSER, [
      "--url", "http://localhost:4274/?mode=classic", "--tag", "t",
      "--out-dir", "out", "--dev", "iphone393", "--engine", "firefox",
    ]);
    expect(childFirefox.status).toBe(0);
    expect(childFirefox.stdout).toBe("firefox");

    const bad = pyProbe(PARENT_PARSER, ["--engine", "chromium"]);
    expect(bad.status).toBe(2);
    expect(bad.stderr).toContain("chromium");
  });

  it("默认 webkit 保持：默认值/WebKit 启动分支/既有证据目录与诚实声明不变", () => {
    expect(IPHONE).toMatch(/ap\.add_argument\(\s*"--engine", choices=ENGINES, default="webkit"/);
    expect(IPHONE).toMatch(
      /def _launch_browser\(pw, engine\):\s*if engine == "firefox":\s*return pw\.firefox\.launch\(headless=True\)\s*return pw\.webkit\.launch\(headless=True\)/,
    );
    expect(IPHONE).toMatch(/os\.path\.join\(ROOT, "runs", "W0-mb104", tag\)/);
    expect(IPHONE).toContain("return _evid(tag)");
    expect(IPHONE).toContain('"Playwright WebKit（本机模拟，不是真机/真实 Safari');
  });

  it("Firefox 复用现有链路：子进程透传 --engine、pw.firefox.launch、证据落 W0-mb105", () => {
    expect(IPHONE).toContain("browser = _launch_browser(pw, args.engine)");
    expect(IPHONE).toMatch(/def _launch_browser\(pw, engine\):[\s\S]*?pw\.firefox\.launch\(headless=True\)/);
    expect(IPHONE.match(/"--engine", args\.engine/g)?.length ?? 0).toBeGreaterThanOrEqual(2);
    expect(IPHONE).toMatch(/def _evid_for\(tag: str, engine: str\)[\s\S]*?"W0-mb105"/);
    expect(IPHONE).toContain('"engine": args.engine');
    expect(IPHONE).toContain('"engine_label": ENGINE_LABELS[args.engine]');
    expect(IPHONE).toContain("Playwright Firefox（本机模拟，不是真机/真实 Safari/WebKit");
    expect(IPHONE).toContain("probe_watchdog.arm(\"iphone_flow\")");
    expect(IPHONE).toContain("proc.wait(timeout=args.tier_seconds + 15)");
    expect(IPHONE).toContain("_kill_tree(proc.pid)");
    expect(IPHONE).toContain("guard = threading.Timer(TEARDOWN_GUARD_SECONDS, teardown_fire)");
  });

  it("Firefox 上下文仅移除 Playwright 不支持的 is_mobile；webkit 原样、其余手机参数保留", () => {
    const code = [
      "import json, os, sys",
      'sys.path.insert(0, os.environ["MB_GATE_DIR"])',
      "import iphone_flow_probe as p",
      "src = dict(p.IPHONE)",
      'wk = p._context_args("webkit", src)',
      'ff = p._context_args("firefox", src)',
      'print(json.dumps({"src": src, "webkit": wk, "firefox": ff}, ensure_ascii=True, sort_keys=True))',
    ].join("\n");
    const r = pyProbe(code);
    expect(r.status, r.stderr).toBe(0);
    const parsed = JSON.parse(r.stdout) as {
      src: Record<string, unknown>;
      webkit: Record<string, unknown>;
      firefox: Record<string, unknown>;
    };
    expect(parsed.webkit).toEqual(parsed.src);
    expect(parsed.webkit.is_mobile).toBe(true);
    expect(parsed.firefox.is_mobile).toBeUndefined();
    expect(parsed.firefox.viewport).toEqual({ width: 393, height: 844 });
    expect(parsed.firefox.device_scale_factor).toBe(3);
    expect(parsed.firefox.has_touch).toBe(true);
    expect(parsed.firefox.user_agent).toBe(parsed.src.user_agent);
    expect(parsed.src.is_mobile).toBe(true);
  });
});
