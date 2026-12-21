"""Tier 3 Enterprise Cluster Backends: Dual-Mode State (SQLite / PostgreSQL), Coordination (Memory / Redis), Storage (Local / S3-MinIO), Vector (VAIDB / Qdrant / pgvector), and Multi-Node Distributed Training."""

from __future__ import annotations

import datetime
import hashlib
import hmac
import json
import math
import os
import re
import threading
import time
import uuid
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple


_SAFE_ID_RE = re.compile(r"^[A-Za-z0-9._:/-]{1,160}$")
_SAFE_HOST_RE = re.compile(r"^[A-Za-z0-9._-]{1,128}$")

# ---------------------------------------------------------------------------
# 1. PostgreSQL HA State Schema & StateBackend Abstraction
# ---------------------------------------------------------------------------
POSTGRES_SCHEMA_SQL: Tuple[str, ...] = (
    """
    CREATE TABLE IF NOT EXISTS evonet_api_keys (
        key_hash TEXT PRIMARY KEY,
        key_prefix TEXT NOT NULL,
        department TEXT NOT NULL DEFAULT 'General',
        tenant_id TEXT,
        quota BIGINT NOT NULL DEFAULT 1000000,
        used BIGINT NOT NULL DEFAULT 0,
        active SMALLINT NOT NULL DEFAULT 1,
        expires_at TIMESTAMPTZ,
        created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
        updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
    )
    """.strip(),
    """
    CREATE TABLE IF NOT EXISTS evonet_usage_events (
        id BIGSERIAL PRIMARY KEY,
        ts DOUBLE PRECISION NOT NULL,
        key_hash TEXT NOT NULL,
        department TEXT NOT NULL DEFAULT 'General',
        model TEXT NOT NULL,
        tenant_id TEXT,
        prompt_tokens INTEGER NOT NULL DEFAULT 0,
        completion_tokens INTEGER NOT NULL DEFAULT 0,
        total_tokens INTEGER NOT NULL DEFAULT 0,
        latency_ms DOUBLE PRECISION NOT NULL DEFAULT 0,
        pii_detected SMALLINT NOT NULL DEFAULT 0,
        dlp_action TEXT NOT NULL DEFAULT 'allow',
        status_code INTEGER NOT NULL DEFAULT 200,
        cost_usd DOUBLE PRECISION NOT NULL DEFAULT 0,
        provider_used TEXT NOT NULL DEFAULT 'studio_local',
        cache_hit SMALLINT NOT NULL DEFAULT 0
    )
    """.strip(),
    """
    CREATE TABLE IF NOT EXISTS evonet_tenant_budgets (
        tenant_id TEXT PRIMARY KEY,
        monthly_limit_usd DOUBLE PRECISION NOT NULL DEFAULT 0,
        hard_block SMALLINT NOT NULL DEFAULT 1,
        updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
    )
    """.strip(),
    """
    CREATE TABLE IF NOT EXISTS evonet_audit_chain (
        seq BIGSERIAL PRIMARY KEY,
        ts TEXT NOT NULL,
        event TEXT NOT NULL,
        actor TEXT NOT NULL,
        tenant_id TEXT,
        level TEXT NOT NULL DEFAULT 'info',
        detail TEXT NOT NULL DEFAULT '',
        prev_hash TEXT NOT NULL,
        chain_mode TEXT NOT NULL DEFAULT 'hmac-sha256',
        entry_hash TEXT NOT NULL
    )
    """.strip(),
    """
    CREATE TABLE IF NOT EXISTS evonet_kv_configs (
        config_key TEXT PRIMARY KEY,
        payload_encrypted TEXT NOT NULL,
        updated_by TEXT NOT NULL DEFAULT 'system',
        updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
    )
    """.strip(),
    "CREATE INDEX IF NOT EXISTS idx_evonet_usage_ts ON evonet_usage_events (ts)",
    "CREATE INDEX IF NOT EXISTS idx_evonet_usage_tenant_ts ON evonet_usage_events (tenant_id, ts)",
)

# Advisory lock key used inside PostgreSQL transactions to strictly serialize multi-pod HMAC audit_chain appends
_PG_AUDIT_LOCK_KEY = 78602026


class SQLiteLocalStateBackend:
    """Default zero-config local state backend (Tier 1 & Tier 2 single-node SQLite WAL + JSON)."""

    backend_type = "sqlite_local"

    def __init__(self, data_dir: Path) -> None:
        self.data_dir = Path(data_dir).resolve()

    def is_cluster_shared(self) -> bool:
        return False

    def status(self) -> Dict[str, Any]:
        return {
            "backend": self.backend_type,
            "shared_multi_pod": False,
            "data_dir": str(self.data_dir),
            "healthy": True,
        }


