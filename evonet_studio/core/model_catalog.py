"""Curated 2025-2026 Flagship AI Model Catalog (HuggingFace Open-Weights, Ollama, Cloud APIs & Vietnamese/SEA)."""

from __future__ import annotations

import importlib.util
from typing import Any, Dict, List

# Latest 2025-2026 Hugging Face Base & Instruct Open-Weights Models
HF_BASE_MODELS: List[Dict[str, Any]] = [
    # --- Qwen3 Series (Alibaba 2025-2026, Dual Thinking/Non-Thinking, Top-tier Vietnamese) ---
    {
        "id": "Qwen/Qwen3-0.6B",
        "name": "Qwen3 0.6B",
        "family": "Qwen3",
        "params": "0.6B",
        "vram_4bit_gb": 1.2,
        "context": "32K",
        "template": "ChatML",
        "tags": ["2025/2026", "CPU/Edge", "Vietnamese", "Thinking"],
        "desc": "Siêu nhẹ, chạy mượt ngay trên Laptop CPU/RAM 4GB, hỗ trợ tiếng Việt & Thinking.",
    },
    {
        "id": "Qwen/Qwen3-1.7B",
        "name": "Qwen3 1.7B",
        "family": "Qwen3",
        "params": "1.7B",
        "vram_4bit_gb": 2.2,
        "context": "32K",
        "template": "ChatML",
        "tags": ["2025/2026", "CPU/Edge", "Vietnamese", "Thinking"],
        "desc": "Cân bằng tốc độ và chất lượng cho máy nhỏ / GPU 4GB.",
    },
    {
        "id": "Qwen/Qwen3-4B",
        "name": "Qwen3 4B",
        "family": "Qwen3",
        "params": "4B",
        "vram_4bit_gb": 3.8,
        "context": "32K",
        "template": "ChatML",
        "tags": ["2025/2026", "Recommended", "Vietnamese", "Thinking"],
        "desc": "Đột phá phân khúc 4B, ngang ngửa các model 7B-8B thế hệ cũ; chạy tốt trên GPU 6-8GB.",
    },
    {
        "id": "Qwen/Qwen3-8B",
        "name": "Qwen3 8B",
        "family": "Qwen3",
        "params": "8B",
        "vram_4bit_gb": 6.4,
        "context": "128K",
        "template": "ChatML",
        "tags": ["2025/2026", "Recommended", "Vietnamese", "Thinking"],
        "desc": "Chuẩn vàng cho GPU 8GB-16GB: tiếng Việt tự nhiên, lập trình, RAG & suy luận mạnh.",
    },
    {
        "id": "Qwen/Qwen3-14B",
        "name": "Qwen3 14B",
        "family": "Qwen3",
        "params": "14B",
        "vram_4bit_gb": 10.8,
        "context": "128K",
        "template": "ChatML",
        "tags": ["2025/2026", "Vietnamese", "Thinking"],
        "desc": "Hiệu năng cao cấp cho GPU 16GB-24GB, lý tưởng cho fine-tune LoRA doanh nghiệp.",
    },
    {
        "id": "Qwen/Qwen3-30B-A3B",
        "name": "Qwen3 30B-A3B (MoE)",
        "family": "Qwen3",
        "params": "30B (3B active)",
        "vram_4bit_gb": 18.0,
        "context": "128K",
        "template": "ChatML",
        "tags": ["2025/2026", "MoE", "Fast", "Vietnamese"],
        "desc": "Kiến trúc MoE chỉ kích hoạt 3B tham số mỗi token — tốc độ siêu nhanh trên GPU 24GB.",
    },
    {
        "id": "Qwen/Qwen3-32B",
        "name": "Qwen3 32B",
        "family": "Qwen3",
        "params": "32B",
        "vram_4bit_gb": 21.5,
        "context": "128K",
        "template": "ChatML",
        "tags": ["2025/2026", "Enterprise", "Vietnamese", "Thinking"],
        "desc": "Dense model flagship 32B cho máy chủ GPU 24GB-48GB.",
    },
    {
        "id": "Qwen/Qwen3-Coder-30B-A3B-Instruct",
        "name": "Qwen3 Coder 30B-A3B",
        "family": "Qwen3",
        "params": "30B MoE",
        "vram_4bit_gb": 18.5,
        "context": "256K",
        "template": "ChatML",
        "tags": ["2025/2026", "Coding", "MoE"],
        "desc": "Chuyên sâu lập trình, agentic coding và sinh code dài 256K context.",
    },
    # --- Google Gemma 3 Series (Multimodal, 128K Context) ---
    {
        "id": "google/gemma-3-1b-it",
        "name": "Gemma 3 1B Instruct",
        "family": "Gemma 3",
        "params": "1B",
        "vram_4bit_gb": 1.4,
        "context": "32K",
        "template": "Gemma",
        "tags": ["2025/2026", "CPU/Edge", "Multilingual"],
        "desc": "Model nhỏ gọn nhất dòng Gemma 3 từ Google, chạy tốt trên thiết bị biên.",
    },
    {
        "id": "google/gemma-3-4b-it",
        "name": "Gemma 3 4B Instruct (Vision)",
        "family": "Gemma 3",
        "params": "4B",
        "vram_4bit_gb": 4.0,
        "context": "128K",
        "template": "Gemma",
        "tags": ["2025/2026", "Recommended", "Vision", "Vietnamese"],
        "desc": "Đa phương thức (Ảnh + Văn bản), 128K context, đa ngôn ngữ xuất sắc trên GPU 6-8GB.",
    },
    {
        "id": "google/gemma-3-12b-it",
        "name": "Gemma 3 12B Instruct (Vision)",
        "family": "Gemma 3",
        "params": "12B",
        "vram_4bit_gb": 9.5,
        "context": "128K",
        "template": "Gemma",
        "tags": ["2025/2026", "Vision", "Vietnamese"],
        "desc": "Gemma 3 tầm trung mạnh mẽ cho GPU 12GB-16GB.",
    },
    {
        "id": "google/gemma-3-27b-it",
        "name": "Gemma 3 27B Instruct (Vision)",
        "family": "Gemma 3",
        "params": "27B",
        "vram_4bit_gb": 18.5,
        "context": "128K",
        "template": "Gemma",
        "tags": ["2025/2026", "Enterprise", "Vision"],
        "desc": "Flagship Gemma 3 27B chạy gọn trên 1 GPU 24GB (4-bit).",
    },
    # --- DeepSeek-R1 & V3 Distills (Reasoning) ---
    {
        "id": "deepseek-ai/DeepSeek-R1-0528-Qwen3-8B",
        "name": "DeepSeek-R1-0528 Qwen3 8B",
        "family": "DeepSeek-R1",
        "params": "8B",
        "vram_4bit_gb": 6.5,
        "context": "128K",
        "template": "DeepSeek-R1",
        "tags": ["2025/2026", "Recommended", "Reasoning"],
        "desc": "Bản chưng cất DeepSeek-R1-0528 trên nền Qwen3-8B — suy luận toán học & logic vượt trội.",
    },
    {
        "id": "deepseek-ai/DeepSeek-R1-Distill-Qwen-14B",
        "name": "DeepSeek-R1 Distill Qwen 14B",
        "family": "DeepSeek-R1",
        "params": "14B",
        "vram_4bit_gb": 11.0,
        "context": "128K",
        "template": "DeepSeek-R1",
        "tags": ["2025/2026", "Reasoning"],
        "desc": "Suy luận chuỗi tư duy <think> chuyên sâu cho GPU 16GB.",
    },
    {
        "id": "deepseek-ai/DeepSeek-R1-Distill-Qwen-32B",
        "name": "DeepSeek-R1 Distill Qwen 32B",
        "family": "DeepSeek-R1",
        "params": "32B",
        "vram_4bit_gb": 21.5,
        "context": "128K",
        "template": "DeepSeek-R1",
        "tags": ["2025/2026", "Reasoning", "Enterprise"],
        "desc": "Sức mạnh suy luận tiệm cận frontier model trên 1 GPU 24GB-48GB.",
    },
    # --- Meta Llama 4 & Llama 3.3 ---
    {
        "id": "meta-llama/Llama-4-Scout-17B-16E-Instruct",
        "name": "Llama 4 Scout (17B×16E MoE)",
        "family": "Llama 4",
        "params": "109B MoE (17B active)",
        "vram_4bit_gb": 62.0,
        "context": "10M",
        "template": "Llama-3-Instruct",
        "tags": ["2025/2026", "MoE", "Vision", "Enterprise"],
        "desc": "Meta Llama 4 đa phương thức, cửa sổ ngữ cảnh siêu dài tới 10M token (cần H100/A100 hoặc đa GPU).",
    },
    {
        "id": "meta-llama/Llama-3.3-70B-Instruct",
        "name": "Llama 3.3 70B Instruct",
        "family": "Llama 3.3",
        "params": "70B",
        "vram_4bit_gb": 42.0,
        "context": "128K",
        "template": "Llama-3-Instruct",
        "tags": ["2025/2026", "Enterprise"],
        "desc": "Dense 70B chuẩn doanh nghiệp cho máy chủ A100/H100 80GB.",
    },
    # --- Microsoft Phi-4 & Mistral Small 3.1 / Devstral ---
    {
        "id": "microsoft/Phi-4-mini-instruct",
        "name": "Phi-4 Mini Instruct",
        "family": "Phi-4",
        "params": "3.8B",
        "vram_4bit_gb": 3.4,
        "context": "128K",
        "template": "ChatML",
        "tags": ["2025/2026", "Fast", "Tool-Use"],
        "desc": "3.8B siêu nhanh của Microsoft, hỗ trợ 128K context và gọi hàm Function-Calling.",
    },
    {
        "id": "microsoft/phi-4",
        "name": "Phi-4 14B",
        "family": "Phi-4",
        "params": "14B",
        "vram_4bit_gb": 10.5,
        "context": "16K",
        "template": "ChatML",
        "tags": ["2025/2026", "Reasoning", "STEM"],
        "desc": "Chuyên STEM, toán học và giải quyết bài toán kỹ thuật chính xác cao.",
    },
    {
        "id": "mistralai/Mistral-Small-3.1-24B-Instruct-2503",
        "name": "Mistral Small 3.1 24B (Vision)",
        "family": "Mistral",
        "params": "24B",
        "vram_4bit_gb": 16.5,
        "context": "128K",
        "template": "ChatML",
        "tags": ["2025/2026", "Vision", "Multilingual"],
        "desc": "Mistral 24B thế hệ mới (Vision + 128K), chạy đẹp trên RTX 4090 / A10G 24GB.",
    },
    {
        "id": "mistralai/Devstral-Small-2505",
        "name": "Devstral Small 24B (Coding)",
        "family": "Mistral",
        "params": "24B",
        "vram_4bit_gb": 16.5,
        "context": "128K",
        "template": "ChatML",
        "tags": ["2025/2026", "Coding", "Agent"],
        "desc": "Chuyên tối ưu SWE / Agentic Coding cho kỹ sư phần mềm nội bộ.",
    },
    # --- Unsloth Pre-Quantized 4-bit (Fast Download & Fine-Tune) ---
    {
        "id": "unsloth/Qwen3-4B-unsloth-bnb-4bit",
        "name": "Unsloth Qwen3 4B (4-bit)",
        "family": "Unsloth 4-bit",
        "params": "4B",
        "vram_4bit_gb": 3.5,
        "context": "32K",
        "template": "ChatML",
        "tags": ["2025/2026", "Unsloth 4-bit", "Vietnamese"],
        "desc": "Tải nhanh 4x, tối ưu QLoRA & suy luận trực tiếp trên GPU 6-8GB.",
    },
    {
        "id": "unsloth/Qwen3-8B-unsloth-bnb-4bit",
        "name": "Unsloth Qwen3 8B (4-bit)",
        "family": "Unsloth 4-bit",
        "params": "8B",
        "vram_4bit_gb": 6.0,
        "context": "128K",
        "template": "ChatML",
        "tags": ["2025/2026", "Unsloth 4-bit", "Vietnamese"],
        "desc": "Bản lượng tử hóa động 4-bit từ Unsloth, nạp & tinh chỉnh siêu nhanh.",
    },
    {
        "id": "unsloth/gemma-3-4b-it-unsloth-bnb-4bit",
        "name": "Unsloth Gemma 3 4B (4-bit)",
        "family": "Unsloth 4-bit",
        "params": "4B",
        "vram_4bit_gb": 3.8,
        "context": "128K",
        "template": "Gemma",
        "tags": ["2025/2026", "Unsloth 4-bit", "Vision"],
        "desc": "Gemma 3 4B đóng gói 4-bit tối ưu bộ nhớ VRAM.",
    },
    # --- Specialized Vietnamese & Southeast Asia ---
    {
        "id": "Sailor2/Sailor2-8B-Chat",
        "name": "Sailor2 8B Chat (VN/SEA)",
        "family": "Vietnamese / SEA",
        "params": "8B",
        "vram_4bit_gb": 6.5,
        "context": "32K",
        "template": "ChatML",
        "tags": ["Vietnamese", "SEA"],
        "desc": "Chuyên biệt Đông Nam Á & tiếng Việt văn phong bản địa.",
    },
    {
        "id": "SeaLLMs/SeaLLMs-v3-7B-Chat",
        "name": "SeaLLMs v3 7B Chat (VN/SEA)",
        "family": "Vietnamese / SEA",
        "params": "7B",
        "vram_4bit_gb": 6.0,
        "context": "32K",
        "template": "ChatML",
        "tags": ["Vietnamese", "SEA"],
        "desc": "Tối ưu hội thoại, văn bản hành chính & pháp lý tiếng Việt.",
    },
]

