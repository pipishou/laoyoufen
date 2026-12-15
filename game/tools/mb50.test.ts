import { describe, expect, it } from "vitest";
import { existsSync, readFileSync, readdirSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

/**
 * 批 MB50′（副窗2）· 首屏拆包契约。
 * 钉住三件事：
 *  1) main.ts 不再静态引入首屏用不到的大块（phaser / world / setup / panels / beat / ledger）；
 *  2) 这些块全部走动态 import()（懒加载 chunk），而且入口按阶段只在需要时拉；
 *  3) 构建产物（dist 存在时）确实拆出了独立 chunk，入口 html 仍只指 index-*.js。
 */

const HERE = dirname(fileURLToPath(import.meta.url));
const ROOT = resolve(HERE, "..");
const MAIN = resolve(ROOT, "src/main.ts");

function readMain(): string {
  return readFileSync(MAIN, "utf8").replace(/\r\n/g, "\n");
}

describe("首屏拆包契约（MB50′）", () => {
  it("main.ts 没有静态值引入 phaser / world / setup / panels / panels/beat", () => {
    const src = readMain();
    // 注：./ui/panels/ledger 有一行只用于类型位的引脚 import（tools/mb25.test.ts:73 读源码断言），
    //     构建期擦除、运行期走动态 import —— 单独断言见下一条。
    const banned = ["phaser", "./render/world", "./ui/setup", "./ui/panels", "./ui/panels/beat"];
    for (const mod of banned) {
      // 静态值 import：import ... from "<mod>"（任何换行、命名/默认/占位）；import type 不算
      const re = new RegExp(
        String.raw`^\s*import\s+(?!type\b)[\w\s{},*$]+\s+from\s+["']` +
          mod.replace(/[.*+?^${}()|[\]\\]/g, "\\$&") +
          String.raw`["']`,
        "m",
      );
      expect(re.test(src), `main.ts 仍在静态引入 ${mod}`).toBe(false);
      const reSide = new RegExp(String.raw`^\s*import\s+["']` + mod.replace(/[.*+?^${}()|[\]\\]/g, "\\$&") + String.raw`["']`, "m");
      expect(reSide.test(src), `main.ts 仍在静态副作用引入 ${mod}`).toBe(false);
    }
  });

  it("账本引脚 import 只用于类型位（esbuild 擦除），运行期走动态 import（账本仍懒加载）", () => {
    const src = readMain();
    expect(src).toMatch(
      /import \{ toggleLedgerMore as toggleLedgerMoreImpl \} from "\.\/ui\/panels\/ledger";/,
    );
    expect(src).toMatch(/export type Mb25LedgerPin = typeof toggleLedgerMoreImpl;/);
    expect(src).toContain('import("./ui/panels/ledger")');
    // 引脚绑定除 typeof 外不得被当值用（否则构建期不擦除，账本会回首屏）
    const uses = src.match(/toggleLedgerMoreImpl/g) ?? [];
    expect(uses.length).toBe(4); // import 别名 + typeof + 动态 import 解构别名 + 调用（局部解构变量）
  });

  it("这些块全部是动态 import()（懒加载）", () => {
    const src = readMain();
    for (const mod of ["phaser", "./render/world", "./ui/setup", "./ui/panels", "./ui/panels/beat", "./ui/panels/ledger"]) {
      expect(src.includes(`import("${mod}")`) || src.includes(`import('${mod}')`), `main.ts 缺动态 import("${mod}")`).toBe(true);
    }
  });

  it("首屏阶段闸：setup 期不拉 Phaser（等 pointerdown/keydown 预热），其它阶段才 bootWorld", () => {
    const src = readMain();
    expect(src).toContain('state.phase !== "setup"');
    expect(src).toContain("worldBooted");
    expect(src).toMatch(/addEventListener\("pointerdown",\s*warmWorld/);
    expect(src).toMatch(/addEventListener\("keydown",\s*warmWorld/);
  });

  it("panels 只在第一次调用 ensurePanels() 时拉，且带 hudRoot 非空断言", () => {
    const src = readMain();
    expect(src).toContain("function ensurePanels()");
    expect(src).toContain("mountPanels(hudRoot!, panelActions)");
    expect(src).toContain("void ensurePanels().then");
  });

  it("dist 存在时：入口 html 仍指 index-*.js，且拆出了懒加载 chunk（setup/panels/phaser/world…）", () => {
    const assets = resolve(ROOT, "dist/assets");
    const htmlPath = resolve(ROOT, "dist/index.html");
    if (!existsSync(assets) || !existsSync(htmlPath)) {
      console.warn("[mb50.test] dist 不存在，跳过构建产物断言（先 npm run -s build）");
      return;
    }
    const html = readFileSync(htmlPath, "utf8");
    expect(html).toMatch(/assets\/index-[A-Za-z0-9_-]+\.js/);
    const names = readdirSync(assets).filter((f) => f.endsWith(".js"));
    for (const prefix of ["setup-", "panels-", "phaser-", "world-"]) {
      expect(names.some((n) => n.startsWith(prefix)), `dist/assets 缺 ${prefix}*.js`).toBe(true);
    }
    expect(names.length).toBeGreaterThanOrEqual(6);
  });
});
