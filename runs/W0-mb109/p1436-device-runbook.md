# P1436 真实设备与多引擎验证 runbook（MB109′）

- 日期：2026-12-30
- 仓库：`D:\项目\REA\REA\重构\老友粉店`，main 干净基线 `4a7413c8`（MB108 构建）
- 当前预览：`http://localhost:4277/?mode=classic&seed=11`
- **状态：P1436 仍为 OPEN（未关闭）**
- 本批只完成本机 Playwright 三引擎（必跑 Firefox / WebKit，加跑 Chromium 对照）的 6 档 × 9 项矩阵。
  下文 iOS Safari、Android Chrome、微信内置浏览器、输入法顶起、锁屏/切后台全部是 **真机 `not_run`**；
  **本批没有任何真机通过结论，也不得用本机模拟替代真机签字。**

---

## 1. 本批已跑：本机多引擎六档矩阵

### 1.1 结果总表

预览实测地址（六档均落在这个 URL）：`http://localhost:4277/?mode=classic&seed=11`

| 引擎 | 版本 | 档位通过 | 九项判据 | 结果 | 定位 |
| --- | --- | --- | --- | --- | --- |
| Firefox | 150.0.2 | 6 / 6 | 54 / 54 | **PASS** | 必跑通道 |
| WebKit | 26.4 | 6 / 6 | 54 / 54 | **PASS** | 必跑通道 |
| Chromium | 148.0.7778.96 | 6 / 6 | 54 / 54 | **PASS** | 同口径对照，非真机 |

- 六档：`360×740`、`390×844`、`412×915`、`844×390`、`667×375`、`740×360`，每档独立子进程。
- 九项判据直接复用 `tools/gate/mb107_mobilematrix_probe.py`，阈值未放宽、未改页面操作：
  文档无横向溢出、舞台在视口内、配方弹层无横向溢出、七页签逐个真点各开自己的 pane、
  七页签屏上触控框 ≥44px、图鉴弹层无横向溢出、图鉴 summary 高 ≥43.5px、`pageerror` 为 0、
  非 `/laoyou-api/` 的 console error 为 0。
- 本批两必跑引擎 **失败项 0**（两份 JSON 的 `failed` 均为 `[]`，`tiers_failed=0`，六个档位均 `error` 为空）。
- 额外做了一次负向自检（错误端口 4999，Firefox 单档）：退出码 1、9 项全红保留原始
  `NS_ERROR_CONNECTION_REFUSED`，没有补绿；临时文件已删除，不入库。

### 1.2 原始最小读数（PowerShell 汇总自各引擎 JSON）

| 引擎 | 页签最小宽/高（px） | 图鉴 summary 最小高（px） | 文档横向溢出最大值（px） | pageerror 合计 | 非 API console 合计 | `/laoyou-api/line` 404（API，按 mb107 口径不计红） |
| --- | --- | --- | --- | --- | --- | --- |
| Firefox | 44 / 44 | 44 | 0 | 0 | 0 | 0 |
| WebKit | 43.99 / 43.99 | 43.991 | 0 | 0 | 0 | 6（每档 1 条） |
| Chromium | 43.99 / 43.99 | 43.991 | 0 | 0 | 0 | 6（每档 1 条） |

- WebKit / Chromium 的原始小数类测量（43.99、43.991）在 mb107 已有容差内：
  页签允许 `44 ± 0.05`，summary 下限 43.5；不是放宽断言。
- 每档 `api_console_errors` 原样保留在 JSON 里；WebKit / Chromium 记录的
  `/laoyou-api/line` 404 属于 mb107 明确归为 API 的 console error，不进第 9 项；
  Firefox 为 0。本批未改产品，也未把这 6 条改成“非 API 错误”。

### 1.3 引擎上下文：请求了什么、实际生效什么、如实丢弃什么

三引擎统一请求：视口 `w×h`、`device_scale_factor=2`、Android 14 Pixel 7 的 Mobile UA；
Chromium/WebKit 另请求 `is_mobile=True`、`has_touch=True`。**没有任何一项是伪造为“真机 Safari/Chrome”。**

