import {
  apiGet,
  apiPost,
  bindSubtabs,
  closeAllEventStreams,
  copyText,
  esc,
  getEntToken,
  setEntToken,
  streamJobSSE,
  toast,
} from "./api.js?v=2.7";
import { renderData, renderOverview, renderTraining } from "./views_part1.js?v=2.7";
import { renderAgents, renderDeploy, renderRag } from "./views_part2.js?v=2.7";

async function renderEnterpriseLazy(container) {
  const mod = await import("./views_enterprise.js?v=2.7");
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
  const entNavLabel = document.querySelector("#nav-enterprise .nav-label");
  if (window.evoEdition !== "Enterprise") {
    window.evoRole = "";
    window.evoUser = "";
    if (chip) chip.style.display = "none";
    showLoginModal(false);
    return true;
  }
  if (!getEntToken()) {
    window.evoRole = "";
    window.evoUser = "";
    if (chip) chip.style.display = "none";
    showLoginModal(true);
    return false;
  }
  try {
    const me = await apiGet("/api/sso/me");
    const p = me.profile || {};
    const role = String(p.role || "viewer").toLowerCase();
    window.evoRole = role;
    window.evoUser = p.username || "user";
    if (chip) {
      chip.style.display = "inline-flex";
      chip.textContent = `👤 ${window.evoUser} (${role})`;
    }
    if (entNavLabel) {
      entNavLabel.textContent = role === "admin" ? "Enterprise Admin" : "Không gian Enterprise";
    }
    if (currentView === "enterprise") {
      document.getElementById("view-title").textContent =
        role === "admin" ? "Enterprise Admin Console" : "Không gian Enterprise";
      document.getElementById("view-subtitle").textContent =
        role === "admin"
          ? "Schnorr RFC5114 License • RBAC SSO (PBKDF2) • API Key Quota • Multi-Tenant SaaS • Audit & PII"
          : "Hồ sơ RBAC SSO • Kho tri thức Tenant được cấp • Trợ lý Pháp lý & Trích xuất VN • MCP Tools";
    }
    showLoginModal(false);
    return true;
  } catch (_) {
    setEntToken("");
    window.evoRole = "";
    window.evoUser = "";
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
    const licModalBtn = document.getElementById("open-license-modal-btn");
    const forgotLink = document.getElementById("modal-ent-portal-forgot");
    const portalBase = (ov.portal_url || "https://evonet-studio-portal.founder-27e.workers.dev").replace(/\/+$/, "");
    if (forgotLink) forgotLink.href = `${portalBase}/account`;
    const mac = ov.machine_mac || "";
    const studioOrigin = window.location.origin;
    const isEnt = window.evoEdition === "Enterprise";
    const portalQs = new URLSearchParams();
    if (mac) portalQs.set("mac", mac);
    portalQs.set("studio_url", studioOrigin);
    const qsSuffix = portalQs.toString() ? `?${portalQs.toString()}` : "";

    if (upgradeLink) {
      if (isEnt) {
        upgradeLink.style.display = "none";
      } else {
        upgradeLink.href = `${portalBase}/${qsSuffix}#plans`;
        upgradeLink.title = mac ? `Xem Dùng thử 14 ngày & gói Pro/Enterprise (tự điền MAC ${mac})` : "Xem gói Pro / Enterprise";
        upgradeLink.style.display = "inline-flex";
      }
    }
    if (accountLink) {
      if (isEnt) {
        accountLink.style.display = "none";
      } else {
        accountLink.href = `${portalBase}/account${qsSuffix}`;
        accountLink.title = "Mở trang Tài khoản & Quản lý máy trên EvoNet Portal (kết nối tự động về Studio)";
        accountLink.style.display = "inline-flex";
      }
    }
    if (licModalBtn) {
      licModalBtn.style.display = isEnt ? "none" : "inline-flex";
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
  const safeKey = VIEWS[viewKey] ? viewKey : "overview";
  const meta = VIEWS[safeKey];
  currentView = safeKey;
  try {
    const wantHash = `#${safeKey}`;
    if (window.location.hash !== wantHash) {
      window.history.replaceState({}, "", `${window.location.pathname}${window.location.search}${wantHash}`);
    }
  } catch (_) {}
  if (safeKey === "enterprise" && window.evoRole && window.evoRole !== "admin") {
    document.getElementById("view-title").textContent = "Không gian Enterprise";
    document.getElementById("view-subtitle").textContent =
      "Hồ sơ RBAC SSO • Kho tri thức Tenant được cấp • Trợ lý Pháp lý & Trích xuất VN • MCP Tools";
  } else {
    document.getElementById("view-title").textContent = meta.title;
    document.getElementById("view-subtitle").textContent = meta.subtitle;
  }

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
  openAccountModal: (tab = "acc-upload") => openAccountModal(tab),
};

function switchAccountModalTab(subKey) {
  const modal = document.getElementById("account-modal");
  if (!modal) return;
  modal.querySelectorAll("#acc-modal-tabs .subtab-btn").forEach((b) => {
    b.classList.toggle("active", b.dataset.sub === subKey);
  });
  modal.querySelectorAll(".subpanel").forEach((p) => {
    p.classList.toggle("active", p.id === `sub-${subKey}`);
  });
}

async function refreshAccountModalStatus() {
  const statusBar = document.getElementById("acc-status-bar");
  const rtSummary = document.getElementById("acc-runtime-summary");
  const dockerCmdEl = document.getElementById("acc-docker-cmd");
  const portalAccLink = document.getElementById("acc-open-portal-account");
  const portalBuyLink = document.getElementById("acc-open-portal-buy");
  const modalPortalAcc = document.getElementById("acc-modal-portal-account");
  try {
    const st = await apiGet("/api/account/status");
    const rt = st.runtime || { installed: false, source: "none" };
    const plat = st.platform || {};
    const mac = st.machine_mac || "";
    const portalBase = (st.portal_url || "https://evonet-studio-portal.founder-27e.workers.dev").replace(/\/+$/, "");
    const studioOrigin = window.location.origin;
    const cbState = st.callback_state ? `&cb_state=${encodeURIComponent(st.callback_state)}` : "";
    const accHref = `${portalBase}/account?mac=${encodeURIComponent(mac)}&studio_url=${encodeURIComponent(studioOrigin)}${cbState}`;

    if (portalAccLink) portalAccLink.href = accHref;
    if (modalPortalAcc) modalPortalAcc.href = accHref;
    if (portalBuyLink) {
      portalBuyLink.href = `${portalBase}/?mac=${encodeURIComponent(mac)}&studio_url=${encodeURIComponent(studioOrigin)}${cbState}#plans`;
    }

    if (statusBar) {
      statusBar.innerHTML = `
        <span class="chip chip-info">Phiên bản: ${esc(st.edition || "Open-Source")}</span>
        <span class="chip chip-info">MAC: <code>${esc(mac || "-")}</code></span>
        <button class="btn btn-sm btn-outline" type="button" id="btn-acc-copy-mac" style="padding:0.15rem 0.5rem;font-size:0.74rem;">📋 Copy MAC</button>
        <span class="chip ${rt.installed ? "chip-ok" : "chip-warn"}">Runtime: ${rt.installed ? `✅ Sẵn sàng (${esc(rt.source)})` : "⚠️ Chưa cài Cython Runtime"}</span>
        ${st.license_valid ? `<span class="chip chip-ok">📜 License: ${esc((st.license && st.license.tier) || "Valid")}</span>` : ""}
      `;
      const cpBtn = document.getElementById("btn-acc-copy-mac");
      if (cpBtn) cpBtn.onclick = () => copyText(mac, "MAC Máy chủ");
    }

    if (rtSummary) {
      rtSummary.innerHTML = rt.installed
        ? `<div class="chip chip-ok" style="display:inline-flex;">✅ Enterprise Runtime đã sẵn sàng (${esc(rt.source)}) — chỉ cần kích hoạt trên Portal /account hoặc nạp license.key là tự chuyển sang Enterprise!</div>`
        : `<div class="chip chip-warn" style="display:inline-flex;">⚠️ Máy hiện mới có core Open-Source (${esc(plat.os || "?")}/${esc(plat.arch || "?")}/${esc(plat.python_tag || "?")}). Hãy kích hoạt trên Portal /account rồi bấm cài Cython .whl ở dưới hoặc chạy Docker.</div>`;
    }

    const dockerImg = st.docker_image || "ghcr.io/phonghhd/evonet-enterprise:v2";
    if (dockerCmdEl) {
      dockerCmdEl.textContent = [
        `docker pull ${dockerImg}`,
        `# Nếu đã tải EvoNet_Enterprise.zip từ Portal, giải nén rồi chạy:`,
        `docker compose -f docker-compose.enterprise.yml up -d`,
      ].join("\n");
    }
  } catch (err) {
    if (statusBar) statusBar.innerHTML = `<span class="chip chip-danger">Lỗi tải trạng thái: ${esc(err.message)}</span>`;
  }
}

async function openAccountModal(initialSub = "acc-upload") {
  const modal = document.getElementById("account-modal");
  if (!modal) return;
  modal.style.display = "flex";
  switchAccountModalTab(initialSub);
  await refreshAccountModalStatus();
}

function closeAccountModal() {
  const modal = document.getElementById("account-modal");
  if (modal) modal.style.display = "none";
}

async function handleActivationResult(res) {
  if (!res) return;
  if (res.status === "upgraded" || res.upgraded) {
    let generatedPwdNotice = Boolean(res.sso && res.sso.generated_password_notice);
    if (res.sso && res.sso.access_token) {
      setEntToken(res.sso.access_token);
    } else if (res.handoff_code) {
      try {
        const ex = await apiPost("/api/sso/exchange-handoff", { code: res.handoff_code });
        if (ex && ex.access_token) {
          setEntToken(ex.access_token);
          generatedPwdNotice = Boolean(ex.generated_password_notice);
        }
      } catch (_) {}
    }
    closeAccountModal();
    await syncHeaderStatus();
    const authed = await syncEnterpriseSession();
    toast("🎉 Đã kích hoạt & chuyển nóng sang EvoNet-Studio Enterprise!", "ok");
    if (generatedPwdNotice) {
      toast("Lưu ý: Bạn đang đăng nhập tài khoản admin mặc định — hãy đổi mật khẩu trong tab Enterprise Admin.", "warn");
    }
    if (authed) {
      await navigate("enterprise");
    }
    return;
  }

  if (res.status === "license_saved_runtime_required") {
    const tier = (res.license && res.license.tier) || "Enterprise";
    toast(`✅ Đã xác thực chứng thư ${tier}! Hãy cài Enterprise Runtime (Cython .whl hoặc Docker) để mở khóa.`, "ok");
    await refreshAccountModalStatus();
    switchAccountModalTab("acc-runtime");
    return;
  }

  toast("✅ Đã lưu chứng thư bản quyền hợp lệ.", "ok");
  await refreshAccountModalStatus();
}

function bindAccountModalEvents() {
  const modal = document.getElementById("account-modal");
  if (!modal) return;
  bindSubtabs(modal);

  const closeBtn = document.getElementById("btn-close-acc-modal");
  if (closeBtn) closeBtn.onclick = closeAccountModal;
  modal.addEventListener("click", (ev) => {
    if (ev.target === modal) closeAccountModal();
  });

  const openLicBtn = document.getElementById("open-license-modal-btn");
  if (openLicBtn) openLicBtn.onclick = () => openAccountModal("acc-upload");

  const licFileInp = document.getElementById("acc-lic-file");
  const licTextInp = document.getElementById("acc-lic-text");
  const uploadOut = document.getElementById("acc-upload-out");
  if (licFileInp) {
    licFileInp.onchange = async (ev) => {
      const file = ev.target.files[0];
      if (!file) return;
      licTextInp.value = await file.text();
      uploadOut.textContent = `Đã đọc tệp ${file.name} (${file.size} bytes). Bấm nút Xác thực & Kích hoạt bên dưới.`;
    };
  }
  const uploadBtn = document.getElementById("btn-acc-upload-go");
  if (uploadBtn) {
    uploadBtn.onclick = async () => {
      const content = licTextInp.value.trim();
      if (!content) {
        toast("Vui lòng chọn tệp license.key hoặc dán nội dung JSON trước.", "warn");
        return;
      }
      uploadOut.textContent = "Đang xác thực chữ ký Schnorr RFC5114...";
      try {
        const res = await apiPost("/api/account/upload-license", {
          license_content: content,
          admin_email: document.getElementById("acc-up-email").value.trim(),
          admin_password: document.getElementById("acc-up-pass").value,
        });
        uploadOut.textContent = JSON.stringify(res, null, 2);
        await handleActivationResult(res);
      } catch (e) {
        uploadOut.textContent = `❌ ${e.message}`;
        toast(e.message, "error");
      }
    };
  }

  const copyDockerBtn = document.getElementById("btn-acc-copy-docker");
  if (copyDockerBtn) {
    copyDockerBtn.onclick = () => {
      const txt = document.getElementById("acc-docker-cmd").textContent || "";
      copyText(txt, "Lệnh Docker Enterprise");
    };
  }

  const installWhlBtn = document.getElementById("btn-acc-install-whl");
  if (installWhlBtn) {
    installWhlBtn.onclick = async () => {
      const con = document.getElementById("acc-runtime-console");
      con.textContent = "Đang khởi tạo tác vụ tải & cài đặt Enterprise Runtime (Cython .whl)...\n";
      try {
        const job = await apiPost("/api/account/install-runtime", {
          admin_email: document.getElementById("acc-up-email").value.trim(),
          admin_password: document.getElementById("acc-up-pass").value.trim(),
        });
        streamJobSSE(job.job_id, {
          onLog: (d) => {
            con.textContent += (d.lines || []).join("\n") + "\n";
            con.scrollTop = con.scrollHeight;
          },
          onDone: async (d) => {
            if (d.status === "completed" && d.result) {
              con.textContent += "\n✅ Cài đặt Enterprise Runtime thành công!\n";
              await handleActivationResult(d.result);
            } else {
              const errMsg = d.error || "Cài đặt thất bại.";
              con.textContent += `\n❌ ${errMsg}\n`;
              toast(errMsg, "error");
            }
          },
        });
      } catch (e) {
        con.textContent = `❌ ${e.message}`;
        toast(e.message, "error");
      }
    };
  }
}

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
      modalLoginBtn.disabled = true;
      const origLabel = modalLoginBtn.textContent;
      modalLoginBtn.textContent = "⏳ Đang xác thực...";
      try {
        const totpVal = (document.getElementById("modal-ent-totp")?.value || "").trim();
        const r = await apiPost("/api/sso/login", {
          username: document.getElementById("modal-ent-user").value.trim(),
          password: document.getElementById("modal-ent-pass").value,
          set_cookie: true,
          ...(totpVal ? { totp_code: totpVal } : {}),
        });
        setEntToken(r.access_token);
        await syncEnterpriseSession();
        const syncNote = r.auth_source === "portal_owner_sync" ? " (đã đồng bộ từ EvoNet Portal)" : "";
        toast(`Chào mừng ${r.username} (${r.role})${syncNote}!`, "ok");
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
      } finally {
        modalLoginBtn.disabled = false;
        modalLoginBtn.textContent = origLabel;
      }
    };
    modalLoginBtn.onclick = doModalLogin;
    document.getElementById("modal-ent-pass").addEventListener("keydown", (e) => {
      if (e.key === "Enter") doModalLogin();
    });
  }

  bindAccountModalEvents();

  const urlParams = new URLSearchParams(window.location.search);
  const activatedState = urlParams.get("activated");
  const activateErr = urlParams.get("activate_error");
  const handoffCode = urlParams.get("handoff") || urlParams.get("ent_handoff");
  const hintEmail = (urlParams.get("email") || "").trim();
  if (activatedState || activateErr || handoffCode || hintEmail) {
    window.history.replaceState({}, document.title, window.location.pathname);
  }
  await syncHeaderStatus();
  if (window.evoEdition === "Enterprise") {
    apiGet("/api/sso/oidc/status")
      .then((st) => {
        const wrap = document.getElementById("modal-oidc-wrap");
        const btn = document.getElementById("btn-modal-oidc-login");
        if (wrap && btn && st && st.enabled) {
          btn.textContent = `🔐 Đăng nhập bằng ${st.provider_label || "OIDC SSO"}`;
          wrap.style.display = "block";
        }
      })
      .catch(() => {});
  }
  if (handoffCode && window.evoEdition === "Enterprise") {
    try {
      const ex = await apiPost("/api/sso/exchange-handoff", { code: handoffCode });
      if (ex && ex.access_token) {
        setEntToken(ex.access_token);
        if (ex.generated_password_notice) {
          toast("Đã tự đăng nhập Admin lần đầu — hãy đổi mật khẩu trong tab Enterprise Admin.", "warn");
        }
      }
    } catch (_) {}
  }
  const authed = await syncEnterpriseSession();
  if (!authed && window.evoEdition === "Enterprise") {
    const userInp = document.getElementById("modal-ent-user");
    const passInp = document.getElementById("modal-ent-pass");
    const noticeEl = document.getElementById("modal-ent-notice");
    if (hintEmail && userInp) {
      userInp.value = hintEmail;
      if (passInp) passInp.focus();
    }
    if (activatedState === "enterprise" && noticeEl) {
      noticeEl.textContent =
        "🎉 Đã kích hoạt EvoNet-Studio Enterprise thành công! Hãy đăng nhập bằng Email & Mật khẩu tài khoản EvoNet Portal của bạn để vào Studio.";
      noticeEl.style.display = "block";
    }
  }
  if (authed) {
    const hashView = (window.location.hash || "").replace(/^#/, "").trim();
    let initialView = VIEWS[hashView] ? hashView : "overview";
    if (window.evoEdition === "Enterprise") {
      try {
        const lic = await apiGet("/api/enterprise/license");
        if (!lic.valid) {
          initialView = "enterprise";
          toast("Bản quyền Enterprise chưa kích hoạt hoặc đã thu hồi — vui lòng nạp license.key mới.", "warn");
        } else if (activatedState === "enterprise_synced") {
          initialView = "enterprise";
          toast("🎉 Đã đồng bộ bản quyền mới (Gia hạn / Nâng cấp) từ EvoNet Portal thành công!", "ok");
        } else if (activatedState === "enterprise") {
          initialView = "enterprise";
          toast("🎉 Đã kích hoạt EvoNet-Studio Enterprise từ Portal!", "ok");
        }
      } catch (_) {}
    }
    await navigate(initialView);
    if (activatedState === "license_saved") {
      toast("✅ Đã nhận license.key từ Portal! Cài Enterprise Runtime để mở khóa.", "ok");
      await openAccountModal("acc-runtime");
    } else if (activateErr) {
      toast(`Kích hoạt từ Portal thất bại: ${activateErr}`, "error");
      await openAccountModal("acc-upload");
    }
  }
  window.addEventListener("hashchange", () => {
    const next = (window.location.hash || "").replace(/^#/, "").trim();
    if (VIEWS[next] && next !== currentView) {
      navigate(next);
    }
  });
  window.addEventListener("beforeunload", closeAllEventStreams);
  window.addEventListener("unhandledrejection", (ev) => {
    const msg = (ev.reason && ev.reason.message) || String(ev.reason || "Unhandled async error");
    toast(msg, "error");
    ev.preventDefault();
  });
  setInterval(syncHeaderStatus, 10000);
});
