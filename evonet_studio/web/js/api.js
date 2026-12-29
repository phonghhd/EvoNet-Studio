// API & SSE utilities + Zero-Dependency Canvas renderers for EvoNet-Studio Pro
import {
  createFocusTrap as _createFocusTrap,
  getFocusableElements as _getFocusableElements,
  uiConfirm as _uiConfirm,
  uiPrompt as _uiPrompt,
} from "./ui_dialogs.js?v=3.0";

export const createFocusTrap = _createFocusTrap;
export const getFocusableElements = _getFocusableElements;
export const uiConfirm = _uiConfirm;
export const uiPrompt = _uiPrompt;

export function esc(str) {
  return String(str ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

export function toast(msg, kind = "info") {
  const host = document.getElementById("toast-container");
  if (!host) return;
  const icons = { ok: "✅", warn: "⚠️", error: "❌", info: "ℹ️" };
  const text = String(msg || "");
  const hasLeadingIcon = /^[✅⚠️❌ℹ️🎉🔒🔓🔍🧹💾🚀⚡📋🤖🛡️]/.test(text.trim());
  const el = document.createElement("div");
  el.className = `toast ${kind}`;
  el.style.cursor = "pointer";
  el.title = "Nhấn để đóng thông báo";
  el.textContent = hasLeadingIcon ? text : `${icons[kind] || "ℹ️"} ${text}`;
  el.onclick = () => el.remove();
  host.appendChild(el);
  setTimeout(() => el.remove(), 4500);
}

const ENT_TOKEN_KEY = "evonet_ent_jwt";
// Never persist Enterprise session JWTs in sessionStorage/localStorage (prevents XSS exfiltration;
// browser sessions authenticate via HttpOnly; SameSite=Strict `evonet_session` cookie across tabs).
let _inMemoryEntToken = "";
try {
  if (typeof sessionStorage !== "undefined") sessionStorage.removeItem(ENT_TOKEN_KEY);
} catch (_) {}

export function getEntToken() {
  return _inMemoryEntToken;
}

export function setEntToken(token) {
  _inMemoryEntToken = token ? String(token) : "";
  try {
    if (typeof sessionStorage !== "undefined") sessionStorage.removeItem(ENT_TOKEN_KEY);
  } catch (_) {}
}

export function hasEntSession() {
  return Boolean((typeof window !== "undefined" && window.evoUser) || _inMemoryEntToken);
}

// Lightweight cross-view Event Bus (dataset:changed, model:trained, tenant:changed, auth:changed)
const _busListeners = new Map();
export const evoBus = {
  on(event, fn) {
    if (!event || typeof fn !== "function") return () => {};
    if (!_busListeners.has(event)) _busListeners.set(event, new Set());
    _busListeners.get(event).add(fn);
    return () => evoBus.off(event, fn);
  },
  off(event, fn) {
    const set = _busListeners.get(event);
    if (set) set.delete(fn);
  },
  emit(event, detail = {}) {
    const set = _busListeners.get(event);
    if (!set) return;
    for (const fn of Array.from(set)) {
      try {
        fn(detail);
      } catch (_) {}
    }
  },
};
if (typeof window !== "undefined") {
  window.evoBus = evoBus;
}

function isExplicitApiKeyHeaders(extra = {}) {
  return Object.keys(extra || {}).some((k) => k.toLowerCase() === "x-api-key");
}

function mergeAuthHeaders(extra = {}) {
  const hdrs = { "X-Requested-With": "XMLHttpRequest", ...extra };
  const tok = getEntToken();
  const hasAuth = Object.keys(hdrs).some((k) => k.toLowerCase() === "authorization");
  if (tok && !hasAuth && !isExplicitApiKeyHeaders(hdrs)) {
    hdrs.Authorization = `Bearer ${tok}`;
  }
  return hdrs;
}

function handleUnauthorized(status, extraHeaders = {}) {
  if (isExplicitApiKeyHeaders(extraHeaders)) {
    return;
  }
  if (status === 401 && window.evoEdition === "Enterprise" && window.evoApp && window.evoApp.requireLogin) {
    window.evoApp.requireLogin();
  }
}

function humanizeApiError(rawMsg, status) {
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
  return s || `Lỗi máy chủ (HTTP ${status})`;
}

async function extractApiError(res) {
  let raw = "";
  try {
    const ct = (res.headers.get("content-type") || "").toLowerCase();
    const txt = await res.text();
    if (txt) {
      if (ct.includes("application/json") || txt.trim().startsWith("{")) {
        try {
          const parsed = JSON.parse(txt);
          if (typeof parsed.detail === "string") raw = parsed.detail;
          else if (Array.isArray(parsed.detail) && parsed.detail[0]?.msg) raw = parsed.detail.map((d) => d.msg).join("; ");
          else if (typeof parsed.error === "string") raw = parsed.error;
          else if (typeof parsed.message === "string") raw = parsed.message;
          else raw = txt;
        } catch (_) {
          raw = txt;
        }
      } else {
        raw = txt;
      }
    }
  } catch (_) {}
  const err = new Error(humanizeApiError(raw, res.status));
  err.status = res.status;
  return err;
}

export async function apiGet(url, headers = {}) {
  const res = await fetch(url, { credentials: "same-origin", headers: mergeAuthHeaders(headers) });
  if (!res.ok) {
    handleUnauthorized(res.status, headers);
    throw await extractApiError(res);
  }
  const ct = res.headers.get("content-type") || "";
  return ct.includes("application/json") ? await res.json() : await res.text();
}

export async function apiPost(url, body = {}, headers = {}) {
  const res = await fetch(url, {
    method: "POST",
    credentials: "same-origin",
    headers: mergeAuthHeaders({ "Content-Type": "application/json", ...headers }),
    body: JSON.stringify(body),
  });
  if (!res.ok) {
    handleUnauthorized(res.status, headers);
    throw await extractApiError(res);
  }
  return await res.json();
}

export async function apiPut(url, body = {}, headers = {}) {
  const res = await fetch(url, {
    method: "PUT",
    credentials: "same-origin",
    headers: mergeAuthHeaders({ "Content-Type": "application/json", ...headers }),
    body: JSON.stringify(body),
  });
  if (!res.ok) {
    handleUnauthorized(res.status, headers);
    throw await extractApiError(res);
  }
  return await res.json();
}

export async function downloadAuthUrl(url, fallbackFilename = "export.csv") {
  const res = await fetch(url, { credentials: "same-origin", headers: mergeAuthHeaders() });
  if (!res.ok) {
    handleUnauthorized(res.status);
    throw await extractApiError(res);
  }
  const cd = res.headers.get("content-disposition") || "";
  const match = cd.match(/filename="?([^"]+)"?/i);
  const filename = (match && match[1]) || fallbackFilename;
  const blob = await res.blob();
  const objUrl = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = objUrl;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(objUrl);
  toast(`Đã tải xuống ${filename}!`, "ok");
}

export async function apiDelete(url, headers = {}) {
  const res = await fetch(url, {
    method: "DELETE",
    credentials: "same-origin",
    headers: mergeAuthHeaders(headers),
  });
  if (!res.ok) {
    handleUnauthorized(res.status, headers);
    throw await extractApiError(res);
  }
  return await res.json();
}

export async function downloadFile(relPath) {
  if (!relPath) return toast("Không có đường dẫn file để tải!", "error");
  try {
    const res = await fetch(`/api/files/download?path=${encodeURIComponent(relPath)}`, {
      credentials: "same-origin",
      headers: mergeAuthHeaders(),
    });
    if (!res.ok) {
      handleUnauthorized(res.status);
      throw await extractApiError(res);
    }
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = relPath.split("/").pop() || "artifact";
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
    toast(`Đang tải ${a.download}...`, "ok");
  } catch (e) {
    toast(`Tải file thất bại: ${e.message}`, "error");
  }
}

export async function copyText(text, label = "Nội dung") {
  try {
    await navigator.clipboard.writeText(text);
    toast(`Đã sao chép ${label}!`, "ok");
  } catch (_) {
    const ta = document.createElement("textarea");
    ta.value = text;
    document.body.appendChild(ta);
    ta.select();
    document.execCommand("copy");
    ta.remove();
    toast(`Đã sao chép ${label}!`, "ok");
  }
}

export function renderMetricCard(label, value, maxVal = 1.0, suffix = "") {
  const num = Number(value);
  const valid = Number.isFinite(num);
  const pct = valid ? Math.max(0, Math.min(100, (num / maxVal) * 100)) : 0;
  const cls = pct >= 75 ? "ok" : pct >= 50 ? "warn" : "danger";
  const disp = valid ? (maxVal === 1.0 ? `${(num * 100).toFixed(1)}%` : `${num.toFixed(2)}${suffix}`) : "N/A";
  return `
    <div class="metric-card">
      <div class="metric-label">${esc(label)}</div>
      <div class="metric-val">${esc(disp)}</div>
      <div class="bar-track"><div class="bar-fill ${cls}" style="width:${pct}%"></div></div>
    </div>
  `;
}

export async function apiUpload(url, formData) {
  const res = await fetch(url, { method: "POST", credentials: "same-origin", headers: mergeAuthHeaders(), body: formData });
  if (!res.ok) {
    handleUnauthorized(res.status);
    throw await extractApiError(res);
  }
  return await res.json();
}

const _activeEventSources = new Set();

export function closeAllEventStreams() {
  for (const es of _activeEventSources) {
    try {
      es.close();
    } catch (_) {}
  }
  _activeEventSources.clear();
}

function _dispatchSseBlock(block, onEvent) {
  let evName = "message";
  const dataLines = [];
  for (const line of block.split("\n")) {
    if (line.startsWith("event:")) evName = line.slice(6).trim();
    else if (line.startsWith("data:")) dataLines.push(line.slice(5).trim());
  }
  const dataStr = dataLines.join("\n");
  if (!dataStr) return;
  try {
    onEvent(evName, JSON.parse(dataStr));
  } catch (_) {
    onEvent(evName, { raw: dataStr });
  }
}

export function streamJobSSE(jobId, handlers = {}) {
  const controller = new AbortController();
  let closed = false;
  const handle = {
    close() {
      if (closed) return;
      closed = true;
      _activeEventSources.delete(handle);
      try {
        controller.abort();
      } catch (_) {}
    },
  };
  _activeEventSources.add(handle);

  const onEvent = (evName, payload) => {
    if (evName === "log" && handlers.onLog) handlers.onLog(payload);
    else if (evName === "loss" && handlers.onLoss) handlers.onLoss(payload);
    else if (evName === "status" && handlers.onStatus) handlers.onStatus(payload);
    else if (evName === "done") {
      if (handlers.onDone) handlers.onDone(payload);
      handle.close();
    } else if (evName === "error" && handlers.onError) {
      handlers.onError(new Error(payload?.error || "Job stream error"));
      handle.close();
    }
  };

  (async () => {
    try {
      const res = await fetch(`/api/jobs/${encodeURIComponent(jobId)}/stream`, {
        method: "GET",
        headers: mergeAuthHeaders({ Accept: "text/event-stream" }),
        signal: controller.signal,
      });
      if (!res.ok || !res.body) {
        handleUnauthorized(res.status);
        const err = await extractApiError(res);
        if (handlers.onError) handlers.onError(err);
        handle.close();
        return;
      }
      const reader = res.body.getReader();
      const decoder = new TextDecoder("utf-8");
      let buffer = "";
      while (!closed) {
        const { value, done } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true }).replace(/\r\n/g, "\n");
        const chunks = buffer.split("\n\n");
        buffer = chunks.pop() || "";
        for (const block of chunks) {
          if (block.trim()) _dispatchSseBlock(block, onEvent);
        }
      }
      if (!closed && buffer.trim()) {
        _dispatchSseBlock(buffer, onEvent);
      }
    } catch (err) {
      if (!closed && err?.name !== "AbortError" && handlers.onError) {
        handlers.onError(err);
      }
    } finally {
      handle.close();
    }
  })();

  return handle;
}

