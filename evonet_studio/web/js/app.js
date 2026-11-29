import { apiGet, toast } from "./api.js";
import { renderEnterprise } from "./views_enterprise.js";
import { renderData, renderOverview, renderTraining } from "./views_part1.js";
import { renderAgents, renderDeploy, renderRag } from "./views_part2.js";

const VIEWS = {
  overview: {
    title: "Tổng quan & Giám sát Hệ thống",
    subtitle: "TheoDoiHeThong • TheoDoiGPU • MayTinhTien • Async JobManager • Prometheus",
    render: renderOverview,
  },
  data: {
    title: "Dữ liệu, DataLake DVC & Data Defense",
    subtitle: "HoDuLieu • QuanLyPhienBan • PhongThuDuLieu • KhienBaoVeHinhAnh • SinhDuLieuTuDong",
    render: renderData,
  },
  training: {
    title: "Huấn luyện, Căn chỉnh & Cloud GPU",
    subtitle: "BoTinhChinhMoHinh • SFT/CPT/DPO/SimPO/ORPO/KTO/GRPO/BitLoRA • VRAM Planner • Presets",
    render: renderTraining,
  },
  rag: {
    title: "RAG Studio, .vaidb HNSW & Workspaces",
    subtitle: "RAGPipeline • KhoTriThucVAIDB • GraphExtractor + NetworkXStore • DanhGiaRAG (RAGAS)",
    render: renderRag,
  },
  agents: {
    title: "Chat, Edge Inference, Agents & Workflow DAG",
    subtitle: "DongCoSuyLuanEdge • MemGPT • Agent Tool-Tuning • HeThongSwarm • DAG • Arena & Flywheel",
    render: renderAgents,
  },
  deploy: {
    title: "Eval Gate, Model Registry, Export & 1-Click Deploy",
    subtitle: "CongKiemDinhMoHinh • LLM-as-a-Judge • lm-eval • QuanLyMoHinh • Edge Hub • GGUF/ONNX",
    render: renderDeploy,
  },
  enterprise: {
    title: "Enterprise Admin Console",
    subtitle: "Schnorr RFC5114 License • RBAC SSO (PBKDF2) • API Key Quota • Multi-Tenant SaaS • Audit & PII",
    render: renderEnterprise,
  },
};

let currentView = "overview";

async function syncHeaderStatus() {
  try {
    const ov = await apiGet("/api/overview");
    document.getElementById("framework-badge").textContent = `vietnamese-ai v${ov.vietnamese_ai_version}`;
    document.getElementById("edition-pill").textContent = `${ov.edition || "Open-Source"} • Zero-Gradio`;
    document.getElementById("active-jobs-chip").textContent = `Jobs đang chạy: ${ov.active_jobs ?? 0}`;

    const entNav = document.getElementById("nav-enterprise");
    if (entNav) {
      entNav.style.display = ov.edition === "Enterprise" ? "flex" : "none";
    }

    const srvRunning = ov.server_status && ov.server_status.running;
    const srvChip = document.getElementById("server-state-chip");
    srvChip.textContent = srvRunning ? `API Server: Online (PID ${ov.server_status.pid})` : "API Server: Offline";
    srvChip.className = `chip ${srvRunning ? "chip-ok" : "chip-warn"}`;

    const hw = ov.hardware || {};
    document.getElementById("sidebar-hw").textContent =
      `CPU ${hw.cpu_percent ?? 0}% • RAM ${hw.ram_used_gb ?? 0}/${hw.ram_total_gb ?? 0} GB • GPU: ${hw.gpu_count ?? 0}`;
  } catch (_) {}
}

async function navigate(viewKey) {
  const meta = VIEWS[viewKey] || VIEWS.overview;
  currentView = viewKey;
  document.getElementById("view-title").textContent = meta.title;
  document.getElementById("view-subtitle").textContent = meta.subtitle;

  document.querySelectorAll("#side-nav .nav-item").forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.view === viewKey);
  });

  const container = document.getElementById("view-container");
  container.innerHTML = `<div class="loading-box">Đang tải phân khu ${meta.title}...</div>`;
  try {
    await meta.render(container);
  } catch (err) {
    container.innerHTML = `<div class="card"><h3>⚠️ Lỗi tải giao diện</h3><div class="console">${err.message}</div></div>`;
    toast(err.message, "error");
  }
  await syncHeaderStatus();
}

window.evoApp = {
  navigate: async (viewKey, subtab = null, afterRender = null) => {
    await navigate(viewKey);
    if (subtab) {
      const btn = document.querySelector(`.subtab-btn[data-sub="${subtab}"]`);
      if (btn) btn.click();
    }
    if (typeof afterRender === "function") {
      afterRender(document.getElementById("view-container"));
    }
  },
};

document.addEventListener("DOMContentLoaded", () => {
  document.querySelectorAll("#side-nav .nav-item").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.getElementById("sidebar").classList.remove("open");
      navigate(btn.dataset.view);
    });
  });

  document.getElementById("global-refresh-btn").addEventListener("click", () => {
    navigate(currentView);
  });

  document.getElementById("toggle-sidebar-btn").addEventListener("click", () => {
    document.getElementById("sidebar").classList.toggle("open");
  });

  navigate("overview");
  setInterval(syncHeaderStatus, 10000);
});
