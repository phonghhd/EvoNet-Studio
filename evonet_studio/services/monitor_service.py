"""System, GPU, Cost, and Framework Status monitoring powered by vietnamese-ai v31.3.0."""

from __future__ import annotations

import datetime
import json
import os
import platform
import shutil
import sqlite3
import tempfile
import threading
import time
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

import vietnamese_ai
from vietnamese_ai.monitor.cost_engine import MayTinhTien
from vietnamese_ai.monitor.gpu_monitor import TheoDoiGPU
from vietnamese_ai.monitor.system_monitor import TheoDoiHeThong
from vietnamese_ai.utils.feature_status import bao_cao_ranh_gioi_he_thong

from evonet_studio.core.config import StudioConfig
from evonet_studio.core.crypto_vault import SecretVault
from evonet_studio.core.hardware import (
    AcceleratorBackend,
    detect_accelerator_topology,
    normalize_backend,
    resolve_runtime_policy,
)
from evonet_studio.core.win_compat import get_windows_memory_mb


class MonitorService:
    """Zero-dependency hardware, GPU, cost, and framework capability monitor with persistent GPU cost telemetry."""

    def __init__(self, config: StudioConfig) -> None:
        self.config = config
        self._lock = threading.RLock()
        self._usage_file = config.data_dir / "monitor_usage.json"
        self.sys_monitor = TheoDoiHeThong()
        self.gpu_monitor = TheoDoiGPU()
        # MayTinhTien operates in VND; we track both VND (electric + rental) and USD GPU estimates.
        self.cost_engine = MayTinhTien(
            gia_dien_kwh=config.electricity_rate_vnd_kwh,
            gia_thue_gpu_gio=config.gpu_hourly_rate_usd * 25500.0,
        )
        self.total_gpu_cost_usd: float = 0.0
        self.training_hours: float = 0.0
        self._cost_sessions: List[Dict[str, Any]] = []
        self._started_at = time.time()
        self._load_usage()

    def _load_usage(self) -> None:
        if not self._usage_file.is_file():
            return
        try:
            data = json.loads(self._usage_file.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                self.total_gpu_cost_usd = max(0.0, float(data.get("total_gpu_cost_usd", 0.0) or 0.0))
                self.training_hours = max(0.0, float(data.get("training_hours", 0.0) or 0.0))
                sess = data.get("sessions")
                self._cost_sessions = list(sess[-200:]) if isinstance(sess, list) else []
        except Exception:
            pass

    def _save_usage(self) -> None:
        try:
            self._usage_file.parent.mkdir(parents=True, exist_ok=True)
            payload = {
                "total_gpu_cost_usd": round(self.total_gpu_cost_usd, 6),
                "training_hours": round(self.training_hours, 6),
                "updated_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
                "sessions": self._cost_sessions[-200:],
            }
            tmp = self._usage_file.with_suffix(".tmp")
            tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
            os.replace(tmp, self._usage_file)
        except Exception:
            pass

    def reload_from_disk(self) -> None:
        with self._lock:
            self.total_gpu_cost_usd = 0.0
            self.training_hours = 0.0
            self._cost_sessions = []
            self._load_usage()

    def get_accelerator_topology(
        self,
        *,
        nvml_devices: Optional[List[Dict[str, Any]]] = None,
        ram_total_gb: float = 0.0,
        ram_available_gb: float = 0.0,
    ) -> Any:
        """Discover normalized multi-vendor accelerator topology (CUDA, ROCm, MPS, XPU, TPU, Neuron, CPU)."""
        raw_nvml = nvml_devices
        if raw_nvml is None:
            try:
                raw_nvml = self.gpu_monitor.lay_thong_tin_tat_ca_gpu() or []
            except Exception:
                raw_nvml = []
        return detect_accelerator_topology(
            nvml_devices=raw_nvml,
            ram_total_gb=ram_total_gb,
            ram_available_gb=ram_available_gb,
        )

    def get_system_stats(self) -> Dict[str, Any]:
        sys_info = self.sys_monitor.lay_thong_tin()
        ram_total_mb = float(sys_info.get("ram_tong_mb", 0) or 0)
        ram_used_mb = float(sys_info.get("ram_su_dung_mb", 0) or 0)
        if ram_total_mb <= 0 and os.name == "nt":
            ram_total_mb, ram_used_mb = get_windows_memory_mb()
        ram_total_gb = round(ram_total_mb / 1024.0, 2)
        ram_used_gb = round(ram_used_mb / 1024.0, 2)
        ram_avail_gb = max(0.0, round(ram_total_gb - ram_used_gb, 2))
        ram_percent = round((ram_used_mb / ram_total_mb) * 100.0, 1) if ram_total_mb > 0 else 0.0

        raw_gpus = []
        try:
            raw_gpus = self.gpu_monitor.lay_thong_tin_tat_ca_gpu() or []
        except Exception:
            raw_gpus = []

        topology = self.get_accelerator_topology(
            nvml_devices=raw_gpus,
            ram_total_gb=ram_total_gb,
            ram_available_gb=ram_avail_gb,
        )
        gpus: List[Dict[str, Any]] = [d.to_legacy_gpu_dict() for d in topology.devices]
        total_power_w = sum(float(d.power_w or 0.0) for d in topology.devices)

        if not gpus:
            gpus = [
                {
                    "id": 0,
                    "name": "No Accelerator GPU/TPU detected (CPU/Edge Mode)",
                    "vram_used": 0.0,
                    "vram_total": 0.0,
                    "temp": 0,
                    "util": 0,
                    "power_w": 0.0,
                    "backend": AcceleratorBackend.CPU.value,
                    "vendor": "cpu",
                    "memory_kind": "ram",
                }
            ]

        if total_power_w > 0:
            self.cost_engine.cap_nhat_muc_tieu_thu(total_power_w)

        return {
            "cpu_percent": float(sys_info.get("cpu_phan_tram", 0.0) or 0.0),
            "ram_used": ram_used_gb,
            "ram_total": ram_total_gb,
            "ram_percent": ram_percent,
            "gpus": gpus,
            "accelerator": topology.to_dict(),
            "cost": self.get_cost_report(),
            "uptime_seconds": round(time.time() - self._started_at, 1),
        }

    def _resolve_hourly_rate_usd(self, accelerator_backend: str = "") -> float:
        backend = normalize_backend(accelerator_backend) if accelerator_backend else self.get_accelerator_topology().primary_backend
        if backend == AcceleratorBackend.TPU_XLA:
            env_rate = os.environ.get("EVONET_TPU_HOURLY_RATE_USD", "").strip()
            if env_rate:
                try:
                    return max(0.0, float(env_rate))
                except ValueError:
                    pass
            topo = self.get_accelerator_topology()
            chips = max(1, topo.device_count) if topo.primary_backend == AcceleratorBackend.TPU_XLA else 1
            return round(1.20 * chips, 4)
        return float(self.config.gpu_hourly_rate_usd)

    def record_training_cost(
        self,
        elapsed_hours: float,
        hourly_rate_usd: float | None = None,
        *,
        label: str = "training",
        accelerator_backend: str = "",
    ) -> float:
        rate = (
            self._resolve_hourly_rate_usd(accelerator_backend)
            if hourly_rate_usd is None
            else float(hourly_rate_usd)
        )
        hrs = max(0.0, float(elapsed_hours))
        cost = hrs * max(0.0, rate)
        with self._lock:
            self.training_hours += hrs
            self.total_gpu_cost_usd += cost
            self._cost_sessions.append(
                {
                    "timestamp": datetime.datetime.now(datetime.timezone.utc).isoformat(),
                    "label": str(label or "training")[:80],
                    "accelerator_backend": str(accelerator_backend or "auto"),
                    "hours": round(hrs, 6),
                    "rate_usd": round(max(0.0, rate), 4),
                    "cost_usd": round(cost, 6),
                }
            )
            if len(self._cost_sessions) > 200:
                self._cost_sessions = self._cost_sessions[-200:]
            self._save_usage()
        return cost

    def get_gpu_cost_display(self) -> str:
        with self._lock:
            return f"${self.total_gpu_cost_usd:.2f}"

    def get_cost_report(self) -> Dict[str, Any]:
        engine_report = self.cost_engine.lay_bao_cao_chi_phi()
        topo = self.get_accelerator_topology()
        with self._lock:
            return {
                "estimated_gpu_usd": round(self.total_gpu_cost_usd, 4),
                "estimated_gpu_usd_display": self.get_gpu_cost_display(),
                "training_hours": round(self.training_hours, 4),
                "recorded_sessions": len(self._cost_sessions),
                "accelerator_backend": topo.primary_backend.value,
                "effective_hourly_rate_usd": self._resolve_hourly_rate_usd(topo.primary_backend.value),
                "power_kwh": engine_report.get("tong_kwh", 0.0),
                "electricity_vnd": engine_report.get("chi_phi_dien_vnd", 0.0),
                "rental_vnd": engine_report.get("chi_phi_thue_vnd", 0.0),
                "total_vnd": engine_report.get("tong_chi_phi_vnd", 0.0),
            }

    def get_status_map(self) -> Dict[str, Any]:
        return bao_cao_ranh_gioi_he_thong()

    def get_diagnostics(self) -> Dict[str, Any]:
        import importlib.util

        stats = self.get_system_stats()
        deps_status = {}
        # Use find_spec() instead of eager __import__() to avoid multi-second torch/transformers/vllm startup overhead
        for mod in (
            "numpy",
            "fastapi",
            "uvicorn",
            "pypdf",
            "networkx",
            "onnxruntime",
            "tokenizers",
            "torch",
            "transformers",
            "peft",
            "trl",
            "accelerate",
            "bitsandbytes",
            "unsloth",
            "vllm",
            "mlx",
            "mlx_lm",
            "torch_xla",
            "optimum",
        ):
            try:
                deps_status[mod] = importlib.util.find_spec(mod) is not None
            except Exception:
                deps_status[mod] = False

        accel_info = stats.get("accelerator") or {}
        primary_backend = normalize_backend(accel_info.get("primary_backend", "cpu"))
        policy = resolve_runtime_policy(
            primary_backend,
            has_bnb=deps_status.get("bitsandbytes", False),
            has_unsloth=deps_status.get("unsloth", False),
            has_mlx=deps_status.get("mlx", False) or deps_status.get("mlx_lm", False),
            has_torch_xla=deps_status.get("torch_xla", False),
        )

        return {
            "studio_version": "2.0.0-native",
            "vietnamese_ai_version": getattr(vietnamese_ai, "__version__", "unknown"),
            "python_version": platform.python_version(),
            "platform": platform.platform(),
            "offline_mode": self.config.offline_mode,
            "low_memory_mode": self.config.low_memory_mode,
            "dependencies": deps_status,
            "accelerator": accel_info,
            "runtime_policy": policy.to_dict(),
            "hardware": {
                "cpu_percent": stats["cpu_percent"],
                "ram_used_gb": stats["ram_used"],
                "ram_total_gb": stats["ram_total"],
                "gpu_count": sum(1 for g in stats["gpus"] if g["vram_total"] > 0),
                "accelerator_backend": primary_backend.value,
                "accelerator_vendor": accel_info.get("vendor", "cpu"),
                "gpus": stats["gpus"],
            },
            "hardware_profile": self.classify_hardware_profile(stats),
            "status_map": self.get_status_map(),
        }

    # ------------------------------------------------------------------
    # Phase P5 + Multi-Accelerator HAL: Hardware Advisor, Local Runtime Discovery & Doctor
    # ------------------------------------------------------------------
    def classify_hardware_profile(self, stats: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Classify host hardware (CUDA, ROCm, Apple MPS, Intel XPU, Google TPU, CPU) into actionable tiers."""
        st = stats or self.get_system_stats()
        ram_total = float(st.get("ram_total", 0.0) or 0.0)
        ram_used = float(st.get("ram_used", 0.0) or 0.0)
        ram_avail = max(0.0, round(ram_total - ram_used, 2))
        gpus = [g for g in (st.get("gpus") or []) if float(g.get("vram_total", 0) or 0) > 0]
        max_vram = max((float(g.get("vram_total", 0.0) or 0.0) for g in gpus), default=0.0)
        total_vram = round(sum(float(g.get("vram_total", 0.0) or 0.0) for g in gpus), 2)
        cpu_cores = os.cpu_count() or 1

        accel_meta = st.get("accelerator") if isinstance(st.get("accelerator"), dict) else {}
        inferred_backend_raw = (
            accel_meta.get("primary_backend")
            or (gpus[0].get("backend") if gpus and isinstance(gpus[0], dict) and gpus[0].get("backend") else ("cuda" if gpus else "cpu"))
        )
        backend = normalize_backend(inferred_backend_raw)
        vendor = str(
            accel_meta.get("vendor")
            or (gpus[0].get("vendor") if gpus and isinstance(gpus[0], dict) and gpus[0].get("vendor") else ("nvidia" if gpus else "cpu"))
        )
        mem_kind = str(
            accel_meta.get("memory_kind")
            or (gpus[0].get("memory_kind") if gpus and isinstance(gpus[0], dict) and gpus[0].get("memory_kind") else ("vram" if gpus else "ram"))
        )
        policy = resolve_runtime_policy(backend)

        if backend == AcceleratorBackend.TPU_XLA and gpus:
            tier = "tpu_accelerator"
            label = f"Google Cloud TPU ({len(gpus)} chip • {total_vram:.1f} GB HBM)"
            rec_models = ["qwen3:30b-a3b", "gemma3:27b", "qwen3:14b"] if total_vram >= 32.0 else ["qwen3:8b", "gemma3:4b", "qwen3:14b"]
            rec_preset = "balanced_dora_16gb"
            advice = (
                "Google Cloud TPU (PyTorch/XLA): chạy tối ưu BF16 native với Static Sequence Packing & XLA FSDP/SPMD "
                "(tự động tắt bitsandbytes/Unsloth CUDA); khuyến nghị serving bằng vLLM-TPU."
            )
        elif backend == AcceleratorBackend.MPS and gpus:
            tier = "apple_silicon_unified"
            label = f"Apple Silicon Metal/MPS ({max_vram:.1f} GB Unified GPU Budget / {ram_total:.1f} GB RAM)"
            if max_vram >= 24.0:
                rec_models = ["qwen3:30b-a3b", "gemma3:27b", "qwen3:14b"]
                rec_preset = "balanced_dora_16gb"
            elif max_vram >= 12.0:
                rec_models = ["qwen3:8b", "gemma3:12b", "deepseek-r1:8b"]
                rec_preset = "fast_lora_sft_8gb"
            else:
                rec_models = ["qwen3:4b", "gemma3:4b", "phi4-mini"]
                rec_preset = "fast_lora_sft_8gb"
            advice = (
                "Apple Silicon Unified Memory: tự động tắt bitsandbytes CUDA, chạy FP16/BF16 trên MPS; "
                "khuyến nghị cài `pip install -e '.[mps]'` (mlx-lm) hoặc nối Ollama Metal cho tốc độ tối đa."
            )
        elif max_vram >= 22.0:
            tier = "workstation_24gb_plus"
            tag = "AMD ROCm" if backend == AcceleratorBackend.ROCM else ("Intel XPU" if backend == AcceleratorBackend.XPU else "GPU")
            label = f"{tag} Workstation / Server ({len(gpus)} GPU • {total_vram:.1f} GB {mem_kind.upper()})"
            rec_models = ["qwen3:30b-a3b", "gemma3:27b", "mistral-small3.1"]
            rec_preset = "balanced_dora_16gb"
            advice = (
                "AMD ROCm / HIP Workstation: chạy BF16/FP16 với HF Accelerate + vLLM-ROCm (tự tắt kernel Unsloth/BnB CUDA mặc định)."
                if backend == AcceleratorBackend.ROCM
                else "Đủ lực chạy vLLM/Ollama Qwen3-30B-A3B / Gemma 3 27B cục bộ và Fine-tune LoRA/DoRA/GRPO trực tiếp."
            )
        elif max_vram >= 14.0:
            tier = "mid_gpu_16gb"
            tag = "AMD ROCm" if backend == AcceleratorBackend.ROCM else ("Intel XPU" if backend == AcceleratorBackend.XPU else "GPU")
            label = f"{tag} Tầm trung ({max_vram:.1f} GB {mem_kind.upper()})"
            rec_models = ["qwen3:14b", "gemma3:12b", "deepseek-r1:14b"]
            rec_preset = "balanced_dora_16gb"
            advice = "Tối ưu cho QLoRA/LoRA 8B–14B (Qwen3/Gemma 3/DeepSeek-R1 + Chunked CE/GaLore) và Ollama 12B–14B tốc độ cao."
        elif max_vram >= 6.0:
            tier = "entry_gpu_8gb"
            tag = "AMD ROCm" if backend == AcceleratorBackend.ROCM else ("Intel XPU" if backend == AcceleratorBackend.XPU else "GPU")
            label = f"{tag} Cá nhân ({max_vram:.1f} GB {mem_kind.upper()})"
            rec_models = ["qwen3:8b", "gemma3:4b", "deepseek-r1:8b"]
            rec_preset = "fast_lora_sft_8gb"
            advice = "Nên dùng preset fast_lora_sft_8gb (LoRA + Chunked CE) và Ollama Qwen3 4B–8B / Gemma 3 4B."
        else:
            tier = "cpu_edge"
            label = f"CPU / Edge Laptop ({cpu_cores} cores • {ram_total:.1f} GB RAM)"
            rec_models = ["qwen3:1.7b", "qwen3:4b", "phi4-mini"] if ram_total >= 8.0 else ["qwen3:0.6b", "qwen3:1.7b"]
            rec_preset = "fast_lora_sft_8gb"
            advice = (
                "Chưa phát hiện GPU/TPU tăng tốc: khuyến nghị nối Ollama cục bộ (Qwen3 0.6B–4B) hoặc dùng Privacy Proxy "
                "(tự che PII Nghị định 13 trước khi gọi Gemini 2.5 / GPT-4.1) cho RAG, Chat và trích xuất tài liệu."
            )

        low_mem_rec = bool((0.0 < ram_total <= 8.5) or (0.0 < ram_avail < 3.5))
        return {
            "tier": tier,
            "label": label,
            "accelerator_backend": backend.value,
            "accelerator_vendor": vendor,
            "memory_kind": mem_kind,
            "cpu_cores": cpu_cores,
            "ram_total_gb": round(ram_total, 2),
            "ram_available_gb": ram_avail,
            "gpu_count": len(gpus),
            "max_vram_gb": round(max_vram, 2),
            "total_vram_gb": total_vram,
            "low_memory_recommended": low_mem_rec,
            "low_memory_active": bool(self.config.low_memory_mode),
            "recommended_ollama_models": rec_models,
            "recommended_lora_preset": rec_preset,
            "runtime_policy": policy.to_dict(),
            "advice": advice,
        }

    def discover_local_runtimes(
        self,
        *,
        timeout_sec: float = 1.5,
        http_get: Optional[Callable[..., Any]] = None,
    ) -> Dict[str, Any]:
        """Safely probe loopback-only local LLM runtimes (Ollama, LM Studio, vLLM) for 1-click setup."""
        import httpx

        def _fetch(url: str) -> Any:
            if http_get is not None:
                return http_get(url, timeout=timeout_sec)
            return httpx.get(url, timeout=timeout_sec, follow_redirects=False)

        probes = [
            {
                "id": "ollama",
                "name": "Ollama Local Server",
                "probe_url": "http://127.0.0.1:11434/api/tags",
                "base_url": "http://127.0.0.1:11434",
                "gateway_mode": "ollama",
                "chat_backend": "ollama",
                "kind": "ollama",
            },
            {
                "id": "lmstudio",
                "name": "LM Studio Local Server",
                "probe_url": "http://127.0.0.1:1234/v1/models",
                "base_url": "http://127.0.0.1:1234/v1",
                "gateway_mode": "vllm",
                "chat_backend": "openai_compat",
                "kind": "openai",
            },
            {
                "id": "vllm",
                "name": "vLLM (CUDA / ROCm / TPU) / EvoNet Local OpenAI Server",
                "probe_url": "http://127.0.0.1:8000/v1/models",
                "base_url": "http://127.0.0.1:8000/v1",
                "gateway_mode": "vllm",
                "chat_backend": "openai_compat",
                "kind": "openai",
            },
            {
                "id": "mlx_lm",
                "name": "Apple MLX-LM Local Server (Metal Unified Memory)",
                "probe_url": "http://127.0.0.1:8080/v1/models",
                "base_url": "http://127.0.0.1:8080/v1",
                "gateway_mode": "vllm",
                "chat_backend": "openai_compat",
                "kind": "openai",
            },
            {
                "id": "llama_server",
                "name": "llama.cpp Server (CUDA / ROCm / Metal / Vulkan / CPU)",
                "probe_url": "http://127.0.0.1:8081/v1/models",
                "base_url": "http://127.0.0.1:8081/v1",
                "gateway_mode": "vllm",
                "chat_backend": "openai_compat",
                "kind": "openai",
            },
        ]

        runtimes: List[Dict[str, Any]] = []
        best_quick: Optional[Dict[str, Any]] = None

        for p in probes:
            t0 = time.monotonic()
            reachable = False
            models: List[Dict[str, Any]] = []
            err_msg = ""
            try:
                resp = _fetch(p["probe_url"])
                if getattr(resp, "status_code", 500) == 200:
                    reachable = True
                    body = resp.json() if hasattr(resp, "json") else {}
                    if p["kind"] == "ollama":
                        for m in body.get("models") or []:
                            if isinstance(m, dict) and m.get("name"):
                                sz = float(m.get("size") or 0)
                                models.append(
                                    {
                                        "id": str(m["name"]),
                                        "size_gb": round(sz / (1024.0**3), 2) if sz > 0 else None,
                                    }
                                )
                    else:
                        for m in body.get("data") or []:
                            if isinstance(m, dict) and m.get("id"):
                                models.append({"id": str(m["id"]), "size_gb": None})
                else:
                    err_msg = f"HTTP {getattr(resp, 'status_code', '?')}"
            except Exception as exc:
                err_msg = type(exc).__name__

            lat_ms = round((time.monotonic() - t0) * 1000.0, 1)
            entry = {
                "id": p["id"],
                "name": p["name"],
                "reachable": reachable,
                "base_url": p["base_url"],
                "gateway_mode": p["gateway_mode"],
                "chat_backend": p["chat_backend"],
                "models": models[:30],
                "model_count": len(models),
                "latency_ms": lat_ms,
                "error": "" if reachable else err_msg,
            }
            runtimes.append(entry)
            if reachable and best_quick is None:
                chosen_model = models[0]["id"] if models else ("qwen3:4b" if p["id"] == "ollama" else "local-model")
                best_quick = {
                    "runtime_id": p["id"],
                    "runtime_name": p["name"],
                    "gateway_mode": p["gateway_mode"],
                    "chat_backend": p["chat_backend"],
                    "base_url": p["base_url"],
                    "model": chosen_model,
                }

        hw_profile = self.classify_hardware_profile()
        return {
            "detected_count": sum(1 for r in runtimes if r["reachable"]),
            "runtimes": runtimes,
            "recommended_quick_connect": best_quick,
            "hardware_profile": hw_profile,
        }

    def run_doctor(
        self,
        *,
        check_network: bool = True,
        http_get: Optional[Callable[..., Any]] = None,
    ) -> Dict[str, Any]:
        """Run an 8-point self-diagnostic health & cross-platform readiness check for Tier 1–3 deployments."""
        checks: List[Dict[str, Any]] = []

        def _add(check_id: str, name: str, status: str, detail: str, fix_hint: str = "") -> None:
            checks.append(
                {
                    "id": check_id,
                    "name": name,
                    "status": status,  # ok | warn | error
                    "detail": detail,
                    "fix_hint": fix_hint,
                }
            )

        # 1. Python & OS Platform
        py_ver = platform.python_version()
        py_tuple = tuple(int(x) for x in platform.python_version_tuple()[:2])
        if (3, 10) <= py_tuple <= (3, 14):
            _add("python_os", "Python & Hệ điều hành", "ok", f"Python {py_ver} trên {platform.system()} ({platform.machine()})")
        else:
            _add(
                "python_os",
                "Python & Hệ điều hành",
                "warn",
                f"Python {py_ver} nằm ngoài dải khuyến nghị 3.10–3.14.",
                "Nên dùng Python 3.11 hoặc 3.12 để tương thích tốt nhất với PyTorch/Cython.",
            )

        # 2. Hardware & Memory Profile
        stats = self.get_system_stats()
        hw = self.classify_hardware_profile(stats)
        if hw["low_memory_recommended"] and not hw["low_memory_active"]:
            _add(
                "hardware_mem",
                "Phần cứng & Bộ nhớ RAM/VRAM",
                "warn",
                f"{hw['label']} (RAM trống ~{hw['ram_available_gb']} GB).",
                "Nên bật EVONET_LOW_MEMORY=true để giảm mức tiêu thụ RAM cache và giới hạn job chạy đồng thời.",
            )
        else:
            _add(
                "hardware_mem",
                "Phần cứng & Bộ nhớ RAM/VRAM",
                "ok",
                f"{hw['label']} • Low-Memory: {'BẬT' if hw['low_memory_active'] else 'TẮT'}. {hw['advice']}",
            )

        # 3. Core Dependencies (non-eager find_spec check avoids loading torch/sentence_transformers in --doctor)
        import importlib.util

        missing_req: List[str] = []
        for mod in ("vietnamese_ai", "cryptography", "fastapi", "uvicorn", "httpx", "pypdf"):
            try:
                if importlib.util.find_spec(mod) is None:
                    missing_req.append(mod)
            except Exception:
                missing_req.append(mod)
        opt_missing: List[str] = []
        for mod in ("sentence_transformers", "torch"):
            try:
                if importlib.util.find_spec(mod) is None:
                    opt_missing.append(mod)
            except Exception:
                opt_missing.append(mod)
        if missing_req:
            _add(
                "dependencies",
                "Thư viện lõi bắt buộc",
                "error",
                f"Thiếu thư viện bắt buộc: {', '.join(missing_req)}",
                "Chạy: pip install -r requirements.txt",
            )
        elif opt_missing:
            install_hint = (hw.get("runtime_policy") or {}).get("install_cmd") or "pip install -e '.[cuda]'"
            _add(
                "dependencies",
                "Thư viện lõi & Tùy chọn AI",
                "ok",
                f"Đủ 100% thư viện lõi (vietnamese-ai {getattr(vietnamese_ai, '__version__', '?')}). Chưa cài tùy chọn: {', '.join(opt_missing)}.",
                f"Tùy chọn: pip install 'evonet-studio[rag]' (embedding ngữ nghĩa) hoặc {install_hint} (tăng tốc {hw.get('accelerator_backend', 'cpu').upper()}).",
            )
        else:
            _add(
                "dependencies",
                "Thư viện lõi & Tùy chọn AI",
                "ok",
                f"Đầy đủ thư viện lõi + PyTorch + Sentence-Transformers (vietnamese-ai {getattr(vietnamese_ai, '__version__', '?')}).",
            )

        # 4. Storage, Write Permissions & Disk Space
        try:
            self.config.ensure_directories()
            probe_f = self.config.data_dir / ".doctor_write_probe"
            probe_f.write_text("ok", encoding="utf-8")
            probe_f.unlink(missing_ok=True)
            disk_free_gb = round(shutil.disk_usage(self.config.data_dir).free / (1024.0**3), 2)
            if disk_free_gb < 2.0:
                _add(
                    "storage",
                    "Ổ đĩa & Quyền ghi dữ liệu",
                    "warn",
                    f"Ghi được vào {self.config.data_dir}, nhưng dung lượng trống chỉ còn {disk_free_gb} GB.",
                    "Giải phóng tối thiểu 5 GB trống trước khi tải model hoặc tạo bản sao lưu.",
                )
            else:
                _add(
                    "storage",
                    "Ổ đĩa & Quyền ghi dữ liệu",
                    "ok",
                    f"Ghi tốt vào data/ & outputs/ • Dung lượng trống: {disk_free_gb} GB.",
                )
        except Exception as exc:
            _add(
                "storage",
                "Ổ đĩa & Quyền ghi dữ liệu",
                "error",
                f"Không thể ghi vào {self.config.data_dir}: {exc}",
                "Kiểm tra quyền ghi thư mục data/ và outputs/ (chmod/chown hoặc quyền Administrator trên Windows).",
            )

        # 5. SecretVault AES-256-GCM Self-Test & ACL
        try:
            vault = SecretVault(self.config.auth_dir)
            ct = vault.encrypt_secret("evonet-doctor-probe", aad="doctor:probe")
            pt = vault.decrypt_secret(ct, aad="doctor:probe", strict=True)
            assert pt == "evonet-doctor-probe"
            vs = vault.status_summary()
            acl_ok = bool((vs.get("key_file_acl") or {}).get("hardened", False))
            if acl_ok or vs.get("external_master_key"):
                _add(
                    "crypto_vault",
                    "SecretVault AES-256-GCM & Khóa gốc",
                    "ok",
                    f"AES-256-GCM hoạt động tốt • Nguồn khóa: {vs['key_source']} ({(vs.get('key_file_acl') or {}).get('mode', 'ok')}).",
                )
            else:
                _add(
                    "crypto_vault",
                    "SecretVault AES-256-GCM & Khóa gốc",
                    "warn",
                    f"AES-256-GCM hoạt động tốt nhưng quyền ACL file .master.key chưa siết chặt trên {os.name}.",
                    "Đặt biến môi trường EVONET_MASTER_KEY hoặc giới hạn quyền đọc file data/auth/.master.key chỉ cho user hiện tại.",
                )
        except Exception as exc:
            _add(
                "crypto_vault",
                "SecretVault AES-256-GCM & Khóa gốc",
                "error",
                f"Lỗi khởi tạo SecretVault: {exc}",
                "Cài cryptography>=42.0.0 và kiểm tra quyền thư mục data/auth/.",
            )

        # 6. SQLite WAL Readiness
        try:
            tmp_fd, tmp_db = tempfile.mkstemp(prefix="evonet_doc_", suffix=".db", dir=str(self.config.data_dir))
            os.close(tmp_fd)
            try:
                conn = sqlite3.connect(tmp_db, timeout=3.0)
                mode = conn.execute("PRAGMA journal_mode=WAL").fetchone()
                conn.execute("PRAGMA foreign_keys=ON")
                conn.close()
                _add(
                    "sqlite_wal",
                    "SQLite WAL & Khóa ngoại",
                    "ok",
                    f"SQLite {sqlite3.sqlite_version} hỗ trợ WAL ({mode[0] if mode else 'ok'}) & Foreign Keys.",
                )
            finally:
                for suf in ("", "-wal", "-shm"):
                    try:
                        Path(f"{tmp_db}{suf}").unlink(missing_ok=True)
                    except OSError:
                        pass
        except Exception as exc:
            _add("sqlite_wal", "SQLite WAL & Khóa ngoại", "error", f"Lỗi kiểm tra SQLite WAL: {exc}")

        # 7. Local LLM Runtimes (Ollama / LM Studio / vLLM)
        disc = self.discover_local_runtimes(timeout_sec=1.0, http_get=http_get)
        if disc["detected_count"] > 0:
            found_desc = ", ".join(
                f"{r['name']} ({r['model_count']} model)" for r in disc["runtimes"] if r["reachable"]
            )
            _add("local_llm", "LLM cục bộ (Ollama / LM Studio / vLLM)", "ok", f"Phát hiện: {found_desc}.")
        else:
            _add(
                "local_llm",
                "LLM cục bộ (Ollama / LM Studio / vLLM)",
                "warn",
                "Chưa thấy Ollama (11434), LM Studio (1234) hay vLLM (8000) đang chạy.",
                f"Gợi ý cài Ollama và chạy: ollama pull {hw['recommended_ollama_models'][0]} (hoặc dùng Privacy Proxy nối Gemini/OpenAI).",
            )

        # 8. Portal / CRL Connectivity
        if self.config.offline_mode or not check_network:
            _add(
                "portal_network",
                "Kết nối EvoNet Portal & CRL",
                "ok",
                "Đang chạy chế độ Offline / Air-Gapped (bỏ qua kiểm tra mạng ra ngoài).",
            )
        else:
            try:
                import httpx

                url = f"{self.config.portal_url.rstrip('/')}/api/public-key"
                resp = http_get(url, timeout=3.0) if http_get is not None else httpx.get(url, timeout=3.0)
                if getattr(resp, "status_code", 500) == 200:
                    _add("portal_network", "Kết nối EvoNet Portal & CRL", "ok", f"Kết nối tốt tới {self.config.portal_url}.")
                else:
                    _add(
                        "portal_network",
                        "Kết nối EvoNet Portal & CRL",
                        "warn",
                        f"Portal phản hồi HTTP {getattr(resp, 'status_code', '?')}.",
                        "Kiểm tra tường lửa / proxy hoặc bật EVONET_OFFLINE=true nếu chạy mạng cô lập.",
                    )
            except Exception as exc:
                _add(
                    "portal_network",
                    "Kết nối EvoNet Portal & CRL",
                    "warn",
                    f"Không kết nối được Portal ({type(exc).__name__}).",
                    "Nếu máy không có Internet, kích hoạt bằng file license.key offline và bật EVONET_OFFLINE=true.",
                )

        err_n = sum(1 for c in checks if c["status"] == "error")
        warn_n = sum(1 for c in checks if c["status"] == "warn")
        ok_n = sum(1 for c in checks if c["status"] == "ok")
        overall = "error" if err_n > 0 else ("warn" if warn_n > 0 else "ok")
        return {
            "overall_status": overall,
            "passed_count": ok_n,
            "warn_count": warn_n,
            "error_count": err_n,
            "checks": checks,
            "hardware_profile": hw,
            "local_runtimes": disc,
            "offline_mode": self.config.offline_mode,
            "low_memory_mode": self.config.low_memory_mode,
            "timestamp": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        }
