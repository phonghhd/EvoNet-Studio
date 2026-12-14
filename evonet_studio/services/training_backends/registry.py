"""Training Backend Registry, Capability Matrix & Smart Auto-Selector."""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple, Type

from evonet_studio.core.hardware import (
    AcceleratorBackend,
    AcceleratorTopology,
    detect_accelerator_topology,
    normalize_backend,
    resolve_runtime_policy,
)
from evonet_studio.services.training_backends.base import (
    HardwareCompatibilityError,
    TrainingBackendAdapter,
    TrainingBackendCapability,
    has_pkg,
    validate_backend_and_flags,
)
from evonet_studio.services.training_backends.hf_peft_backend import HFPeftAccelerateBackend
from evonet_studio.services.training_backends.mlx_backend import MLXBackend
from evonet_studio.services.training_backends.native_micro_core_backend import NativeMicroCoreBackend
from evonet_studio.services.training_backends.tpu_xla_backend import TorchXLATPU_Backend
from evonet_studio.services.training_backends.unsloth_backend import UnslothCUDABackend

_BUILTIN_MICRO_MODELS = frozenset({"vgpt2", "phobert", "vit5", "micro-core-edge"})

BACKEND_CLASSES: Dict[str, Type[TrainingBackendAdapter]] = {
    "unsloth_cuda": UnslothCUDABackend,
    "hf_peft_accelerate": HFPeftAccelerateBackend,
    "mlx_apple": MLXBackend,
    "torch_xla_tpu": TorchXLATPU_Backend,
    "native_micro_core": NativeMicroCoreBackend,
}


def get_training_backend_matrix(
    topology: Optional[AcceleratorTopology] = None,
) -> Dict[str, Any]:
    """Return full multi-accelerator training backend availability & flag matrix for API/UI."""
    topo = topology if topology is not None else detect_accelerator_topology()
    caps = [
        UnslothCUDABackend.capability(topo).to_dict(),
        HFPeftAccelerateBackend.capability(topo).to_dict(),
        MLXBackend.capability(topo).to_dict(),
        TorchXLATPU_Backend.capability(topo).to_dict(),
        NativeMicroCoreBackend.capability(topo).to_dict(),
    ]
    cap_by_id = {c["id"]: c for c in caps}

    # Determine best recommended backend on current machine
    accel = topo.primary_backend
    if accel == AcceleratorBackend.TPU_XLA and cap_by_id["torch_xla_tpu"]["available"]:
        recommended = "torch_xla_tpu"
    elif accel == AcceleratorBackend.MPS and cap_by_id["mlx_apple"]["available"]:
        recommended = "mlx_apple"
    elif accel == AcceleratorBackend.CUDA and cap_by_id["unsloth_cuda"]["available"]:
        recommended = "unsloth_cuda"
    elif accel in (AcceleratorBackend.CUDA, AcceleratorBackend.ROCM, AcceleratorBackend.XPU, AcceleratorBackend.MPS) and cap_by_id["hf_peft_accelerate"]["available"]:
        recommended = "hf_peft_accelerate"
    else:
        recommended = "native_micro_core"

    return {
        "accelerator_backend": accel.value,
        "recommended_backend": recommended,
        "runtime_policy": resolve_runtime_policy(topo).to_dict(),
        "backends": caps,
        "flag_guards": {
            "unsloth_allowed": accel == AcceleratorBackend.CUDA,
            "bnb_4bit_allowed": accel == AcceleratorBackend.CUDA,
            "deepspeed_zero3_allowed": accel in (AcceleratorBackend.CUDA, AcceleratorBackend.ROCM, AcceleratorBackend.XPU),
            "mlx_4bit_allowed": accel == AcceleratorBackend.MPS,
            "static_shape_packing_recommended": accel == AcceleratorBackend.TPU_XLA,
        },
    }


def validate_training_config(
    spec: Dict[str, Any],
    *,
    accel_backend: Optional[Any] = None,
    strict: bool = False,
) -> Dict[str, Any]:
    """Preflight validation of training backend + UI flags against host or specified accelerator."""
    if accel_backend is None or str(accel_backend).strip().lower() in ("", "auto"):
        topo = detect_accelerator_topology()
        accel = topo.primary_backend
    else:
        accel = normalize_backend(accel_backend)

    req_backend = str(spec.get("training_backend") or "auto").strip().lower()
    report = validate_backend_and_flags(
        req_backend,
        accel,
        spec,
        strict=strict,
    )
    return report


