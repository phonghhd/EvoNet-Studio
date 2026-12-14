import {
  apiDelete,
  apiGet,
  apiPost,
  apiUpload,
  bindMarkdownCopyButtons,
  bindSubtabs,
  downloadFile,
  drawKnowledgeGraph,
  esc,
  renderCitationsHtml,
  renderMarkdown,
  renderMetricCard,
  toast,
  uiConfirm,
  uiPrompt,
  withToastError,
} from "./api.js?v=3.0";

// VIEW 4: RAG STUDIO (.vaidb ONNX CPU + SQLite FTS5 + Table-Aware + GRAPHRAG + RAGAS)
// =========================================================================
export async function renderRag(root) {
  if (typeof window !== "undefined" && window.evoUI && typeof window.evoUI.mountRagStudio === "function") {
    window.evoUI.mountRagStudio(root, {
      toast,
      uiConfirm,
      uiPrompt,
      downloadFile,
      drawKnowledgeGraph,
      navigate: window.evoApp ? window.evoApp.navigate : undefined,
    });
    return;
  }
  root.innerHTML = `
    <div class="subtabs">
      <button class="subtab-btn active" data-sub="vaidb">📚 Kho .vaidb, GraphRAG &amp; RAGAS</button>
      <button class="subtab-btn" data-sub="workspaces">🗂️ Multi-Workspace &amp; Export DPO</button>
    </div>

    <div class="subpanel active" id="sub-vaidb">
      <div class="card" id="rag-embed-card" style="margin-bottom:0.85rem;">
        <h3>
          <span>🧠 Lõi RAG v3: ONNX CPU Embedding, SQLite FTS5 BM25 &amp; Table-Aware Chunking</span>
          <span id="rag-embed-badges" style="display:flex;gap:0.35rem;flex-wrap:wrap;"></span>
        </h3>
        <div id="rag-embed-msg" style="font-size:0.83rem;color:var(--text-muted);margin-bottom:0.65rem;">Đang kiểm tra trạng thái bộ nhúng...</div>
        <div class="form-row" style="grid-template-columns: 2fr 1fr 1fr;align-items:end;">
          <div>
            <label for="rag-onnx-preset">Mô hình ONNX CPU INT8 (Không cần GPU/PyTorch)</label>
            <select id="rag-onnx-preset">
              <option value="multilingual-e5-small-int8">Multilingual E5-Small INT8 (384d • ~129MB • Khuyến nghị VN)</option>
              <option value="minilm-l12-v2-int8">Multilingual MiniLM-L12-v2 INT8 (384d • ~129MB)</option>
              <option value="bge-m3-int8">BAAI BGE-M3 INT8 (1024d • ~558MB • Chính xác cao)</option>
            </select>
          </div>
          <div>
            <button type="button" class="btn btn-ok" id="btn-rag-onnx-setup" style="width:100%;">⚡ Tải &amp; Kích hoạt ONNX CPU</button>
          </div>
          <div>
            <button type="button" class="btn btn-outline" id="btn-rag-reindex" style="width:100%;">🔄 Re-index .vaidb</button>
          </div>
        </div>
      </div>

      <div class="grid-2">
        <div class="card">
          <h3>📥 Nạp Tài liệu vào KhoTriThucVAIDB (.vaidb)</h3>
          <div class="form-row">
            <div><label>Mã tài liệu</label><input type="text" id="rag-doc-id" value="evonet_guide" /></div>
            <div><label>Chunk Size</label><input type="number" id="rag-chunk" value="300" min="50" max="2000" /></div>
          </div>
          <div class="field">
            <label>Nội dung văn bản</label>
            <textarea id="rag-text" rows="3">EvoNet-Studio là nền tảng LLMOps được phát triển trên framework vietnamese-ai v31.3.0. Hệ thống sử dụng KhoTriThucVAIDB hỗ trợ tìm kiếm lai HNSW và đánh giá RAGAS.</textarea>
          </div>
          <div class="field">
            <label>Hoặc Upload tài liệu văn phòng &amp; Ảnh OCR (<code>.pdf</code>, <code>.docx</code>, <code>.xlsx</code>, <code>.pptx</code>, <code>.csv</code>, <code>.txt</code>, <code>.md</code>, <code>.png/.jpg</code>)</label>
            <input type="file" id="rag-file" accept=".pdf,.docx,.xlsx,.pptx,.csv,.tsv,.txt,.md,.json,.jsonl,.png,.jpg,.jpeg,.webp" />
          </div>
          <div class="btn-row">
            <button class="btn btn-ok" id="btn-rag-ingest">➕ Nạp vào .vaidb</button>
            <button class="btn btn-outline" id="btn-rag-hnsw">⚡ Xây Chỉ mục HNSW</button>
            <button class="btn btn-outline" id="btn-rag-stats">📊 Thống kê</button>
          </div>
          <div class="console" id="rag-status" style="margin-top:0.75rem;max-height:150px;">Sẵn sàng...</div>
        </div>

        <div class="card">
          <h3>🕸️ Đồ thị Tri thức Thực (GraphExtractor + NetworkXStore)</h3>
          <canvas id="rag-graph-canvas" class="chart-canvas" width="560" height="270"></canvas>
          <div class="btn-row">
            <button class="btn btn-sm btn-outline" id="btn-reload-graph">🔄 Vẽ lại Đồ thị</button>
          </div>
        </div>
      </div>

      <div class="card">
        <h3>
          <span>📂 Quản lý Tài liệu đã nạp trong Kho .vaidb</span>
          <button type="button" class="btn btn-sm btn-outline" id="btn-rag-docs-refresh">🔄 Tải danh sách</button>
        </h3>
        <div class="table-wrap" style="max-height:240px;overflow:auto;">
          <table>
            <thead><tr><th>Mã tài liệu / Tệp</th><th>Định dạng</th><th>Chunks</th><th>Kích thước</th><th style="text-align:right;">Thao tác</th></tr></thead>
            <tbody id="rag-docs-tbody"><tr><td colspan="5">Đang tải danh sách tài liệu...</td></tr></tbody>
          </table>
        </div>
        <div id="rag-chunks-viewer" style="display:none;margin-top:0.75rem;">
          <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:0.4rem;">
            <strong id="rag-chunks-title" style="font-size:0.84rem;color:#c4b5fd;">Xem trước Chunks</strong>
            <button type="button" class="btn btn-sm btn-outline" id="btn-rag-chunks-close">✕ Đóng</button>
          </div>
          <div class="console" id="rag-chunks-body" style="max-height:230px;"></div>
        </div>
      </div>

      <div class="card">
        <h3>💬 Truy vấn RAG, Trích dẫn Nguồn &amp; Chấm điểm RAGAS (DanhGiaRAG)</h3>
        <div class="form-row">
          <div style="grid-column: span 3;">
            <label>Câu hỏi về kho tài liệu</label>
            <input type="text" id="rag-q" value="EvoNet-Studio sử dụng kho tri thức nào?" />
          </div>
          <div>
            <label>Top-K</label>
            <input type="number" id="rag-topk" value="3" min="1" max="10" />
          </div>
        </div>
        <div class="btn-row">
          <button class="btn" id="btn-rag-ask">🔍 Tra cứu &amp; Chấm RAGAS</button>
        </div>
        <div id="rag-visual" style="margin-top:0.85rem;"></div>
        <details class="raw-json">
          <summary>Xem Raw JSON phản hồi RAG &amp; RAGAS</summary>
          <div class="console" id="rag-answer" style="max-height:260px;">Kết quả trả lời, nguồn trích dẫn và điểm RAGAS sẽ xuất hiện tại đây...</div>
        </details>
      </div>
    </div>

    <div class="subpanel" id="sub-workspaces">
      <div class="grid-asym">
        <div class="card">
          <h3>💬 Phiên Chat Workspace Bền vững (SQLite + 👍/👎 → DPO)</h3>
          <div class="form-row">
            <div>
              <label>Chọn Workspace</label>
              <select id="ws-select"><option value="mac_dinh">mac_dinh</option></select>
            </div>
            <div>
              <label>Chọn Phiên Chat</label>
              <select id="ws-sess-select"><option value="">-- Tạo phiên mới --</option></select>
            </div>
            <div style="display:flex;align-items:flex-end;gap:0.4rem;">
              <button class="btn btn-outline btn-sm" id="btn-ws-new-sess">➕ Phiên mới</button>
              <button class="btn btn-outline btn-sm" id="btn-ws-load-hist">🔄 Tải lại</button>
            </div>
          </div>
          <div class="chat-box" id="ws-chat-box" style="height:310px;">
            <div class="msg msg-bot">Chọn Workspace và bấm ➕ Phiên mới để bắt đầu hỏi đáp có lưu trữ SQLite &amp; đánh giá 👍/👎.</div>
          </div>
          <div class="form-row" style="grid-template-columns: 5fr 1fr;">
            <input type="text" id="ws-msg-in" placeholder="Nhập câu hỏi trong Workspace..." />
            <button class="btn btn-ok" id="btn-ws-send">Gửi</button>
          </div>
        </div>

        <div class="card">
          <h3>🗂️ Quản lý Workspace &amp; Xuất DPO (QuanLyPhienChatWorkspace)</h3>
          <div class="form-row">
            <div><label>Tên Workspace mới</label><input type="text" id="ws-name" placeholder="VD: Phòng Kỹ Thuật AI" /></div>
            <div style="display:flex;align-items:flex-end;"><button class="btn btn-ok" id="btn-ws-create">➕ Tạo</button></div>
          </div>
          <div class="btn-row">
            <button class="btn btn-outline btn-sm" id="btn-ws-refresh">🔄 Tải danh sách</button>
            <button class="btn btn-sm" id="btn-ws-dpo">📦 Xuất DPO từ Feedback</button>
            <button class="btn btn-outline btn-sm" id="btn-ws-dl-dpo">⬇️ Tải file DPO</button>
          </div>
          <details class="raw-json" open>
            <summary>Danh sách Workspaces &amp; Kết quả Xuất DPO</summary>
            <div class="console" id="ws-list-box" style="max-height:260px;">Đang tải workspaces...</div>
          </details>
        </div>
      </div>
    </div>
  `;

  bindSubtabs(root);
  const graphCanvas = root.querySelector("#rag-graph-canvas");

  const loadRagDocuments = async () => {
    const tbody = root.querySelector("#rag-docs-tbody");
    if (!tbody) return;
    try {
      const r = await apiGet("/api/rag/documents");
      const docs = r.documents || [];
      if (!docs.length) {
        tbody.innerHTML = `<tr><td colspan="5" style="color:var(--text-muted);text-align:center;padding:1rem;">Chưa có tài liệu nào trong kho .vaidb. Hãy nạp văn bản hoặc tải lên tệp PDF/Word/Excel/Ảnh ở trên.</td></tr>`;
        return;
      }
      tbody.innerHTML = docs
        .map((d) => {
          const kb = d.size_bytes ? `${Math.max(1, Math.round(d.size_bytes / 1024))} KB` : "-";
          const ocrChip = d.ocr_used ? ` <span class="chip chip-warn">OCR</span>` : "";
          return `<tr>
            <td><code>${esc(d.doc_id)}</code></td>
            <td><span class="chip chip-info">${esc(String(d.format || "text").toUpperCase())}</span>${ocrChip}</td>
            <td><strong>${esc(d.chunks)}</strong></td>
            <td><small style="color:var(--text-muted);">${esc(kb)}</small></td>
            <td style="text-align:right;white-space:nowrap;">
              <button type="button" class="btn btn-sm btn-outline btn-rag-view-chunks" data-doc="${esc(d.doc_id)}">👁️ Chunks</button>
              <button type="button" class="btn btn-sm btn-danger btn-rag-del-doc" data-doc="${esc(d.doc_id)}">🗑️</button>
            </td>
          </tr>`;
        })
        .join("");

      tbody.querySelectorAll(".btn-rag-view-chunks").forEach((btn) => {
        btn.onclick = withToastError(async () => {
          const docId = btn.dataset.doc;
          const cr = await apiGet(`/api/rag/documents/${encodeURIComponent(docId)}/chunks?limit=40`);
          const viewer = root.querySelector("#rag-chunks-viewer");
          root.querySelector("#rag-chunks-title").textContent = `👁️ Các đoạn Chunk của '${docId}' (${cr.count || 0} đoạn)`;
          root.querySelector("#rag-chunks-body").textContent = (cr.chunks || [])
            .map((c) => {
              const tags = [
                `Chunk #${c.index}`,
                c.page ? `Trang ${c.page}` : "",
                c.has_table ? "📊 Bảng" : "",
                c.section_path ? `Mục: ${c.section_path}` : "",
                `${c.char_count} ký tự`,
              ].filter(Boolean);
              return `--- [${tags.join(" • ")}] ---\n${c.text}`;
            })
            .join("\n\n") || "(Không có chunk)";
          viewer.style.display = "block";
        });
      });

      tbody.querySelectorAll(".btn-rag-del-doc").forEach((btn) => {
        btn.onclick = withToastError(async () => {
          const docId = btn.dataset.doc;
          if (!(await uiConfirm(`Xác nhận xóa tài liệu '${docId}' cùng toàn bộ vector chunks khỏi .vaidb?`, { danger: true }))) return;
          const dr = await apiDelete(`/api/rag/documents/${encodeURIComponent(docId)}`);
          toast(`Đã xóa '${docId}' (${dr.deleted_chunks || 0} chunks)!`, "ok");
          const viewer = root.querySelector("#rag-chunks-viewer");
          if (viewer) viewer.style.display = "none";
          await refreshGraphAndStats();
        });
      });
    } catch (e) {
      tbody.innerHTML = `<tr><td colspan="5">${esc(e.message)}</td></tr>`;
    }
  };

  const renderEmbeddingPanel = (st) => {
    const badgesEl = root.querySelector("#rag-embed-badges");
    const msgEl = root.querySelector("#rag-embed-msg");
    const reindexBtn = root.querySelector("#btn-rag-reindex");
    if (!badgesEl || !msgEl || !st) return;
    const isDense = st.mode === "dense";
    const embChip = isDense
      ? `<span class="chip chip-ok">🧠 ${esc(st.provider || "dense")}: ${esc(st.model_id || st.backend || "dense")} (${esc(st.dim || "?")}d)</span>`
      : `<span class="chip chip-warn">⚠️ Hash Fallback (${esc(st.dim || 384)}d)</span>`;
    const ftsChip = st.fts5_enabled
      ? `<span class="chip chip-info">⚡ SQLite FTS5 BM25 (${esc(st.fts5_chunk_count ?? 0)} chunks)</span>`
      : `<span class="chip chip-warn">BM25 Fallback</span>`;
    const tblChip = `<span class="chip chip-info">📑 Table-Aware Chunking</span>`;
    const reidxChip = st.reindex_required ? `<span class="chip chip-danger">🔄 Cần Re-index</span>` : "";
    badgesEl.innerHTML = `${embChip}${ftsChip}${tblChip}${reidxChip}`;
    if (st.warning) {
      msgEl.textContent = st.warning;
    } else {
      msgEl.textContent = `Đang chạy nhúng ngữ nghĩa thực (${st.backend || st.model_id}, ${st.dim} chiều) kết hợp SQLite FTS5 BM25 không giới hạn số chunk & Table-Aware Chunking.`;
    }
    if (reindexBtn) {
      reindexBtn.classList.toggle("btn-ok", Boolean(st.reindex_required));
      reindexBtn.classList.toggle("btn-outline", !st.reindex_required);
    }
  };

  const refreshGraphAndStats = async () => {
    const [stats, graph] = await Promise.all([apiGet("/api/rag/stats"), apiGet("/api/rag/graph"), loadRagDocuments()]);
    root.querySelector("#rag-status").textContent = JSON.stringify(stats, null, 2);
    if (stats && stats.embedding_status) renderEmbeddingPanel(stats.embedding_status);
    drawKnowledgeGraph(graphCanvas, graph);
  };

  const btnOnnxSetup = root.querySelector("#btn-rag-onnx-setup");
  if (btnOnnxSetup) {
    btnOnnxSetup.onclick = withToastError(async () => {
      const preset = root.querySelector("#rag-onnx-preset")?.value || "multilingual-e5-small-int8";
      btnOnnxSetup.disabled = true;
      btnOnnxSetup.textContent = "⏳ Đang tải & nạp ONNX CPU...";
      try {
        const res = await apiPost("/api/rag/embedding/setup", { preset_or_path: preset, auto_reindex: true });
        root.querySelector("#rag-status").textContent = JSON.stringify(res, null, 2);
        if (res.embedding_status) renderEmbeddingPanel(res.embedding_status);
        toast(`Đã kích hoạt ONNX CPU Embedding (${preset})!`, "ok");
        await refreshGraphAndStats();
      } finally {
        btnOnnxSetup.disabled = false;
        btnOnnxSetup.textContent = "⚡ Tải & Kích hoạt ONNX CPU";
      }
    });
  }

  const btnReindex = root.querySelector("#btn-rag-reindex");
  if (btnReindex) {
    btnReindex.onclick = withToastError(async () => {
      btnReindex.disabled = true;
      btnReindex.textContent = "⏳ Đang Re-index...";
      try {
        const res = await apiPost("/api/rag/reindex", {});
        root.querySelector("#rag-status").textContent = JSON.stringify(res, null, 2);
        if (res.embedding_status) renderEmbeddingPanel(res.embedding_status);
        toast(`Đã Re-index ${res.reindexed_chunks || 0} chunks (${res.dim || "?"}d) & đồng bộ FTS5!`, "ok");
        await refreshGraphAndStats();
      } finally {
        btnReindex.disabled = false;
        btnReindex.textContent = "🔄 Re-index .vaidb";
      }
    });
  }

  const btnCloseChunks = root.querySelector("#btn-rag-chunks-close");
  if (btnCloseChunks) btnCloseChunks.onclick = () => { root.querySelector("#rag-chunks-viewer").style.display = "none"; };
  const btnDocsRef = root.querySelector("#btn-rag-docs-refresh");
  if (btnDocsRef) btnDocsRef.onclick = loadRagDocuments;

  root.querySelector("#btn-rag-ingest").onclick = async () => {
    try {
      const res = await apiPost("/api/rag/ingest-text", {
        doc_id: root.querySelector("#rag-doc-id").value.trim(),
        text: root.querySelector("#rag-text").value,
      });
      root.querySelector("#rag-status").textContent = JSON.stringify(res, null, 2);
      toast(`Đã nạp ${res.chunks} chunks vào .vaidb!`, "ok");
      await refreshGraphAndStats();
    } catch (e) {
      toast(e.message, "error");
    }
  };

  root.querySelector("#rag-file").onchange = async (ev) => {
    const file = ev.target.files[0];
    if (!file) return;
    const fd = new FormData();
    fd.append("file", file);
    fd.append("chunk_size", root.querySelector("#rag-chunk").value);
    try {
      const res = await apiUpload("/api/rag/upload", fd);
      root.querySelector("#rag-status").textContent = JSON.stringify(res, null, 2);
      toast(`Đã nạp tệp ${file.name} (${res.format || "file"}${res.ocr_used ? " • OCR" : ""}, ${res.chunks} chunks)!`, "ok");
      ev.target.value = "";
      await refreshGraphAndStats();
    } catch (e) {
      toast(e.message, "error");
    }
  };

  root.querySelector("#btn-rag-hnsw").onclick = async () => {
    const res = await apiPost("/api/rag/build-hnsw", {});
    root.querySelector("#rag-status").textContent = JSON.stringify(res, null, 2);
    toast("Đã xây dựng chỉ mục HNSW bền vững!", "ok");
  };

  root.querySelector("#btn-rag-stats").onclick = refreshGraphAndStats;
  root.querySelector("#btn-reload-graph").onclick = refreshGraphAndStats;

  root.querySelector("#btn-rag-ask").onclick = async () => {
    try {
      const res = await apiPost("/api/rag/query", {
        question: root.querySelector("#rag-q").value,
        top_k: Number(root.querySelector("#rag-topk").value),
        evaluate_ragas: true,
      });
      root.querySelector("#rag-answer").textContent = JSON.stringify(res, null, 2);

      const ragas = res.ragas || {};
      const cv = res.citation_verification || null;
      const gCtx = Array.isArray(res.graph_context) ? res.graph_context : [];
      const cvBadge = cv
        ? `<span class="chip ${cv.citation_status === "verified" ? "chip-ok" : cv.citation_status === "partial" ? "chip-warn" : "chip-danger"}">🔍 Kiểm chứng trích dẫn: ${esc(cv.citation_status)} (${Math.round((cv.grounded_ratio || 0) * 100)}%)</span>`
        : "";
      const graphBadge = gCtx.length
        ? `<span class="chip chip-info">🕸️ GraphRAG: ${gCtx.length} bộ ba tri thức</span>`
        : "";
      const lexBadge = res.lexical_engine === "sqlite_fts5_bm25"
        ? `<span class="chip chip-info">⚡ Hybrid RRF + SQLite FTS5</span>`
        : "";
      const embBadge = res.embedding_status && res.embedding_status.mode === "dense"
        ? `<span class="chip chip-ok">🧠 ${esc(res.embedding_status.model_id || res.embedding_status.backend)}</span>`
        : "";
      const citations = Array.isArray(res.citations) && res.citations.length
        ? res.citations
        : (res.sources || []).map((s, idx) => ({
            index: idx + 1,
            doc_id: (s.metadata && (s.metadata.ma_tai_lieu || s.metadata.filename)) || s.ma || `chunk_${idx + 1}`,
            score: s.diem,
            text: (s.metadata && s.metadata.noi_dung) || s.noi_dung || s.text || JSON.stringify(s),
          }));
      const vis = root.querySelector("#rag-visual");
      vis.innerHTML = `
        <div class="card" style="background:rgba(15,23,42,.65);margin-bottom:0.75rem;padding:0.9rem;">
          ${(cvBadge || graphBadge || lexBadge || embBadge) ? `<div style="display:flex;gap:0.4rem;flex-wrap:wrap;margin-bottom:0.55rem;">${embBadge}${lexBadge}${cvBadge}${graphBadge}</div>` : ""}
          ${renderMarkdown(res.answer || "Không có phản hồi.")}
        </div>
        <div class="metric-grid">
          ${renderMetricCard("Tổng điểm RAGAS", ragas.diem_ragas ?? ragas.ragas_score)}
          ${renderMetricCard("Faithfulness (Trung thực)", ragas.do_trung_thuc ?? ragas.faithfulness)}
          ${renderMetricCard("Answer Relevancy", ragas.do_lien_quan_tra_loi ?? ragas.answer_relevancy)}
          ${renderMetricCard("Context Precision", ragas.do_chinh_xac_ngu_canh ?? ragas.context_precision)}
          ${renderMetricCard("Context Recall", ragas.do_phu_ngu_canh ?? ragas.context_recall)}
        </div>
        ${renderCitationsHtml(citations)}
      `;
      bindMarkdownCopyButtons(vis);
    } catch (e) {
      toast(e.message, "error");
    }
  };

  let lastWsDpoPath = "outputs/workspace_dpo_dataset.jsonl";

  const renderWsMessages = async (sessionId) => {
    const box = root.querySelector("#ws-chat-box");
    if (!sessionId) {
      box.innerHTML = `<div class="msg msg-bot">Chọn hoặc tạo phiên chat để xem lịch sử bền vững.</div>`;
      return;
    }
    const res = await apiGet(`/api/workspaces/messages?session_id=${encodeURIComponent(sessionId)}`);
    const msgs = res.messages || [];
    if (!msgs.length) {
      box.innerHTML = `<div class="msg msg-bot">Phiên <code>${esc(sessionId)}</code> sẵn sàng. Hãy gửi câu hỏi đầu tiên!</div>`;
      return;
    }
    box.innerHTML = msgs
      .map((m) => {
        const isUser = m.vai_tro === "user" || m.role === "user";
        const content = m.noi_dung || m.content || "";
        const mid = m.id || m.id_tin_nhan;
        if (isUser) {
          return `<div class="msg msg-user">${esc(content)}</div>`;
        }
        const rated = m.danh_gia || m.rating || "";
        return `<div class="msg msg-bot">
          <div>${esc(content)}</div>
          ${
            mid
              ? `<div class="msg-actions">
                  <button class="btn btn-sm btn-outline btn-ws-fb" data-id="${mid}" data-rate="up">👍 Tốt</button>
                  <button class="btn btn-sm btn-outline btn-ws-fb" data-id="${mid}" data-rate="down">👎 Chưa tốt</button>
                  <button class="btn btn-sm btn-outline btn-ws-fix" data-id="${mid}">✏️ Sửa → DPO</button>
                  ${rated ? `<span class="chip chip-info">${esc(rated)}</span>` : ""}
                </div>`
              : ""
          }
        </div>`;
      })
      .join("");
    box.scrollTop = box.scrollHeight;

    box.querySelectorAll(".btn-ws-fb").forEach((b) => {
      b.onclick = async () => {
        try {
          await apiPost("/api/workspaces/feedback", { message_id: Number(b.dataset.id), rating: b.dataset.rate });
          toast(`Đã ghi nhận đánh giá ${b.dataset.rate === "up" ? "👍" : "👎"}!`, "ok");
          await renderWsMessages(sessionId);
        } catch (e) {
          toast(e.message, "error");
        }
      };
    });
    box.querySelectorAll(".btn-ws-fix").forEach((b) => {
      b.onclick = async () => {
        const fixed = await uiPrompt("Nhập câu trả lời chuẩn (Chosen) để lưu thành cặp DPO:", "");
        if (!fixed || !fixed.trim()) return;
        try {
          await apiPost("/api/workspaces/feedback", {
            message_id: Number(b.dataset.id),
            rating: "down",
            corrected_answer: fixed.trim(),
          });
          toast("Đã lưu câu trả lời hiệu chỉnh (Chosen) cho DPO!", "ok");
          await renderWsMessages(sessionId);
        } catch (e) {
          toast(e.message, "error");
        }
      };
    });
  };

  const refreshSessions = async () => {
    const wid = root.querySelector("#ws-select").value || "mac_dinh";
    const sRes = await apiGet(`/api/workspaces/sessions?workspace_id=${encodeURIComponent(wid)}`);
    const sessions = sRes.sessions || [];
    const sel = root.querySelector("#ws-sess-select");
    if (!sessions.length) {
      sel.innerHTML = `<option value="">-- Chưa có phiên nào --</option>`;
      await renderWsMessages("");
      return;
    }
    const prev = sel.value;
    sel.innerHTML = sessions
      .map((s) => {
        const sid = s.ma_phien || s.id;
        return `<option value="${esc(sid)}">${esc(s.tieu_de || sid)} (${esc(sid)})</option>`;
      })
      .join("");
    if (prev && sessions.some((s) => (s.ma_phien || s.id) === prev)) {
      sel.value = prev;
    }
    await renderWsMessages(sel.value);
  };

  const refreshWorkspaces = async () => {
    const ws = await apiGet("/api/workspaces");
    const list = ws.workspaces || [];
    root.querySelector("#ws-list-box").textContent = JSON.stringify(ws, null, 2);
    const sel = root.querySelector("#ws-select");
    const prev = sel.value;
    if (list.length) {
      sel.innerHTML = list
        .map((w) => {
          const id = w.ma_workspace || w.id || "mac_dinh";
          return `<option value="${esc(id)}">${esc(w.ten || id)} (${esc(id)})</option>`;
        })
        .join("");
      if (prev && list.some((w) => (w.ma_workspace || w.id) === prev)) sel.value = prev;
    }
    await refreshSessions();
  };

  root.querySelector("#ws-select").onchange = refreshSessions;
  root.querySelector("#ws-sess-select").onchange = () => renderWsMessages(root.querySelector("#ws-sess-select").value);
  root.querySelector("#btn-ws-load-hist").onclick = () => renderWsMessages(root.querySelector("#ws-sess-select").value);
  root.querySelector("#btn-ws-refresh").onclick = refreshWorkspaces;
  root.querySelector("#btn-ws-create").onclick = withToastError(async () => {
    const name = root.querySelector("#ws-name").value.trim();
    if (!name) return;
    await apiPost("/api/workspaces", { name });
    toast(`Đã tạo workspace '${name}'`, "ok");
    await refreshWorkspaces();
  });
  root.querySelector("#btn-ws-dpo").onclick = withToastError(async () => {
    const wid = root.querySelector("#ws-select").value || null;
    const res = await apiPost("/api/workspaces/export-dpo", { workspace_id: wid });
    root.querySelector("#ws-list-box").textContent = JSON.stringify(res, null, 2);
    if (res.duong_dan) lastWsDpoPath = res.duong_dan;
    toast("Đã xuất DPO dataset từ Workspace!", "ok");
  });
  root.querySelector("#btn-ws-dl-dpo").onclick = () => downloadFile(lastWsDpoPath);
  root.querySelector("#btn-ws-new-sess").onclick = withToastError(async () => {
    const wid = root.querySelector("#ws-select").value || "mac_dinh";
    const res = await apiPost("/api/workspaces/sessions", { workspace_id: wid, title: `Phiên ${new Date().toLocaleTimeString()}` });
    await refreshSessions();
    const sid = res.ma_phien || res.id || "";
    if (sid) {
      root.querySelector("#ws-sess-select").value = sid;
      await renderWsMessages(sid);
    }
    toast("Đã tạo phiên chat bền vững mới!", "ok");
  });
  const sendWsMsg = async () => {
    const inpEl = root.querySelector("#ws-msg-in");
    let sid = root.querySelector("#ws-sess-select").value;
    const msg = inpEl.value.trim();
    if (!msg) return;
    try {
      if (!sid) {
        const wid = root.querySelector("#ws-select").value || "mac_dinh";
        const created = await apiPost("/api/workspaces/sessions", { workspace_id: wid, title: "Phiên nhanh" });
        sid = created.ma_phien || created.id;
        await refreshSessions();
        root.querySelector("#ws-sess-select").value = sid;
      }
      await apiPost("/api/workspaces/messages", { session_id: sid, message: msg });
      inpEl.value = "";
      await renderWsMessages(sid);
    } catch (e) {
      toast(e.message, "error");
    }
  };
  root.querySelector("#btn-ws-send").onclick = sendWsMsg;
  root.querySelector("#ws-msg-in").addEventListener("keydown", (e) => {
    if (e.key === "Enter") sendWsMsg();
  });

  await Promise.all([refreshGraphAndStats(), refreshWorkspaces()]);
}