# Latest 2025-2026 Ollama Local Models
OLLAMA_RECOMMENDED_MODELS: List[Dict[str, Any]] = [
    {"id": "qwen3:0.6b", "size": "0.5 GB", "tier": "cpu_edge", "desc": "Siêu nhẹ cho laptop 4-8GB RAM"},
    {"id": "qwen3:1.7b", "size": "1.4 GB", "tier": "cpu_edge", "desc": "Nhanh & thông minh trên CPU 8GB RAM"},
    {"id": "qwen3:4b", "size": "2.6 GB", "tier": "entry_gpu_8gb", "desc": "Chuẩn nhẹ mạnh mẽ (GPU 6-8GB / Mac M1-M4)"},
    {"id": "qwen3:8b", "size": "5.2 GB", "tier": "entry_gpu_8gb", "desc": "Lựa chọn số 1 tiếng Việt & lập trình (8GB+ VRAM)"},
    {"id": "gemma3:4b", "size": "3.3 GB", "tier": "entry_gpu_8gb", "desc": "Google Gemma 3 đa phương thức (Ảnh + Chữ)"},
    {"id": "deepseek-r1:8b", "size": "4.9 GB", "tier": "entry_gpu_8gb", "desc": "DeepSeek-R1-0528 suy luận từng bước"},
    {"id": "phi4-mini", "size": "2.5 GB", "tier": "entry_gpu_8gb", "desc": "Microsoft Phi-4 Mini 3.8B siêu tốc"},
    {"id": "qwen3:14b", "size": "9.3 GB", "tier": "mid_gpu_16gb", "desc": "Chuyên sâu cho GPU 16GB"},
    {"id": "gemma3:12b", "size": "8.1 GB", "tier": "mid_gpu_16gb", "desc": "Gemma 3 12B chất lượng cao (16GB VRAM)"},
    {"id": "deepseek-r1:14b", "size": "9.0 GB", "tier": "mid_gpu_16gb", "desc": "Suy luận mạnh cho GPU 16GB"},
    {"id": "qwen3:30b-a3b", "size": "18 GB", "tier": "workstation_24gb_plus", "desc": "Qwen3 MoE 30B (3B active) siêu nhanh (24GB VRAM)"},
    {"id": "gemma3:27b", "size": "17 GB", "tier": "workstation_24gb_plus", "desc": "Gemma 3 27B flagship trên GPU 24GB"},
    {"id": "mistral-small3.1", "size": "15 GB", "tier": "workstation_24gb_plus", "desc": "Mistral Small 3.1 24B Vision"},
]

