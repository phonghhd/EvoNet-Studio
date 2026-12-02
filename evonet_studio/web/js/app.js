import { apiGet, apiPost, closeAllEventStreams, esc, getEntToken, setEntToken, toast } from "./api.js";
import { renderData, renderOverview, renderTraining } from "./views_part1.js";
import { renderAgents, renderDeploy, renderRag } from "./views_part2.js";

async function renderEnterpriseLazy(container) {
  const mod = await import("./views_enterprise.js");
  return mod.renderEnterprise(container);
}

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
    render: renderEnterpriseLazy,
  },
};

let currentView = "overview";

function showLoginModal(show) {
  const modal = document.getElementById("ent-login-modal");
  if (modal) modal.style.display = show ? "flex" : "none";
}

async function syncEnterpriseSession() {
  const chip = document.getElementById("user-role-chip");
  if (window.evoEdition !== "Enterprise") {
    if (chip) chip.style.display = "none";
    showLoginModal(false);
    return true;
  }
  if (!getEntToken()) {
    if (chip) chip.style.display = "none";
    showLoginModal(true);
    return false;
  }
  try {
    const me = await apiGet("/api/sso/me");
    const p = me.profile || {};
    if (chip) {
      chip.style.display = "inline-flex";
      chip.textContent = `👤 ${p.username || "user"} (${p.role || "viewer"})`;
    }
    showLoginModal(false);
    return true;
  } catch (_) {
    setEntToken("");
    if (chip) chip.style.display = "none";
    showLoginModal(true);
    return false;
  }
}

async function syncHeaderStatus() {
  try {
    const ov = await apiGet("/api/overview");
    window.evoEdition = ov.edition || "Open-Source";
    document.getElementById("framework-badge").textContent = `vietnamese-ai v${ov.vietnamese_ai_version}`;
    document.getElementById("edition-pill").textContent = `${window.evoEdition} • Zero-Gradio`;
    document.getElementById("active-jobs-chip").textContent = `Jobs đang chạy: ${ov.active_jobs ?? 0}`;

    const entNav = document.getElementById("nav-enterprise");
    if (entNav) {
      entNav.style.display = window.evoEdition === "Enterprise" ? "flex" : "none";
    }

    const upgradeLink = document.getElementById("upgrade-ent-link");
    const accountLink = document.getElementById("portal-account-link");
    const portalBase = (ov.portal_url || "https://evonet-studio-portal.founder-27e.workers.dev").replace(/\/+$/, "");
    if (upgradeLink) {
      if (window.evoEdition === "Enterprise") {
        upgradeLink.style.display = "none";
      } else {
        const mac = ov.machine_mac || "";
        upgradeLink.href = mac
          ? `${portalBase}/?mac=${encodeURIComponent(mac)}#checkout`
          : `${portalBase}/#checkout`;
        upgradeLink.title = mac ? `Tự động điền MAC máy chủ (${mac}) trên Portal` : "Nâng cấp lên bản Pro / Enterprise";
        upgradeLink.style.display = "inline-flex";
      }
    }
    if (accountLink) {
      if (window.evoEdition === "Enterprise") {
        accountLink.style.display = "none";
      } else {
        accountLink.href = `${portalBase}/account`;
        accountLink.style.display = "inline-flex";
      }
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
  // Always close any lingering SSE EventSource connections before switching views
  closeAllEventStreams();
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
    container.innerHTML = `<div class="card"><h3>⚠️ Lỗi tải giao diện</h3><div class="console">${esc(err.message)}</div></div>`;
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
  requireLogin: () => showLoginModal(true),
  syncSession: syncEnterpriseSession,
};

document.addEventListener("DOMContentLoaded", async () => {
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

  const modalLoginBtn = document.getElementById("btn-modal-ent-login");
  if (modalLoginBtn) {
    const doModalLogin = async () => {
      const errEl = document.getElementById("modal-ent-err");
      errEl.textContent = "";
      try {
        const r = await apiPost("/api/sso/login", {
          username: document.getElementById("modal-ent-user").value.trim(),
          password: document.getElementById("modal-ent-pass").value,
        });
        setEntToken(r.access_token);
        await syncEnterpriseSession();
        toast(`Chào mừng ${r.username} (${r.role})!`, "ok");
        let targetView = currentView;
        if (window.evoEdition === "Enterprise") {
          try {
            const lic = await apiGet("/api/enterprise/license");
            if (!lic.valid) {
              targetView = "enterprise";
              toast("Bản quyền Enterprise chưa kích hoạt hoặc đã thu hồi — chuyển sang tab Enterprise để kích hoạt.", "warn");
            }
          } catch (_) {}
        }
        await navigate(targetView);
      } catch (e) {
        errEl.textContent = `Đăng nhập thất bại: ${e.message}`;
      }
    };
    modalLoginBtn.onclick = doModalLogin;
    document.getElementById("modal-ent-pass").addEventListener("keydown", (e) => {
      if (e.key === "Enter") doModalLogin();
    });
  }

  await syncHeaderStatus();
  const authed = await syncEnterpriseSession();
  if (authed) {
    let initialView = "overview";
    if (window.evoEdition === "Enterprise") {
      try {
        const lic = await apiGet("/api/enterprise/license");
        if (!lic.valid) {
          initialView = "enterprise";
          toast("Bản quyền Enterprise chưa kích hoạt hoặc đã thu hồi — vui lòng nạp license.key mới.", "warn");
        }
      } catch (_) {}
    }
    await navigate(initialView);
  }
  window.addEventListener("beforeunload", closeAllEventStreams);
  window.addEventListener("unhandledrejection", (ev) => {
    const msg = (ev.reason && ev.reason.message) || String(ev.reason || "Unhandled async error");
    toast(msg, "error");
    ev.preventDefault();
  });
  setInterval(syncHeaderStatus, 10000);
});
