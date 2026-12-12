/**
 * 批 MB28′（解 P1001）：把**旧实现真的跑一遍**，让同一套断言在它身上变红。
 *
 * 病根：批 MB27′ 的「判别力」用例是**源码字符串断言**（「旧实现里没有 INLINE_ID 那一段」）——
 * 它只能证明文字变了，不能证明旧实现跑起来真的会把 `npc_chen` 印到玩家脸上。
 * 这里补的是真执行：把旧版 `people.ts` 原文当夹具，用仓库里那支 `tsc` 真编成
 * CommonJS，再在 `new Function` 里取 `exports` 跑。
 *
 * 为什么不用 esbuild：这台机器没装（`game/node_modules/esbuild` 与根 `node_modules/esbuild`
 * 都是 False），装它会改 `package.json` / 锁文件 —— 本批明令不许。`typescript` 已经在
 * `game/node_modules` 里（7.0.2 原生版，旧的 `transpileModule` API 已不存在），
 * 于是用它的 `bin/tsc` 真编译 —— **判据一点没降**：真编译器、真 emit、真执行。
 *
 * 夹具来源：`git show ef2f2f5~1:game/src/data/people.ts`（68 行，P991 修复之前那一版，逐字）。
 * 探针 `tools/gate/mb28_old_probe.py` 的 `a_fixture_is_old` 会拿它跟 `git show` 的输出逐字比对，
 * 防止有人改了夹具让它「变红得更容易」。
 */