| 引擎 | 实际传入上下文的项 | 被引擎拒绝/主动省略的项 | 页面加载后自报环境（六档一致） |
| --- | --- | --- | --- |
| Firefox 150.0.2 | `viewport`、`device_scale_factor=2`、`has_touch=True`、Android UA | **`is_mobile` 被 Playwright Firefox 拒绝，按 iphone_flow_probe 既有口径省略并记入 `context_dropped`** | `(pointer: coarse)=True`、`(hover: none)=True`、`maxTouchPoints=0`、`'ontouchstart' in window=True`、DPR=2 |
| WebKit 26.4 | `is_mobile=True`、`has_touch=True`、`viewport`、`device_scale_factor=2`、Android UA | 无（`context_dropped=[]`） | `(pointer: coarse)=True`、`(hover: none)=True`、`maxTouchPoints=0`、`ontouchstart=True`、DPR=2 |
| Chromium 148.0.7778.96 | 同 WebKit | 无（`context_dropped=[]`） | 同上，但 `maxTouchPoints=1` |

**局限（不得忽略）：**

- Firefox 是“桌面引擎 + 触摸模拟”，没有移动版 Firefox 的 `is_mobile` 行为；`maxTouchPoints=0` 与真机不同。它只说明页面在这套引擎的触摸/粗指针媒体特征下过九项，不代表真实移动 Firefox 或 iOS/Android 真机。
- WebKit 是 Playwright Windows 本机构建，**不是 iOS Safari、不是 WKWebView、不是微信 X5/XWeb**；`maxTouchPoints=0` 也提示触摸点数模型和真机不同。
- Chromium 是 headless 移动视口对照，**不是 Android Chrome 真机**。
- 三引擎都未驱动真实软键盘/输入法、真实多点触控、浏览器动态工具栏、安全区 insets、前后台切换与进程回收。

### 1.4 证据与镜像

| 引擎 | 证据 JSON | 日志 | 逐档原始 JSON | 截图 |
| --- | --- | --- | --- | --- |
| Firefox | `game/data/evidence/mb109-engines-2026-12-30/firefox.json` | `firefox.log` | `firefox-tiers/tier-*.json`（6） | `shots/firefox/*.png`（54） |
| WebKit | `game/data/evidence/mb109-engines-2026-12-30/webkit.json` | `webkit.log` | `webkit-tiers/tier-*.json`（6） | `shots/webkit/*.png`（54） |
| Chromium | `game/data/evidence/mb109-engines-2026-12-30/chromium.json` | `chromium.log` | `chromium-tiers/tier-*.json`（6） | `shots/chromium/*.png`（54） |

- 以上 JSON 和 log 同内容镜像在 `runs/W0-mb109/`：`firefox.json/log`、`webkit.json/log`、`chromium.json/log`。
- 每档 JSON 含：`context_requested`、`context_applied`、`context_dropped`、`landed_url`、`env`、
  `checks[9]`（detail）、`api_console_errors`、`seconds`、`child_rc`；总 JSON 含 `not_run`、`limitations`、`failed`、`child_exits`。
- 探针文件：`tools/gate/mb109_matrix_engines_probe.py`。

---

## 2. 覆盖边界一览（本机模拟 vs 必须真机）

| 检查面 | 本机 Playwright 三引擎 | 真机状态 |
| --- | --- | --- |
| 六档视口下的文档溢出、舞台、配方/图鉴弹层、七页签点击/单 pane、44px 触控框、summary 高度 | **已跑（本机模拟，见 §1）** | — |
| iOS Safari 动态地址栏/底部栏、安全区 insets（刘海/灵动岛/home indicator）、橡皮筋回弹、iOS 视口缩放/回退缓存 | 只到桌面 WebKit 近似 | **not_run** |
| 真机 Android Chrome 地址栏折叠、下拉刷新、字体缩放、系统返回键/手势 | 只到 headless Chromium 近似 | **not_run** |
| 微信内置浏览器（iOS WKWebView / Android XWeb）、微信顶栏与返回、微信缓存/字体设置 | 无 | **not_run** |
| 系统输入法（拼音 composition、候选词、软键盘顶起、键盘下落、visualViewport 变化、被键盘遮挡） | 无真实键盘/IME | **not_run** |
| 锁屏、切到后台、杀后台后恢复、状态持久化 | 无 | **not_run** |
| 真实触屏手势（捏合缩放、长按、滑动惯性、多点触控） | Playwright 单点鼠标/触摸模拟，不等于真机 | **not_run** |
| 云真机 | 未使用 | **not_run** |
| 浏览器/WebView 真机 console（iOS 需 Mac Web Inspector；Android 可 chrome://inspect；微信 WebView 通常不可采） | 本机 headless 已采 0 pageerror / 0 非 API console error | 无远端调试时 **not_run（不得填 0 冒充通过）** |

