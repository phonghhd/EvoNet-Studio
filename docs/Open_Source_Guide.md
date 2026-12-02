# Hướng Dẫn Sử Dụng EvoNet-Studio Pro v2 (Bản Open-Source — Pure Native `vietnamese-ai` v31.3.0)

Chào mừng bạn đến với **EvoNet-Studio Pro v2**, nền tảng LLMOps thuần gốc không còn phụ thuộc Gradio, vận hành trực tiếp trên framework **`vietnamese-ai` v31.3.0**.

## 1. Cài Đặt Môi Trường

```bash
git clone https://github.com/phonghhd/EvoNet-Studio.git
cd EvoNet-Studio

# Cài đặt bản Core/Edge (nhẹ, chạy được ngay trên CPU/Laptop)
bash setup.sh

# Hoặc cài thêm gói GPU (PyTorch, Unsloth, vLLM, lm-eval) trên máy Linux có NVIDIA CUDA (Python 3.10-3.13)
bash setup.sh --gpu

source venv/bin/activate
```

## 2. Khởi Chạy Giao Diện Web Studio Pro

```bash
# Mặc định tại http://localhost:7860
python3 app.py

# Bật mật khẩu bảo vệ HTTP Basic Auth
python3 app.py --host 0.0.0.0 --port 7860 --auth admin:matkhau123

# Bật chế độ Offline / Air-Gapped hoàn toàn
python3 app.py --offline
```

Kiểm tra nhanh máy chủ đã sẵn sàng:
```bash
curl http://127.0.0.1:7860/health
```

## 3. 6 Phân Khu Chức Năng Trên Sidebar

1. **📊 Tổng quan & Giám sát**:
   - Theo dõi CPU/RAM (`TheoDoiHeThong`), GPU/VRAM (`TheoDoiGPU`), chi phí điện & GPU (`MayTinhTien`).
   - Quản lý tiến trình nền `JobManager` kèm console **SSE live logs**, kiểm tra Status Map và xuất metrics **Prometheus** (`/api/metrics`).
2. **🧬 Dữ liệu & Data Defense**:
   - **DataLake & DVC** (`HoDuLieu`, `QuanLyPhienBan`): nạp bộ mẫu tiếng Việt có sẵn, upload `.jsonl/.json/.csv` hoặc xem trước dataset từ HuggingFace Hub.
   - **Data Cleaner & Data Defense**: xóa trùng lặp, lọc câu ngắn, diệt **Sleeper Backdoor** (`PhongThuDuLieu`), tước **Unicode Trojan Bidi**, ẩn PII/Secrets (`DataSanitizer`) và quét/khử độc ảnh **CDR** (`KhienBaoVeHinhAnh`).
   - **Data Recipes 1-Click (PDF/TXT/MD/CSV → SFT/GRPO/DPO):** tải lên tài liệu thô hoặc dán văn bản để tự tách chunk, ẩn PII, diệt Trojan Bidi và sinh tập huấn luyện commit thẳng vào DataLake.
   - **Data Synthesis**: sinh tập `.jsonl` Alpaca/ChatML qua `SinhDuLieuTuDong` (Offline) hoặc Gemini/OpenAI/Ollama/vLLM có nút **Fetch Models** tự động.
3. **🚀 Huấn luyện & Căn chỉnh**:
   - **Unified Fine-Tuning (`BoTinhChinhMoHinh` + `training_accelerator`)**: hỗ trợ **SFT**, **CPT**, **DPO**, **cDPO**, **SimPO**, **ORPO**, **KTO**, **GRPO**, **RLHF**, **ViAlign-SafeLoop**, **Vision VLM**, **1.58-bit BitLoRA**, **DeepSpeed ZeRO-3**, kèm **`train_on_responses_only`**, **Chunked Cross-Entropy**, **Sequence Packing (`BoGopChuoi`)**, **GaLore Optimizer**, **Chat Template Visual Debugger**, **GRPO Reward Function Studio** và **Speed Benchmark**.
   - **Dự toán VRAM (Anti-OOM Planner) & Training Presets**: tính VRAM dự kiến theo thời gian thực trước khi train, nạp/lưu nhanh Preset 1-click.
   - **Cloud GPU Burst** (`BoDieuPhoiTinhChinhXa`): lập kế hoạch Dry-Run hoặc chạy trên Modal / SSH GPU / Local Subprocess có trần ngân sách USD và ẩn PII trước khi gửi lên Cloud.
   - **Experiment Tracker** (`TheoDoiThiNghiem`): bảng so sánh các lần chạy thí nghiệm kèm nút đẩy nhanh sang Model Registry.