# Latest 2025-2026 Cloud Frontier API Models
CLOUD_API_MODELS: Dict[str, List[Dict[str, Any]]] = {
    "gemini": [
        {"id": "gemini-2.5-flash", "label": "Gemini 2.5 Flash (Nhanh • Thinking • Mặc định)", "default": True},
        {"id": "gemini-2.5-pro", "label": "Gemini 2.5 Pro (Suy luận & Lập trình đỉnh cao)"},
        {"id": "gemini-2.5-flash-lite", "label": "Gemini 2.5 Flash-Lite (Siêu tiết kiệm chi phí)"},
    ],
    "openai": [
        {"id": "gpt-4.1-mini", "label": "GPT-4.1 Mini (Nhanh • 1M Context • Mặc định)", "default": True},
        {"id": "gpt-4.1", "label": "GPT-4.1 (Flagship Coding & Instruction)"},
        {"id": "gpt-4.1-nano", "label": "GPT-4.1 Nano (Siêu nhanh, giá cực thấp)"},
        {"id": "o4-mini", "label": "o4-mini (Suy luận toán học & logic)"},
        {"id": "o3", "label": "o3 (Reasoning cao cấp nhất)"},
        {"id": "gpt-4o", "label": "GPT-4o (Đa phương thức ổn định)"},
    ],
    "openai_compat": [
        {"id": "deepseek-chat", "label": "DeepSeek-V3-0324 (api.deepseek.com/v1)", "base_url": "https://api.deepseek.com/v1"},
        {"id": "deepseek-reasoner", "label": "DeepSeek-R1-0528 (api.deepseek.com/v1)", "base_url": "https://api.deepseek.com/v1"},
        {"id": "anthropic/claude-sonnet-4", "label": "Claude Sonnet 4 (OpenRouter)", "base_url": "https://openrouter.ai/api/v1"},
        {"id": "anthropic/claude-3.7-sonnet", "label": "Claude 3.7 Sonnet (OpenRouter)", "base_url": "https://openrouter.ai/api/v1"},
        {"id": "qwen/qwen3-235b-a22b", "label": "Qwen3 235B-A22B MoE (OpenRouter)", "base_url": "https://openrouter.ai/api/v1"},
        {"id": "meta-llama/llama-4-maverick", "label": "Llama 4 Maverick (OpenRouter)", "base_url": "https://openrouter.ai/api/v1"},
    ],
}


