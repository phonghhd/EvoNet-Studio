"""Multi-Accelerator Hardware Abstraction Layer (HAL) for EvoNet-Studio.

Provides fast, zero-eager-import hardware discovery, capability introspection,
safe precision/quantization policy resolution, subprocess device-isolation env
generation, and unified cache cleanup across:
- NVIDIA CUDA (`cuda`)
- AMD ROCm / HIP (`rocm`)
- Apple Silicon Metal / MPS / MLX (`mps`)
- Intel Arc / Data Center Max (`xpu`)
- Google Cloud TPU / PyTorch XLA (`tpu_xla`)
- AWS Trainium / Inferentia (`neuron`)
- CPU / Edge (`cpu`)
"""

from __future__ import annotations

import importlib.util
import json
import os
import platform
import re
import shutil
import subprocess
import sys
from dataclasses import asdict, dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple


class AcceleratorBackend(str, Enum):
    """Canonical compute accelerator backends supported by EvoNet-Studio HAL."""

    CUDA = "cuda"
    ROCM = "rocm"
    MPS = "mps"
    XPU = "xpu"
    TPU_XLA = "tpu_xla"
    NEURON = "neuron"
    CPU = "cpu"


_VISIBLE_ENV_MAP: Dict[AcceleratorBackend, str] = {
    AcceleratorBackend.CUDA: "CUDA_VISIBLE_DEVICES",
    AcceleratorBackend.ROCM: "HIP_VISIBLE_DEVICES",
    AcceleratorBackend.MPS: "",
    AcceleratorBackend.XPU: "ZE_AFFINITY_MASK",
    AcceleratorBackend.TPU_XLA: "TPU_VISIBLE_CHIPS",
    AcceleratorBackend.NEURON: "NEURON_RT_VISIBLE_CORES",
    AcceleratorBackend.CPU: "",
}

_K8S_RESOURCE_MAP: Dict[AcceleratorBackend, str] = {
    AcceleratorBackend.CUDA: "nvidia.com/gpu",
    AcceleratorBackend.ROCM: "amd.com/gpu",
    AcceleratorBackend.MPS: "",
    AcceleratorBackend.XPU: "gpu.intel.com/xe",
    AcceleratorBackend.TPU_XLA: "google.com/tpu",
    AcceleratorBackend.NEURON: "aws.amazon.com/neuron",
    AcceleratorBackend.CPU: "",
}

_VENDOR_MAP: Dict[AcceleratorBackend, str] = {
    AcceleratorBackend.CUDA: "nvidia",
    AcceleratorBackend.ROCM: "amd",
    AcceleratorBackend.MPS: "apple",
    AcceleratorBackend.XPU: "intel",
    AcceleratorBackend.TPU_XLA: "google",
    AcceleratorBackend.NEURON: "aws",
    AcceleratorBackend.CPU: "cpu",
}

_TPU_HBM_PER_CHIP_GB: Dict[str, float] = {
    "v2": 8.0,
    "v3": 16.0,
    "v4": 32.0,
    "v5e": 16.0,
    "v5litepod": 16.0,
    "v5p": 95.0,
    "v6e": 32.0,
    "trillium": 32.0,
}


def _has_package(pkg: str) -> bool:
    try:
        return importlib.util.find_spec(pkg) is not None
    except Exception:
        return False


def _run_cmd(cmd: Sequence[str], timeout: float = 2.5) -> Tuple[int, str, str]:
    try:
        proc = subprocess.run(
            list(cmd),
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
        return int(proc.returncode), proc.stdout or "", proc.stderr or ""
    except Exception:
        return 1, "", ""


def normalize_backend(value: Any) -> AcceleratorBackend:
    """Normalize arbitrary strings/enums to a valid `AcceleratorBackend`."""
    if isinstance(value, AcceleratorBackend):
        return value
    raw = str(value or "").strip().lower()
    aliases = {
        "nvidia": AcceleratorBackend.CUDA,
        "cuda": AcceleratorBackend.CUDA,
        "amd": AcceleratorBackend.ROCM,
        "hip": AcceleratorBackend.ROCM,
        "rocm": AcceleratorBackend.ROCM,
        "apple": AcceleratorBackend.MPS,
        "metal": AcceleratorBackend.MPS,
        "mlx": AcceleratorBackend.MPS,
        "mps": AcceleratorBackend.MPS,
        "intel": AcceleratorBackend.XPU,
        "xpu": AcceleratorBackend.XPU,
        "tpu": AcceleratorBackend.TPU_XLA,
        "xla": AcceleratorBackend.TPU_XLA,
        "tpu_xla": AcceleratorBackend.TPU_XLA,
        "google": AcceleratorBackend.TPU_XLA,
        "neuron": AcceleratorBackend.NEURON,
        "trainium": AcceleratorBackend.NEURON,
        "inferentia": AcceleratorBackend.NEURON,
        "aws": AcceleratorBackend.NEURON,
        "cpu": AcceleratorBackend.CPU,
        "none": AcceleratorBackend.CPU,
    }
    return aliases.get(raw, AcceleratorBackend.CPU)


def k8s_resource_for_accelerator(accelerator_type: str) -> str:
    """Return Kubernetes extended resource key for a given accelerator/vendor name."""
    backend = normalize_backend(accelerator_type)
    return _K8S_RESOURCE_MAP.get(backend, "")


def visible_env_for_backend(backend: Any) -> str:
    """Return the primary device-isolation environment variable for `backend`."""
    return _VISIBLE_ENV_MAP.get(normalize_backend(backend), "")


@dataclass
class AcceleratorDevice:
    """Normalized physical or logical compute accelerator device."""

    backend: AcceleratorBackend
    vendor: str
    index: int
    name: str
    memory_total_gb: float
    memory_used_gb: float = 0.0
    memory_kind: str = "vram"  # vram | hbm | unified | ram
    temp_c: float = 0.0
    util_pct: float = 0.0
    power_w: float = 0.0
    supports_bf16: bool = False
    supports_fp16: bool = False
    supports_bnb_4bit: bool = False
    compute_capability: str = ""

    @property
    def visible_env_var(self) -> str:
        return _VISIBLE_ENV_MAP.get(self.backend, "")

    @property
    def k8s_resource_key(self) -> str:
        return _K8S_RESOURCE_MAP.get(self.backend, "")

    @property
    def torch_device_str(self) -> str:
        if self.backend in (AcceleratorBackend.CUDA, AcceleratorBackend.ROCM):
            return f"cuda:{self.index}"
        if self.backend == AcceleratorBackend.MPS:
            return "mps"
        if self.backend == AcceleratorBackend.XPU:
            return f"xpu:{self.index}"
        if self.backend in (AcceleratorBackend.TPU_XLA, AcceleratorBackend.NEURON):
            return "xla"
        return "cpu"

    def to_dict(self) -> Dict[str, Any]:
        d = asdict(self)
        d["backend"] = self.backend.value
        d["visible_env_var"] = self.visible_env_var
        d["k8s_resource_key"] = self.k8s_resource_key
        d["torch_device"] = self.torch_device_str
        return d

    def to_legacy_gpu_dict(self) -> Dict[str, Any]:
        """Backwards-compatible dict shape expected by MonitorService & Web UI KPI cards."""
        return {
            "id": self.index,
            "name": self.name,
            "vram_used": round(float(self.memory_used_gb), 2),
            "vram_total": round(float(self.memory_total_gb), 2),
            "temp": round(float(self.temp_c), 1) if self.temp_c else 0,
            "util": round(float(self.util_pct), 1) if self.util_pct else 0,
            "power_w": round(float(self.power_w), 1),
            "backend": self.backend.value,
            "vendor": self.vendor,
            "memory_kind": self.memory_kind,
            "supports_bf16": self.supports_bf16,
            "supports_fp16": self.supports_fp16,
            "supports_bnb_4bit": self.supports_bnb_4bit,
            "visible_env_var": self.visible_env_var,
            "k8s_resource_key": self.k8s_resource_key,
        }


@dataclass
class AcceleratorTopology:
    """Host accelerator topology snapshot across all supported vendors."""

    primary_backend: AcceleratorBackend
    devices: List[AcceleratorDevice] = field(default_factory=list)
    cpu_cores: int = field(default_factory=lambda: os.cpu_count() or 1)
    ram_total_gb: float = 0.0
    ram_available_gb: float = 0.0
    os_name: str = field(default_factory=platform.system)
    arch: str = field(default_factory=platform.machine)
    probe_source: str = "auto"

    @property
    def has_accelerator(self) -> bool:
        return bool(self.devices) and self.primary_backend != AcceleratorBackend.CPU

    @property
    def device_count(self) -> int:
        return len(self.devices)

    @property
    def primary_vendor(self) -> str:
        if self.devices:
            return self.devices[0].vendor
        return _VENDOR_MAP.get(self.primary_backend, "cpu")

    @property
    def primary_memory_kind(self) -> str:
        if self.devices:
            return self.devices[0].memory_kind
        return "ram"

    @property
    def total_memory_gb(self) -> float:
        return round(sum(float(d.memory_total_gb) for d in self.devices), 2)

    @property
    def max_memory_gb(self) -> float:
        return round(max((float(d.memory_total_gb) for d in self.devices), default=0.0), 2)

    @property
    def visible_env_var(self) -> str:
        return _VISIBLE_ENV_MAP.get(self.primary_backend, "")

    @property
    def k8s_resource_key(self) -> str:
        return _K8S_RESOURCE_MAP.get(self.primary_backend, "")

    @property
    def summary_label(self) -> str:
        if not self.devices:
            return f"CPU / Edge ({self.cpu_cores} cores)"
        d0 = self.devices[0]
        mem_tag = d0.memory_kind.upper()
        if len(self.devices) == 1:
            return f"{d0.name} ({d0.memory_total_gb:.1f} GB {mem_tag} • {self.primary_backend.value.upper()})"
        return (
            f"{len(self.devices)}× {d0.name} "
            f"({self.total_memory_gb:.1f} GB {mem_tag} • {self.primary_backend.value.upper()})"
        )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "primary_backend": self.primary_backend.value,
            "vendor": self.primary_vendor,
            "has_accelerator": self.has_accelerator,
            "device_count": self.device_count,
            "memory_kind": self.primary_memory_kind,
            "total_memory_gb": self.total_memory_gb,
            "max_memory_gb": self.max_memory_gb,
            "visible_env_var": self.visible_env_var,
            "k8s_resource_key": self.k8s_resource_key,
            "summary_label": self.summary_label,
            "cpu_cores": self.cpu_cores,
            "ram_total_gb": round(float(self.ram_total_gb), 2),
            "ram_available_gb": round(float(self.ram_available_gb), 2),
            "os_name": self.os_name,
            "arch": self.arch,
            "probe_source": self.probe_source,
            "devices": [d.to_dict() for d in self.devices],
        }


