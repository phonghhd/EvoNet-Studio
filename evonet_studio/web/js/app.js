import {
  apiGet,
  apiPost,
  bindSubtabs,
  closeAllEventStreams,
  copyText,
  createFocusTrap,
  enhanceFormAccessibility,
  esc,
  getEntToken,
  setEntToken,
  streamJobSSE,
  toast,
} from "./api.js?v=3.0";
import {
  LANGUAGES,
  applyTranslations,
  getLang,
  getLangMeta,
  installDomAutoTranslator,
  loadSavedLang,
  setLang,
  t,
} from "./i18n.js?v=3.0";
import { renderData, renderOverview, renderTraining } from "./views_part1.js?v=3.0";
import { renderAgents, renderDeploy, renderPlayground, renderRag } from "./views_part2.js?v=3.0";

async function renderEnterpriseLazy(container, opts) {
  const mod = await import("./views_enterprise.js?v=3.0");
  return mod.renderEnterprise(container, opts);
}

async function renderVisionLazy(container, opts) {
  const mod = await import("./views_vision.js?v=3.0");
  return mod.renderVision(container, opts);
}

const VIEWS = {
  overview: { render: renderOverview },
  playground: { render: renderPlayground },
  data: { render: renderData },
  training: { render: renderTraining },
  rag: { render: renderRag },
  vision: { render: renderVisionLazy },
  agents: { render: renderAgents },
  deploy: { render: renderDeploy },
  enterprise: { render: renderEnterpriseLazy },
};

let currentView = "overview";
let navRenderSeq = 0;
let navAbortController = null;

function getViewMeta(viewKey) {
  const safeKey = VIEWS[viewKey] ? viewKey : "overview";
  if (safeKey === "enterprise" && window.evoRole && window.evoRole !== "admin") {
    return {
      title: t("nav.enterprise_space"),
      subtitle: t("view.enterprise.user_sub"),
    };
  }
  return {
    title: t(`view.${safeKey}.title`),
    subtitle: t(`view.${safeKey}.sub`),
  };
}

function updateCurrentViewHeader() {
  const { title, subtitle } = getViewMeta(currentView);
  const titleEl = document.getElementById("view-title");
  const subEl = document.getElementById("view-subtitle");
  if (titleEl) titleEl.textContent = title;
  if (subEl) subEl.textContent = subtitle;
}

let entLoginFocusTrap = null;
let accountModalFocusTrap = null;

function ensureEntLoginFocusTrap() {
  if (entLoginFocusTrap) return entLoginFocusTrap;
  const modal = document.getElementById("ent-login-modal");
  if (!modal) return null;
  entLoginFocusTrap = createFocusTrap(modal, {
    initialFocus: () => document.getElementById("modal-ent-user"),
  });
  return entLoginFocusTrap;
}

function showLoginModal(show) {
  const modal = document.getElementById("ent-login-modal");
  if (!modal) return;
  const trap = ensureEntLoginFocusTrap();
  if (show) {
    modal.style.display = "flex";
    if (trap) trap.activate();
  } else {
    modal.style.display = "none";
    if (trap) trap.deactivate({ restoreFocus: true });
  }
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
  // Always probe /api/sso/me using HttpOnly SameSite=Strict cookie (works seamlessly across tabs without sessionStorage JWT!)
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
      entNavLabel.textContent = role === "admin" ? t("nav.enterprise") : t("nav.enterprise_space");
    }
    if (currentView === "enterprise") {
      updateCurrentViewHeader();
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
    window._evoActiveJobs = ov.active_jobs ?? 0;
    document.getElementById("framework-badge").textContent = `vietnamese-ai v${ov.vietnamese_ai_version}`;
    document.getElementById("edition-pill").textContent = `${window.evoEdition} • Zero-Gradio`;
    document.getElementById("active-jobs-chip").textContent = `${t("topbar.jobs")}: ${window._evoActiveJobs}`;

    const entNav = document.getElementById("nav-enterprise");
    const entGroup = document.getElementById("nav-group-ent");
    if (entNav) {
      entNav.style.display = window.evoEdition === "Enterprise" ? "flex" : "none";
    }
    if (entGroup) {
      entGroup.style.display = window.evoEdition === "Enterprise" ? "block" : "none";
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
        upgradeLink.title = mac ? `Pro / Enterprise (${mac})` : "Pro / Enterprise";
        upgradeLink.style.display = "inline-flex";
      }
    }
    if (accountLink) {
      if (isEnt) {
        accountLink.style.display = "none";
      } else {
        accountLink.href = `${portalBase}/account${qsSuffix}`;
        accountLink.title = "EvoNet Portal Account";
        accountLink.style.display = "inline-flex";
      }
    }
    if (licModalBtn) {
      licModalBtn.style.display = isEnt ? "none" : "inline-flex";
    }

    const srvRunning = ov.server_status && ov.server_status.running;
    const srvChip = document.getElementById("server-state-chip");
    srvChip.textContent = srvRunning ? `API: Online (PID ${ov.server_status.pid})` : "API: Offline";
    srvChip.className = `chip chip-compact ${srvRunning ? "chip-ok" : "chip-warn"}`;

    const hw = ov.hardware || {};
    document.getElementById("sidebar-hw").textContent =
      `CPU ${hw.cpu_percent ?? 0}% • RAM ${hw.ram_used_gb ?? 0}/${hw.ram_total_gb ?? 0} GB • GPU: ${hw.gpu_count ?? 0}`;
  } catch (_) {}
}

