"""Thread-safe asynchronous JobManager with per-job logs, metrics, and SSE streaming."""

from __future__ import annotations

import asyncio
import json
import os
import signal
import threading
import time
import traceback
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, AsyncIterator, Callable, Dict, Iterator, List, Optional, Tuple

from evonet_studio.core.hardware import (
    AcceleratorBackend,
    build_device_isolation_env,
    normalize_backend,
    visible_env_for_backend,
)


_SENSITIVE_JOB_KEYS = frozenset(
    {
        "sso",
        "access_token",
        "refresh_token",
        "id_token",
        "handoff_code",
        "password",
        "admin_password",
        "api_key",
        "client_secret",
        "bot_token",
        "webhook_secret",
        "portal_token",
        "hf_token",
        "cluster_token",
        "cluster_token_sha256",
        "secret_key",
        "signing_secret",
    }
)


def _strip_sensitive_fields(obj: Any) -> Any:
    """Recursively strip credentials/tokens before persisting jobs to disk or exposing across users."""
    if isinstance(obj, dict):
        return {
            k: _strip_sensitive_fields(v)
            for k, v in obj.items()
            if str(k).lower() not in _SENSITIVE_JOB_KEYS
        }
    if isinstance(obj, list):
        return [_strip_sensitive_fields(v) for v in obj]
    return obj


@dataclass
class JobRecord:
    """State snapshot for a background Studio task."""

    job_id: str
    job_type: str
    name: str
    status: str = "pending"  # pending | running | completed | failed | cancelled
    progress: float = 0.0
    created_at: float = field(default_factory=time.time)
    started_at: Optional[float] = None
    finished_at: Optional[float] = None
    params: Dict[str, Any] = field(default_factory=dict)
    metrics: Dict[str, Any] = field(default_factory=dict)
    loss_history: List[Dict[str, Any]] = field(default_factory=list)
    result: Optional[Any] = None
    error: Optional[str] = None
    logs: List[str] = field(default_factory=list)
    log_offset: int = 0
    cancel_requested: bool = False
    owner: Optional[str] = None

    def to_dict(self, include_logs: bool = True, sanitize_secrets: bool = True) -> Dict[str, Any]:
        params_out = _strip_sensitive_fields(self.params) if sanitize_secrets else self.params
        result_out = _strip_sensitive_fields(self.result) if sanitize_secrets else self.result
        payload: Dict[str, Any] = {
            "job_id": self.job_id,
            "job_type": self.job_type,
            "name": self.name,
            "status": self.status,
            "progress": round(float(self.progress), 2),
            "created_at": self.created_at,
            "started_at": self.started_at,
            "finished_at": self.finished_at,
            "elapsed_seconds": round(
                ((self.finished_at or time.time()) - self.started_at)
                if self.started_at
                else 0.0,
                2,
            ),
            "params": params_out,
            "metrics": self.metrics,
            "loss_history": self.loss_history,
            "result": result_out,
            "error": self.error,
            "log_count": self.log_offset + len(self.logs),
        }
        if self.owner:
            payload["owner"] = self.owner
        if include_logs:
            payload["logs"] = self.logs[-300:]
        return payload


