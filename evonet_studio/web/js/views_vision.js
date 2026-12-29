// Edge Vision, Decree 13 Visual PII Shield & Persistent Multimodal .vaidb UI for EvoNet-Studio Pro
import {
  apiDelete,
  apiGet,
  apiUpload,
  bindSubtabs,
  copyText,
  esc,
  toast,
  uiConfirm,
} from "./api.js?v=3.0";

const _BOX_STYLES = {
  red_stamps: { stroke: "#ef4444", fill: "rgba(239, 68, 68, 0.14)", label: "Dấu đỏ", dash: [6, 4] },
  blue_signatures: { stroke: "#3b82f6", fill: "rgba(59, 130, 246, 0.14)", label: "Chữ ký xanh", dash: [] },
  table_regions: { stroke: "#f59e0b", fill: "rgba(245, 158, 11, 0.10)", label: "Bảng biểu", dash: [4, 3] },
  text_lines: { stroke: "#10b981", fill: "rgba(16, 185, 129, 0.06)", label: "Dòng chữ", dash: [] },
};

function drawLayoutOverlay(canvas, imgEl, layout) {
  if (!canvas || !imgEl || !imgEl.naturalWidth || !imgEl.naturalHeight) return;
  const maxW = 760;
  const scale = Math.min(1, maxW / imgEl.naturalWidth);
  const w = Math.max(1, Math.round(imgEl.naturalWidth * scale));
  const h = Math.max(1, Math.round(imgEl.naturalHeight * scale));
  canvas.width = w;
  canvas.height = h;
  const ctx = canvas.getContext("2d");
  if (!ctx) return;
  ctx.clearRect(0, 0, w, h);
  ctx.drawImage(imgEl, 0, 0, w, h);

  if (!layout || typeof layout !== "object") return;
  const srcW = Number(layout.kich_thuoc_anh?.rong || imgEl.naturalWidth) || imgEl.naturalWidth;
  const srcH = Number(layout.kich_thuoc_anh?.cao || imgEl.naturalHeight) || imgEl.naturalHeight;
  const sx = w / srcW;
  const sy = h / srcH;

  for (const key of ["text_lines", "table_regions", "blue_signatures", "red_stamps"]) {
    const boxes = Array.isArray(layout[key]) ? layout[key] : [];
    const st = _BOX_STYLES[key];
    ctx.save();
    ctx.strokeStyle = st.stroke;
    ctx.fillStyle = st.fill;
    ctx.lineWidth = key === "text_lines" ? 1.2 : 2.2;
    ctx.setLineDash(st.dash);
    ctx.font = "600 11px system-ui, -apple-system, sans-serif";
    for (const b of boxes) {
      const x1 = Math.round(Number(b.x1 || 0) * sx);
      const y1 = Math.round(Number(b.y1 || 0) * sy);
      const bw = Math.max(2, Math.round(Number(b.rong || (b.x2 - b.x1)) * sx));
      const bh = Math.max(2, Math.round(Number(b.cao || (b.y2 - b.y1)) * sy));
      ctx.fillRect(x1, y1, bw, bh);
      ctx.strokeRect(x1, y1, bw, bh);
      if (key !== "text_lines") {
        ctx.setLineDash([]);
        const tag = st.label;
        const tw = ctx.measureText(tag).width + 8;
        const ty = Math.max(14, y1);
        ctx.fillStyle = st.stroke;
        ctx.fillRect(x1, ty - 14, tw, 14);
        ctx.fillStyle = "#ffffff";
        ctx.fillText(tag, x1 + 4, ty - 3);
        ctx.fillStyle = st.fill;
        ctx.setLineDash(st.dash);
      }
    }
    ctx.restore();
  }
}

function renderLayoutBadges(boCuc) {
  if (!boCuc || typeof boCuc !== "object") return "";
  const badges = [];
  if (Number(boCuc.so_dau_do || 0) > 0) badges.push(`<span class="chip chip-danger">🔴 Dấu đỏ: ${esc(boCuc.so_dau_do)}</span>`);
  if (Number(boCuc.so_chu_ky_xanh || 0) > 0) badges.push(`<span class="chip chip-info">🔵 Chữ ký: ${esc(boCuc.so_chu_ky_xanh)}</span>`);
  if (Number(boCuc.so_bang || 0) > 0) badges.push(`<span class="chip chip-warn">📊 Bảng: ${esc(boCuc.so_bang)}</span>`);
  if (Number(boCuc.so_dong_van_ban || 0) > 0) badges.push(`<span class="chip chip-ok">📝 Dòng: ${esc(boCuc.so_dong_van_ban)}</span>`);
  return badges.join(" ");
}

const _activeObjectUrls = new Set();

function _trackObjectUrl(fileOrBlob) {
  const url = URL.createObjectURL(fileOrBlob);
  _activeObjectUrls.add(url);
  return url;
}

function _revokeObjectUrl(url) {
  if (!url) return;
  try {
    URL.revokeObjectURL(url);
  } catch (_) {}
  _activeObjectUrls.delete(url);
}

function _revokeAllObjectUrls() {
  for (const url of Array.from(_activeObjectUrls)) {
    try {
      URL.revokeObjectURL(url);
    } catch (_) {}
  }
  _activeObjectUrls.clear();
}

