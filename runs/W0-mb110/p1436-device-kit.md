# MB110′ · P1436 真机检查卡（iOS Safari / Android Chrome / 微信内置 / 输入法 / 锁屏切后台）

- 批次：MB110′（只交文档与只读探针，不改产品）
- 任务：P1436
- 仓库：`D:\项目\REA\REA\重构\老友粉店`，main 基线 `8901c328`
- 编写：MB110′ 子智能体 `mb110-device-license`，2026-12-30
- **本包状态：五类真机检查全部 `not_run`（没有执行）。本文件是交给测试者的操作卡，不是通过报告。**
- 配套只读探测：`tools/gate/mb110_device_readiness.py` → `runs/W0-mb110/device-readiness.json`、`runs/W0-mb110/device-readiness.log`
- 旧模板：`runs/W0-mb109/p1436-device-runbook.md`（本批按其 §4.1–§4.6 口径整理成可直接填写的卡；旧版与本批的本机探测数字不能当成本轮真机复测）

---

## 0. 一页结论：本机探测到了什么、没探测到什么

本机只读探测（2026-12-30T21:51:03+08:00，Windows 10.0.26300 / Python 3.9.7 / Node v24.19.0）：

| 探测项 | 结果 | 能否外推为真机通过 |
| --- | --- | --- |
| `adb`（PATH、`ANDROID_HOME`、`ANDROID_SDK_ROOT`、常见安装目录） | **未找到**（`available=false`、`enumeration=unavailable`、`status=unavailable`） | 不能。**Android 物理设备数量是 unknown，不是“0 台”** |
| `adb devices -l` | **无法执行**（本机没有 adb 可执行文件） | 不能 |
| iOS 调试工具链 | `xcrun=null`、`safaridriver=null`、`macos_web_inspector_available=false`（Windows） | 不能。未检测过任何 iPhone |
| Playwright `chromium` | 可无头启动，版本 **148.0.7778.96**，250 ms | 不能。只是本机桌面 Chromium |
| Playwright `firefox` | 可无头启动，版本 **150.0.2**，687 ms | 不能。不是目标真机浏览器 |
| Playwright `webkit` | 可无头启动，版本 **26.4**，30 ms | 不能。Playwright WebKit 是桌面引擎，**不是真机 iOS Safari** |
| 微信内置浏览器 | 无法由脚本探测或驱动 | 不能，`not_run` |
| 系统输入法 / 锁屏 / 切后台 | 无法由脚本探测或驱动 | 不能，`not_run` |

命令与退出码：

```powershell
cd 'D:\项目\REA\REA\重构\老友粉店'
python -X utf8 tools/gate/mb110_device_readiness.py
# 退出码 EXIT=0 的含义只有：报告已生成（NOT a real-device pass）；2 = 报告写入失败/脚本异常
```

关键输出（完整见 `runs/W0-mb110/device-readiness.log`）：

```
[adb] available=False status=unavailable enumeration=unavailable authorized=unknown unauthorized=unknown offline=unknown
[adb] error=adb not found in PATH, ANDROID_HOME/ANDROID_SDK_ROOT, %LOCALAPPDATA%\Android\Sdk or common install dirs
[ios] status=unavailable macos_web_inspector_available=False xcrun=None safaridriver=None
[playwright] package=1.60.0 browsers_path=D:\项目\自媒体工具\easel\.playwright-browsers engines_ok=3/3
[playwright:chromium] ok=True version=148.0.7778.96 elapsed_ms=250 error=None
[playwright:firefox] ok=True version=150.0.2 elapsed_ms=687 error=None
[playwright:webkit] ok=True version=26.4 elapsed_ms=30 error=None
[real-device] status=not_run passed=false | ios-safari=not_run android-chrome=not_run wechat-builtin=not_run ime-keyboard=not_run lockscreen-background=not_run
```

JSON 报告里 `physical_devices.android.authorized_count=null`、`ios.count=null`（`enumeration=unavailable`），`real_device_verdict.status="not_run"`、`passed=false`；`read_only=true`、`product_files_modified=false`。

> 结论：本机现在**不能**把 P1436 中的任何一项标成 pass。Playwright 3/3 能启动只说明回归工具链可用；它替代不了真机 iOS Safari、Android Chrome、微信 WebView、真实输入法和真实锁屏。
> 本机如果确实要跑 Android 真机，需要先安装 Android SDK platform-tools（`adb`）；iOS 真机接 Mac Web Inspector 需要 macOS + Xcode/Safari 工具，当前 Windows 主机做不到。

---