class PostgresStateBackend:
    """
    Multi-Pod Active-Active PostgreSQL State Backend (`EVONET_DATABASE_URL=postgresql://...`).

    Supports either `psycopg` (v3), `psycopg2`, or an injected `connection_factory` for tests.
    Uses atomic `UPDATE ... WHERE used + %s <= quota` for quota deduction and `pg_advisory_xact_lock`
    to guarantee global sequential ordering of the keyed HMAC-SHA256 audit hash chain across pods.
    """

    backend_type = "postgresql"

    def __init__(
        self,
        dsn: str,
        *,
        connection_factory: Optional[Callable[[], Any]] = None,
        auto_init: bool = True,
    ) -> None:
        self.dsn = str(dsn or "").strip()
        if not self.dsn and connection_factory is None:
            raise ValueError("PostgreSQL DSN (EVONET_DATABASE_URL) is required.")
        self._conn_factory = connection_factory
        self._schema_initialized = False
        if auto_init and connection_factory is not None:
            self.ensure_schema()

    def is_cluster_shared(self) -> bool:
        return True

    def _connect(self) -> Any:
        if self._conn_factory is not None:
            return self._conn_factory()
        try:
            import psycopg  # type: ignore

            return psycopg.connect(self.dsn)
        except ImportError:
            pass
        try:
            import psycopg2  # type: ignore

            return psycopg2.connect(self.dsn)
        except ImportError as exc:
            raise RuntimeError(
                "PostgreSQL cluster backend requires 'psycopg[binary]' or 'psycopg2-binary'. "
                "Install with: pip install 'psycopg[binary]>=3.2.0'"
            ) from exc

    def ensure_schema(self) -> int:
        from evonet_studio.core.migrations import POSTGRES_HA_MIGRATIONS, PostgresMigrationRunner

        conn = self._connect()
        try:
            cur = conn.cursor()
            if hasattr(cur, "fetchall"):
                if hasattr(cur, "close"):
                    cur.close()
                mig_res = PostgresMigrationRunner(POSTGRES_HA_MIGRATIONS).apply(conn)
                self._schema_initialized = True
                self._migration_status = mig_res
                return int(mig_res.get("applied_count", 0))
            for stmt in POSTGRES_SCHEMA_SQL:
                cur.execute(stmt)
            conn.commit()
            self._schema_initialized = True
            self._migration_status = {"engine": "postgresql", "mode": "legacy_ddl_fallback"}
            return len(POSTGRES_SCHEMA_SQL)
        finally:
            conn.close()

    def atomic_deduct_quota(self, key_hash: str, tokens: int, *, enforce_quota: bool = True) -> bool:
        delta = max(0, int(tokens))
        conn = self._connect()
        try:
            cur = conn.cursor()
            if enforce_quota:
                cur.execute(
                    "UPDATE evonet_api_keys SET used = used + %s, updated_at = NOW() "
                    "WHERE key_hash = %s AND active = 1 AND used + %s <= quota",
                    (delta, key_hash, delta),
                )
            else:
                cur.execute(
                    "UPDATE evonet_api_keys SET used = used + %s, updated_at = NOW() WHERE key_hash = %s",
                    (delta, key_hash),
                )
            ok = int(getattr(cur, "rowcount", 0) or 0) > 0
            conn.commit()
            return ok
        finally:
            conn.close()

    def append_audit_chain_entry(
        self,
        *,
        event: str,
        actor: str,
        detail: str,
        hmac_key: bytes,
        tenant_id: Optional[str] = None,
        level: str = "info",
    ) -> Dict[str, Any]:
        """Append a cluster-serialized keyed HMAC-SHA256 audit row protected by pg_advisory_xact_lock."""
        conn = self._connect()
        try:
            cur = conn.cursor()
            cur.execute("SELECT pg_advisory_xact_lock(%s)", (_PG_AUDIT_LOCK_KEY,))
            cur.execute("SELECT seq, entry_hash FROM evonet_audit_chain ORDER BY seq DESC LIMIT 1")
            tail = cur.fetchone()
            prev_seq = int(tail[0]) if tail else 0
            prev_hash = str(tail[1]) if tail and tail[1] else ("0" * 64)
            next_seq = prev_seq + 1
            body = {
                "seq": next_seq,
                "ts": datetime.datetime.now(datetime.timezone.utc).isoformat(),
                "event": str(event),
                "actor": str(actor),
                "tenant_id": str(tenant_id) if tenant_id else None,
                "level": str(level),
                "detail": str(detail),
                "prev_hash": prev_hash,
                "chain_mode": "hmac-sha256",
            }
            canonical = json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
            entry_hash = hmac.new(hmac_key, f"{prev_hash}|{canonical}".encode("utf-8"), hashlib.sha256).hexdigest()
            body["entry_hash"] = entry_hash
            cur.execute(
                "INSERT INTO evonet_audit_chain "
                "(seq, ts, event, actor, tenant_id, level, detail, prev_hash, chain_mode, entry_hash) "
                "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
                (
                    body["seq"],
                    body["ts"],
                    body["event"],
                    body["actor"],
                    body["tenant_id"],
                    body["level"],
                    body["detail"],
                    body["prev_hash"],
                    body["chain_mode"],
                    body["entry_hash"],
                ),
            )
            conn.commit()
            return body
        finally:
            conn.close()

    def kv_set(self, config_key: str, payload_encrypted: str, updated_by: str = "system") -> None:
        conn = self._connect()
        try:
            cur = conn.cursor()
            cur.execute(
                "INSERT INTO evonet_kv_configs (config_key, payload_encrypted, updated_by, updated_at) "
                "VALUES (%s, %s, %s, NOW()) "
                "ON CONFLICT (config_key) DO UPDATE SET payload_encrypted = EXCLUDED.payload_encrypted, "
                "updated_by = EXCLUDED.updated_by, updated_at = NOW()",
                (config_key, payload_encrypted, updated_by),
            )
            conn.commit()
        finally:
            conn.close()

    def kv_get(self, config_key: str) -> Optional[str]:
        conn = self._connect()
        try:
            cur = conn.cursor()
            cur.execute("SELECT payload_encrypted FROM evonet_kv_configs WHERE config_key = %s", (config_key,))
            row = cur.fetchone()
            return str(row[0]) if row and row[0] is not None else None
        finally:
            conn.close()

    def status(self) -> Dict[str, Any]:
        # Mask credentials in DSN before reporting
        redacted = re.sub(r"(postgres(?:ql)?://[^:/@\s]+:)[^@\s]+@", r"\1***@", self.dsn)
        return {
            "backend": self.backend_type,
            "shared_multi_pod": True,
            "dsn_masked": redacted,
            "schema_initialized": self._schema_initialized,
            "tables": 5,
        }


# ---------------------------------------------------------------------------
# 2. Coordination Backend (In-Memory Single-Node vs Redis Multi-Pod HA)
# ---------------------------------------------------------------------------
class InMemoryCoordBackend:
    """Default zero-config process-local coordination backend (rate limit, TOTP replay, cache)."""

    backend_type = "memory_local"

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._totp_steps: Dict[str, float] = {}
        self._rate_hits: Dict[str, List[float]] = {}
        self._cache: Dict[str, Tuple[float, str]] = {}
        self._reload_events: List[Dict[str, Any]] = []

    def is_cluster_shared(self) -> bool:
        return False

    def claim_totp_step(self, username: str, step: int, ttl_sec: int = 90) -> bool:
        """Atomically claim (username, totp_step). Returns False if already used (replay blocked)."""
        now = time.time()
        k = f"totp:{username}:{int(step)}"
        with self._lock:
            for ek in [ek for ek, exp in self._totp_steps.items() if exp <= now]:
                self._totp_steps.pop(ek, None)
            if k in self._totp_steps:
                return False
            self._totp_steps[k] = now + max(30, int(ttl_sec))
            return True

    def check_rate_limit(self, bucket: str, *, limit: int, window_sec: int) -> Tuple[bool, int]:
        now = time.time()
        cutoff = now - max(1, int(window_sec))
        with self._lock:
            hits = [t for t in self._rate_hits.get(bucket, []) if t > cutoff]
            if len(hits) >= max(1, int(limit)):
                retry = max(1, int(math.ceil(hits[0] + window_sec - now))) if hits else window_sec
                self._rate_hits[bucket] = hits
                return False, retry
            hits.append(now)
            self._rate_hits[bucket] = hits
            return True, 0

    def cache_set(self, key: str, value: str, ttl_sec: int = 300) -> None:
        with self._lock:
            self._cache[key] = (time.time() + max(1, int(ttl_sec)), value)

    def cache_get(self, key: str) -> Optional[str]:
        now = time.time()
        with self._lock:
            item = self._cache.get(key)
            if not item:
                return None
            if item[0] <= now:
                self._cache.pop(key, None)
                return None
            return item[1]

    def cache_delete(self, key: str) -> bool:
        with self._lock:
            return self._cache.pop(key, None) is not None

    def cache_pop(self, key: str) -> Optional[str]:
        """Atomically fetch and delete a single-use key (e.g., OIDC state or handoff code)."""
        now = time.time()
        with self._lock:
            item = self._cache.pop(key, None)
            if not item or item[0] <= now:
                return None
            return item[1]

    def claim_replay_token(self, token_key: str, ttl_sec: int = 900) -> bool:
        """Atomically claim a replay-guard token; returns False if already seen within ttl_sec."""
        now = time.time()
        rk = f"__replay__:{token_key}"
        with self._lock:
            if len(self._cache) > 8192:
                stale = [k for k, (exp, _) in self._cache.items() if exp <= now]
                for k in stale[:2048]:
                    self._cache.pop(k, None)
            existing = self._cache.get(rk)
            if existing is not None and existing[0] > now:
                return False
            self._cache[rk] = (now + max(10, int(ttl_sec)), "1")
            return True

    def publish_reload(self, topic: str) -> int:
        with self._lock:
            self._reload_events.append({"topic": topic, "ts": time.time()})
            if len(self._reload_events) > 50:
                self._reload_events = self._reload_events[-50:]
        return 1

    def status(self) -> Dict[str, Any]:
        return {"backend": self.backend_type, "shared_multi_pod": False, "healthy": True}