本批总 JSON 的 `not_run` 数组固定列为：
`真机 iOS Safari；真机 Android Chrome；微信内置浏览器（X5 / WKWebView）；输入法弹起与软键盘顶起；锁屏 / 切后台 / 杀后台恢复；云真机；真实触屏手势（捏合缩放、长按、滑动惯性）`。

---

## 3. 真机执行需要的设备、账号与链路

### 3.1 设备与版本记录

至少准备两台真机（若只能各一台，按下面最小集合；有第二台时每台各跑一组）：

| 端 | 最低准备 | 建议覆盖 | 必须记录 |
| --- | --- | --- | --- |
| iOS | 1 台真实 iPhone，已装 Safari 与微信 | 一台刘海/灵动岛主流屏 + 一台小屏（如 iPhone SE 若有） | 机型、iOS 版本、Safari/微信版本、屏幕方向、实际 CSS 视口与 DPR（能采则采） |
| Android | 1 台真实 Android 手机，已装 Chrome 与微信 | 一台主流机 + 一台低端/小屏机（若有） | 机型、Android 版本、Chrome/微信版本、屏幕方向、实际 CSS 视口与 DPR（能采则采） |
| 可选 | 云真机/另一台设备 | — | 本批未用；如启用另行记录平台与实例 |

手机必须能连到被测构建；当前 `localhost:4277` 只在本机可用，手机不能直接访问。

### 3.2 账号与数据

- 游戏本体是本地单机模拟，**不需要游戏账号登录**；不要用真实玩家/生产存档做破坏性试验，优先用全新浏览器配置或测试存档。
- **微信**只需要一台已登录测试微信号的手机（用自己的测试号打开分享链接即可），不需要公众号 AppSecret；不要把测试链接发到无关群或他人账号。
- iOS Safari 的 Web Inspector 需要一台 Mac 配合（本机是 Windows，当前无法做 iOS 远端控制台）；若没有 Mac，iOS 的 console 项只能记 **not_run/不可采**，不能伪造 0。
- Android 可用桌面 Chrome 的 `chrome://inspect/#devices` 做 USB 远端调试；微信 Android WebView 通常拿不到 console，如实标注。

### 3.3 把被测构建送到真机（三选一，均不在本批执行）

**A. 已有测试部署 URL（首选，需主窗/发布窗口提供）**

- 使用现成的 HTTPS 测试地址：`https://<TEST_HOST>/?mode=classic&seed=11`。
- 先核对部署构建与本次要测的提交一致（`4a7413c8` / MB108 构建）；记录 URL 与核对结果。不要把未发布分支当线上地址测试。

**B. 隔离测试 Wi-Fi 的局域网预览（需主窗另行批准，本批没有执行，也没有 build/deploy）**

- 在本机 `game` 目录起一个临时预览并监听局域网：`npx vite preview --host 0.0.0.0 --port 4277 --strictPort`（不是 build，也不改产品；本批只写命令）。
- 仅允许在隔离测试 Wi-Fi 的专用网络放行 TCP 4277；用 `ipconfig` 查本机 IPv4，手机访问 `http://<PC_LAN_IP>:4277/?mode=classic&seed=11`。
- 该临时预览不是公网服务；不要在公共 Wi-Fi 或生产网络暴露。微信若因 HTTP/域名拦截，改用 A 的 HTTPS 测试地址并记录。

**C. Android USB 端口反向（只适用于 Android）**

```powershell
adb devices
adb reverse tcp:4277 tcp:4277
```

