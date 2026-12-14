"""Runnable Multi-Node / Multi-Accelerator Distributed Training CLI for EvoNet-Studio.

Replaces the previously non-existent `vietnamese_ai.training.distributed_cli` target
referenced by `DistributedTrainingLauncher` (`torchrun`, `deepspeed`, `accelerate`,
Kubernetes `PyTorchJob`, and Google Cloud TPU `JobSet`).

Usage:
    python -m evonet_studio.workers.distributed_cli \
        --model Qwen/Qwen3-8B \
        --dataset data/datalake/train.jsonl \
        --output-dir outputs/distributed_run \
        [--deepspeed ds_zero3_config.json] \
        [--backend auto|cuda|rocm|xpu|tpu_xla|cpu] \
        [--dry-run]
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

from evonet_studio.core.hardware import (
    AcceleratorBackend,
    detect_accelerator_topology,
    normalize_backend,
    resolve_runtime_policy,
)
from evonet_studio.workers.train_worker import execute_training_spec


def resolve_distributed_context(
    *,
    requested_backend: str = "auto",
    env: Optional[Dict[str, str]] = None,
) -> Dict[str, Any]:
    """Inspect standard torchrun / DeepSpeed / Accelerate / Google TPU PJRT distributed env vars."""
    e = os.environ if env is None else env
    if (requested_backend or "auto").strip().lower() == "auto":
        topo = detect_accelerator_topology(env=e)
        backend = topo.primary_backend
    else:
        backend = normalize_backend(requested_backend)

    # Determine rank / world_size across torchrun, DeepSpeed, and Google TPU PJRT
    rank = int(e.get("RANK", e.get("TPU_WORKER_ID", "0")) or "0")
    local_rank = int(e.get("LOCAL_RANK", "0") or "0")
    world_size = int(e.get("WORLD_SIZE", "1") or "1")
    master_addr = str(e.get("MASTER_ADDR", "127.0.0.1") or "127.0.0.1")
    master_port = int(e.get("MASTER_PORT", "29500") or "29500")

    collective_map = {
        AcceleratorBackend.CUDA: "nccl",
        AcceleratorBackend.ROCM: "nccl",  # RCCL via PyTorch NCCL namespace on ROCm
        AcceleratorBackend.XPU: "ccl",
        AcceleratorBackend.TPU_XLA: "xla_pjrt",
        AcceleratorBackend.NEURON: "xla_pjrt",
        AcceleratorBackend.MPS: "gloo",
        AcceleratorBackend.CPU: "gloo",
    }
    collective = collective_map.get(backend, "gloo")
    policy = resolve_runtime_policy(backend)

    return {
        "backend": backend.value,
        "collective": collective,
        "rank": rank,
        "local_rank": local_rank,
        "world_size": world_size,
        "master_addr": master_addr,
        "master_port": master_port,
        "pjrt_device": e.get("PJRT_DEVICE", ""),
        "tpu_process_bounds": e.get("TPU_PROCESS_BOUNDS", ""),
        "runtime_policy": policy.to_dict(),
    }


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="EvoNet-Studio Distributed Multi-Accelerator Training CLI (CUDA / ROCm / XPU / TPU / CPU)"
    )
    parser.add_argument("--model", required=True, help="Base model ID or local checkpoint path")
    parser.add_argument("--dataset", default="", help="Training dataset path (.jsonl/.json/.txt)")
    parser.add_argument("--output-dir", default="outputs/evonet_distributed_model", help="Output checkpoint directory")
    parser.add_argument("--task", default="sft", help="Training task (sft, dpo, simpo, cdpo, grpo, safeloop)")
    parser.add_argument("--epochs", type=int, default=3)
    parser.add_argument("--batch-size", type=int, default=2)
    parser.add_argument("--lr", type=float, default=2e-4)
    parser.add_argument("--lora-rank", type=int, default=16)
    parser.add_argument("--lora-alpha", type=float, default=16.0)
    parser.add_argument("--max-seq-length", type=int, default=2048)
    parser.add_argument("--deepspeed", default="", help="Optional DeepSpeed ZeRO config JSON path")
    parser.add_argument("--backend", default="auto", help="Accelerator backend (auto|cuda|rocm|mps|xpu|tpu_xla|cpu)")
    parser.add_argument("--tpu-spmd", action="store_true", help="Enable PyTorch/XLA SPMD 2D mesh sharding on Cloud TPU")
    parser.add_argument("--tpu-fsdp", action="store_true", help="Enable PyTorch/XLA FSDP wrapping on Cloud TPU")
    parser.add_argument("--tpu-model-parallel", type=int, default=1, help="TPU SPMD model-parallel axis size")
    parser.add_argument("--offline", action="store_true", help="Run in offline/Micro-Core mode")
    parser.add_argument("--dry-run", action="store_true", help="Resolve distributed runtime plan and exit without training")
    args = parser.parse_args(argv)

    dist_ctx = resolve_distributed_context(requested_backend=args.backend)
    dist_ctx["tpu_spmd"] = bool(args.tpu_spmd)
    dist_ctx["tpu_fsdp"] = bool(args.tpu_fsdp)
    dist_ctx["tpu_model_parallel"] = max(1, int(args.tpu_model_parallel))
    out_dir = Path(args.output_dir)

    summary = {
        "status": "dry_run" if args.dry_run else "starting",
        "cli_module": "evonet_studio.workers.distributed_cli",
        "model": args.model,
        "dataset": args.dataset,
        "output_dir": str(out_dir),
        "task": args.task,
        "deepspeed_config": args.deepspeed or None,
        "distributed": dist_ctx,
    }

    if args.dry_run:
        print(json.dumps(summary, ensure_ascii=False, indent=2))
        return 0

    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "distributed_runtime.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    spec = {
        "model_name": args.model,
        "dataset_path": args.dataset,
        "task": args.task,
        "epochs": args.epochs,
        "batch_size": args.batch_size,
        "learning_rate": args.lr,
        "lora_rank": args.lora_rank,
        "lora_alpha": args.lora_alpha,
        "max_seq_length": args.max_seq_length,
        "output_dir": str(out_dir),
        "use_offline": bool(args.offline),
        "is_distributed": bool(args.deepspeed),
        "accelerator_backend": dist_ctx["backend"],
        "assigned_gpu_id": dist_ctx["local_rank"],
        "tpu_spmd": bool(args.tpu_spmd),
        "tpu_fsdp": bool(args.tpu_fsdp),
        "tpu_model_parallel": max(1, int(args.tpu_model_parallel)),
        "isolation_mode": "distributed_cli",
    }

    def _printer(ev: Dict[str, Any]) -> None:
        if ev.get("type") == "log":
            print(f"[rank {dist_ctx['rank']}/{dist_ctx['world_size']}] {ev.get('message', '')}", flush=True)

    # Multi-chip Google Cloud TPU PJRT launch when torch_xla.launch is available
    if dist_ctx["backend"] == AcceleratorBackend.TPU_XLA.value and not args.offline:
        os.environ.setdefault("PJRT_DEVICE", "TPU")
        os.environ.setdefault("XLA_USE_BF16", "1")
        try:
            import torch_xla  # type: ignore

            launch_fn = getattr(torch_xla, "launch", None)
            if callable(launch_fn) and not args.tpu_spmd:
                holder: Dict[str, Any] = {}

                def _pjrt_entry(_index: int) -> None:
                    res_local = execute_training_spec(spec, emit=_printer)
                    if _index == 0:
                        holder["result"] = res_local

                launch_fn(_pjrt_entry, args=())
                result = holder.get("result", {"status": "completed"})
                print(json.dumps({"status": "completed", "distributed": dist_ctx, "result": result}, ensure_ascii=False, default=str))
                return 0
        except ImportError:
            pass

    result = execute_training_spec(spec, emit=_printer)
    print(json.dumps({"status": "completed", "distributed": dist_ctx, "result": result}, ensure_ascii=False, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
