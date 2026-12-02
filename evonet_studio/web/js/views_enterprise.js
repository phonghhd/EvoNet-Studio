import { apiDelete, apiGet, apiPost, bindSubtabs, copyText, esc, getEntToken, setEntToken, toast } from "./api.js";

export async function renderEnterprise(root) {
  root.innerHTML = `
    <div class="subtabs">
      <button class="subtab-btn active" data-sub="ent-auth">🔐 License, SSO &amp; Bảo mật</button>
      <button class="subtab-btn" data-sub="ent-users">👥 Quản lý User &amp; RBAC</button>
      <button class="subtab-btn" data-sub="ent-keys">🔑 API Keys &amp; Real Gateway</button>
      <button class="subtab-btn" data-sub="ent-tenants">🏢 Multi-Tenant Cô lập &amp; Audit</button>
      <button class="subtab-btn" data-sub="ent-pii">🛡️ Auto PII Masker</button>
    </div>

    <!-- Sub 1: License, Security Status, SSO & Password -->
    <div class="subpanel active" id="sub-ent-auth">
      <div class="grid-2">
        <div class="card">
          <h3>📜 Bản quyền Schnorr RFC5114 &amp; Liên kết Payment Portal</h3>
          <div id="ent-lic-cards" class="metric-grid"></div>
          <div id="ent-sec-banner" style="margin-bottom:0.65rem;"></div>
          <div class="btn-row" style="margin-bottom:0.65rem;">
            <button class="btn btn-sm btn-outline" id="btn-ent-lic-refresh">🔄 Kiểm tra lại</button>
            <button class="btn btn-sm btn-outline" id="btn-ent-sync-crl">🛡️ Đồng bộ CRL từ Portal</button>
            <button class="btn btn-sm btn-outline" id="btn-ent-copy-mac">📋 Copy MAC Máy chủ</button>
            <a id="ent-portal-account" class="btn btn-sm btn-outline" href="https://evonet-studio-portal.founder-27e.workers.dev/account" target="_blank" rel="noopener noreferrer" style="text-decoration:none;">👤 Quản lý máy (/account)</a>
            <a id="ent-portal-upgrade" class="btn btn-sm btn-ok" href="https://evonet-studio-portal.founder-27e.workers.dev/#checkout" target="_blank" rel="noopener noreferrer" style="text-decoration:none;">🌐 Mua / Gia hạn tại Portal</a>
          </div>
          <div style="border:1px solid var(--border);border-radius:10px;padding:0.75rem;margin-bottom:0.65rem;background:rgba(15,23,42,.35);">
            <div style="font-size:0.84rem;font-weight:700;margin-bottom:0.45rem;">⚡ Kích hoạt / Hủy kích hoạt 1-Click bằng Tài khoản EvoNet Portal</div>
            <div class="form-row">
              <div><label>Email Tài khoản Portal</label><input type="email" id="ent-acc-email" placeholder="you@company.vn" /></div>
              <div><label>Mật khẩu Portal</label><input type="password" id="ent-acc-pass" placeholder="Mật khẩu /account..." /></div>
              <div><label>Tên máy chủ</label><input type="text" id="ent-acc-devname" placeholder="VD: GPU-Server-01" /></div>
            </div>
            <div class="btn-row">
              <button class="btn btn-sm btn-ok" id="btn-ent-acc-activate">⚡ Kích hoạt máy này (Online)</button>
              <button class="btn btn-sm btn-danger" id="btn-ent-acc-deactivate">🔓 Hủy kích hoạt máy này (Chuyển máy)</button>
            </div>
          </div>
          <div class="field" style="margin-top:0.65rem;">
            <label>📤 Hoặc nạp <code>license.key</code> thủ công (Air-Gapped / Hot-Reload không cần restart)</label>
            <input type="file" id="ent-lic-file" accept=".key,.json,.txt" />
          </div>
          <div class="console" id="ent-lic-json" style="max-height:200px;">Đang kiểm tra chứng chỉ...</div>
        </div>

        <div class="card">
          <h3>🔐 Phiên RBAC SSO (HeThongXacThuc PBKDF2)</h3>
          <div class="form-row">
            <div><label>Tài khoản</label><input type="text" id="ent-user" value="admin@enterprise.com" /></div>
            <div><label>Mật khẩu</label><input type="password" id="ent-pass" placeholder="Nhập mật khẩu SSO..." /></div>
          </div>
          <div class="btn-row">
            <button class="btn btn-ok" id="btn-ent-login">🔓 Đăng nhập SSO</button>
            <button class="btn btn-outline" id="btn-ent-me">👤 Kiểm tra Token</button>
            <button class="btn btn-danger btn-sm" id="btn-ent-logout">🚪 Đăng xuất &amp; Thu hồi Token</button>
          </div>

          <h3 style="margin-top:1rem;">🔑 Đổi Mật khẩu Tài khoản Hiện tại</h3>
          <div class="form-row">
            <div><label>Mật khẩu cũ</label><input type="password" id="ent-old-pw" /></div>
            <div><label>Mật khẩu mới</label><input type="password" id="ent-new-pw" /></div>
            <div style="display:flex;align-items:flex-end;"><button class="btn btn-sm" id="btn-ent-chpw">💾 Đổi mật khẩu</button></div>
          </div>
          <div class="console" id="ent-auth-out" style="margin-top:0.75rem;max-height:150px;">Chưa đăng nhập phiên quản trị Enterprise.</div>
        </div>
      </div>
    </div>

    <!-- Sub 2: User & Role Management (CRUD) -->
    <div class="subpanel" id="sub-ent-users">
      <div class="grid-2">
        <div class="card">
          <h3>➕ Tạo Tài khoản Người dùng mới (Admin Only)</h3>
          <div class="form-row">
            <div><label>Tên đăng nhập / Email</label><input type="text" id="usr-new-name" placeholder="dev01@company.vn" /></div>
            <div><label>Mật khẩu</label><input type="password" id="usr-new-pw" placeholder="Tối thiểu 8 ký tự" /></div>
            <div>
              <label>Vai trò RBAC</label>
              <select id="usr-new-role">
                <option value="developer">developer (Data/Train/RAG/Eval)</option>
                <option value="viewer">viewer (Chỉ đọc &amp; Truy vấn)</option>
                <option value="admin">admin (Toàn quyền)</option>
              </select>
            </div>
          </div>
          <div class="btn-row">
            <button class="btn btn-ok" id="btn-usr-create">➕ Tạo User</button>
            <button class="btn btn-outline" id="btn-usr-refresh">🔄 Tải danh sách</button>
          </div>
        </div>

        <div class="card">
          <h3>👥 Danh sách Tài khoản Hệ thống (PBKDF2)</h3>
          <div class="table-wrap" style="max-height:310px;overflow:auto;">
            <table>
              <thead><tr><th>Tài khoản</th><th>Vai trò</th><th>Thao tác</th></tr></thead>
              <tbody id="ent-users-tbody"><tr><td colspan="3">Bấm Tải danh sách (yêu cầu quyền Admin).</td></tr></tbody>
            </table>
          </div>
        </div>
      </div>
    </div>

    <!-- Sub 3: Persistent API Keys (SQLite) + Revoke + Real Gateway /api/v1/chat/completions -->
    <div class="subpanel" id="sub-ent-keys">
      <div class="grid-2">
        <div class="card">
          <h3>➕ Cấp phát API Key Bền vững (SQLite + Token Quota)</h3>
          <div class="form-row">
            <div><label>Phòng ban (Department)</label><input type="text" id="ent-key-dept" value="AI-Engineering" /></div>
            <div><label>Token Quota</label><input type="number" id="ent-key-quota" value="500000" min="100" step="1000" /></div>
            <div><label>Gắn Tenant ID (để trống = Global-only)</label><input type="text" id="ent-key-tenant" placeholder="VD: tenant_alpha hoặc *" /></div>
          </div>
          <div class="btn-row">
            <button class="btn btn-ok" id="btn-ent-key-create">🔑 Tạo API Key mới</button>
            <button class="btn btn-outline" id="btn-ent-key-refresh">🔄 Tải danh sách Keys</button>
          </div>

          <h3 style="margin-top:1.1rem;">⚡ Thử nghiệm Real Enterprise Gateway (/api/v1/chat/completions)</h3>
          <div class="form-row">
            <div><label>X-API-Key</label><input type="text" id="ent-test-key" placeholder="Dán API Key vừa tạo ở trên..." /></div>
            <div><label>Tenant ID (tùy chọn để dùng RAG riêng)</label><input type="text" id="ent-test-tenant" placeholder="Để trống nếu không gắn tenant" /></div>
          </div>
          <div class="field">
            <label>Câu hỏi gửi Gateway (tự động che PII &amp; qua AI Firewall)</label>
            <input type="text" id="ent-test-prompt" value="Khách hàng SĐT 0912345678 hỏi về chính sách bảo mật dữ liệu." />
          </div>
          <div class="check-row">
            <label class="check-label"><input type="checkbox" id="ent-test-pii" checked /> 🛡️ Tự động ẩn PII trước khi suy luận</label>
          </div>
          <div class="btn-row">
            <button class="btn" id="btn-ent-test-chat">🚀 Gọi Chat Completions thật</button>
          </div>
          <div class="console" id="ent-key-out" style="margin-top:0.65rem;max-height:180px;">Sẵn sàng...</div>
        </div>

        <div class="card">
          <h3>📋 Danh sách API Keys (SQLite Persistent)</h3>
          <div class="table-wrap" style="max-height:420px;overflow:auto;">
            <table>
              <thead><tr><th>API Key</th><th>Phòng ban</th><th>Đã dùng / Quota</th><th>Thao tác</th></tr></thead>
              <tbody id="ent-keys-tbody"><tr><td colspan="4">Đăng nhập Admin rồi bấm Tải danh sách Keys.</td></tr></tbody>
            </table>
          </div>
        </div>
      </div>
    </div>

    <!-- Sub 4: Multi-Tenant Isolated RAG (.vaidb) & Audit Logs -->
    <div class="subpanel" id="sub-ent-tenants">
      <div class="grid-2">
        <div class="card">
          <h3>🏢 Multi-Tenant SaaS &amp; Cô lập Kho Tri thức (.vaidb riêng)</h3>
          <div class="form-row">
            <div><label>Tên Tenant mới</label><input type="text" id="ent-ten-name" placeholder="VD: Khối Pháp Chế" /></div>
            <div>
              <label>Gói (Tier)</label>
              <select id="ent-ten-tier">
                <option value="enterprise">enterprise</option>
                <option value="pro">pro</option>
                <option value="starter">starter</option>
              </select>
            </div>
            <div style="display:flex;align-items:flex-end;"><button class="btn btn-ok" id="btn-ent-ten-create">➕ Tạo</button></div>
          </div>
          <div class="btn-row">
            <button class="btn btn-outline btn-sm" id="btn-ent-ten-refresh">🔄 Tải danh sách Tenants</button>
          </div>

          <h3 style="margin-top:1rem;">🔒 Kiểm chứng Cô lập Dữ liệu Tenant RAG</h3>
          <div class="form-row">
            <div><label>Tenant ID</label><input type="text" id="ten-rag-id" value="tenant_alpha" /></div>
            <div><label>Mã tài liệu</label><input type="text" id="ten-rag-doc" value="secret_policy" /></div>
          </div>
          <div class="field">
            <label>Tài liệu nội bộ của Tenant</label>
            <input type="text" id="ten-rag-text" value="Mức phụ cấp riêng của Tenant Alpha năm 2026 là 5.000.000 VNĐ/tháng." />
          </div>
          <div class="form-row">
            <div style="grid-column:span 2;"><label>Câu hỏi kiểm thử Tenant</label><input type="text" id="ten-rag-q" value="Mức phụ cấp của Tenant Alpha là bao nhiêu?" /></div>
          </div>
          <div class="btn-row">
            <button class="btn btn-sm btn-ok" id="btn-ten-rag-ingest">📥 Nạp vào Tenant</button>
            <button class="btn btn-sm" id="btn-ten-rag-query">🔍 Truy vấn Tenant</button>
          </div>
          <div class="console" id="ent-ten-out" style="margin-top:0.75rem;max-height:200px;">Sẵn sàng...</div>
        </div>

        <div class="card">
          <h3>
            <span>📜 Nhật ký Kiểm toán (NhatKyHoatDong)</span>
            <button class="btn btn-sm btn-outline" id="btn-ent-audit-refresh">🔄 Tải Audit Logs</button>
          </h3>
          <div class="table-wrap" style="max-height:460px;overflow:auto;">
            <table>
              <thead><tr><th>Thời gian</th><th>Sự kiện</th><th>Người dùng</th><th>Mô tả</th></tr></thead>
              <tbody id="ent-audit-tbody"><tr><td colspan="4">Đăng nhập Admin để tải Audit Logs.</td></tr></tbody>
            </table>
          </div>
        </div>
      </div>
    </div>

    <!-- Sub 5: Enterprise Auto PII Masker -->
    <div class="subpanel" id="sub-ent-pii">
      <div class="card">
        <h3>🛡️ Enterprise Auto PII Masker (DataSanitizer v31.3.0 + Regex Bảo vệ)</h3>
        <div class="field">
          <label>Văn bản đầu vào chứa dữ liệu nhạy cảm (CCCD, SĐT, Email, IP, Họ tên)</label>
          <textarea id="ent-pii-in" rows="4">Khách hàng Ông Nguyễn Văn An, email an.nguyen@company.vn, SĐT 0912345678, CCCD 001098123456, IP nội bộ 10.24.8.15 yêu cầu tra cứu hợp đồng.</textarea>
        </div>
        <div class="btn-row">
          <button class="btn btn-ok" id="btn-ent-pii-run">🛡️ Quét &amp; Che giấu PII</button>
        </div>
        <div class="grid-2" style="margin-top:0.85rem;">
          <div>
            <label>Văn bản đã làm sạch (Masked Output)</label>
            <div class="console" id="ent-pii-masked" style="min-height:130px;">--</div>
          </div>
          <div>
            <label>Báo cáo Thực thể Phát hiện (DataSanitizer Scan)</label>
            <div class="console" id="ent-pii-scan" style="min-height:130px;">--</div>
          </div>
        </div>
      </div>
    </div>
  `;

  bindSubtabs(root);

  let currentMachineMac = "";

  const loadLicenseAndSecurity = async () => {
    try {
      const r = await apiGet("/api/enterprise/license");
      const lic = r.license || {};
      const valid = Boolean(r.valid);
      currentMachineMac = r.machine_mac || "";
      const upLink = root.querySelector("#ent-portal-upgrade");
      if (upLink && r.upgrade_url) {
        upLink.href = r.upgrade_url;
      }
      const accLink = root.querySelector("#ent-portal-account");
      if (accLink && r.account_url) {
        accLink.href = r.account_url;
      }
      root.querySelector("#ent-lic-cards").innerHTML = `
        <div class="metric-card">
          <div class="metric-label">Bản quyền Schnorr</div>
          <div class="metric-val"><span class="chip ${valid ? "chip-ok" : "chip-danger"}">${valid ? "VALID" : "INVALID"}</span></div>
        </div>
        <div class="metric-card">
          <div class="metric-label">Tổ chức</div>
          <div class="metric-val" style="font-size:0.95rem;">${esc(lic.company_name || "Enterprise")}</div>
        </div>
        <div class="metric-card">
          <div class="metric-label">MAC Máy chủ</div>
          <div class="metric-val" style="font-size:0.82rem;"><code>${esc(currentMachineMac || lic.mac_address || "-")}</code></div>
        </div>
        <div class="metric-card">
          <div class="metric-label">Giới hạn Seats / Tenants</div>
          <div class="metric-val" style="font-size:0.95rem;">${esc(lic.max_users ?? 50)} / ${esc(lic.max_tenants ?? 10)}</div>
        </div>
      `;
      root.querySelector("#ent-lic-json").textContent = JSON.stringify(r, null, 2);

      if (getEntToken()) {
        try {
          const sec = await apiGet("/api/enterprise/security-status");
          const warnHtml = sec.using_default_admin_password
            ? `<span class="chip chip-warn">⚠️ Đang dùng mật khẩu Admin mặc định — hãy đặt EVONET_ADMIN_PASSWORD hoặc đổi mật khẩu ngay</span>`
            : `<span class="chip chip-ok">🔒 Admin password được bảo vệ qua ENV</span>`;
          root.querySelector("#ent-sec-banner").innerHTML = `
            <div style="display:flex;gap:0.45rem;flex-wrap:wrap;">
              <span class="chip chip-ok">🛡️ Global RBAC: ON</span>
              <span class="chip chip-info">💾 SQLite Keys: ${sec.total_api_keys}</span>
              <span class="chip chip-info">👥 Users: ${sec.total_users}</span>
              ${warnHtml}
            </div>
          `;
        } catch (_) {}
      }
    } catch (e) {
      root.querySelector("#ent-lic-json").textContent = `Không thể tải License: ${e.message}`;
    }
  };

  const loadProfile = async () => {
    if (!getEntToken()) {
      root.querySelector("#ent-auth-out").textContent = "Chưa có Bearer Token — hãy đăng nhập SSO ở trên.";
      return;
    }
    try {
      const r = await apiGet("/api/sso/me");
      root.querySelector("#ent-auth-out").textContent = JSON.stringify(r, null, 2);
    } catch (e) {
      root.querySelector("#ent-auth-out").textContent = `Token không hợp lệ hoặc hết hạn: ${e.message}`;
    }
  };

  const loadUsers = async () => {
    try {
      const r = await apiGet("/api/enterprise/users");
      const users = r.users || [];
      const tbody = root.querySelector("#ent-users-tbody");
      if (!users.length) {
        tbody.innerHTML = `<tr><td colspan="3">Không có người dùng nào.</td></tr>`;
        return;
      }
      tbody.innerHTML = users
        .map((u) => {
          const uname = u.ten_dang_nhap || u.username || "-";
          const role = u.vai_tro || u.role || "viewer";
          return `<tr>
            <td><code>${esc(uname)}</code></td>
            <td><span class="chip ${role === "admin" ? "chip-warn" : "chip-info"}">${esc(role)}</span></td>
            <td><button class="btn btn-sm btn-danger btn-del-usr" data-u="${esc(uname)}">🗑️ Xóa</button></td>
          </tr>`;
        })
        .join("");

      tbody.querySelectorAll(".btn-del-usr").forEach((b) => {
        b.onclick = async () => {
          try {
            await apiDelete(`/api/enterprise/users/${encodeURIComponent(b.dataset.u)}`);
            toast(`Đã xóa user '${b.dataset.u}'`, "ok");
            await loadUsers();
          } catch (e) {
            toast(e.message, "error");
          }
        };
      });
    } catch (e) {
      root.querySelector("#ent-users-tbody").innerHTML = `<tr><td colspan="3">${esc(e.message)}</td></tr>`;
    }
  };

  const loadKeys = async () => {
    try {
      const keysObj = await apiGet("/api/gateway/keys");
      const entries = Object.entries(keysObj || {});
      const tbody = root.querySelector("#ent-keys-tbody");
      if (!entries.length) {
        tbody.innerHTML = `<tr><td colspan="4">Chưa có API Key nào.</td></tr>`;
        return;
      }
      tbody.innerHTML = entries
        .map(([keyId, info]) => {
          const used = info.used ?? 0;
          const quota = info.quota ?? 0;
          const displayKey = info.key_prefix || `${keyId.slice(0, 16)}...`;
          return `<tr>
            <td><code>${esc(displayKey)}</code><br/><small style="color:var(--muted);">sha256: ${esc(keyId.slice(0, 12))}…</small></td>
            <td>${esc(info.department || "-")}${info.tenant_id ? `<br/><small>tenant: <code>${esc(info.tenant_id)}</code></small>` : ""}</td>
            <td>${used.toLocaleString()} / ${quota.toLocaleString()}</td>
            <td style="white-space:nowrap;">
              <button class="btn btn-sm btn-outline btn-copy-k" data-k="${esc(keyId)}" title="Copy Key Hash ID">📋</button>
              <button class="btn btn-sm btn-danger btn-rev-k" data-k="${esc(keyId)}" title="Thu hồi API Key">🗑️</button>
            </td>
          </tr>`;
        })
        .join("");

      tbody.querySelectorAll(".btn-copy-k").forEach((b) => {
        b.onclick = () => copyText(b.dataset.k, "Key Hash ID");
      });
      tbody.querySelectorAll(".btn-rev-k").forEach((b) => {
        b.onclick = async () => {
          try {
            await apiDelete(`/api/gateway/keys/${encodeURIComponent(b.dataset.k)}`);
            toast("Đã thu hồi API Key!", "ok");
            await loadKeys();
          } catch (e) {
            toast(e.message, "error");
          }
        };
      });
    } catch (e) {
      root.querySelector("#ent-keys-tbody").innerHTML = `<tr><td colspan="4">${esc(e.message)}</td></tr>`;
    }
  };

  const loadTenants = async () => {
    try {
      const r = await apiGet("/api/enterprise/tenants");
      root.querySelector("#ent-ten-out").textContent = JSON.stringify(r, null, 2);
    } catch (e) {
      root.querySelector("#ent-ten-out").textContent = `Lỗi tải Tenants: ${e.message}`;
    }
  };

  const loadAudit = async () => {
    try {
      const r = await apiGet("/api/enterprise/audit?limit=50");
      const logs = r.logs || [];
      const tbody = root.querySelector("#ent-audit-tbody");
      if (!logs.length) {
        tbody.innerHTML = `<tr><td colspan="4">Chưa có bản ghi kiểm toán.</td></tr>`;
        return;
      }
      tbody.innerHTML = logs
        .map((lg) => {
          const ts = lg.thoi_gian || lg.timestamp || "-";
          const ev = lg.hanh_dong || lg.event || lg.loai || "-";
          const usr = lg.nguoi_dung || lg.user || "-";
          const desc = lg.mo_ta || lg.detail || JSON.stringify(lg);
          return `<tr>
            <td><small>${esc(ts)}</small></td>
            <td><span class="chip chip-info">${esc(ev)}</span></td>
            <td>${esc(usr)}</td>
            <td>${esc(String(desc).slice(0, 120))}</td>
          </tr>`;
        })
        .join("");
    } catch (_) {}
  };

  root.querySelector("#btn-ent-lic-refresh").onclick = loadLicenseAndSecurity;
  root.querySelector("#btn-ent-copy-mac").onclick = () => copyText(currentMachineMac || "N/A", "MAC Máy chủ");
  root.querySelector("#btn-ent-acc-activate").onclick = async () => {
    const email = root.querySelector("#ent-acc-email").value.trim();
    const password = root.querySelector("#ent-acc-pass").value;
    const device_name = root.querySelector("#ent-acc-devname").value.trim();
    if (!email || !password) {
      toast("Vui lòng nhập Email & Mật khẩu tài khoản Portal.", "warn");
      return;
    }
    try {
      const r = await apiPost("/api/enterprise/license/activate-account", { email, password, device_name });
      toast(`✅ Đã kích hoạt máy (${r.active_devices}/${r.max_devices} thiết bị)!`, "ok");
      root.querySelector("#ent-acc-pass").value = "";
      await loadLicenseAndSecurity();
      await loadAudit();
    } catch (e) {
      toast(`Kích hoạt thất bại: ${e.message}`, "error");
    }
  };
  root.querySelector("#btn-ent-acc-deactivate").onclick = async () => {
    const email = root.querySelector("#ent-acc-email").value.trim();
    const password = root.querySelector("#ent-acc-pass").value;
    if (!email || !password) {
      toast("Vui lòng nhập Email & Mật khẩu tài khoản Portal để xác nhận hủy kích hoạt.", "warn");
      return;
    }
    if (!confirm("Xác nhận hủy kích hoạt máy chủ này? Slot thiết bị sẽ được giải phóng trên Portal để bạn chuyển sang máy mới.")) return;
    try {
      const r = await apiPost("/api/enterprise/license/deactivate-account", { email, password });
      toast(`🔓 Đã hủy kích hoạt máy này! Còn ${r.remaining_rebinds} lượt đổi máy.`, "ok");
      root.querySelector("#ent-acc-pass").value = "";
      await loadLicenseAndSecurity();
      await loadAudit();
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
  root.querySelector("#btn-ent-login").onclick = async () => {
    try {
      const r = await apiPost("/api/sso/login", {
        username: root.querySelector("#ent-user").value.trim(),
        password: root.querySelector("#ent-pass").value,
      });
      setEntToken(r.access_token);
      root.querySelector("#ent-auth-out").textContent = JSON.stringify(r, null, 2);
      toast(`Đăng nhập thành công: ${r.username} (${r.role})`, "ok");
      if (window.evoApp && window.evoApp.syncSession) await window.evoApp.syncSession();
      await Promise.all([loadLicenseAndSecurity(), loadUsers(), loadKeys(), loadTenants(), loadAudit()]);
    } catch (e) {
      toast(`SSO Login thất bại: ${e.message}`, "error");
    }
  };
  root.querySelector("#btn-ent-me").onclick = loadProfile;
  root.querySelector("#btn-ent-logout").onclick = async () => {
    try {
      if (getEntToken()) await apiPost("/api/sso/logout", {});
    } catch (_) {}
    setEntToken("");
    root.querySelector("#ent-auth-out").textContent = "Đã đăng xuất & thu hồi token.";
    toast("Đã đăng xuất.", "info");
    if (window.evoApp && window.evoApp.syncSession) await window.evoApp.syncSession();
  };
  root.querySelector("#btn-ent-chpw").onclick = async () => {
    try {
      const r = await apiPost("/api/sso/change-password", {
        old_password: root.querySelector("#ent-old-pw").value,
        new_password: root.querySelector("#ent-new-pw").value,
      });
      toast(`Đã đổi mật khẩu cho ${r.username}!`, "ok");
      root.querySelector("#ent-old-pw").value = "";
      root.querySelector("#ent-new-pw").value = "";
    } catch (e) {
      toast(e.message, "error");
    }
  };

  // Users CRUD
  root.querySelector("#btn-usr-refresh").onclick = loadUsers;
  root.querySelector("#btn-usr-create").onclick = async () => {
    try {
      const r = await apiPost("/api/enterprise/users", {
        username: root.querySelector("#usr-new-name").value.trim(),
        password: root.querySelector("#usr-new-pw").value,
        role: root.querySelector("#usr-new-role").value,
      });
      toast(`Đã tạo user '${r.username}' (${r.role})!`, "ok");
      root.querySelector("#usr-new-name").value = "";
      root.querySelector("#usr-new-pw").value = "";
      await Promise.all([loadUsers(), loadAudit()]);
    } catch (e) {
      toast(e.message, "error");
    }
  };

  // Keys & Real Gateway Chat
  root.querySelector("#btn-ent-key-refresh").onclick = loadKeys;
  root.querySelector("#btn-ent-key-create").onclick = async () => {
    try {
      const tidInput = root.querySelector("#ent-key-tenant");
      const r = await apiPost("/api/gateway/keys", {
        dept: root.querySelector("#ent-key-dept").value.trim(),
        quota: Number(root.querySelector("#ent-key-quota").value),
        tenant_id: tidInput && tidInput.value.trim() ? tidInput.value.trim() : null,
      });
      root.querySelector("#ent-key-out").textContent = JSON.stringify(r, null, 2);
      root.querySelector("#ent-test-key").value = r.api_key;
      toast("Đã tạo API Key SQLite Enterprise!", "ok");
      await Promise.all([loadKeys(), loadAudit()]);
    } catch (e) {
      toast(e.message, "error");
    }
  };

  root.querySelector("#btn-ent-test-chat").onclick = async () => {
    try {
      const key = root.querySelector("#ent-test-key").value.trim();
      const tid = root.querySelector("#ent-test-tenant").value.trim() || null;
      const r = await apiPost(
        "/api/v1/chat/completions",
        {
          model: "micro-core-edge",
          messages: [{ role: "user", content: root.querySelector("#ent-test-prompt").value }],
          mask_pii: root.querySelector("#ent-test-pii").checked,
          tenant_id: tid,
        },
        { "X-API-Key": key }
      );
      root.querySelector("#ent-key-out").textContent = JSON.stringify(r, null, 2);
      toast(`Gateway thành công (-${r.usage.total_tokens} tokens)!`, "ok");
      if (getEntToken()) await Promise.all([loadKeys(), loadAudit()]);
    } catch (e) {
      root.querySelector("#ent-key-out").textContent = `Gateway từ chối: ${e.message}`;
      toast(e.message, "error");
    }
  };

  // Tenants & Isolated Tenant RAG
  root.querySelector("#btn-ent-ten-refresh").onclick = loadTenants;
  root.querySelector("#btn-ent-ten-create").onclick = async () => {
    const name = root.querySelector("#ent-ten-name").value.trim();
    if (!name) return toast("Nhập tên Tenant Workspace!", "error");
    try {
      const r = await apiPost("/api/enterprise/tenants", {
        name,
        tier: root.querySelector("#ent-ten-tier").value,
      });
      toast(`Đã tạo Tenant '${name}' (${r.tenant_id})`, "ok");
      root.querySelector("#ten-rag-id").value = r.tenant_id;
      root.querySelector("#ent-ten-out").textContent = JSON.stringify(r, null, 2);
      await loadAudit();
    } catch (e) {
      toast(e.message, "error");
    }
  };
  root.querySelector("#btn-ten-rag-ingest").onclick = async () => {
    const tid = root.querySelector("#ten-rag-id").value.trim();
    try {
      const r = await apiPost(`/api/enterprise/tenants/${encodeURIComponent(tid)}/rag/ingest`, {
        doc_id: root.querySelector("#ten-rag-doc").value.trim(),
        text: root.querySelector("#ten-rag-text").value,
      });
      root.querySelector("#ent-ten-out").textContent = JSON.stringify(r, null, 2);
      toast(`Đã nạp tài liệu cô lập vào Tenant '${tid}'!`, "ok");
    } catch (e) {
      toast(e.message, "error");
    }
  };
  root.querySelector("#btn-ten-rag-query").onclick = async () => {
    const tid = root.querySelector("#ten-rag-id").value.trim();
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

  root.querySelector("#btn-ent-audit-refresh").onclick = loadAudit;

  root.querySelector("#btn-ent-pii-run").onclick = async () => {
    try {
      const r = await apiPost("/api/enterprise/pii-mask", { text: root.querySelector("#ent-pii-in").value });
      root.querySelector("#ent-pii-masked").textContent = r.masked_text || "";
      root.querySelector("#ent-pii-scan").textContent = JSON.stringify(r.scan || {}, null, 2);
      toast("Đã quét & ẩn dữ liệu PII!", "ok");
    } catch (e) {
      toast(`PII Mask: ${e.message}`, "error");
    }
  };

  await loadLicenseAndSecurity();
  if (getEntToken()) {
    await Promise.all([loadProfile(), loadUsers(), loadKeys(), loadTenants(), loadAudit()]);
  }
}