手机 Chrome 打开 `http://localhost:4277/?mode=classic&seed=11`。iOS 没有 `adb reverse`，iOS 走 A 或 B。

---

## 4. 真机检查步骤

### 4.0 统一做法与证据卫生

- 每个通道用**全新标签页/无痕页**打开固定种子 URL，避免旧 Service Worker/缓存或旧存档干扰；若已装 PWA 或打开过旧构建，先清该站点数据（这是测试动作，不改产品）。记录清除动作。
- 进入 classic 的真实路径与探针一致（也可直接按界面操作）：站点卡片选 `alley`（同一行 `[data-site="alley"]`）→ 选第一个开局 chip（`[data-chips] .chip` 的第一个）→ 点可用的开始按钮（`[data-open]`）→ 等 `.sitecard` 消失，进入主界面。
- 竖屏打开弹层点底部栏的「配方」；横屏若底部栏是收起的 `#phone-dock`，先点展开按钮再点「配方」。
- 每一次异常都保留：机型/系统/通道/版本、方向、视口（能采则采）、操作步骤、截图或录屏（带时间）、是否可复现。**不要只报“没过”**。
- 需要连续观察的（键盘、锁屏）用系统录屏，并在开始前做 90° / 180° 旋转检查一次；发现任何一条不满足记 **FAIL**，不要因“页面还能点”抹掉。

### 4.1 九项基准在真机上的逐项对照（每个通道、每个方向都跑）

在目标通道打开 `?mode=classic&seed=11` 进入主界面后：

1. **文档无横向溢出**：在主页面左右各滑一次、竖向滚动页面后再左右滑；页面不应左右移动。若可连调试，校验 `document.documentElement.scrollWidth <= window.innerWidth`。
2. **舞台在视口内**：检查舞台四边均在可视区域内，不被地址栏、底栏、刘海或圆角裁掉；旋转后重看一次。有调试时记录 `#stage` 的 `getBoundingClientRect()` 与 `window.visualViewport`/`innerWidth×innerHeight`。
3. **配方弹层无横向溢出**：打开「配方」，在弹层内左右滑，弹层内容不能左右滚动；卡片/按钮右边缘不被裁切。调试可看 `.modalbody` 与当前 `.pane[data-pane="recipe"]` 的 `scrollWidth - clientWidth`，均应 ≤1。
4. **七页签逐个真点**：依次用真机手指点击「配方、员工、店铺、手艺、比赛、图鉴、账本」七个页签（对应 `data-tab2=recipe/staff/shop/perk/contest/collection/ledger`）。每次只应显示当前页签自己的 pane，页签高亮随之切换；记录任何点不开、点错 pane、同时出现两个 pane 或漏高亮。
5. **七页签触控框 ≥44px**：目测并（若可调试）量七个 `.modalhd [data-tab2]` 的屏上 `getBoundingClientRect()`，宽、高均应 ≥44px（mb107 容差为 44±0.05）。重新进入弹层后再量一次；横屏收起/展开状态也要量。
6. **图鉴无横向溢出**：点「图鉴」，在图鉴内左右滑、上下滚动，不能出现横向滚动；记录 `.modalbody` 与 `.pane[data-pane="collection"]` 的横向溢出值（若有调试）。
7. **图鉴 summary 高 ≥43.5px**：在「图鉴」当前 pane 中找到所有展开项标题 `details.mpage > summary`；每条高度应 ≥43.5px。可在远端控制台执行（只读）：`Array.from(document.querySelectorAll('#hud .modal .pane[data-pane="collection"] details.mpage > summary')).filter(e=>e.getBoundingClientRect().width>0).map(e=>+e.getBoundingClientRect().height.toFixed(3))`。也可截图并用肉眼核对条目标题是否被压扁。
8. **pageerror 为 0**：能连 Safari Web Inspector / `chrome://inspect` 时，进入 classic、依次点七个页签和图鉴后查看 pageerror 列表；为 0 才记通过。真机拿不到控制台则记 **not_run（不可采）**，不能默认 0。
9. **非 API console error 为 0**：同 §8 的调试通道，查看 console error；`/laoyou-api/` 下的 API 资源错误按 mb107 口径单列，其他 error 为 0 才过；拿不到控制台同样只能记 not_run。截屏保存 console 面板。

