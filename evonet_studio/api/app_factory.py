"""Unified FastAPI & SSE Application Factory for EvoNet-Studio (vietnamese-ai v31.3.0)."""

from __future__ import annotations

import base64
from contextlib import asynccontextmanager
import ipaddress
import json
import re
import secrets
import time
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple
from urllib.parse import quote, urlparse

import anyio
from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse, RedirectResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from vietnamese_ai.api.fastapi_server import BoThuThapTelemetryAPI

from evonet_studio.core.config import StudioConfig
from evonet_studio.core.model_catalog import (
    CLOUD_API_MODELS,
    HF_BASE_MODELS,
    OLLAMA_RECOMMENDED_MODELS,
    detect_local_inference_capabilities,
)
from evonet_studio.core.security_utils import validate_outbound_url
from evonet_studio.core.edition import (
    DEFAULT_ENTERPRISE_DOCKER_IMAGE,
    detect_enterprise_runtime,
    find_existing_license_file,
    get_effective_public_key_hex,
    get_machine_mac,
    get_platform_wheel_tags,
    get_writable_license_path,
    install_enterprise_wheel_from_portal,
    resolve_studio_access_urls,
    verify_license_envelope_oss,
)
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
    limit: int = Field(default=50, ge=1, le=500)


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
    model_name: str = "gemini-2.5-flash"
    topic: str
    count: int = Field(default=10, ge=1, le=1000)
    format: str = "Alpaca"
    out_path: str = "outputs/dataset_synthetic.jsonl"
    commit_to_datalake: bool = True


class SuggestHPReq(BaseModel):
    dataset_path: str


class StartTrainingReq(BaseModel):
    model_name: str = "vgpt2"
    dataset_path: str = ""
    task: str = "sft"
    epochs: int = Field(default=3, ge=1, le=100)
    batch_size: int = Field(default=2, ge=1, le=256)
    learning_rate: float = Field(default=2e-4, gt=0.0, le=1.0)
    lora_rank: int = Field(default=16, ge=1, le=512)
    lora_alpha: int = Field(default=16, ge=1, le=1024)
    warmup_steps: int = Field(default=10, ge=0, le=100000)
    max_seq_length: int = Field(default=2048, ge=64, le=131072)
    use_rslora: bool = False
    use_dora: bool = False
    accel_mode: str = "auto"
    beta: float = Field(default=0.1, ge=0.001, le=10.0)
    output_dir: str = "outputs/evonet_model"
    offline_mode: Optional[bool] = None
    scan_data_defense: bool = True
    is_vision: bool = False
    is_bitnet: bool = False
    is_distributed: bool = False
    is_agent: bool = False
    tool_format: str = "ChatML"
    chat_template: str = "ChatML"
    train_on_responses_only: bool = True
    use_chunked_ce: bool = True
    use_sequence_packing: bool = True
    use_galore: bool = False


class EstimateVramReq(BaseModel):
    model_name: str = "vgpt2"
    batch_size: int = Field(default=2, ge=1, le=256)
    max_seq_length: int = Field(default=2048, ge=64, le=131072)
    lora_rank: int = Field(default=16, ge=1, le=512)
    task: str = "sft"
    is_bitnet: bool = False
    is_vision: bool = False
    use_dora: bool = False
    quant_4bit: bool = True
    use_chunked_ce: bool = True
    use_galore: bool = False


class DataRecipeReq(BaseModel):
    source_text: str = ""
    source_path: str = ""
    recipe_type: str = "sft_qa"
    chunk_size: int = Field(default=450, ge=50, le=10000)
    max_samples: int = Field(default=30, ge=1, le=5000)
    mask_pii: bool = True
    out_path: str = "outputs/dataset_recipe.jsonl"
    commit_to_datalake: bool = True


class TemplatePreviewReq(BaseModel):
    template_name: str = "ChatML"
    dataset_path: str = ""
    system_prompt: str = "Bạn là trợ lý AI chuyên nghiệp chạy trên EvoNet-Studio."
    user_text: str = ""
    assistant_text: str = ""
    max_seq_length: int = Field(default=2048, ge=1, le=131072)
    train_on_responses_only: bool = True


class GrpoRewardTestReq(BaseModel):
    prompt: str
    expected_answer: str = ""
    completions: List[str]
    rules: List[str] = ["think_format", "exact_answer", "vietnamese_quality"]
    custom_regex: str = ""


class ArenaCompareReq(BaseModel):
    prompt: str
    provider: str = "offline"
    api_key: str = ""
    model_a: str = "Base (micro-core-edge)"
    model_b: str = "Fine-Tuned / Checkpoint"
    temperature: float = Field(default=0.7, ge=0.0, le=2.0)
    top_p: float = Field(default=0.9, ge=0.01, le=1.0)
    min_p: float = Field(default=0.05, ge=0.0, le=1.0)
    repeat_penalty: float = Field(default=1.1, ge=0.5, le=3.0)
    max_tokens: int = Field(default=256, ge=1, le=8192)


class ExportGgufMatrixReq(BaseModel):
    model_path: str = "outputs/evonet_model"
    quantizations: List[str] = ["q4_k_m", "q5_k_m", "q8_0"]


class SavePresetReq(BaseModel):
    name: str
    config: Dict[str, Any]


class RemoteGPUReq(BaseModel):
    provider: str = "modal"
    model_name: str = "vgpt2"
    task: str = "sft"
    gpu_type: str = "T4"
    dataset_path: str = ""
    epochs: int = Field(default=3, ge=1, le=100)
    lora_rank: int = Field(default=8, ge=1, le=512)
    learning_rate: float = Field(default=2e-4, gt=0.0, le=1.0)
    budget_usd: float = Field(default=2.0, gt=0.0, le=10000.0)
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
    top_k: int = Field(default=5, ge=1, le=50)
    evaluate_ragas: bool = True


class RagHnswReq(BaseModel):
    m: int = Field(default=12, ge=2, le=128)
    ef_construction: int = Field(default=64, ge=8, le=1024)
    ef_search: int = Field(default=48, ge=4, le=1024)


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
    include_chat_studio: bool = True


class ChatMessageFeedbackReq(BaseModel):
    message_index: int = Field(ge=0)
    rating: str = "up"
    corrected_answer: Optional[str] = None


class LoadChatModelReq(BaseModel):
    model_path: str = "micro-core-edge"
    backend: str = "edge"
    provider: str = ""
    api_key: str = ""
    base_url: str = ""
    session_id: Optional[str] = None
    save_config: bool = True
    system_prompt: Optional[str] = None
    temperature: Optional[float] = Field(default=None, ge=0.0, le=2.0)
    max_tokens: Optional[int] = Field(default=None, ge=32, le=8192)
    lora_path: str = ""
    quantization: str = "auto"
    hf_token: str = ""


class ChatConfigSaveReq(BaseModel):
    backend: Optional[str] = None
    model_path: Optional[str] = None
    base_url: Optional[str] = None
    api_key: Optional[str] = None
    clear_api_key: bool = False
    system_prompt: Optional[str] = None
    temperature: Optional[float] = Field(default=None, ge=0.0, le=2.0)
    max_tokens: Optional[int] = Field(default=None, ge=32, le=8192)


class ChatSessionCreateReq(BaseModel):
    title: str = "Cuộc trò chuyện mới"
    system_prompt: str = ""
    tenant_id: str = ""


class PromptCreateReq(BaseModel):
    title: str
    department: str = "Chung"
    tags: Any = []
    system_prompt: str
    starter_message: str = ""


class PromptUpdateReq(BaseModel):
    title: Optional[str] = None
    department: Optional[str] = None
    tags: Optional[Any] = None
    system_prompt: Optional[str] = None
    starter_message: Optional[str] = None


class ChatStreamReq(BaseModel):
    message: str
    history: List[Dict[str, str]] = []
    enable_memgpt: bool = False
    enable_rag: bool = False
    show_speed: bool = True
    session_id: Optional[str] = None
    chat_id: Optional[str] = None
    system_prompt: str = ""
    temperature: float = Field(default=0.7, ge=0.0, le=2.0)
    max_tokens: int = Field(default=512, ge=32, le=8192)
    top_p: float = Field(default=0.9, ge=0.05, le=1.0)
    repetition_penalty: float = Field(default=1.1, ge=1.0, le=2.0)
    tenant_id: Optional[str] = None


class OptimizePromptReq(BaseModel):
    raw_prompt: str
    provider: str = "offline"
    api_key: str = ""
    model_name: str = "gemini-2.5-flash"


class SwarmReq(BaseModel):
    task: str
    model_path: str = ""


class WorkflowDagReq(BaseModel):
    nodes: List[Dict[str, Any]] = []
    dataset_sample: str = ""
    workflow_id: Optional[str] = None
    tenant_id: Optional[str] = None


class WorkflowSaveReq(BaseModel):
    name: str
    nodes: List[Dict[str, Any]]
    description: str = ""
    schedule_cron: str = ""
    tenant_id: str = ""
    workflow_id: Optional[str] = None


class EmbeddingsReq(BaseModel):
    input: Any
    model: str = "evonet-vn-embedding"


class ClassicTemplateReq(BaseModel):
    template_name: str = "phan_loai_co_ban"


class EvalGateReq(BaseModel):
    sample_limit: int = Field(default=6, ge=1, le=500)
    with_baseline_bootstrap: bool = True
    min_pass_score: float = Field(default=0.65, ge=0.0, le=1.0)


class FirewallTestReq(BaseModel):
    prompt: str


class VnBenchmarkReq(BaseModel):
    tasks: List[str] = ["perplexity", "generation", "speed"]


class LmEvalReq(BaseModel):
    model_path: str = "outputs/evonet_model"
    tasks: List[str] = ["perplexity", "speed"]
    num_fewshot: int = Field(default=0, ge=0, le=50)
    limit: int = Field(default=10, ge=1, le=5000)


class EvaluateModelReq(BaseModel):
    model_path: str = "outputs/evonet_model"
    dataset_path: str = ""
    method: str = "Statistical (Perplexity)"
    metric_name: str = "Perplexity"
    judge_provider: str = "offline"
    judge_model: str = "gemini-2.5-flash"
    api_key: str = ""
    sample_size: int = Field(default=10, ge=1, le=500)


class ArenaFightReq(BaseModel):
    prompt: str
    provider: str = "offline"
    api_key: str = ""
    model_name: str = "gemini-2.5-flash"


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
    artifact_path: str = ""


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


class DistributedTrainingPlanReq(BaseModel):
    backend: str = "deepspeed_zero3"
    model_name: str = "Qwen/Qwen3-14B"
    dataset_path: str = "data/datalake/train.jsonl"
    output_dir: str = "outputs/evonet_distributed_model"
    num_nodes: int = Field(default=2, ge=1, le=64)
    gpus_per_node: int = Field(default=4, ge=1, le=16)
    master_addr: str = "evonet-train-master-0"
    master_port: int = Field(default=29500, ge=1024, le=65535)
    image: str = "ghcr.io/phonghhd/evonet-enterprise:v2-gpu"
    namespace: str = "evonet-ai"


class PushOllamaReq(BaseModel):
    gguf_path: str
    model_name: str = "evonet-model"


class CloudSyncReq(BaseModel):
    hf_token: str
    repo_id: str


class DeployStartReq(BaseModel):
    model_path: str = "micro-core-edge"
    engine_type: str = "edge"
    port: int = Field(default=8000, ge=1024, le=65535)
    loras_json: str = ""
    ab_enable: bool = False
    path_b: str = ""
    split: int = Field(default=0, ge=0, le=100)
    api_key: str = ""


class AccountPortalLoginReq(BaseModel):
    email: str
    password: str


class AccountPortalRegisterReq(BaseModel):
    email: str
    password: str
    company_name: str = ""
    order_code: Optional[str] = None


class AccountTrialReq(BaseModel):
    email: str = ""
    password: str = ""
    portal_token: str = ""
    device_name: str = ""
    company_name: str = ""
    admin_password: str = ""


class AccountActivateReq(BaseModel):
    email: str = ""
    password: str = ""
    portal_token: str = ""
    device_name: str = ""
    license_id: Optional[str] = None
    admin_password: str = ""