class RedisCoordBackend:
    """
    Multi-Pod Redis Coordination Backend (`EVONET_REDIS_URL=redis://...`).

    Provides cross-pod TOTP replay protection (`SET NX EX`), distributed sliding-window rate limits,
    shared semantic cache, and Pub/Sub config reload broadcast across all API pods.
    """

    backend_type = "redis"

    def __init__(self, redis_url: str, *, client: Optional[Any] = None, key_prefix: str = "evonet:") -> None:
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

            self._client = redis.Redis.from_url(self.redis_url, decode_responses=True, socket_timeout=3.0)
            return self._client
        except ImportError as exc:
            raise RuntimeError(
                "Redis cluster coordination requires 'redis'. Install with: pip install 'redis>=5.0.0'"
            ) from exc

    def claim_totp_step(self, username: str, step: int, ttl_sec: int = 90) -> bool:
        cli = self._get_client()
        k = f"{self.key_prefix}totp:{username}:{int(step)}"
        res = cli.set(k, "1", nx=True, ex=max(30, int(ttl_sec)))
        return bool(res)

    def check_rate_limit(self, bucket: str, *, limit: int, window_sec: int) -> Tuple[bool, int]:
        cli = self._get_client()
        win = max(1, int(window_sec))
        win_slot = int(time.time() // win)
        k = f"{self.key_prefix}rl:{bucket}:{win_slot}"
        count = int(cli.incr(k))
        if count == 1:
            cli.expire(k, win + 5)
        if count > max(1, int(limit)):
            retry = max(1, int((win_slot + 1) * win - time.time()))
            return False, retry
        return True, 0

    def cache_set(self, key: str, value: str, ttl_sec: int = 300) -> None:
        cli = self._get_client()
        cli.set(f"{self.key_prefix}cache:{key}", value, ex=max(1, int(ttl_sec)))

    def cache_get(self, key: str) -> Optional[str]:
        cli = self._get_client()
        val = cli.get(f"{self.key_prefix}cache:{key}")
        if isinstance(val, bytes):
            return val.decode("utf-8", errors="ignore")
        return str(val) if val is not None else None

    def cache_delete(self, key: str) -> bool:
        cli = self._get_client()
        return bool(cli.delete(f"{self.key_prefix}cache:{key}"))

    def cache_pop(self, key: str) -> Optional[str]:
        """Atomically fetch and delete a single-use key across all pods (`GETDEL` with pipeline fallback)."""
        cli = self._get_client()
        full_k = f"{self.key_prefix}cache:{key}"
        if hasattr(cli, "getdel"):
            val = cli.getdel(full_k)
        else:
            val = cli.get(full_k)
            if val is not None:
                cli.delete(full_k)
        if isinstance(val, bytes):
            return val.decode("utf-8", errors="ignore")
        return str(val) if val is not None else None

    def claim_replay_token(self, token_key: str, ttl_sec: int = 900) -> bool:
        """Atomically claim a replay-guard token across all pods (`SET NX EX`)."""
        cli = self._get_client()
        k = f"{self.key_prefix}replay:{token_key}"
        return bool(cli.set(k, "1", nx=True, ex=max(10, int(ttl_sec))))

    def publish_reload(self, topic: str) -> int:
        cli = self._get_client()
        payload = json.dumps({"topic": topic, "ts": time.time()})
        return int(cli.publish(f"{self.key_prefix}reload", payload) or 0)

    def status(self) -> Dict[str, Any]:
        redacted = re.sub(r"(rediss?://[^:/@\s]*:)[^@\s]+@", r"\1***@", self.redis_url)
        return {"backend": self.backend_type, "shared_multi_pod": True, "url_masked": redacted}


# ---------------------------------------------------------------------------
# 3. Shared Artifact & Backup Storage (Local Filesystem vs S3 / MinIO / R2)
# ---------------------------------------------------------------------------
class LocalArtifactStorage:
    """Default local filesystem artifact & backup storage."""

    backend_type = "local_fs"

    def __init__(self, root_dir: Path) -> None:
        self.root_dir = Path(root_dir).resolve()
        self.root_dir.mkdir(parents=True, exist_ok=True)

    def is_cluster_shared(self) -> bool:
        return False

    def _safe_dest(self, object_key: str) -> Path:
        clean = str(object_key or "").strip().lstrip("/").replace("\\", "/")
        if not clean or ".." in clean.split("/") or "\x00" in clean:
            raise ValueError(f"Invalid artifact object key: '{object_key}'")
        dest = (self.root_dir / clean).resolve()
        if self.root_dir not in dest.parents:
            raise ValueError(f"Object key escapes storage root: '{object_key}'")
        return dest

    def put_bytes(self, object_key: str, data: bytes, *, content_type: str = "application/octet-stream") -> Dict[str, Any]:
        dest = self._safe_dest(object_key)
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)
        return {
            "backend": self.backend_type,
            "key": object_key,
            "uri": str(dest),
            "size_bytes": len(data),
            "sha256": hashlib.sha256(data).hexdigest(),
        }

    def get_bytes(self, object_key: str) -> bytes:
        dest = self._safe_dest(object_key)
        if not dest.is_file():
            raise FileNotFoundError(f"Artifact not found: {object_key}")
        return dest.read_bytes()

    def status(self) -> Dict[str, Any]:
        return {"backend": self.backend_type, "shared_multi_pod": False, "root_dir": str(self.root_dir)}


