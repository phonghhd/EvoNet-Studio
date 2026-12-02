# Hướng Dẫn Đóng Góp cho EvoNet-Studio (Contributing Guide)

Cảm ơn bạn đã quan tâm và đóng góp cho **EvoNet-Studio Pro v2** (Pure Native LLMOps Platform trên lõi `vietnamese-ai` v31.3.0)!

## 1. Thiết lập môi trường phát triển

```bash
git clone https://github.com/phonghhd/EvoNet-Studio.git
cd EvoNet-Studio
bash setup.sh
source venv/bin/activate
```

## 2. Nguyên tắc kiến trúc dự án

- **Zero-Gradio & Zero-CDN:** Toàn bộ giao diện (`evonet_studio/web/`) dùng HTML/CSS/ES Modules thuần để đảm bảo chạy ổn định trong môi trường **Offline / Air-Gapped**. Không thêm dependency CDN bên ngoài hoặc Gradio.
- **Tái sử dụng lõi `vietnamese-ai`:** Mọi thuật toán Fine-Tuning, Data Defense, RAG `.vaidb`, Edge Inference, Eval Gate và Firewall phải gọi trực tiếp các mô-đun của `vietnamese-ai>=31.3.0` thông qua tầng `evonet_studio/services/`.
- **An toàn đường dẫn (Path Sandbox):** Mọi endpoint đọc/ghi tệp phải đi qua `StudioConfig.resolve_safe_path()` hoặc `StudioConfig.resolve_download_path()` để ngăn Path Traversal.
- **Không commit bí mật:** Không đưa API keys, `.env`, dữ liệu cá nhân hay đường dẫn máy cục bộ vào commit.

## 3. Kiểm thử trước khi tạo Pull Request

```bash
# 1. Kiểm tra cú pháp JavaScript Frontend
for f in evonet_studio/web/js/*.js; do node --check "$f"; done

# 2. Chạy bộ kiểm thử Smoke Tests công khai
pytest tests/ -v

# 3. Kiểm tra không có import Gradio
! grep -rn "import gradio" app.py evonet_studio/
```

## 4. Quy trình gửi Pull Request

1. Tạo nhánh mới từ `main` (`feat/...`, `fix/...`, `docs/...`).
2. Viết commit rõ ràng, bám sát phạm vi thay đổi và cập nhật test tương ứng trong `tests/`.
3. Mở Pull Request mô tả rõ bài toán, cách kiểm thử và đính kèm ảnh chụp màn hình nếu thay đổi giao diện.
