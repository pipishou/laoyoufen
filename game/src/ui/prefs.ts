/**
 * 设置（批 G′，批 GC′ 校正过对开罗的描述）：照开罗的设置做本土化选择。
 *
 * 开罗设置的真身在 `取证\textassets\xls_out\English.lproj__text.txt` **第 281–303 行**，
 * 一共六项，逐项抄在下面（行号是取证文件里的行号）：
 * - 画質 Graphics：高/中/低（281 / 286-288）
 * - ｽﾋﾟｰﾄﾞ Perf.：普通/高速（282 / 289-290）—— 说明句在 296-297：
 *   「速度優先にすると一部の演出や表示が削除されます」（选性能优先会**删掉一部分演出与显示**），
 *   而且 299 行写着「ｹﾞｰﾑをｸﾘｱすると変更できます」（**通关之后才能改**）
 * - BGM：ON/OFF（283 / 291-292）
 * - 効果音 SFX：ON/OFF（284 / 291-292）
 * - 音量：说明句在 300-301（没有档位文字，只有「调整游戏中音量」）
 * - 画面回転 Rotation：自動/固定（285 / 293-294）
 *
 * **批 GC′ 更正**：这里原来写着「开罗有七项，含中断续玩」—— 那是错的。取证里**没有**「中断续玩」
 * 这一项，续玩是存档功能（`AppData` 的 `RSSYS_AUTO1/2`），不是设置项。
 *
 * 本作是固定 2D 像素画面，没有画质/旋转的对应物，所以做六项：
 * 1. 音乐开/关（`bgm.ts` 的循环曲子，玩家常在后期关掉）
 * 2. 音效开/关（出碗、进账的短音）
 * 3. 音量三档（低/中/高 —— 手机媒体音量之外还要一档，开罗也只给三档的心思）
 * 4. 高对比（像素风的老读者在亮屏下看不清 `--wood` 与 `--sand` 的差别）
 * 5. 大字（HUD 那三行关键数字放大，不改整站字号 —— 铺开会动版式）
 * 6. 省电（批 GC′）：把「一直在动的循环装饰」关掉 —— 这是开罗 `Perf.` 那一档的本土化。
 *    开罗的代价是「删掉一部分演出与显示」，我们这一档**只删循环动效**（呼吸描边、灶台脉冲、
 *    热潮条呼吸、店里小人的上下浮动），不删信息、不改布局；帧动画与一次性反馈照旧。
 *    默认值跟系统 `prefers-reduced-motion` 走（前庭功能敏感的人开机就不晃）。
 *
 * 存 `localStorage`，不进存档：换设备就该重新选，且不占 `SAVE_VERSION`。
 */

import { setBgmOn, setSfxOn, setVolume, isBgmOn, isSfxOn } from "../audio/engine";
import { startBgm, stopBgm } from "../audio/bgm";

export type VolumeStep = "low" | "mid" | "high";

/**
 * 省电的三态（批 HB′，解 P652）。
 *
 * `auto` = 跟系统走（`prefers-reduced-motion`）；`on` / `off` = 玩家显式选的。
 *
 * 为什么要有第三档：批 GC′ 那一版 `lean` 是布尔，默认值直接取系统的
 * `prefers-reduced-motion` —— 一个从来不改系统设置的人打开面板看到「省电 关」，
 * 会以为这是我们推荐的默认，而不是「你系统没开减弱动效」。三态把这件事说出来：
 * 行尾写「跟系统（现在：关）」，玩家一眼知道默认是从哪来的。
 *
 * 开罗那边对应的是 `Perf.`（普通/高速），**没有**这一档 —— 这一档是我们加的，
 * 理由是「系统级减弱动效」是 iOS/Android 都有的无障碍开关，重复问一次玩家很烦。
 */
export type LeanPref = "auto" | "on" | "off";

/** 三态的循环顺序：跟系统 → 开 → 关 → 跟系统（点一下走一格） */
export const LEAN_ORDER: readonly LeanPref[] = ["auto", "on", "off"];

