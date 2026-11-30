# fork6 · 批 BR′（-2 窗）任务书 —— P556：把线上变成「手机能装」的 HTTPS 站点

> 这一批**只碰运维与门，不碰游戏代码**。工作目录 `.agents\worktrees\fork6`，分支 `batch/https-pwa`，起点 `dacf6ba`。

---

## 0. 开工三读（不做就动手 = 违规）

1. `AGENTS.md`（规矩、五门、坑）
2. `docs/ACCEPTANCE.md` 第五节 **编号 121 = P556**（原文在下面抄好了）
3. `.junshi/ledger.md` 末两行（行 174 BM′ / 行 175 BP′）

必须真的调 `skill('laoyoufen-batch')`。本批**不需要** `game-ui-ux`（不碰界面）。

---

## 1. 这一批要解什么（P556 原文）

> **P556** **线上是明文 HTTP ⇒ Android 装不成 PWA**：`http://8.134.86.249` 不是安全上下文，Chrome 不出现「安装应用」入口（只有「添加到主屏幕」快捷方式），manifest 的 `display`/`orientation` 都不生效；iOS 不受影响（走 `apple-mobile-web-app-*`）。而现有证书 `subject=CN=8-134-86-249.sslip.io` **SAN 只有 DNS、没有 IP** ⇒ 用 `https://8.134.86.249` 访问会证书告警。**判据**：`https://8.134.86.249/laoyoufen/` 无告警且 Chrome 出现安装入口。

### 我已经替你查清的服务端现状（2026-11-30 09:3x，别重复查，直接验一遍即可）

| 事实 | 值 |
|---|---|
| 443 上只有一个 server 块 | `/etc/nginx/conf.d/x7k2beta-ssl.conf`，`server_name 8-134-86-249.sslip.io` |
| 那个块的兜底 | `location = / { return 301 /x7k2beta/; }` + **`location / { return 404; }`** |
| 它 include 了什么 | 只 `include /etc/nginx/default.d/x7k2beta.conf;` —— **不含 laoyoufen** |
| 所以 `https://8-134-86-249.sslip.io/laoyoufen/` | **404**（实测），`/laoyou-api/health` 也是 **404** |
| 证书 | `/etc/nginx/ssl/x7k2beta/fullchain.pem`，Let's Encrypt `YR2`，`notBefore Nov 26 02:11:28 2026` / `notAfter Feb 24 02:11:27 2027`，**SAN 只有 `DNS:8-134-86-249.sslip.io`** |
| 续期工具 | **acme.sh v3.1.7** 在 `/root/.acme.sh/`，`crontab` 有 `19 2,8,14,20 * * * /root/.acme.sh/acme.sh --cron`；**没有 certbot** |
| DNS | `8-134-86-249.sslip.io` → `8.134.86.249`（sslip.io 公网解析，正常） |
| 80 上的站点 | 正常，`http://8.134.86.249/laoyoufen/` 200，`site_gate` 19/19 |
| 我的部署脚本 | `deploy/remote-install.sh:86-97` 只重写 `/etc/nginx/default.d/laoyoufen.conf`（剥掉 server{} 壳），**不碰 conf.d** |

### 结论（照这个方向做，不要另起方案）

问题不是「证书没有 IP SAN」，而是**443 上根本没有本站的 location**。先补 location，域名就已经是安全上下文、Android 就能装。IP SAN 是第二条腿：

- **腿 A（必须做，收益 100%）**：把 `/etc/nginx/default.d/laoyoufen.conf` include 进 443 那个 server 块 ⇒ `https://8-134-86-249.sslip.io/laoyoufen/` 走有效证书、无告警、可安装。
- **腿 B（做，但要在文档里写清代价）**：给 `8.134.86.249` 单独发一张**带 IP SAN** 的证书，用**独立的 443 server 块**（`server_name 8.134.86.249`）承载。Let's Encrypt 自 2025 起支持 IP 标识符，但**有效期只有 6 天**，必须靠 acme.sh 定时续期；如果 acme.sh 3.1.7 的 `--ip` / `--standalone` 路径发不下来，**不要死磕**，在 `gaps:` 里写清「试了什么、错在哪、LE 返回了什么」，腿 A 仍然算这一批交付。

---

## 2. 只改这些文件

**允许改：**
- `deploy/remote-install.sh`（加 idempotent 的 443 include 与可选 IP 证书安装；每步都要 `nginx -t` 通过才 reload，失败自动回滚）
- `deploy/nginx-laoyoufen.conf`（如果需要在注释里写清 443 的挂法）
- `tools/gate/site_gate.py`（**新增 HTTPS 断言**，见第 3 节）
- 新建 `tools/gate/br_probe.py`（本批探针，见第 3 节）
- 新建 `docs/HTTPS与可安装BR′-2026-11-30.md`（**不要写，主窗统一写**；你只在 DELIVER 里给素材）