class AccountUploadLicenseReq(BaseModel):
    license_content: str
    admin_email: str = ""
    admin_password: str = ""


class AccountInstallRuntimeReq(BaseModel):
    email: str = ""
    password: str = ""
    portal_token: str = ""
    admin_email: str = ""
    admin_password: str = ""


_SAFE_IDENTIFIER_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")
_SAFE_HF_MODEL_RE = re.compile(r"^[A-Za-z0-9._-]+(?:/[A-Za-z0-9._-]+)?$")
_SAFE_OLLAMA_NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$")
_SAFE_TASK_RE = re.compile(r"^[A-Za-z0-9_.-]{1,64}$")
_BLOCKED_SSRF_HOSTS = {"metadata.google.internal", "metadata.goog", "instance-data", "0.0.0.0"}


async def _read_upload_bounded(file: UploadFile, max_bytes: int) -> bytes:
    """Read an uploaded file incrementally and abort immediately if size exceeds max_bytes."""
    chunks: List[bytes] = []
    total = 0
    chunk_size = 1024 * 1024
    while True:
        chunk = await file.read(chunk_size)
        if not chunk:
            break
        total += len(chunk)
        if total > max_bytes:
            raise HTTPException(status_code=413, detail="Uploaded file exceeds max allowed size.")
        chunks.append(chunk)
    return b"".join(chunks)


def _validate_external_base_url(raw_url: str, *, allow_private: bool = True) -> str:
    """Validate optional LLM provider base_url to block non-HTTP schemes, metadata SSRF, and unauthorized private hosts."""
    url = (raw_url or "").strip()
    if not url:
        return ""
    try:
        return validate_outbound_url(url, allow_private=allow_private, field_name="base_url")
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


def _sse_frame(event: str, payload: Any) -> str:
    return f"event: {event}\ndata: {json.dumps(payload, ensure_ascii=False, default=str)}\n\n"


