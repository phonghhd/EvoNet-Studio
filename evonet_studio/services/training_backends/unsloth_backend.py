"""NVIDIA CUDA Unsloth 2x Accelerated QLoRA Training Backend (strictly CUDA-gated)."""

from __future__ import annotations

import json
import math
import os
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from evonet_studio.core.hardware import (
    AcceleratorBackend,
    AcceleratorTopology,
    resolve_runtime_policy,
)
from evonet_studio.services.training_backends.base import (
    HardwareCompatibilityError,
    TrainingBackendAdapter,
    TrainingBackendCapability,
    compute_chunked_cross_entropy,
    compute_dataset_hash,
    has_pkg,
    pack_tokenized_sequences,
    tokenize_with_response_masking,
)
from evonet_studio.services.training_backends.hf_peft_backend import (
    _linear_warmup_cosine_factor,
    _pad_batch,
    _resolve_model_device,
)


class UnslothCUDABackend(TrainingBackendAdapter):
    """NVIDIA CUDA-only Unsloth 2x QLoRA backend with strict fail-fast protection on non-CUDA hardware."""

    backend_id = "unsloth_cuda"

    @classmethod
    def capability(cls, topology: Optional[AcceleratorTopology] = None) -> TrainingBackendCapability:
        accel = topology.primary_backend if topology is not None else AcceleratorBackend.CPU
        is_cuda = accel == AcceleratorBackend.CUDA
        has_unsloth = has_pkg("unsloth")
        available = bool(is_cuda and has_unsloth)
        if not is_cuda:
            reason = f"Unsloth chỉ hỗ trợ NVIDIA CUDA (phần cứng hiện tại: {accel.value.upper()})."
        elif not has_unsloth:
            reason = "Chưa cài đặt gói `unsloth` trên máy NVIDIA CUDA."
        else:
            reason = "Sẵn sàng chạy Unsloth 2x QLoRA 4-bit trên NVIDIA CUDA."
        return TrainingBackendCapability(
            id=cls.backend_id,
            label="Unsloth 2x QLoRA (NVIDIA CUDA Exclusive)",
            supported_accelerators=["cuda"],
            supported_tasks=["sft", "cpt", "dpo", "simpo", "grpo"],
            supports_4bit_qlora=True,
            supports_bf16=True,
            supports_rslora_dora=True,
            supports_response_masking=True,
            supports_sequence_packing=True,
            supports_chunked_ce=True,
            supports_galore=False,
            supports_vision=True,
            supports_distributed=False,
            available=available,
            reason=reason,
            install_hint="pip install -e '.[cuda]' && pip install unsloth",
        )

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
        if accel_backend != AcceleratorBackend.CUDA:
            raise HardwareCompatibilityError(
                f"UnslothCUDABackend chỉ hỗ trợ NVIDIA CUDA, không thể chạy trên {accel_backend.value.upper()}."
            )

        import torch
        from unsloth import FastLanguageModel  # type: ignore
        from vietnamese_ai.experiment_tracking.tracker import TheoDoiThiNghiem

        def _log(msg: str) -> None:
            emit({"type": "log", "message": msg})

        model_name = str(spec.get("model_name") or "")
        dataset_path = str(spec.get("dataset_path") or "")
        task_norm = str(spec.get("task") or "sft").lower().strip()
        epochs = max(1, int(spec.get("epochs", 1)))
        batch_size = max(1, int(spec.get("batch_size", 2)))
        learning_rate = float(spec.get("learning_rate", 2e-4))
        lora_rank = max(1, int(spec.get("lora_rank", 16)))
        lora_alpha = float(spec.get("lora_alpha", 16))
        warmup_steps = max(0, int(spec.get("warmup_steps", 10)))
        max_seq_length = max(64, int(spec.get("max_seq_length", 2048)))
        use_rslora = bool(spec.get("use_rslora", False))
        use_dora = bool(spec.get("use_dora", False))
        output_dir = str(spec.get("output_dir") or "outputs/evonet_unsloth_model")
        chat_template = str(spec.get("chat_template") or "ChatML")
        train_on_responses_only = bool(spec.get("train_on_responses_only", True))
        use_chunked_ce = bool(spec.get("use_chunked_ce", True))
        use_sequence_packing = bool(spec.get("use_sequence_packing", True))
        experiments_dir = str(spec.get("experiments_dir") or "data/experiments")
        isolation_mode = str(spec.get("isolation_mode") or "subprocess")

        out_path = Path(output_dir)
        out_path.mkdir(parents=True, exist_ok=True)
        policy = resolve_runtime_policy(AcceleratorBackend.CUDA, has_unsloth=True)

        _log(f"⚡ [UnslothCUDABackend] Loading '{model_name}' (4-bit NF4, max_seq={max_seq_length})...")
        model, tokenizer = FastLanguageModel.from_pretrained(
            model_name=model_name,
            max_seq_length=max_seq_length,
            dtype=None,
            load_in_4bit=True,
        )
        model = FastLanguageModel.get_peft_model(
            model,
            r=lora_rank,
            lora_alpha=lora_alpha,
            target_modules=["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"],
            lora_dropout=0,
            bias="none",
            use_gradient_checkpointing="unsloth",
            use_rslora=use_rslora,
            use_dora=use_dora,
        )

        pad_id = int(getattr(tokenizer, "pad_token_id", 0) or 0)
        eos_id = getattr(tokenizer, "eos_token_id", None)
        device = _resolve_model_device(model, fallback="cuda")

        tokenized, tok_stats = tokenize_with_response_masking(
            records,
            tokenizer=tokenizer,
            chat_template=chat_template,
            train_on_responses_only=train_on_responses_only,
            max_seq_length=max_seq_length,
        )
        packing_stats: Optional[Dict[str, Any]] = None
        if use_sequence_packing and tokenized:
            train_items, packing_stats = pack_tokenized_sequences(
                tokenized,
                max_seq_length=max_seq_length,
                pad_token_id=pad_id,
                eos_token_id=int(eos_id) if eos_id is not None else None,
            )
            packing_stats.update(
                {
                    "chat_template": chat_template,
                    "train_on_responses_only": train_on_responses_only,
                    "masked_prompt_tokens": tok_stats["masked_prompt_tokens"],
                    "trained_response_tokens": tok_stats["trained_response_tokens"],
                }
            )
        else:
            train_items = tokenized

        trainable_params = [p for p in model.parameters() if getattr(p, "requires_grad", True)]
        optimizer = torch.optim.AdamW(trainable_params, lr=learning_rate)
        steps_per_epoch = max(1, math.ceil(len(train_items) / batch_size))
        total_steps = max(1, epochs * steps_per_epoch)
        scheduler = torch.optim.lr_scheduler.LambdaLR(
            optimizer,
            lr_lambda=lambda s: _linear_warmup_cosine_factor(s, warmup_steps, total_steps),
        )

        job_tracker = TheoDoiThiNghiem(
            ten_thu_nghiem="evonet_studio",
            luu_tai=experiments_dir,
            su_dung_mlflow=False,
        )
        run_id = job_tracker.bat_dau(ten_chay=f"unsloth_{task_norm}_{model_name.replace('/', '_')}")
        ds_hash = compute_dataset_hash(dataset_path, records)

        hist_losses: List[float] = []
        global_step = 0
        try:
            model.train()
            for ep in range(epochs):
                ep_losses: List[float] = []
                for start in range(0, len(train_items), batch_size):
                    if is_cancelled():
                        raise InterruptedError("Unsloth training cancelled by user.")
                    batch_t = _pad_batch(train_items[start : start + batch_size], pad_id, torch, device)
                    optimizer.zero_grad()
                    out = model(
                        input_ids=batch_t["input_ids"],
                        attention_mask=batch_t["attention_mask"],
                        labels=None if use_chunked_ce else batch_t["labels"],
                    )
                    loss = (
                        compute_chunked_cross_entropy(out.logits, batch_t["labels"])
                        if (use_chunked_ce or getattr(out, "loss", None) is None)
                        else out.loss
                    )
                    loss.backward()
                    optimizer.step()
                    scheduler.step()
                    global_step += 1
                    lv = float(loss.detach().cpu().item())
                    ep_losses.append(lv)
                    emit(
                        {
                            "type": "progress",
                            "progress": min(95.0, (global_step / float(total_steps)) * 100.0),
                            "metrics": {"last_step": global_step, "last_loss": round(lv, 5)},
                            "loss_point": {"step": global_step, "loss": round(lv, 5)},
                        }
                    )
                    job_tracker.log_metric("train_loss", lv, step=global_step)
                hist_losses.append(round(sum(ep_losses) / max(1, len(ep_losses)), 5))

            if hasattr(model, "save_pretrained"):
                model.save_pretrained(str(out_path))
            if hasattr(tokenizer, "save_pretrained"):
                tokenizer.save_pretrained(str(out_path))

            manifest = {
                "model_name": model_name,
                "backend": "evonet_studio.UnslothCUDABackend",
                "training_backend": self.backend_id,
                "accelerator_backend": AcceleratorBackend.CUDA.value,
                "assigned_gpu_id": assigned_device_id,
                "device_isolation_env": active_isolation_env,
                "worker_pid": os.getpid(),
                "isolation_mode": isolation_mode,
                "runtime_policy": policy.to_dict(),
                "micro_core_mode": False,
                "requested_task": task_norm,
                "effective_task": task_norm,
                "run_id": run_id,
                "output_dir": str(out_path),
                "dataset_path": dataset_path,
                "dataset_hash": ds_hash,
                "chat_template": chat_template,
                "train_on_responses_only": train_on_responses_only,
                "use_chunked_ce": use_chunked_ce,
                "use_sequence_packing": use_sequence_packing,
                "packing_stats": packing_stats,
                "samples_trained": len(records),
                "final_loss": hist_losses[-1] if hist_losses else None,
                "option_warnings": list(hardware_warnings),
            }
            (out_path / "training_manifest.json").write_text(
                json.dumps(manifest, ensure_ascii=False, indent=2, default=str),
                encoding="utf-8",
            )
            _log(f"✅ [UnslothCUDABackend] Saved LoRA adapter to {out_path}")
            return {
                "backend": "evonet_studio.UnslothCUDABackend",
                "training_backend": self.backend_id,
                "accelerator_backend": AcceleratorBackend.CUDA.value,
                "assigned_gpu_id": assigned_device_id,
                "device_isolation_env": active_isolation_env,
                "worker_pid": os.getpid(),
                "isolation_mode": isolation_mode,
                "runtime_policy": policy.to_dict(),
                "micro_core_mode": False,
                "requested_task": task_norm,
                "effective_task": task_norm,
                "run_id": run_id,
                "output_dir": str(out_path),
                "dataset_hash": ds_hash,
                "chat_template": chat_template,
                "train_on_responses_only": train_on_responses_only,
                "chunked_cross_entropy": use_chunked_ce,
                "sequence_packing": packing_stats,
                "option_warnings": list(hardware_warnings),
                "training_result": {
                    "backend": "evonet_studio.UnslothCUDABackend",
                    "history": {"train_loss": hist_losses},
                    "steps": global_step,
                },
            }
        finally:
            job_tracker.ket_thuc()
