import { apiGet, apiPost, bindSubtabs, copyText, esc, toast } from "./api.js";

const TOKEN_KEY = "evonet_ent_jwt";

function getToken() {
  return sessionStorage.getItem(TOKEN_KEY) || "";
}

function authHeaders() {
  const t = getToken();
  return t ? { Authorization: `Bearer ${t}` } : {};
}

export async function renderEnterprise(root) {
  root.innerHTML = `
    <div class="subtabs">
      <button class="subtab-btn active" data-sub="ent-auth">🔐 License &amp; RBAC SSO</button>
      <button class="subtab-btn" data-sub="ent-keys">🔑 API Keys &amp; Quota Gateway</button>
      <button class="subtab-btn" data-sub="ent-tenants">🏢 Multi-Tenant SaaS &amp; Audit</button>
      <button class="subtab-btn" data-sub="ent-pii">🛡️ Enterprise Auto PII Masker</button>
    </div>

    <!-- Sub 1: License & RBAC SSO -->
    <div class="subpanel active" id="sub-ent-auth">
      <div class="grid-2">
        <div class="card">
          <h3>📜 Bản quyền Schnorr RFC5114 (LicenseManager)</h3>
          <div id="ent-lic-cards" class="metric-grid"></div>
          <div class="console" id="ent-lic-json" style="max-height:220px;">Đang kiểm tra chứng chỉ...</div>
          <div class="btn-row">
            <button class="btn btn-sm btn-outline" id="btn-ent-lic-refresh">🔄 Kiểm tra lại License</button>
          </div>
        </div>

        <div class="card">
          <h3>🔐 Đăng nhập RBAC SSO (HeThongXacThuc PBKDF2)</h3>
          <div class="form-row">
            <div><label>Tài khoản</label><input type="text" id="ent-user" value="admin@enterprise.com" /></div>
            <div><label>Mật khẩu</label><input type="password" id="ent-pass" value="admin" /></div>
          </div>
          <div class="btn-row">
            <button class="btn btn-ok" id="btn-ent-login">🔓 Đăng nhập SSO</button>
            <button class="btn btn-outline" id="btn-ent-me">👤 Kiểm tra Token (/api/sso/me)</button>
            <button class="btn btn-danger btn-sm" id="btn-ent-logout">🚪 Đăng xuất</button>
          </div>
          <p class="subtitle" style="margin-top:0.55rem;">
            Tài khoản mặc định: <code>admin@enterprise.com / admin</code> (admin), <code>user@enterprise.com / user</code> (developer), <code>viewer@enterprise.com / viewer</code> (viewer).
          </p>
          <div class="console" id="ent-auth-out" style="margin-top:0.75rem;max-height:180px;">Chưa đăng nhập phiên quản trị Enterprise.</div>
        </div>
      </div>
    </div>

    <!-- Sub 2: API Keys & Quota Gateway -->
    <div class="subpanel" id="sub-ent-keys">
      <div class="grid-2">
        <div class="card">
          <h3>➕ Cấp phát API Key &amp; Token Quota</h3>
          <div class="form-row">
            <div><label>Phòng ban (Department)</label><input type="text" id="ent-key-dept" value="AI-Engineering" /></div>
            <div><label>Token Quota</label><input type="number" id="ent-key-quota" value="500000" min="100" step="1000" /></div>
          </div>
          <div class="btn-row">
            <button class="btn btn-ok" id="btn-ent-key-create">🔑 Tạo API Key mới</button>
            <button class="btn btn-outline" id="btn-ent-key-refresh">🔄 Tải danh sách Keys</button>
          </div>

          <h3 style="margin-top:1.1rem;">⚡ Thử nghiệm Gateway Inference (/api/v1/inference)</h3>
          <div class="form-row">
            <div style="grid-column:span 2;"><label>X-API-Key</label><input type="text" id="ent-test-key" value="evo_ent_test_key" /></div>
            <div style="display:flex;align-items:flex-end;"><button class="btn" id="btn-ent-test-inf">🚀 Gọi Inference</button></div>
          </div>
          <div class="console" id="ent-key-out" style="margin-top:0.65rem;max-height:170px;">Sẵn sàng...</div>
        </div>

        <div class="card">
          <h3>📋 Danh sách API Keys &amp; Mức sử dụng</h3>
          <div class="table-wrap">
            <table>
              <thead><tr><th>API Key</th><th>Phòng ban</th><th>Đã dùng / Quota</th><th>Thao tác</th></tr></thead>
              <tbody id="ent-keys-tbody"><tr><td colspan="4">Đăng nhập Admin rồi bấm Tải danh sách Keys.</td></tr></tbody>
            </table>
          </div>
        </div>
      </div>
    </div>

    <!-- Sub 3: Multi-Tenant SaaS & Audit -->
    <div class="subpanel" id="sub-ent-tenants">
      <div class="grid-2">
        <div class="card">
          <h3>🏢 Multi-Tenant SaaS Workspaces (NenTangDichVu)</h3>
          <div class="form-row">
            <div><label>Tên Tenant Workspace</label><input type="text" id="ent-ten-name" placeholder="VD: Khối Pháp Chế &amp; Tài Chính" /></div>
            <div>
              <label>Gói dịch vụ (Tier)</label>
              <select id="ent-ten-tier">
                <option value="enterprise">enterprise</option>
                <option value="pro">pro</option>
                <option value="starter">starter</option>
              </select>
            </div>
          </div>
          <div class="btn-row">
            <button class="btn btn-ok" id="btn-ent-ten-create">➕ Tạo Tenant</button>
            <button class="btn btn-outline" id="btn-ent-ten-refresh">🔄 Tải danh sách</button>
          </div>
          <div class="console" id="ent-ten-out" style="margin-top:0.75rem;max-height:250px;">Đăng nhập để xem danh sách Tenant...</div>
        </div>

        <div class="card">
          <h3>
            <span>📜 Nhật ký Kiểm toán (NhatKyHoatDong)</span>
            <button class="btn btn-sm btn-outline" id="btn-ent-audit-refresh">🔄 Tải Audit Logs</button>
          </h3>
          <div class="table-wrap" style="max-height:330px;overflow:auto;">
            <table>
              <thead><tr><th>Thời gian</th><th>Sự kiện</th><th>Người dùng</th><th>Mô tả</th></tr></thead>
              <tbody id="ent-audit-tbody"><tr><td colspan="4">Đăng nhập Admin để tải Audit Logs.</td></tr></tbody>
            </table>
          </div>
        </div>
      </div>
    </div>

    <!-- Sub 4: Enterprise Auto PII Masker -->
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

  const loadLicense = async () => {
    try {
      const r = await apiGet("/api/enterprise/license");
      const lic = r.license || {};
      const valid = Boolean(r.valid);
      root.querySelector("#ent-lic-cards").innerHTML = `
        <div class="metric-card">
          <div class="metric-label">Trạng thái Bản quyền</div>
          <div class="metric-val"><span class="chip ${valid ? "chip-ok" : "chip-danger"}">${valid ? "VALID" : "INVALID"}</span></div>
        </div>
        <div class="metric-card">
          <div class="metric-label">Tổ chức</div>
          <div class="metric-val" style="font-size:0.95rem;">${esc(lic.company_name || "Enterprise")}</div>
        </div>
        <div class="metric-card">
          <div class="metric-label">Thuật toán Chữ ký</div>
          <div class="metric-val" style="font-size:0.9rem;">${esc(lic.signature_scheme || "schnorr-rfc5114")}</div>
        </div>
        <div class="metric-card">
          <div class="metric-label">Hạn sử dụng</div>
          <div class="metric-val" style="font-size:0.9rem;">${esc(lic.expires_at || lic.expiry || "N/A")}</div>
        </div>
      `;
      root.querySelector("#ent-lic-json").textContent = JSON.stringify(r, null, 2);
    } catch (e) {
      root.querySelector("#ent-lic-json").textContent = `Không thể tải License (chỉ khả dụng trên app_enterprise.py): ${e.message}`;
    }
  };

  const loadProfile = async () => {
    if (!getToken()) {
      root.querySelector("#ent-auth-out").textContent = "Chưa có Bearer Token — hãy đăng nhập SSO ở trên.";
      return;
    }
    try {
      const r = await apiGet("/api/sso/me", authHeaders());
      root.querySelector("#ent-auth-out").textContent = JSON.stringify(r, null, 2);
    } catch (e) {
      root.querySelector("#ent-auth-out").textContent = `Token không hợp lệ hoặc hết hạn: ${e.message}`;
    }
  };

  const loadKeys = async () => {
    try {
      const keysObj = await apiGet("/api/gateway/keys", authHeaders());
      const entries = Object.entries(keysObj || {});
      const tbody = root.querySelector("#ent-keys-tbody");
      if (!entries.length) {
        tbody.innerHTML = `<tr><td colspan="4">Chưa có API Key nào.</td></tr>`;
        return;
      }
      tbody.innerHTML = entries
        .map(([k, info]) => {
          const used = info.used ?? 0;
          const quota = info.quota ?? 0;
          return `<tr>
            <td><code>${esc(k.slice(0, 22))}${k.length > 22 ? "..." : ""}</code></td>
            <td>${esc(info.department || "-")}</td>
            <td>${used.toLocaleString()} / ${quota.toLocaleString()}</td>
            <td>
              <button class="btn btn-sm btn-outline btn-copy-k" data-k="${esc(k)}">📋 Copy</button>
              <button class="btn btn-sm btn-outline btn-use-k" data-k="${esc(k)}">⚡ Dùng thử</button>
            </td>
          </tr>`;
        })
        .join("");

      tbody.querySelectorAll(".btn-copy-k").forEach((b) => {
        b.onclick = () => copyText(b.dataset.k, "API Key");
      });
      tbody.querySelectorAll(".btn-use-k").forEach((b) => {
        b.onclick = () => {
          root.querySelector("#ent-test-key").value = b.dataset.k;
          toast("Đã điền API Key vào ô thử nghiệm!", "info");
        };
      });
    } catch (e) {
      toast(`Keys: ${e.message}`, "error");
    }
  };

  const loadTenants = async () => {
    try {
      const r = await apiGet("/api/enterprise/tenants", authHeaders());
      root.querySelector("#ent-ten-out").textContent = JSON.stringify(r, null, 2);
    } catch (e) {
      root.querySelector("#ent-ten-out").textContent = `Lỗi tải Tenants: ${e.message}`;
    }
  };

  const loadAudit = async () => {
    try {
      const r = await apiGet("/api/enterprise/audit?limit=50", authHeaders());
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
    } catch (e) {
      toast(`Audit: ${e.message}`, "error");
    }
  };

  root.querySelector("#btn-ent-lic-refresh").onclick = loadLicense;
  root.querySelector("#btn-ent-login").onclick = async () => {
    try {
      const r = await apiPost("/api/sso/login", {
        username: root.querySelector("#ent-user").value.trim(),
        password: root.querySelector("#ent-pass").value,
      });
      sessionStorage.setItem(TOKEN_KEY, r.access_token);
      root.querySelector("#ent-auth-out").textContent = JSON.stringify(r, null, 2);
      toast(`Đăng nhập thành công: ${r.username} (${r.role})`, "ok");
      await Promise.all([loadKeys(), loadTenants(), loadAudit()]);
    } catch (e) {
      toast(`SSO Login thất bại: ${e.message}`, "error");
    }
  };
  root.querySelector("#btn-ent-me").onclick = loadProfile;
  root.querySelector("#btn-ent-logout").onclick = () => {
    sessionStorage.removeItem(TOKEN_KEY);
    root.querySelector("#ent-auth-out").textContent = "Đã đăng xuất khỏi phiên Enterprise.";
    toast("Đã đăng xuất.", "info");
  };

  root.querySelector("#btn-ent-key-refresh").onclick = loadKeys;
  root.querySelector("#btn-ent-key-create").onclick = async () => {
    try {
      const r = await apiPost(
        "/api/gateway/keys",
        {
          dept: root.querySelector("#ent-key-dept").value.trim(),
          quota: Number(root.querySelector("#ent-key-quota").value),
        },
        authHeaders()
      );
      root.querySelector("#ent-key-out").textContent = JSON.stringify(r, null, 2);
      root.querySelector("#ent-test-key").value = r.api_key;
      toast("Đã tạo API Key Enterprise!", "ok");
      await loadKeys();
    } catch (e) {
      toast(e.message, "error");
    }
  };

  root.querySelector("#btn-ent-test-inf").onclick = async () => {
    try {
      const key = root.querySelector("#ent-test-key").value.trim();
      const r = await apiGet("/api/v1/inference", { "X-API-Key": key });
      root.querySelector("#ent-key-out").textContent = JSON.stringify(r, null, 2);
      toast("Gateway Inference thành công (-10 tokens)!", "ok");
      if (getToken()) await loadKeys();
    } catch (e) {
      root.querySelector("#ent-key-out").textContent = `Gateway từ chối: ${e.message}`;
      toast(e.message, "error");
    }
  };

  root.querySelector("#btn-ent-ten-refresh").onclick = loadTenants;
  root.querySelector("#btn-ent-ten-create").onclick = async () => {
    const name = root.querySelector("#ent-ten-name").value.trim();
    if (!name) return toast("Nhập tên Tenant Workspace!", "error");
    try {
      const r = await apiPost(
        "/api/enterprise/tenants",
        { name, tier: root.querySelector("#ent-ten-tier").value },
        authHeaders()
      );
      toast(`Đã tạo Tenant '${name}'`, "ok");
      root.querySelector("#ent-ten-out").textContent = JSON.stringify(r, null, 2);
      await loadTenants();
    } catch (e) {
      toast(e.message, "error");
    }
  };

  root.querySelector("#btn-ent-audit-refresh").onclick = loadAudit;

  root.querySelector("#btn-ent-pii-run").onclick = async () => {
    try {
      const r = await apiPost(
        "/api/enterprise/pii-mask",
        { text: root.querySelector("#ent-pii-in").value },
        authHeaders()
      );
      root.querySelector("#ent-pii-masked").textContent = r.masked_text || "";
      root.querySelector("#ent-pii-scan").textContent = JSON.stringify(r.scan || {}, null, 2);
      toast("Đã quét & ẩn dữ liệu PII!", "ok");
    } catch (e) {
      toast(`PII Mask (cần đăng nhập SSO trước): ${e.message}`, "error");
    }
  };

  await loadLicense();
  if (getToken()) {
    await Promise.all([loadProfile(), loadKeys(), loadTenants(), loadAudit()]);
  }
}