class S3ArtifactStorage:
    """S3 / MinIO / Cloudflare R2 artifact & encrypted `.evobak` backup storage (`EVONET_S3_BUCKET`)."""

    backend_type = "s3"

    def __init__(
        self,
        bucket: str,
        *,
        prefix: str = "evonet-studio/",
        endpoint_url: str = "",
        region_name: str = "auto",
        s3_client: Optional[Any] = None,
    ) -> None:
        self.bucket = str(bucket or "").strip()
        if not self.bucket:
            raise ValueError("EVONET_S3_BUCKET is required for S3ArtifactStorage.")
        self.prefix = prefix.strip("/") + "/" if prefix.strip("/") else ""
        self.endpoint_url = str(endpoint_url or "").strip()
        self.region_name = str(region_name or "auto").strip()
        self._client = s3_client

    def is_cluster_shared(self) -> bool:
        return True

    def _get_client(self) -> Any:
        if self._client is not None:
            return self._client
        try:
            import boto3  # type: ignore

            kwargs: Dict[str, Any] = {"region_name": self.region_name}
            if self.endpoint_url:
                kwargs["endpoint_url"] = self.endpoint_url
            self._client = boto3.client("s3", **kwargs)
            return self._client
        except ImportError as exc:
            raise RuntimeError("S3/MinIO storage requires 'boto3'. Install with: pip install 'boto3>=1.34.0'") from exc

    def _full_key(self, object_key: str) -> str:
        clean = str(object_key or "").strip().lstrip("/").replace("\\", "/")
        if not clean or ".." in clean.split("/") or "\x00" in clean:
            raise ValueError(f"Invalid S3 object key: '{object_key}'")
        return f"{self.prefix}{clean}"

    def put_bytes(self, object_key: str, data: bytes, *, content_type: str = "application/octet-stream") -> Dict[str, Any]:
        full_k = self._full_key(object_key)
        cli = self._get_client()
        cli.put_object(Bucket=self.bucket, Key=full_k, Body=data, ContentType=content_type)
        return {
            "backend": self.backend_type,
            "bucket": self.bucket,
            "key": full_k,
            "uri": f"s3://{self.bucket}/{full_k}",
            "size_bytes": len(data),
            "sha256": hashlib.sha256(data).hexdigest(),
        }

    def get_bytes(self, object_key: str) -> bytes:
        full_k = self._full_key(object_key)
        cli = self._get_client()
        resp = cli.get_object(Bucket=self.bucket, Key=full_k)
        body = resp["Body"]
        return body.read() if hasattr(body, "read") else bytes(body)

    def status(self) -> Dict[str, Any]:
        return {
            "backend": self.backend_type,
            "shared_multi_pod": True,
            "bucket": self.bucket,
            "endpoint_url": self.endpoint_url or "aws_default",
        }


# ---------------------------------------------------------------------------
# 4. Shared Vector Backend for Multi-Pod RAG (VAIDB default vs Qdrant / pgvector)
# ---------------------------------------------------------------------------
class LocalVAIDBVectorBackend:
    """Default single-node .vaidb vector store backed by vietnamese-ai KhoTriThucVAIDB."""

    backend_type = "vaidb"

    def is_cluster_shared(self) -> bool:
        return False

    def status(self) -> Dict[str, Any]:
        return {"backend": self.backend_type, "shared_multi_pod": False}


class QdrantVectorBackend:
    """
    Zero-extra-dependency Qdrant REST Vector Backend (`EVONET_VECTOR_BACKEND=qdrant`) using `httpx`.
    Enforces strict per-tenant collection isolation (`evonet_tenant_{tenant_id}`).
    """

    backend_type = "qdrant"

    def __init__(
        self,
        url: str,
        *,
        api_key: str = "",
        vector_size: int = 384,
        transport: Optional[Any] = None,
    ) -> None:
        self.url = str(url or "http://127.0.0.1:6333").rstrip("/")
        self.api_key = str(api_key or "").strip()
        self.vector_size = max(8, int(vector_size))
        self._transport = transport

    def is_cluster_shared(self) -> bool:
        return True

    @staticmethod
    def collection_name(tenant_id: Optional[str] = None) -> str:
        tid = re.sub(r"[^a-z0-9_-]", "_", (tenant_id or "global").strip().lower())
        return f"evonet_tenant_{tid[:48]}"

    def _headers(self) -> Dict[str, str]:
        h = {"Content-Type": "application/json"}
        if self.api_key:
            h["api-key"] = self.api_key
        return h

    def _client(self) -> Any:
        import httpx

        kwargs: Dict[str, Any] = {"timeout": 15.0, "follow_redirects": False}
        if self._transport is not None:
            kwargs["transport"] = self._transport
        return httpx.Client(**kwargs)

    def ensure_collection(self, tenant_id: Optional[str] = None, *, dim: Optional[int] = None) -> str:
        col = self.collection_name(tenant_id)
        vec_dim = max(8, int(dim)) if dim is not None else self.vector_size
        with self._client() as cli:
            resp = cli.put(
                f"{self.url}/collections/{col}",
                headers=self._headers(),
                json={"vectors": {"size": vec_dim, "distance": "Cosine"}},
            )
            if resp.status_code >= 400 and resp.status_code != 409:
                raise RuntimeError(f"Qdrant ensure_collection HTTP {resp.status_code}: {resp.text[:200]}")
        return col

    def upsert_chunks(
        self,
        *,
        tenant_id: Optional[str],
        doc_id: str,
        chunks: List[Tuple[str, List[float], Dict[str, Any]]],
    ) -> Dict[str, Any]:
        col = self.ensure_collection(tenant_id)
        points = []
        for idx, (text, vec, meta) in enumerate(chunks):
            pid = str(uuid.uuid5(uuid.NAMESPACE_URL, f"{col}:{doc_id}:{idx}"))
            points.append(
                {
                    "id": pid,
                    "vector": [float(x) for x in vec],
                    "payload": {"doc_id": doc_id, "text": text, **(meta or {})},
                }
            )
        with self._client() as cli:
            resp = cli.put(
                f"{self.url}/collections/{col}/points?wait=true",
                headers=self._headers(),
                json={"points": points},
            )
            if resp.status_code >= 400:
                raise RuntimeError(f"Qdrant upsert HTTP {resp.status_code}: {resp.text[:200]}")
        return {"collection": col, "upserted": len(points)}

    def search(
        self,
        *,
        tenant_id: Optional[str],
        query_vector: List[float],
        top_k: int = 5,
    ) -> List[Dict[str, Any]]:
        col = self.collection_name(tenant_id)
        with self._client() as cli:
            resp = cli.post(
                f"{self.url}/collections/{col}/points/search",
                headers=self._headers(),
                json={"vector": [float(x) for x in query_vector], "limit": max(1, int(top_k)), "with_payload": True},
            )
            if resp.status_code >= 400:
                raise RuntimeError(f"Qdrant search HTTP {resp.status_code}: {resp.text[:200]}")
            data = resp.json()
        hits: List[Dict[str, Any]] = []
        for item in data.get("result") or []:
            payload = item.get("payload") or {}
            hits.append(
                {
                    "id": item.get("id"),
                    "score": float(item.get("score") or 0.0),
                    "doc_id": payload.get("doc_id", ""),
                    "text": payload.get("text", ""),
                    "metadata": payload,
                }
            )
        return hits

    def delete_document(self, *, tenant_id: Optional[str], doc_id: str) -> Dict[str, Any]:
        col = self.collection_name(tenant_id)
        with self._client() as cli:
            resp = cli.post(
                f"{self.url}/collections/{col}/points/delete?wait=true",
                headers=self._headers(),
                json={"filter": {"must": [{"key": "doc_id", "match": {"value": doc_id}}]}},
            )
            if resp.status_code >= 400:
                raise RuntimeError(f"Qdrant delete HTTP {resp.status_code}: {resp.text[:200]}")
        return {"collection": col, "deleted_doc_id": doc_id}

    def status(self) -> Dict[str, Any]:
        return {"backend": self.backend_type, "shared_multi_pod": True, "url": self.url, "vector_size": self.vector_size}


