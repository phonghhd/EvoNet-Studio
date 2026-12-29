/**
 * Zero-CDN Accessible Promise-Based Dialog Modals (`uiConfirm`, `uiPrompt`)
 * and Reusable Modal Keyboard Focus-Trap (`createFocusTrap`, `getFocusableElements`).
 * Replaces blocking native window.confirm() / window.prompt() calls with
 * WCAG-compliant dialogs (role="dialog", aria-modal="true", Tab focus-trap, Escape/Enter, focus restoration).
 */

const FOCUSABLE_SELECTOR = [
  "a[href]",
  "area[href]",
  "button:not([disabled])",
  'input:not([disabled]):not([type="hidden"])',
  "select:not([disabled])",
  "textarea:not([disabled])",
  '[tabindex]:not([tabindex="-1"])',
].join(", ");

function _isElementVisibleInContainer(el, container) {
  if (!el) return false;
  if (el.hidden || el.getAttribute?.("aria-hidden") === "true") return false;
  let cur = el;
  while (cur && cur !== container) {
    if (cur.style && cur.style.display === "none") return false;
    if (cur.classList && cur.classList.contains("subpanel") && !cur.classList.contains("active")) {
      return false;
    }
    cur = cur.parentElement;
  }
  return true;
}

export function getFocusableElements(container) {
  if (!container || typeof container.querySelectorAll !== "function") return [];
  return Array.from(container.querySelectorAll(FOCUSABLE_SELECTOR)).filter((el) =>
    _isElementVisibleInContainer(el, container)
  );
}

/**
 * Create a reusable WCAG keyboard focus-trap for any static or dynamic dialog modal.
 * Handles Tab / Shift+Tab focus cycling, optional Escape-to-close, and restoring
 * focus back to the element that opened the modal upon deactivation.
 */
export function createFocusTrap(modalEl, opts = {}) {
  const { onEscape = null, initialFocus = null } = opts || {};
  let active = false;
  let prevFocus = null;

  const onKeyDown = (e) => {
    if (!active) return;
    if (e.key === "Escape") {
      if (typeof onEscape === "function") {
        e.preventDefault();
        onEscape(e);
      }
      return;
    }
    if (e.key !== "Tab") return;
    const focusables = getFocusableElements(modalEl);
    if (!focusables.length) {
      e.preventDefault();
      if (modalEl && typeof modalEl.focus === "function") {
        try {
          modalEl.focus();
        } catch (_) {}
      }
      return;
    }
    const first = focusables[0];
    const last = focusables[focusables.length - 1];
    const current = typeof document !== "undefined" ? document.activeElement : null;
    const inside = modalEl && typeof modalEl.contains === "function" ? modalEl.contains(current) : false;
    if (e.shiftKey) {
      if (current === first || !inside) {
        e.preventDefault();
        last.focus();
      }
    } else if (current === last || !inside) {
      e.preventDefault();
      first.focus();
    }
  };

  return {
    activate(focusTarget = null) {
      if (active) return;
      active = true;
      prevFocus = typeof document !== "undefined" ? document.activeElement : null;
      if (modalEl && typeof modalEl.setAttribute === "function" && !modalEl.hasAttribute?.("tabindex")) {
        modalEl.setAttribute("tabindex", "-1");
      }
      if (typeof document !== "undefined" && typeof document.addEventListener === "function") {
        document.addEventListener("keydown", onKeyDown, true);
      }
      const resolvedInitial =
        focusTarget ||
        (typeof initialFocus === "function" ? initialFocus() : initialFocus) ||
        getFocusableElements(modalEl)[0] ||
        modalEl;
      if (resolvedInitial && typeof resolvedInitial.focus === "function") {
        try {
          resolvedInitial.focus();
        } catch (_) {}
      }
    },
    deactivate({ restoreFocus = true } = {}) {
      if (!active) return;
      active = false;
      if (typeof document !== "undefined" && typeof document.removeEventListener === "function") {
        document.removeEventListener("keydown", onKeyDown, true);
      }
      const target = prevFocus;
      prevFocus = null;
      if (restoreFocus && target && typeof target.focus === "function" && target.isConnected !== false) {
        try {
          target.focus();
        } catch (_) {}
      }
    },
    isActive() {
      return active;
    },
  };
}

function _createDialogBackdrop() {
  const backdrop = document.createElement("div");
  backdrop.className = "modal-backdrop evo-dialog-backdrop";
  backdrop.setAttribute("role", "dialog");
  backdrop.setAttribute("aria-modal", "true");
  backdrop.style.display = "flex";
  return backdrop;
}