export async function streamPostSSE(url, body, onEvent, options = {}) {
  const controller = new AbortController();
  const extSignal = options && options.signal ? options.signal : null;
  const onExtAbort = () => controller.abort();
  if (extSignal) {
    if (extSignal.aborted) controller.abort();
    else extSignal.addEventListener("abort", onExtAbort, { once: true });
  }
  const handle = {
    close() {
      _activeEventSources.delete(handle);
      try {
        controller.abort();
      } catch (_) {}
    },
  };
  _activeEventSources.add(handle);
  try {
    const res = await fetch(url, {
      method: "POST",
      credentials: "same-origin",
      headers: mergeAuthHeaders({ "Content-Type": "application/json" }),
      body: JSON.stringify(body),
      signal: controller.signal,
    });
    if (!res.ok || !res.body) {
      handleUnauthorized(res.status);
      throw await extractApiError(res);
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
        if (block.trim()) _dispatchSseBlock(block, onEvent);
      }
    }
    if (buffer.trim()) {
      _dispatchSseBlock(buffer, onEvent);
    }
  } finally {
    if (extSignal) extSignal.removeEventListener("abort", onExtAbort);
    _activeEventSources.delete(handle);
  }
}

export function drawLossChart(canvas, points) {
  if (!canvas) return;
  const ctx = canvas.getContext("2d");
  const w = canvas.width;
  const h = canvas.height;
  ctx.clearRect(0, 0, w, h);
  ctx.fillStyle = "#060a14";
  ctx.fillRect(0, 0, w, h);

  // Grid
  ctx.strokeStyle = "rgba(148,163,184,0.14)";
  ctx.lineWidth = 1;
  for (let i = 1; i <= 4; i++) {
    const y = (h / 5) * i;
    ctx.beginPath();
    ctx.moveTo(45, y);
    ctx.lineTo(w - 16, y);
    ctx.stroke();
  }

  if (!points || !points.length) {
    ctx.fillStyle = "#64748b";
    ctx.font = "13px sans-serif";
    ctx.fillText("Chưa có dữ liệu Loss — khởi chạy huấn luyện để xem đường cong trực tiếp", 24, h / 2);
    return;
  }

  const losses = points.map((p) => Number(p.loss ?? 0));
  const minL = Math.min(...losses);
  const maxL = Math.max(...losses);
  const span = Math.max(1e-6, maxL - minL);

  ctx.strokeStyle = "#a78bfa";
  ctx.lineWidth = 2.5;
  ctx.beginPath();
  points.forEach((p, idx) => {
    const x = 48 + (idx / Math.max(1, points.length - 1)) * (w - 72);
    const y = h - 24 - ((Number(p.loss) - minL) / span) * (h - 48);
    if (idx === 0) ctx.moveTo(x, y);
    else ctx.lineTo(x, y);
  });
  ctx.stroke();

  ctx.fillStyle = "#94a3b8";
  ctx.font = "11px monospace";
  ctx.fillText(`max ${maxL.toFixed(4)}`, 6, 18);
  ctx.fillText(`min ${minL.toFixed(4)}`, 6, h - 10);
  ctx.fillStyle = "#34d399";
  ctx.fillText(`steps: ${points.length}`, w - 95, 18);
}

