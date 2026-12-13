/// <reference path="./vite-build-info.d.ts" />
import { execFileSync } from "node:child_process";
import { defineConfig, type Plugin } from "vite";

/**
 * 构建期写死的「这包是哪棵树」（P1069 ①，批 MB34b）。
 *
 * 为什么要它：端口并集为空只能证明**没连错端口**，证明不了**连对了树** ——
 * dev 起在另一棵树、端口却恰好是 4247，探针照样全 true。所以把树指纹打进包，
 * 让探针启动时就能比「期望 branch/sha」与「实到 branch/sha」。
 *
 * 纪律：只许 branch / sha / dirty / builtAt 四个字段，**绝对路径一概不进包**
 * （`D:\项目\...` 会进生产包，也会被 copy_gate 盯上）。取不到 git 就降级
 * `unknown`，宁可探针记 S2，也不许构建崩。
 */
type BuildInfo = { branch: string; sha: string; dirty: boolean | null; builtAt: string };

function git(args: string[]): string {
  try {
    return execFileSync("git", args, { encoding: "utf8", stdio: ["ignore", "pipe", "ignore"] }).trim();
  } catch {
    return "";
  }
}

function readBuildInfo(): BuildInfo {
  const sha = git(["rev-parse", "--short=8", "HEAD"]);
  const raw = git(["rev-parse", "--abbrev-ref", "HEAD"]);
  // 四字段一起降级：这里**不许**用 new Date()，否则没装 git 的机器上两次构建就不同了
  if (!sha) return { branch: "unknown", sha: "unknown", dirty: null, builtAt: "unknown" };
  const porcelain = git(["status", "--porcelain"]);
  return {
    // detached（`--abbrev-ref` 回 HEAD）时写 HEAD@<sha>，否则分支名
    branch: raw && raw !== "HEAD" ? raw : `HEAD@${sha}`,
    sha,
    dirty: porcelain.length > 0,
    // 取 **HEAD 的提交时间**，不取构建时刻：语义是「这包里的代码什么时候提交的」，
    // 而且同一 HEAD 重复构建 ⇒ 四字段全同 ⇒ 产物逐字节相同（门里有一条硬判据就是这个）。
    builtAt: git(["show", "-s", "--format=%cI", "HEAD"]) || "unknown",
  };
}

const BUILD_INFO = readBuildInfo();

/**
 * dev 侧补丁：Vite 8 的 `vite:define` 在 dev 对 **client** 变换里直接 return
 * （node_modules/vite/dist/node/chunks/node.js：`if (this.environment.config.consumer === "client") return;`），
 * 于是 `define` 只在 build 生效、dev 会把 `__BUILD_INFO__` 原样送进浏览器 ⇒ 运行时 ReferenceError。
 * 探针 a/b 量的正是 dev，所以 serve 期用同一份 BUILD_INFO 做一次等价替换。
 * `(?<!const )` 是为了跳过 `declare const __BUILD_INFO__: BuildInfo;` 这行类型声明。
 */
function buildInfoDevPlugin(): Plugin {
  const literal = JSON.stringify(BUILD_INFO);
  return {
    name: "laoyou-build-info-dev",
    apply: "serve",
    transform(code, id) {
      if (!id.includes("/src/") || !code.includes("__BUILD_INFO__")) return null;
      return { code: code.replace(/(?<!const )__BUILD_INFO__/g, literal), map: null };
    },
  };
}

export default defineConfig({
  base: "./",
  server: { port: 5173, open: false },
  define: {
    __BUILD_INFO__: JSON.stringify(BUILD_INFO),
  },
  plugins: [buildInfoDevPlugin()],
  build: {
    target: "es2022",
    assetsInlineLimit: 0,
    chunkSizeWarningLimit: 2000,
  },
});