## 1. 所有卡通用：测试前准备与填写约定

### 1.1 被测候选与 URL

- **一个测试轮只测一个候选**：记下候选的 URL、构建号/`build id`（部署方给的 commit 或构建标识）。不要在不同测试者、不同天之间悄悄换候选；换了就开新的一轮、重新记 build id。
- 正式口径的真机 URL 形如 `https://<TEST_HOST>/?mode=classic&seed=11`（`<TEST_HOST>` 由主窗/部署方提供真实值；本包不部署，也不选 host）。
- 只能在局域网访问的候选：`http://<PC_LAN_IP>:4277/?mode=classic&seed=11`，手机与 PC 在同一 Wi-Fi；Android 若本机有 adb，可用 `adb reverse tcp:4277 tcp:4277` 后开 `http://localhost:4277/?mode=classic&seed=11`（本机 `adb` 缺失，此路目前不具备）。
- 微信内置通常要求手机能直接打开链接（局域网 http 可能被微信拦截）；打不开就如实记 `blocked`，不要换别的页面冒充。
- 进店路径（与 MB109 runbook 一致）：打开 URL → 选 `[data-site="alley"]` → 点 `[data-chips] .chip` 的第一个 → 点 `[data-open]`。如候选 UI 与此不符，记 `blocked/fail` 并留截图，不要猜着点到底。

### 1.2 证据怎么留

- 每个检查至少留一张**全屏截图**；关键交互（输入法候选、锁屏返回、横竖屏切换）留**录屏或连拍**。
- 建议证据目录由主窗统一指定；本包建议 `runs/W0-mb110/evidence/p1436/<测试者代号>/`，文件命名 `<检查号>-<序号>.png|mp4`。**不要**写进 `game/data/evidence/`（`eye_gate` 会清空该目录）。
- 真实触屏或真实按键操作；截图里不要裁掉系统状态栏/浏览器地址栏/微信顶栏（它们本身就是环境证据）。
- 不要把本机 Playwright 截图、旧 runbook 的数字当作真机证据。

### 1.3 结果与判定用语（每行先写 `not_run`，测完再改）

| 值 | 含义 |
| --- | --- |
| `not_run` | 还没测（**本文件所有表格的初始值**） |
| `pass` | 按本卡判定标准通过，有证据 |
| `fail` | 出现判定标准里的失败现象，有证据与复现步骤 |
| `blocked` | 环境/候选/链接不通，测试无法开始或无法继续（写清卡在哪一步） |
| `unavailable` | 该项在当前设备/条件下无法采集（例如真机 console 不可连）；**不得写成 0 或 pass** |

卡级结论：`not_run` / `pass`（全项通过且 console 可采时为 0）/ `pass_visual_only`（视觉与触控全过，但 B-08/B-09 因无法连调试记 `not_run`——这不是全项 pass，报告里必须保留这两个 `not_run`）/ `fail` / `blocked`。

### 1.4 通用基线九项（每张卡按适用范围引用）

| 编号 | 检查内容 | 判定标准（pass） |
| --- | --- | --- |
| B-01 | 文档无横向溢出 | 页面不能左右拖动出空白/内容被裁；`document.documentElement.scrollWidth <= clientWidth`（可采时） |
| B-02 | 舞台在视口内 | 首屏舞台完整可见，没有被地址栏/刘海/底部横条/横屏裁掉操作区 |
| B-03 | 配方弹层无横向溢出 | 弹层打开后内容不横向滚动、不裁掉左右按钮；可关闭 |
| B-04 | 七个页签逐个真点 | `recipe / staff / shop / perk / contest / collection / ledger`（`[data-tab2]`）均能用手指点中并切到对应内容，不串页、不空白 |
| B-05 | 页签触控框 ≥ 44px | 每个页签的可点框宽高（CSS px）均 ≥ 44 |
| B-06 | 图鉴无横向溢出 | 图鉴列表不左右溢出、不裁切标题/图标 |
| B-07 | 图鉴条目 `details.mpage > summary` 高 ≥ 43.5px | 每个 summary 的 `getBoundingClientRect().height` ≥ 43.5（CSS px） |
| B-08 | pageerror = 0 | 调试台可采时，完整操作过程 `pageerror` 为 0；不可采 → `unavailable/not_run`，不得写 0 |
| B-09 | 非 `/laoyou-api/` console error = 0 | 调试台可采时，排除 `/laoyou-api/` 后 console error 为 0；不可采 → `unavailable/not_run`，不得写 0 |

可连调试时，三个平台通用的量测片段（在对应页签的 Web Inspector / chrome://inspect 控制台执行一次即可，结果抄进记录）：

