# Hướng Dẫn Vận Hành EvoNet-Studio Enterprise v2 (`vietnamese-ai` v31.3.0)

Tài liệu này dành cho khách hàng Doanh nghiệp vận hành **EvoNet-Studio Enterprise v2** (Pure Native Zero-Gradio, bảo vệ bởi chữ ký mật mã **Schnorr RFC5114** Verify-Only và Cython Binary).

> 🌐 **Cổng Cấp Phép & Gia Hạn Bản Quyền Tự Động 24/7:** `https://evonet-studio-portal.founder-27e.workers.dev`

## 1. Yêu Cầu Hệ Thống
- Hệ điều hành: Linux (Ubuntu 22.04/24.04 khuyến nghị), macOS hoặc Windows (Docker)
- Python: 3.10–3.12 (hoặc Docker; thêm NVIDIA Container Toolkit nếu chạy GPU)
- RAM: Tối thiểu 16GB (32GB+ khi fine-tune GPU)
- Chứng thư bản quyền: tệp `license.key` được ký số **Schnorr RFC5114** (`vietnamese_ai.crypto.schnorr`) gắn địa chỉ MAC máy chủ (hoặc `ANY` với gói Enterprise Unlimited).

## 2. Khởi Chạy & Kích Hoạt Enterprise (Cách A Docker GHCR & Cách B Python Cython `.whl`)

### Cách 1: Kích hoạt trực tiếp qua EvoNet Portal `/account` hoặc nạp `license.key` trong `python3 app.py`
1. Mở Studio: `python3 app.py` (`http://localhost:7860`).
2. Ở góc dưới Sidebar:
   - Bấm **🏢 Nâng cấp Pro / Enterprise** để xem bảng giá (gồm **Dùng thử 14 ngày 0 ₫**, **Pro Personal**, **Pro Team**, **Enterprise**) trên Portal (tự động điền sẵn địa chỉ MAC máy chủ).
   - Bấm **👤 Tài khoản & Quản lý máy** để đăng ký/đăng nhập trực tiếp trên Portal D1 (`/account`), nhận **Dùng thử 14 ngày** (chặn lặp MAC + Email cho đến khi Admin reset) hoặc bấm **⚡ Kích hoạt cho Studio đang mở** để tự gửi chứng thư về Studio và **chuyển nóng sang Enterprise**!
   - Hoặc bấm **🔑 Nạp `license.key` / Cài Runtime** trong Studio để tải lên file `license.key` (từ `.zip` / Air-Gapped) và cài tự động gói Cython `.whl` (Cách B) không cần Docker.

### Cách 2: Chạy bằng Docker Compose (Khuyên dùng cho Server / SME — GHCR Image)
Giải nén gói `.zip` từ Portal (đã bao gồm sẵn `license/license.key` và `docker-compose.enterprise.yml` trỏ tới `ghcr.io/phonghhd/evonet-enterprise:v2`), đổi `EVONET_ADMIN_PASSWORD` rồi chạy:

```bash
docker compose -f docker-compose.enterprise.yml up -d
```

Hoặc chạy lệnh `docker run` trực tiếp (mount thư mục `./license:/app/license` có quyền ghi để hỗ trợ **Hot-Reload `license.key`** ngay từ giao diện Admin):

```bash
mkdir -p license data outputs
cp license.key license/license.key

docker run -d \
  -p 8080:8080 \
  -p 8000:8000 \
  -e EVONET_LICENSE_FILE=/app/license/license.key \
  -e EVONET_LICENSE_PUBLIC_KEY="<PUBLIC_KEY_HEX_TU_PORTAL>" \
  -e EVONET_PORTAL_URL="https://evonet-studio-portal.founder-27e.workers.dev" \
  -e EVONET_CRL_URL="https://evonet-studio-portal.founder-27e.workers.dev/api/licenses/crl" \
  -e EVONET_ADMIN_PASSWORD="MatKhauQuanTriManh_2026!" \
  -v $(pwd)/license:/app/license \
  -v $(pwd)/data:/app/data \
  -v $(pwd)/outputs:/app/outputs \
  --name evonet-enterprise \
  ghcr.io/phonghhd/evonet-enterprise:v2
```

> 🔐 **Bảo mật mật khẩu mặc định:** Ở chế độ production (`EVONET_DEMO_ACCOUNTS=false`, mặc định), hệ thống **không tạo** tài khoản demo hay API Key mẫu. Nếu bạn không truyền `EVONET_ADMIN_PASSWORD`, máy chủ sẽ tự sinh một mật khẩu ngẫu nhiên mạnh cho `admin@enterprise.com` và in duy nhất 1 lần ra log khởi động.

