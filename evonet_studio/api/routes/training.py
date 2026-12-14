"""DataLake, Data Defense, Cleaner, Synthesis, Training, Alignment & Remote GPU routes."""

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

from evonet_studio.core.config import StudioConfig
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


def build_training_router(rctx: StudioRouteContext) -> APIRouter:
    """Build and wire the `training` APIRouter."""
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
    # 2. DataLake, Data Defense, Cleaner & Synthesis
    # ------------------------------------------------------------------
    @router.get("/api/data/datasets")
    def api_list_datasets() -> Dict[str, Any]:
        return studio_engine.data.list_datasets()

    @router.post("/api/data/sample")
    def api_load_sample(req: SampleDatasetReq) -> Dict[str, Any]:
        return studio_engine.data.load_sample_to_datalake(req.sample_name)

    @router.post("/api/data/import")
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

    @router.post("/api/data/restore")
    def api_restore_dataset(req: RestoreDatasetReq) -> Dict[str, Any]:
        safe_ds_name = StudioConfig.sanitize_filename(req.dataset_name, default="")
        if not safe_ds_name or safe_ds_name != (req.dataset_name or "").strip():
            raise HTTPException(status_code=400, detail="Invalid dataset_name.")
        safe_commit = _guard_identifier(req.commit_hash, "commit_hash")
        try:
            return studio_engine.data.restore_dvc_version(safe_ds_name, safe_commit)
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    @router.post("/api/data/upload")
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

    @router.post("/api/data/preview")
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

    @router.post("/api/data/analyze")
    def api_analyze_dataset(req: AnalyzeDatasetReq) -> Dict[str, Any]:
        safe_fp = _guard_path(req.file_path)
        return {"report": studio_engine.data.analyze_dataset(safe_fp)}

    @router.post("/api/data/scan-content")
    def api_scan_content(req: ScanContentReq) -> Dict[str, Any]:
        return studio_engine.data.scan_dataset_content(req.content, fmt=req.format)

    @router.post("/api/data/scan-image")
    def api_scan_image(req: ScanImageReq) -> Dict[str, Any]:
        try:
            return studio_engine.data.scan_and_disarm_image(req.image_base64)
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    @router.post("/api/data/clean")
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

    @router.post("/api/data/llm-models")
    def api_fetch_llm_models(req: FetchLLMModelsReq) -> Dict[str, Any]:
        return {"models": studio_engine.data.fetch_llm_models(req.provider, req.api_key)}

    @router.post("/api/data/synthesize")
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

    @router.post("/api/data/recipes/build")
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

    @router.post("/api/data/recipes/upload")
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
    @router.get("/api/training/models")
    def api_training_models() -> Dict[str, Any]:
        return {"models": studio_engine.training.get_models()}

    @router.post("/api/training/fetch-hub")
    def api_fetch_hub_models() -> Dict[str, Any]:
        return {"models": studio_engine.training.fetch_trending_models()}

    @router.post("/api/training/suggest-hp")
    def api_suggest_hp(req: SuggestHPReq) -> Dict[str, Any]:
        safe_ds = _guard_path(req.dataset_path) if req.dataset_path else ""
        e, b, lr = studio_engine.training.suggest_hyperparameters(safe_ds)
        return {"epochs": e, "batch_size": b, "learning_rate": lr}

    @router.get("/api/training/backends")
    def api_training_backends() -> Dict[str, Any]:
        return studio_engine.training.get_training_backends()

    @router.post("/api/training/validate-config")
    def api_training_validate_config(req: ValidateTrainingConfigReq) -> Dict[str, Any]:
        try:
            return studio_engine.training.validate_training_config(
                {
                    "training_backend": req.training_backend,
                    "accel_mode": req.accel_mode,
                    "is_distributed": req.is_distributed,
                    "is_bitnet": req.is_bitnet,
                    "use_sequence_packing": req.use_sequence_packing,
                },
                accelerator_backend=req.accelerator_backend,
                strict=req.strict,
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    @router.post("/api/training/estimate-vram")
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
            accelerator_backend=req.accelerator_backend,
            num_chips=req.num_chips,
        )

    @router.post("/api/training/template-preview")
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

    @router.post("/api/training/grpo/test-rewards")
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

    @router.post("/api/training/speed-benchmark")
    def api_training_speed_benchmark() -> Dict[str, Any]:
        return studio_engine.training.run_speed_benchmark()

    @router.get("/api/training/presets")
    def api_list_presets() -> Dict[str, Any]:
        return {"presets": studio_engine.training.list_presets()}

    @router.post("/api/training/presets")
    def api_save_preset(req: SavePresetReq) -> Dict[str, Any]:
        return studio_engine.training.save_preset(req.name, req.config)

    @router.post("/api/training/start")
    def api_start_training(req: StartTrainingReq) -> Dict[str, Any]:
        safe_model = _guard_model_or_path(req.model_name)
        safe_ds = _guard_path(req.dataset_path) if req.dataset_path else ""
        safe_out = _guard_write_path(req.output_dir) if req.output_dir else str(studio_engine.config.outputs_dir / "evonet_model")

        # Strict Production Guard: never silently train on built-in 2-line sample data or toy vgpt2
        if studio_engine.config.strict_production and not req.allow_sample_dataset:
            if not safe_ds or not Path(safe_ds).is_file():
                raise HTTPException(
                    status_code=422,
                    detail=(
                        "Chế độ Production (EVONET_STRICT_PRODUCTION=true) yêu cầu cung cấp file `dataset_path` thật "
                        "tồn tại trong workspace — không tự train bằng dữ liệu mẫu built-in. "
                        "Bật `allow_sample_dataset=true` nếu cố ý chạy thử nghiệm."
                    ),
                )
            if safe_model.strip().lower() in ("vgpt2", "micro-core-edge"):
                raise HTTPException(
                    status_code=422,
                    detail=(
                        f"Chế độ Production không cho phép train mô hình demo '{safe_model}' mặc định — "
                        "hãy chọn mô hình HuggingFace/local thật (VD: Qwen/Qwen3-8B) hoặc bật `allow_sample_dataset=true`."
                    ),
                )

        # Tier 3 HA stateless API pod (`EVONET_WORKER_ROLE=api_only`): auto-dispatch to Distributed Compute Queue
        if studio_engine.cluster.worker_role == "api_only" and studio_engine.cluster.queue is not None:
            req_accel = str(req.target_accelerator or "auto").strip().lower()
            if req_accel in ("", "auto"):
                tb = str(req.training_backend or "auto").strip().lower()
                if tb == "torch_xla_tpu":
                    req_accel = "tpu_xla"
                elif tb == "mlx_apple":
                    req_accel = "mps"
                elif tb == "unsloth_cuda":
                    req_accel = "cuda"
                else:
                    req_accel = "any"
            cluster_spec: Dict[str, Any] = {
                "model_name": safe_model,
                "dataset_path": safe_ds,
                "output_dir": safe_out,
                "experiments_dir": str(studio_engine.config.experiments_dir),
                "task": req.task,
                "epochs": req.epochs,
                "batch_size": req.batch_size,
                "learning_rate": req.learning_rate,
                "lora_rank": req.lora_rank,
                "lora_alpha": req.lora_alpha,
                "warmup_steps": req.warmup_steps,
                "max_seq_length": req.max_seq_length,
                "use_rslora": req.use_rslora,
                "use_dora": req.use_dora,
                "accel_mode": req.accel_mode,
                "beta": req.beta,
                "use_offline": bool(req.offline_mode) if req.offline_mode is not None else studio_engine.config.offline_mode,
                "scan_data_defense": req.scan_data_defense,
                "is_vision": req.is_vision,
                "is_bitnet": req.is_bitnet,
                "is_distributed": req.is_distributed,
                "is_agent": req.is_agent,
                "tool_format": req.tool_format,
                "chat_template": req.chat_template,
                "train_on_responses_only": req.train_on_responses_only,
                "use_chunked_ce": req.use_chunked_ce,
                "use_sequence_packing": req.use_sequence_packing,
                "use_galore": req.use_galore,
                "training_backend": req.training_backend,
                "strict_hardware_check": req.strict_hardware_check,
            }
            qdoc = studio_engine.cluster.queue.enqueue(
                job_type="train",
                spec=cluster_spec,
                target_accelerator=req_accel,
            )
            return {
                "job_id": qdoc["job_id"],
                "status": qdoc["status"],
                "dispatch_mode": "cluster_compute_queue",
                "worker_role": "api_only",
                "target_accelerator": qdoc["target_accelerator"],
                "cluster_job": qdoc,
            }

        try:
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
                training_backend=req.training_backend,
                strict_hardware_check=req.strict_hardware_check,
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))
        return job.to_dict(include_logs=True)

    @router.get("/api/training/remote-gpu/providers")
    def api_remote_gpu_providers() -> Dict[str, Any]:
        return studio_engine.training.list_remote_gpu_providers()

    @router.post("/api/training/remote-gpu/run")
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

    @router.get("/api/training/experiments")
    def api_experiments() -> Dict[str, Any]:
        return studio_engine.training.get_experiments()


    return router