```js
(() => {
  const de = document.documentElement;
  const tabs = [...document.querySelectorAll('[data-tab2]')].map(el => {
    const r = el.getBoundingClientRect();
    return { tab: el.getAttribute('data-tab2'), w: +r.width.toFixed(1), h: +r.height.toFixed(1) };
  });
  const sums = [...document.querySelectorAll('details.mpage > summary')].map(el => +el.getBoundingClientRect().height.toFixed(1));
  return {
    innerWidth, innerHeight,
    scrollWidth: de.scrollWidth, clientWidth: de.clientWidth,
    horizontalOverflow: de.scrollWidth > de.clientWidth,
    tabs, summaryMinHeight: sums.length ? Math.min(...sums) : null
  };
})()
```

> 说明：页签、summary 的数字要在**对应页签处于激活状态**时量；modal 溢出（B-03）在弹层打开时目视 + 可采时看 `scrollWidth`。没有调试条件时，B-01/02/03/06 与 B-04 以截图/实际操作判定，B-05/07 记 `unavailable` 并注明，不要估一个数写成 pass。

### 1.5 环境记录表头（每台设备填一份，先写 `not_run` 的格子不要预填 pass）

| 字段 | 填写示例/要求 |
| --- | --- |
| 测试者代号 / 日期 | 如 T1 / 2026-12-31 |
| 设备型号 | 真实机型（如 iPhone 15、Pixel 8） |
| 系统版本 | iOS/Android 版本号 |
| 浏览器/微信版本与内核 | Safari 版本或「iOS 自带」；Chrome 版本；微信版本 + 内核（iOS WKWebView / Android XWeb，不知道写「未知」） |
| 屏幕与方向 | 竖屏/横屏、是否分屏/小窗 |
| 网络与 URL | Wi-Fi/5G、完整 URL（含 `mode`、`seed`） |
| 候选 build id | 部署方提供的构建标识，与附录 URL 对应 |
| 卡片初始状态 | `not_run` |

---

## 卡 A · 真机 iOS Safari

**状态：`not_run`**（检查号前缀 `IOS`；基线 B-01…B-09 全适用）

### A.1 前置条件

- 真机 iPhone（不是 Mac 上的模拟器、不是 Playwright WebKit），记录机型与 iOS 版本；Safari 为系统自带浏览器。
- 电量充足、关闭横竖屏锁定（控制中心），记下当前竖屏；网络能打开候选 URL。
- 需要采 console 时：另有一台 Mac + Safari「开发」菜单 + 已连接的真机（Web Inspector）。**当前 Windows 本机不具备此条件**；没有 Mac 就把 B-08/B-09 记 `not_run/unavailable`，不要写 0。
- 用**新无痕标签**打开（排除旧缓存/旧存档干扰）；测试前关闭其他标签。

### A.2 步骤与记录表

| 检查号 | 操作步骤 | 结果（初始 `not_run`） | 证据编号 | 现象备注 |
| --- | --- | --- | --- | --- |
| IOS-ENV | 填 §1.5 环境记录表头；记 Safari 版本、是否为无痕标签、候选 build id | not_run | 首屏截图 | |
| IOS-01 | 新无痕标签打开候选 URL，等加载完成；截首屏全屏图；对 B-01、B-02 判定（竖屏，地址栏展开状态） | not_run | | |
| IOS-02 | 按进店路径进入游戏；等页面稳定；再截全屏一次，复核 B-01、B-02（地址栏收起/展开各看一次） | not_run | | |
| IOS-03 | 打开配方弹层，检查 B-03（不横溢、内容/按钮不被裁），关闭弹层 | not_run | | |
| IOS-04 | 七个页签逐个用手指点：recipe → staff → shop → perk → contest → collection → ledger；每次记切到的内容是否正确（B-04） | not_run | | |
| IOS-05 | 有 Web Inspector 时：在每个页签激活态运行 §1.4 片段，抄下 tabs 宽高（B-05）与 summaryMinHeight（B-07）；再进图鉴目视 B-06。无 Web Inspector：B-05/B-07 记 `unavailable`，只做目视检查并在备注说明 | not_run | | |
| IOS-06 | 连 Mac Web Inspector：清空日志后完整走一遍进店→弹层→七页签→图鉴，记录 pageerror 次数（B-08）与非 `/laoyou-api/` console error（B-09）。连不上：两项记 `not_run`，卡级只能 `pass_visual_only` | not_run | | |
| IOS-07 | 旋转到横屏：重截首屏，复核 B-01、B-02、B-03（开一次弹层）、B-04（七页签可点顺序抽查全部）、B-06；检查刘海/灵动岛与底部横条不遮关键内容；转回竖屏 | not_run | | |
| IOS-08 | 竖屏回到页面顶部，下拉做橡皮筋回弹；再到中部上下滑动；观察地址栏收放与舞台/页签是否跳动、卡住或误触；截回弹后一帧 | not_run | | |
| IOS-09 | 关闭该标签，重新新开无痕标签打开同一 URL；截首屏并记加载耗时大致感受；检查 B-01、B-02 无回归 | not_run | | |

