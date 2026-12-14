/**
 * 三拍做粉（批 MB35′，B1）—— 表在这，判据在这，别在 sim 里硬写数字。
 *
 * 标准原文（《非物质文化遗产 南宁老友粉制作技艺》，ICS 67.020，2024-12-24）：
 *   煸干水分 → 爆炒 5–6 秒 → 立即加热汤 → 汤保温 80–100℃。
 *
 * 开罗那边的火候只有一张 `boiltime` 表（9 行 × 2 列，取证见
 * `REA/逆向/_逆向上游/TheRamenSensei/取证/_table_stats.md` 第 30 行）——
 * 一种面一个煮制秒数，没有「拍」。本作按地方标准拆成三拍，每拍一个数 + 三档。
 *
 * 三拍各自读什么数：
 *   ① 煸（blanch）火候条百分比 0–100：60–90 成功，<60 水气重，>90 焦
 *   ② 炒（stir）秒：5.0–6.0 成功，<5 没爆香，>6 焦苦
 *   ③ 煮（boil）汤温 ℃：80–100 成功，<80 汤不滚，>100 滚过了
 *
 * 判档一律**闭区间**：5.0 与 6.0 算成功、4.99 与 6.01 算失败（判据写死，有单测）。
 */

/** 三拍的 id，顺序就是做的顺序 */
export type BeatId = "blanch" | "stir" | "boil";

/**
 * 档位：2 = 到位（落在甜点里）/ 1 = 及格（在窗口里但不在甜点）/ 0 = 失败。
 * 存进存档的是这三档，**不是**原始读数 —— 读数会随帧率抖，档位不会。
 */
export type BeatGrade = 0 | 1 | 2;

/** 失败落在窗口的哪一侧：0 = 欠（读数偏低）/ 1 = 没失败 / 2 = 过（读数偏高） */
export type BeatSide = 0 | 1 | 2;

/**
 * 一锅的结论（批 MB35c，解 P1068）—— **三态、互斥、完备**。
 *
 * 旧写法是 good / miss 两格，其中 `miss` 把「及格但有拍没到位」与「有一拍 0 档」
 * 混成一格：30 天里 good 7 / miss 15，剩下 8 锅**哪个格子都没进**（既不 good 也不 miss）。
 * 于是界面说「替身会用也会犯错」，计数却答不出「那 8 锅算什么」。
 *
 * 现在三格：`good` 三拍全到位 / `pass` 都及格且没有 0 档 / `flunk` 至少一拍 0 档。
 */
export type BeatVerdict = "good" | "pass" | "flunk";

/** 三态的顺序（做表、计数、文案都按这个顺序，别在别处再写一份） */
export const BEAT_VERDICTS: readonly BeatVerdict[] = ["good", "pass", "flunk"];

/** 某一拍在哪个数上做、窗口多宽 */
export interface BeatBand {
  /** 窗口下限（含） */
  lo: number;
  /** 窗口上限（含） */
  hi: number;
  /** 甜点下限（含） */
  coreLo: number;
  /** 甜点上限（含） */
  coreHi: number;
  /** 读数单位：秒 / 摄氏度 / 百分比 */
  unit: "s" | "c" | "pct";
}

/** 一拍扣/加多少分：汤（味道）与面子（满意度）两维，其余两维不动 */
export interface BeatScore {
  soup: number;
  charm: number;
}

export interface BeatCfg {
  id: BeatId;
  /** 面板上的拍名 */
  name: string;
  /** 一句话说清这一拍在干什么（提示语用） */
  hint: string;
  band: BeatBand;
  /** 欠火候（读数 < lo）：标准里是「味降 1 档」 */
  missLow: BeatScore;
  /** 过火（读数 > hi）：标准里是「味降 2 档 / 镬 −2」 */
  missHigh: BeatScore;
  /** 落在窗口里但不在甜点 */
  pass: BeatScore;
  /** 落在甜点里 */
  good: BeatScore;
}

/**
 * 三拍的表。扣分刻意压在「几档」的量级上（味道满分 100）：
 * 三拍全失手最多 −13 汤 −12 面子，一锅不至于毁掉一天；但连着几天全失手，
 * 汤分从 75 掉到 62，评委的脸色就看得出来。
 *
 * 欠与过分开记（标准就是分开说的：欠了水气重只扣 1 档，焦了扣 2 档），
 * 所以存档里除了档位还要记「落在哪一侧」—— 见 `BeatResult.side`。
 */