def get_training_model_ids() -> List[str]:
    """Return modern 2025-2026 HF model IDs ordered newest/most-useful first for Training dropdowns."""
    return [m["id"] for m in HF_BASE_MODELS]


def detect_local_inference_capabilities() -> Dict[str, Any]:
    """Inspect installed Python ML packages & multi-vendor accelerator availability without eager heavy imports."""
    from evonet_studio.core.hardware import (
        AcceleratorBackend,
        detect_accelerator_topology,
        resolve_runtime_policy,
    )

    def _has(pkg: str) -> bool:
        try:
            return importlib.util.find_spec(pkg) is not None
        except Exception:
            return False

    has_torch = _has("torch")
    has_transformers = _has("transformers")
    has_peft = _has("peft")
    has_bnb = _has("bitsandbytes")
    has_accelerate = _has("accelerate")
    has_llama_cpp = _has("llama_cpp")
    has_mlx = _has("mlx") or _has("mlx_lm")
    has_torch_xla = _has("torch_xla")
    has_unsloth = _has("unsloth")

    topo = detect_accelerator_topology()
    policy = resolve_runtime_policy(
        topo,
        has_bnb=has_bnb,
        has_unsloth=has_unsloth,
        has_mlx=has_mlx,
        has_torch_xla=has_torch_xla,
    )

    backend = topo.primary_backend
    primary_device = topo.devices[0].name if topo.devices else ""
    cuda_available = backend == AcceleratorBackend.CUDA
    rocm_available = backend == AcceleratorBackend.ROCM
    mps_available = backend == AcceleratorBackend.MPS
    xpu_available = backend == AcceleratorBackend.XPU
    tpu_available = backend == AcceleratorBackend.TPU_XLA

    return {
        "torch": has_torch,
        "transformers": has_transformers,
        "peft": has_peft,
        "bitsandbytes": has_bnb,
        "accelerate": has_accelerate,
        "llama_cpp": has_llama_cpp,
        "mlx": has_mlx,
        "torch_xla": has_torch_xla,
        "unsloth": has_unsloth,
        # Backwards-compatible CUDA keys
        "cuda_available": cuda_available,
        "cuda_device": primary_device if cuda_available else "",
        # Unified Multi-Accelerator HAL keys
        "accelerator_available": topo.has_accelerator,
        "accelerator_backend": backend.value,
        "accelerator_vendor": topo.primary_vendor,
        "accelerator_device": primary_device,
        "accelerator_count": topo.device_count,
        "accelerator_memory_gb": topo.total_memory_gb,
        "accelerator_memory_kind": topo.primary_memory_kind,
        "rocm_available": rocm_available,
        "mps_available": mps_available,
        "xpu_available": xpu_available,
        "tpu_available": tpu_available,
        "runtime_policy": policy.to_dict(),
        "can_run_hf_local": has_torch and has_transformers,
        "can_run_lora_local": has_torch and has_transformers and has_peft,
        "can_run_mlx_local": has_mlx and mps_available,
        "install_cmd": policy.install_cmd,
    }
