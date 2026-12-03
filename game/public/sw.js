/* 老友粉店 · Service Worker（批 BW′，2026-12-01；批 JA′ 加构建指纹，2026-12-03）
 *
 * 为什么要有这一份（不是「PWA 该有」，是三条具体的账）：
 *
 * 1. **`beforeinstallprompt` 仍然要它。** Chrome 从 108（安卓）/112（桌面）起
 *    把「从三点菜单安装」的 SW 门槛去掉了（见 web.dev/articles/install-criteria），
 *    但**应用内安装横幅**（`beforeinstallprompt`）至今要求「已注册的 SW + fetch handler」。
 *    没有它，安卓上只能翻菜单装，装不知道。
 * 2. **断网白屏。** 包体是 1.78 MB JS + 695 KB 字体，弱网下首次加载要十几秒；
 *    装过一次的人在地铁里打开应当能玩，而不是看浏览器错误页。
 * 3. **529 次重复下载。** 带 hash 的 `assets/*` 在 nginx 上是 1 年 immutable，
 *    但每次冷启动仍要重新走 HTTP；SW 让它真的从磁盘读。
 *
 * 缓存策略只有三条，**每一条都对应一种「不能缓存」的东西**：
 *
 * | 请求 | 策略 | 为什么 |
 * | --- | --- | --- |
 * | 导航 / `index.html` | 网络优先，失败回落缓存 | 新版必须先看到，否则玩家永远停在旧包；断网时才拿旧的 |
 * | `/laoyoufen/assets/*`（带 hash） | 缓存优先 | 文件名就是内容指纹，同一个名字内容永不改变 ⇒ 可以永久缓存 |
 * | 其它同源 GET | 先给缓存、后台更新（SWR） | manifest / 图标这类，旧一版无所谓，但不能白屏 |
 *
 * **不缓存**：`/laoyou-api/*`（接口）、非 GET、跨域。
 *
 * ⚠️ `BUILD` 由 `scripts/stamp-sw.mjs` 在 `npm run build` 末尾换成当次构建的 10 位指纹。
 * 为什么非要有它（P676）：浏览器只在 **sw.js 字节变了** 时才装新 SW；没有指纹时
 * 这个文件永远是同一份 ⇒ `CACHE` 永远是 `laoyoufen-v1` ⇒ 缓存里躺着上一次构建的
 * `index.html`，导航一失败（弱网 / preview 重启）就把旧壳回落出来，**页面静默跑回上一个版本**。
 * 有了指纹：每次构建字节都变 ⇒ 装新 SW ⇒ 新 `CACHE` ⇒ `activate` 把旧壳连根拔掉。
 * 改缓存策略时**仍然要**在语义上 bump（把指纹前缀从 `laoyoufen-` 改成别的前缀前先读这里）。
 */
const BUILD = "__BUILD_ID__";
const CACHE = "laoyoufen-" + BUILD;
/* 外壳：断网时至少能起得来。带 hash 的 assets 不列在这里（它们由运行时缓存收），
   因为 hash 是构建期才知道的，写死一份就等于每次发版都要改这个文件。 */
const SHELL = ["./", "./index.html", "./manifest.json", "./icons/icon-192.png", "./icons/icon-512.png"];

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches
      .open(CACHE)
      .then((cache) => cache.addAll(SHELL).catch(() => undefined))
      .then(() => self.skipWaiting()),
  );
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches
      .keys()
      .then((keys) => Promise.all(keys.filter((k) => k.startsWith("laoyoufen-") && k !== CACHE).map((k) => caches.delete(k))))
      .then(() => self.clients.claim()),
  );
});

function put(req, res) {
  if (res && res.ok && res.type === "basic") {
    const copy = res.clone();
    void caches.open(CACHE).then((cache) => cache.put(req, copy));
  }
  return res;
}

self.addEventListener("fetch", (event) => {
  const req = event.request;
  if (req.method !== "GET") return;

  const url = new URL(req.url);
  if (url.origin !== self.location.origin) return;
  // 接口一律走网络：缓存一份试玩记录或 AI 文案就是灾难
  if (url.pathname.includes("/laoyou-api/")) return;

  const isShell = req.mode === "navigate" || url.pathname.endsWith("/index.html") || url.pathname.endsWith("/laoyoufen/");
  if (isShell) {
    event.respondWith(
      fetch(req)
        .then((res) => put(req, res))
        .catch(() => caches.match(req).then((hit) => hit || caches.match("./index.html"))),
    );
    return;
  }

  if (url.pathname.includes("/assets/")) {
    event.respondWith(
      caches.match(req).then((hit) => hit || fetch(req).then((res) => put(req, res))),
    );
    return;
  }

  event.respondWith(
    caches.match(req).then((hit) => {
      const network = fetch(req)
        .then((res) => put(req, res))
        .catch(() => hit);
      return hit || network;
    }),
  );
});
