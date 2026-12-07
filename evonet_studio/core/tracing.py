"""OpenTelemetry-compatible LLM Trace & Span Waterfall Store (Zero-Dependency Built-in Observability).

Provides Langfuse/LangSmith-style end-to-end tracing for Chat, RAG retrieval, Reranking,
DLP scanning, MCP tool calls, and Gateway completions:
- Persistent SQLite WAL storage (`data/traces.db`) with bounded retention.
- Nested parent/child spans (`trace_id` 32-hex, `span_id` 16-hex) with latency, tokens, and USD cost.
- Automatic secret-key redaction in span attributes.
- Exact OTLP/HTTP JSON (`resourceSpans`) export helper + optional background OTLP push
  when `EVONET_OTLP_ENDPOINT` is configured (SSRF-validated, bounded worker pool).
"""

from __future__ import annotations

import json
import os
import secrets
import sqlite3
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional

from evonet_studio.core.security_utils import validate_outbound_url

_SENSITIVE_ATTR_KEYS = ("api_key", "apikey", "token", "secret", "password", "authorization", "cookie")


def new_trace_id() -> str:
    """Generate a W3C Trace Context compatible 128-bit (32-hex) trace ID."""
    return secrets.token_hex(16)


def new_span_id() -> str:
    """Generate a W3C Trace Context compatible 64-bit (16-hex) span ID."""
    return secrets.token_hex(8)