class PgVectorBackend:
    """Live PostgreSQL pgvector multi-pod RAG vector backend (`EVONET_VECTOR_BACKEND=pgvector`)."""

    backend_type = "pgvector"
    SCHEMA_SQL = (
        "CREATE EXTENSION IF NOT EXISTS vector",
        """
        CREATE TABLE IF NOT EXISTS evonet_rag_vectors (
            id TEXT PRIMARY KEY,
            tenant_id TEXT NOT NULL DEFAULT 'global',
            doc_id TEXT NOT NULL,
            content TEXT NOT NULL,
            metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
            embedding vector(384) NOT NULL,
            created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
        )
        """.strip(),
        "CREATE INDEX IF NOT EXISTS idx_evonet_rag_tenant_doc ON evonet_rag_vectors (tenant_id, doc_id)",
    )

    def __init__(
        self,
        dsn: str = "",
        *,
        vector_size: int = 384,
        connect_fn: Optional[Callable[[str], Any]] = None,
        auto_init: bool = False,
    ) -> None:
        self.dsn = str(dsn or "").strip()
        self.vector_size = max(8, int(vector_size))
        self._connect_fn = connect_fn
        self._schema_initialized = False
        if auto_init and self.is_cluster_shared():
            self.ensure_schema()

    @staticmethod
    def _has_pg_driver() -> bool:
        import importlib.util

        for mod in ("psycopg", "psycopg2"):
            try:
                if importlib.util.find_spec(mod) is not None:
                    return True
            except Exception:
                continue
        return False

    def _connect(self) -> Any:
        if self._connect_fn is not None:
            return self._connect_fn(self.dsn)
        if not self.dsn:
            raise RuntimeError("PgVectorBackend requires EVONET_DATABASE_URL (postgresql://...).")
        try:
            import psycopg  # type: ignore

            return psycopg.connect(self.dsn)
        except ImportError:
            try:
                import psycopg2  # type: ignore

                return psycopg2.connect(self.dsn)
            except ImportError as exc:
                raise RuntimeError(
                    "PgVectorBackend requires `psycopg[binary]` (or `psycopg2-binary`). "
                    "Install via `pip install -e '.[ha]'`."
                ) from exc

    @staticmethod
    def _vec_literal(vec: List[float]) -> str:
        return "[" + ",".join(f"{float(x):.6f}" for x in vec) + "]"

    def ensure_schema(self) -> None:
        if self._schema_initialized:
            return
        conn = self._connect()
        try:
            cur = conn.cursor()
            cur.execute("CREATE EXTENSION IF NOT EXISTS vector")
            cur.execute(
                f"""
                CREATE TABLE IF NOT EXISTS evonet_rag_vectors (
                    id TEXT PRIMARY KEY,
                    tenant_id TEXT NOT NULL DEFAULT 'global',
                    doc_id TEXT NOT NULL,
                    content TEXT NOT NULL,
                    metadata JSONB NOT NULL DEFAULT '{{}}'::jsonb,
                    embedding vector({self.vector_size}) NOT NULL,
                    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
                )
                """.strip()
            )
            cur.execute(
                "CREATE INDEX IF NOT EXISTS idx_evonet_rag_tenant_doc ON evonet_rag_vectors (tenant_id, doc_id)"
            )
            conn.commit()
            self._schema_initialized = True
        finally:
            conn.close()

    def upsert_chunks(
        self,
        *,
        tenant_id: Optional[str],
        doc_id: str,
        chunks: List[Tuple[str, List[float], Dict[str, Any]]],
    ) -> Dict[str, Any]:
        self.ensure_schema()
        tid = (tenant_id or "global").strip() or "global"
        conn = self._connect()
        try:
            cur = conn.cursor()
            for idx, (text, vec, meta) in enumerate(chunks):
                pid = str(uuid.uuid5(uuid.NAMESPACE_URL, f"pgv:{tid}:{doc_id}:{idx}"))
                meta_json = json.dumps({"doc_id": doc_id, **(meta or {})}, ensure_ascii=False)
                cur.execute(
                    "INSERT INTO evonet_rag_vectors (id, tenant_id, doc_id, content, metadata, embedding) "
                    "VALUES (%s, %s, %s, %s, %s::jsonb, %s::vector) "
                    "ON CONFLICT (id) DO UPDATE SET content = EXCLUDED.content, "
                    "metadata = EXCLUDED.metadata, embedding = EXCLUDED.embedding",
                    (pid, tid, doc_id, text, meta_json, self._vec_literal(vec)),
                )
            conn.commit()
            return {"table": "evonet_rag_vectors", "tenant_id": tid, "upserted": len(chunks)}
        finally:
            conn.close()

    def search(
        self,
        *,
        tenant_id: Optional[str],
        query_vector: List[float],
        top_k: int = 5,
    ) -> List[Dict[str, Any]]:
        self.ensure_schema()
        tid = (tenant_id or "global").strip() or "global"
        qlit = self._vec_literal(query_vector)
        conn = self._connect()
        try:
            cur = conn.cursor()
            cur.execute(
                "SELECT id, doc_id, content, metadata, (1 - (embedding <=> %s::vector)) AS score "
                "FROM evonet_rag_vectors WHERE tenant_id = %s "
                "ORDER BY embedding <=> %s::vector ASC LIMIT %s",
                (qlit, tid, qlit, max(1, int(top_k))),
            )
            rows = cur.fetchall()
        finally:
            conn.close()
        hits: List[Dict[str, Any]] = []
        for row in rows:
            raw_meta = row[3]
            meta_obj = json.loads(raw_meta) if isinstance(raw_meta, str) else (raw_meta or {})
            hits.append(
                {
                    "id": str(row[0]),
                    "doc_id": str(row[1]),
                    "text": str(row[2]),
                    "metadata": meta_obj,
                    "score": float(row[4] or 0.0),
                }
            )
        return hits

    def delete_document(self, *, tenant_id: Optional[str], doc_id: str) -> Dict[str, Any]:
        self.ensure_schema()
        tid = (tenant_id or "global").strip() or "global"
        conn = self._connect()
        try:
            cur = conn.cursor()
            cur.execute(
                "DELETE FROM evonet_rag_vectors WHERE tenant_id = %s AND doc_id = %s",
                (tid, doc_id),
            )
            deleted = int(getattr(cur, "rowcount", 0) or 0)
            conn.commit()
            return {"table": "evonet_rag_vectors", "tenant_id": tid, "deleted_doc_id": doc_id, "deleted": deleted}
        finally:
            conn.close()

    def is_cluster_shared(self) -> bool:
        has_dsn = bool(self.dsn and self.dsn.startswith(("postgres://", "postgresql://")))
        return bool(has_dsn and (self._connect_fn is not None or self._has_pg_driver()))

    def status(self) -> Dict[str, Any]:
        redacted = re.sub(r"(postgres(?:ql)?://[^:/@\s]+:)[^@\s]+@", r"\1***@", self.dsn) if self.dsn else ""
        driver_ok = bool(self._connect_fn is not None or self._has_pg_driver())
        return {
            "backend": self.backend_type,
            "shared_multi_pod": self.is_cluster_shared(),
            "implemented": True,
            "driver_installed": driver_ok,
            "configured": bool(self.dsn),
            "dsn_masked": redacted,
            "vector_size": self.vector_size,
            "schema_initialized": self._schema_initialized,
        }