@dataclass
class RuntimePolicy:
    """Resolved safe execution policy for loading/training/serving on a target accelerator."""

    backend: AcceleratorBackend
    torch_device: str
    device_map: Optional[str]
    dtype: str  # bfloat16 | float16 | float32
    use_bnb_4bit: bool
    use_bnb_8bit: bool
    use_grad_scaler: bool
    requires_static_shapes: bool
    recommended_training_backend: str
    recommended_serving_backend: str
    install_extra: str
    install_cmd: str
    warnings: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        d = asdict(self)
        d["backend"] = self.backend.value
        return d


# ---------------------------------------------------------------------------
# Vendor Probes (Fast, Safe, Non-Eager-Import)
# ---------------------------------------------------------------------------
def _parse_simulated_accelerator(env_val: str) -> Optional[AcceleratorTopology]:
    """Parse `EVONET_SIMULATED_ACCELERATOR=<backend>[:<count>[:<mem_gb>[:<name>]]]` for deterministic tests."""
    raw = str(env_val or "").strip()
    if not raw:
        return None
    parts = [p.strip() for p in raw.split(":")]
    backend = normalize_backend(parts[0])
    if backend == AcceleratorBackend.CPU:
        return AcceleratorTopology(primary_backend=AcceleratorBackend.CPU, devices=[], probe_source="env_simulated")
    count = max(1, min(int(parts[1]), 64)) if len(parts) >= 2 and parts[1].isdigit() else 1
    try:
        mem_gb = float(parts[2]) if len(parts) >= 3 and parts[2] else 16.0
    except ValueError:
        mem_gb = 16.0
    default_names = {
        AcceleratorBackend.CUDA: "NVIDIA Simulated GPU",
        AcceleratorBackend.ROCM: "AMD Instinct MI300X (Simulated)",
        AcceleratorBackend.MPS: "Apple M3 Max (Unified Memory)",
        AcceleratorBackend.XPU: "Intel Data Center GPU Max (Simulated)",
        AcceleratorBackend.TPU_XLA: "Google Cloud TPU v5e",
        AcceleratorBackend.NEURON: "AWS Trainium Core",
    }
    name = parts[3] if len(parts) >= 4 and parts[3] else default_names.get(backend, f"{backend.value.upper()} Device")
    mem_kind = (
        "hbm"
        if backend in (AcceleratorBackend.TPU_XLA, AcceleratorBackend.NEURON)
        else ("unified" if backend == AcceleratorBackend.MPS else "vram")
    )
    devices = [
        AcceleratorDevice(
            backend=backend,
            vendor=_VENDOR_MAP[backend],
            index=i,
            name=name,
            memory_total_gb=mem_gb,
            memory_used_gb=0.0,
            memory_kind=mem_kind,
            supports_bf16=(
                _apple_brand_supports_bf16(name)
                if backend == AcceleratorBackend.MPS
                else backend
                in (
                    AcceleratorBackend.CUDA,
                    AcceleratorBackend.ROCM,
                    AcceleratorBackend.XPU,
                    AcceleratorBackend.TPU_XLA,
                    AcceleratorBackend.NEURON,
                )
            ),
            supports_fp16=backend != AcceleratorBackend.TPU_XLA,
            supports_bnb_4bit=(backend == AcceleratorBackend.CUDA),
        )
        for i in range(count)
    ]
    return AcceleratorTopology(primary_backend=backend, devices=devices, probe_source="env_simulated")