import { describe, expect, it } from "vitest";
import { execFileSync } from "node:child_process";
import { existsSync, mkdirSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { CUSTOMER_ARCHETYPES } from "../src/data/customers";
import { PEOPLE_NAMES, PERSON_FALLBACK, personName, personWords } from "../src/data/people";

/** 旧版 `people.ts` 原文（逐字取自 `git show ef2f2f5~1:game/src/data/people.ts`） */
export const OLD_PEOPLE_SRC = String.raw`/**
 * 称呼表（批 MB26′，解 P980）。
 *
 * 病根：打烊单「约好的账」那一行的 \`who\` 是从 \`state.events.queue\` 里取的 ——
 * 事件表里有标题就用标题，有 \`note\` 就用 note，两样都没有时今天写的是「有人要来」。
 * 但凡哪天有人往队列里塞一条只有 id 的条目（存档迁移、手写测试、旧档残留），
 * \`bookHintOf\` 就会把 \`npc_chen\` / \`fu_night_crowd\` 这种**下划线 id** 原样印到玩家脸上。
 * 玩家看到的不是「隔壁陈姨」，是开发者的变量名。
 *
 * 所以这里立一张表 + 一个兜底：
 *   - 表里有 ⇒ 说人话（\`npc_chen\` → 隔壁陈姨）；
 *   - 表里没有但形状是 id ⇒ 说「一位熟客」，**绝不把 id 抛给玩家**；
 *   - 本来就是人话 ⇒ 一个字不改（幂等，老测试逐字比对的句子全部照旧）。
 *
 * 为什么判定要「形状 + 表」两条腿：\`CUSTOMER_ARCHETYPES\` 里的 id（\`student\` / \`neighbor\`）
 * 是**没有下划线**的纯 ASCII 单词，它们得翻；而 \`VIP\` 这种人话也长同一个形状，
 * 表里没有、又没有下划线，就原样放过去 —— 只靠「含下划线」会漏掉单字 id，
 * 只靠「纯 ASCII」会把人话误翻成「一位熟客」。
 */
import { CUSTOMER_ARCHETYPES } from "./customers";

/** 表里查不到的人一律叫这个 —— 宁可含糊，也不把 id 抛给玩家 */
export const PERSON_FALLBACK = "一位熟客";

/** 纯 ASCII 标识符形状：\`npc_chen\` / \`fu_night_crowd\` / \`neighbor\` 是，「夜市开档」「5 天后」不是 */
const ID_SHAPE = /^[A-Za-z][A-Za-z0-9_]*$/;

/** 顾客原型表里的 id → 名字（数据来自 \`customers.ts\`，这里不手抄一份） */
function archetypeNames(): Record<string, string> {
  const out: Record<string, string> = {};
  for (const c of CUSTOMER_ARCHETYPES) out[c.id] = c.name;
  return out;
}

/**
 * id → 称呼。
 *
 * \`npc_chen\` 这条来自 \`docs/ACCEPTANCE.md\` 里 P980 的判据原话
 * （「显示『隔壁陈姨』而不是 \`npc_chen\`」）；其余 24 条由 \`CUSTOMER_ARCHETYPES\` 派生。
 */
export const PEOPLE_NAMES: Readonly<Record<string, string>> = Object.freeze({
  npc_chen: "隔壁陈姨",
  ...archetypeNames(),
});

function hasName(key: string): boolean {
  return Object.prototype.hasOwnProperty.call(PEOPLE_NAMES, key);
}

/** 按 id 查称呼；查不到给兜底，不给 id */
export function personName(id: string | null | undefined): string {
  const key = (id ?? "").trim();
  return hasName(key) ? (PEOPLE_NAMES[key] ?? PERSON_FALLBACK) : PERSON_FALLBACK;
}

/**
 * 把「谁要来」这句话洗成人话（幂等）。
 *
 * - 空串 / null / undefined ⇒ \`PERSON_FALLBACK\`（今天写的是「有人要来」，一并换掉）
 * - 人话 ⇒ 原样返回
 * - id 形状 ⇒ 查表，查不到给兜底
 */
export function personWords(who: string | null | undefined): string {
  const text = (who ?? "").trim();
  if (text === "") return PERSON_FALLBACK;
  if (!ID_SHAPE.test(text)) return text;
  return text.includes("_") || hasName(text) ? personName(text) : text;
}
`;

/** 打烊单上不许出现的形状：带下划线的 ASCII 片段（判据原话「不出现 `_[a-z]` 形状的下划线 id」） */
const ID_LEAK = /[A-Za-z][A-Za-z0-9]*_[A-Za-z0-9_]+/;

/** 旧实现编出来的模块形状（只用到这两个出口 + 表） */
interface PersonModule {
  PERSON_FALLBACK: string;
  PEOPLE_NAMES: Readonly<Record<string, string>>;
  personName: (id: string | null | undefined) => string;
  personWords: (who: string | null | undefined) => string;
}

/**
 * 用**仓库里装着的那支 TypeScript 编译器**把旧源码真编成 JS。
 *
 * 为什么不是 `ts.transpileModule`：这台机器的 `typescript` 是 **7.0.2 原生版**，
 * 包根 `exports["."]` 只指向 `lib/version.cjs`（只有 `version`），`dist/` 里连
 * `transpileModule` 这个名字都不存在 —— 老的那个单文件编译 API 在 TS7 上没有了。
 * 拿 `node bin/tsc` 走一遍真编译反而更强：真编译器、真 emit、真 CommonJS 产物，
 * 而且不加任何依赖（`esbuild` 在这台机器上没装）。
 */
const TSC_BIN = join(process.cwd(), "node_modules", "typescript", "bin", "tsc");
const BUILD_DIR = join(process.cwd(), ".tmp_mb28_old");

function compileOldPeopleSrc(): string {
  mkdirSync(BUILD_DIR, { recursive: true });
  const entry = join(BUILD_DIR, "people.ts");
  writeFileSync(entry, OLD_PEOPLE_SRC, "utf8");
  let log = "";
  try {
    // 旧源码 import "./customers" 在独立目录里解析不到 —— tsc 会报 TS2307 但仍照常 emit，
    // 所以这里只收日志、不按退出码判成败，成败看产物在不在。
    execFileSync(process.execPath, [
      TSC_BIN, "--ignoreConfig", "--target", "es2020", "--module", "commonjs",
      "--skipLibCheck", "--outDir", BUILD_DIR, entry,
    ], { encoding: "utf8", stdio: ["ignore", "pipe", "pipe"] });
  } catch (err) {
    const e = err as { stdout?: string; stderr?: string };
    log = String(e.stdout ?? "") + String(e.stderr ?? "");
  }
  const outFile = join(BUILD_DIR, "people.js");
  if (!existsSync(outFile)) {
    throw new Error("tsc 没产出 people.js；日志：" + log.slice(0, 800));
  }
  const js = readFileSync(outFile, "utf8");
  // 产物是中间件，不留在工作树里（.tmp_* 本来也被 gitignore，这里再收一道）
  rmSync(BUILD_DIR, { recursive: true, force: true });
  return js;
}

let cachedOld: PersonModule | null = null;

/**
 * 真执行旧实现：tsc 编译 ⇒ CommonJS 文本 ⇒ new Function。
 *
 * `require` 桩只服务旧源码里那一句 `import { CUSTOMER_ARCHETYPES } from "./customers"`，
 * 返回的正是新实现用的**同一份** `CUSTOMER_ARCHETYPES` —— 两版拿同样的数据、同样的输入，
 * 比出来的差别才只可能来自代码。
 */
export function loadOldPeople(): PersonModule {
  if (cachedOld) return cachedOld;
  const js = compileOldPeopleSrc();
  const mod = { exports: {} as Record<string, unknown> };
  const requireStub = (spec: string) => {
    if (spec === "./customers") return { CUSTOMER_ARCHETYPES };
    throw new Error("旧实现不该 import 别的东西：" + spec);
  };
  // eslint-disable-next-line no-new-func —— 就是要执行一段编译产物
  const factory = new Function("exports", "require", "module", js + "\nreturn module.exports;");
  const exportsObj = factory(mod.exports, requireStub, mod) as Record<string, unknown>;
  cachedOld = exportsObj as unknown as PersonModule;
  return cachedOld;
}

/**
 * 同一套断言用的用例表。
 *
 * `mustChange` = 这条「旧实现必须红」：旧版只认整串 id，句子里夹 id 就原样返回。
 * 三条`mustChange: false` 是 P980 已经做对的老口径 —— 留着是为了证明**新实现没把老行为改坏**，
 * 同时让「旧实现只在句中那一类上红」成为读数，而不是一句感觉。
 */
const CASES: { input: string; expected: string; mustChange: boolean; why: string }[] = [
  { input: "明天 npc_chen 来", expected: "明天 隔壁陈姨 来", mustChange: true, why: "句中已知 id" },
  { input: "夜市开档（fu_night_crowd）", expected: PERSON_FALLBACK, mustChange: true, why: "句中未知 id（整段退回）" },
  { input: "谈谈 fu_night_crowd 的事", expected: PERSON_FALLBACK, mustChange: true, why: "未知 id 夹在句子中间" },
  { input: "明天 npc_chen 来找你聊两句", expected: "明天 隔壁陈姨 来找你聊两句", mustChange: true, why: "长句 + 已知 id" },
  { input: "npc_chen", expected: "隔壁陈姨", mustChange: false, why: "整串已知 id（P980 已对）" },
  { input: "fu_night_crowd", expected: PERSON_FALLBACK, mustChange: false, why: "整串未知 id（P980 已对）" },
  { input: "夜市开档", expected: "夜市开档", mustChange: false, why: "本来就是人话" },
  { input: "VIP 来了", expected: "VIP 来了", mustChange: false, why: "人话里的 ASCII 单词，不误翻" },
];

describe("批 MB28′：同一套断言跑两遍", () => {
  it("夹具是真的旧版：没有 INLINE_ID、只有整串查表（68 行原文）", () => {
    expect(OLD_PEOPLE_SRC).not.toContain("INLINE_ID");
    expect(OLD_PEOPLE_SRC).toContain("if (!ID_SHAPE.test(text)) return text;");
    // git show 出来是 68 行（PowerShell 的 Measure-Object -Line 数成 61，是它把空行折叠了）
    expect(OLD_PEOPLE_SRC.trimEnd().split(/\r?\n/)).toHaveLength(68);
  });

  it("旧实现真被执行起来了（拿到的不是源码字符串）", () => {
    const old = loadOldPeople();
    expect(typeof old.personWords).toBe("function");
    // 同一个桩、同一份数据 ⇒ 两版的名字表逐字相同
    expect(old.PEOPLE_NAMES).toEqual(PEOPLE_NAMES);
    expect(old.PERSON_FALLBACK).toBe(PERSON_FALLBACK);
  });

  it.each(CASES)("新实现：$input ⇒ 不留 id（$why）", ({ input, expected }) => {
    const out = personWords(input);
    expect(out).toBe(expected);
    expect(out).not.toMatch(ID_LEAK);
  });

  it("旧实现：同一套断言逐条判红（mustChange）或逐字相同（老口径）", () => {
    const old = loadOldPeople();
    const report: string[] = [];
    for (const c of CASES) {
      const out = old.personWords(c.input);
      report.push(`${c.mustChange ? "RED " : "same"} ${JSON.stringify(c.input)} ⇒ ${JSON.stringify(out)}`);
      if (c.mustChange) {
        // 判据原样搬过来：这一条在新实现上是绿的，在旧实现上必须红
        expect(out, c.input).not.toBe(c.expected);
        // 红的原因要说得出：旧版把 id 原样印出来了
        expect(out, c.input).toMatch(ID_LEAK);
      } else {
        expect(out, c.input).toBe(c.expected);
      }
    }
    console.log("旧实现读数：\n" + report.join("\n"));
  });

  it("幂等：新旧两版各跑两遍都一样", () => {
    const old = loadOldPeople();
    for (const c of CASES) {
      expect(personWords(personWords(c.input))).toBe(personWords(c.input));
      expect(old.personWords(old.personWords(c.input))).toBe(old.personWords(c.input));
    }
  });

  it("空值口径没被带偏：新旧都给兜底", () => {
    const old = loadOldPeople();
    for (const v of ["", "   ", null, undefined]) {
      expect(personName(v)).toBe(PERSON_FALLBACK);
      expect(personWords(v)).toBe(PERSON_FALLBACK);
      expect(old.personWords(v)).toBe(PERSON_FALLBACK);
    }
  });
});
