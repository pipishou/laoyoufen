/**
 * MB108′ · P1431：classic 灶台「四料手操」在真实日循环里的入口适配（纯函数 / 只读）。
 *
 * 定位：
 *   - 状态机在 `sim/cookManual.ts`（一天一锅）；这里只做三件事：中文标签、视图 VM、点击结果文案；
 *   - **不改经济**：不写 GameState、不写存档、不调 scoreRecipe / settleCook；会话只在 HUD 内存里；
 *   - 真实日循环挂载：营业期第一碗出碗（`flow.servedToday > 0` 或 `flow.serveCooldown > 0`）才开锅，
 *     打烊收锅（半锅作废），跨日重置；一天只开一锅，四步可分散在当天的营业时间里点完。
 *     不按「每批出碗」开锅：一天 120 游戏分钟，×1 时一分钟约 1 秒、×4 时约 0.25 秒，
 *     而出碗节拍基准就是 1 游戏分钟——四步手操在真实出碗节拍里点不完，不能拿来做假入口。
 *
 * HUD 接线（W0 负责，见 runs/W0-mb108/p1431-notes.md）：
 *   // 闭包顶部（render 之上，避免 TDZ）
 *   let cookSession = beginCookManualSession();
 *   // render(s) 里：先对齐日循环，再用 view 画 DOM
 *   const frame = cookManualFrame(cookSession, s);
 *   cookSession = frame.session;
 *   const cookVm = frame.view;
 *   // 点按钮（建议挂在 #cook 内新增的 [data-cook-material] 上；不要动旧 [data-cook-step] 契约）：
 *   if (!lastState) return;
 *   const r = tapCookMaterial(cookSession, lastState, id);
 *   cookSession = r.session;
 *   hud.showToast(r.message, r.accepted ? "like" : "info");
 *   refresh();
 */
import {
  COOK_MATERIAL_ORDER,
  addMaterial,
  cookGradeOf,
  cookNextMaterial,
  isCookMaterial,
  recordCookRun,
  syncCookManual,
  type CookGrade,
  type CookLoopState,
  type CookManualRecord,
  type CookManualSession,
  type CookMaterialId,
  type CookRun,
} from "../sim/cookManual";

/** 四料的中文名（与 `data/soupbase.ts` 的「酸笋、豆豉、蒜末、辣椒」同一套叫法） */
export const COOK_MANUAL_LABELS: Readonly<Record<CookMaterialId, string>> = {
  "soup.sourbamboo": "酸笋",
  "soup.douchi": "豆豉",
  "soup.garlic": "蒜米",
  "soup.chili": "辣椒酱",
};

/** 一锅四味 */
export const COOK_MANUAL_TOTAL = COOK_MATERIAL_ORDER.length;

export function cookMaterialLabel(id: CookMaterialId): string {
  return COOK_MANUAL_LABELS[id];
}

/** idle = 还没开锅（等第一碗）；cooking = 正在下四料；done = 下齐等打烊；closed = 已收锅有记录；discarded = 半锅打烊作废 */
export type CookManualStatus = "idle" | "cooking" | "done" | "closed" | "discarded";

export type CookManualStepState = "done" | "next" | "pending";

export interface CookManualStepView {
  readonly id: CookMaterialId;
  /** 0–3，与四料标准顺序一致 */
  readonly index: number;
  readonly label: string;
  readonly state: CookManualStepState;
  readonly stateLabel: string;
  readonly pressed: boolean;
  /** 建议给按钮挂 `data-cook-material="${id}"`，用它当点击 map 的键 */
  readonly dataMaterial: string;
}

/**
 * 给 HUD 用的只读视图（不写任何东西）：
 *   - `key` 随日期 / 状态 / 已下步数 / 错序次数 / 记录档位变化，HUD 的面板缓存键可以直接用它；
 *   - `canTap` 才是「现在能点四料」；`active` 只表示今天这锅还在（done 到打烊前仍 active）；
 *   - `steps[i].state`：done = 已下 / next = 下一味该下 / pending = 还没到。
 */
export interface CookManualView {
  readonly key: string;
  readonly day: number;
  readonly status: CookManualStatus;
  readonly title: string;
  readonly inOpen: boolean;
  readonly active: boolean;
  readonly done: boolean;
  readonly canTap: boolean;
  readonly step: number;
  readonly total: number;
  readonly progressPct: number;
  readonly nextId: CookMaterialId | null;
  readonly nextLabel: string;
  readonly hint: string;
  readonly verdict: string;
  readonly misses: number;
  readonly grade: CookGrade;
  readonly hasGrade: boolean;
  readonly steps: readonly CookManualStepView[];
  readonly records: readonly CookManualRecord[];
  readonly record: CookManualRecord | null;
  readonly startedToday: boolean;
}