4. **📚 RAG Studio & `.vaidb`**:
   - Nạp văn bản hoặc upload PDF/TXT vào **`KhoTriThucVAIDB`** (`.vaidb`), xây dựng chỉ mục **HNSW**.
   - Vẽ **GraphRAG** thực (`GraphExtractor` + `NetworkXStore`), chấm điểm **RAGAS** trực quan (`DanhGiaRAG` với 5 thanh điểm + thẻ nguồn trích dẫn), và quản lý **Multi-Workspace** (`QuanLyPhienChatWorkspace`) để xuất DPO từ phản hồi.
5. **🤖 Chat, Agents & DAG**:
   - **Chat & Edge Inference**: SSE Streaming trên **Edge Zero-GPU** (`DongCoSuyLuanEdge`), Ollama, Gemini, OpenAI, vLLM hoặc Transformers; hỗ trợ **MemGPT** và RAG Grounding.
   - **Auto-Prompt Optimizer (`MauPrompt`), Multi-Agent Swarm (`HeThongSwarm`) & Agent Tool-Calling Fine-Tuning**: hỗ trợ định dạng gọi công cụ `ChatML`, `Llama-3-Instruct`, `OpenAI-JSON` với SSE live logs.
   - **Workflow DAG Builder (`DongChayDAG`, `StudioKeoTha`)**, **LLM Arena** (đa Provider + nút Hòa/Tie) & **Data Flywheel Correction Station** (chọn log `-1` để hiệu chỉnh `Chosen/Rejected` và lọc nhiễu 6 tín hiệu qua `BoLocNhieuCapUuTien`).
6. **⚡ Eval Gate, Registry & Deploy**:
   - **Eval Gate 4 trục + Paired Bootstrap 95% CI (`CongKiemDinhMoHinh`)** hiển thị thẻ điểm & badge quyết định, **Đánh giá Thống kê (`Perplexity`/`ROUGE-L`) & `LLM-as-a-Judge`**, **Academic Benchmarks (`lm-eval` & `BenchmarkRunner`)**, **AI Firewall & Red-Team** (`TuongLuaBaoVeFramework`).
   - **Model Registry (`QuanLyMoHinh`)**, **Bảng LoRA Adapters tương tác** (`→ Dùng cho Merge` / `→ Thêm vào MoE`) và **Edge Model Hub 1-Click (`QuanLyMoHinhEdge`)** gợi ý GGUF tiếng Việt theo RAM máy.
   - **LoRA Merging**, **Xuất GGUF v3 (`XuatGGUF`) / ONNX (`XuatONNX`)**, **Push HuggingFace Hub / Ollama**, **Cloud Sync** (`tarfile` + `HfApi`, SSE logs), và **1-Click API Server (`EvoNetGateway`)** kèm sẵn **Python & cURL Snippets** sao chép 1-click.

## 4. Cấu Trúc Mã Nguồn

- `app.py`: Entry point Open-Source (FastAPI + Uvicorn, cổng `7860`).
- `evonet_studio/core/`: `config.py`, `job_manager.py` (Async SSE JobManager).
- `evonet_studio/services/`: 7 domain services (`monitor`, `data`, `training`, `rag`, `agent`, `eval`, `deploy`) gọi trực tiếp `vietnamese-ai` v31.3.0.
- `evonet_studio/api/app_factory.py`: Toàn bộ REST & SSE endpoints.
- `evonet_studio/web/`: Giao diện HTML/CSS/JS thuần (Zero-CDN, chạy offline/air-gapped).
- `evonet_studio/server.py`: API Inference Server chuẩn OpenAI xây trên `EvoNetGateway`.