### A.3 记录字段

环境记录表头（§1.5）之外，逐行记录：`结果`、`证据编号（截图/录屏文件名）`、`实测数字（如有）`、`实际现象（一两句原话）`、`是否可复现（是/否/未试）`、`备注`。

### A.4 判定

- **iOS Safari 卡 `pass`**：B-01–B-07 全部通过；IOS-07 横屏下 B-01/02/03/04/06 通过；IOS-08/09 无卡死/白屏；B-08 = 0 且 B-09 = 0（排除 `/laoyou-api/` 且调试台确实可采）。证据齐全。
- **`pass_visual_only`**：上述视觉/触控全部通过，仅 B-08/B-09 因无 Mac Web Inspector 无法采集（这两项保留 `not_run`）。
- **`fail`（任一即失败）**：任意横向溢出或舞台/弹层内容被裁且无法操作；页签点不中/串页；B-05 任一页签 < 44px；B-07 任一 summary < 43.5px；调试台可采时 pageerror > 0 或出现非 `/laoyou-api/` console error；横屏出现不可恢复的布局破坏；白屏/卡死。
- **`blocked`**：URL 打不开、候选不可达、设备条件不满足（写清卡在哪一步与截图）。
- 只要有一行仍为 `not_run`，整卡不得写 `pass`。

---

## 卡 B · 真机 Android Chrome

**状态：`not_run`**（检查号前缀 `AND`；基线 B-01…B-09 全适用）

### B.1 前置条件

- 真机 Android 手机 + Chrome；在 `chrome://version` 记下 Chrome 版本（若可进地址栏；也可在设置→关于 Chrome 看）。
- Chrome 设置里**关闭「桌面版网站」**（请求桌面版会改变布局，不能算手机真机口径）。
- 需要采 console 时：PC 的 Chrome 打开 `chrome://inspect`，手机开启开发者选项与 USB 调试，USB 连接并确认调试授权（或使用无线调试）。**本机缺 `adb`**，若测试者的 PC 没有装 platform-tools，就走无线调试或记 B-08/B-09 `unavailable/not_run`。
- 用**新无痕标签**打开；关闭旧标签；关闭横竖屏旋转锁定。

### B.2 步骤与记录表

| 检查号 | 操作步骤 | 结果（初始 `not_run`） | 证据编号 | 现象备注 |
| --- | --- | --- | --- | --- |
| AND-ENV | 填 §1.5 环境记录表头；记 Chrome 版本、是否关闭「桌面版网站」、手势导航还是三键导航、是否无痕 | not_run | 首屏截图 | |
| AND-01 | 新无痕标签打开候选 URL，等加载完成；截全屏首屏；判定 B-01、B-02（地址栏显示状态） | not_run | | |
| AND-02 | 按进店路径进店；截全屏；复核 B-01、B-02；观察底部手势条/三键是否遮住底部操作 | not_run | | |
| AND-03 | 打开配方弹层：检查 B-03（不横溢、关闭按钮可点），关闭 | not_run | | |
| AND-04 | 七个页签逐个用手指点（顺序同 IOS-04），记录是否都切换正确（B-04） | not_run | | |
| AND-05 | 有 `chrome://inspect` 时运行 §1.4 片段，抄 tabs 宽高（B-05）与 summaryMinHeight（B-07）；进图鉴目视 B-06。连不上：B-05/B-07 记 `unavailable` | not_run | | |
| AND-06 | `chrome://inspect` 清空日志后走一遍完整路径：记 pageerror（B-08）与非 `/laoyou-api/` console error（B-09）。连不上：两项 `not_run`，卡级最多 `pass_visual_only` | not_run | | |
| AND-07 | 旋转到横屏：重截首屏，复核 B-01、B-02、B-03、B-04、B-06；再转回竖屏 | not_run | | |
| AND-08 | 回到页面顶部下拉做下拉手势：记录是页面内滚动、触发 Chrome 下拉刷新、还是无反应；若触发刷新，等加载完截屏并检查 B-01/B-02、进度是否恢复；不出现不可恢复白屏或布局错乱 | not_run | | |
| AND-09 | 返回键测试：①弹层打开时按返回；②在页签间切换后按返回；③根页面按返回。逐次记录是关弹层、切页签、退出页面还是退出应用；之后重新进入确认页面可继续 | not_run | | |
| AND-10 | 关闭标签，重新新开无痕标签打开同一 URL；截首屏、检查 B-01/B-02 无回归 | not_run | | |