export function cookGradeLabel(grade: CookGrade): string {
  if (grade === 2) return "到位（零错序）";
  if (grade === 1) return "及格（错一次）";
  return "失败（错两次及以上）";
}

export function cookManualVerdictText(run: CookRun): string {
  if (run.phase !== "done") return "";
  return `四料下齐：${cookGradeLabel(cookGradeOf(run))}。`;
}

function recordOfDay(session: CookManualSession): CookManualRecord | null {
  return session.records.length > 0 ? session.records[session.records.length - 1] ?? null : null;
}

function statusOf(session: CookManualSession, record: CookManualRecord | null): CookManualStatus {
  if (session.run) return session.run.phase === "done" ? "done" : "cooking";
  if (record) return "closed";
  if (session.startedToday) return "discarded";
  return "idle";
}

function hintOf(
  session: CookManualSession,
  record: CookManualRecord | null,
  run: CookRun | null,
  status: CookManualStatus,
  nextLabel: string,
  step: number,
): string {
  if (run && run.phase === "cooking") {
    const tail = run.misses > 0 ? ` · 错序 ${run.misses} 次` : "";
    return `下一味：${nextLabel}（${step + 1}/${COOK_MANUAL_TOTAL}）${tail}`;
  }
  if (run && run.phase === "done") return `四料下齐：${cookGradeLabel(cookGradeOf(run))}。`;
  if (status === "closed" && record) return `今天这锅已收锅：${cookGradeLabel(record.grade)}。`;
  if (status === "discarded") return "今天这锅没下齐，半锅作废；明天再来。";
  if (session.inOpen) return "还没出第一碗：第一碗出碗后，今天这锅就开锅。";
  return "开门后出第一碗才开锅，打烊收锅。";
}

/** 只读 VM：入参必须是已经 `syncCookManual` 对齐过当前帧的会话（HUD 用 `cookManualFrame` 一步拿到） */
export function cookManualView(session: CookManualSession): CookManualView {
  const run = session.run;
  const record = recordOfDay(session);
  const status = statusOf(session, record);
  const done = run ? run.phase === "done" : status === "closed";
  const canTap = !!run && run.phase === "cooking";
  const step = run ? run.step : done ? COOK_MANUAL_TOTAL : 0;
  const nextId = run ? cookNextMaterial(run) : null;
  const nextLabel = nextId ? cookMaterialLabel(nextId) : "";
  const grade: CookGrade = run ? cookGradeOf(run) : record ? record.grade : 0;
  const hasGrade = done;

  const steps: CookManualStepView[] = COOK_MATERIAL_ORDER.map((id, index) => {
    let state: CookManualStepState;
    if (done) state = "done";
    else if (run && index < run.step) state = "done";
    else if (run && index === run.step) state = "next";
    else state = "pending";
    return {
      id,
      index,
      label: cookMaterialLabel(id),
      state,
      stateLabel: state === "done" ? "已下" : state === "next" ? "下一味" : "未到",
      pressed: state === "done",
      dataMaterial: id,
    };
  });

  const key = [
    `d${session.day}`,
    `o${session.inOpen ? 1 : 0}`,
    status,
    run ? `${run.step}:${run.misses}` : "-",
    record ? `g${record.grade}` : "-",
  ].join(":");

  return {
    key,
    day: session.day,
    status,
    title: "今日四料手操",
    inOpen: session.inOpen,
    active: run !== null,
    done,
    canTap,
    step,
    total: COOK_MANUAL_TOTAL,
    progressPct: Math.round((step / COOK_MANUAL_TOTAL) * 100),
    nextId,
    nextLabel,
    hint: hintOf(session, record, run, status, nextLabel, step),
    verdict: hasGrade ? (run ? cookManualVerdictText(run) : `今天这锅：${cookGradeLabel(grade)}。`) : "",
    misses: run ? run.misses : record ? record.misses : 0,
    grade,
    hasGrade,
    steps,
    records: session.records,
    record,
    startedToday: session.startedToday,
  };
}

