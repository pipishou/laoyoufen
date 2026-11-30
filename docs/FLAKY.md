# 假红清单（FLAKY）

> 这份文件只回答一件事：**门红了，什么时候不该重跑、而该先看一眼环境。**
> 规矩（`AGENTS.md` 二）写的是「不许靠重跑过关」—— 那就要有一份「哪些红是环境造成的」的账。
> 每一条都写：长什么样（怎么认）、真因、怎么处理、**已经用代码治到哪一步**。

## 1. 全量 vitest 并行跑出来的红

- **长什么样**：同一条用例单跑绿、全量跑红；或 `Expected 3.0 / Received 3.0000001` 这种浮点差。
- **真因**：用例之间共享同一份 `state`/`localStorage` 假件，并行文件互相踩。
- **处理**：`npx vitest run --no-file-parallelism`（**这一条是硬规矩**，见 `AGENTS.md` 二）。
- **治到哪一步**：无自动化 —— 只能靠命令写对。

## 2. 长跑门 fps 掉到 30 以下

- **长什么样**：`fps_min 29.0` 而 `fps_avg` 仍有 57 上下；单跑一次就变成 56.0。
- **真因**：替身（`npm run -s probe:standin`）是纯 CPU 单核拉满 8–10 分钟，把浏览器主线程抢走。
- **处理**：先跑替身，等它出完四行再跑长跑门（顺序不能反）。
- **治到哪一步**：**P526 已加守卫** —— `playthrough_gate.py` 开跑前用 `busy_neighbours()` 找
  `standin.probe` / `probe:standin` / `vitest` 的 node 进程，有就先等 `--wait-seconds`（默认 30 秒）
  再重检；还赖着就 `exit 4` 并打印那行命令行。确实要边跑边等，加 `--allow-busy`（日志会记一笔）。

## 3. 探针量的是旧包

- **长什么样**：改了界面文案、探针仍读到旧字；或线上 `index-xxxx.js` 与本地不同名。
- **真因**：两个窗口共享同一个 `game/dist/`，谁先 build 谁说了算；`vite preview` 只读 `dist`。
- **处理**：改完先 `npm run -s build`，再跑探针。
- **治到哪一步**：**P527 已加指纹** —— `tools/gate/build_stamp.py` 把 `dist/assets/index-*.js` 的
  名字/大小/sha256/mtime/`HEAD` 写进 `game/dist/.build-stamp.json`；`framediff_probe` 开跑第一行就打印
  「这次比的是哪一份包」，报告里也带一份。`python -X utf8 tools/gate/build_stamp.py --check` 在
  stamp 与当前 dist 对不上时 `exit 3`。

## 4. `127.0.0.1:4173` 连不上

- **长什么样**：`ERR_CONNECTION_REFUSED` / `net::ERR_CONNECTION_REFUSED`，而浏览器能开 `localhost`。
- **真因**：`vite preview` **只听 IPv6**；写死 `127.0.0.1` 的探针一律连不上。
- **处理**：URL 一律写 `http://localhost:PORT/`。
- **治到哪一步**：**P520 已收口** —— `tools/gate/probe_env.py` 是唯一出口（`pw_url()` 默认
  `http://localhost:4246/`，`PW_URL` 环境变量优先），全仓探针不再写死主机名；`bt_probe` 的
  `p520_no_code_literal_host` 会盯着这件事。

## 5. 控制台里的 `/laoyou-api/` 404

- **长什么样**：`Failed to load resource: 404` 指向 `/laoyou-api/line`、`/laoyou-api/health` 等。
- **真因**：`vite preview` 里没有后端，这几条接口必然 404；**良性**。
- **处理**：只把这一类当噪声；其它 404（少 js、图裂）必须照红。
- **治到哪一步**：**P495 已改成名单制** —— `probe_console.NOISE_URL_PATTERNS` 只按**来源 URL** 判，
  加第二类只需往这个 tuple 里添一条。

## 6. 端口被占

- **长什么样**：`Port 4246 is already in use` / `--strictPort` 直接退出。
- **真因**：另一个窗口的 preview、或上一次没杀干净的后台 job。
- **处理**：用 `serve_preview.py` 起（按 slug 哈希算起点，被占就 +1 并打印实际端口），把打印出来的
  `PW_URL` 抄给探针。
- **治到哪一步**：**P524 已加打架检测** —— `probe_env.pick_port()` 打印「端口 N 被占，改用 M」；
  `require_preview()` 连不上时 `exit 2` 并说明「先起 preview」。

## 7. 帧差门「一片红」，而且昨天也一片红

- **长什么样**：某个状态在所有视口都红，`--allow` 圈不住；重跑还是同一批。
- **真因**：基准过期了（舞台比例变了、文案长高了、截图区域换了），而不是这次改坏了。
- **处理**：确认是基准旧了，再用 `--only <state> --save-baseline` 重存那一格。
- **治到哪一步**：**P442 已加提示** —— 每次跑完把「每个状态红了几张」写进 `last-run.json`，
  连续两次「所有视口全红」就打印「基准可能过期了」并给出**一条**可直接粘的命令；
  **P525 已加后悔药** —— 重存基准会把旧基准整套挪到 `baseline.prev.<时间戳>/`，并打印
  「上一份是谁在什么时候存的」+ 一条退回命令。

## 8. 证据「看着有、其实不是这次拍的」

- **长什么样**：`eye_gate` 跑完后，`game/data/evidence/<slug>/` 里还留着上一批的 `01-xxx.png`；
  或两个窗口的证据互相覆盖。
- **真因**：`eye_gate` 原来只清顶层 png；各批探针共用一个 `OUT` 目录。
- **处理**：跑完 `eye_gate` 之后再跑本批探针（`AGENTS.md` 二的顺序），并检查目录里没有别人的图。
- **治到哪一步**：**P588 已改成子目录** —— `eye_gate` 的图落 `EVIDENCE/<slug>/eye_gate/`、清理用
  `prune_pngs()`（递归，并打印删了几张、还剩哪些）；各批探针的 `OUT` 改成
  `EVIDENCE/<slug>/<探针名>/`。

## 9. `npx tsc --noEmit` 在 worktree 根目录「通过」

- **长什么样**：打印 `This is not the tsc command you are looking for` 但退出码 0。
- **真因**：worktree 根目录没有 `node_modules/.bin/tsc`（只有 `game/` 下有 junction）。
- **处理**：`cd game` 再跑；`npx vitest` 同理。

## 10. `git push` 报 exit 1

- **长什么样**：`git push` 输出 `main -> main` 却带着 stderr，PowerShell 判 exit 1。
- **处理**：看 `git status -sb` 有没有 `ahead`；没有就算成功。