class GPUScheduler:
    """
    Thread-safe Multi-Accelerator lane allocator separating Interactive Inference from Heavy Training jobs.

    Supports NVIDIA CUDA (`CUDA_VISIBLE_DEVICES`), AMD ROCm (`HIP_VISIBLE_DEVICES` / `ROCR_VISIBLE_DEVICES`),
    Intel XPU (`ZE_AFFINITY_MASK`), Google Cloud TPU (`TPU_VISIBLE_CHIPS` + `PJRT_DEVICE=TPU`),
    AWS Neuron (`NEURON_RT_VISIBLE_CORES`), and Apple Silicon MPS.

    - On servers with >= 2 devices (when EVONET_RESERVE_GPU0_FOR_INFERENCE != 'false'), Device 0 is
      reserved exclusively for Inference/vLLM/Chat while Devices 1..N-1 serve queued training jobs.
    - Respects explicit EVONET_TRAINING_GPUS (e.g. '1,2,3') for custom topologies.
    """

    def __init__(
        self,
        total_gpus: int = 0,
        *,
        reserve_inference_gpu0: Optional[bool] = None,
        training_gpus: Optional[List[int]] = None,
        backend: Any = AcceleratorBackend.CUDA,
    ) -> None:
        self._cond = threading.Condition()
        self._allocated: Dict[int, str] = {}
        self._backend: AcceleratorBackend = normalize_backend(backend)
        self.reconfigure(
            total_gpus=total_gpus,
            reserve_inference_gpu0=reserve_inference_gpu0,
            training_gpus=training_gpus,
            backend=backend,
        )

    def reconfigure(
        self,
        total_gpus: int = 0,
        *,
        reserve_inference_gpu0: Optional[bool] = None,
        training_gpus: Optional[List[int]] = None,
        backend: Optional[Any] = None,
    ) -> None:
        env_sim = os.environ.get("EVONET_SIMULATED_GPUS", "").strip()
        eff_total = max(0, int(total_gpus))
        if eff_total == 0 and env_sim.isdigit():
            eff_total = max(0, int(env_sim))

        if reserve_inference_gpu0 is None:
            env_res = os.environ.get("EVONET_RESERVE_GPU0_FOR_INFERENCE", "true").strip().lower()
            reserve_gpu0 = env_res not in ("0", "false", "no")
        else:
            reserve_gpu0 = bool(reserve_inference_gpu0)

        explicit_pool: Optional[List[int]] = None
        if training_gpus is not None:
            explicit_pool = sorted({int(g) for g in training_gpus if int(g) >= 0})
        else:
            env_pool = os.environ.get("EVONET_TRAINING_GPUS", "").strip()
            if env_pool:
                parsed: List[int] = []
                for tok in env_pool.split(","):
                    tok = tok.strip()
                    if tok.isdigit():
                        parsed.append(int(tok))
                if parsed:
                    explicit_pool = sorted(set(parsed))

        with self._cond:
            if backend is not None:
                self._backend = normalize_backend(backend)
            elif eff_total > 0 and self._backend == AcceleratorBackend.CPU:
                self._backend = AcceleratorBackend.CUDA
            self._total_gpus = eff_total
            if explicit_pool is not None:
                self._training_pool = explicit_pool
                max_idx = max(eff_total, (max(explicit_pool) + 1) if explicit_pool else 0)
                self._total_gpus = max_idx
                self._inference_reserved = [i for i in range(max_idx) if i not in explicit_pool]
            elif eff_total >= 2 and reserve_gpu0:
                self._inference_reserved = [0]
                self._training_pool = list(range(1, eff_total))
            elif eff_total >= 1:
                self._inference_reserved = []
                self._training_pool = list(range(eff_total))
            else:
                self._inference_reserved = []
                self._training_pool = []
            self._cond.notify_all()

    @property
    def backend(self) -> AcceleratorBackend:
        with self._cond:
            return self._backend

    @property
    def visible_env_var(self) -> str:
        with self._cond:
            return visible_env_for_backend(self._backend)

    def build_device_env(
        self,
        device_id: Optional[int],
        *,
        base_env: Optional[Dict[str, str]] = None,
    ) -> Dict[str, str]:
        """Return process-level isolation env variables binding a subprocess worker to `device_id`."""
        with self._cond:
            b = self._backend
        return build_device_isolation_env(b, device_id, base_env=base_env)

    @property
    def training_pool_size(self) -> int:
        with self._cond:
            return len(self._training_pool)

    def acquire(self, job_id: str, *, cancel_check: Optional[Callable[[], bool]] = None) -> Optional[int]:
        """Acquire an exclusive training accelerator index for `job_id` (returns None on CPU-only hosts)."""
        with self._cond:
            if not self._training_pool:
                return None
            while True:
                if cancel_check and cancel_check():
                    return None
                for gid in self._training_pool:
                    if gid not in self._allocated:
                        self._allocated[gid] = job_id
                        return gid
                self._cond.wait(timeout=0.25)

    def release(self, job_id: str) -> Optional[int]:
        """Release any accelerator currently assigned to `job_id`."""
        with self._cond:
            freed: Optional[int] = None
            for gid, owner_jid in list(self._allocated.items()):
                if owner_jid == job_id:
                    self._allocated.pop(gid, None)
                    freed = gid
            if freed is not None:
                self._cond.notify_all()
            return freed

    def status(self) -> Dict[str, Any]:
        with self._cond:
            free = [g for g in self._training_pool if g not in self._allocated]
            return {
                "total_gpus": self._total_gpus,
                "accelerator_backend": self._backend.value,
                "visible_env_var": visible_env_for_backend(self._backend),
                "inference_reserved_gpus": list(self._inference_reserved),
                "training_pool_gpus": list(self._training_pool),
                "allocated": {str(k): v for k, v in self._allocated.items()},
                "free_training_gpus": free,
                "lane_separation_active": bool(self._inference_reserved and self._training_pool),
            }