**禁止碰：** `game/` 下任何文件（含 `game/src`、`game/public`、`game/dist`、`game/package.json`）、`docs/ACCEPTANCE.md`、`.junshi/ledger.md`、`tools/gate/` 下除 `site_gate.py` 与新建 `br_probe.py` 之外的任何文件（`framediff_probe.py` / `bl_probe.py` / `bp_probe.py` / `bm_probe.py` 都在别的窗手里）。

**禁止跑：** `deploy/deploy-cli.ps1`（部署归主窗，两个 deploy job 会撞远端 `/tmp/sb/NNN.b64`）、`npm run -s probe:standin`（282 秒纯 CPU，会抢主窗的长跑门）。

---

## 3. 判据（先写判据再动手）

### 3.1 `tools/gate/site_gate.py` 新增 HTTPS 组（**至少 6 条**）

现有 19 条全走 `http://8.134.86.249`。新增一组 `check_https(host)`：

1. `https_home` —— `https://8-134-86-249.sslip.io/` 必须 **200 或 301**（不是 404）
2. `https_game` —— `https://8-134-86-249.sslip.io/laoyoufen/` 必须 **200**，且 body 里能抠到 `assets/index-*.js`
3. `https_api` —— `https://8-134-86-249.sslip.io/laoyou-api/health` **200** 且 JSON 里 `ok=true`
4. `https_manifest` —— 同域 `/laoyoufen/manifest.json` **200** + `application/json` + 字段齐全（复用 `check_manifest` 的 `need` 列表）
5. `https_assets_long_cache` —— 同域抠出来的那个 `assets/index-*.js` **200** 且 `cache-control` 含 `max-age`
6. `https_cert_valid` —— **不许用 `curl -k`**。用 `curl.exe -sS -o NUL -w '%{http_code}'`（**不带 `-k`**）访问，能拿到 200 就说明证书链被系统信任；拿不到就把 curl 的 stderr 原文放进 detail（这一条是「无告警」的唯一可自动化证据）
7. `https_beta_still_ok` —— 回归：`https://8-134-86-249.sslip.io/x7k2beta/` 仍 **200**（证明没弄坏同机另一个项目）

> `run()` 现在用 `curl.exe`，注意它带 `-k` 吗？读一遍再决定 —— **不要在既有 19 条上动 `-k`**，只在新组里区分「带 -k」与「不带 -k」两种取法。

### 3.2 `tools/gate/br_probe.py`（新建，**至少 12 条**）

判据以「可安装性前置条件」为主，浏览器侧用 Playwright（preview 由主窗开在 4246，你**不要**开 preview，直接打线上 URL：`https://8-134-86-249.sslip.io/laoyoufen/`，`browser.new_context(ignore_https_errors=False)`）：

1. `pages_https` —— 页面 URL 的 `location.protocol === "https:"`
2. `is_secure_context` —— `window.isSecureContext === true`
3. `sw_available` —— `"serviceWorker" in navigator`
4. `manifest_link` —— `document.querySelector('link[rel=manifest]')` 的 `href` 解析后是 https
5. `manifest_fetch_ok` —— 在页面里 `fetch(manifestLink.href)` 拿 200 且 JSON 解析成功
6. `manifest_display_ok` —— `display` ∈ fullscreen/standalone/minimal-ui
7. `manifest_icons_https` —— 每个 `icons[].src` 解析后都是 https，且 192/512 都能取到 200
8. `start_url_in_scope` —— `start_url` 解析后以 manifest 所在目录或 `/laoyoufen/` 开头
9. `theme_color` —— `<meta name=theme-color>` 存在且是 `#rrggbb`
10. `apple_touch_icon_https` —— `link[rel=apple-touch-icon]` 存在且 https 且 200
11. `no_cert_warning` —— Playwright 能建 context 且 `goto` 不抛（`ignore_https_errors=False`，抛了就说明证书不被信任）
12. `no_pageerror`
13. `ip_cert_or_gap` —— 若腿 B 做成：`https://8.134.86.249/laoyoufen/`（**不带 -k**）200；若没做成，这条**必须在 `probe.json` 里写成 `"skipped_with_reason"` 而不是 true**（不许假绿）

产物落 `game/data/evidence/br-2026-11-30/`（`probe.json` + 至少 2 张截图 `01-desktop-1440x900.png`、`02-mobile-375x667.png`）。

