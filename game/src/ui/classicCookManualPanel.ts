/**
 * MB108′ · P1431：classic 灶台「四料手操」——真实日循环里的入口面板。
 *
 * 设计取舍：
 *   - 原先把四个按钮塞进左下 #cook 卡片：桌面放得下，横屏被底栏压住、竖屏要滚 #cook 才看得见；
 *   - 所以入口和 MB106 的今日牌一样，走「顶栏/底栏入口 + 挂 document.body 的全屏面板」：
 *     面板按真实视口取尺寸，不被 #stage 缩放，三个方向都能直接点；
 *   - 一天一锅、跟着真实日循环走（首碗出碗开锅 / 打烊收锅），状态机在 sim/cookManual.ts，
 *     会话只在内存里 —— 不改 GameState、不写存档、不改营收与评分。
 *   - 面板只做一件事：把 `cookManualFrame()` 的只读视图画出来，点击后把
 *     `tapCookMaterial()` 的结果写回自己的会话并立刻重画。
 */
import type { GameState } from "../sim/state";
import {
  COOK_MATERIAL_ORDER,
  beginCookManualSession,
  type CookMaterialId,
  type CookManualSession,
} from "../sim/cookManual";
import {
  cookManualFrame,
  cookManualView,
  tapCookMaterial,
  type CookManualView,
} from "./classicCookManual";

export const COOK_MANUAL_TITLE = "今日四料手操";
export const COOK_MANUAL_NOTICE = "一天一锅 · 只练手，不改营收与评分";
export const COOK_MANUAL_TRIGGER_TEXT = "四料手操";
export const COOK_MANUAL_DIALOG_ID = "cookmanual-dialog";

export interface MountClassicCookManualOptions {
  /** Extra elements that should open the panel. */
  triggers?: HTMLElement | HTMLElement[];
  /**
   * The mobile data HUD has its own action row. Keep this true (the default) so
   * phone portrait users still have an entry when the topbar entry is hidden.
   */
  dataHudFallback?: boolean;
  onOpen?: () => void;
  onClose?: () => void;
}

export interface ClassicCookManualHandle {
  /** Sync with the latest state; the dialog repaints only when the cook view key changed. */
  update(state: GameState): void;
  open(): void;
  close(): void;
  isOpen(): boolean;
  /** Re-bind triggers after first mount or a HUD mode change re-parented them. */
  refresh(): void;
  destroy(): void;
}

type TriggerKind = "primary" | "fallback";

const controllers = new WeakMap<Document, CookManualController>();

class CookManualController {
  private readonly doc: Document;
  private readonly overlay: HTMLDivElement;
  private readonly dialog: HTMLElement;
  private readonly titleEl: HTMLHeadingElement;
  private readonly noticeEl: HTMLParagraphElement;
  private readonly closeBtn: HTMLButtonElement;
  private readonly statusEl: HTMLParagraphElement;
  private readonly progressEl: HTMLDivElement;
  private readonly progressFillEl: HTMLElement;
  private readonly stepsEl: HTMLDivElement;
  private readonly verdictEl: HTMLParagraphElement;
  private readonly feedbackEl: HTMLParagraphElement;
  private readonly buttons = new Map<CookMaterialId, HTMLButtonElement>();
  private readonly triggers = new Set<HTMLElement>();
  readonly handle: ClassicCookManualHandle;

  private fallbackTrigger: HTMLElement | null = null;
  private dataHudFallbackEnabled = true;
  private session: CookManualSession = beginCookManualSession();
  private latestState: GameState | null = null;
  private view: CookManualView | null = null;
  private renderedKey = "";
  private feedback = "";
  private openFlag = false;
  private destroyed = false;
  private lastTrigger: HTMLElement | null = null;
  private returnFocus: HTMLElement | null = null;
  private onOpen: (() => void) | undefined;
  private onClose: (() => void) | undefined;

  private readonly handleCloseClick = (): void => {
    this.close();
  };

  private readonly handleBackdropClick = (ev: MouseEvent): void => {
    if (ev.target === this.overlay) this.close();
  };

