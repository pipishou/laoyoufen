/* 构建后处理：给 `dist/sw.js` 盖上这一次构建的指纹（批 JA′，2026-12-03）
 *
 * 为什么需要它（P676 的账）：
 *
 * Service Worker 只有在**脚本字节变了**时才会被浏览器当成新版本；`public/sw.js` 是
 * 静态文件，不发版就永远一样 ⇒ 里面的 `const CACHE = "laoyoufen-v1"` 也永远一样。
 * 后果不是「一切正常」：缓存里躺着**上一次构建的 `index.html`**，一旦导航请求失败
 * （弱网、preview 重启、地铁里那一下），`sw.js` 的「网络优先、失败回落缓存」就会把
 * 旧壳取出来 → 旧 `assets/index-*.js` 也在缓存里 → **页面静默跑回上一个版本**。
 * 批 IB′ 的判别力实验一度自相矛盾，就是被这个咬的（实测 `caches.keys() = ['laoyoufen-v1']`）。
 *
 * 做法只有两步，故意不引入插件：
 *   1. 用 `dist/` 的实际内容算一个 10 位指纹（`index.html` + 所有 `assets/*` 的文件名与大小）；
 *   2. 把 `sw.js` 里的 `__BUILD_ID__` 换成这个指纹。
 * 于是每次构建 `sw.js` 字节都变 ⇒ 浏览器装新 SW ⇒ 新的 `CACHE = "laoyoufen-<指纹>"`
 * ⇒ `activate` 里那句「删掉其它 laoyoufen-*」把旧壳连根拔掉。**旧包从此不可能被回落取到。**
 *
 * 指纹只取文件名与大小、不读文件内容：assets 名字里本来就带内容 hash（vite 的指纹），
 * 再读 1.7 MB 换 10 位十六进制是白费。同一份源连跑两次 build，指纹必须相同 ——
 * `ja_probe` 的 `id_is_deterministic` 就查这一条（查法：再跑一次 build 比对）。
 */
import { createHash } from "node:crypto";
import { readdirSync, readFileSync, statSync, writeFileSync } from "node:fs";
import { join } from "node:path";

const DIST = process.argv[2] ?? "dist";
const PLACEHOLDER = "__BUILD_ID__";

function walk(dir, base = "") {
  const out = [];
  for (const name of readdirSync(dir).sort()) {
    const full = join(dir, name);
    const rel = base ? `${base}/${name}` : name;
    const st = statSync(full);
    if (st.isDirectory()) out.push(...walk(full, rel));
    else out.push({ rel, size: st.size });
  }
  return out;
}

const assets = walk(join(DIST, "assets"));
const html = readFileSync(join(DIST, "index.html"), "utf8");
const seed = [html, ...assets.map((a) => `${a.rel}:${a.size}`)].join("\n");
const id = createHash("sha1").update(seed).digest("hex").slice(0, 10);

const target = join(DIST, "sw.js");
const src = readFileSync(target, "utf8");
if (!src.includes(PLACEHOLDER)) {
  console.error(`[stamp-sw] ${target} 里找不到 ${PLACEHOLDER} —— 模板被改坏了，构建判失败`);
  process.exit(1);
}
const next = src.split(PLACEHOLDER).join(id);
writeFileSync(target, next, "utf8");

const leftovers = (next.match(new RegExp(PLACEHOLDER, "g")) ?? []).length;
if (leftovers !== 0) {
  console.error(`[stamp-sw] 还有 ${leftovers} 处占位符没换掉`);
  process.exit(1);
}
console.log(`[stamp-sw] build id = ${id} · ${assets.length} 个 assets · sw.js ${src.length} → ${next.length} B`);