async function navigate(viewKey) {
  // Always close any lingering SSE EventSource connections, unmount Preact trees, and abort superseded view loads
  closeAllEventStreams();
  if (window.evoUI && typeof window.evoUI.unmountActiveView === "function") {
    try {
      window.evoUI.unmountActiveView();
    } catch (_) {}
  }
  const mySeq = ++navRenderSeq;
  if (navAbortController) {
    try {
      navAbortController.abort();
    } catch (_) {}
  }
  navAbortController = new AbortController();

  const normalizedKey = viewKey === "workspace" ? "playground" : viewKey;
  const safeKey = VIEWS[normalizedKey] ? normalizedKey : "overview";
  const meta = VIEWS[safeKey];
  currentView = safeKey;
  try {
    const wantHash = `#${safeKey}`;
    if (window.location.hash !== wantHash) {
      window.history.replaceState({}, "", `${window.location.pathname}${window.location.search}${wantHash}`);
    }
  } catch (_) {}
  updateCurrentViewHeader();

  document.querySelectorAll("#side-nav .nav-item").forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.view === safeKey);
  });

  const container = document.getElementById("view-container");
  const { title } = getViewMeta(safeKey);
  const stage = document.createElement("div");
  stage.className = "view-stage";
  stage.dataset.navSeq = String(mySeq);
  stage.innerHTML = `<div class="loading-box"><div class="skeleton-pulse" style="width:200px;height:13px;margin:0 auto 0.6rem;"></div><div>${esc(t("loading.view"))} ${esc(title)}...</div></div>`;
  container.replaceChildren(stage);
  try {
    await meta.render(stage, { signal: navAbortController.signal });
    if (mySeq !== navRenderSeq || !stage.isConnected) return;
    enhanceFormAccessibility(stage);
    applyTranslations(stage);
  } catch (err) {
    if (mySeq !== navRenderSeq || !stage.isConnected) return;
    if (err && err.name === "AbortError") return;
    stage.innerHTML = `<div class="card"><h3>⚠️ Error</h3><div class="console">${esc(err.message)}</div></div>`;
    toast(err.message, "error");
  }
  if (mySeq !== navRenderSeq) return;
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
  getEntToken: () => getEntToken(),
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

function ensureAccountModalFocusTrap() {
  if (accountModalFocusTrap) return accountModalFocusTrap;
  const modal = document.getElementById("account-modal");
  if (!modal) return null;
  accountModalFocusTrap = createFocusTrap(modal, {
    onEscape: () => closeAccountModal(),
    initialFocus: () => document.getElementById("btn-close-acc-modal") || document.getElementById("acc-lic-file"),
  });
  return accountModalFocusTrap;
}

async function openAccountModal(initialSub = "acc-upload") {
  const modal = document.getElementById("account-modal");
  if (!modal) return;
  modal.style.display = "flex";
  switchAccountModalTab(initialSub);
  const trap = ensureAccountModalFocusTrap();
  if (trap) trap.activate();
  await refreshAccountModalStatus();
}