def _probe_tpu(
    *,
    env: Optional[Dict[str, str]] = None,
    dev_root: Path = Path("/dev"),
) -> List[AcceleratorDevice]:
    """Detect Google Cloud TPU chips via PJRT/env vars, `/dev/accel*`, or loaded `torch_xla`."""
    e = os.environ if env is None else env
    pjrt = str(e.get("PJRT_DEVICE") or "").strip().upper()
    tpu_name = str(e.get("TPU_NAME") or e.get("TPU_ACCELERATOR_TYPE") or e.get("TPU_TYPE") or "").strip()
    chips_env = str(e.get("TPU_VISIBLE_CHIPS") or "").strip()

    accel_nodes: List[Path] = []
    if dev_root.exists():
        try:
            accel_nodes = sorted(dev_root.glob("accel*"))
        except OSError:
            accel_nodes = []

    has_torch_xla_loaded = "torch_xla" in sys.modules
    is_tpu_present = bool(pjrt == "TPU" or tpu_name or chips_env or accel_nodes)
    if not is_tpu_present and has_torch_xla_loaded:
        try:
            import torch_xla.core.xla_model as xm  # type: ignore

            if str(xm.xla_device_hw(xm.xla_device())).upper() == "TPU":
                is_tpu_present = True
        except Exception:
            pass

    if not is_tpu_present:
        return []

    # Determine chip count
    chip_count = 0
    if chips_env:
        chip_count = len([c for c in chips_env.split(",") if c.strip()])
    if chip_count <= 0 and accel_nodes:
        chip_count = len(accel_nodes)
    if chip_count <= 0:
        bounds = str(e.get("TPU_CHIPS_PER_HOST_BOUNDS") or "").strip()
        if bounds:
            nums = [int(x) for x in re.findall(r"\d+", bounds)]
            if nums:
                prod = 1
                for n in nums:
                    prod *= max(1, n)
                chip_count = prod
    if chip_count <= 0 and tpu_name:
        m = re.search(r"-(\d+)$", tpu_name)
        if m:
            chip_count = min(8, max(1, int(m.group(1))))
    if chip_count <= 0:
        chip_count = 1

    # Determine TPU generation & HBM per chip
    gen_key = "v5e"
    low = tpu_name.lower()
    for candidate in ("v6e", "trillium", "v5p", "v5litepod", "v5e", "v4", "v3", "v2"):
        if candidate in low:
            gen_key = candidate
            break
    hbm_gb = _TPU_HBM_PER_CHIP_GB.get(gen_key, 16.0)
    display_name = f"Google Cloud TPU ({tpu_name or gen_key})"

    return [
        AcceleratorDevice(
            backend=AcceleratorBackend.TPU_XLA,
            vendor="google",
            index=i,
            name=display_name,
            memory_total_gb=hbm_gb,
            memory_used_gb=0.0,
            memory_kind="hbm",
            supports_bf16=True,
            supports_fp16=False,
            supports_bnb_4bit=False,
            compute_capability=gen_key,
        )
        for i in range(chip_count)
    ]


def _cuda_cc_supports_bf16(cc_raw: Any) -> Optional[bool]:
    """Determine native BF16 support from CUDA compute capability (Ampere sm_80+ => major >= 8)."""
    if cc_raw is None:
        return None
    if isinstance(cc_raw, (tuple, list)) and cc_raw:
        try:
            major = int(cc_raw[0])
            return (major >= 8) if major > 0 else None
        except (TypeError, ValueError):
            return None
    s = str(cc_raw).strip()
    if not s or s.upper() in ("N/A", "[N/A]"):
        return None
    m = re.match(r"^(\d+)(?:\.(\d+))?$", s)
    if not m:
        return None
    major = int(m.group(1))
    return (major >= 8) if major > 0 else None


def _cuda_name_bf16_fallback(name: str) -> bool:
    """Fallback BF16 heuristic by GPU model name used ONLY when CUDA compute capability is unavailable."""
    upper = str(name or "").upper()
    return any(
        tag in upper
        for tag in (
            "RTX 30",
            "RTX 40",
            "RTX 50",
            "A10",
            "A30",
            "A40",
            "A100",
            "H100",
            "H200",
            "B100",
            "B200",
            "L4",
            "L40",
            "RTX A",
        )
    )


def _apple_brand_supports_bf16(brand_str: str) -> bool:
    """Apple M2+ (Apple8+ GPU) supports hardware BF16; M1 and unknown Apple Silicon default conservatively to False."""
    s = str(brand_str or "").strip()
    if not s:
        return False
    return bool(re.search(r"\bM([2-9]|\d{2,})\b", s, re.IGNORECASE))


