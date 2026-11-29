"""Unified FastAPI & SSE Application Factory for EvoNet-Studio (vietnamese-ai v31.3.0)."""

from __future__ import annotations

import base64
import json
import secrets
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from vietnamese_ai.api.fastapi_server import BoThuThapTelemetryAPI

from evonet_studio.core.config import StudioConfig
from evonet_studio.engine import StudioEngine

WEB_DIR = Path(__file__).resolve().parent.parent / "web"


# ----------------------------------------------------------------------
# Request Schemas
# ----------------------------------------------------------------------
class SampleDatasetReq(BaseModel):
    sample_name: str = "uit_vsfc"


class ImportDatasetReq(BaseModel):
    source_path: Optional[str] = None
    dataset_name: str = "studio_dataset.jsonl"
    commit_message: str = "Import from Studio"


class RestoreDatasetReq(BaseModel):
    dataset_name: str
    commit_hash: str


class PreviewDatasetReq(BaseModel):
    file_path: Optional[str] = None
    hf_id: Optional[str] = None
    limit: int = 50


class AnalyzeDatasetReq(BaseModel):
    file_path: str


class ScanContentReq(BaseModel):
    content: str
    format: str = "jsonl"


class ScanImageReq(BaseModel):
    image_base64: str


class CleanDatasetReq(BaseModel):
    file_path: str
    output_path: str = "outputs/dataset_cleaned.jsonl"
    remove_dups: bool = True
    remove_short: bool = True
    mask_pii: bool = True
    strip_trojan: bool = True
    remove_poison: bool = True


class FetchLLMModelsReq(BaseModel):
    provider: str = "Google Gemini"
    api_key: str = ""


class SynthesizeReq(BaseModel):
    provider: str = "offline"
    api_key: str = ""
    model_name: str = "gemini-2.0-flash"
    topic: str
    count: int = 10
    format: str = "Alpaca"
    out_path: str = "outputs/dataset_synthetic.jsonl"
    commit_to_datalake: bool = True


class SuggestHPReq(BaseModel):
    dataset_path: str


class StartTrainingReq(BaseModel):
    model_name: str = "vgpt2"
    dataset_path: str = ""
    task: str = "sft"
    epochs: int = 3
    batch_size: int = 2
    learning_rate: float = 2e-4
    lora_rank: int = 16
    lora_alpha: int = 16
    warmup_steps: int = 10
    max_seq_length: int = 2048
    use_rslora: bool = False
    use_dora: bool = False
    accel_mode: str = "auto"
    beta: float = 0.1
    output_dir: str = "outputs/evonet_model"
    offline_mode: Optional[bool] = None
    scan_data_defense: bool = True
    is_vision: bool = False
    is_bitnet: bool = False
    is_distributed: bool = False
    is_agent: bool = False
    tool_format: str = "ChatML"


class EstimateVramReq(BaseModel):
    model_name: str = "vgpt2"
    batch_size: int = 2
    max_seq_length: int = 2048
    lora_rank: int = 16
    task: str = "sft"
    is_bitnet: bool = False
    is_vision: bool = False
    use_dora: bool = False
    quant_4bit: bool = True


class SavePresetReq(BaseModel):
    name: str
    config: Dict[str, Any]


class RemoteGPUReq(BaseModel):
    provider: str = "modal"
    model_name: str = "vgpt2"
    task: str = "sft"
    gpu_type: str = "T4"
    dataset_path: str = ""
    epochs: int = 3
    lora_rank: int = 8
    learning_rate: float = 2e-4
    budget_usd: float = 2.0
    export_format: str = "gguf"
    quantization: str = "q8_0"
    allow_cloud_upload: bool = False
    apply_run: bool = False
    enable_eval_gate_4_axis: bool = True


class RagIngestTextReq(BaseModel):
    doc_id: str = "doc_studio"
    text: str


class RagQueryReq(BaseModel):
    question: str
    top_k: int = 5
    evaluate_ragas: bool = True


class RagHnswReq(BaseModel):
    m: int = 12
    ef_construction: int = 64
    ef_search: int = 48


class WorkspaceCreateReq(BaseModel):
    name: str
    description: str = ""
    owner: str = "local"


class SessionCreateReq(BaseModel):
    workspace_id: str = "mac_dinh"
    title: str = "Phiên hỏi đáp mới"


class SessionMessageReq(BaseModel):
    session_id: str
    message: str


