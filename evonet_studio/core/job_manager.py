"""Thread-safe asynchronous JobManager with per-job logs, metrics, and SSE streaming."""

from __future__ import annotations

import threading
import time
import traceback
import uuid
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, Iterator, List, Optional, Tuple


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
    cancel_requested: bool = False

    def to_dict(self, include_logs: bool = True) -> Dict[str, Any]:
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
            "params": self.params,
            "metrics": self.metrics,
            "loss_history": self.loss_history,
            "result": self.result,
            "error": self.error,
            "log_count": len(self.logs),
        }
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

    def __init__(self, max_jobs: int = 200) -> None:
        self._jobs: Dict[str, JobRecord] = {}
        self._order: List[str] = []
        self._lock = threading.RLock()
        self._max_jobs = max_jobs

    def submit(
        self,
        job_type: str,
        name: str,
        fn: Callable[[JobContext], Any],
        params: Optional[Dict[str, Any]] = None,
    ) -> JobRecord:
        job_id = f"{job_type}_{uuid.uuid4().hex[:10]}"
        record = JobRecord(
            job_id=job_id,
            job_type=job_type,
            name=name,
            status="pending",
            params=params or {},
        )
        with self._lock:
            self._jobs[job_id] = record
            self._order.append(job_id)
            while len(self._order) > self._max_jobs:
                oldest = self._order.pop(0)
                if oldest in self._jobs and self._jobs[oldest].status in ("completed", "failed", "cancelled"):
                    del self._jobs[oldest]

        ctx = JobContext(self, job_id)

        def _runner() -> None:
            with self._lock:
                record.status = "running"
                record.started_at = time.time()
            ctx.log(f"Started job [{job_type}] {name}")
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
            except Exception as exc:
                tb = traceback.format_exc()
                with self._lock:
                    record.status = "failed"
                    record.error = str(exc)
                    record.finished_at = time.time()
                ctx.log(f"ERROR: {exc}")
                ctx.log(tb)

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
                    job.logs = job.logs[-1500:]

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
            return True

    def is_cancelled(self, job_id: str) -> bool:
        with self._lock:
            job = self._jobs.get(job_id)
            return bool(job and job.cancel_requested)

    def get(self, job_id: str) -> Optional[JobRecord]:
        with self._lock:
            return self._jobs.get(job_id)

    def list_jobs(self, job_type: Optional[str] = None, limit: int = 50) -> List[Dict[str, Any]]:
        with self._lock:
            ids = list(reversed(self._order))
            out: List[Dict[str, Any]] = []
            for jid in ids:
                job = self._jobs.get(jid)
                if job is None:
                    continue
                if job_type and job.job_type != job_type:
                    continue
                out.append(job.to_dict(include_logs=False))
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
        last_log_idx = 0
        last_loss_idx = 0
        while True:
            with self._lock:
                job = self._jobs.get(job_id)
                if job is None:
                    yield ("error", {"error": f"Job '{job_id}' not found."})
                    return
                new_logs = job.logs[last_log_idx:]
                last_log_idx = len(job.logs)
                new_losses = job.loss_history[last_loss_idx:]
                last_loss_idx = len(job.loss_history)
                snapshot = job.to_dict(include_logs=False)

            if new_logs:
                yield ("log", {"job_id": job_id, "lines": new_logs})
            if new_losses:
                yield ("loss", {"job_id": job_id, "points": new_losses})
            yield ("status", snapshot)

            if snapshot["status"] in ("completed", "failed", "cancelled"):
                yield ("done", snapshot)
                return
            time.sleep(poll_interval)
