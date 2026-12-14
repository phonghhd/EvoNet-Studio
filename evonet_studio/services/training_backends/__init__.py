"""Multi-Accelerator Training Backends for EvoNet-Studio (Unsloth CUDA, HF PEFT Accelerate, Apple MLX, Native Micro-Core)."""

from __future__ import annotations

from evonet_studio.services.training_backends.base import (
    HardwareCompatibilityError,
    TrainingBackendAdapter,
    TrainingBackendCapability,
    compute_chunked_cross_entropy,
    format_chat_prompt_and_response,
    pack_tokenized_sequences,
    tokenize_with_response_masking,
    validate_backend_and_flags,
)
from evonet_studio.services.training_backends.hf_peft_backend import HFPeftAccelerateBackend
from evonet_studio.services.training_backends.mlx_backend import MLXBackend
from evonet_studio.services.training_backends.native_micro_core_backend import NativeMicroCoreBackend
from evonet_studio.services.training_backends.registry import (
    BACKEND_CLASSES,
    get_training_backend_matrix,
    select_training_backend,
    validate_training_config,
)
from evonet_studio.services.training_backends.tpu_xla_backend import (
    TorchXLATPU_Backend,
    TorchXLA_TPUBackend,
    build_tpu_static_batches,
    compute_spmd_mesh_shape,
    snap_xla_static_seq_len,
)
from evonet_studio.services.training_backends.unsloth_backend import UnslothCUDABackend

__all__ = [
    "BACKEND_CLASSES",
    "HFPeftAccelerateBackend",
    "HardwareCompatibilityError",
    "MLXBackend",
    "NativeMicroCoreBackend",
    "TorchXLATPU_Backend",
    "TorchXLA_TPUBackend",
    "TrainingBackendAdapter",
    "TrainingBackendCapability",
    "UnslothCUDABackend",
    "build_tpu_static_batches",
    "compute_chunked_cross_entropy",
    "compute_spmd_mesh_shape",
    "format_chat_prompt_and_response",
    "get_training_backend_matrix",
    "pack_tokenized_sequences",
    "select_training_backend",
    "snap_xla_static_seq_len",
    "tokenize_with_response_masking",
    "validate_backend_and_flags",
    "validate_training_config",
]
