# Hướng Dẫn Vận Hành EvoNet-Studio Enterprise v2 (`vietnamese-ai` v31.3.0)

Tài liệu này dành cho khách hàng Doanh nghiệp vận hành **EvoNet-Studio Enterprise v2** (Pure Native Zero-Gradio, bảo vệ bởi chữ ký mật mã Schnorr RFC5114 và Cython Binary).

## 1. Yêu Cầu Hệ Thống
- Hệ điều hành: Linux (Ubuntu 22.04/24.04 khuyến nghị)
- Python: 3.10+ (hoặc Docker + NVIDIA Container Toolkit cho GPU)
- RAM: Tối thiểu 16GB (32GB+ khi fine-tune GPU)
- Chứng thư bản quyền: tệp `license.key` được ký số bằng **Schnorr RFC5114** (`vietnamese_ai.crypto.schnorr`) và gắn địa chỉ MAC của máy chủ đích.

## 2. Khởi Chạy Enterprise Server

### Chạy bằng Docker (Khuyên dùng)
```bash
docker run -d \
  --gpus all \
  -p 8080:8080 \
  -p 8000:8000 \
  -v $(pwd)/license.key:/app/license.key \
  -v $(pwd)/data:/app/data \
  -v $(pwd)/outputs:/app/outputs \
  --name evonet-enterprise \
  evonet-enterprise:v2
```

### Chạy trực tiếp trong `venv`
```bash
source venv/bin/activate
python3 app_enterprise.py
```
Truy cập giao diện quản trị tại `http://<IP_SERVER>:8080`. Sidebar sẽ tự động mở thêm phân khu thứ 7 **🏢 Enterprise Admin Console**.

## 3. Các Tính Năng Bảo Mật & Doanh Nghiệp (v31.3.0 Native)
- **Giao diện Quản trị Doanh nghiệp (Enterprise Admin Console):** Theo dõi trạng thái bản quyền Schnorr, đăng nhập RBAC SSO, tạo/quản lý API Key & kiểm thử `/api/v1/inference`, tạo Multi-Tenant SaaS, tra cứu bảng Audit Logs và chạy thử Enterprise Auto PII Masker trực tiếp trên Web UI.
- **Chứng thư Bản quyền Ký số Schnorr RFC5114:** `LicenseManager` xác thực phương trình Schnorr `g^s == R * y^c (mod p)` trên payload JSON, chặn tuyệt đối mọi hành vi chỉnh sửa hạn sử dụng hoặc tên công ty, đồng thời khóa cứng theo địa chỉ MAC phần cứng.
- **Xác thực RBAC thật (`HeThongXacThuc`):** Quản lý tài khoản với mật khẩu băm PBKDF2-SHA256 và 3 vai trò chuẩn (`admin`, `developer`, `viewer`) qua `/api/sso/login` và `/api/sso/me`.
- **Nhật ký Kiểm toán (`NhatKyHoatDong`):** Ghi nhận tự động mọi thao tác đăng nhập, cấp/thu hồi API Key, tạo Tenant và sự kiện vượt ngưỡng rate limit tại `/api/enterprise/audit`.
- **Multi-Tenant SaaS (`NenTangDichVu`):** Tạo và quản lý không gian làm việc theo phòng ban/khách hàng tại `/api/enterprise/tenants`.
- **API Key Gateway & Rate Limiting (`BoGioiHanTocDo`):** Kiểm soát hạn mức request/phút và token quota qua `/api/gateway/keys` và `/api/v1/inference`.
- **Auto PII Masking (`DataSanitizer` + `AutoPIIMasker`):** Ẩn danh dữ liệu nhạy cảm (Tên người, SĐT VN/quốc tế, Email, IP, CCCD, Thẻ ngân hàng, Secrets) qua `/api/enterprise/pii-mask` và trong luồng làm sạch dữ liệu.
- **On-Premise Air-Gapped Ready:** Toàn bộ giao diện `evonet_studio/web/` đóng gói nội bộ, không phụ thuộc CDN bên ngoài.

## 4. Kiểm Tra Vận Hành & Sức Khỏe Hệ Thống
```bash
# Kiểm tra Health Endpoint
curl http://127.0.0.1:8080/health

# Kiểm tra trạng thái bản quyền Schnorr
curl http://127.0.0.1:8080/api/enterprise/license
```
*(Gói phát hành nội bộ đi kèm bộ kiểm thử tự động `qa_tests/` xác minh Schnorr License, RBAC & Audit Log, PII Masking, Data Defense/CDR, Eval Gate 4 trục, RAG `.vaidb` + RAGAS, Inference Server + AI Firewall và SaaS Portal.)*