/** 一帧一步：把会话对齐到真实日循环，再给 VM。HUD 的 render 里用它。 */
export function cookManualFrame(
  session: CookManualSession,
  state: CookLoopState,
): { readonly session: CookManualSession; readonly view: CookManualView } {
  const synced = syncCookManual(session, state);
  return { session: synced, view: cookManualView(synced) };
}

export type CookManualTapReason =
  | "ok"
  | "not-open"
  | "not-started"
  | "done"
  | "unknown-material"
  | "wrong-step";

export interface CookManualTapResult {
  readonly session: CookManualSession;
  readonly accepted: boolean;
  readonly reason: CookManualTapReason;
  /** 这一拍本该下哪味（不在锅上 / 已下齐时为 null） */
  readonly expected: CookMaterialId | null;
  /** 玩家实际点的料；不是四料之一时为 null */
  readonly got: CookMaterialId | null;
  readonly step: number;
  readonly done: boolean;
  readonly grade: CookGrade;
  /** 给 toast 用的一句人话 */
  readonly message: string;
}

/**
 * 点一味料：先对齐日循环，再走纯函数 `addMaterial`。纯函数，不改入参。
 *   - 不在营业 / 还没出第一碗 / 今天已下齐 → 拒绝，会话不变（已同步的会话照常返回）；
 *   - 点错顺序 → 拒绝这一步（不落下，记一次错序由 `addMaterial` 完成），不是抛错；
 *   - 点对 → 推进；第四味下齐时把当天记录写进 `session.records`（仅内存）；
 *   - 不认识的料 → 不落也不罚（同 `addMaterial`）。
 * 返回里的 `session` 是新的会话，HUD 必须用返回值覆盖自己那一份。
 */
export function tapCookMaterial(
  session: CookManualSession,
  state: CookLoopState,
  raw: unknown,
): CookManualTapResult {
  const s = syncCookManual(session, state);
  const run = s.run;
  const got = isCookMaterial(raw) ? raw : null;

  if (!run) {
    const open = state.phase === "open";
    return {
      session: s,
      accepted: false,
      reason: open ? "not-started" : "not-open",
      expected: null,
      got,
      step: 0,
      done: false,
      grade: 0,
      message: open
        ? "还没出第一碗：第一碗出碗后，今天这锅才开锅。"
        : "不在营业时段：四料手操只在开门后的营业期开锅。",
    };
  }

  if (run.phase === "done") {
    const g = cookGradeOf(run);
    return {
      session: s,
      accepted: false,
      reason: "done",
      expected: null,
      got,
      step: run.step,
      done: true,
      grade: g,
      message: `今天这锅已下齐：${cookGradeLabel(g)}；一天只开这一锅。`,
    };
  }

  const expected = cookNextMaterial(run);
  if (!got) {
    return {
      session: s,
      accepted: false,
      reason: "unknown-material",
      expected,
      got: null,
      step: run.step,
      done: false,
      grade: 0,
      message: expected ? `没有这味料：下一味该下「${cookMaterialLabel(expected)}」。` : "没有这味料。",
    };
  }

  const nextRun = addMaterial(run, got);
  if (got !== expected) {
    return {
      session: { ...s, run: nextRun },
      accepted: false,
      reason: "wrong-step",
      expected,
      got,
      step: nextRun.step,
      done: false,
      grade: 0,
      message: `顺序不对：下一味该下「${expected ? cookMaterialLabel(expected) : "?"}」，不是「${cookMaterialLabel(got)}」。这一步不算，记一次错序。`,
    };
  }

  let nextSession: CookManualSession = { ...s, run: nextRun };
  if (nextRun.phase === "done") {
    const record = recordCookRun(nextRun, s.day);
    if (record && s.records.length === 0) {
      nextSession = { ...nextSession, records: [...s.records, record] };
    }
  }
  const nextId = cookNextMaterial(nextRun);
  const finished = nextRun.phase === "done";
  return {
    session: nextSession,
    accepted: true,
    reason: "ok",
    expected,
    got,
    step: nextRun.step,
    done: finished,
    grade: finished ? cookGradeOf(nextRun) : 0,
    message: finished
      ? `四料下齐：${cookGradeLabel(cookGradeOf(nextRun))}。`
      : `下了「${cookMaterialLabel(got)}」 ${nextRun.step}/${COOK_MANUAL_TOTAL}；下一味：${nextId ? cookMaterialLabel(nextId) : "?"}。`,
  };
}