class SessionFeedbackReq(BaseModel):
    message_id: int
    rating: str = "up"
    corrected_answer: Optional[str] = None


class ExportWorkspaceDpoReq(BaseModel):
    workspace_id: Optional[str] = None
    mask_pii: bool = True
    filter_noise: bool = True


class LoadChatModelReq(BaseModel):
    model_path: str = "micro-core-edge"
    backend: str = "edge"
    provider: str = ""
    api_key: str = ""
    base_url: str = ""


class ChatStreamReq(BaseModel):
    message: str
    history: List[Dict[str, str]] = []
    enable_memgpt: bool = False
    enable_rag: bool = False
    show_speed: bool = True


class OptimizePromptReq(BaseModel):
    raw_prompt: str
    provider: str = "offline"
    api_key: str = ""
    model_name: str = "gemini-2.0-flash"


class SwarmReq(BaseModel):
    task: str
    model_path: str = ""


class WorkflowDagReq(BaseModel):
    nodes: List[Dict[str, Any]] = []
    dataset_sample: str = ""


class ClassicTemplateReq(BaseModel):
    template_name: str = "phan_loai_co_ban"


class EvalGateReq(BaseModel):
    sample_limit: int = 6
    with_baseline_bootstrap: bool = True
    min_pass_score: float = 0.65


class FirewallTestReq(BaseModel):
    prompt: str


class VnBenchmarkReq(BaseModel):
    tasks: List[str] = ["perplexity", "generation", "speed"]


class LmEvalReq(BaseModel):
    model_path: str = "outputs/evonet_model"
    tasks: List[str] = ["perplexity", "speed"]
    num_fewshot: int = 0
    limit: int = 10


class EvaluateModelReq(BaseModel):
    model_path: str = "outputs/evonet_model"
    dataset_path: str = ""
    method: str = "Statistical (Perplexity)"
    metric_name: str = "Perplexity"
    judge_provider: str = "offline"
    judge_model: str = "gemini-2.0-flash"
    api_key: str = ""
    sample_size: int = 10


class ArenaFightReq(BaseModel):
    prompt: str
    provider: str = "offline"
    api_key: str = ""
    model_name: str = "gemini-2.0-flash"


class ArenaVoteReq(BaseModel):
    prompt: str
    chosen: str
    rejected: str


class FilterDpoReq(BaseModel):
    file_path: str = "outputs/arena_dpo_dataset.jsonl"


class RegistryRegisterReq(BaseModel):
    name: str
    version: Optional[str] = None
    metrics: Dict[str, float] = {}
    params: Dict[str, Any] = {}
    tags: List[str] = ["evonet-studio"]
    notes: str = ""


class RegistryPromoteReq(BaseModel):
    name: str
    version: str
    alias: str = "production"


class RegistryRollbackReq(BaseModel):
    name: str
    target_version: Optional[str] = None
    alias: str = "production"


class MergeLoraReq(BaseModel):
    base_model: str
    lora_path: str = "outputs/evonet_model"
    out_path: str = "outputs/merged_model"


class ExportGgufReq(BaseModel):
    model_path: str = "outputs/merged_model"
    quantization: str = "q4_k_m"


class ExportOnnxReq(BaseModel):
    model_path: str = "outputs/evonet_model"
    output_path: str = ""


class EdgePullReq(BaseModel):
    model_name: str
    quant: str = "auto"
    apply_download: bool = False
    hf_token: str = ""


class PushHubReq(BaseModel):
    model_path: str = "outputs/merged_model"
    token: str
    repo_id: str


class PushOllamaReq(BaseModel):
    gguf_path: str
    model_name: str = "evonet-model"


class CloudSyncReq(BaseModel):
    hf_token: str
    repo_id: str


class DeployStartReq(BaseModel):
    model_path: str = "micro-core-edge"
    engine_type: str = "edge"
    port: int = 8000
    loras_json: str = ""
    ab_enable: bool = False
    path_b: str = ""
    split: int = 0


def _sse_frame(event: str, payload: Any) -> str:
    return f"event: {event}\ndata: {json.dumps(payload, ensure_ascii=False, default=str)}\n\n"


