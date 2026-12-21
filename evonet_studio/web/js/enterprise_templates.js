/**
 * Enterprise Command Center HTML Shell Template (Zero-CDN native ES module)
 */
import { esc } from "./api.js?v=3.0";

export function buildEnterpriseShellHtml({
  shareBaseUrl = typeof window !== "undefined" ? window.location.origin : "",
  extraChannelOptions = "",
} = {}) {
  return `
    <div id="ent-role-banner" class="ent-role-banner" style="display:none;">
      <div id="ent-role-banner-text" style="flex:1 1 380px;min-width:0;"></div>
      <button type="button" class="btn btn-sm btn-outline" id="btn-ent-role-switch-admin" style="flex-shrink:0;white-space:nowrap;">🔄 Chuyển sang tài khoản Admin</button>
    </div>

    <div class="ent-console-layout">
      <aside class="subtabs ent-subtabs ent-sub-sidebar" id="ent-subtabs-bar" aria-label="Enterprise Console Navigation">
        <div class="ent-nav-group">
          <div class="ent-nav-group-title">Bản quyền &amp; Phân tích</div>
          <button class="subtab-btn active" data-sub="ent-auth" id="ent-tab-btn-auth">🔐 Bản quyền &amp; Bảo mật</button>
          <button class="subtab-btn" data-sub="ent-analytics" data-admin-only="1">📊 Analytics &amp; Chi phí</button>
        </div>

        <div class="ent-nav-group">
          <div class="ent-nav-group-title">Bảo mật &amp; Truy cập</div>
          <button class="subtab-btn" data-sub="ent-users" data-admin-only="1">👥 User &amp; RBAC <span id="ent-tab-users-cnt" style="opacity:.8;"></span></button>
          <button class="subtab-btn" data-sub="ent-keys" data-admin-only="1">🔑 API Keys &amp; Gateway <span id="ent-tab-keys-cnt" style="opacity:.8;"></span></button>
          <button class="subtab-btn" data-sub="ent-pii" data-admin-only="1">🛡️ DLP Policy &amp; PII</button>
        </div>

        <div class="ent-nav-group">
          <div class="ent-nav-group-title">Dữ liệu &amp; Kênh</div>
          <button class="subtab-btn" data-sub="ent-tenants" id="ent-tab-btn-tenants">🏢 Multi-Tenant &amp; Audit</button>
          <button class="subtab-btn" data-sub="ent-bots" data-admin-only="1">🤖 Omnichannel Bots</button>
        </div>

        <div class="ent-nav-group">
          <div class="ent-nav-group-title">Giải pháp &amp; Vận hành</div>
          <button class="subtab-btn" data-sub="ent-solutions">⚖️ Giải pháp VN</button>
          <button class="subtab-btn" data-sub="ent-ops" id="ent-tab-btn-ops">🔌 MCP Hub &amp; Vận hành</button>
          <button class="subtab-btn" data-sub="ent-desktop" id="ent-tab-btn-desktop" data-admin-only="1">💻 EvoNet Desktop <span id="ent-tab-desktop-cnt" style="opacity:.8;"></span></button>
        </div>
      </aside>

      <div class="ent-console-main">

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
                <div style="font-weight:700;font-size:0.94rem;color:var(--text);" id="ent-prof-user">Đang kiểm tra phiên...</div>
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
            <button type="button" data-admin-only="1" class="btn btn-sm btn-primary" id="btn-ent-ciso-pdf">📋 Xuất Báo cáo CISO NĐ13 &amp; PQC (PDF)</button>
            <button type="button" data-admin-only="1" class="btn btn-sm btn-outline" id="btn-ent-ciso-html">🖨️ Xem Bản In Tiếng Việt</button>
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
                <strong style="color:var(--text);" id="ent-ten-sel-title">Quản lý Tenant</strong>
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
                ${extraChannelOptions}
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
            <div style="margin:0.35rem 0 0.55rem;">
              <label class="check-label"><input type="checkbox" id="mcp-req-approval" /> 🛡️ Yêu cầu Admin phê duyệt trước khi thực thi (Human-in-the-Loop / Write Guard)</label>
            </div>
            <div class="btn-row">
              <button type="button" class="btn btn-sm btn-ok" id="btn-mcp-create">➕ Đăng ký MCP Connector</button>
            </div>
          </div>
          <div id="mcp-list" style="margin-top:0.75rem;display:flex;flex-direction:column;gap:0.45rem;max-height:175px;overflow:auto;"></div>
          <div style="border-top:1px solid var(--border);padding-top:0.7rem;margin-top:0.75rem;" id="mcp-approvals-section">
            <div style="display:flex;justify-content:space-between;align-items:center;gap:0.4rem;margin-bottom:0.45rem;">
              <label style="margin:0;">🛡️ Hàng chờ Phê duyệt MCP (Human-in-the-Loop)</label>
              <span class="chip chip-warn" id="mcp-apr-badge">0 đang chờ</span>
            </div>
            <div id="mcp-approvals-list" style="display:flex;flex-direction:column;gap:0.4rem;max-height:150px;overflow:auto;"></div>
          </div>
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

    <!-- Sub 10: EvoNet Desktop Fleet Management, MDM, Per-Device Remote Wipe & DPO Flywheel -->
    <div class="subpanel" id="sub-ent-desktop">
      <div class="grid-2" style="margin-bottom:0.9rem;">
        <div class="card" style="margin-bottom:0;">
          <h3>🚀 Triển khai 1-Click &amp; MDM cho EvoNet Desktop (&lt; 15MB)</h3>
          <p class="subtitle" style="margin-bottom:0.65rem;">
            Gửi đường dẫn 1-Click bên dưới cho nhân viên (hoặc xuất tệp JSON cho Windows GPO / Intune / macOS Jamf) để tự cấu hình máy chủ, bật SSO, nhận kho RAG phòng ban, MCP Tools &amp; DLP Nghị định 13.
          </p>
          <div class="field" style="margin-bottom:0.55rem;">
            <label>Liên kết 1-Click Deep Link (<code>evonet://connect</code>)</label>
            <input type="text" id="ent-desktop-deeplink" readonly value="evonet://connect?server=${esc(encodeURIComponent(shareBaseUrl))}" />
          </div>
          <div class="btn-row" style="margin-bottom:0.75rem;">
            <button type="button" class="btn btn-sm btn-primary" id="btn-desktop-copy-link">📋 Copy Link 1-Click</button>
            <button type="button" class="btn btn-sm btn-ok" id="btn-desktop-dl-mdm">⬇️ Tải MDM Policy (.json)</button>
            <button type="button" class="btn btn-sm btn-outline" id="btn-desktop-refresh-all">🔄 Làm mới</button>
          </div>
          <div id="ent-desktop-dpo-kpi" class="subtitle" style="padding:0.6rem 0.75rem;border-radius:10px;background:rgba(15,23,42,0.55);border:1px solid var(--border);">
            Đang tải thống kê DPO &amp; Kho Model Air-Gapped...
          </div>
          <div id="ent-desktop-pqc-kpi" class="subtitle" style="margin-top:0.55rem;padding:0.6rem 0.75rem;border-radius:10px;background:rgba(16,185,129,0.08);border:1px solid rgba(16,185,129,0.35);">
            🛡️ Đang kiểm tra lớp mật mã hậu lượng tử PQC Hybrid (FIPS 203 / FIPS 204)...
          </div>
          <div class="btn-row" style="margin-top:0.6rem;">
            <button type="button" class="btn btn-sm btn-primary" id="btn-desktop-merge-dpo">⚡ Gom tập DPO từ Desktop (Chuẩn bị Train)</button>
          </div>
        </div>

        <div class="card" style="margin-bottom:0;">
          <h3>🛡️ Chính sách Bảo mật Máy trạm (Desktop Fleet Policy)</h3>
          <p class="subtitle" style="margin-bottom:0.6rem;">
            Chính sách đồng bộ tức thì xuống toàn bộ máy tính nhân viên mỗi khi kết nối (<code>GET /api/desktop/bootstrap</code>).
          </p>
          <div style="display:flex;flex-direction:column;gap:0.45rem;margin-bottom:0.7rem;">
            <label class="check-label"><input type="checkbox" id="dpol-enforce-dlp" checked /> 🛡️ Bắt buộc lọc PII Nghị định 13 ngay trên laptop (Client Edge DLP)</label>
            <label class="check-label"><input type="checkbox" id="dpol-local-fallback" checked /> 📦 Cho phép tải model GGUF nội bộ &amp; ONNX Air-Gapped chạy Hybrid Offline</label>
            <label class="check-label"><input type="checkbox" id="dpol-personal-mode" checked /> 💻 Cho phép nhân viên chuyển sang Hồ sơ Cá nhân cô lập</label>
            <label class="check-label"><input type="checkbox" id="dpol-remote-wipe" checked /> 🗑️ Tự động Remote Wipe sạch cache Doanh nghiệp khi bị thu hồi / khóa tài khoản</label>
          </div>
          <div class="field" style="margin-bottom:0.55rem;">
            <label>Phiên bản EvoNet Desktop tối thiểu</label>
            <input type="text" id="dpol-min-ver" value="0.1.0" placeholder="0.1.0" />
          </div>
          <button type="button" class="btn btn-sm btn-ok" id="btn-desktop-save-policy">💾 Lưu Chính sách Desktop</button>
        </div>
      </div>

      <div class="card" style="margin-bottom:0.9rem;">
        <h3>
          <span>🔄 Mirror Cập nhật Nội bộ (Auto-Update LAN Không cần Tải lại)</span>
          <span id="ent-desktop-upd-chip" class="chip chip-info" style="margin-left:auto;">Đang kiểm tra...</span>
        </h3>
        <p class="subtitle" style="margin-bottom:0.65rem;">
          Khi có phiên bản EvoNet Desktop mới trên Portal, bấm <strong>Đồng bộ về Mirror Nội bộ</strong> để tải các gói vá đã ký số <strong>Minisign + PQC ML-DSA-65</strong> về máy chủ này. Toàn bộ laptop nhân viên trong mạng LAN sẽ tự hiện thông báo và cập nhật tại chỗ không cần Internet hay cài lại thủ công.
        </p>
        <div id="ent-desktop-upd-kpi" class="subtitle" style="padding:0.6rem 0.75rem;border-radius:10px;background:rgba(15,23,42,0.55);border:1px solid var(--border);margin-bottom:0.65rem;">
          Đang kiểm tra phiên bản Mirror nội bộ &amp; EvoNet Portal...
        </div>
        <div class="btn-row">
          <button type="button" class="btn btn-sm btn-ok" id="btn-desktop-sync-updates">⬇️ Đồng bộ bản cập nhật Desktop về Mirror Nội bộ</button>
          <button type="button" class="btn btn-sm btn-outline" id="btn-desktop-check-updates">🔍 Kiểm tra bản mới từ Portal</button>
        </div>
      </div>

      <div class="card" style="margin-bottom:0;">
        <h3>
          <span>💻 Thiết bị EvoNet Desktop đang kết nối &amp; Remote Wipe theo Máy</span>
          <span id="ent-desktop-dev-summary" class="chip chip-info" style="margin-left:auto;">0 thiết bị</span>
        </h3>
        <p class="subtitle" style="margin-bottom:0.65rem;">
          Khi nhân viên mất máy hoặc đổi laptop, bấm <strong>Remote Wipe</strong> để xóa sạch toàn bộ dữ liệu Doanh nghiệp cục bộ trên riêng thiết bị đó ngay ở lần kết nối kế tiếp mà không ảnh hưởng thiết bị mới.
        </p>
        <div class="table-wrap">
          <table class="data-table">
            <thead>
              <tr>
                <th>Thiết bị / OS</th>
                <th>Nhân viên</th>
                <th>Phiên bản</th>
                <th>IP / Hoạt động gần nhất</th>
                <th>Trạng thái</th>
                <th style="text-align:right;">Hành động</th>
              </tr>
            </thead>
            <tbody id="ent-desktop-devices-body">
              <tr><td colspan="6" style="text-align:center;color:var(--text-muted);padding:1rem;">Chưa có máy trạm EvoNet Desktop nào kết nối.</td></tr>
            </tbody>
          </table>
        </div>
      </div>
    </div>
      </div>
    </div>
`;
}
