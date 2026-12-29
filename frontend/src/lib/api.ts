export type ToastKind = "info" | "ok" | "warn" | "error";

function hasHeaderCaseInsensitive(headers: Record<string, string>, name: string): boolean {
  const target = name.toLowerCase();
  return Object.keys(headers).some((k) => k.toLowerCase() === target);
}

export function mergeHeaders(extra: Record<string, string> = {}): Record<string, string> {
  const hdrs: Record<string, string> = {
    "X-Requested-With": "XMLHttpRequest",
    ...extra,
  };
  const tok = typeof window !== "undefined" ? String(window.evoApp?.getEntToken?.() || "").trim() : "";
  if (tok && !hasHeaderCaseInsensitive(hdrs, "authorization") && !hasHeaderCaseInsensitive(hdrs, "x-api-key")) {
    hdrs.Authorization = `Bearer ${tok}`;
  }
  return hdrs;
}

function handleUnauthorized(status: number, extra: Record<string, string> = {}): void {
  if (hasHeaderCaseInsensitive(extra, "x-api-key")) return;
  if (status === 401 && window.evoEdition === "Enterprise" && window.evoApp?.requireLogin) {
    window.evoApp.requireLogin();
  }
}

export function humanizeError(rawMsg: string, status: number): string {
  const s = String(rawMsg || "").trim();
  const low = s.toLowerCase();
  if (low.includes("admin role required")) {
    return "Chức năng này chỉ dành cho Quản trị viên (Admin).";
  }
  if (low.includes("is read-only and cannot invoke")) {
    return "Tài khoản vai trò Viewer chỉ có quyền xem, không thể thực hiện thao tác thay đổi dữ liệu.";
  }
  if (low.includes("enterprise sso bearer token required")) {
    return "Vui lòng đăng nhập Enterprise SSO để tiếp tục.";
  }
  if (low.includes("license user limit reached")) {
    return s.replace("License user limit reached", "Đã đạt giới hạn tài khoản của gói bản quyền");
  }
  if (low.includes("license tenant limit reached")) {
    return s.replace("License tenant limit reached", "Đã đạt giới hạn Tenant của gói bản quyền");
  }
  if (s) return s;
  if (status === 401) return "Phiên đăng nhập đã hết hạn hoặc thiếu xác thực (HTTP 401).";
  if (status === 403) return "Bạn không có quyền thực hiện thao tác này (HTTP 403).";
  if (status === 429) return "Quá nhiều yêu cầu trong thời gian ngắn, vui lòng thử lại sau (HTTP 429).";
  if (status >= 500) return `Lỗi máy chủ nội bộ (HTTP ${status}). Vui lòng thử lại.`;
  return `Lỗi yêu cầu (HTTP ${status})`;
}

async function extractError(res: Response): Promise<Error> {
  let raw = "";
  try {
    const text = await res.text();
    if (text) {
      try {
        const parsed = JSON.parse(text) as { detail?: unknown; error?: string; message?: string };
        if (typeof parsed.detail === "string") raw = parsed.detail;
        else if (Array.isArray(parsed.detail)) {
          raw = parsed.detail
            .map((d) => (typeof d === "object" && d && "msg" in d ? String((d as { msg: unknown }).msg) : String(d)))
            .join("; ");
        } else if (typeof parsed.error === "string") raw = parsed.error;
        else if (typeof parsed.message === "string") raw = parsed.message;
        else raw = text;
      } catch {
        raw = text;
      }
    }
  } catch {
    // ignore read failures
  }
  const err = new Error(humanizeError(raw, res.status));
  (err as Error & { status?: number }).status = res.status;
  return err;
}

export async function apiGet<T = unknown>(url: string, signal?: AbortSignal): Promise<T> {
  const res = await fetch(url, {
    credentials: "same-origin",
    headers: mergeHeaders(),
    signal,
  });
  if (!res.ok) {
    handleUnauthorized(res.status);
    throw await extractError(res);
  }
  return (await res.json()) as T;
}

