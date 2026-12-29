"""Standalone Distributed Compute Worker Daemon for Tier 3 HA Multi-Accelerator Clusters.

Activated on dedicated GPU/ROCm/XPU/TPU worker pods (`EVONET_WORKER_ROLE=compute_worker|gpu_training|tpu_training`).
Detects host hardware via HAL, publishes periodic heartbeats to `ClusterRuntime.queue` (Redis or SQLite),
claims matching training jobs, executes them in isolated `train_worker` subprocesses with vendor-specific
device isolation env vars, and stores results back to the shared queue.

Usage:
    EVONET_WORKER_ROLE=gpu_training python -m evonet_studio.workers.compute_worker [--once] [--poll-interval 2.0]
"""

from __future__ import annotations

import argparse
import json
import os
import signal
import socket
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

from evonet_studio.core.cluster_backends import build_cluster_runtime
from evonet_studio.core.hardware import (
    AcceleratorBackend,
    build_device_isolation_env,
    detect_accelerator_topology,
)
from evonet_studio.workers.train_worker import EVENT_PREFIX


class ComputeWorkerDaemon:
    """Polls `ClusterRuntime.queue` and executes claimed compute jobs in isolated subprocesses."""

    def __init__(
        self,
        *,
        queue: Any,
        worker_id: Optional[str] = None,
        role: Optional[str] = None,
        work_dir: Optional[Path] = None,
        poll_interval: float = 2.0,
        heartbeat_interval: float = 30.0,
        device_id: Optional[int] = None,
    ) -> None:
        self.queue = queue
        self.role = (role or os.environ.get("EVONET_WORKER_ROLE") or "compute_worker").strip().lower()
        self.topology = detect_accelerator_topology()
        host = socket.gethostname()
        self.worker_id = worker_id or f"{host}-{self.topology.primary_backend.value}-{os.getpid()}"
        self.work_dir = Path(work_dir or os.environ.get("EVONET_DATA_DIR", "data")).resolve()
        self.work_dir.mkdir(parents=True, exist_ok=True)
        self.poll_interval = max(0.1, float(poll_interval))
        self.heartbeat_interval = max(0.05, float(heartbeat_interval))
        self.device_id = device_id
        self._stop = False

    def supported_accelerators(self) -> List[str]:
        accels = [self.topology.primary_backend.value]
        if AcceleratorBackend.CPU.value not in accels:
            accels.append(AcceleratorBackend.CPU.value)
        return accels

    def send_heartbeat(self) -> Dict[str, Any]:
        return self.queue.heartbeat_worker(
            worker_id=self.worker_id,
            role=self.role,
            accelerator_backend=self.topology.primary_backend.value,
            device_count=self.topology.device_count,
            total_memory_gb=self.topology.total_memory_gb,
            meta={
                "hostname": socket.gethostname(),
                "pid": os.getpid(),
                "supported_accelerators": self.supported_accelerators(),
            },
        )

    def _assert_inside_workspace(self, candidate: Path, field_name: str) -> Path:
        """Defense-in-depth sandbox ensuring queued jobs cannot write outside the worker workspace."""
        workspace_root = (
            self.work_dir.parent if self.work_dir.name == "data" else self.work_dir
        ).resolve()
        resolved = candidate.resolve()
        try:
            resolved.relative_to(workspace_root)
        except ValueError as exc:
            raise PermissionError(
                f"Blocked out-of-workspace {field_name} '{resolved}' (must reside under '{workspace_root}')."
            ) from exc
        return resolved

    def _resolve_device_id(self, spec: Dict[str, Any]) -> Optional[int]:
        """Resolve multi-GPU device index from job spec, explicit worker device_id, EVONET_WORKER_DEVICE_ID, or topology."""
        if not self.topology.has_accelerator:
            return None
        available = [int(d.index) for d in (self.topology.devices or [])]
        candidates: List[Any] = [
            spec.get("device_id"),
            self.device_id,
            os.environ.get("EVONET_WORKER_DEVICE_ID"),
        ]
        for raw in candidates:
            if raw is None or str(raw).strip() == "":
                continue
            try:
                parsed = int(str(raw).strip())
            except ValueError:
                continue
            if parsed < 0:
                continue
            if available and parsed not in available:
                return available[parsed % len(available)]
            return parsed
        return available[0] if available else 0

    def _run_training_subprocess(self, job_id: str, spec: Dict[str, Any]) -> Dict[str, Any]:
        eff_spec = dict(spec)
        eff_spec.setdefault("accelerator_backend", self.topology.primary_backend.value)
        eff_spec["isolation_mode"] = "cluster_worker_subprocess"
        out_dir = self._assert_inside_workspace(
            Path(str(eff_spec.get("output_dir") or (self.work_dir / "outputs" / job_id))),
            "output_dir",
        )
        out_dir.mkdir(parents=True, exist_ok=True)
        eff_spec["output_dir"] = str(out_dir)
        exp_dir = self._assert_inside_workspace(
            Path(str(eff_spec.get("experiments_dir") or (self.work_dir / "experiments"))),
            "experiments_dir",
        )
        eff_spec["experiments_dir"] = str(exp_dir)

        spec_file = out_dir / f".cluster_spec_{job_id}.json"
        spec_file.write_text(json.dumps(eff_spec, ensure_ascii=False, indent=2), encoding="utf-8")

        dev_id: Optional[int] = self._resolve_device_id(eff_spec)
        iso_env = build_device_isolation_env(self.topology.primary_backend, dev_id)
        repo_root = str(Path(__file__).resolve().parents[2])
        worker_env = dict(os.environ)
        worker_env.update(iso_env)
        existing_pp = worker_env.get("PYTHONPATH", "")
        worker_env["PYTHONPATH"] = f"{repo_root}{os.pathsep}{existing_pp}" if existing_pp else repo_root
        worker_env["PYTHONUNBUFFERED"] = "1"

        final_result: Optional[Dict[str, Any]] = None
        worker_err: Optional[str] = None
        try:
            proc = subprocess.Popen(
                [sys.executable, "-m", "evonet_studio.workers.train_worker", "--spec", str(spec_file)],
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                bufsize=1,
                env=worker_env,
                start_new_session=(os.name != "nt"),
            )
            if proc.stdout is not None:
                for raw in proc.stdout:
                    line = raw.rstrip("\r\n")
                    if line.startswith(EVENT_PREFIX):
                        try:
                            ev = json.loads(line[len(EVENT_PREFIX) :])
                        except json.JSONDecodeError:
                            continue
                        if ev.get("type") == "result" and isinstance(ev.get("data"), dict):
                            final_result = ev["data"]
                        elif ev.get("type") in ("error", "cancelled"):
                            worker_err = str(ev.get("error") or "Worker failed")
            rc = proc.wait(timeout=30)
            if worker_err or rc != 0 or final_result is None:
                raise RuntimeError(worker_err or f"Cluster train_worker exited with code {rc}")
            final_result["cluster_worker_id"] = self.worker_id
            return final_result
        finally:
            try:
                spec_file.unlink(missing_ok=True)
            except OSError:
                pass

    def process_one(self) -> Optional[Dict[str, Any]]:
        """Send heartbeat, claim at most one compatible job, execute it, and update queue status."""
        self.send_heartbeat()
        claimed = self.queue.claim_next(
            worker_id=self.worker_id,
            supported_accelerators=self.supported_accelerators(),
        )
        if claimed is None:
            return None

        job_id = str(claimed["job_id"])
        spec = dict(claimed.get("spec") or {})
        hb_stop = threading.Event()

        def _hb_loop() -> None:
            while not hb_stop.wait(self.heartbeat_interval):
                try:
                    self.send_heartbeat()
                except Exception:
                    pass

        hb_thread = threading.Thread(
            target=_hb_loop,
            name=f"evonet-worker-hb-{job_id[:16]}",
            daemon=True,
        )
        hb_thread.start()
        try:
            res = self._run_training_subprocess(job_id, spec)
            self.queue.complete_job(job_id, res)
            return {"job_id": job_id, "status": "completed", "worker_id": self.worker_id, "result": res}
        except Exception as exc:
            self.queue.fail_job(job_id, str(exc))
            return {"job_id": job_id, "status": "failed", "worker_id": self.worker_id, "error": str(exc)}
        finally:
            hb_stop.set()
            hb_thread.join(timeout=2.0)

    def run_forever(self, *, once: bool = False) -> int:
        if once:
            out = self.process_one()
            if out:
                print(json.dumps(out, ensure_ascii=False, default=str), flush=True)
            return 0
        while not self._stop:
            out = self.process_one()
            if out is None:
                time.sleep(self.poll_interval)
        return 0

    def stop(self) -> None:
        self._stop = True


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="EvoNet-Studio Tier 3 Distributed Compute Worker Daemon")
    parser.add_argument("--data-dir", default=os.environ.get("EVONET_DATA_DIR", "data"))
    parser.add_argument("--poll-interval", type=float, default=2.0)
    parser.add_argument("--once", action="store_true", help="Claim and process at most one job then exit")
    args = parser.parse_args(argv)

    rt = build_cluster_runtime(Path(args.data_dir))
    daemon = ComputeWorkerDaemon(queue=rt.queue, work_dir=Path(args.data_dir), poll_interval=args.poll_interval)

    def _on_sig(_s: int, _f: Any) -> None:
        daemon.stop()

    for sig_name in ("SIGTERM", "SIGINT"):
        sig = getattr(signal, sig_name, None)
        if sig is not None:
            try:
                signal.signal(sig, _on_sig)
            except Exception:
                pass

    return daemon.run_forever(once=bool(args.once))


if __name__ == "__main__":
    raise SystemExit(main())
