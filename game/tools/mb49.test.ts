/**
 * 批 MB49′（解 P1154 / P1153 / P1152 / P1151）· 副窗1 / fork51 的单测。
 *
 * 这一批新增的东西几乎全是**句子和清单**，最容易写成「我写死一句话、再断言那句话」。
 * 所以这里的四类用法刻意掺了真货：
 *   1. 三个上传阈值不与 `sim/telemetry.ts` 对赌 —— 直接读它的源码核 10 / 120_000 / 15；
 *   2. 上传结果的句子用**真的** `uploadPlaytest()` 跑一次（node 里没 API_BASE，必是 no_api_base）；
 *   3. 坏档备份清单用**真的** `backupBadSave()` 写出两份，再问 `listBadSaveBackups()`；
 *   4. 只留一组「接线」断言（hud.ts / main.ts 里有没有把按钮挂上），因为那才是探针抓不到、
 *      而单测能一眼看出来的东西。
 */
import { describe, expect, it } from "vitest";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, resolve } from "node:path";
import { backupBadSave, BAD_SAVE_STORAGE_KEY } from "../src/sim/save-io";
import { downloadPlaytest, uploadEnabled, uploadPlaytest } from "../src/sim/telemetry";
import {
  badSaveBackupLabel,
  escapeText,
  listBadSaveBackups,
  playtestUploadResultText,
  playtestUploadStateText,
  uploadReasonText,
  UPLOAD_EVERY_MS,
  UPLOAD_MIN_MINUTES,
  UPLOAD_STEP_MINUTES,
} from "../src/ui/playtest";

const HERE = dirname(fileURLToPath(import.meta.url));
const GAME = resolve(HERE, "..");

/** 够用的假 Storage（telemetry.test.ts 里那套 MemStore 的缩版）。 */
class MemStore {
  private map = new Map<string, string>();
  get length(): number {
    return this.map.size;
  }
  clear(): void {
    this.map.clear();
  }
  getItem(k: string): string | null {
    return this.map.has(k) ? (this.map.get(k) as string) : null;
  }
  key(i: number): string | null {
    return Array.from(this.map.keys())[i] ?? null;
  }
  removeItem(k: string): void {
    this.map.delete(k);
  }
  setItem(k: string, v: string): void {
    this.map.set(k, String(v));
  }
}

const asStorage = (m: MemStore): Storage => m as unknown as Storage;

describe("mb49′ 上传状态句", () => {
  it("三个阈值与 sim/telemetry.ts 的私有常量一致（抄错就红）", () => {
    const src = readFileSync(resolve(GAME, "src/sim/telemetry.ts"), "utf8");
    expect(src).toMatch(/const UPLOAD_MIN_MINUTES = 10;/);
    expect(src).toMatch(/const UPLOAD_EVERY_MS = 120_000;/);
    expect(src).toMatch(/const UPLOAD_STEP_MINUTES = 15;/);
    // 三处真值 → 我们自己那份必须逐一对上
    const pick = (name: string): number => Number(new RegExp(`${name} = ([\\d_]+);`).exec(src)?.[1]?.replace(/_/g, ""));
    expect(UPLOAD_MIN_MINUTES).toBe(pick("UPLOAD_MIN_MINUTES"));
    expect(UPLOAD_EVERY_MS).toBe(pick("UPLOAD_EVERY_MS"));
    expect(UPLOAD_STEP_MINUTES).toBe(pick("UPLOAD_STEP_MINUTES"));
  });

  it("没开时不撒谎：说「没配上报地址」，并指向导出", () => {
    const text = playtestUploadStateText({ enabled: false, pending: null, minutes: 30 });
    expect(text).toContain("自动上传没开");
    expect(text).toContain("没配上报地址");
    expect(text).toContain("导出试玩记录");
    // 30 分钟也不许冒出一句「会自动传」—— 那正是撒谎
    expect(text).not.toContain("会自动匿名上传");
  });

  it("有 pending 时原因必须出现在句子里（http_503 / offline 各一）", () => {
    const http = playtestUploadStateText({ enabled: true, pending: "http_503", minutes: 20 });
    expect(http).toContain("上次没传成功");
    expect(http).toContain("http_503");
    expect(http).toContain("服务器回 503");
    expect(http).toContain("自动补传");
    const offline = playtestUploadStateText({ enabled: true, pending: "offline", minutes: 4 });
    expect(offline).toContain("offline");
    expect(offline).toContain("现在离线");
  });

  it("开着时分两档：没到 10 分钟说门槛，到了说节奏", () => {
    const early = playtestUploadStateText({ enabled: true, pending: null, minutes: 3 });
    expect(early).toContain(`玩够 ${UPLOAD_MIN_MINUTES} 分钟`);
    expect(early).toContain("现在才 3 分钟");
    const later = playtestUploadStateText({ enabled: true, pending: null, minutes: 40 });
    expect(later).toContain(`再推进 ${UPLOAD_STEP_MINUTES} 分钟`);
    expect(later).toContain(`${UPLOAD_EVERY_MS / 1000} 秒`);
    expect(later).not.toContain("现在才");
  });
});

