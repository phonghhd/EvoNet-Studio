# Chính Sách Bảo Mật (Security Policy)

## Các Phiên Bản Được Hỗ Trợ

| Phiên bản | Hỗ trợ bản vá bảo mật |
|---|---|
| `v2.x` (`vietnamese-ai >= 31.3.0`) | ✅ Đang hỗ trợ tích cực |
| `< v2.0` (Gradio legacy) | ❌ Đã ngừng hỗ trợ |

## Báo Cáo Lỗ Hổng Bảo Mật

Nếu bạn phát hiện lỗ hổng bảo mật (ví dụ: Path Traversal, Auth Bypass, XSS, rò rỉ khóa bí mật, hoặc lỗi xác thực chữ ký Schnorr):

1. **Vui lòng KHÔNG mở GitHub Issue công khai** khi lỗ hổng chưa được vá.
2. Gửi báo cáo chi tiết (kèm bước tái hiện và mức độ ảnh hưởng) tới:
   - Email: `founder@evonetai.cloud`
   - Hoặc sử dụng tính năng **GitHub Security Advisories** (*Security → Report a vulnerability*) trên kho mã nguồn.
3. Chúng tôi cam kết phản hồi xác nhận trong vòng **48 giờ** và phối hợp phát hành bản vá sớm nhất.

## Nguyên Tắc Triển Khai An Toàn

- **Bản Open-Source:** Khi công khai trên mạng nội bộ/Internet, luôn bật `--auth user:strong_password` và giới hạn `EVONET_CORS_ORIGINS`.
- **Bản Enterprise:** Luôn đặt `EVONET_ADMIN_PASSWORD` mạnh, không bật `EVONET_DEMO_ACCOUNTS=true` trên production, và sử dụng chế độ **Verify-Only** (`EVONET_LICENSE_PUBLIC_KEY`) — không bao giờ lưu Private Key ký bản quyền trên máy chủ khách hàng.
