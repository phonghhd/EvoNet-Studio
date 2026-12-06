import {
  apiDelete,
  apiGet,
  apiPost,
  apiPut,
  apiUpload,
  bindMarkdownCopyButtons,
  bindSubtabs,
  copyText,
  downloadAuthUrl,
  esc,
  getEntToken,
  renderMarkdown,
  setEntToken,
  toast,
} from "./api.js?v=2.10";

function formatShortDate(isoStr) {
  if (!isoStr) return "-";
  const d = new Date(isoStr);
  if (Number.isNaN(d.getTime())) return String(isoStr).slice(0, 10);
  const dd = String(d.getDate()).padStart(2, "0");
  const mm = String(d.getMonth() + 1).padStart(2, "0");
  return `${dd}/${mm}/${d.getFullYear()}`;
}

function formatAuditTime(val) {
  if (!val) return "-";
  const d = typeof val === "number" ? new Date(val * 1000) : new Date(String(val));
  if (!Number.isNaN(d.getTime())) {
    const dd = String(d.getDate()).padStart(2, "0");
    const mm = String(d.getMonth() + 1).padStart(2, "0");
    const hh = String(d.getHours()).padStart(2, "0");
    const mi = String(d.getMinutes()).padStart(2, "0");
    const ss = String(d.getSeconds()).padStart(2, "0");
    return `${dd}/${mm} ${hh}:${mi}:${ss}`;
  }
  return String(val).slice(0, 19).replace("T", " ");
}

function initialsFrom(name) {
  const clean = String(name || "U").trim();
  const base = clean.includes("@") ? clean.split("@")[0] : clean;
  return base.slice(0, 2).toUpperCase() || "U";
}

function auditEventClass(evName) {
  const e = String(evName || "").toLowerCase();
  if (e.includes("fail") || e.includes("denied") || e.includes("revoke") || e.includes("delete") || e.includes("block") || e.includes("rate_limit")) {
    return "chip-danger";
  }
  if (e.includes("login") || e.includes("create") || e.includes("sync") || e.includes("activate") || e.includes("grant") || e.includes("upload")) {
    return "chip-ok";
  }
  return "chip-info";
}

function dlpActionChip(act) {
  const a = String(act || "allow").toLowerCase();
  if (a === "block") return `<span class="chip chip-danger">🚫 BLOCK</span>`;
  if (a === "mask") return `<span class="chip chip-warn">🎭 MASK</span>`;
  if (a === "warn") return `<span class="chip chip-info">⚠️ WARN</span>`;
  return `<span class="chip chip-ok">✅ ALLOW</span>`;
}