def create_studio_app(
    engine: Optional[StudioEngine] = None,
    config: Optional[StudioConfig] = None,
    offline_mode: bool = False,
    auth_tuple: Optional[Tuple[str, str]] = None,
    title: str = "EvoNet-Studio Pro (vietnamese-ai v31.3.0)",
    edition: str = "Open-Source",
) -> FastAPI:
    """Build the Pure Native FastAPI Studio application (Zero-Gradio)."""
    studio_engine = engine or StudioEngine(config=config, offline_mode=offline_mode)
    telemetry = BoThuThapTelemetryAPI(ten_dich_vu="evonet-studio")

    app = FastAPI(title=title, version="2.0.0")
    app.state.engine = studio_engine
    app.state.telemetry = telemetry
    app.state.edition = edition

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    if auth_tuple is not None:
        expected_user, expected_pwd = auth_tuple

        @app.middleware("http")
        async def basic_auth_middleware(request: Request, call_next):
            if request.url.path == "/health":
                return await call_next(request)
            auth_header = request.headers.get("Authorization", "")
            if auth_header.startswith("Basic "):
                try:
                    decoded = base64.b64decode(auth_header[6:]).decode("utf-8")
                    user, pwd = decoded.split(":", 1)
                    if secrets.compare_digest(user, expected_user) and secrets.compare_digest(pwd, expected_pwd):
                        return await call_next(request)
                except Exception:
                    pass
            return PlainTextResponse(
                "Unauthorized — EvoNet-Studio authentication required.",
                status_code=401,
                headers={"WWW-Authenticate": 'Basic realm="EvoNet-Studio"'},
            )

    @app.middleware("http")
    async def telemetry_middleware(request: Request, call_next):
        started = time.time()
        try:
            response = await call_next(request)
            telemetry.ghi_nhan(
                time.time() - started,
                la_stream="stream" in request.url.path,
                co_loi=response.status_code >= 500,
            )
            return response
        except Exception:
            telemetry.ghi_nhan(time.time() - started, co_loi=True)
            raise

    if WEB_DIR.exists():
        app.mount("/static", StaticFiles(directory=str(WEB_DIR)), name="static")

    # ------------------------------------------------------------------
    # Web Shell & Health / Metrics
    # ------------------------------------------------------------------
    @app.get("/", include_in_schema=False)
    async def serve_studio_index():
        index_file = WEB_DIR / "index.html"
        if not index_file.exists():
            return PlainTextResponse("EvoNet-Studio web assets missing.", status_code=500)
        return FileResponse(str(index_file), media_type="text/html; charset=utf-8")

    @app.get("/health")
    async def health() -> Dict[str, Any]:
        return {"status": "ok", "edition": edition, "studio": "EvoNet-Studio Pro v2"}

    @app.get("/api/metrics", response_class=PlainTextResponse)
    async def prometheus_metrics() -> str:
        return telemetry.xuat_prometheus()

    # ------------------------------------------------------------------
    # 1. Overview & Monitor
    # ------------------------------------------------------------------
    @app.get("/api/overview")
    async def api_overview() -> Dict[str, Any]:
        data = studio_engine.get_overview()
        data["edition"] = edition
        return data

    @app.get("/api/monitor/stats")
    async def api_monitor_stats() -> Dict[str, Any]:
        return studio_engine.monitor.get_system_stats()

    @app.get("/api/monitor/diagnostics")
    async def api_monitor_diagnostics() -> Dict[str, Any]:
        return studio_engine.monitor.get_diagnostics()

    @app.get("/api/monitor/status-map")
    async def api_monitor_status_map() -> Dict[str, Any]:
        return studio_engine.monitor.get_status_map()

    # ------------------------------------------------------------------
    # Async Jobs & SSE Streaming
    # ------------------------------------------------------------------
    @app.get("/api/jobs")
    async def api_list_jobs(job_type: Optional[str] = None, limit: int = 50) -> Dict[str, Any]:
        return {"jobs": studio_engine.jobs.list_jobs(job_type=job_type, limit=limit)}

    @app.get("/api/jobs/{job_id}")
    async def api_get_job(job_id: str) -> Dict[str, Any]:
        job = studio_engine.jobs.get(job_id)
        if job is None:
            raise HTTPException(status_code=404, detail=f"Job '{job_id}' not found.")
        return job.to_dict(include_logs=True)

    @app.post("/api/jobs/{job_id}/cancel")
    async def api_cancel_job(job_id: str) -> Dict[str, Any]:
        ok = studio_engine.jobs.cancel(job_id)
        if not ok:
            raise HTTPException(status_code=404, detail=f"Job '{job_id}' not found.")
        return {"status": "cancel_requested", "job_id": job_id}

    @app.get("/api/jobs/{job_id}/stream")
    async def api_stream_job(job_id: str):
        if studio_engine.jobs.get(job_id) is None:
            raise HTTPException(status_code=404, detail=f"Job '{job_id}' not found.")

        def _gen():
            for event_name, payload in studio_engine.jobs.stream_events(job_id):
                yield _sse_frame(event_name, payload)

        return StreamingResponse(_gen(), media_type="text/event-stream")

    # ------------------------------------------------------------------
    # 2. DataLake, Data Defense, Cleaner & Synthesis
    # ------------------------------------------------------------------
    @app.get("/api/data/datasets")
    async def api_list_datasets() -> Dict[str, Any]:
        return studio_engine.data.list_datasets()

    @app.post("/api/data/sample")
    async def api_load_sample(req: SampleDatasetReq) -> Dict[str, Any]:
        return studio_engine.data.load_sample_to_datalake(req.sample_name)

    @app.post("/api/data/import")
    async def api_import_dataset(req: ImportDatasetReq) -> Dict[str, Any]:
        try:
            return studio_engine.data.import_to_datalake(
                source_path=req.source_path,
                dataset_name=req.dataset_name,
                commit_message=req.commit_message,
            )
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    @app.post("/api/data/restore")
    async def api_restore_dataset(req: RestoreDatasetReq) -> Dict[str, Any]:
        try:
            return studio_engine.data.restore_dvc_version(req.dataset_name, req.commit_hash)
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    @app.post("/api/data/upload")
    async def api_upload_dataset(file: UploadFile = File(...)) -> Dict[str, Any]:
        upload_dir = studio_engine.config.outputs_dir / "uploads"
        upload_dir.mkdir(parents=True, exist_ok=True)
        safe_name = Path(file.filename or "uploaded_dataset.jsonl").name
        dest = upload_dir / safe_name
        raw = await file.read()
        if len(raw) > studio_engine.config.max_upload_bytes:
            raise HTTPException(status_code=413, detail="Uploaded file exceeds max allowed size.")
        dest.write_bytes(raw)
        preview = studio_engine.data.preview_dataset(file_path=str(dest), limit=20)
        return {"status": "uploaded", "file_path": str(dest), "preview": preview}

    @app.post("/api/data/preview")
    async def api_preview_dataset(req: PreviewDatasetReq) -> Dict[str, Any]:
        try:
            return studio_engine.data.preview_dataset(
                file_path=req.file_path,
                hf_id=req.hf_id,
                limit=req.limit,
            )
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    @app.post("/api/data/analyze")
    async def api_analyze_dataset(req: AnalyzeDatasetReq) -> Dict[str, Any]:
        return {"report": studio_engine.data.analyze_dataset(req.file_path)}

    @app.post("/api/data/scan-content")
    async def api_scan_content(req: ScanContentReq) -> Dict[str, Any]:
        return studio_engine.data.scan_dataset_content(req.content, fmt=req.format)

    @app.post("/api/data/scan-image")
    async def api_scan_image(req: ScanImageReq) -> Dict[str, Any]:
        try:
            return studio_engine.data.scan_and_disarm_image(req.image_base64)
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    @app.post("/api/data/clean")
    async def api_clean_dataset(req: CleanDatasetReq) -> Dict[str, Any]:
        return {
            "report": studio_engine.data.clean_dataset(
                file_path=req.file_path,
                output_path=req.output_path,
                remove_dups=req.remove_dups,
                remove_short=req.remove_short,
                mask_pii=req.mask_pii,
                strip_trojan=req.strip_trojan,
                remove_poison=req.remove_poison,
            )
        }

    @app.post("/api/data/llm-models")
    async def api_fetch_llm_models(req: FetchLLMModelsReq) -> Dict[str, Any]:
        return {"models": studio_engine.data.fetch_llm_models(req.provider, req.api_key)}

    @app.post("/api/data/synthesize")
    async def api_synthesize(req: SynthesizeReq) -> Dict[str, Any]:
        job = studio_engine.data.start_synthesis_job(
            provider=req.provider,
            api_key=req.api_key,
            model_name=req.model_name,
            topic=req.topic,
            count=req.count,
            fmt=req.format,
            out_path=req.out_path,
            commit_to_datalake=req.commit_to_datalake,
        )
        return job.to_dict(include_logs=True)

    # ------------------------------------------------------------------
    # 3. Training, Alignment (DPO/SimPO/GRPO/SafeLoop) & Remote GPU
    # ------------------------------------------------------------------
    @app.get("/api/training/models")
    async def api_training_models() -> Dict[str, Any]:
        return {"models": studio_engine.training.get_models()}

    @app.post("/api/training/fetch-hub")
    async def api_fetch_hub_models() -> Dict[str, Any]:
        return {"models": studio_engine.training.fetch_trending_models()}

    @app.post("/api/training/suggest-hp")
    async def api_suggest_hp(req: SuggestHPReq) -> Dict[str, Any]:
        e, b, lr = studio_engine.training.suggest_hyperparameters(req.dataset_path)
        return {"epochs": e, "batch_size": b, "learning_rate": lr}

    @app.post("/api/training/estimate-vram")
    async def api_estimate_vram(req: EstimateVramReq) -> Dict[str, Any]:
        return studio_engine.training.estimate_vram(
            model_name=req.model_name,
            batch_size=req.batch_size,
            max_seq_length=req.max_seq_length,
            lora_rank=req.lora_rank,
            task=req.task,
            is_bitnet=req.is_bitnet,
            is_vision=req.is_vision,
            use_dora=req.use_dora,
            quant_4bit=req.quant_4bit,
        )

    @app.get("/api/training/presets")
    async def api_list_presets() -> Dict[str, Any]:
        return {"presets": studio_engine.training.list_presets()}

    @app.post("/api/training/presets")
    async def api_save_preset(req: SavePresetReq) -> Dict[str, Any]:
        return studio_engine.training.save_preset(req.name, req.config)

    @app.post("/api/training/start")
    async def api_start_training(req: StartTrainingReq) -> Dict[str, Any]:
        job = studio_engine.training.start_training_job(
            model_name=req.model_name,
            dataset_path=req.dataset_path,
            task=req.task,
            epochs=req.epochs,
            batch_size=req.batch_size,
            learning_rate=req.learning_rate,
            lora_rank=req.lora_rank,
            lora_alpha=req.lora_alpha,
            warmup_steps=req.warmup_steps,
            max_seq_length=req.max_seq_length,
            use_rslora=req.use_rslora,
            use_dora=req.use_dora,
            accel_mode=req.accel_mode,
            beta=req.beta,
            output_dir=req.output_dir,
            offline_mode=req.offline_mode,
            scan_data_defense=req.scan_data_defense,
            is_vision=req.is_vision,
            is_bitnet=req.is_bitnet,
            is_distributed=req.is_distributed,
            is_agent=req.is_agent,
            tool_format=req.tool_format,
        )
        return job.to_dict(include_logs=True)

    @app.get("/api/training/remote-gpu/providers")
    async def api_remote_gpu_providers() -> Dict[str, Any]:
        return studio_engine.training.list_remote_gpu_providers()

    @app.post("/api/training/remote-gpu/run")
    async def api_remote_gpu_run(req: RemoteGPUReq) -> Dict[str, Any]:
        try:
            return studio_engine.training.run_remote_gpu_flywheel(
                provider=req.provider,
                model_name=req.model_name,
                task=req.task,
                gpu_type=req.gpu_type,
                dataset_path=req.dataset_path,
                epochs=req.epochs,
                lora_rank=req.lora_rank,
                learning_rate=req.learning_rate,
                budget_usd=req.budget_usd,
                export_format=req.export_format,
                quantization=req.quantization,
                allow_cloud_upload=req.allow_cloud_upload,
                apply_run=req.apply_run,
                enable_eval_gate_4_axis=req.enable_eval_gate_4_axis,
            )
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    @app.get("/api/training/experiments")
    async def api_experiments() -> Dict[str, Any]:
        return studio_engine.training.get_experiments()

    # ------------------------------------------------------------------
    # 4. RAG Studio (.vaidb, HNSW, GraphRAG, RAGAS) & Workspaces
    # ------------------------------------------------------------------
    @app.get("/api/rag/stats")
    async def api_rag_stats() -> Dict[str, Any]:
        return studio_engine.rag.get_stats()

    @app.post("/api/rag/ingest-text")
    async def api_rag_ingest_text(req: RagIngestTextReq) -> Dict[str, Any]:
        return studio_engine.rag.ingest_text(req.doc_id, req.text)

    @app.post("/api/rag/upload")
    async def api_rag_upload(file: UploadFile = File(...), chunk_size: int = Form(300)) -> Dict[str, Any]:
        upload_dir = studio_engine.config.outputs_dir / "rag_docs"
        upload_dir.mkdir(parents=True, exist_ok=True)
        safe_name = Path(file.filename or "doc.txt").name
        dest = upload_dir / safe_name
        raw = await file.read()
        if len(raw) > studio_engine.config.max_upload_bytes:
            raise HTTPException(status_code=413, detail="Uploaded document too large.")
        dest.write_bytes(raw)
        try:
            return studio_engine.rag.ingest_file(str(dest), chunk_size=chunk_size)
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    @app.post("/api/rag/build-hnsw")
    async def api_rag_build_hnsw(req: RagHnswReq) -> Dict[str, Any]:
        return studio_engine.rag.build_hnsw_index(
            m=req.m, ef_construction=req.ef_construction, ef_search=req.ef_search
        )

    @app.post("/api/rag/query")
    async def api_rag_query(req: RagQueryReq) -> Dict[str, Any]:
        return studio_engine.rag.query(req.question, top_k=req.top_k, evaluate_ragas=req.evaluate_ragas)

    @app.get("/api/rag/graph")
    async def api_rag_graph(limit: int = 60) -> Dict[str, Any]:
        return studio_engine.rag.get_knowledge_graph(limit=limit)

    @app.get("/api/workspaces")
    async def api_list_workspaces() -> Dict[str, Any]:
        return {"workspaces": studio_engine.rag.list_workspaces()}

    @app.post("/api/workspaces")
    async def api_create_workspace(req: WorkspaceCreateReq) -> Dict[str, Any]:
        return studio_engine.rag.create_workspace(req.name, description=req.description, owner=req.owner)

    @app.get("/api/workspaces/sessions")
    async def api_list_sessions(workspace_id: Optional[str] = None) -> Dict[str, Any]:
        return {"sessions": studio_engine.rag.list_sessions(workspace_id=workspace_id)}

    @app.post("/api/workspaces/sessions")
    async def api_create_session(req: SessionCreateReq) -> Dict[str, Any]:
        return studio_engine.rag.create_session(workspace_id=req.workspace_id, title=req.title)

    @app.get("/api/workspaces/messages")
    async def api_session_messages(session_id: str) -> Dict[str, Any]:
        return {"messages": studio_engine.rag.get_session_history(session_id)}

    @app.post("/api/workspaces/messages")
    async def api_send_session_message(req: SessionMessageReq) -> Dict[str, Any]:
        return studio_engine.rag.send_workspace_message(req.session_id, req.message)

    @app.post("/api/workspaces/feedback")
    async def api_session_feedback(req: SessionFeedbackReq) -> Dict[str, Any]:
        return studio_engine.rag.rate_workspace_message(
            message_id=req.message_id,
            rating=req.rating,
            corrected_answer=req.corrected_answer,
        )

    @app.post("/api/workspaces/export-dpo")
    async def api_export_workspace_dpo(req: ExportWorkspaceDpoReq) -> Dict[str, Any]:
        return studio_engine.rag.export_workspace_dpo(
            workspace_id=req.workspace_id,
            mask_pii=req.mask_pii,
            filter_noise=req.filter_noise,
        )

    # ------------------------------------------------------------------
    # 5. Chat/Edge Inference, Agents, Swarm & Workflow DAG
    # ------------------------------------------------------------------
    @app.post("/api/chat/load")
    async def api_chat_load(req: LoadChatModelReq) -> Dict[str, Any]:
        msg = studio_engine.agents.load_chat_model(
            model_path=req.model_path,
            backend=req.backend,
            provider=req.provider,
            api_key=req.api_key,
            base_url=req.base_url,
        )
        return {"status": msg, "loaded": studio_engine.agents.loaded_model_info}

    @app.post("/api/chat/stream")
    async def api_chat_stream(req: ChatStreamReq):
        def _gen():
            last_text = ""
            for partial in studio_engine.agents.chat_inference_stream(
                message=req.message,
                history=req.history,
                enable_memgpt=req.enable_memgpt,
                enable_rag=req.enable_rag,
                show_speed=req.show_speed,
            ):
                last_text = partial
                yield _sse_frame("token", {"text": partial})
            yield _sse_frame("done", {"text": last_text, "model": studio_engine.agents.loaded_model_info})

        return StreamingResponse(_gen(), media_type="text/event-stream")

    @app.post("/api/agents/optimize-prompt")
    async def api_optimize_prompt(req: OptimizePromptReq) -> Dict[str, Any]:
        prompt = studio_engine.agents.optimize_prompt(
            raw_prompt=req.raw_prompt,
            provider=req.provider,
            api_key=req.api_key,
            model_name=req.model_name,
        )
        return {"optimized_prompt": prompt}

    @app.post("/api/agents/swarm")
    async def api_run_swarm(req: SwarmReq) -> Dict[str, Any]:
        return studio_engine.agents.run_swarm(req.task, model_path=req.model_path)

    @app.get("/api/workflow/catalog")
    async def api_workflow_catalog() -> Dict[str, Any]:
        return studio_engine.agents.get_workflow_catalog()

    @app.post("/api/workflow/run-dag")
    async def api_workflow_run_dag(req: WorkflowDagReq) -> Dict[str, Any]:
        try:
            return studio_engine.agents.execute_llmops_dag(req.nodes, dataset_sample=req.dataset_sample)
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    @app.post("/api/workflow/run-classic")
    async def api_workflow_run_classic(req: ClassicTemplateReq) -> Dict[str, Any]:
        try:
            return studio_engine.agents.run_classic_ml_template(req.template_name)
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    # ------------------------------------------------------------------
    # 6. Eval Gate, Firewall/Red-Team, Benchmarks, Arena & Flywheel
    # ------------------------------------------------------------------
    @app.post("/api/eval/gate")
    async def api_eval_gate(req: EvalGateReq) -> Dict[str, Any]:
        return studio_engine.eval.run_eval_gate(
            sample_limit=req.sample_limit,
            with_baseline_bootstrap=req.with_baseline_bootstrap,
            min_pass_score=req.min_pass_score,
        )

    @app.post("/api/eval/firewall")
    async def api_eval_firewall(req: FirewallTestReq) -> Dict[str, Any]:
        return studio_engine.eval.test_firewall_prompt(req.prompt)

    @app.post("/api/eval/red-team")
    async def api_eval_red_team() -> Dict[str, Any]:
        return studio_engine.eval.run_red_team_audit()

    @app.post("/api/eval/benchmark/vn")
    async def api_eval_vn_benchmark(req: VnBenchmarkReq) -> Dict[str, Any]:
        return studio_engine.eval.run_vietnamese_benchmark(tasks=req.tasks)

    @app.post("/api/eval/benchmark/comparative")
    async def api_eval_comparative() -> Dict[str, Any]:
        return studio_engine.eval.run_comparative_benchmark()

    @app.post("/api/eval/benchmark/lm-eval")
    async def api_eval_lm_eval(req: LmEvalReq) -> Dict[str, Any]:
        job = studio_engine.eval.start_lm_eval_job(
            model_path=req.model_path,
            tasks=req.tasks,
            num_fewshot=req.num_fewshot,
            limit=req.limit,
        )
        return job.to_dict(include_logs=True)

    @app.post("/api/eval/evaluate")
    async def api_eval_evaluate(req: EvaluateModelReq) -> Dict[str, Any]:
        return studio_engine.eval.evaluate_model(
            model_path=req.model_path,
            dataset_path=req.dataset_path,
            method=req.method,
            metric_name=req.metric_name,
            judge_provider=req.judge_provider,
            judge_model=req.judge_model,
            api_key=req.api_key,
            sample_size=req.sample_size,
        )

    @app.post("/api/arena/fight")
    async def api_arena_fight(req: ArenaFightReq) -> Dict[str, Any]:
        a, b = studio_engine.eval.arena_chat(
            prompt=req.prompt,
            provider=req.provider,
            api_key=req.api_key,
            model_name=req.model_name,
        )
        return {"response_a": a, "response_b": b}

    @app.post("/api/arena/vote")
    async def api_arena_vote(req: ArenaVoteReq) -> Dict[str, Any]:
        msg = studio_engine.eval.save_arena_vote(req.prompt, req.chosen, req.rejected)
        return {"status": "saved", "message": msg}

    @app.get("/api/flywheel/logs")
    async def api_flywheel_logs() -> Dict[str, Any]:
        logs = studio_engine.eval.get_telemetry_logs()
        return {"logs": logs, "bad_logs": [x for x in logs if x.get("score") == -1]}

    @app.post("/api/flywheel/correct")
    async def api_flywheel_correct(req: ArenaVoteReq) -> Dict[str, Any]:
        msg = studio_engine.eval.save_arena_vote(req.prompt, req.chosen, req.rejected)
        return {"status": "saved", "message": msg}

    @app.post("/api/flywheel/filter-dpo")
    async def api_flywheel_filter_dpo(req: FilterDpoReq) -> Dict[str, Any]:
        return studio_engine.eval.filter_dpo_preferences(req.file_path)

    # ------------------------------------------------------------------
    # 7. Model Registry, Export, Cloud Sync & 1-Click Deployment
    # ------------------------------------------------------------------
    @app.get("/api/registry/models")
    async def api_registry_list(name: Optional[str] = None) -> Dict[str, Any]:
        return studio_engine.deploy.list_registered_models(name=name)

    @app.post("/api/registry/register")
    async def api_registry_register(req: RegistryRegisterReq) -> Dict[str, Any]:
        return studio_engine.deploy.register_model_artifact(
            name=req.name,
            version=req.version,
            metrics=req.metrics,
            params=req.params,
            tags=req.tags,
            notes=req.notes,
        )

    @app.post("/api/registry/promote")
    async def api_registry_promote(req: RegistryPromoteReq) -> Dict[str, Any]:
        try:
            return studio_engine.deploy.promote_model(req.name, req.version, alias=req.alias)
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    @app.post("/api/registry/rollback")
    async def api_registry_rollback(req: RegistryRollbackReq) -> Dict[str, Any]:
        try:
            return studio_engine.deploy.rollback_model(
                req.name, target_version=req.target_version, alias=req.alias
            )
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    @app.post("/api/export/merge-lora")
    async def api_merge_lora(req: MergeLoraReq) -> Dict[str, Any]:
        job = studio_engine.deploy.start_merge_lora_job(req.base_model, req.lora_path, req.out_path)
        return job.to_dict(include_logs=True)

    @app.post("/api/export/gguf")
    async def api_export_gguf(req: ExportGgufReq) -> Dict[str, Any]:
        return studio_engine.deploy.export_gguf(req.model_path, quantization=req.quantization)

    @app.post("/api/export/onnx")
    async def api_export_onnx(req: ExportOnnxReq) -> Dict[str, Any]:
        return studio_engine.deploy.export_onnx(model_path=req.model_path, output_path=req.output_path)

    @app.get("/api/edge/catalog")
    async def api_edge_catalog() -> Dict[str, Any]:
        return studio_engine.deploy.get_edge_catalog()

    @app.post("/api/edge/pull")
    async def api_edge_pull(req: EdgePullReq) -> Dict[str, Any]:
        try:
            return studio_engine.deploy.pull_edge_model(
                model_name=req.model_name,
                quant=req.quant,
                apply_download=req.apply_download,
                hf_token=req.hf_token,
            )
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    @app.post("/api/export/push-hub")
    async def api_push_hub(req: PushHubReq) -> Dict[str, Any]:
        job = studio_engine.deploy.start_push_to_hub_job(req.model_path, req.token, req.repo_id)
        return job.to_dict(include_logs=True)

    @app.post("/api/export/push-ollama")
    async def api_push_ollama(req: PushOllamaReq) -> Dict[str, Any]:
        job = studio_engine.deploy.start_push_to_ollama_job(req.gguf_path, req.model_name)
        return job.to_dict(include_logs=True)

    @app.post("/api/cloud/backup")
    async def api_cloud_backup(req: CloudSyncReq) -> Dict[str, Any]:
        job = studio_engine.deploy.start_cloud_backup_job(req.hf_token, req.repo_id)
        return job.to_dict(include_logs=True)

    @app.post("/api/cloud/restore")
    async def api_cloud_restore(req: CloudSyncReq) -> Dict[str, Any]:
        job = studio_engine.deploy.start_cloud_restore_job(req.hf_token, req.repo_id)
        return job.to_dict(include_logs=True)

    @app.get("/api/deploy/status")
    async def api_deploy_status() -> Dict[str, Any]:
        return studio_engine.deploy.get_server_status()

    @app.post("/api/deploy/start")
    async def api_deploy_start(req: DeployStartReq) -> Dict[str, Any]:
        return studio_engine.deploy.start_server(
            model_path=req.model_path,
            engine_type=req.engine_type,
            port=req.port,
            loras_json=req.loras_json,
            ab_enable=req.ab_enable,
            path_b=req.path_b,
            split=req.split,
        )

    @app.post("/api/deploy/stop")
    async def api_deploy_stop() -> Dict[str, Any]:
        return studio_engine.deploy.stop_server()

    return app