export function drawKnowledgeGraph(canvas, graphData) {
  if (!canvas) return;
  const ctx = canvas.getContext("2d");
  const w = canvas.width;
  const h = canvas.height;
  ctx.clearRect(0, 0, w, h);
  ctx.fillStyle = "#060a14";
  ctx.fillRect(0, 0, w, h);

  const nodes = (graphData && graphData.nodes) || [];
  const edges = (graphData && graphData.edges) || [];
  if (!nodes.length) {
    ctx.fillStyle = "#64748b";
    ctx.font = "13px sans-serif";
    ctx.fillText("Đồ thị tri thức trống — nạp tài liệu RAG để trích xuất thực thể tự động", 20, h / 2);
    return;
  }

  const cx = w / 2;
  const cy = h / 2;
  const radius = Math.min(w, h) * 0.36;
  const pos = {};
  nodes.forEach((n, idx) => {
    const angle = (idx / Math.max(1, nodes.length)) * Math.PI * 2;
    pos[n.id] = {
      x: cx + Math.cos(angle) * radius,
      y: cy + Math.sin(angle) * radius,
      label: n.label || n.id,
    };
  });

  // Edges
  ctx.strokeStyle = "rgba(139, 92, 246, 0.55)";
  ctx.lineWidth = 1.4;
  ctx.font = "10px sans-serif";
  edges.forEach((e) => {
    const a = pos[e.source];
    const b = pos[e.target];
    if (!a || !b) return;
    ctx.beginPath();
    ctx.moveTo(a.x, a.y);
    ctx.lineTo(b.x, b.y);
    ctx.stroke();
    if (e.label) {
      ctx.fillStyle = "#94a3b8";
      ctx.fillText(e.label.slice(0, 18), (a.x + b.x) / 2, (a.y + b.y) / 2 - 4);
    }
  });

  // Nodes
  Object.values(pos).forEach((p) => {
    ctx.beginPath();
    ctx.arc(p.x, p.y, 8, 0, Math.PI * 2);
    ctx.fillStyle = "#10b981";
    ctx.fill();
    ctx.strokeStyle = "#ecfdf5";
    ctx.lineWidth = 1.2;
    ctx.stroke();
    ctx.fillStyle = "#e2e8f0";
    ctx.font = "11px sans-serif";
    ctx.fillText(p.label.slice(0, 22), p.x + 11, p.y + 4);
  });
}