export const BEATS: readonly BeatCfg[] = [
  {
    id: "blanch",
    name: "煸干水分",
    hint: "酸笋先下锅煸，水气收干才香",
    band: { lo: 60, hi: 90, coreLo: 68, coreHi: 82, unit: "pct" },
    missLow: { soup: -6, charm: -1 },
    missHigh: { soup: -6, charm: -4 },
    pass: { soup: -1, charm: 0 },
    good: { soup: 0, charm: 2 },
  },
  {
    id: "stir",
    name: "爆炒",
    hint: "蒜蓉豆豉下锅，五到六秒就得离火",
    band: { lo: 5, hi: 6, coreLo: 5.2, coreHi: 5.8, unit: "s" },
    missLow: { soup: -1, charm: -3 },
    missHigh: { soup: -3, charm: -6 },
    pass: { soup: 0, charm: 2 },
    good: { soup: 0, charm: 5 },
  },
  {
    id: "boil",
    name: "汤温",
    hint: "汤要滚着出锅，八十五到九十五最稳",
    band: { lo: 80, hi: 100, coreLo: 85, coreHi: 95, unit: "c" },
    missLow: { soup: -3, charm: 0 },
    missHigh: { soup: -2, charm: -2 },
    pass: { soup: -1, charm: 0 },
    good: { soup: 0, charm: 1 },
  },
];

/** 做的顺序（`BEATS` 的顺序就是做的顺序，别换） */
export const BEAT_ORDER: readonly BeatId[] = ["blanch", "stir", "boil"];

/** id → 配置。查不到退回第一拍（脏 id 不该把一锅判成满分） */
export function beatCfg(id: BeatId): BeatCfg {
  return BEATS.find((b) => b.id === id) ?? BEATS[0];
}

/**
 * 三拍合计的游戏内分钟数（默认 6 分钟，与 `STAGE_MINUTES` 三段合计 6.0 对齐）。
 * 这是**做一锅**的时间；摊到一碗见 `BEAT_BATCH_BOWLS`。
 */
export const BEAT_MINUTES = 6;
/** 一锅出几碗（6 分钟 / 6 碗 = 1 分钟一碗；灶台那 2.2 分钟是另一步，别混） */
export const BEAT_BATCH_BOWLS = 6;

/** 每碗摊到多少分钟 —— `stageMinutes()` 只加这一个数（单出口） */
export function beatMinutesPerBowl(): number {
  return BEAT_MINUTES / BEAT_BATCH_BOWLS;
}

/** 一轮三拍总共几分钟 —— 与外层那个 `beatMinutes(state)`（是否做过粉）不是一件事 */
export function beatRoundMinutes(): number {
  return BEAT_MINUTES;
}

/**
 * 判档。**闭区间**：等于窗口边界算及格，甜点是窗口里再窄的一段。
 * 读数不是有限数时一律按「欠」算 —— 宁可口重也别让一锅静默满分。
 */
export function beatGrade(id: BeatId, value: number): BeatGrade {
  const cfg = beatCfg(id);
  const v = Number.isFinite(value) ? value : Number.NEGATIVE_INFINITY;
  if (v < cfg.band.lo) return 0;
  if (v > cfg.band.hi) return 0;
  if (v >= cfg.band.coreLo && v <= cfg.band.coreHi) return 2;
  return 1;
}

/** 落在窗口的哪一侧：0 欠 / 1 正 / 2 过 */
export function beatSide(id: BeatId, value: number): BeatSide {
  const cfg = beatCfg(id);
  const v = Number.isFinite(value) ? value : Number.NEGATIVE_INFINITY;
  if (v < cfg.band.lo) return 0;
  if (v > cfg.band.hi) return 2;
  return 1;
}

/** 一拍扣多少分（档位 + 哪一侧一起查表） */
export function beatScoreOf(id: BeatId, grade: BeatGrade, side: BeatSide = 1): BeatScore {
  const cfg = beatCfg(id);
  if (grade === 2) return cfg.good;
  if (grade === 1) return cfg.pass;
  return side === 2 ? cfg.missHigh : cfg.missLow;
}

/** 拍名（面板/提示语） */
export function beatName(id: BeatId): string {
  return beatCfg(id).name;
}

/** 三个档位是不是 0/1/2 的整数 */
export function isBeatGrade(v: unknown): v is BeatGrade {
  return v === 0 || v === 1 || v === 2;
}

/** 读数 → 档位（`beatGrade` 的别名，写法统一用这个读起来顺） */
export function gradeOf(id: BeatId, value: number): BeatGrade {
  return beatGrade(id, value);
}

/** 档位 → 一句话（日结单/文档共用，别在界面里各写一套） */
export function beatGradeText(id: BeatId, grade: BeatGrade, side: BeatSide = 1): string {
  const cfg = beatCfg(id);
  if (grade === 2) return `${cfg.name}到位`;
  if (grade === 1) return `${cfg.name}及格`;
  return side === 0 ? `${cfg.name}欠火候` : `${cfg.name}过火`;
}

/** 窗口 → 一句人话（提示语与文档共用） */
export function beatWindowText(id: BeatId): string {
  const cfg = beatCfg(id);
  const u = cfg.band.unit === "s" ? " 秒" : cfg.band.unit === "c" ? "℃" : "%";
  return `${cfg.band.lo}–${cfg.band.hi}${u}`;
}

