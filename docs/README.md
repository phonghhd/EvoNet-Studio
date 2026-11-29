# 📚 EvoNet-Studio Pro v2 — Documentation Hub

Chào mừng bạn đến với Thư viện Tài liệu chính thức của **EvoNet-Studio Pro v2** — nền tảng LLMOps thuần gốc (**Pure Native — Zero-Gradio**) chạy trực tiếp trên framework [**`vietnamese-ai` v31.3.0**](https://github.com/phonghhd/vietnamese-ai).

## 📖 Dành cho Cộng Đồng (Open-Source Edition)
Phiên bản Open-Source (MIT License) cung cấp trọn vẹn vòng đời LLMOps cho cộng đồng nghiên cứu, sinh viên và kỹ sư AI: DataLake DVC, Data Defense/CDR, Fine-Tuning & Alignment (SFT/CPT/DPO/SimPO/ORPO/KTO/GRPO/BitLoRA/SafeLoop), RAG Studio `.vaidb` HNSW + GraphRAG + RAGAS, Agents/Swarm/DAG, Eval Gate 4 trục, Edge Model Hub 1-Click, Export GGUF v3/ONNX và 1-Click API Deployment.

👉 **[Xem Hướng Dẫn Sử Dụng Bản Open-Source](Open_Source_Guide.md)**

## 🏢 Dành cho Doanh Nghiệp (Enterprise Edition)
Phiên bản Enterprise mở khóa thêm phân khu **Enterprise Admin Console** trên Sidebar với chứng thư bản quyền ký số **Schnorr RFC5114** (khóa MAC phần cứng), xác thực **RBAC (PBKDF2)**, **Multi-Tenant SaaS**, **API Key Quota & Rate Limiting**, **Audit Logs**, **Auto PII Masking** và đóng gói bảo vệ mã nguồn **Cython Binary**.

👉 **[Xem Tài Liệu Vận Hành Bản Enterprise](Enterprise_Manual.md)**

---

## 🏗️ Kiến Trúc Cốt Lõi (v2 Pure Native)

1. **Lõi Framework `vietnamese-ai` v31.3.0:** Điều phối toàn bộ quy trình qua các module chuẩn hóa (`HoDuLieu`, `PhongThuDuLieu`, `KhienBaoVeHinhAnh`, `BoTinhChinhMoHinh`, `VongLapCanChinhAnToan`, `BoDieuPhoiTinhChinhXa`, `KhoTriThucVAIDB`, `DongCoSuyLuanEdge`, `HeThongSwarm`, `DongChayDAG`, `CongKiemDinhMoHinh`, `QuanLyMoHinh`, `QuanLyMoHinhEdge`, `XuatGGUF`, `XuatONNX`, `EvoNetGateway`, `TuongLuaBaoVeFramework`).
2. **Kiến trúc Web Studio Zero-Gradio & Air-Gapped:** Backend **FastAPI + Async JobManager + SSE Streaming** kết hợp giao diện **HTML/CSS/JS thuần** đóng gói hoàn toàn trong `evonet_studio/web/` (không dùng CDN ngoài).
3. **Vòng lặp Tự cải thiện (Data Flywheel & ViAlign-SafeLoop):** Thu thập phản hồi sản xuất (`/v1/feedback` hoặc LLM Arena), hiệu chỉnh câu trả lời lỗi tại Trạm Data Flywheel, lọc nhiễu 6 tín hiệu (`BoLocNhieuCapUuTien`), tinh chỉnh bằng DPO/SimPO/SafeLoop và kiểm định tự động bằng **Eval Gate 4 trục + Paired Bootstrap 95% CI** trước khi Promote lên Production.

*Cảm ơn bạn đã đồng hành cùng EvoNet-Studio & `vietnamese-ai`.*
