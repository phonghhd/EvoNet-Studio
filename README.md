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
- **Data Recipes 1-Click (PDF/TXT/MD/CSV → Dataset Fine-Tuning):** Kéo thả hoặc dán tài liệu thô để tự tách chunk và sinh tập **SFT Hỏi-Đáp**, **GRPO Reasoning (`<think>`)**, hoặc **DPO Pairs**, tự động ẩn PII/diệt Trojan Bidi và commit vào DataLake.
- **Data Synthesis (`SinhDuLieuTuDong` & `llm.wrappers`):** Sinh tập huấn luyện Alpaca/ChatML bằng chế độ Offline Self-Data hoặc kết nối Gemini (`google-genai`), OpenAI, Ollama, vLLM kèm nút **Fetch Models** tự động.

### 3. 🚀 Huấn luyện, Căn chỉnh & Cloud GPU Burst
- **Bộ tinh chỉnh hợp nhất (`BoTinhChinhMoHinh`) + Tối ưu Unsloth-Grade (`training_accelerator`):** Hỗ trợ đầy đủ **SFT**, **CPT**, **DPO**, **cDPO**, **SimPO** (-50% VRAM), **ORPO**, **KTO**, **GRPO**, **RLHF**, **Vision VLM**, **1.58-bit BitLoRA**, **DeepSpeed ZeRO-3**, kèm các công tắc tối ưu trực tiếp từ lõi `vietnamese-ai`: **`train_on_responses_only` (Mask Prompt `-100`)**, **Chunked Cross-Entropy (`HamMatMatPhanManh`)**, **Padding-Free Sequence Packing (`BoGopChuoi`)**, **GaLore Optimizer (`BoToiUuGaLore`)** và **Unsloth 2x** trên GPU.
- **Chat Template Visual Debugger, GRPO Reward Studio & Speed Benchmark:** Xem trước từng phân đoạn **Prompt bị Mask vs Assistant tính Loss** (`ChatML`, `Llama-3`, `Gemma`, `DeepSeek-R1`, `Alpaca`), dựng & chấm thử **GRPO Reward + Group Relative Advantage** trực tiếp trên nhiều ứng viên, và chạy vi-benchmark tốc độ phần cứng/KV-Cache.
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
- **Base vs Fine-Tuned Playground, LLM Arena & Data Flywheel Correction Station:** So sánh song song **Base Model vs Checkpoint/LoRA vừa train** với bộ chỉnh nóng `Temperature / Top-P / Min-P / Repeat Penalty` và đo `tok/s`, bảng chọn log lỗi (`score = -1`) để hiệu chỉnh `Chosen/Rejected`, và lọc nhiễu 6 tín hiệu (`BoLocNhieuCapUuTien`).

### 6. ⚡ Eval Gate, Model Registry, Edge Hub, Export & 1-Click Deployment
- **Eval Gate 4 trục + Paired Bootstrap 95% CI (`CongKiemDinhMoHinh`):** Hiển thị trực quan badge `PROMOTE`/`REJECT`, khoảng tin cậy 95% CI và 5 thẻ điểm kiểm định.
- **Đánh giá Thống kê, LLM-as-a-Judge & Academic Benchmarks:** Hỗ trợ `Perplexity`, `ROUGE-L`, `LLM-as-a-Judge` (thang 1-10), `BenchmarkRunner` tiếng Việt, `BoDoLuongDoiDau` và `lm-eval` (`mmlu`, `gsm8k`, `arc`, `hellaswag`, `truthfulqa`).
- **AI Firewall & Red-Team (`TuongLuaBaoVeFramework`, `RedTeamSimulator`):** Chống Prompt Injection/Jailbreak bằng Aho-Corasick tốc độ cao.
- **Model Registry (`QuanLyMoHinh`), LoRA Manager & Edge Model Hub 1-Click (`QuanLyMoHinhEdge`):** Quản lý version (`Register`/`Promote`/`Rollback`), bảng LoRA tương tác (`→ Dùng cho Merge` / `→ Thêm vào MoE`), và danh mục tải nhanh mô hình GGUF tiếng Việt gợi ý theo RAM máy.
- **LoRA Merging, Multi-Quant GGUF Matrix (`q4_k_m`/`q5_k_m`/`q8_0`/`f16`), ONNX (`XuatONNX`), Storage Manager & Cloud Sync:** Gộp LoRA vào base model, xuất đồng loạt nhiều mức GGUF v3/ONNX, quản lý & dọn dung lượng checkpoints an toàn trong sandbox, đẩy lên HuggingFace Hub/Ollama và sao lưu/khôi phục `outputs/`.
- **1-Click API Server (`EvoNetGateway`) & IDE Coding Agent Bridge:** Triển khai chuẩn OpenAI (`/v1/chat/completions` SSE Streaming, `/v1/feedback`, `/metrics`) kèm cấu hình copy 1-click cho **Python, cURL, Cursor, Continue.dev, Cline và Claude Code / Aider**.