export function withToastError(fn) {
  return async (...args) => {
    try {
      return await fn(...args);
    } catch (err) {
      toast((err && err.message) || String(err), "error");
    }
  };
}

export function bindSubtabs(rootEl) {
  if (!rootEl) return;
  rootEl.querySelectorAll(".subtabs").forEach((bar) => {
    bar.setAttribute("role", "tablist");
  });
  const btns = rootEl.querySelectorAll(".subtab-btn");
  const panels = rootEl.querySelectorAll(".subpanel");
  btns.forEach((btn) => {
    const target = btn.dataset.sub;
    btn.setAttribute("role", "tab");
    btn.setAttribute("aria-selected", btn.classList.contains("active") ? "true" : "false");
    if (target) btn.setAttribute("aria-controls", `sub-${target}`);
    btn.addEventListener("click", () => {
      btns.forEach((b) => {
        const isActive = b === btn;
        b.classList.toggle("active", isActive);
        b.setAttribute("aria-selected", isActive ? "true" : "false");
      });
      panels.forEach((p) => {
        const isShown = p.id === `sub-${target}`;
        p.classList.toggle("active", isShown);
        p.setAttribute("aria-hidden", isShown ? "false" : "true");
      });
    });
  });
  panels.forEach((p) => {
    p.setAttribute("role", "tabpanel");
    p.setAttribute("aria-hidden", p.classList.contains("active") ? "false" : "true");
  });
}

