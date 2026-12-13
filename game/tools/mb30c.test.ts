/**
 * 批 MB30′（解 P1012 / P1013）：旧实现那套「真执行」的地基，自己也要有判据。
 *
 * P1012 病根：夹具（旧版 `people.ts` 原文）一直是**手放的字符串**。MB28′ 的探针里比过一次
 * （`a_fixture_is_old` 拿 `git show` 对逐行），但探针要起 preview、要 Playwright，
 * 不常在每次提交里跑；夹具悄悄漂一个字，`vitest` 照样全绿。所以这里把**内容 sha256**
 * 钉成常量：夹具改一个字节，这条就红。
 *
 * P1013 病根：`mb28_old.test.ts` 每起一次进程就真编一遍旧实现（`tsc` 一次 110–180 ms），
 * 而夹具逐字固定、编译参数也固定 —— 产物没必要每次重造。缓存搬进了 `old-impl-cache.ts`，
 * 这里钉三件事：命中不重编、命中够快、**改源码键就变**（判据没降）。
 */
import { execFileSync } from "node:child_process";
import { createHash } from "node:crypto";
import { readFileSync, rmSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import {
  compileReadouts,
  compileTsWithCache,
  oldImplCacheFile,
  oldImplCacheKey,
  resetCompileReadoutsForTest,
} from "./old-impl-cache";

const REPO = join(process.cwd(), "..");
const OLD_TEST_TS = join(process.cwd(), "tools", "mb28_old.test.ts");

/**
 * `git show ef2f2f5~1:game/src/data/people.ts` 的 sha256（UTF-8，原样字节）。
 *
 * 怎么来的：把 `mb28_old.test.ts` 里 `String.raw` 的那段读出来、把模板转义（`\`` → `` ` ``）
 * 还原成真源码，再算 sha256；同时拿 `git show` 的输出算一遍，两者相等（这条测试就在验它）。
 * 换夹具 = 必须同时改这个常量，等于在提交里明写「我动了那 68 行」。
 */
export const FIXTURE_SHA256 = "cadbb3572406c68c21567e64e2a7352a62160c9af3ddfff0c898620362d3e647";

/** 从测试文件里把夹具原文抠出来（和探针 mb28_old_probe.py 用的是同一条正则） */
function fixtureRaw(): string {
  const text = readFileSync(OLD_TEST_TS, "utf8");
  const m = /const OLD_PEOPLE_SRC = String\.raw`([\s\S]*?)`;/.exec(text);
  if (!m) throw new Error("夹具没找到：mb28_old.test.ts 里没有 `const OLD_PEOPLE_SRC = String.raw`...`;`");
  return m[1];
}

/**
 * 模板里的转义还原成真源码（`\`` → `` ` ``）——夹具本身没有反斜杠，这一层就是全部差异。
 *
 * 批 MB31′（副窗1，fork51）补一层换行归一：这台开发机 `git config core.autocrlf` 是 **true**，
 * 检出时整份文件被转成 CRLF，而 `FIXTURE_SHA256` 是对 **LF 的 git blob** 算的 ——
 * 于是这条测试在工作区里恒红，与夹具内容无关（实测：原样 sha=`69585e66…`，
 * 去掉 `\r` 后 sha=`cadbb357…`，与常量逐位相同）。
 * 归一化只抹掉 `\r`，不改夹具、不改常量、不改断言强度：真有人动了那 68 行，`\r` 抹不干净。
 */
function normalize(raw: string): string {
  return raw.replace(/\\`/g, "`").replace(/\r\n/g, "\n");
}

function sha256(s: string): string {
  return createHash("sha256").update(s, "utf8").digest("hex");
}

describe("批 MB30′·P1012：夹具的身份是 sha256，不是「我记得没动过」", () => {
  it("夹具逐字节没漂：sha256 与常量一致", () => {
    const actual = sha256(normalize(fixtureRaw()));
    expect(actual).toBe(FIXTURE_SHA256);
    // 顺带把「它到底多长」也钉住：68 行源码（末尾空行不算）
    expect(normalize(fixtureRaw()).trimEnd().split(/\r?\n/)).toHaveLength(68);
  });

  it("夹具真是 git 里那一版：git show 出来的字节 sha256 相同", () => {
    let old = "";
    try {
      old = execFileSync("git", ["show", "ef2f2f5~1:game/src/data/people.ts"], {
        cwd: REPO,
        encoding: "utf8",
        stdio: ["ignore", "pipe", "pipe"],
      });
    } catch (err) {
      // 没有 git / 没有那个提交（比如只拿到 dist 的机器）时，常量仍然是判据；
      // 这里只把「这次没比」说清楚，不假装比过。
      console.warn("git show 取不到旧版 people.ts，本机跳过逐字比对：" + String(err).slice(0, 200));
      return;
    }
    expect(sha256(old)).toBe(FIXTURE_SHA256);
  });

  it("常量是 64 位小写十六进制（别写成大写或截断，否则比对会假绿）", () => {
    expect(FIXTURE_SHA256).toMatch(/^[0-9a-f]{64}$/);
  });
});

describe("批 MB30′·P1013：编译产物按内容哈希缓存", () => {
  // 一个跟产品无关的小夹具：第一次真编（tsc 真起进程），第二次应该直接命中
  const SRC = "export const cacheValue: number = 42;\nexport function twice(n: number): number {\n  return n * 2;\n}\n";
  const NAME = "mb30c_probe_fixture";

  it("第一次真编、第二次命中且不重跑 tsc", () => {
    // 磁盘缓存跨进程活着 —— 这条要量「第一次」，所以先把它删掉
    rmSync(oldImplCacheFile(SRC, NAME), { force: true });
    resetCompileReadoutsForTest();
    const first = compileTsWithCache(SRC, NAME);
    expect(first.cached).toBe(false);
    expect(first.js).toContain("cacheValue");
    const runsAfterFirst = compileReadouts().tscRuns;
    expect(runsAfterFirst).toBe(1);

    const second = compileTsWithCache(SRC, NAME);
    expect(second.cached).toBe(true);
    expect(second.js).toBe(first.js);
    // tsc 没有再起进程 —— 这就是 P1013 要的「不重复编译」
    expect(compileReadouts().tscRuns).toBe(runsAfterFirst);
    expect(compileReadouts().builds.map((b) => b.cached)).toEqual([false, true]);
  });

  it("命中要够快：第二次 ≤ 20 ms（真编一次是 110–180 ms）", () => {
    // 前一条用例已经把产物编出来了 —— 先删掉，让这条真的从「冷」开始量
    rmSync(oldImplCacheFile(SRC, NAME), { force: true });
    const first = compileTsWithCache(SRC, NAME);
    const second = compileTsWithCache(SRC, NAME);
    expect(first.cached).toBe(false);
    expect(second.cached).toBe(true);
    expect(first.ms).toBeGreaterThan(0);
    expect(second.ms).toBeLessThanOrEqual(20);
  });

  it("缓存键追踪源码：改一个字就换键（判据没降）", () => {
    const k1 = oldImplCacheKey(SRC);
    const k2 = oldImplCacheKey(SRC.replace("42", "43"));
    expect(k2).not.toBe(k1);
    // 参数也算进键里：换个 target 就不该复用同一份产物
    expect(oldImplCacheKey(SRC, ["--ignoreConfig", "--target", "es2019", "--module", "commonjs", "--skipLibCheck"]))
      .not.toBe(k1);
  });

  it("0 字节产物不认：缓存文件被写空就重编", () => {
    compileTsWithCache(SRC, NAME);
    const file = oldImplCacheFile(SRC, NAME);
    writeFileSync(file, "", "utf8");
    resetCompileReadoutsForTest();
    const again = compileTsWithCache(SRC, NAME);
    expect(again.cached).toBe(false);
    expect(compileReadouts().tscRuns).toBe(1);
    expect(again.js.trim().length).toBeGreaterThan(0);
  });
});
