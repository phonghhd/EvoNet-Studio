"""Thread-safe asynchronous JobManager with per-job logs, metrics, and SSE streaming."""

from __future__ import annotations

import asyncio
import json
import os
import threading
import time
import traceback
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, AsyncIterator, Callable, Dict, Iterator, List, Optional, Tuple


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


class JobContext:
    """Handle passed into background job functions to report logs, metrics, and cancellation."""

    def __init__(self, manager: "JobManager", job_id: str) -> None:
        self._manager = manager
        self.job_id = job_id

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
    _TERMINAL_STATUSES = frozenset({"completed", "failed", "cancelled", "interrupted"})

    def __init__(
        self,
        max_jobs: int = 200,
        storage_path: Optional[Path] = None,
        max_concurrent_heavy_jobs: Optional[int] = None,
    ) -> None:
        self._jobs: Dict[str, JobRecord] = {}
        self._order: List[str] = []
        self._lock = threading.RLock()
        self._max_jobs = max(1, int(max_jobs))
        self._storage_path = Path(storage_path) if storage_path else None
        heavy_cap = max_concurrent_heavy_jobs
        if heavy_cap is None:
            try:
                heavy_cap = int(os.environ.get("EVONET_MAX_CONCURRENT_JOBS", "2"))
            except ValueError:
                heavy_cap = 2
        self._max_concurrent_heavy_jobs = max(1, int(heavy_cap))
        self._heavy_sem = threading.Semaphore(self._max_concurrent_heavy_jobs)
        self._load_persisted()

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

        def _runner() -> None:
            acquired = False
            if is_heavy:
                if not self._heavy_sem.acquire(blocking=False):
                    ctx.log(
                        f"Queued [{job_type}] waiting for available worker slot "
                        f"(limit={self._max_concurrent_heavy_jobs})..."
                    )
                    self._heavy_sem.acquire()
                acquired = True
            try:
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
        with self._lock:
            job = self._jobs.get(job_id)
            if job is None:
                return False
            job.cancel_requested = True
            if job.status == "pending":
                job.status = "cancelled"
                job.finished_at = time.time()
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
