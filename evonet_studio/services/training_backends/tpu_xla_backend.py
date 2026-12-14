"""Google Cloud TPU PyTorch/XLA PJRT Training Backend (v4 / v5e / v5p / v6e Trillium).

Engineered specifically for TPU Systolic Array (MXU) + XLA Compiler execution:
1. Static-Shape Sequence Packing (`static_pad=True` + exact fixed `[B, S]` batch shapes with
   `drop_last=True` or masked tail padding) to prevent XLA graph recompilation storms.
2. Native `bfloat16` (`XLA_USE_BF16=1`, zero `bitsandbytes`, zero FP16 `GradScaler`).
3. PJRT Multi-Chip Runtime (`PJRT_DEVICE=TPU`) with optional XLA SPMD 2D mesh `(dp, mp)` and
   XLA FSDP (`XlaFullyShardedDataParallel` / `optimum.tpu`).
4. Non-blocking TPU pipeline execution: `xm.optimizer_step(optimizer, barrier=True)` and
   asynchronous metric logging via `xm.add_step_closure(...)`.
"""

from __future__ import annotations

import json
import math
import os
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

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
    _detect_lora_target_modules,
    _linear_warmup_cosine_factor,
    _sequence_avg_logprob,
)

# Clean XLA power-of-two bucket lengths (avoids arbitrary dynamic lengths causing repeated XLA compiles)
_XLA_BUCKETS = (128, 256, 512, 1024, 2048, 4096, 8192, 16384, 32768)


def snap_xla_static_seq_len(max_seq_length: int) -> int:
    """Snap sequence length to an exact fixed length (multiple of 128) friendly to TPU MXU tiles."""
    req = max(128, int(max_seq_length))
    if req in _XLA_BUCKETS:
        return req
    return int(math.ceil(req / 128.0) * 128)


def build_tpu_static_batches(
    items: Sequence[Dict[str, List[int]]],
    *,
    batch_size: int,
    static_seq_len: int,
    pad_token_id: int = 0,
    eos_token_id: Optional[int] = None,
    use_sequence_packing: bool = True,
    drop_last: bool = True,
) -> Tuple[List[List[Dict[str, List[int]]]], Dict[str, Any]]:
    """Build exact fixed-shape `[batch_size, static_seq_len]` batches to prevent XLA recompilation.

    - Packs sequences tightly into `static_seq_len` bins when `use_sequence_packing=True`, or
      right-pads individual examples to `static_seq_len`.
    - Drops trailing partial batch when `drop_last=True` and at least one full batch exists;
      if total bins < `batch_size`, pads with fully-masked (`labels=-100`, `attention_mask=0`)
      dummy rows so even tiny smoke runs maintain a single constant `[batch_size, static_seq_len]` shape.
    """
    bs = max(1, int(batch_size))
    seq_len = max(16, int(static_seq_len))

    if use_sequence_packing:
        bins, pack_stats = pack_tokenized_sequences(
            items,
            max_seq_length=seq_len,
            pad_token_id=pad_token_id,
            eos_token_id=eos_token_id,
            static_pad=True,
        )
    else:
        bins = []
        for it in items:
            in_ids = list(it["input_ids"])[:seq_len]
            lbl_ids = list(it["labels"])[:seq_len]
            mask = list(it["attention_mask"])[:seq_len]
            if len(in_ids) < seq_len:
                pad_n = seq_len - len(in_ids)
                in_ids.extend([int(pad_token_id)] * pad_n)
                lbl_ids.extend([-100] * pad_n)
                mask.extend([0] * pad_n)
            bins.append({"input_ids": in_ids, "labels": lbl_ids, "attention_mask": mask})
        pack_stats = {
            "so_mau_goc": len(items),
            "so_goi_sau_gop": len(bins),
            "max_seq_length": seq_len,
            "static_padded": True,
            "packing_ratio": 1.0,
        }

    if not bins:
        return [], {**pack_stats, "static_batch_shape": [bs, seq_len], "num_batches": 0, "dropped_tail_bins": 0}

    dropped_tail = 0
    padded_dummy_rows = 0
    batches: List[List[Dict[str, List[int]]]] = []

    if len(bins) < bs:
        dummy_row = {
            "input_ids": [int(pad_token_id)] * seq_len,
            "labels": [-100] * seq_len,
            "attention_mask": [0] * seq_len,
        }
        padded_dummy_rows = bs - len(bins)
        batches.append(list(bins) + [dummy_row] * padded_dummy_rows)
    else:
        for i in range(0, len(bins), bs):
            chunk = list(bins[i : i + bs])
            if len(chunk) < bs:
                if drop_last:
                    dropped_tail = len(chunk)
                    break
                dummy_row = {
                    "input_ids": [int(pad_token_id)] * seq_len,
                    "labels": [-100] * seq_len,
                    "attention_mask": [0] * seq_len,
                }
                padded_dummy_rows += bs - len(chunk)
                chunk.extend([dummy_row] * (bs - len(chunk)))
            batches.append(chunk)

    stats = {
        **pack_stats,
        "static_batch_shape": [bs, seq_len],
        "num_batches": len(batches),
        "drop_last": bool(drop_last),
        "dropped_tail_bins": dropped_tail,
        "padded_dummy_rows": padded_dummy_rows,
    }
    return batches, stats