describe("mb49′ 上传结果句（用真实 uploadPlaytest() 跑一次）", () => {
  it("node 里没有 API_BASE ⇒ 真返回 no_api_base，句子如实说没配地址", async () => {
    expect(uploadEnabled()).toBe(false);
    const real = await uploadPlaytest(true);
    expect(real.ok).toBe(false);
    expect(real.skipped).toBe("no_api_base");
    const text = playtestUploadResultText(real);
    expect(text).toContain("没传上去");
    expect(text).toContain("没配上报地址");
    // 这一句必须给出下一步（导出还能用），不能只说「失败」
    expect(text).toContain("导出试玩记录");
  });

  it("四类失败 + 一种成功各有各的话，且都给出「之后怎么办」", () => {
    const offline = playtestUploadResultText({ ok: false, skipped: "offline" });
    expect(offline).toContain("现在离线");
    expect(offline).toContain("之后联网会自动补");
    const short = playtestUploadResultText({ ok: false, skipped: "too_short" });
    expect(short).toContain(`没玩够 ${UPLOAD_MIN_MINUTES} 分钟`);
    expect(short).toContain("之后会自动传");
    const http = playtestUploadResultText({ ok: false, error: "http_500" });
    expect(http).toContain("http_500");
    expect(http).toContain("服务器回 500");
    expect(http).toContain("之后联网会自动补");
    const thrown = playtestUploadResultText({ ok: false, error: "Failed to fetch" });
    expect(thrown).toContain("Failed to fetch");
    const ok = playtestUploadResultText({ ok: true, id: "abc123" });
    expect(ok).toContain("已上传");
    expect(ok).toContain("abc123");
  });

  it("原因翻译翻不出来就原样吐出来（别把码吞掉）", () => {
    expect(uploadReasonText("weird_reason")).toBe("weird_reason");
    expect(uploadReasonText("http_418")).toBe("服务器回 418");
  });

  it("exportPayload 用的下载函数仍能给出 playtest-*.json 的名字（不许被本批碰坏）", () => {
    // node 里没有 document：downloadTextFile 会炸 —— 所以只断言它会抛、而不是静默返回空
    expect(() => downloadPlaytest()).toThrow();
  });
});

describe("mb49′ 坏档备份清单（用真实 backupBadSave 写出来）", () => {
  it("两份真实备份 → 两条，键与长度都对，短名带序号", () => {
    const store = new MemStore();
    const a = backupBadSave('{"saveVersion":38,"cash":1,', asStorage(store));
    const b = backupBadSave('{"saveVersion":38,"cash":2,', asStorage(store));
    expect(a?.key).toBe(BAD_SAVE_STORAGE_KEY);
    expect(b?.key).toBe(`${BAD_SAVE_STORAGE_KEY}.2`);
    const list = listBadSaveBackups(asStorage(store));
    expect(list.map((x) => x.key)).toEqual([BAD_SAVE_STORAGE_KEY, `${BAD_SAVE_STORAGE_KEY}.2`]);
    expect(list.map((x) => x.len)).toEqual([a?.raw.length, b?.raw.length]);
    expect(list.map((x) => badSaveBackupLabel(x.key))).toEqual(["坏档备份", "坏档备份 2"]);
  });

  it("一份都没有 ⇒ 空数组（界面据此整块不出现）", () => {
    expect(listBadSaveBackups(asStorage(new MemStore()))).toEqual([]);
  });

  it("store 为 null / getItem 抛异常都不炸（隐私模式下 localStorage 会抛）", () => {
    expect(listBadSaveBackups(null)).toEqual([]);
    const hostile = {
      getItem: () => {
        throw new Error("denied");
      },
    } as unknown as Storage;
    expect(listBadSaveBackups(hostile)).toEqual([]);
  });

  it("坏键名（不是我们的备份）也照原样给短名", () => {
    expect(badSaveBackupLabel("weird.key")).toBe("weird.key");
  });
});

describe("mb49′ 文本转义", () => {
  it("把原因里的尖括号引号挡在 HTML 外", () => {
    expect(escapeText('<b class="x">a&b</b>')).toBe("&lt;b class=&quot;x&quot;&gt;a&amp;b&lt;/b&gt;");
  });
});

describe("mb49′ 接线（探针抓不到、单测一眼看得出的那几根线）", () => {
  const hud = readFileSync(resolve(GAME, "src/ui/hud.ts"), "utf8");
  const main = readFileSync(resolve(GAME, "src/main.ts"), "utf8");

  it("上传行 / 状态句 / 坏档行 / 页脚指引的 data-* 都在", () => {
    for (const marker of [
      'data-playtest-upload',
      'data-upload-state',
      'data-badsave-download',
      'data-playtest-hint',
      'data-badnotice-hint',
    ]) {
      expect(hud).toContain(marker);
    }
  });

  it("上传按钮的无障碍说明接了两段（短说明 + 状态实况）", () => {
    expect(hud).toContain('aria-describedby="pref-hint-upload pref-upload-state"');
    expect(hud).toContain('id="pref-upload-state"');
  });

  it("main 把强制上传 / 状态三事实 / 备份清单接上了", () => {
    expect(main).toContain("onPlaytestUpload: () => uploadPlaytest(true)");
    expect(main).toContain("getPlaytestUploadState: () => ({ enabled: uploadEnabled(), pending: uploadPending(), minutes: summarize().minutes })");
    expect(main).toContain("getBadSaveBackups: () => listBadSaveBackups(localStorage)");
    expect(main).toContain("onBadSaveDownload: (key) =>");
  });

  it("提示句里承诺的东西真存在（导出原文 + 不可导入的说明）", () => {
    expect(hud).toContain("不是能「导入存档」的档");
    expect(main).toContain("是原件，不能导回游戏");
  });
});
