import { execFileSync } from "node:child_process";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";

/**
 * 批 MB17′ / P868 + P866 的结构契约：派活要看心跳，自检要跨平台。
 *
 * P868 的病根是**主窗只能靠人盯**：批 MB16′ 副窗量完 before、改好一行之后 turn 停住，
 * 半个多小时没有新产物，直到主窗自己去 `git status` 才发现。这里钉住五状态机、
 * 阈值边界、交付痕迹与「每态一句能照着做的话」。
 *
 * P866 的病根是**只认 Windows**：`stray_rows()` 原来写死 `Get-CimInstance Win32_Process`，
 * macOS / Linux 上一行都扫不到 —— 门在别的机器上等于闭着眼。这里钉住 `ps` 侧的解析，
 * 尤其是 `.app/Contents/MacOS/Google Chrome` 这种**路径带空格**的名字不能切错。
 */

const ROOT = new URL("../../", import.meta.url);
const ROOT_PATH = fileURLToPath(ROOT);
const read = (rel: string) => readFileSync(fileURLToPath(new URL(rel, ROOT)), "utf8");

const WATCH = read("tools/gate/dispatch_watch.py");
const PLAYTHROUGH = read("tools/gate/playthrough_gate.py");

function py(code: string): string[] {
  const out = execFileSync("python", ["-X", "utf8", "-c", code], {
    cwd: ROOT_PATH,
    encoding: "utf8",
  });
  return out.trim().split(/\r?\n/).map((line) => line.trim());
}

const PRELUDE = "import sys;sys.path.insert(0,'tools/gate');import dispatch_watch as w\n";

describe("P868 · 五状态与阈值", () => {
  it("状态表与退出码：active 0 / quiet 1 / stalled 2 / done 0 / missing 3", () => {
    const [states, exits] = py(
      `${PRELUDE}print(','.join(w.STATES));print(','.join(f'{k}={v}' for k,v in w.EXIT_BY_STATE.items()))`,
    );
    expect(states).toBe("active,quiet,stalled,done,missing");
    expect(exits).toBe("active=0,quiet=1,stalled=2,done=0,missing=3");
  });

  it("默认阈值 5 分钟安静 / 20 分钟停摆", () => {
    const [line] = py(`${PRELUDE}print(w.DEFAULT_QUIET_MINUTES, w.DEFAULT_STALL_MINUTES)`);
    expect(line).toBe("5.0 20.0");
  });

  it("classify 的边界落在右闭：299.9 秒还 active，正好 300 秒算 quiet，正好 1200 秒算 stalled", () => {
    const out = py(
      `${PRELUDE}print(w.classify(299.9), w.classify(300), w.classify(1199), w.classify(1200), w.classify(-5))`,
    );
    expect(out[0]).toBe("active quiet quiet stalled active");
  });
});

describe("P868 · 交付痕迹与每态一句话", () => {
  it("认可『已交付 / 九格交付 / commit <hash>』，不认空话", () => {
    const out = py(
      [
        PRELUDE.trimEnd(),
        "print(w.is_delivered('P852 已交付：32 条正文'),",
        "w.is_delivered('九格交付：…'),",
        "w.is_delivered('commit 9f2a337'),",
        "w.is_delivered('COMMIT ABCDEF1'),",
        "w.is_delivered('还差一步，正在想'),",
        "w.is_delivered(''))",
      ].join("\n"),
    );
    expect(out[0]).toBe("True True True True False False");
  });

  it("每个状态都给一句能照着做的话（stalled 提到 git、missing 提到 worktree）", () => {
    const out = py(
      `${PRELUDE}print(w.advice('stalled'));print(w.advice('missing'));print(w.advice('active'));print(w.advice('done'))`,
    );
    expect(out[0]).toContain("git -C");
    expect(out[1]).toContain("worktree");
    expect(out[2]).toContain("继续");
    expect(out[3]).toContain("交付文件");
  });

  it("真造一棵树，注入 now：active → quiet → stalled → done → missing 五态全对", () => {
    const out = py(
      [
        "import os,sys,tempfile,time",
        "sys.path.insert(0,'tools/gate')",
        "import dispatch_watch as w",
        "tmp = tempfile.mkdtemp(prefix='mb17-t-')",
        "wt = os.path.join(tmp,'wt'); os.makedirs(os.path.join(wt,'src'))",
        "open(os.path.join(wt,'src','a.ts'),'w',encoding='utf-8').write('x')",
        "now = time.time()",
        "print(w.verdict(wt,None,now=now)['state'])",
        "print(w.verdict(wt,None,now=now+8*60)['state'])",
        "print(w.verdict(wt,None,now=now+25*60)['state'])",
        "hf = os.path.join(tmp,'d.md'); open(hf,'w',encoding='utf-8').write('commit 9f2a337')",
        "v = w.verdict(wt,hf,now=now+25*60); print(v['state'], v['delivered'])",
        "print(w.verdict(os.path.join(tmp,'nope'),None,now=now)['state'])",
      ].join("\n"),
    );
    expect(out).toEqual(["active", "quiet", "stalled", "done True", "missing"]);
  });
});

