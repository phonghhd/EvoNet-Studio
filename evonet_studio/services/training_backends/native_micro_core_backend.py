"""Native Zero-GPU / Offline Micro-Core Training Backend (`vietnamese_ai.BoTinhChinhMoHinh` + SafeLoop)."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

import numpy as np

from evonet_studio.core.hardware import (
    AcceleratorBackend,
    AcceleratorTopology,
    resolve_runtime_policy,
)
from evonet_studio.services.training_backends.base import (
    TrainingBackendAdapter,
    TrainingBackendCapability,
    compute_dataset_hash,
)


class NativeMicroCoreBackend(TrainingBackendAdapter):
    """Zero-dependency Micro-Core + ViAlign-SafeLoop training backend (CPU / Air-Gapped / Edge)."""

    backend_id = "native_micro_core"

    @classmethod
    def capability(cls, topology: Optional[AcceleratorTopology] = None) -> TrainingBackendCapability:
        return TrainingBackendCapability(
            id=cls.backend_id,
            label="Native Micro-Core (Zero-GPU / Air-Gapped / SafeLoop)",
            supported_accelerators=["cpu", "cuda", "rocm", "mps", "xpu", "tpu_xla", "neuron"],
            supported_tasks=["sft", "cpt", "dpo", "cdpo", "simpo", "orpo", "kto", "grpo", "safeloop", "rlhf"],
            supports_4bit_qlora=False,
            supports_bf16=False,
            supports_rslora_dora=True,
            supports_response_masking=True,
            supports_sequence_packing=True,
            supports_chunked_ce=False,
            supports_galore=False,
            supports_vision=False,
            supports_distributed=False,
            available=True,
            reason="Luôn sẵn sàng trên mọi máy (không cần GPU/PyTorch); dùng cho Micro-Core Demo, SafeLoop & Edge.",
            install_hint="Đã cài sẵn trong gói lõi evonet-studio.",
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
        from vietnamese_ai.experiment_tracking.tracker import TheoDoiThiNghiem
        from vietnamese_ai.fine_tuning.auto_finetuner import BoTinhChinhMoHinh
        from vietnamese_ai.fine_tuning.continual_alignment import (
            ChinhSachUuTienTiengViet,
            VongLapCanChinhAnToan,
        )
        from evonet_studio.workers.train_worker import (
            _ensure_deepspeed_config,
            _tokenize_records_for_packing,
            apply_bitlora_recursive,
        )

        def _log(msg: str) -> None:
            emit({"type": "log", "message": msg})

        model_name = str(spec.get("model_name") or "vgpt2")
        dataset_path = str(spec.get("dataset_path") or "")
        task_norm = str(spec.get("task") or "sft").lower().strip()
        epochs = int(spec.get("epochs", 3))
        batch_size = int(spec.get("batch_size", 2))
        learning_rate = float(spec.get("learning_rate", 2e-4))
        lora_rank = int(spec.get("lora_rank", 16))
        lora_alpha = float(spec.get("lora_alpha", 16))
        warmup_steps = int(spec.get("warmup_steps", 10))
        max_seq_length = int(spec.get("max_seq_length", 2048))
        use_rslora = bool(spec.get("use_rslora", False))
        use_dora = bool(spec.get("use_dora", False))
        accel_mode = str(spec.get("accel_mode") or "auto")
        beta = float(spec.get("beta", 0.1))
        output_dir = str(spec.get("output_dir") or "outputs/evonet_model")
        use_offline = bool(spec.get("use_offline", False))
        scan_data_defense = bool(spec.get("scan_data_defense", True))
        is_vision = bool(spec.get("is_vision", False))
        is_bitnet = bool(spec.get("is_bitnet", False))
        is_distributed = bool(spec.get("is_distributed", False))
        is_agent = bool(spec.get("is_agent", False))
        tool_format = str(spec.get("tool_format") or "ChatML")
        chat_template = str(spec.get("chat_template") or "ChatML")
        train_on_responses_only = bool(spec.get("train_on_responses_only", True))
        use_chunked_ce = bool(spec.get("use_chunked_ce", True))
        use_sequence_packing = bool(spec.get("use_sequence_packing", True))
        use_galore = bool(spec.get("use_galore", False))
        experiments_dir = str(spec.get("experiments_dir") or "data/experiments")
        isolation_mode = str(spec.get("isolation_mode") or "subprocess")

        policy = resolve_runtime_policy(accel_backend)
        out_path = Path(output_dir)
        out_path.mkdir(parents=True, exist_ok=True)

        packing_stats: Optional[Dict[str, Any]] = None
        packed_sequences: List[Dict[str, Any]] = []
        if use_sequence_packing and task_norm in ("sft", "cpt") and records:
            try:
                packed_sequences, packing_stats = _tokenize_records_for_packing(
                    records,
                    chat_template=chat_template,
                    train_on_responses_only=train_on_responses_only,
                    max_seq_length=max_seq_length,
                )
                _log(f"📦 SequencePacker (BoGopChuoi): {packing_stats}")
            except Exception as exc:
                _log(f"SequencePacker note: {exc}")

        if train_on_responses_only:
            _log(f"🎯 train_on_responses_only=True | Chat Template='{chat_template}' (prompt tokens masked -100)")
        if use_chunked_ce:
            _log("⚡ ChunkedCrossEntropy (HamMatMatPhanManh) enabled — peak logits VRAM reduced.")
        if use_galore:
            _log("🧬 GaLoreOptimizer (BoToiUuGaLore) enabled — low-rank optimizer state projection.")

        ds_config_path: Optional[Path] = None
        if is_distributed or bool(spec.get("requested_is_distributed", False)):
            ds_config_path = _ensure_deepspeed_config(out_path)
            _log(f"🚀 Generated DeepSpeed ZeRO-3 config: {ds_config_path}")

        if is_vision:
            _log("👁️ Vision-Language Model (VLM) flag enabled.")
        if is_bitnet:
            _log("🔥 1.58-bit BitLoRA compression mode enabled (vietnamese_ai.fine_tuning.BitLoRALinear).")

        job_tracker = TheoDoiThiNghiem(
            ten_thu_nghiem="evonet_studio",
            luu_tai=experiments_dir,
            su_dung_mlflow=False,
        )
        run_id = job_tracker.bat_dau(ten_chay=f"{task_norm}_{model_name.replace('/', '_')}")
        ds_hash = compute_dataset_hash(dataset_path, records)
        job_tracker.log_params(
            {
                "model_name": model_name,
                "task": task_norm,
                "training_backend": self.backend_id,
                "epochs": epochs,
                "batch_size": batch_size,
                "learning_rate": learning_rate,
                "lora_rank": lora_rank,
                "lora_alpha": lora_alpha,
                "warmup_steps": warmup_steps,
                "max_seq_length": max_seq_length,
                "accelerator_backend": accel_backend.value,
                "assigned_gpu_id": assigned_device_id,
                "is_vision": is_vision,
                "is_bitnet": is_bitnet,
                "is_distributed": is_distributed,
                "is_agent": is_agent,
                "tool_format": tool_format if is_agent else "",
                "output_dir": str(out_path),
                "dataset_path": dataset_path,
                "dataset_hash": ds_hash,
            }
        )

        try:
            if task_norm == "safeloop":
                _log("Running ViAlign-SafeLoop (6-Signal Filter + Replay Buffer + Eval Gate Auto-Rollback)...")
                policy_vn = ChinhSachUuTienTiengViet()
                for rec in records:
                    p = str(rec.get("prompt", rec.get("instruction", "")))
                    c = str(rec.get("chosen", rec.get("output", "")))
                    r = str(rec.get("rejected", ""))
                    cands = [x for x in (c, r) if x]
                    if p and cands:
                        policy_vn.dang_ky_ung_vien(p, cands)
                loop = VongLapCanChinhAnToan(
                    mo_hinh_goc=policy_vn,
                    che_do_huan_luyen="dpo",
                    beta=max(0.05, float(beta)),
                    toc_do_hoc=min(0.25, max(0.01, float(learning_rate) * 100.0)),
                    so_epoch_moi_vong=max(1, int(epochs)),
                )
                res_obj = loop.chay_mot_vong(records)
                result_dict = (
                    res_obj.to_dict()
                    if hasattr(res_obj, "to_dict")
                    else (res_obj.__dict__ if hasattr(res_obj, "__dict__") else {"detail": str(res_obj)})
                )
                emit({"type": "progress", "progress": 95.0, "metrics": {"safeloop": True}})
                _log(f"SafeLoop decision: {result_dict.get('quyet_dinh', 'done')}")
                with open(out_path / "safeloop_report.json", "w", encoding="utf-8") as f:
                    json.dump(result_dict, f, ensure_ascii=False, indent=2, default=str)
                job_tracker.log_metric("safeloop_done", 1.0)
                return {
                    "backend": "vietnamese_ai.VongLapCanChinhAnToan",
                    "training_backend": self.backend_id,
                    "accelerator_backend": accel_backend.value,
                    "assigned_gpu_id": assigned_device_id,
                    "device_isolation_env": active_isolation_env,
                    "worker_pid": os.getpid(),
                    "isolation_mode": isolation_mode,
                    "output_dir": str(out_path),
                    "report": result_dict,
                    "option_warnings": list(hardware_warnings),
                }

            effective_task = task_norm
            if task_norm == "cpt":
                effective_task = "sft"
            elif task_norm in ("orpo", "kto"):
                _log(
                    f"Algorithm '{task_norm.upper()}' mapped to vietnamese-ai native "
                    f"{'SimPO (reference-free, -50% VRAM)' if task_norm == 'orpo' else 'cDPO'} engine."
                )
                effective_task = "simpo" if task_norm == "orpo" else "cdpo"

            _log(
                f"Initializing BoTinhChinhMoHinh(mo_hinh='{model_name}', nhiem_vu='{effective_task}', "
                f"rank={lora_rank}, alpha={lora_alpha}, rslora={use_rslora}, dora={use_dora}, "
                f"max_seq={max_seq_length}, warmup={warmup_steps}, offline={use_offline})..."
            )
            finetuner = BoTinhChinhMoHinh(
                mo_hinh=model_name,
                nhiem_vu=effective_task,
                dung_lora=True,
                rank_lora=lora_rank,
                alpha_lora=lora_alpha,
                che_do_offline=use_offline,
                tang_toc=accel_mode,
                dung_rslora=use_rslora,
                dung_dora=use_dora,
                gop_chuoi=use_sequence_packing,
                quet_an_toan_du_lieu=scan_data_defense,
            )

            bitnet_applied = False
            bitnet_replaced_layers = 0
            if is_bitnet:
                try:
                    import torch.nn as nn
                    from vietnamese_ai.fine_tuning.bitlora import BitLoRALinear

                    target_mod = getattr(getattr(finetuner, "_hf_wrapper", None), "model", None)
                    if target_mod is not None and isinstance(target_mod, nn.Module):
                        bitnet_replaced_layers = apply_bitlora_recursive(
                            target_mod,
                            nn.Linear,
                            BitLoRALinear,
                            rank=lora_rank,
                            alpha=lora_alpha,
                        )
                        bitnet_applied = bitnet_replaced_layers > 0
                        _log(f"🔥 Applied BitLoRALinear recursively to {bitnet_replaced_layers} linear layers.")
                except Exception as exc:
                    _log(f"BitLoRA PyTorch patch skipped in Micro-Core mode: {exc}")

            step_points_emitted = [0]

            def _on_step(step: int, loss: float) -> None:
                if is_cancelled():
                    raise InterruptedError("Training cancelled by user.")
                loss_val = float(loss)
                step_points_emitted[0] += 1
                emit(
                    {
                        "type": "progress",
                        "progress": min(95.0, (step / max(1, epochs * max(1, len(records)))) * 100.0),
                        "metrics": {"last_step": step, "last_loss": round(loss_val, 5)},
                        "loss_point": {"step": step, "loss": round(loss_val, 5)},
                    }
                )
                job_tracker.log_metric("train_loss", loss_val, step=step)
                _log(f"Step {step}: loss={loss_val:.5f}")

            _log(
                f"Starting BoTinhChinhMoHinh.huan_luyen ({epochs} epochs, batch={batch_size}, "
                f"lr={learning_rate}, max_seq={max_seq_length}, warmup={warmup_steps})..."
            )
            train_res = finetuner.huan_luyen(
                du_lieu_train=records,
                so_vong=epochs,
                kich_thuoc_batch=batch_size,
                toc_do_hoc=learning_rate,
                callback=_on_step,
                beta=beta,
                warmup_steps=warmup_steps,
                max_seq_length=max_seq_length,
                chat_template=chat_template,
                train_on_responses_only=train_on_responses_only,
                use_chunked_ce=use_chunked_ce,
                use_galore=use_galore,
                is_vision=is_vision,
                deepspeed_config=str(ds_config_path) if ds_config_path else None,
                packed_sequences_count=len(packed_sequences),
            )

            hist_losses = (train_res.get("history") or {}).get("train_loss", [])
            for idx, lv in enumerate(hist_losses, 1):
                if step_points_emitted[0] == 0:
                    emit({"type": "progress", "loss_point": {"step": idx, "loss": round(float(lv), 5)}})
                job_tracker.log_metric("epoch_loss", float(lv), step=idx)

            saved_path = finetuner.luu(str(out_path))
            train_backend = str(train_res.get("backend", "vietnamese_ai.BoTinhChinhMoHinh"))
            hf_w = getattr(finetuner, "_hf_wrapper", None)
            is_micro_core = (hf_w is None) or bool(getattr(hf_w, "_che_do_native", False))
            option_warnings: List[str] = list(hardware_warnings)
            if task_norm in ("orpo", "kto"):
                option_warnings.append(
                    f"Requested '{task_norm.upper()}' executed via native '{effective_task.upper()}' backend."
                )
            if is_micro_core:
                gpu_only_requested = [
                    flag
                    for flag, enabled in (
                        ("is_vision", is_vision),
                        ("use_galore", use_galore),
                        ("use_chunked_ce", use_chunked_ce),
                        ("is_bitnet", is_bitnet and not bitnet_applied),
                        ("deepspeed_zero3", bool(ds_config_path)),
                    )
                    if enabled
                ]
                if gpu_only_requested:
                    option_warnings.append(
                        "CPU Micro-Core mode active (no PyTorch/HF accelerator model loaded); "
                        f"accelerator-only flags not applied at tensor level: {', '.join(gpu_only_requested)}."
                    )

            saved_dir = Path(saved_path)
            try:
                base_mod = getattr(finetuner, "model", None)
                weight_tensors: Dict[str, np.ndarray] = {}
                for attr in ("tok_emb", "pos_emb", "lm_head"):
                    val = getattr(base_mod, attr, None)
                    if val is not None:
                        weight_tensors[f"{attr}.weight"] = np.asarray(val, dtype=np.float32)
                if weight_tensors:
                    np.savez(str(saved_dir / "model_weights.npz"), **weight_tensors)
                manifest = {
                    "model_name": model_name,
                    "backend": train_backend,
                    "training_backend": self.backend_id,
                    "accelerator_backend": accel_backend.value,
                    "assigned_gpu_id": assigned_device_id,
                    "device_isolation_env": active_isolation_env,
                    "worker_pid": os.getpid(),
                    "isolation_mode": isolation_mode,
                    "runtime_policy": policy.to_dict(),
                    "micro_core_mode": is_micro_core,
                    "requested_task": task_norm,
                    "effective_task": effective_task,
                    "run_id": run_id,
                    "output_dir": str(saved_path),
                    "dataset_path": dataset_path,
                    "dataset_hash": ds_hash,
                    "chat_template": chat_template,
                    "train_on_responses_only": train_on_responses_only,
                    "use_chunked_ce": use_chunked_ce,
                    "use_sequence_packing": use_sequence_packing,
                    "use_galore": use_galore,
                    "is_vision": is_vision,
                    "is_bitnet": is_bitnet,
                    "bitnet_applied": bitnet_applied,
                    "bitnet_replaced_layers": bitnet_replaced_layers,
                    "deepspeed_config": str(ds_config_path) if ds_config_path else None,
                    "packing_stats": packing_stats,
                    "packed_sequences_count": len(packed_sequences),
                    "samples_trained": len(records),
                    "final_loss": float(hist_losses[-1]) if hist_losses else None,
                    "option_warnings": option_warnings,
                }
                (saved_dir / "training_manifest.json").write_text(
                    json.dumps(manifest, ensure_ascii=False, indent=2, default=str),
                    encoding="utf-8",
                )
            except Exception as exc:
                _log(f"Manifest/weight export note: {exc}")

            _log(f"✅ Model saved to {saved_path}")
            return {
                "backend": train_backend,
                "training_backend": self.backend_id,
                "accelerator_backend": accel_backend.value,
                "assigned_gpu_id": assigned_device_id,
                "device_isolation_env": active_isolation_env,
                "worker_pid": os.getpid(),
                "isolation_mode": isolation_mode,
                "runtime_policy": policy.to_dict(),
                "micro_core_mode": is_micro_core,
                "requested_task": task_norm,
                "effective_task": effective_task,
                "run_id": run_id,
                "output_dir": str(saved_path),
                "dataset_hash": ds_hash,
                "lora_info": finetuner.lora_info,
                "bitnet_applied": bitnet_applied,
                "bitnet_replaced_layers": bitnet_replaced_layers,
                "deepspeed_config": str(ds_config_path) if ds_config_path else None,
                "agent_tool_format": tool_format if is_agent else None,
                "chat_template": chat_template,
                "train_on_responses_only": train_on_responses_only,
                "chunked_cross_entropy": use_chunked_ce,
                "sequence_packing": packing_stats,
                "packed_sequences_count": len(packed_sequences),
                "galore_optimizer": use_galore,
                "option_warnings": option_warnings,
                "training_result": train_res,
            }
        finally:
            job_tracker.ket_thuc()