  private readonly handleClick = (ev: MouseEvent): void => {
    if (this.destroyed) return;
    const target = ev.target as HTMLElement | null;
    if (!target || typeof target.closest !== "function") return;

    const material = target.closest<HTMLElement>("[data-cook-manual]");
    if (material) {
      this.tap(material.dataset.cookManual);
      return;
    }

    if (this.openFlag) return;
    const trigger = target.closest<HTMLElement>("[data-cookmanual-open]");
    if (!trigger || !this.doc.documentElement.contains(trigger)) return;
    this.lastTrigger = trigger;
    this.openInternal(trigger);
  };

  private readonly handleKeyDown = (ev: KeyboardEvent): void => {
    if (!this.openFlag) return;
    if (ev.key === "Escape") {
      ev.preventDefault();
      ev.stopPropagation();
      this.close();
    }
  };

  constructor(doc: Document) {
    this.doc = doc;

    this.overlay = this.createEl("div", "cookmanual-overlay");
    this.overlay.hidden = true;

    this.dialog = this.createEl("section", "cookmanual-dialog");
    this.dialog.id = COOK_MANUAL_DIALOG_ID;
    this.dialog.setAttribute("role", "dialog");
    this.dialog.setAttribute("aria-modal", "true");
    this.dialog.setAttribute("aria-labelledby", "cookmanual-title");
    this.dialog.setAttribute("aria-describedby", "cookmanual-notice");
    this.dialog.tabIndex = -1;

    const head = this.createEl("header", "cookmanual-head");
    this.titleEl = this.createEl("h2", "cookmanual-title", COOK_MANUAL_TITLE);
    this.titleEl.id = "cookmanual-title";
    this.closeBtn = this.createEl("button", "cookmanual-close", "×");
    this.closeBtn.type = "button";
    this.closeBtn.setAttribute("aria-label", "关闭四料手操");
    this.closeBtn.title = "关闭（Esc）";
    head.append(this.titleEl, this.closeBtn);

    this.noticeEl = this.createEl("p", "cookmanual-notice", COOK_MANUAL_NOTICE);
    this.noticeEl.id = "cookmanual-notice";

    const body = this.createEl("div", "cookmanual-body");
    this.statusEl = this.createEl("p", "cookmanual-status", "开门后出第一碗才开锅，打烊收锅。");
    this.statusEl.setAttribute("role", "status");
    this.statusEl.setAttribute("aria-live", "polite");

    this.progressEl = this.createEl("div", "cookmanual-progress");
    this.progressEl.setAttribute("role", "progressbar");
    this.progressEl.setAttribute("aria-label", "四料进度");
    this.progressEl.setAttribute("aria-valuemin", "0");
    this.progressEl.setAttribute("aria-valuemax", "4");
    this.progressEl.setAttribute("aria-valuenow", "0");
    this.progressFillEl = this.createEl("i", "cookmanual-progress-fill");
    this.progressEl.appendChild(this.progressFillEl);

    this.stepsEl = this.createEl("div", "cookmanual-steps");
    this.stepsEl.setAttribute("role", "group");
    this.stepsEl.setAttribute("aria-label", "四料顺序：酸笋、豆豉、蒜米、辣椒酱");
    for (const id of COOK_MATERIAL_ORDER) {
      const btn = this.createEl("button", "cookmanual-btn");
      btn.type = "button";
      btn.dataset.cookManual = id;
      btn.disabled = true;
      const name = this.createEl("span", "cookmanual-btn-name");
      const state = this.createEl("span", "cookmanual-btn-state", "未到");
      btn.append(name, state);
      this.buttons.set(id, btn);
      this.stepsEl.appendChild(btn);
    }

    this.verdictEl = this.createEl("p", "cookmanual-verdict");
    this.feedbackEl = this.createEl("p", "cookmanual-feedback");
    this.feedbackEl.setAttribute("role", "status");
    this.feedbackEl.setAttribute("aria-live", "polite");

    body.append(this.statusEl, this.progressEl, this.stepsEl, this.verdictEl, this.feedbackEl);
    this.dialog.append(head, this.noticeEl, body);
    this.overlay.appendChild(this.dialog);
    (this.doc.body ?? this.doc.documentElement).appendChild(this.overlay);

    this.closeBtn.addEventListener("click", this.handleCloseClick);
    this.overlay.addEventListener("click", this.handleBackdropClick);
    this.doc.addEventListener("click", this.handleClick);
    this.doc.addEventListener("keydown", this.handleKeyDown, true);

    this.handle = {
      update: (state: GameState): void => {
        this.update(state);
      },
      open: (): void => {
        this.openInternal(null);
      },
      close: (): void => {
        this.close();
      },
      isOpen: (): boolean => this.openFlag,
      refresh: (): void => {
        this.refresh();
      },
      destroy: (): void => {
        this.destroy();
      },
    };
  }

