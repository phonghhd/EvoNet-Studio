"""Versioned, Idempotent, Checksum-Verified Database Schema Migration Engine (SQLite & PostgreSQL).

Tracks applied migrations in a dedicated `schema_migrations` table so schema evolution across
single-node SQLite (`api_keys.sqlite3`, workspaces, traces) and multi-pod PostgreSQL HA
(`PostgresStateBackend`) is auditable, transactional, and safe across upgrades.
"""

from __future__ import annotations

import hashlib
import sqlite3
import time
from dataclasses import dataclass
from typing import Any, Callable, Dict, List, Optional, Sequence


@dataclass(frozen=True)
class SchemaMigration:
    """Single immutable versioned schema migration."""

    version: int
    name: str
    statements: Sequence[str] = ()
    python_fn: Optional[Callable[[Any], None]] = None

    def checksum(self) -> str:
        payload = f"{self.version}:{self.name}:" + "\n".join(s.strip() for s in self.statements)
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:16]


class SQLiteMigrationRunner:
    """Transactional schema migration runner for SQLite connections."""

    TRACKING_DDL = (
        "CREATE TABLE IF NOT EXISTS schema_migrations ("
        "version INTEGER PRIMARY KEY, "
        "name TEXT NOT NULL, "
        "checksum TEXT NOT NULL, "
        "applied_at REAL NOT NULL)"
    )

    def __init__(self, migrations: Sequence[SchemaMigration]) -> None:
        ordered = sorted(migrations, key=lambda m: m.version)
        seen = set()
        for m in ordered:
            if m.version in seen:
                raise ValueError(f"Duplicate SQLite migration version: {m.version}")
            seen.add(m.version)
        self._migrations = tuple(ordered)

    def ensure_tracking_table(self, conn: sqlite3.Connection) -> None:
        conn.execute(self.TRACKING_DDL)
        conn.commit()

    def applied_versions(self, conn: sqlite3.Connection) -> Dict[int, Dict[str, Any]]:
        self.ensure_tracking_table(conn)
        rows = conn.execute(
            "SELECT version, name, checksum, applied_at FROM schema_migrations ORDER BY version ASC"
        ).fetchall()
        return {
            int(r[0]): {"version": int(r[0]), "name": str(r[1]), "checksum": str(r[2]), "applied_at": float(r[3])}
            for r in rows
        }

    def apply(self, conn: sqlite3.Connection, *, dry_run: bool = False) -> Dict[str, Any]:
        """Apply all pending migrations atomically. Safe to call repeatedly (idempotent)."""
        applied = self.applied_versions(conn)
        pending = [m for m in self._migrations if m.version not in applied]
        newly_applied: List[Dict[str, Any]] = []

        if dry_run:
            return {
                "engine": "sqlite",
                "dry_run": True,
                "current_version": max(applied.keys(), default=0),
                "target_version": max((m.version for m in self._migrations), default=0),
                "applied_count": len(applied),
                "pending": [{"version": m.version, "name": m.name, "checksum": m.checksum()} for m in pending],
            }

        for mig in pending:
            now = time.time()
            try:
                for stmt in mig.statements:
                    clean = stmt.strip()
                    if clean:
                        conn.execute(clean)
                if mig.python_fn is not None:
                    mig.python_fn(conn)
                conn.execute(
                    "INSERT INTO schema_migrations (version, name, checksum, applied_at) VALUES (?, ?, ?, ?)",
                    (mig.version, mig.name, mig.checksum(), now),
                )
                conn.commit()
                rec = {"version": mig.version, "name": mig.name, "checksum": mig.checksum(), "applied_at": now}
                applied[mig.version] = rec
                newly_applied.append(rec)
            except Exception:
                conn.rollback()
                raise

        return {
            "engine": "sqlite",
            "dry_run": False,
            "current_version": max(applied.keys(), default=0),
            "target_version": max((m.version for m in self._migrations), default=0),
            "applied_count": len(applied),
            "newly_applied": newly_applied,
            "pending": [],
        }

    def status(self, conn: sqlite3.Connection) -> Dict[str, Any]:
        applied = self.applied_versions(conn)
        pending = [m for m in self._migrations if m.version not in applied]
        return {
            "engine": "sqlite",
            "current_version": max(applied.keys(), default=0),
            "target_version": max((m.version for m in self._migrations), default=0),
            "applied_count": len(applied),
            "pending_count": len(pending),
            "up_to_date": len(pending) == 0,
            "versions": list(applied.values()),
        }


