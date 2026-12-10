/** 日历换算。单独抽出来，避免 sim 模块互相 import 造成环。 */
export const DAYS_PER_MONTH = 30;
export const MONTHS_PER_YEAR = 12;

/** 从开档算起的绝对天数（0 起） */
export function dayIndex(month: number, day: number): number {
  return month * DAYS_PER_MONTH + (day - 1);
}

// ─────────────────────────── 竞赛日历 ───────────────────────────

/**
 * 开罗原文 `help.txt`：「Contests are held in **June and December** each year.
 * You can choose the contest you want to participate in from 3 different types.」
 *
 * 换算到我们 36 个月（month 0-35）＝ 每年 6 月与 12 月各一场，共 **6 场**：
 *   month = 5, 11, 17, 23, 29, 35
 *
 * 这是 P24（第 3 个月起没有决策点）的第一根骨头：一年只有两次上场机会，
 * 于是「这个月练员工、下个月攒钱、比赛前调价」才成为要算的事。
 */
export const CONTEST_MONTHS_OF_YEAR: readonly number[] = [6, 12] as const;

/** 该月是不是比赛月（month 0-35） */
export function isContestMonth(month: number): boolean {
  return CONTEST_MONTHS_OF_YEAR.includes((month % MONTHS_PER_YEAR) + 1);
}

/** 距离下一场还有几个月（0 = 就是这个月） */
export function monthsToContest(month: number): number {
  for (let i = 0; i < MONTHS_PER_YEAR; i++) {
    if (isContestMonth(month + i)) return i;
  }
  return MONTHS_PER_YEAR;
}

/** 第几届比赛（0 起），非比赛月返回上一届的序号 + 1 表示「还没到」 */
export function contestRoundOf(month: number): number {
  let round = 0;
  for (let m = 0; m <= month; m++) {
    if (isContestMonth(m)) round += 1;
  }
  return isContestMonth(month) ? round - 1 : round;
}

// ─────────────────────────── 绝对日反算（批 MB25′，解 P973） ───────────────────────────

/**
 * 绝对日 → { 第几年（1 起）/ 月（1–12）/ 日（1–30） }；与 `dayIndex` 互逆。
 *
 * 口径与账本月度行一致：`month0 = floor(index / 30)`，`year = floor(month0 / 12) + 1`、
 * `month = (month0 % 12) + 1`。对 0 ≤ month ≤ 35、1 ≤ day ≤ 30 全域成立
 * （`src/sim/calendar.test.ts` 逐组钉 1080 组）。
 *
 * 脏存档不抛异常：非有限数按 0 算；负数按一整年（360 天）折回，保证 year ≥ 1、
 * month 1–12、day 1–30；正的超界值照自然延伸（反算只用于显示）。
 */
export interface CalendarDay {
  /** 折回后的绝对日（0 起）；正常输入时等于传入的 absDay */
  index: number;
  /** 第几年（1 起） */
  year: number;
  /** 月（1–12） */
  month: number;
  /** 日（1–30） */
  day: number;
}

export function dayParts(absDay: number): CalendarDay {
  const raw = Number.isFinite(absDay) ? Math.floor(absDay) : 0;
  const span = DAYS_PER_MONTH * MONTHS_PER_YEAR;
  const index = raw < 0 ? ((raw % span) + span) % span : raw;
  const month0 = Math.floor(index / DAYS_PER_MONTH);
  return {
    index,
    year: Math.floor(month0 / MONTHS_PER_YEAR) + 1,
    month: (month0 % MONTHS_PER_YEAR) + 1,
    day: (index % DAYS_PER_MONTH) + 1,
  };
}