export async function renderEnterprise(root) {
  let shareBaseUrl = window.location.origin;
  let detectedLanUrl = "";
  let currentRole = String(window.evoRole || "").toLowerCase();

  root.innerHTML = `
    <div id="ent-role-banner" class="ent-role-banner" style="display:none;">
      <div id="ent-role-banner-text" style="flex:1 1 380px;min-width:0;"></div>
      <button type="button" class="btn btn-sm btn-outline" id="btn-ent-role-switch-admin" style="flex-shrink:0;white-space:nowrap;">🔄 Chuyển sang tài khoản Admin</button>
    </div>

    <div class="subtabs ent-subtabs" id="ent-subtabs-bar">
      <button class="subtab-btn active" data-sub="ent-auth" id="ent-tab-btn-auth">🔐 Bản quyền &amp; Bảo mật</button>
      <button class="subtab-btn" data-sub="ent-analytics" data-admin-only="1">📊 Analytics &amp; Chi phí</button>
      <button class="subtab-btn" data-sub="ent-users" data-admin-only="1">👥 User &amp; RBAC <span id="ent-tab-users-cnt" style="opacity:.8;"></span></button>
      <button class="subtab-btn" data-sub="ent-keys" data-admin-only="1">🔑 API Keys &amp; Gateway <span id="ent-tab-keys-cnt" style="opacity:.8;"></span></button>
      <button class="subtab-btn" data-sub="ent-tenants" id="ent-tab-btn-tenants">🏢 Multi-Tenant &amp; Audit</button>
      <button class="subtab-btn" data-sub="ent-pii" data-admin-only="1">🛡️ DLP Policy &amp; PII</button>
      <button class="subtab-btn" data-sub="ent-bots" data-admin-only="1">🤖 Omnichannel Bots</button>
      <button class="subtab-btn" data-sub="ent-solutions">⚖️ Giải pháp VN</button>
      <button class="subtab-btn" data-sub="ent-ops" id="ent-tab-btn-ops">🔌 MCP Hub &amp; Vận hành</button>
    </div>

    <!-- Sub 1: License Hero, Security Status, Active Session & Offline/Portal Actions -->
    <div class="subpanel active" id="sub-ent-auth">
      <div class="ent-hero">
        <div class="ent-hero-head">
          <div>
            <div class="ent-hero-title">
              <h3>📜 Bản quyền EvoNet-Studio Enterprise</h3>
              <span id="ent-hero-tier-badge" class="chip chip-info">Đang kiểm tra...</span>
              <code id="ent-hero-lic-id" style="font-size:0.76rem;color:var(--text-muted);"></code>
            </div>
            <p class="subtitle" style="margin-top:0.25rem;">Chữ ký mật mã bất đối xứng Schnorr RFC5114 (Verify-Only) • Đồng bộ Signed CRL từ EvoNet Portal</p>
          </div>
          <div class="ent-hero-actions">
            <a id="ent-portal-upgrade" data-admin-only="1" class="btn btn-sm btn-ok" href="https://evonet-studio-portal.founder-27e.workers.dev/account?action=billing" target="_blank" rel="noopener noreferrer" style="text-decoration:none;">🚀 Nâng cấp / Gia hạn</a>
            <a id="ent-portal-account" data-admin-only="1" class="btn btn-sm btn-outline" href="https://evonet-studio-portal.founder-27e.workers.dev/account" target="_blank" rel="noopener noreferrer" style="text-decoration:none;">👤 Portal /account</a>
            <button type="button" data-admin-only="1" class="btn btn-sm btn-outline" id="btn-ent-sync-crl">🛡️ Đồng bộ CRL</button>
            <button type="button" class="btn btn-sm btn-outline" id="btn-ent-lic-refresh">🔄 Kiểm tra</button>
            <button type="button" data-admin-only="1" class="btn btn-sm btn-outline" id="btn-ent-switch-oss" style="display:none;">↩️ Open-Source</button>
          </div>
        </div>

        <div id="ent-lic-cards" class="ent-kpi-strip"></div>
        <div id="ent-sec-banner" class="ent-sec-strip"></div>
      </div>

      <div class="grid-2" id="ent-auth-grid">
        <!-- Left: License Upload & Portal Device Management (Admin only) -->
        <div class="card" id="ent-lic-manage-card" data-admin-only="1">
          <h3>🔑 Cập nhật Chứng thư &amp; Thiết bị</h3>

          <div class="ent-dropzone">
            <label for="ent-lic-file" style="margin-bottom:0.45rem;">📤 Nạp tệp <code>license.key</code> mới (Hot-Reload không cần khởi động lại)</label>
            <input type="file" id="ent-lic-file" accept=".key,.json,.txt" />
            <p class="subtitle" style="margin-top:0.45rem;">Hỗ trợ 100% Offline / Air-Gapped — hệ thống xác thực chữ ký Schnorr tự động trước khi áp dụng.</p>
          </div>

          <details class="ent-disclosure">
            <summary>⚡ Đồng bộ Bản quyền mới / Chuyển máy 1-Click bằng Tài khoản Portal</summary>
            <div class="ent-disclosure-body">
              <p class="subtitle" style="margin-bottom:0.65rem;">Dùng ngay sau khi Gia hạn / Nâng cấp trên Portal để nạp nóng <code>license.key</code> mới (không mất dữ liệu), hoặc hủy kích hoạt máy này để giải phóng slot thiết bị.</p>
              <div class="form-row">
                <div><label>Email Tài khoản Portal</label><input type="email" id="ent-acc-email" placeholder="you@company.vn" /></div>
                <div><label>Mật khẩu Portal</label><input type="password" id="ent-acc-pass" placeholder="Mật khẩu /account..." /></div>
              </div>
              <div class="field">
                <label>Tên máy chủ (tùy chọn)</label>
                <input type="text" id="ent-acc-devname" placeholder="VD: GPU-Workstation-01" />
              </div>
              <div class="btn-row">
                <button type="button" class="btn btn-sm btn-ok" id="btn-ent-acc-activate">🔄 Đồng bộ / Kích hoạt từ Portal</button>
                <button type="button" class="btn btn-sm btn-danger" id="btn-ent-acc-deactivate">🔓 Hủy kích hoạt (Chuyển máy)</button>
              </div>
            </div>
          </details>

          <details class="ent-disclosure">
            <summary>🔍 Xem JSON Chứng thư Schnorr chi tiết</summary>
            <div class="ent-disclosure-body">
              <div class="console" id="ent-lic-json" style="max-height:220px;">Đang kiểm tra chứng chỉ...</div>
            </div>
          </details>
        </div>

        <!-- Right: Active SSO Session & Change Password -->
        <div class="card">
          <h3 id="ent-prof-card-title">🔐 Phiên Quản trị RBAC SSO</h3>

          <div id="ent-profile-box" class="ent-profile-card">
            <div class="ent-profile-left">
              <div class="ent-avatar" id="ent-prof-avatar">--</div>
              <div style="min-width:0;">
                <div style="font-weight:700;font-size:0.94rem;color:#fff;" id="ent-prof-user">Đang kiểm tra phiên...</div>
                <div style="display:flex;align-items:center;gap:0.45rem;margin-top:0.2rem;flex-wrap:wrap;">
                  <span class="chip chip-ok" id="ent-prof-role">--</span>
                  <span class="subtitle" id="ent-prof-time">PBKDF2-SHA256</span>
                </div>
              </div>
            </div>
            <div class="btn-row" style="margin-top:0;">
              <button type="button" class="btn btn-sm btn-outline" id="btn-ent-me" title="Xác thực lại token">🔄 Kiểm tra</button>
              <button type="button" class="btn btn-sm btn-danger" id="btn-ent-logout">🚪 Đăng xuất</button>
            </div>
          </div>

          <h3 style="margin-top:0.35rem;font-size:0.9rem;">🔑 Đổi Mật khẩu Cục bộ</h3>
          <div class="form-row">
            <div><label>Mật khẩu hiện tại</label><input type="password" id="ent-old-pw" placeholder="Nhập mật khẩu cũ..." /></div>
            <div><label>Mật khẩu mới (≥ 8 ký tự)</label><input type="password" id="ent-new-pw" placeholder="Nhập mật khẩu mới..." /></div>
          </div>
          <div class="btn-row" style="margin-top:0.25rem;flex-wrap:wrap;">
            <button type="button" class="btn btn-sm" id="btn-ent-chpw">💾 Cập nhật mật khẩu</button>
            <button type="button" data-admin-only="1" class="btn btn-sm btn-outline" id="btn-ent-crypto-audit">🛡️ Tự kiểm toán Mật mã (RFC 5114 + Vault)</button>
          </div>
          <div class="console" id="ent-crypto-audit-out" style="margin-top:0.55rem;max-height:165px;display:none;"></div>

          <details class="ent-disclosure" style="margin-top:0.65rem;">
            <summary>📱 Bảo mật 2 lớp (2FA / TOTP — Google Authenticator)</summary>
            <div class="ent-disclosure-body">
              <div style="display:flex;justify-content:space-between;align-items:center;gap:0.5rem;flex-wrap:wrap;margin-bottom:0.55rem;">
                <span class="chip chip-info" id="ent-mfa-chip">Đang kiểm tra 2FA...</span>
                <div style="display:flex;gap:0.4rem;">
                  <button type="button" class="btn btn-sm btn-ok" id="btn-mfa-setup">🔑 Tạo khóa 2FA mới</button>
                  <button type="button" class="btn btn-sm btn-danger" id="btn-mfa-disable">🔓 Tắt 2FA</button>
                </div>
              </div>
              <div class="form-row" style="grid-template-columns: 1.4fr auto;">
                <input type="text" id="mfa-verify-code" inputmode="numeric" placeholder="Nhập mã 6 số TOTP để kích hoạt / tắt..." style="margin:0;" />
                <button type="button" class="btn btn-sm btn-ok" id="btn-mfa-verify">✅ Kích hoạt 2FA</button>
              </div>
              <div class="console" id="ent-mfa-out" style="margin-top:0.5rem;max-height:130px;display:none;"></div>
            </div>
          </details>

          <details class="ent-disclosure" id="ent-switch-user-box">
            <summary>🔄 Chuyển tài khoản SSO khác</summary>
            <div class="ent-disclosure-body">
              <div class="form-row">
                <div><label>Email Portal / Tài khoản RBAC</label><input type="text" id="ent-user" placeholder="email@company.vn" /></div>
                <div><label>Mật khẩu</label><input type="password" id="ent-pass" placeholder="Nhập mật khẩu SSO..." /></div>
              </div>
              <div class="field">
                <label>Mã 2FA / TOTP (nếu đã bật)</label>
                <input type="text" id="ent-totp" inputmode="numeric" placeholder="6 chữ số TOTP hoặc mã khôi phục..." />
              </div>
              <div class="btn-row">
                <button type="button" class="btn btn-sm btn-ok" id="btn-ent-login">🔓 Đăng nhập tài khoản này</button>
              </div>
            </div>
          </details>
        </div>
      </div>

      <!-- Studio Network Access URL (LAN Auto-Detect + Configurable Public HTTPS Domain — Admin only) -->
      <div class="card" id="ent-network-card" data-admin-only="1" style="margin-top:0.2rem;">
        <h3>
          <span>🌐 Địa chỉ Truy cập Studio cho Nhân viên &amp; Tích hợp (LAN / HTTPS Domain)</span>
          <span class="chip chip-ok" id="ent-net-active-chip">Đang chia sẻ: ...</span>
        </h3>
        <p class="subtitle" style="margin-bottom:0.75rem;">
          Khi mở bằng <code>localhost</code>, các máy khác trong công ty không vào được <code>localhost</code>. Hệ thống tự nhận diện <strong>IP mạng nội bộ (LAN)</strong> cho cùng Wi-Fi/LAN và cho phép gắn <strong>Tên miền Công khai (HTTPS)</strong> (qua Cloudflare Tunnel / Nginx / Tailscale) để tự động áp dụng cho Link đăng nhập nhân viên, OpenAI SDK, Web Widget, Telegram/Zalo Webhook &amp; OIDC Callback.
        </p>
        <div class="form-row" style="grid-template-columns: 1fr 1.6fr auto auto; align-items:end;">
          <div>
            <label>IP Mạng nội bộ tự nhận diện (LAN / Wi-Fi)</label>
            <div style="display:flex;gap:0.4rem;align-items:center;">
              <input type="text" id="ent-net-lan-url" readonly value="Đang dò IP LAN..." style="margin-bottom:0;color:#93c5fd;" />
              <button type="button" class="btn btn-sm btn-outline" id="btn-ent-net-copy-lan" title="Copy địa chỉ LAN">📋</button>
            </div>
          </div>
          <div>
            <label>Tên miền Công khai / Reverse Proxy (tùy chọn — ưu tiên cao nhất)</label>
            <input type="url" id="ent-net-public-url" placeholder="VD: https://ai.company.vn (để trống = dùng tự động IP LAN)" style="margin-bottom:0;" />
          </div>
          <div>
            <button type="button" class="btn btn-sm btn-ok" id="btn-ent-net-save">💾 Lưu địa chỉ</button>
          </div>
          <div>
            <button type="button" class="btn btn-sm btn-outline" id="btn-ent-net-clear">🧹 Dùng LAN</button>
          </div>
        </div>
        <div id="ent-net-hint" class="subtitle" style="margin-top:0.5rem;"></div>
      </div>
    </div>

    <!-- Sub 2: Gateway Analytics, Quota Alerts & Cloud API Cost ROI -->
    <div class="subpanel" id="sub-ent-analytics">
      <div class="card">
        <h3>
          <span>📊 Giám sát Lưu lượng Gateway, Quota &amp; Ước tính Tiết kiệm Chi phí Cloud</span>
          <div style="display:flex;gap:0.5rem;align-items:center;flex-wrap:wrap;">
            <select id="ent-ana-days" style="width:auto;margin:0;padding:0.36rem 0.65rem;font-size:0.8rem;">
              <option value="7">7 ngày qua</option>
              <option value="14" selected>14 ngày qua</option>
              <option value="30">30 ngày qua</option>
            </select>
            <button type="button" class="btn btn-sm btn-outline" id="btn-ent-ana-refresh">🔄 Tải lại</button>
          </div>
        </h3>

        <div class="ent-kpi-strip" id="ent-ana-kpis">
          <div class="ent-kpi-box">
            <div class="ent-kpi-label">Tổng Requests Gateway</div>
            <div class="ent-kpi-value" id="ana-reqs">0</div>
            <div class="ent-kpi-sub" id="ana-lat">Độ trễ TB: 0 ms</div>
          </div>
          <div class="ent-kpi-box">
            <div class="ent-kpi-label">Tổng Tokens Đã Xử Lý</div>
            <div class="ent-kpi-value" id="ana-tokens">0</div>
            <div class="ent-kpi-sub" id="ana-tokens-split">Input: 0 • Output: 0</div>
          </div>
          <div class="ent-kpi-box">
            <div class="ent-kpi-label">Bảo vệ DLP &amp; Chặn Vi phạm</div>
            <div class="ent-kpi-value" id="ana-dlp" style="color:#fbbf24;">0</div>
            <div class="ent-kpi-sub" id="ana-blocked">Đã chặn: 0 • PII hits: 0</div>
          </div>
          <div class="ent-kpi-box">
            <div class="ent-kpi-label">Ước tính Tiết kiệm Cloud API</div>
            <div class="ent-kpi-value" id="ana-roi-vnd" style="color:#34d399;">0 ₫</div>
            <div class="ent-kpi-sub" id="ana-roi-usd">≈ $0.0000 USD (chuẩn $5/$15 per 1M)</div>
          </div>
        </div>

        <div id="ent-ana-alerts" style="margin-bottom:0.9rem;"></div>

        <label style="margin-bottom:0.4rem;">📈 Biểu đồ Token tiêu thụ theo ngày (tím: hợp lệ • đỏ/cam: có chặn DLP/Firewall)</label>
        <div id="ent-ana-chart" class="ent-chart-wrap"></div>
      </div>

      <div class="grid-2">
        <div class="card">
          <h3>🏢 Tiêu thụ theo Phòng ban (Department)</h3>
          <div class="table-wrap" style="max-height:320px;overflow:auto;">
            <table>
              <thead><tr><th>Phòng ban</th><th>Requests</th><th>Tokens</th><th>PII / Chặn</th></tr></thead>
              <tbody id="ent-ana-dept-tbody"></tbody>
            </table>
          </div>
        </div>

        <div class="card">
          <h3>⚡ Giao dịch Gateway Gần nhất</h3>
          <div class="table-wrap" style="max-height:320px;overflow:auto;">
            <table>
              <thead><tr><th>Thời gian</th><th>Key / Phòng</th><th>Model / Tenant</th><th>Tokens</th><th>DLP</th></tr></thead>
              <tbody id="ent-ana-recent-tbody"></tbody>
            </table>
          </div>
        </div>
      </div>
    </div>

    <!-- Sub 3: User & Role Management (CRUD) -->
    <div class="subpanel" id="sub-ent-users">
      <div class="ent-info-banner">
        <div>
          <strong>💡 Lưu ý phân biệt tài khoản:</strong> Tài khoản tạo ở đây là <strong>tài khoản nội bộ On-Premise RBAC</strong> cho nhân viên máy khác đăng nhập trực tiếp vào Studio tại <code id="ent-users-share-url">${esc(shareBaseUrl)}</code> (<strong>không cần</strong> và không đăng nhập vào trang bán hàng EvoNet Portal).
          <div id="ent-users-url-note" class="subtitle" style="margin-top:0.25rem;"></div>
        </div>
        <button type="button" class="btn btn-sm btn-outline" id="btn-copy-studio-login-url">📋 Copy Link đăng nhập cho nhân viên</button>
      </div>

      <div class="grid-asym" style="grid-template-columns: 1fr 1.35fr;">
        <div class="card">
          <h3>
            <span>➕ Thêm Thành viên RBAC</span>
            <span class="chip chip-info" id="ent-users-seat-chip">-- seats</span>
          </h3>
          <p class="subtitle" style="margin-bottom:0.8rem;">Cấp tài khoản riêng cho đội ngũ kỹ sư (developer) hoặc kiểm thử/xem báo cáo (viewer) ngay trên máy chủ Studio này.</p>
          <div class="field">
            <label>Tên đăng nhập / Email nội bộ</label>
            <input type="text" id="usr-new-name" placeholder="VD: dev01@company.vn" />
          </div>
          <div class="field">
            <label>Mật khẩu khởi tạo</label>
            <input type="password" id="usr-new-pw" placeholder="Tối thiểu 8 ký tự" />
          </div>
          <div class="field">
            <label>Vai trò phân quyền (RBAC)</label>
            <select id="usr-new-role">
              <option value="developer">developer — Data, Huấn luyện, RAG, Eval</option>
              <option value="viewer">viewer — Chỉ xem &amp; Truy vấn (Read-only)</option>
              <option value="admin">admin — Toàn quyền Quản trị Enterprise</option>
            </select>
          </div>
          <div class="btn-row">
            <button type="button" class="btn btn-ok" id="btn-usr-create">➕ Tạo tài khoản</button>
          </div>
        </div>

        <div class="card">
          <h3>
            <span>👥 Danh sách Tài khoản Hệ thống (On-Premise PBKDF2)</span>
            <button type="button" class="btn btn-sm btn-outline" id="btn-usr-refresh">🔄 Tải lại</button>
          </h3>
          <div class="ent-search-row">
            <input type="search" id="usr-search" placeholder="Tìm theo tên đăng nhập, email hoặc vai trò..." />
          </div>
          <div class="table-wrap" style="max-height:380px;overflow:auto;">
            <table>
              <thead><tr><th>Tài khoản &amp; Trạng thái</th><th>Vai trò RBAC</th><th style="text-align:right;">Quản trị (Role / MK / Khóa)</th></tr></thead>
              <tbody id="ent-users-tbody"></tbody>
            </table>
          </div>
        </div>
      </div>
    </div>

    <!-- Sub 4: Persistent API Keys (SQLite) + Revoke + OpenAI 100% Gateway + AI Privacy Proxy Router -->
    <div class="subpanel" id="sub-ent-keys">
      <div class="grid-2">
        <div class="card">
          <h3>➕ Cấp phát API Key Doanh nghiệp</h3>
          <div class="form-row">
            <div><label>Phòng ban (Department)</label><input type="text" id="ent-key-dept" value="AI-Engineering" /></div>
            <div><label>Hạn mức Token (Quota)</label><input type="number" id="ent-key-quota" value="500000" min="100" step="1000" /></div>
          </div>
          <div class="form-row">
            <div>
              <label>Giới hạn Tenant ID (trống = Global, <code>*</code> = tất cả)</label>
              <input type="text" id="ent-key-tenant" placeholder="VD: ten_abc123 hoặc *" />
            </div>
            <div>
              <label>Ngày hết hạn (tùy chọn)</label>
              <input type="date" id="ent-key-expires" />
            </div>
          </div>
          <div class="btn-row">
            <button type="button" class="btn btn-ok" id="btn-ent-key-create">🔑 Tạo API Key mới</button>
          </div>

          <div id="ent-new-key-reveal" class="ent-key-reveal" style="display:none;">
            <div style="display:flex;justify-content:space-between;align-items:center;gap:0.5rem;">
              <strong style="color:#6ee7b7;">✅ Đã tạo API Key mới (chỉ hiện 1 lần duy nhất):</strong>
              <button type="button" class="btn btn-sm btn-ok" id="btn-copy-new-key">📋 Copy Key</button>
            </div>
            <code id="ent-new-key-val"></code>
          </div>

          <details class="ent-disclosure" style="margin-top:1rem;">
            <summary>⚡ Thử nghiệm Real Enterprise Gateway (/api/v1/chat/completions • SSE)</summary>
            <div class="ent-disclosure-body">
              <div class="form-row">
                <div><label>X-API-Key</label><input type="text" id="ent-test-key" placeholder="Dán API Key vừa tạo..." /></div>
                <div><label>Tenant ID (tùy chọn)</label><input type="text" id="ent-test-tenant" placeholder="Để trống nếu Global" /></div>
              </div>
              <div class="field">
                <label>Câu hỏi gửi Gateway (qua DLP Policy &amp; AI Firewall)</label>
                <input type="text" id="ent-test-prompt" value="Khách hàng SĐT 0912345678 hỏi về chính sách bảo mật dữ liệu." />
              </div>
              <div class="check-row">
                <label class="check-label"><input type="checkbox" id="ent-test-pii" checked /> 🛡️ Áp dụng Auto PII Masking &amp; DLP Policy</label>
                <label class="check-label"><input type="checkbox" id="ent-test-stream" checked /> ⚡ Bật OpenAI SSE Streaming (<code>stream: true</code>)</label>
              </div>
              <div class="btn-row">
                <button type="button" class="btn btn-sm" id="btn-ent-test-chat">🚀 Gọi Chat Completions</button>
              </div>
              <div class="console" id="ent-key-out" style="margin-top:0.65rem;max-height:170px;">Sẵn sàng kiểm thử Gateway...</div>
            </div>
          </details>
        </div>

        <div class="card">
          <h3>
            <span>📋 Danh sách API Keys (SQLite SHA-256)</span>
            <button type="button" class="btn btn-sm btn-outline" id="btn-ent-key-refresh">🔄 Tải lại</button>
          </h3>
          <div class="ent-search-row">
            <input type="search" id="ent-keys-search" placeholder="Tìm theo phòng ban, prefix hoặc tenant..." />
          </div>
          <div class="table-wrap" style="max-height:430px;overflow:auto;">
            <table>
              <thead><tr><th>API Key &amp; Hạn</th><th>Phòng ban / Tenant</th><th>Hạn mức Token</th><th style="text-align:right;">Quản trị Key</th></tr></thead>
              <tbody id="ent-keys-tbody"></tbody>
            </table>
          </div>
        </div>
      </div>

      <!-- Enterprise AI Privacy Proxy & Upstream LLM Router -->
      <div class="card" style="margin-top:0.2rem;">
        <h3>
          <span>🛡️ Enterprise AI Privacy Proxy &amp; Upstream LLM Router (Chuẩn OpenAI 100%)</span>
          <span class="chip chip-info" id="ent-router-status-chip">Route: studio_local</span>
        </h3>
        <p class="subtitle" style="margin-bottom:0.85rem;">
          Mọi ứng dụng chuẩn OpenAI (<strong>OpenAI SDK, LangChain, Cursor, Dify, Open WebUI</strong>) chỉ cần trỏ <code id="ent-gw-base-url">base_url = "${esc(shareBaseUrl)}/api/v1"</code>. Gateway tự động quét/ẩn PII theo DLP Nghị định 13/2023 <strong>trước khi</strong> định tuyến sang Ollama/vLLM nội bộ hoặc Cloud LLM (Gemini/OpenAI).
        </p>
        <div class="form-row" style="grid-template-columns: 1.2fr 1.2fr 1.4fr 1.2fr;">
          <div>
            <label>Chế độ Định tuyến (Route Mode)</label>
            <select id="ent-rt-mode">
              <option value="studio_local">🏠 Studio Local (100% Air-Gapped / Edge)</option>
              <option value="ollama">🦙 Local Ollama Server (On-Premise)</option>
              <option value="vllm">⚡ Local vLLM Server (OpenAI-Compatible)</option>
              <option value="gemini">✨ Google Gemini (Qua DLP Privacy Proxy)</option>
              <option value="openai">🤖 OpenAI / Compatible (Qua DLP Privacy Proxy)</option>
            </select>
          </div>
          <div><label>Model đích (Upstream Model ID)</label><input type="text" id="ent-rt-model" value="micro-core-edge" placeholder="VD: qwen3:8b, gemma3:12b, gemini-2.5-flash, gpt-4.1-mini" /></div>
          <div><label>Upstream Base URL (tùy chọn)</label><input type="text" id="ent-rt-url" placeholder="VD: http://localhost:11434 hoặc https://api.openai.com/v1" /></div>
          <div><label>Upstream API Key (lưu 0600, không lộ ra UI)</label><input type="password" id="ent-rt-key" placeholder="Chỉ cần cho Cloud / vLLM có auth..." /></div>
        </div>
        <div class="field">
          <label>System Prompt Mặc định toàn Doanh nghiệp (tùy chọn — chèn tự động nếu client không gửi)</label>
          <input type="text" id="ent-rt-sysprompt" placeholder="VD: Bạn là trợ lý AI nội bộ doanh nghiệp. Luôn tuân thủ bảo mật thông tin và trả lời ngắn gọn bằng tiếng Việt." />
        </div>
        <div class="check-row">
          <label class="check-label"><input type="checkbox" id="ent-rt-enforce-mask" checked /> 🛡️ Bắt buộc ẩn PII/DLP trước khi chuyển tiếp ra Upstream (chống rò rỉ NĐ 13/2023)</label>
          <label class="check-label"><input type="checkbox" id="ent-rt-fallback" checked /> 🔄 Tự động dự phòng về Local Edge nếu Upstream mất kết nối</label>
          <label class="check-label"><input type="checkbox" id="ent-rt-cache" /> ⚡ Bật Semantic Cache cô lập theo Tenant (tiết kiệm chi phí FinOps)</label>
        </div>
        <div class="btn-row" style="flex-wrap:wrap;">
          <button type="button" class="btn btn-ok" id="btn-ent-rt-save">💾 Lưu cấu hình Privacy Proxy</button>
          <button type="button" class="btn btn-outline" id="btn-ent-rt-discover">🔍 Quét Ollama / vLLM cục bộ</button>
          <button type="button" class="btn btn-outline" id="btn-ent-rt-test">🔌 Kiểm tra kết nối Upstream</button>
          <button type="button" class="btn btn-sm btn-outline" id="btn-ent-finops-report">💰 Báo cáo FinOps</button>
          <button type="button" class="btn btn-sm btn-outline" id="btn-ent-finops-clear-cache">🧹 Xóa Cache</button>
          <button type="button" class="btn btn-sm btn-outline" id="btn-ent-copy-py-sdk">📋 Copy OpenAI Python SDK</button>
          <button type="button" class="btn btn-sm btn-outline" id="btn-ent-copy-curl-sse">📋 Copy cURL Streaming</button>
        </div>
        <div class="console" id="ent-rt-out" style="margin-top:0.65rem;max-height:130px;display:none;"></div>
        <details class="ent-disclosure" style="margin-top:0.75rem;">
          <summary>💵 Quản trị Ngân sách AI hàng tháng theo Tenant (FinOps Budget Cap)</summary>
          <div class="ent-disclosure-body">
            <div class="form-row" style="grid-template-columns: 1.2fr 1fr auto auto;">
              <div><label>Tenant ID</label><input type="text" id="finops-bud-tid" placeholder="ten_xxxx" /></div>
              <div><label>Trần chi phí / tháng (USD)</label><input type="number" id="finops-bud-usd" value="50" min="0" step="0.01" /></div>
              <div style="display:flex;align-items:flex-end;padding-bottom:0.45rem;">
                <label class="check-label"><input type="checkbox" id="finops-bud-hard" checked /> Chặn cứng (402)</label>
              </div>
              <div style="display:flex;align-items:flex-end;">
                <button type="button" class="btn btn-sm btn-ok" id="btn-finops-bud-save">💾 Đặt trần</button>
              </div>
            </div>
          </div>
        </details>
      </div>
    </div>

    <!-- Sub 5: Real Multi-Tenant Workspace (Members + File Upload + RAG) & Audit Logs Export -->
    <div class="subpanel" id="sub-ent-tenants">
      <div class="grid-2" id="ent-tenants-grid">
        <div class="card">
          <h3>
            <span id="ent-ten-card-title">🏢 Multi-Tenant Cô lập (.vaidb &amp; Phân quyền Nhân viên)</span>
            <button type="button" class="btn btn-sm btn-outline" id="btn-ent-ten-refresh">🔄 Tải lại</button>
          </h3>
          <div class="form-row" id="ent-ten-create-row" data-admin-only="1">
            <div><label>Tên Phòng ban / Tenant mới</label><input type="text" id="ent-ten-name" placeholder="VD: Khối Pháp Chế" /></div>
            <div>
              <label>Gói (Tier)</label>
              <select id="ent-ten-tier">
                <option value="enterprise">enterprise</option>
                <option value="pro">pro</option>
                <option value="starter">starter</option>
              </select>
            </div>
            <div style="display:flex;align-items:flex-end;padding-bottom:0.05rem;">
              <button type="button" class="btn btn-ok" id="btn-ent-ten-create" style="width:100%;">➕ Tạo Tenant</button>
            </div>
          </div>

          <div id="ent-tenant-list" class="ent-tenant-list"></div>

          <!-- Selected Tenant Management Panel (Members + File Upload + RAG Test) -->
          <div id="ent-ten-detail-box" style="display:none;border:1px solid rgba(139,92,246,.42);border-radius:11px;padding:0.95rem;background:rgba(15,23,42,.55);margin-top:0.85rem;">
            <div style="display:flex;justify-content:space-between;align-items:center;gap:0.5rem;flex-wrap:wrap;margin-bottom:0.65rem;">
              <div>
                <strong style="color:#fff;" id="ent-ten-sel-title">Quản lý Tenant</strong>
                <code id="ent-ten-sel-id" style="margin-left:0.4rem;color:#93c5fd;font-size:0.78rem;"></code>
              </div>
              <div style="display:flex;align-items:center;gap:0.45rem;">
                <span class="chip chip-info" id="ent-ten-sel-stats">0 chunks</span>
                <button type="button" data-admin-only="1" class="btn btn-sm btn-danger" id="btn-ent-ten-delete" title="Xóa Tenant & toàn bộ dữ liệu cô lập">🗑️ Xóa Tenant</button>
              </div>
            </div>

            <!-- 1. Assign RBAC Members to Tenant (Admin only) -->
            <div id="ent-ten-members-section" data-admin-only="1">
              <label>👥 Phân quyền Nhân viên truy cập kho tri thức Tenant này (Admin luôn có toàn quyền)</label>
              <div style="display:flex;gap:0.45rem;align-items:center;margin-bottom:0.45rem;">
                <select id="ent-ten-member-select" style="margin-bottom:0;"></select>
                <button type="button" class="btn btn-sm btn-ok" id="btn-ent-ten-add-member" style="white-space:nowrap;">➕ Gán quyền</button>
              </div>
              <div id="ent-ten-members-chips" class="ent-member-chips"></div>
            </div>

            <!-- 2. Upload Document File directly into Tenant .vaidb -->
            <div id="ent-ten-upload-section" style="border-top:1px solid var(--border);padding-top:0.7rem;margin-top:0.7rem;">
              <div id="ent-ten-upload-controls">
                <label for="ent-ten-file-input">📤 Upload tài liệu (<code>.pdf</code>, <code>.docx</code>, <code>.xlsx</code>, <code>.pptx</code>, <code>.csv</code>, <code>.txt</code>, <code>.md</code>, ảnh OCR) vào kho <code>.vaidb</code> riêng của Tenant</label>
                <div style="display:flex;gap:0.5rem;align-items:center;">
                  <input type="file" id="ent-ten-file-input" accept=".pdf,.docx,.xlsx,.pptx,.csv,.tsv,.txt,.md,.json,.jsonl,.png,.jpg,.jpeg,.webp" style="margin-bottom:0;" />
                  <button type="button" class="btn btn-sm btn-ok" id="btn-ent-ten-upload" style="white-space:nowrap;">📥 Nạp tệp</button>
                </div>
              </div>
              <div id="ent-ten-files-list" style="margin-top:0.55rem;"></div>
            </div>

            <!-- 3. Isolated RAG Query / Quick Text Ingest -->
            <details class="ent-disclosure" style="margin-top:0.75rem;">
              <summary>🔒 Kiểm thử Truy vấn &amp; Nạp nhanh văn bản RAG cô lập</summary>
              <div class="ent-disclosure-body">
                <div class="form-row">
                  <div><label>Tenant ID</label><input type="text" id="ten-rag-id" placeholder="ten_xxxx" /></div>
                  <div><label>Mã tài liệu</label><input type="text" id="ten-rag-doc" value="secret_policy" /></div>
                </div>
                <div class="field">
                  <label>Văn bản nạp nhanh (áp dụng DLP tự động)</label>
                  <input type="text" id="ten-rag-text" value="Mức phụ cấp riêng của phòng Pháp Chế năm 2026 là 5.000.000 VNĐ/tháng." />
                </div>
                <div class="field">
                  <label>Câu hỏi kiểm thử truy vấn cô lập</label>
                  <input type="text" id="ten-rag-q" value="Mức phụ cấp năm 2026 là bao nhiêu?" />
                </div>
                <div class="btn-row">
                  <button type="button" class="btn btn-sm btn-ok" id="btn-ten-rag-ingest">📥 Nạp văn bản</button>
                  <button type="button" class="btn btn-sm" id="btn-ten-rag-query">🔍 Truy vấn Tenant</button>
                </div>
                <div class="console" id="ent-ten-out" style="margin-top:0.6rem;max-height:160px;">Sẵn sàng...</div>
              </div>
            </details>

            <!-- 4. Per-Tenant GraphRAG & Agent Memory (Phase P3/P4) -->
            <details class="ent-disclosure" style="margin-top:0.65rem;">
              <summary>🕸️ GraphRAG &amp; 🧠 Bộ nhớ Tác tử cô lập của Tenant</summary>
              <div class="ent-disclosure-body">
                <div class="form-row" style="grid-template-columns: 1fr auto auto;">
                  <input type="text" id="ten-mem-input" placeholder="Ghi nhớ quy tắc/sự kiện riêng cho tác tử của Tenant này (tự quét DLP)..." style="margin:0;" />
                  <button type="button" class="btn btn-sm btn-ok" id="btn-ten-mem-add">💾 Ghi nhớ</button>
                  <button type="button" class="btn btn-sm btn-outline" id="btn-ten-graph-view">🕸️ Xem Graph &amp; Memory</button>
                </div>
                <div class="console" id="ent-ten-graph-out" style="margin-top:0.55rem;max-height:150px;display:none;"></div>
              </div>
            </details>
          </div>
        </div>

        <div class="card" id="ent-audit-card" data-admin-only="1">
          <h3>
            <span>📜 Nhật ký Kiểm toán (Mới nhất ở trên)</span>
            <div style="display:flex;gap:0.4rem;flex-wrap:wrap;">
              <button type="button" class="btn btn-sm btn-outline" id="btn-ent-audit-verify" title="Kiểm tra chuỗi băm SHA-256 chống chỉnh sửa nhật ký">🔐 Kiểm chứng chuỗi</button>
              <button type="button" class="btn btn-sm btn-outline" id="btn-ent-audit-csv">⬇️ CSV</button>
              <button type="button" class="btn btn-sm btn-outline" id="btn-ent-audit-json">⬇️ JSON</button>
              <button type="button" class="btn btn-sm btn-outline" id="btn-ent-audit-refresh">🔄</button>
            </div>
          </h3>
          <div class="ent-search-row">
            <input type="search" id="ent-audit-search" placeholder="Lọc theo sự kiện, người dùng hoặc mô tả..." />
          </div>
          <div class="table-wrap" style="max-height:520px;overflow:auto;">
            <table>
              <thead><tr><th>Thời gian</th><th>Sự kiện</th><th>Người dùng</th><th>Chi tiết</th></tr></thead>
              <tbody id="ent-audit-tbody"></tbody>
            </table>
          </div>
        </div>
      </div>
    </div>

    <!-- Sub 6: Enterprise Custom DLP Policy Engine (Decree 13/2023) & Compliance Violations -->
    <div class="subpanel" id="sub-ent-pii">
      <div class="grid-2">
        <!-- Left: Policy Settings + Custom Keyword/Regex Rules -->
        <div class="card">
          <h3>
            <span>🛡️ Chính sách DLP Doanh nghiệp (Chuẩn NĐ 13/2023/NĐ-CP)</span>
            <span class="chip chip-ok" id="dlp-status-chip">Đang bật</span>
          </h3>
          <div class="form-row">
            <div>
              <label>Hành động mặc định khi phát hiện PII</label>
              <select id="dlp-default-action">
                <option value="mask">🎭 Che giấu tự động (Mask / Redact)</option>
                <option value="block">🚫 Chặn thẳng yêu cầu (Block HTTP 400)</option>
                <option value="warn">⚠️ Chỉ cảnh báo &amp; ghi nhận vi phạm (Warn)</option>
              </select>
            </div>
            <div style="display:flex;flex-direction:column;justify-content:center;gap:0.35rem;padding-top:0.5rem;">
              <label class="check-label"><input type="checkbox" id="dlp-enabled" checked /> Bật bộ máy DLP toàn hệ thống</label>
              <label class="check-label"><input type="checkbox" id="dlp-apply-gw" checked /> Áp dụng lên API Gateway (/api/v1/*)</label>
              <label class="check-label"><input type="checkbox" id="dlp-apply-rag" checked /> Áp dụng khi nạp tài liệu Tenant RAG</label>
            </div>
          </div>

          <label style="margin-top:0.35rem;">Nhóm dữ liệu nhạy cảm tích hợp (vietnamese-ai DataSanitizer)</label>
          <div class="ent-dlp-grid">
            <label class="check-label"><input type="checkbox" id="dlp-cat-cccd" checked /> 🪪 CCCD / Thẻ NH / Secrets</label>
            <label class="check-label"><input type="checkbox" id="dlp-cat-phone" checked /> 📞 Số điện thoại VN &amp; QT</label>
            <label class="check-label"><input type="checkbox" id="dlp-cat-email" checked /> 📧 Địa chỉ Email</label>
            <label class="check-label"><input type="checkbox" id="dlp-cat-ip" checked /> 🌐 Địa chỉ IP nội bộ</label>
            <label class="check-label"><input type="checkbox" id="dlp-cat-person" checked /> 👤 Họ tên theo ngữ cảnh</label>
          </div>
          <div class="btn-row" style="margin-bottom:1rem;">
            <button type="button" class="btn btn-sm btn-ok" id="btn-dlp-save-policy">💾 Lưu Chính sách DLP</button>
          </div>

          <div style="border-top:1px solid var(--border);padding-top:0.85rem;">
            <h3 style="font-size:0.9rem;margin-bottom:0.55rem;">➕ Luật DLP Tùy chỉnh (Từ khóa / Regex bí mật nội bộ)</h3>
            <div class="form-row">
              <div><label>Tên luật</label><input type="text" id="dlp-rule-name" placeholder="VD: Mã dự án mật" /></div>
              <div><label>Từ khóa hoặc Regex</label><input type="text" id="dlp-rule-pattern" placeholder="VD: PROJECT-PHOENIX hoặc STK-\\d{10}" /></div>
            </div>
            <div class="form-row">
              <div>
                <label>Hành động khi khớp</label>
                <select id="dlp-rule-action">
                  <option value="block">🚫 Chặn thẳng (Block)</option>
                  <option value="mask">🎭 Che giấu (Mask)</option>
                  <option value="warn">⚠️ Cảnh báo (Warn)</option>
                </select>
              </div>
              <div><label>Chuỗi thay thế (nếu Mask)</label><input type="text" id="dlp-rule-rep" value="<CONFIDENTIAL>" /></div>
            </div>
            <div style="display:flex;justify-content:space-between;align-items:center;gap:0.5rem;flex-wrap:wrap;margin-bottom:0.75rem;">
              <label class="check-label"><input type="checkbox" id="dlp-rule-regex" /> Biểu thức chính quy (Regex)</label>
              <button type="button" class="btn btn-sm btn-ok" id="btn-dlp-add-rule">➕ Thêm luật tùy chỉnh</button>
            </div>
            <div id="dlp-rules-list"></div>
          </div>
        </div>

        <!-- Right: Live DLP Policy Tester + Violation Compliance Log -->
        <div class="card">
          <h3>
            <span>🧪 Kiểm thử Chính sách DLP Trực tiếp</span>
            <div style="display:flex;gap:0.4rem;">
              <button type="button" class="btn btn-sm btn-outline" id="btn-ent-pii-sample">📋 Dán mẫu VN</button>
              <button type="button" class="btn btn-sm btn-outline" id="btn-ent-pii-clear">🧹 Xóa</button>
            </div>
          </h3>
          <div class="field">
            <label>Văn bản kiểm thử với bộ luật DLP đang kích hoạt</label>
            <textarea id="ent-pii-in" rows="3">Khách hàng Ông Nguyễn Văn An, email an.nguyen@company.vn, SĐT 0912345678, CCCD 001098123456, IP nội bộ 10.24.8.15 yêu cầu tra cứu hợp đồng.</textarea>
          </div>
          <div class="btn-row">
            <button type="button" class="btn btn-sm btn-ok" id="btn-ent-pii-run">🛡️ Chạy Kiểm thử DLP &amp; PII</button>
          </div>
          <div id="ent-pii-badges" class="ent-pii-badges" style="margin-top:0.75rem;"></div>
          <div class="console" id="ent-pii-masked" style="min-height:85px;max-height:130px;color:#6ee7b7;">Nhấn "Chạy Kiểm thử DLP &amp; PII" để xem kết quả.</div>

          <div style="border-top:1px solid var(--border);padding-top:0.9rem;margin-top:0.95rem;">
            <h3>
              <span>🚨 Nhật ký Vi phạm DLP (Báo cáo Tuân thủ)</span>
              <div style="display:flex;gap:0.4rem;">
                <button type="button" class="btn btn-sm btn-outline" id="btn-dlp-export-csv">⬇️ CSV</button>
                <button type="button" class="btn btn-sm btn-outline" id="btn-dlp-export-json">⬇️ JSON</button>
                <button type="button" class="btn btn-sm btn-outline" id="btn-dlp-viol-refresh">🔄</button>
              </div>
            </h3>
            <div class="table-wrap" style="max-height:260px;overflow:auto;">
              <table>
                <thead><tr><th>Thời gian</th><th>Kênh / Nguồn</th><th>Hành động</th><th>Luật khớp &amp; Đoạn đã che</th></tr></thead>
                <tbody id="dlp-violations-tbody"></tbody>
              </table>
            </div>
          </div>
        </div>
      </div>
    </div>

    <!-- Sub 7: Omnichannel Bot Deploy (1-Click Web Chat Widget + Zalo OA + Telegram Bot) -->
    <div class="subpanel" id="sub-ent-bots">
      <div class="grid-asym" style="grid-template-columns: 1fr 1.35fr;">
        <div class="card">
          <h3>🤖 Tạo Bot Đa Kênh (Web Widget / Zalo OA / Telegram)</h3>
          <p class="subtitle" style="margin-bottom:0.75rem;">Mọi Bot tự động gắn kho <strong>Tenant RAG cô lập</strong>, bảo vệ <strong>DLP Nghị định 13/2023</strong>, Tường lửa AI và hạn mức tin nhắn theo ngày.</p>
          <div class="form-row">
            <div><label>Tên Bot hiển thị</label><input type="text" id="bot-name" placeholder="VD: Trợ lý CSKH EvoNet" /></div>
            <div>
              <label>Kênh triển khai</label>
              <select id="bot-channel">
                <option value="web_widget">🌐 Web Chat Widget (Nhúng 1 dòng &lt;script&gt;)</option>
                <option value="zalo_oa">💬 Zalo OA Webhook (KetNoiZaloOA)</option>
                <option value="telegram">✈️ Telegram Bot Webhook (KetNoiTelegram)</option>
                <option value="slack">🟣 Slack Events API (HMAC-SHA256)</option>
                <option value="teams">🟦 Microsoft Teams Webhook (HMAC-SHA256)</option>
              </select>
            </div>
          </div>
          <div class="form-row">
            <div><label>Gắn Tenant RAG (tùy chọn)</label><input type="text" id="bot-tenant" placeholder="VD: ten_abc123 hoặc để trống" /></div>
            <div><label>Hạn mức tin nhắn / ngày</label><input type="number" id="bot-limit" value="500" min="10" max="100000" /></div>
          </div>
          <div class="form-row">
            <div><label>Lời chào ban đầu</label><input type="text" id="bot-welcome" value="Xin chào! Tôi là trợ lý AI của doanh nghiệp. Tôi có thể hỗ trợ gì cho bạn?" /></div>
            <div><label>Màu chủ đạo (Web Widget)</label><input type="color" id="bot-color" value="#7c3aed" /></div>
          </div>
          <div class="field">
            <label>System Prompt riêng cho Bot</label>
            <textarea id="bot-sysprompt" rows="2" placeholder="VD: Trả lời ngắn gọn, lịch sự, chỉ căn cứ tài liệu nội bộ..."></textarea>
          </div>
          <details class="ent-disclosure">
            <summary>🔑 Cấu hình Token / Secret cho Telegram &amp; Zalo OA (hoặc Allowed Origins Web)</summary>
            <div class="ent-disclosure-body">
              <div class="form-row">
                <div><label>Bot Token (Telegram) / App ID (Zalo)</label><input type="password" id="bot-token" placeholder="Token hoặc App ID..." /></div>
                <div><label>Webhook Secret / Zalo OA Secret</label><input type="password" id="bot-secret" placeholder="Để trống = tự sinh whsec_..." /></div>
              </div>
              <div class="form-row">
                <div><label>Zalo Access Token (nếu gửi thật)</label><input type="password" id="bot-access-tok" placeholder="Tùy chọn..." /></div>
                <div><label>Allowed Origins (Web, dấu phẩy)</label><input type="text" id="bot-origins" value="*" placeholder="VD: https://company.vn, *" /></div>
              </div>
              <label class="check-label"><input type="checkbox" id="bot-send-live" /> 📡 Bật gửi phản hồi thật qua Telegram/Zalo API (tắt = Dry-run an toàn)</label>
            </div>
          </details>
          <div class="btn-row" style="margin-top:0.75rem;">
            <button type="button" class="btn btn-ok" id="btn-bot-create">🚀 Tạo &amp; Triển khai Bot</button>
          </div>
        </div>

        <div class="card">
          <h3>
            <span>📋 Danh sách Bot đang hoạt động</span>
            <button type="button" class="btn btn-sm btn-outline" id="btn-bot-refresh">🔄 Tải lại</button>
          </h3>
          <div id="ent-bots-list" style="display:flex;flex-direction:column;gap:0.6rem;max-height:360px;overflow:auto;"></div>
          <div style="border-top:1px solid var(--border);padding-top:0.75rem;margin-top:0.8rem;">
            <label>🧪 Giả lập Tin nhắn Kiểm thử (Dry-Run cho Web / Telegram / Zalo OA)</label>
            <div style="display:flex;gap:0.45rem;margin-bottom:0.45rem;">
              <input type="text" id="bot-test-msg" value="Xin chào, hãy giới thiệu chính sách bảo mật của công ty." style="margin:0;" />
            </div>
            <div class="console" id="bot-test-out" style="max-height:170px;">Bấm nút 🧪 Test ở bất kỳ Bot nào phía trên để chạy mô phỏng end-to-end (DLP + Firewall + Tenant RAG).</div>
          </div>
        </div>
      </div>
    </div>

    <!-- Sub 8: Vietnamese Enterprise Solutions (Legal Contract Review + Smart Document Extractor) -->
    <div class="subpanel" id="sub-ent-solutions">
      <div class="grid-2">
        <!-- Legal Contract Review (.docx Track Changes) -->
        <div class="card">
          <h3>⚖️ Trợ lý Pháp lý &amp; Rà soát Hợp đồng VN (Track Changes .docx)</h3>
          <p class="subtitle" style="margin-bottom:0.75rem;">Mở khóa lõi <code>BoSoSanhRaSoatHopDong</code> (1.588 dòng): phân loại hợp đồng, phát hiện rủi ro pháp lý, so sánh 2 bản và xuất Word <code>.docx</code> có sẵn Track Changes.</p>
          <div class="form-row">
            <div>
              <label>Loại hợp đồng</label>
              <select id="leg-type">
                <option value="tu_dong">Tự động nhận diện (Khuyên dùng)</option>
                <option value="lao_dong">Hợp đồng Lao động</option>
                <option value="mua_ban">Hợp đồng Mua bán / Cung cấp</option>
                <option value="dich_vu">Hợp đồng Dịch vụ / Phần mềm</option>
                <option value="thue_tai_san">Hợp đồng Thuê tài sản / Văn phòng</option>
              </select>
            </div>
            <div>
              <label>Tải file Hợp đồng Đối tác (<code>.docx/.pdf/.txt</code>)</label>
              <input type="file" id="leg-file-partner" accept=".docx,.pdf,.txt,.md" />
            </div>
          </div>
          <div class="field">
            <label>Tải file Hợp đồng Chuẩn công ty để so sánh khác biệt (tùy chọn)</label>
            <input type="file" id="leg-file-std" accept=".docx,.pdf,.txt,.md" />
          </div>
          <div class="field">
            <label>Hoặc dán trực tiếp nội dung Hợp đồng cần rà soát</label>
            <textarea id="leg-text-partner" rows="4">HỢP ĐỒNG CUNG CẤP DỊCH VỤ PHẦN MỀM SỐ 12/2026
Điều 1. Giá trị hợp đồng: 500.000.000 VNĐ.
Điều 2. Phạt vi phạm: Nếu Bên B chậm tiến độ sẽ bị phạt 25% tổng giá trị hợp đồng.
Điều 3. Chấm dứt hợp đồng: Bên A có quyền đơn phương chấm dứt hợp đồng bất kỳ lúc nào không cần báo trước và không bồi thường.</textarea>
          </div>
          <div class="btn-row">
            <button type="button" class="btn btn-ok" id="btn-leg-run">⚖️ Rà soát Rủi ro &amp; Tạo Track Changes</button>
            <button type="button" class="btn btn-outline" id="btn-leg-dl-docx" style="display:none;">⬇️ Tải Word .docx (Track Changes)</button>
          </div>
          <div id="leg-summary-chips" style="display:flex;gap:0.4rem;flex-wrap:wrap;margin:0.65rem 0;"></div>
          <div id="leg-report-box" class="console" style="max-height:280px;overflow:auto;">Báo cáo rà soát điều khoản rủi ro sẽ hiển thị tại đây...</div>
        </div>

        <!-- Smart Document Extractor (Hóa đơn / CCCD / Hợp đồng / Custom Schema) -->
        <div class="card">
          <h3>📑 Smart Document Extractor (Chứng từ &amp; OCR → JSON / Excel CSV)</h3>
          <p class="subtitle" style="margin-bottom:0.75rem;">Mở khóa <code>TrichXuatThongMinh</code> + OCR nội bộ: trích xuất cấu trúc từ Hóa đơn VAT, CCCD, Hợp đồng hoặc Schema tùy chỉnh — 100% On-Premise.</p>
          <div class="form-row">
            <div>
              <label>Mẫu trích xuất (Preset)</label>
              <select id="ext-preset">
                <option value="hoa_don">🧾 Hóa đơn VAT / Chứng từ kế toán</option>
                <option value="cccd">🪪 CCCD / Hồ sơ Nhân sự</option>
                <option value="hop_dong">📄 Hợp đồng (Số HĐ, Bên A/B, Giá trị)</option>
                <option value="custom">🧩 Custom JSON Schema tùy chỉnh</option>
              </select>
            </div>
            <div>
              <label>Upload hàng loạt (<code>.pdf/.docx/.xlsx/.png/.jpg</code>)</label>
              <input type="file" id="ext-files" multiple accept=".pdf,.docx,.xlsx,.csv,.txt,.png,.jpg,.jpeg,.webp" />
            </div>
          </div>
          <div class="field" id="ext-schema-wrap" style="display:none;">
            <label>Custom Schema JSON (<code>{"ten_truong": "Mô tả"}</code>)</label>
            <input type="text" id="ext-schema-json" value='{"ma_khach_hang":"Mã khách hàng","ngay_thanh_toan":"Ngày thanh toán","so_tien":"Tổng số tiền"}' />
          </div>
          <div class="field">
            <label>Hoặc dán văn bản chứng từ để trích xuất nhanh</label>
            <textarea id="ext-text" rows="4">HÓA ĐƠN GIÁ TRỊ GIA TĂNG
Số hóa đơn: 0004589 — Ngày lập: 03/12/2026
Đơn vị bán hàng: CÔNG TY TNHH CÔNG NGHỆ EVONET VIỆT NAM
Mã số thuế: 0109876543
Tổng tiền thanh toán: 18.500.000 VNĐ</textarea>
          </div>
          <div class="btn-row">
            <button type="button" class="btn btn-ok" id="btn-ext-run">⚡ Trích xuất Dữ liệu</button>
            <button type="button" class="btn btn-outline" id="btn-ext-csv" style="display:none;">⬇️ Xuất Excel CSV</button>
            <button type="button" class="btn btn-outline" id="btn-ext-copy-json" style="display:none;">📋 Copy JSON</button>
          </div>
          <div id="ext-table-wrap" class="table-wrap" style="margin-top:0.75rem;max-height:290px;overflow:auto;">
            <div class="console" style="max-height:220px;">Kết quả trích xuất cấu trúc sẽ hiển thị dạng bảng và sẵn sàng xuất Excel CSV...</div>
          </div>
        </div>
      </div>
    </div>

    <!-- Sub 9: MCP Hub + Alerting Webhooks + Enterprise OIDC SSO + 1-Click Backup/Restore -->
    <div class="subpanel" id="sub-ent-ops">
      <div class="grid-2" id="ent-ops-grid">
        <!-- MCP Hub -->
        <div class="card">
          <h3>
            <span>🔌 Enterprise MCP Hub (Model Context Protocol + RBAC + DLP)</span>
            <button type="button" class="btn btn-sm btn-outline" id="btn-mcp-refresh">🔄 Tải lại</button>
          </h3>
          <div id="ent-mcp-create-wrap" data-admin-only="1">
            <div class="form-row">
              <div><label>Tên Connector</label><input type="text" id="mcp-name" placeholder="VD: Báo cáo Doanh thu SQLite" /></div>
              <div>
                <label>Loại Connector</label>
                <select id="mcp-type">
                  <option value="sqlite_readonly">🗄️ SQLite Read-Only (Chỉ SELECT)</option>
                  <option value="http_api">🌐 Internal REST API (ERP / CRM)</option>
                  <option value="mcp_remote">🔌 Remote MCP Server (JSON-RPC 2.0)</option>
                </select>
              </div>
            </div>
            <div class="form-row">
              <div><label>Target (Đường dẫn .db hoặc URL)</label><input type="text" id="mcp-target" placeholder="VD: data/sample.db hoặc https://..." /></div>
              <div>
                <label>HTTP Method (cho REST API)</label>
                <select id="mcp-http-method">
                  <option value="GET">GET</option>
                  <option value="POST">POST</option>
                </select>
              </div>
              <div><label>Quyền Roles (dấu phẩy)</label><input type="text" id="mcp-roles" value="admin,developer" /></div>
            </div>
            <div class="form-row">
              <div><label>Tenant giới hạn (trống = tất cả)</label><input type="text" id="mcp-tenant" placeholder="VD: ten_abc123" /></div>
              <div><label>Auth Header (tùy chọn, lưu 0600)</label><input type="password" id="mcp-auth" placeholder="Bearer ..." /></div>
            </div>
            <div class="btn-row">
              <button type="button" class="btn btn-sm btn-ok" id="btn-mcp-create">➕ Đăng ký MCP Connector</button>
            </div>
          </div>
          <div id="mcp-list" style="margin-top:0.75rem;display:flex;flex-direction:column;gap:0.45rem;max-height:175px;overflow:auto;"></div>
          <div style="border-top:1px solid var(--border);padding-top:0.7rem;margin-top:0.75rem;">
            <label>⚡ Kiểm thử Gọi MCP Tool (Đầu ra tự động quét DLP)</label>
            <div class="form-row" style="grid-template-columns: 1fr 1.5fr auto;">
              <select id="mcp-call-select" style="margin:0;"><option value="">-- Chọn Connector --</option></select>
              <input type="text" id="mcp-call-query" value="SELECT name FROM sqlite_master WHERE type='table'" style="margin:0;" placeholder="SQL SELECT / HTTP path / JSON-RPC..." />
              <button type="button" class="btn btn-sm" id="btn-mcp-call">▶️ Chạy</button>
            </div>
            <div class="console" id="mcp-call-out" style="margin-top:0.5rem;max-height:150px;">Kết quả thực thi MCP Tool sẽ xuất hiện tại đây...</div>
          </div>
          <div style="border-top:1px solid var(--border);padding-top:0.7rem;margin-top:0.75rem;">
            <label>🤖 Agent Tool-Chat với MCP Hub (Tự tuân thủ RBAC &amp; DLP)</label>
            <div class="form-row" style="grid-template-columns: 1fr auto;">
              <input type="text" id="mcp-agent-msg" placeholder="Hỏi tác tử có quyền gọi công cụ MCP..." style="margin:0;" />
              <button type="button" class="btn btn-sm btn-ok" id="btn-mcp-agent-run">🤖 Chạy Agent</button>
            </div>
          </div>

          <div data-admin-only="1" style="border-top:1px solid var(--border);padding-top:0.75rem;margin-top:0.85rem;">
            <h3 style="font-size:0.92rem;margin-bottom:0.45rem;">🔄 Data Connectors Đồng bộ Tăng dần (SHA-256 Delta → RAG)</h3>
            <div class="form-row">
              <div><label>Tên Connector</label><input type="text" id="dconn-name" placeholder="VD: Kho Hợp Đồng" /></div>
              <div>
                <label>Loại nguồn</label>
                <select id="dconn-type">
                  <option value="local_folder">📁 Thư mục cục bộ (Sandbox)</option>
                  <option value="http_feed">🌐 HTTP / Confluence / SharePoint JSON</option>
                  <option value="s3_minio">🪣 S3 / MinIO Bucket</option>
                  <option value="postgres_readonly">🐘 PostgreSQL Read-Only</option>
                </select>
              </div>
            </div>
            <div class="form-row">
              <div><label>Đường dẫn / URI nguồn</label><input type="text" id="dconn-uri" placeholder="VD: outputs/kb_docs hoặc https://..." /></div>
              <div><label>Tenant đích (trống = RAG chung)</label><input type="text" id="dconn-tid" placeholder="ten_xxxx" /></div>
            </div>
            <div class="btn-row">
              <button type="button" class="btn btn-sm btn-ok" id="btn-dconn-create">➕ Thêm Data Connector</button>
              <button type="button" class="btn btn-sm btn-outline" id="btn-dconn-refresh">🔄 Tải lại</button>
            </div>
            <div id="dconn-list" style="margin-top:0.55rem;display:flex;flex-direction:column;gap:0.4rem;max-height:150px;overflow:auto;"></div>
          </div>
        </div>

        <!-- Right column: Alerting Webhooks + OIDC SSO + 1-Click Backup/Restore (Admin only) -->
        <div id="ent-ops-right-col" data-admin-only="1" style="display:flex;flex-direction:column;gap:1rem;">
          <!-- Alerting Webhooks -->
          <div class="card" style="margin-bottom:0;">
            <h3>
              <span>🔔 Cảnh báo Tự động (Telegram &amp; Slack / Webhook)</span>
              <span class="chip chip-info" id="al-status-chip">Chưa bật</span>
            </h3>
            <div class="check-row" style="margin-bottom:0.5rem;">
              <label class="check-label"><input type="checkbox" id="al-enabled" /> Bật hệ thống cảnh báo</label>
              <label class="check-label"><input type="checkbox" id="al-dlp" checked /> 🚨 Khi DLP chặn bí mật</label>
              <label class="check-label"><input type="checkbox" id="al-quota" checked /> 📊 Khi Quota ≥ 80%</label>
            </div>
            <div class="form-row">
              <div><label>Telegram Bot Token</label><input type="password" id="al-tg-tok" placeholder="123456:ABC..." /></div>
              <div><label>Telegram Chat ID</label><input type="text" id="al-tg-chat" placeholder="-100xxxxxxxxxx" /></div>
            </div>
            <div class="field">
              <label>Slack / Generic Webhook URL (tùy chọn)</label>
              <input type="text" id="al-wh-url" placeholder="https://hooks.slack.com/services/..." />
            </div>
            <div class="btn-row">
              <button type="button" class="btn btn-sm btn-ok" id="btn-al-save">💾 Lưu Cảnh báo</button>
              <button type="button" class="btn btn-sm btn-outline" id="btn-al-test">🧪 Gửi tin Test</button>
            </div>
            <div id="al-history" class="subtitle" style="margin-top:0.55rem;max-height:95px;overflow:auto;"></div>
          </div>

          <!-- Enterprise OIDC SSO -->
          <div class="card" style="margin-bottom:0;">
            <h3>
              <span>🔐 SSO Doanh nghiệp (OIDC: Google Workspace / Microsoft 365 / Keycloak)</span>
              <span class="chip chip-info" id="oidc-status-chip">Tắt</span>
            </h3>
            <div class="form-row">
              <div>
                <label>Nhà cung cấp IdP</label>
                <select id="oidc-preset">
                  <option value="google">Google Workspace</option>
                  <option value="microsoft">Microsoft Entra ID (365)</option>
                  <option value="keycloak">Keycloak SSO</option>
                  <option value="custom">Custom OIDC</option>
                </select>
              </div>
              <div><label>Client ID</label><input type="text" id="oidc-cid" placeholder="xxxx.apps.googleusercontent.com" /></div>
              <div><label>Client Secret</label><input type="password" id="oidc-csec" placeholder="Lưu 0600..." /></div>
            </div>
            <div class="form-row">
              <div><label>Tên miền Email cho phép (dấu phẩy)</label><input type="text" id="oidc-domains" placeholder="VD: company.vn" /></div>
              <div><label>Issuer URL (cho Keycloak/Custom)</label><input type="text" id="oidc-issuer" placeholder="https://accounts.google.com" /></div>
              <div>
                <label>Vai trò mặc định</label>
                <select id="oidc-role">
                  <option value="developer">developer</option>
                  <option value="viewer">viewer</option>
                </select>
              </div>
            </div>
            <div class="check-row">
              <label class="check-label"><input type="checkbox" id="oidc-enabled" /> ✅ Kích hoạt nút Đăng nhập OIDC SSO trên màn hình đăng nhập</label>
              <label class="check-label"><input type="checkbox" id="oidc-autoprov" checked /> Tự động tạo tài khoản cục bộ lần đầu</label>
            </div>
            <div class="btn-row">
              <button type="button" class="btn btn-sm btn-ok" id="btn-oidc-save">💾 Lưu cấu hình OIDC</button>
              <button type="button" class="btn btn-sm btn-outline" id="btn-oidc-copy-cb">📋 Copy Callback URL</button>
            </div>
          </div>

          <!-- 1-Click Backup & Restore (Supports AES-256-GCM .evobak) -->
          <div class="card" style="margin-bottom:0.9rem;">
            <h3>💾 Sao lưu &amp; Khôi phục Toàn bộ Dữ liệu Enterprise (AES-256-GCM / .tar.gz)</h3>
            <p class="subtitle" style="margin-bottom:0.55rem;">Đóng gói an toàn kèm SHA-256 manifest. Nhập mật khẩu bên dưới để mã hóa bản sao lưu bằng <strong>AES-256-GCM (<code>.evobak</code>)</strong>.</p>
            <div class="field" style="margin-bottom:0.5rem;">
              <input type="password" id="ent-backup-passphrase" placeholder="Mật khẩu mã hóa / giải mã backup (để trống = .tar.gz thường)..." style="margin:0;" />
            </div>
            <div style="display:flex;gap:0.55rem;align-items:center;flex-wrap:wrap;">
              <button type="button" class="btn btn-sm btn-ok" id="btn-ent-backup-dl">⬇️ Tải bản Backup</button>
              <input type="file" id="ent-restore-file" accept=".tar.gz,.tgz,.evobak" style="width:auto;margin:0;flex:1;" />
              <button type="button" class="btn btn-sm btn-danger" id="btn-ent-restore-go">♻️ Khôi phục Backup</button>
            </div>
            <div id="ent-backup-out" class="subtitle" style="margin-top:0.45rem;"></div>
          </div>

          <!-- Tier 2-3 Cluster HA & GPU Scheduler Status -->
          <div class="card" style="margin-bottom:0;" id="ent-cluster-card">
            <h3>
              <span>☁️ Cụm HA Multi-Pod &amp; GPU Scheduler (Tier 2–3)</span>
              <button type="button" class="btn btn-sm btn-outline" id="btn-ent-cluster-refresh">🔄 Kiểm tra cụm</button>
            </h3>
            <div id="ent-cluster-grid" class="cluster-grid">
              <div class="cluster-tile"><div class="cluster-tile-lbl">Trạng thái</div><div class="cluster-tile-val">Đang tải...</div></div>
            </div>
          </div>
        </div>
      </div>
    </div>
  `;

  bindSubtabs(root);

  let currentMachineMac = "";
  let currentUsername = "";
  let maxUsersLimit = 10;
  let maxTenantsLimit = 3;
  let cachedUsers = [];
  let cachedKeys = [];
  let cachedAudits = [];
  let selectedTenantId = "";
  let lastCreatedRawKey = "";

  const renderPermissionGate = (title, message) => `
    <div class="ent-lock-card">
      <div class="ent-lock-icon">🔒</div>
      <div class="ent-lock-title">${esc(title)}</div>
      <div class="ent-lock-sub">${esc(message)}</div>
    </div>
  `;

  const applyRoleVisibility = () => {
    const isAdmin = currentRole === "admin";
    const isViewer = currentRole === "viewer";

    root.querySelectorAll("[data-admin-only='1']").forEach((el) => {
      if (el.id === "btn-ent-switch-oss") {
        if (!isAdmin) el.style.display = "none";
        return;
      }
      el.style.display = isAdmin ? "" : "none";
    });

    const roleBanner = root.querySelector("#ent-role-banner");
    const roleBannerText = root.querySelector("#ent-role-banner-text");
    if (roleBanner && roleBannerText) {
      if (!isAdmin && currentUsername) {
        roleBanner.style.display = "flex";
        const roleLabel = isViewer ? "VIEWER (Chỉ xem & Truy vấn)" : "DEVELOPER (Kỹ sư / Phát triển)";
        roleBannerText.innerHTML =
          `<span class="chip chip-info" style="margin-right:0.45rem;">👤 ${esc(roleLabel)}</span>` +
          `Đang đăng nhập với tài khoản <strong>${esc(currentUsername)}</strong>. Các mục quản trị hệ thống (User, API Keys, DLP Policy, Bot, Backup) được ẩn để giữ giao diện gọn sạch và chỉ mở cho Quản trị viên (<code>admin</code>).`;
      } else {
        roleBanner.style.display = "none";
      }
    }

    const authGrid = root.querySelector("#ent-auth-grid");
    if (authGrid) authGrid.classList.toggle("ent-single-col", !isAdmin);
    const tenGrid = root.querySelector("#ent-tenants-grid");
    if (tenGrid) tenGrid.classList.toggle("ent-single-col", !isAdmin);
    const opsGrid = root.querySelector("#ent-ops-grid");
    if (opsGrid) opsGrid.classList.toggle("ent-single-col", !isAdmin);

    const profTitle = root.querySelector("#ent-prof-card-title");
    if (profTitle) profTitle.textContent = isAdmin ? "🔐 Phiên Quản trị RBAC SSO" : "🔐 Tài khoản Cá nhân & Đổi mật khẩu SSO";
    const tabAuth = root.querySelector("#ent-tab-btn-auth");
    if (tabAuth) tabAuth.textContent = isAdmin ? "🔐 Bản quyền & Bảo mật" : "🔐 Tài khoản & Bản quyền";
    const tabTen = root.querySelector("#ent-tab-btn-tenants");
    if (tabTen) tabTen.textContent = isAdmin ? "🏢 Multi-Tenant & Audit" : "🏢 Kho tri thức của tôi";
    const tabOps = root.querySelector("#ent-tab-btn-ops");
    if (tabOps) tabOps.textContent = isAdmin ? "🔌 MCP Hub & Vận hành" : "🔌 MCP Tools";
    const tenCardTitle = root.querySelector("#ent-ten-card-title");
    if (tenCardTitle) {
      tenCardTitle.textContent = isAdmin
        ? "🏢 Multi-Tenant Cô lập (.vaidb & Phân quyền Nhân viên)"
        : "🏢 Kho tri thức Tenant được phân quyền (.vaidb)";
    }

    const uploadControls = root.querySelector("#ent-ten-upload-controls");
    if (uploadControls) uploadControls.style.display = isViewer ? "none" : "";
    const ingestBtn = root.querySelector("#btn-ten-rag-ingest");
    if (ingestBtn) ingestBtn.style.display = isViewer ? "none" : "";

    // If a non-admin currently sits on a hidden Admin-only subtab, switch cleanly to the first visible tab
    if (!isAdmin) {
      const activeBtn = root.querySelector("#ent-subtabs-bar .subtab-btn.active");
      if (activeBtn && activeBtn.dataset.adminOnly === "1") {
        const firstTab = root.querySelector("#ent-tab-btn-auth");
        if (firstTab) firstTab.click();
      }
    }
  };

  const roleSwitchBtn = root.querySelector("#btn-ent-role-switch-admin");
  if (roleSwitchBtn) {
    roleSwitchBtn.onclick = () => {
      const authTab = root.querySelector("#ent-tab-btn-auth");
      if (authTab) authTab.click();
      const sw = root.querySelector("#ent-switch-user-box");
      if (sw) {
        sw.open = true;
        sw.scrollIntoView({ behavior: "smooth", block: "center" });
      }
      const userInp = root.querySelector("#ent-user");
      if (userInp) userInp.focus();
    };
  }

  // ------------------------------------------------------------------
  // 1. License, Network Share URL & Security Status
  // ------------------------------------------------------------------
  const applyNetworkInfo = (net) => {
    if (!net || typeof net !== "object") return;
    detectedLanUrl = net.lan_url || "";
    shareBaseUrl = net.effective_share_url || window.location.origin;

    const lanInp = root.querySelector("#ent-net-lan-url");
    if (lanInp) lanInp.value = detectedLanUrl || "Không phát hiện IP LAN nội bộ";
    const pubInp = root.querySelector("#ent-net-public-url");
    if (pubInp && document.activeElement !== pubInp) {
      pubInp.value = net.saved_public_url || net.public_url || "";
    }
    const chip = root.querySelector("#ent-net-active-chip");
    if (chip) {
      const src = net.share_url_source || "localhost";
      chip.className = src === "localhost" ? "chip chip-warn" : "chip chip-ok";
      const srcTag = src === "public_url" ? "HTTPS/Domain" : src === "lan_ip" ? "LAN Auto" : src === "request_origin" ? "Origin" : "Localhost";
      chip.textContent = `Đang chia sẻ (${srcTag}): ${shareBaseUrl}`;
    }
    const hintEl = root.querySelector("#ent-net-hint");
    if (hintEl) {
      if (net.share_url_source === "public_url") {
        hintEl.innerHTML = `✅ Đang dùng <strong>Tên miền Công khai</strong> <code>${esc(shareBaseUrl)}</code> — nhân viên và hệ thống bên ngoài có thể truy cập từ mọi nơi.`;
      } else if (net.share_url_source === "lan_ip") {
        hintEl.innerHTML = `✅ Đã tự động chuyển từ <code>localhost</code> sang địa chỉ LAN <code>${esc(shareBaseUrl)}</code> — nhân viên máy khác <strong>cùng mạng Wi-Fi / LAN văn phòng</strong> có thể mở được ngay. Để truy cập từ xa qua Internet, hãy nhập Tên miền HTTPS (Cloudflare Tunnel / Nginx) ở trên.`;
      } else if (net.share_url_source === "request_origin") {
        hintEl.innerHTML = `✅ Đang dùng địa chỉ truy cập hiện tại <code>${esc(shareBaseUrl)}</code>.`;
      } else {
        hintEl.innerHTML = `⚠️ Hiện chỉ phát hiện <code>localhost</code> — máy khác sẽ không truy cập được. Hãy cấu hình Tên miền Công khai (HTTPS) hoặc kiểm tra card mạng LAN.`;
      }
    }
    const usrUrlEl = root.querySelector("#ent-users-share-url");
    if (usrUrlEl) usrUrlEl.textContent = shareBaseUrl;
    const usrNoteEl = root.querySelector("#ent-users-url-note");
    if (usrNoteEl) {
      if (net.share_url_source === "lan_ip") {
        usrNoteEl.innerHTML = `🌐 Đã tự động thay <code>localhost</code> bằng IP mạng nội bộ (cùng Wi-Fi/LAN). Cần truy cập ngoài công ty? Gắn Tên miền HTTPS ở tab <strong>Bản quyền &amp; Bảo mật</strong>.`;
      } else if (net.share_url_source === "public_url") {
        usrNoteEl.innerHTML = `🌍 Đang chia sẻ qua Tên miền Công khai (truy cập được từ mọi nơi qua Internet).`;
      } else {
        usrNoteEl.textContent = "";
      }
    }
    const gwUrlEl = root.querySelector("#ent-gw-base-url");
    if (gwUrlEl) gwUrlEl.textContent = `base_url = "${shareBaseUrl}/api/v1"`;
  };

  const loadLicenseAndSecurity = async () => {
    try {
      const r = await apiGet("/api/enterprise/license");
      const lic = r.license || {};
      const valid = Boolean(r.valid);
      currentMachineMac = r.machine_mac || "";
      maxUsersLimit = Number(lic.max_users ?? 10);
      maxTenantsLimit = Number(lic.max_tenants ?? 3);

      if (r.network) {
        applyNetworkInfo(r.network);
      }

      const studioOriginParam = `studio_url=${encodeURIComponent(window.location.origin)}`;
      const appendStudioParam = (u) => (!u ? "" : u.includes("?") ? `${u}&${studioOriginParam}` : `${u}?${studioOriginParam}`);

      const upLink = root.querySelector("#ent-portal-upgrade");
      if (upLink) {
        const targetBilling = r.billing_url || r.upgrade_url;
        if (targetBilling) upLink.href = appendStudioParam(targetBilling);
      }
      const accLink = root.querySelector("#ent-portal-account");
      if (accLink && r.account_url) accLink.href = appendStudioParam(r.account_url);
      const switchOssBtn = root.querySelector("#btn-ent-switch-oss");
      if (switchOssBtn) switchOssBtn.style.display = r.allow_oss_fallback && currentRole === "admin" ? "inline-flex" : "none";

      const badgeEl = root.querySelector("#ent-hero-tier-badge");
      if (r.is_trial) {
        badgeEl.className = "chip chip-warn";
        badgeEl.textContent = `🎁 ${lic.tier || "Trial"} • Còn ${r.days_remaining ?? 0} ngày`;
      } else if (valid) {
        badgeEl.className = "chip chip-ok";
        badgeEl.textContent = `✅ ${lic.tier || "Enterprise Active"}`;
      } else {
        badgeEl.className = "chip chip-danger";
        badgeEl.textContent = "⚠️ Bản quyền chưa kích hoạt / Hết hạn";
      }
      const licIdEl = root.querySelector("#ent-hero-lic-id");
      if (licIdEl) licIdEl.textContent = lic.license_id ? `ID: ${lic.license_id}` : "";

      const macDisplay = currentMachineMac || lic.mac_address || "-";
      const macLockNote = lic.mac_address === "ANY" ? "Linh hoạt (ANY)" : `Khóa MAC: ${lic.mac_address || macDisplay}`;

      root.querySelector("#ent-lic-cards").innerHTML = `
        <div class="ent-kpi-box">
          <div class="ent-kpi-label">Tổ chức &amp; Hạn dùng</div>
          <div class="ent-kpi-value">${esc(lic.company_name || "Enterprise")}</div>
          <div class="ent-kpi-sub">Hết hạn: ${esc(formatShortDate(lic.expiry_date))}</div>
        </div>
        <div class="ent-kpi-box">
          <div class="ent-kpi-label">MAC Máy chủ</div>
          <div class="ent-kpi-value" style="justify-content:space-between;">
            <code style="font-size:0.84rem;color:#93c5fd;">${esc(macDisplay)}</code>
            <button type="button" class="btn btn-outline btn-icon-sq" id="btn-ent-copy-mac" title="Copy MAC Máy chủ">📋</button>
          </div>
          <div class="ent-kpi-sub">${esc(macLockNote)}</div>
        </div>
        <div class="ent-kpi-box">
          <div class="ent-kpi-label">Hạn mức Tài khoản</div>
          <div class="ent-kpi-value" id="ent-kpi-seats">– / ${esc(maxUsersLimit)}</div>
          <div class="ent-kpi-sub">Global RBAC PBKDF2-SHA256</div>
        </div>
        <div class="ent-kpi-box">
          <div class="ent-kpi-label">Hạn mức Tenants</div>
          <div class="ent-kpi-value" id="ent-kpi-tenants">– / ${esc(maxTenantsLimit)}</div>
          <div class="ent-kpi-sub">Kho .vaidb &amp; GraphRAG cô lập</div>
        </div>
      `;
      const copyMacBtn = root.querySelector("#btn-ent-copy-mac");
      if (copyMacBtn) copyMacBtn.onclick = () => copyText(currentMachineMac || "N/A", "MAC Máy chủ");

      root.querySelector("#ent-lic-json").textContent = JSON.stringify(r, null, 2);

      if (getEntToken() && currentRole === "admin") {
        try {
          const sec = await apiGet("/api/enterprise/security-status");
          let pwdBadge = `<span class="chip chip-ok">🔒 Xác thực PBKDF2 + Portal Owner SSO</span>`;
          if (sec.using_default_admin_password) {
            pwdBadge = `<span class="chip chip-warn">⚠️ Đang dùng mật khẩu demo mặc định — hãy đổi ngay</span>`;
          } else if (sec.admin_password_configured_via_env) {
            pwdBadge = `<span class="chip chip-ok">🔒 Admin Password được khóa qua ENV</span>`;
          }
          root.querySelector("#ent-sec-banner").innerHTML = `
            <span class="chip chip-ok">🛡️ Global RBAC: ON</span>
            <span class="chip chip-ok">🔐 Schnorr Verify-Only</span>
            <span class="chip chip-info">💾 API Keys: ${esc(sec.total_api_keys)}</span>
            <span class="chip chip-info">👥 Users: ${esc(sec.total_users)} / ${esc(maxUsersLimit)}</span>
            ${pwdBadge}
          `;
          const seatsEl = root.querySelector("#ent-kpi-seats");
          if (seatsEl) seatsEl.textContent = `${sec.total_users} / ${maxUsersLimit} seats`;
          const seatChip = root.querySelector("#ent-users-seat-chip");
          if (seatChip) seatChip.textContent = `${sec.total_users} / ${maxUsersLimit} seats`;
        } catch (_) {}
      } else if (getEntToken()) {
        root.querySelector("#ent-sec-banner").innerHTML = `
          <span class="chip chip-ok">🛡️ Global RBAC: ON</span>
          <span class="chip chip-ok">🔐 Schnorr Verify-Only</span>
          <span class="chip chip-info">👤 Vai trò: ${esc((currentRole || "viewer").toUpperCase())}</span>
          <span class="chip chip-info">🌐 Địa chỉ Studio: ${esc(shareBaseUrl)}</span>
        `;
      }
    } catch (e) {
      root.querySelector("#ent-lic-json").textContent = `Không thể tải License: ${e.message}`;
    }
  };

  // ------------------------------------------------------------------
  // 2. Gateway Analytics & Cost/ROI Dashboard
  // ------------------------------------------------------------------
  const loadAnalytics = async () => {
    if (currentRole !== "admin") return;
    const days = Number(root.querySelector("#ent-ana-days")?.value || 14);
    try {
      const r = await apiGet(`/api/enterprise/analytics?days=${encodeURIComponent(days)}`);
      const s = r.summary || {};
      root.querySelector("#ana-reqs").textContent = Number(s.total_requests || 0).toLocaleString("vi-VN");
      root.querySelector("#ana-lat").textContent = `Độ trễ TB: ${Number(s.avg_latency_ms || 0).toFixed(1)} ms`;
      root.querySelector("#ana-tokens").textContent = Number(s.total_tokens || 0).toLocaleString("vi-VN");
      root.querySelector("#ana-tokens-split").textContent = `In: ${Number(s.prompt_tokens || 0).toLocaleString()} • Out: ${Number(s.completion_tokens || 0).toLocaleString()}`;
      root.querySelector("#ana-dlp").textContent = Number(s.dlp_violations_count || 0).toLocaleString("vi-VN");
      root.querySelector("#ana-blocked").textContent = `Đã chặn: ${s.blocked_requests || 0} • PII hits: ${s.pii_events || 0}`;
      root.querySelector("#ana-roi-vnd").textContent = `${Number(s.estimated_cloud_savings_vnd || 0).toLocaleString("vi-VN")} ₫`;
      root.querySelector("#ana-roi-usd").textContent = `≈ $${Number(s.estimated_cloud_savings_usd || 0).toFixed(4)} USD (so với API Cloud)`;

      const alerts = r.quota_alerts || [];
      const alertHost = root.querySelector("#ent-ana-alerts");
      alertHost.innerHTML = alerts.length
        ? alerts
            .map(
              (a) => `<div class="ent-info-banner" style="margin-bottom:0.45rem;border-color:${a.severity === "critical" ? "rgba(239,68,68,.55)" : "rgba(245,158,11,.5)"};background:${a.severity === "critical" ? "rgba(239,68,68,.12)" : "rgba(245,158,11,.1)"};">
                <span>${a.severity === "critical" ? "🚨" : "⚠️"} Key <code>${esc(a.key_prefix)}</code> (${esc(a.department)}) đã dùng <strong>${esc(a.usage_pct)}%</strong> quota (${Number(a.used).toLocaleString()} / ${Number(a.quota).toLocaleString()} tokens)</span>
              </div>`
            )
            .join("")
        : "";

      const daily = r.daily || [];
      const maxTok = Math.max(1, ...daily.map((d) => Number(d.tokens || 0)));
      const chartEl = root.querySelector("#ent-ana-chart");
      chartEl.innerHTML = daily
        .map((d) => {
          const toks = Number(d.tokens || 0);
          const pct = toks > 0 ? Math.max(8, Math.round((toks / maxTok) * 100)) : 3;
          const lbl = String(d.day || "").slice(5);
          const tip = `${d.day}: ${d.requests} reqs, ${toks.toLocaleString()} tokens, ${d.pii_hits} PII, ${d.blocked} blocked`;
          return `<div class="ent-chart-col" title="${esc(tip)}">
            <span class="ent-chart-val">${toks > 999 ? `${(toks / 1000).toFixed(1)}k` : toks}</span>
            <div class="ent-chart-bar ${d.blocked > 0 ? "has-block" : ""}" style="height:${pct}%;"></div>
            <span class="ent-chart-lbl">${esc(lbl)}</span>
          </div>`;
        })
        .join("");

      const depts = r.by_department || [];
      root.querySelector("#ent-ana-dept-tbody").innerHTML = depts.length
        ? depts
            .map(
              (d) => `<tr>
                <td><strong>${esc(d.department)}</strong></td>
                <td>${Number(d.requests).toLocaleString()}</td>
                <td>${Number(d.tokens).toLocaleString()}</td>
                <td><span class="chip chip-warn">${d.pii_hits} PII</span> <span class="chip ${d.blocked ? "chip-danger" : "chip-ok"}">${d.blocked} chặn</span></td>
              </tr>`
            )
            .join("")
        : `<tr><td colspan="4"><div class="ent-empty" style="padding:1.25rem;"><div class="ent-empty-title">Chưa có lưu lượng Gateway</div><div class="ent-empty-sub">Tạo API Key và gọi <code>/api/v1/chat/completions</code> để xem thống kê theo phòng ban.</div></div></td></tr>`;

      const recent = r.recent_events || [];
      root.querySelector("#ent-ana-recent-tbody").innerHTML = recent.length
        ? recent
            .map(
              (e) => `<tr>
                <td style="white-space:nowrap;"><small style="color:var(--text-muted);">${esc(formatAuditTime(e.ts))}</small></td>
                <td><code>${esc(e.key_prefix)}</code><br/><small style="color:var(--text-muted);">${esc(e.department)}</small></td>
                <td>${esc(e.model)}${e.tenant_id ? `<br/><span class="chip chip-info">${esc(e.tenant_id)}</span>` : ""}</td>
                <td>${Number(e.total_tokens).toLocaleString()}</td>
                <td>${dlpActionChip(e.dlp_action)}</td>
              </tr>`
            )
            .join("")
        : `<tr><td colspan="5"><div class="ent-empty" style="padding:1.25rem;"><div class="ent-empty-title">Chưa có giao dịch gần đây</div></div></td></tr>`;
    } catch (_) {}
  };

  // ------------------------------------------------------------------
  // 3. Profile & Users RBAC
  // ------------------------------------------------------------------
  const loadProfile = async () => {
    const userEl = root.querySelector("#ent-prof-user");
    const roleEl = root.querySelector("#ent-prof-role");
    const timeEl = root.querySelector("#ent-prof-time");
    const avatarEl = root.querySelector("#ent-prof-avatar");
    if (!getEntToken()) {
      currentUsername = "";
      userEl.textContent = "Chưa đăng nhập";
      roleEl.className = "chip chip-warn";
      roleEl.textContent = "Unauthenticated";
      timeEl.textContent = "Vui lòng đăng nhập SSO";
      avatarEl.textContent = "?";
      return;
    }
    try {
      const r = await apiGet("/api/sso/me");
      const p = r.profile || {};
      currentUsername = p.username || "";
      currentRole = String(p.role || "viewer").toLowerCase();
      window.evoRole = currentRole;
      window.evoUser = currentUsername;
      userEl.textContent = currentUsername || "admin";
      roleEl.className = currentRole === "admin" ? "chip chip-ok" : "chip chip-info";
      roleEl.textContent = currentRole.toUpperCase();
      timeEl.textContent = p.authenticated_at ? `Đăng nhập lúc ${formatAuditTime(p.authenticated_at)}` : "Phiên hoạt động";
      avatarEl.textContent = initialsFrom(currentUsername);
      const accEmailInp = root.querySelector("#ent-acc-email");
      if (accEmailInp && !accEmailInp.value && currentUsername.includes("@")) {
        accEmailInp.value = currentUsername;
      }
      applyRoleVisibility();
    } catch (e) {
      userEl.textContent = "Token hết hạn";
      roleEl.className = "chip chip-danger";
      roleEl.textContent = "Expired";
      timeEl.textContent = e.message;
    }
  };

  const syncTenantMemberSelect = () => {
    const sel = root.querySelector("#ent-ten-member-select");
    if (!sel) return;
    const nonAdmins = cachedUsers.filter((u) => (u.vai_tro || u.role) !== "admin");
    const allOpts = cachedUsers.map((u) => {
      const uname = u.ten_dang_nhap || u.username || "";
      const role = u.vai_tro || u.role || "viewer";
      return `<option value="${esc(uname)}">${esc(uname)} (${esc(role)})</option>`;
    });
    sel.innerHTML = allOpts.length
      ? allOpts.join("")
      : `<option value="">Tạo thêm User ở tab User &amp; RBAC trước...</option>`;
    if (nonAdmins.length) {
      sel.value = nonAdmins[0].ten_dang_nhap || nonAdmins[0].username || "";
    }
  };

  const renderUsersRows = () => {
    const q = (root.querySelector("#usr-search")?.value || "").trim().toLowerCase();
    const rows = q
      ? cachedUsers.filter((u) => {
          const uname = (u.ten_dang_nhap || u.username || "").toLowerCase();
          const role = (u.vai_tro || u.role || "").toLowerCase();
          return uname.includes(q) || role.includes(q);
        })
      : cachedUsers;

    const tbody = root.querySelector("#ent-users-tbody");
    if (!rows.length) {
      tbody.innerHTML = `<tr><td colspan="3">
        <div class="ent-empty">
          <div class="ent-empty-icon">👥</div>
          <div class="ent-empty-title">Không tìm thấy tài khoản nào</div>
          <div class="ent-empty-sub">Tạo tài khoản developer hoặc viewer ở cột bên trái để chia sẻ quyền truy cập.</div>
        </div>
      </td></tr>`;
      return;
    }
    tbody.innerHTML = rows
      .map((u) => {
        const uname = u.ten_dang_nhap || u.username || "-";
        const role = u.vai_tro || u.role || "viewer";
        const isDisabled = Boolean(u.disabled || u.status === "locked");
        const isSelf = currentUsername && uname === currentUsername;
        const roleCls = role === "admin" ? "chip-warn" : role === "developer" ? "chip-info" : "chip-ok";
        const statusChip = isDisabled
          ? `<span class="chip chip-danger" style="margin-left:0.35rem;">🔒 Đã khóa</span>`
          : `<span class="chip chip-ok" style="margin-left:0.35rem;">● Hoạt động</span>`;

        const roleHtml = isSelf
          ? `<span class="chip ${roleCls}">${esc(role)}</span>`
          : `<select class="ent-inline-select sel-usr-role" data-u="${esc(uname)}" data-prev="${esc(role)}" title="Đổi vai trò RBAC">
              <option value="admin" ${role === "admin" ? "selected" : ""}>admin</option>
              <option value="developer" ${role === "developer" ? "selected" : ""}>developer</option>
              <option value="viewer" ${role === "viewer" ? "selected" : ""}>viewer</option>
            </select>`;

        const actionHtml = isSelf
          ? `<span class="chip chip-ok">● Đang đăng nhập</span>`
          : `<button type="button" class="btn btn-sm btn-outline btn-reset-pw-usr" data-u="${esc(uname)}" title="Reset mật khẩu cho nhân viên">🔑 MK</button>
             <button type="button" class="btn btn-sm ${isDisabled ? "btn-ok" : "btn-outline"} btn-lock-usr" data-u="${esc(uname)}" data-dis="${isDisabled ? "1" : "0"}" title="${isDisabled ? "Mở khóa tài khoản" : "Tạm khóa tài khoản"}">${isDisabled ? "🔓 Mở" : "🔒 Khóa"}</button>
             <button type="button" class="btn btn-sm btn-danger btn-del-usr" data-u="${esc(uname)}" title="Xóa vĩnh viễn">🗑️</button>`;
        return `<tr style="${isDisabled ? "opacity:0.65;" : ""}">
          <td>
            <div style="display:flex;align-items:center;gap:0.5rem;flex-wrap:wrap;">
              <span class="ent-avatar ent-avatar-sm">${esc(initialsFrom(uname))}</span>
              <code style="font-size:0.83rem;color:#f1f5f9;">${esc(uname)}</code>
              ${statusChip}
            </div>
          </td>
          <td>${roleHtml}</td>
          <td style="text-align:right;white-space:nowrap;">${actionHtml}</td>
        </tr>`;
      })
      .join("");

    tbody.querySelectorAll(".sel-usr-role").forEach((sel) => {
      sel.onchange = async () => {
        const u = sel.dataset.u;
        const nextRole = sel.value;
        const prevRole = sel.dataset.prev;
        try {
          await apiPut(`/api/enterprise/users/${encodeURIComponent(u)}/role`, { role: nextRole });
          toast(`Đã đổi vai trò '${u}' sang '${nextRole}'!`, "ok");
          await Promise.all([loadUsers(), loadAudit()]);
        } catch (e) {
          sel.value = prevRole;
          toast(e.message, "error");
        }
      };
    });

    const openMaskedPasswordResetModal = (targetUser) =>
      new Promise((resolve) => {
        const backdrop = document.createElement("div");
        backdrop.className = "modal-backdrop";
        backdrop.innerHTML = `
          <div class="modal-card">
            <h3 style="margin-top:0;">🔑 Đặt lại mật khẩu</h3>
            <p class="subtitle">Nhập mật khẩu mới cho <strong>${esc(targetUser)}</strong> (tối thiểu 8 ký tự). Mật khẩu được che ký tự để đảm bảo an toàn.</p>
            <input type="password" id="tmp-reset-pw-in" autocomplete="new-password" placeholder="Mật khẩu mới (>= 8 ký tự)..." style="width:100%;margin-bottom:0.75rem;" />
            <div class="btn-row" style="justify-content:flex-end;">
              <button type="button" class="btn btn-sm btn-outline" id="tmp-reset-pw-cancel">Hủy</button>
              <button type="button" class="btn btn-sm btn-ok" id="tmp-reset-pw-ok">Xác nhận</button>
            </div>
          </div>
        `;
        document.body.appendChild(backdrop);
        const inp = backdrop.querySelector("#tmp-reset-pw-in");
        const done = (val) => {
          backdrop.remove();
          resolve(val);
        };
        backdrop.querySelector("#tmp-reset-pw-cancel").onclick = () => done(null);
        backdrop.querySelector("#tmp-reset-pw-ok").onclick = () => done(inp.value);
        inp.addEventListener("keydown", (ev) => {
          if (ev.key === "Enter") done(inp.value);
          if (ev.key === "Escape") done(null);
        });
        inp.focus();
      });

    tbody.querySelectorAll(".btn-reset-pw-usr").forEach((b) => {
      b.onclick = async () => {
        const u = b.dataset.u;
        const newPw = await openMaskedPasswordResetModal(u);
        if (newPw === null) return;
        if (newPw.length < 8) return toast("Mật khẩu mới phải có tối thiểu 8 ký tự!", "warn");
        try {
          await apiPost(`/api/enterprise/users/${encodeURIComponent(u)}/reset-password`, { new_password: newPw });
          toast(`Đã đặt lại mật khẩu cho '${u}' & thu hồi các phiên cũ!`, "ok");
          await loadAudit();
        } catch (e) {
          toast(e.message, "error");
        }
      };
    });

    tbody.querySelectorAll(".btn-lock-usr").forEach((b) => {
      b.onclick = async () => {
        const u = b.dataset.u;
        const curDis = b.dataset.dis === "1";
        const nextDis = !curDis;
        if (nextDis && !confirm(`Tạm khóa tài khoản '${u}' và thu hồi toàn bộ phiên đang đăng nhập?`)) return;
        try {
          await apiPut(`/api/enterprise/users/${encodeURIComponent(u)}/status`, {
            disabled: nextDis,
            reason: nextDis ? "Locked by Enterprise Admin" : "",
          });
          toast(nextDis ? `Đã tạm khóa '${u}'!` : `Đã mở khóa '${u}'!`, "ok");
          await Promise.all([loadUsers(), loadAudit()]);
        } catch (e) {
          toast(e.message, "error");
        }
      };
    });

    tbody.querySelectorAll(".btn-del-usr").forEach((b) => {
      b.onclick = async () => {
        if (!confirm(`Xác nhận xóa tài khoản '${b.dataset.u}' khỏi hệ thống Enterprise?`)) return;
        try {
          await apiDelete(`/api/enterprise/users/${encodeURIComponent(b.dataset.u)}`);
          toast(`Đã xóa user '${b.dataset.u}'`, "ok");
          await Promise.all([loadUsers(), loadLicenseAndSecurity(), loadAudit()]);
        } catch (e) {
          toast(e.message, "error");
        }
      };
    });
  };

  const loadUsers = async () => {
    if (currentRole !== "admin") {
      root.querySelector("#ent-users-tbody").innerHTML = `<tr><td colspan="3">${renderPermissionGate("Khu vực Quản trị viên (Admin)", "Chỉ tài khoản vai trò Admin mới có quyền xem và quản lý danh sách tài khoản hệ thống.")}</td></tr>`;
      return;
    }
    try {
      const r = await apiGet("/api/enterprise/users");
      cachedUsers = r.users || [];
      const tabCnt = root.querySelector("#ent-tab-users-cnt");
      if (tabCnt) tabCnt.textContent = `(${cachedUsers.length})`;
      const seatChip = root.querySelector("#ent-users-seat-chip");
      if (seatChip) seatChip.textContent = `${cachedUsers.length} / ${maxUsersLimit} seats`;
      renderUsersRows();
      syncTenantMemberSelect();
    } catch (e) {
      root.querySelector("#ent-users-tbody").innerHTML = `<tr><td colspan="3">${renderPermissionGate("Không thể tải danh sách tài khoản", e.message)}</td></tr>`;
    }
  };

  // ------------------------------------------------------------------
  // 4. API Keys
  // ------------------------------------------------------------------
  const renderKeysRows = () => {
    const q = (root.querySelector("#ent-keys-search")?.value || "").trim().toLowerCase();
    const rows = q
      ? cachedKeys.filter(([keyId, info]) => {
          return (
            keyId.toLowerCase().includes(q) ||
            String(info.key_prefix || "").toLowerCase().includes(q) ||
            String(info.department || "").toLowerCase().includes(q) ||
            String(info.tenant_id || "").toLowerCase().includes(q)
          );
        })
      : cachedKeys;

    const tbody = root.querySelector("#ent-keys-tbody");
    if (!rows.length) {
      tbody.innerHTML = `<tr><td colspan="4">
        <div class="ent-empty">
          <div class="ent-empty-icon">🔑</div>
          <div class="ent-empty-title">${cachedKeys.length ? "Không có API Key nào khớp bộ lọc" : "Chưa có API Key nào"}</div>
          <div class="ent-empty-sub">Tạo API Key mới ở bên trái để kết nối ứng dụng qua <code>/api/v1/chat/completions</code>.</div>
        </div>
      </td></tr>`;
      return;
    }

    tbody.innerHTML = rows
      .map(([keyId, info]) => {
        const used = Number(info.used ?? 0);
        const quota = Math.max(1, Number(info.quota ?? 0));
        const pct = Math.min(100, Math.round((used / quota) * 100));
        const fillCls = pct >= 90 ? "danger" : pct >= 70 ? "warn" : "";
        const displayKey = info.key_prefix || `${keyId.slice(0, 14)}...`;
        const isActive = info.active !== false;
        const expRaw = info.expires_at || "";
        const isExpired = expRaw ? new Date(expRaw).getTime() < Date.now() : false;
        const expTag = expRaw
          ? `<span class="chip ${isExpired ? "chip-danger" : "chip-warn"}" style="margin-top:0.2rem;">${isExpired ? "⚠️ Hết hạn" : "⏳ Hạn"}: ${esc(formatShortDate(expRaw))}</span>`
          : `<span class="subtitle" style="font-size:0.71rem;">Không giới hạn ngày</span>`;
        const pauseTag = !isActive ? ` <span class="chip chip-danger">⏸️ Tạm dừng</span>` : "";
        return `<tr style="${!isActive || isExpired ? "opacity:0.7;" : ""}">
          <td>
            <code style="color:#e2e8f0;">${esc(displayKey)}</code>${pauseTag}
            <div class="subtitle" style="font-size:0.71rem;">sha256: ${esc(keyId.slice(0, 12))}…</div>
            <div>${expTag}</div>
          </td>
          <td>
            <div style="font-weight:600;">${esc(info.department || "General")}</div>
            ${info.tenant_id ? `<span class="chip chip-info" style="margin-top:0.2rem;">${esc(info.tenant_id)}</span>` : `<span class="subtitle" style="font-size:0.72rem;">Global-only</span>`}
          </td>
          <td class="quota-cell">
            <div style="font-size:0.79rem;">${used.toLocaleString()} / ${Number(info.quota ?? 0).toLocaleString()}</div>
            <div class="quota-track"><div class="quota-fill ${fillCls}" style="width:${pct}%;"></div></div>
          </td>
          <td style="text-align:right;white-space:nowrap;">
            <button type="button" class="btn btn-outline btn-icon-sq btn-edit-k" data-k="${esc(keyId)}" data-quota="${esc(info.quota ?? 0)}" data-exp="${esc(expRaw ? String(expRaw).slice(0, 10) : "")}" title="Sửa Quota & Hạn dùng">✏️</button>
            <button type="button" class="btn btn-outline btn-icon-sq btn-rst-k" data-k="${esc(keyId)}" title="Reset bộ đếm Token đã dùng về 0">🔄</button>
            <button type="button" class="btn btn-outline btn-icon-sq btn-tog-k" data-k="${esc(keyId)}" data-act="${isActive ? "1" : "0"}" title="${isActive ? "Tạm dừng Key" : "Kích hoạt lại Key"}">${isActive ? "⏸️" : "▶️"}</button>
            <button type="button" class="btn btn-outline btn-icon-sq btn-copy-k" data-k="${esc(keyId)}" title="Copy SHA-256 Key ID">📋</button>
            <button type="button" class="btn btn-danger btn-icon-sq btn-rev-k" data-k="${esc(keyId)}" title="Thu hồi API Key">🗑️</button>
          </td>
        </tr>`;
      })
      .join("");

    tbody.querySelectorAll(".btn-edit-k").forEach((b) => {
      b.onclick = async () => {
        const newQStr = prompt("Nhập hạn mức Token Quota mới:", b.dataset.quota || "500000");
        if (newQStr === null) return;
        const newQ = Number(newQStr);
        if (!Number.isFinite(newQ) || newQ <= 0) return toast("Quota phải là số nguyên dương!", "warn");
        const newExp = prompt("Ngày hết hạn (YYYY-MM-DD, để trống để bỏ giới hạn hạn dùng):", b.dataset.exp || "");
        if (newExp === null) return;
        const body = { quota: Math.round(newQ) };
        if (newExp.trim()) body.expires_at = newExp.trim();
        else body.clear_expires = true;
        try {
          await apiPut(`/api/gateway/keys/${encodeURIComponent(b.dataset.k)}`, body);
          toast("Đã cập nhật Quota / Hạn dùng cho API Key!", "ok");
          await Promise.all([loadKeys(), loadAnalytics(), loadAudit()]);
        } catch (e) {
          toast(e.message, "error");
        }
      };
    });
    tbody.querySelectorAll(".btn-rst-k").forEach((b) => {
      b.onclick = async () => {
        if (!confirm("Đặt lại bộ đếm Token đã dùng (used) của API Key này về 0?")) return;
        try {
          await apiPut(`/api/gateway/keys/${encodeURIComponent(b.dataset.k)}`, { reset_used: true });
          toast("Đã reset Token đã dùng về 0!", "ok");
          await Promise.all([loadKeys(), loadAnalytics(), loadAudit()]);
        } catch (e) {
          toast(e.message, "error");
        }
      };
    });
    tbody.querySelectorAll(".btn-tog-k").forEach((b) => {
      b.onclick = async () => {
        const curAct = b.dataset.act === "1";
        try {
          await apiPut(`/api/gateway/keys/${encodeURIComponent(b.dataset.k)}`, { active: !curAct });
          toast(curAct ? "Đã tạm dừng API Key!" : "Đã mở lại API Key!", "ok");
          await Promise.all([loadKeys(), loadAudit()]);
        } catch (e) {
          toast(e.message, "error");
        }
      };
    });
    tbody.querySelectorAll(".btn-copy-k").forEach((b) => {
      b.onclick = () => copyText(b.dataset.k, "Key Hash ID");
    });
    tbody.querySelectorAll(".btn-rev-k").forEach((b) => {
      b.onclick = async () => {
        if (!confirm("Xác nhận thu hồi vĩnh viễn API Key này?")) return;
        try {
          await apiDelete(`/api/gateway/keys/${encodeURIComponent(b.dataset.k)}`);
          toast("Đã thu hồi API Key!", "ok");
          await Promise.all([loadKeys(), loadLicenseAndSecurity(), loadAnalytics(), loadAudit()]);
        } catch (e) {
          toast(e.message, "error");
        }
      };
    });
  };

  const loadKeys = async () => {
    if (currentRole !== "admin") {
      root.querySelector("#ent-keys-tbody").innerHTML = `<tr><td colspan="4">${renderPermissionGate("Khu vực Quản trị viên (Admin)", "Chỉ tài khoản vai trò Admin mới có quyền cấp phát và quản lý API Keys Doanh nghiệp.")}</td></tr>`;
      return;
    }
    try {
      const keysObj = await apiGet("/api/gateway/keys");
      cachedKeys = Object.entries(keysObj || {});
      const tabCnt = root.querySelector("#ent-tab-keys-cnt");
      if (tabCnt) tabCnt.textContent = `(${cachedKeys.length})`;
      renderKeysRows();
    } catch (e) {
      root.querySelector("#ent-keys-tbody").innerHTML = `<tr><td colspan="4">${renderPermissionGate("Không thể tải danh sách API Keys", e.message)}</td></tr>`;
    }
  };

  const loadGatewayRouter = async () => {
    if (currentRole !== "admin") return;
    try {
      const r = await apiGet("/api/enterprise/gateway/router");
      const rt = r.router || {};
      const modeSel = root.querySelector("#ent-rt-mode");
      if (modeSel) modeSel.value = rt.mode || "studio_local";
      const modelInp = root.querySelector("#ent-rt-model");
      if (modelInp) modelInp.value = rt.model || "micro-core-edge";
      const urlInp = root.querySelector("#ent-rt-url");
      if (urlInp) urlInp.value = rt.base_url || "";
      const sysInp = root.querySelector("#ent-rt-sysprompt");
      if (sysInp) sysInp.value = rt.default_system_prompt || "";
      const maskChk = root.querySelector("#ent-rt-enforce-mask");
      if (maskChk) maskChk.checked = rt.enforce_mask_upstream !== false;
      const fbChk = root.querySelector("#ent-rt-fallback");
      if (fbChk) fbChk.checked = rt.fallback_to_local !== false;
      const cacheChk = root.querySelector("#ent-rt-cache");
      if (cacheChk) cacheChk.checked = Boolean(rt.semantic_cache_enabled);
      const keyInp = root.querySelector("#ent-rt-key");
      if (keyInp) {
        keyInp.value = "";
        keyInp.placeholder = rt.has_api_key
          ? `Đã lưu (${rt.api_key_masked || "****"}) — để trống để giữ nguyên`
          : "Chỉ cần cho Cloud / vLLM có auth...";
      }
      const chip = root.querySelector("#ent-router-status-chip");
      if (chip) {
        const isUp = rt.mode && rt.mode !== "studio_local";
        chip.className = `chip ${isUp ? "chip-ok" : "chip-info"}`;
        chip.textContent = isUp
          ? `Proxy: ${rt.mode} (${rt.model || "auto"})`
          : `Local Air-Gapped (${rt.model || "micro-core-edge"})`;
      }
    } catch (_) {}
  };

  // ------------------------------------------------------------------
  // 5. Multi-Tenant Real Management (Members + File Upload + RAG) & Audit
  // ------------------------------------------------------------------
  const loadTenantDetails = async (tid, nameLabel = "") => {
    if (!tid) return;
    selectedTenantId = tid;
    const box = root.querySelector("#ent-ten-detail-box");
    box.style.display = "block";
    root.querySelector("#ent-ten-sel-title").textContent = nameLabel ? `Quản lý Tenant: ${nameLabel}` : `Quản lý Tenant`;
    root.querySelector("#ent-ten-sel-id").textContent = tid;
    const ragInp = root.querySelector("#ten-rag-id");
    if (ragInp) ragInp.value = tid;

    root.querySelectorAll("#ent-tenant-list .ent-tenant-item").forEach((el) => {
      el.classList.toggle("selected", el.dataset.tid === tid);
    });

    try {
      let members = [];
      let st = {};
      if (currentRole === "admin") {
        const r = await apiGet(`/api/enterprise/tenants/${encodeURIComponent(tid)}/members`);
        members = r.members || [];
        st = r.stats || {};
      } else {
        st = await apiGet(`/api/enterprise/tenants/${encodeURIComponent(tid)}/rag/stats`);
      }
      const chunksCount = st.total_chunks ?? st.chunks ?? st.documents?.length ?? 0;
      const files = st.files || [];
      root.querySelector("#ent-ten-sel-stats").textContent = `${chunksCount} chunks • ${files.length} tệp`;

      const chipWrap = root.querySelector("#ent-ten-members-chips");
      if (currentRole === "admin") {
        chipWrap.innerHTML = members.length
          ? members
              .map(
                (m) => `<span class="ent-member-chip">👤 ${esc(m.username)} <button type="button" class="btn-rm-ten-mem" data-u="${esc(m.username)}" title="Thu hồi quyền Tenant">✕</button></span>`
              )
              .join("")
          : `<span class="subtitle">Chưa gán nhân viên nào (hiện chỉ tài khoản Admin truy cập được Tenant này).</span>`;

        chipWrap.querySelectorAll(".btn-rm-ten-mem").forEach((btn) => {
          btn.onclick = async () => {
            try {
              await apiDelete(`/api/enterprise/tenants/${encodeURIComponent(tid)}/members/${encodeURIComponent(btn.dataset.u)}`);
              toast(`Đã thu hồi quyền Tenant '${tid}' của '${btn.dataset.u}'.`, "info");
              await Promise.all([loadTenantDetails(tid, nameLabel), loadAudit()]);
            } catch (e) {
              toast(e.message, "error");
            }
          };
        });
      }

      const canDeleteDoc = currentRole !== "viewer";
      const filesWrap = root.querySelector("#ent-ten-files-list");
      const docsList = (st.documents && st.documents.length)
        ? st.documents
        : files.map((f) => ({ doc_id: f.filename, chunks: "-", format: (f.filename.split(".").pop() || "file"), size_bytes: f.size_bytes }));
      if (docsList.length) {
        filesWrap.innerHTML = `<div class="ent-ten-docs-list">${docsList
          .map(
            (d) => `<div class="ent-ten-doc-row">
              <div style="min-width:0;display:flex;align-items:center;gap:0.4rem;flex-wrap:wrap;">
                <span>📄</span>
                <code style="font-size:0.78rem;color:#e2e8f0;">${esc(d.doc_id)}</code>
                <span class="chip chip-info">${esc(String(d.format || "text").toUpperCase())}</span>
                ${d.ocr_used ? `<span class="chip chip-warn">OCR</span>` : ""}
                <small style="color:var(--text-muted);">${esc(d.chunks)} chunks</small>
              </div>
              ${canDeleteDoc ? `<button type="button" class="btn btn-sm btn-danger btn-del-ten-doc" data-doc="${esc(d.doc_id)}" title="Xóa tài liệu khỏi Tenant .vaidb">🗑️</button>` : ""}
            </div>`
          )
          .join("")}</div>`;
        filesWrap.querySelectorAll(".btn-del-ten-doc").forEach((btn) => {
          btn.onclick = async () => {
            const docId = btn.dataset.doc;
            if (!confirm(`Xóa tài liệu '${docId}' khỏi kho .vaidb của Tenant '${tid}'?`)) return;
            try {
              const dr = await apiDelete(`/api/enterprise/tenants/${encodeURIComponent(tid)}/rag/documents/${encodeURIComponent(docId)}`);
              toast(`Đã xóa '${docId}' (${dr.deleted_chunks || 0} chunks)!`, "ok");
              await Promise.all([loadTenantDetails(tid, nameLabel), currentRole === "admin" ? loadAudit() : Promise.resolve()]);
            } catch (e) {
              toast(e.message, "error");
            }
          };
        });
      } else {
        filesWrap.innerHTML = `<div class="subtitle">Chưa có tài liệu nào trong kho .vaidb của Tenant này.</div>`;
      }
    } catch (e) {
      root.querySelector("#ent-ten-files-list").innerHTML = renderPermissionGate("Không thể tải chi tiết Tenant", e.message);
    }
  };

  const loadTenants = async () => {
    const listWrap = root.querySelector("#ent-tenant-list");
    try {
      const r = await apiGet("/api/enterprise/tenants");
      const tenants = r.tenants || [];
      const kpiTen = root.querySelector("#ent-kpi-tenants");
      if (kpiTen) kpiTen.textContent = `${tenants.length} / ${maxTenantsLimit} tenants`;

      if (!tenants.length) {
        listWrap.innerHTML = `
          <div class="ent-empty" style="padding:1.35rem 1rem;border:1px dashed var(--border);border-radius:10px;">
            <div class="ent-empty-icon">🏢</div>
            <div class="ent-empty-title">Chưa có Tenant nào được tạo</div>
            <div class="ent-empty-sub">Mỗi Tenant sở hữu kho tri thức <code>.vaidb</code> riêng và danh sách nhân viên được phép truy cập cô lập hoàn toàn.</div>
          </div>
        `;
        root.querySelector("#ent-ten-detail-box").style.display = "none";
        return;
      }

      listWrap.innerHTML = tenants
        .map((t) => {
          const tid = t.ma || t.id || t.tenant_id || "-";
          const name = t.ten || t.name || tid;
          const tier = t.goi_dich_vu || t.tier || "enterprise";
          return `<div class="ent-tenant-item ${tid === selectedTenantId ? "selected" : ""}" data-tid="${esc(tid)}">
            <div style="min-width:0;">
              <div style="font-weight:700;font-size:0.86rem;color:#fff;">${esc(name)}</div>
              <div style="display:flex;gap:0.45rem;align-items:center;margin-top:0.2rem;">
                <code style="font-size:0.76rem;color:#93c5fd;">${esc(tid)}</code>
                <span class="chip chip-info">${esc(tier)}</span>
              </div>
            </div>
            <button type="button" class="btn btn-sm btn-outline btn-pick-ten" data-tid="${esc(tid)}" data-name="${esc(name)}">⚙️ Quản lý &amp; Upload</button>
          </div>`;
        })
        .join("");

      listWrap.querySelectorAll(".btn-pick-ten").forEach((b) => {
        b.onclick = () => loadTenantDetails(b.dataset.tid, b.dataset.name);
      });

      if (!selectedTenantId && tenants.length > 0) {
        const first = tenants[0];
        const firstId = first.ma || first.id || first.tenant_id;
        if (firstId) await loadTenantDetails(firstId, first.ten || first.name || firstId);
      } else if (selectedTenantId) {
        const match = tenants.find((t) => (t.ma || t.id || t.tenant_id) === selectedTenantId);
        if (match) await loadTenantDetails(selectedTenantId, match.ten || match.name || selectedTenantId);
      }
    } catch (e) {
      listWrap.innerHTML = `<div class="subtitle" style="color:#f87171;">Lỗi tải Tenants: ${esc(e.message)}</div>`;
    }
  };

  const renderAuditRows = () => {
    const q = (root.querySelector("#ent-audit-search")?.value || "").trim().toLowerCase();
    const rows = q
      ? cachedAudits.filter((lg) => {
          const ev = String(lg.hanh_dong || lg.event || lg.loai || "").toLowerCase();
          const usr = String(lg.nguoi_dung || lg.user || "").toLowerCase();
          const desc = String(lg.mo_ta || lg.detail || "").toLowerCase();
          return ev.includes(q) || usr.includes(q) || desc.includes(q);
        })
      : cachedAudits;

    const tbody = root.querySelector("#ent-audit-tbody");
    if (!rows.length) {
      tbody.innerHTML = `<tr><td colspan="4">
        <div class="ent-empty">
          <div class="ent-empty-icon">📜</div>
          <div class="ent-empty-title">Chưa có bản ghi kiểm toán nào</div>
          <div class="ent-empty-sub">Mọi thao tác đăng nhập, cấp API Key, cấu hình DLP và quản trị RBAC sẽ được ghi tự động (mới nhất ở trên cùng).</div>
        </div>
      </td></tr>`;
      return;
    }
    tbody.innerHTML = rows
      .map((lg) => {
        const ts = formatAuditTime(lg.thoi_gian || lg.timestamp);
        const ev = lg.hanh_dong || lg.event || lg.loai || "-";
        const usr = lg.nguoi_dung || lg.user || "-";
        const desc = lg.mo_ta || lg.detail || "";
        return `<tr>
          <td style="white-space:nowrap;"><small style="color:var(--text-muted);">${esc(ts)}</small></td>
          <td style="white-space:nowrap;"><span class="chip ${auditEventClass(ev)}">${esc(ev)}</span></td>
          <td style="white-space:nowrap;"><code style="font-size:0.78rem;">${esc(usr)}</code></td>
          <td style="font-size:0.79rem;color:#cbd5e1;">${esc(String(desc).slice(0, 150))}</td>
        </tr>`;
      })
      .join("");
  };

  const loadAudit = async () => {
    if (currentRole !== "admin") return;
    try {
      // Backend already returns strictly newest-first!
      const r = await apiGet("/api/enterprise/audit?limit=120");
      cachedAudits = r.logs || [];
      renderAuditRows();
    } catch (_) {}
  };

  // ------------------------------------------------------------------
  // 6. Custom DLP Policy Engine & Violations
  // ------------------------------------------------------------------
  const renderDlpRules = (rules) => {
    const host = root.querySelector("#dlp-rules-list");
    if (!rules || !rules.length) {
      host.innerHTML = `<div class="subtitle" style="padding:0.45rem 0;">Chưa có luật tùy chỉnh nào. Thêm từ khóa/Regex bí mật công ty ở trên để áp dụng lên Gateway &amp; Tenant RAG.</div>`;
      return;
    }
    host.innerHTML = rules
      .map(
        (rl) => `<div class="ent-rule-row">
          <div style="min-width:0;">
            <div style="display:flex;align-items:center;gap:0.45rem;flex-wrap:wrap;">
              <strong>${esc(rl.name)}</strong>
              ${dlpActionChip(rl.action)}
              ${rl.is_regex ? `<span class="chip chip-info">Regex</span>` : `<span class="chip chip-outline" style="border:1px solid var(--border);color:var(--text-muted);">Từ khóa</span>`}
            </div>
            <div class="subtitle" style="margin-top:0.2rem;">Mẫu: <code>${esc(rl.pattern)}</code> → <code>${esc(rl.replacement || "<CONFIDENTIAL>")}</code></div>
          </div>
          <button type="button" class="btn btn-danger btn-icon-sq btn-del-dlp-rule" data-id="${esc(rl.id)}" title="Xóa luật DLP">🗑️</button>
        </div>`
      )
      .join("");

    host.querySelectorAll(".btn-del-dlp-rule").forEach((b) => {
      b.onclick = async () => {
        try {
          const r = await apiDelete(`/api/enterprise/dlp/rules/${encodeURIComponent(b.dataset.id)}`);
          renderDlpRules((r.policy && r.policy.custom_rules) || []);
          toast("Đã xóa luật DLP tùy chỉnh!", "info");
          await loadAudit();
        } catch (e) {
          toast(e.message, "error");
        }
      };
    });
  };

  const loadDlpPolicyAndViolations = async () => {
    if (currentRole !== "admin") return;
    try {
      const [polRes, violRes] = await Promise.all([
        apiGet("/api/enterprise/dlp/policy"),
        apiGet("/api/enterprise/dlp/violations?limit=80"),
      ]);
      const p = polRes.policy || {};
      const cats = p.builtin_categories || {};
      root.querySelector("#dlp-enabled").checked = p.enabled !== false;
      root.querySelector("#dlp-default-action").value = p.default_action || "mask";
      root.querySelector("#dlp-apply-gw").checked = p.apply_to_gateway !== false;
      root.querySelector("#dlp-apply-rag").checked = p.apply_to_tenant_rag !== false;
      root.querySelector("#dlp-cat-cccd").checked = cats.cccd_bank_secrets !== false;
      root.querySelector("#dlp-cat-phone").checked = cats.phone !== false;
      root.querySelector("#dlp-cat-email").checked = cats.email !== false;
      root.querySelector("#dlp-cat-ip").checked = cats.ip_address !== false;
      root.querySelector("#dlp-cat-person").checked = cats.person_name !== false;
      const chip = root.querySelector("#dlp-status-chip");
      if (chip) {
        chip.className = `chip ${p.enabled !== false ? "chip-ok" : "chip-warn"}`;
        chip.textContent = p.enabled !== false ? `Đang bật (${String(p.default_action || "mask").toUpperCase()})` : "Đang tắt";
      }
      renderDlpRules(p.custom_rules || []);

      const viols = violRes.violations || [];
      const vBody = root.querySelector("#dlp-violations-tbody");
      vBody.innerHTML = viols.length
        ? viols
            .map((v) => {
              const rulesTxt = (v.matched_rules || []).map((mr) => `${mr.name}(${mr.count || 1})`).join(", ") || "-";
              return `<tr>
                <td style="white-space:nowrap;"><small style="color:var(--text-muted);">${esc(formatAuditTime(v.created_at || v.ts))}</small></td>
                <td><span class="chip chip-info">${esc(v.channel)}</span><br/><small style="color:var(--text-muted);">${esc(v.actor)}</small></td>
                <td>${dlpActionChip(v.action)}</td>
                <td><div style="font-weight:600;font-size:0.77rem;">${esc(rulesTxt)}</div><div class="subtitle" style="font-size:0.74rem;">${esc(String(v.redacted_snippet || "").slice(0, 120))}</div></td>
              </tr>`;
            })
            .join("")
        : `<tr><td colspan="4"><div class="ent-empty" style="padding:1.25rem;"><div class="ent-empty-title">Chưa ghi nhận vi phạm DLP nào</div><div class="ent-empty-sub">Mọi cảnh báo/che giấu/chặn từ Gateway và Tenant RAG sẽ hiển thị tại đây.</div></div></td></tr>`;
    } catch (_) {}
  };

  // ------------------------------------------------------------------
  // Event Bindings
  // ------------------------------------------------------------------
  root.querySelector("#usr-search").oninput = renderUsersRows;
  root.querySelector("#ent-keys-search").oninput = renderKeysRows;
  root.querySelector("#ent-audit-search").oninput = renderAuditRows;
  root.querySelector("#ent-ana-days").onchange = loadAnalytics;
  root.querySelector("#btn-ent-ana-refresh").onclick = loadAnalytics;
  root.querySelector("#btn-copy-studio-login-url").onclick = () => {
    copyText(shareBaseUrl, "Link đăng nhập Studio cho nhân viên");
    if (/^https?:\/\/(localhost|127\.0\.0\.1)\b/i.test(shareBaseUrl)) {
      toast("⚠️ Đang dùng localhost — hãy gắn Tên miền HTTPS ở tab Bản quyền & Bảo mật để máy khác mở được!", "warn");
    }
  };
  root.querySelector("#btn-ent-net-copy-lan").onclick = () => {
    if (!detectedLanUrl) return toast("Chưa phát hiện địa chỉ IP mạng LAN nội bộ.", "warn");
    copyText(detectedLanUrl, "Địa chỉ mạng nội bộ (LAN)");
  };
  root.querySelector("#btn-ent-net-save").onclick = async () => {
    const val = root.querySelector("#ent-net-public-url").value.trim();
    try {
      const r = await apiPut("/api/enterprise/network-url", { public_url: val });
      applyNetworkInfo(r);
      toast(
        val ? `✅ Đã lưu địa chỉ công khai: ${r.effective_share_url}` : `✅ Đã chuyển về tự động nhận diện LAN (${r.effective_share_url})`,
        "ok"
      );
      await loadAudit();
    } catch (e) {
      toast(`Lưu địa chỉ thất bại: ${e.message}`, "error");
    }
  };
  root.querySelector("#btn-ent-net-clear").onclick = async () => {
    try {
      const r = await apiPut("/api/enterprise/network-url", { public_url: "" });
      root.querySelector("#ent-net-public-url").value = "";
      applyNetworkInfo(r);
      toast(`Đã quay lại tự động nhận diện mạng LAN (${r.effective_share_url})`, "info");
      await loadAudit();
    } catch (e) {
      toast(e.message, "error");
    }
  };

  // License & CRL actions
  root.querySelector("#btn-ent-lic-refresh").onclick = loadLicenseAndSecurity;
  const switchOssBtn = root.querySelector("#btn-ent-switch-oss");
  if (switchOssBtn) {
    switchOssBtn.onclick = async () => {
      if (!confirm("Quay lại chế độ EvoNet-Studio Open-Source? Toàn bộ dữ liệu, models và .vaidb của bạn được giữ nguyên 100%.")) return;
      try {
        await apiPost("/api/enterprise/switch-to-oss", {});
        setEntToken("");
        toast("Đã chuyển về bản Open-Source miễn phí (dữ liệu được bảo toàn).", "info");
        window.evoEdition = "Open-Source";
        if (window.evoApp && window.evoApp.syncSession) await window.evoApp.syncSession();
        if (window.evoApp && window.evoApp.navigate) await window.evoApp.navigate("overview");
      } catch (e) {
        toast(`Không thể chuyển về Open-Source: ${e.message}`, "error");
      }
    };
  }
  root.querySelector("#btn-ent-acc-activate").onclick = async () => {
    const email = root.querySelector("#ent-acc-email").value.trim();
    const password = root.querySelector("#ent-acc-pass").value;
    const device_name = root.querySelector("#ent-acc-devname").value.trim();
    if (!email || !password) return toast("Vui lòng nhập Email & Mật khẩu tài khoản Portal.", "warn");
    try {
      const r = await apiPost("/api/enterprise/license/activate-account", { email, password, device_name });
      toast(`✅ Đã kích hoạt máy (${r.active_devices}/${r.max_devices} thiết bị)!`, "ok");
      root.querySelector("#ent-acc-pass").value = "";
      await Promise.all([loadLicenseAndSecurity(), loadAudit()]);
    } catch (e) {
      toast(`Kích hoạt thất bại: ${e.message}`, "error");
    }
  };
  root.querySelector("#btn-ent-acc-deactivate").onclick = async () => {
    const email = root.querySelector("#ent-acc-email").value.trim();
    const password = root.querySelector("#ent-acc-pass").value;
    if (!email || !password) return toast("Vui lòng nhập Email & Mật khẩu tài khoản Portal để xác nhận hủy kích hoạt.", "warn");
    if (!confirm("Xác nhận hủy kích hoạt máy chủ này? Slot thiết bị sẽ được giải phóng trên Portal để bạn chuyển sang máy mới.")) return;
    try {
      const r = await apiPost("/api/enterprise/license/deactivate-account", { email, password });
      toast(`🔓 Đã hủy kích hoạt máy này! Còn ${r.remaining_rebinds} lượt đổi máy.`, "ok");
      root.querySelector("#ent-acc-pass").value = "";
      await Promise.all([loadLicenseAndSecurity(), loadAudit()]);
    } catch (e) {
      toast(`Hủy kích hoạt thất bại: ${e.message}`, "error");
    }
  };
  root.querySelector("#btn-ent-sync-crl").onclick = async () => {
    try {
      const r = await apiPost("/api/enterprise/license/sync-crl", {});
      root.querySelector("#ent-lic-json").textContent = JSON.stringify(r, null, 2);
      toast(r.valid ? "Chứng chỉ hợp lệ sau khi đồng bộ CRL Portal!" : "⚠️ Chứng chỉ không hợp lệ hoặc đã bị thu hồi!", r.valid ? "ok" : "error");
      await loadAudit();
    } catch (e) {
      toast(e.message, "error");
    }
  };
  root.querySelector("#ent-lic-file").onchange = async (ev) => {
    const file = ev.target.files[0];
    if (!file) return;
    try {
      const content = await file.text();
      const r = await apiPost("/api/enterprise/license/upload", { license_content: content });
      toast(`Đã kích hoạt & hot-reload chứng thư cho ${r.license.company_name}!`, "ok");
      await Promise.all([loadLicenseAndSecurity(), loadAudit()]);
    } catch (e) {
      toast(`Từ chối license.key: ${e.message}`, "error");
    } finally {
      ev.target.value = "";
    }
  };

  // SSO session actions
  root.querySelector("#btn-ent-login").onclick = async () => {
    try {
      const totpVal = (root.querySelector("#ent-totp")?.value || "").trim();
      const r = await apiPost("/api/sso/login", {
        username: root.querySelector("#ent-user").value.trim(),
        password: root.querySelector("#ent-pass").value,
        set_cookie: true,
        ...(totpVal ? { totp_code: totpVal } : {}),
      });
      setEntToken(r.access_token);
      root.querySelector("#ent-pass").value = "";
      if (root.querySelector("#ent-totp")) root.querySelector("#ent-totp").value = "";
      root.querySelector("#ent-switch-user-box").open = false;
      toast(`Đăng nhập thành công: ${r.username} (${r.role})`, "ok");
      if (window.evoApp && window.evoApp.syncSession) await window.evoApp.syncSession();
      await loadAuthorizedEnterpriseData();
    } catch (e) {
      toast(`SSO Login thất bại: ${e.message}`, "error");
    }
  };

  // Phase P4: 2FA/TOTP Management & Cryptographic Self-Audit
  const refreshMfaStatus = async () => {
    const chip = root.querySelector("#ent-mfa-chip");
    if (!chip || !getEntToken()) return;
    try {
      const st = await apiGet("/api/sso/mfa/status");
      chip.className = `chip ${st.mfa_enabled ? "chip-ok" : "chip-warn"}`;
      chip.textContent = st.mfa_enabled
        ? `✅ 2FA Đang bật (${st.recovery_codes_remaining || 0} mã khôi phục)`
        : st.pending_setup
        ? "⏳ Chờ nhập mã 6 số để hoàn tất bật 2FA"
        : "⚠️ Chưa bật 2FA";
    } catch (_) {}
  };
  root.querySelector("#btn-mfa-setup").onclick = async () => {
    const out = root.querySelector("#ent-mfa-out");
    out.style.display = "block";
    try {
      const r = await apiPost("/api/sso/mfa/setup", {});
      out.textContent = `Secret Base32: ${r.secret}\nURI (QR): ${r.otpauth_uri}\nMã khôi phục 1 lần: ${(r.recovery_codes || []).join(", ")}\n\nNhập mã 6 số từ Google Authenticator vào ô trên rồi bấm 'Kích hoạt 2FA'.`;
      toast("Đã tạo khóa 2FA mới! Hãy nhập mã 6 số để kích hoạt.", "info");
      await refreshMfaStatus();
    } catch (e) {
      out.textContent = `Lỗi tạo 2FA: ${e.message}`;
      toast(e.message, "error");
    }
  };
  root.querySelector("#btn-mfa-verify").onclick = async () => {
    const code = (root.querySelector("#mfa-verify-code")?.value || "").trim();
    if (!code) return toast("Nhập mã 6 số từ ứng dụng Authenticator!", "warn");
    try {
      await apiPost("/api/sso/mfa/verify", { code });
      root.querySelector("#mfa-verify-code").value = "";
      toast("✅ Đã kích hoạt bảo mật 2 lớp (2FA TOTP)!", "ok");
      await Promise.all([refreshMfaStatus(), loadAudit()]);
    } catch (e) {
      toast(e.message, "error");
    }
  };
  root.querySelector("#btn-mfa-disable").onclick = async () => {
    const code = (root.querySelector("#mfa-verify-code")?.value || "").trim();
    if (!confirm("Xác nhận tắt 2FA TOTP cho tài khoản hiện tại?")) return;
    try {
      await apiPost("/api/sso/mfa/disable", { code: code || null });
      root.querySelector("#mfa-verify-code").value = "";
      toast("Đã tắt 2FA TOTP.", "info");
      await Promise.all([refreshMfaStatus(), loadAudit()]);
    } catch (e) {
      toast(e.message, "error");
    }
  };
  root.querySelector("#btn-ent-crypto-audit").onclick = async () => {
    const out = root.querySelector("#ent-crypto-audit-out");
    out.style.display = "block";
    out.textContent = "Đang chạy tự kiểm toán mật mã RFC 5114, AES-256-GCM Vault & HMAC Audit Chain...";
    try {
      const r = await apiGet("/api/enterprise/security/crypto-audit");
      out.textContent = JSON.stringify(r, null, 2);
      toast(
        r.all_passed
          ? "✅ Tự kiểm toán mật mã ĐẠT 100% (RFC 5114 + AES-256-GCM + HMAC Chain)!"
          : "⚠️ Phát hiện cảnh báo trong kiểm toán mật mã!",
        r.all_passed ? "ok" : "error"
      );
    } catch (e) {
      out.textContent = `Lỗi kiểm toán: ${e.message}`;
      toast(e.message, "error");
    }
  };
  root.querySelector("#btn-ent-me").onclick = async () => {
    await loadProfile();
    toast("Đã kiểm tra trạng thái phiên đăng nhập.", "info");
  };
  root.querySelector("#btn-ent-logout").onclick = async () => {
    try {
      if (getEntToken()) await apiPost("/api/sso/logout", {});
    } catch (_) {}
    setEntToken("");
    root.innerHTML = `<div class="loading-box">Đã đăng xuất khỏi phiên Enterprise...</div>`;
    if (window.evoBus) window.evoBus.emit("auth:changed", { authenticated: false });
    toast("Đã đăng xuất & thu hồi token phiên.", "info");
    if (window.evoApp && window.evoApp.syncSession) await window.evoApp.syncSession();
  };
  root.querySelector("#btn-ent-chpw").onclick = async () => {
    const old_password = root.querySelector("#ent-old-pw").value;
    const new_password = root.querySelector("#ent-new-pw").value;
    if (!old_password || new_password.length < 8) return toast("Vui lòng nhập mật khẩu hiện tại và mật khẩu mới (tối thiểu 8 ký tự).", "warn");
    try {
      const r = await apiPost("/api/sso/change-password", { old_password, new_password });
      setEntToken("");
      toast(`Đã đổi mật khẩu cho ${r.username}! Phiên cũ đã được thu hồi — vui lòng đăng nhập lại bằng mật khẩu mới.`, "ok");
      root.querySelector("#ent-old-pw").value = "";
      root.querySelector("#ent-new-pw").value = "";
      if (window.evoApp && window.evoApp.syncSession) await window.evoApp.syncSession();
    } catch (e) {
      toast(e.message, "error");
    }
  };

  // Users CRUD
  root.querySelector("#btn-usr-refresh").onclick = loadUsers;
  root.querySelector("#btn-usr-create").onclick = async () => {
    const username = root.querySelector("#usr-new-name").value.trim();
    const password = root.querySelector("#usr-new-pw").value;
    if (!username || password.length < 8) return toast("Vui lòng nhập tên đăng nhập và mật khẩu tối thiểu 8 ký tự.", "warn");
    try {
      const r = await apiPost("/api/enterprise/users", {
        username,
        password,
        role: root.querySelector("#usr-new-role").value,
      });
      toast(`Đã tạo user nội bộ '${r.username}' (${r.role})! Nhân viên đăng nhập trực tiếp tại ${shareBaseUrl}`, "ok");
      root.querySelector("#usr-new-name").value = "";
      root.querySelector("#usr-new-pw").value = "";
      await Promise.all([loadUsers(), loadLicenseAndSecurity(), loadAudit()]);
    } catch (e) {
      toast(e.message, "error");
    }
  };

  // Keys & Real Gateway Chat
  root.querySelector("#btn-ent-key-refresh").onclick = loadKeys;
  root.querySelector("#btn-copy-new-key").onclick = () => {
    if (lastCreatedRawKey) copyText(lastCreatedRawKey, "Enterprise API Key");
  };
  root.querySelector("#btn-ent-key-create").onclick = async () => {
    try {
      const tidInput = root.querySelector("#ent-key-tenant");
      const expInput = root.querySelector("#ent-key-expires");
      const r = await apiPost("/api/gateway/keys", {
        dept: root.querySelector("#ent-key-dept").value.trim() || "General",
        quota: Number(root.querySelector("#ent-key-quota").value),
        tenant_id: tidInput && tidInput.value.trim() ? tidInput.value.trim() : null,
        expires_at: expInput && expInput.value.trim() ? expInput.value.trim() : null,
      });
      lastCreatedRawKey = r.api_key || "";
      const revBox = root.querySelector("#ent-new-key-reveal");
      const revVal = root.querySelector("#ent-new-key-val");
      if (revBox && revVal && lastCreatedRawKey) {
        revVal.textContent = lastCreatedRawKey;
        revBox.style.display = "block";
      }
      root.querySelector("#ent-test-key").value = lastCreatedRawKey;
      root.querySelector("#ent-key-out").textContent = JSON.stringify(r, null, 2);
      toast("Đã tạo API Key SQLite Enterprise!", "ok");
      await Promise.all([loadKeys(), loadLicenseAndSecurity(), loadAnalytics(), loadAudit()]);
    } catch (e) {
      toast(e.message, "error");
    }
  };

  root.querySelector("#btn-ent-test-chat").onclick = async () => {
    const outEl = root.querySelector("#ent-key-out");
    const key = root.querySelector("#ent-test-key").value.trim();
    const tid = root.querySelector("#ent-test-tenant").value.trim() || null;
    const wantStream = Boolean(root.querySelector("#ent-test-stream")?.checked);
    const payload = {
      model: "evonet-enterprise-auto",
      messages: [{ role: "user", content: root.querySelector("#ent-test-prompt").value }],
      mask_pii: root.querySelector("#ent-test-pii").checked,
      stream: wantStream,
      tenant_id: tid,
    };
    try {
      if (wantStream) {
        outEl.textContent = "Đang kết nối OpenAI SSE Stream...\n";
        const res = await fetch("/api/v1/chat/completions", {
          method: "POST",
          headers: { "Content-Type": "application/json", "X-API-Key": key },
          body: JSON.stringify(payload),
        });
        if (!res.ok) {
          let detail = `HTTP ${res.status}`;
          try {
            const j = await res.json();
            detail = j.detail || j.error || JSON.stringify(j);
          } catch (_) {
            detail = await res.text();
          }
          throw new Error(detail);
        }
        const reader = res.body.getReader();
        const dec = new TextDecoder("utf-8");
        let buf = "";
        let assembled = "";
        let metaLine = "";
        while (true) {
          const { done, value } = await reader.read();
          if (done) break;
          buf += dec.decode(value, { stream: true });
          const lines = buf.split("\n");
          buf = lines.pop() || "";
          for (const rawLine of lines) {
            const line = rawLine.trim();
            if (!line.startsWith("data:")) continue;
            const dStr = line.slice(5).trim();
            if (!dStr || dStr === "[DONE]") continue;
            try {
              const obj = JSON.parse(dStr);
              const delta = obj.choices && obj.choices[0] && obj.choices[0].delta && obj.choices[0].delta.content;
              if (delta) {
                assembled += delta;
                outEl.textContent = assembled;
              }
              if (obj.usage) {
                metaLine = `\n\n[SSE Done • model=${obj.model} • route=${obj.routed_backend || "local"} • tokens=${obj.usage.total_tokens} • dlp=${obj.dlp_action || "allow"}]`;
              }
            } catch (_) {}
          }
        }
        outEl.textContent = assembled + metaLine;
        toast("OpenAI SSE Streaming thành công!", "ok");
        if (getEntToken()) await Promise.all([loadKeys(), loadAnalytics(), loadAudit(), loadDlpPolicyAndViolations()]);
        return;
      }

      const r = await apiPost("/api/v1/chat/completions", payload, { "X-API-Key": key });
      outEl.textContent = JSON.stringify(r, null, 2);
      toast(`Gateway thành công (-${r.usage.total_tokens} tokens, DLP: ${r.dlp_action || "allow"})!`, "ok");
      if (getEntToken()) await Promise.all([loadKeys(), loadAnalytics(), loadAudit(), loadDlpPolicyAndViolations()]);
    } catch (e) {
      outEl.textContent = `Gateway từ chối: ${e.message}`;
      toast(e.message, "error");
      if (getEntToken()) await Promise.all([loadAnalytics(), loadAudit(), loadDlpPolicyAndViolations()]);
    }
  };

  // AI Privacy Proxy / Upstream LLM Router bindings
  root.querySelector("#btn-ent-rt-save").onclick = async () => {
    try {
      const body = {
        mode: root.querySelector("#ent-rt-mode").value,
        model: root.querySelector("#ent-rt-model").value.trim() || "micro-core-edge",
        base_url: root.querySelector("#ent-rt-url").value.trim(),
        default_system_prompt: root.querySelector("#ent-rt-sysprompt").value.trim(),
        enforce_mask_upstream: root.querySelector("#ent-rt-enforce-mask").checked,
        fallback_to_local: root.querySelector("#ent-rt-fallback").checked,
        semantic_cache_enabled: Boolean(root.querySelector("#ent-rt-cache")?.checked),
      };
      const rawKey = root.querySelector("#ent-rt-key").value.trim();
      if (rawKey) body.api_key = rawKey;
      await apiPut("/api/enterprise/gateway/router", body);
      toast("✅ Đã lưu cấu hình Enterprise AI Privacy Proxy!", "ok");
      await Promise.all([loadGatewayRouter(), loadAudit()]);
    } catch (e) {
      toast(e.message, "error");
    }
  };
  root.querySelector("#btn-ent-finops-report").onclick = async () => {
    const out = root.querySelector("#ent-rt-out");
    out.style.display = "block";
    out.textContent = "Đang tải báo cáo FinOps & Semantic Cache...";
    try {
      const r = await apiGet("/api/enterprise/finops/report?days=30");
      out.textContent = JSON.stringify(r, null, 2);
      toast(`FinOps 30 ngày: $${Number(r.total_cost_usd || 0).toFixed(4)} • Cache hit ${r.cache_hit_rate_pct || 0}%`, "ok");
    } catch (e) {
      out.textContent = `Lỗi FinOps: ${e.message}`;
      toast(e.message, "error");
    }
  };
  root.querySelector("#btn-ent-finops-clear-cache").onclick = async () => {
    try {
      const r = await apiPost("/api/enterprise/finops/cache/clear", {});
      toast(`Đã xóa ${r.cleared_entries || 0} mục Semantic Cache!`, "info");
    } catch (e) {
      toast(e.message, "error");
    }
  };
  root.querySelector("#btn-finops-bud-save").onclick = async () => {
    const tid = (root.querySelector("#finops-bud-tid")?.value || "").trim();
    const usd = Number(root.querySelector("#finops-bud-usd")?.value || 0);
    const hard = Boolean(root.querySelector("#finops-bud-hard")?.checked);
    if (!tid) return toast("Nhập Tenant ID để đặt trần ngân sách!", "warn");
    try {
      const r = await apiPut(`/api/enterprise/finops/budgets/${encodeURIComponent(tid)}`, {
        monthly_limit_usd: usd,
        hard_block: hard,
      });
      toast(`✅ Đã đặt ngân sách ${tid}: $${r.monthly_limit_usd}/tháng (${r.hard_block ? "chặn cứng" : "cảnh báo"})!`, "ok");
      await loadAudit();
    } catch (e) {
      toast(e.message, "error");
    }
  };
  root.querySelector("#btn-ten-mem-add").onclick = async () => {
    const tid = selectedTenantId || (root.querySelector("#ten-rag-id")?.value || "").trim();
    const txt = (root.querySelector("#ten-mem-input")?.value || "").trim();
    if (!tid || !txt) return toast("Chọn Tenant và nhập nội dung bộ nhớ!", "warn");
    try {
      await apiPost(`/api/enterprise/tenants/${encodeURIComponent(tid)}/memory`, { content: txt });
      root.querySelector("#ten-mem-input").value = "";
      toast("💾 Đã lưu bộ nhớ tác tử cho Tenant!", "ok");
      root.querySelector("#btn-ten-graph-view").click();
    } catch (e) {
      toast(e.message, "error");
    }
  };
  root.querySelector("#btn-ten-graph-view").onclick = async () => {
    const tid = selectedTenantId || (root.querySelector("#ten-rag-id")?.value || "").trim();
    if (!tid) return toast("Hãy chọn một Tenant trước!", "warn");
    const out = root.querySelector("#ent-ten-graph-out");
    out.style.display = "block";
    out.textContent = "Đang tải GraphRAG & Bộ nhớ tác tử cô lập...";
    try {
      const [g, m] = await Promise.all([
        apiGet(`/api/enterprise/tenants/${encodeURIComponent(tid)}/graph?limit=40`),
        apiGet(`/api/enterprise/tenants/${encodeURIComponent(tid)}/memory?top_k=10`),
      ]);
      out.textContent = JSON.stringify({ graph: { nodes: g.node_count, edges: g.edge_count, sample_edges: (g.edges || []).slice(0, 8) }, memories: m.memories || [] }, null, 2);
    } catch (e) {
      out.textContent = `Lỗi: ${e.message}`;
      toast(e.message, "error");
    }
  };
  root.querySelector("#btn-ent-rt-discover").onclick = async () => {
    const out = root.querySelector("#ent-rt-out");
    out.style.display = "block";
    out.textContent = "Đang quét Ollama / LM Studio / vLLM trên máy cục bộ...";
    try {
      const r = await apiGet("/api/system/discover-runtimes");
      out.textContent = JSON.stringify(r, null, 2);
      const qc = r.recommended_quick_connect;
      if (qc) {
        root.querySelector("#ent-rt-mode").value = qc.gateway_mode;
        root.querySelector("#ent-rt-model").value = qc.model;
        root.querySelector("#ent-rt-url").value = qc.base_url;
        toast(`✅ Đã tự điền ${qc.runtime_name} (${qc.model}) — bấm Lưu cấu hình để áp dụng!`, "ok");
      } else {
        toast("Chưa thấy Ollama/LM Studio/vLLM đang chạy trên localhost.", "info");
      }
    } catch (e) {
      out.textContent = `Lỗi quét runtime: ${e.message}`;
      toast(e.message, "error");
    }
  };
  root.querySelector("#btn-ent-rt-test").onclick = async () => {
    const out = root.querySelector("#ent-rt-out");
    out.style.display = "block";
    out.textContent = "Đang kiểm tra kết nối Upstream LLM...";
    try {
      const r = await apiPost("/api/enterprise/gateway/router/test", {});
      out.textContent = JSON.stringify(r, null, 2);
      toast(r.ok ? `Kết nối Upstream thành công (${r.latency_ms} ms)!` : `Upstream lỗi: ${r.error}`, r.ok ? "ok" : "error");
    } catch (e) {
      out.textContent = `Lỗi kiểm tra: ${e.message}`;
      toast(e.message, "error");
    }
  };
  root.querySelector("#btn-ent-copy-py-sdk").onclick = () => {
    const keyHint = lastCreatedRawKey || "YOUR_EVONET_API_KEY";
    const snippet = `from openai import OpenAI\n\nclient = OpenAI(\n    base_url="${shareBaseUrl}/api/v1",\n    api_key="${keyHint}",\n)\n\nstream = client.chat.completions.create(\n    model="evonet-enterprise-auto",\n    messages=[\n        {"role": "system", "content": "Bạn là trợ lý nội bộ doanh nghiệp."},\n        {"role": "user", "content": "Tóm tắt chính sách bảo mật dữ liệu công ty."},\n    ],\n    stream=True,\n)\nfor chunk in stream:\n    print(chunk.choices[0].delta.content or "", end="", flush=True)\n`;
    copyText(snippet, "OpenAI Python SDK snippet");
  };
  root.querySelector("#btn-ent-copy-curl-sse").onclick = () => {
    const keyHint = lastCreatedRawKey || "YOUR_EVONET_API_KEY";
    const snippet = `curl -N "${shareBaseUrl}/api/v1/chat/completions" \\\n  -H "Content-Type: application/json" \\\n  -H "Authorization: Bearer ${keyHint}" \\\n  -d '{"model":"evonet-enterprise-auto","stream":true,"messages":[{"role":"user","content":"Xin chào EvoNet Enterprise!"}]}'`;
    copyText(snippet, "cURL Streaming snippet");
  };

  // Multi-Tenant CRUD, Members & File Upload
  root.querySelector("#btn-ent-ten-refresh").onclick = loadTenants;
  root.querySelector("#btn-ent-ten-create").onclick = async () => {
    const name = root.querySelector("#ent-ten-name").value.trim();
    if (!name) return toast("Nhập tên Tenant Workspace!", "error");
    try {
      const r = await apiPost("/api/enterprise/tenants", {
        name,
        tier: root.querySelector("#ent-ten-tier").value,
      });
      selectedTenantId = r.tenant_id;
      toast(`Đã tạo Tenant '${name}' (${r.tenant_id})`, "ok");
      root.querySelector("#ent-ten-name").value = "";
      await Promise.all([loadTenants(), loadAudit()]);
    } catch (e) {
      toast(e.message, "error");
    }
  };
  root.querySelector("#btn-ent-ten-delete").onclick = async () => {
    if (!selectedTenantId) return;
    if (!confirm(`Xác nhận xóa vĩnh viễn Tenant '${selectedTenantId}' cùng toàn bộ kho .vaidb cô lập của phòng ban này?`)) return;
    try {
      await apiDelete(`/api/enterprise/tenants/${encodeURIComponent(selectedTenantId)}`);
      toast(`Đã xóa Tenant '${selectedTenantId}'!`, "ok");
      selectedTenantId = "";
      root.querySelector("#ent-ten-detail-box").style.display = "none";
      await Promise.all([loadTenants(), loadAudit()]);
    } catch (e) {
      toast(e.message, "error");
    }
  };
  root.querySelector("#btn-ent-ten-add-member").onclick = async () => {
    const uname = root.querySelector("#ent-ten-member-select").value.trim();
    if (!selectedTenantId || !uname) return toast("Chọn Tenant và tài khoản cần gán quyền.", "warn");
    try {
      await apiPost(`/api/enterprise/tenants/${encodeURIComponent(selectedTenantId)}/members`, { username: uname });
      toast(`Đã gán '${uname}' vào Tenant '${selectedTenantId}'!`, "ok");
      await Promise.all([loadTenantDetails(selectedTenantId), loadAudit()]);
    } catch (e) {
      toast(e.message, "error");
    }
  };
  root.querySelector("#btn-ent-ten-upload").onclick = async () => {
    const fileInp = root.querySelector("#ent-ten-file-input");
    const file = fileInp && fileInp.files && fileInp.files[0];
    if (!selectedTenantId) return toast("Chọn 1 Tenant ở danh sách trên trước.", "warn");
    if (!file) return toast("Vui lòng chọn tệp tài liệu trước khi nạp.", "warn");
    const fd = new FormData();
    fd.append("file", file);
    fd.append("chunk_size", "300");
    try {
      const r = await apiUpload(`/api/enterprise/tenants/${encodeURIComponent(selectedTenantId)}/rag/upload`, fd);
      toast(`✅ Đã nạp tệp '${r.filename}' vào kho .vaidb Tenant '${selectedTenantId}' (DLP: ${r.dlp_action || "allow"})!`, "ok");
      fileInp.value = "";
      await Promise.all([loadTenantDetails(selectedTenantId), loadAudit(), loadDlpPolicyAndViolations()]);
    } catch (e) {
      toast(`Upload thất bại: ${e.message}`, "error");
    }
  };
  root.querySelector("#btn-ten-rag-ingest").onclick = async () => {
    const tid = root.querySelector("#ten-rag-id").value.trim();
    if (!tid) return toast("Vui lòng chọn hoặc nhập Tenant ID trước.", "warn");
    try {
      const r = await apiPost(`/api/enterprise/tenants/${encodeURIComponent(tid)}/rag/ingest`, {
        doc_id: root.querySelector("#ten-rag-doc").value.trim(),
        text: root.querySelector("#ten-rag-text").value,
      });
      root.querySelector("#ent-ten-out").textContent = JSON.stringify(r, null, 2);
      toast(`Đã nạp văn bản vào Tenant '${tid}' (DLP: ${r.dlp_action || "allow"})!`, "ok");
      await Promise.all([loadTenantDetails(tid), loadAudit(), loadDlpPolicyAndViolations()]);
    } catch (e) {
      toast(e.message, "error");
    }
  };
  root.querySelector("#btn-ten-rag-query").onclick = async () => {
    const tid = root.querySelector("#ten-rag-id").value.trim();
    if (!tid) return toast("Vui lòng chọn hoặc nhập Tenant ID trước.", "warn");
    try {
      const r = await apiPost(`/api/enterprise/tenants/${encodeURIComponent(tid)}/rag/query`, {
        question: root.querySelector("#ten-rag-q").value,
        top_k: 3,
      });
      root.querySelector("#ent-ten-out").textContent = JSON.stringify(r, null, 2);
    } catch (e) {
      toast(e.message, "error");
    }
  };

  // Audit Log Refresh & Export
  root.querySelector("#btn-ent-audit-refresh").onclick = loadAudit;
  const auditVerifyBtn = root.querySelector("#btn-ent-audit-verify");
  if (auditVerifyBtn) {
    auditVerifyBtn.onclick = async () => {
      try {
        const res = await apiGet("/api/enterprise/audit/verify");
        if (res.valid) {
          toast(`✅ Chuỗi kiểm toán SHA-256 toàn vẹn (${res.entries} bản ghi).`, "ok");
        } else {
          toast(`🚨 PHÁT HIỆN CAN THIỆP NHẬT KÝ tại dòng #${res.tampered_at_seq}: ${res.reason || ""}`, "error");
        }
      } catch (e) {
        toast(e.message, "error");
      }
    };
  }
  root.querySelector("#btn-ent-audit-csv").onclick = async () => {
    try {
      await downloadAuthUrl("/api/enterprise/audit/export?format=csv&limit=1000", "evonet_audit.csv");
      await loadAudit();
    } catch (e) {
      toast(e.message, "error");
    }
  };
  root.querySelector("#btn-ent-audit-json").onclick = async () => {
    try {
      await downloadAuthUrl("/api/enterprise/audit/export?format=json&limit=1000", "evonet_audit.json");
      await loadAudit();
    } catch (e) {
      toast(e.message, "error");
    }
  };

  // DLP Policy & Violations actions
  root.querySelector("#btn-dlp-save-policy").onclick = async () => {
    try {
      await apiPut("/api/enterprise/dlp/policy", {
        enabled: root.querySelector("#dlp-enabled").checked,
        default_action: root.querySelector("#dlp-default-action").value,
        apply_to_gateway: root.querySelector("#dlp-apply-gw").checked,
        apply_to_tenant_rag: root.querySelector("#dlp-apply-rag").checked,
        builtin_categories: {
          cccd_bank_secrets: root.querySelector("#dlp-cat-cccd").checked,
          phone: root.querySelector("#dlp-cat-phone").checked,
          email: root.querySelector("#dlp-cat-email").checked,
          ip_address: root.querySelector("#dlp-cat-ip").checked,
          person_name: root.querySelector("#dlp-cat-person").checked,
        },
      });
      toast("✅ Đã lưu Chính sách DLP Doanh nghiệp!", "ok");
      await Promise.all([loadDlpPolicyAndViolations(), loadAudit()]);
    } catch (e) {
      toast(e.message, "error");
    }
  };
  root.querySelector("#btn-dlp-add-rule").onclick = async () => {
    const name = root.querySelector("#dlp-rule-name").value.trim();
    const pattern = root.querySelector("#dlp-rule-pattern").value.trim();
    if (!name || !pattern) return toast("Vui lòng nhập Tên luật và Từ khóa/Regex.", "warn");
    try {
      await apiPost("/api/enterprise/dlp/rules", {
        name,
        pattern,
        is_regex: root.querySelector("#dlp-rule-regex").checked,
        action: root.querySelector("#dlp-rule-action").value,
        replacement: root.querySelector("#dlp-rule-rep").value.trim() || "<CONFIDENTIAL>",
        enabled: true,
      });
      root.querySelector("#dlp-rule-name").value = "";
      root.querySelector("#dlp-rule-pattern").value = "";
      root.querySelector("#dlp-rule-regex").checked = false;
      toast(`✅ Đã thêm luật DLP '${name}'!`, "ok");
      await Promise.all([loadDlpPolicyAndViolations(), loadAudit()]);
    } catch (e) {
      toast(e.message, "error");
    }
  };
  root.querySelector("#btn-dlp-viol-refresh").onclick = loadDlpPolicyAndViolations;
  root.querySelector("#btn-dlp-export-csv").onclick = async () => {
    try {
      await downloadAuthUrl("/api/enterprise/dlp/violations/export?format=csv&limit=1000", "evonet_dlp_report.csv");
      await loadAudit();
    } catch (e) {
      toast(e.message, "error");
    }
  };
  root.querySelector("#btn-dlp-export-json").onclick = async () => {
    try {
      await downloadAuthUrl("/api/enterprise/dlp/violations/export?format=json&limit=1000", "evonet_dlp_report.json");
      await loadAudit();
    } catch (e) {
      toast(e.message, "error");
    }
  };

  root.querySelector("#btn-ent-pii-sample").onclick = () => {
    root.querySelector("#ent-pii-in").value =
      "Khách hàng Ông Nguyễn Văn An, email an.nguyen@company.vn, SĐT 0912345678, CCCD 001098123456, IP nội bộ 10.24.8.15 yêu cầu tra cứu hợp đồng.";
  };
  root.querySelector("#btn-ent-pii-clear").onclick = () => {
    root.querySelector("#ent-pii-in").value = "";
    root.querySelector("#ent-pii-masked").textContent = "--";
    root.querySelector("#ent-pii-badges").innerHTML = "";
  };
  root.querySelector("#btn-ent-pii-run").onclick = async () => {
    try {
      const r = await apiPost("/api/enterprise/dlp/test", { text: root.querySelector("#ent-pii-in").value });
      root.querySelector("#ent-pii-masked").textContent = r.masked_text || "";
      const badgeEl = root.querySelector("#ent-pii-badges");
      const matched = r.matched_rules || [];
      const pills = [dlpActionChip(r.action)];
      matched.forEach((mr) => {
        pills.push(`<span class="chip chip-warn">🛡️ ${esc(mr.name)}: ${esc(mr.count)}</span>`);
      });
      if (!matched.length) {
        pills.push(`<span class="chip chip-ok">✅ Không phát hiện dữ liệu nhạy cảm / vi phạm</span>`);
      }
      badgeEl.innerHTML = pills.join("");
      toast(`Kết quả DLP: ${String(r.action || "allow").toUpperCase()}`, r.action === "block" ? "error" : "ok");
    } catch (e) {
      toast(`DLP Test: ${e.message}`, "error");
    }
  };

  // ------------------------------------------------------------------
  // 7. Omnichannel Bots (Web Widget + Zalo OA + Telegram Bot)
  // ------------------------------------------------------------------
  const loadBots = async () => {
    const listEl = root.querySelector("#ent-bots-list");
    if (!listEl) return;
    if (currentRole !== "admin") {
      listEl.innerHTML = renderPermissionGate("Khu vực Quản trị viên (Admin)", "Chỉ tài khoản vai trò Admin mới có quyền cấu hình và quản lý Omnichannel Bots.");
      return;
    }
    try {
      const r = await apiGet("/api/enterprise/bots");
      const bots = r.bots || [];
      if (!bots.length) {
        listEl.innerHTML = `<div class="ent-empty" style="padding:1.25rem;border:1px dashed var(--border);border-radius:10px;">
          <div class="ent-empty-icon">🤖</div>
          <div class="ent-empty-title">Chưa có Bot Omnichannel nào</div>
          <div class="ent-empty-sub">Tạo Web Widget nhúng 1 dòng, Zalo OA hoặc Telegram Bot ở bên trái để phục vụ khách hàng 24/7.</div>
        </div>`;
        return;
      }
      listEl.innerHTML = bots
        .map((b) => {
          const chBadge =
            b.channel === "web_widget"
              ? `<span class="chip chip-ok">🌐 Web Widget</span>`
              : b.channel === "zalo_oa"
              ? `<span class="chip chip-info">💬 Zalo OA</span>`
              : b.channel === "slack"
              ? `<span class="chip chip-info">🟣 Slack</span>`
              : b.channel === "teams"
              ? `<span class="chip chip-info">🟦 MS Teams</span>`
              : `<span class="chip chip-warn">✈️ Telegram</span>`;
          const copyBtnLabel = b.channel === "web_widget" ? "📋 Copy <script>" : "📋 Copy Webhook";
          return `<div class="ent-bot-card" style="${b.enabled ? "" : "opacity:0.65;"}">
            <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:0.5rem;flex-wrap:wrap;">
              <div>
                <strong style="color:#fff;">${esc(b.name)}</strong> ${chBadge}
                ${b.tenant_id ? `<span class="chip chip-info">🏢 ${esc(b.tenant_id)}</span>` : ""}
                <div class="subtitle" style="font-size:0.74rem;margin-top:0.2rem;">ID: <code>${esc(b.bot_id)}</code> • Hôm nay: ${esc(b.daily_used)}/${esc(b.daily_limit)} • Tổng: ${esc(b.total_messages)} tin</div>
              </div>
              <div style="display:flex;gap:0.35rem;flex-wrap:wrap;">
                <button type="button" class="btn btn-sm btn-outline btn-bot-copy" data-id="${esc(b.bot_id)}" data-ch="${esc(b.channel)}">${esc(copyBtnLabel)}</button>
                <button type="button" class="btn btn-sm btn-ok btn-bot-test" data-id="${esc(b.bot_id)}">🧪 Test</button>
                <button type="button" class="btn btn-sm btn-outline btn-bot-tog" data-id="${esc(b.bot_id)}" data-en="${b.enabled ? "1" : "0"}">${b.enabled ? "⏸️" : "▶️"}</button>
                <button type="button" class="btn btn-sm btn-danger btn-bot-del" data-id="${esc(b.bot_id)}">🗑️</button>
              </div>
            </div>
          </div>`;
        })
        .join("");

      listEl.querySelectorAll(".btn-bot-copy").forEach((btn) => {
        btn.onclick = () => {
          const bid = btn.dataset.id;
          const ch = btn.dataset.ch;
          if (ch === "web_widget") {
            copyText(`<script src="${shareBaseUrl}/api/widget/${bid}/embed.js" async></script>`, "Mã nhúng Web Widget");
          } else if (ch === "telegram") {
            copyText(`${shareBaseUrl}/api/webhooks/telegram/${bid}`, "Telegram Webhook URL");
          } else if (ch === "slack") {
            copyText(`${shareBaseUrl}/api/webhooks/slack/${bid}`, "Slack Events Webhook URL");
          } else if (ch === "teams") {
            copyText(`${shareBaseUrl}/api/webhooks/teams/${bid}`, "Microsoft Teams Webhook URL");
          } else {
            copyText(`${shareBaseUrl}/api/webhooks/zalo/${bid}`, "Zalo OA Webhook URL");
          }
        };
      });
      listEl.querySelectorAll(".btn-bot-test").forEach((btn) => {
        btn.onclick = async () => {
          const out = root.querySelector("#bot-test-out");
          out.textContent = "Đang chạy mô phỏng Dry-Run qua DLP + Firewall + Tenant RAG...";
          try {
            const tr = await apiPost(`/api/enterprise/bots/${encodeURIComponent(btn.dataset.id)}/test`, {
              message: root.querySelector("#bot-test-msg").value.trim() || "Xin chào!",
            });
            out.textContent = JSON.stringify(tr, null, 2);
            toast("Dry-run Bot thành công!", "ok");
          } catch (e) {
            out.textContent = `Lỗi Test Bot: ${e.message}`;
            toast(e.message, "error");
          }
        };
      });
      listEl.querySelectorAll(".btn-bot-tog").forEach((btn) => {
        btn.onclick = async () => {
          try {
            await apiPut(`/api/enterprise/bots/${encodeURIComponent(btn.dataset.id)}`, { enabled: btn.dataset.en !== "1" });
            toast("Đã cập nhật trạng thái Bot!", "ok");
            await loadBots();
          } catch (e) {
            toast(e.message, "error");
          }
        };
      });
      listEl.querySelectorAll(".btn-bot-del").forEach((btn) => {
        btn.onclick = async () => {
          if (!confirm("Xác nhận xóa Bot Omnichannel này?")) return;
          try {
            await apiDelete(`/api/enterprise/bots/${encodeURIComponent(btn.dataset.id)}`);
            toast("Đã xóa Bot!", "info");
            await Promise.all([loadBots(), loadAudit()]);
          } catch (e) {
            toast(e.message, "error");
          }
        };
      });
    } catch (e) {
      listEl.innerHTML = renderPermissionGate("Không thể tải danh sách Bot", e.message);
    }
  };
  root.querySelector("#btn-bot-refresh").onclick = loadBots;
  root.querySelector("#btn-bot-create").onclick = async () => {
    const name = root.querySelector("#bot-name").value.trim();
    if (!name) return toast("Nhập tên Bot hiển thị!", "warn");
    try {
      const r = await apiPost("/api/enterprise/bots", {
        name,
        channel: root.querySelector("#bot-channel").value,
        tenant_id: root.querySelector("#bot-tenant").value.trim(),
        daily_limit: Number(root.querySelector("#bot-limit").value || 500),
        welcome_message: root.querySelector("#bot-welcome").value.trim(),
        accent_color: root.querySelector("#bot-color").value || "#7c3aed",
        system_prompt: root.querySelector("#bot-sysprompt").value.trim(),
        bot_token: root.querySelector("#bot-token").value.trim(),
        app_id: root.querySelector("#bot-channel").value === "zalo_oa" ? root.querySelector("#bot-token").value.trim() : "",
        webhook_secret: root.querySelector("#bot-secret").value.trim(),
        access_token: root.querySelector("#bot-access-tok").value.trim(),
        allowed_origins: root.querySelector("#bot-origins").value.trim() || "*",
        send_live: root.querySelector("#bot-send-live").checked,
      });
      root.querySelector("#bot-name").value = "";
      root.querySelector("#bot-token").value = "";
      root.querySelector("#bot-secret").value = "";
      toast(`✅ Đã tạo Bot '${r.bot.name}' (${r.bot.bot_id})!`, "ok");
      await Promise.all([loadBots(), loadAudit()]);
    } catch (e) {
      toast(e.message, "error");
    }
  };

  // ------------------------------------------------------------------
  // 8. Vietnamese Solutions: Legal Contract Review & Smart Extractor
  // ------------------------------------------------------------------
  let lastLegalDocx = "";
  root.querySelector("#btn-leg-run").onclick = async () => {
    const box = root.querySelector("#leg-report-box");
    const chips = root.querySelector("#leg-summary-chips");
    const dlBtn = root.querySelector("#btn-leg-dl-docx");
    const partnerFile = root.querySelector("#leg-file-partner").files[0];
    const stdFile = root.querySelector("#leg-file-std").files[0];
    box.textContent = "Đang phân tích điều khoản pháp lý & sinh tệp Word Track Changes...";
    try {
      let r;
      if (partnerFile) {
        const fd = new FormData();
        fd.append("partner_file", partnerFile);
        if (stdFile) fd.append("standard_file", stdFile);
        fd.append("contract_type", root.querySelector("#leg-type").value);
        fd.append("export_track_changes", "true");
        r = await apiUpload("/api/enterprise/solutions/legal/review-upload", fd);
      } else {
        r = await apiPost("/api/enterprise/solutions/legal/review", {
          partner_text: root.querySelector("#leg-text-partner").value,
          contract_type: root.querySelector("#leg-type").value,
          export_track_changes: true,
        });
      }
      lastLegalDocx = r.track_changes_docx || "";
      dlBtn.style.display = lastLegalDocx ? "inline-flex" : "none";
      const riskCls = String(r.risk_level || "").toLowerCase().includes("cao") ? "chip-danger" : "chip-warn";
      chips.innerHTML = `
        <span class="chip chip-info">📑 Loại: ${esc(r.contract_type)}</span>
        <span class="chip ${riskCls}">⚠️ Mức rủi ro: ${esc(r.risk_level)}</span>
        <span class="chip chip-warn">🚨 Cảnh báo: ${esc(r.alerts_count)}</span>
        ${r.diffs_count ? `<span class="chip chip-info">🔀 Khác biệt: ${esc(r.diffs_count)}</span>` : ""}
      `;
      box.innerHTML = renderMarkdown(r.markdown_report || "Không có nội dung báo cáo.");
      bindMarkdownCopyButtons(box);
      toast(`Hoàn tất rà soát hợp đồng (${r.alerts_count} cảnh báo rủi ro)!`, "ok");
      await loadAudit();
    } catch (e) {
      box.textContent = `Lỗi rà soát hợp đồng: ${e.message}`;
      toast(e.message, "error");
    }
  };
  root.querySelector("#btn-leg-dl-docx").onclick = async () => {
    if (!lastLegalDocx) return;
    try {
      await downloadAuthUrl(
        `/api/enterprise/solutions/legal/download/${encodeURIComponent(lastLegalDocx)}`,
        lastLegalDocx
      );
    } catch (e) {
      toast(e.message, "error");
    }
  };

  let lastExtractedRecords = [];
  root.querySelector("#ext-preset").onchange = () => {
    root.querySelector("#ext-schema-wrap").style.display =
      root.querySelector("#ext-preset").value === "custom" ? "block" : "none";
  };
  root.querySelector("#btn-ext-run").onclick = async () => {
    const wrap = root.querySelector("#ext-table-wrap");
    const files = root.querySelector("#ext-files").files;
    const preset = root.querySelector("#ext-preset").value;
    const schemaTxt = root.querySelector("#ext-schema-json").value.trim();
    wrap.innerHTML = `<div class="console">Đang trích xuất dữ liệu có cấu trúc...</div>`;
    try {
      let r;
      if (files && files.length) {
        const fd = new FormData();
        for (let i = 0; i < files.length; i++) fd.append("files", files[i]);
        fd.append("preset", preset);
        if (preset === "custom" && schemaTxt) fd.append("custom_schema_json", schemaTxt);
        r = await apiUpload("/api/enterprise/solutions/extract-upload", fd);
      } else {
        let customSchema = null;
        if (preset === "custom" && schemaTxt) customSchema = JSON.parse(schemaTxt);
        r = await apiPost("/api/enterprise/solutions/extract", {
          text: root.querySelector("#ext-text").value,
          preset,
          custom_schema: customSchema,
        });
      }
      lastExtractedRecords = r.records || [];
      root.querySelector("#btn-ext-csv").style.display = lastExtractedRecords.length ? "inline-flex" : "none";
      root.querySelector("#btn-ext-copy-json").style.display = lastExtractedRecords.length ? "inline-flex" : "none";

      if (!lastExtractedRecords.length) {
        wrap.innerHTML = `<div class="console">Không trích xuất được bản ghi nào.</div>`;
        return;
      }
      const keys = ["source"];
      lastExtractedRecords.forEach((rec) => {
        Object.keys(rec.extracted || {}).forEach((k) => {
          if (!keys.includes(k)) keys.push(k);
        });
      });
      wrap.innerHTML = `<table>
        <thead><tr>${keys.map((k) => `<th>${esc(k)}</th>`).join("")}</tr></thead>
        <tbody>${lastExtractedRecords
          .map((rec) => {
            const ex = rec.extracted || {};
            return `<tr>${keys
              .map((k) => {
                const v = k === "source" ? rec.source : ex[k];
                const txt = typeof v === "object" && v !== null ? JSON.stringify(v) : (v ?? "-");
                return `<td style="font-size:0.78rem;">${esc(String(txt).slice(0, 120))}</td>`;
              })
              .join("")}</tr>`;
          })
          .join("")}</tbody>
      </table>`;
      toast(`Đã trích xuất ${lastExtractedRecords.length} chứng từ thành công!`, "ok");
      await loadAudit();
    } catch (e) {
      wrap.innerHTML = `<div class="console">Lỗi trích xuất: ${esc(e.message)}</div>`;
      toast(e.message, "error");
    }
  };
  root.querySelector("#btn-ext-copy-json").onclick = () => {
    if (lastExtractedRecords.length) copyText(JSON.stringify(lastExtractedRecords, null, 2), "JSON trích xuất");
  };
  root.querySelector("#btn-ext-csv").onclick = async () => {
    if (!lastExtractedRecords.length) return;
    try {
      const res = await fetch("/api/enterprise/solutions/extract/export-csv", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          ...(getEntToken() ? { Authorization: `Bearer ${getEntToken()}` } : {}),
        },
        body: JSON.stringify({ records: lastExtractedRecords }),
      });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const blob = await res.blob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = "evonet_extracted.csv";
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(url);
      toast("Đã xuất file Excel CSV (UTF-8 BOM)!", "ok");
    } catch (e) {
      toast(e.message, "error");
    }
  };

  // ------------------------------------------------------------------
  // 9. MCP Hub + Alerting Webhooks + Enterprise OIDC SSO + 1-Click Backup/Restore
  // ------------------------------------------------------------------
  let mcpConnectorsById = {};

  const loadMcpAndOps = async () => {
    try {
      const mcpR = await apiGet("/api/enterprise/mcp/connectors");
      const isAdmin = currentRole === "admin";

      // MCP Connectors (available to all authorized RBAC roles!)
      const conns = mcpR.connectors || [];
      mcpConnectorsById = {};
      conns.forEach((c) => {
        mcpConnectorsById[c.connector_id] = c;
      });
      const mcpList = root.querySelector("#mcp-list");
      const mcpSel = root.querySelector("#mcp-call-select");
      mcpSel.innerHTML =
        `<option value="">-- Chọn Connector --</option>` +
        conns.map((c) => `<option value="${esc(c.connector_id)}">${esc(c.name)} (${esc(c.connector_type)})</option>`).join("");
      mcpSel.onchange = () => {
        const c = mcpConnectorsById[mcpSel.value];
        const qInp = root.querySelector("#mcp-call-query");
        if (!c || !qInp) return;
        if (c.connector_type === "http_api") {
          qInp.placeholder = "VD: /v1/orders hoặc JSON {\"path\":\"/v1/orders\",\"body\":{...}}";
          if (qInp.value.startsWith("SELECT ")) qInp.value = "";
        } else if (c.connector_type === "mcp_remote") {
          qInp.placeholder = "VD: tools/list hoặc JSON {\"rpc_method\":\"tools/call\",\"rpc_params\":{...}}";
          if (qInp.value.startsWith("SELECT ")) qInp.value = "tools/list";
        } else {
          qInp.placeholder = "VD: SELECT name FROM sqlite_master WHERE type='table'";
          if (!qInp.value) qInp.value = "SELECT name FROM sqlite_master WHERE type='table'";
        }
      };
      mcpList.innerHTML = conns.length
        ? conns
            .map(
              (c) => `<div class="ent-rule-row">
                <div style="min-width:0;">
                  <strong>${esc(c.name)}</strong> <span class="chip chip-info">${esc(c.connector_type)}</span>
                  ${c.tenant_id ? `<span class="chip chip-warn">🏢 ${esc(c.tenant_id)}</span>` : ""}
                  <div class="subtitle" style="font-size:0.74rem;">Target: <code>${esc(String(c.target).slice(0, 60))}</code> • Roles: ${esc((c.allowed_roles || []).join(", "))}</div>
                </div>
                ${isAdmin ? `<button type="button" class="btn btn-sm btn-danger btn-del-mcp" data-id="${esc(c.connector_id)}">🗑️</button>` : ""}
              </div>`
            )
            .join("")
        : `<div class="subtitle">${isAdmin ? "Chưa có MCP Connector nào. Hãy thêm SQLite Read-Only hoặc Internal REST API ở trên." : "Chưa có MCP Connector nào được Admin phân quyền cho vai trò của bạn."}</div>`;

      mcpList.querySelectorAll(".btn-del-mcp").forEach((b) => {
        b.onclick = async () => {
          try {
            await apiDelete(`/api/enterprise/mcp/connectors/${encodeURIComponent(b.dataset.id)}`);
            toast("Đã xóa MCP Connector!", "info");
            await Promise.all([loadMcpAndOps(), loadAudit()]);
          } catch (e) {
            toast(e.message, "error");
          }
        };
      });

      if (!isAdmin) return;

      const [alR, alH, oidcR] = await Promise.all([
        apiGet("/api/enterprise/alerts/config"),
        apiGet("/api/enterprise/alerts/history?limit=10"),
        apiGet("/api/enterprise/sso/oidc"),
      ]);

      // Alerting Webhooks
      const ac = alR.config || {};
      root.querySelector("#al-enabled").checked = Boolean(ac.enabled);
      root.querySelector("#al-dlp").checked = ac.on_dlp_block !== false;
      root.querySelector("#al-quota").checked = ac.on_quota_warn !== false;
      root.querySelector("#al-tg-chat").value = ac.telegram_chat_id || "";
      root.querySelector("#al-tg-tok").placeholder = ac.has_telegram_token ? `Đã lưu (${ac.telegram_token_masked})` : "123456:ABC...";
      root.querySelector("#al-wh-url").placeholder = ac.has_webhook_url ? `Đã lưu (${ac.webhook_url_masked})` : "https://hooks.slack.com/services/...";
      const alChip = root.querySelector("#al-status-chip");
      alChip.className = `chip ${ac.enabled ? "chip-ok" : "chip-info"}`;
      alChip.textContent = ac.enabled ? "Đang bật" : "Đang tắt";
      const hist = alH.history || [];
      root.querySelector("#al-history").innerHTML = hist.length
        ? hist.slice(0, 4).map((h) => `<div>• <code>${esc(formatAuditTime(h.timestamp))}</code> [${esc(h.event_type)}] ${esc(h.title)}</div>`).join("")
        : `Chưa có lịch sử gửi cảnh báo.`;

      // OIDC SSO
      const oc = oidcR.oidc || {};
      root.querySelector("#oidc-preset").value = oc.provider_preset || "google";
      root.querySelector("#oidc-cid").value = oc.client_id || "";
      root.querySelector("#oidc-csec").placeholder = oc.has_client_secret ? `Đã lưu (${oc.client_secret_masked})` : "Lưu 0600...";
      root.querySelector("#oidc-domains").value = (oc.allowed_domains || []).join(", ");
      root.querySelector("#oidc-issuer").value = oc.issuer_url || "";
      root.querySelector("#oidc-role").value = oc.default_role || "developer";
      root.querySelector("#oidc-enabled").checked = Boolean(oc.enabled);
      root.querySelector("#oidc-autoprov").checked = oc.auto_provision !== false;
      const oChip = root.querySelector("#oidc-status-chip");
      oChip.className = `chip ${oc.enabled && oc.client_id ? "chip-ok" : "chip-info"}`;
      oChip.textContent = oc.enabled && oc.client_id ? `Bật (${oc.provider_label})` : "Đang tắt";
    } catch (_) {}
  };

  root.querySelector("#btn-mcp-refresh").onclick = loadMcpAndOps;
  root.querySelector("#btn-mcp-create").onclick = async () => {
    const name = root.querySelector("#mcp-name").value.trim();
    const target = root.querySelector("#mcp-target").value.trim();
    if (!name || !target) return toast("Nhập Tên Connector và Target (file .db hoặc URL)!", "warn");
    try {
      await apiPost("/api/enterprise/mcp/connectors", {
        name,
        connector_type: root.querySelector("#mcp-type").value,
        http_method: root.querySelector("#mcp-http-method")?.value || "GET",
        target,
        allowed_roles: root.querySelector("#mcp-roles").value,
        tenant_id: root.querySelector("#mcp-tenant").value.trim(),
        auth_header: root.querySelector("#mcp-auth").value.trim(),
      });
      root.querySelector("#mcp-name").value = "";
      root.querySelector("#mcp-target").value = "";
      root.querySelector("#mcp-auth").value = "";
      toast("✅ Đã đăng ký MCP Connector!", "ok");
      await Promise.all([loadMcpAndOps(), loadAudit()]);
    } catch (e) {
      toast(e.message, "error");
    }
  };
  root.querySelector("#btn-mcp-call").onclick = async () => {
    const cid = root.querySelector("#mcp-call-select").value;
    if (!cid) return toast("Chọn 1 MCP Connector trước!", "warn");
    const out = root.querySelector("#mcp-call-out");
    out.textContent = "Đang thực thi MCP Tool (có bảo vệ RBAC & DLP)...";
    const conn = mcpConnectorsById[cid] || {};
    const rawIn = root.querySelector("#mcp-call-query").value.trim();
    // H17: map user input to the exact params schema expected by each MCP connector type
    let params = { query: rawIn };
    if (conn.connector_type === "http_api") {
      if (rawIn.startsWith("{")) {
        try {
          params = JSON.parse(rawIn);
        } catch (_) {
          params = { path: rawIn };
        }
      } else {
        params = { path: rawIn };
      }
    } else if (conn.connector_type === "mcp_remote") {
      if (rawIn.startsWith("{")) {
        try {
          params = JSON.parse(rawIn);
        } catch (_) {
          params = { rpc_method: rawIn || "tools/list" };
        }
      } else {
        params = { rpc_method: rawIn || "tools/list" };
      }
    }
    try {
      const r = await apiPost("/api/enterprise/mcp/call", {
        connector_id: cid,
        params,
      });
      out.textContent = JSON.stringify(r, null, 2);
      toast(`MCP thực thi thành công (DLP: ${r.dlp_action || "allow"})!`, "ok");
      await loadAudit();
    } catch (e) {
      out.textContent = `MCP bị từ chối: ${e.message}`;
      toast(e.message, "error");
    }
  };

  root.querySelector("#btn-al-save").onclick = async () => {
    try {
      const body = {
        enabled: root.querySelector("#al-enabled").checked,
        on_dlp_block: root.querySelector("#al-dlp").checked,
        on_quota_warn: root.querySelector("#al-quota").checked,
        telegram_chat_id: root.querySelector("#al-tg-chat").value.trim(),
      };
      const tgTok = root.querySelector("#al-tg-tok").value.trim();
      const whUrl = root.querySelector("#al-wh-url").value.trim();
      if (tgTok) body.telegram_bot_token = tgTok;
      if (whUrl) body.webhook_url = whUrl;
      await apiPut("/api/enterprise/alerts/config", body);
      root.querySelector("#al-tg-tok").value = "";
      root.querySelector("#al-wh-url").value = "";
      toast("✅ Đã lưu cấu hình Cảnh báo Webhook!", "ok");
      await Promise.all([loadMcpAndOps(), loadAudit()]);
    } catch (e) {
      toast(e.message, "error");
    }
  };
  root.querySelector("#btn-al-test").onclick = async () => {
    try {
      const r = await apiPost("/api/enterprise/alerts/test", {});
      const results = Array.isArray(r.results) ? r.results : [];
      const anyOk = results.some((x) => x && x.ok);
      const anyErr = results.find((x) => x && !x.ok);
      if (!r.dispatched || (results.length > 0 && !anyOk)) {
        toast(`Gửi cảnh báo thất bại: ${anyErr?.error || r.reason || "Chưa cấu hình kênh Telegram/Webhook hợp lệ."}`, "warn");
      } else {
        toast("Đã gửi cảnh báo kiểm thử thành công!", "ok");
      }
      await loadMcpAndOps();
    } catch (e) {
      toast(e.message, "error");
    }
  };

  root.querySelector("#btn-oidc-save").onclick = async () => {
    try {
      const body = {
        enabled: root.querySelector("#oidc-enabled").checked,
        provider_preset: root.querySelector("#oidc-preset").value,
        client_id: root.querySelector("#oidc-cid").value.trim(),
        allowed_domains: root.querySelector("#oidc-domains").value.trim(),
        issuer_url: root.querySelector("#oidc-issuer").value.trim(),
        default_role: root.querySelector("#oidc-role").value,
        auto_provision: root.querySelector("#oidc-autoprov").checked,
      };
      const csec = root.querySelector("#oidc-csec").value.trim();
      if (csec) body.client_secret = csec;
      await apiPut("/api/enterprise/sso/oidc", body);
      root.querySelector("#oidc-csec").value = "";
      toast("✅ Đã lưu cấu hình Enterprise OIDC SSO!", "ok");
      await Promise.all([loadMcpAndOps(), loadAudit()]);
    } catch (e) {
      toast(e.message, "error");
    }
  };
  root.querySelector("#btn-oidc-copy-cb").onclick = () => {
    copyText(`${shareBaseUrl}/api/sso/oidc/callback`, "OIDC Callback URL");
  };

  root.querySelector("#btn-mcp-agent-run").onclick = async () => {
    const msg = (root.querySelector("#mcp-agent-msg")?.value || "").trim();
    if (!msg) return toast("Nhập câu hỏi cho MCP Agent!", "warn");
    const out = root.querySelector("#mcp-call-out");
    out.textContent = "🤖 Agent đang phân tích với các công cụ MCP được cấp quyền...";
    try {
      const r = await apiPost("/api/enterprise/agents/tool-chat", {
        message: msg,
        tenant_id: selectedTenantId || null,
      });
      out.textContent = JSON.stringify(r, null, 2);
      toast(`Agent hoàn tất (${r.tools_available || 0} công cụ khả dụng)!`, "ok");
    } catch (e) {
      out.textContent = `Lỗi Agent Tool-Chat: ${e.message}`;
      toast(e.message, "error");
    }
  };

  const loadDataConnectors = async () => {
    if (currentRole !== "admin") return;
    const listEl = root.querySelector("#dconn-list");
    if (!listEl) return;
    try {
      const r = await apiGet("/api/enterprise/connectors");
      const items = r.connectors || [];
      if (!items.length) {
        listEl.innerHTML = `<div class="subtitle">Chưa có Data Connector đồng bộ tăng dần nào.</div>`;
        return;
      }
      listEl.innerHTML = items
        .map(
          (c) => `<div style="display:flex;justify-content:space-between;align-items:center;gap:0.4rem;padding:0.45rem 0.6rem;border:1px solid var(--border);border-radius:8px;background:rgba(15,23,42,.5);">
            <div style="min-width:0;">
              <strong style="font-size:0.83rem;color:#fff;">${esc(c.name)}</strong>
              <span class="chip chip-info">${esc(c.connector_type)}</span>
              ${c.tenant_id ? `<span class="chip chip-ok">🏢 ${esc(c.tenant_id)}</span>` : ""}
              <div class="subtitle" style="font-size:0.72rem;">Indexed: ${esc(c.indexed_count)} • Sync: ${esc(c.last_synced_at ? c.last_synced_at.slice(0, 19) : "chưa chạy")}</div>
            </div>
            <div style="display:flex;gap:0.3rem;">
              <button type="button" class="btn btn-sm btn-ok btn-dconn-sync" data-id="${esc(c.connector_id)}">🔄 Sync</button>
              <button type="button" class="btn btn-sm btn-danger btn-dconn-del" data-id="${esc(c.connector_id)}">🗑️</button>
            </div>
          </div>`
        )
        .join("");
      listEl.querySelectorAll(".btn-dconn-sync").forEach((b) => {
        b.onclick = async () => {
          try {
            const s = await apiPost(`/api/enterprise/connectors/${encodeURIComponent(b.dataset.id)}/sync`, {});
            toast(`✅ Sync xong: +${s.ingested} mới, ~${s.updated} sửa, =${s.skipped} giữ, -${s.deleted} xóa!`, "ok");
            await Promise.all([loadDataConnectors(), loadAudit()]);
          } catch (e) {
            toast(e.message, "error");
          }
        };
      });
      listEl.querySelectorAll(".btn-dconn-del").forEach((b) => {
        b.onclick = async () => {
          if (!confirm("Xóa Data Connector này?")) return;
          try {
            await apiDelete(`/api/enterprise/connectors/${encodeURIComponent(b.dataset.id)}`);
            toast("Đã xóa Data Connector.", "info");
            await loadDataConnectors();
          } catch (e) {
            toast(e.message, "error");
          }
        };
      });
    } catch (_) {}
  };
  root.querySelector("#btn-dconn-create").onclick = async () => {
    const name = (root.querySelector("#dconn-name")?.value || "").trim();
    const source_uri = (root.querySelector("#dconn-uri")?.value || "").trim();
    if (!name || !source_uri) return toast("Nhập tên và đường dẫn/URI nguồn!", "warn");
    try {
      await apiPost("/api/enterprise/connectors", {
        name,
        connector_type: root.querySelector("#dconn-type").value,
        source_uri,
        tenant_id: (root.querySelector("#dconn-tid")?.value || "").trim(),
      });
      root.querySelector("#dconn-name").value = "";
      root.querySelector("#dconn-uri").value = "";
      toast("✅ Đã tạo Data Connector đồng bộ tăng dần!", "ok");
      await loadDataConnectors();
    } catch (e) {
      toast(e.message, "error");
    }
  };
  root.querySelector("#btn-dconn-refresh").onclick = loadDataConnectors;

  root.querySelector("#btn-ent-backup-dl").onclick = async () => {
    try {
      const pw = (root.querySelector("#ent-backup-passphrase")?.value || "").trim();
      const headers = getEntToken() ? { Authorization: `Bearer ${getEntToken()}`, "Content-Type": "application/json" } : { "Content-Type": "application/json" };
      const res = await fetch("/api/enterprise/backup", {
        method: "POST",
        headers,
        body: JSON.stringify(pw ? { passphrase: pw } : {}),
      });
      if (!res.ok) throw new Error(`Backup lỗi HTTP ${res.status}`);
      const blob = await res.blob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = pw ? "evonet_enterprise_backup.evobak" : "evonet_enterprise_backup.tar.gz";
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(url);
      root.querySelector("#ent-backup-out").textContent = pw
        ? "✅ Đã tải xong tệp backup mã hóa AES-256-GCM (.evobak) kèm SHA-256 manifest."
        : "✅ Đã tải xong tệp backup .tar.gz kèm SHA-256 manifest.";
      toast("Đã tạo & tải xuống Backup Enterprise!", "ok");
      await loadAudit();
    } catch (e) {
      toast(e.message, "error");
    }
  };
  root.querySelector("#btn-ent-restore-go").onclick = async () => {
    const f = root.querySelector("#ent-restore-file").files[0];
    if (!f) return toast("Chọn tệp backup (.tar.gz hoặc .evobak) trước khi khôi phục!", "warn");
    if (!confirm("Khôi phục bản backup sẽ ghi đè dữ liệu cấu hình hiện tại. Bạn có chắc chắn muốn tiếp tục?")) return;
    const fd = new FormData();
    fd.append("file", f);
    const pw = (root.querySelector("#ent-backup-passphrase")?.value || "").trim();
    if (pw) fd.append("passphrase", pw);
    try {
      const r = await apiUpload("/api/enterprise/restore", fd);
      root.querySelector("#ent-backup-out").textContent = `✅ Đã khôi phục ${r.restored_files} tệp và tự động nạp lại toàn bộ trạng thái máy chủ (${r.backup_created_at || "-"}).`;
      toast(`Đã khôi phục ${r.restored_files} tệp thành công!`, "ok");
      await loadAudit();
    } catch (e) {
      toast(`Khôi phục thất bại: ${e.message}`, "error");
    }
  };

  const loadClusterStatus = async () => {
    const grid = root.querySelector("#ent-cluster-grid");
    if (!grid || currentRole !== "admin") return;
    try {
      const c = await apiGet("/api/enterprise/cluster/status");
      const gpu = c.gpu_scheduler || {};
      const tile = (lbl, val, shared) =>
        `<div class="cluster-tile">
          <div class="cluster-tile-lbl">${esc(lbl)}</div>
          <div class="cluster-tile-val">${esc(val)}</div>
          <span class="chip ${shared ? "chip-ok" : "chip-info"}">${shared ? "Multi-Pod HA" : "Single-Node"}</span>
        </div>`;
      grid.innerHTML = [
        tile("State DB", c.state_backend?.backend || "sqlite_local", Boolean(c.state_backend?.shared_multi_pod)),
        tile("Coordination", c.coord_backend?.backend || "memory_local", Boolean(c.coord_backend?.shared_multi_pod)),
        tile("Vector RAG", c.vector_backend?.backend || "vaidb", Boolean(c.vector_backend?.shared_multi_pod)),
        tile("Artifacts / .evobak", c.artifact_storage?.backend || "local_fs", Boolean(c.artifact_storage?.shared_multi_pod)),
        `<div class="cluster-tile">
          <div class="cluster-tile-lbl">GPU Scheduler</div>
          <div class="cluster-tile-val">${gpu.total_gpus || 0} GPU</div>
          <span class="chip ${gpu.lane_separation_active ? "chip-ok" : "chip-info"}">${gpu.lane_separation_active ? "Tách làn Infer/Train" : "Shared / CPU"}</span>
        </div>`,
      ].join("");
    } catch (_) {}
  };
  const btnClusterRef = root.querySelector("#btn-ent-cluster-refresh");
  if (btnClusterRef) btnClusterRef.onclick = loadClusterStatus;

  const loadAuthorizedEnterpriseData = async () => {
    await loadProfile();
    await loadLicenseAndSecurity();
    if (!getEntToken()) return;
    const tasks = [loadTenants(), loadMcpAndOps(), refreshMfaStatus()];
    if (currentRole === "admin") {
      tasks.push(
        loadAnalytics(),
        loadUsers(),
        loadKeys(),
        loadGatewayRouter(),
        loadAudit(),
        loadDlpPolicyAndViolations(),
        loadBots(),
        loadDataConnectors(),
        loadClusterStatus()
      );
    }
    await Promise.all(tasks);
  };

  await loadAuthorizedEnterpriseData();
}