export async function apiPost<T = unknown>(url: string, body: unknown = {}, signal?: AbortSignal): Promise<T> {
  const res = await fetch(url, {
    method: "POST",
    credentials: "same-origin",
    headers: mergeHeaders({ "Content-Type": "application/json" }),
    body: JSON.stringify(body),
    signal,
  });
  if (!res.ok) {
    handleUnauthorized(res.status);
    throw await extractError(res);
  }
  return (await res.json()) as T;
}

export async function apiDelete<T = unknown>(url: string): Promise<T> {
  const res = await fetch(url, {
    method: "DELETE",
    credentials: "same-origin",
    headers: mergeHeaders(),
  });
  if (!res.ok) {
    handleUnauthorized(res.status);
    throw await extractError(res);
  }
  return (await res.json()) as T;
}

export async function apiUpload<T = unknown>(url: string, formData: FormData): Promise<T> {
  const res = await fetch(url, {
    method: "POST",
    credentials: "same-origin",
    headers: mergeHeaders(),
    body: formData,
  });
  if (!res.ok) {
    handleUnauthorized(res.status);
    throw await extractError(res);
  }
  return (await res.json()) as T;
}

function dispatchSseBlock(block: string, onEvent: (ev: string, data: Record<string, unknown>) => void): void {
  let evName = "message";
  const dataLines: string[] = [];
  for (const line of block.split("\n")) {
    if (line.startsWith("event:")) evName = line.slice(6).trim();
    else if (line.startsWith("data:")) dataLines.push(line.slice(5).trim());
  }
  const dataStr = dataLines.join("\n");
  if (!dataStr) return;
  try {
    onEvent(evName, JSON.parse(dataStr) as Record<string, unknown>);
  } catch {
    onEvent(evName, { raw: dataStr });
  }
}

export async function streamPostSSE(
  url: string,
  body: Record<string, unknown>,
  onEvent: (ev: string, data: Record<string, unknown>) => void,
  signal?: AbortSignal
): Promise<void> {
  const res = await fetch(url, {
    method: "POST",
    credentials: "same-origin",
    headers: mergeHeaders({ "Content-Type": "application/json" }),
    body: JSON.stringify(body),
    signal,
  });
  if (!res.ok || !res.body) {
    handleUnauthorized(res.status);
    throw await extractError(res);
  }
  const reader = res.body.getReader();
  const decoder = new TextDecoder("utf-8");
  let buffer = "";
  while (true) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true }).replace(/\r\n/g, "\n");
    const chunks = buffer.split("\n\n");
    buffer = chunks.pop() || "";
    for (const block of chunks) {
      if (block.trim()) dispatchSseBlock(block, onEvent);
    }
  }
  if (buffer.trim()) {
    dispatchSseBlock(buffer, onEvent);
  }
}

export function showToast(msg: string, kind: ToastKind = "info"): void {
  const host = document.getElementById("toast-container");
  if (!host) return;
  const icons: Record<ToastKind, string> = { ok: "✅", warn: "⚠️", error: "❌", info: "ℹ️" };
  const text = String(msg || "");
  const hasIcon = /^[✅⚠️❌ℹ️🎉🔒🔓🔍🧹💾🚀⚡📋🤖🛡️📚]/.test(text.trim());
  const el = document.createElement("div");
  el.className = `toast ${kind}`;
  el.textContent = hasIcon ? text : `${icons[kind]} ${text}`;
  el.onclick = () => el.remove();
  host.appendChild(el);
  window.setTimeout(() => el.remove(), 4500);
}

export async function copyToClipboard(text: string, label = "Nội dung"): Promise<void> {
  try {
    await navigator.clipboard.writeText(text);
    showToast(`Đã sao chép ${label}!`, "ok");
  } catch {
    const ta = document.createElement("textarea");
    ta.value = text;
    document.body.appendChild(ta);
    ta.select();
    document.execCommand("copy");
    ta.remove();
    showToast(`Đã sao chép ${label}!`, "ok");
  }
}
