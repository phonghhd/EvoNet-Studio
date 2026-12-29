"""Distributed Compute Job Queue for Tier 3 HA Multi-Accelerator Clusters (Redis + SQLite WAL fallback).

Allows stateless CPU API pods (`EVONET_WORKER_ROLE=api_only`) to enqueue heavy training/eval
jobs and have remote Compute Worker pods (`EVONET_WORKER_ROLE=compute_worker|gpu_training|tpu_training`)
on NVIDIA CUDA, AMD ROCm, Intel XPU, Apple Silicon, or Google Cloud TPU claim and execute them
with full process-level device isolation.
"""

from __future__ import annotations

import json
import sqlite3
import threading
import time
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence


def _now() -> float:
    return time.time()


def _normalize_target_accel(val: Optional[str]) -> str:
    raw = str(val or "any").strip().lower()
    aliases = {
        "": "any",
        "auto": "any",
        "any": "any",
        "nvidia": "cuda",
        "cuda": "cuda",
        "amd": "rocm",
        "rocm": "rocm",
        "apple": "mps",
        "mps": "mps",
        "intel": "xpu",
        "xpu": "xpu",
        "tpu": "tpu_xla",
        "tpu_xla": "tpu_xla",
        "neuron": "neuron",
        "cpu": "cpu",
    }
    return aliases.get(raw, "any")


