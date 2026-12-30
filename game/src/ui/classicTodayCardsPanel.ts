import type { GameState } from "../sim/state";
import { classicTodayCards, type ClassicTodayCards } from "./classicCards";

export const TODAY_CARDS_TITLE = "今日牌 · 只看";
export const TODAY_CARDS_NOTICE = "classic 只预告 · 不可点打";
export const TODAY_CARDS_TRIGGER_TEXT = "今日牌";
export const TODAY_CARDS_DIALOG_ID = "todaycards-dialog";

export interface TodayCardView {
  readonly id: string;
  readonly name: string;
  readonly stake: string;
  readonly available: boolean;
  readonly lockText: string;
  readonly statusLabel: string;
}

export interface TodayCardsView {
  readonly title: string;
  readonly notice: string;
  readonly ok: boolean;
  readonly reason: string;
  readonly cards: readonly TodayCardView[];
  readonly emptyText: string;
}

export interface MountClassicTodayCardsOptions {
  /** Extra elements (for example a button in #topbar or #float) that should open the panel. */
  triggers?: HTMLElement | HTMLElement[];
  /**
   * The mobile data HUD has its own action row. Keep this true (the default) so
   * phone portrait users still have an entry when the topbar entry is hidden.
   */
  dataHudFallback?: boolean;
  onOpen?: () => void;
  onClose?: () => void;
}

export interface ClassicTodayCardsHandle {
  /** Recompute the view; the panel repaints only when the classic view changed. */
  update(state: GameState): void;
  open(): void;
  close(): void;
  isOpen(): boolean;
  /** Re-bind triggers after a HUD mode change re-parented or re-rendered them. */
  refresh(): void;
  destroy(): void;
}

const INITIAL_VIEW: TodayCardsView = {
  title: TODAY_CARDS_TITLE,
  notice: TODAY_CARDS_NOTICE,
  ok: false,
  reason: "正在读取今日牌…",
  cards: [],
  emptyText: "正在读取今日牌…",
};

/**
 * Pure view projection over the real classic cards API.
 * No cards are invented: closed phases keep only classicTodayCards().reason.
 */
export function todayCardsView(state: GameState): TodayCardsView {
  return todayCardsViewFromClassic(classicTodayCards(state));
}

/**
 * Projection half of todayCardsView, exported so the locked-card rendering
 * contract can be tested with a fixture even when a day's real three cards
 * all happen to be executable.
 */
export function todayCardsViewFromClassic(source: ClassicTodayCards): TodayCardsView {
  const ok = source.ok;
  const cards: TodayCardView[] = ok
    ? source.cards.map((card) => ({
        id: card.id,
        name: card.name,
        stake: card.stake,
        available: card.available,
        lockText: card.available ? "" : card.lockText,
        statusLabel: card.available ? "可执行" : "不可执行",
      }))
    : [];
  const reason = ok ? "" : source.reason;
  return {
    title: TODAY_CARDS_TITLE,
    notice: TODAY_CARDS_NOTICE,
    ok,
    reason,
    cards,
    emptyText: reason,
  };
}

/** Stable signature used by update() to skip unchanged repaints. */
export function todayCardsSignature(state: GameState): string {
  return JSON.stringify(todayCardsView(state));
}

type TriggerKind = "primary" | "fallback";

const controllers = new WeakMap<Document, TodayCardsController>();

class TodayCardsController {
  private readonly doc: Document;
  private readonly overlay: HTMLDivElement;
  private readonly dialog: HTMLElement;
  private readonly titleEl: HTMLHeadingElement;
  private readonly noticeEl: HTMLParagraphElement;
  private readonly closeBtn: HTMLButtonElement;
  private readonly bodyEl: HTMLDivElement;
  private readonly gridEl: HTMLUListElement;
  private readonly emptyEl: HTMLParagraphElement;
  private readonly triggers = new Set<HTMLElement>();
  readonly handle: ClassicTodayCardsHandle;

