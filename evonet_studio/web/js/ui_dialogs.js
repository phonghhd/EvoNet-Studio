/**
 * Zero-CDN Accessible Promise-Based Dialog Modals (`uiConfirm`, `uiPrompt`)
 * Replaces blocking native window.confirm() / window.prompt() calls with
 * WCAG-compliant dialogs (role="dialog", aria-modal="true", Escape/Enter, focus management).
 */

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
    const prevFocus = document.activeElement;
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
    const finish = (val) => {
      if (done) return;
      done = true;
      document.removeEventListener("keydown", onKey);
      backdrop.remove();
      if (prevFocus && typeof prevFocus.focus === "function") {
        try {
          prevFocus.focus();
        } catch (_) {}
      }
      resolve(Boolean(val));
    };

    const onKey = (e) => {
      if (e.key === "Escape") {
        e.preventDefault();
        finish(false);
      }
    };

    btnCancel.addEventListener("click", () => finish(false));
    btnOk.addEventListener("click", () => finish(true));
    backdrop.addEventListener("click", (e) => {
      if (e.target === backdrop) finish(false);
    });
    document.addEventListener("keydown", onKey);

    document.body.appendChild(backdrop);
    btnOk.focus();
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
    const prevFocus = document.activeElement;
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
    const finish = (val) => {
      if (done) return;
      done = true;
      document.removeEventListener("keydown", onKey);
      backdrop.remove();
      if (prevFocus && typeof prevFocus.focus === "function") {
        try {
          prevFocus.focus();
        } catch (_) {}
      }
      resolve(val);
    };

    const onKey = (e) => {
      if (e.key === "Escape") {
        e.preventDefault();
        finish(null);
      } else if (e.key === "Enter") {
        e.preventDefault();
        finish(input.value);
      }
    };

    btnCancel.addEventListener("click", () => finish(null));
    btnOk.addEventListener("click", () => finish(input.value));
    backdrop.addEventListener("click", (e) => {
      if (e.target === backdrop) finish(null);
    });
    document.addEventListener("keydown", onKey);

    document.body.appendChild(backdrop);
    input.focus();
    input.select();
  });
}