class SQLiteComputeQueue:
    """Zero-config local/shared-volume SQLite WAL compute job queue (multi-process safe)."""

    backend_type = "sqlite_queue"

    def __init__(self, db_path: Path) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._init_db()

    def is_cluster_shared(self) -> bool:
        return False

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), timeout=15.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA busy_timeout=10000;")
        return conn

    def _init_db(self) -> None:
        with self._lock:
            conn = self._connect()
            try:
                conn.executescript(
                    """
                    CREATE TABLE IF NOT EXISTS compute_jobs (
                        job_id TEXT PRIMARY KEY,
                        job_type TEXT NOT NULL,
                        target_accelerator TEXT NOT NULL DEFAULT 'any',
                        status TEXT NOT NULL DEFAULT 'queued',
                        spec_json TEXT NOT NULL,
                        result_json TEXT,
                        error TEXT,
                        worker_id TEXT,
                        created_at REAL NOT NULL,
                        started_at REAL,
                        finished_at REAL
                    );
                    CREATE INDEX IF NOT EXISTS idx_compute_jobs_status_accel
                        ON compute_jobs (status, target_accelerator, created_at);
                    CREATE TABLE IF NOT EXISTS compute_workers (
                        worker_id TEXT PRIMARY KEY,
                        role TEXT NOT NULL,
                        accelerator_backend TEXT NOT NULL,
                        device_count INTEGER NOT NULL DEFAULT 0,
                        total_memory_gb REAL NOT NULL DEFAULT 0.0,
                        meta_json TEXT NOT NULL DEFAULT '{}',
                        last_heartbeat REAL NOT NULL
                    );
                    """
                )
                conn.commit()
            finally:
                conn.close()

    def enqueue(
        self,
        *,
        job_type: str,
        spec: Dict[str, Any],
        target_accelerator: str = "any",
        job_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        jid = str(job_id or f"cjob_{uuid.uuid4().hex[:12]}")
        target = _normalize_target_accel(target_accelerator)
        now = _now()
        with self._lock:
            conn = self._connect()
            try:
                conn.execute(
                    "INSERT INTO compute_jobs (job_id, job_type, target_accelerator, status, spec_json, created_at) "
                    "VALUES (?, ?, ?, 'queued', ?, ?)",
                    (jid, str(job_type), target, json.dumps(spec, ensure_ascii=False, default=str), now),
                )
                conn.commit()
            finally:
                conn.close()
        return {
            "job_id": jid,
            "job_type": str(job_type),
            "target_accelerator": target,
            "status": "queued",
            "created_at": now,
        }

    def claim_next(
        self,
        *,
        worker_id: str,
        supported_accelerators: Sequence[str],
    ) -> Optional[Dict[str, Any]]:
        """Atomically claim the oldest queued job compatible with `supported_accelerators`."""
        allowed = ["any"] + [_normalize_target_accel(a) for a in supported_accelerators]
        allowed_unique = list(dict.fromkeys(allowed))
        placeholders = ",".join("?" for _ in allowed_unique)
        now = _now()
        with self._lock:
            conn = self._connect()
            try:
                conn.execute("BEGIN IMMEDIATE")
                row = conn.execute(
                    f"SELECT * FROM compute_jobs WHERE status = 'queued' "
                    f"AND target_accelerator IN ({placeholders}) ORDER BY created_at ASC LIMIT 1",
                    allowed_unique,
                ).fetchone()
                if row is None:
                    conn.rollback()
                    return None
                jid = str(row["job_id"])
                conn.execute(
                    "UPDATE compute_jobs SET status = 'running', worker_id = ?, started_at = ? WHERE job_id = ?",
                    (str(worker_id), now, jid),
                )
                conn.commit()
                return {
                    "job_id": jid,
                    "job_type": str(row["job_type"]),
                    "target_accelerator": str(row["target_accelerator"]),
                    "status": "running",
                    "worker_id": str(worker_id),
                    "spec": json.loads(row["spec_json"]),
                    "created_at": float(row["created_at"]),
                    "started_at": now,
                }
            except Exception:
                conn.rollback()
                raise
            finally:
                conn.close()

    def complete_job(self, job_id: str, result: Dict[str, Any]) -> None:
        now = _now()
        with self._lock:
            conn = self._connect()
            try:
                conn.execute(
                    "UPDATE compute_jobs SET status = 'completed', result_json = ?, finished_at = ? WHERE job_id = ?",
                    (json.dumps(result, ensure_ascii=False, default=str), now, str(job_id)),
                )
                conn.commit()
            finally:
                conn.close()

    def fail_job(self, job_id: str, error: str) -> None:
        now = _now()
        with self._lock:
            conn = self._connect()
            try:
                conn.execute(
                    "UPDATE compute_jobs SET status = 'failed', error = ?, finished_at = ? WHERE job_id = ?",
                    (str(error)[:2000], now, str(job_id)),
                )
                conn.commit()
            finally:
                conn.close()

    def reclaim_stale_jobs(
        self,
        *,
        stale_after_sec: float = 300.0,
        worker_stale_sec: Optional[float] = None,
    ) -> int:
        """Requeue zombie 'running' jobs whose worker died or exceeded stale_after_sec without completing."""
        now = _now()
        cutoff = now - max(1.0, float(stale_after_sec))
        with self._lock:
            conn = self._connect()
            try:
                conn.execute("BEGIN IMMEDIATE")
                if worker_stale_sec is not None:
                    hb_cutoff = now - max(5.0, float(worker_stale_sec))
                    cur = conn.execute(
                        "UPDATE compute_jobs SET status = 'queued', worker_id = NULL, started_at = NULL "
                        "WHERE status = 'running' AND started_at IS NOT NULL AND started_at <= ? "
                        "AND (worker_id IS NULL OR worker_id NOT IN ("
                        "  SELECT worker_id FROM compute_workers WHERE last_heartbeat >= ?"
                        "))",
                        (cutoff, hb_cutoff),
                    )
                else:
                    cur = conn.execute(
                        "UPDATE compute_jobs SET status = 'queued', worker_id = NULL, started_at = NULL "
                        "WHERE status = 'running' AND started_at IS NOT NULL AND started_at <= ?",
                        (cutoff,),
                    )
                reclaimed = int(cur.rowcount or 0)
                conn.commit()
                return reclaimed
            except Exception:
                conn.rollback()
                raise
            finally:
                conn.close()

    def get_job(self, job_id: str) -> Optional[Dict[str, Any]]:
        with self._lock:
            conn = self._connect()
            try:
                row = conn.execute("SELECT * FROM compute_jobs WHERE job_id = ?", (str(job_id),)).fetchone()
                if row is None:
                    return None
                return {
                    "job_id": str(row["job_id"]),
                    "job_type": str(row["job_type"]),
                    "target_accelerator": str(row["target_accelerator"]),
                    "status": str(row["status"]),
                    "worker_id": row["worker_id"],
                    "spec": json.loads(row["spec_json"]) if row["spec_json"] else {},
                    "result": json.loads(row["result_json"]) if row["result_json"] else None,
                    "error": row["error"],
                    "created_at": row["created_at"],
                    "started_at": row["started_at"],
                    "finished_at": row["finished_at"],
                }
            finally:
                conn.close()

    def list_jobs(self, limit: int = 50) -> List[Dict[str, Any]]:
        with self._lock:
            conn = self._connect()
            try:
                rows = conn.execute(
                    "SELECT * FROM compute_jobs ORDER BY created_at DESC LIMIT ?",
                    (max(1, min(200, int(limit))),),
                ).fetchall()
                return [
                    {
                        "job_id": str(r["job_id"]),
                        "job_type": str(r["job_type"]),
                        "target_accelerator": str(r["target_accelerator"]),
                        "status": str(r["status"]),
                        "worker_id": r["worker_id"],
                        "error": r["error"],
                        "created_at": r["created_at"],
                        "started_at": r["started_at"],
                        "finished_at": r["finished_at"],
                    }
                    for r in rows
                ]
            finally:
                conn.close()

    def heartbeat_worker(
        self,
        *,
        worker_id: str,
        role: str,
        accelerator_backend: str,
        device_count: int = 0,
        total_memory_gb: float = 0.0,
        meta: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        now = _now()
        payload = {
            "worker_id": str(worker_id),
            "role": str(role),
            "accelerator_backend": _normalize_target_accel(accelerator_backend),
            "device_count": int(device_count),
            "total_memory_gb": round(float(total_memory_gb), 2),
            "meta": dict(meta or {}),
            "last_heartbeat": now,
        }
        with self._lock:
            conn = self._connect()
            try:
                conn.execute(
                    "INSERT INTO compute_workers (worker_id, role, accelerator_backend, device_count, total_memory_gb, meta_json, last_heartbeat) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?) "
                    "ON CONFLICT(worker_id) DO UPDATE SET role=excluded.role, accelerator_backend=excluded.accelerator_backend, "
                    "device_count=excluded.device_count, total_memory_gb=excluded.total_memory_gb, "
                    "meta_json=excluded.meta_json, last_heartbeat=excluded.last_heartbeat",
                    (
                        payload["worker_id"],
                        payload["role"],
                        payload["accelerator_backend"],
                        payload["device_count"],
                        payload["total_memory_gb"],
                        json.dumps(payload["meta"], ensure_ascii=False, default=str),
                        now,
                    ),
                )
                conn.commit()
            finally:
                conn.close()
        return payload

    def list_workers(self, *, active_within_sec: float = 120.0) -> List[Dict[str, Any]]:
        cutoff = _now() - max(5.0, float(active_within_sec))
        with self._lock:
            conn = self._connect()
            try:
                rows = conn.execute(
                    "SELECT * FROM compute_workers WHERE last_heartbeat >= ? ORDER BY last_heartbeat DESC",
                    (cutoff,),
                ).fetchall()
                return [
                    {
                        "worker_id": str(r["worker_id"]),
                        "role": str(r["role"]),
                        "accelerator_backend": str(r["accelerator_backend"]),
                        "device_count": int(r["device_count"]),
                        "total_memory_gb": float(r["total_memory_gb"]),
                        "meta": json.loads(r["meta_json"]) if r["meta_json"] else {},
                        "last_heartbeat": float(r["last_heartbeat"]),
                    }
                    for r in rows
                ]
            finally:
                conn.close()

    def status(self) -> Dict[str, Any]:
        with self._lock:
            conn = self._connect()
            try:
                queued = int(conn.execute("SELECT COUNT(*) FROM compute_jobs WHERE status='queued'").fetchone()[0])
                running = int(conn.execute("SELECT COUNT(*) FROM compute_jobs WHERE status='running'").fetchone()[0])
            finally:
                conn.close()
        workers = self.list_workers()
        return {
            "backend": self.backend_type,
            "shared_multi_pod": False,
            "queued_jobs": queued,
            "running_jobs": running,
            "active_workers": len(workers),
        }


class RedisComputeQueue:
    """Multi-Pod Redis Distributed Compute Queue (`EVONET_REDIS_URL`) for Tier 3 HA clusters."""

    backend_type = "redis_queue"

    def __init__(self, redis_url: str, *, client: Optional[Any] = None, key_prefix: str = "evonet:compute:") -> None:
        self.redis_url = str(redis_url or "").strip()
        self.key_prefix = key_prefix
        self._client = client

    def is_cluster_shared(self) -> bool:
        return True

    def _get_client(self) -> Any:
        if self._client is not None:
            return self._client
        try:
            import redis  # type: ignore

            self._client = redis.Redis.from_url(self.redis_url, decode_responses=True, socket_timeout=5.0)
            return self._client
        except ImportError as exc:
            raise RuntimeError(
                "Redis compute queue requires 'redis'. Install with: pip install 'redis>=5.0.0'"
            ) from exc

    def _qkey(self, accel: str) -> str:
        return f"{self.key_prefix}q:{accel}"

    def _pkey(self) -> str:
        return f"{self.key_prefix}processing"

    def _jkey(self, job_id: str) -> str:
        return f"{self.key_prefix}job:{job_id}"

    def _wkey(self, worker_id: str) -> str:
        return f"{self.key_prefix}worker:{worker_id}"

    def enqueue(
        self,
        *,
        job_type: str,
        spec: Dict[str, Any],
        target_accelerator: str = "any",
        job_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        cli = self._get_client()
        jid = str(job_id or f"cjob_{uuid.uuid4().hex[:12]}")
        target = _normalize_target_accel(target_accelerator)
        now = _now()
        doc = {
            "job_id": jid,
            "job_type": str(job_type),
            "target_accelerator": target,
            "status": "queued",
            "spec": spec,
            "result": None,
            "error": None,
            "worker_id": None,
            "created_at": now,
            "started_at": None,
            "finished_at": None,
        }
        cli.set(self._jkey(jid), json.dumps(doc, ensure_ascii=False, default=str), ex=86400 * 7)
        cli.rpush(self._qkey(target), jid)
        if hasattr(cli, "sadd"):
            cli.sadd(f"{self.key_prefix}index", jid)
        return {
            "job_id": jid,
            "job_type": str(job_type),
            "target_accelerator": target,
            "status": "queued",
            "created_at": now,
        }

    def claim_next(
        self,
        *,
        worker_id: str,
        supported_accelerators: Sequence[str],
    ) -> Optional[Dict[str, Any]]:
        cli = self._get_client()
        lanes = [_normalize_target_accel(a) for a in supported_accelerators] + ["any"]
        proc_key = self._pkey()
        for lane in dict.fromkeys(lanes):
            qkey = self._qkey(lane)
            if hasattr(cli, "lmove"):
                jid = cli.lmove(qkey, proc_key, "LEFT", "RIGHT")
            elif hasattr(cli, "rpoplpush"):
                jid = cli.rpoplpush(qkey, proc_key)
            else:
                jid = cli.lpop(qkey)
            if not jid:
                continue
            if isinstance(jid, bytes):
                jid = jid.decode("utf-8", errors="ignore")
            raw = cli.get(self._jkey(str(jid)))
            if not raw:
                if hasattr(cli, "lrem"):
                    cli.lrem(proc_key, 0, str(jid))
                continue
            if isinstance(raw, bytes):
                raw = raw.decode("utf-8", errors="ignore")
            doc = json.loads(raw)
            doc["status"] = "running"
            doc["worker_id"] = str(worker_id)
            doc["started_at"] = _now()
            cli.set(self._jkey(str(jid)), json.dumps(doc, ensure_ascii=False, default=str), ex=86400 * 7)
            return doc
        return None

    def complete_job(self, job_id: str, result: Dict[str, Any]) -> None:
        cli = self._get_client()
        raw = cli.get(self._jkey(job_id))
        doc = json.loads(raw) if raw else {"job_id": job_id}
        doc["status"] = "completed"
        doc["result"] = result
        doc["finished_at"] = _now()
        cli.set(self._jkey(job_id), json.dumps(doc, ensure_ascii=False, default=str), ex=86400 * 7)
        if hasattr(cli, "lrem"):
            cli.lrem(self._pkey(), 0, str(job_id))

    def fail_job(self, job_id: str, error: str) -> None:
        cli = self._get_client()
        raw = cli.get(self._jkey(job_id))
        doc = json.loads(raw) if raw else {"job_id": job_id}
        doc["status"] = "failed"
        doc["error"] = str(error)[:2000]
        doc["finished_at"] = _now()
        cli.set(self._jkey(job_id), json.dumps(doc, ensure_ascii=False, default=str), ex=86400 * 7)
        if hasattr(cli, "lrem"):
            cli.lrem(self._pkey(), 0, str(job_id))

    def reclaim_stale_jobs(
        self,
        *,
        stale_after_sec: float = 300.0,
        worker_stale_sec: Optional[float] = None,
    ) -> int:
        """Requeue zombie jobs stuck in the Redis processing list after worker crash."""
        cli = self._get_client()
        if not hasattr(cli, "lrange"):
            return 0
        now = _now()
        cutoff = now - max(1.0, float(stale_after_sec))
        proc_key = self._pkey()
        active_workers = (
            {str(w.get("worker_id")) for w in self.list_workers(active_within_sec=float(worker_stale_sec))}
            if worker_stale_sec is not None
            else set()
        )
        reclaimed = 0
        for raw_jid in list(cli.lrange(proc_key, 0, -1) or []):
            jid = raw_jid.decode("utf-8", errors="ignore") if isinstance(raw_jid, bytes) else str(raw_jid)
            raw = cli.get(self._jkey(jid))
            if not raw:
                if hasattr(cli, "lrem"):
                    cli.lrem(proc_key, 0, jid)
                continue
            if isinstance(raw, bytes):
                raw = raw.decode("utf-8", errors="ignore")
            doc = json.loads(raw)
            if doc.get("status") != "running":
                if hasattr(cli, "lrem"):
                    cli.lrem(proc_key, 0, jid)
                continue
            started_at = float(doc.get("started_at") or 0.0)
            if started_at > cutoff:
                continue
            if worker_stale_sec is not None and str(doc.get("worker_id") or "") in active_workers:
                continue
            doc["status"] = "queued"
            doc["worker_id"] = None
            doc["started_at"] = None
            target = _normalize_target_accel(doc.get("target_accelerator"))
            cli.set(self._jkey(jid), json.dumps(doc, ensure_ascii=False, default=str), ex=86400 * 7)
            if hasattr(cli, "lrem"):
                cli.lrem(proc_key, 0, jid)
            cli.rpush(self._qkey(target), jid)
            reclaimed += 1
        return reclaimed

    def get_job(self, job_id: str) -> Optional[Dict[str, Any]]:
        cli = self._get_client()
        raw = cli.get(self._jkey(job_id))
        if not raw:
            return None
        if isinstance(raw, bytes):
            raw = raw.decode("utf-8", errors="ignore")
        return json.loads(raw)

    def heartbeat_worker(
        self,
        *,
        worker_id: str,
        role: str,
        accelerator_backend: str,
        device_count: int = 0,
        total_memory_gb: float = 0.0,
        meta: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        cli = self._get_client()
        payload = {
            "worker_id": str(worker_id),
            "role": str(role),
            "accelerator_backend": _normalize_target_accel(accelerator_backend),
            "device_count": int(device_count),
            "total_memory_gb": round(float(total_memory_gb), 2),
            "meta": dict(meta or {}),
            "last_heartbeat": _now(),
        }
        cli.set(self._wkey(worker_id), json.dumps(payload, ensure_ascii=False, default=str), ex=180)
        if hasattr(cli, "sadd"):
            cli.sadd(f"{self.key_prefix}workers", str(worker_id))
        return payload

    def list_workers(self, *, active_within_sec: float = 120.0) -> List[Dict[str, Any]]:
        cli = self._get_client()
        cutoff = _now() - max(5.0, float(active_within_sec))
        out: List[Dict[str, Any]] = []
        wids = list(cli.smembers(f"{self.key_prefix}workers")) if hasattr(cli, "smembers") else []
        for wid in wids:
            if isinstance(wid, bytes):
                wid = wid.decode("utf-8", errors="ignore")
            raw = cli.get(self._wkey(str(wid)))
            if not raw:
                continue
            if isinstance(raw, bytes):
                raw = raw.decode("utf-8", errors="ignore")
            info = json.loads(raw)
            if float(info.get("last_heartbeat", 0.0)) >= cutoff:
                out.append(info)
        return out

    def status(self) -> Dict[str, Any]:
        return {
            "backend": self.backend_type,
            "shared_multi_pod": True,
            "active_workers": len(self.list_workers()) if self._client is not None else 0,
        }