以上 9 项在真机各通道各方向均过，才等于“九项在真机通过”；本批 1.1 的 54/54 只是本机模拟结果。

### 4.2 iOS Safari

**状态：not_run（本批无真机）。**

前置：一台真 iPhone（Safari 可用）连到 §3.3 的 URL；若能连 Mac，先打开 Safari → Develop → 手机名称 → 页面控制台。

1. Safari 新建无痕标签页（或清站点数据后新标签），打开 `?mode=classic&seed=11`；进主界面。
2. 竖屏执行 §4.1 第 1–9 项；截图：主界面、配方弹层、图鉴页、七个页签各一张（可合并连拍）。
3. 收起/展开底部地址栏：向上/向下轻扫主页面，确认舞台高度随可视视口变化，不出现底部被工具栏盖住或中间断层；录屏。
4. 安全区检查：竖屏看刘海/灵动岛是否遮住顶栏，底部 home indicator 是否压到弹层底部/页签；旋转横屏后再看左右安全区和底部 home indicator。任何页签/关闭键被系统横条挡到记 FAIL。
5. 弹层弹性滚动：在配方/图鉴弹层上下过度拉伸，确认只有弹层内部滚动，关闭弹层后主界面未错位、未左右漂移。
6. 旋转：竖屏→横屏→竖屏各等 1 秒，横屏按 §4.1 重新检查（尤其底部栏是否变为 `#phone-dock`、展开后七页签是否仍可点且 ≥44px）。
7. 有 Mac 调试时按 §4.1 第 8/9 项采集 pageerror / console；无 Mac 时在记录表写 `console: not_run（无 Mac Web Inspector）`，不得填 0。

### 4.3 Android Chrome

**状态：not_run（本批无真机）。**

前置：一台 Android 真机与 Chrome；关闭“桌面版网站”；可选 USB 连接运行 `adb devices`，桌面 Chrome 打开 `chrome://inspect/#devices`。

1. Chrome 新无痕标签页打开 §3.3 的 URL（推荐用 `adb reverse` 访问 `http://localhost:4277/...`），进入主界面。
2. 竖屏逐项执行 §4.1 第 1–9 项；若远端调试在线，按 §4.1 的调试语句记录 `#stage`、弹层溢出、页签框、图鉴 summary、pageerror、非 API console error 与 `/laoyou-api/` 分类。截图/录屏。
3. 地址栏/动态工具栏：上下滚动让 Chrome 工具栏收起/展开，确认舞台随 `visualViewport` 变化，底部页签和弹层底边不被浏览器底栏遮住。
4. 下拉刷新/橡皮筋：在主页面和弹层边界下拉，记录是否误触发整页刷新；刷新后重新走 §4.1（本项是观察项，若要判定按产品预期记录）。
5. 旋到横屏，在手机旋转锁定关闭的情况下重跑 §4.1（重点是 `#phone-dock` 展开、七页签点击与 ≥44px、舞台在视口内）；再转回竖屏确认不残留横屏缩放或横向滚动。
6. 用 `chrome://inspect` 采 pageerror/非 API console error；若 `adb` 或调试不可用，console 第 8/9 项如实写 not_run。

### 4.4 微信内置浏览器（iOS WKWebView / Android XWeb）

**状态：not_run（本批无真机、无微信）。**

前置：真机上的微信已登录测试号；测试 URL 先发到“文件传输助手”或仅自己可见的测试会话。优先用可用 HTTPS 测试部署；如果只能局域网 HTTP，记录微信是否提示不安全/拦截。

1. 在微信会话里**点链接进入微信内置 WebView**；确认不是在系统 Safari/Chrome 打开（顶部应仍是微信导航栏）。记录微信版本号。
2. 竖屏执行 §4.1 第 1–7 项，并截图主界面、配方、七页签逐个、图鉴；如果微信工具栏/返回键遮住弹层或页签，截图保留。
3. 若微信支持旋转，横屏再跑 §4.1 关键项；若不支持旋转或固定竖屏，记录“不可旋转/未覆盖横屏”，不要当通过。
4. 微信返回（Android 系统返回 / iOS 左上返回）：确认只回聊天，不退错页面；再次点链接重进，确认无白屏、布局仍正常（有缓存观察记录）。
5. 微信 WebView console 一般不可采：如无调试手段，§4.1 第 8/9 项写 `not_run（微信 WebView 不可采 console）`，不能写通过。iOS 和 Android 微信分别记录为不同行。