### 3.3 判别力（必须做，否则你的门是恒绿）

- 把 `site_gate` 的 https 组指向 `http://`（或指向一个不存在的域名）跑一次，**必须变红**，把红的那几行原文抄进 DELIVER。
- 把 `br_probe` 的 `ignore_https_errors` 临时改成 `True` 再指向一个自签名的临时站点不可行（没有），改用一个更简单的反证：把第 2 条 `is_secure_context` 期望翻成 `false` 跑一次必须红。

---

## 4. 硬约束

1. **线上是活的**。每次改 nginx 前 `cp -a` 备份到 `*.bak.$(date +%Y%m%d%H%M)`；`nginx -t` 不过就 **不许 reload**，把 `nginx -t` 的原文抄出来并回滚。
2. **不许动** `x7k2beta` / `aimicro` 的任何 location 或证书文件（除了新加一个独立的 IP 证书目录 `/etc/nginx/ssl/laoyoufen/`）。
3. **不许重启 nginx，只 reload**。
4. **证书私钥权限**：`chmod 600`，`chown root:root`。
5. 腿 B 若发不下来，**不许把 `http://` 当成「等价」写进判据**。

---

## 5. 必跑命令

```powershell
# 门（在你自己的 worktree 里改完，跑到全 true）
python -X utf8 tools/gate/site_gate.py            # 期望 19 + 新增 7 = 26 条全 true
python -X utf8 tools/gate/br_probe.py             # 期望 13 条全 true（或 ip_cert 那条 skipped_with_reason）
```

- 若你改了 `site_gate.py`，**主窗合并后要复跑**，所以必须保证它单独可跑、不依赖 preview。
- 你**不需要**跑 vitest（本批不改 TS）。

---

## 6. 交付块（九格，贴在你回信的最后）

```text
--- DELIVER ---
branch:  batch/https-pwa
commit:  <完整 hash>
files:   <路径:行号区间> | ...    （任务书外的文件一律标 (EXTRA, 任务书外)）
checks:  site_gate=<N/M> | br_probe=<N/M> | tsc=NOT_RUN（本批不改 TS） | vitest=NOT_RUN
seeds:   NOT_RUN（禁 standin）→ 需主窗钉：四种子必须逐位不变
cards:   <实测值一个 key=value 一行：https_game_status= / https_manifest_status= / cert_subject= / cert_san= / ip_cert=ok|gap / is_secure_context= / probe_total= >
gaps:    <本批发现但没做的问题，空格分隔>
--- END ---
```

`seeds: NOT_RUN` 与 `vitest=NOT_RUN` **必须写出来不能留空**（留空与「跑了全过」阅读上无法区分）。

---

## 7. 边界与接口

- **4246 归主窗**（主窗在跑 P577 竖屏布局的探针），**你不要起 preview**，直连线上 https。
- 你的 nginx 改动**发生在生产机**上，主窗稍后会跑 `deploy-cli.ps1` 把 `default.d/laoyoufen.conf` 重写一遍 —— 所以**你的 include 必须写在 `conf.d/x7k2beta-ssl.conf`（或新建一个 conf.d 文件）里**，不能只写进 `default.d`，否则主窗一部署就被冲掉。同时把这条写进 `deploy/remote-install.sh`，让新机器也能复原。
- 主窗合并顺序：**主窗先、你后**（主窗的 BP′/BR′ 主体先落，你的运维改动后落）。合并后由主窗统一复跑 `site_gate`。
- 你若发现 `site_gate.py` 本身写错了（比如 `-k` 用错位置），**在 `gaps:` 里报**，可以改但要说明理由。

---

## 8. 为什么值得做

批 BJ′ 给了 manifest，批 BL′ 把站级门从 10 条扩到 19 条，批 BM′/BP′ 让手机上按钮点得着 —— 但**线上至今是明文 HTTP**，Android 用户看到的是一个「添加到主屏幕」的快捷方式，不是能全屏启动的应用。这一批把最后一环补上：**同一份代码，换一个协议，从「网页」变成「应用」**。

## 9. 给主窗（我）留一句话

合并前请把这几样东西写在 DELIVER 的 `cards:` 里，我要直接抄进 `docs/ACCEPTANCE.md` 第三节的数字表：`https_game_status` / `https_manifest_status` / `cert_subject` / `cert_san` / `cert_not_after` / `ip_cert=ok|gap` / `site_gate` 与 `br_probe` 的条数。

---

## 10. 批 BR′ 交付块