# ---------------------------------------------------------------------------
# 5. Multi-Node Distributed Training Launcher (torchrun / DeepSpeed / FSDP / K8s PyTorchJob / TPU JobSet)
# ---------------------------------------------------------------------------
class DistributedTrainingLauncher:
    """Generate validated, injection-safe Multi-Node / Multi-Accelerator training launch plans & K8s manifests."""

    CLI_MODULE = "evonet_studio.workers.distributed_cli"
    SUPPORTED_BACKENDS = (
        "torchrun",
        "deepspeed_zero3",
        "accelerate_fsdp",
        "k8s_pytorchjob",
        "k8s_tpu_jobset",
        "jax_maxtext_tpu",
    )

    @staticmethod
    def build_zero3_config(*, train_micro_batch_size: int = 1, grad_accum: int = 4, fp16: bool = False) -> Dict[str, Any]:
        return {
            "train_micro_batch_size_per_gpu": max(1, int(train_micro_batch_size)),
            "gradient_accumulation_steps": max(1, int(grad_accum)),
            "bf16": {"enabled": not fp16},
            "fp16": {"enabled": bool(fp16)},
            "zero_optimization": {
                "stage": 3,
                "offload_optimizer": {"device": "cpu", "pin_memory": True},
                "offload_param": {"device": "none"},
                "overlap_comm": True,
                "contiguous_gradients": True,
                "stage3_gather_16bit_weights_on_model_save": True,
            },
            "gradient_clipping": 1.0,
        }

    @classmethod
    def build_plan(
        cls,
        *,
        backend: str = "torchrun",
        model_name: str,
        dataset_path: str,
        output_dir: str = "outputs/evonet_distributed_model",
        num_nodes: int = 2,
        gpus_per_node: int = 4,
        master_addr: str = "evonet-train-master-0",
        master_port: int = 29500,
        image: str = "ghcr.io/phonghhd/evonet-enterprise:v2-gpu",
        namespace: str = "evonet-ai",
        accelerator_type: str = "nvidia",
    ) -> Dict[str, Any]:
        from evonet_studio.core.hardware import (
            AcceleratorBackend,
            k8s_resource_for_accelerator,
            normalize_backend,
        )

        mode = (backend or "torchrun").strip().lower()
        if mode not in cls.SUPPORTED_BACKENDS:
            raise ValueError(
                "Unsupported distributed backend. Choose: "
                + ", ".join(cls.SUPPORTED_BACKENDS)
                + "."
            )
        clean_model = str(model_name or "").strip()
        clean_ds = str(dataset_path or "").strip()
        clean_out = str(output_dir or "").strip()
        clean_host = str(master_addr or "").strip()
        clean_img = str(image or "").strip()
        clean_ns = str(namespace or "evonet-ai").strip()
        clean_accel = str(accelerator_type or "nvidia").strip().lower()

        for lbl, val in (
            ("model_name", clean_model),
            ("dataset_path", clean_ds),
            ("output_dir", clean_out),
            ("image", clean_img),
            ("accelerator_type", clean_accel),
        ):
            if not val or not _SAFE_ID_RE.match(val) or ".." in val:
                raise ValueError(f"Unsafe or invalid {lbl}: '{val}'")
        if not clean_host or not _SAFE_HOST_RE.match(clean_host):
            raise ValueError(f"Invalid master_addr hostname: '{clean_host}'")
        if not _SAFE_HOST_RE.match(clean_ns):
            raise ValueError(f"Invalid Kubernetes namespace: '{clean_ns}'")

        accel_backend = (
            AcceleratorBackend.TPU_XLA
            if mode in ("k8s_tpu_jobset", "jax_maxtext_tpu")
            else normalize_backend(clean_accel)
        )
        k8s_resource_key = k8s_resource_for_accelerator(accel_backend.value)
        if not k8s_resource_key and accel_backend != AcceleratorBackend.CPU:
            k8s_resource_key = "nvidia.com/gpu"

        nnodes = max(1, min(int(num_nodes), 64))
        nproc = max(1, min(int(gpus_per_node), 16))
        mport = max(1024, min(int(master_port), 65535))
        total_gpus = nnodes * nproc
        zero3_cfg = cls.build_zero3_config()

        if mode == "torchrun":
            cmd = [
                "torchrun",
                f"--nnodes={nnodes}",
                f"--nproc_per_node={nproc}",
                "--rdzv_backend=c10d",
                f"--rdzv_endpoint={clean_host}:{mport}",
                "-m",
                cls.CLI_MODULE,
                "--model",
                clean_model,
                "--dataset",
                clean_ds,
                "--output-dir",
                clean_out,
                "--backend",
                accel_backend.value,
            ]
            return {
                "backend": mode,
                "accelerator_type": clean_accel,
                "accelerator_backend": accel_backend.value,
                "k8s_resource_key": k8s_resource_key,
                "num_nodes": nnodes,
                "gpus_per_node": nproc,
                "total_gpus": total_gpus,
                "command": cmd,
                "shell_preview": " ".join(cmd),
            }

        if mode == "accelerate_fsdp":
            cmd = [
                "accelerate",
                "launch",
                f"--num_machines={nnodes}",
                f"--num_processes={total_gpus}",
                f"--main_process_ip={clean_host}",
                f"--main_process_port={mport}",
                "--use_fsdp",
                "-m",
                cls.CLI_MODULE,
                "--model",
                clean_model,
                "--dataset",
                clean_ds,
                "--output-dir",
                clean_out,
                "--backend",
                accel_backend.value,
            ]
            return {
                "backend": mode,
                "accelerator_type": clean_accel,
                "accelerator_backend": accel_backend.value,
                "k8s_resource_key": k8s_resource_key,
                "num_nodes": nnodes,
                "gpus_per_node": nproc,
                "total_gpus": total_gpus,
                "command": cmd,
                "shell_preview": " ".join(cmd),
            }

        if mode == "deepspeed_zero3":
            cmd = [
                "deepspeed",
                f"--num_nodes={nnodes}",
                f"--num_gpus={nproc}",
                f"--master_addr={clean_host}",
                f"--master_port={mport}",
                "-m",
                cls.CLI_MODULE,
                "--model",
                clean_model,
                "--dataset",
                clean_ds,
                "--output-dir",
                clean_out,
                "--deepspeed",
                "ds_zero3_config.json",
                "--backend",
                accel_backend.value,
            ]
            return {
                "backend": mode,
                "accelerator_type": clean_accel,
                "accelerator_backend": accel_backend.value,
                "k8s_resource_key": k8s_resource_key,
                "num_nodes": nnodes,
                "gpus_per_node": nproc,
                "total_gpus": total_gpus,
                "command": cmd,
                "shell_preview": " ".join(cmd),
                "deepspeed_config": zero3_cfg,
            }

        if mode == "jax_maxtext_tpu":
            run_slug = re.sub(r"[^a-z0-9_-]", "_", f"evonet_maxtext_{uuid.uuid4().hex[:6]}")
            maxtext_cfg = {
                "run_name": run_slug,
                "model_name": clean_model,
                "dataset_path": clean_ds,
                "base_output_directory": clean_out,
                "dtype": "bfloat16",
                "weight_dtype": "bfloat16",
                "per_device_batch_size": 2,
                "max_target_length": 2048,
                "packing": True,
                "ici_fsdp_parallelism": nproc,
                "ici_tensor_parallelism": 1,
                "dcn_data_parallelism": nnodes,
                "enable_checkpointing": True,
                "remat_policy": "minimal",
                "attention": "flash",
            }
            cmd = [
                "python3",
                "-m",
                "MaxText.train",
                "MaxText/configs/base.yml",
                f"run_name={run_slug}",
                f"base_output_directory={clean_out}",
                f"dataset_path={clean_ds}",
                "dtype=bfloat16",
                "weight_dtype=bfloat16",
                "packing=true",
                f"ici_fsdp_parallelism={nproc}",
                f"dcn_data_parallelism={nnodes}",
            ]
            return {
                "backend": mode,
                "accelerator_type": "tpu",
                "accelerator_backend": AcceleratorBackend.TPU_XLA.value,
                "k8s_resource_key": "google.com/tpu",
                "num_nodes": nnodes,
                "gpus_per_node": nproc,
                "total_gpus": total_gpus,
                "command": cmd,
                "shell_preview": " ".join(cmd),
                "maxtext_config": maxtext_cfg,
                "tunix_note": "For RLHF/GRPO/DPO on large JAX TPU Pod Slices, load the same BF16 Orbax checkpoint with Google Tunix.",
            }

        if mode == "k8s_tpu_jobset":
            job_slug = re.sub(r"[^a-z0-9-]", "-", f"evonet-tpu-{uuid.uuid4().hex[:6]}")
            tpu_container = {
                "name": "evonet-tpu-trainer",
                "image": clean_img,
                "command": [
                    "python",
                    "-m",
                    cls.CLI_MODULE,
                    "--model",
                    clean_model,
                    "--dataset",
                    clean_ds,
                    "--output-dir",
                    clean_out,
                    "--backend",
                    "tpu_xla",
                    "--tpu-fsdp",
                ],
                "env": [
                    {"name": "PJRT_DEVICE", "value": "TPU"},
                    {"name": "XLA_USE_BF16", "value": "1"},
                    {"name": "EVONET_ACCELERATOR_BACKEND", "value": "tpu_xla"},
                ],
                "resources": {
                    "limits": {"google.com/tpu": nproc},
                    "requests": {"google.com/tpu": nproc},
                },
                "envFrom": [{"secretRef": {"name": "evonet-studio-secrets"}}],
            }
            manifest = {
                "apiVersion": "jobset.x-k8s.io/v1alpha2",
                "kind": "JobSet",
                "metadata": {"name": job_slug, "namespace": clean_ns},
                "spec": {
                    "replicatedJobs": [
                        {
                            "name": "tpu-slice",
                            "replicas": 1,
                            "template": {
                                "spec": {
                                    "parallelism": nnodes,
                                    "completions": nnodes,
                                    "completionMode": "Indexed",
                                    "template": {
                                        "spec": {
                                            "restartPolicy": "OnFailure",
                                            "containers": [tpu_container],
                                        }
                                    },
                                }
                            },
                        }
                    ]
                },
            }
            return {
                "backend": mode,
                "accelerator_type": "tpu",
                "accelerator_backend": AcceleratorBackend.TPU_XLA.value,
                "k8s_resource_key": "google.com/tpu",
                "num_nodes": nnodes,
                "gpus_per_node": nproc,
                "total_gpus": total_gpus,
                "manifest": manifest,
            }

        # Kubeflow Training Operator PyTorchJob v1 manifest (multi-vendor GPU/accelerator aware)
        job_slug = re.sub(r"[^a-z0-9-]", "-", f"evonet-train-{uuid.uuid4().hex[:6]}")
        worker_replicas = max(0, nnodes - 1)
        if accel_backend in (AcceleratorBackend.CUDA, AcceleratorBackend.ROCM):
            launcher_cmd = [
                "deepspeed",
                f"--num_nodes={nnodes}",
                f"--num_gpus={nproc}",
                "-m",
                cls.CLI_MODULE,
                "--model",
                clean_model,
                "--dataset",
                clean_ds,
                "--output-dir",
                clean_out,
                "--backend",
                accel_backend.value,
            ]
        else:
            launcher_cmd = [
                "torchrun",
                f"--nnodes={nnodes}",
                f"--nproc_per_node={nproc}",
                "-m",
                cls.CLI_MODULE,
                "--model",
                clean_model,
                "--dataset",
                clean_ds,
                "--output-dir",
                clean_out,
                "--backend",
                accel_backend.value,
            ]

        resources_block: Dict[str, Any] = (
            {
                "limits": {k8s_resource_key: nproc},
                "requests": {k8s_resource_key: nproc},
            }
            if k8s_resource_key
            else {"limits": {"cpu": str(nproc * 4)}, "requests": {"cpu": str(nproc * 2)}}
        )
        pod_container = {
            "name": "pytorch",
            "image": clean_img,
            "command": launcher_cmd,
            "resources": resources_block,
            "envFrom": [{"secretRef": {"name": "evonet-studio-secrets"}}],
        }
        pytorch_specs: Dict[str, Any] = {
            "Master": {
                "replicas": 1,
                "restartPolicy": "OnFailure",
                "template": {"spec": {"containers": [pod_container]}},
            }
        }
        if worker_replicas > 0:
            pytorch_specs["Worker"] = {
                "replicas": worker_replicas,
                "restartPolicy": "OnFailure",
                "template": {"spec": {"containers": [pod_container]}},
            }
        manifest = {
            "apiVersion": "kubeflow.org/v1",
            "kind": "PyTorchJob",
            "metadata": {"name": job_slug, "namespace": clean_ns},
            "spec": {"pytorchReplicaSpecs": pytorch_specs},
        }
        return {
            "backend": mode,
            "accelerator_type": clean_accel,
            "accelerator_backend": accel_backend.value,
            "k8s_resource_key": k8s_resource_key,
            "num_nodes": nnodes,
            "gpus_per_node": nproc,
            "total_gpus": total_gpus,
            "manifest": manifest,
            "deepspeed_config": zero3_cfg,
        }


