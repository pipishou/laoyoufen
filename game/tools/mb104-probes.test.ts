import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";

/**
 * MB104′ 静态检查（只读探针源码，不起浏览器）：
 *   · tools/gate/iphone_flow_probe.py —— P1447 五档整轮收尾挂起修复的结构性约束；
 *   · tools/gate/mb104_mobilematrix_probe.py —— P1433/P1436 六档手机矩阵探针的判据与诚实声明。
 * 真正的「跑起来绿不绿」看 runs/W0-mb104/ 下的 readings.json 与 probe-matrix.json。
 */

const read = (rel: string) => readFileSync(fileURLToPath(new URL(rel, import.meta.url)), "utf8");

const IPHONE = read("../../tools/gate/iphone_flow_probe.py");
const MATRIX = read("../../tools/gate/mb104_mobilematrix_probe.py");

const CHECK_NAMES = [
  "dock_no_cover",
  "dock_present_readout",
  "vh_vs_visual",
  "reload_restores",
  "ledger_expand_sticks",
  "no_pageerror",
];
const DEV_IDS = ["iphone393", "iphone390", "iphone430", "android360", "android412"];
const TIERS: Array<[string, number, number]> = [
  ["portrait-360x740", 360, 740],
  ["portrait-390x844", 390, 844],
  ["portrait-412x915", 412, 915],
  ["landscape-844x390", 844, 390],
  ["landscape-667x375", 667, 375],
  ["landscape-740x360", 740, 360],
];
const MATRIX_CHECKS = [
  "stage_fills_viewport",
  "coarse_touch_media",
  "no_doc_h_overflow",
  "seven_tabs_visible_44",
  "recipe_first_open_no_overflow",
  "all_tabs_no_modal_overflow",
  "collection_no_h_overflow",
  "collection_legend_not_clipped",
  "manual_summary_44",
  "pageerror_0",
];
const TABS = ["recipe", "staff", "shop", "perk", "contest", "collection", "ledger"];

