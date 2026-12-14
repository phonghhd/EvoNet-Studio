"""Apple Silicon Native Metal / Unified Memory Training Backend (`mlx` / `mlx-lm`).

Provides 3-5x faster LoRA / 4-bit QLoRA fine-tuning on Apple M1/M2/M3/M4 Macs compared to
PyTorch MPS, without any NVIDIA CUDA / bitsandbytes dependencies.
"""

from __future__ import annotations

import json
import math
import os
import platform
import re
import subprocess
import sys
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

from evonet_studio.core.hardware import (
    AcceleratorBackend,
    AcceleratorTopology,
    resolve_runtime_policy,
)
from evonet_studio.services.training_backends.base import (
    TrainingBackendAdapter,
    TrainingBackendCapability,
    compute_dataset_hash,
    format_chat_prompt_and_response,
    has_pkg,
)

_MLX_ITER_LOSS_RE = re.compile(r"Iter\s+(\d+):\s+Train loss\s+([0-9]+(?:\.[0-9]+)?)", re.IGNORECASE)


def prepare_mlx_dataset_dir(
    records: List[Dict[str, Any]],
    data_dir: Path,
    *,
    chat_template: str = "ChatML",
) -> Tuple[Path, int, int]:
    """Export normalized records into MLX `train.jsonl` and `valid.jsonl` (`prompt`/`completion` format)."""
    data_dir.mkdir(parents=True, exist_ok=True)
    formatted_rows: List[Dict[str, str]] = []
    for rec in records:
        p_fmt, r_fmt = format_chat_prompt_and_response(rec, chat_template=chat_template)
        if p_fmt or r_fmt:
            formatted_rows.append({"prompt": p_fmt, "completion": r_fmt})

    if not formatted_rows:
        raise ValueError("No valid training records available to export for MLX.")

    if len(formatted_rows) >= 5:
        split_idx = max(1, int(len(formatted_rows) * 0.9))
        train_rows = formatted_rows[:split_idx]
        valid_rows = formatted_rows[split_idx:]
    else:
        train_rows = formatted_rows
        valid_rows = formatted_rows[:1]

    (data_dir / "train.jsonl").write_text(
        "\n".join(json.dumps(r, ensure_ascii=False) for r in train_rows) + "\n",
        encoding="utf-8",
    )
    (data_dir / "valid.jsonl").write_text(
        "\n".join(json.dumps(r, ensure_ascii=False) for r in valid_rows) + "\n",
        encoding="utf-8",
    )
    return data_dir, len(train_rows), len(valid_rows)


def build_mlx_lora_command(
    *,
    python_exe: str,
    model_name: str,
    data_dir: Path,
    adapter_path: Path,
    iters: int,
    batch_size: int,
    learning_rate: float,
    max_seq_length: int,
    lora_rank: int,
    lora_alpha: float,
    train_on_responses_only: bool = True,
    grad_checkpoint: bool = True,
) -> Tuple[List[str], Dict[str, Any]]:
    """Build reproducible `mlx_lm.lora` CLI command + YAML/JSON config dict."""
    cfg_dict: Dict[str, Any] = {
        "model": model_name,
        "train": True,
        "data": str(data_dir),
        "fine_tune_type": "lora",
        "batch_size": max(1, int(batch_size)),
        "iters": max(1, int(iters)),
        "learning_rate": float(learning_rate),
        "max_seq_length": max(64, int(max_seq_length)),
        "adapter_path": str(adapter_path),
        "grad_checkpoint": bool(grad_checkpoint),
        "mask_prompt": bool(train_on_responses_only),
        "lora_parameters": {
            "rank": max(1, int(lora_rank)),
            "alpha": float(lora_alpha),
            "dropout": 0.05,
            "scale": round(float(lora_alpha) / float(max(1, int(lora_rank))), 4),
        },
    }
    cmd = [
        python_exe,
        "-m",
        "mlx_lm.lora",
        "--model",
        model_name,
        "--train",
        "--data",
        str(data_dir),
        "--adapter-path",
        str(adapter_path),
        "--batch-size",
        str(max(1, int(batch_size))),
        "--iters",
        str(max(1, int(iters))),
        "--learning-rate",
        str(float(learning_rate)),
        "--max-seq-length",
        str(max(64, int(max_seq_length))),
        "--steps-per-report",
        "1",
    ]
    if grad_checkpoint:
        cmd.append("--grad-checkpoint")
    if train_on_responses_only:
        cmd.append("--mask-prompt")
    return cmd, cfg_dict