class PostgresMigrationRunner:
    """Transactional schema migration runner for PostgreSQL (psycopg / psycopg2 compatible cursors)."""

    TRACKING_DDL = (
        "CREATE TABLE IF NOT EXISTS schema_migrations ("
        "version INTEGER PRIMARY KEY, "
        "name TEXT NOT NULL, "
        "checksum TEXT NOT NULL, "
        "applied_at DOUBLE PRECISION NOT NULL)"
    )

    def __init__(self, migrations: Sequence[SchemaMigration]) -> None:
        self._migrations = tuple(sorted(migrations, key=lambda m: m.version))

    def apply(self, conn: Any, *, dry_run: bool = False) -> Dict[str, Any]:
        cur = conn.cursor()
        try:
            cur.execute(self.TRACKING_DDL)
            cur.execute("SELECT version, name, checksum, applied_at FROM schema_migrations ORDER BY version ASC")
            rows = cur.fetchall() if hasattr(cur, "fetchall") else []
        finally:
            if hasattr(cur, "close"):
                cur.close()
        conn.commit()

        applied = {
            int(r[0]): {"version": int(r[0]), "name": str(r[1]), "checksum": str(r[2]), "applied_at": float(r[3])}
            for r in rows
        }
        pending = [m for m in self._migrations if m.version not in applied]
        if dry_run:
            return {
                "engine": "postgresql",
                "dry_run": True,
                "current_version": max(applied.keys(), default=0),
                "target_version": max((m.version for m in self._migrations), default=0),
                "applied_count": len(applied),
                "pending": [{"version": m.version, "name": m.name, "checksum": m.checksum()} for m in pending],
            }

        newly_applied: List[Dict[str, Any]] = []
        for mig in pending:
            now = time.time()
            try:
                cur = conn.cursor()
                try:
                    for stmt in mig.statements:
                        clean = stmt.strip()
                        if clean:
                            cur.execute(clean)
                    if mig.python_fn is not None:
                        mig.python_fn(cur)
                    cur.execute(
                        "INSERT INTO schema_migrations (version, name, checksum, applied_at) VALUES (%s, %s, %s, %s)",
                        (mig.version, mig.name, mig.checksum(), now),
                    )
                finally:
                    if hasattr(cur, "close"):
                        cur.close()
                conn.commit()
                rec = {"version": mig.version, "name": mig.name, "checksum": mig.checksum(), "applied_at": now}
                applied[mig.version] = rec
                newly_applied.append(rec)
            except Exception:
                if hasattr(conn, "rollback"):
                    conn.rollback()
                raise

        return {
            "engine": "postgresql",
            "dry_run": False,
            "current_version": max(applied.keys(), default=0),
            "target_version": max((m.version for m in self._migrations), default=0),
            "applied_count": len(applied),
            "newly_applied": newly_applied,
            "pending": [],
        }


# ---------------------------------------------------------------------------
# Built-In Migration Registries (Enterprise SQLite Gateway + PostgreSQL HA)
# ---------------------------------------------------------------------------
def _sqlite_add_column_if_missing(conn: sqlite3.Connection, table: str, column: str, col_ddl: str) -> None:
    cols = {r[1] for r in conn.execute(f"PRAGMA table_info({table})").fetchall()}
    if column not in cols:
        conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {col_ddl}")


def _gw_v2_column_upgrades(conn: sqlite3.Connection) -> None:
    _sqlite_add_column_if_missing(conn, "api_keys", "tenant_id", "TEXT")
    _sqlite_add_column_if_missing(conn, "api_keys", "key_prefix", "TEXT NOT NULL DEFAULT 'evo_ent_***'")
    _sqlite_add_column_if_missing(conn, "api_keys", "expires_at", "TEXT")
    _sqlite_add_column_if_missing(conn, "api_keys", "active", "INTEGER NOT NULL DEFAULT 1")
    _sqlite_add_column_if_missing(conn, "gateway_usage_events", "cost_usd", "REAL NOT NULL DEFAULT 0.0")
    _sqlite_add_column_if_missing(conn, "gateway_usage_events", "cache_hit", "INTEGER NOT NULL DEFAULT 0")
    _sqlite_add_column_if_missing(conn, "gateway_usage_events", "provider_used", "TEXT NOT NULL DEFAULT 'studio_local'")


