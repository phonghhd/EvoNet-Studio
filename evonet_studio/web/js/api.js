// API & SSE utilities + Zero-Dependency Canvas renderers for EvoNet-Studio Pro

export function esc(str) {
  return String(str ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

export function toast(msg, kind = "info") {
  const host = document.getElementById("toast-container");
  if (!host) return;
  const el = document.createElement("div");
  el.className = `toast ${kind}`;
  el.textContent = msg;
  host.appendChild(el);
  setTimeout(() => el.remove(), 4200);
}

const ENT_TOKEN_KEY = "evonet_ent_jwt";

export function getEntToken() {
  return sessionStorage.getItem(ENT_TOKEN_KEY) || "";
}

export function setEntToken(token) {
  if (token) sessionStorage.setItem(ENT_TOKEN_KEY, token);
  else sessionStorage.removeItem(ENT_TOKEN_KEY);
}

function mergeAuthHeaders(extra = {}) {
  const hdrs = { ...extra };
  const tok = getEntToken();
  if (tok && !hdrs.Authorization && !hdrs["X-API-Key"]) {
    hdrs.Authorization = `Bearer ${tok}`;
  }
  return hdrs;
}

function handleUnauthorized(status) {
  if (status === 401 && window.evoEdition === "Enterprise" && window.evoApp && window.evoApp.requireLogin) {
    window.evoApp.requireLogin();
  }
}

export async function apiGet(url, headers = {}) {
  const res = await fetch(url, { headers: mergeAuthHeaders(headers) });
  if (!res.ok) {
    handleUnauthorized(res.status);
    const txt = await res.text();
    throw new Error(txt || `HTTP ${res.status}`);
  }
  const ct = res.headers.get("content-type") || "";
  return ct.includes("application/json") ? await res.json() : await res.text();
}

export async function apiPost(url, body = {}, headers = {}) {
  const res = await fetch(url, {
    method: "POST",
    headers: mergeAuthHeaders({ "Content-Type": "application/json", ...headers }),
    body: JSON.stringify(body),
  });
  if (!res.ok) {
    handleUnauthorized(res.status);
    let detail = `HTTP ${res.status}`;
    try {
      const errJson = await res.json();
      detail = errJson.detail || errJson.error || JSON.stringify(errJson);
    } catch (_) {
      detail = await res.text();
    }
    throw new Error(detail);
  }
  return await res.json();
}

export async function apiDelete(url, headers = {}) {
  const res = await fetch(url, {
    method: "DELETE",
    headers: mergeAuthHeaders(headers),
  });
  if (!res.ok) {
    handleUnauthorized(res.status);
    let detail = `HTTP ${res.status}`;
    try {
      const errJson = await res.json();
      detail = errJson.detail || errJson.error || JSON.stringify(errJson);
    } catch (_) {
      detail = await res.text();
    }
    throw new Error(detail);
  }
  return await res.json();
}

export async function downloadFile(relPath) {
  if (!relPath) return toast("Không có đường dẫn file để tải!", "error");
  try {
    const res = await fetch(`/api/files/download?path=${encodeURIComponent(relPath)}`, {
      headers: mergeAuthHeaders(),
    });
    if (!res.ok) {
      handleUnauthorized(res.status);
      throw new Error(await res.text());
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
  const res = await fetch(url, { method: "POST", headers: mergeAuthHeaders(), body: formData });
  if (!res.ok) {
    handleUnauthorized(res.status);
    const txt = await res.text();
    throw new Error(txt || `HTTP ${res.status}`);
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

export function streamJobSSE(jobId, handlers = {}) {
  const tok = getEntToken();
  const qs = tok ? `?token=${encodeURIComponent(tok)}` : "";
  const es = new EventSource(`/api/jobs/${encodeURIComponent(jobId)}/stream${qs}`);
  _activeEventSources.add(es);
  const cleanup = () => {
    _activeEventSources.delete(es);
    try {
      es.close();
    } catch (_) {}
  };
  es.addEventListener("log", (ev) => {
    if (handlers.onLog) handlers.onLog(JSON.parse(ev.data));
  });
  es.addEventListener("loss", (ev) => {
    if (handlers.onLoss) handlers.onLoss(JSON.parse(ev.data));
  });
  es.addEventListener("status", (ev) => {
    if (handlers.onStatus) handlers.onStatus(JSON.parse(ev.data));
  });
  es.addEventListener("done", (ev) => {
    if (handlers.onDone) handlers.onDone(JSON.parse(ev.data));
    cleanup();
  });
  es.onerror = () => {
    cleanup();
  };
  return es;
}

export async function streamPostSSE(url, body, onEvent) {
  const res = await fetch(url, {
    method: "POST",
    headers: mergeAuthHeaders({ "Content-Type": "application/json" }),
    body: JSON.stringify(body),
  });
  if (!res.ok || !res.body) {
    handleUnauthorized(res.status);
    throw new Error(`Stream error HTTP ${res.status}`);
  }
  const reader = res.body.getReader();
  const decoder = new TextDecoder("utf-8");
  let buffer = "";
  let currentEvent = "message";

  while (true) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    const chunks = buffer.split("\n\n");
    buffer = chunks.pop() || "";
    for (const block of chunks) {
      let evName = "message";
      let dataStr = "";
      for (const line of block.split("\n")) {
        if (line.startsWith("event:")) evName = line.slice(6).trim();
        else if (line.startsWith("data:")) dataStr += line.slice(5).trim();
      }
      if (dataStr) {
        currentEvent = evName;
        try {
          onEvent(currentEvent, JSON.parse(dataStr));
        } catch (_) {
          onEvent(currentEvent, { raw: dataStr });
        }
      }
    }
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
  const btns = rootEl.querySelectorAll(".subtab-btn");
  const panels = rootEl.querySelectorAll(".subpanel");
  btns.forEach((btn) => {
    btn.addEventListener("click", () => {
      const target = btn.dataset.sub;
      btns.forEach((b) => b.classList.toggle("active", b === btn));
      panels.forEach((p) => p.classList.toggle("active", p.id === `sub-${target}`));
    });
  });
}