export interface Prefs {
  music: boolean;
  sfx: boolean;
  volume: VolumeStep;
  contrast: boolean;
  bigText: boolean;
  /**
   * 省电：关掉「一直在动的循环装饰」（批 GC′）。
   *
   * 只关六处循环动画（当前步骤的呼吸描边、现炒按钮的呼吸、灶台步骤的脉冲、热潮条的呼吸、
   * 店里两个小人的上下浮动），**不删信息、不改布局**；帧动画（`astep`）与一次性反馈
   * （`toastin/toastout`、`perkpop`、`bump`、`knock`）一律不动 —— 那些关掉会让动作变成静止帧、
   * 或者让浮层停在屏幕上不消失。
   *
   * 默认值跟系统 `prefers-reduced-motion`（见 `defaultPrefs`）：前庭功能敏感的人开机就不晃。
   *
   * 批 HB′：改成三态（`auto` / `on` / `off`）。默认是 `auto`，**不是**把系统的值抄进来 ——
   * 抄进来之后玩家就分不清「这是系统的意思」还是「这是游戏推荐的意思」。
   */
  lean: LeanPref;
  /**
   * 打烊单那几行是不是展开着（批 AH′，解 P412）。
   * 这不是开罗的东西 —— 是玩家自己点开的习惯，关掉游戏再回来该还开着。
   * 存这里而不是存进存档：它也属于「这台机器上的习惯」，不跟档走、不占 `SAVE_VERSION`。
   */
  whyOpen: boolean;
}

export const PREFS_KEY = "laoyou.prefs.v1";

/** 三档音量对应的总线增益（`engine.applyGain` 还会再乘 0.5） */
export const VOLUME_GAIN: Readonly<Record<VolumeStep, number>> = {
  low: 0.3,
  mid: 0.55,
  high: 0.85,
};

export const VOLUME_WORDS: Readonly<Record<VolumeStep, string>> = {
  low: "低",
  mid: "中",
  high: "高",
};

const VOLUME_ORDER: readonly VolumeStep[] = ["low", "mid", "high"];

/**
 * 系统是不是要求「少动效」。
 *
 * 批 GC′ 的默认值来源：开罗的 `Perf.` 档是给「机器吃力」的人开的，本作是像素画面不吃 GPU，
 * 但**前庭功能敏感的人**确实会被无限循环的呼吸/跳动搞难受。系统的 `prefers-reduced-motion`
 * 就是这种人已经表达过的偏好，开机直接沿用，他不用自己找开关。
 *
 * 单测跑在 node 里没有 `matchMedia`，所以这里必须 guard（否则 `defaultPrefs()` 一调就抛）。
 */
export function systemPrefersLessMotion(): boolean {
  try {
    if (typeof matchMedia !== "function") return false;
    return matchMedia("(prefers-reduced-motion: reduce)").matches;
  } catch {
    return false;
  }
}

/**
 * 这一局到底要不要关动画（批 HB′）。
 *
 * `auto` 才去问系统；显式 `on` / `off` 压过系统 —— 玩家自己选的比系统默认更权威，
 * 不然「我明明关了，它还是跟着系统又打开」会变成没法申诉的怪行为。
 */
export function effectiveLean(p: Prefs, systemNow: boolean = systemPrefersLessMotion()): boolean {
  if (p.lean === "on") return true;
  if (p.lean === "off") return false;
  return systemNow;
}

export function defaultPrefs(): Prefs {
  return {
    music: true,
    sfx: true,
    volume: "mid",
    contrast: false,
    bigText: false,
    lean: "auto",
    whyOpen: false,
  };
}

/** `lean` 的三态归一：布尔是老档（批 GC′ 之前的存档），一律迁成 `on` / `off`，不判废 */
function normalizeLean(raw: unknown, fallback: LeanPref): LeanPref {
  if (raw === true) return "on";
  if (raw === false) return "off";
  if (raw === "auto" || raw === "on" || raw === "off") return raw;
  return fallback;
}

/** 坏值一律退回默认，不让一个手改过的 localStorage 把界面搞白 */
export function normalizePrefs(raw: unknown): Prefs {
  const base = defaultPrefs();
  if (!raw || typeof raw !== "object") return base;
  const v = raw as Partial<Record<keyof Prefs, unknown>>;
  return {
    music: typeof v.music === "boolean" ? v.music : base.music,
    sfx: typeof v.sfx === "boolean" ? v.sfx : base.sfx,
    volume: VOLUME_ORDER.includes(v.volume as VolumeStep) ? (v.volume as VolumeStep) : base.volume,
    contrast: typeof v.contrast === "boolean" ? v.contrast : base.contrast,
    bigText: typeof v.bigText === "boolean" ? v.bigText : base.bigText,
    lean: normalizeLean(v.lean, base.lean),
    whyOpen: typeof v.whyOpen === "boolean" ? v.whyOpen : base.whyOpen,
  };
}

