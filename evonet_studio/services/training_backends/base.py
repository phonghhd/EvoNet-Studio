"""Base interfaces, prompt/masking utilities, chunked CE, and fail-fast compatibility guards for Training Backends."""

from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import platform
import re
import zlib
from abc import ABC, abstractmethod
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

from evonet_studio.core.hardware import (
    AcceleratorBackend,
    AcceleratorTopology,
    normalize_backend,
    resolve_runtime_policy,
    validate_training_flags_for_backend,
)


def has_pkg(pkg_name: str) -> bool:
    try:
        return importlib.util.find_spec(pkg_name) is not None
    except Exception:
        return False


class HardwareCompatibilityError(ValueError):
    """Raised in fail-fast mode when requested training backend or flags conflict with host hardware."""

    def __init__(self, message: str, *, report: Optional[Dict[str, Any]] = None) -> None:
        super().__init__(message)
        self.report = report or {}


@dataclass
class TrainingBackendCapability:
    """Declarative capability metadata exposed to API & UI."""

    id: str
    label: str
    supported_accelerators: List[str]
    supported_tasks: List[str]
    supports_4bit_qlora: bool
    supports_bf16: bool
    supports_rslora_dora: bool
    supports_response_masking: bool
    supports_sequence_packing: bool
    supports_chunked_ce: bool
    supports_galore: bool
    supports_vision: bool
    supports_distributed: bool
    available: bool = False
    reason: str = ""
    install_hint: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


def format_chat_prompt_and_response(
    rec: Dict[str, Any],
    chat_template: str = "ChatML",
) -> Tuple[str, str]:
    """Extract normalized `(prompt_text, response_text)` formatted with the chosen chat template."""
    prompt_str = ""
    resp_str = ""
    if isinstance(rec.get("messages"), list) and rec["messages"]:
        msgs = rec["messages"]
        asst_msgs = [str(m.get("content", "")) for m in msgs if str(m.get("role", "")) == "assistant"]
        non_asst = [
            f"{m.get('role', 'user')}: {m.get('content', '')}"
            for m in msgs
            if str(m.get("role", "")) != "assistant"
        ]
        prompt_str = "\n".join(non_asst)
        resp_str = "\n".join(asst_msgs)
    elif "instruction" in rec or "output" in rec:
        instr = str(rec.get("instruction", ""))
        inp = str(rec.get("input", ""))
        prompt_str = f"{instr}\n{inp}".strip() if inp else instr
        resp_str = str(rec.get("output", ""))
    elif "prompt" in rec and ("chosen" in rec or "response" in rec):
        prompt_str = str(rec.get("prompt", ""))
        resp_str = str(rec.get("chosen") or rec.get("response") or "")
    else:
        prompt_str = ""
        resp_str = str(rec.get("text") or "")

    tpl_norm = (chat_template or "ChatML").strip().lower()
    if "llama" in tpl_norm:
        p_fmt = (
            "<|begin_of_text|><|start_header_id|>user<|end_header_id|>\n"
            f"{prompt_str}<|eot_id|><|start_header_id|>assistant<|end_header_id|>\n"
            if prompt_str
            else ""
        )
        r_fmt = f"{resp_str}<|eot_id|>"
    elif "gemma" in tpl_norm:
        p_fmt = (
            f"<start_of_turn>user\n{prompt_str}<end_of_turn>\n<start_of_turn>model\n"
            if prompt_str
            else ""
        )
        r_fmt = f"{resp_str}<end_of_turn>"
    elif "deepseek" in tpl_norm:
        p_fmt = f"<|User|>{prompt_str}<|Assistant|>" if prompt_str else ""
        r_fmt = f"{resp_str}<|end_of_sentence|>"
    elif "alpaca" in tpl_norm:
        p_fmt = f"### Instruction:\n{prompt_str}\n\n### Response:\n" if prompt_str else ""
        r_fmt = resp_str
    else:
        p_fmt = (
            f"<|im_start|>user\n{prompt_str}<|im_end|>\n<|im_start|>assistant\n"
            if prompt_str
            else ""
        )
        r_fmt = f"{resp_str}<|im_end|>"
    return p_fmt, r_fmt