def _probe_cuda(
    *,
    nvml_devices: Optional[Sequence[Dict[str, Any]]] = None,
    run_cmd: Callable[[Sequence[str]], Tuple[int, str, str]] = _run_cmd,
    which: Callable[[str], Optional[str]] = shutil.which,
) -> List[AcceleratorDevice]:
    """Detect NVIDIA CUDA GPUs via NVML list, loaded PyTorch (non-HIP), or `nvidia-smi`."""
    devices: List[AcceleratorDevice] = []
    if nvml_devices:
        for idx, g in enumerate(nvml_devices):
            vram_total_mb = float(g.get("vram_tong_mb", g.get("vram_total_mb", 0)) or 0)
            vram_used_mb = float(g.get("vram_su_dung_mb", g.get("vram_used_mb", 0)) or 0)
            if vram_total_mb <= 0:
                vram_total_gb = float(g.get("vram_total", 0) or 0)
                vram_used_gb = float(g.get("vram_used", 0) or 0)
            else:
                vram_total_gb = round(vram_total_mb / 1024.0, 2)
                vram_used_gb = round(vram_used_mb / 1024.0, 2)
            if vram_total_gb <= 0:
                continue
            name = str(g.get("ten") or g.get("name") or f"NVIDIA GPU #{idx}")
            cc_raw = g.get("compute_capability", g.get("cc"))
            if cc_raw is None and g.get("major") is not None:
                cc_raw = f"{g.get('major')}.{g.get('minor', 0)}"
            cc_bf16 = _cuda_cc_supports_bf16(cc_raw)
            bf16_ok = cc_bf16 if cc_bf16 is not None else _cuda_name_bf16_fallback(name)
            devices.append(
                AcceleratorDevice(
                    backend=AcceleratorBackend.CUDA,
                    vendor="nvidia",
                    index=int(g.get("id", idx)),
                    name=name,
                    memory_total_gb=vram_total_gb,
                    memory_used_gb=vram_used_gb,
                    memory_kind="vram",
                    temp_c=float(g.get("nhiet_do_c", g.get("temp", 0)) or 0),
                    util_pct=float(g.get("tai_phan_tram", g.get("util", 0)) or 0),
                    power_w=float(g.get("cong_suat_w", g.get("power_w", 0)) or 0),
                    supports_bf16=bf16_ok,
                    supports_fp16=True,
                    supports_bnb_4bit=True,
                    compute_capability=str(cc_raw or ""),
                )
            )
        if devices:
            return devices

    # Check already-imported PyTorch CUDA (explicitly excluding AMD ROCm HIP builds)
    torch_mod = sys.modules.get("torch")
    if torch_mod is not None:
        try:
            is_hip = bool(getattr(getattr(torch_mod, "version", None), "hip", None))
            if not is_hip and getattr(getattr(torch_mod, "cuda", None), "is_available", lambda: False)():
                count = int(torch_mod.cuda.device_count())
                global_bf16 = bool(getattr(torch_mod.cuda, "is_bf16_supported", lambda: False)())
                for i in range(count):
                    props = torch_mod.cuda.get_device_properties(i)
                    total_gb = round(float(getattr(props, "total_memory", 0)) / (1024.0**3), 2)
                    used_gb = 0.0
                    try:
                        used_gb = round(float(torch_mod.cuda.memory_allocated(i)) / (1024.0**3), 2)
                    except Exception:
                        pass
                    major = int(getattr(props, "major", 0) or 0)
                    minor = int(getattr(props, "minor", 0) or 0)
                    cc = f"{major}.{minor}" if major > 0 else ""
                    bf16_ok = (major >= 8) if major > 0 else global_bf16
                    devices.append(
                        AcceleratorDevice(
                            backend=AcceleratorBackend.CUDA,
                            vendor="nvidia",
                            index=i,
                            name=str(torch_mod.cuda.get_device_name(i)),
                            memory_total_gb=total_gb,
                            memory_used_gb=used_gb,
                            memory_kind="vram",
                            supports_bf16=bf16_ok,
                            supports_fp16=True,
                            supports_bnb_4bit=True,
                            compute_capability=cc,
                        )
                    )
                if devices:
                    return devices
        except Exception:
            pass

    # Lightweight CLI probe (~20ms) without importing PyTorch
    if which("nvidia-smi"):
        rc, out, _ = run_cmd(
            [
                "nvidia-smi",
                "--query-gpu=index,name,memory.total,memory.used,temperature.gpu,utilization.gpu,power.draw,compute_cap",
                "--format=csv,noheader,nounits",
            ]
        )
        if rc != 0 or not out.strip():
            rc, out, _ = run_cmd(
                [
                    "nvidia-smi",
                    "--query-gpu=index,name,memory.total,memory.used,temperature.gpu,utilization.gpu,power.draw",
                    "--format=csv,noheader,nounits",
                ]
            )
        if rc == 0 and out.strip():
            for line in out.strip().splitlines():
                cols = [c.strip() for c in line.split(",")]
                if len(cols) < 4:
                    continue
                try:
                    idx = int(cols[0])
                    name = cols[1]
                    tot_gb = round(float(cols[2]) / 1024.0, 2)
                    used_gb = round(float(cols[3]) / 1024.0, 2)
                    temp = float(cols[4]) if len(cols) > 4 and cols[4] not in ("", "N/A", "[N/A]") else 0.0
                    util = float(cols[5]) if len(cols) > 5 and cols[5] not in ("", "N/A", "[N/A]") else 0.0
                    pwr = float(cols[6]) if len(cols) > 6 and cols[6] not in ("", "N/A", "[N/A]") else 0.0
                    cc_str = cols[7] if len(cols) > 7 and cols[7] not in ("", "N/A", "[N/A]") else ""
                except ValueError:
                    continue
                if tot_gb <= 0:
                    continue
                cc_bf16 = _cuda_cc_supports_bf16(cc_str)
                bf16_ok = cc_bf16 if cc_bf16 is not None else _cuda_name_bf16_fallback(name)
                devices.append(
                    AcceleratorDevice(
                        backend=AcceleratorBackend.CUDA,
                        vendor="nvidia",
                        index=idx,
                        name=name,
                        memory_total_gb=tot_gb,
                        memory_used_gb=used_gb,
                        memory_kind="vram",
                        temp_c=temp,
                        util_pct=util,
                        power_w=pwr,
                        supports_bf16=bf16_ok,
                        supports_fp16=True,
                        supports_bnb_4bit=True,
                        compute_capability=cc_str,
                    )
                )
    return devices


def _probe_rocm(
    *,
    run_cmd: Callable[[Sequence[str]], Tuple[int, str, str]] = _run_cmd,
    which: Callable[[str], Optional[str]] = shutil.which,
    drm_root: Path = Path("/sys/class/drm"),
) -> List[AcceleratorDevice]:
    """Detect AMD ROCm / HIP GPUs via loaded PyTorch HIP, `amd-smi`/`rocm-smi`, or Linux sysfs DRM."""
    devices: List[AcceleratorDevice] = []

    # 1. Already-imported PyTorch built with ROCm/HIP
    torch_mod = sys.modules.get("torch")
    if torch_mod is not None:
        try:
            hip_ver = getattr(getattr(torch_mod, "version", None), "hip", None)
            if hip_ver and getattr(getattr(torch_mod, "cuda", None), "is_available", lambda: False)():
                count = int(torch_mod.cuda.device_count())
                bf16_ok = bool(getattr(torch_mod.cuda, "is_bf16_supported", lambda: True)())
                for i in range(count):
                    props = torch_mod.cuda.get_device_properties(i)
                    total_gb = round(float(getattr(props, "total_memory", 0)) / (1024.0**3), 2)
                    used_gb = 0.0
                    try:
                        used_gb = round(float(torch_mod.cuda.memory_allocated(i)) / (1024.0**3), 2)
                    except Exception:
                        pass
                    devices.append(
                        AcceleratorDevice(
                            backend=AcceleratorBackend.ROCM,
                            vendor="amd",
                            index=i,
                            name=str(torch_mod.cuda.get_device_name(i)),
                            memory_total_gb=total_gb,
                            memory_used_gb=used_gb,
                            memory_kind="vram",
                            supports_bf16=bf16_ok,
                            supports_fp16=True,
                            supports_bnb_4bit=False,
                            compute_capability=f"rocm-{hip_ver}",
                        )
                    )
                if devices:
                    return devices
        except Exception:
            pass

    # 2. `rocm-smi --showproductname --showmeminfo vram --showtemp --showuse --json`
    if which("rocm-smi"):
        rc, out, _ = run_cmd(
            ["rocm-smi", "--showproductname", "--showmeminfo", "vram", "--showtemp", "--showuse", "--json"]
        )
        if rc == 0 and out.strip():
            try:
                parsed = json.loads(out)
                if isinstance(parsed, dict):
                    for idx, (card_key, info) in enumerate(sorted(parsed.items())):
                        if not isinstance(info, dict):
                            continue
                        tot_b = float(info.get("VRAM Total Memory (B)", 0) or 0)
                        used_b = float(info.get("VRAM Total Used Memory (B)", 0) or 0)
                        if tot_b <= 0:
                            continue
                        name = str(
                            info.get("Card series")
                            or info.get("Card Series")
                            or info.get("Card model")
                            or f"AMD ROCm GPU ({card_key})"
                        ).strip()
                        temp = float(info.get("Temperature (Sensor edge) (C)", info.get("Temperature (Sensor junction) (C)", 0)) or 0)
                        util = float(info.get("GPU use (%)", 0) or 0)
                        devices.append(
                            AcceleratorDevice(
                                backend=AcceleratorBackend.ROCM,
                                vendor="amd",
                                index=idx,
                                name=name,
                                memory_total_gb=round(tot_b / (1024.0**3), 2),
                                memory_used_gb=round(used_b / (1024.0**3), 2),
                                memory_kind="vram",
                                temp_c=temp,
                                util_pct=util,
                                supports_bf16=True,
                                supports_fp16=True,
                                supports_bnb_4bit=False,
                            )
                        )
                    if devices:
                        return devices
            except Exception:
                pass

    # 3. Zero-dependency Linux sysfs probe (`/sys/class/drm/card*/device/vendor == 0x1002`)
    if drm_root.exists():
        try:
            for card in sorted(drm_root.glob("card[0-9]*")):
                if "-" in card.name:
                    continue
                dev_dir = card / "device"
                vendor_f = dev_dir / "vendor"
                tot_f = dev_dir / "mem_info_vram_total"
                if not (vendor_f.is_file() and tot_f.is_file()):
                    continue
                vendor_hex = vendor_f.read_text(encoding="utf-8", errors="ignore").strip().lower()
                if vendor_hex != "0x1002":
                    continue
                tot_bytes = int(tot_f.read_text(encoding="utf-8", errors="ignore").strip() or "0")
                if tot_bytes < 512 * 1024 * 1024:  # ignore tiny integrated/virtual framebuffers < 512MB
                    continue
                used_f = dev_dir / "mem_info_vram_used"
                used_bytes = int(used_f.read_text(encoding="utf-8", errors="ignore").strip() or "0") if used_f.is_file() else 0
                prod_f = dev_dir / "product_name"
                name = prod_f.read_text(encoding="utf-8", errors="ignore").strip() if prod_f.is_file() else f"AMD GPU ({card.name})"
                devices.append(
                    AcceleratorDevice(
                        backend=AcceleratorBackend.ROCM,
                        vendor="amd",
                        index=len(devices),
                        name=name or f"AMD GPU ({card.name})",
                        memory_total_gb=round(tot_bytes / (1024.0**3), 2),
                        memory_used_gb=round(used_bytes / (1024.0**3), 2),
                        memory_kind="vram",
                        supports_bf16=True,
                        supports_fp16=True,
                        supports_bnb_4bit=False,
                    )
                )
        except OSError:
            pass

    return devices