### 4.5 输入法顶起与软键盘（iOS / Android × Safari/Chrome/微信）

**状态：not_run（本批 Playwright 三引擎不打开真实软键盘/IME）。**

真实输入目标（代码已核对，存在）：进入 classic → 打开弹层 → 「店铺」页签里的招牌输入框 `input[data-rename-shop]`（`type="text"`, `maxlength="12"`）；新开局命名界面另有 `#shopname`（`input[data-name]`）作为补充输入点。

1. 打开弹层点「店铺」，点招牌输入框（`[data-rename-shop]`）让软键盘弹出；用系统拼音输入法键入例如 `laoyoufen`，查看 composition 候选、选一个中文候选词提交，再输入 1–2 个字并用退格修改。确认输入值正确、没有吞字/重复字/乱码。
2. 键盘保持弹出时：确认当前输入框与所在行不被键盘遮挡；若被挡，看页面是否自动滚动到输入框；若仍被挡记 FAIL。左右滑页面/弹层确认无横向溢出。
3. 若可连调试：记录弹出前/中/后的 `window.visualViewport.height`、`innerHeight`、`scrollY`、键盘高度（若可得）、当前焦点元素；确认 `visualViewport.width` 不超 viewport、无横向滚动。无调试就用录屏对比。
4. 键盘保持弹出时截屏/录屏；点键盘“完成/收起”（或系统返回收起键盘）后，等布局稳定，检查弹层与底部栏恢复原位、没有被顶起后残留的空白/错位、按钮仍可点；再触发一次弹层开关并重跑 §4.1 关键三项（文档横向溢出、页签 ≥44、图鉴 summary 高度）。
5. 按需再测一次 `#shopname`（新开局命名）以覆盖非弹层页面的输入；记录输入法（拼音/手写至少一种实际用到的）、键盘类型（Gboard/iOS 拼音等）。任何“焦点被键盘盖住、页面横向溢出、关闭后布局永久错位、丢字/重复字、崩溃或白屏”均记 FAIL。

### 4.6 锁屏、切后台、杀后台恢复（各设备 × 各通道）

**状态：not_run（本批无真机）。**

1. 进入 classic，结算/进度保持稳定；记录当前状态（第几天、打开的弹层与页签、滚动位置，能记则记数值）；可打开「图鉴」滚到中部做一个“易观察状态”。前后各截一张图。
2. **锁屏**：按电源键锁屏 30–60 秒，解锁并等 2 秒；检查是否同一画面、弹层/滚动是否保留、有无白屏/重建/崩溃；重拍一张。若弹层还在，快速复测 §4.1 的文档横向溢出、舞台在视口、图鉴 summary。
3. **切后台 30–60 秒**：回桌面/切到别的 App（或微信→聊天），再切回浏览器/微信；检查状态与布局；若弹层被关闭/页面重载，记录实际表现（重载但存档恢复不算崩溃，但要写明）。
4. **杀后台重进**：在系统任务切换里上滑杀掉浏览器/微信，再从图标/聊天重新打开同一 URL；确认不白屏/不卡死，检查存档是否按游戏预期保留。若 URL 被重新导航回主页面，重新走一遍 §4.1 九项确认恢复后布局正常。
5. iOS Safari、Android Chrome、微信（能测的一端）分别记录；每段保留前后截图或一段连续录屏、锁屏/后台时长、恢复后结果。任何白屏、崩溃、无法恢复、恢复后横向溢出/页签尺寸失效均记 FAIL。

### 4.7 真机用例清单与记录表（每端每台设备照此填）

至少完成下表的 `iOS Safari`、`Android Chrome`、`微信（至少一端；可用则 iOS/Android 各一组）` 行组；每组的 `§4.1` 含竖屏+横屏两轮。

