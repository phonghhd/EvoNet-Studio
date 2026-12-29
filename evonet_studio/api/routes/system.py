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
        data["strict_production"] = bool(studio_engine.config.strict_production)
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

    @router.get("/api/system/hardware")
    def api_system_hardware() -> Dict[str, Any]:
        from evonet_studio.core.hardware import resolve_runtime_policy
        from evonet_studio.core.model_catalog import detect_local_inference_capabilities

        stats = studio_engine.monitor.get_system_stats()
        topo = studio_engine.monitor.get_accelerator_topology()
        policy = resolve_runtime_policy(topo)
        return {
            "accelerator": topo.to_dict(),
            "hardware_profile": studio_engine.monitor.classify_hardware_profile(stats),
            "runtime_policy": policy.to_dict(),
            "gpu_scheduler": studio_engine.jobs.gpu_scheduler.status(),
            "capabilities": detect_local_inference_capabilities(),
        }

    @router.get("/api/system/gpu-scheduler")
    def api_system_gpu_scheduler() -> Dict[str, Any]:
        return studio_engine.jobs.gpu_scheduler.status()

    @router.get("/api/system/cluster-status")
    def api_system_cluster_status() -> Dict[str, Any]:
        return studio_engine.cluster.status_summary()

    @router.get("/api/system/production-readiness")
    def api_system_production_readiness() -> Dict[str, Any]:
        """Evaluate whether EvoNet-Studio is running on 100% real models/embeddings/toolchains with zero fake fallbacks."""
        loaded_info = getattr(studio_engine.agents, "loaded_model_info", {}) or {}
        loaded_backend = str(loaded_info.get("backend") or "none")
        llm_connected = bool(
            loaded_backend.startswith(("transformers", "api:", "mlx"))
            or getattr(studio_engine.agents, "api_llm_wrapper", None) is not None
            or getattr(studio_engine.agents, "mlx_runtime", None) is not None
            or getattr(studio_engine.agents, "loaded_chat_model", None) is not None
        )

        rag_embed = studio_engine.rag.get_embedding_status()
        rag_semantic_real = bool(rag_embed.get("is_semantic_real", False))

        export_tc = studio_engine.deploy.get_export_toolchain_status()
        export_ready = bool(
            export_tc.get("gguf", {}).get("cuda_free_ready")
            or export_tc.get("onnx", {}).get("optimum_cli")
            or export_tc.get("onnx", {}).get("optimum_python")
        )

        prod_model = studio_engine.deploy.resolve_production_model()
        has_prod_model = bool(prod_model and prod_model.get("artifact_path"))

        cluster_q = studio_engine.cluster.queue
        active_workers = cluster_q.list_workers() if cluster_q is not None else []
        worker_role = studio_engine.cluster.worker_role
        worker_ready = True if worker_role != "api_only" else len(active_workers) > 0

        strict_on = bool(studio_engine.config.strict_production)
        checks = [
            {
                "id": "real_llm",
                "label": "Mô hình LLM thật (Ollama / vLLM / API / HF / MLX)",
                "ok": llm_connected,
                "detail": f"Backend: {loaded_backend} ({loaded_info.get('model') or 'chưa nạp'})",
                "fix": "Kết nối Ollama/vLLM/Gemini/OpenAI hoặc tải model HF/MLX thật trong tab Chat & Agents.",
            },
            {
                "id": "real_rag_embedding",
                "label": "RAG Semantic Dense Embedding (Không dùng hash_fallback)",
                "ok": rag_semantic_real,
                "detail": f"Provider: {rag_embed.get('provider')} • Mode: {rag_embed.get('mode')}",
                "fix": "Chạy POST /api/rag/embedding/setup (multilingual-e5-small-int8 / bge-m3-int8) hoặc đặt EVONET_EMBEDDING_PROVIDER=ollama.",
            },
            {
                "id": "production_baseline",
                "label": "Model @production trong Registry (Cho Eval Gate thật)",
                "ok": has_prod_model,
                "detail": f"{prod_model.get('name')}@{prod_model.get('version')}" if has_prod_model else "Chưa promote mô hình @production",
                "fix": "Đăng ký checkpoint thật và Promote alias `@production` trong Model Registry.",
            },
            {
                "id": "export_toolchains",
                "label": "Toolchain Export thật (llama.cpp GGUF / Optimum ONNX)",
                "ok": export_ready,
                "detail": f"llama.cpp={export_tc['gguf']['llama_cpp_converter']} • optimum={export_tc['onnx']['optimum_cli'] or export_tc['onnx']['optimum_python']}",
                "fix": "Cài `llama.cpp` (EVONET_LLAMA_CPP_DIR) hoặc `pip install optimum[onnxruntime]`.",
            },
            {
                "id": "compute_workers",
                "label": "Cluster Compute Worker Pool",
                "ok": worker_ready,
                "detail": f"role={worker_role} • active_workers={len(active_workers)}",
                "fix": "Khởi chạy `python -m evonet_studio.workers.compute_worker` trên GPU/TPU worker pod khi `EVONET_WORKER_ROLE=api_only`.",
            },
            {
                "id": "strict_production_mode",
                "label": "Chế độ Strict Production (Cấm toàn bộ fallback giả)",
                "ok": strict_on,
                "detail": "EVONET_STRICT_PRODUCTION=true" if strict_on else "Dev/Demo mode (cho phép fallback offline)",
                "fix": "Đặt `EVONET_STRICT_PRODUCTION=true` khi triển khai Production.",
            },
        ]
        passed = sum(1 for c in checks if c["ok"])
        ready_score = int(round((passed / len(checks)) * 100))
        blockers = [c["fix"] for c in checks if not c["ok"]]
        return {
            "strict_production": strict_on,
            "is_production_ready": bool(llm_connected and rag_semantic_real and worker_ready),
            "ready_score": ready_score,
            "passed_checks": passed,
            "total_checks": len(checks),
            "worker_role": worker_role,
            "active_workers": len(active_workers),
            "checks": checks,
            "blockers": blockers,
        }

    @router.get("/api/cluster/workers")
    def api_cluster_workers() -> Dict[str, Any]:
        q = studio_engine.cluster.queue
        workers = q.list_workers() if q is not None else []
        return {
            "worker_role": studio_engine.cluster.worker_role,
            "queue": q.status() if q is not None else {"backend": "none"},
            "workers": workers,
        }

    _ALLOWED_CLUSTER_JOB_TYPES = frozenset(
        {"train", "sft", "cpt", "dpo", "cdpo", "simpo", "orpo", "kto", "grpo", "safeloop"}
    )
    _ALLOWED_CLUSTER_ACCELS = frozenset(
        {"any", "auto", "cuda", "rocm", "mps", "xpu", "tpu", "tpu_xla", "neuron", "cpu"}
    )
    _ALLOWED_CLUSTER_SPEC_KEYS = frozenset(
        {
            "model_name",
            "dataset_path",
            "output_dir",
            "experiments_dir",
            "task",
            "epochs",
            "batch_size",
            "lr",
            "learning_rate",
            "lora_rank",
            "lora_alpha",
            "warmup_steps",
            "max_seq_length",
            "use_rslora",
            "use_dora",
            "accel_mode",
            "beta",
            "use_offline",
            "offline_mode",
            "scan_data_defense",
            "is_vision",
            "is_bitnet",
            "is_distributed",
            "is_agent",
            "tool_format",
            "chat_template",
            "train_on_responses_only",
            "use_chunked_ce",
            "use_sequence_packing",
            "use_galore",
            "training_backend",
            "strict_hardware_check",
            "lora_path",
            "adapter_path",
            "resume_from_checkpoint",
            "tpu_spmd",
            "tpu_fsdp",
            "tpu_model_parallel",
            "tpu_mesh_shape",
        }
    )

    @router.post("/api/cluster/jobs/enqueue")
    def api_cluster_enqueue_job(req: ClusterJobEnqueueReq) -> Dict[str, Any]:
        q = studio_engine.cluster.queue
        if q is None:
            raise HTTPException(status_code=503, detail="Distributed compute queue is not configured.")
        job_type_norm = str(req.job_type or "").strip().lower()
        if job_type_norm not in _ALLOWED_CLUSTER_JOB_TYPES:
            raise HTTPException(
                status_code=400,
                detail=f"Unsupported cluster job_type '{req.job_type}'.",
            )
        target_accel_norm = str(req.target_accelerator or "any").strip().lower()
        if target_accel_norm not in _ALLOWED_CLUSTER_ACCELS:
            raise HTTPException(
                status_code=400,
                detail=f"Unsupported target_accelerator '{req.target_accelerator}'.",
            )
        raw_spec = dict(req.spec or {})
        safe_spec: Dict[str, Any] = {
            k: v for k, v in raw_spec.items() if k in _ALLOWED_CLUSTER_SPEC_KEYS
        }
        if safe_spec.get("output_dir"):
            safe_spec["output_dir"] = _guard_write_path(str(safe_spec["output_dir"]))
        if safe_spec.get("experiments_dir"):
            safe_spec["experiments_dir"] = _guard_write_path(str(safe_spec["experiments_dir"]))
        else:
            safe_spec["experiments_dir"] = str(studio_engine.config.experiments_dir)
        for read_path_key in ("dataset_path", "lora_path", "adapter_path", "resume_from_checkpoint"):
            if safe_spec.get(read_path_key):
                safe_spec[read_path_key] = _guard_path(str(safe_spec[read_path_key]))
        if safe_spec.get("model_name"):
            safe_spec["model_name"] = _guard_model_or_path(str(safe_spec["model_name"]))
        return q.enqueue(
            job_type=job_type_norm,
            spec=safe_spec,
            target_accelerator=target_accel_norm,
        )

    @router.get("/api/cluster/jobs/{job_id}")
    def api_cluster_get_job(job_id: str) -> Dict[str, Any]:
        from evonet_studio.core.job_manager import _strip_sensitive_fields

        q = studio_engine.cluster.queue
        if q is None:
            raise HTTPException(status_code=503, detail="Distributed compute queue is not configured.")
        doc = q.get_job(job_id)
        if doc is None:
            raise HTTPException(status_code=404, detail=f"Cluster job '{job_id}' not found.")
        return _strip_sensitive_fields(doc)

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
                accelerator_type=req.accelerator_type,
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
        if _is_non_admin_enterprise(request):
            ent_user = getattr(request.state, "user", None)
            caller = str(ent_user.get("username") or "").strip().lower() if isinstance(ent_user, dict) else ""
            job_owner = str(getattr(job, "owner", None) or "").strip().lower()
            if job.job_type in _ADMIN_ONLY_JOB_TYPES or not job_owner or job_owner != caller:
                raise HTTPException(status_code=403, detail="Admin role or job ownership required to cancel this job.")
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