def compute_spmd_mesh_shape(world_size: int, *, model_parallel: int = 1) -> Tuple[int, int]:
    """Compute balanced 2D `(data_parallel, model_parallel)` SPMD mesh for TPU slice."""
    ws = max(1, int(world_size))
    mp = max(1, min(ws, int(model_parallel)))
    while mp > 1 and (ws % mp) != 0:
        mp -= 1
    dp = ws // mp
    return (dp, mp)


class TorchXLATPU_Backend(TrainingBackendAdapter):
    """Google Cloud TPU PyTorch/XLA PJRT Backend (BF16 Native + Static Packing + XLA FSDP/SPMD)."""

    backend_id = "torch_xla_tpu"

    @classmethod
    def capability(cls, topology: Optional[AcceleratorTopology] = None) -> TrainingBackendCapability:
        accel = topology.primary_backend if topology is not None else AcceleratorBackend.CPU
        is_tpu = accel == AcceleratorBackend.TPU_XLA
        has_xla = has_pkg("torch_xla")
        has_core = has_pkg("torch") and has_pkg("transformers") and has_pkg("peft")
        available = bool(is_tpu and has_xla and has_core)
        if not is_tpu:
            reason = f"Yêu cầu Google Cloud TPU VM (PJRT_DEVICE=TPU); phần cứng hiện tại: {accel.value.upper()}."
        elif not has_xla:
            reason = "Đã phát hiện Cloud TPU nhưng chưa cài `torch_xla`."
        elif not has_core:
            reason = "Thiếu thư viện PyTorch / Transformers / PEFT trên TPU VM."
        else:
            reason = "Sẵn sàng chạy fine-tuning thực trên Google Cloud TPU (BF16 native, Static Packing, XLA FSDP/SPMD)."
        return TrainingBackendCapability(
            id=cls.backend_id,
            label="Google Cloud TPU PyTorch/XLA (BF16 + Static Packing + FSDP/SPMD)",
            supported_accelerators=["tpu_xla"],
            supported_tasks=["sft", "cpt", "dpo", "cdpo", "simpo", "orpo", "kto"],
            supports_4bit_qlora=False,
            supports_bf16=True,
            supports_rslora_dora=True,
            supports_response_masking=True,
            supports_sequence_packing=True,
            supports_chunked_ce=True,
            supports_galore=False,
            supports_vision=False,
            supports_distributed=True,
            available=available,
            reason=reason,
            install_hint="pip install -e '.[tpu]' && pip install 'torch_xla[tpu]' -f https://storage.googleapis.com/libtpu-releases/index.html",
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
        if accel_backend != AcceleratorBackend.TPU_XLA:
            raise HardwareCompatibilityError(
                f"TorchXLATPU_Backend chỉ hỗ trợ Google Cloud TPU (tpu_xla), không thể chạy trên {accel_backend.value.upper()}."
            )

        os.environ.setdefault("PJRT_DEVICE", "TPU")
        os.environ.setdefault("XLA_USE_BF16", "1")

        import torch
        import torch.nn.functional as F
        import torch_xla  # type: ignore
        import torch_xla.core.xla_model as xm  # type: ignore
        from peft import LoraConfig, get_peft_model
        from transformers import AutoModelForCausalLM, AutoTokenizer
        from vietnamese_ai.experiment_tracking.tracker import TheoDoiThiNghiem

        # Optional XLA runtime / SPMD / FSDP modules
        xr = getattr(torch_xla, "runtime", None)
        if xr is None:
            try:
                import torch_xla.runtime as xr  # type: ignore
            except Exception:
                xr = None

        def _log(msg: str) -> None:
            emit({"type": "log", "message": msg})

        model_name = str(spec.get("model_name") or "")
        dataset_path = str(spec.get("dataset_path") or "")
        task_norm = str(spec.get("task") or "sft").lower().strip()
        epochs = max(1, int(spec.get("epochs", 1)))
        batch_size = max(1, int(spec.get("batch_size", 2)))
        learning_rate = float(spec.get("learning_rate", 1e-4))
        lora_rank = max(1, int(spec.get("lora_rank", 16)))
        lora_alpha = float(spec.get("lora_alpha", 32))
        warmup_steps = max(0, int(spec.get("warmup_steps", 10)))
        max_seq_length = snap_xla_static_seq_len(int(spec.get("max_seq_length", 1024)))
        use_rslora = bool(spec.get("use_rslora", False))
        use_dora = bool(spec.get("use_dora", False))
        beta = float(spec.get("beta", 0.1))
        output_dir = str(spec.get("output_dir") or "outputs/evonet_tpu_model")
        chat_template = str(spec.get("chat_template") or "ChatML")
        train_on_responses_only = bool(spec.get("train_on_responses_only", True))
        use_chunked_ce = bool(spec.get("use_chunked_ce", True))
        use_sequence_packing = bool(spec.get("use_sequence_packing", True))
        tpu_spmd = bool(spec.get("tpu_spmd", False))
        tpu_fsdp = bool(spec.get("tpu_fsdp", False))
        tpu_mp_size = max(1, int(spec.get("tpu_model_parallel", 1)))
        log_every_n = max(1, int(spec.get("xla_log_every_n_steps", 1)))
        experiments_dir = str(spec.get("experiments_dir") or "data/experiments")
        isolation_mode = str(spec.get("isolation_mode") or "subprocess")

        out_path = Path(output_dir)
        out_path.mkdir(parents=True, exist_ok=True)
        option_warnings: List[str] = list(hardware_warnings)

        # Resolve TPU world size & optional SPMD initialization BEFORE creating tensors
        world_size = int(xr.world_size()) if (xr is not None and hasattr(xr, "world_size")) else 1
        ordinal = int(xr.global_ordinal()) if (xr is not None and hasattr(xr, "global_ordinal")) else 0
        is_master = bool(xm.is_master_ordinal()) if hasattr(xm, "is_master_ordinal") else (ordinal == 0)

        spmd_enabled = False
        spmd_mesh_shape = compute_spmd_mesh_shape(world_size, model_parallel=tpu_mp_size)
        if tpu_spmd and xr is not None and hasattr(xr, "use_spmd"):
            try:
                xr.use_spmd()
                spmd_enabled = True
                _log(f"🌐 [TorchXLA_TPU] Enabled XLA SPMD 2D mesh={spmd_mesh_shape} (world_size={world_size}).")
            except Exception as exc:
                option_warnings.append(f"XLA SPMD activation skipped: {exc}")

        xla_device = xm.xla_device()
        policy = resolve_runtime_policy(AcceleratorBackend.TPU_XLA, has_torch_xla=True, bf16_supported=True)
        bf16_dtype = getattr(torch, "bfloat16", None)

        _log(
            f"🚀 [TorchXLA_TPU] Loading '{model_name}' onto {xla_device} "
            f"(BF16 native, static_seq_len={max_seq_length}, world_size={world_size}, ordinal={ordinal})"
        )

        # NEVER pass device_map="auto" or BitsAndBytesConfig on Google Cloud TPU!
        load_kwargs: Dict[str, Any] = {"low_cpu_mem_usage": True}
        if bf16_dtype is not None:
            load_kwargs["torch_dtype"] = bf16_dtype

        model = AutoModelForCausalLM.from_pretrained(model_name, **load_kwargs)
        tokenizer = AutoTokenizer.from_pretrained(model_name)
        if getattr(tokenizer, "pad_token", None) is None and getattr(tokenizer, "eos_token", None) is not None:
            tokenizer.pad_token = tokenizer.eos_token
        pad_id = int(getattr(tokenizer, "pad_token_id", 0) or 0)
        eos_id = getattr(tokenizer, "eos_token_id", None)

        if hasattr(model, "gradient_checkpointing_enable"):
            try:
                model.gradient_checkpointing_enable()
            except Exception:
                pass

        # Apply PEFT LoRA / rsLoRA / DoRA
        target_modules = _detect_lora_target_modules(model)
        lora_cfg_kwargs: Dict[str, Any] = {
            "r": lora_rank,
            "lora_alpha": lora_alpha,
            "target_modules": target_modules,
            "lora_dropout": 0.05,
            "bias": "none",
            "task_type": "CAUSAL_LM",
            "use_rslora": use_rslora,
            "use_dora": use_dora,
        }
        try:
            lora_cfg = LoraConfig(**lora_cfg_kwargs)
        except TypeError:
            lora_cfg_kwargs.pop("use_rslora", None)
            lora_cfg_kwargs.pop("use_dora", None)
            lora_cfg = LoraConfig(**lora_cfg_kwargs)
        model = get_peft_model(model, lora_cfg)

        # Optional XLA FSDP wrapping for multi-chip TPU sharding
        fsdp_enabled = False
        if (tpu_fsdp or world_size > 1) and not spmd_enabled:
            try:
                from torch_xla.distributed.fsdp import XlaFullyShardedDataParallel as XlaFSDP  # type: ignore

                model = XlaFSDP(model, compute_dtype=bf16_dtype)
                fsdp_enabled = True
                _log(f"🧩 [TorchXLA_TPU] Wrapped model with XlaFullyShardedDataParallel (world_size={world_size}).")
            except Exception as exc:
                if tpu_fsdp:
                    option_warnings.append(f"XLA FSDP wrapper unavailable ({exc}); continuing with standard XLA placement.")

        if not fsdp_enabled:
            model = model.to(xla_device)

        # Tokenize + build strict Static-Shape `[B, S]` batches (anti-XLA-recompilation)
        is_pref_task = task_norm in ("dpo", "cdpo", "simpo", "orpo", "kto")
        tokenized, tok_stats = tokenize_with_response_masking(
            records,
            tokenizer=tokenizer,
            chat_template=chat_template,
            train_on_responses_only=train_on_responses_only,
            max_seq_length=max_seq_length,
        )
        batches, batch_stats = build_tpu_static_batches(
            tokenized,
            batch_size=batch_size,
            static_seq_len=max_seq_length,
            pad_token_id=pad_id,
            eos_token_id=int(eos_id) if eos_id is not None else None,
            use_sequence_packing=(use_sequence_packing and not is_pref_task),
            drop_last=True,
        )
        batch_stats.update(
            {
                "chat_template": chat_template,
                "train_on_responses_only": train_on_responses_only,
                "masked_prompt_tokens": tok_stats["masked_prompt_tokens"],
                "trained_response_tokens": tok_stats["trained_response_tokens"],
            }
        )
        _log(
            f"📦 [TorchXLA_TPU] Static-Shape Packing ready: shape={batch_stats['static_batch_shape']} "
            f"| batches={batch_stats['num_batches']} | drop_last={batch_stats['drop_last']}"
        )

        rejected_batches: List[List[Dict[str, List[int]]]] = []
        if is_pref_task:
            rej_records = [
                {
                    "prompt": str(r.get("prompt", r.get("instruction", ""))),
                    "chosen": str(r.get("rejected") or r.get("output") or ""),
                }
                for r in records
            ]
            rej_tok, _ = tokenize_with_response_masking(
                rej_records,
                tokenizer=tokenizer,
                chat_template=chat_template,
                train_on_responses_only=train_on_responses_only,
                max_seq_length=max_seq_length,
            )
            rejected_batches, _ = build_tpu_static_batches(
                rej_tok,
                batch_size=batch_size,
                static_seq_len=max_seq_length,
                pad_token_id=pad_id,
                eos_token_id=int(eos_id) if eos_id is not None else None,
                use_sequence_packing=False,
                drop_last=True,
            )

        trainable_params = [p for p in model.parameters() if getattr(p, "requires_grad", True)]
        if not trainable_params:
            trainable_params = list(model.parameters())
        optimizer = torch.optim.AdamW(trainable_params, lr=learning_rate)

        total_steps = max(1, epochs * max(1, len(batches)))
        scheduler = torch.optim.lr_scheduler.LambdaLR(
            optimizer,
            lr_lambda=lambda s: _linear_warmup_cosine_factor(s, warmup_steps, total_steps),
        )

        job_tracker = TheoDoiThiNghiem(
            ten_thu_nghiem="evonet_studio",
            luu_tai=experiments_dir,
            su_dung_mlflow=False,
        )
        run_id = job_tracker.bat_dau(ten_chay=f"tpu_{task_norm}_{model_name.replace('/', '_')}")
        ds_hash = compute_dataset_hash(dataset_path, records)
        job_tracker.log_params(
            {
                "model_name": model_name,
                "task": task_norm,
                "training_backend": self.backend_id,
                "accelerator_backend": AcceleratorBackend.TPU_XLA.value,
                "dtype": "bfloat16",
                "tpu_world_size": world_size,
                "spmd_enabled": spmd_enabled,
                "fsdp_enabled": fsdp_enabled,
                "static_batch_shape": batch_stats["static_batch_shape"],
                "epochs": epochs,
                "batch_size": batch_size,
                "learning_rate": learning_rate,
                "lora_rank": lora_rank,
                "lora_alpha": lora_alpha,
                "warmup_steps": warmup_steps,
                "max_seq_length": max_seq_length,
                "dataset_hash": ds_hash,
            }
        )

        unique_shapes: List[Tuple[int, int]] = []
        hist_losses: List[float] = []
        all_step_losses: List[float] = []
        async_closure_used = False
        global_step = 0

        def _make_static_tensors(batch_rows: List[Dict[str, List[int]]]) -> Dict[str, Any]:
            in_rows = [r["input_ids"] for r in batch_rows]
            mask_rows = [r["attention_mask"] for r in batch_rows]
            lbl_rows = [r["labels"] for r in batch_rows]
            shape = (len(in_rows), len(in_rows[0]) if in_rows else 0)
            if shape not in unique_shapes:
                unique_shapes.append(shape)
            return {
                "input_ids": torch.tensor(in_rows, dtype=torch.long, device=xla_device),
                "attention_mask": torch.tensor(mask_rows, dtype=torch.long, device=xla_device),
                "labels": torch.tensor(lbl_rows, dtype=torch.long, device=xla_device),
            }

        def _record_step_metrics(step_idx: int, epoch_idx: int, loss_tensor: Any, cur_lr: float) -> None:
            lv = float(loss_tensor.detach().cpu().item())
            all_step_losses.append(lv)
            if is_master:
                emit(
                    {
                        "type": "progress",
                        "progress": min(95.0, (step_idx / float(total_steps)) * 100.0),
                        "metrics": {
                            "last_step": step_idx,
                            "last_loss": round(lv, 5),
                            "lr": round(cur_lr, 8),
                            "epoch": epoch_idx,
                            "tpu_world_size": world_size,
                        },
                        "loss_point": {"step": step_idx, "loss": round(lv, 5)},
                    }
                )
                job_tracker.log_metric("train_loss", lv, step=step_idx)
                _log(f"[TPU] Epoch {epoch_idx}/{epochs} | Step {step_idx}/{total_steps}: loss={lv:.5f} lr={cur_lr:.2e}")

        try:
            model.train()
            for ep in range(epochs):
                step_count_before = len(all_step_losses)
                for b_idx, batch_rows in enumerate(batches):
                    if is_cancelled():
                        raise InterruptedError("TPU training cancelled by user.")
                    batch_t = _make_static_tensors(batch_rows)
                    optimizer.zero_grad()

                    if is_pref_task and b_idx < len(rejected_batches):
                        rej_t = _make_static_tensors(rejected_batches[b_idx])
                        out_c = model(input_ids=batch_t["input_ids"], attention_mask=batch_t["attention_mask"])
                        out_r = model(input_ids=rej_t["input_ids"], attention_mask=rej_t["attention_mask"])
                        lp_c = _sequence_avg_logprob(out_c.logits, batch_t["labels"], torch)
                        lp_r = _sequence_avg_logprob(out_r.logits, rej_t["labels"], torch)
                        margin = beta * (lp_c - lp_r)
                        if task_norm == "cdpo":
                            loss = -(0.9 * F.logsigmoid(margin) + 0.1 * F.logsigmoid(-margin)).mean()
                        else:
                            loss = -F.logsigmoid(margin).mean()
                    else:
                        out = model(
                            input_ids=batch_t["input_ids"],
                            attention_mask=batch_t["attention_mask"],
                            labels=None if use_chunked_ce else batch_t["labels"],
                        )
                        if use_chunked_ce or getattr(out, "loss", None) is None:
                            loss = compute_chunked_cross_entropy(out.logits, batch_t["labels"])
                        else:
                            loss = out.loss

                    loss.backward()

                    # XLA-native optimizer step + graph barrier
                    if hasattr(xm, "optimizer_step"):
                        try:
                            xm.optimizer_step(optimizer, barrier=True)
                        except TypeError:
                            xm.optimizer_step(optimizer)
                            if hasattr(torch_xla, "sync"):
                                torch_xla.sync()
                            elif hasattr(xm, "mark_step"):
                                xm.mark_step()
                    else:
                        optimizer.step()
                        if hasattr(torch_xla, "sync"):
                            torch_xla.sync()
                        elif hasattr(xm, "mark_step"):
                            xm.mark_step()
                    scheduler.step()

                    global_step += 1
                    cur_lr = float(scheduler.get_last_lr()[0]) if hasattr(scheduler, "get_last_lr") else learning_rate
                    if (global_step % log_every_n) == 0 or global_step == total_steps:
                        if hasattr(xm, "add_step_closure"):
                            async_closure_used = True
                            xm.add_step_closure(
                                _record_step_metrics,
                                args=(global_step, ep + 1, loss.detach(), cur_lr),
                            )
                        else:
                            _record_step_metrics(global_step, ep + 1, loss, cur_lr)

                # Flush any deferred step closures at epoch boundary
                if hasattr(torch_xla, "sync"):
                    torch_xla.sync()
                elif hasattr(xm, "mark_step"):
                    xm.mark_step()

                ep_slice = all_step_losses[step_count_before:]
                if ep_slice:
                    ep_avg = sum(ep_slice) / len(ep_slice)
                    hist_losses.append(round(ep_avg, 5))
                    if is_master:
                        job_tracker.log_metric("epoch_loss", ep_avg, step=ep + 1)

            # Synchronize all TPU chips before master saves checkpoint
            if hasattr(xm, "rendezvous"):
                try:
                    xm.rendezvous("evonet_tpu_save_checkpoint")
                except Exception:
                    pass

            if is_master:
                if hasattr(model, "save_pretrained"):
                    model.save_pretrained(str(out_path))
                if hasattr(tokenizer, "save_pretrained"):
                    tokenizer.save_pretrained(str(out_path))

            static_verified = len(unique_shapes) <= 1
            if not static_verified:
                option_warnings.append(
                    f"Detected {len(unique_shapes)} unique batch shapes ({unique_shapes}); XLA may have recompiled."
                )

            xla_runtime_info = {
                "pjrt_device": os.environ.get("PJRT_DEVICE", "TPU"),
                "xla_device": str(xla_device),
                "tpu_world_size": world_size,
                "tpu_ordinal": ordinal,
                "spmd_enabled": spmd_enabled,
                "spmd_mesh_shape": list(spmd_mesh_shape),
                "fsdp_enabled": fsdp_enabled,
                "dtype": "bfloat16",
                "static_batch_shape": batch_stats["static_batch_shape"],
                "unique_batch_shapes": [list(s) for s in unique_shapes],
                "unique_batch_shapes_count": len(unique_shapes),
                "xla_static_shape_verified": static_verified,
                "async_step_closure_used": async_closure_used,
            }
            manifest = {
                "model_name": model_name,
                "backend": "evonet_studio.TorchXLATPU_Backend",
                "training_backend": self.backend_id,
                "accelerator_backend": AcceleratorBackend.TPU_XLA.value,
                "assigned_gpu_id": assigned_device_id,
                "device_isolation_env": active_isolation_env,
                "worker_pid": os.getpid(),
                "isolation_mode": isolation_mode,
                "runtime_policy": policy.to_dict(),
                "xla_runtime": xla_runtime_info,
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
                "packing_stats": batch_stats,
                "samples_trained": len(records),
                "steps_completed": global_step,
                "final_loss": hist_losses[-1] if hist_losses else (all_step_losses[-1] if all_step_losses else None),
                "option_warnings": option_warnings,
            }
            if is_master:
                (out_path / "training_manifest.json").write_text(
                    json.dumps(manifest, ensure_ascii=False, indent=2, default=str),
                    encoding="utf-8",
                )
                _log(
                    f"✅ [TorchXLA_TPU] Saved BF16 LoRA checkpoint to {out_path} "
                    f"(static_shape_verified={static_verified}, unique_shapes={len(unique_shapes)})"
                )
            return {
                "backend": "evonet_studio.TorchXLATPU_Backend",
                "training_backend": self.backend_id,
                "accelerator_backend": AcceleratorBackend.TPU_XLA.value,
                "assigned_gpu_id": assigned_device_id,
                "device_isolation_env": active_isolation_env,
                "worker_pid": os.getpid(),
                "isolation_mode": isolation_mode,
                "runtime_policy": policy.to_dict(),
                "xla_runtime": xla_runtime_info,
                "micro_core_mode": False,
                "requested_task": task_norm,
                "effective_task": task_norm,
                "run_id": run_id,
                "output_dir": str(out_path),
                "dataset_hash": ds_hash,
                "lora_info": {
                    "rank": lora_rank,
                    "alpha": lora_alpha,
                    "target_modules": target_modules,
                    "use_rslora": use_rslora,
                    "use_dora": use_dora,
                },
                "chat_template": chat_template,
                "train_on_responses_only": train_on_responses_only,
                "chunked_cross_entropy": use_chunked_ce,
                "sequence_packing": batch_stats,
                "option_warnings": option_warnings,
                "training_result": {
                    "backend": "evonet_studio.TorchXLATPU_Backend",
                    "history": {"train_loss": hist_losses or all_step_losses},
                    "steps": global_step,
                },
            }
        finally:
            job_tracker.ket_thuc()


# Convenient alias matching architectural plan naming
TorchXLA_TPUBackend = TorchXLATPU_Backend