def _sanitize_attributes(attrs: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    if not isinstance(attrs, dict):
        return {}
    clean: Dict[str, Any] = {}
    for k, v in attrs.items():
        ks = str(k)[:64]
        kl = ks.lower()
        if any(s in kl for s in _SENSITIVE_ATTR_KEYS):
            clean[ks] = "[REDACTED]"
            continue
        if isinstance(v, (int, float, bool)) or v is None:
            clean[ks] = v
        elif isinstance(v, str):
            clean[ks] = v[:500]
        else:
            try:
                clean[ks] = json.dumps(v, ensure_ascii=False, default=str)[:500]
            except Exception:
                clean[ks] = str(v)[:500]
    return clean


class ActiveSpan:
    """Mutable handle passed into `with trace_store.start_span(...) as span:`."""

    def __init__(
        self,
        *,
        trace_id: str,
        span_id: str,
        parent_span_id: Optional[str],
        name: str,
        kind: str,
        model: str,
        tenant_id: Optional[str],
        attributes: Dict[str, Any],
    ) -> None:
        self.trace_id = trace_id
        self.span_id = span_id
        self.parent_span_id = parent_span_id
        self.name = name
        self.kind = kind
        self.model = model
        self.tenant_id = tenant_id
        self.attributes = _sanitize_attributes(attributes)
        self.tokens_in: int = 0
        self.tokens_out: int = 0
        self.cost_usd: float = 0.0
        self.status: str = "ok"
        self.error: str = ""
        self.start_time_ms: int = int(time.time() * 1000)
        self._t0 = time.perf_counter()

    def set_attribute(self, key: str, value: Any) -> None:
        sanitized = _sanitize_attributes({key: value})
        self.attributes.update(sanitized)

    def set_usage(
        self,
        *,
        tokens_in: Optional[int] = None,
        tokens_out: Optional[int] = None,
        cost_usd: Optional[float] = None,
        model: Optional[str] = None,
    ) -> None:
        if tokens_in is not None:
            self.tokens_in = max(0, int(tokens_in))
        if tokens_out is not None:
            self.tokens_out = max(0, int(tokens_out))
        if cost_usd is not None:
            self.cost_usd = round(max(0.0, float(cost_usd)), 6)
        if model:
            self.model = str(model)

    def set_error(self, message: str) -> None:
        self.status = "error"
        self.error = str(message or "")[:500]


class TraceStore:
    """Thread-safe SQLite WAL LLM Trace Store with OTLP JSON export & bounded retention."""

    def __init__(
        self,
        db_path: Path,
        *,
        max_traces: int = 1000,
        otlp_endpoint: Optional[str] = None,
        service_name: str = "evonet-studio",
    ) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.max_traces = max(50, int(max_traces))
        self.service_name = service_name
        self._lock = threading.RLock()
        self._conn = sqlite3.connect(str(self.db_path), timeout=10.0, check_same_thread=False)
        self._conn.execute("PRAGMA journal_mode=WAL;")
        self._conn.execute("PRAGMA synchronous=NORMAL;")
        self._conn.execute("PRAGMA busy_timeout=5000;")
        self._init_schema()

        raw_otlp = (otlp_endpoint if otlp_endpoint is not None else os.environ.get("EVONET_OTLP_ENDPOINT", "")).strip()
        self.otlp_endpoint: Optional[str] = None
        if raw_otlp:
            try:
                self.otlp_endpoint = validate_outbound_url(raw_otlp, allow_private=True, field_name="otlp_endpoint")
            except ValueError:
                self.otlp_endpoint = None
        self._otlp_executor = ThreadPoolExecutor(max_workers=2, thread_name_prefix="evonet-otlp")
        self._otlp_pending = threading.BoundedSemaphore(64)

    def _init_schema(self) -> None:
        with self._lock:
            self._conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS traces (
                    trace_id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    model TEXT NOT NULL DEFAULT '',
                    tenant_id TEXT,
                    status TEXT NOT NULL DEFAULT 'ok',
                    start_time_ms INTEGER NOT NULL,
                    duration_ms REAL NOT NULL DEFAULT 0.0,
                    tokens_in INTEGER NOT NULL DEFAULT 0,
                    tokens_out INTEGER NOT NULL DEFAULT 0,
                    cost_usd REAL NOT NULL DEFAULT 0.0,
                    span_count INTEGER NOT NULL DEFAULT 0,
                    error TEXT NOT NULL DEFAULT ''
                );
                CREATE INDEX IF NOT EXISTS idx_traces_start ON traces(start_time_ms DESC);
                CREATE INDEX IF NOT EXISTS idx_traces_tenant ON traces(tenant_id, start_time_ms DESC);

                CREATE TABLE IF NOT EXISTS spans (
                    span_id TEXT PRIMARY KEY,
                    trace_id TEXT NOT NULL,
                    parent_span_id TEXT,
                    name TEXT NOT NULL,
                    kind TEXT NOT NULL DEFAULT 'internal',
                    model TEXT NOT NULL DEFAULT '',
                    tenant_id TEXT,
                    status TEXT NOT NULL DEFAULT 'ok',
                    error TEXT NOT NULL DEFAULT '',
                    start_time_ms INTEGER NOT NULL,
                    end_time_ms INTEGER NOT NULL,
                    duration_ms REAL NOT NULL,
                    tokens_in INTEGER NOT NULL DEFAULT 0,
                    tokens_out INTEGER NOT NULL DEFAULT 0,
                    cost_usd REAL NOT NULL DEFAULT 0.0,
                    attributes_json TEXT NOT NULL DEFAULT '{}'
                );
                CREATE INDEX IF NOT EXISTS idx_spans_trace ON spans(trace_id, start_time_ms ASC);
                """
            )
            self._conn.commit()

    @contextmanager
    def start_span(
        self,
        name: str,
        *,
        trace_id: Optional[str] = None,
        parent_span_id: Optional[str] = None,
        kind: str = "internal",
        model: str = "",
        tenant_id: Optional[str] = None,
        attributes: Optional[Dict[str, Any]] = None,
    ) -> Iterator[ActiveSpan]:
        span = ActiveSpan(
            trace_id=trace_id or new_trace_id(),
            span_id=new_span_id(),
            parent_span_id=parent_span_id,
            name=str(name),
            kind=str(kind or "internal"),
            model=str(model or ""),
            tenant_id=(str(tenant_id).strip() or None) if tenant_id else None,
            attributes=attributes or {},
        )
        try:
            yield span
        except Exception as exc:
            span.set_error(str(exc))
            raise
        finally:
            self.record_span(span)

    def record_span(self, span: ActiveSpan) -> Dict[str, Any]:
        duration_ms = round(max(0.0, (time.perf_counter() - span._t0) * 1000.0), 2)
        end_time_ms = max(span.start_time_ms, int(span.start_time_ms + duration_ms))
        attrs_json = json.dumps(_sanitize_attributes(span.attributes), ensure_ascii=False)
        with self._lock:
            self._conn.execute(
                """
                INSERT OR REPLACE INTO spans (
                    span_id, trace_id, parent_span_id, name, kind, model, tenant_id,
                    status, error, start_time_ms, end_time_ms, duration_ms,
                    tokens_in, tokens_out, cost_usd, attributes_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    span.span_id,
                    span.trace_id,
                    span.parent_span_id,
                    span.name,
                    span.kind,
                    span.model,
                    span.tenant_id,
                    span.status,
                    span.error,
                    span.start_time_ms,
                    end_time_ms,
                    duration_ms,
                    span.tokens_in,
                    span.tokens_out,
                    span.cost_usd,
                    attrs_json,
                ),
            )
            # Re-aggregate trace header row
            agg = self._conn.execute(
                """
                SELECT MIN(start_time_ms), MAX(end_time_ms), COUNT(*),
                       COALESCE(SUM(tokens_in), 0), COALESCE(SUM(tokens_out), 0),
                       COALESCE(SUM(cost_usd), 0.0)
                FROM spans WHERE trace_id = ?
                """,
                (span.trace_id,),
            ).fetchone()
            root_row = self._conn.execute(
                "SELECT name, model, tenant_id, status, error, duration_ms FROM spans WHERE trace_id = ? AND parent_span_id IS NULL ORDER BY start_time_ms ASC LIMIT 1",
                (span.trace_id,),
            ).fetchone()
            any_err = self._conn.execute(
                "SELECT error FROM spans WHERE trace_id = ? AND status = 'error' LIMIT 1",
                (span.trace_id,),
            ).fetchone()
            any_model = self._conn.execute(
                "SELECT model FROM spans WHERE trace_id = ? AND model != '' ORDER BY start_time_ms DESC LIMIT 1",
                (span.trace_id,),
            ).fetchone()

            t_start = int(agg[0] or span.start_time_ms) if agg else span.start_time_ms
            t_end = int(agg[1] or end_time_ms) if agg else end_time_ms
            span_count = int(agg[2] or 1) if agg else 1
            tot_in = int(agg[3] or 0) if agg else span.tokens_in
            tot_out = int(agg[4] or 0) if agg else span.tokens_out
            tot_cost = round(float(agg[5] or 0.0), 6) if agg else span.cost_usd

            t_name = str(root_row[0]) if root_row else span.name
            t_model = str((root_row[1] if root_row and root_row[1] else None) or (any_model[0] if any_model else "") or span.model)
            t_tenant = (root_row[2] if root_row and root_row[2] else None) or span.tenant_id
            t_status = "error" if any_err else (str(root_row[3]) if root_row else span.status)
            t_error = str(any_err[0]) if any_err else (str(root_row[4]) if root_row else span.error)
            t_dur = round(float(root_row[5]), 2) if (root_row and float(root_row[5]) >= float(t_end - t_start)) else round(float(max(duration_ms, t_end - t_start)), 2)

            self._conn.execute(
                """
                INSERT OR REPLACE INTO traces (
                    trace_id, name, model, tenant_id, status, start_time_ms,
                    duration_ms, tokens_in, tokens_out, cost_usd, span_count, error
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    span.trace_id,
                    t_name,
                    t_model,
                    t_tenant,
                    t_status,
                    t_start,
                    t_dur,
                    tot_in,
                    tot_out,
                    tot_cost,
                    span_count,
                    t_error,
                ),
            )
            self._prune_if_needed_locked()
            self._conn.commit()

        if self.otlp_endpoint and span.parent_span_id is None:
            self._dispatch_otlp_async(span.trace_id)

        return {
            "trace_id": span.trace_id,
            "span_id": span.span_id,
            "duration_ms": duration_ms,
            "status": span.status,
        }

    def _prune_if_needed_locked(self) -> None:
        row = self._conn.execute("SELECT COUNT(*) FROM traces").fetchone()
        total = int(row[0] or 0) if row else 0
        if total <= self.max_traces:
            return
        overflow = total - self.max_traces
        stale_ids = [
            r[0]
            for r in self._conn.execute(
                "SELECT trace_id FROM traces ORDER BY start_time_ms ASC LIMIT ?",
                (overflow,),
            ).fetchall()
        ]
        if stale_ids:
            qmarks = ",".join("?" for _ in stale_ids)
            self._conn.execute(f"DELETE FROM spans WHERE trace_id IN ({qmarks})", stale_ids)
            self._conn.execute(f"DELETE FROM traces WHERE trace_id IN ({qmarks})", stale_ids)

    def list_traces(
        self,
        *,
        limit: int = 50,
        model: Optional[str] = None,
        status: Optional[str] = None,
        tenant_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        cap = max(1, min(int(limit), 200))
        clauses: List[str] = []
        params: List[Any] = []
        if model:
            clauses.append("model LIKE ?")
            params.append(f"%{model.strip()}%")
        if status in ("ok", "error"):
            clauses.append("status = ?")
            params.append(status)
        if tenant_id:
            clauses.append("tenant_id = ?")
            params.append(tenant_id.strip())
        where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        with self._lock:
            rows = self._conn.execute(
                f"""
                SELECT trace_id, name, model, tenant_id, status, start_time_ms,
                       duration_ms, tokens_in, tokens_out, cost_usd, span_count, error
                FROM traces
                {where_sql}
                ORDER BY start_time_ms DESC
                LIMIT ?
                """,
                [*params, cap],
            ).fetchall()
        traces = [
            {
                "trace_id": str(r[0]),
                "name": str(r[1]),
                "model": str(r[2]),
                "tenant_id": r[3],
                "status": str(r[4]),
                "start_time_ms": int(r[5]),
                "duration_ms": float(r[6]),
                "tokens_in": int(r[7]),
                "tokens_out": int(r[8]),
                "total_tokens": int(r[7]) + int(r[8]),
                "cost_usd": round(float(r[9]), 6),
                "span_count": int(r[10]),
                "error": str(r[11]),
            }
            for r in rows
        ]
        durs = sorted(t["duration_ms"] for t in traces)
        p50 = durs[len(durs) // 2] if durs else 0.0
        p95 = durs[min(len(durs) - 1, int(len(durs) * 0.95))] if durs else 0.0
        return {
            "traces": traces,
            "summary": {
                "count": len(traces),
                "error_count": sum(1 for t in traces if t["status"] == "error"),
                "p50_ms": round(p50, 2),
                "p95_ms": round(p95, 2),
                "total_tokens": sum(t["total_tokens"] for t in traces),
                "total_cost_usd": round(sum(t["cost_usd"] for t in traces), 6),
                "otlp_enabled": bool(self.otlp_endpoint),
            },
        }

    def get_trace(self, trace_id: str) -> Optional[Dict[str, Any]]:
        tid = (trace_id or "").strip()
        if not tid:
            return None
        with self._lock:
            trow = self._conn.execute(
                """
                SELECT trace_id, name, model, tenant_id, status, start_time_ms,
                       duration_ms, tokens_in, tokens_out, cost_usd, span_count, error
                FROM traces WHERE trace_id = ?
                """,
                (tid,),
            ).fetchone()
            if not trow:
                return None
            srows = self._conn.execute(
                """
                SELECT span_id, trace_id, parent_span_id, name, kind, model, tenant_id,
                       status, error, start_time_ms, end_time_ms, duration_ms,
                       tokens_in, tokens_out, cost_usd, attributes_json
                FROM spans WHERE trace_id = ? ORDER BY start_time_ms ASC
                """,
                (tid,),
            ).fetchall()
        t_start = int(trow[5])
        spans = []
        for s in srows:
            try:
                attrs = json.loads(s[15] or "{}")
            except json.JSONDecodeError:
                attrs = {}
            spans.append(
                {
                    "span_id": str(s[0]),
                    "trace_id": str(s[1]),
                    "parent_span_id": s[2],
                    "name": str(s[3]),
                    "kind": str(s[4]),
                    "model": str(s[5]),
                    "tenant_id": s[6],
                    "status": str(s[7]),
                    "error": str(s[8]),
                    "start_time_ms": int(s[9]),
                    "end_time_ms": int(s[10]),
                    "offset_ms": max(0, int(s[9]) - t_start),
                    "duration_ms": float(s[11]),
                    "tokens_in": int(s[12]),
                    "tokens_out": int(s[13]),
                    "cost_usd": round(float(s[14]), 6),
                    "attributes": attrs,
                }
            )
        return {
            "trace_id": str(trow[0]),
            "name": str(trow[1]),
            "model": str(trow[2]),
            "tenant_id": trow[3],
            "status": str(trow[4]),
            "start_time_ms": t_start,
            "duration_ms": float(trow[6]),
            "tokens_in": int(trow[7]),
            "tokens_out": int(trow[8]),
            "total_tokens": int(trow[7]) + int(trow[8]),
            "cost_usd": round(float(trow[9]), 6),
            "span_count": int(trow[10]),
            "error": str(trow[11]),
            "spans": spans,
        }

    def export_otlp_payload(self, trace_id: str) -> Optional[Dict[str, Any]]:
        """Serialize a trace into standard OpenTelemetry OTLP/HTTP JSON (`resourceSpans`)."""
        tr = self.get_trace(trace_id)
        if not tr:
            return None

        def _otlp_kv(k: str, v: Any) -> Dict[str, Any]:
            if isinstance(v, bool):
                return {"key": k, "value": {"boolValue": v}}
            if isinstance(v, int):
                return {"key": k, "value": {"intValue": str(v)}}
            if isinstance(v, float):
                return {"key": k, "value": {"doubleValue": v}}
            return {"key": k, "value": {"stringValue": str(v)}}

        otlp_spans = []
        for s in tr["spans"]:
            attrs = [
                _otlp_kv("gen_ai.request.model", s["model"]),
                _otlp_kv("gen_ai.usage.input_tokens", s["tokens_in"]),
                _otlp_kv("gen_ai.usage.output_tokens", s["tokens_out"]),
                _otlp_kv("evonet.cost_usd", s["cost_usd"]),
            ]
            if s["tenant_id"]:
                attrs.append(_otlp_kv("evonet.tenant_id", s["tenant_id"]))
            for ak, av in (s.get("attributes") or {}).items():
                attrs.append(_otlp_kv(f"evonet.{ak}", av))
            otlp_spans.append(
                {
                    "traceId": s["trace_id"],
                    "spanId": s["span_id"],
                    "parentSpanId": s["parent_span_id"] or "",
                    "name": s["name"],
                    "kind": 2 if s["kind"] == "server" else (3 if s["kind"] == "client" else 1),
                    "startTimeUnixNano": str(int(s["start_time_ms"]) * 1_000_000),
                    "endTimeUnixNano": str(int(s["end_time_ms"]) * 1_000_000),
                    "attributes": attrs,
                    "status": {
                        "code": 2 if s["status"] == "error" else 1,
                        "message": s["error"],
                    },
                }
            )
        return {
            "resourceSpans": [
                {
                    "resource": {
                        "attributes": [
                            {"key": "service.name", "value": {"stringValue": self.service_name}},
                            {"key": "service.version", "value": {"stringValue": "3.0.0"}},
                        ]
                    },
                    "scopeSpans": [
                        {
                            "scope": {"name": "evonet_studio.tracing", "version": "3.0.0"},
                            "spans": otlp_spans,
                        }
                    ],
                }
            ]
        }

    def _dispatch_otlp_async(self, trace_id: str) -> None:
        if not self.otlp_endpoint:
            return
        payload = self.export_otlp_payload(trace_id)
        if not payload:
            return
        if not self._otlp_pending.acquire(blocking=False):
            return
        url = self.otlp_endpoint

        def _send() -> None:
            try:
                import httpx

                httpx.post(url, json=payload, headers={"Content-Type": "application/json"}, timeout=5.0, follow_redirects=False)
            except Exception:
                pass
            finally:
                try:
                    self._otlp_pending.release()
                except ValueError:
                    pass

        try:
            self._otlp_executor.submit(_send)
        except RuntimeError:
            try:
                self._otlp_pending.release()
            except ValueError:
                pass

    def purge(self) -> int:
        with self._lock:
            row = self._conn.execute("SELECT COUNT(*) FROM traces").fetchone()
            n = int(row[0] or 0) if row else 0
            self._conn.execute("DELETE FROM spans")
            self._conn.execute("DELETE FROM traces")
            self._conn.commit()
            return n

    def close(self) -> None:
        try:
            self._otlp_executor.shutdown(wait=False)
        except Exception:
            pass
        with self._lock:
            try:
                self._conn.close()
            except Exception:
                pass