def select_training_backend(
    spec: Dict[str, Any],
    accel_backend: Any,
    *,
    strict_hardware_check: bool = False,
) -> Tuple[TrainingBackendAdapter, Dict[str, Any]]:
    """Select the concrete `TrainingBackendAdapter` for a training spec with optional fail-fast checks."""
    accel = normalize_backend(accel_backend)
    req_backend = str(spec.get("training_backend") or "auto").strip().lower()
    task_norm = str(spec.get("task") or "sft").strip().lower()
    model_name = str(spec.get("model_name") or "vgpt2").strip()
    use_offline = bool(spec.get("use_offline", False))
    accel_mode = str(spec.get("accel_mode") or "auto").strip().lower()

    report = validate_backend_and_flags(
        req_backend,
        accel,
        spec,
        strict=strict_hardware_check,
    )
    effective_req = str(report["overrides"].get("training_backend") or req_backend)

    # SafeLoop always runs on native ViAlign-SafeLoop engine
    if task_norm == "safeloop":
        return NativeMicroCoreBackend(), report

    # Explicit user selection
    if effective_req != "auto":
        if effective_req not in BACKEND_CLASSES:
            msg = f"Unsupported training_backend '{effective_req}'. Choose: auto, {', '.join(BACKEND_CLASSES.keys())}."
            if strict_hardware_check:
                raise HardwareCompatibilityError(msg, report=report)
            report["warnings"].append(msg + " Falling back to native_micro_core.")
            return NativeMicroCoreBackend(), report

        cls = BACKEND_CLASSES[effective_req]
        cap = cls.capability()
        if effective_req == "hf_peft_accelerate" and not (has_pkg("torch") and has_pkg("transformers") and has_pkg("peft")):
            msg = f"Backend 'hf_peft_accelerate' chưa đủ thư viện ({cap.reason})."
            if strict_hardware_check:
                raise HardwareCompatibilityError(msg, report=report)
            report["warnings"].append(msg + " Chuyển sang native_micro_core.")
            return NativeMicroCoreBackend(), report
        if effective_req == "unsloth_cuda" and not has_pkg("unsloth"):
            msg = "Backend 'unsloth_cuda' yêu cầu cài gói `unsloth` trên NVIDIA CUDA."
            if strict_hardware_check:
                raise HardwareCompatibilityError(msg, report=report)
            report["warnings"].append(msg + " Chuyển sang hf_peft_accelerate / native_micro_core.")
            if has_pkg("torch") and has_pkg("transformers") and has_pkg("peft"):
                return HFPeftAccelerateBackend(), report
            return NativeMicroCoreBackend(), report
        if effective_req == "mlx_apple" and not has_pkg("mlx_lm"):
            msg = "Backend 'mlx_apple' yêu cầu cài gói `mlx-lm` trên Apple Silicon."
            if strict_hardware_check:
                raise HardwareCompatibilityError(msg, report=report)
            report["warnings"].append(msg + " Chuyển sang native_micro_core.")
            return NativeMicroCoreBackend(), report
        if effective_req == "torch_xla_tpu" and not (
            has_pkg("torch_xla") and has_pkg("torch") and has_pkg("transformers") and has_pkg("peft")
        ):
            msg = "Backend 'torch_xla_tpu' yêu cầu `torch_xla`, `torch`, `transformers`, `peft` trên Google Cloud TPU VM."
            if strict_hardware_check:
                raise HardwareCompatibilityError(msg, report=report)
            report["warnings"].append(msg + " Chuyển sang native_micro_core.")
            return NativeMicroCoreBackend(), report
        return cls(), report

    # Auto selection: preserve fast offline/built-in Micro-Core runs
    if use_offline or model_name.lower() in _BUILTIN_MICRO_MODELS:
        return NativeMicroCoreBackend(), report

    if accel == AcceleratorBackend.TPU_XLA and has_pkg("torch_xla") and has_pkg("torch") and has_pkg("transformers") and has_pkg("peft"):
        return TorchXLATPU_Backend(), report

    if accel == AcceleratorBackend.MPS and has_pkg("mlx_lm") and task_norm in ("sft", "cpt"):
        return MLXBackend(), report

    if accel == AcceleratorBackend.CUDA and has_pkg("unsloth") and accel_mode in ("auto", "unsloth"):
        return UnslothCUDABackend(), report

    if accel in (AcceleratorBackend.CUDA, AcceleratorBackend.ROCM, AcceleratorBackend.XPU, AcceleratorBackend.MPS):
        if has_pkg("torch") and has_pkg("transformers") and has_pkg("peft"):
            return HFPeftAccelerateBackend(), report

    return NativeMicroCoreBackend(), report