### B.3 记录字段

同 §1.5 表头 + 每行：`结果`、`证据编号`、`实测数字（如有）`、`实际现象`、`是否可复现`、`备注`；AND-08 另记「下拉后行为：滚动/刷新/无反应」、AND-09 另记每次返回键的去向。

### B.4 判定

- **`pass`**：B-01–B-07 全部通过；横屏 B-01/02/03/04/06 通过；AND-08 无不可恢复白屏/布局错乱（是否触发刷新如实记录）；AND-09 每次返回后不卡死、不白屏，正常退出允许；B-08 = 0 且 B-09 = 0（可采时）。
- **`pass_visual_only`**：视觉/触控全过，仅 B-08/B-09 因无法连接 `chrome://inspect` 记 `not_run`。
- **`fail`**：任一横向溢出/关键内容被裁；页签点不中或串页；B-05 < 44px；B-07 < 43.5px；可采时 pageerror > 0 或非 `/laoyou-api/` console error；横屏布局不可操作；返回键导致白屏/卡死；下拉后不可恢复白屏或刷新后若已有存档却丢失进度（记录现象，由主窗定性亦可）。
- **`blocked`**：URL 不可达、Chrome 打不开页面、设备不具备调试或其他前置（写清）。
- 有未执行的行不得 `pass`。

---

## 卡 C · 真机微信内置浏览器（iOS WKWebView / Android XWeb）

**状态：`not_run`**（检查号前缀 `WX`；B-05/B-07/B-08/B-09 通常不可采，记 `not_run/unavailable`，不得写 0）

### C.1 前置条件

- 真机 iPhone 与/或 Android 手机，微信已登录；两台都有就各跑一份（iOS 一份、Android 一份），只有一台时另一平台的行保留 `not_run`。
- 记下：微信版本（我→设置→关于微信）、手机系统版本、网络、**内核**：iOS 为系统 WKWebView（记 iOS 版本），Android 为 XWeb（微信设置/关于里能看到版本就记，看不到写「未知（XWeb）」）。
- 链接准备：把候选 URL 发到「文件传输助手」或任一自聊/会话；**从聊天里点链接**进入内置浏览器，不要复制到 Safari/Chrome。
- 候选链接必须手机可直接访问；微信对http/局域网/未备案域名可能拦截，被拦就记 `blocked`，不要绕过或拿别的页面冒名。

### C.2 步骤与记录表（iOS 与 Android 各一份；检查号加 `-I` / `-A` 后缀）

| 检查号 | 操作步骤 | 结果（初始 `not_run`） | 证据编号 | 现象备注 |
| --- | --- | --- | --- | --- |
| WX-ENV | 填 §1.5 表头（浏览器一栏写微信版本+内核）；记发起链接的会话、是否「文件传输助手」；截微信「关于」版本页 | not_run | | |
| WX-01 | 在会话中点链接打开，等加载；截全屏（要含微信顶栏标题与返回）；记录：是否直接进游戏首屏、有无安全提示/拦截页/空白页、加载耗时感受 | not_run | | |
| WX-02 | 按进店路径进店（若首屏正常）；截全屏；目视判定 B-01、B-02 | not_run | | |
| WX-03 | 打开配方弹层，目视 B-03（不横溢、按钮可点）并关闭 | not_run | | |
| WX-04 | 七个页签逐个用手指点，记录是否都切到正确内容（B-04） | not_run | | |
| WX-05 | 进图鉴目视 B-06；若有调试手段（一般不连）再量 B-05/B-07，否则两项记 `unavailable` | not_run | | |
| WX-06 | 横竖屏：解锁系统旋转并尝试转到横屏，记录微信 WebView 是否跟随旋转；若微信固定竖屏（不旋转），记「微信不支持横屏，不适用」，不算 fail；若旋转后布局坏，记 fail | not_run | | |
| WX-07 | 返回行为：页面内先试顶栏返回箭头（微信自带），再试系统返回（Android 返回键 / iOS 左缘右滑）：逐次记录是关弹层/退到会话/页面内后退/空白；回到会话后再次点链接能重新打开即可 | not_run | | |
| WX-08 | 关闭内置页（点右上角关闭或返回会话），重新从聊天点同一链接；截首屏；记录是否重新加载、是否白屏、B-01/B-02 是否正常 | not_run | | |
| WX-09 | console 采集：真机微信一般无法连调试，记 `not_run`（B-08/B-09 同）；若测试者确有能力连上再如实记录，不得估 0 | not_run | | |