def encode_tokens_deterministic(text: str) -> List[int]:
    """Deterministic fallback tokenizer when no HF tokenizer is loaded."""
    toks = re.findall(r"\w+|[^\w\s]", str(text or ""), flags=re.UNICODE)
    return [(zlib.crc32(t.encode("utf-8")) % 31900) + 10 for t in toks]


def _encode_with_tokenizer(tokenizer: Any, text: str) -> List[int]:
    if not text:
        return []
    if tokenizer is None:
        return encode_tokens_deterministic(text)
    if hasattr(tokenizer, "encode"):
        try:
            ids = tokenizer.encode(text, add_special_tokens=False)
            if isinstance(ids, list):
                return [int(x) for x in ids]
        except TypeError:
            ids = tokenizer.encode(text)
            if isinstance(ids, list):
                return [int(x) for x in ids]
    if callable(tokenizer):
        out = tokenizer(text, add_special_tokens=False)
        ids = out["input_ids"] if isinstance(out, dict) else getattr(out, "input_ids", [])
        if ids and isinstance(ids[0], list):
            ids = ids[0]
        return [int(x) for x in ids]
    return encode_tokens_deterministic(text)


def tokenize_with_response_masking(
    records: Sequence[Dict[str, Any]],
    *,
    tokenizer: Any = None,
    chat_template: str = "ChatML",
    train_on_responses_only: bool = True,
    max_seq_length: int = 2048,
) -> Tuple[List[Dict[str, List[int]]], Dict[str, Any]]:
    """Tokenize records and apply real `-100` loss masking to prompt tokens when `train_on_responses_only=True`."""
    limit = max(8, int(max_seq_length))
    items: List[Dict[str, List[int]]] = []
    masked_tokens = 0
    trained_tokens = 0
    truncated_samples = 0

    for rec in records:
        p_fmt, r_fmt = format_chat_prompt_and_response(rec, chat_template=chat_template)
        p_ids = _encode_with_tokenizer(tokenizer, p_fmt) if p_fmt else []
        r_ids = _encode_with_tokenizer(tokenizer, r_fmt)
        full_ids = p_ids + r_ids
        if not full_ids:
            continue
        if len(full_ids) > limit:
            truncated_samples += 1
        in_ids = full_ids[:limit]
        if train_on_responses_only and p_ids and r_ids:
            p_cut = min(len(p_ids), len(in_ids))
            labels = ([-100] * p_cut) + in_ids[p_cut:]
            masked_tokens += p_cut
            trained_tokens += max(0, len(in_ids) - p_cut)
        else:
            labels = list(in_ids)
            trained_tokens += len(in_ids)

        # Guard: ensure at least 1 supervised token per sample (fallback if prompt alone exceeded max_seq_length)
        if all(lbl == -100 for lbl in labels) and in_ids:
            labels[-1] = in_ids[-1]
            trained_tokens += 1
            masked_tokens = max(0, masked_tokens - 1)

        items.append(
            {
                "input_ids": in_ids,
                "attention_mask": [1] * len(in_ids),
                "labels": labels,
            }
        )

    stats = {
        "samples_tokenized": len(items),
        "chat_template": chat_template,
        "train_on_responses_only": bool(train_on_responses_only),
        "max_seq_length": limit,
        "masked_prompt_tokens": masked_tokens,
        "trained_response_tokens": trained_tokens,
        "truncated_samples": truncated_samples,
    }
    return items, stats