# Modern multi-vendor alias (preserves full backwards compatibility with `GPUScheduler`)
AcceleratorScheduler = GPUScheduler


class JobContext:
    """Handle passed into background job functions to report logs, metrics, accelerator isolation env, and cancellation."""

    def __init__(self, manager: "JobManager", job_id: str) -> None:
        self._manager = manager
        self.job_id = job_id
        self.assigned_gpu_id: Optional[int] = None
        self.assigned_accelerator_backend: str = AcceleratorBackend.CPU.value
        self.device_env: Dict[str, str] = {}

    def log(self, message: str) -> None:
        self._manager.append_log(self.job_id, message)

    def update(
        self,
        progress: Optional[float] = None,
        metrics: Optional[Dict[str, Any]] = None,
        loss_point: Optional[Dict[str, Any]] = None,
    ) -> None:
        self._manager.update_progress(
            self.job_id,
            progress=progress,
            metrics=metrics,
            loss_point=loss_point,
        )

    def register_subprocess(self, proc: Any) -> None:
        """Register an isolated worker subprocess so `cancel()` terminates its process group immediately."""
        self._manager.register_job_process(self.job_id, proc)

    def unregister_subprocess(self, proc: Any = None) -> None:
        self._manager.unregister_job_process(self.job_id, proc)

    @property
    def is_cancelled(self) -> bool:
        return self._manager.is_cancelled(self.job_id)