function closeAccountModal() {
  const modal = document.getElementById("account-modal");
  if (modal) modal.style.display = "none";
  if (accountModalFocusTrap) accountModalFocusTrap.deactivate({ restoreFocus: true });
}

async function handleActivationResult(res) {
  if (!res) return;
  if (res.status === "upgraded" || res.upgraded) {
    let generatedPwdNotice = Boolean(res.sso && res.sso.generated_password_notice);
    if (res.handoff_code) {
      try {
        const ex = await apiPost("/api/sso/exchange-handoff", { code: res.handoff_code });
        if (ex) {
          setEntToken("");
          generatedPwdNotice = Boolean(ex.generated_password_notice);
        }
      } catch (_) {}
    } else if (res.sso && res.sso.access_token) {
      // Fallback when activated via in-process response without handoff_code (kept in-memory only, never sessionStorage)
      setEntToken(res.sso.access_token);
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

function applyTheme(themeName) {
  const next = themeName === "light" ? "light" : "dark";
  document.documentElement.setAttribute("data-theme", next);
  try {
    localStorage.setItem("evonet_theme", next);
  } catch (_) {}
  const btn = document.getElementById("btn-theme-toggle");
  if (btn) {
    btn.textContent = next === "light" ? "🌙" : "☀️";
    btn.title = next === "light" ? t("topbar.theme_dark") : t("topbar.theme_light");
  }
}

const LANG_SEARCH_ALIASES = {
  vi: "vietnamese tieng viet vn",
  en: "english tieng anh us uk",
  fr: "french francais tieng phap",
  de: "german deutsch tieng duc",
  ru: "russian russkiy tieng nga",
  zh: "chinese zhongwen mandarin tieng trung trung quoc",
  ja: "japanese nihongo tieng nhat nhat ban",
  ko: "korean hangugeo tieng han han quoc",
};

function renderLanguageMenu() {
  const menu = document.getElementById("lang-menu");
  const flagEl = document.getElementById("lang-current-flag");
  const codeEl = document.getElementById("lang-current-code");
  const cur = getLang();
  const meta = getLangMeta(cur);
  if (flagEl) flagEl.textContent = meta.flag;
  if (codeEl) codeEl.textContent = meta.short;
  if (!menu) return;

  menu.innerHTML = `
    <div class="lang-menu-head">
      <span>🌐 ${esc(t("topbar.lang_menu_title"))}</span>
      <span>${esc(meta.short)}</span>
    </div>
    <div class="lang-grid">
      ${LANGUAGES.map(
        (l) => `
        <button type="button" class="lang-opt ${l.code === cur ? "active" : ""}" data-lang="${l.code}" role="menuitemradio" aria-checked="${l.code === cur ? "true" : "false"}">
          <span class="lang-opt-left">
            <span>${l.flag}</span>
            <span class="lang-opt-name">${esc(l.name)}</span>
          </span>
          ${l.code === cur ? '<span class="lang-check">✓</span>' : ""}
        </button>`
      ).join("")}
    </div>
  `;
  menu.querySelectorAll(".lang-opt").forEach((btn) => {
    btn.onclick = () => switchLanguage(btn.dataset.lang, true);
  });
}

function closeLanguageMenu() {
  const menu = document.getElementById("lang-menu");
  const toggleBtn = document.getElementById("btn-lang-toggle");
  if (menu) menu.classList.remove("open");
  if (toggleBtn) toggleBtn.setAttribute("aria-expanded", "false");
}

function switchLanguage(code, notify = true) {
  const next = setLang(code);
  const meta = getLangMeta(next);
  renderLanguageMenu();
  closeLanguageMenu();
  applyTranslations(document.body);
  updateCurrentViewHeader();

  // Refresh dynamic header chips & role labels immediately
  const jobsChip = document.getElementById("active-jobs-chip");
  if (jobsChip) {
    jobsChip.textContent = `${t("topbar.jobs")}: ${window._evoActiveJobs ?? 0}`;
  }
  const entNavLabel = document.querySelector("#nav-enterprise .nav-label");
  if (entNavLabel && window.evoRole) {
    entNavLabel.textContent = window.evoRole === "admin" ? t("nav.enterprise") : t("nav.enterprise_space");
  }
  const themeBtn = document.getElementById("btn-theme-toggle");
  if (themeBtn) {
    const curTheme = document.documentElement.getAttribute("data-theme") || "dark";
    themeBtn.title = curTheme === "light" ? t("topbar.theme_dark") : t("topbar.theme_light");
  }
  if (notify) {
    toast(`${meta.flag} ${meta.name}`, "ok");
  }
}

function initLanguageSwitcher() {
  const saved = loadSavedLang();
  document.documentElement.lang = saved;
  renderLanguageMenu();

  const toggleBtn = document.getElementById("btn-lang-toggle");
  const wrap = document.getElementById("lang-wrap");
  const menu = document.getElementById("lang-menu");
  if (toggleBtn && menu) {
    toggleBtn.addEventListener("click", (e) => {
      e.stopPropagation();
      const willOpen = !menu.classList.contains("open");
      menu.classList.toggle("open", willOpen);
      toggleBtn.setAttribute("aria-expanded", willOpen ? "true" : "false");
    });
  }
  document.addEventListener("click", (e) => {
    if (wrap && !wrap.contains(e.target)) closeLanguageMenu();
  });
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") closeLanguageMenu();
  });

  window.evoApp.setLanguage = (code) => switchLanguage(code, true);
}

function initThemeAndSidebarUX() {
  const savedTheme = (() => {
    try {
      return localStorage.getItem("evonet_theme") || "dark";
    } catch (_) {
      return "dark";
    }
  })();
  applyTheme(savedTheme);

  const themeBtn = document.getElementById("btn-theme-toggle");
  if (themeBtn) {
    themeBtn.addEventListener("click", () => {
      const cur = document.documentElement.getAttribute("data-theme") || "dark";
      applyTheme(cur === "light" ? "dark" : "light");
    });
  }

  const sidebar = document.getElementById("sidebar");
  const backdrop = document.getElementById("sidebar-backdrop");
  const closeMobileSidebar = () => {
    if (sidebar) sidebar.classList.remove("open");
    if (backdrop) backdrop.classList.remove("open");
  };
  if (backdrop) backdrop.addEventListener("click", closeMobileSidebar);

  const toggleBtn = document.getElementById("toggle-sidebar-btn");
  if (toggleBtn) {
    toggleBtn.addEventListener("click", () => {
      const isOpen = sidebar.classList.toggle("open");
      if (backdrop) backdrop.classList.toggle("open", isOpen);
    });
  }

  const collapseBtn = document.getElementById("btn-collapse-sidebar");
  if (collapseBtn) {
    try {
      if (localStorage.getItem("evonet_sidebar_collapsed") === "1") {
        document.body.classList.add("sidebar-collapsed");
      }
    } catch (_) {}
    collapseBtn.addEventListener("click", () => {
      const collapsed = document.body.classList.toggle("sidebar-collapsed");
      try {
        localStorage.setItem("evonet_sidebar_collapsed", collapsed ? "1" : "0");
      } catch (_) {}
    });
  }

  document.querySelectorAll("#side-nav .nav-item").forEach((btn) => {
    btn.addEventListener("click", () => {
      closeMobileSidebar();
      navigate(btn.dataset.view);
    });
  });
}

function initCommandPalette() {
  const modal = document.getElementById("cmdk-modal");
  const input = document.getElementById("cmdk-input");
  const listEl = document.getElementById("cmdk-list");
  const openBtn = document.getElementById("btn-open-cmdk");
  if (!modal || !input || !listEl) return;

  let activeIdx = 0;
  let filtered = [];

  const getCommands = () => {
    const items = [
      { id: "go-overview", icon: "📊", title: t("view.overview.title"), sub: t("view.overview.sub"), kw: "overview monitor gpu ram cpu doctor ollama", run: () => navigate("overview") },
      { id: "go-playground", icon: "✨", title: t("view.playground.title"), sub: t("view.playground.sub"), kw: "playground runner model huggingface qwen3 gemma3 llama4 deepseek lora finetune", run: () => navigate("playground") },
      { id: "go-agents", icon: "🤖", title: t("view.agents.title"), sub: t("view.agents.sub"), kw: "chat agent swarm dag arena memgpt", run: () => navigate("agents") },
      { id: "go-rag", icon: "📚", title: t("view.rag.title"), sub: t("view.rag.sub"), kw: "rag pdf docx ocr vaidb graphrag ragas", run: () => navigate("rag") },
      { id: "go-vision", icon: "👁️", title: t("view.vision.title"), sub: t("view.vision.sub"), kw: "vision pii cccd ocr stamp signature bfs onnx multimodal vaidb nd13", run: () => navigate("vision") },
      { id: "go-data", icon: "🧬", title: t("view.data.title"), sub: t("view.data.sub"), kw: "data dataset recipe pii defense dvc", run: () => navigate("data") },
      { id: "go-training", icon: "🚀", title: t("view.training.title"), sub: t("view.training.sub"), kw: "train lora grpo vram deepspeed pytorchjob", run: () => navigate("training") },
      { id: "go-deploy", icon: "⚡", title: t("view.deploy.title"), sub: t("view.deploy.sub"), kw: "eval registry gguf onnx deploy api server", run: () => navigate("deploy") },
      {
        id: "act-discover",
        icon: "🔍",
        title: t("cmdk.action.discover"),
        sub: t("cmdk.action.discover_sub"),
        kw: "ollama lmstudio vllm discover local llm",
        run: async () => {
          await navigate("overview");
          const b = document.getElementById("btn-ov-discover-llm");
          if (b) b.click();
        },
      },
      {
        id: "act-doctor",
        icon: "🩺",
        title: t("cmdk.action.doctor"),
        sub: t("cmdk.action.doctor_sub"),
        kw: "doctor health check vault sqlite",
        run: async () => {
          await navigate("overview");
          const b = document.getElementById("btn-ov-run-doctor");
          if (b) b.click();
        },
      },
      {
        id: "act-freemem",
        icon: "🧹",
        title: t("cmdk.action.freemem"),
        sub: t("cmdk.action.freemem_sub"),
        kw: "free memory ram vram gc low memory",
        run: async () => {
          const r = await apiPost("/api/system/free-memory", {});
          toast(`RAM: ${r.ram_used_before_gb} → ${r.ram_used_after_gb} GB`, "ok");
        },
      },
      {
        id: "act-theme",
        icon: "🎨",
        title: t("cmdk.action.theme"),
        sub: t("cmdk.action.theme_sub"),
        kw: "theme light dark sang toi giao dien",
        run: () => {
          const cur = document.documentElement.getAttribute("data-theme") || "dark";
          applyTheme(cur === "light" ? "dark" : "light");
        },
      },
    ];
    if (window.evoEdition === "Enterprise") {
      items.splice(6, 0, {
        id: "go-enterprise",
        icon: "🏢",
        title: t("view.enterprise.title"),
        sub: t("view.enterprise.sub"),
        kw: "enterprise admin license rbac 2fa totp dlp pii backup cluster ha finops mcp",
        run: () => navigate("enterprise"),
      });
    } else {
      items.push({
        id: "act-license",
        icon: "🔑",
        title: t("cmdk.action.license"),
        sub: t("cmdk.action.license_sub"),
        kw: "license key runtime upgrade enterprise",
        run: () => openAccountModal("acc-upload"),
      });
    }
    for (const lang of LANGUAGES) {
      items.push({
        id: `lang-${lang.code}`,
        icon: lang.flag,
        title: `${lang.name} (${lang.short})`,
        sub: `${t("cmdk.switch_lang")} ${lang.name}`,
        kw: `language lang ngon ngu ${lang.code} ${lang.short} ${lang.name} ${LANG_SEARCH_ALIASES[lang.code] || ""}`,
        run: () => switchLanguage(lang.code, true),
      });
    }
    return items;
  };

  const renderList = () => {
    const q = (input.value || "").trim().toLowerCase();
    const all = getCommands();
    filtered = q
      ? all.filter((it) => `${it.title} ${it.sub} ${it.kw}`.toLowerCase().includes(q))
      : all;
    if (activeIdx >= filtered.length) activeIdx = 0;
    if (!filtered.length) {
      listEl.innerHTML = `<div class="empty-state"><div class="empty-state-icon">🔎</div>${esc(t("cmdk.empty"))} "${esc(q)}".</div>`;
      return;
    }
    listEl.innerHTML = filtered
      .map(
        (it, idx) => `
        <button type="button" class="cmdk-item ${idx === activeIdx ? "active" : ""}" data-idx="${idx}">
          <div class="cmdk-item-left">
            <span style="font-size:1.1rem;">${it.icon}</span>
            <div style="min-width:0;">
              <div class="cmdk-item-title">${esc(it.title)}</div>
              <div class="cmdk-item-sub">${esc(it.sub)}</div>
            </div>
          </div>
          <span class="subtitle" style="font-size:0.72rem;">↵</span>
        </button>`
      )
      .join("");
    listEl.querySelectorAll(".cmdk-item").forEach((btn) => {
      btn.onclick = () => executeItem(Number(btn.dataset.idx));
      btn.onmouseenter = () => {
        activeIdx = Number(btn.dataset.idx);
        listEl.querySelectorAll(".cmdk-item").forEach((b, i) => b.classList.toggle("active", i === activeIdx));
      };
    });
  };

  const cmdkTrap = createFocusTrap(modal, {
    onEscape: () => closeCmdk(true),
    initialFocus: input,
  });

  const closeCmdk = (restoreFocus = true) => {
    modal.style.display = "none";
    cmdkTrap.deactivate({ restoreFocus });
  };

  const openCmdk = () => {
    closeLanguageMenu();
    modal.style.display = "flex";
    input.value = "";
    activeIdx = 0;
    renderList();
    cmdkTrap.activate(input);
    setTimeout(() => input.focus(), 10);
  };

  const executeItem = async (idx) => {
    const it = filtered[idx];
    closeCmdk(false);
    if (it && it.run) {
      try {
        await it.run();
      } catch (e) {
        toast(e.message || "Error", "error");
      }
    }
  };

  if (openBtn) openBtn.addEventListener("click", openCmdk);
  modal.addEventListener("click", (e) => {
    if (e.target === modal) closeCmdk();
  });
  input.addEventListener("input", () => {
    activeIdx = 0;
    renderList();
  });
  input.addEventListener("keydown", (e) => {
    if (e.key === "ArrowDown") {
      e.preventDefault();
      if (filtered.length) {
        activeIdx = (activeIdx + 1) % filtered.length;
        renderList();
      }
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      if (filtered.length) {
        activeIdx = (activeIdx - 1 + filtered.length) % filtered.length;
        renderList();
      }
    } else if (e.key === "Enter") {
      e.preventDefault();
      executeItem(activeIdx);
    } else if (e.key === "Escape") {
      e.preventDefault();
      closeCmdk();
    }
  });
  document.addEventListener("keydown", (e) => {
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
      e.preventDefault();
      if (modal.style.display === "flex") closeCmdk();
      else openCmdk();
    } else if (e.key === "Escape" && modal.style.display === "flex") {
      closeCmdk();
    }
  });
}