def pack_tokenized_sequences(
    items: Sequence[Dict[str, List[int]]],
    *,
    max_seq_length: int = 2048,
    pad_token_id: int = 0,
    eos_token_id: Optional[int] = None,
    static_pad: bool = False,
) -> Tuple[List[Dict[str, List[int]]], Dict[str, Any]]:
    """Pack multiple tokenized examples into dense bins <= `max_seq_length`.

    When `static_pad=True` (used for Google TPU / XLA static-shape execution), every packed bin
    is right-padded to the exact `max_seq_length` so XLA compiles the graph only once.
    """
    limit = max(8, int(max_seq_length))
    bins: List[Dict[str, List[int]]] = []
    cur_in: List[int] = []
    cur_lbl: List[int] = []
    cur_mask: List[int] = []

    def _flush() -> None:
        nonlocal cur_in, cur_lbl, cur_mask
        if not cur_in:
            return
        if static_pad and len(cur_in) < limit:
            pad_n = limit - len(cur_in)
            cur_in = cur_in + [int(pad_token_id)] * pad_n
            cur_lbl = cur_lbl + [-100] * pad_n
            cur_mask = cur_mask + [0] * pad_n
        bins.append({"input_ids": cur_in, "labels": cur_lbl, "attention_mask": cur_mask})
        cur_in, cur_lbl, cur_mask = [], [], []

    total_tokens = 0
    for it in items:
        in_ids = list(it["input_ids"])[:limit]
        lbl_ids = list(it["labels"])[:limit]
        if eos_token_id is not None and in_ids and in_ids[-1] != eos_token_id and len(in_ids) < limit:
            in_ids.append(int(eos_token_id))
            lbl_ids.append(int(eos_token_id))
        if cur_in and (len(cur_in) + len(in_ids) > limit):
            _flush()
        cur_in.extend(in_ids)
        cur_lbl.extend(lbl_ids)
        cur_mask.extend([1] * len(in_ids))
        total_tokens += len(in_ids)
    _flush()

    stats = {
        "so_mau_goc": len(items),
        "so_goi_sau_gop": len(bins),
        "max_seq_length": limit,
        "total_tokens": total_tokens,
        "static_padded": bool(static_pad),
        "packing_ratio": round(len(items) / max(1, len(bins)), 2),
    }
    return bins, stats


def compute_chunked_cross_entropy(
    logits: Any,
    labels: Any,
    *,
    chunk_size: int = 256,
    ignore_index: int = -100,
) -> Any:
    """Memory-efficient Chunked Cross-Entropy avoiding full `[B*S, Vocab]` fp32 logit materialization."""
    import torch
    import torch.nn.functional as F

    # Standard causal LM shift: predict token t+1 from position t
    shift_logits = logits[..., :-1, :].contiguous()
    shift_labels = labels[..., 1:].contiguous()
    vocab_size = shift_logits.size(-1)
    flat_logits = shift_logits.view(-1, vocab_size)
    flat_labels = shift_labels.view(-1)

    total_tokens = flat_labels.numel()
    if total_tokens == 0:
        return flat_logits.sum() * 0.0

    valid_total = (flat_labels != ignore_index).sum()
    if int(valid_total.item()) == 0:
        return flat_logits.sum() * 0.0

    step = max(1, int(chunk_size))
    loss_accum = None
    for start in range(0, total_tokens, step):
        end = min(start + step, total_tokens)
        sub_logits = flat_logits[start:end]
        sub_labels = flat_labels[start:end]
        if int((sub_labels != ignore_index).sum().item()) == 0:
            continue
        chunk_loss = F.cross_entropy(
            sub_logits.float(),
            sub_labels,
            ignore_index=ignore_index,
            reduction="sum",
        )
        loss_accum = chunk_loss if loss_accum is None else (loss_accum + chunk_loss)

    if loss_accum is None:
        return flat_logits.sum() * 0.0
    return loss_accum / valid_total.float().clamp(min=1.0)


def compute_dataset_hash(dataset_path: str, records: Sequence[Dict[str, Any]]) -> str:
    if dataset_path and Path(dataset_path).is_file():
        return hashlib.sha256(Path(dataset_path).read_bytes()).hexdigest()
    return hashlib.sha256(
        json.dumps(list(records), sort_keys=True, ensure_ascii=False, default=str).encode("utf-8")
    ).hexdigest()