class MLXBackend(TrainingBackendAdapter):
    """Apple Silicon Metal Unified Memory fine-tuning backend powered by `mlx-lm`."""

    backend_id = "mlx_apple"

    @classmethod
    def capability(cls, topology: Optional[AcceleratorTopology] = None) -> TrainingBackendCapability:
        os_name = topology.os_name if topology is not None else platform.system()
        arch = (topology.arch if topology is not None else platform.machine()).lower()
        is_apple = (os_name == "Darwin" and arch in ("arm64", "aarch64")) or (
            topology is not None and topology.primary_backend == AcceleratorBackend.MPS
        )
        has_mlx_lm = has_pkg("mlx_lm")
        available = bool(is_apple and has_mlx_lm)
        if not is_apple:
            reason = f"Chỉ hỗ trợ Apple Silicon macOS arm64 (hiện tại: {os_name}/{arch})."
        elif not has_mlx_lm:
            reason = "Đã phát hiện Apple Silicon nhưng chưa cài `mlx-lm`."
        else:
            reason = "Sẵn sàng chạy LoRA / QLoRA 4-bit tốc độ gốc trên Apple Metal Unified Memory."
        return TrainingBackendCapability(
            id=cls.backend_id,
            label="Apple MLX Native (M1/M2/M3/M4 Metal Unified Memory)",
            supported_accelerators=["mps"],
            supported_tasks=["sft", "cpt"],
            supports_4bit_qlora=True,
            supports_bf16=True,
            supports_rslora_dora=False,
            supports_response_masking=True,
            supports_sequence_packing=False,
            supports_chunked_ce=False,
            supports_galore=False,
            supports_vision=False,
            supports_distributed=False,
            available=available,
            reason=reason,
            install_hint="pip install -e '.[mps]'",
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

        def _log(msg: str) -> None:
            emit({"type": "log", "message": msg})

        if not has_pkg("mlx_lm"):
            raise RuntimeError(
                "Apple MLX backend requires `mlx-lm` on Apple Silicon macOS arm64. "
                "Install with: pip install -e '.[mps]'"
            )

        model_name = str(spec.get("model_name") or "")
        dataset_path = str(spec.get("dataset_path") or "")
        task_norm = str(spec.get("task") or "sft").lower().strip()
        epochs = max(1, int(spec.get("epochs", 1)))
        batch_size = max(1, int(spec.get("batch_size", 2)))
        learning_rate = float(spec.get("learning_rate", 1e-4))
        lora_rank = max(1, int(spec.get("lora_rank", 16)))
        lora_alpha = float(spec.get("lora_alpha", 32))
        max_seq_length = max(64, int(spec.get("max_seq_length", 2048)))
        chat_template = str(spec.get("chat_template") or "ChatML")
        train_on_responses_only = bool(spec.get("train_on_responses_only", True))
        output_dir = str(spec.get("output_dir") or "outputs/evonet_mlx_model")
        experiments_dir = str(spec.get("experiments_dir") or "data/experiments")
        isolation_mode = str(spec.get("isolation_mode") or "subprocess")

        out_path = Path(output_dir)
        out_path.mkdir(parents=True, exist_ok=True)
        adapter_dir = out_path / "adapters"
        adapter_dir.mkdir(parents=True, exist_ok=True)
        mlx_data_dir, n_train, n_val = prepare_mlx_dataset_dir(
            records, out_path / "mlx_data", chat_template=chat_template
        )

        iters = max(1, epochs * math.ceil(n_train / batch_size))
        cmd, mlx_cfg = build_mlx_lora_command(
            python_exe=sys.executable,
            model_name=model_name,
            data_dir=mlx_data_dir,
            adapter_path=adapter_dir,
            iters=iters,
            batch_size=batch_size,
            learning_rate=learning_rate,
            max_seq_length=max_seq_length,
            lora_rank=lora_rank,
            lora_alpha=lora_alpha,
            train_on_responses_only=train_on_responses_only,
            grad_checkpoint=True,
        )
        (out_path / "mlx_lora_config.json").write_text(
            json.dumps(mlx_cfg, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

        policy = resolve_runtime_policy(AcceleratorBackend.MPS, has_mlx=True)
        option_warnings = list(hardware_warnings)
        if task_norm not in ("sft", "cpt"):
            option_warnings.append(
                f"MLX backend chạy SFT/LoRA trên Metal Unified Memory; tác vụ '{task_norm}' đã chuẩn hóa sang prompt/completion SFT."
            )

        job_tracker = TheoDoiThiNghiem(
            ten_thu_nghiem="evonet_studio",
            luu_tai=experiments_dir,
            su_dung_mlflow=False,
        )
        run_id = job_tracker.bat_dau(ten_chay=f"mlx_{task_norm}_{model_name.replace('/', '_')}")
        ds_hash = compute_dataset_hash(dataset_path, records)
        job_tracker.log_params(
            {
                "model_name": model_name,
                "task": task_norm,
                "training_backend": self.backend_id,
                "accelerator_backend": AcceleratorBackend.MPS.value,
                "iters": iters,
                "batch_size": batch_size,
                "learning_rate": learning_rate,
                "lora_rank": lora_rank,
                "lora_alpha": lora_alpha,
                "max_seq_length": max_seq_length,
                "mask_prompt": train_on_responses_only,
                "dataset_hash": ds_hash,
            }
        )

        hist_losses: List[float] = []
        proc: Optional[subprocess.Popen[str]] = None
        try:
            _log(f"🍎 [MLXBackend] Launching Apple Metal LoRA ({iters} iters, train={n_train}, val={n_val})...")
            proc = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                bufsize=1,
            )
            if proc.stdout is not None:
                for raw in proc.stdout:
                    line = raw.rstrip("\r\n")
                    if line:
                        _log(line)
                    m = _MLX_ITER_LOSS_RE.search(line)
                    if m:
                        step = int(m.group(1))
                        lv = float(m.group(2))
                        hist_losses.append(lv)
                        emit(
                            {
                                "type": "progress",
                                "progress": min(95.0, (step / float(max(1, iters))) * 100.0),
                                "metrics": {"last_step": step, "last_loss": round(lv, 5)},
                                "loss_point": {"step": step, "loss": round(lv, 5)},
                            }
                        )
                        job_tracker.log_metric("train_loss", lv, step=step)
                    if is_cancelled():
                        proc.terminate()
                        raise InterruptedError("MLX training cancelled by user.")
            rc = proc.wait(timeout=30)
            if rc != 0:
                raise RuntimeError(f"mlx_lm.lora exited with code {rc}")

            manifest = {
                "model_name": model_name,
                "backend": "evonet_studio.MLXBackend",
                "training_backend": self.backend_id,
                "accelerator_backend": AcceleratorBackend.MPS.value,
                "assigned_gpu_id": assigned_device_id,
                "device_isolation_env": active_isolation_env,
                "worker_pid": os.getpid(),
                "isolation_mode": isolation_mode,
                "runtime_policy": policy.to_dict(),
                "micro_core_mode": False,
                "requested_task": task_norm,
                "effective_task": "sft",
                "run_id": run_id,
                "output_dir": str(out_path),
                "adapter_path": str(adapter_dir),
                "dataset_path": dataset_path,
                "dataset_hash": ds_hash,
                "chat_template": chat_template,
                "train_on_responses_only": train_on_responses_only,
                "samples_trained": n_train,
                "iters": iters,
                "final_loss": hist_losses[-1] if hist_losses else None,
                "option_warnings": option_warnings,
            }
            (out_path / "training_manifest.json").write_text(
                json.dumps(manifest, ensure_ascii=False, indent=2, default=str),
                encoding="utf-8",
            )
            _log(f"✅ [MLXBackend] Apple Metal LoRA adapter saved to {adapter_dir}")
            return {
                "backend": "evonet_studio.MLXBackend",
                "training_backend": self.backend_id,
                "accelerator_backend": AcceleratorBackend.MPS.value,
                "assigned_gpu_id": assigned_device_id,
                "device_isolation_env": active_isolation_env,
                "worker_pid": os.getpid(),
                "isolation_mode": isolation_mode,
                "runtime_policy": policy.to_dict(),
                "micro_core_mode": False,
                "requested_task": task_norm,
                "effective_task": "sft",
                "run_id": run_id,
                "output_dir": str(out_path),
                "adapter_path": str(adapter_dir),
                "dataset_hash": ds_hash,
                "chat_template": chat_template,
                "train_on_responses_only": train_on_responses_only,
                "option_warnings": option_warnings,
                "training_result": {
                    "backend": "evonet_studio.MLXBackend",
                    "history": {"train_loss": hist_losses},
                    "iters": iters,
                },
            }
        finally:
            if proc is not None and proc.poll() is None:
                try:
                    proc.terminate()
                    proc.wait(timeout=3)
                except Exception:
                    proc.kill()
            job_tracker.ket_thuc()