def _probe_mps(
    *,
    os_name: Optional[str] = None,
    arch: Optional[str] = None,
    ram_total_gb: float = 0.0,
    run_cmd: Callable[[Sequence[str]], Tuple[int, str, str]] = _run_cmd,
) -> List[AcceleratorDevice]:
    """Detect Apple Silicon Metal / MPS GPU with Unified Memory budget (~75% of RAM)."""
    sys_name = os_name or platform.system()
    machine = (arch or platform.machine() or "").lower()
    if sys_name != "Darwin" or machine not in ("arm64", "aarch64"):
        return []

    brand_str = ""
    chip_name = "Apple Silicon GPU (Metal/MPS)"
    rc_b, out_b, _ = run_cmd(["sysctl", "-n", "machdep.cpu.brand_string"])
    if rc_b == 0 and out_b.strip():
        brand_str = out_b.strip()
        chip_name = f"{brand_str} GPU (Metal/MPS)"

    total_ram = float(ram_total_gb or 0.0)
    if total_ram <= 0:
        rc_m, out_m, _ = run_cmd(["sysctl", "-n", "hw.memsize"])
        if rc_m == 0 and out_m.strip().isdigit():
            total_ram = round(int(out_m.strip()) / (1024.0**3), 2)

    # macOS Metal default recommended max working set is ~75% of Unified Memory
    usable_unified_gb = round(total_ram * 0.75, 2) if total_ram > 0 else 8.0
    return [
        AcceleratorDevice(
            backend=AcceleratorBackend.MPS,
            vendor="apple",
            index=0,
            name=chip_name,
            memory_total_gb=usable_unified_gb,
            memory_used_gb=0.0,
            memory_kind="unified",
            supports_bf16=_apple_brand_supports_bf16(brand_str),
            supports_fp16=True,
            supports_bnb_4bit=False,
            compute_capability="apple-silicon",
        )
    ]


def _probe_xpu(
    *,
    run_cmd: Callable[[Sequence[str]], Tuple[int, str, str]] = _run_cmd,
    which: Callable[[str], Optional[str]] = shutil.which,
) -> List[AcceleratorDevice]:
    """Detect Intel Arc / Data Center GPU Max (XPU) via loaded PyTorch XPU or `xpu-smi`."""
    devices: List[AcceleratorDevice] = []
    torch_mod = sys.modules.get("torch")
    if torch_mod is not None:
        xpu_mod = getattr(torch_mod, "xpu", None)
        if xpu_mod is not None:
            try:
                if xpu_mod.is_available():
                    count = int(xpu_mod.device_count())
                    for i in range(count):
                        props = xpu_mod.get_device_properties(i)
                        total_gb = round(float(getattr(props, "total_memory", 0)) / (1024.0**3), 2)
                        name = str(getattr(props, "name", f"Intel XPU #{i}"))
                        devices.append(
                            AcceleratorDevice(
                                backend=AcceleratorBackend.XPU,
                                vendor="intel",
                                index=i,
                                name=name,
                                memory_total_gb=total_gb,
                                memory_used_gb=0.0,
                                memory_kind="vram",
                                supports_bf16=True,
                                supports_fp16=True,
                                supports_bnb_4bit=False,
                            )
                        )
                    if devices:
                        return devices
            except Exception:
                pass

    if which("xpu-smi"):
        rc, out, _ = run_cmd(["xpu-smi", "discovery", "-j"])
        if rc == 0 and out.strip():
            try:
                parsed = json.loads(out)
                dev_list = parsed.get("device_list") if isinstance(parsed, dict) else []
                for idx, item in enumerate(dev_list or []):
                    if not isinstance(item, dict):
                        continue
                    name = str(item.get("device_name") or f"Intel XPU #{idx}")
                    mem_str = str(item.get("memory_physical_size_byte") or "0").strip()
                    tot_gb = round(int(mem_str) / (1024.0**3), 2) if mem_str.isdigit() else 0.0
                    devices.append(
                        AcceleratorDevice(
                            backend=AcceleratorBackend.XPU,
                            vendor="intel",
                            index=int(item.get("device_id", idx)),
                            name=name,
                            memory_total_gb=tot_gb if tot_gb > 0 else 16.0,
                            memory_used_gb=0.0,
                            memory_kind="vram",
                            supports_bf16=True,
                            supports_fp16=True,
                            supports_bnb_4bit=False,
                        )
                    )
            except Exception:
                pass
    return devices


