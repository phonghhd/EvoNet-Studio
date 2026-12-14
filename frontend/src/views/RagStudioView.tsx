import type { VNode } from "preact";
import { useCallback, useEffect, useMemo, useRef, useState } from "preact/hooks";
import { Badge, CitationAccordion, EmptyState, MarkdownView, MetricCard } from "../components/ui";
import { useI18n } from "../i18n/translations";
import { apiDelete, apiGet, apiPost, apiUpload, showToast } from "../lib/api";
import type {
  CitationItem,
  RagChunk,
  RagDocument,
  RagEmbeddingStatus,
  RagGraphPayload,
  RagQueryResult,
  RagStats,
  StudioBridge,
  WorkspaceRecord,
} from "../types";

export function RagStudioView({ bridge = {} }: { bridge?: StudioBridge }): VNode {
  const { t } = useI18n();
  const [activeTab, setActiveTab] = useState<"vaidb" | "graph-dpo">("vaidb");

  // Engine & Corpus state
  const [embedStatus, setEmbedStatus] = useState<RagEmbeddingStatus | null>(null);
  const [onnxPreset, setOnnxPreset] = useState("multilingual-e5-small-int8");
  const [onnxBusy, setOnnxBusy] = useState(false);
  const [reindexBusy, setReindexBusy] = useState(false);

  // Ingest state
  const [docId, setDocId] = useState("evonet_guide");
  const [chunkSize, setChunkSize] = useState(300);
  const [ingestText, setIngestText] = useState(
    "EvoNet-Studio là nền tảng LLMOps được phát triển trên framework vietnamese-ai v31.3.0. Hệ thống sử dụng KhoTriThucVAIDB hỗ trợ tìm kiếm lai HNSW và đánh giá RAGAS."
  );
  const [statusLog, setStatusLog] = useState("Sẵn sàng...");
  const [dragging, setDragging] = useState(false);
  const [uploading, setUploading] = useState(false);
  const fileInputRef = useRef<HTMLInputElement | null>(null);

  // Documents & Chunk Inspector
  const [documents, setDocuments] = useState<RagDocument[]>([]);
  const [docFilter, setDocFilter] = useState("");
  const [inspectedDoc, setInspectedDoc] = useState<string>("");
  const [inspectedChunks, setInspectedChunks] = useState<RagChunk[]>([]);
  const [loadingChunks, setLoadingChunks] = useState(false);

  // Retrieval & RAGAS Sandbox
  const [question, setQuestion] = useState("EvoNet-Studio sử dụng kho tri thức nào?");
  const [topK, setTopK] = useState(3);
  const [asking, setAsking] = useState(false);
  const [queryRes, setQueryRes] = useState<RagQueryResult | null>(null);

  // Knowledge Graph & DPO Export (Tab 2 — no duplicate chat UI)
  const [graphData, setGraphData] = useState<RagGraphPayload | null>(null);
  const [workspaces, setWorkspaces] = useState<WorkspaceRecord[]>([]);
  const [selectedWsId, setSelectedWsId] = useState("mac_dinh");
  const [dpoLog, setDpoLog] = useState("Sẵn sàng xuất dữ liệu DPO từ các đánh giá 👍/👎 trong AI Workspace...");
  const [lastDpoPath, setLastDpoPath] = useState("outputs/workspace_dpo_dataset.jsonl");
  const graphCanvasRef = useRef<HTMLCanvasElement | null>(null);

  const notify = useCallback(
    (msg: string, kind: "info" | "ok" | "warn" | "error" = "info") => {
      if (bridge.toast) bridge.toast(msg, kind);
      else showToast(msg, kind);
    },
    [bridge]
  );

  const refreshAll = useCallback(async () => {
    try {
      const [stats, docsRes, graph, wsRes] = await Promise.all([
        apiGet<RagStats>("/api/rag/stats"),
        apiGet<{ documents?: RagDocument[] }>("/api/rag/documents"),
        apiGet<RagGraphPayload>("/api/rag/graph"),
        apiGet<{ workspaces?: WorkspaceRecord[] }>("/api/workspaces"),
      ]);
      setStatusLog(JSON.stringify(stats, null, 2));
      if (stats?.embedding_status) setEmbedStatus(stats.embedding_status);
      setDocuments(docsRes.documents || []);
      setGraphData(graph);
      const wsList = wsRes.workspaces || [];
      setWorkspaces(wsList);
      if (wsList.length > 0 && !wsList.some((w) => (w.ma_workspace || w.id) === selectedWsId)) {
        setSelectedWsId(wsList[0].ma_workspace || wsList[0].id || "mac_dinh");
      }
    } catch (err) {
      notify(err instanceof Error ? err.message : String(err), "error");
    }
  }, [notify, selectedWsId]);

  useEffect(() => {
    void refreshAll();
  }, [refreshAll]);

  useEffect(() => {
    if (activeTab === "graph-dpo" && graphData && graphCanvasRef.current && bridge.drawKnowledgeGraph) {
      bridge.drawKnowledgeGraph(graphCanvasRef.current, graphData);
    }
  }, [activeTab, graphData, bridge]);

  const handleOnnxSetup = async () => {
    setOnnxBusy(true);
    try {
      const res = await apiPost<{ embedding_status?: RagEmbeddingStatus }>("/api/rag/embedding/setup", {
        preset_or_path: onnxPreset,
        auto_reindex: true,
      });
      setStatusLog(JSON.stringify(res, null, 2));
      if (res.embedding_status) setEmbedStatus(res.embedding_status);
      notify(`Đã kích hoạt ONNX CPU Embedding (${onnxPreset})!`, "ok");
      await refreshAll();
    } catch (err) {
      notify(err instanceof Error ? err.message : String(err), "error");
    } finally {
      setOnnxBusy(false);
    }
  };

  const handleReindex = async () => {
    setReindexBusy(true);
    try {
      const res = await apiPost<{ reindexed_chunks?: number; dim?: number; embedding_status?: RagEmbeddingStatus }>(
        "/api/rag/reindex",
        {}
      );
      setStatusLog(JSON.stringify(res, null, 2));
      if (res.embedding_status) setEmbedStatus(res.embedding_status);
      notify(`Đã Re-index ${res.reindexed_chunks ?? 0} chunks (${res.dim ?? "?"}d) & đồng bộ FTS5!`, "ok");
      await refreshAll();
    } catch (err) {
      notify(err instanceof Error ? err.message : String(err), "error");
    } finally {
      setReindexBusy(false);
    }
  };

  const handleIngestText = async () => {
    try {
      const res = await apiPost<{ chunks?: number }>("/api/rag/ingest-text", {
        doc_id: docId.trim() || "evonet_doc",
        text: ingestText,
        max_chars: Number(chunkSize) || 300,
      });
      setStatusLog(JSON.stringify(res, null, 2));
      notify(`Đã nạp ${res.chunks ?? 0} chunks vào .vaidb!`, "ok");
      await refreshAll();
    } catch (err) {
      notify(err instanceof Error ? err.message : String(err), "error");
    }
  };

  const uploadFiles = async (files: FileList | File[]) => {
    const arr = Array.from(files);
    if (!arr.length) return;
    setUploading(true);
    try {
      for (const file of arr) {
        const fd = new FormData();
        fd.append("file", file);
        fd.append("chunk_size", String(Number(chunkSize) || 300));
        const res = await apiUpload<{ format?: string; ocr_used?: boolean; chunks?: number }>("/api/rag/upload", fd);
        setStatusLog(JSON.stringify(res, null, 2));
        notify(
          `Đã nạp tệp ${file.name} (${res.format || "file"}${res.ocr_used ? " • OCR" : ""}, ${res.chunks ?? 0} chunks)!`,
          "ok"
        );
      }
      await refreshAll();
    } catch (err) {
      notify(err instanceof Error ? err.message : String(err), "error");
    } finally {
      setUploading(false);
      if (fileInputRef.current) fileInputRef.current.value = "";
    }
  };

  const handleBuildHnsw = async () => {
    try {
      const res = await apiPost("/api/rag/build-hnsw", {});
      setStatusLog(JSON.stringify(res, null, 2));
      notify("Đã xây dựng chỉ mục HNSW bền vững!", "ok");
    } catch (err) {
      notify(err instanceof Error ? err.message : String(err), "error");
    }
  };

  const handleInspectDoc = async (targetDocId: string) => {
    setInspectedDoc(targetDocId);
    setLoadingChunks(true);
    try {
      const res = await apiGet<{ chunks?: RagChunk[] }>(
        `/api/rag/documents/${encodeURIComponent(targetDocId)}/chunks?limit=50`
      );
      setInspectedChunks(res.chunks || []);
    } catch (err) {
      notify(err instanceof Error ? err.message : String(err), "error");
    } finally {
      setLoadingChunks(false);
    }
  };

  const handleDeleteDoc = async (targetDocId: string) => {
    const ok = bridge.uiConfirm
      ? await bridge.uiConfirm(
          `Xác nhận xóa tài liệu '${targetDocId}' cùng toàn bộ vector chunks khỏi .vaidb?`,
          { danger: true }
        )
      : true;
    if (!ok) return;
    try {
      const dr = await apiDelete<{ deleted_chunks?: number }>(
        `/api/rag/documents/${encodeURIComponent(targetDocId)}`
      );
      notify(`Đã xóa '${targetDocId}' (${dr.deleted_chunks ?? 0} chunks)!`, "ok");
      if (inspectedDoc === targetDocId) {
        setInspectedDoc("");
        setInspectedChunks([]);
      }
      await refreshAll();
    } catch (err) {
      notify(err instanceof Error ? err.message : String(err), "error");
    }
  };

  const handleAsk = async () => {
    setAsking(true);
    try {
      const res = await apiPost<RagQueryResult>("/api/rag/query", {
        question,
        top_k: Number(topK) || 3,
        evaluate_ragas: true,
      });
      setQueryRes(res);
    } catch (err) {
      notify(err instanceof Error ? err.message : String(err), "error");
    } finally {
      setAsking(false);
    }
  };

  const handleOpenInWorkspace = () => {
    window.evoUI?.setPendingWorkspaceIntent({ enableRag: true });
    if (bridge.navigate) {
      void bridge.navigate("playground");
    } else if (window.evoApp?.navigate) {
      void window.evoApp.navigate("playground");
    }
  };

  const handleExportDpo = async () => {
    try {
      const res = await apiPost<{ duong_dan?: string }>("/api/workspaces/export-dpo", {
        workspace_id: selectedWsId || null,
      });
      setDpoLog(JSON.stringify(res, null, 2));
      if (res.duong_dan) setLastDpoPath(res.duong_dan);
      notify("Đã xuất DPO dataset từ Workspace!", "ok");
    } catch (err) {
      notify(err instanceof Error ? err.message : String(err), "error");
    }
  };

  const filteredDocs = useMemo(() => {
    const q = docFilter.trim().toLowerCase();
    if (!q) return documents;
    return documents.filter(
      (d) => d.doc_id.toLowerCase().includes(q) || String(d.format || "").toLowerCase().includes(q)
    );
  }, [documents, docFilter]);

  const normalizedCitations = useMemo<CitationItem[]>(() => {
    if (!queryRes) return [];
    if (Array.isArray(queryRes.citations) && queryRes.citations.length > 0) {
      return queryRes.citations;
    }
    return (queryRes.sources || []).map((s, idx) => ({
      index: idx + 1,
      doc_id: s.metadata?.ma_tai_lieu || s.metadata?.filename || s.ma || `chunk_${idx + 1}`,
      page: s.metadata?.page,
      score: s.diem,
      text: s.metadata?.noi_dung || s.noi_dung || s.text || "",
    }));
  }, [queryRes]);

  const isDense = embedStatus?.mode === "dense";
  const ragas = queryRes?.ragas || {};

  return (
    <div class="u-rag-root" data-preact-root="1">
      {/* Subtab Header Bar */}
      <div class="u-rag-toprow">
        <div class="subtabs" role="tablist">
          <button
            type="button"
            role="tab"
            aria-selected={activeTab === "vaidb" ? "true" : "false"}
            aria-controls="sub-vaidb"
            class={`subtab-btn${activeTab === "vaidb" ? " active" : ""}`}
            data-sub="vaidb"
            onClick={() => setActiveTab("vaidb")}
          >
            {t("rag.tab.kb")}
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={activeTab === "graph-dpo" ? "true" : "false"}
            aria-controls="sub-graph-dpo"
            class={`subtab-btn${activeTab === "graph-dpo" ? " active" : ""}`}
            data-sub="graph-dpo"
            onClick={() => setActiveTab("graph-dpo")}
          >
            {t("rag.tab.graph")}
          </button>
        </div>
        <button
          type="button"
          class="btn btn-sm btn-ok"
          id="btn-rag-open-workspace"
          onClick={handleOpenInWorkspace}
        >
          {t("rag.open_workspace")}
        </button>
      </div>

      {/* Tab 1: Knowledge Base, ONNX CPU Engine, Document Library & RAGAS Sandbox */}
      <div
        class={`subpanel${activeTab === "vaidb" ? " active" : ""}`}
        id="sub-vaidb"
        role="tabpanel"
        aria-hidden={activeTab === "vaidb" ? "false" : "true"}
      >
        {/* Engine Status Card */}
        <div class="card u-rag-engine-card" id="rag-embed-card">
          <div class="u-card-head">
            <h3>{t("rag.engine_title")}</h3>
            <div class="u-badge-row" id="rag-embed-badges">
              {embedStatus ? (
                <>
                  <Badge tone={isDense ? "ok" : "warn"}>
                    {isDense
                      ? `🧠 ${embedStatus.provider || "dense"}: ${embedStatus.model_id || embedStatus.backend || "dense"} (${embedStatus.dim ?? "?"}d)`
                      : `⚠️ Hash Fallback (${embedStatus.dim ?? 384}d)`}
                  </Badge>
                  <Badge tone={embedStatus.fts5_enabled ? "info" : "warn"}>
                    {embedStatus.fts5_enabled
                      ? `⚡ SQLite FTS5 BM25 (${embedStatus.fts5_chunk_count ?? 0} chunks)`
                      : "BM25 Fallback"}
                  </Badge>
                  <Badge tone="info">📑 Table-Aware</Badge>
                  {embedStatus.reindex_required && <Badge tone="danger">🔄 Cần Re-index</Badge>}
                </>
              ) : (
                <Badge tone="info">⏳ Checking...</Badge>
              )}
            </div>
          </div>

          <p class="subtitle u-rag-embed-msg" id="rag-embed-msg">
            {embedStatus?.warning
              ? embedStatus.warning
              : embedStatus
                ? `Đang chạy nhúng ngữ nghĩa thực (${embedStatus.backend || embedStatus.model_id}, ${embedStatus.dim} chiều) kết hợp SQLite FTS5 BM25 không giới hạn số chunk & Table-Aware Chunking.`
                : "Đang kiểm tra trạng thái bộ nhúng..."}
          </p>

          <div class="u-rag-engine-controls">
            <div>
              <label for="rag-onnx-preset">Mô hình ONNX CPU INT8 (Không cần GPU/PyTorch)</label>
              <select
                id="rag-onnx-preset"
                value={onnxPreset}
                onChange={(e) => setOnnxPreset((e.currentTarget as HTMLSelectElement).value)}
              >
                <option value="multilingual-e5-small-int8">
                  Multilingual E5-Small INT8 (384d • ~129MB • Khuyến nghị VN)
                </option>
                <option value="minilm-l12-v2-int8">Multilingual MiniLM-L12-v2 INT8 (384d • ~129MB)</option>
                <option value="bge-m3-int8">BAAI BGE-M3 INT8 (1024d • ~558MB • Chính xác cao)</option>
              </select>
            </div>
            <button
              type="button"
              class="btn btn-ok"
              id="btn-rag-onnx-setup"
              disabled={onnxBusy}
              onClick={() => void handleOnnxSetup()}
            >
              {onnxBusy ? "⏳ Đang tải & nạp ONNX CPU..." : t("rag.onnx_setup")}
            </button>
            <button
              type="button"
              class={`btn ${embedStatus?.reindex_required ? "btn-ok" : "btn-outline"}`}
              id="btn-rag-reindex"
              disabled={reindexBusy}
              onClick={() => void handleReindex()}
            >
              {reindexBusy ? "⏳ Đang Re-index..." : t("rag.reindex")}
            </button>
          </div>
        </div>

        {/* Row 2: Drag-and-drop Ingest + Searchable Document Library */}
        <div class="grid-2 u-rag-main-grid">
          <div class="card">
            <h3>{t("rag.ingest_title")}</h3>

            <div
              class={`u-dropzone${dragging ? " is-dragging" : ""}`}
              onDragOver={(e) => {
                e.preventDefault();
                setDragging(true);
              }}
              onDragLeave={() => setDragging(false)}
              onDrop={(e) => {
                e.preventDefault();
                setDragging(false);
                if (e.dataTransfer?.files?.length) {
                  void uploadFiles(e.dataTransfer.files);
                }
              }}
              onClick={() => fileInputRef.current?.click()}
            >
              <input
                ref={fileInputRef}
                type="file"
                id="rag-file"
                class="u-sr-file"
                multiple
                accept=".pdf,.docx,.xlsx,.pptx,.csv,.tsv,.txt,.md,.json,.jsonl,.png,.jpg,.jpeg,.webp"
                onChange={(e) => {
                  const files = (e.currentTarget as HTMLInputElement).files;
                  if (files && files.length) void uploadFiles(files);
                }}
              />
              <div class="u-dropzone-text">{uploading ? "⏳ Đang trích xuất & lập chỉ mục..." : t("rag.dropzone")}</div>
            </div>

            <div class="form-row u-mt-sm">
              <div>
                <label for="rag-doc-id">Mã tài liệu</label>
                <input
                  type="text"
                  id="rag-doc-id"
                  value={docId}
                  onInput={(e) => setDocId((e.currentTarget as HTMLInputElement).value)}
                />
              </div>
              <div>
                <label for="rag-chunk">Chunk Size</label>
                <input
                  type="number"
                  id="rag-chunk"
                  min={50}
                  max={2000}
                  value={chunkSize}
                  onInput={(e) => setChunkSize(Number((e.currentTarget as HTMLInputElement).value) || 300)}
                />
              </div>
            </div>

            <div class="field">
              <label for="rag-text">Hoặc dán văn bản trực tiếp</label>
              <textarea
                id="rag-text"
                rows={3}
                value={ingestText}
                onInput={(e) => setIngestText((e.currentTarget as HTMLTextAreaElement).value)}
              />
            </div>

            <div class="btn-row">
              <button type="button" class="btn btn-ok" id="btn-rag-ingest" onClick={() => void handleIngestText()}>
                {t("rag.btn_ingest")}
              </button>
              <button type="button" class="btn btn-outline" id="btn-rag-hnsw" onClick={() => void handleBuildHnsw()}>
                {t("rag.btn_hnsw")}
              </button>
              <button type="button" class="btn btn-outline" id="btn-rag-stats" onClick={() => void refreshAll()}>
                📊 Refresh
              </button>
            </div>

            <details class="raw-json u-mt-sm">
              <summary>Xem log trạng thái kho .vaidb</summary>
              <div class="console u-console-sm" id="rag-status">
                {statusLog}
              </div>
            </details>
          </div>

          <div class="card">
            <div class="u-card-head">
              <h3>
                {t("rag.docs_title")} <Badge tone="info" compact>{documents.length}</Badge>
              </h3>
              <button type="button" class="btn btn-sm btn-outline" id="btn-rag-docs-refresh" onClick={() => void refreshAll()}>
                🔄
              </button>
            </div>

            <div class="field u-mb-sm">
              <input
                type="search"
                id="rag-docs-search"
                placeholder={t("rag.docs_filter")}
                value={docFilter}
                onInput={(e) => setDocFilter((e.currentTarget as HTMLInputElement).value)}
              />
            </div>

            <div class="table-wrap u-table-scroll">
              <table>
                <thead>
                  <tr>
                    <th>Mã tài liệu / Tệp</th>
                    <th>Định dạng</th>
                    <th>Chunks</th>
                    <th>Size</th>
                    <th class="u-ta-right">Thao tác</th>
                  </tr>
                </thead>
                <tbody id="rag-docs-tbody">
                  {filteredDocs.length === 0 ? (
                    <tr>
                      <td colSpan={5} class="u-table-empty">
                        Chưa có tài liệu nào khớp bộ lọc. Hãy kéo-thả tệp hoặc nạp văn bản ở bên trái.
                      </td>
                    </tr>
                  ) : (
                    filteredDocs.map((d) => {
                      const kb = d.size_bytes ? `${Math.max(1, Math.round(d.size_bytes / 1024))} KB` : "-";
                      return (
                        <tr key={d.doc_id} class={inspectedDoc === d.doc_id ? "u-row-selected" : ""}>
                          <td>
                            <code>{d.doc_id}</code>
                          </td>
                          <td>
                            <Badge tone="info" compact>
                              {String(d.format || "text").toUpperCase()}
                            </Badge>{" "}
                            {d.ocr_used && (
                              <Badge tone="warn" compact>
                                OCR
                              </Badge>
                            )}
                          </td>
                          <td>
                            <strong>{d.chunks}</strong>
                          </td>
                          <td>
                            <small class="u-muted">{kb}</small>
                          </td>
                          <td class="u-ta-right u-nowrap">
                            <button
                              type="button"
                              class="btn btn-sm btn-outline"
                              onClick={() => void handleInspectDoc(d.doc_id)}
                            >
                              👁️ Chunks
                            </button>{" "}
                            <button
                              type="button"
                              class="btn btn-sm btn-danger"
                              onClick={() => void handleDeleteDoc(d.doc_id)}
                            >
                              🗑️
                            </button>
                          </td>
                        </tr>
                      );
                    })
                  )}
                </tbody>
              </table>
            </div>

            {inspectedDoc && (
              <div class="u-chunk-inspector" id="rag-chunks-viewer">
                <div class="u-card-head">
                  <strong id="rag-chunks-title" class="u-accent-text">
                    👁️ Chunks: {inspectedDoc} ({inspectedChunks.length})
                  </strong>
                  <button
                    type="button"
                    class="btn btn-sm btn-outline"
                    id="btn-rag-chunks-close"
                    onClick={() => {
                      setInspectedDoc("");
                      setInspectedChunks([]);
                    }}
                  >
                    ✕
                  </button>
                </div>
                <div class="u-chunk-list" id="rag-chunks-body" data-no-i18n="1">
                  {loadingChunks ? (
                    <div class="subtitle">⏳ Đang tải chunks...</div>
                  ) : inspectedChunks.length === 0 ? (
                    <div class="subtitle">(Không có chunk)</div>
                  ) : (
                    inspectedChunks.map((c) => (
                      <div key={c.index} class="u-chunk-card">
                        <div class="u-chunk-meta">
                          <Badge tone="info" compact>#{c.index}</Badge>
                          {c.page && <Badge tone="ok" compact>Trang {c.page}</Badge>}
                          {c.has_table && <Badge tone="warn" compact>📊 Bảng</Badge>}
                          {c.section_path && <span class="u-chunk-sec">Mục: {c.section_path}</span>}
                          <span class="u-muted u-ml-auto">{c.char_count} ký tự</span>
                        </div>
                        <pre class="u-chunk-text">{c.text}</pre>
                      </div>
                    ))
                  )}
                </div>
              </div>
            )}
          </div>
        </div>

        {/* Row 3: Hybrid Retrieval & RAGAS Evaluation Sandbox */}
        <div class="card">
          <h3>{t("rag.ask_title")}</h3>
          <div class="u-rag-ask-row">
            <div>
              <label for="rag-q">Câu hỏi kiểm thử kho tài liệu</label>
              <input
                type="text"
                id="rag-q"
                value={question}
                onInput={(e) => setQuestion((e.currentTarget as HTMLInputElement).value)}
                onKeyDown={(e) => {
                  if (e.key === "Enter") void handleAsk();
                }}
              />
            </div>
            <div>
              <label for="rag-topk">Top-K</label>
              <input
                type="number"
                id="rag-topk"
                min={1}
                max={10}
                value={topK}
                onInput={(e) => setTopK(Number((e.currentTarget as HTMLInputElement).value) || 3)}
              />
            </div>
            <button
              type="button"
              class="btn btn-ok"
              id="btn-rag-ask"
              disabled={asking}
              onClick={() => void handleAsk()}
            >
              {asking ? "⏳..." : t("rag.btn_ask")}
            </button>
          </div>

          <div id="rag-visual" class="u-mt-md">
            {queryRes && (
              <>
                <div class="surface-box u-mb-md">
                  <div class="u-badge-row u-mb-sm">
                    {queryRes.embedding_status?.mode === "dense" && (
                      <Badge tone="ok">
                        🧠 {queryRes.embedding_status.model_id || queryRes.embedding_status.backend}
                      </Badge>
                    )}
                    {queryRes.lexical_engine === "sqlite_fts5_bm25" && (
                      <Badge tone="info">⚡ Hybrid RRF + SQLite FTS5</Badge>
                    )}
                    {queryRes.citation_verification && (
                      <Badge
                        tone={
                          queryRes.citation_verification.citation_status === "verified"
                            ? "ok"
                            : queryRes.citation_verification.citation_status === "partial"
                              ? "warn"
                              : "danger"
                        }
                      >
                        🔍 Trích dẫn: {queryRes.citation_verification.citation_status} (
                        {Math.round((queryRes.citation_verification.grounded_ratio || 0) * 100)}%)
                      </Badge>
                    )}
                    {Array.isArray(queryRes.graph_context) && queryRes.graph_context.length > 0 && (
                      <Badge tone="info">🕸️ GraphRAG: {queryRes.graph_context.length} bộ ba</Badge>
                    )}
                  </div>
                  <MarkdownView text={queryRes.answer || "Không có phản hồi."} thinkingLabel={t("rag.thinking")} />
                </div>

                <div class="metric-grid">
                  <MetricCard label="Tổng điểm RAGAS" value={ragas.diem_ragas ?? ragas.ragas_score} />
                  <MetricCard label="Faithfulness" value={ragas.do_trung_thuc ?? ragas.faithfulness} />
                  <MetricCard label="Answer Relevancy" value={ragas.do_lien_quan_tra_loi ?? ragas.answer_relevancy} />
                  <MetricCard label="Context Precision" value={ragas.do_chinh_xac_ngu_canh ?? ragas.context_precision} />
                  <MetricCard label="Context Recall" value={ragas.do_phu_ngu_canh ?? ragas.context_recall} />
                </div>

                <CitationAccordion citations={normalizedCitations} headerLabel={t("rag.citations_header")} />
              </>
            )}
          </div>

          <details class="raw-json u-mt-sm">
            <summary>Xem Raw JSON phản hồi RAG &amp; RAGAS</summary>
            <div class="console u-console-sm" id="rag-answer">
              {queryRes ? JSON.stringify(queryRes, null, 2) : "Kết quả trả lời, nguồn trích dẫn và điểm RAGAS sẽ xuất hiện tại đây..."}
            </div>
          </details>
        </div>
      </div>

      {/* Tab 2: Knowledge Graph + DPO Dataset Export (Zero Duplicate Chat UI) */}
      <div
        class={`subpanel${activeTab === "graph-dpo" ? " active" : ""}`}
        id="sub-graph-dpo"
        role="tabpanel"
        aria-hidden={activeTab === "graph-dpo" ? "false" : "true"}
      >
        <div class="grid-2">
          <div class="card">
            <div class="u-card-head">
              <h3>🕸️ Đồ thị Tri thức Thực (GraphExtractor + NetworkXStore)</h3>
              <button
                type="button"
                class="btn btn-sm btn-outline"
                id="btn-reload-graph"
                onClick={() => void refreshAll()}
              >
                🔄 Vẽ lại
              </button>
            </div>
            <canvas ref={graphCanvasRef} id="rag-graph-canvas" class="chart-canvas" width={560} height={310} />
          </div>

          <div class="card">
            <h3>📦 Xuất DPO Dataset từ AI Workspace (SQLite)</h3>
            <p class="subtitle u-mb-md">
              Toàn bộ cuộc trò chuyện Workspace &amp; đánh giá 👍/👎/✏️ Sửa đã được hợp nhất về <strong>AI Workspace</strong> để tránh trùng lặp giao diện. Bạn có thể xuất dữ liệu DPO trực tiếp tại đây hoặc ngay trong thanh bên của AI Workspace.
            </p>
            {workspaces.length === 0 ? (
              <EmptyState
                icon="🗂️"
                title="Chưa có Workspace SQLite"
                subtitle="Mở AI Workspace → chế độ Workspace DPO để tạo phiên hỏi đáp có lưu đánh giá."
                action={
                  <button type="button" class="btn btn-ok btn-sm" onClick={handleOpenInWorkspace}>
                    {t("rag.open_workspace")}
                  </button>
                }
              />
            ) : (
              <>
                <div class="field">
                  <label for="rag-dpo-ws">Chọn Workspace nguồn</label>
                  <select
                    id="rag-dpo-ws"
                    value={selectedWsId}
                    onChange={(e) => setSelectedWsId((e.currentTarget as HTMLSelectElement).value)}
                  >
                    {workspaces.map((w) => {
                      const wid = w.ma_workspace || w.id || "mac_dinh";
                      return (
                        <option key={wid} value={wid}>
                          {w.ten || w.name || wid} ({wid})
                        </option>
                      );
                    })}
                  </select>
                </div>
                <div class="btn-row">
                  <button type="button" class="btn btn-ok btn-sm" onClick={() => void handleExportDpo()}>
                    📦 Xuất DPO từ Feedback
                  </button>
                  <button
                    type="button"
                    class="btn btn-outline btn-sm"
                    onClick={() => bridge.downloadFile && void bridge.downloadFile(lastDpoPath)}
                  >
                    ⬇️ Tải file DPO
                  </button>
                  <button type="button" class="btn btn-outline btn-sm" onClick={handleOpenInWorkspace}>
                    {t("rag.open_workspace")}
                  </button>
                </div>
                <div class="console u-console-sm u-mt-sm">{dpoLog}</div>
              </>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