### C.3 记录字段

§1.5 表头 + 每行：`结果`、`证据编号`、`实际现象`、`是否可复现`、`备注`；WX-01 另记「是否被拦截/提示原文」；WX-06 记「是否支持旋转」；WX-07 记每次返回去了哪里。

### C.4 判定

- **`pass`（微信可视口径）**：链接从聊天直接进入，无拦截/空白；B-01/B-02/B-03/B-04/B-06 通过；横屏按 WX-06 记录（不支持旋转不扣）；WX-07 返回不卡死；WX-08 重开不白屏。B-05/B-07/B-08/B-09 保持 `not_run`（不可采），卡级写 `pass_visual_only` 更准确，并在报告注明「微信内置 console 未采」。
- **`fail`**：页面被裁/横向溢出且影响操作；弹层不可用；页签点不中/串页；白屏/卡死；重开链接持续空白；返回后不可恢复。
- **`blocked`**：微信拦截链接、提示「已停止访问」/需跳外部浏览器、链接在微信内打不开、无可用真机或微信账号。
- 只跑了一个平台时：该平台按上面判定，另一平台各行保留 `not_run`，汇总时不得写「双平台通过」。

---

## 卡 D · 真实系统输入法（软键盘 / 拼音 composition）

**状态：`not_run`**（检查号前缀 `IME`；依赖真实软键盘，桌面 Playwright/物理键盘结果不算）

### D.1 前置条件

- 至少一台真机 iOS Safari + 一台真机 Android Chrome（微信内置可另加一轮，检查号加 `-WX`）。
- 输入法：系统自带拼音（iOS 简体拼音 / Android 系统拼音或 Gboard）至少一种；若设备装有第三方输入法（搜狗、百度、Gboard 等），再各跑一轮并在记录里写名称版本。系统&第三方都测最稳；没有第三方就写 `not_run`，不要伪造。
- 目标输入框（与 MB109 runbook §4.5 一致）：
  - 已有店铺的弹层「店铺」页签里的重命名输入框 `input[data-rename-shop]`（`type=text`、`maxlength=12`）；
  - 新开局的店名输入框 `#shopname`（`input[data-name]`，需要清站点数据/无痕新开局才出现）。
- 记下输入法名称与版本、系统版本、9 键/26 键、是否开启预测/联想、是否全面屏手势。

### D.2 步骤与记录表

| 检查号 | 操作步骤 | 结果（初始 `not_run`） | 证据编号 | 现象备注 |
| --- | --- | --- | --- | --- |
| IME-ENV | 填 §1.5 环境记录表头 + 输入法名称/版本、9 键或 26 键、系统/第三方 | not_run | 输入法设置截图 | |
| IME-01 | 进入已有店铺 → 打开弹层 → 切到「店铺」页签 → 用手指点 `input[data-rename-shop]`；截图：软键盘弹起、输入框/光标是否仍可见、是否被键盘遮住 | not_run | | |
| IME-02 | 切到拼音 26 键，输入 `laoyoufen`（或任意拼音）**先不选候选**：截图看 composition 下划线/候选栏；观察是否提前把拼音字母写进输入框、是否重复提交；记录输入框当前 value（可目视或调试台读） | not_run | | |
| IME-03 | 点选候选「老友粉」（或对应中文候选）：记录输入框最终 value 是否恰好为所选文字，有无多字、少字、重复上屏 | not_run | | |
| IME-04 | 用系统退格键逐字删除：确认每次只删一个已上屏字符；再输入一段新的拼音并上屏；观察候选期间按退格是否出现幽灵文字/残留拼音 | not_run | | |
| IME-05 | 清空后连续输入 ≥13 个汉字（或重复短词拼够 13 个汉字），确认输入框实际接受的字符数不超过 12（`maxlength=12`）；记录实际字符数（调试台 `input.value.length`，不可采时数屏幕） | not_run | | |
| IME-06 | 用键盘收起按钮或点空白收起软键盘：截图确认弹层/页面回到正常布局，没有卡在半屏、上移错位、遮住底部页签/按钮；再点输入框确认还能再次弹出 | not_run | | |
| IME-07 | 编辑完成后按界面上的保存/确认（若重命名即时生效则直接关闭弹层）保存名字，再重开弹层看输入框是否保留新名字；若候选支持刷新后仍保留，刷新或重开页面再看一次 | not_run | | |
| IME-08 | 清站点数据/新无痕标签，打开同一 URL，在新开局首屏点 `#shopname`（`input[data-name]`）：重复 IME-02、IME-03、IME-06 的核心步骤（composition、选候选、收起键盘布局恢复），记值 | not_run | | |
| IME-09 | 换另一种输入法（例如第三方搜狗/Gboard，或改 9 键）：至少重复 IME-01、IME-02、IME-03、IME-06；记录差异 | not_run | | |