def _probe_neuron(
    *,
    dev_root: Path = Path("/dev"),
    which: Callable[[str], Optional[str]] = shutil.which,
) -> List[AcceleratorDevice]:
    """Detect AWS Trainium / Inferentia Neuron devices."""
    nodes = sorted(dev_root.glob("neuron*")) if dev_root.exists() else []
    if not nodes and not which("neuron-ls"):
        return []
    count = max(1, len(nodes))
    return [
        AcceleratorDevice(
            backend=AcceleratorBackend.NEURON,
            vendor="aws",
            index=i,
            name="AWS Neuron Accelerator",
            memory_total_gb=32.0,
            memory_used_gb=0.0,
            memory_kind="hbm",
            supports_bf16=True,
            supports_fp16=True,
            supports_bnb_4bit=False,
        )
        for i in range(count)
    ]


def detect_accelerator_topology(
    *,
    nvml_devices: Optional[Sequence[Dict[str, Any]]] = None,
    ram_total_gb: float = 0.0,
    ram_available_gb: float = 0.0,
    env: Optional[Dict[str, str]] = None,
    os_name: Optional[str] = None,
    arch: Optional[str] = None,
    run_cmd: Callable[[Sequence[str]], Tuple[int, str, str]] = _run_cmd,
    which: Callable[[str], Optional[str]] = shutil.which,
    drm_root: Path = Path("/sys/class/drm"),
    dev_root: Path = Path("/dev"),
) -> AcceleratorTopology:
    """Discover host accelerators across TPU, NVIDIA CUDA, AMD ROCm, Apple MPS, Intel XPU, AWS Neuron, or CPU."""
    e = os.environ if env is None else env
    sim = _parse_simulated_accelerator(e.get("EVONET_SIMULATED_ACCELERATOR", ""))
    if sim is not None:
        sim.ram_total_gb = round(float(ram_total_gb), 2)
        sim.ram_available_gb = round(float(ram_available_gb), 2)
        return sim

    sys_name = os_name or platform.system()
    machine = arch or platform.machine()
    cpu_cores = os.cpu_count() or 1

    # Priority order: TPU (dedicated VM) -> NVIDIA CUDA -> AMD ROCm -> Apple MPS -> Intel XPU -> AWS Neuron -> CPU
    for backend, probe_fn, source in (
        (AcceleratorBackend.TPU_XLA, lambda: _probe_tpu(env=e, dev_root=dev_root), "tpu_probe"),
        (AcceleratorBackend.CUDA, lambda: _probe_cuda(nvml_devices=nvml_devices, run_cmd=run_cmd, which=which), "cuda_probe"),
        (AcceleratorBackend.ROCM, lambda: _probe_rocm(run_cmd=run_cmd, which=which, drm_root=drm_root), "rocm_probe"),
        (AcceleratorBackend.MPS, lambda: _probe_mps(os_name=sys_name, arch=machine, ram_total_gb=ram_total_gb, run_cmd=run_cmd), "mps_probe"),
        (AcceleratorBackend.XPU, lambda: _probe_xpu(run_cmd=run_cmd, which=which), "xpu_probe"),
        (AcceleratorBackend.NEURON, lambda: _probe_neuron(dev_root=dev_root, which=which), "neuron_probe"),
    ):
        found = probe_fn()
        if found:
            return AcceleratorTopology(
                primary_backend=backend,
                devices=found,
                cpu_cores=cpu_cores,
                ram_total_gb=round(float(ram_total_gb), 2),
                ram_available_gb=round(float(ram_available_gb), 2),
                os_name=sys_name,
                arch=machine,
                probe_source=source,
            )

    return AcceleratorTopology(
        primary_backend=AcceleratorBackend.CPU,
        devices=[],
        cpu_cores=cpu_cores,
        ram_total_gb=round(float(ram_total_gb), 2),
        ram_available_gb=round(float(ram_available_gb), 2),
        os_name=sys_name,
        arch=machine,
        probe_source="cpu_fallback",
    )


