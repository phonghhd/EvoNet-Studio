import {
  downloadFile,
  drawKnowledgeGraph,
  esc,
  toast,
  uiConfirm,
  uiPrompt,
} from "./api.js?v=3.0";

// =========================================================================
// VIEW 4: RAG STUDIO (.vaidb ONNX CPU + SQLite FTS5 + Table-Aware + GRAPHRAG)
// Delegated to compiled Preact + TypeScript RagStudioView (`studio-ui.js`).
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
    <div class="card" role="alert">
      <h3>${esc("RAG Studio (.vaidb)")}</h3>
      <p class="subtitle">${esc("Không thể nạp gói giao diện Preact (studio-ui.js). Vui lòng tải lại trang hoặc chạy `npm run build` trong thư mục frontend/.")}</p>
    </div>
  `;
}
