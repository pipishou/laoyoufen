/**
 * 称呼表（批 MB26′，解 P980）的单测。
 *
 * 判据来自 `docs/ACCEPTANCE.md`：界面上不出现 `npc_*` / `fu_*` / 任何下划线 id，
 * 显示「隔壁陈姨」这类称呼；查不到时说「一位熟客」，不许把 id 抛给玩家。
 */
import { describe, expect, it } from "vitest";
import { CUSTOMER_ARCHETYPES } from "./customers";
import { PEOPLE_NAMES, PERSON_FALLBACK, personName, personWords } from "./people";

describe("people：称呼表（批 MB26′，解 P980）", () => {
  it("ACCEPTANCE 判据里的 npc_chen 翻成「隔壁陈姨」", () => {
    expect(personName("npc_chen")).toBe("隔壁陈姨");
    expect(personWords("npc_chen")).toBe("隔壁陈姨");
  });

  it("仓里已有的顾客原型 id 都有人味名字（数据派生，不手抄）", () => {
    for (const c of CUSTOMER_ARCHETYPES) {
      expect(personName(c.id)).toBe(c.name);
      expect(personWords(c.id)).toBe(c.name);
    }
  });

  it("表里没有一个值是 id 形状（每个值都是带汉字的人话）", () => {
    for (const [id, name] of Object.entries(PEOPLE_NAMES)) {
      expect(name, id).not.toMatch(/_/);
      expect(name, id).toMatch(/[\u4e00-\u9fff]/);
    }
  });

  it("查不到 ⇒ 兜底「一位熟客」，不把 id 抛给玩家", () => {
    expect(personName("npc_nobody")).toBe(PERSON_FALLBACK);
    expect(personName("fu_night_crowd")).toBe(PERSON_FALLBACK);
    expect(personName("")).toBe(PERSON_FALLBACK);
    expect(personName(null)).toBe(PERSON_FALLBACK);
    expect(personName(undefined)).toBe(PERSON_FALLBACK);
  });

  it("原型表自身不被污染：Object.prototype 上的键不会被当成称呼", () => {
    expect(personName("constructor")).toBe(PERSON_FALLBACK);
    expect(personName("toString")).toBe(PERSON_FALLBACK);
  });

  it("personWords：人话原样通过（幂等，老测试逐字比对的句子一个字不动）", () => {
    for (const human of ["夜市开档", "稿子发出来了", "老同学又来了", "香料账来了", "后续 12", "甲", "他说过几天来"]) {
      expect(personWords(human)).toBe(human);
    }
    expect(personWords("  夜市开档  ")).toBe("夜市开档");
  });

  it("personWords：空 / null / undefined ⇒ 兜底", () => {
    expect(personWords("")).toBe(PERSON_FALLBACK);
    expect(personWords("   ")).toBe(PERSON_FALLBACK);
    expect(personWords(null)).toBe(PERSON_FALLBACK);
    expect(personWords(undefined)).toBe(PERSON_FALLBACK);
  });

  it("personWords：任何输入的输出都不含下划线 id", () => {
    for (const raw of ["npc_chen", "npc_nobody", "fu_night_crowd", "neighbor", "", "  ", "夜市开档"]) {
      expect(personWords(raw)).not.toMatch(/[A-Za-z]+_[A-Za-z0-9_]+/);
    }
  });

  it("personWords：表里没有的纯 ASCII 单字不乱翻（那可能是人话）", () => {
    expect(personWords("VIP")).toBe("VIP");
    expect(personWords("Boss")).toBe("Boss");
  });
});