def validate_backend_and_flags(
    training_backend: str,
    accel_backend: Any,
    flags: Dict[str, Any],
    *,
    strict: bool = False,
    os_name: Optional[str] = None,
    arch: Optional[str] = None,
) -> Dict[str, Any]:
    """Validate requested training backend + flags against target accelerator (supports fail-fast `strict=True`)."""
    accel = normalize_backend(accel_backend)
    req_backend = (training_backend or "auto").strip().lower()
    sys_name = os_name or platform.system()
    machine = (arch or platform.machine() or "").lower()

    base_check = validate_training_flags_for_backend(accel, flags)
    warnings: List[str] = list(base_check.get("warnings") or [])
    errors: List[str] = []
    overrides: Dict[str, Any] = dict(base_check.get("overrides") or {})

    # Strict backend-to-accelerator guards
    if req_backend == "unsloth_cuda" and accel != AcceleratorBackend.CUDA:
        msg = (
            f"Backend 'unsloth_cuda' chỉ hỗ trợ NVIDIA CUDA (phần cứng hiện tại: {accel.value.upper()}). "
            "Hãy chuyển sang 'hf_peft_accelerate' (AMD ROCm/Intel XPU/MPS) hoặc 'mlx_apple' (Apple Silicon)."
        )
        errors.append(msg)
        warnings.append(msg)
        overrides["training_backend"] = "mlx_apple" if accel == AcceleratorBackend.MPS else "hf_peft_accelerate"

    if req_backend == "mlx_apple" and accel != AcceleratorBackend.MPS and not (sys_name == "Darwin" and machine in ("arm64", "aarch64")):
        msg = (
            f"Backend 'mlx_apple' yêu cầu Apple Silicon macOS arm64 (hiện tại: {sys_name}/{machine}, "
            f"accelerator={accel.value.upper()}). Hãy dùng 'hf_peft_accelerate' hoặc 'unsloth_cuda'."
        )
        errors.append(msg)
        warnings.append(msg)
        overrides["training_backend"] = "hf_peft_accelerate"

    if req_backend == "torch_xla_tpu" and accel != AcceleratorBackend.TPU_XLA:
        msg = (
            f"Backend 'torch_xla_tpu' yêu cầu Google Cloud TPU PJRT (hiện tại: {accel.value.upper()}). "
            "Hãy chạy trên TPU VM hoặc chọn backend tương ứng phần cứng."
        )
        errors.append(msg)
        warnings.append(msg)
        overrides["training_backend"] = "hf_peft_accelerate"

    # Strict flag guards when fail-fast is requested
    if strict:
        if accel != AcceleratorBackend.CUDA and str(flags.get("accel_mode") or "").strip().lower() == "unsloth":
            errors.append(
                f"Cờ accel_mode='unsloth' không tương thích với {accel.value.upper()} (chỉ hỗ trợ NVIDIA CUDA)."
            )
        if accel in (AcceleratorBackend.MPS, AcceleratorBackend.TPU_XLA) and bool(flags.get("is_distributed", False)):
            errors.append(
                f"Cờ DeepSpeed ZeRO-3 (is_distributed=True) không tương thích với {accel.value.upper()}."
            )
        if req_backend == "mlx_apple" and bool(flags.get("is_bitnet", False)):
            errors.append("Backend 'mlx_apple' chưa hỗ trợ 1.58-bit BitLoRA (hãy tắt is_bitnet hoặc dùng QLoRA MLX 4-bit).")

    report = {
        "requested_backend": req_backend,
        "accelerator_backend": accel.value,
        "compatible": len(errors) == 0 and len(warnings) == 0,
        "can_auto_adapt": len(errors) == 0 or not strict,
        "errors": errors,
        "warnings": warnings,
        "overrides": overrides,
        "runtime_policy": resolve_runtime_policy(accel).to_dict(),
    }
    if strict and errors:
        raise HardwareCompatibilityError(" | ".join(errors), report=report)
    return report


class TrainingBackendAdapter(ABC):
    """Abstract base class for EvoNet-Studio training execution backends."""

    backend_id: str = "base"

    @classmethod
    @abstractmethod
    def capability(cls, topology: Optional[AcceleratorTopology] = None) -> TrainingBackendCapability:
        """Return availability & feature capability descriptor for the given hardware topology."""

    @abstractmethod
    def run(
        self,
        spec: Dict[str, Any],
        records: List[Dict[str, Any]],
        *,
        accel_backend: AcceleratorBackend,
        assigned_device_id: Optional[int],
        active_isolation_env: Dict[str, str],
        hardware_warnings: List[str],
        emit: Callable[[Dict[str, Any]], None],
        is_cancelled: Callable[[], bool],
    ) -> Dict[str, Any]:
        """Execute training and return standardized result payload (persisting `training_manifest.json`)."""
