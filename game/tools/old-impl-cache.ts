/**
 * 批 MB30′（解 P1013）：把「一段 TypeScript 源码 ⇒ CommonJS 文本」这一步抽成**带磁盘缓存**的独立模块。
 *
 * 病根（P1013）：`mb28_old.test.ts` 每起一次进程就要真编一遍旧实现，`tsc` 一次 110–180 ms；
 * 而这个夹具是**逐字固定**的（`git show ef2f2f5~1:game/src/data/people.ts` 的原文）。
 * 同一份输入、同一支编译器、同一组参数 ⇒ 产物必然一样，所以产物可以直接落盘复用。
 *
 * 口径没降：缓存键 = `sha256(源码 + tsc 参数)`，夹具改一个字键就变、必然重编
 * （`mb30c.test.ts` 的 `cache_key_tracks_source` 就是在钉这件事）。
 * 产物落 `game/.tmp_oldimpl/<key>/<name>.js`（`.tmp_*` 在 .gitignore 里，不进仓库）。
 *
 * 为什么不用 `ts.transpileModule`：这台机器的 `typescript` 是 **7.0.2 原生版**，
 * 包根 `exports["."]` 只指向 `lib/version.cjs`（只有 `version`），老的 `transpileModule`
 * 在 TS7 上没有了。拿 `node bin/tsc` 走一遍真编译反而更强：真编译器、真 emit、真 CommonJS 产物，
 * 而且不加任何依赖（`esbuild` 在这台机器上没装）。
 */
import { execFileSync } from "node:child_process";
import { createHash } from "node:crypto";
import { existsSync, mkdirSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { join } from "node:path";

/** 编译参数：跟 tsc 命令行里那一串逐字相同，改这里缓存键就变 */
export const TSC_ARGS = [
  "--ignoreConfig",
  "--target",
  "es2020",
  "--module",
  "commonjs",
  "--skipLibCheck",
] as const;

/** 产物根目录（`.tmp_*` 已被 .gitignore 忽略） */
export const CACHE_ROOT = join(process.cwd(), ".tmp_oldimpl");

/** 源码 + 参数的指纹（32 位十六进制足够，且短到能写进提交信息） */
export function oldImplCacheKey(src: string, args: readonly string[] = TSC_ARGS): string {
  return createHash("sha256")
    .update(src, "utf8")
    .update("\u0000", "utf8")
    .update(args.join(" "), "utf8")
    .digest("hex")
    .slice(0, 32);
}

/** 某段源码的产物该落在哪（测试要断言它确实被写出来了） */
export function oldImplCacheFile(src: string, name = "people"): string {
  return join(CACHE_ROOT, oldImplCacheKey(src), `${name}.js`);
}

export interface CompileReadout {
  /** 这次是命中缓存还是真编了一遍 */
  cached: boolean;
  /** 这次花了多少毫秒 */
  ms: number;
  /** 缓存键 */
  key: string;
}

export interface CompileResult extends CompileReadout {
  /** 编出来的 CommonJS 文本 */
  js: string;
}

const builds: CompileReadout[] = [];
let tscRuns = 0;

/** 读数：编了几次、每次命中与否、各花多少毫秒（探针与文档都从这里取数） */
export function compileReadouts(): { builds: CompileReadout[]; tscRuns: number } {
  return { builds: builds.map((b) => ({ ...b })), tscRuns };
}

/** 只给测试用：清读数（不动磁盘缓存） */
export function resetCompileReadoutsForTest(): void {
  builds.length = 0;
  tscRuns = 0;
}

/**
 * 编译一段 TS 源码，产物按内容哈希缓存。
 *
 * 命中判定很朴素：产物文件在、且不是空的。0 字节/半截产物一律不认
 * ——PowerShell 重定向写空文件的坑这台机器踩过（见 AGENTS.md §六）。
 */
export function compileTsWithCache(src: string, name = "people"): CompileResult {
  const t0 = Date.now();
  const key = oldImplCacheKey(src);
  const dir = join(CACHE_ROOT, key);
  const outFile = join(dir, `${name}.js`);

  if (existsSync(outFile)) {
    const hit = readFileSync(outFile, "utf8");
    if (hit.trim().length > 0) {
      const readout: CompileReadout = { key, cached: true, ms: Date.now() - t0 };
      builds.push(readout);
      return { ...readout, js: hit };
    }
  }

  mkdirSync(dir, { recursive: true });
  const entry = join(dir, `${name}.ts`);
  writeFileSync(entry, src, "utf8");
  tscRuns += 1;

  let log = "";
  try {
    // 独立目录里解析不到相对 import —— tsc 会报 TS2307 但仍照常 emit，
    // 所以这里只收日志、不按退出码判成败，成败看产物在不在。
    execFileSync(
      process.execPath,
      [join(process.cwd(), "node_modules", "typescript", "bin", "tsc"), ...TSC_ARGS, "--outDir", dir, entry],
      { encoding: "utf8", stdio: ["ignore", "pipe", "pipe"] },
    );
  } catch (err) {
    const e = err as { stdout?: string; stderr?: string };
    log = String(e.stdout ?? "") + String(e.stderr ?? "");
  }

  if (!existsSync(outFile)) {
    throw new Error(`tsc 没产出 ${name}.js；日志：` + log.slice(0, 800));
  }
  const js = readFileSync(outFile, "utf8");
  // 中间件（.ts 输入）删掉；产物留着当缓存
  rmSync(entry, { force: true });

  const readout: CompileReadout = { key, cached: false, ms: Date.now() - t0 };
  builds.push(readout);
  return { ...readout, js };
}