/**
 * 三拍的结果 —— 进 `scoreOf()` 的那三个输入位。
 *
 * `side` 记「失败落在哪一侧」：标准里欠火候与过火扣得不一样（1 档 vs 2 档），
 * 只存 0/1/2 会把这两种失败抹成同一个数，所以**多记一格**。
 * 老档/手改档缺这一格时按「欠」处理（保守，扣得轻，不会平白多扣玩家）。
 *
 * `atDay` 是最后做这一锅的绝对日（日结单上说「今天这锅怎么做的」）。
 */
export interface BeatResult {
  blanch: BeatGrade;
  stir: BeatGrade;
  boil: BeatGrade;
  /** 可选：失败落在哪一侧。缺省 = 全按「欠」 */
  side?: Record<BeatId, BeatSide>;
  /** 最后做这一锅的绝对日 */
  atDay: number;
}

/** 三拍合起来扣多少（`scoreOf` 只调这一个函数，别在别处再累加） */
export function beatDeltas(beat: BeatResult | null | undefined): BeatScore {
  if (!beat) return { soup: 0, charm: 0 };
  let soup = 0;
  let charm = 0;
  for (const id of BEAT_ORDER) {
    const d = beatScoreOf(id, beat[id], beat.side?.[id] ?? 1);
    soup += d.soup;
    charm += d.charm;
  }
  return { soup, charm };
}

/** 三拍是不是全到位（文档/探针要一句「这锅成了没有」） */
export function beatAllGood(beat: BeatResult | null | undefined): boolean {
  if (!beat) return false;
  return beat.blanch === 2 && beat.stir === 2 && beat.boil === 2;
}

/**
 * 一锅 → 三态（**唯一判口**）。`withBeat` 落计数走它，探针与单测也走它。
 *
 * 参数收 `BeatResult`（非空）：没做过的一锅不该进计数，所以这里**没有 null 分支** ——
 * 少了这条分支，`beatStats` 就永远不可能被「没做过」悄悄 +1。
 */
export function beatVerdict(beat: BeatResult): BeatVerdict {
  if (beatAllGood(beat)) return "good";
  return BEAT_ORDER.some((id) => beat[id] === 0) ? "flunk" : "pass";
}

/**
 * 空计数。类型是 `Record<BeatVerdict, number>`：**新开一格不写计数，`tsc` 当场红**
 * （P1068 判据③，坏样本见 `tools/mb35c.test.ts` 与探针 `c_tsc_catches_missing_branch`）。
 */
export function emptyBeatStats(): Record<BeatVerdict, number> {
  return { good: 0, pass: 0, flunk: 0 };
}

/**
 * 替身今天要不要下锅（批 MB35c，P1063 的决策口，纯函数，替身与单测共用）。
 *
 * 判据是**边际收益**，不是「必须用」：
 *   - 净和为负的手（煸过火+炒焦 = −18）**永远不做** —— 味和面子都掉，没有任何理由；
 *   - 净和为正的手（全到位 +8、煸欠 +2）做；
 *   - 净和为零的手（全及格 0）看灶位：灶位不是卡点 ⇒ 分钟不要钱，做；
 *     灶位就是卡点 ⇒ 这 1 分钟/碗在抢出碗，白花的就不花。
 *
 * `gain` 传 `beatDeltas(judgeBeat(standinBeatPlan(day), day))` —— 即「这一手下去
 * 味与面子一共涨多少」。
 *
 * **为什么净和为零的那手不一律跳**：跳过它是「更聪明」的，但那样替身永远走不到
 * `pass` 这一档 —— 三档里有一档在替身身上是死的，探针 `h_standin_uses_it` 就只能
 * 证明两档（批 MB35c 首跑实测：灶位从不是卡点、零和那手白做也不亏味，四种子逐位不变）。
 * 所以留一个显式分叉：**灶紧才跳零和那手**，这样「三档都走到」与「替身会算账」同时成立。
 */
export function beatWorthDoing(stoveBound: boolean, gain: BeatScore): boolean {
  const net = gain.soup + gain.charm;
  if (net < 0) return false;
  return net > 0 || !stoveBound;
}

/**
 * 三拍合起来的一句人话（批 MB35b）：面板的结论行与出锅提示**共用这一处**。
 *
 * 界面那边只许调这个（或 `beatGradeText` / `beatLines`），不许在 `.ts` 里再写一套
 * 「炒过了 xx 秒」的说法 —— 说法一分散，试玩报告与界面就会各说各的（P1058 的口径）。
 */
export function beatVerdictText(beat: BeatResult | null | undefined): string {
  if (!beat) return "这一锅还没做：煸干水分 → 起锅 → 加汤，三下做完才出锅。";
  const words = BEAT_ORDER.map((id) => beatGradeText(id, beat[id], beat.side?.[id] ?? 1)).join("，");
  return `这一锅（第 ${beat.atDay} 天）：${words}。`;
}