document.addEventListener("DOMContentLoaded", async () => {
  initLanguageSwitcher();
  initThemeAndSidebarUX();
  initCommandPalette();
  applyTranslations(document.body);
  installDomAutoTranslator(document.getElementById("view-container"));

  document.getElementById("global-refresh-btn").addEventListener("click", () => {
    navigate(currentView);
  });

  const eyeBtn = document.getElementById("btn-toggle-modal-pass");
  if (eyeBtn) {
    eyeBtn.addEventListener("click", () => {
      const inp = document.getElementById("modal-ent-pass");
      if (!inp) return;
      const isPwd = inp.type === "password";
      inp.type = isPwd ? "text" : "password";
      eyeBtn.textContent = isPwd ? "🙈" : "👁";
    });
  }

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
        // Session lives strictly in HttpOnly SameSite=Strict cookie; clear any stale JS token
        setEntToken("");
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
    const totpInp = document.getElementById("modal-ent-totp");
    if (totpInp) {
      totpInp.addEventListener("keydown", (e) => {
        if (e.key === "Enter") doModalLogin();
      });
    }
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
        // Backend /api/sso/exchange-handoff attaches the HttpOnly evonet_session cookie directly
        setEntToken("");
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
    const resolvedHash = hashView === "workspace" ? "playground" : hashView;
    let initialView = VIEWS[resolvedHash] ? resolvedHash : "overview";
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
    const raw = (window.location.hash || "").replace(/^#/, "").trim();
    const next = raw === "workspace" ? "playground" : raw;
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