# ---------------------------------------------------------------------------
# Runtime Policy, Device Isolation & Cache Management
# ---------------------------------------------------------------------------
def resolve_runtime_policy(
    backend_or_topology: Any,
    *,
    requested_quant: str = "auto",
    has_bnb: Optional[bool] = None,
    has_unsloth: Optional[bool] = None,
    has_mlx: Optional[bool] = None,
    has_torch_xla: Optional[bool] = None,
    bf16_supported: Optional[bool] = None,
) -> RuntimePolicy:
    """Resolve crash-safe dtype, quantization, device_map, and backend recommendations for any chip."""
    if isinstance(backend_or_topology, AcceleratorTopology):
        backend = backend_or_topology.primary_backend
        if bf16_supported is None and backend_or_topology.devices:
            bf16_supported = bool(backend_or_topology.devices[0].supports_bf16)
    elif isinstance(backend_or_topology, AcceleratorDevice):
        backend = backend_or_topology.backend
        if bf16_supported is None:
            bf16_supported = bool(backend_or_topology.supports_bf16)
    else:
        backend = normalize_backend(backend_or_topology)

    q_mode = (requested_quant or "auto").strip().lower()
    if q_mode == "cpu":
        backend = AcceleratorBackend.CPU

    bnb_ok = _has_package("bitsandbytes") if has_bnb is None else bool(has_bnb)
    unsloth_ok = _has_package("unsloth") if has_unsloth is None else bool(has_unsloth)
    mlx_ok = (_has_package("mlx") or _has_package("mlx_lm")) if has_mlx is None else bool(has_mlx)
    xla_ok = _has_package("torch_xla") if has_torch_xla is None else bool(has_torch_xla)
    warnings: List[str] = []

    if backend == AcceleratorBackend.CUDA:
        bf16_ok = True if bf16_supported is None else bool(bf16_supported)
        use_4bit = q_mode in ("auto", "4bit", "4bit-nf4") and bnb_ok
        use_8bit = q_mode == "8bit" and bnb_ok
        if q_mode in ("4bit", "4bit-nf4", "8bit") and not bnb_ok:
            warnings.append("bitsandbytes chưa được cài đặt; tự động chuyển sang độ chính xác 16-bit.")
        if q_mode == "bf16":
            dtype = "bfloat16" if bf16_ok else "float16"
        elif q_mode == "fp16":
            dtype = "float16"
        else:
            dtype = "bfloat16" if bf16_ok else "float16"
        return RuntimePolicy(
            backend=backend,
            torch_device="cuda",
            device_map="auto",
            dtype=dtype,
            use_bnb_4bit=use_4bit,
            use_bnb_8bit=use_8bit,
            use_grad_scaler=(dtype == "float16"),
            requires_static_shapes=False,
            recommended_training_backend="unsloth_cuda" if unsloth_ok else "hf_peft_accelerate",
            recommended_serving_backend="vllm_cuda",
            install_extra="cuda",
            install_cmd="pip install -e '.[cuda]'",
            warnings=warnings,
        )

    if backend == AcceleratorBackend.ROCM:
        bf16_ok = True if bf16_supported is None else bool(bf16_supported)
        # bitsandbytes is often CUDA-only unless explicitly opted in on ROCm
        allow_rocm_bnb = os.environ.get("EVONET_ROCM_ENABLE_BNB", "").strip().lower() in ("1", "true", "yes")
        use_4bit = q_mode in ("4bit", "4bit-nf4") and bnb_ok and allow_rocm_bnb
        use_8bit = q_mode == "8bit" and bnb_ok and allow_rocm_bnb
        if q_mode in ("4bit", "4bit-nf4", "8bit") and not allow_rocm_bnb:
            warnings.append(
                "AMD ROCm mặc định tắt bitsandbytes để tránh crash kernel CUDA; chạy BF16/FP16 gốc "
                "(đặt EVONET_ROCM_ENABLE_BNB=true nếu đã cài bitsandbytes bản ROCm)."
            )
        dtype = "float16" if q_mode == "fp16" else ("bfloat16" if bf16_ok else "float16")
        return RuntimePolicy(
            backend=backend,
            torch_device="cuda",  # PyTorch ROCm exposes HIP via `cuda` device namespace
            device_map="auto",
            dtype=dtype,
            use_bnb_4bit=use_4bit,
            use_bnb_8bit=use_8bit,
            use_grad_scaler=(dtype == "float16"),
            requires_static_shapes=False,
            recommended_training_backend="hf_peft_accelerate",
            recommended_serving_backend="vllm_rocm",
            install_extra="rocm",
            install_cmd="pip install -e '.[rocm]'",
            warnings=warnings,
        )

    if backend == AcceleratorBackend.MPS:
        bf16_ok = False if bf16_supported is None else bool(bf16_supported)
        if q_mode in ("4bit", "4bit-nf4", "8bit"):
            warnings.append(
                "Apple Silicon MPS không hỗ trợ bitsandbytes 4-bit/8-bit (CUDA-only); "
                "tự động chạy FP16/BF16 trên Metal (khuyến nghị cài mlx-lm để chạy lượng tử 4-bit tốc độ gốc)."
            )
        if q_mode == "bf16" and not bf16_ok:
            warnings.append(
                "Apple Silicon M1 không hỗ trợ BF16 phần cứng trên Metal; tự động chuyển sang float16."
            )
            dtype = "float16"
        else:
            dtype = "bfloat16" if (q_mode == "bf16" and bf16_ok) else "float16"
        return RuntimePolicy(
            backend=backend,
            torch_device="mps",
            device_map=None,  # Accelerate device_map="auto" frequently breaks on MPS; use explicit `.to("mps")`
            dtype=dtype,
            use_bnb_4bit=False,
            use_bnb_8bit=False,
            use_grad_scaler=False,
            requires_static_shapes=False,
            recommended_training_backend="mlx_apple" if mlx_ok else "hf_peft_accelerate",
            recommended_serving_backend="mlx_lm" if mlx_ok else "ollama_metal",
            install_extra="mps",
            install_cmd="pip install -e '.[mps]'",
            warnings=warnings,
        )

    if backend == AcceleratorBackend.XPU:
        if q_mode in ("4bit", "4bit-nf4", "8bit"):
            warnings.append("Intel XPU không dùng bitsandbytes CUDA; tự động chuyển sang BF16/FP16 gốc trên XPU.")
        dtype = "float16" if q_mode == "fp16" else "bfloat16"
        return RuntimePolicy(
            backend=backend,
            torch_device="xpu",
            device_map=None,
            dtype=dtype,
            use_bnb_4bit=False,
            use_bnb_8bit=False,
            use_grad_scaler=False,
            requires_static_shapes=False,
            recommended_training_backend="hf_peft_accelerate",
            recommended_serving_backend="native",
            install_extra="xpu",
            install_cmd="pip install -e '.[xpu]'",
            warnings=warnings,
        )

    if backend == AcceleratorBackend.TPU_XLA:
        if q_mode in ("4bit", "4bit-nf4", "8bit", "fp16"):
            warnings.append(
                "Google Cloud TPU (XLA) chạy tối ưu ở BF16 native và không hỗ trợ bitsandbytes/FP16 GradScaler; "
                "tự động chuyển sang bfloat16 với static-shape packing."
            )
        if not xla_ok:
            warnings.append("Chưa phát hiện gói `torch_xla`; chạy `pip install -e '.[tpu]'` trên TPU VM.")
        return RuntimePolicy(
            backend=backend,
            torch_device="xla",
            device_map=None,
            dtype="bfloat16",
            use_bnb_4bit=False,
            use_bnb_8bit=False,
            use_grad_scaler=False,
            requires_static_shapes=True,
            recommended_training_backend="torch_xla_tpu",
            recommended_serving_backend="vllm_tpu",
            install_extra="tpu",
            install_cmd="pip install -e '.[tpu]'",
            warnings=warnings,
        )

    if backend == AcceleratorBackend.NEURON:
        return RuntimePolicy(
            backend=backend,
            torch_device="xla",
            device_map=None,
            dtype="bfloat16",
            use_bnb_4bit=False,
            use_bnb_8bit=False,
            use_grad_scaler=False,
            requires_static_shapes=True,
            recommended_training_backend="hf_peft_accelerate",
            recommended_serving_backend="native",
            install_extra="tpu",
            install_cmd="pip install optimum-neuron",
            warnings=warnings,
        )

    if q_mode in ("4bit", "4bit-nf4", "8bit"):
        warnings.append(
            "CPU không hỗ trợ bitsandbytes 4-bit/8-bit (CUDA-only); tự động chạy FP32 trên CPU "
            "(khuyến nghị dùng GGUF / llama.cpp hoặc Ollama)."
        )

    return RuntimePolicy(
        backend=AcceleratorBackend.CPU,
        torch_device="cpu",
        device_map=None,
        dtype="float32",
        use_bnb_4bit=False,
        use_bnb_8bit=False,
        use_grad_scaler=False,
        requires_static_shapes=False,
        recommended_training_backend="native_micro_core",
        recommended_serving_backend="llama_cpp",
        install_extra="cpu",
        install_cmd="pip install -e '.[cpu]'",
        warnings=warnings,
    )