export async function renderVision(container, opts = {}) {
  _revokeAllObjectUrls();
  if (opts && opts.signal) {
    opts.signal.addEventListener("abort", () => _revokeAllObjectUrls(), { once: true });
  }
  container.innerHTML = `
    <div class="kpi-grid" id="vis-kpi-grid" style="margin-bottom:1rem;">
      <div class="kpi"><div class="kpi-label">Lõi Edge Vision (Zero-GPU)</div><div class="kpi-val" id="vis-kpi-core">...</div><div class="kpi-sub">BFS/DFS · Sobel · Otsu · Deskew · CNN</div></div>
      <div class="kpi"><div class="kpi-label">Lá chắn PII Ảnh (NĐ 13/2023)</div><div class="kpi-val" id="vis-kpi-pii">...</div><div class="kpi-sub">Che mặt · Dấu đỏ · Chữ ký · Mã QR</div></div>
      <div class="kpi"><div class="kpi-label">ONNX Runtime Vision</div><div class="kpi-val" id="vis-kpi-onnx">...</div><div class="kpi-sub" id="vis-kpi-onnx-sub">YuNet · SCRFD · YOLO11</div></div>
      <div class="kpi"><div class="kpi-label">Kho Ảnh Multimodal .vaidb</div><div class="kpi-val" id="vis-kpi-mm">0</div><div class="kpi-sub" id="vis-kpi-tenant">Tenant: global</div></div>
    </div>

    <div class="card">
      <div class="subtabs" id="vis-subtabs">
        <button class="subtab-btn active" type="button" data-sub="vis-analyze">📄 Phân tích Tài liệu &amp; Bố cục BFS</button>
        <button class="subtab-btn" type="button" data-sub="vis-redact">🛡️ Lá chắn Che PII Ảnh (NĐ 13)</button>
        <button class="subtab-btn" type="button" data-sub="vis-multimodal">🖼️ Kho Đa Phương Thức (.vaidb)</button>
        <button class="subtab-btn" type="button" data-sub="vis-hub">📦 Kho Mô Hình ONNX Vision (1-Click)</button>
      </div>

      <!-- TAB 1: Document Layout & OCR Analysis -->
      <div class="subpanel active" id="sub-vis-analyze" style="margin-top:0.9rem;">
        <div class="form-row">
          <div class="field">
            <label for="vis-ana-file">Chọn ảnh tài liệu scan / hợp đồng / hóa đơn (PNG, JPG, WEBP, BMP, TIFF)</label>
            <input type="file" id="vis-ana-file" accept=".png,.jpg,.jpeg,.webp,.bmp,.tif,.tiff" />
          </div>
          <div class="field" style="display:flex;flex-direction:column;justify-content:flex-end;gap:0.45rem;">
            <label style="display:flex;align-items:center;gap:0.45rem;cursor:pointer;font-weight:500;">
              <input type="checkbox" id="vis-ana-deskew" checked /> Tự ước lượng góc nghiêng &amp; xoay thẳng trang scan (Deskew)
            </label>
            <label style="display:flex;align-items:center;gap:0.45rem;cursor:pointer;font-weight:500;">
              <input type="checkbox" id="vis-ana-pii" /> Kèm quét báo cáo vùng nhạy cảm NĐ 13/2023
            </label>
          </div>
        </div>
        <div class="btn-row" style="margin-bottom:0.9rem;">
          <button type="button" class="btn btn-ok" id="btn-vis-ana-run">🔍 Phân tích Bố cục &amp; OCR</button>
          <button type="button" class="btn btn-outline btn-sm" id="btn-vis-ana-copy" style="display:none;">📋 Sao chép văn bản OCR</button>
        </div>

        <div id="vis-ana-summary" style="display:flex;gap:0.45rem;flex-wrap:wrap;margin-bottom:0.8rem;"></div>

        <div class="grid-2" style="gap:1rem;align-items:start;">
          <div class="surface-box">
            <div style="font-weight:700;font-size:0.86rem;margin-bottom:0.5rem;">Bản đồ Bố cục Trực quan (Overlay Bounding Boxes)</div>
            <div style="display:flex;gap:0.45rem;flex-wrap:wrap;margin-bottom:0.55rem;font-size:0.75rem;">
              <span class="chip chip-danger">🔴 Con dấu đỏ</span>
              <span class="chip chip-info">🔵 Chữ ký xanh</span>
              <span class="chip chip-warn">🟡 Bảng biểu</span>
              <span class="chip chip-ok">🟢 Dòng văn bản</span>
            </div>
            <div id="vis-ana-canvas-wrap" style="text-align:center;min-height:180px;display:flex;align-items:center;justify-content:center;border:1px dashed var(--border);border-radius:10px;padding:0.5rem;overflow:auto;">
              <span class="subtitle" id="vis-ana-placeholder">Chọn một ảnh tài liệu và bấm "Phân tích Bố cục &amp; OCR" để xem khung phát hiện trực tiếp.</span>
              <canvas id="vis-ana-canvas" style="display:none;max-width:100%;height:auto;border-radius:6px;"></canvas>
            </div>
          </div>

          <div class="surface-box">
            <div style="font-weight:700;font-size:0.86rem;margin-bottom:0.5rem;">Văn bản trích xuất &amp; Thông số kỹ thuật</div>
            <div class="console" id="vis-ana-out" style="min-height:220px;max-height:420px;white-space:pre-wrap;">Sẵn sàng phân tích tài liệu tiếng Việt 100% cục bộ (CDR + BFS/DFS + OCR)...</div>
          </div>
        </div>
      </div>

      <!-- TAB 2: Decree 13 Visual PII Shield -->
      <div class="subpanel" id="sub-vis-redact" style="margin-top:0.9rem;">
        <div class="form-row">
          <div class="field">
            <label for="vis-red-file">Chọn ảnh CCCD / Hồ sơ nhân sự / Hợp đồng cần che PII</label>
            <input type="file" id="vis-red-file" accept=".png,.jpg,.jpeg,.webp,.bmp,.tif,.tiff" />
          </div>
          <div class="field">
            <label for="vis-red-method">Phương pháp che mờ (Redaction)</label>
            <select id="vis-red-method">
              <option value="pixelate" selected>Pixelate (Mosaic không thể khôi phục — Khuyến nghị)</option>
              <option value="gaussian">Gaussian Blur (Làm mịn nặng)</option>
              <option value="box">Che đen tuyệt đối (Solid Black Box)</option>
            </select>
          </div>
          <div class="field" style="max-width:150px;">
            <label for="vis-red-block">Cỡ khối (px)</label>
            <input type="number" id="vis-red-block" value="12" min="4" max="64" />
          </div>
        </div>

        <div style="display:flex;gap:1rem;flex-wrap:wrap;margin-bottom:0.85rem;font-size:0.86rem;">
          <label style="display:flex;align-items:center;gap:0.4rem;cursor:pointer;"><input type="checkbox" id="vis-red-faces" checked /> 👤 Che khuôn mặt</label>
          <label style="display:flex;align-items:center;gap:0.4rem;cursor:pointer;"><input type="checkbox" id="vis-red-stamps" checked /> 🔴 Che con dấu đỏ</label>
          <label style="display:flex;align-items:center;gap:0.4rem;cursor:pointer;"><input type="checkbox" id="vis-red-sigs" checked /> 🔵 Che chữ ký mực xanh</label>
          <label style="display:flex;align-items:center;gap:0.4rem;cursor:pointer;"><input type="checkbox" id="vis-red-qr" /> 🏁 Quét &amp; che mã QR dày đặc</label>
        </div>

        <div class="btn-row" style="margin-bottom:0.85rem;">
          <button type="button" class="btn btn-ok" id="btn-vis-red-run">🛡️ Che PII theo Nghị định 13</button>
          <button type="button" class="btn btn-outline" id="btn-vis-red-demo60">⚡ Chạy Demo 60s Offline (Hợp đồng + Dấu đỏ + Chữ ký)</button>
          <a id="btn-vis-red-dl" class="btn btn-outline" style="display:none;text-decoration:none;" download="redacted_nd13.png">⬇️ Tải xuống ảnh đã che sạch (.png)</a>
        </div>

        <div id="vis-red-report" style="display:flex;gap:0.45rem;flex-wrap:wrap;margin-bottom:0.85rem;"></div>

        <div class="grid-2" style="gap:1rem;align-items:start;">
          <div class="surface-box" style="text-align:center;">
            <div style="font-weight:700;font-size:0.86rem;margin-bottom:0.5rem;">Ảnh gốc (Trước khi che)</div>
            <div style="min-height:180px;display:flex;align-items:center;justify-content:center;border:1px dashed var(--border);border-radius:10px;padding:0.5rem;">
              <span class="subtitle" id="vis-red-before-ph">Chưa chọn ảnh.</span>
              <img id="vis-red-before-img" alt="Ảnh gốc" style="display:none;max-width:100%;max-height:360px;border-radius:6px;" />
            </div>
          </div>
          <div class="surface-box" style="text-align:center;">
            <div style="font-weight:700;font-size:0.86rem;margin-bottom:0.5rem;">Ảnh đã che (Tuân thủ NĐ 13/2023/NĐ-CP)</div>
            <div style="min-height:180px;display:flex;align-items:center;justify-content:center;border:1px dashed var(--border);border-radius:10px;padding:0.5rem;">
              <span class="subtitle" id="vis-red-after-ph">Bấm "Che PII theo Nghị định 13" để xem kết quả.</span>
              <img id="vis-red-after-img" alt="Ảnh đã che PII" style="display:none;max-width:100%;max-height:360px;border-radius:6px;" />
            </div>
          </div>
        </div>
      </div>

      <!-- TAB 3: Persistent Multimodal .vaidb -->
      <div class="subpanel" id="sub-vis-multimodal" style="margin-top:0.9rem;">
        <div class="grid-2" style="gap:1rem;align-items:start;margin-bottom:1rem;">
          <div class="surface-box">
            <div style="font-weight:700;font-size:0.9rem;margin-bottom:0.6rem;">📥 Nạp ảnh vào Kho Multimodal .vaidb</div>
            <div class="field">
              <label for="vis-mm-file">Ảnh tài liệu / biểu mẫu</label>
              <input type="file" id="vis-mm-file" accept=".png,.jpg,.jpeg,.webp,.bmp,.tif,.tiff" />
            </div>
            <div class="form-row">
              <div class="field">
                <label for="vis-mm-id">Mã ảnh (tùy chọn)</label>
                <input type="text" id="vis-mm-id" placeholder="VD: hop_dong_2026.png" />
              </div>
              <div class="field" style="display:flex;align-items:flex-end;">
                <label style="display:flex;align-items:center;gap:0.4rem;cursor:pointer;font-size:0.84rem;">
                  <input type="checkbox" id="vis-mm-redact" /> Che PII NĐ 13 trước khi lưu
                </label>
              </div>
            </div>
            <div class="field">
              <label for="vis-mm-desc">Mô tả tiếng Việt (kết hợp tự động với OCR &amp; thẻ bố cục BFS)</label>
              <textarea id="vis-mm-desc" rows="2" placeholder="VD: Hợp đồng cung cấp dịch vụ có dấu đỏ công ty và chữ ký giám đốc..."></textarea>
            </div>
            <button type="button" class="btn btn-ok" id="btn-vis-mm-ingest">📥 Nạp &amp; Lập chỉ mục .vaidb</button>
          </div>

          <div class="surface-box">
            <div style="font-weight:700;font-size:0.9rem;margin-bottom:0.6rem;">🔎 Tìm kiếm Đa Phương Thức (Văn bản ↔ Ảnh RRF)</div>
            <div class="field">
              <label for="vis-mm-query">Truy vấn tiếng Việt (có dấu hoặc không dấu)</label>
              <input type="text" id="vis-mm-query" placeholder='VD: "hợp đồng con dấu đỏ", "phiếu thu chữ ký xanh"...' />
            </div>
            <div class="field">
              <label for="vis-mm-qfile">Hoặc chọn thêm ảnh mẫu để tìm Ảnh → Ảnh / Lai RRF (tùy chọn)</label>
              <input type="file" id="vis-mm-qfile" accept=".png,.jpg,.jpeg,.webp,.bmp,.tif,.tiff" />
            </div>
            <div class="form-row">
              <div class="field">
                <label for="vis-mm-weight">Trọng số thị giác (0.0 Văn bản ↔ 1.0 Ảnh): <span id="vis-mm-wval">0.50</span></label>
                <input type="range" id="vis-mm-weight" min="0" max="1" step="0.1" value="0.5" />
              </div>
              <div class="field" style="max-width:110px;">
                <label for="vis-mm-topk">Top K</label>
                <input type="number" id="vis-mm-topk" value="5" min="1" max="30" />
              </div>
            </div>
            <button type="button" class="btn btn-ok" id="btn-vis-mm-search">🔎 Tìm kiếm Đa Phương Thức</button>
          </div>
        </div>

        <div class="surface-box" style="margin-bottom:1rem;">
          <div style="font-weight:700;font-size:0.86rem;margin-bottom:0.5rem;">Kết quả truy vấn Multimodal .vaidb</div>
          <div id="vis-mm-results" class="subtitle">Nhập từ khóa tiếng Việt hoặc chọn ảnh mẫu rồi bấm tìm kiếm.</div>
        </div>

        <div class="surface-box">
          <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:0.55rem;gap:0.5rem;">
            <div style="font-weight:700;font-size:0.86rem;">Danh sách ảnh đã lập chỉ mục trong .vaidb (Tenant hiện tại)</div>
            <button type="button" class="btn btn-sm btn-outline" id="btn-vis-mm-refresh">🔄 Làm mới</button>
          </div>
          <div id="vis-mm-list" class="subtitle">Đang tải danh sách...</div>
        </div>
      </div>

      <!-- TAB 4: 1-Click ONNX Vision Model Hub -->
      <div class="subpanel" id="sub-vis-hub" style="margin-top:0.9rem;">
        <div class="surface-box">
          <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:0.65rem;gap:0.5rem;flex-wrap:wrap;">
            <div>
              <div style="font-weight:700;font-size:0.92rem;">📦 1-Click Edge Vision ONNX Hub (Ghim SHA-256 nghiêm ngặt)</div>
              <div class="subtitle" style="margin-top:0.15rem;">Tải một chạm YuNet (227 KB), SCRFD-2.5G, DocLayout-YOLO và VietOCR ONNX chạy 100% CPU không cần GPU hay PyTorch.</div>
            </div>
            <button type="button" class="btn btn-sm btn-outline" id="btn-vis-hub-refresh">🔄 Làm mới danh mục</button>
          </div>
          <div id="vis-hub-table" class="subtitle">Đang tải danh mục mô hình ONNX Vision...</div>
        </div>
      </div>
    </div>
  `;

  bindSubtabs(container.querySelector("#vis-subtabs"), container);

  let _lastOcrText = "";
  let _anaObjectUrl = "";
  let _redBeforeUrl = "";

  async function refreshCapabilities() {
    try {
      const cap = await apiGet("/api/vision/capabilities");
      container.querySelector("#vis-kpi-core").textContent = cap.available ? "Sẵn sàng" : "Chưa cài";
      container.querySelector("#vis-kpi-pii").textContent = cap.decree13_visual_pii_shield ? "Đạt NĐ 13" : "Tắt";
      container.querySelector("#vis-kpi-onnx").textContent = cap.onnxruntime_available ? "ONNX Active" : "Pure-NumPy";
      container.querySelector("#vis-kpi-onnx-sub").textContent =
        cap.onnx_providers && cap.onnx_providers.length
          ? cap.onnx_providers.join(", ")
          : "Dự phòng Skin-BFS & Layout-BFS";
      container.querySelector("#vis-kpi-mm").textContent = String(cap.multimodal_indexed_images ?? 0);
      container.querySelector("#vis-kpi-tenant").textContent = `Tenant: ${cap.tenant_id || "global"}`;
    } catch (e) {
      container.querySelector("#vis-kpi-core").textContent = "Lỗi tải";
      toast(`Không thể đọc trạng thái Edge Vision: ${e.message}`, "warn");
    }
  }

  async function refreshMultimodalList() {
    const host = container.querySelector("#vis-mm-list");
    try {
      const data = await apiGet("/api/vision/multimodal/list");
      container.querySelector("#vis-kpi-mm").textContent = String(data.count ?? 0);
      const items = Array.isArray(data.items) ? data.items : [];
      if (!items.length) {
        host.innerHTML = `<div class="subtitle">Chưa có ảnh nào trong kho Multimodal .vaidb của tenant <code>${esc(data.tenant_id || "global")}</code>.</div>`;
        return;
      }
      host.innerHTML = `
        <div class="table-wrap">
          <table class="data-table">
            <thead>
              <tr>
                <th>Mã ảnh</th>
                <th>Bố cục phát hiện</th>
                <th>Che PII NĐ 13</th>
                <th>SHA-256</th>
                <th>Thao tác</th>
              </tr>
            </thead>
            <tbody>
              ${items
                .map((it) => {
                  const meta = it.metadata || {};
                  const piiBadge = meta.da_che_pii_anh
                    ? `<span class="chip chip-ok">🛡️ Đã che</span>`
                    : `<span class="chip chip-info">Ảnh gốc</span>`;
                  return `
                    <tr>
                      <td><strong>${esc(it.ma_tai_lieu)}</strong></td>
                      <td>${renderLayoutBadges(meta.bo_cuc) || `<span class="subtitle">—</span>`}</td>
                      <td>${piiBadge}</td>
                      <td><code>${esc(String(it.sha256_noi_dung || "").slice(0, 12))}…</code></td>
                      <td><button type="button" class="btn btn-sm btn-danger vis-mm-del-btn" data-doc="${esc(it.ma_tai_lieu)}">🗑️ Xóa</button></td>
                    </tr>
                  `;
                })
                .join("")}
            </tbody>
          </table>
        </div>
      `;
      host.querySelectorAll(".vis-mm-del-btn").forEach((btn) => {
        btn.addEventListener("click", async () => {
          const docId = btn.getAttribute("data-doc") || "";
          if (!docId) return;
          if (!(await uiConfirm(`Xóa ảnh "${docId}" khỏi kho Multimodal .vaidb?`, { danger: true }))) return;
          try {
            await apiDelete(`/api/vision/multimodal/${encodeURIComponent(docId)}`);
            toast(`Đã xóa ${docId} khỏi .vaidb`, "ok");
            await refreshMultimodalList();
          } catch (err) {
            toast(`Xóa thất bại: ${err.message}`, "error");
          }
        });
      });
    } catch (e) {
      host.innerHTML = `<div class="subtitle" style="color:#f87171;">${esc(e.message)}</div>`;
    }
  }

  // Tab 1: Analyze document
  const anaFileInput = container.querySelector("#vis-ana-file");
  const anaCanvas = container.querySelector("#vis-ana-canvas");
  const anaPlaceholder = container.querySelector("#vis-ana-placeholder");
  const anaOut = container.querySelector("#vis-ana-out");
  const anaSummary = container.querySelector("#vis-ana-summary");
  const anaCopyBtn = container.querySelector("#btn-vis-ana-copy");

  anaCopyBtn.addEventListener("click", () => copyText(_lastOcrText, "văn bản OCR"));

  container.querySelector("#btn-vis-ana-run").addEventListener("click", async () => {
    const file = anaFileInput.files && anaFileInput.files[0];
    if (!file) return toast("Vui lòng chọn tệp ảnh tài liệu trước khi phân tích.", "warn");
    const fd = new FormData();
    fd.append("file", file);
    fd.append("auto_deskew", container.querySelector("#vis-ana-deskew").checked ? "true" : "false");
    fd.append("mask_visual_pii", container.querySelector("#vis-ana-pii").checked ? "true" : "false");

    anaOut.textContent = "Đang khử độc CDR, ước lượng góc nghiêng, phân tích bố cục BFS & trích xuất OCR...";
    anaSummary.innerHTML = "";
    try {
      const res = await apiUpload("/api/vision/analyze", fd);
      _lastOcrText = String(res.van_ban || "");
      anaCopyBtn.style.display = _lastOcrText ? "inline-flex" : "none";

      const pills = [
        `<span class="chip chip-info">📐 Góc nghiêng: ${esc(res.goc_nghieng_do)}°</span>`,
        `<span class="chip ${res.co_dau_do ? "chip-danger" : "chip-info"}">🔴 Dấu đỏ: ${res.co_dau_do ? "Có" : "Không"}</span>`,
        `<span class="chip ${res.co_chu_ky_xanh ? "chip-info" : "chip-ok"}">🔵 Chữ ký xanh: ${res.co_chu_ky_xanh ? "Có" : "Không"}</span>`,
        `<span class="chip chip-warn">📊 Bảng biểu: ${esc(res.so_bang)}</span>`,
        `<span class="chip chip-ok">📝 Dòng BFS: ${esc(res.so_dong_bfs)}</span>`,
      ];
      if (res.bao_cao_pii_anh) {
        pills.push(
          `<span class="chip chip-danger">🛡️ NĐ 13 phát hiện: ${esc(res.bao_cao_pii_anh.tong_so_vung_da_che)} vùng PII</span>`
        );
      }
      anaSummary.innerHTML = pills.join("");

      const lines = [
        `Tệp: ${res.filename}`,
        `Nguồn OCR: ${res.nguon_ocr || "bfs_layout"}`,
        `--- Nội dung trích xuất ---`,
        res.van_ban || "(Không phát hiện văn bản OCR)",
      ];
      if (res.bao_cao_pii_anh) {
        lines.push("", "--- Báo cáo Visual PII (NĐ 13/2023) ---", JSON.stringify(res.bao_cao_pii_anh.chi_tiet_theo_loai || {}, null, 2));
      }
      anaOut.textContent = lines.join("\n");

      // Draw image + bounding boxes on canvas, then immediately revoke temporary blob URL
      _revokeObjectUrl(_anaObjectUrl);
      const localUrl = _trackObjectUrl(file);
      _anaObjectUrl = localUrl;
      const img = new Image();
      img.addEventListener("load", () => {
        anaPlaceholder.style.display = "none";
        anaCanvas.style.display = "block";
        drawLayoutOverlay(anaCanvas, img, res.bo_cuc_bfs);
        _revokeObjectUrl(localUrl);
        if (_anaObjectUrl === localUrl) _anaObjectUrl = "";
      });
      img.addEventListener("error", () => {
        _revokeObjectUrl(localUrl);
        if (_anaObjectUrl === localUrl) _anaObjectUrl = "";
      });
      img.src = localUrl;
      toast("Phân tích bố cục & OCR hoàn tất!", "ok");
    } catch (e) {
      anaOut.textContent = `Lỗi: ${e.message}`;
      toast(`Phân tích thất bại: ${e.message}`, "error");
    }
  });

  // Tab 2: Decree 13 Visual PII Shield
  const redFileInput = container.querySelector("#vis-red-file");
  const redBeforeImg = container.querySelector("#vis-red-before-img");
  const redBeforePh = container.querySelector("#vis-red-before-ph");
  const redAfterImg = container.querySelector("#vis-red-after-img");
  const redAfterPh = container.querySelector("#vis-red-after-ph");
  const redDlBtn = container.querySelector("#btn-vis-red-dl");
  const redReport = container.querySelector("#vis-red-report");

  redFileInput.addEventListener("change", () => {
    const f = redFileInput.files && redFileInput.files[0];
    if (!f) return;
    _revokeObjectUrl(_redBeforeUrl);
    _redBeforeUrl = _trackObjectUrl(f);
    redBeforeImg.src = _redBeforeUrl;
    redBeforeImg.style.display = "block";
    redBeforePh.style.display = "none";
  });

  async function runVisualPiiRedaction(file) {
    const fd = new FormData();
    fd.append("file", file);
    fd.append("mask_faces", container.querySelector("#vis-red-faces").checked ? "true" : "false");
    fd.append("mask_stamps", container.querySelector("#vis-red-stamps").checked ? "true" : "false");
    fd.append("mask_signatures", container.querySelector("#vis-red-sigs").checked ? "true" : "false");
    fd.append("mask_qr", container.querySelector("#vis-red-qr").checked ? "true" : "false");
    fd.append("method", container.querySelector("#vis-red-method").value);
    fd.append("block_size", String(container.querySelector("#vis-red-block").value || 12));
    fd.append("response_format", "json");

    redAfterPh.textContent = "Đang áp dụng Lá chắn Che PII NĐ 13/2023...";
    redAfterPh.style.display = "block";
    redAfterImg.style.display = "none";
    redDlBtn.style.display = "none";
    try {
      const res = await apiUpload("/api/vision/redact-pii", fd);
      const dataUrl = `data:image/png;base64,${res.image_png_b64}`;
      redAfterImg.src = dataUrl;
      redAfterImg.style.display = "block";
      redAfterPh.style.display = "none";
      redDlBtn.href = dataUrl;
      redDlBtn.download = `redacted_nd13_${String(res.filename || "image").replace(/\.[^.]+$/, "")}.png`;
      redDlBtn.style.display = "inline-flex";

      const bc = res.bao_cao || {};
      const det = bc.chi_tiet_theo_loai || {};
      const chips = [
        `<span class="chip chip-ok">🛡️ ${esc(bc.tieu_chuan || "ND13-2023-Visual-PII-Shield")}</span>`,
        `<span class="chip chip-info">Tổng vùng đã che: ${esc(bc.tong_so_vung_da_che ?? 0)}</span>`,
        `<span class="chip chip-info">⏱️ ${esc(bc.thoi_gian_ms ?? 0)} ms</span>`,
      ];
      for (const [k, v] of Object.entries(det)) {
        chips.push(`<span class="chip chip-warn">${esc(k)}: ${esc(v)}</span>`);
      }
      redReport.innerHTML = chips.join("");
      toast(`Đã che ${bc.tong_so_vung_da_che ?? 0} vùng PII theo Nghị định 13!`, "ok");
    } catch (e) {
      redAfterPh.textContent = `Lỗi: ${e.message}`;
      toast(`Che PII thất bại: ${e.message}`, "error");
    }
  }

  function buildDemo60sContractCanvasBlob() {
    return new Promise((resolve, reject) => {
      const cv = document.createElement("canvas");
      cv.width = 720;
      cv.height = 880;
      const ctx = cv.getContext("2d");
      if (!ctx) return reject(new Error("Canvas 2D không khả dụng"));
      ctx.fillStyle = "#fcfbf8";
      ctx.fillRect(0, 0, cv.width, cv.height);
      ctx.strokeStyle = "#d4d0c8";
      ctx.lineWidth = 2;
      ctx.strokeRect(18, 18, cv.width - 36, cv.height - 36);

      ctx.fillStyle = "#0f172a";
      ctx.font = "700 18px system-ui, sans-serif";
      ctx.fillText("HỢP ĐỒNG DỊCH VỤ PHẦN MỀM — DEMO 60S OFFLINE", 95, 62);
      ctx.font = "500 13px system-ui, sans-serif";
      ctx.fillStyle = "#1e293b";
      ctx.fillText("Đại diện Bên A: Ông Nguyễn Văn An • CCCD: 079204008811", 52, 118);
      ctx.fillText("Điều 5: Phạt vi phạm 15% tổng giá trị hợp đồng (vượt trần 8%)", 52, 150);
      ctx.fillText("Điều 6: Đơn phương chấm dứt không cần báo trước", 52, 182);

      // ID card portrait (skin tone)
      ctx.fillStyle = "#e4ecf4";
      ctx.fillRect(555, 96, 112, 134);
      ctx.fillStyle = "#d6a282";
      ctx.beginPath();
      ctx.ellipse(611, 152, 30, 38, 0, 0, Math.PI * 2);
      ctx.fill();

      // Table grid
      ctx.strokeStyle = "#141820";
      ctx.lineWidth = 2;
      ctx.strokeRect(52, 260, 615, 190);
      for (const ry of [308, 356, 404]) {
        ctx.beginPath();
        ctx.moveTo(52, ry);
        ctx.lineTo(667, ry);
        ctx.stroke();
      }
      for (const cx of [140, 420, 540]) {
        ctx.beginPath();
        ctx.moveTo(cx, 260);
        ctx.lineTo(cx, 450);
        ctx.stroke();
      }

      // Red corporate stamp
      ctx.strokeStyle = "#d71c24";
      ctx.lineWidth = 5;
      ctx.beginPath();
      ctx.arc(190, 690, 62, 0, Math.PI * 2);
      ctx.stroke();
      ctx.lineWidth = 2.5;
      ctx.beginPath();
      ctx.arc(190, 690, 42, 0, Math.PI * 2);
      ctx.stroke();
      ctx.fillStyle = "#d71c24";
      ctx.fillRect(156, 682, 68, 16);

      // Blue ink signature
      ctx.strokeStyle = "#103edc";
      ctx.lineWidth = 6;
      ctx.beginPath();
      ctx.moveTo(430, 705);
      ctx.lineTo(458, 648);
      ctx.lineTo(486, 718);
      ctx.lineTo(520, 640);
      ctx.lineTo(552, 706);
      ctx.lineTo(610, 675);
      ctx.stroke();

      cv.toBlob((blob) => {
        if (!blob) return reject(new Error("Không thể xuất PNG từ Canvas"));
        resolve(new File([blob], "demo_hop_dong_nd13_offline.png", { type: "image/png" }));
      }, "image/png");
    });
  }

  container.querySelector("#btn-vis-red-run").addEventListener("click", async () => {
    const file = redFileInput.files && redFileInput.files[0];
    if (!file) return toast("Vui lòng chọn tệp ảnh cần che PII trước.", "warn");
    await runVisualPiiRedaction(file);
  });

  container.querySelector("#btn-vis-red-demo60").addEventListener("click", async () => {
    try {
      const demoFile = await buildDemo60sContractCanvasBlob();
      _revokeObjectUrl(_redBeforeUrl);
      _redBeforeUrl = _trackObjectUrl(demoFile);
      redBeforeImg.src = _redBeforeUrl;
      redBeforeImg.style.display = "block";
      redBeforePh.style.display = "none";
      await runVisualPiiRedaction(demoFile);
    } catch (e) {
      toast(`Không thể chạy Demo 60s Offline: ${e.message}`, "error");
    }
  });

  // Tab 3: Multimodal .vaidb
  const weightRange = container.querySelector("#vis-mm-weight");
  const weightLabel = container.querySelector("#vis-mm-wval");
  weightRange.addEventListener("input", () => {
    weightLabel.textContent = Number(weightRange.value).toFixed(2);
  });

  container.querySelector("#btn-vis-mm-refresh").addEventListener("click", () => refreshMultimodalList());

  container.querySelector("#btn-vis-mm-ingest").addEventListener("click", async () => {
    const f = container.querySelector("#vis-mm-file").files[0];
    if (!f) return toast("Chọn một ảnh trước khi nạp vào .vaidb.", "warn");
    const fd = new FormData();
    fd.append("file", f);
    fd.append("doc_id", container.querySelector("#vis-mm-id").value.trim());
    fd.append("description", container.querySelector("#vis-mm-desc").value.trim());
    fd.append("redact_pii", container.querySelector("#vis-mm-redact").checked ? "true" : "false");
    try {
      const res = await apiUpload("/api/vision/multimodal/ingest", fd);
      toast(`Đã nạp "${res.ma_anh}" vào Multimodal .vaidb (tổng: ${res.tong_so_anh} ảnh)!`, "ok");
      container.querySelector("#vis-mm-id").value = "";
      container.querySelector("#vis-mm-desc").value = "";
      await refreshMultimodalList();
    } catch (e) {
      toast(`Nạp ảnh thất bại: ${e.message}`, "error");
    }
  });

  container.querySelector("#btn-vis-mm-search").addEventListener("click", async () => {
    const q = container.querySelector("#vis-mm-query").value.trim();
    const qf = container.querySelector("#vis-mm-qfile").files[0];
    if (!q && !qf) return toast("Nhập từ khóa tiếng Việt hoặc chọn ảnh mẫu để tìm kiếm.", "warn");
    const fd = new FormData();
    fd.append("query", q);
    if (qf) fd.append("file", qf);
    fd.append("top_k", String(container.querySelector("#vis-mm-topk").value || 5));
    fd.append("image_weight", String(weightRange.value || 0.5));

    const out = container.querySelector("#vis-mm-results");
    out.textContent = "Đang tìm kiếm trên chỉ mục Multimodal .vaidb...";
    try {
      const res = await apiUpload("/api/vision/multimodal/search", fd);
      const hits = Array.isArray(res.results) ? res.results : [];
      if (!hits.length) {
        out.innerHTML = `<div class="subtitle">Không tìm thấy ảnh phù hợp trong tenant <code>${esc(res.tenant_id || "global")}</code>.</div>`;
        return;
      }
      out.innerHTML = hits
        .map(
          (h, idx) => `
          <div class="surface-box" style="margin-bottom:0.55rem;">
            <div style="display:flex;justify-content:space-between;align-items:center;gap:0.5rem;flex-wrap:wrap;margin-bottom:0.3rem;">
              <strong>#${idx + 1} · ${esc(h.ma_anh)}</strong>
              <div style="display:flex;gap:0.35rem;flex-wrap:wrap;">
                <span class="chip chip-ok">Điểm: ${esc(h.diem)}</span>
                <span class="chip chip-info">${esc(h.loai_tim_kiem)}</span>
              </div>
            </div>
            ${h.mo_ta ? `<div style="font-size:0.86rem;margin-bottom:0.3rem;">${esc(h.mo_ta)}</div>` : ""}
            ${h.van_ban_ocr ? `<div class="subtitle" style="margin-bottom:0.3rem;">OCR: ${esc(String(h.van_ban_ocr).slice(0, 220))}</div>` : ""}
            <div>${renderLayoutBadges(h.bo_cuc)}</div>
          </div>
        `
        )
        .join("");
    } catch (e) {
      out.innerHTML = `<div class="subtitle" style="color:#f87171;">${esc(e.message)}</div>`;
      toast(`Tìm kiếm thất bại: ${e.message}`, "error");
    }
  });

  async function refreshVisionHub() {
    const host = container.querySelector("#vis-hub-table");
    if (!host) return;
    try {
      const data = await apiGet("/api/vision/models");
      const models = Array.isArray(data.models) ? data.models : [];
      if (!models.length) {
        host.innerHTML = `<div class="subtitle">Không có preset ONNX Vision nào.</div>`;
        return;
      }
      host.innerHTML = `
        <div class="table-wrap">
          <table class="data-table">
            <thead>
              <tr>
                <th>Preset</th>
                <th>Loại</th>
                <th>Dung lượng</th>
                <th>SHA-256 ghim</th>
                <th>Trạng thái</th>
                <th>Thao tác</th>
              </tr>
            </thead>
            <tbody>
              ${models
                .map((m) => {
                  const st = m.da_tai_cuc_bo
                    ? `<span class="chip chip-ok">✅ Đã tải</span>`
                    : `<span class="chip chip-info">Sẵn sàng</span>`;
                  return `
                    <tr>
                      <td><strong>${esc(m.ma_mo_hinh)}</strong><div class="subtitle" style="font-size:0.75rem;">${esc(m.ten_hien_thi)}</div></td>
                      <td><code>${esc(m.loai)}</code></td>
                      <td>${esc(m.dung_luong_mb)} MB</td>
                      <td><code>${esc(String(m.sha256 || "").slice(0, 12))}…</code></td>
                      <td>${st}</td>
                      <td><button type="button" class="btn btn-sm btn-ok vis-hub-pull-btn" data-preset="${esc(m.ma_mo_hinh)}">${m.da_tai_cuc_bo ? "🔄 Kiểm tra / Tải lại" : "⬇️ Tải ngay"}</button></td>
                    </tr>
                  `;
                })
                .join("")}
            </tbody>
          </table>
        </div>
      `;
      host.querySelectorAll(".vis-hub-pull-btn").forEach((btn) => {
        btn.addEventListener("click", async () => {
          const preset = btn.getAttribute("data-preset") || "";
          if (!preset) return;
          btn.disabled = true;
          const prevLabel = btn.textContent;
          btn.textContent = "⏳ Đang tải & xác minh SHA-256...";
          try {
            const fd = new FormData();
            fd.append("preset", preset);
            fd.append("dry_run", "false");
            fd.append("force", "false");
            const r = await apiUpload("/api/vision/models/pull", fd);
            toast(`✅ ${preset}: ${r.trang_thai} (SHA-256 hợp lệ)`, "ok");
            await refreshVisionHub();
          } catch (err) {
            toast(`Tải ${preset} thất bại: ${err.message}`, "error");
            btn.disabled = false;
            btn.textContent = prevLabel;
          }
        });
      });
    } catch (e) {
      host.innerHTML = `<div class="subtitle" style="color:#f87171;">${esc(e.message)}</div>`;
    }
  }

  container.querySelector("#btn-vis-hub-refresh").addEventListener("click", () => refreshVisionHub());

  await Promise.all([refreshCapabilities(), refreshMultimodalList(), refreshVisionHub()]);
}