export function loadPrefs(): Prefs {
  try {
    const raw = localStorage.getItem(PREFS_KEY);
    if (!raw) return defaultPrefs();
    return normalizePrefs(JSON.parse(raw));
  } catch {
    return defaultPrefs();
  }
}

export function savePrefs(p: Prefs): void {
  try {
    localStorage.setItem(PREFS_KEY, JSON.stringify(p));
  } catch {
    // localStorage 被禁用时只影响下次开局，不影响本局
  }
}

/** 把设置落到总线和根节点 class 上；开机与每次改动都调一次 */
export function applyPrefs(p: Prefs): void {
  setVolume(VOLUME_GAIN[p.volume]);
  setSfxOn(p.sfx);
  const musicWas = isBgmOn();
  setBgmOn(p.music);
  if (!p.music) {
    if (musicWas) stopBgm();
  } else if (!musicWas) {
    // 只在「从关到开」时尝试启动；没解锁音频时 `startBgm` 自己会退
    startBgm();
  }
  if (typeof document !== "undefined") {
    const root = document.documentElement;
    root.classList.toggle("prefs-contrast", p.contrast);
    root.classList.toggle("prefs-big", p.bigText);
    // 批 GC′：省电只挂一个 class，具体关哪几处写在 `hud.css` 末尾（判据在 `gc_probe` 里）
    // 批 HB′：挂不挂由 `effectiveLean` 决定 —— `auto` 问系统，显式开关压过系统
    root.classList.toggle("prefs-lean", effectiveLean(p));
    applyContrastPalette(root, p.contrast);
  }
  // sfx 开关读到的是引擎里的值，这里再核一遍，防止外部改过
  if (isSfxOn() !== p.sfx) setSfxOn(p.sfx);
  // 批 MB9′（解 P780）：`aria-label` 不再由这里补 —— 它已经写进 `hud.ts` 的
  // `renderPrefs()` 模板（`prefAriaText` 仍是全仓唯一拼「第 N 档，共 M 档」的地方）。
  // 原来这里是「记住当前值 + 装一个 MutationObserver 盯 `.prefbody` 的 childList」，
  // 那是次窗拿不到 `hud.ts` 时的临时手段：谁重写 `renderPrefs()` 都会把它冲掉，
  // 而且观察器要等下一 tick 才补上，读屏聚焦到「刚重绘出来的那一行」时可能还没补。
}

/**
 * 高对比的色板。
 *
 * 踩过的坑：根节点上有一份**内联**的色板（`render/stage.ts` 按画面缩放写上去的
 * `--ink: #2f2118` 那一串），内联样式优先于任何样式表规则，
 * 所以 `html.prefs-contrast { --ink: #000 }` 根本打不过它。
 * 这里改成同样写内联：开的时候盖一层，关的时候把原值还回去。
 */
const CONTRAST_PALETTE: Readonly<Record<string, string>> = {
  "--ink": "#000000",
  "--ink2": "#241708",
  "--wood": "#463d2a",
  "--sand": "#6d5c43",
  "--cream": "#fffdf6",
  "--paper": "#fffef9",
  "--paper2": "#f2e8d4",
  "--red": "#8c1f14",
  "--orange": "#a8501f",
  "--green": "#155c30",
  "--gold": "#7a5c08",
  "--blue": "#274a63",
};

let savedPalette: Record<string, string> | null = null;

function applyContrastPalette(root: HTMLElement, on: boolean): void {
  if (on) {
    if (!savedPalette) {
      savedPalette = {};
      for (const key of Object.keys(CONTRAST_PALETTE)) {
        savedPalette[key] = root.style.getPropertyValue(key);
      }
    }
    for (const [key, value] of Object.entries(CONTRAST_PALETTE)) {
      root.style.setProperty(key, value);
    }
    return;
  }
  if (!savedPalette) return;
  for (const [key, value] of Object.entries(savedPalette)) {
    if (value) root.style.setProperty(key, value);
    else root.style.removeProperty(key);
  }
  savedPalette = null;
}

export type ToggleKey = "music" | "sfx" | "contrast" | "bigText" | "lean";

/** 设置面板里一行的 key（`volume` 是三档循环，其余是开关） */
export type PrefRowKey = "music" | "sfx" | "volume" | "contrast" | "bigText" | "lean";

/**
 * 某个 key 现在的字（`开` / `关` / `低` / `中` / `高`）。
 *
 * 批 GC′ 加的：面板原来用 `words[i]`（`prefWords()` 的第 i 条）取词 —— 只要 rows 里插一行，
 * 后面所有行就整体错位一位，而且 `i` 越界会直接抛。改成按 key 取，加行不用改取词逻辑。
 */