describe("MB104′ · iphone_flow_probe.py（P1447 结构约束）", () => {
  it("五档一个都不删：id 与视口/dpr 原样", () => {
    for (const id of DEV_IDS) expect(IPHONE, id).toMatch(new RegExp(`\\("${id}",`));
    expect(IPHONE).toMatch(/IPHONE = dict\(\s*viewport=\{"width": 393, "height": 844\}/);
    expect(IPHONE).toContain("_dev(390, 844, 3, UA_IPHONE)");
    expect(IPHONE).toContain("_dev(430, 932, 3, UA_IPHONE)");
    expect(IPHONE).toContain("_dev(360, 800, 3, UA_ANDROID");
    expect(IPHONE).toContain("_dev(412, 915, 2.625, UA_ANDROID");
    expect(IPHONE).toMatch(/DEVICES = \(\s*\("iphone393".*\("iphone390".*\("iphone430".*\("android360".*\("android412"/s);
  });

  it("六条判据不改名、不减少：CHECK_NAMES 齐全且每档 6 条都调 ok(k(...))", () => {
    const m = IPHONE.match(/CHECK_NAMES = \(([\s\S]*?)\)\n/);
    expect(m).toBeTruthy();
    const names = Array.from(m![1].matchAll(/"([a-z_]+)"/g)).map((x) => x[1]);
    expect(names).toEqual(CHECK_NAMES);
    for (const n of CHECK_NAMES) expect(IPHONE, n).toContain(`ok(k("${n}")`);
    expect(IPHONE).toContain("len(rows) >= len(CHECK_NAMES)");
  });

  it("读数 key 口径不变：老档无后缀，新档 key@<档位>", () => {
    expect(IPHONE).toContain('suffix = "" if dev_id == "iphone393" else "@" + dev_id');
    expect(IPHONE).toContain('return name if dev_id == "iphone393" else name + "@" + dev_id');
  });

  it("每档隔离进子进程，父进程带超时与整棵树清理", () => {
    expect(IPHONE).toContain("--_tier-child");
    expect(IPHONE).toContain("subprocess.Popen(cmd)");
    expect(IPHONE).toContain("proc.wait(timeout=args.tier_seconds + 15)");
    expect(IPHONE).toContain("subprocess.TimeoutExpired");
    expect(IPHONE).toContain("_kill_tree(proc.pid)");
    expect(IPHONE).toMatch(/taskkill[^\n]*"\/T", "\/F"/);
    expect(IPHONE).toMatch(/subprocess\.Popen\(cmd\)/);
    expect(IPHONE).toMatch(/cmd = \[sys\.executable, "-u", "-X", "utf8"/);
  });

  it("收尾显式关闭 page → context → browser → playwright.stop，并有短计时器守卫", () => {
    expect(IPHONE).toContain('for name, obj in (("page", pg), ("context", ctx), ("browser", browser))');
    expect(IPHONE).toContain("obj.close()");
    expect(IPHONE).toContain("pw.stop()");
    expect(IPHONE).toMatch(/TEARDOWN_GUARD_SECONDS = [0-9.]+/);
    expect(IPHONE).toContain("guard = threading.Timer(TEARDOWN_GUARD_SECONDS, teardown_fire)");
    expect(IPHONE).toContain("_kill_descendants(os.getpid())");
    expect(IPHONE).toContain("os._exit(rc)");
  });

  it("看门狗 + 单档硬截止：都打栈并 exit 97，且清理 WebKit 子进程", () => {
    expect(IPHONE).toContain('probe_watchdog.arm("iphone_flow")');
    expect(IPHONE).toContain("deadline = threading.Timer(args.tier_seconds, deadline_fire)");
    expect(IPHONE).toContain("def deadline_fire():");
    expect(IPHONE).toMatch(/def deadline_fire\(\):[\s\S]*?os\._exit\(97\)/);
    expect(IPHONE).toContain("DEFAULT_TIER_SECONDS = 150.0");
    expect(IPHONE).toContain("probe_watchdog");
  });

  it("读数逐条原子落盘；缺项按 CHECK_NAMES 补红，30 项不缩水", () => {
    expect(IPHONE).toContain("def _write_json_atomic(path, data):");
    expect(IPHONE).toContain("os.replace(tmp, path)");
    // ok() 每记一条就 flush 落盘
    expect(IPHONE).toMatch(/def ok\(key, cond, detail\):[\s\S]*?flush\(\)\n/);
    // 缺项补红：_rows_with_missing 与 fill_missing 都遍历 CHECK_NAMES
    expect(IPHONE.match(/for name in CHECK_NAMES:/g)?.length ?? 0).toBeGreaterThanOrEqual(2);
    expect(IPHONE).toContain("def _rows_with_missing(");
    expect(IPHONE).toContain("未产出读数");
    expect(IPHONE).toContain("def fill_missing(why):");
    // 父进程合并落 readings.json + 后台 partial
    expect(IPHONE).toContain('readings_path = os.path.join(out_dir, "readings.json")');
    expect(IPHONE).toContain('partial_path = os.path.join(out_dir, "readings.partial.json")');
    expect(IPHONE).toMatch(/payload\(final_rows, finished=True, extra=\{"child_exits": seats\}\)/);
  });

  it("证据改落 runs/W0-mb104/<tag>/，不再写 game/data/evidence 旧目录", () => {
    expect(IPHONE).toMatch(/os\.path\.join\(ROOT, "runs", "W0-mb104", tag\)/);
    // 旧目录只允许出现在注释里；落盘路径里不许再拼出来
    expect(IPHONE).not.toContain('"game", "data", "evidence"');
    expect(IPHONE).not.toMatch(/os\.path\.join\([^)]*evidence/);
    expect(IPHONE).toContain('"--out-dir"');
  });

  it("退出码如实：有红或缺读数/子进程非 0 就返回 1，并固定打印「档位 N/5」", () => {
    expect(IPHONE).toContain("return 0 if (not bad and not child_bad) else 1");
    expect(IPHONE).toContain("child_bad = any(rc != 0 for _d, rc, _s in seats)");
    expect(IPHONE).toContain('print("档位 %d/%d" % (len(tiers), len(DEVICES)), flush=True)');
    expect(IPHONE).toContain('"Playwright WebKit（本机模拟，不是真机/真实 Safari');
  });
});

describe("MB104′ · mb104_mobilematrix_probe.py（P1433/P1436 六档矩阵）", () => {
  it("六档尺寸齐：竖屏 360×740/390×844/412×915 + 横屏 844×390/667×375/740×360", () => {
    for (const [id, w, h] of TIERS) {
      expect(MATRIX, id).toContain(
        `{"id": "${id}", "w": ${w}, "h": ${h}, "orientation": "${w > h ? "landscape" : "portrait"}"}`,
      );
    }
    expect(MATRIX).toContain('DEFAULT_URL = "http://localhost:4268/"');
  });

  it("has_touch + is_mobile + 移动 UA 让 pointer:coarse 生效，并逐档断言命中", () => {
    expect(MATRIX).toContain("is_mobile=True, has_touch=True");
    expect(MATRIX).toContain("Mobile Safari/537.36");
    expect(MATRIX).toContain("matchMedia('(pointer: coarse)').matches");
    expect(MATRIX).toContain("matchMedia('(hover: none)').matches");
    expect(MATRIX).toContain('add("coarse_touch_media"');
  });

  it("十项判据 id 齐（含 pageerror 0 监听）", () => {
    for (const c of MATRIX_CHECKS) expect(MATRIX, c).toContain(`add("${c}"`);
    expect(MATRIX).toContain('pg.on("pageerror"');
    expect(MATRIX).not.toContain("async def");
  });

  it("七页签清单与竖屏/横屏两种入口都覆盖", () => {
    expect(MATRIX).toMatch(/TABS = \["recipe", "staff", "shop", "perk", "contest", "collection", "ledger"\]/);
    expect(MATRIX).toContain('#bottombar [data-tab="recipe"]');
    expect(MATRIX).toContain('#phone-dock [data-tab="recipe"]');
    expect(MATRIX).toContain("dock-collapsed");
  });

  it("44×44 口径：页签 44（容差 0.5）；手册 summary 地板只认 tap_floor.TOUCH_FLOOR", () => {
    expect(MATRIX).toContain("from tap_floor import TOUCH_FLOOR");
    expect(MATRIX).toContain("TOUCH_MIN_H = TOUCH_FLOOR[0]");
    expect(MATRIX).toContain("TAB_MIN = 43.5");
    expect(MATRIX).toContain('add("manual_summary_44", coll.get("sumCount", 0) >= 1 and coll.get("sumMinH", 0) >= TOUCH_MIN_H');
    expect(MATRIX).not.toMatch(/sumMinH[^\n]*>= 43\.5/);
  });

  it("图鉴/配方首开溢出与图例裁切判据都在：sw-cw ≤ 1、twhat clipped、rowOut", () => {
    expect(MATRIX).toContain("mb.scrollWidth > mb.clientWidth + 1");
    expect(MATRIX).toContain("t.scrollWidth > t.clientWidth + 1");
    expect(MATRIX).toContain('add("recipe_first_open_no_overflow"');
    expect(MATRIX).toContain('add("all_tabs_no_modal_overflow"');
    expect(MATRIX).toContain('add("collection_legend_not_clipped"');
  });

  it("不造假：输出 JSON 带诚实声明与 not_run 清单，rc=0 只在全过时", () => {
    expect(MATRIX).toContain("不是真机 / 真实 Safari");
    expect(MATRIX).toContain('"not_run": ["真机 iOS/Android", "云真机", "微信内置浏览器", "输入法顶起", "锁屏/切后台"]');
    expect(MATRIX).toContain("out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding=\"utf-8\")");
    expect(MATRIX).toContain("return 0 if ok else 1");
    expect(MATRIX).toContain("ok = bool(tiers) and all(t[\"ok\"] for t in tiers)");
    expect(MATRIX).toContain('probe_watchdog.arm("mb104_matrix")');
    expect(MATRIX).not.toMatch(/data[\\/]+evidence/);
  });
});