# ---------------------------------------------------------------------------
# 6. Unified Cluster Runtime Facade
# ---------------------------------------------------------------------------
class ClusterRuntime:
    """Coordinates State, Coordination, Artifact Storage, Vector, and Compute Queue backends seamlessly across Tier 1–3."""

    def __init__(
        self,
        *,
        state: Any,
        coord: Any,
        storage: Any,
        vector: Any,
        queue: Optional[Any] = None,
        worker_role: Optional[str] = None,
    ) -> None:
        self.state = state
        self.coord = coord
        self.storage = storage
        self.vector = vector
        self.queue = queue
        self.worker_role = (worker_role or os.environ.get("EVONET_WORKER_ROLE", "all")).strip().lower() or "all"

    def status_summary(self) -> Dict[str, Any]:
        from evonet_studio.core.ed25519_license import detect_cloud_cluster_identity

        st = self.state.status()
        co = self.coord.status()
        ar = self.storage.status()
        vc = self.vector.status()
        qu = self.queue.status() if self.queue is not None else {"backend": "none", "shared_multi_pod": False}
        ha_ready = bool(
            self.state.is_cluster_shared()
            and self.coord.is_cluster_shared()
            and self.storage.is_cluster_shared()
            and self.vector.is_cluster_shared()
        )
        tier_mode = "tier3_ha_cluster" if ha_ready else ("hybrid_cluster" if any(
            x.is_cluster_shared() for x in (self.state, self.coord, self.storage, self.vector)
        ) else "single_node_zero_config")
        cloud_id = dict(detect_cloud_cluster_identity())
        # Never expose cluster token SHA-256 digest over HTTP status endpoints (prevents offline brute-force)
        cloud_id.pop("cluster_token_sha256", None)
        return {
            "mode": tier_mode,
            "worker_role": self.worker_role,
            "ha_multi_pod_ready": ha_ready,
            "state_backend": st,
            "coord_backend": co,
            "artifact_storage": ar,
            "vector_backend": vc,
            "compute_queue": qu,
            "cloud_identity": cloud_id,
            "wired_subsystems": {
                "gateway_rate_limit": bool(self.coord.is_cluster_shared()),
                "gateway_totp_replay": bool(self.coord.is_cluster_shared()),
                "gateway_semantic_cache": bool(self.coord.is_cluster_shared()),
                "gateway_quota_and_audit": bool(self.state.is_cluster_shared()),
                "rag_vector_store": bool(self.vector.is_cluster_shared()),
                "artifact_storage": bool(self.storage.is_cluster_shared()),
                "distributed_compute_queue": bool(self.queue is not None and self.queue.is_cluster_shared()),
            },
            "unlock_ha_env_vars": [
                "EVONET_DATABASE_URL",
                "EVONET_REDIS_URL",
                "EVONET_VECTOR_BACKEND=qdrant|pgvector",
                "EVONET_S3_BUCKET",
                "EVONET_WORKER_ROLE=api_only|compute_worker|gpu_training|tpu_training",
                "EVONET_CLUSTER_TOKEN",
            ],
        }