/**
 * 省电那一行末尾的字（批 HB′）。
 *
 * `auto` 要把「系统现在是什么」说出来 —— 否则玩家看到「关」会以为是我们推荐的默认，
 * 而不是「你系统没开减弱动效」。`systemNow` 可注入，单测不用真的去碰 `matchMedia`。
 */
/**
 * 三态的唯一词表（批 LB′，解 P689）。
 *
 * 原来 `leanWord()` 与 `leanNote()` 各写一遍「开 / 关 / 跟系统」，两处都对；但只要有人改一处，
 * 按钮上写「开」、下面那句写「已固定成「关」」，玩家就会看到自相矛盾的两行字 —— 而且
 * 这种漂**没有任何测试会红**（它们各自都"对"）。所以词表只留这一份，两个出口都从它派生。
 *
 * `leanNote` 里连「点一下选「开」或「关」」这两个字也从词表取，正文里不再出现字面量。
 */
export const LEAN_LABELS: Readonly<Record<LeanPref, string>> = {
  auto: "跟系统",
  on: "开",
  off: "关",
};

/** 布尔 → 词表里的两个字（只在 `auto` 那一支用得上：系统现在是开还是关） */
function leanBoolWord(systemNow: boolean): string {
  return systemNow ? LEAN_LABELS.on : LEAN_LABELS.off;
}

export function leanWord(lean: LeanPref, systemNow: boolean): string {
  if (lean === "auto") return `${LEAN_LABELS.auto}（现在：${leanBoolWord(systemNow)}）`;
  return LEAN_LABELS[lean];
}

/**
 * 省电那一行**下面的解释句**（批 KB′，解 P661）。
 *
 * 任务书要的三件事：① 行面把「系统现在是什么」写出来（`leanWord` 已经写了）；
 * ② 弹窗里还要有一句话讲清楚**边界**——「手机切到省电模式，游戏中会跟着变」只在 `auto`
 * 成立，手动选过「开/关」就不再跟；③ 这句话要能被判据函数化（去掉「现在：X」就必红）。
 *
 * 为什么不塞进 `leanWord`：那是**按钮上的字**，45 个字会把 44px 的按钮撑成三行；
 * 解释句放按钮下面一行小字（`.prefnote`），两件事各占各的位置。
 *
 * `systemNow` 可注入，单测不用去碰 `matchMedia`。
 */
export function leanNote(p: Prefs, systemNow: boolean = systemPrefersLessMotion()): string {
  // 批 LB′（解 P689）：正文里的每个「开」「关」「跟系统」都从 LEAN_LABELS 取 ——
  // 这个函数体里**没有**开/关的字面量分支（`lb_probe` 的 `lean_mapping_single_source` 会扫）。
  //
  // 批 MB′（解 P701）：两句都拉到 **60 字以上** —— 原来显式那支只有 43 字，
  // 667×375 上量出来的「关闭按钮 164.1 宽」其实没被长文案压过，等于没测。
  // 长的代价是 320 宽上要滚（P698），所以同批给了滚动提示（`.prefnote-more`）。
  // 措辞只用玩家能懂的话：不出现「动效」「无障碍」「prefers」这类词。
  if (p.lean === "auto") {
    return `现在${LEAN_LABELS.auto}走：手机切到省电模式（也就是「减弱动态效果」）时，游戏里的呼吸、跳动这些一直在动的东西会跟着变静，但一个字的信息都不删。系统现在是「${leanBoolWord(systemNow)}」。点一下选「${LEAN_LABELS.on}」或「${LEAN_LABELS.off}」，就按你选的固定下来，不再${LEAN_LABELS.auto}。`;
  }
  return `已经固定成「${LEAN_LABELS[p.lean]}」，不再${LEAN_LABELS.auto} —— 手机切到省电模式时游戏不受影响，反过来系统改主意也不会替你改这一行。想交回给系统管，再点一下回到「${LEAN_LABELS.auto}」。`;
}

/**
 * 批 MB′（解 P702）：改档之后**读屏要念的那一句**。
 *
 * 只做一件事：把「哪一行」和「变成了什么」拼起来。名字与值都由调用方从 DOM / `prefValueWord`
 * 里取，这里不维护第二份映射、也不产数字 —— 所以它是纯函数，单测不用开浏览器。
 * 任一侧为空就返回空串（调用方据此决定「这次不播报」，比如点的是「恢复默认」）。
 */
