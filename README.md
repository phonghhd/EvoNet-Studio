<div align="center">
  <h1>🚀 EvoNet-Studio Pro</h1>
  <p><b>Pure Native Multi-Accelerator AI Fine-Tuning &amp; LLMOps Platform — Zero-Gradio</b></p>

  <img src="https://img.shields.io/badge/Python-3.10%2B-blue" alt="Python Version">
  <img src="https://img.shields.io/badge/License-MIT-green" alt="License">
  <img src="https://img.shields.io/badge/Framework-vietnamese--ai%20v31.3.0-red" alt="Framework">
  <img src="https://img.shields.io/badge/Accelerators-CUDA%20%7C%20ROCm%20%7C%20Apple%20MLX%20%7C%20Intel%20XPU%20%7C%20Google%20TPU-0ea5e9" alt="Multi-Accelerator HAL">
  <img src="https://img.shields.io/badge/Architecture-Pure%20Native%20Zero--Gradio-purple" alt="Pure Native">
  <img src="https://img.shields.io/badge/Strict%20Production-Zero--Fake%20Ready-10b981" alt="Zero-Fake Strict Production">
</div>

---

**EvoNet-Studio Pro** là nền tảng Web Studio quản trị toàn bộ vòng đời LLMOps thuần gốc (**Pure Native — Zero-Gradio**), xây dựng trực tiếp trên [**vietnamese-ai v31.3.0**](https://github.com/phonghhd/vietnamese-ai). Giao diện Dark Glassmorphism với **6 phân khu Sidebar** (tự động mở phân khu thứ 7 **Enterprise Admin** trên bản Doanh nghiệp) chạy trên **FastAPI + SSE Streaming + Preact/TypeScript Zero-CDN**, hoạt động đồng bộ đa dòng chip (**NVIDIA CUDA, AMD ROCm, Apple Silicon MPS/MLX, Intel XPU, Google Cloud TPU, CPU/Edge**) và sẵn sàng triển khai On-Premise / Air-Gapped / Tier 3 HA Cluster.

[![DOI](https://img.shields.io/badge/DOI-10.5281%2Fzenodo.20375290-blue?style=flat-square)](https://doi.org/10.5281/zenodo.20375290)

---

## ⚡ Kiến Trúc Đa Chip (Multi-Accelerator HAL) & Chế Độ Production Thực Chiến

| Dòng phần cứng | Training Backend khuyến nghị | Serving / Inference Backend | Chính sách an toàn tự động (HAL) |
| --- | --- | --- | --- |
| **NVIDIA CUDA** | `unsloth_cuda` / `hf_peft_accelerate` | `vLLM-CUDA` / `Ollama` | QLoRA 4-bit BnB, BF16/FP16, `CUDA_VISIBLE_DEVICES` |
| **AMD ROCm / HIP** | `hf_peft_accelerate` | `vLLM-ROCm` / `llama.cpp` | Tự tắt `bitsandbytes` CUDA, BF16 native, `HIP_VISIBLE_DEVICES` / `ROCR_VISIBLE_DEVICES` |
| **Apple Silicon (M1–M4)** | `mlx_apple` (`mlx-lm`) / `hf_peft_accelerate` | `Apple MLX` / `Ollama Metal` | Unified Memory aware, tắt BnB, `mlx_lm.fuse` xuất adapter |
| **Intel Arc / Xeon XPU** | `hf_peft_accelerate` | `OpenVINO GenAI` / `llama.cpp` | BF16 native, `ZE_AFFINITY_MASK`, ONNX `OpenVINOExecutionProvider` |
| **Google Cloud TPU (v4/v5e/v5p/v6e)** | `torch_xla_tpu` / `jax_maxtext_tpu` | `vLLM-TPU` | Native BF16, **Static-Shape Sequence Packing** chống biên dịch lại XLA, XLA FSDP/2D SPMD, `PJRT_DEVICE=TPU` |
| **CPU / Edge Laptop** | `native_micro_core` | `llama.cpp` / `Ollama` / `DongCoSuyLuanEdge` | Nhẹ, không cần GPU/PyTorch, sẵn sàng Air-Gapped |

- **Zero-Fake Strict Production Mode (`EVONET_STRICT_PRODUCTION=true`):** Chặn triệt để mọi fallback dữ liệu ảo (cấm xuất GGUF trọng số ngẫu nhiên, cấm RAG rơi về `hash_fallback`, cấm Eval Gate dùng baseline giả, cấm Swarm trả câu mẫu cố định, cấm tự train bằng mẫu built-in 2 dòng).
- **Production Readiness API (`GET /api/system/production-readiness`):** Chấm điểm trực tiếp 6 tiêu chí chạy thật (LLM thật, Dense Embedding thật, Model `@production` baseline, Export toolchains, Cluster Workers, Strict Mode) ngay trên màn hình Tổng quan & Trợ lý Khởi đầu 3 bước.
- **Subprocess Worker Isolation & Tier 3 Distributed Compute Queue:** Tiến trình huấn luyện chạy cô lập qua `evonet_studio.workers.train_worker` (hủy là giải phóng VRAM/HBM ngay); ở chế độ `EVONET_WORKER_ROLE=api_only`, job training tự đẩy sang hàng đợi phân tán Redis/SQLite để pod worker độc lập (`python -m evonet_studio.workers.compute_worker`) nhận đúng làn chip.

---

## ✨ 6 Phân Khu LLMOps Trên Lõi `vietnamese-ai` v31.3.0

### 1. 📊 Tổng quan, Giám sát Hệ thống & Cluster Workers
- **Multi-Vendor Telemetry:** Tự nhận diện CPU/RAM, NVIDIA NVML, AMD `rocm-smi`, Apple Unified Memory, Intel XPU và Google Cloud TPU HBM qua `/api/system/hardware` & `python app.py --doctor-json`.
- **Cost Engine (`MayTinhTien`):** Ước tính chi phí điện năng thực (Watt → kWh → VNĐ) và chi phí thuê GPU/TPU Cloud (USD).
- **Production Readiness, Cluster Workers & Trace Waterfall:** Giám sát 6 tiêu chí Zero-Fake, danh sách Worker pod đang hoạt động (`/api/cluster/workers`), tiến trình nền Async JobManager (SSE), OpenTelemetry OTLP Trace Waterfall và xuất chỉ số **Prometheus** (`/api/metrics`).

### 2. 🧬 Dữ liệu, DataLake DVC & Data Defense
- **DataLake & DVC (`HoDuLieu`, `QuanLyPhienBan`):** Quản lý lịch sử phiên bản tập dữ liệu, upload `.jsonl/.json/.csv` hoặc xem trước trực tiếp từ HuggingFace Hub.
- **Data Defense Đa tầng (`PhongThuDuLieu`, `CongChatLuongDauVao`, `KhienBaoVeHinhAnh`, `DataSanitizer`):** Phát hiện **Sleeper Backdoor / Split-Payload Poisoning**, diệt **Unicode Trojan Bidi**, tự động ẩn **PII/Secrets** và khử độc ảnh **CDR**.
- **Data Recipes 1-Click & Data Synthesis:** Biến tài liệu thô (PDF/DOCX/TXT/MD/CSV) thành bộ SFT, GRPO Reasoning (`<think>`), hoặc DPO Pairs; kết nối Gemini, OpenAI, Ollama, vLLM.

### 3. 🚀 Huấn luyện Đa Chip, Căn chỉnh & Cloud GPU/TPU Burst
- **5 Training Backends hợp nhất + Fail-Fast Hardware Guards:** `unsloth_cuda`, `hf_peft_accelerate`, `mlx_apple`, `torch_xla_tpu` và `native_micro_core`. Hỗ trợ SFT, CPT, DPO, cDPO, SimPO, ORPO, KTO, GRPO, RLHF, Vision VLM, BitLoRA, `train_on_responses_only` (`-100` mask), Chunked Cross-Entropy, Static/Dynamic Sequence Packing và GaLore.
- **Multi-Node Distributed Training CLI (`evonet_studio.workers.distributed_cli`):** Sinh kế hoạch & chạy thật với `torchrun`, `DeepSpeed ZeRO-3`, `Accelerate FSDP`, `K8s PyTorchJob`, `K8s TPU JobSet` và `JAX MaxText TPU`.
- **Cloud Burst (`BoDieuPhoiTinhChinhXa`):** Hỗ trợ **Modal Serverless GPU**, **Google Cloud TPU VM (`gcp_tpu`)**, **SSH GPU nội bộ** và **Local Subprocess** với trần ngân sách USD và ẩn PII tự động.
- **Multi-Chip VRAM/HBM Planner, ViAlign-SafeLoop & Experiment Tracker:** Dự toán bộ nhớ chia shard đa chip chống OOM và theo dõi Loss SSE trực tiếp.

### 4. 📚 RAG Studio, `.vaidb` HNSW, `Qdrant` / `PgVector` & Workspaces
- **Real Semantic Dense Embeddings (Zero-PyTorch):** Hỗ trợ **CPU ONNX INT8** 1-click (`multilingual-e5-small-int8`, `minilm-l12-v2-int8`, `bge-m3-int8`) và **HTTP Remote Dense Embedder** cho **Ollama (`bge-m3`, `nomic-embed-text`)** hoặc **OpenAI-compatible `/v1/embeddings`**.
- **Multi-Backend Vector Storage:** Hỗ trợ `.vaidb` (SQLite FTS5 + HNSW đơn máy), **Qdrant** và **PostgreSQL `pgvector`** (CRUD thật cho cụm đa pod).
- **Table-Aware Chunking, Multi-Format OCR, GraphRAG & RAGAS:** Nạp `.pdf`, `.docx`, `.xlsx`, `.pptx`, ảnh OCR; trích xuất đồ thị tri thức NetworkX; xác minh trích dẫn (`verify_citations`) và chấm điểm RAGAS 5 trục.

### 5. 🤖 Chat, Multi-Backend Inference, Agents & Workflow DAG
- **Chat Streaming Đa Backend:** Chạy cục bộ với **Apple MLX**, **HuggingFace Transformers (HAL-aware)**, **Edge GGUF (`DongCoSuyLuanEdge`)**, hoặc nối **Ollama / vLLM / Gemini / OpenAI / Anthropic** kèm **MemGPT** và RAG Grounding.
- **Native ReAct Tools, Vision, JSON Schema, Multi-Agent Swarm & DAG Builder:** Swarm Planner → Executor → Reviewer gọi trực tiếp model thật đang nạp; xây dựng pipeline DAG kéo thả có nhánh điều kiện an toàn (không dùng `eval`).
- **Base vs Fine-Tuned Playground, LLM Arena & Data Flywheel:** So sánh song song model gốc vs checkpoint vừa train, đo `tok/s`, thu thập phản hồi để tạo cặp DPO.

### 6. ⚡ Eval Gate, Model Registry, Export Đa Nền Tảng & 1-Click Serving
- **Eval Gate 4 trục + Paired Bootstrap 95% CI:** So sánh trực tiếp mô hình ứng viên với baseline `@production` thật trong Registry; hỗ trợ `Perplexity`, `ROUGE-L`, `LLM-as-a-Judge`, `Vietnamese Benchmark` và `lm-eval`.
- **AI Firewall & Red-Team (`TuongLuaBaoVeFramework`, `RedTeamSimulator`):** Chặn Prompt Injection/Jailbreak bằng Aho-Corasick.
- **Non-CUDA Export Toolchains (`/api/deploy/export-toolchains`):**
  - **GGUF đa nền tảng:** `llama.cpp` (`convert_hf_to_gguf.py` + `llama-quantize`) + `mlx_lm.fuse` cho Apple Silicon + `Unsloth` cho CUDA + `XuatGGUF` native.
  - **Binary ONNX đa Execution Provider:** `optimum-cli` hoặc Python `optimum.exporters.onnx` kèm cấu hình tự động cho **DirectML** (Windows), **OpenVINO** (Intel XPU/NPU), **CoreML** (Apple), **ROCm**, **CUDA** và **CPU**.
- **1-Click Multi-Backend API Server (`EvoNetGateway`):** Hỗ trợ chuẩn OpenAI (`/v1/chat/completions` SSE) trên `vLLM` (CUDA/ROCm/TPU), `Apple MLX`, `llama.cpp` và `Transformers`, kèm cấu hình copy 1-click cho Cursor, Continue.dev, Cline, Claude Code / Aider.

---

## 💼 So Sánh Phiên Bản Open-Source vs Enterprise

| Tính năng | Open-Source (MIT — Miễn phí) | Enterprise Edition (Thương mại) |
| --- | --- | --- |
| 6 phân khu LLMOps Pure Native + Multi-Accelerator HAL 6 dòng chip | ✅ Đầy đủ | ✅ Đầy đủ |
| Zero-Fake Strict Production Mode, ONNX/Ollama Dense RAG & Export đa nền tảng | ✅ Đầy đủ | ✅ Đầy đủ |
| Tier 3 Distributed Compute Queue (`compute_worker`), `Qdrant` / `PgVector` & HA Compose | ✅ Đầy đủ | ✅ Đầy đủ |
| Global RBAC Middleware (`admin`/`developer`/`viewer`) + OIDC SSO + TOTP 2FA | ❌ | ✅ Bắt buộc trên mọi `/api/*` |
| Bản quyền **Ed25519 v3 / Schnorr RFC5114** (Verify-Only, Hot-Reload, Signed CRL, **Cloud/K8s/TPU `cluster_token` & `node_id`**) | ❌ | ✅ Không vỡ MAC trên K8s/Cloud TPU |
| SQLite/PostgreSQL Persistent API Keys + Atomic Token Quota + Auto PII Masking (Nghị định 13) + AI Firewall Gateway | ❌ | ✅ `/api/v1/chat/completions` |
| Multi-Tenant Cô lập kho RAG & GraphRAG + Keyed HMAC Audit Chain + SIEM + DLP + Omnichannel Bots (Web/Telegram/Zalo/Slack/Teams) + MCP Hub | ❌ | ✅ Cô lập tuyệt đối |
| Đóng gói nhị phân Cython & Hỗ trợ triển khai Air-Gapped / SLA Doanh nghiệp | ❌ | ✅ Có sẵn |

---

## ⚙️ Cài Đặt Phân Tầng Theo Phần Cứng

```bash
# 1. Clone mã nguồn Open-Source
git clone https://github.com/phonghhd/EvoNet-Studio.git
cd EvoNet-Studio

# 2. Cài đặt tự động theo phần cứng máy bạn:
bash setup.sh                  # Core CPU / Edge (nhanh, nhẹ, Zero-Gradio)
# bash setup.sh --accel cuda   # NVIDIA CUDA GPU (Unsloth, BnB, vLLM)
# bash setup.sh --accel rocm   # AMD ROCm GPU (MI210/MI300X/RX 7000, zero CUDA wheels)
# bash setup.sh --accel mps    # Apple Silicon M1–M4 (MLX + Metal)
# bash setup.sh --accel xpu    # Intel Arc / Xeon XPU
# bash setup.sh --accel tpu    # Google Cloud TPU (PyTorch/XLA PJRT)

# 3. Kích hoạt môi trường ảo & kiểm tra phần cứng
source venv/bin/activate
python3 app.py --doctor --offline

# 4. Khởi chạy EvoNet-Studio (mặc định http://localhost:7860)
python3 app.py
```

### Chạy Chế Độ Production Thực Chiến (Zero-Fake)

```bash
export EVONET_STRICT_PRODUCTION=true
export EVONET_EMBEDDING_PROVIDER=ollama
export EVONET_EMBEDDING_MODEL=bge-m3
python3 app.py --host 0.0.0.0 --port 7860 --auth admin:matkhau_manh
```

### Các lệnh kiểm thử & vận hành nhanh

```bash
# Chạy Kịch bản Demo 60s Offline (Rà soát Hợp đồng + Che PII Ảnh NĐ 13 + .vaidb AES-256-GCM + Báo cáo HTML)
python3 scripts/demo_60s_decree13_offline.py --output-dir outputs/demo_60s --verify

# Chạy bộ kiểm thử công khai OSS + Multi-Accelerator HAL (CI)
pytest tests/ --ignore=tests/test_oss_e2e_browser.py -v

# Chạy Distributed Compute Worker độc lập (trên máy/pod GPU hoặc TPU)
EVONET_WORKER_ROLE=gpu_training python3 -m evonet_studio.workers.compute_worker

# Sao lưu nóng SQLite/PostgreSQL kèm mã hóa AES-256 & kiểm tra SHA-256
EVONET_BACKUP_PASSPHRASE="strong-passphrase" ./scripts/backup_restore.sh backup ./backups
EVONET_BACKUP_PASSPHRASE="strong-passphrase" ./scripts/backup_restore.sh restore ./backups/evonet-backup-*.tar.gz.enc --verify-only
```

---

## 🐳 Triển Khai Docker & Kubernetes (Đa Chip & Tier 3 HA)

```bash
# 1) Open-Source Core/Edge mặc định (CPU / macOS / Windows / Linux)
docker compose up -d --build

# 2) NVIDIA CUDA GPU
docker compose -f docker-compose.yml -f docker-compose.gpu.yml up -d --build

# 3) AMD ROCm + vLLM-ROCm
docker compose -f deploy/docker/docker-compose.rocm-vllm.yml up -d

# 4) Google Cloud TPU + vLLM-TPU
docker compose -f deploy/docker/docker-compose.tpu-vllm.yml up -d

# 5) Tier 3 HA Production Stack trọn gói 1 lệnh (API + Worker + Postgres/pgvector + Redis + Qdrant + Ollama + Caddy HTTPS + Prometheus)
docker compose -f deploy/docker/docker-compose.ha-full.yml up -d
```

Triển khai Kubernetes đa hãng chip (`nvidia.com/gpu`, `amd.com/gpu`, `gpu.intel.com/xe`, `google.com/tpu`, `aws.amazon.com/neuron`) bằng Helm Chart có sẵn tại [`deploy/helm/evonet-studio/`](deploy/helm/evonet-studio/).

---

## 🛡️ CI/CD, Ma Trận Đa Chip & Tự Động Quét Bảo Mật

GitHub Actions trong [`.github/workflows/ci.yml`](.github/workflows/ci.yml) và [`.github/workflows/release.yml`](.github/workflows/release.yml) tự động kiểm định mỗi lần push/PR:
- **`test-oss`**: Kiểm tra cross-platform trên Ubuntu (Py3.11/3.12), macOS Apple Silicon và Windows + biên dịch TypeScript/Preact bundle.
- **`accelerator-hal-matrix`**: Kiểm thử tự động trên cả **6 cấu hình chip giả lập** (`cuda:2:24`, `rocm:2:24`, `mps:1:48`, `xpu:2:16`, `tpu:4:16`, `cpu:0:0`).
- **`security-audit`**: Quét CVE tự động bằng `pip-audit --strict`, `bandit` SAST, `npm audit --audit-level=high` và kiểm tra bất biến bảo mật (non-root Docker `USER 1000:1000`, zero `shell=True` / `pickle.load`).
- **`release.yml`**: Tự động build & phát hành Docker image đa kiến trúc (`cpu`, `cuda`, `rocm`, `tpu`) lên GHCR kèm SBOM và Trivy CVE scan.

---

## 📁 Cấu Trúc Mã Nguồn (Open-Source)

```text
EvoNet-Studio/
├── app.py                              # Entry point Open-Source (FastAPI + Uvicorn, cổng 7860)
├── evonet_studio/
│   ├── engine.py                       # Facade StudioEngine điều phối toàn bộ dịch vụ
│   ├── server.py                       # 1-Click Production API Server (vLLM / MLX / llama.cpp / HF)
│   ├── core/                           # Hardware HAL 6 chip, Config, Async JobManager, Cluster Backends (Postgres/pgvector/Qdrant/Redis/S3), Ed25519 Verify-Only
│   ├── services/                       # Domain services (Training + 5 Backends, RAG + ONNX/HTTP Embeddings, Agents, Eval, Deploy, Monitor)
│   ├── workers/                        # Subprocess train_worker, distributed_cli, compute_queue & standalone compute_worker daemon
│   ├── api/                            # Modular FastAPI routers & Pydantic schemas
│   └── web/                            # Frontend HTML/CSS/JS thuần + compiled Preact bundle (Zero-CDN)
├── frontend/                           # Nguồn Preact + TypeScript + Vite 8
├── deploy/
│   ├── docker/                         # Dockerfile.rocm, Dockerfile.tpu, Caddyfile, Compose Prod/ROCm/TPU/HA-Full
│   ├── helm/evonet-studio/             # Multi-Vendor Kubernetes Helm Chart (NVIDIA/AMD/Intel/TPU/Neuron)
│   └── monitoring/                     # Prometheus scrape config & Grafana Production Dashboard JSON
├── scripts/backup_restore.sh           # Hot SQLite/PostgreSQL Backup & Restore (SHA-256 + AES-256)
├── tests/                              # Public OSS Smoke, Multi-Accelerator HAL & Browser E2E Tests
├── pyproject.toml & requirements*.txt  # Phân tách gói theo phần cứng (cpu/cuda/rocm/mps/xpu/tpu)
├── setup.sh                            # Script cài đặt đa chip tự động (--accel)
└── LICENSE                             # MIT License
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

---

## 📊 Số Liệu Đo Kiểm Thực Tế (Modal Server CPU & NVIDIA GPU — Zero-Mock)

<!-- MODAL_BENCH_START -->
*Kết quả đo thực chiến (Zero-Mock) trên **Modal Cloud** ngày `2026-12-20 18:56:36 UTC`:*

| Hạng mục kiểm định EvoNet-Studio Enterprise | Số liệu thực đo | Phần cứng / Ghi chú |
|:---|:---|:---|
| **Tải đồng thời SME (40 users / 200 reqs)** | **`64.21 req/s`** \| p50 `183.51 ms` \| p95 `1606.27 ms` | `Modal Serverless Linux x86_64 (8 vCPU / 16 GiB container)`; SQLite lock = `0`; 18 req vượt ngưỡng 60 req/min bị Rate Limiter trả `429` đúng thiết kế |
| **Strict-Production Neural RAG + `.vaidb` AES-256-GCM** | Hit@3 = **`100.0%`** \| Query p50 **`50.696 ms`** \| Ingest `44.55 docs/s` | `NVIDIA L4`, `intfloat/multilingual-e5-small`, Zero-Plaintext = `True` |
| **DLP Ẩn PII Nghị định 13 (`AutoPIIMasker`)** | **`14,237.2 docs/s`** (`0.0702 ms/doc`) \| Che sạch **`100.0%`** | Đo trên 300 mẫu CCCD/SĐT/Email/MST/STK |
| **CUDA PEFT LoRA Fine-Tuning (`Qwen/Qwen2.5-0.5B-Instruct`)** | Loss **`2.4495 → 1.5119`** \| **`1,276.8 tok/s`** \| VRAM `3365.4 MB` | `NVIDIA L4`, `5.966s` cho 2 epochs |
| **Enterprise QA + Adversarial Pen-Test (P0/P1/P2)** | **`PASSED`** (`24.27s`) | 34/34 test (IDOR, SSRF, MCP HITL, PQC replay, AST/Pickle) |
<!-- MODAL_BENCH_END -->