  private fallbackTrigger: HTMLElement | null = null;
  private dataHudFallbackEnabled = true;
  private view: TodayCardsView = INITIAL_VIEW;
  private latestSignature = JSON.stringify(INITIAL_VIEW);
  private renderedSignature = "";
  private hasState = false;
  private hasRendered = false;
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
    const target = ev.target as Element | null;
    if (!target || typeof target.closest !== "function") return;
    const trigger = target.closest<HTMLElement>("[data-today-open]");
    if (!trigger || !this.doc.documentElement.contains(trigger)) return;
    ev.preventDefault();
    if (this.openFlag) return;
    this.lastTrigger = trigger;
    this.openInternal(trigger);
  };

  private readonly handleKeyDown = (ev: KeyboardEvent): void => {
    if (!this.openFlag) return;
    if (ev.key === "Escape" || ev.key === "Esc") {
      ev.preventDefault();
      ev.stopPropagation();
      this.close();
      return;
    }
    if (ev.key === "Tab") {
      // There is exactly one interactive control inside this read-only panel.
      ev.preventDefault();
      this.focusClose();
    }
  };

  constructor(doc: Document) {
    this.doc = doc;

    this.overlay = this.createEl("div", "todaycards-overlay");
    this.overlay.hidden = true;

    this.dialog = this.createEl("section", "todaycards-dialog");
    this.dialog.id = TODAY_CARDS_DIALOG_ID;
    this.dialog.setAttribute("role", "dialog");
    this.dialog.setAttribute("aria-modal", "true");
    this.dialog.setAttribute("aria-labelledby", "todaycards-title");
    this.dialog.setAttribute("aria-describedby", "todaycards-notice");
    this.dialog.tabIndex = -1;

    const head = this.createEl("header", "todaycards-head");
    this.titleEl = this.createEl("h2", "todaycards-title", TODAY_CARDS_TITLE);
    this.titleEl.id = "todaycards-title";
    this.closeBtn = this.createEl("button", "todaycards-close", "×");
    this.closeBtn.type = "button";
    this.closeBtn.setAttribute("aria-label", "关闭今日牌");
    this.closeBtn.title = "关闭（Esc）";
    head.append(this.titleEl, this.closeBtn);

    this.noticeEl = this.createEl("p", "todaycards-notice", TODAY_CARDS_NOTICE);
    this.noticeEl.id = "todaycards-notice";

    this.bodyEl = this.createEl("div", "todaycards-body");
    this.gridEl = this.createEl("ul", "todaycards-grid");
    this.gridEl.setAttribute("aria-label", "今日三张牌");
    this.gridEl.hidden = true;
    this.emptyEl = this.createEl("p", "todaycards-empty", INITIAL_VIEW.reason);
    this.emptyEl.setAttribute("role", "status");
    this.bodyEl.append(this.gridEl, this.emptyEl);

    this.dialog.append(head, this.noticeEl, this.bodyEl);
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

  bindHost(host: HTMLElement, options: MountClassicTodayCardsOptions): void {
    this.onOpen = options.onOpen;
    this.onClose = options.onClose;
    this.setDataHudFallback(options.dataHudFallback !== false);

    const extra = options.triggers;
    if (extra) {
      const list: HTMLElement[] = Array.isArray(extra) ? extra : [extra as HTMLElement];
      for (const trigger of list) this.bindTrigger(trigger, "primary");
    }

    if (host.matches("button, [data-today-open], [role='button']")) {
      this.bindTrigger(host, "primary");
      return;
    }

    const existing = host.querySelector<HTMLElement>("[data-today-open]");
    if (existing) {
      this.bindTrigger(existing, "primary");
      return;
    }

    const btn = this.createEl("button", "todaycards-trigger", TODAY_CARDS_TRIGGER_TEXT);
    btn.type = "button";
    host.appendChild(btn);
    this.bindTrigger(btn, "primary");
  }

  update(state: GameState): void {
    if (this.destroyed) return;
    const view = todayCardsView(state);
    const signature = JSON.stringify(view);
    if (this.hasState && signature === this.latestSignature) return;

    this.view = view;
    this.latestSignature = signature;
    this.hasState = true;
    this.syncDataHudFallback();
    if (this.openFlag) this.renderIfChanged();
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
    this.renderIfChanged();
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
    if (el.dataset.todaycardsBound !== "1") el.dataset.todaycardsBound = "1";
    const className = kind === "primary" ? "todaycards-trigger" : "todaycards-data-trigger";
    if (!el.classList.contains(className)) el.classList.add(className);
    if (!el.hasAttribute("data-today-open")) el.setAttribute("data-today-open", kind);
    el.setAttribute("aria-controls", TODAY_CARDS_DIALOG_ID);
    el.setAttribute("aria-haspopup", "dialog");
    el.setAttribute("aria-expanded", String(this.openFlag));
    if (el.tagName === "BUTTON" && !el.hasAttribute("type")) el.setAttribute("type", "button");
    if (!el.hasAttribute("title")) el.title = "查看今日牌（只读预告，不可点打）";
    if (!(el.textContent ?? "").trim()) el.textContent = TODAY_CARDS_TRIGGER_TEXT;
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
      trigger = actions.querySelector<HTMLElement>(".todaycards-data-trigger");
      if (!trigger) {
        const btn = this.createEl("button", "todaycards-data-trigger", TODAY_CARDS_TRIGGER_TEXT);
        btn.type = "button";
        actions.appendChild(btn);
        trigger = btn;
      }
    }
    this.fallbackTrigger = trigger;
    this.bindTrigger(trigger, "fallback");
  }

  private renderIfChanged(): void {
    if (this.hasRendered && this.renderedSignature === this.latestSignature) return;
    this.renderView(this.view);
    this.renderedSignature = this.latestSignature;
    this.hasRendered = true;
  }

  private renderView(view: TodayCardsView): void {
    this.titleEl.textContent = view.title;
    this.noticeEl.textContent = view.notice;
    this.dialog.dataset.cardsState = view.ok ? "cards" : "empty";

    if (view.ok) {
      this.emptyEl.hidden = true;
      this.emptyEl.textContent = "";
      this.gridEl.hidden = false;
      this.gridEl.replaceChildren();
      for (const card of view.cards) this.gridEl.appendChild(this.renderCard(card));
    } else {
      this.gridEl.hidden = true;
      this.gridEl.replaceChildren();
      this.emptyEl.hidden = false;
      this.emptyEl.textContent = view.reason || view.emptyText;
    }
    this.bodyEl.scrollTop = 0;
  }

  private renderCard(card: TodayCardView): HTMLLIElement {
    const li = this.createEl("li", `todaycards-card ${card.available ? "is-ready" : "is-locked"}`);
    li.dataset.cardId = card.id;
    li.dataset.available = card.available ? "1" : "0";

    const top = this.createEl("div", "todaycards-card-top");
    const name = this.createEl("h3", "todaycards-card-name", card.name);
    const badge = this.createEl(
      "span",
      `todaycards-badge${card.available ? "" : " is-locked"}`,
      card.statusLabel,
    );
    top.append(name, badge);
    li.append(top, this.createEl("p", "todaycards-card-stake", card.stake));

    if (!card.available) {
      li.append(this.createEl("p", "todaycards-card-lock", card.lockText));
    }
    return li;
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
 * Mount the read-only classic "today cards" panel.
 *
 * - host may be a dedicated container (`<div id="todaycards">`) or a button
 *   (for example `<button data-today-open>今日牌</button>` in #topbar).
 * - The overlay is appended to document.body: #stage is CSS-scaled, so a fixed
 *   panel inside it would shrink on phone landscape instead of using the
 *   real viewport's CSS pixels.
 * - Calling this again for the same document reuses one controller and does
 *   not add another overlay. The returned handle is idempotent too.
 */
export function mountClassicTodayCards(
  host: HTMLElement,
  options: MountClassicTodayCardsOptions = {},
): ClassicTodayCardsHandle {
  let controller = controllers.get(host.ownerDocument);
  if (!controller) {
    controller = new TodayCardsController(host.ownerDocument);
    controllers.set(host.ownerDocument, controller);
  }
  controller.bindHost(host, options);
  return controller.handle;
}