def build_cluster_runtime(data_dir: Path) -> ClusterRuntime:
    """Instantiate cluster backends from environment variables (defaults to 100% Zero-Config local single-node)."""
    from evonet_studio.workers.compute_queue import RedisComputeQueue, SQLiteComputeQueue

    db_url = os.environ.get("EVONET_DATABASE_URL", "").strip()
    redis_url = os.environ.get("EVONET_REDIS_URL", "").strip()
    s3_bucket = os.environ.get("EVONET_S3_BUCKET", "").strip()
    s3_endpoint = os.environ.get("EVONET_S3_ENDPOINT_URL", "").strip()
    vec_mode = os.environ.get("EVONET_VECTOR_BACKEND", "vaidb").strip().lower()
    qdrant_url = os.environ.get("EVONET_QDRANT_URL", "http://127.0.0.1:6333").strip()
    qdrant_key = os.environ.get("EVONET_QDRANT_API_KEY", "").strip()
    worker_role = os.environ.get("EVONET_WORKER_ROLE", "all").strip().lower() or "all"

    state: Any = PostgresStateBackend(db_url, auto_init=False) if db_url.startswith(("postgres://", "postgresql://")) else SQLiteLocalStateBackend(data_dir)
    coord: Any = RedisCoordBackend(redis_url) if redis_url.startswith(("redis://", "rediss://")) else InMemoryCoordBackend()
    storage: Any = (
        S3ArtifactStorage(s3_bucket, endpoint_url=s3_endpoint)
        if s3_bucket
        else LocalArtifactStorage(Path(data_dir) / "artifacts")
    )
    if vec_mode == "qdrant":
        vector: Any = QdrantVectorBackend(qdrant_url, api_key=qdrant_key)
    elif vec_mode == "pgvector":
        vector = PgVectorBackend(dsn=db_url)
    else:
        vector = LocalVAIDBVectorBackend()

    queue: Any = (
        RedisComputeQueue(redis_url)
        if redis_url.startswith(("redis://", "rediss://"))
        else SQLiteComputeQueue(Path(data_dir) / "compute_queue.db")
    )

    return ClusterRuntime(
        state=state,
        coord=coord,
        storage=storage,
        vector=vector,
        queue=queue,
        worker_role=worker_role,
    )