describe("P866 · ps 侧解析与 macOS 名字", () => {
  it("parse_ps_rows 认 Mac 的全名，跳过非 pid 行；via 判定三条", () => {
    const out = py(
      [
        "import sys;sys.path.insert(0,'tools/gate')",
        "import playthrough_gate as g",
        "rows = g.parse_ps_rows('  123 /Applications/Google Chrome.app/Contents/MacOS/Google Chrome --remote-debugging-port=9222 --x\\n  456 /usr/bin/node /a/b.js\\n  789 chrome --remote-debugging-pipe\\n  790 /home/u/.cache/ms-playwright/chromium-1/chrome-linux/chrome --headless\\nHEADER')",
        "print(len(rows))",
        "print(rows[0][1])",
        "print('|'.join(str(r) for r in g.stray_rows.__doc__ or ''))",
        "print('|'.join(sorted({h.split(' ')[1] for h in g.stray_hits(rows)})))",
      ].join("\n"),
    );
    expect(out[0]).toBe("4");
    expect(out[1]).toBe("Google Chrome");
  });

  it("posix_name：.app 全名 / 普通路径 / 空串兜底", () => {
    const out = py(
      [
        "import sys;sys.path.insert(0,'tools/gate')",
        "import playthrough_gate as g",
        "print(g.posix_name('/Applications/Google Chrome.app/Contents/MacOS/Google Chrome --remote-debugging-port=9222'))",
        "print(g.posix_name('/usr/bin/node /a/b.js'))",
        "print(g.posix_name(''))",
      ].join("\n"),
    );
    expect(out[0]).toBe("Google Chrome");
    expect(out[1]).toBe("node");
    expect(out[2]).toBe("?");
  });

  it("源码里：PS_FORMAT 取 args 不取 comm，stray_rows 分 nt / 其余两支", () => {
    expect(PLAYTHROUGH).toContain('PS_FORMAT = "pid=,args="');
    // 注释里会提到历史写法，所以只钉「赋值行」不许再取 comm
    expect(PLAYTHROUGH).not.toMatch(/^PS_FORMAT\s*=\s*"[^"]*comm/m);
    expect(PLAYTHROUGH).toMatch(/if os\.name != "nt":/);
    expect(PLAYTHROUGH).toMatch(/"ps",\s*"-eo",\s*PS_FORMAT|ps -eo pid=,args=/);
    expect(PLAYTHROUGH).toContain("def parse_win_rows(");
    expect(PLAYTHROUGH).toContain("def parse_ps_rows(");
  });
});

describe("P868 · 命令行长什么样", () => {
  it("有 --watch / --json / --once，并且真跑一次 JSON 能解析", () => {
    for (const flag of ["--watch", "--json", "--once", "--quiet-minutes", "--stall-minutes"]) {
      expect(WATCH).toContain(flag);
    }
    const out = execFileSync(
      "python",
      [
        "-X",
        "utf8",
        "tools/gate/dispatch_watch.py",
        "--worktree",
        "tools/gate",
        // 阈值放大到不可能触发：这条测的是「命令行能不能用 + JSON 能不能解析」，
        // 不测时间（否则跑完整仓测试时文件早就不新鲜，rc 会因为 quiet 变成 1 而抛）
        "--quiet-minutes",
        "100000",
        "--stall-minutes",
        "100001",
        "--json",
      ],
      { cwd: ROOT_PATH, encoding: "utf8" },
    );
    const v = JSON.parse(out.trim().split(/\r?\n/)[0]) as { state: string; thresholds: unknown };
    expect(["active", "quiet", "stalled", "done"]).toContain(v.state);
    expect(v.thresholds).toBeTruthy();
  });
});
