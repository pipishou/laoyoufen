/* 手机浏览器外壳：Service Worker 注册 + 长按菜单抑制（批 BW′，2026-12-01）
 *
 * 这份文件只做三件「只有手机浏览器才需要」的事，游戏逻辑一行都不碰：
 *
 * 1. **注册 Service Worker**（`public/sw.js`）。不是为了「PWA 分数好看」——
 *    安卓上应用内安装横幅（`beforeinstallprompt`）至今要求「已注册的 SW + fetch handler」
 *    （Chrome 108/112 起三点菜单安装已不要求，但横幅仍要）。顺带把
 *    `index.html` 网络优先、`assets/*`（带 hash）缓存优先，断网不白屏。
 * 2. **抑制 iOS 长按菜单**。`-webkit-touch-callout: none` 只在有 `touch-action` 的
 *    元素上生效得干净，长按 canvas 仍会弹「存储图像 / 拷贝」——用 `contextmenu`
 *    兜一层，但**输入框与建店屏必须放行**（老板要给店起名字，长按粘贴是刚需）。
 * 3. **抑制 iOS 双指缩放**。Safari 的 `gesturestart` 是独立事件，
 *    `touch-action: manipulation` 管不到它（老 iOS 上两指一捏整页会放大，HUD 就错位）。
 *
 * 为什么不用 `100dvh` / `100svh`：布局尺寸已经由 `ui/viewport.ts` 用
 * `window.visualViewport` 算（`:98-103`，含「地址栏收起时 innerHeight 滞后」的注释），
 * 比任何 `vh` 单位都准，而且能直接拿到 `--safe-*` 扣减。这里再加一层 vh 只会打架。
 */

const env = (import.meta as unknown as { env?: Record<string, unknown> }).env;

/** 生产构建才注册。dev server 下注册会让 HMR 的模块请求被缓存，改一行代码看不到效果。 */
function isProd(): boolean {
  return env?.PROD !== false;
}

/** 判断「该不该注册」的纯函数 —— 抽出来是为了能单测（见 `pwa.test.ts`）。
 *
 * 为什么值得单独测：`navigator.serviceWorker` 在部分 WebView（微信 X5、一些国产
 * 浏览器）里是 **undefined 而不是不存在**，`"serviceWorker" in navigator` 仍为 true。
 * 早期写法直接读 `.register` 会 TypeError，而这段在启动链上（Phaser 还没建）——
 * 整局白屏。探针 `h5_probe.wechat_without_sw_boots` 抓到过一次，这里把它钉成用例。
 *
 * 为什么用 `isSecureContext` 而不是比主机名：**发布包里不许出现 `localhost` / `127.0.0.1`**
 * （`debug_exit_gate` 的第 4 条就是查这个，批 BW′ 第一次跑就被它按住了）。
 * `window.isSecureContext` 的语义恰好就是我们要的：https ⇒ true，`http://localhost` ⇒ true，
 * 直连 IP 的 http ⇒ false，一个字符串都不用写。
 */
export interface ShellEnv {
  /** 生产构建？ */
  prod: boolean;
  /** `window.isSecureContext` */
  secureContext: boolean;
  /** `typeof navigator.serviceWorker?.register === "function"` */
  hasSwRegister: boolean;
}

export function shouldRegister(e: ShellEnv): boolean {
  return e.prod && e.secureContext && e.hasSwRegister;
}

type SwHolder = Navigator & { serviceWorker?: ServiceWorkerContainer };

export function registerServiceWorker(): void {
  const sw = (navigator as SwHolder).serviceWorker;
  const enabled = shouldRegister({
    prod: isProd(),
    secureContext: window.isSecureContext === true,
    hasSwRegister: !!sw && typeof sw.register === "function",
  });
  if (!enabled || !sw) return;
  const start = () => {
    // 失败一律静默：装不上 SW 只是少了离线能力，游戏必须照常能玩。
    // `./sw.js` 相对文档地址解析 ⇒ 部署在 /laoyoufen/ 下时作用域正好是 /laoyoufen/。
    //
    // `updateViaCache: "none"`（批 JA′）：不写它时浏览器**可以用 HTTP 缓存里的 sw.js**
    // 去比对字节，于是 nginx 给的那条 `no-cache` 也可能被中间层改写，新 SW 一直不装。
    // 详见 `public/sw.js` 文件头 P676 那段：sw.js 里现在带构建指纹，字节每次都变，
    // 这里的 none 保证「每次启动都真的去问一次服务器」，两件事缺一不可。
    void sw.register("./sw.js", { scope: "./", updateViaCache: "none" }).catch(() => undefined);
  };
  if (document.readyState === "complete") start();
  else window.addEventListener("load", start, { once: true });
}

const MENU_HOSTS = "#stage, #hud, #phone-dock";

/** 长按菜单：只在游戏画面上拦，输入框/建店屏放行。 */
export function suppressLongPressMenu(): void {
  document.addEventListener(
    "contextmenu",
    (e) => {
      const el = e.target instanceof Element ? e.target : null;
      if (!el) return;
      // 输入框、建店屏（要长按粘贴店名）、引导卡上的输入都放行
      if (el.closest("input, textarea, .setup, .guide input")) return;
      if (el.closest(MENU_HOSTS)) e.preventDefault();
    },
    { passive: false },
  );

  // iOS 双指缩放（`touch-action` 管不到 gesture* 系列）
  document.addEventListener("gesturestart", (e) => e.preventDefault(), { passive: false });
}

/** 一次装好。`main.ts` 启动时调这一个。
 *
 * 两层 `try`：外壳是**锦上添花**，它在启动链上（Phaser 还没建），
 * 任何一行抛异常都会让整局白屏。所以这里的原则是「失败就少一个能力，不许影响能玩」。
 */
export function installMobileShell(): void {
  try {
    suppressLongPressMenu();
  } catch {
    /* 手势抑制装不上时，长按会弹菜单，但游戏照常能玩 */
  }
  try {
    registerServiceWorker();
  } catch {
    /* 没有 SW 只是不能离线、没有安装横幅 */
  }
}