### D.3 记录字段

§1.5 表头 + 输入法名称/版本、键位（9/26 键）、预测开关、输入框标识（`data-rename-shop` / `#shopname`）、输入内容、composition 期间输入框 value、上屏后 value、实际字符数、键盘是否遮住输入框、收起后是否复位、保存后重开是否保留。

### D.4 判定

- **`pass`**：IME-02 拼音组合期间没有提前上屏/重复上屏；IME-03 最终文字与所选候选完全一致；IME-04 退格无残留/多删；IME-05 接受字符数 ≤12；IME-01/06 输入框始终可见、收键盘后布局复位且可再次弹出；IME-07 保存名字重开仍在；IME-08 新开局输入框同样通过。系统输入法 + 至少一种其它模式（第三方或 9 键）均通过才算全覆盖；只测一种时备注「仅测 X」，不要写全覆盖 pass。
- **`fail`**：漏字、多字、重复上屏、拼音字母留在框里、退格异常、maxlength 失效、键盘遮住输入框且无法滚动/操作、收起后布局卡死、保存后名字丢失。
- **`blocked`**：真机键盘弹不出、输入框不可点、候选无法选择（写清环境与输入法）。
- 任一必测行 `not_run` 时整卡不得 `pass`。

---

## 卡 E · 锁屏 / 切后台 / 杀后台恢复

**状态：`not_run`**（检查号前缀 `BG`）

### E.1 前置条件

- 至少 iOS 真机 Safari + Android 真机 Chrome 各一台；有微信内置条件可加测（可选，另记）。
- **本卡用普通标签/普通浏览模式**（不要无痕），否则关掉标签/杀 App 后无痕会话不保留属正常现象，无法验证存档恢复。为隔离初始状态，测试前在设置里清除该站点数据即可。
- 候选 URL 与 build id 固定；进店后先玩到有可对照的状态，记下「检查点」：游戏日、现金、当前界面/页签、屏幕关键文字（照屏幕抄）。
- 录屏更佳（能看到锁屏到解锁全过程）；至少要有解锁/返回后的全屏截图。
- 每个平台单独一份记录表；BG-02 到 BG-04 三项都要做，锁屏 30–60 秒、切后台 30–60 秒。

### E.2 步骤与记录表

| 检查号 | 操作步骤 | 结果（初始 `not_run`） | 证据编号 | 现象备注 |
| --- | --- | --- | --- | --- |
| BG-ENV | 填 §1.5 表头；注明普通模式、是否清过站点数据、电池模式（低电量/省电模式是否开启） | not_run | | |
| BG-01 | 打开 URL 走完进店；玩到「检查点」（进入某游戏日、看得到现金/日期的界面）；截图 t0；记下游戏日、现金、当前页签/弹层状态；再操作一步让状态推进后停住 | not_run | 截图 t0 | |
| BG-02 | **锁屏**：按电源键锁屏 30–60 秒 → 解锁回到浏览器 → 秒表计从解锁到可操作时间；截 t1；记录页面是否保持原界面/自动重载/白屏；点一个页签确认能交互；对照游戏日、现金、页签 | not_run | 截图 t1/录屏 | |
| BG-03 | **切后台**：回桌面或切到别的 App 保持 30–60 秒 → 切回浏览器 → 计恢复可操作时间；截 t2；记录是否重载、白屏、布局是否错位；点页签确认可继续操作；对照检查点 | not_run | 截图 t2/录屏 | |
| BG-04 | **杀后台**：进入多任务视图把浏览器上划杀掉 → 重新打开浏览器（若没恢复标签则重新打开同一 URL）→ 计首屏可见时间；截 t3；记录是白屏/闪退/回初始界面/存档恢复；确认游戏日、现金与检查点是否保留，能否继续操作 | not_run | 截图 t3/录屏 | |
| BG-05 | 换另一平台（iOS↔Android）重复 BG-ENV 到 BG-04 全套 | not_run | | |
| BG-06 | （可选）微信内置：打开后走 BG-01、BG-02、BG-03（30–60 秒）；**不要**杀微信账号级进程除非测试者愿意并已记录；做不到 BG-04 记 `not_run` | not_run | | |

