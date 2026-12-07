"""Web Shell, Health, Monitor, System Utilities, and Async Job SSE routes."""

from __future__ import annotations

import json
import re
import secrets
import time
from pathlib import Path
from typing import Any, Dict, List, Optional
from urllib.parse import quote, urlparse

import anyio
from fastapi import APIRouter, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, PlainTextResponse, RedirectResponse, StreamingResponse

from evonet_studio.api.schemas import *  # noqa: F401, F403
from evonet_studio.api.routes._shared import (
    WEB_DIR,
    StudioRouteContext,
    _CHAT_INFER_EXECUTOR,
    _SAFE_HF_MODEL_RE,
    _SAFE_IDENTIFIER_RE,
    _SAFE_OLLAMA_NAME_RE,
    _SAFE_TASK_RE,
    _read_upload_bounded,
    _sse_frame,
    _validate_external_base_url,
)
from evonet_studio.core.edition import resolve_studio_access_urls


def build_system_router(rctx: StudioRouteContext) -> APIRouter:
    """Build and wire the `system` APIRouter."""
    router = APIRouter()
    app = rctx.app
    studio_engine = rctx.studio_engine
    telemetry = rctx.telemetry
    edition = rctx.edition
    runtime_controller = rctx.runtime_controller
    public_key_hex = rctx.public_key_hex
    portal_http_request = rctx.portal_http_request
    portal_callback_handler = rctx.portal_callback_handler
    _guard_path = rctx.guard_path
    _guard_write_path = rctx.guard_write_path
    _guard_identifier = rctx.guard_identifier
    _guard_model_or_path = rctx.guard_model_or_path

    # ------------------------------------------------------------------
    # Web Shell & Health / Metrics
    # ------------------------------------------------------------------
    @router.get("/", include_in_schema=False)
    async def serve_studio_index():
        index_file = WEB_DIR / "index.html"
        if not index_file.exists():
            return PlainTextResponse("EvoNet-Studio web assets missing.", status_code=500)
        return FileResponse(str(index_file), media_type="text/html; charset=utf-8")

    @router.get("/health")
    async def health() -> Dict[str, Any]:
        return {"status": "ok", "edition": edition, "studio": "EvoNet-Studio Pro v2"}

    @router.get("/api/metrics", response_class=PlainTextResponse)
    async def prometheus_metrics() -> str:
        return telemetry.xuat_prometheus()

    @router.get("/api/files/catalog")
    def api_files_catalog() -> Dict[str, Any]:
        return studio_engine.config.list_workspace_files()

    @router.get("/api/files/download")
    def api_files_download(path: str):
        try:
            safe_file = studio_engine.config.resolve_download_path(path)
        except ValueError as exc:
            raise HTTPException(status_code=403, detail=str(exc))
        except FileNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc))
        return FileResponse(str(safe_file), filename=safe_file.name, media_type="application/octet-stream")

    # ------------------------------------------------------------------
    # 1. Overview & Monitor
    # ------------------------------------------------------------------
    @router.get("/api/overview")
    def api_overview(request: Request) -> Dict[str, Any]:
        data = studio_engine.get_overview()
        data["edition"] = edition
        pub_url = ""
        ops = getattr(app.state, "ops_manager", None)
        if ops is not None and hasattr(ops, "get_network_config"):
            try:
                pub_url = str(ops.get_network_config().get("public_url") or "")
            except Exception:
                pub_url = ""
        data["network"] = resolve_studio_access_urls(str(request.base_url), public_url=pub_url)
        return data

    @router.get("/api/monitor/stats")
    def api_monitor_stats() -> Dict[str, Any]:
        return studio_engine.monitor.get_system_stats()

    @router.get("/api/monitor/diagnostics")
    def api_monitor_diagnostics() -> Dict[str, Any]:
        return studio_engine.monitor.get_diagnostics()

    @router.get("/api/monitor/status-map")
    def api_monitor_status_map() -> Dict[str, Any]:
        return studio_engine.monitor.get_status_map()

    @router.get("/api/system/discover-runtimes")
    async def api_system_discover_runtimes() -> Dict[str, Any]:
        return await anyio.to_thread.run_sync(studio_engine.monitor.discover_local_runtimes)

    @router.get("/api/system/doctor")
    async def api_system_doctor(check_network: bool = True) -> Dict[str, Any]:
        return await anyio.to_thread.run_sync(lambda: studio_engine.monitor.run_doctor(check_network=check_network))

    @router.post("/api/system/free-memory")
    async def api_system_free_memory() -> Dict[str, Any]:
        return await anyio.to_thread.run_sync(studio_engine.free_memory)

    @router.get("/api/system/gpu-scheduler")
    def api_system_gpu_scheduler() -> Dict[str, Any]:
        return studio_engine.jobs.gpu_scheduler.status()

    @router.get("/api/system/cluster-status")
    def api_system_cluster_status() -> Dict[str, Any]:
        return studio_engine.cluster.status_summary()

    @router.post("/api/training/distributed/plan")
    def api_training_distributed_plan(req: DistributedTrainingPlanReq) -> Dict[str, Any]:
        from evonet_studio.core.cluster_backends import DistributedTrainingLauncher

        try:
            return DistributedTrainingLauncher.build_plan(
                backend=req.backend,
                model_name=req.model_name,
                dataset_path=req.dataset_path,
                output_dir=req.output_dir,
                num_nodes=req.num_nodes,
                gpus_per_node=req.gpus_per_node,
                master_addr=req.master_addr,
                master_port=req.master_port,
                image=req.image,
                namespace=req.namespace,
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    # ------------------------------------------------------------------
    # Async Jobs & SSE Streaming
    # ------------------------------------------------------------------
    _ADMIN_ONLY_JOB_TYPES = frozenset({"install_runtime"})

    def _is_non_admin_enterprise(request: Request) -> bool:
        ent_user = getattr(request.state, "user", None)
        return isinstance(ent_user, dict) and str(ent_user.get("role") or "") != "admin"

    @router.get("/api/jobs")
    def api_list_jobs(request: Request, job_type: Optional[str] = None, limit: int = 50) -> Dict[str, Any]:
        excl = set(_ADMIN_ONLY_JOB_TYPES) if _is_non_admin_enterprise(request) else None
        return {"jobs": studio_engine.jobs.list_jobs(job_type=job_type, limit=limit, exclude_job_types=excl)}

    @router.get("/api/jobs/{job_id}")
    def api_get_job(job_id: str, request: Request) -> Dict[str, Any]:
        job = studio_engine.jobs.get(job_id)
        if job is None:
            raise HTTPException(status_code=404, detail=f"Job '{job_id}' not found.")
        if _is_non_admin_enterprise(request) and job.job_type in _ADMIN_ONLY_JOB_TYPES:
            raise HTTPException(status_code=403, detail="Admin role required to inspect this job.")
        return job.to_dict(include_logs=True, sanitize_secrets=True)

    @router.post("/api/jobs/{job_id}/cancel")
    def api_cancel_job(job_id: str, request: Request) -> Dict[str, Any]:
        job = studio_engine.jobs.get(job_id)
        if job is None:
            raise HTTPException(status_code=404, detail=f"Job '{job_id}' not found.")
        if _is_non_admin_enterprise(request) and job.job_type in _ADMIN_ONLY_JOB_TYPES:
            raise HTTPException(status_code=403, detail="Admin role required to cancel this job.")
        ok = studio_engine.jobs.cancel(job_id)
        if not ok:
            raise HTTPException(status_code=404, detail=f"Job '{job_id}' not found.")
        return {"status": "cancel_requested", "job_id": job_id}

    @router.get("/api/jobs/{job_id}/stream")
    async def api_stream_job(job_id: str, request: Request):
        job = studio_engine.jobs.get(job_id)
        if job is None:
            raise HTTPException(status_code=404, detail=f"Job '{job_id}' not found.")
        if _is_non_admin_enterprise(request) and job.job_type in _ADMIN_ONLY_JOB_TYPES:
            raise HTTPException(status_code=403, detail="Admin role required to stream this job.")

        async def _gen():
            async for event_name, payload in studio_engine.jobs.astream_events(job_id):
                if event_name == "done" and isinstance(payload, dict):
                    handoff_code = app.state._install_handoff_codes.pop(job_id, None)
                    if handoff_code and isinstance(payload.get("result"), dict):
                        payload = dict(payload)
                        res_copy = dict(payload["result"])
                        res_copy["handoff_code"] = handoff_code
                        payload["result"] = res_copy
                yield _sse_frame(event_name, payload)

        return StreamingResponse(_gen(), media_type="text/event-stream")

    # ------------------------------------------------------------------
    # LLM Observability & OpenTelemetry Trace Waterfall
    # ------------------------------------------------------------------
    @router.get("/api/traces")
    def api_list_traces(
        limit: int = 50,
        model: Optional[str] = None,
        status: Optional[str] = None,
        tenant_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        return studio_engine.traces.list_traces(
            limit=limit,
            model=model,
            status=status,
            tenant_id=tenant_id,
        )

    @router.get("/api/traces/{trace_id}")
    def api_get_trace(trace_id: str, format: str = "json") -> Dict[str, Any]:
        if format.strip().lower() == "otlp":
            otlp = studio_engine.traces.export_otlp_payload(trace_id)
            if otlp is None:
                raise HTTPException(status_code=404, detail=f"Trace '{trace_id}' not found.")
            return otlp
        tr = studio_engine.traces.get_trace(trace_id)
        if tr is None:
            raise HTTPException(status_code=404, detail=f"Trace '{trace_id}' not found.")
        return tr

    @router.delete("/api/traces")
    def api_purge_traces(request: Request) -> Dict[str, Any]:
        if _is_non_admin_enterprise(request):
            raise HTTPException(status_code=403, detail="Admin role required to purge traces.")
        removed = studio_engine.traces.purge()
        return {"status": "purged", "deleted_traces": removed}

    return router