export function prefAnnounce(name: string, value: string): string {
  const n = name.trim();
  const v = value.trim();
  return n && v ? `${n}：${v}` : "";
}

/** 点一下走一格：跟系统 → 开 → 关 → 跟系统 */
export function cycleLean(lean: LeanPref): LeanPref {  const i = LEAN_ORDER.indexOf(lean);
  return LEAN_ORDER[(i + 1) % LEAN_ORDER.length] ?? "auto";
}

/**
 * 一行现在处在第几档、一共几档（批 MB8′，解 P711 + P712）。
 *
 * 为什么要有这个结构：按钮上只写「开 / 中 / 跟系统」，读屏的人听到「省电 跟系统」时
 * 不知道自己还能按几下、按了会到哪；而「第几档 / 共几档」这件事**必须和按钮上的字同源**，
 * 否则又是一处「改一处、另一处不动」的漂移（P689/P712 都是这么来的）。
 *
 * 顺序表就是循环用的那两张（`VOLUME_ORDER` / `LEAN_ORDER`），开关是「关=1、开=2」——
 * 与 `togglePref` 的翻面语义一致，不另造一张表。
 */
export interface PrefStepInfo {
  /** 按钮上那个字，与 `prefValueWord` 完全一致 */
  word: string;
  /** 现在第几档（1 起） */
  index: number;
  /** 这一行一共几档 */
  total: number;
}

export function prefStepInfo(p: Prefs, key: PrefRowKey): PrefStepInfo {
  if (key === "volume") {
    const i = VOLUME_ORDER.indexOf(p.volume);
    return { word: VOLUME_WORDS[p.volume], index: i + 1, total: VOLUME_ORDER.length };
  }
  if (key === "lean") {
    const i = LEAN_ORDER.indexOf(p.lean);
    return { word: leanWord(p.lean, systemPrefersLessMotion()), index: i + 1, total: LEAN_ORDER.length };
  }
  const on = p[key];
  return { word: on ? "开" : "关", index: on ? 2 : 1, total: 2 };
}

export function prefValueWord(p: Prefs, key: PrefRowKey): string {
  return prefStepInfo(p, key).word;
}

/**
 * 读屏念一个开关时该听到的整句（批 MB8′，解 P711）。
 *
 * 形如「音效，现在是「开」，第 2 档，共 2 档」。`name` 由调用方从 DOM 的 `.prefname` 取
 * —— 中文名只有 `hud.ts` 那一份，这里**不维护第二张 key→中文名 的表**。
 *
 * 全仓「第 N 档 / 共 M 档」这句话只在这个函数里拼（`gap-a11y.test.ts` 会扫源码守这一条）。
 */
export function prefAriaText(p: Prefs, key: PrefRowKey, name: string): string {
  const info = prefStepInfo(p, key);
  const n = name.trim();
  if (!n) return "";
  return `${n}，现在是「${info.word}」，第 ${info.index} 档，共 ${info.total} 档`;
}

/**
 * 读屏念一个开关时该听到的整句，唯一用法在 `hud.ts` 的 `renderPrefs()` 模板里
 * （批 MB9′ 解 P780：装饰器与观察器已删，改成模板直接出 `aria-label`）。
 */

export function togglePref(p: Prefs, key: ToggleKey): Prefs {
  // 批 HB′：省电不是翻面，是在三态里走一格
  if (key === "lean") return { ...p, lean: cycleLean(p.lean) };
  return { ...p, [key]: !p[key] };
}

/** 音量按低→中→高循环，dir=-1 反向 */
export function nextVolume(p: Prefs, dir: 1 | -1 = 1): Prefs {
  const i = VOLUME_ORDER.indexOf(p.volume);
  const n = VOLUME_ORDER.length;
  const next = VOLUME_ORDER[(i + (dir > 0 ? 1 : n - 1)) % n] ?? "mid";
  return { ...p, volume: next };
}

export function prefWords(p: Prefs): string[] {
  return [
    `音乐 ${p.music ? "开" : "关"}`,
    `音效 ${p.sfx ? "开" : "关"}`,
    `音量 ${VOLUME_WORDS[p.volume]}`,
    `高对比 ${p.contrast ? "开" : "关"}`,
    `大字 ${p.bigText ? "开" : "关"}`,
    `省电 ${leanWord(p.lean, systemPrefersLessMotion())}`,
  ];
}

export function prefsSummary(p: Prefs): string {
  return prefWords(p).join(" · ");
}