```text
--- DELIVER ---
branch:  batch/https-pwa
commit:  cc4fafe8e87bd4c7978cff4ed0fc0d0fd8321b13（功能 5597770 · 证据补跑 cc4fafe：判别力跑完 probe.json 是红的，补跑一次留绿的）
files:   tools/gate/site_gate.py:68,74-96,303-380,391-393 | tools/gate/br_probe.py:1-260（新建） | deploy/remote-install.sh:96-170,211-229 | deploy/nginx-laoyoufen.conf:10-15
         生产机（不在仓里）：/etc/nginx/conf.d/x7k2beta-ssl.conf（+3 行 include，备份 x7k2beta-ssl.conf.bak.20261130094328）· /etc/nginx/conf.d/laoyoufen-ip.conf（新建 1009 B）· /etc/nginx/ssl/laoyoufen-ip/{fullchain.pem,privkey.pem}
checks:  site_gate=26/26 | br_probe=13/13 | tsc=0（跑过） | vitest=NOT_RUN（本批不动 game/src）
         site_gate 判别力：--https-host br-discriminant.invalid → 19/26 true、exit 1
           FALSE https_cert_valid     0 · curl: (6) Could not resolve host: br-discriminant.invalid
           FALSE https_game           0 · asset=(没找到 assets/index-*.js)
           FALSE https_manifest       0 · (无 Content-Type) · 1 B
         br_probe 判别力：is_secure_context 期望临时翻成 False → 11/12 true、exit 1
           FALSE is_secure_context    isSecureContext=True
         br_probe 判别力：BR_IP_URL=http://8.134.86.249/laoyoufen/ → 12/13 true、exit 1
           FALSE ip_cert_or_gap       curl 200 · 浏览器 http://8.134.86.249/laoyoufen/ · goto_err=无
seeds:   NOT_RUN（禁 standin）→ 需主窗钉：四种子必须逐位不变
cards:   https_game_status=200（asset=assets/index-BryhERap.js）
         https_manifest_status=200（application/json · 998 B · 缺字段无）
         cert_subject=（空）· 域名证书 CN=8-134-86-249.sslip.io
         cert_san=IP 证书 IP Address:8.134.86.249（critical）· 域名证书 DNS:8-134-86-249.sslip.io
         cert_not_after=IP Dec  6 16:53:10 2026 GMT（6 天）· 域名 Feb 24 02:11:27 2027 GMT
         is_secure_context=True
         ip_cert=ok
         probe_total=13
         site_gate=26/26 · br_probe=13/13
gaps:    P578 IP 证书只能手工发：remote-install.sh 只保证「443 上挂了本站 location」，新机器上 conf.d/laoyoufen-ip.conf 与 acme.sh --cert-profile shortlived 那一步没有脚本化（判据：新机器一条命令跑完，IP 访问不加 -k 得 200；现在不做是因为发证要碰 LE 账号与本机 acme.sh，脚本化得先有幂等失败回滚设计）
         P579 443 的 default_server 落在 IP 块上：将来再加任何 443 站点，得显式写 default_server，否则会被本块接走（判据：加第二块 443 站点后 site_gate 仍 26/26 且无 SNI 访问落到 IP 证书）
         P580 第 13 条只验「curl 200 + 浏览器进得去」，没验 SAN 原文（服务器 openssl 人工看过 IP Address:8.134.86.249 critical）；证书换错但仍被信任时这条不会红（判据：把 SAN 读取做成一条独立断言）
         P581 证书续期没人盯：LE 的 IP 证书 6 天，acme.sh cron 每天 4 次按 ARI 续（已确认 renew 会带 Le_Certificate_Profile=shortlived），但 site_gate 只在有人手动跑时才发现过期（判据：site_gate 的 https_cert_valid 失败时能告警）
--- END ---
```

### 这一批到底改了什么（一句话版）

**线上从「一个网页」变成「一个能装的应用」**：443 上原本只有 beta 的 server 块、兜底 `return 404`，
所以 `https://8-134-86-249.sslip.io/laoyoufen/` 一直是 404，站点只有 http，Android 只给快捷方式。
现在 443 上也 include 了本站 location（域名即安全上下文），另外给 IP 单发了一张带 IP SAN 的证书并让它做
443 的 default_server（IP 地址不做 SNI，nginx 只能这么选块）—— `https://8.134.86.249/laoyoufen/`
不加 `-k` 也是 200。

### 留给你复跑的两条

```powershell
python -X utf8 tools/gate/site_gate.py                     # 26/26，含 7 条 https
python -X utf8 tools/gate/br_probe.py                      # 13/13，直连线上，不开 preview
```