export function enhanceFormAccessibility(rootEl) {
  if (!rootEl || !rootEl.querySelectorAll) return;
  rootEl.querySelectorAll("label:not([for])").forEach((lbl) => {
    // Skip labels wrapping a checkbox/radio directly (implicit association)
    const nestedCtrl = lbl.querySelector("input, select, textarea");
    if (nestedCtrl) {
      if (nestedCtrl.id) lbl.setAttribute("for", nestedCtrl.id);
      return;
    }
    const parent = lbl.parentElement;
    if (!parent) return;
    const ctrl = parent.querySelector("input[id], select[id], textarea[id]");
    if (ctrl && ctrl.id) {
      lbl.setAttribute("for", ctrl.id);
    }
  });
}

// =========================================================================
// Modern UTF-8 Base64 Helpers (TextEncoder / TextDecoder)
// =========================================================================
export function utf8ToBase64(text) {
  const bytes = new TextEncoder().encode(String(text ?? ""));
  let bin = "";
  const chunkSize = 0x8000;
  for (let i = 0; i < bytes.length; i += chunkSize) {
    bin += String.fromCharCode(...bytes.subarray(i, i + chunkSize));
  }
  return btoa(bin);
}

export function base64ToUtf8(b64) {
  const bin = atob(String(b64 || ""));
  const bytes = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i += 1) {
    bytes[i] = bin.charCodeAt(i);
  }
  return new TextDecoder("utf-8").decode(bytes);
}