| 用例号 | 端 / 通道 | 场景 | 依赖段落 | 当前状态 |
| --- | --- | --- | --- | --- |
| IOS-S-01 | iOS Safari | 竖屏九项基准 + 弹层/七页签/图鉴 | §4.2 步骤 1–2 | **not_run** |
| IOS-S-02 | iOS Safari | 地址栏收起/展开 + 安全区 + 横屏 | §4.2 步骤 3–6 | **not_run** |
| IOS-S-03 | iOS Safari | 真机输入法顶起/收起 | §4.5 | **not_run** |
| IOS-S-04 | iOS Safari | 锁屏/切后台/杀后台 | §4.6 | **not_run** |
| AND-C-01 | Android Chrome | 竖屏九项基准 + 弹层/七页签/图鉴 | §4.3 步骤 1–2 | **not_run** |
| AND-C-02 | Android Chrome | 工具栏/下拉 + 横屏 | §4.3 步骤 3–5 | **not_run** |
| AND-C-03 | Android Chrome | 真机输入法顶起/收起 | §4.5 | **not_run** |
| AND-C-04 | Android Chrome | 锁屏/切后台/杀后台 | §4.6 | **not_run** |
| WX-I-01 | 微信 iOS | 基准 + 七页签 + 图鉴 + 旋转（若可） | §4.4 | **not_run** |
| WX-I-02 | 微信 iOS | 输入法顶起/收起 | §4.5 | **not_run** |
| WX-I-03 | 微信 iOS | 锁屏/切后台/杀后台 | §4.6 | **not_run** |
| WX-A-01 | 微信 Android | 基准 + 七页签 + 图鉴 + 旋转（若可） | §4.4 | **not_run** |
| WX-A-02 | 微信 Android | 输入法顶起/收起 | §4.5 | **not_run** |
| WX-A-03 | 微信 Android | 锁屏/切后台/杀后台 | §4.6 | **not_run** |

每行记录模板：

```text
用例号 / 设备型号 / OS版本 / 浏览器或微信版本 / URL+构建提交 / 方向 /
实际CSS视口+DPR（能采则写）/ 执行人+时间 / 步骤 / 期望 / 实际 /
结果：PASS | FAIL | not_run / 证据文件（截图/录屏/console 导出）/
失败细节与复现次数 / console 是否可采
```

真机证据建议落在新目录 `game/data/evidence/mb109-real-<YYYYMMDD>/`（不要覆盖本批模拟证据），日志/汇总镜像到 `runs/W0-mb109/`；文件名带用例号与设备。当前该目录不存在——因为还没有真机执行。

---

## 5. 当前可执行的命令

以下命令在本机 `D:\项目\REA\REA\重构\老友粉店` 执行；只读预览、不 build/commit/deploy。

### 5.1 复现本批三引擎（当前预览 4277）

```powershell
cd 'D:\项目\REA\REA\重构\老友粉店'
$ev = 'game\data\evidence\mb109-engines-2026-12-30'

# 必跑 1：Firefox 六档
python -X utf8 tools\gate\mb109_matrix_engines_probe.py --engine firefox `
  --url 'http://localhost:4277/?mode=classic&seed=11' `
  --out "$ev\firefox.json" --mirror-dir runs\W0-mb109 --shots "$ev\shots\firefox" `
  *> "$ev\firefox.log"
Copy-Item "$ev\firefox.log" 'runs\W0-mb109\firefox.log' -Force

# 必跑 2：WebKit 六档
python -X utf8 tools\gate\mb109_matrix_engines_probe.py --engine webkit `
  --url 'http://localhost:4277/?mode=classic&seed=11' `
  --out "$ev\webkit.json" --mirror-dir runs\W0-mb109 --shots "$ev\shots\webkit" `
  *> "$ev\webkit.log"
Copy-Item "$ev\webkit.log" 'runs\W0-mb109\webkit.log' -Force

# 对照（可选）：Chromium 六档
python -X utf8 tools\gate\mb109_matrix_engines_probe.py --engine chromium `
  --url 'http://localhost:4277/?mode=classic&seed=11' `
  --out "$ev\chromium.json" --mirror-dir runs\W0-mb109 --shots "$ev\shots\chromium" `
  *> "$ev\chromium.log"