### Chế độ Khởi động Chờ Kích hoạt (`EVONET_ALLOW_ACTIVATION_BOOT=true`) & Đổi Máy 1-Click
Khi muốn bật container trước rồi kích hoạt trực tuyến bằng tài khoản khách hàng (`/account`):
- Đặt `EVONET_ALLOW_ACTIVATION_BOOT=true`: hệ thống tạm khóa mọi API nghiệp vụ và Gateway (trả HTTP `402`), chỉ mở đăng nhập Admin và phân khu **🏢 Enterprise Admin Console**.
- **Kích hoạt 1-Click (Online):** Nhập Email & Mật khẩu tài khoản Portal (`POST /api/enterprise/license/activate-account`) — máy chủ tự kéo chứng thư Schnorr mới theo đúng slot thiết bị (`1 máy` cho Pro Personal, tối đa `5 máy` cho Pro Team / Enterprise), tự xác thực mật mã bằng `EVONET_LICENSE_PUBLIC_KEY` rồi mở khóa tức thì mà **không cần khởi động lại container**.
- **Đổi máy an toàn (Deactivate):** Bấm **🔓 Hủy kích hoạt máy này** (`POST /api/enterprise/license/deactivate-account`) hoặc gỡ máy cũ trên trang `https://evonet-studio-portal.founder-27e.workers.dev/account` — máy cũ tự xóa key cục bộ / bị đưa ngay vào **Signed CRL** (tự động đồng bộ nền định kỳ `EVONET_CRL_SYNC_INTERVAL_SEC`) và giải phóng slot để kích hoạt trên máy mới.
- **Air-Gapped / Offline:** Vẫn hỗ trợ tải `license.key` từ `/account` rồi nạp thủ công qua ô **📤 Hot-Reload `license.key`**.

## 3. Các Tính Năng Bảo Mật & Doanh Nghiệp (v31.3.0 Native)
- **Global RBAC Middleware & Enterprise SSO Login Overlay:** Chặn toàn bộ `/api/*` nếu chưa có Bearer Token hợp lệ; phân tách 3 vai trò (`viewer` chỉ đọc/truy vấn, `developer` chạy Data/Train/RAG/Eval, `admin` toàn quyền quản trị User/Keys/Deploy/Tenants/License).
- **Chứng thư Bản quyền Ký số Schnorr RFC5114 (Verify-Only + Signed CRL):** `LicenseManager` xác thực chữ ký Schnorr trên payload JSON chỉ bằng `EVONET_LICENSE_PUBLIC_KEY` (máy khách tuyệt đối không giữ Private Key), khóa cứng MAC (tự chuẩn hóa `:`/`-`), thực thi nghiêm giới hạn `max_users` và `max_tenants`, chống lùi đồng hồ và hỗ trợ đồng bộ danh sách thu hồi có chữ ký (**Signed CRL**) từ Portal (`POST /api/enterprise/license/sync-crl`, tự động fail-open cho mạng Air-Gapped trừ khi đặt `EVONET_STRICT_CRL=true`).
- **Xác thực RBAC thật (`HeThongXacThuc` PBKDF2-SHA256):** Hỗ trợ đăng nhập `/api/sso/login`, đăng xuất thu hồi token `/api/sso/logout`, đổi mật khẩu `/api/sso/change-password`, quản trị `/api/enterprise/users`.
- **Real Enterprise Inference Gateway (`POST /api/v1/chat/completions`) & SQLite Key Store:** Lưu API Key + Token Quota bền vững trên SQLite (`GET/POST/DELETE /api/gateway/keys`), tự động ẩn PII qua `AutoPIIMasker`, lọc Prompt Injection qua `TuongLuaAI`, trừ đúng token thực tế và ghi **Audit Log** (`NhatKyHoatDong`).
- **Multi-Tenant Cô lập Dữ liệu thật (`TenantIsolationManager` + `NenTangDichVu`):** Tách hoàn toàn kho `.vaidb` và GraphRAG cho từng `tenant_id` tại `/api/enterprise/tenants/{tenant_id}/rag/*`.
- **On-Premise Air-Gapped Ready:** Toàn bộ giao diện `evonet_studio/web/` đóng gói nội bộ, không phụ thuộc CDN bên ngoài.

## 4. Kiểm Tra Vận Hành & Sức Khỏe Hệ Thống
```bash
# Kiểm tra Health Endpoint
curl http://127.0.0.1:8080/health

# Kiểm tra trạng thái bản quyền Schnorr & địa chỉ MAC máy chủ
curl http://127.0.0.1:8080/api/enterprise/license
```