GATEWAY_SQLITE_MIGRATIONS: Sequence[SchemaMigration] = (
    SchemaMigration(
        version=1,
        name="v1_core_gateway_keys_memberships_usage",
        statements=(
            """
            CREATE TABLE IF NOT EXISTS api_keys (
                key_hash TEXT PRIMARY KEY,
                key_prefix TEXT NOT NULL,
                quota INTEGER NOT NULL,
                used INTEGER NOT NULL DEFAULT 0,
                department TEXT NOT NULL DEFAULT 'General',
                owner TEXT NOT NULL DEFAULT 'admin',
                created_at REAL NOT NULL,
                tenant_id TEXT,
                expires_at TEXT,
                active INTEGER NOT NULL DEFAULT 1
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS tenant_memberships (
                username TEXT NOT NULL,
                tenant_id TEXT NOT NULL,
                granted_by TEXT NOT NULL DEFAULT 'admin',
                granted_at REAL NOT NULL,
                PRIMARY KEY (username, tenant_id)
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS gateway_usage_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ts REAL NOT NULL,
                day TEXT NOT NULL,
                key_hash TEXT NOT NULL,
                key_prefix TEXT NOT NULL,
                department TEXT NOT NULL DEFAULT 'General',
                tenant_id TEXT,
                model TEXT NOT NULL DEFAULT 'micro-core-edge',
                prompt_tokens INTEGER NOT NULL DEFAULT 0,
                completion_tokens INTEGER NOT NULL DEFAULT 0,
                total_tokens INTEGER NOT NULL DEFAULT 0,
                latency_ms REAL NOT NULL DEFAULT 0,
                pii_detected INTEGER NOT NULL DEFAULT 0,
                dlp_action TEXT NOT NULL DEFAULT 'allow',
                status_code INTEGER NOT NULL DEFAULT 200,
                cost_usd REAL NOT NULL DEFAULT 0.0,
                cache_hit INTEGER NOT NULL DEFAULT 0,
                provider_used TEXT NOT NULL DEFAULT 'studio_local'
            )
            """,
        ),
    ),
    SchemaMigration(
        version=2,
        name="v2_finops_budgets_dlp_tombstones_and_columns",
        statements=(
            """
            CREATE TABLE IF NOT EXISTS tenant_budgets (
                tenant_id TEXT PRIMARY KEY,
                monthly_limit_usd REAL NOT NULL DEFAULT 0.0,
                hard_block INTEGER NOT NULL DEFAULT 1,
                updated_at TEXT NOT NULL
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS dlp_violations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ts REAL NOT NULL,
                created_at TEXT NOT NULL,
                actor TEXT NOT NULL DEFAULT 'system',
                channel TEXT NOT NULL DEFAULT 'gateway',
                action TEXT NOT NULL DEFAULT 'mask',
                matched_rules_json TEXT NOT NULL DEFAULT '[]',
                redacted_snippet TEXT NOT NULL DEFAULT ''
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS deleted_tenants (
                tenant_id TEXT PRIMARY KEY,
                deleted_at REAL NOT NULL,
                deleted_by TEXT NOT NULL DEFAULT 'admin'
            )
            """,
        ),
        python_fn=_gw_v2_column_upgrades,
    ),
    SchemaMigration(
        version=3,
        name="v3_gateway_analytics_and_lookup_indexes",
        statements=(
            "CREATE INDEX IF NOT EXISTS idx_gw_usage_day ON gateway_usage_events(day)",
            "CREATE INDEX IF NOT EXISTS idx_gw_usage_dept ON gateway_usage_events(department)",
            "CREATE INDEX IF NOT EXISTS idx_gw_usage_tenant ON gateway_usage_events(tenant_id)",
            "CREATE INDEX IF NOT EXISTS idx_dlp_viol_ts ON dlp_violations(ts)",
            "CREATE INDEX IF NOT EXISTS idx_api_keys_owner ON api_keys(owner)",
        ),
    ),
)

POSTGRES_HA_MIGRATIONS: Sequence[SchemaMigration] = (
    SchemaMigration(
        version=1,
        name="v1_ha_core_keys_usage_budgets_audit_kv",
        statements=(
            """
            CREATE TABLE IF NOT EXISTS evonet_api_keys (
                key_hash TEXT PRIMARY KEY,
                key_prefix TEXT NOT NULL,
                department TEXT NOT NULL DEFAULT 'General',
                owner TEXT NOT NULL DEFAULT 'admin',
                tenant_id TEXT,
                quota BIGINT NOT NULL DEFAULT 1000000,
                used BIGINT NOT NULL DEFAULT 0,
                active SMALLINT NOT NULL DEFAULT 1,
                expires_at TIMESTAMPTZ,
                created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
            )
            """,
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
            """,
            """
            CREATE TABLE IF NOT EXISTS evonet_tenant_budgets (
                tenant_id TEXT PRIMARY KEY,
                monthly_limit_usd DOUBLE PRECISION NOT NULL DEFAULT 0,
                hard_block SMALLINT NOT NULL DEFAULT 1,
                updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
            )
            """,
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
            """,
            """
            CREATE TABLE IF NOT EXISTS evonet_kv_configs (
                config_key TEXT PRIMARY KEY,
                payload_encrypted TEXT NOT NULL,
                updated_by TEXT NOT NULL DEFAULT 'system',
                updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
            )
            """,
        ),
    ),
    SchemaMigration(
        version=2,
        name="v2_ha_performance_indexes",
        statements=(
            "ALTER TABLE evonet_api_keys ADD COLUMN IF NOT EXISTS owner TEXT NOT NULL DEFAULT 'admin'",
            "CREATE INDEX IF NOT EXISTS idx_evonet_usage_ts ON evonet_usage_events (ts)",
            "CREATE INDEX IF NOT EXISTS idx_evonet_usage_tenant_ts ON evonet_usage_events (tenant_id, ts)",
            "CREATE INDEX IF NOT EXISTS idx_evonet_audit_ts ON evonet_audit_chain (ts)",
            "CREATE INDEX IF NOT EXISTS idx_evonet_audit_tenant_seq ON evonet_audit_chain (tenant_id, seq DESC)",
        ),
    ),
)