  bindHost(host: HTMLElement, options: MountClassicCookManualOptions): void {
    this.onOpen = options.onOpen;
    this.onClose = options.onClose;
    this.setDataHudFallback(options.dataHudFallback !== false);

    const extra = options.triggers;
    if (extra) {
      const list: HTMLElement[] = Array.isArray(extra) ? extra : [extra as HTMLElement];
      for (const trigger of list) this.bindTrigger(trigger, "primary");
    }

    if (host.matches("button, [data-cookmanual-open], [role='button']")) {
      this.bindTrigger(host, "primary");
      return;
    }

    const existing = host.querySelector<HTMLElement>("[data-cookmanual-open]");
    if (existing) {
      this.bindTrigger(existing, "primary");
      return;
    }

    const btn = this.createEl("button", "cookmanual-trigger", COOK_MANUAL_TRIGGER_TEXT);
    btn.type = "button";
    host.appendChild(btn);
    this.bindTrigger(btn, "primary");
  }

  update(state: GameState): void {
    if (this.destroyed) return;
    this.latestState = state;
    const frame = cookManualFrame(this.session, state);
    this.session = frame.session;
    this.view = frame.view;
    this.syncDataHudFallback();
    if (this.openFlag) this.renderIfChanged();
  }

  private tap(raw: string | undefined): void {
    if (this.destroyed) return;
    const state = this.latestState;
    if (!state) return;
    const r = tapCookMaterial(this.session, state, raw);
    this.session = r.session;
    this.feedback = r.message;
    this.view = cookManualView(this.session);
    this.renderIfChanged(true);
  }

  private openInternal(trigger: HTMLElement | null): void {
    if (this.destroyed || this.openFlag) return;
    this.syncDataHudFallback();

    const active = this.doc.activeElement;
    const activeElement =
      active && active !== this.doc.body && typeof (active as HTMLElement).focus === "function"
        ? (active as HTMLElement)
        : null;
    this.returnFocus = trigger ?? activeElement ?? this.lastTrigger;

    this.openFlag = true;
    this.feedback = "";
    this.renderIfChanged(true);
    this.overlay.hidden = false;
    this.setExpanded(true);
    this.focusClose();
    this.onOpen?.();
  }

  private close(restoreFocus = true): void {
    if (!this.openFlag) return;
    this.openFlag = false;
    this.overlay.hidden = true;
    this.setExpanded(false);

    const target = this.returnFocus ?? this.lastTrigger;
    this.returnFocus = null;
    this.onClose?.();
    if (restoreFocus && target && target.isConnected) {
      try {
        target.focus({ preventScroll: true });
      } catch {
        target.focus();
      }
    }
  }

  private refresh(): void {
    if (this.destroyed) return;
    this.syncDataHudFallback();
    this.setExpanded(this.openFlag);
  }

  private destroy(): void {
    if (this.destroyed) return;
    this.close(false);
    this.destroyed = true;
    this.closeBtn.removeEventListener("click", this.handleCloseClick);
    this.overlay.removeEventListener("click", this.handleBackdropClick);
    this.doc.removeEventListener("click", this.handleClick);
    this.doc.removeEventListener("keydown", this.handleKeyDown, true);
    this.overlay.remove();
    if (this.fallbackTrigger) {
      this.fallbackTrigger.remove();
      this.fallbackTrigger = null;
    }
    this.triggers.clear();
    if (controllers.get(this.doc) === this) controllers.delete(this.doc);
  }

  private bindTrigger(el: HTMLElement, kind: TriggerKind): void {
    const className = kind === "primary" ? "cookmanual-trigger" : "cookmanual-data-trigger";
    if (!el.classList.contains(className)) el.classList.add(className);
    if (!el.hasAttribute("data-cookmanual-open")) el.setAttribute("data-cookmanual-open", kind);
    el.setAttribute("aria-controls", COOK_MANUAL_DIALOG_ID);
    el.setAttribute("aria-haspopup", "dialog");
    el.setAttribute("aria-expanded", String(this.openFlag));
    if (el.tagName === "BUTTON" && !el.hasAttribute("type")) el.setAttribute("type", "button");
    if (!el.hasAttribute("title")) el.title = "打开今日四料手操（一天一锅，只练手）";
    if (!(el.textContent ?? "").trim()) el.textContent = COOK_MANUAL_TRIGGER_TEXT;
    this.triggers.add(el);
  }