### E.3 记录字段

平台/机型/系统/浏览器或微信版本与内核；普通或模式；初始检查点（游戏日、现金、界面）；每次触发的类型（锁屏/切后台/杀后台）与持续秒数；解锁到可操作秒数；恢复形态（保持原界面无重载 / 自动重载 / 重启 / 白屏）；游戏日、现金、状态是否保留；是否需重新进店；布局是否正常；是否可继续操作；证据编号；失败时的确切现象与复现次数。

### E.4 判定

- **`pass`**：BG-02/BG-03 每次解锁/返回后 5 秒内可操作，无不可恢复白屏，布局正常（安全区/舞台/页签可用），检查点未丢；BG-04 杀后台重开后无永久白屏/闪退，存档恢复（游戏日、现金与检查点一致，或按候选的自动存档点合理前进），可继续游戏。iOS 与 Android 两个平台都完成并通过才算整卡 `pass`。
- **`fail`**：解锁/返回后 >5 秒无法操作或永久白屏；布局错乱不可恢复；闪退；杀后台后进度丢失（存档未恢复）；对同一触发复现 ≥2 次。
- **`blocked`**：设备无法锁屏/切后台测试、无普通模式可用、候选打不开。
- 任一平台/必测行 `not_run` 时整卡不得 `pass`。

---

## 2. 回收清单与汇总表

### 2.1 测试者交回清单

- [ ] 五类卡各自的记录表已填（结果、证据编号、现象备注、实测数字）；**没有把 `not_run`/`unavailable` 改成 0 或 pass 的占位**。
- [ ] §1.5 环境表头五份以内按实际设备数量齐备：iOS Safari、Android Chrome、微信（可双平台）、输入法设备、锁屏设备（可复用同一台，但每卡单独写环境）。
- [ ] 截图/录屏文件命名与记录表一致，可打开；关键失败有录屏与复现步骤。
- [ ] 候选 URL 与 build id 在所有记录里一致；临时换过候选的写清哪几行属于哪个 build。
- [ ] 平台覆盖写清楚（例如「微信只测了 iOS，Android 行 not_run」）。
- [ ] 测试者署名 + 日期。

### 2.2 当前状态汇总（本包交付时的真实状态，勿改写成 pass）

| 卡片 | 检查号前缀 | 本机只读探测 | 真机测试状态 | 通过项数 |
| --- | --- | --- | --- | --- |
| 卡 A 真机 iOS Safari | IOS | 工具链 unavailable（Windows） | `not_run` | 0 |
| 卡 B 真机 Android Chrome | AND | adb unavailable，物理设备数 unknown | `not_run` | 0 |
| 卡 C 真机微信内置 | WX | 无法探测 | `not_run` | 0 |
| 卡 D 真实系统输入法 | IME | 无法探测 | `not_run` | 0 |
| 卡 E 锁屏/切后台/杀后台 | BG | 无法探测 | `not_run` | 0 |
| 桌面 Playwright 引擎（参考，不计入 P1436） | — | Chromium 148.0.7778.96 / Firefox 150.0.2 / WebKit 26.4 均可无头启动 | 不适用（非真机） | — |

### 2.3 解除 `not_run` 至少需要什么

1. 一名能实际操作真机的测试者（iOS + Android 各至少一台；微信内置至少一台；条件允许双平台）。
2. 一个已部署且手机可访问的候选（URL + build id）；真机微信需要手机可直接打开（通常 HTTPS）。
3. iOS 采 console 需要 Mac + Safari Web Inspector；Android 采 console 需要 PC 有 `adb` 或无线调试（本机目前无 adb）。采不到就按 `unavailable/not_run` 记，别硬凑数。
4. 按本文件执行后交回 §2.1 清单；由主窗核对证据后再决定是否在验收里改状态。

---

## 3. 本包未做与边界

- 未 build、未 commit、未 deploy；未改产品 UI / sim / manifest / 生产图标；只写了 `tools/gate/mb110_device_readiness.py` 和 `runs/W0-mb110/` 下文件。
- 未打开、未驱动任何真机；未安装 adb、未改系统环境；Playwright 只做无头启动探测（不打开产品页面、不发网络请求）。
- 本文件所有检查行的初始状态均为 `not_run`；没有任何一项被本包标记为 pass。