def resolve_torch_runtime_policy(
    torch_mod: Any,
    *,
    requested_quant: str = "auto",
    has_bnb: Optional[bool] = None,
) -> RuntimePolicy:
    """Resolve runtime policy directly from a loaded `torch` module (for Transformers/Server runtimes)."""
    q_mode = (requested_quant or "auto").strip().lower()
    if q_mode == "cpu":
        return resolve_runtime_policy(AcceleratorBackend.CPU, requested_quant="cpu", has_bnb=has_bnb)

    # 1. Google Cloud TPU (PyTorch/XLA)
    if str(os.environ.get("PJRT_DEVICE") or "").strip().upper() == "TPU" or "torch_xla" in sys.modules:
        try:
            import torch_xla.core.xla_model as xm  # type: ignore

            _ = xm.xla_device()
            return resolve_runtime_policy(
                AcceleratorBackend.TPU_XLA,
                requested_quant=q_mode,
                has_bnb=has_bnb,
                has_torch_xla=True,
                bf16_supported=True,
            )
        except Exception:
            pass

    # 2. CUDA or AMD ROCm (PyTorch exposes ROCm via torch.cuda + torch.version.hip)
    cuda_mod = getattr(torch_mod, "cuda", None)
    if cuda_mod is not None and bool(getattr(cuda_mod, "is_available", lambda: False)()):
        is_hip = bool(getattr(getattr(torch_mod, "version", None), "hip", None))
        bf16_ok = bool(getattr(cuda_mod, "is_bf16_supported", lambda: False)())
        return resolve_runtime_policy(
            AcceleratorBackend.ROCM if is_hip else AcceleratorBackend.CUDA,
            requested_quant=q_mode,
            has_bnb=has_bnb,
            bf16_supported=bf16_ok,
        )

    # 3. Apple Silicon MPS
    mps_mod = getattr(getattr(torch_mod, "backends", None), "mps", None)
    if mps_mod is not None and bool(getattr(mps_mod, "is_available", lambda: False)()):
        mps_bf16 = False
        if platform.system() == "Darwin":
            rc_b, out_b, _ = _run_cmd(["sysctl", "-n", "machdep.cpu.brand_string"])
            if rc_b == 0 and out_b.strip():
                mps_bf16 = _apple_brand_supports_bf16(out_b.strip())
        return resolve_runtime_policy(
            AcceleratorBackend.MPS,
            requested_quant=q_mode,
            has_bnb=has_bnb,
            bf16_supported=mps_bf16,
        )

    # 4. Intel XPU
    xpu_mod = getattr(torch_mod, "xpu", None)
    if xpu_mod is not None and bool(getattr(xpu_mod, "is_available", lambda: False)()):
        return resolve_runtime_policy(
            AcceleratorBackend.XPU,
            requested_quant=q_mode,
            has_bnb=has_bnb,
            bf16_supported=True,
        )

    return resolve_runtime_policy(AcceleratorBackend.CPU, requested_quant=q_mode, has_bnb=has_bnb)


def build_device_isolation_env(
    backend: Any,
    device_id: Optional[int],
    *,
    base_env: Optional[Dict[str, str]] = None,
) -> Dict[str, str]:
    """Build subprocess isolation environment variables binding a worker to a single physical device."""
    b = normalize_backend(backend)
    env_updates: Dict[str, str] = {
        "EVONET_ASSIGNED_ACCELERATOR_BACKEND": b.value,
    }
    if device_id is not None:
        gid = str(int(device_id))
        env_updates["EVONET_ASSIGNED_DEVICE_ID"] = gid
        if b == AcceleratorBackend.CUDA:
            env_updates["CUDA_VISIBLE_DEVICES"] = gid
        elif b == AcceleratorBackend.ROCM:
            env_updates["HIP_VISIBLE_DEVICES"] = gid
            env_updates["ROCR_VISIBLE_DEVICES"] = gid
        elif b == AcceleratorBackend.XPU:
            env_updates["ZE_AFFINITY_MASK"] = gid
        elif b == AcceleratorBackend.TPU_XLA:
            env_updates["PJRT_DEVICE"] = "TPU"
            env_updates["TPU_VISIBLE_CHIPS"] = gid
            env_updates.setdefault("TPU_PROCESS_BOUNDS", "1,1,1")
        elif b == AcceleratorBackend.NEURON:
            env_updates["NEURON_RT_VISIBLE_CORES"] = gid
    if b == AcceleratorBackend.MPS:
        env_updates["PYTORCH_ENABLE_MPS_FALLBACK"] = "1"

    if base_env is None:
        return env_updates
    merged = dict(base_env)
    merged.update(env_updates)
    return merged


def clear_accelerator_cache() -> Dict[str, Any]:
    """Safely release cached memory across CUDA, ROCm, MPS, XPU, and XLA (only if already imported)."""
    cleared_backends: List[str] = []
    cuda_cleared = False
    torch_mod = sys.modules.get("torch")
    if torch_mod is not None:
        try:
            cuda_mod = getattr(torch_mod, "cuda", None)
            if cuda_mod is not None and getattr(cuda_mod, "is_available", lambda: False)():
                cuda_mod.empty_cache()
                is_hip = bool(getattr(getattr(torch_mod, "version", None), "hip", None))
                cleared_backends.append("rocm" if is_hip else "cuda")
                cuda_cleared = True
        except Exception:
            pass
        try:
            mps_mod = getattr(torch_mod, "mps", None)
            mps_backend = getattr(getattr(torch_mod, "backends", None), "mps", None)
            if mps_mod is not None and mps_backend is not None and mps_backend.is_available():
                if hasattr(mps_mod, "empty_cache"):
                    mps_mod.empty_cache()
                    cleared_backends.append("mps")
        except Exception:
            pass
        try:
            xpu_mod = getattr(torch_mod, "xpu", None)
            if xpu_mod is not None and xpu_mod.is_available() and hasattr(xpu_mod, "empty_cache"):
                xpu_mod.empty_cache()
                cleared_backends.append("xpu")
        except Exception:
            pass

    if "torch_xla" in sys.modules:
        try:
            import torch_xla.core.xla_model as xm  # type: ignore

            xm.mark_step()
            cleared_backends.append("tpu_xla")
        except Exception:
            pass

    return {
        "cleared": bool(cleared_backends),
        "cuda_cache_cleared": cuda_cleared,
        "cleared_backends": cleared_backends,
    }


def validate_training_flags_for_backend(
    backend: Any,
    flags: Dict[str, Any],
) -> Dict[str, Any]:
    """Validate requested training flags against the active accelerator backend and emit transparent warnings."""
    b = normalize_backend(backend)
    warnings: List[str] = []
    overrides: Dict[str, Any] = {}

    accel_mode = str(flags.get("accel_mode") or "auto").strip().lower()
    is_distributed = bool(flags.get("is_distributed", False))
    is_bitnet = bool(flags.get("is_bitnet", False))

    if b != AcceleratorBackend.CUDA and accel_mode == "unsloth":
        warnings.append(
            f"Unsloth 2x chỉ ổn định trên NVIDIA CUDA (không khả dụng trên {b.value.upper()}); "
            "tự động chuyển accel_mode='packing' (tương thích đa chip)."
        )
        overrides["accel_mode"] = "packing"

    if b == AcceleratorBackend.TPU_XLA:
        if is_distributed:
            warnings.append(
                "Google Cloud TPU không dùng DeepSpeed ZeRO-3 (CUDA/NCCL); hãy dùng XLA FSDP/SPMD "
                "hoặc Kubernetes TPU JobSet (k8s_tpu_jobset) trong mục Distributed Plan."
            )
            overrides["is_distributed"] = False
        if is_bitnet:
            warnings.append("1.58-bit BitLoRA chưa tối ưu kernel XLA cho TPU; ưu tiên BF16 LoRA chuẩn.")
        if not bool(flags.get("use_sequence_packing", True)):
            warnings.append(
                "Khuyến nghị BẬT Sequence Packing cố định độ dài trên Google TPU để tránh XLA graph recompilation."
            )

    if b == AcceleratorBackend.MPS and is_distributed:
        warnings.append("Apple Silicon MPS là máy đơn chip Unified Memory; tắt cờ DeepSpeed ZeRO-3 phân tán.")
        overrides["is_distributed"] = False

    return {
        "backend": b.value,
        "compatible": len(warnings) == 0,
        "warnings": warnings,
        "overrides": overrides,
    }
