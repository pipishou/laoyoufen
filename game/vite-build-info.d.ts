// 本仓没装 `@types/node`（tsconfig 只有 ES2022 + DOM lib），而 `vite.config.ts` 要在构建期
// 调一次 git 拿树指纹（P1069 ①）。这里**只声明用得到的那一个函数**，不把 node 全局类型
// 引进 `src/`：既让 `npx tsc --noEmit` 过，也不给游戏代码开 node 类型的口子。
declare module "node:child_process" {
  export function execFileSync(
    file: string,
    args: readonly string[],
    options?: { encoding?: "utf8"; stdio?: readonly ("ignore" | "pipe" | "inherit")[] },
  ): string;
}