// =========================================================================
// XSS-Safe Zero-Dependency Markdown Renderer & Citation Helpers
// =========================================================================
function formatInlineMd(escapedLine) {
  let out = escapedLine;
  // Inline code first so markers inside backticks stay untouched
  const codeSlots = [];
  out = out.replace(/`([^`]+)`/g, (_m, code) => {
    const idx = codeSlots.length;
    codeSlots.push(`<code class="md-inline-code">${code}</code>`);
    return `\u0000CODE${idx}\u0000`;
  });
  out = out.replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>");
  out = out.replace(/(^|[^*])\*([^*\n]+)\*/g, "$1<em>$2</em>");
  // Highlight inline numeric citations like [1], [2]
  out = out.replace(/\[(\d{1,2})\]/g, `<span class="cite-inline">[$1]</span>`);
  out = out.replace(/\u0000CODE(\d+)\u0000/g, (_m, i) => codeSlots[Number(i)] || "");
  return out;
}

export function renderMarkdown(rawText) {
  const src = String(rawText ?? "");
  if (!src.trim()) return "";

  // Extract fenced code blocks before escaping rest (code contents are escaped too!)
  const blocks = [];
  const withPlaceholders = src.replace(/```([a-zA-Z0-9_+-]*)\n?([\s\S]*?)```/g, (_m, lang, code) => {
    const idx = blocks.length;
    const cleanCode = String(code || "").replace(/\n$/, "");
    const langLabel = lang ? esc(lang) : "code";
    blocks.push(
      `<div class="md-code-wrap"><div class="md-code-head"><span>${langLabel}</span><button type="button" class="btn-md-copy" data-copy-b64="${utf8ToBase64(cleanCode)}">📋 Copy</button></div><pre><code>${esc(cleanCode)}</code></pre></div>`
    );
    return `\n\u0000BLOCK${idx}\u0000\n`;
  });

  const lines = withPlaceholders.split(/\r?\n/);
  const html = [];
  let inUl = false;
  let inOl = false;
  let inTable = false;

  const closeLists = () => {
    if (inUl) { html.push("</ul>"); inUl = false; }
    if (inOl) { html.push("</ol>"); inOl = false; }
    if (inTable) { html.push("</tbody></table></div>"); inTable = false; }
  };

  for (let i = 0; i < lines.length; i++) {
    const rawLine = lines[i];
    const trimmed = rawLine.trim();

    const blockMatch = trimmed.match(/^\u0000BLOCK(\d+)\u0000$/);
    if (blockMatch) {
      closeLists();
      html.push(blocks[Number(blockMatch[1])] || "");
      continue;
    }

    if (!trimmed) {
      closeLists();
      continue;
    }

    // Markdown table detection (| col1 | col2 | followed by |---|---|)
    if (
      trimmed.startsWith("|") &&
      trimmed.endsWith("|") &&
      !inTable &&
      i + 1 < lines.length &&
      /^\|[\s:|-]+\|$/.test(lines[i + 1].trim())
    ) {
      closeLists();
      const headers = trimmed.slice(1, -1).split("|").map((c) => formatInlineMd(esc(c.trim())));
      html.push(`<div class="md-table-wrap"><table><thead><tr>${headers.map((h) => `<th>${h}</th>`).join("")}</tr></thead><tbody>`);
      inTable = true;
      i += 1; // skip separator row
      continue;
    }
    if (inTable) {
      if (trimmed.startsWith("|") && trimmed.endsWith("|")) {
        const cells = trimmed.slice(1, -1).split("|").map((c) => formatInlineMd(esc(c.trim())));
        html.push(`<tr>${cells.map((c) => `<td>${c}</td>`).join("")}</tr>`);
        continue;
      } else {
        closeLists();
      }
    }

    const hMatch = trimmed.match(/^(#{1,4})\s+(.+)$/);
    if (hMatch) {
      closeLists();
      const lvl = Math.min(4, hMatch[1].length);
      html.push(`<h${lvl + 1} class="md-h">${formatInlineMd(esc(hMatch[2]))}</h${lvl + 1}>`);
      continue;
    }

    if (trimmed.startsWith("> ")) {
      closeLists();
      html.push(`<blockquote class="md-quote">${formatInlineMd(esc(trimmed.slice(2)))}</blockquote>`);
      continue;
    }

    const ulMatch = trimmed.match(/^[-*•]\s+(.+)$/);
    if (ulMatch) {
      if (inOl) { html.push("</ol>"); inOl = false; }
      if (!inUl) { html.push("<ul class=\"md-list\">"); inUl = true; }
      html.push(`<li>${formatInlineMd(esc(ulMatch[1]))}</li>`);
      continue;
    }

    const olMatch = trimmed.match(/^\d+\.\s+(.+)$/);
    if (olMatch) {
      if (inUl) { html.push("</ul>"); inUl = false; }
      if (!inOl) { html.push("<ol class=\"md-list\">"); inOl = true; }
      html.push(`<li>${formatInlineMd(esc(olMatch[1]))}</li>`);
      continue;
    }

    closeLists();
    html.push(`<p class="md-p">${formatInlineMd(esc(rawLine))}</p>`);
  }
  closeLists();
  return `<div class="md-body">${html.join("")}</div>`;
}

export function bindMarkdownCopyButtons(container) {
  if (!container) return;
  container.querySelectorAll(".btn-md-copy").forEach((btn) => {
    if (btn.dataset.boundCopy) return;
    btn.dataset.boundCopy = "1";
    btn.addEventListener("click", () => {
      try {
        const decoded = base64ToUtf8(btn.dataset.copyB64 || "");
        copyText(decoded, "Code");
      } catch (_) {
        toast("Không thể copy đoạn mã.", "error");
      }
    });
  });
}

export function renderCitationsHtml(citations) {
  if (!Array.isArray(citations) || !citations.length) return "";
  const cards = citations
    .map((c, idx) => {
      const n = c.index ?? idx + 1;
      const doc = c.doc_id || "tài liệu";
      const pageTag = c.page ? ` • Trang ${c.page}` : "";
      const scTag = c.score != null ? ` • score ${Number(c.score).toFixed(3)}` : "";
      const snippet = c.snippet || c.text || "";
      return `<details class="citation-card">
        <summary>
          <span class="cite-badge">[${esc(n)}]</span>
          <strong>${esc(doc)}</strong>
          <span class="subtitle" style="margin-left:auto;font-size:0.74rem;">${esc(pageTag)}${esc(scTag)}</span>
        </summary>
        <div class="citation-body">${esc(c.text || snippet)}</div>
      </details>`;
    })
    .join("");
  return `<div class="citations-wrap"><div class="citations-title">📚 Nguồn trích dẫn (${citations.length}) — bấm để xem đoạn gốc</div>${cards}</div>`;
}