class JobManager:
    """Manages isolated background jobs across Training, Synthesis, Benchmark, Export, and Sync."""

    _HEAVY_JOB_TYPES = frozenset({
        "training",
        "remote_gpu",
        "merge",
        "merge_lora",
        "export_gguf",
        "export_gguf_matrix",
        "export_onnx",
        "benchmark",
        "cloud_backup",
        "cloud_restore",
    })
    _GPU_JOB_TYPES = frozenset({
        "training",
        "alignment",
        "eval",
        "benchmark",
        "merge",
        "merge_lora",
    })
    _TERMINAL_STATUSES = frozenset({"completed", "failed", "cancelled", "interrupted"})

    def __init__(
        self,
        max_jobs: int = 200,
        storage_path: Optional[Path] = None,
        max_concurrent_heavy_jobs: Optional[int] = None,
        gpu_scheduler: Optional[GPUScheduler] = None,
    ) -> None:
        self._jobs: Dict[str, JobRecord] = {}
        self._order: List[str] = []
        self._active_procs: Dict[str, Any] = {}
        self._lock = threading.RLock()
        self._max_jobs = max(1, int(max_jobs))
        self._storage_path = Path(storage_path) if storage_path else None
        self.gpu_scheduler = gpu_scheduler or GPUScheduler(total_gpus=0, backend=AcceleratorBackend.CPU)
        heavy_cap = max_concurrent_heavy_jobs
        if heavy_cap is None:
            try:
                heavy_cap = int(os.environ.get("EVONET_MAX_CONCURRENT_JOBS", "2"))
            except ValueError:
                heavy_cap = 2
        self._max_concurrent_heavy_jobs = max(1, int(heavy_cap))
        self._heavy_sem = threading.Semaphore(self._max_concurrent_heavy_jobs)
        self._load_persisted()

    def configure_gpu_scheduler(
        self,
        total_gpus: int,
        *,
        reserve_inference_gpu0: Optional[bool] = None,
        training_gpus: Optional[List[int]] = None,
        backend: Optional[Any] = None,
    ) -> Dict[str, Any]:
        self.gpu_scheduler.reconfigure(
            total_gpus=total_gpus,
            reserve_inference_gpu0=reserve_inference_gpu0,
            training_gpus=training_gpus,
            backend=backend,
        )
        return self.gpu_scheduler.status()

    @staticmethod
    def _terminate_process_group(proc: Any) -> None:
        """Terminate an isolated worker subprocess (and its entire process group on POSIX) to free VRAM/HBM immediately."""
        if proc is None:
            return
        try:
            if proc.poll() is not None:
                return
            if os.name != "nt" and hasattr(os, "killpg"):
                try:
                    os.killpg(os.getpgid(proc.pid), signal.SIGTERM)
                except Exception:
                    proc.terminate()
            else:
                proc.terminate()
            try:
                proc.wait(timeout=3.0)
            except Exception:
                if os.name != "nt" and hasattr(os, "killpg"):
                    try:
                        os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
                    except Exception:
                        proc.kill()
                else:
                    proc.kill()
        except Exception:
            pass

    def register_job_process(self, job_id: str, proc: Any) -> None:
        should_kill = False
        with self._lock:
            self._active_procs[job_id] = proc
            job = self._jobs.get(job_id)
            if job is not None and job.cancel_requested:
                should_kill = True
        if should_kill:
            self._terminate_process_group(proc)

    def unregister_job_process(self, job_id: str, proc: Any = None) -> None:
        with self._lock:
            existing = self._active_procs.get(job_id)
            if proc is None or existing is proc:
                self._active_procs.pop(job_id, None)

    def _load_persisted(self) -> None:
        if not self._storage_path or not self._storage_path.exists():
            return
        try:
            raw = json.loads(self._storage_path.read_text(encoding="utf-8"))
            items = raw if isinstance(raw, list) else []
            for item in items[-self._max_jobs :]:
                if not isinstance(item, dict) or not item.get("job_id"):
                    continue
                status = str(item.get("status", "completed"))
                if status in ("pending", "running"):
                    status = "interrupted"
                rec = JobRecord(
                    job_id=str(item["job_id"]),
                    job_type=str(item.get("job_type", "unknown")),
                    name=str(item.get("name", "")),
                    status=status,
                    progress=float(item.get("progress", 0.0)),
                    created_at=float(item.get("created_at", time.time())),
                    started_at=item.get("started_at"),
                    finished_at=item.get("finished_at"),
                    params=_strip_sensitive_fields(item.get("params") or {}),
                    metrics=item.get("metrics") or {},
                    loss_history=item.get("loss_history") or [],
                    result=_strip_sensitive_fields(item.get("result")),
                    error=item.get("error"),
                    logs=list(item.get("logs") or [])[-300:],
                    owner=item.get("owner"),
                )
                self._jobs[rec.job_id] = rec
                self._order.append(rec.job_id)
        except Exception:
            pass

    def _persist(self) -> None:
        if not self._storage_path:
            return
        try:
            with self._lock:
                snapshot = [
                    self._jobs[jid].to_dict(include_logs=True, sanitize_secrets=True)
                    for jid in self._order[-self._max_jobs :]
                    if jid in self._jobs
                ]
                self._storage_path.parent.mkdir(parents=True, exist_ok=True)
                tmp = self._storage_path.with_suffix(".tmp")
                tmp.write_text(json.dumps(snapshot, ensure_ascii=False, default=str), encoding="utf-8")
                try:
                    os.chmod(tmp, 0o600)
                except OSError:
                    pass
                tmp.replace(self._storage_path)
        except Exception:
            pass

    def submit(
        self,
        job_type: str,
        name: str,
        fn: Callable[[JobContext], Any],
        params: Optional[Dict[str, Any]] = None,
        owner: Optional[str] = None,
    ) -> JobRecord:
        job_id = f"{job_type}_{uuid.uuid4().hex[:10]}"
        record = JobRecord(
            job_id=job_id,
            job_type=job_type,
            name=name,
            status="pending",
            params=_strip_sensitive_fields(params or {}),
            owner=owner,
        )
        with self._lock:
            self._jobs[job_id] = record
            self._order.append(job_id)
            # Evict ONLY oldest terminal jobs from BOTH _order and _jobs (never orphan running jobs)
            if len(self._order) > self._max_jobs:
                evict_idx = 0
                while len(self._order) > self._max_jobs and evict_idx < len(self._order):
                    candidate = self._order[evict_idx]
                    cand_rec = self._jobs.get(candidate)
                    if cand_rec is None or cand_rec.status in self._TERMINAL_STATUSES:
                        self._order.pop(evict_idx)
                        self._jobs.pop(candidate, None)
                    else:
                        evict_idx += 1
        self._persist()

        ctx = JobContext(self, job_id)
        is_heavy = job_type in self._HEAVY_JOB_TYPES
        needs_gpu_lane = job_type in self._GPU_JOB_TYPES

        def _runner() -> None:
            acquired = False
            gpu_assigned: Optional[int] = None
            if is_heavy:
                if not self._heavy_sem.acquire(blocking=False):
                    ctx.log(
                        f"Queued [{job_type}] waiting for available worker slot "
                        f"(limit={self._max_concurrent_heavy_jobs})..."
                    )
                    self._heavy_sem.acquire()
                acquired = True
            try:
                if needs_gpu_lane and self.gpu_scheduler.training_pool_size > 0:
                    gpu_assigned = self.gpu_scheduler.acquire(
                        job_id,
                        cancel_check=lambda: self.is_cancelled(job_id),
                    )
                    if gpu_assigned is not None:
                        accel_backend = self.gpu_scheduler.backend.value
                        dev_env = self.gpu_scheduler.build_device_env(gpu_assigned)
                        ctx.assigned_gpu_id = gpu_assigned
                        ctx.assigned_accelerator_backend = accel_backend
                        ctx.device_env = dict(dev_env)
                        env_var = self.gpu_scheduler.visible_env_var or "EVONET_ASSIGNED_DEVICE_ID"
                        with self._lock:
                            record.params["assigned_gpu_id"] = gpu_assigned
                            record.params["assigned_accelerator_backend"] = accel_backend
                            record.params["device_isolation_env"] = dict(dev_env)
                            if "CUDA_VISIBLE_DEVICES" in dev_env:
                                record.params["cuda_visible_devices"] = dev_env["CUDA_VISIBLE_DEVICES"]
                        ctx.log(
                            f"Accelerator Scheduler assigned dedicated {accel_backend.upper()} device #{gpu_assigned} "
                            f"({env_var}={gpu_assigned})"
                        )
                else:
                    ctx.assigned_accelerator_backend = self.gpu_scheduler.backend.value
                    ctx.device_env = self.gpu_scheduler.build_device_env(None)
                with self._lock:
                    if record.cancel_requested:
                        record.status = "cancelled"
                        record.finished_at = time.time()
                        self._persist()
                        return
                    record.status = "running"
                    record.started_at = time.time()
                    ctx.log(f"Started job [{job_type}] {name}")
                    self._persist()
                try:
                    res = fn(ctx)
                    with self._lock:
                        if record.cancel_requested:
                            record.status = "cancelled"
                        else:
                            record.status = "completed"
                            record.progress = 100.0
                        record.result = res
                        record.finished_at = time.time()
                        ctx.log(f"Job finished with status: {record.status}")
                        self._persist()
                except InterruptedError as exc:
                    with self._lock:
                        record.status = "cancelled"
                        record.error = str(exc) or "Cancelled by user"
                        record.finished_at = time.time()
                        ctx.log(f"Job cancelled: {record.error}")
                        self._persist()
                except Exception as exc:
                    tb = traceback.format_exc()
                    with self._lock:
                        record.status = "cancelled" if record.cancel_requested else "failed"
                        record.error = str(exc)
                        record.finished_at = time.time()
                        ctx.log(f"ERROR: {exc}")
                        ctx.log(tb)
                        self._persist()
            finally:
                self.unregister_job_process(job_id)
                if gpu_assigned is not None:
                    self.gpu_scheduler.release(job_id)
                if acquired:
                    self._heavy_sem.release()

        thread = threading.Thread(target=_runner, name=f"job-{job_id}", daemon=True)
        thread.start()
        return record

    def append_log(self, job_id: str, message: str) -> None:
        ts = time.strftime("%H:%M:%S")
        line = f"[{ts}] {message}"
        with self._lock:
            job = self._jobs.get(job_id)
            if job is not None:
                job.logs.append(line)
                if len(job.logs) > 2000:
                    trim = len(job.logs) - 1500
                    job.logs = job.logs[trim:]
                    job.log_offset += trim

    def update_progress(
        self,
        job_id: str,
        progress: Optional[float] = None,
        metrics: Optional[Dict[str, Any]] = None,
        loss_point: Optional[Dict[str, Any]] = None,
    ) -> None:
        with self._lock:
            job = self._jobs.get(job_id)
            if job is None:
                return
            if progress is not None:
                job.progress = max(0.0, min(100.0, float(progress)))
            if metrics:
                job.metrics.update(metrics)
            if loss_point:
                job.loss_history.append(loss_point)

    def cancel(self, job_id: str) -> bool:
        proc_to_kill: Any = None
        with self._lock:
            job = self._jobs.get(job_id)
            if job is None:
                return False
            job.cancel_requested = True
            proc_to_kill = self._active_procs.get(job_id)
            if job.status == "pending":
                job.status = "cancelled"
                job.finished_at = time.time()
        if proc_to_kill is not None:
            threading.Thread(target=self._terminate_process_group, args=(proc_to_kill,), daemon=True).start()
        self._persist()
        return True

    def is_cancelled(self, job_id: str) -> bool:
        with self._lock:
            job = self._jobs.get(job_id)
            return bool(job and job.cancel_requested)

    def get(self, job_id: str) -> Optional[JobRecord]:
        with self._lock:
            return self._jobs.get(job_id)

    def list_jobs(
        self,
        job_type: Optional[str] = None,
        limit: int = 50,
        exclude_job_types: Optional[set] = None,
    ) -> List[Dict[str, Any]]:
        with self._lock:
            ids = list(reversed(self._order))
            out: List[Dict[str, Any]] = []
            for jid in ids:
                job = self._jobs.get(jid)
                if job is None:
                    continue
                if job_type and job.job_type != job_type:
                    continue
                if exclude_job_types and job.job_type in exclude_job_types:
                    continue
                out.append(job.to_dict(include_logs=False, sanitize_secrets=True))
                if len(out) >= limit:
                    break
            return out

    def has_running_job(self, job_type: Optional[str] = None) -> bool:
        with self._lock:
            for job in self._jobs.values():
                if job.status in ("pending", "running"):
                    if job_type is None or job.job_type == job_type:
                        return True
            return False

    def stream_events(self, job_id: str, poll_interval: float = 0.25) -> Iterator[Tuple[str, Dict[str, Any]]]:
        """Yield SSE `(event_name, payload)` frames until the job finishes."""
        last_log_seq = 0
        last_loss_idx = 0
        while True:
            with self._lock:
                job = self._jobs.get(job_id)
                if job is None:
                    yield ("error", {"error": f"Job '{job_id}' not found."})
                    return
                rel_idx = max(0, last_log_seq - job.log_offset)
                new_logs = job.logs[rel_idx:]
                last_log_seq = job.log_offset + len(job.logs)
                new_losses = job.loss_history[last_loss_idx:]
                last_loss_idx = len(job.loss_history)
                snapshot = job.to_dict(include_logs=False)

            if new_logs:
                yield ("log", {"job_id": job_id, "lines": new_logs})
            if new_losses:
                yield ("loss", {"job_id": job_id, "points": new_losses})
            yield ("status", snapshot)

            if snapshot["status"] in self._TERMINAL_STATUSES:
                yield ("done", snapshot)
                return
            time.sleep(poll_interval)

    async def astream_events(
        self, job_id: str, poll_interval: float = 0.25
    ) -> AsyncIterator[Tuple[str, Dict[str, Any]]]:
        """Async SSE generator (non-blocking asyncio.sleep; avoids FastAPI threadpool starvation)."""
        last_log_seq = 0
        last_loss_idx = 0
        while True:
            with self._lock:
                job = self._jobs.get(job_id)
                if job is None:
                    yield ("error", {"error": f"Job '{job_id}' not found."})
                    return
                rel_idx = max(0, last_log_seq - job.log_offset)
                new_logs = job.logs[rel_idx:]
                last_log_seq = job.log_offset + len(job.logs)
                new_losses = job.loss_history[last_loss_idx:]
                last_loss_idx = len(job.loss_history)
                snapshot = job.to_dict(include_logs=False)

            if new_logs:
                yield ("log", {"job_id": job_id, "lines": new_logs})
            if new_losses:
                yield ("loss", {"job_id": job_id, "points": new_losses})
            yield ("status", snapshot)

            if snapshot["status"] in self._TERMINAL_STATUSES:
                yield ("done", snapshot)
                return
            await asyncio.sleep(poll_interval)
