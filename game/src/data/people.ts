/**
 * 称呼表（批 MB26′，解 P980）。
 *
 * 病根：打烊单「约好的账」那一行的 `who` 是从 `state.events.queue` 里取的 ——
 * 事件表里有标题就用标题，有 `note` 就用 note，两样都没有时今天写的是「有人要来」。
 * 但凡哪天有人往队列里塞一条只有 id 的条目（存档迁移、手写测试、旧档残留），
 * `bookHintOf` 就会把 `npc_chen` / `fu_night_crowd` 这种**下划线 id** 原样印到玩家脸上。
 * 玩家看到的不是「隔壁陈姨」，是开发者的变量名。
 *
 * 所以这里立一张表 + 一个兜底：
 *   - 表里有 ⇒ 说人话（`npc_chen` → 隔壁陈姨）；
 *   - 表里没有但形状是 id ⇒ 说「一位熟客」，**绝不把 id 抛给玩家**；
 *   - 本来就是人话 ⇒ 一个字不改（幂等，老测试逐字比对的句子全部照旧）。
 *
 * 为什么判定要「形状 + 表」两条腿：`CUSTOMER_ARCHETYPES` 里的 id（`student` / `neighbor`）
 * 是**没有下划线**的纯 ASCII 单词，它们得翻；而 `VIP` 这种人话也长同一个形状，
 * 表里没有、又没有下划线，就原样放过去 —— 只靠「含下划线」会漏掉单字 id，
 * 只靠「纯 ASCII」会把人话误翻成「一位熟客」。
 */
import { CUSTOMER_ARCHETYPES } from "./customers";

/** 表里查不到的人一律叫这个 —— 宁可含糊，也不把 id 抛给玩家 */
export const PERSON_FALLBACK = "一位熟客";

/** 纯 ASCII 标识符形状：`npc_chen` / `fu_night_crowd` / `neighbor` 是，「夜市开档」「5 天后」不是 */
const ID_SHAPE = /^[A-Za-z][A-Za-z0-9_]*$/;

/**
 * 句子里夹着的 id token（批 MB27′，解 P991）。
 *
 * 只认**带下划线**的 ASCII 片段：`fu_night_crowd`、`npc_chen`。
 * 为什么要求至少一个下划线：`VIP` / `Boss` 这种纯单词可能是人话，误翻会把好句子改坏；
 * 而带下划线的写法在中文句子里不可能是人话，见到就是漏出来的变量名。
 */
const INLINE_ID = /[A-Za-z][A-Za-z0-9]*(?:_[A-Za-z0-9]+)+/g;

/** 顾客原型表里的 id → 名字（数据来自 `customers.ts`，这里不手抄一份） */
function archetypeNames(): Record<string, string> {
  const out: Record<string, string> = {};
  for (const c of CUSTOMER_ARCHETYPES) out[c.id] = c.name;
  return out;
}

/**
 * id → 称呼。
 *
 * `npc_chen` 这条来自 `docs/ACCEPTANCE.md` 里 P980 的判据原话
 * （「显示『隔壁陈姨』而不是 `npc_chen`」）；其余 24 条由 `CUSTOMER_ARCHETYPES` 派生。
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
 * - 空串 / null / undefined ⇒ `PERSON_FALLBACK`（今天写的是「有人要来」，一并换掉）
 * - 人话 ⇒ 原样返回
 * - 整串是 id 形状 ⇒ 查表，查不到给兜底
 * - **句子里夹着 id**（批 MB27′，解 P991）⇒ 逐个 token 查表翻掉；
 *   只要有一个 token 查不到，**整段**退回 `PERSON_FALLBACK`。
 *
 * 为什么「查不到就整段退回」而不是「只把那一个 token 换成一位熟客」：
 * `夜市开档（fu_night_crowd）` 换成 `夜市开档（一位熟客）` 读起来像两个人，
 * 玩家会更糊涂。整段退回至少诚实（「不知道是谁」），线索由打烊单那一行补
 * （「约好的账」本来就写着哪天，见 `dayNote.ts` 的 P994 注释）。
 */
export function personWords(who: string | null | undefined): string {
  const text = (who ?? "").trim();
  if (text === "") return PERSON_FALLBACK;
  if (ID_SHAPE.test(text)) return text.includes("_") || hasName(text) ? personName(text) : text;
  let missing = false;
  const out = text.replace(INLINE_ID, (tok) => {
    if (!hasName(tok)) {
      missing = true;
      return tok;
    }
    return PEOPLE_NAMES[tok] ?? PERSON_FALLBACK;
  });
  return missing ? PERSON_FALLBACK : out;
}