  private setDataHudFallback(enabled: boolean): void {
    this.dataHudFallbackEnabled = enabled;
    if (!enabled && this.fallbackTrigger) {
      this.triggers.delete(this.fallbackTrigger);
      this.fallbackTrigger.remove();
      this.fallbackTrigger = null;
    }
    if (enabled) this.syncDataHudFallback();
  }

  private syncDataHudFallback(): void {
    if (this.destroyed || !this.dataHudFallbackEnabled) return;
    const actions = this.doc.querySelector<HTMLElement>("#datahud [data-data-actions]");
    if (!actions) return;

    let trigger: HTMLElement | null = null;
    if (this.fallbackTrigger && actions.contains(this.fallbackTrigger)) {
      trigger = this.fallbackTrigger;
    } else {
      trigger = actions.querySelector<HTMLElement>(".cookmanual-data-trigger");
      if (!trigger) {
        const btn = this.createEl("button", "cookmanual-data-trigger", COOK_MANUAL_TRIGGER_TEXT);
        btn.type = "button";
        actions.appendChild(btn);
        trigger = btn;
      }
    }
    this.fallbackTrigger = trigger;
    this.bindTrigger(trigger, "fallback");
  }

  private renderIfChanged(force = false): void {
    const view = this.view;
    if (!view) return;
    if (!force && this.renderedKey === view.key) return;
    this.renderView(view);
    this.renderedKey = view.key;
  }

  private renderView(view: CookManualView): void {
    this.dialog.dataset.status = view.status;
    this.dialog.dataset.canTap = view.canTap ? "1" : "0";
    this.statusEl.textContent = view.hint;
    this.progressEl.setAttribute("aria-valuenow", String(view.step));
    this.progressFillEl.style.width = `${view.progressPct}%`;

    for (const st of view.steps) {
      const btn = this.buttons.get(st.id);
      if (!btn) continue;
      btn.disabled = !view.canTap;
      btn.dataset.state = st.state;
      btn.setAttribute("aria-pressed", String(st.pressed));
      btn.setAttribute("aria-label", `${st.label} · ${st.stateLabel}`);
      btn.title = `${st.label} · ${st.stateLabel}`;
      const name = btn.querySelector<HTMLElement>(".cookmanual-btn-name");
      const state = btn.querySelector<HTMLElement>(".cookmanual-btn-state");
      if (name) name.textContent = st.label;
      if (state) state.textContent = st.stateLabel;
    }

    this.verdictEl.textContent = view.verdict;
    this.verdictEl.hidden = !view.verdict;
    this.feedbackEl.textContent = this.feedback;
    this.feedbackEl.hidden = !this.feedback;
  }

  private setExpanded(expanded: boolean): void {
    for (const el of this.triggers) {
      if (el.isConnected) el.setAttribute("aria-expanded", String(expanded));
    }
  }

  private focusClose(): void {
    try {
      this.closeBtn.focus({ preventScroll: true });
    } catch {
      this.closeBtn.focus();
    }
  }

  private createEl<K extends keyof HTMLElementTagNameMap>(
    tag: K,
    className?: string,
    text?: string,
  ): HTMLElementTagNameMap[K] {
    const el = this.doc.createElement(tag);
    if (className) el.className = className;
    if (text !== undefined) el.textContent = text;
    return el;
  }
}

/**
 * Mount the classic four-material manual cook panel.
 *
 * - host may be a dedicated container (`<div id="cookmanual">`) or a button;
 * - the overlay is appended to document.body: #stage is CSS-scaled, so a fixed
 *   panel inside it would shrink on phone landscape instead of using the real
 *   viewport's CSS pixels;
 * - calling this again for the same document reuses one controller and never
 *   adds a second overlay.
 */
export function mountClassicCookManual(
  host: HTMLElement,
  options: MountClassicCookManualOptions = {},
): ClassicCookManualHandle {
  let controller = controllers.get(host.ownerDocument);
  if (!controller) {
    controller = new CookManualController(host.ownerDocument);
    controllers.set(host.ownerDocument, controller);
  }
  controller.bindHost(host, options);
  return controller.handle;
}