Copy-Item "$ev\chromium.log" 'runs\W0-mb109\chromium.log' -Force
```

- 不带 `--out/--shots` 时默认写 `game/data/evidence/mb109-engines-2026-12-30/<engine>.json` 和 `shots/<engine>/`；
  `--mirror-dir runs\W0-mb109` 把总 JSON 同内容镜像到 runs；日志需像上面一样重定向并 Copy-Item。
- 退出码：`0` 全过；`1` 有红项（逐档 9 项保留红，不补绿）；`97` 看门狗超时（发现打栈）。
- 单档排障：`--only portrait-360x740 --tier-seconds 60`；`--shots -` 关闭截图只做快速烟雾。
- 每档是独立子进程：父进程等 `tier-seconds + 15s` 超时后杀整棵进程树；子进程自身 `tier-seconds` 超时退出 97，收尾（close/stop）另有 8 秒护栏；逐条 check 写完立即原子写盘。

### 5.2 当前 repo 状态只读检查（开工/收工时用）

```powershell
cd 'D:\项目\REA\REA\重构\老友粉店'
git status -sb
git rev-parse HEAD
```

本批产物只有：新增 `tools/gate/mb109_matrix_engines_probe.py`、本 runbook、`game/data/evidence/mb109-engines-2026-12-30/` 证据目录，以及各引擎的 `*.json` / `*.log`。旧 `runs/W0-mb109/preview-4277.*`、`tmp-*.png` 与同一工作区并行子任务留下的产品/探针改动都不是本批产物，本批没有改动它们（当前并行工作区若可见其他文件变更，均非本探针或本 runbook 写入）。

### 5.3 真机时才会执行（当前均未执行）

```powershell
# Android USB 接入与端口反向（只对 Android 有效）
adb devices
adb reverse tcp:4277 tcp:4277
# 手机 Chrome 打开：http://localhost:4277/?mode=classic&seed=11

# 如需局域网临时预览（先经主窗批准；本批没跑，不是 build）
cd game
npx vite preview --host 0.0.0.0 --port 4277 --strictPort
# 手机打开：http://<PC_LAN_IP>:4277/?mode=classic&seed=11

# Android console 调试（桌面 Chrome）
start chrome "chrome://inspect/#devices"
```

iOS Safari 调试需要 Mac：`Safari → Develop → <iPhone> → <page>`；Windows 本机无法执行。微信 WebView 调试通常不可用，按 §4.4 记录 `not_run`。

### 5.4 读取结果的小命令

```powershell
$ev='game\data\evidence\mb109-engines-2026-12-30'
foreach ($e in 'firefox','webkit','chromium') {
  $j = Get-Content -Raw -Encoding utf8 "$ev\$e.json" | ConvertFrom-Json
  "$e ver=$($j.browser_versions -join ',') tiers=$($j.tiers_passed)/$($j.tiers_done.Count) checks=$($j.checks_passed)/$($j.checks_total) failed=$($j.checks_failed) ok=$($j.ok)"
}
```

---

## 6. P1436 关闭口径

本批不能也不关闭 P1436。要关闭 P1436，至少需要：

1. 真机 iOS Safari：完成并记录 §4.2 的 IOS-S-01～04（九项 + 安全区/动态栏 + 输入法 + 锁屏后台），全过或失败已修复并复测；
2. 真机 Android Chrome：完成并记录 §4.3 的 AND-C-01～04，全过或失败已修复并复测；
3. 微信内置浏览器：至少一台真机（有条件下 iOS 与 Android 各一组）完成 §4.4 的 WX-*-01～03，全过或失败已修复并复测；
4. 输入法顶起、锁屏/切后台两专项在真机有连续录屏/前后截图与结果；
5. 真机 console 无法采集的项明确写 not_run，不以本机模拟的 0 error 覆盖；
6. 只有以上证据由主窗核对后，才可把 P1436 从 OPEN 改关；在那之前本批结论仅为：
   **本机 Playwright Firefox 54/54、WebKit 54/54（外加 Chromium 54/54 对照）；真机全部 not_run；P1436 OPEN。**
