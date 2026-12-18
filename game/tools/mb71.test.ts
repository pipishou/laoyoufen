/**
 * 批 MB71′（副窗1）· 探针卫生七条 · 源码契约单测。
 *
 * 这些改动都只动 tools/gate/*.py，不碰 game/src；所以这里钉的是
 * 「改了会静默失效」的接线：多点命中、证据目录、默认端口、watchdog、
 * 批次 --evid、GBK 解码兜底、端口占用命令。
 */
import { readFileSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";

const HERE = dirname(fileURLToPath(import.meta.url));
const ROOT = resolve(HERE, "../..");
const read = (rel: string): string => readFileSync(resolve(ROOT, rel), "utf8").replace(/\r\n/g, "\n");

const M66 = read("tools/gate/mb66_probe.py");
const MOBILE = read("tools/gate/mobile_probe.py");
const PLAY = read("tools/gate/playthrough_gate.py");
const M59 = read("tools/gate/mb59_probe.py");
const M68 = read("tools/gate/mb68_probe.py");

describe("MB71′ 探针卫生 · 源码契约", () => {
  it("P1279：命中检测是中心 + 四角五点（而不是只看中心），bad 记录点名字", () => {
    expect(M66).toContain(
      "const hitPts = [[0.5, 0.5, 'center'], [0.15, 0.15, 'tl'], [0.85, 0.15, 'tr'], [0.15, 0.85, 'bl'], [0.85, 0.85, 'br']];",
    );
    expect(M66).toContain("for (const [fx, fy, pname] of hitPts) {");
    expect(M66).toContain("const e = pname === 'center' ? document.elementFromPoint(c.cx, c.cy) : document.elementFromPoint(px, py);");
    expect(M66).toContain("pt: pname");
    expect(M66).toContain('pt = ("[%s]" % b["pt"]) if b.get("pt") else ""');
    expect(M66).toContain("def _inj_hit(pg):");
    expect(M66).toContain('ap.add_argument("--mutate", choices=["overlap", "hide", "hit"], default=None)');
    expect(M66).toContain("mutate-red-hit.txt");
  });

  it("P1280 + P1298：mobile 证据目录走 --slug/默认新日期，默认地址 4250", () => {
    expect(MOBILE).toContain('DEFAULT_SLUG = "mobile-2026-12-18"');
    expect(MOBILE).toContain('EVID = GAME / "data" / "evidence" / DEFAULT_SLUG');
    expect(MOBILE).toContain("--slug");
    expect(MOBILE).toContain('os.environ.get("MOBILE_SLUG", DEFAULT_SLUG)');
    expect(MOBILE).toContain("EVID = GAME / \"data\" / \"evidence\" / slug");
    expect(MOBILE).toMatch(/if not slug or "\/" in slug or "\\\\" in slug or "\.\." in slug:/);
    expect(MOBILE).toContain('URL = os.environ.get("PW_URL", "http://localhost:4250/")');
    expect(MOBILE).not.toContain('evidence" / "mobile-2026-12-17"');
    // mb66.test.ts 钉死的旧三档仍要原样在
    expect(MOBILE).toContain('ap.add_argument("--mutate", choices=["font", "overlap", "hide"], default=None)');
  });

  it("P1292：mb68_probe 接上 watchdog", () => {
    expect(M68).toContain("import probe_watchdog");
    expect(M68).toContain('probe_watchdog.arm("mb68")');
  });

  it("P1261：mb59_probe 默认不写旧批目录，--evid 可换批次目录", () => {
    expect(M59).toContain('DEFAULT_EVID = GAME / "data" / "evidence" / "mb59-2026-12-18"');
    expect(M59).toContain("EVID = DEFAULT_EVID");
    expect(M59).toContain("def _evid_dir(value: str) -> Path:");
    expect(M59).toContain('ap.add_argument("--evid", default=os.environ.get("MB59_EVID", ""),');
    expect(M59).toContain('EVID = _evid_dir(args.evid.strip()) if args.evid.strip() else DEFAULT_EVID');
    expect(M59).not.toContain('EVID = GAME / "data" / "evidence" / "mb59-2026-12-17"');
    expect(M59).toContain("mutate-red-%s.txt");
  });

  it("P1300：playthrough 子进程 stdout 用容错壳，坏字节/空 stdout 都不炸", () => {
    expect(PLAY).toContain("def _run_capture_text(cmd: list[str], timeout: float) -> str:");
    expect(PLAY).toContain('proc = subprocess.run(cmd, capture_output=True, text=True, errors="replace", timeout=timeout)');
    expect(PLAY).toContain('out = getattr(proc, "stdout", None)');
    expect(PLAY).toContain("if out is None:");
    expect(PLAY).toContain('out = out.decode("utf-8", errors="replace")');
    expect(PLAY.match(/subprocess\.run\(/g)?.length).toBe(1);
    expect(PLAY).not.toContain("out = subprocess.run(");
    expect(PLAY).not.toContain("hits = [line for line in out.splitlines()");
  });

  it("P1301：端口冲突提示带查看/清理命令，并保留 --allow-busy", () => {
    expect(PLAY).toContain("def port_conflict_commands(issues: list[str]) -> list[str]:");
    expect(PLAY).toContain("Get-NetTCPConnection -LocalPort %d -State Listen");
    expect(PLAY).toContain("Get-Process -Id %d | Stop-Process");
    expect(PLAY).toContain("for hint in port_conflict_commands(issues):");
    expect(PLAY).toContain("--allow-busy");
    expect(PLAY).toContain("return 4");
    expect(PLAY).toContain("busy_waived");
  });
});