export function uiConfirm(message, opts = {}) {
  const {
    title = "Xác nhận thao tác",
    confirmText = "Xác nhận",
    cancelText = "Hủy",
    danger = false,
  } = opts || {};

  return new Promise((resolve) => {
    const backdrop = _createDialogBackdrop();
    const card = document.createElement("div");
    card.className = "modal-card evo-dialog-card";

    const h = document.createElement("h3");
    h.className = "evo-dialog-title";
    h.textContent = title;
    const titleId = `evo-dlg-title-${Date.now()}-${Math.floor(Math.random() * 1000)}`;
    h.id = titleId;
    backdrop.setAttribute("aria-labelledby", titleId);

    const p = document.createElement("p");
    p.className = "evo-dialog-msg";
    p.textContent = String(message || "");

    const actions = document.createElement("div");
    actions.className = "btn-row evo-dialog-actions";

    const btnCancel = document.createElement("button");
    btnCancel.type = "button";
    btnCancel.className = "btn btn-outline";
    btnCancel.textContent = cancelText;

    const btnOk = document.createElement("button");
    btnOk.type = "button";
    btnOk.className = danger ? "btn btn-danger" : "btn btn-ok";
    btnOk.textContent = confirmText;

    actions.appendChild(btnCancel);
    actions.appendChild(btnOk);
    card.appendChild(h);
    card.appendChild(p);
    card.appendChild(actions);
    backdrop.appendChild(card);

    let done = false;
    const trap = createFocusTrap(backdrop, {
      initialFocus: btnOk,
      onEscape: () => finish(false),
    });

    const finish = (val) => {
      if (done) return;
      done = true;
      trap.deactivate({ restoreFocus: true });
      backdrop.remove();
      resolve(Boolean(val));
    };

    btnCancel.addEventListener("click", () => finish(false));
    btnOk.addEventListener("click", () => finish(true));
    backdrop.addEventListener("click", (e) => {
      if (e.target === backdrop) finish(false);
    });

    document.body.appendChild(backdrop);
    trap.activate(btnOk);
  });
}

export function uiPrompt(message, defaultValue = "", opts = {}) {
  const {
    title = "Nhập thông tin",
    confirmText = "Lưu",
    cancelText = "Hủy",
    placeholder = "",
    inputType = "text",
  } = opts || {};

  return new Promise((resolve) => {
    const backdrop = _createDialogBackdrop();
    const card = document.createElement("div");
    card.className = "modal-card evo-dialog-card";

    const h = document.createElement("h3");
    h.className = "evo-dialog-title";
    h.textContent = title;
    const titleId = `evo-dlg-title-${Date.now()}-${Math.floor(Math.random() * 1000)}`;
    h.id = titleId;
    backdrop.setAttribute("aria-labelledby", titleId);

    const field = document.createElement("div");
    field.className = "field";
    const inputId = `evo-dlg-input-${Date.now()}-${Math.floor(Math.random() * 1000)}`;
    const lbl = document.createElement("label");
    lbl.setAttribute("for", inputId);
    lbl.className = "evo-dialog-msg";
    lbl.textContent = String(message || "");

    const input = document.createElement("input");
    input.type = inputType;
    input.id = inputId;
    input.value = defaultValue == null ? "" : String(defaultValue);
    if (placeholder) input.placeholder = placeholder;

    field.appendChild(lbl);
    field.appendChild(input);

    const actions = document.createElement("div");
    actions.className = "btn-row evo-dialog-actions";

    const btnCancel = document.createElement("button");
    btnCancel.type = "button";
    btnCancel.className = "btn btn-outline";
    btnCancel.textContent = cancelText;

    const btnOk = document.createElement("button");
    btnOk.type = "button";
    btnOk.className = "btn btn-ok";
    btnOk.textContent = confirmText;

    actions.appendChild(btnCancel);
    actions.appendChild(btnOk);
    card.appendChild(h);
    card.appendChild(field);
    card.appendChild(actions);
    backdrop.appendChild(card);

    let done = false;
    const trap = createFocusTrap(backdrop, {
      initialFocus: input,
      onEscape: () => finish(null),
    });

    const onEnter = (e) => {
      if (e.key === "Enter") {
        e.preventDefault();
        finish(input.value);
      }
    };

    const finish = (val) => {
      if (done) return;
      done = true;
      input.removeEventListener("keydown", onEnter);
      trap.deactivate({ restoreFocus: true });
      backdrop.remove();
      resolve(val);
    };

    input.addEventListener("keydown", onEnter);
    btnCancel.addEventListener("click", () => finish(null));
    btnOk.addEventListener("click", () => finish(input.value));
    backdrop.addEventListener("click", (e) => {
      if (e.target === backdrop) finish(null);
    });

    document.body.appendChild(backdrop);
    trap.activate(input);
    input.select();
  });
}