---

## 💼 So Sánh Phiên Bản Open-Source vs Enterprise

| Tính năng | Open-Source (MIT — Miễn phí) | Enterprise Edition (Thương mại) |
|---|---|---|
| 6 phân khu LLMOps Pure Native (Data Defense, Train, RAG `.vaidb`, Agents/DAG, Eval Gate, Deploy) | ✅ Đầy đủ | ✅ Đầy đủ |
| 1-Click OpenAI API Server (SSE Streaming + `--api-key`) & HTTP Basic Auth | ✅ Có sẵn | ✅ Nâng cấp Real Gateway |
| Global RBAC Middleware (`admin`/`developer`/`viewer`) + Quản trị User PBKDF2 | ❌ | ✅ Bắt buộc trên mọi `/api/*` |
| Chứng thư bản quyền **Schnorr RFC5114** (Verify-Only, Hot-Reload, Signed CRL) | ❌ | ✅ 1 máy (Pro Personal) / tối đa 5 máy (Team/Enterprise) |
| Tài khoản Khách hàng (`/account`) tự gỡ máy cũ → kích hoạt máy mới 1-Click | ❌ | ✅ Quản lý Device Slots & CRL tức thì |
| SQLite Persistent API Keys + Token Quota + Auto PII Masking + AI Firewall Gateway | ❌ | ✅ `/api/v1/chat/completions` |
| Multi-Tenant Cô lập kho `.vaidb` & GraphRAG riêng theo phòng ban + Audit Logs | ❌ | ✅ Cô lập tuyệt đối |
| Đóng gói nhị phân Cython & Hỗ trợ triển khai Air-Gapped / SLA Doanh nghiệp | ❌ | ✅ Có sẵn |

> 🌐 **Cổng Dùng Thử 14 Ngày & Cấp Chứng Thư Pro / Enterprise Tự Động 24/7 (VietQR / SePay):**
> [**https://evonet-studio-portal.founder-27e.workers.dev**](https://evonet-studio-portal.founder-27e.workers.dev)
> *(Bấm **🏢 Nâng cấp Pro / Enterprise** hoặc **👤 Tài khoản & Quản lý máy** ở góc dưới Sidebar để sang thẳng Portal D1 tự điền sẵn MAC — đăng nhập / nhận Dùng thử 14 ngày rồi bấm **⚡ Kích hoạt Studio** là tự chuyển nóng sang Enterprise.)*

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

# Chạy bộ kiểm thử Smoke Tests công khai (CI)
pytest tests/ -v
```

---

## 🐳 Triển Khai Docker

```bash
# Bản Open-Source (Core/Edge mặc định — chạy mượt trên mọi máy CPU/macOS/Windows/Linux)
docker compose up -d --build

# Bản Open-Source kèm tăng tốc NVIDIA CUDA GPU
docker compose -f docker-compose.yml -f docker-compose.gpu.yml up -d --build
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
- [🤝 Hướng Dẫn Đóng Góp (Contributing)](CONTRIBUTING.md)
- [🛡️ Chính Sách Bảo Mật (Security)](SECURITY.md)

## 📜 License
Dự án phát hành theo giấy phép MIT — xem tệp [LICENSE](LICENSE).

---

## 💖 Ủng Hộ Dự Án (Donate)

- **Ngân hàng:** MB BANK
- **Số tài khoản:** 0948622661
- **Tên người thụ hưởng:** HUYNH DUONG PHONG
- **Nội dung:** Donate EvoNet Studio

<img src="QR.jpg" alt="QR Code Donate" width="200"/>
