<div align="center">
  <h1>🚀 EvoNet-Studio Pro v2</h1>
  <p><b>Pure Native AI Fine-Tuning &amp; LLMOps Lifecycle Platform — Zero-Gradio</b></p>

  <img src="https://img.shields.io/badge/Python-3.10%2B-blue" alt="Python Version">
  <img src="https://img.shields.io/badge/License-MIT-green" alt="License">
  <img src="https://img.shields.io/badge/Framework-vietnamese--ai%20v31.3.0-red" alt="Framework">
  <img src="https://img.shields.io/badge/Architecture-Pure%20Native%20Zero--Gradio-purple" alt="Pure Native">
  <img src="https://img.shields.io/badge/Offline%20%2F%20Air--Gapped-Ready-10b981" alt="Air-Gapped Ready">
</div>

---

**EvoNet-Studio Pro v2** là nền tảng Web Studio quản trị toàn bộ vòng đời LLMOps thuần gốc (**Pure Native — Zero-Gradio**), được xây dựng trực tiếp trên sức mạnh của framework [**vietnamese-ai v31.3.0**](https://github.com/phonghhd/vietnamese-ai). Giao diện Dark Glassmorphism với **6 phân khu Sidebar** (tự động mở phân khu thứ 7 **Enterprise Admin** trên bản Doanh nghiệp) chạy trực tiếp trên **FastAPI + SSE Streaming**, hoàn toàn không phụ thuộc CDN ngoài và sẵn sàng triển khai On-Premise / Air-Gapped hoặc CPU/Edge Zero-GPU.

[![DOI](https://img.shields.io/badge/DOI-10.5281%2Fzenodo.20375290-blue?style=flat-square)](https://doi.org/10.5281/zenodo.20375290)

---

## ✨ 6 Phân Khu LLMOps Trên Lõi `vietnamese-ai` v31.3.0

### 1. 📊 Tổng quan & Giám sát Hệ thống
- **Zero-Dependency Monitoring:** Đo CPU/RAM trực tiếp qua `TheoDoiHeThong` (`/proc`) và GPU/VRAM/Nhiệt độ/Công suất qua `TheoDoiGPU` (NVML).
- **Cost Engine (`MayTinhTien`):** Ước tính chi phí điện năng thực (Watt → kWh → VNĐ) và chi phí thuê GPU (USD).
- **Async JobManager + SSE:** Mọi tác vụ nặng (Training, Agent Tuning, Synthesis, Benchmark, LoRA Merge, HF Push, Cloud Sync) chạy bất đồng bộ với `job_id`, tiến độ trực tiếp, log SSE thời gian thực và hỗ trợ hủy tác vụ.
- **Observability:** Xuất trực tiếp chỉ số **Prometheus** (`/api/metrics`) và báo cáo minh bạch ranh giới tính năng (`bao_cao_ranh_gioi_he_thong`).

### 2. 🧬 Dữ liệu, DataLake DVC & Data Defense
- **DataLake & DVC (`HoDuLieu`, `QuanLyPhienBan`):** Quản lý lịch sử phiên bản tập dữ liệu, nạp bộ mẫu tiếng Việt sẵn có, upload `.jsonl/.json/.csv` hoặc xem trước trực tiếp từ HuggingFace Hub.
- **Data Defense Đa tầng (`PhongThuDuLieu`, `CongChatLuongDauVao`, `KhienBaoVeHinhAnh`, `DataSanitizer`):**
  - Phát hiện & cô lập **Sleeper Backdoor / Split-Payload Poisoning**.
  - Tước bỏ ký tự độc hại **Unicode Trojan Bidi**, xóa trùng lặp/câu ngắn và tự động ẩn **PII/Secrets**.
  - Quét & khử độc ảnh **CDR** (Polyglot, Decompression Bomb, LSB Stego).
- **Data Synthesis (`SinhDuLieuTuDong` & `llm.wrappers`):** Sinh tập huấn luyện Alpaca/ChatML bằng chế độ Offline Self-Data hoặc kết nối Gemini (`google-genai`), OpenAI, Ollama, vLLM kèm nút **Fetch Models** tự động.

### 3. 🚀 Huấn luyện, Căn chỉnh & Cloud GPU Burst
- **Bộ tinh chỉnh hợp nhất (`BoTinhChinhMoHinh`):** Hỗ trợ đầy đủ **SFT**, **CPT**, **DPO**, **cDPO**, **SimPO** (-50% VRAM không cần reference model), **ORPO**, **KTO**, **GRPO** (chuỗi tư duy `<think>`), **RLHF**, **Vision VLM**, **1.58-bit BitLoRA (`BitLoRALinear`)**, **DeepSpeed ZeRO-3** (tự sinh `ds_config.json`), kèm **LoRA / DoRA / rsLoRA**, `Warmup Steps`, `Max Seq Length`, **Sequence Packing** và **Unsloth 2x** khi có CUDA GPU.
- **Dự toán VRAM (Anti-OOM Planner) & Training Presets:** Tự động tính toán VRAM dự kiến (Weights / LoRA / Activations) và gợi ý GPU trước khi bấm Train; nạp/lưu nhanh cấu hình Preset 1-click.
- **ViAlign-SafeLoop (`VongLapCanChinhAnToan`):** Vòng lặp căn chỉnh liên tục chống suy giảm: lọc nhiễu 6 tín hiệu + Replay Buffer chống quên + Eval Gate tự động rollback.
- **Cloud GPU Burst (`BoDieuPhoiTinhChinhXa`):** Lập kế hoạch Dry-Run hoặc đẩy tinh chỉnh từ xa lên **Modal Serverless GPU**, **SSH GPU nội bộ**, hoặc **Local Subprocess** với trần ngân sách USD và ẩn PII tự động.
- **Experiment Tracker (`TheoDoiThiNghiem`):** Bảng so sánh lịch sử thí nghiệm trực quan kèm biểu đồ Loss SSE và nút đăng ký nhanh **→ Model Registry**.

### 4. 📚 RAG Studio, `.vaidb` HNSW & Workspaces
- **Kho tri thức bền vững (`KhoTriThucVAIDB` + `RAGPipeline`):** Lưu trữ bền vững trong 1 tệp `.vaidb`, hỗ trợ nạp văn bản/PDF và xây dựng chỉ mục tìm kiếm lai **Hybrid + HNSW**.
- **GraphRAG thực (`GraphExtractor` + `NetworkXStore`):** Tự động trích xuất thực thể & quan hệ và vẽ đồ thị tri thức trực tiếp trên HTML5 Canvas.
- **Đánh giá RAGAS trực quan (`DanhGiaRAG`):** Hiển thị 5 thanh điểm trực quan (Tổng RAGAS, Faithfulness, Answer Relevancy, Context Precision, Context Recall) kèm thẻ trích dẫn nguồn.
- **Multi-Workspace (`QuanLyPhienChatWorkspace`):** Quản lý đa không gian làm việc, lịch sử hội thoại và xuất tập DPO từ phản hồi người dùng.

### 5. 🤖 Chat, Edge Inference, Agents & Workflow DAG
- **Chat Streaming & Edge Zero-GPU (`DongCoSuyLuanEdge`):** Chạy ngay trên CPU/Edge (GGUF mmap + BPE) hoặc kết nối Ollama, Gemini, OpenAI, vLLM, HuggingFace; tích hợp **MemGPT (`HethongNhoMemGPT`)** gắn `.vaidb` và RAG Grounding.
- **Auto-Prompt Optimizer (`MauPrompt`), Multi-Agent Swarm (`HeThongSwarm`) & Agent Tool-Calling Fine-Tuning:** Tối ưu System Prompt 4 phần, điều phối Planner → Executor → Reviewer, và tinh chỉnh Agent gọi công cụ theo chuẩn `ChatML`, `Llama-3-Instruct`, `OpenAI-JSON`.
- **LLMOps DAG Builder (`DongChayDAG`, `NutCongViec`, `StudioKeoTha`):** Dựng và thực thi pipeline DAG theo thứ tự topological cùng template Classic ML.
- **LLM Arena & Data Flywheel Correction Station:** So sánh mù A vs B (hỗ trợ đa Provider + nút Hòa/Tie), bảng chọn log lỗi (`score = -1`) để hiệu chỉnh thành cặp `Chosen/Rejected`, và lọc nhiễu 6 tín hiệu (`BoLocNhieuCapUuTien`).

### 6. ⚡ Eval Gate, Model Registry, Edge Hub, Export & 1-Click Deployment
- **Eval Gate 4 trục + Paired Bootstrap 95% CI (`CongKiemDinhMoHinh`):** Hiển thị trực quan badge `PROMOTE`/`REJECT`, khoảng tin cậy 95% CI và 5 thẻ điểm kiểm định.
- **Đánh giá Thống kê, LLM-as-a-Judge & Academic Benchmarks:** Hỗ trợ `Perplexity`, `ROUGE-L`, `LLM-as-a-Judge` (thang 1-10), `BenchmarkRunner` tiếng Việt, `BoDoLuongDoiDau` và `lm-eval` (`mmlu`, `gsm8k`, `arc`, `hellaswag`, `truthfulqa`).
- **AI Firewall & Red-Team (`TuongLuaBaoVeFramework`, `RedTeamSimulator`):** Chống Prompt Injection/Jailbreak bằng Aho-Corasick tốc độ cao.
- **Model Registry (`QuanLyMoHinh`), LoRA Manager & Edge Model Hub 1-Click (`QuanLyMoHinhEdge`):** Quản lý version (`Register`/`Promote`/`Rollback`), bảng LoRA tương tác (`→ Dùng cho Merge` / `→ Thêm vào MoE`), và danh mục tải nhanh mô hình GGUF tiếng Việt gợi ý theo RAM máy.
- **LoRA Merging, Export GGUF v3 (`XuatGGUF`) / ONNX (`XuatONNX`), HF Hub, Ollama & Cloud Sync:** Gộp LoRA vào base model, xuất GGUF v3/ONNX, đẩy lên HuggingFace Hub/Ollama, sao lưu/khôi phục `outputs/` an toàn bằng `tarfile` + `HfApi`.
- **1-Click API Server (`EvoNetGateway`):** Triển khai chuẩn OpenAI (`/v1/chat/completions`, `/v1/feedback`, `/metrics`) hỗ trợ engine `edge`/`native`/`vllm`, Multi-LoRA MoE an toàn đa luồng, Canary A/B thật kèm sẵn **Python & cURL Snippets** sao chép 1-click.

---

## 💼 Phiên Bản Doanh Nghiệp (Enterprise Edition)

Khi triển khai bản Enterprise (`app_enterprise.py`), Sidebar tự động mở phân khu thứ 7 **🏢 Enterprise Admin Console**:
- **Chứng thư bản quyền ký số Schnorr RFC5114 (`vietnamese_ai.crypto.schnorr`):** Chống giả mạo payload, khóa phần cứng theo địa chỉ MAC và kiểm tra hạn sử dụng.
- **Xác thực RBAC & Audit Log thật (`HeThongXacThuc`, `NhatKyHoatDong`):** Băm mật khẩu PBKDF2, phân quyền `admin`/`developer`/`viewer`, theo dõi nhật ký kiểm toán trực quan.
- **Multi-Tenant SaaS & API Gateway (`NenTangDichVu`, `BoGioiHanTocDo`):** Quản lý tenant theo gói dịch vụ, cấp phát API Key, hạn mức token và giới hạn tốc độ chống DDoS.
- **Auto PII Masking (`DataSanitizer`):** Ẩn danh dữ liệu nhạy cảm Việt Nam & quốc tế (CCCD, SĐT, Email, IP, Thẻ ngân hàng, Họ tên, Secrets).
- **Đóng gói Cython:** Biên dịch phân hệ Enterprise sang binary `.so` cho triển khai On-Premise.

---

## ⚙️ Cài Đặt & Khởi Chạy

EvoNet-Studio hỗ trợ cài đặt **phân tầng**: chạy ngay bản Core/Edge trên mọi máy (không cần GPU), và tùy chọn cài thêm GPU/DL stack khi triển khai trên máy chủ NVIDIA CUDA.

```bash
# 1. Clone mã nguồn
git clone https://github.com/phonghhd/EvoNet-Studio.git
cd EvoNet-Studio

# 2. Cài đặt môi trường Core + vietnamese-ai v31.3.0 (nhanh, nhẹ, Zero-Gradio)
bash setup.sh

# (Tùy chọn) Cài thêm tăng tốc GPU / Unsloth / vLLM / lm-eval (Linux CUDA, Python 3.10-3.13):
# bash setup.sh --gpu

# 3. Kích hoạt môi trường ảo
source venv/bin/activate

# 4. Khởi chạy EvoNet-Studio Pro (mặc định http://localhost:7860)
python3 app.py
```

### Tùy chọn dòng lệnh

```bash
# Chạy với bảo mật HTTP Basic Auth
python3 app.py --host 0.0.0.0 --port 7860 --auth admin:matkhau123

# Chạy chế độ hoàn toàn Offline / Air-Gapped
python3 app.py --offline

# Kiểm tra trạng thái API nhanh sau khi khởi động
curl http://127.0.0.1:7860/health
```

---

## 🐳 Triển Khai Docker

```bash
# Bản Open-Source (Core/Edge mặc định)
docker compose up -d --build

# Build kèm full GPU stack
docker build --build-arg INSTALL_GPU=true -t evonet-studio:gpu .
```

---

## 📁 Cấu Trúc Mã Nguồn

```text
EvoNet-Studio/
├── app.py                        # Entry point Open-Source (FastAPI + Uvicorn, cổng 7860)
├── evonet_studio/
│   ├── engine.py                 # Facade StudioEngine điều phối toàn bộ dịch vụ
│   ├── server.py                 # 1-Click Production API Server (EvoNetGateway, OpenAI-compatible)
│   ├── core/                     # StudioConfig & Async JobManager (SSE)
│   ├── services/                 # 7 domain services gọi trực tiếp vietnamese-ai v31.3.0
│   ├── api/app_factory.py        # Toàn bộ REST & SSE API endpoints
│   └── web/                      # Frontend HTML/CSS/JS thuần (Zero-CDN, Air-Gapped)
├── docs/                         # Tài liệu Open-Source & Enterprise
├── requirements.txt              # Gói Core/Edge nhẹ (Zero-Gradio)
├── requirements-gpu.txt          # Gói tăng tốc GPU tùy chọn (Unsloth, vLLM, lm-eval)
├── setup.sh                      # Script cài đặt phân tầng tự động
├── Dockerfile & docker-compose.yml
└── LICENSE                       # MIT License
```

---

## 📚 Tài Liệu Chính Thức

- [📚 Trung Tâm Tài Liệu (Documentation Hub)](docs/README.md)
- [📖 Hướng Dẫn Bản Open-Source](docs/Open_Source_Guide.md)
- [🏢 Tài Liệu Vận Hành Bản Enterprise](docs/Enterprise_Manual.md)

## 📜 License
Dự án phát hành theo giấy phép MIT — xem tệp [LICENSE](LICENSE).

---

## 💖 Ủng Hộ Dự Án (Donate)

- **Ngân hàng:** MB BANK
- **Số tài khoản:** 0948622661
- **Tên người thụ hưởng:** HUYNH DUONG PHONG
- **Nội dung:** Donate EvoNet Studio

<img src="QR.jpg" alt="QR Code Donate" width="200"/>