def add_outer_security_middlewares(app: FastAPI, cors_origins: List[str]) -> None:
    """Attach security headers and CORSMiddleware as the outermost HTTP middlewares (Starlette LIFO)."""

    @app.middleware("http")
    async def security_headers_middleware(request: Request, call_next):
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "no-referrer")
        response.headers.setdefault(
            "Content-Security-Policy",
            "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
            "img-src 'self' data: blob:; connect-src 'self'; frame-ancestors 'none'",
        )
        if request.url.path == "/" or request.url.path.startswith("/static/"):
            response.headers["Cache-Control"] = "no-cache, must-revalidate"
        return response

    app.add_middleware(
        CORSMiddleware,
        allow_origins=cors_origins,
        allow_credentials=(cors_origins != ["*"]),
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.middleware("http")
    async def widget_cors_middleware(request: Request, call_next):
        """Dedicated cross-origin CORS for public embeddable /api/widget/{bot_id}/* honoring per-bot allowed_origins (H12)."""
        path = request.url.path
        if not path.startswith("/api/widget/"):
            return await call_next(request)
        origin = request.headers.get("Origin", "").strip()
        parts = [p for p in path.split("/") if p]
        bot_id = parts[2] if len(parts) >= 3 else ""
        bot_mgr = getattr(app.state, "omnichannel_manager", None)
        bot = bot_mgr.get_bot(bot_id, include_secrets=False) if (bot_mgr is not None and bot_id) else None
        allowed = list(bot.get("allowed_origins") or ["*"]) if isinstance(bot, dict) else []
        origin_ok = bool(bot and bot.get("enabled", True) and bot.get("channel") == "web_widget" and ("*" in allowed or (origin and origin in allowed)))

        if request.method == "OPTIONS":
            if not origin_ok:
                return JSONResponse(status_code=403, content={"detail": "Widget origin is not allowed."})
            acao = "*" if ("*" in allowed and not origin) else (origin or "*")
            return Response(
                status_code=204,
                headers={
                    "Access-Control-Allow-Origin": acao,
                    "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
                    "Access-Control-Allow-Headers": "Content-Type, Authorization",
                    "Access-Control-Max-Age": "600",
                    "Vary": "Origin",
                },
            )

        response = await call_next(request)
        if origin_ok:
            response.headers["Access-Control-Allow-Origin"] = "*" if ("*" in allowed and not origin) else (origin or "*")
            response.headers["Vary"] = "Origin"
        return response


def create_studio_app(
    engine: Optional[StudioEngine] = None,
    config: Optional[StudioConfig] = None,
    offline_mode: bool = False,
    auth_tuple: Optional[Tuple[str, str]] = None,
    title: str = "EvoNet-Studio Pro (vietnamese-ai v31.3.0)",
    edition: str = "Open-Source",
    defer_outer_middleware: bool = False,
    runtime_controller: Optional[Any] = None,
    public_key_hex: Optional[str] = None,
    portal_http_request: Optional[Callable[..., Any]] = None,
    portal_callback_handler: Optional[Callable[[str, str], RedirectResponse]] = None,
    enable_docs: bool = True,
) -> FastAPI:
    """Build the Pure Native FastAPI Studio application (Zero-Gradio)."""
    studio_engine = engine or StudioEngine(config=config, offline_mode=offline_mode)
    telemetry = BoThuThapTelemetryAPI(ten_dich_vu="evonet-studio")
    shutdown_callbacks: List[Callable[[], None]] = []

    @asynccontextmanager
    async def _lifespan(_app: FastAPI):
        try:
            yield
        finally:
            for cb in list(shutdown_callbacks):
                try:
                    cb()
                except Exception:
                    pass
            try:
                studio_engine.close()
            except Exception:
                pass

    app = FastAPI(
        title=title,
        version="2.0.0",
        lifespan=_lifespan,
        docs_url="/docs" if enable_docs else None,
        redoc_url="/redoc" if enable_docs else None,
        openapi_url="/openapi.json" if enable_docs else None,
    )
    app.state.engine = studio_engine
    app.state.telemetry = telemetry
    app.state.edition = edition
    app.state.shutdown_callbacks = shutdown_callbacks
    app.state._install_handoff_codes = {}
    app.state._portal_cb_states = {}

    def _guard_path(raw_path: Optional[str]) -> str:
        if not raw_path or not raw_path.strip():
            return ""
        try:
            return str(studio_engine.config.resolve_safe_path(raw_path.strip()))
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    def _guard_write_path(raw_path: Optional[str]) -> str:
        if not raw_path or not raw_path.strip():
            return ""
        try:
            return str(studio_engine.config.resolve_output_path(raw_path.strip()))
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    def _guard_identifier(raw_val: Optional[str], field_name: str = "identifier") -> str:
        val = (raw_val or "").strip()
        if not val or not _SAFE_IDENTIFIER_RE.match(val) or ".." in val:
            raise HTTPException(
                status_code=400,
                detail=f"Invalid {field_name}: only alphanumeric, '.', '_', '-' allowed without traversal.",
            )
        return val

    def _guard_model_or_path(raw_val: Optional[str], allow_empty: bool = False) -> str:
        val = (raw_val or "").strip()
        if not val:
            if allow_empty:
                return ""
            raise HTTPException(status_code=400, detail="Model name or path is required.")
        if any(ch in val for ch in ("\x00", "\r", "\n", ",", ";", "`", "$", "|", "&")) or val.startswith("-"):
            raise HTTPException(status_code=400, detail=f"Invalid characters in model identifier '{val}'.")
        if val == "micro-core-edge":
            return val
        if re.fullmatch(r"(?:[A-Za-z0-9][A-Za-z0-9._-]{0,127})?@[A-Za-z0-9][A-Za-z0-9._-]{0,63}", val):
            return val
        looks_like_path = (
            val.startswith(("/", "./", "../", "~"))
            or ".." in val
            or "\\" in val
            or val.startswith(("outputs/", "data/", "dataset/"))
            or val.endswith((".gguf", ".onnx", ".bin", ".pt", ".safetensors"))
        )
        if looks_like_path:
            return _guard_path(val)
        if not _SAFE_HF_MODEL_RE.match(val):
            raise HTTPException(status_code=400, detail=f"Invalid model identifier '{val}'.")
        return val

    # Register inner middlewares first; CORSMiddleware is added last so it wraps outermost (Starlette LIFO).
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

    if auth_tuple is not None:
        expected_user, expected_pwd = auth_tuple

        @app.middleware("http")
        async def basic_auth_middleware(request: Request, call_next):
            if request.method == "OPTIONS" or request.url.path == "/health":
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

    if not defer_outer_middleware:
        add_outer_security_middlewares(app, studio_engine.config.cors_origins)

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

    @app.get("/api/files/catalog")
    def api_files_catalog() -> Dict[str, Any]:
        return studio_engine.config.list_workspace_files()

    @app.get("/api/files/download")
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
    @app.get("/api/overview")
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

    @app.get("/api/monitor/stats")
    def api_monitor_stats() -> Dict[str, Any]:
        return studio_engine.monitor.get_system_stats()

    @app.get("/api/monitor/diagnostics")
    def api_monitor_diagnostics() -> Dict[str, Any]:
        return studio_engine.monitor.get_diagnostics()

    @app.get("/api/monitor/status-map")
    def api_monitor_status_map() -> Dict[str, Any]:
        return studio_engine.monitor.get_status_map()

    @app.get("/api/system/discover-runtimes")
    async def api_system_discover_runtimes() -> Dict[str, Any]:
        return await anyio.to_thread.run_sync(studio_engine.monitor.discover_local_runtimes)

    @app.get("/api/system/doctor")
    async def api_system_doctor(check_network: bool = True) -> Dict[str, Any]:
        return await anyio.to_thread.run_sync(lambda: studio_engine.monitor.run_doctor(check_network=check_network))

    @app.post("/api/system/free-memory")
    async def api_system_free_memory() -> Dict[str, Any]:
        return await anyio.to_thread.run_sync(studio_engine.free_memory)

    @app.get("/api/system/gpu-scheduler")
    def api_system_gpu_scheduler() -> Dict[str, Any]:
        return studio_engine.jobs.gpu_scheduler.status()

    @app.get("/api/system/cluster-status")
    def api_system_cluster_status() -> Dict[str, Any]:
        return studio_engine.cluster.status_summary()

    @app.post("/api/training/distributed/plan")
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

    @app.get("/api/jobs")
    def api_list_jobs(request: Request, job_type: Optional[str] = None, limit: int = 50) -> Dict[str, Any]:
        excl = set(_ADMIN_ONLY_JOB_TYPES) if _is_non_admin_enterprise(request) else None
        return {"jobs": studio_engine.jobs.list_jobs(job_type=job_type, limit=limit, exclude_job_types=excl)}

    @app.get("/api/jobs/{job_id}")
    def api_get_job(job_id: str, request: Request) -> Dict[str, Any]:
        job = studio_engine.jobs.get(job_id)
        if job is None:
            raise HTTPException(status_code=404, detail=f"Job '{job_id}' not found.")
        if _is_non_admin_enterprise(request) and job.job_type in _ADMIN_ONLY_JOB_TYPES:
            raise HTTPException(status_code=403, detail="Admin role required to inspect this job.")
        return job.to_dict(include_logs=True, sanitize_secrets=True)

    @app.post("/api/jobs/{job_id}/cancel")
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

    @app.get("/api/jobs/{job_id}/stream")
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
    # 2. DataLake, Data Defense, Cleaner & Synthesis
    # ------------------------------------------------------------------
    @app.get("/api/data/datasets")
    def api_list_datasets() -> Dict[str, Any]:
        return studio_engine.data.list_datasets()

    @app.post("/api/data/sample")
    def api_load_sample(req: SampleDatasetReq) -> Dict[str, Any]:
        return studio_engine.data.load_sample_to_datalake(req.sample_name)

    @app.post("/api/data/import")
    def api_import_dataset(req: ImportDatasetReq) -> Dict[str, Any]:
        safe_src = _guard_path(req.source_path) if req.source_path else None
        safe_ds_name = StudioConfig.sanitize_filename(req.dataset_name, default="studio_dataset.jsonl")
        if safe_ds_name != (req.dataset_name or "").strip():
            raise HTTPException(status_code=400, detail="Invalid dataset_name: path separators or traversal disallowed.")
        try:
            return studio_engine.data.import_to_datalake(
                source_path=safe_src,
                dataset_name=safe_ds_name,
                commit_message=req.commit_message,
            )
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    @app.post("/api/data/restore")
    def api_restore_dataset(req: RestoreDatasetReq) -> Dict[str, Any]:
        safe_ds_name = StudioConfig.sanitize_filename(req.dataset_name, default="")
        if not safe_ds_name or safe_ds_name != (req.dataset_name or "").strip():
            raise HTTPException(status_code=400, detail="Invalid dataset_name.")
        safe_commit = _guard_identifier(req.commit_hash, "commit_hash")
        try:
            return studio_engine.data.restore_dvc_version(safe_ds_name, safe_commit)
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    @app.post("/api/data/upload")
    async def api_upload_dataset(file: UploadFile = File(...)) -> Dict[str, Any]:
        upload_dir = studio_engine.config.outputs_dir / "uploads"
        upload_dir.mkdir(parents=True, exist_ok=True)
        safe_name = StudioConfig.sanitize_filename(file.filename, default="uploaded_dataset.jsonl")
        dest = (upload_dir / safe_name).resolve()
        if upload_dir.resolve() not in dest.parents:
            raise HTTPException(status_code=400, detail="Invalid upload filename.")
        raw = await _read_upload_bounded(file, studio_engine.config.max_upload_bytes)
        await anyio.to_thread.run_sync(dest.write_bytes, raw)
        preview = await anyio.to_thread.run_sync(
            lambda: studio_engine.data.preview_dataset(file_path=str(dest), limit=20)
        )
        return {"status": "uploaded", "file_path": str(dest), "preview": preview}

    @app.post("/api/data/preview")
    def api_preview_dataset(req: PreviewDatasetReq) -> Dict[str, Any]:
        safe_fp = _guard_path(req.file_path) if req.file_path else None
        try:
            return studio_engine.data.preview_dataset(
                file_path=safe_fp,
                hf_id=req.hf_id,
                limit=req.limit,
            )
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    @app.post("/api/data/analyze")
    def api_analyze_dataset(req: AnalyzeDatasetReq) -> Dict[str, Any]:
        safe_fp = _guard_path(req.file_path)
        return {"report": studio_engine.data.analyze_dataset(safe_fp)}

    @app.post("/api/data/scan-content")
    def api_scan_content(req: ScanContentReq) -> Dict[str, Any]:
        return studio_engine.data.scan_dataset_content(req.content, fmt=req.format)

    @app.post("/api/data/scan-image")
    def api_scan_image(req: ScanImageReq) -> Dict[str, Any]:
        try:
            return studio_engine.data.scan_and_disarm_image(req.image_base64)
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    @app.post("/api/data/clean")
    def api_clean_dataset(req: CleanDatasetReq) -> Dict[str, Any]:
        safe_in = _guard_path(req.file_path)
        safe_out = _guard_write_path(req.output_path)
        return {
            "report": studio_engine.data.clean_dataset(
                file_path=safe_in,
                output_path=safe_out,
                remove_dups=req.remove_dups,
                remove_short=req.remove_short,
                mask_pii=req.mask_pii,
                strip_trojan=req.strip_trojan,
                remove_poison=req.remove_poison,
            ),
            "output_path": safe_out,
        }

    @app.post("/api/data/llm-models")
    def api_fetch_llm_models(req: FetchLLMModelsReq) -> Dict[str, Any]:
        return {"models": studio_engine.data.fetch_llm_models(req.provider, req.api_key)}

    @app.post("/api/data/synthesize")
    def api_synthesize(req: SynthesizeReq) -> Dict[str, Any]:
        safe_out = _guard_write_path(req.out_path)
        job = studio_engine.data.start_synthesis_job(
            provider=req.provider,
            api_key=req.api_key,
            model_name=req.model_name,
            topic=req.topic,
            count=req.count,
            fmt=req.format,
            out_path=safe_out,
            commit_to_datalake=req.commit_to_datalake,
        )
        return job.to_dict(include_logs=True)

    @app.post("/api/data/recipes/build")
    def api_data_recipe_build(req: DataRecipeReq) -> Dict[str, Any]:
        safe_src = _guard_path(req.source_path) if req.source_path else ""
        safe_out = _guard_write_path(req.out_path) if req.out_path else str(studio_engine.config.outputs_dir / "dataset_recipe.jsonl")
        try:
            return studio_engine.data.build_data_recipe(
                source_text=req.source_text,
                source_path=safe_src,
                recipe_type=req.recipe_type,
                chunk_size=req.chunk_size,
                max_samples=req.max_samples,
                mask_pii=req.mask_pii,
                out_path=safe_out,
                commit_to_datalake=req.commit_to_datalake,
            )
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    @app.post("/api/data/recipes/upload")
    async def api_data_recipe_upload(
        file: UploadFile = File(...),
        recipe_type: str = Form("sft_qa"),
        chunk_size: int = Form(450, ge=50, le=10000),
        max_samples: int = Form(30, ge=1, le=5000),
        mask_pii: bool = Form(True),
        out_path: str = Form("outputs/dataset_recipe.jsonl"),
    ) -> Dict[str, Any]:
        upload_dir = studio_engine.config.outputs_dir / "recipe_sources"
        upload_dir.mkdir(parents=True, exist_ok=True)
        safe_name = StudioConfig.sanitize_filename(file.filename, default="document.txt")
        dest = (upload_dir / safe_name).resolve()
        if upload_dir.resolve() not in dest.parents:
            raise HTTPException(status_code=400, detail="Invalid upload filename.")
        raw = await _read_upload_bounded(file, studio_engine.config.max_upload_bytes)
        await anyio.to_thread.run_sync(dest.write_bytes, raw)
        safe_out = _guard_write_path(out_path) if out_path else str(studio_engine.config.outputs_dir / "dataset_recipe.jsonl")
        try:
            return await anyio.to_thread.run_sync(
                lambda: studio_engine.data.build_data_recipe(
                    source_path=str(dest),
                    recipe_type=recipe_type,
                    chunk_size=chunk_size,
                    max_samples=max_samples,
                    mask_pii=mask_pii,
                    out_path=safe_out,
                    commit_to_datalake=True,
                )
            )
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    # ------------------------------------------------------------------
    # 3. Training, Alignment (DPO/SimPO/GRPO/SafeLoop) & Remote GPU
    # ------------------------------------------------------------------
    @app.get("/api/training/models")
    def api_training_models() -> Dict[str, Any]:
        return {"models": studio_engine.training.get_models()}

    @app.post("/api/training/fetch-hub")
    def api_fetch_hub_models() -> Dict[str, Any]:
        return {"models": studio_engine.training.fetch_trending_models()}

    @app.post("/api/training/suggest-hp")
    def api_suggest_hp(req: SuggestHPReq) -> Dict[str, Any]:
        safe_ds = _guard_path(req.dataset_path) if req.dataset_path else ""
        e, b, lr = studio_engine.training.suggest_hyperparameters(safe_ds)
        return {"epochs": e, "batch_size": b, "learning_rate": lr}

    @app.post("/api/training/estimate-vram")
    def api_estimate_vram(req: EstimateVramReq) -> Dict[str, Any]:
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
            use_chunked_ce=req.use_chunked_ce,
            use_galore=req.use_galore,
        )

    @app.post("/api/training/template-preview")
    def api_template_preview(req: TemplatePreviewReq) -> Dict[str, Any]:
        safe_ds = _guard_path(req.dataset_path) if req.dataset_path else ""
        return studio_engine.training.preview_chat_template(
            template_name=req.template_name,
            dataset_path=safe_ds,
            system_prompt=req.system_prompt,
            user_text=req.user_text,
            assistant_text=req.assistant_text,
            max_seq_length=req.max_seq_length,
            train_on_responses_only=req.train_on_responses_only,
        )

    @app.post("/api/training/grpo/test-rewards")
    def api_grpo_test_rewards(req: GrpoRewardTestReq) -> Dict[str, Any]:
        try:
            return studio_engine.training.evaluate_grpo_rewards(
                prompt=req.prompt,
                expected_answer=req.expected_answer,
                completions=req.completions,
                rules=req.rules,
                custom_regex=req.custom_regex,
            )
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    @app.post("/api/training/speed-benchmark")
    def api_training_speed_benchmark() -> Dict[str, Any]:
        return studio_engine.training.run_speed_benchmark()

    @app.get("/api/training/presets")
    def api_list_presets() -> Dict[str, Any]:
        return {"presets": studio_engine.training.list_presets()}

    @app.post("/api/training/presets")
    def api_save_preset(req: SavePresetReq) -> Dict[str, Any]:
        return studio_engine.training.save_preset(req.name, req.config)

    @app.post("/api/training/start")
    def api_start_training(req: StartTrainingReq) -> Dict[str, Any]:
        safe_model = _guard_model_or_path(req.model_name)
        safe_ds = _guard_path(req.dataset_path) if req.dataset_path else ""
        safe_out = _guard_write_path(req.output_dir) if req.output_dir else str(studio_engine.config.outputs_dir / "evonet_model")
        job = studio_engine.training.start_training_job(
            model_name=safe_model,
            dataset_path=safe_ds,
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
            output_dir=safe_out,
            offline_mode=req.offline_mode,
            scan_data_defense=req.scan_data_defense,
            is_vision=req.is_vision,
            is_bitnet=req.is_bitnet,
            is_distributed=req.is_distributed,
            is_agent=req.is_agent,
            tool_format=req.tool_format,
            chat_template=req.chat_template,
            train_on_responses_only=req.train_on_responses_only,
            use_chunked_ce=req.use_chunked_ce,
            use_sequence_packing=req.use_sequence_packing,
            use_galore=req.use_galore,
        )
        return job.to_dict(include_logs=True)

    @app.get("/api/training/remote-gpu/providers")
    def api_remote_gpu_providers() -> Dict[str, Any]:
        return studio_engine.training.list_remote_gpu_providers()

    @app.post("/api/training/remote-gpu/run")
    def api_remote_gpu_run(req: RemoteGPUReq) -> Dict[str, Any]:
        safe_model = _guard_model_or_path(req.model_name)
        safe_ds = _guard_path(req.dataset_path) if req.dataset_path else ""
        try:
            return studio_engine.training.run_remote_gpu_flywheel(
                provider=req.provider,
                model_name=safe_model,
                task=req.task,
                gpu_type=req.gpu_type,
                dataset_path=safe_ds,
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
    def api_experiments() -> Dict[str, Any]:
        return studio_engine.training.get_experiments()

    # ------------------------------------------------------------------
    # 4. RAG Studio (.vaidb, HNSW, GraphRAG, RAGAS) & Workspaces
    # ------------------------------------------------------------------
    @app.get("/api/rag/stats")
    def api_rag_stats() -> Dict[str, Any]:
        return studio_engine.rag.get_stats()

    @app.post("/api/rag/ingest-text")
    def api_rag_ingest_text(req: RagIngestTextReq, request: Request) -> Dict[str, Any]:
        ingest_text = req.text
        dlp_action = "allow"
        rag_dlp_hook = getattr(app.state, "enterprise_rag_dlp_hook", None)
        if callable(rag_dlp_hook):
            dlp_res = rag_dlp_hook(request, ingest_text, f"global_rag_ingest:{req.doc_id}")
            ingest_text = str(dlp_res.get("text", ingest_text))
            dlp_action = str(dlp_res.get("dlp_action", "allow"))
        res = studio_engine.rag.ingest_text(req.doc_id, ingest_text)
        if isinstance(res, dict) and callable(rag_dlp_hook):
            res = {**res, "dlp_action": dlp_action}
        return res

    @app.post("/api/rag/upload")
    async def api_rag_upload(
        request: Request,
        file: UploadFile = File(...),
        chunk_size: int = Form(300, ge=50, le=10000),
    ) -> Dict[str, Any]:
        upload_dir = studio_engine.config.outputs_dir / "rag_docs"
        upload_dir.mkdir(parents=True, exist_ok=True)
        safe_name = StudioConfig.sanitize_filename(file.filename, default="doc.txt")
        dest = (upload_dir / safe_name).resolve()
        if upload_dir.resolve() not in dest.parents:
            raise HTTPException(status_code=400, detail="Invalid upload filename.")
        raw = await _read_upload_bounded(file, studio_engine.config.max_upload_bytes)
        rag_dlp_hook = getattr(app.state, "enterprise_rag_dlp_hook", None)
        dlp_action = "allow"
        if callable(rag_dlp_hook):
            ext = Path(safe_name).suffix.lower()
            if ext in (".txt", ".md", ".json", ".csv", ".tsv", ".jsonl"):
                extracted = raw.decode("utf-8", errors="replace")
            else:
                await anyio.to_thread.run_sync(dest.write_bytes, raw)
                try:
                    extracted, _, _ = await anyio.to_thread.run_sync(
                        lambda: studio_engine.rag.extract_document_text(dest)
                    )
                except Exception as exc:
                    dest.unlink(missing_ok=True)
                    raise HTTPException(
                        status_code=400,
                        detail=f"Unable to extract text for Enterprise DLP scanning: {exc}",
                    )
            if extracted:
                dlp_res = rag_dlp_hook(request, extracted, f"global_rag_upload:{safe_name}")
                dlp_action = str(dlp_res.get("dlp_action", "allow"))
                if dlp_action == "mask":
                    masked_txt = str(dlp_res.get("text", extracted))
                    if ext in (".txt", ".md", ".json", ".csv", ".tsv", ".jsonl"):
                        raw = masked_txt.encode("utf-8")
                    else:
                        dest.unlink(missing_ok=True)
                        res = await anyio.to_thread.run_sync(
                            lambda: studio_engine.rag.ingest_text(safe_name, masked_txt)
                        )
                        return {**res, "filename": safe_name, "dlp_action": "mask"}
        await anyio.to_thread.run_sync(dest.write_bytes, raw)
        try:
            res = await anyio.to_thread.run_sync(
                lambda: studio_engine.rag.ingest_file(str(dest), chunk_size=chunk_size)
            )
            if isinstance(res, dict) and callable(rag_dlp_hook):
                res = {**res, "dlp_action": dlp_action}
            return res
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    @app.post("/api/rag/build-hnsw")
    def api_rag_build_hnsw(req: RagHnswReq) -> Dict[str, Any]:
        return studio_engine.rag.build_hnsw_index(
            m=req.m, ef_construction=req.ef_construction, ef_search=req.ef_search
        )

    @app.post("/api/rag/query")
    def api_rag_query(req: RagQueryReq) -> Dict[str, Any]:
        return studio_engine.rag.query(req.question, top_k=req.top_k, evaluate_ragas=req.evaluate_ragas)

    @app.get("/api/rag/graph")
    def api_rag_graph(limit: int = 60) -> Dict[str, Any]:
        return studio_engine.rag.get_knowledge_graph(limit=limit)

    @app.get("/api/rag/documents")
    def api_rag_list_documents() -> Dict[str, Any]:
        return {"documents": studio_engine.rag.list_documents()}

    @app.get("/api/rag/documents/{doc_id:path}/chunks")
    def api_rag_doc_chunks(doc_id: str, limit: int = 50) -> Dict[str, Any]:
        try:
            return studio_engine.rag.get_document_chunks(doc_id, limit=limit)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    @app.delete("/api/rag/documents/{doc_id:path}")
    def api_rag_delete_document(doc_id: str) -> Dict[str, Any]:
        try:
            return studio_engine.rag.delete_document(doc_id)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    def _workspace_owner_accessible(ws: Dict[str, Any], ent_user: Optional[Dict[str, Any]]) -> bool:
        if not isinstance(ent_user, dict):
            return True
        if str(ent_user.get("role") or "").lower() == "admin":
            return True
        ws_id = str(ws.get("ma_workspace") or "")
        owner = str(ws.get("chu_so_huu") or "").strip().lower()
        caller = str(ent_user.get("username") or "").strip().lower()
        return ws_id == "mac_dinh" or (bool(caller) and owner == caller)

    def _assert_workspace_access(request: Request, workspace_id: str) -> None:
        ent_user = getattr(request.state, "user", None)
        if not isinstance(ent_user, dict) or str(ent_user.get("role") or "").lower() == "admin":
            return
        ws = studio_engine.rag.get_workspace(workspace_id)
        if ws is None:
            raise HTTPException(status_code=404, detail=f"Workspace '{workspace_id}' not found.")
        if not _workspace_owner_accessible(ws, ent_user):
            raise HTTPException(status_code=403, detail=f"Access denied to workspace '{workspace_id}'.")

    def _assert_session_access(request: Request, session_id: str) -> None:
        ent_user = getattr(request.state, "user", None)
        if not isinstance(ent_user, dict) or str(ent_user.get("role") or "").lower() == "admin":
            return
        sess = studio_engine.rag.get_session_info(session_id)
        if sess is None:
            raise HTTPException(status_code=404, detail=f"Workspace session '{session_id}' not found.")
        _assert_workspace_access(request, str(sess.get("ma_workspace") or ""))

    @app.get("/api/workspaces")
    def api_list_workspaces(request: Request) -> Dict[str, Any]:
        ent_user = getattr(request.state, "user", None)
        all_ws = studio_engine.rag.list_workspaces()
        if isinstance(ent_user, dict):
            all_ws = [ws for ws in all_ws if _workspace_owner_accessible(ws, ent_user)]
        return {"workspaces": all_ws}

    @app.post("/api/workspaces")
    def api_create_workspace(req: WorkspaceCreateReq, request: Request) -> Dict[str, Any]:
        ent_user = getattr(request.state, "user", None)
        eff_owner = str(ent_user["username"]).strip().lower() if isinstance(ent_user, dict) and ent_user.get("username") else req.owner
        return studio_engine.rag.create_workspace(req.name, description=req.description, owner=eff_owner)

    @app.get("/api/workspaces/sessions")
    def api_list_sessions(request: Request, workspace_id: Optional[str] = None) -> Dict[str, Any]:
        ent_user = getattr(request.state, "user", None)
        if workspace_id:
            _assert_workspace_access(request, workspace_id)
            return {"sessions": studio_engine.rag.list_sessions(workspace_id=workspace_id)}
        sessions = studio_engine.rag.list_sessions(workspace_id=None)
        if isinstance(ent_user, dict) and str(ent_user.get("role") or "").lower() != "admin":
            allowed_ws = {
                str(ws.get("ma_workspace") or "")
                for ws in studio_engine.rag.list_workspaces()
                if _workspace_owner_accessible(ws, ent_user)
            }
            sessions = [s for s in sessions if str(s.get("ma_workspace") or "") in allowed_ws]
        return {"sessions": sessions}

    @app.post("/api/workspaces/sessions")
    def api_create_session(req: SessionCreateReq, request: Request) -> Dict[str, Any]:
        _assert_workspace_access(request, req.workspace_id)
        return studio_engine.rag.create_session(workspace_id=req.workspace_id, title=req.title)

    @app.get("/api/workspaces/messages")
    def api_session_messages(session_id: str, request: Request) -> Dict[str, Any]:
        _assert_session_access(request, session_id)
        return {"messages": studio_engine.rag.get_session_history(session_id)}

    @app.post("/api/workspaces/messages")
    def api_send_session_message(req: SessionMessageReq, request: Request) -> Dict[str, Any]:
        _assert_session_access(request, req.session_id)
        return studio_engine.rag.send_workspace_message(req.session_id, req.message)

    @app.post("/api/workspaces/feedback")
    def api_session_feedback(req: SessionFeedbackReq, request: Request) -> Dict[str, Any]:
        ent_user = getattr(request.state, "user", None)
        if isinstance(ent_user, dict) and str(ent_user.get("role") or "").lower() != "admin":
            ws_id = studio_engine.rag.get_message_workspace_id(req.message_id)
            if not ws_id:
                raise HTTPException(status_code=404, detail="Workspace message not found.")
            _assert_workspace_access(request, ws_id)
        return studio_engine.rag.rate_workspace_message(
            message_id=req.message_id,
            rating=req.rating,
            corrected_answer=req.corrected_answer,
        )

    @app.post("/api/workspaces/export-dpo")
    def api_export_workspace_dpo(req: ExportWorkspaceDpoReq, request: Request) -> Dict[str, Any]:
        ent_user = getattr(request.state, "user", None)
        if req.workspace_id:
            _assert_workspace_access(request, req.workspace_id)
        elif isinstance(ent_user, dict) and str(ent_user.get("role") or "").lower() != "admin":
            raise HTTPException(status_code=403, detail="Non-admin users must specify their own workspace_id to export DPO data.")
        extra_pairs: List[Dict[str, Any]] = []
        if req.include_chat_studio:
            if isinstance(ent_user, dict) and str(ent_user.get("role") or "").lower() != "admin":
                owner_filter: Optional[str] = f"user:{ent_user['username']}"
            elif isinstance(ent_user, dict):
                owner_filter = None
            else:
                owner_filter = "default"
            extra_pairs = studio_engine.agents.collect_chat_dpo_pairs(owner_key=owner_filter)
        return studio_engine.rag.export_workspace_dpo(
            workspace_id=req.workspace_id,
            mask_pii=req.mask_pii,
            filter_noise=req.filter_noise,
            extra_dpo_pairs=extra_pairs,
        )

    # ------------------------------------------------------------------
    # 5. Chat/Edge Inference, Agents, Swarm & Workflow DAG
    # ------------------------------------------------------------------
    def _resolve_chat_owner_key(request: Request) -> str:
        ent_user = getattr(request.state, "user", None)
        if isinstance(ent_user, dict) and ent_user.get("username"):
            return f"user:{ent_user['username']}"
        return "default"

    def _resolve_chat_session_key(request: Request, explicit_session_id: Optional[str] = None) -> str:
        ent_user = getattr(request.state, "user", None)
        if isinstance(ent_user, dict) and ent_user.get("username"):
            base = f"user:{ent_user['username']}"
            if explicit_session_id and explicit_session_id.strip():
                return f"{base}:{explicit_session_id.strip()[:64]}"
            return base
        if explicit_session_id and explicit_session_id.strip():
            return f"sess:{explicit_session_id.strip()[:64]}"
        return "default"

    @app.get("/api/chat/config")
    def api_chat_get_config(request: Request) -> Dict[str, Any]:
        owner_key = _resolve_chat_owner_key(request)
        loaded = studio_engine.agents.hydrate_saved_config(owner_key)
        return {
            "config": studio_engine.agents.get_chat_config(owner_key, include_secret=False),
            "loaded": loaded,
        }

    @app.post("/api/chat/config")
    def api_chat_save_config(req: ChatConfigSaveReq, request: Request) -> Dict[str, Any]:
        owner_key = _resolve_chat_owner_key(request)
        updates = req.model_dump(exclude_none=True)
        if updates.get("base_url"):
            bk = str(updates.get("backend") or "").strip().lower()
            allow_priv = bk not in ("openai", "gemini", "anthropic")
            updates["base_url"] = _validate_external_base_url(updates["base_url"], allow_private=allow_priv)
        saved = studio_engine.agents.save_chat_config(owner_key, updates)
        return {"status": "saved", "config": saved}

    @app.get("/api/chat/sessions")
    def api_chat_list_sessions(request: Request) -> Dict[str, Any]:
        owner_key = _resolve_chat_owner_key(request)
        return {"sessions": studio_engine.agents.list_chat_sessions(owner_key)}

    @app.post("/api/chat/sessions")
    def api_chat_create_session(req: ChatSessionCreateReq, request: Request) -> Dict[str, Any]:
        owner_key = _resolve_chat_owner_key(request)
        rec = studio_engine.agents.create_chat_session(
            owner_key,
            title=req.title,
            system_prompt=req.system_prompt,
            tenant_id=req.tenant_id,
        )
        return {"session": rec}

    @app.get("/api/chat/sessions/{chat_id}")
    def api_chat_get_session(chat_id: str, request: Request) -> Dict[str, Any]:
        owner_key = _resolve_chat_owner_key(request)
        rec = studio_engine.agents.get_chat_session(owner_key, chat_id)
        if rec is None:
            raise HTTPException(status_code=404, detail="Chat session not found.")
        return {"session": rec}

    @app.delete("/api/chat/sessions/{chat_id}")
    def api_chat_delete_session(chat_id: str, request: Request) -> Dict[str, Any]:
        owner_key = _resolve_chat_owner_key(request)
        deleted = studio_engine.agents.delete_chat_session(owner_key, chat_id)
        if not deleted:
            raise HTTPException(status_code=404, detail="Chat session not found.")
        return {"status": "deleted", "chat_id": chat_id}

    @app.post("/api/chat/sessions/{chat_id}/feedback")
    def api_chat_session_feedback(chat_id: str, req: ChatMessageFeedbackReq, request: Request) -> Dict[str, Any]:
        owner_key = _resolve_chat_owner_key(request)
        try:
            return studio_engine.agents.rate_chat_message(
                owner_key=owner_key,
                chat_id=chat_id,
                message_index=req.message_index,
                rating=req.rating,
                corrected_answer=req.corrected_answer,
            )
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc))
        except (IndexError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    @app.get("/api/models/catalog")
    def api_models_catalog() -> Dict[str, Any]:
        """Curated 2025-2026 Hugging Face, Ollama, and Cloud Frontier AI model catalog + host capabilities."""
        hw = studio_engine.monitor.classify_hardware_profile()
        return {
            "hf_models": HF_BASE_MODELS,
            "ollama_models": OLLAMA_RECOMMENDED_MODELS,
            "cloud_models": CLOUD_API_MODELS,
            "capabilities": detect_local_inference_capabilities(),
            "hardware_profile": hw,
        }

    @app.get("/api/models/inventory")
    def api_models_inventory(request: Request) -> Dict[str, Any]:
        """List local Fine-Tuned checkpoints, LoRA/DoRA adapters, GGUF exports, and Registry aliases ready to run."""
        sess_key = _resolve_chat_session_key(request, None)
        inv = studio_engine.agents.list_local_model_inventory()
        inv["loaded"] = studio_engine.agents.get_loaded_model_info(sess_key)
        inv["config"] = studio_engine.agents.get_chat_config(_resolve_chat_owner_key(request), include_secret=False)
        return inv

    @app.post("/api/models/unload")
    def api_models_unload() -> Dict[str, Any]:
        """Unload active HuggingFace / LoRA / Edge weights from RAM/VRAM cleanly."""
        return studio_engine.free_memory()

    @app.post("/api/chat/load")
    def api_chat_load(req: LoadChatModelReq, request: Request) -> Dict[str, Any]:
        backend_norm = (req.backend or "").lower().strip()
        provider_norm = (req.provider or "").lower().strip()
        allow_priv = (provider_norm or backend_norm) not in ("openai", "gemini", "anthropic")
        safe_base_url = _validate_external_base_url(req.base_url, allow_private=allow_priv)
        if backend_norm in ("edge", "transformers", "lora", "hf", "auto") and not req.provider:
            safe_model = _guard_model_or_path(req.model_path)
        else:
            safe_model = (req.model_path or "").strip()
        safe_lora = _guard_path(req.lora_path) if (req.lora_path or "").strip() else ""
        sess_key = _resolve_chat_session_key(request, req.session_id)
        msg = studio_engine.agents.load_chat_model(
            model_path=safe_model,
            backend=req.backend,
            provider=req.provider,
            api_key=req.api_key,
            base_url=safe_base_url,
            session_key=sess_key,
            save_config=req.save_config and not req.session_id,
            system_prompt=req.system_prompt,
            temperature=req.temperature,
            max_tokens=req.max_tokens,
            lora_path=safe_lora,
            quantization=req.quantization,
            hf_token=req.hf_token,
        )
        if isinstance(msg, str) and msg.startswith("Failed to load"):
            raise HTTPException(status_code=400, detail=msg)
        return {
            "status": msg,
            "loaded": studio_engine.agents.get_loaded_model_info(sess_key),
            "config": studio_engine.agents.get_chat_config(_resolve_chat_owner_key(request), include_secret=False),
        }

    @app.post("/api/chat/stream")
    def api_chat_stream(req: ChatStreamReq, request: Request):
        owner_key = _resolve_chat_owner_key(request)
        sess_key = _resolve_chat_session_key(request, req.session_id)
        if not req.session_id:
            studio_engine.agents.hydrate_saved_config(owner_key)

        saved_cfg = studio_engine.agents.get_chat_config(owner_key, include_secret=False)
        eff_system_prompt = req.system_prompt if req.system_prompt else str(saved_cfg.get("system_prompt") or "")
        eff_temp = req.temperature
        eff_max_tokens = req.max_tokens

        user_msg = req.message
        safe_history: List[Dict[str, str]] = list(req.history or [])
        rag_context_override: Optional[str] = None
        citations: List[Dict[str, Any]] = []
        dlp_action = "allow"
        clean_tid = (req.tenant_id or "").strip()

        # Enterprise DLP + AI Firewall + Tenant RAG hook (runs for ALL Enterprise chats, both global and tenant-scoped!)
        ent_hook = getattr(app.state, "enterprise_chat_rag_hook", None)
        if callable(ent_hook):
            hook_res = ent_hook(request, clean_tid, user_msg, safe_history)
            user_msg = str(hook_res.get("message", user_msg))
            if "history" in hook_res and isinstance(hook_res["history"], list):
                safe_history = hook_res["history"]
            rag_context_override = hook_res.get("context_prefix") or None
            citations = list(hook_res.get("citations") or [])
            dlp_action = str(hook_res.get("dlp_action") or "allow")

        if not clean_tid and req.enable_rag:
            try:
                hits = studio_engine.rag.search(user_msg, top_k=3)
                citations = studio_engine.rag.build_citations(hits)
            except Exception:
                citations = []

        chat_id = (req.chat_id or "").strip()
        if chat_id:
            # Always persist the DLP-sanitized user_msg (never raw unmasked PII!)
            studio_engine.agents.append_chat_message(
                owner_key,
                chat_id,
                "user",
                user_msg,
                tenant_id=clean_tid,
                system_prompt=eff_system_prompt,
            )

        egress_dlp_hook = getattr(app.state, "enterprise_egress_dlp_hook", None)

        def _gen():
            last_text = ""
            for partial in studio_engine.agents.chat_inference_stream(
                message=user_msg,
                history=safe_history,
                enable_memgpt=req.enable_memgpt,
                enable_rag=req.enable_rag and not bool(clean_tid),
                show_speed=req.show_speed,
                session_key=sess_key,
                system_prompt=eff_system_prompt,
                temperature=eff_temp,
                max_tokens=eff_max_tokens,
                rag_context_override=rag_context_override,
                top_p=req.top_p,
                repetition_penalty=req.repetition_penalty,
            ):
                last_text = partial
                if not callable(egress_dlp_hook):
                    yield _sse_frame("token", {"text": partial})
            if callable(egress_dlp_hook) and last_text:
                eg_res = egress_dlp_hook(request, last_text, f"studio_chat_egress:{clean_tid or 'global'}")
                last_text = str(eg_res.get("text", last_text))
                if eg_res.get("dlp_action") in ("mask", "block"):
                    nonlocal dlp_action
                    dlp_action = str(eg_res["dlp_action"])
                yield _sse_frame("token", {"text": last_text})
            model_info = studio_engine.agents.get_loaded_model_info(sess_key)
            if chat_id:
                studio_engine.agents.append_chat_message(
                    owner_key,
                    chat_id,
                    "assistant",
                    last_text,
                    citations=citations,
                    model=str(model_info.get("model") or model_info.get("backend") or "edge"),
                    tenant_id=clean_tid,
                )
            yield _sse_frame(
                "done",
                {
                    "text": last_text,
                    "model": model_info,
                    "citations": citations,
                    "chat_id": chat_id or None,
                    "tenant_id": clean_tid or None,
                    "dlp_action": dlp_action,
                },
            )

        return StreamingResponse(_gen(), media_type="text/event-stream")

    @app.post("/api/agents/optimize-prompt")
    def api_optimize_prompt(req: OptimizePromptReq) -> Dict[str, Any]:
        prompt = studio_engine.agents.optimize_prompt(
            raw_prompt=req.raw_prompt,
            provider=req.provider,
            api_key=req.api_key,
            model_name=req.model_name,
        )
        return {"optimized_prompt": prompt}

    @app.get("/api/prompts")
    def api_list_prompts(department: Optional[str] = None, q: Optional[str] = None) -> Dict[str, Any]:
        prompts = studio_engine.agents.list_prompts(department=department, query=q)
        departments = sorted({str(p.get("department") or "Chung") for p in studio_engine.agents.list_prompts()})
        return {"prompts": prompts, "departments": departments}

    @app.post("/api/prompts")
    def api_create_prompt(req: PromptCreateReq, request: Request) -> Dict[str, Any]:
        ent_user = getattr(request.state, "user", None)
        owner = str(ent_user["username"]) if isinstance(ent_user, dict) and ent_user.get("username") else "local"
        try:
            rec = studio_engine.agents.create_prompt(req.model_dump(), owner=owner)
            return {"status": "created", "prompt": rec}
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    @app.put("/api/prompts/{prompt_id}")
    def api_update_prompt(prompt_id: str, req: PromptUpdateReq, request: Request) -> Dict[str, Any]:
        ent_user = getattr(request.state, "user", None)
        owner = str(ent_user["username"]) if isinstance(ent_user, dict) and ent_user.get("username") else "local"
        is_admin = (not isinstance(ent_user, dict)) or ent_user.get("role") == "admin"
        try:
            rec = studio_engine.agents.update_prompt(prompt_id, req.model_dump(exclude_none=True), actor=owner, is_admin=is_admin)
            return {"status": "updated", "prompt": rec}
        except PermissionError as exc:
            raise HTTPException(status_code=403, detail=str(exc))
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc))

    @app.delete("/api/prompts/{prompt_id}")
    def api_delete_prompt(prompt_id: str, request: Request) -> Dict[str, Any]:
        ent_user = getattr(request.state, "user", None)
        owner = str(ent_user["username"]) if isinstance(ent_user, dict) and ent_user.get("username") else "local"
        is_admin = (not isinstance(ent_user, dict)) or ent_user.get("role") == "admin"
        try:
            ok = studio_engine.agents.delete_prompt(prompt_id, actor=owner, is_admin=is_admin)
        except PermissionError as exc:
            raise HTTPException(status_code=403, detail=str(exc))
        if not ok:
            raise HTTPException(status_code=404, detail="Prompt not found.")
        return {"status": "deleted", "id": prompt_id}

    @app.post("/api/agents/swarm")
    def api_run_swarm(req: SwarmReq) -> Dict[str, Any]:
        safe_model = _guard_model_or_path(req.model_path, allow_empty=True)
        return studio_engine.agents.run_swarm(req.task, model_path=safe_model)

    def _req_actor(request: Request) -> str:
        ent_user = getattr(request.state, "user", None)
        return str(ent_user.get("username") or "local") if isinstance(ent_user, dict) else "local"

    def _req_role(request: Request) -> str:
        ent_user = getattr(request.state, "user", None)
        return str(ent_user.get("role") or "admin") if isinstance(ent_user, dict) else "admin"

    @app.get("/api/workflow/catalog")
    def api_workflow_catalog() -> Dict[str, Any]:
        return studio_engine.agents.get_workflow_catalog()

    @app.get("/api/workflow/saved")
    def api_workflow_saved_list(tenant_id: Optional[str] = None) -> Dict[str, Any]:
        return {"workflows": studio_engine.agents.list_saved_workflows(tenant_id=tenant_id)}

    @app.post("/api/workflow/saved")
    def api_workflow_saved_create(req: WorkflowSaveReq, request: Request) -> Dict[str, Any]:
        try:
            wf = studio_engine.agents.save_workflow(
                name=req.name,
                nodes=req.nodes,
                description=req.description,
                schedule_cron=req.schedule_cron,
                tenant_id=req.tenant_id,
                owner=_req_actor(request),
                workflow_id=req.workflow_id,
            )
            return {"status": "saved", "workflow": wf}
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    @app.delete("/api/workflow/saved/{workflow_id}")
    def api_workflow_saved_delete(workflow_id: str) -> Dict[str, Any]:
        if not studio_engine.agents.delete_workflow(workflow_id):
            raise HTTPException(status_code=404, detail="Workflow not found.")
        return {"status": "deleted", "workflow_id": workflow_id}

    @app.get("/api/workflow/runs")
    def api_workflow_runs(tenant_id: Optional[str] = None, limit: int = 30) -> Dict[str, Any]:
        return {"runs": studio_engine.agents.get_workflow_runs(tenant_id=tenant_id, limit=limit)}

    @app.post("/api/workflow/run-dag")
    def api_workflow_run_dag(req: WorkflowDagReq, request: Request) -> Dict[str, Any]:
        nodes_to_run = list(req.nodes or [])
        effective_tid = (req.tenant_id or "").strip() or None
        if req.workflow_id and not nodes_to_run:
            saved = studio_engine.agents.get_saved_workflow(req.workflow_id)
            if not saved:
                raise HTTPException(status_code=404, detail="Saved workflow not found.")
            nodes_to_run = list(saved.get("nodes") or [])
            if not effective_tid and saved.get("tenant_id"):
                effective_tid = str(saved["tenant_id"]).strip() or None

        tenant_rag = None
        if effective_tid:
            tmgr = getattr(app.state, "tenant_manager", None)
            if tmgr is not None:
                gw_ref = getattr(app.state, "enterprise_gateway", None)
                actor_user = _req_actor(request)
                actor_role = _req_role(request)
                if gw_ref is not None and actor_role != "admin":
                    if effective_tid not in set(gw_ref.list_user_tenants(actor_user)):
                        raise HTTPException(status_code=403, detail=f"Not authorized to run DAG on tenant '{effective_tid}'.")
                try:
                    effective_tid = tmgr.sanitize_tenant_id(effective_tid)
                    tenant_rag = tmgr.get_tenant_rag(effective_tid, create_if_missing=True)
                except ValueError as exc:
                    raise HTTPException(status_code=400, detail=str(exc))

        tool_exec = None
        mcp_ref = getattr(app.state, "mcp_hub", None)
        if mcp_ref is not None:
            gw_ref = getattr(app.state, "enterprise_gateway", None)
            pii_ref = getattr(app.state, "pii_masker", None)
            actor_user = _req_actor(request)
            actor_role = _req_role(request)
            allowed_t = set(gw_ref.list_user_tenants(actor_user)) if (gw_ref is not None and actor_role != "admin") else None
            tool_exec = lambda tname, targs: mcp_ref.dispatch_tool_call(
                tname, targs, role=actor_role, allowed_tenants=allowed_t, pii_masker=pii_ref
            )

        try:
            return studio_engine.agents.execute_llmops_dag(
                nodes_to_run,
                dataset_sample=req.dataset_sample,
                tenant_id=effective_tid,
                tenant_rag=tenant_rag,
                tool_executor=tool_exec,
                workflow_id=req.workflow_id,
                actor=_req_actor(request),
            )
        except HTTPException:
            raise
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    @app.post("/api/workflow/run-classic")
    def api_workflow_run_classic(req: ClassicTemplateReq) -> Dict[str, Any]:
        try:
            return studio_engine.agents.run_classic_ml_template(req.template_name)
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    if edition != "Enterprise":
        @app.post("/api/v1/embeddings")
        def api_oss_embeddings(req: EmbeddingsReq) -> Dict[str, Any]:
            raw_in = req.input
            texts = [str(x) for x in raw_in] if isinstance(raw_in, list) else [str(raw_in or "")]
            if not texts or len(texts) > 64:
                raise HTTPException(status_code=400, detail="input must contain between 1 and 64 strings.")
            vecs = studio_engine.rag.embed_texts(texts)
            prompt_toks = sum(max(1, len(t.split())) for t in texts)
            return {
                "object": "list",
                "model": req.model or "evonet-vn-embedding",
                "data": [
                    {"object": "embedding", "index": i, "embedding": v}
                    for i, v in enumerate(vecs)
                ],
                "usage": {"prompt_tokens": prompt_toks, "total_tokens": prompt_toks},
            }

        @app.get("/metrics", response_class=PlainTextResponse)
        def api_oss_metrics() -> str:
            sys_stats = studio_engine.monitor.get_system_stats()
            jobs_list = studio_engine.jobs.list_jobs()
            by_status: Dict[str, int] = {}
            for j in jobs_list:
                st = str(j.get("status") or "unknown")
                by_status[st] = by_status.get(st, 0) + 1
            rag_docs = len(studio_engine.rag.list_documents())
            lines = [
                "# HELP evonet_studio_uptime_seconds Studio process uptime in seconds",
                "# TYPE evonet_studio_uptime_seconds gauge",
                f'evonet_studio_uptime_seconds{{edition="oss"}} {sys_stats.get("uptime_seconds", 0.0)}',
                "# HELP evonet_rag_documents_total Indexed RAG documents in .vaidb",
                "# TYPE evonet_rag_documents_total gauge",
                f"evonet_rag_documents_total {rag_docs}",
                "# HELP evonet_gpu_cost_usd_total Cumulative recorded GPU training cost in USD",
                "# TYPE evonet_gpu_cost_usd_total counter",
                f"evonet_gpu_cost_usd_total {round(float(studio_engine.monitor.total_gpu_cost_usd), 6)}",
                "# HELP evonet_jobs_total Studio background jobs grouped by status",
                "# TYPE evonet_jobs_total gauge",
            ]
            for st, cnt in sorted(by_status.items()):
                lines.append(f'evonet_jobs_total{{status="{st}"}} {cnt}')
            return "\n".join(lines) + "\n"

    # ------------------------------------------------------------------
    # 6. Eval Gate, Firewall/Red-Team, Benchmarks, Arena & Flywheel
    # ------------------------------------------------------------------
    @app.post("/api/eval/gate")
    def api_eval_gate(req: EvalGateReq) -> Dict[str, Any]:
        return studio_engine.eval.run_eval_gate(
            sample_limit=req.sample_limit,
            with_baseline_bootstrap=req.with_baseline_bootstrap,
            min_pass_score=req.min_pass_score,
        )

    @app.post("/api/eval/firewall")
    def api_eval_firewall(req: FirewallTestReq) -> Dict[str, Any]:
        return studio_engine.eval.test_firewall_prompt(req.prompt)

    @app.post("/api/eval/red-team")
    def api_eval_red_team() -> Dict[str, Any]:
        return studio_engine.eval.run_red_team_audit()

    @app.post("/api/eval/benchmark/vn")
    def api_eval_vn_benchmark(req: VnBenchmarkReq) -> Dict[str, Any]:
        return studio_engine.eval.run_vietnamese_benchmark(tasks=req.tasks)

    @app.post("/api/eval/benchmark/comparative")
    def api_eval_comparative() -> Dict[str, Any]:
        return studio_engine.eval.run_comparative_benchmark()

    @app.post("/api/eval/benchmark/lm-eval")
    def api_eval_lm_eval(req: LmEvalReq) -> Dict[str, Any]:
        safe_model = _guard_model_or_path(req.model_path)
        for task_name in req.tasks:
            if not _SAFE_TASK_RE.match(str(task_name or "")):
                raise HTTPException(status_code=400, detail=f"Invalid benchmark task name '{task_name}'.")
        job = studio_engine.eval.start_lm_eval_job(
            model_path=safe_model,
            tasks=req.tasks,
            num_fewshot=req.num_fewshot,
            limit=req.limit,
        )
        return job.to_dict(include_logs=True)

    @app.post("/api/eval/evaluate")
    def api_eval_evaluate(req: EvaluateModelReq) -> Dict[str, Any]:
        safe_model = _guard_model_or_path(req.model_path)
        safe_ds = _guard_path(req.dataset_path) if req.dataset_path else ""
        return studio_engine.eval.evaluate_model(
            model_path=safe_model,
            dataset_path=safe_ds,
            method=req.method,
            metric_name=req.metric_name,
            judge_provider=req.judge_provider,
            judge_model=req.judge_model,
            api_key=req.api_key,
            sample_size=req.sample_size,
        )

    @app.post("/api/arena/fight")
    def api_arena_fight(req: ArenaFightReq) -> Dict[str, Any]:
        a, b = studio_engine.eval.arena_chat(
            prompt=req.prompt,
            provider=req.provider,
            api_key=req.api_key,
            model_name=req.model_name,
        )
        return {"response_a": a, "response_b": b}

    @app.post("/api/arena/compare")
    def api_arena_compare(req: ArenaCompareReq) -> Dict[str, Any]:
        return studio_engine.eval.arena_compare(
            prompt=req.prompt,
            provider=req.provider,
            api_key=req.api_key,
            model_a=req.model_a,
            model_b=req.model_b,
            temperature=req.temperature,
            top_p=req.top_p,
            min_p=req.min_p,
            repeat_penalty=req.repeat_penalty,
            max_tokens=req.max_tokens,
        )

    @app.post("/api/arena/vote")
    def api_arena_vote(req: ArenaVoteReq) -> Dict[str, Any]:
        msg = studio_engine.eval.save_arena_vote(req.prompt, req.chosen, req.rejected)
        return {"status": "saved", "message": msg}

    @app.get("/api/flywheel/logs")
    def api_flywheel_logs() -> Dict[str, Any]:
        logs = studio_engine.eval.get_telemetry_logs()
        return {"logs": logs, "bad_logs": [x for x in logs if x.get("score") == -1]}

    @app.post("/api/flywheel/correct")
    def api_flywheel_correct(req: ArenaVoteReq) -> Dict[str, Any]:
        msg = studio_engine.eval.save_arena_vote(req.prompt, req.chosen, req.rejected)
        return {"status": "saved", "message": msg}

    @app.post("/api/flywheel/filter-dpo")
    def api_flywheel_filter_dpo(req: FilterDpoReq) -> Dict[str, Any]:
        safe_fp = _guard_path(req.file_path)
        return studio_engine.eval.filter_dpo_preferences(safe_fp)

    # ------------------------------------------------------------------
    # 7. Model Registry, Export, Cloud Sync & 1-Click Deployment
    # ------------------------------------------------------------------
    @app.get("/api/registry/models")
    def api_registry_list(name: Optional[str] = None) -> Dict[str, Any]:
        safe_name = _guard_identifier(name, "model name") if name else None
        return studio_engine.deploy.list_registered_models(name=safe_name)

    @app.get("/api/registry/resolve")
    def api_registry_resolve(spec: str = "@production") -> Dict[str, Any]:
        """Resolve '@production' or '<model_name>@<alias>' to its active registered artifact."""
        effective, meta = studio_engine.deploy.resolve_model_alias(spec)
        if meta is None:
            raise HTTPException(status_code=404, detail=f"No registered model found for alias '{spec}'.")
        return {"spec": spec, "effective_model": effective, "resolved": meta}

    @app.post("/api/registry/register")
    def api_registry_register(req: RegistryRegisterReq) -> Dict[str, Any]:
        safe_name = _guard_identifier(req.name, "model name")
        safe_ver = _guard_identifier(req.version, "version") if req.version else None
        safe_artifact = _guard_path(req.artifact_path) if req.artifact_path else ""
        return studio_engine.deploy.register_model_artifact(
            name=safe_name,
            version=safe_ver,
            metrics=req.metrics,
            params=req.params,
            tags=req.tags,
            notes=req.notes,
            artifact_path=safe_artifact,
        )

    @app.post("/api/registry/promote")
    def api_registry_promote(req: RegistryPromoteReq) -> Dict[str, Any]:
        safe_name = _guard_identifier(req.name, "model name")
        safe_ver = _guard_identifier(req.version, "version")
        safe_alias = _guard_identifier(req.alias, "alias")
        try:
            return studio_engine.deploy.promote_model(safe_name, safe_ver, alias=safe_alias)
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    @app.post("/api/registry/rollback")
    def api_registry_rollback(req: RegistryRollbackReq) -> Dict[str, Any]:
        safe_name = _guard_identifier(req.name, "model name")
        safe_target = _guard_identifier(req.target_version, "target_version") if req.target_version else None
        safe_alias = _guard_identifier(req.alias, "alias")
        try:
            return studio_engine.deploy.rollback_model(
                safe_name, target_version=safe_target, alias=safe_alias
            )
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    @app.post("/api/export/merge-lora")
    def api_merge_lora(req: MergeLoraReq) -> Dict[str, Any]:
        safe_base = _guard_model_or_path(req.base_model)
        safe_lora = _guard_path(req.lora_path)
        safe_out = _guard_write_path(req.out_path)
        job = studio_engine.deploy.start_merge_lora_job(safe_base, safe_lora, safe_out)
        return job.to_dict(include_logs=True)

    @app.post("/api/export/gguf")
    def api_export_gguf(req: ExportGgufReq) -> Dict[str, Any]:
        safe_path = _guard_write_path(req.model_path)
        return studio_engine.deploy.export_gguf(safe_path, quantization=req.quantization)

    @app.post("/api/export/gguf-matrix")
    def api_export_gguf_matrix(req: ExportGgufMatrixReq) -> Dict[str, Any]:
        safe_path = _guard_write_path(req.model_path)
        return studio_engine.deploy.export_gguf_matrix(safe_path, quantizations=req.quantizations)

    @app.get("/api/deploy/storage")
    def api_deploy_storage_list() -> Dict[str, Any]:
        return studio_engine.deploy.list_storage_artifacts()

    @app.delete("/api/deploy/storage")
    def api_deploy_storage_delete(path: str) -> Dict[str, Any]:
        try:
            return studio_engine.deploy.delete_storage_artifact(path)
        except PermissionError as exc:
            raise HTTPException(status_code=403, detail=str(exc))
        except FileNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc))
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    @app.post("/api/export/onnx")
    def api_export_onnx(req: ExportOnnxReq) -> Dict[str, Any]:
        safe_model = _guard_path(req.model_path) if req.model_path else str(studio_engine.config.outputs_dir / "evonet_model")
        safe_out = _guard_write_path(req.output_path) if req.output_path else _guard_write_path(f"{safe_model}.onnx")
        return studio_engine.deploy.export_onnx(model_path=safe_model, output_path=safe_out)

    @app.get("/api/edge/catalog")
    def api_edge_catalog() -> Dict[str, Any]:
        return studio_engine.deploy.get_edge_catalog()

    @app.post("/api/edge/pull")
    def api_edge_pull(req: EdgePullReq) -> Dict[str, Any]:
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
    def api_push_hub(req: PushHubReq) -> Dict[str, Any]:
        safe_model_dir = _guard_path(req.model_path)
        job = studio_engine.deploy.start_push_to_hub_job(safe_model_dir, req.token, req.repo_id)
        return job.to_dict(include_logs=True)

    @app.post("/api/export/push-ollama")
    def api_push_ollama(req: PushOllamaReq) -> Dict[str, Any]:
        safe_gguf = _guard_path(req.gguf_path)
        if any(ch in safe_gguf for ch in ("\r", "\n")):
            raise HTTPException(status_code=400, detail="Invalid GGUF path.")
        ollama_name = (req.model_name or "").strip()
        if not _SAFE_OLLAMA_NAME_RE.match(ollama_name) or ".." in ollama_name:
            raise HTTPException(
                status_code=400,
                detail="Invalid Ollama model_name: only alphanumeric and '._:-' allowed.",
            )
        job = studio_engine.deploy.start_push_to_ollama_job(safe_gguf, ollama_name)
        return job.to_dict(include_logs=True)

    @app.post("/api/cloud/backup")
    def api_cloud_backup(req: CloudSyncReq) -> Dict[str, Any]:
        job = studio_engine.deploy.start_cloud_backup_job(req.hf_token, req.repo_id)
        return job.to_dict(include_logs=True)

    @app.post("/api/cloud/restore")
    def api_cloud_restore(req: CloudSyncReq) -> Dict[str, Any]:
        job = studio_engine.deploy.start_cloud_restore_job(req.hf_token, req.repo_id)
        return job.to_dict(include_logs=True)

    @app.get("/api/deploy/status")
    def api_deploy_status() -> Dict[str, Any]:
        return studio_engine.deploy.get_server_status()

    @app.post("/api/deploy/start")
    def api_deploy_start(req: DeployStartReq) -> Dict[str, Any]:
        safe_model = _guard_model_or_path(req.model_path)
        safe_path_b = _guard_model_or_path(req.path_b, allow_empty=True) if req.ab_enable and req.path_b else ""
        safe_loras_json = ""
        if req.loras_json and req.loras_json.strip():
            try:
                parsed_loras = json.loads(req.loras_json)
            except json.JSONDecodeError as exc:
                raise HTTPException(status_code=400, detail=f"Invalid loras_json: {exc}")
            if not isinstance(parsed_loras, dict):
                raise HTTPException(status_code=400, detail="loras_json must be a JSON object mapping expert -> path.")
            validated_loras: Dict[str, str] = {}
            for exp_name, exp_path in parsed_loras.items():
                clean_exp = _guard_identifier(str(exp_name), "lora expert name")
                validated_loras[clean_exp] = _guard_path(str(exp_path))
            safe_loras_json = json.dumps(validated_loras)
        return studio_engine.deploy.start_server(
            model_path=safe_model,
            engine_type=req.engine_type,
            port=req.port,
            loras_json=safe_loras_json,
            ab_enable=req.ab_enable,
            path_b=safe_path_b,
            split=req.split,
            api_key=req.api_key,
        )

    @app.post("/api/deploy/stop")
    def api_deploy_stop() -> Dict[str, Any]:
        return studio_engine.deploy.stop_server()

    # ------------------------------------------------------------------
    # 8. In-Studio Account, 14-Day Trial, License Activation & Cython Runtime Installer
    # ------------------------------------------------------------------
    def _effective_pub_key() -> str:
        return get_effective_public_key_hex(public_key_hex)

    def _portal_request(
        method: str,
        endpoint_path: str,
        *,
        json_body: Optional[Dict[str, Any]] = None,
        bearer_token: Optional[str] = None,
        timeout: float = 20.0,
    ) -> Any:
        target_url = f"{studio_engine.config.portal_url}{endpoint_path}"
        hdrs: Dict[str, str] = {}
        if json_body is not None:
            hdrs["Content-Type"] = "application/json"
        if bearer_token:
            hdrs["Authorization"] = f"Bearer {bearer_token}"
        if portal_http_request is not None:
            return portal_http_request(method, target_url, json=json_body, headers=hdrs, timeout=timeout)
        import httpx

        return httpx.request(method, target_url, json=json_body, headers=hdrs, timeout=timeout)

    def _save_and_maybe_upgrade(
        license_text: str,
        *,
        admin_email: str = "",
        admin_password: str = "",
    ) -> Dict[str, Any]:
        mac = get_machine_mac()
        pub_key = _effective_pub_key()
        ok, lic_info = verify_license_envelope_oss(license_text, public_key_hex=pub_key, expected_mac=mac)
        if not ok:
            raise HTTPException(status_code=400, detail=f"Từ chối chứng thư bản quyền: {lic_info}")

        target_path = get_writable_license_path(studio_engine.config.base_dir, studio_engine.config.data_dir)
        target_path.parent.mkdir(parents=True, exist_ok=True)
        tmp_path = target_path.with_suffix(".key.tmp")
        tmp_path.write_text(license_text.strip(), encoding="utf-8")
        tmp_path.replace(target_path)

        rt = detect_enterprise_runtime()
        if rt["installed"] and runtime_controller is not None:
            upgrade_res = runtime_controller.activate_enterprise(
                license_file=str(target_path),
                public_key_hex=pub_key,
                admin_email=admin_email.strip().lower() or None,
                admin_password=admin_password or None,
            )
            return {
                "status": "upgraded",
                "edition": "Enterprise",
                "license_file": str(target_path),
                "license": lic_info,
                "runtime": rt,
                "sso": upgrade_res.get("sso"),
            }

        return {
            "status": "license_saved_runtime_required" if not rt["installed"] else "license_saved",
            "edition": edition,
            "license_file": str(target_path),
            "license": lic_info,
            "runtime": rt,
            "docker_image": DEFAULT_ENTERPRISE_DOCKER_IMAGE,
            "platform": get_platform_wheel_tags(),
        }

    @app.get("/api/account/status")
    def api_account_status() -> Dict[str, Any]:
        mac = get_machine_mac()
        pub_key = _effective_pub_key()
        rt = detect_enterprise_runtime()
        lic_path = find_existing_license_file(studio_engine.config.base_dir, studio_engine.config.data_dir)
        lic_ok = False
        lic_info: Any = None
        if lic_path is not None:
            try:
                lic_ok, lic_info = verify_license_envelope_oss(
                    lic_path.read_text(encoding="utf-8"),
                    public_key_hex=pub_key,
                    expected_mac=mac,
                )
            except Exception as exc:
                lic_ok, lic_info = False, str(exc)
        # Issue a short-lived CSRF callback state token for Studio -> Portal -> Studio handoff
        cb_state = secrets.token_urlsafe(24)
        now_m = time.monotonic()
        app.state._portal_cb_states = {
            k: exp for k, exp in app.state._portal_cb_states.items() if exp > now_m
        }
        if len(app.state._portal_cb_states) > 200:
            app.state._portal_cb_states.clear()
        app.state._portal_cb_states[cb_state] = now_m + 900.0
        return {
            "edition": edition,
            "machine_mac": mac,
            "portal_url": studio_engine.config.portal_url,
            "account_url": f"{studio_engine.config.portal_url}/account?mac={mac}",
            "upgrade_url": f"{studio_engine.config.portal_url}/?mac={mac}#checkout",
            "callback_state": cb_state,
            "docker_image": DEFAULT_ENTERPRISE_DOCKER_IMAGE,
            "platform": get_platform_wheel_tags(),
            "runtime": rt,
            "license_file": str(lic_path) if lic_path else None,
            "license_valid": bool(lic_ok),
            "license": lic_info if lic_ok else None,
            "license_error": None if lic_ok else (str(lic_info) if lic_info else None),
            "can_hot_upgrade": bool(runtime_controller is not None),
        }

    @app.post("/api/account/portal-login")
    def api_account_portal_login(req: AccountPortalLoginReq) -> Dict[str, Any]:
        try:
            resp = _portal_request(
                "POST",
                "/api/customer/login",
                json_body={"email": req.email.strip().lower(), "password": req.password},
            )
        except Exception as exc:
            raise HTTPException(status_code=502, detail=f"Không thể kết nối EvoNet Portal: {exc}")
        data = resp.json() if hasattr(resp, "json") else {}
        if getattr(resp, "status_code", 500) != 200:
            raise HTTPException(
                status_code=getattr(resp, "status_code", 401),
                detail=data.get("error") or "Đăng nhập tài khoản Portal thất bại.",
            )
        token = str(data.get("token") or "")
        mac = get_machine_mac()
        try:
            me_resp = _portal_request("GET", f"/api/customer/me?mac={mac}", bearer_token=token)
            me_data = me_resp.json() if getattr(me_resp, "status_code", 500) == 200 else {}
        except Exception:
            me_data = {}
        return {
            "token": token,
            "customer": me_data.get("customer") or data.get("customer"),
            "active_tier": me_data.get("active_tier", "Free (Open-Source)"),
            "has_active_license": bool(me_data.get("has_active_license")),
            "trial_eligibility": me_data.get("trial_eligibility"),
            "licenses": me_data.get("licenses", []),
            "orders": me_data.get("orders", []),
            "docker_image": me_data.get("docker_image", DEFAULT_ENTERPRISE_DOCKER_IMAGE),
        }

    @app.post("/api/account/portal-register")
    def api_account_portal_register(req: AccountPortalRegisterReq) -> Dict[str, Any]:
        payload: Dict[str, Any] = {
            "email": req.email.strip().lower(),
            "password": req.password,
            "company_name": req.company_name.strip() or req.email.strip().split("@")[0],
        }
        if req.order_code and req.order_code.strip():
            payload["order_code"] = req.order_code.strip().upper()
        try:
            resp = _portal_request("POST", "/api/customer/register", json_body=payload)
        except Exception as exc:
            raise HTTPException(status_code=502, detail=f"Không thể kết nối EvoNet Portal: {exc}")
        data = resp.json() if hasattr(resp, "json") else {}
        if getattr(resp, "status_code", 500) not in (200, 201):
            raise HTTPException(
                status_code=getattr(resp, "status_code", 400),
                detail=data.get("error") or "Đăng ký tài khoản Portal thất bại.",
            )
        token = str(data.get("token") or "")
        mac = get_machine_mac()
        try:
            me_resp = _portal_request("GET", f"/api/customer/me?mac={mac}", bearer_token=token)
            me_data = me_resp.json() if getattr(me_resp, "status_code", 500) == 200 else {}
        except Exception:
            me_data = {}
        return {
            "token": token,
            "customer": me_data.get("customer") or data.get("customer"),
            "active_tier": me_data.get("active_tier", "Free (Open-Source)"),
            "has_active_license": bool(me_data.get("has_active_license")),
            "trial_eligibility": me_data.get("trial_eligibility"),
            "licenses": me_data.get("licenses", []),
            "orders": me_data.get("orders", []),
            "docker_image": me_data.get("docker_image", DEFAULT_ENTERPRISE_DOCKER_IMAGE),
        }

    @app.post("/api/account/trial")
    def api_account_claim_trial(req: AccountTrialReq) -> Dict[str, Any]:
        import socket

        mac = get_machine_mac()
        body: Dict[str, Any] = {
            "mac_address": mac,
            "device_name": (req.device_name or "").strip() or socket.gethostname(),
            "company_name": (req.company_name or "").strip(),
        }
        if not req.portal_token:
            body["email"] = req.email.strip().lower()
            body["password"] = req.password
        try:
            resp = _portal_request(
                "POST",
                "/api/customer/trial",
                json_body=body,
                bearer_token=req.portal_token.strip() or None,
            )
        except Exception as exc:
            raise HTTPException(status_code=502, detail=f"Không thể kết nối EvoNet Portal: {exc}")
        data = resp.json() if hasattr(resp, "json") else {}
        if getattr(resp, "status_code", 500) not in (200, 201):
            raise HTTPException(
                status_code=getattr(resp, "status_code", 400),
                detail=data.get("error") or "Portal từ chối cấp gói Dùng thử 14 ngày.",
            )
        lic_json = str(data.get("license_json") or "")
        admin_email = req.email.strip().lower()
        admin_pwd = (req.admin_password or req.password or "").strip()
        result = _save_and_maybe_upgrade(lic_json, admin_email=admin_email, admin_password=admin_pwd)
        result["trial"] = {
            "claim_id": data.get("claim_id"),
            "license_id": data.get("license_id"),
            "expires_at": data.get("expires_at"),
            "days_valid": data.get("days_valid", 14),
            "download_url": data.get("download_url"),
        }
        return result

    @app.post("/api/account/activate")
    def api_account_activate(req: AccountActivateReq) -> Dict[str, Any]:
        import socket

        mac = get_machine_mac()
        body: Dict[str, Any] = {
            "mac_address": mac,
            "device_name": (req.device_name or "").strip() or socket.gethostname(),
            "license_id": req.license_id or None,
        }
        if not req.portal_token:
            body["email"] = req.email.strip().lower()
            body["password"] = req.password
        try:
            resp = _portal_request(
                "POST",
                "/api/customer/activate",
                json_body=body,
                bearer_token=req.portal_token.strip() or None,
            )
        except Exception as exc:
            raise HTTPException(status_code=502, detail=f"Không thể kết nối EvoNet Portal: {exc}")
        data = resp.json() if hasattr(resp, "json") else {}
        if getattr(resp, "status_code", 500) != 200:
            raise HTTPException(
                status_code=getattr(resp, "status_code", 400),
                detail=data.get("error") or "Portal từ chối kích hoạt thiết bị.",
            )
        lic_json = str(data.get("license_json") or "")
        admin_email = req.email.strip().lower()
        admin_pwd = (req.admin_password or req.password or "").strip()
        result = _save_and_maybe_upgrade(lic_json, admin_email=admin_email, admin_password=admin_pwd)
        result["device"] = {
            "device_id": data.get("device_id"),
            "device_license_id": data.get("device_license_id"),
            "active_devices": data.get("active_devices"),
            "max_devices": data.get("max_devices"),
        }
        return result

    @app.post("/api/account/upload-license")
    def api_account_upload_license(req: AccountUploadLicenseReq) -> Dict[str, Any]:
        return _save_and_maybe_upgrade(
            req.license_content,
            admin_email=req.admin_email,
            admin_password=req.admin_password,
        )

    def _verify_portal_callback_origin(request: Request, cb_state: str = "") -> Optional[str]:
        """Validate Origin/Referer & optional cb_state on /api/account/portal-callback against CSRF attacks."""
        allowed_origins = set()
        for raw_u in (
            getattr(app.state, "portal_url", "") or studio_engine.config.portal_url,
            str(request.base_url),
        ):
            p = urlparse(str(raw_u or "").strip())
            if p.scheme in ("http", "https") and p.netloc:
                allowed_origins.add(f"{p.scheme.lower()}://{p.netloc.lower()}")
        ops_m = getattr(app.state, "ops_manager", None)
        if ops_m is not None and hasattr(ops_m, "get_network_config"):
            try:
                pub = str(ops_m.get_network_config().get("public_url") or "").strip()
                if pub:
                    pp = urlparse(pub)
                    if pp.scheme in ("http", "https") and pp.netloc:
                        allowed_origins.add(f"{pp.scheme.lower()}://{pp.netloc.lower()}")
            except Exception:
                pass

        req_origin = (request.headers.get("Origin") or "").strip()
        req_referer = (request.headers.get("Referer") or "").strip()
        if req_origin:
            if req_origin.lower() == "null" or req_origin.lower().rstrip("/") not in allowed_origins:
                return "csrf_origin_blocked"
        elif req_referer:
            rp = urlparse(req_referer)
            ref_orig = f"{rp.scheme.lower()}://{rp.netloc.lower()}" if rp.scheme and rp.netloc else ""
            if not ref_orig or ref_orig not in allowed_origins:
                return "csrf_origin_blocked"

        clean_state = (cb_state or "").strip()
        if clean_state:
            exp = app.state._portal_cb_states.pop(clean_state, None)
            if exp is None or time.monotonic() > exp:
                return "csrf_state_invalid"
        return None

    @app.post("/api/account/portal-callback", include_in_schema=False)
    def api_account_portal_callback(
        request: Request,
        license_json: str = Form(...),
        customer_email: str = Form(""),
        cb_state: str = Form(""),
    ):
        csrf_err = _verify_portal_callback_origin(request, cb_state=cb_state)
        if csrf_err:
            return RedirectResponse(url=f"/?activate_error={csrf_err}", status_code=303)
        if portal_callback_handler is not None:
            return portal_callback_handler(license_json, customer_email)
        try:
            # Never auto-issue an unauthenticated admin handoff if Enterprise users already existed on disk!
            prior_users_exist = (studio_engine.config.auth_dir / "users.json").is_file()
            res = _save_and_maybe_upgrade(license_json, admin_email=customer_email)
            if res.get("status") == "upgraded":
                sso = res.get("sso")
                if (
                    not prior_users_exist
                    and isinstance(sso, dict)
                    and sso.get("access_token")
                    and runtime_controller is not None
                    and hasattr(runtime_controller, "create_handoff_code")
                ):
                    code = runtime_controller.create_handoff_code(sso)
                    return RedirectResponse(url=f"/?activated=enterprise&handoff={code}", status_code=303)
                email_q = f"&email={quote(customer_email.strip().lower(), safe='')}" if customer_email.strip() else ""
                return RedirectResponse(url=f"/?activated=enterprise{email_q}", status_code=303)
            return RedirectResponse(url="/?activated=license_saved", status_code=303)
        except HTTPException:
            return RedirectResponse(url="/?activate_error=invalid_license", status_code=303)

    @app.post("/api/account/install-runtime")
    def api_account_install_runtime(req: AccountInstallRuntimeReq, request: Request) -> Dict[str, Any]:
        """Download, SHA-256 verify, and install the Cython Enterprise Runtime wheel (.whl) from Portal."""
        ent_user = getattr(request.state, "user", None)
        if isinstance(ent_user, dict) and str(ent_user.get("role") or "") != "admin":
            raise HTTPException(status_code=403, detail="Admin role required for runtime installation.")
        mac = get_machine_mac()
        pub_key = _effective_pub_key()
        lic_path = find_existing_license_file(studio_engine.config.base_dir, studio_engine.config.data_dir)
        lic_text = ""
        if lic_path is not None:
            lic_text = lic_path.read_text(encoding="utf-8")
            ok, err = verify_license_envelope_oss(lic_text, public_key_hex=pub_key, expected_mac=mac)
            if not ok:
                lic_text = ""

        auth_payload: Dict[str, Any] = {}
        bearer = req.portal_token.strip() or None
        if lic_text:
            auth_payload["license_json"] = lic_text
        if not bearer and req.email.strip() and req.password:
            auth_payload["email"] = req.email.strip().lower()
            auth_payload["password"] = req.password

        if not lic_text and not bearer and not auth_payload.get("email"):
            raise HTTPException(
                status_code=400,
                detail="Vui lòng kích hoạt Dùng thử 14 ngày, đăng nhập Portal, hoặc nạp license.key hợp lệ trước khi cài Enterprise Runtime.",
            )

        def _http_post_adapter(url: str, json: Dict[str, Any], headers: Dict[str, str], timeout: float = 60.0):
            if portal_http_request is not None:
                return portal_http_request("POST", url, json=json, headers=headers, timeout=timeout)
            import httpx

            return httpx.post(url, json=json, headers=headers, timeout=timeout, follow_redirects=True)

        def _install_job(ctx):
            ctx.update(progress=10)
            res = install_enterprise_wheel_from_portal(
                portal_url=studio_engine.config.portal_url,
                auth_payload=auth_payload,
                portal_bearer_token=bearer,
                http_post=_http_post_adapter,
                log_cb=ctx.log,
            )
            ctx.update(progress=85)
            upgraded = False
            if res.get("runtime", {}).get("installed") and lic_path is not None and lic_text and runtime_controller is not None:
                ctx.log("Đang chuyển nóng Studio sang chế độ Enterprise (không cần restart)...")
                up = runtime_controller.activate_enterprise(
                    license_file=str(lic_path),
                    public_key_hex=pub_key,
                    admin_email=(req.admin_email or req.email).strip().lower() or None,
                    admin_password=(req.admin_password or req.password or "").strip() or None,
                )
                upgraded = True
                sso_info = up.get("sso")
                # Never persist/store live SSO tokens inside JobRecord or jobs_history.json!
                # Issue a 30s single-use in-memory handoff code delivered once to the SSE stream subscriber.
                if isinstance(sso_info, dict) and sso_info.get("access_token") and hasattr(runtime_controller, "create_handoff_code"):
                    app.state._install_handoff_codes[ctx.job_id] = runtime_controller.create_handoff_code(sso_info)
                ctx.log("Chuyển đổi sang EvoNet-Studio Enterprise thành công!")
            ctx.update(progress=100)
            return {**res, "upgraded": upgraded}

        owner_name = str(ent_user.get("username")) if isinstance(ent_user, dict) and ent_user.get("username") else None
        job = studio_engine.jobs.submit(
            "install_runtime",
            "Cài đặt Enterprise Runtime (Cython .whl)",
            _install_job,
            params={"platform": get_platform_wheel_tags()},
            owner=owner_name,
        )
        return job.to_dict(include_logs=True, sanitize_secrets=True)

    return app
