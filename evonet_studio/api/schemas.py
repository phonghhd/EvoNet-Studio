"""Pydantic request schemas for the EvoNet-Studio FastAPI application."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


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
    training_backend: str = "auto"
    strict_hardware_check: bool = False
    allow_sample_dataset: bool = False
    target_accelerator: str = "auto"


class ValidateTrainingConfigReq(BaseModel):
    training_backend: str = "auto"
    accelerator_backend: str = "auto"
    accel_mode: str = "auto"
    is_distributed: bool = False
    is_bitnet: bool = False
    use_sequence_packing: bool = True
    strict: bool = False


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
    accelerator_backend: str = "auto"
    num_chips: int = Field(default=1, ge=1, le=64)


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
    max_chars: Optional[int] = Field(default=None, ge=120, le=10000)


class RagEmbeddingSetupReq(BaseModel):
    preset_or_path: str = "multilingual-e5-small-int8"
    auto_reindex: bool = True
    hf_token: str = ""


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
    images: List[Dict[str, Any]] = Field(default_factory=list)
    response_schema: Optional[Dict[str, Any]] = None
    response_schema_name: str = "structured_response"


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
    baseline_model_path: str = ""


class FirewallTestReq(BaseModel):
    prompt: str


class VnBenchmarkReq(BaseModel):
    tasks: List[str] = ["perplexity", "generation", "speed"]
    model_path: str = ""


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
    allow_placeholder: Optional[bool] = None


class ExportOnnxReq(BaseModel):
    model_path: str = "outputs/evonet_model"
    output_path: str = ""
    target_ep: str = "auto"


class ClusterJobEnqueueReq(BaseModel):
    job_type: str = "training"
    target_accelerator: str = "any"
    spec: Dict[str, Any] = {}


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
    accelerator_type: str = "nvidia"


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

