"""Eval Gate, Firewall/Red-Team, Benchmarks, Arena, Flywheel, Model Registry, Export & Deploy routes."""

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


def build_deploy_router(rctx: StudioRouteContext) -> APIRouter:
    """Build and wire the `deploy` APIRouter."""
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
    # 6. Eval Gate, Firewall/Red-Team, Benchmarks, Arena & Flywheel
    # ------------------------------------------------------------------
    @router.post("/api/eval/gate")
    def api_eval_gate(req: EvalGateReq) -> Dict[str, Any]:
        safe_base = _guard_model_or_path(req.baseline_model_path, allow_empty=True)
        try:
            return studio_engine.eval.run_eval_gate(
                sample_limit=req.sample_limit,
                with_baseline_bootstrap=req.with_baseline_bootstrap,
                min_pass_score=req.min_pass_score,
                baseline_model_path=safe_base,
            )
        except RuntimeError as exc:
            raise HTTPException(status_code=422, detail=str(exc))

    @router.post("/api/eval/firewall")
    def api_eval_firewall(req: FirewallTestReq) -> Dict[str, Any]:
        return studio_engine.eval.test_firewall_prompt(req.prompt)

    @router.post("/api/eval/red-team")
    def api_eval_red_team() -> Dict[str, Any]:
        return studio_engine.eval.run_red_team_audit()

    @router.post("/api/eval/benchmark/vn")
    def api_eval_vn_benchmark(req: VnBenchmarkReq) -> Dict[str, Any]:
        safe_model = _guard_model_or_path(req.model_path, allow_empty=True)
        try:
            return studio_engine.eval.run_vietnamese_benchmark(tasks=req.tasks, model_path=safe_model)
        except RuntimeError as exc:
            raise HTTPException(status_code=422, detail=str(exc))

    @router.post("/api/eval/benchmark/comparative")
    def api_eval_comparative() -> Dict[str, Any]:
        return studio_engine.eval.run_comparative_benchmark()

    @router.post("/api/eval/benchmark/lm-eval")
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

    @router.post("/api/eval/evaluate")
    def api_eval_evaluate(req: EvaluateModelReq) -> Dict[str, Any]:
        safe_model = _guard_model_or_path(req.model_path)
        safe_ds = _guard_path(req.dataset_path) if req.dataset_path else ""
        try:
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
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))
        except RuntimeError as exc:
            raise HTTPException(status_code=422, detail=str(exc))

    @router.post("/api/arena/fight")
    def api_arena_fight(req: ArenaFightReq) -> Dict[str, Any]:
        a, b = studio_engine.eval.arena_chat(
            prompt=req.prompt,
            provider=req.provider,
            api_key=req.api_key,
            model_name=req.model_name,
        )
        return {"response_a": a, "response_b": b}

    @router.post("/api/arena/compare")
    def api_arena_compare(req: ArenaCompareReq) -> Dict[str, Any]:
        prov_low = (req.provider or "offline").strip().lower()
        model_a = req.model_a
        model_b = req.model_b
        if prov_low in ("", "offline", "local"):
            for raw_m in (model_a, model_b):
                s = str(raw_m or "").strip()
                if not s:
                    continue
                looks_like_path = (
                    ".." in s
                    or s.startswith(("/", "./", "../", "~"))
                    or "\\" in s
                    or (("/" in s) and Path(s).exists())
                    or Path(s).is_absolute()
                )
                if looks_like_path:
                    try:
                        studio_engine.config.resolve_safe_path(s)
                    except ValueError as exc:
                        raise HTTPException(status_code=403, detail=str(exc))
        return studio_engine.eval.arena_compare(
            prompt=req.prompt,
            provider=req.provider,
            api_key=req.api_key,
            model_a=model_a,
            model_b=model_b,
            temperature=req.temperature,
            top_p=req.top_p,
            min_p=req.min_p,
            repeat_penalty=req.repeat_penalty,
            max_tokens=req.max_tokens,
        )

    @router.post("/api/arena/vote")
    def api_arena_vote(req: ArenaVoteReq) -> Dict[str, Any]:
        msg = studio_engine.eval.save_arena_vote(req.prompt, req.chosen, req.rejected)
        return {"status": "saved", "message": msg}

    @router.get("/api/flywheel/logs")
    def api_flywheel_logs() -> Dict[str, Any]:
        logs = studio_engine.eval.get_telemetry_logs()
        return {"logs": logs, "bad_logs": [x for x in logs if x.get("score") == -1]}

    @router.post("/api/flywheel/correct")
    def api_flywheel_correct(req: ArenaVoteReq) -> Dict[str, Any]:
        msg = studio_engine.eval.save_arena_vote(req.prompt, req.chosen, req.rejected)
        return {"status": "saved", "message": msg}

    @router.post("/api/flywheel/filter-dpo")
    def api_flywheel_filter_dpo(req: FilterDpoReq) -> Dict[str, Any]:
        safe_fp = _guard_path(req.file_path)
        return studio_engine.eval.filter_dpo_preferences(safe_fp)

    # ------------------------------------------------------------------
    # 7. Model Registry, Export, Cloud Sync & 1-Click Deployment
    # ------------------------------------------------------------------
    @router.get("/api/registry/models")
    def api_registry_list(name: Optional[str] = None) -> Dict[str, Any]:
        safe_name = _guard_identifier(name, "model name") if name else None
        return studio_engine.deploy.list_registered_models(name=safe_name)

    @router.get("/api/registry/resolve")
    def api_registry_resolve(spec: str = "@production") -> Dict[str, Any]:
        """Resolve '@production' or '<model_name>@<alias>' to its active registered artifact."""
        effective, meta = studio_engine.deploy.resolve_model_alias(spec)
        if meta is None:
            raise HTTPException(status_code=404, detail=f"No registered model found for alias '{spec}'.")
        return {"spec": spec, "effective_model": effective, "resolved": meta}

    @router.post("/api/registry/register")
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

    @router.post("/api/registry/promote")
    def api_registry_promote(req: RegistryPromoteReq) -> Dict[str, Any]:
        safe_name = _guard_identifier(req.name, "model name")
        safe_ver = _guard_identifier(req.version, "version")
        safe_alias = _guard_identifier(req.alias, "alias")
        try:
            return studio_engine.deploy.promote_model(safe_name, safe_ver, alias=safe_alias)
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    @router.post("/api/registry/rollback")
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

    @router.post("/api/export/merge-lora")
    def api_merge_lora(req: MergeLoraReq) -> Dict[str, Any]:
        safe_base = _guard_model_or_path(req.base_model)
        safe_lora = _guard_path(req.lora_path)
        safe_out = _guard_write_path(req.out_path)
        job = studio_engine.deploy.start_merge_lora_job(safe_base, safe_lora, safe_out)
        return job.to_dict(include_logs=True)

    @router.post("/api/export/gguf")
    def api_export_gguf(req: ExportGgufReq) -> Dict[str, Any]:
        safe_path = _guard_write_path(req.model_path)
        try:
            return studio_engine.deploy.export_gguf(
                safe_path,
                quantization=req.quantization,
                allow_placeholder=req.allow_placeholder,
            )
        except FileNotFoundError as exc:
            raise HTTPException(status_code=422, detail=str(exc))
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    @router.post("/api/export/gguf-matrix")
    def api_export_gguf_matrix(req: ExportGgufMatrixReq) -> Dict[str, Any]:
        safe_path = _guard_write_path(req.model_path)
        try:
            return studio_engine.deploy.export_gguf_matrix(safe_path, quantizations=req.quantizations)
        except FileNotFoundError as exc:
            raise HTTPException(status_code=422, detail=str(exc))
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    @router.get("/api/deploy/storage")
    def api_deploy_storage_list() -> Dict[str, Any]:
        return studio_engine.deploy.list_storage_artifacts()

    @router.delete("/api/deploy/storage")
    def api_deploy_storage_delete(path: str) -> Dict[str, Any]:
        try:
            return studio_engine.deploy.delete_storage_artifact(path)
        except PermissionError as exc:
            raise HTTPException(status_code=403, detail=str(exc))
        except FileNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc))
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    @router.get("/api/deploy/export-toolchains")
    def api_deploy_export_toolchains() -> Dict[str, Any]:
        return studio_engine.deploy.get_export_toolchain_status()

    @router.post("/api/export/onnx")
    def api_export_onnx(req: ExportOnnxReq) -> Dict[str, Any]:
        safe_model = _guard_path(req.model_path) if req.model_path else str(studio_engine.config.outputs_dir / "evonet_model")
        safe_out = _guard_write_path(req.output_path) if req.output_path else _guard_write_path(f"{safe_model}.onnx")
        try:
            return studio_engine.deploy.export_onnx(
                model_path=safe_model,
                output_path=safe_out,
                target_ep=req.target_ep,
            )
        except FileNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc))
        except NotImplementedError as exc:
            raise HTTPException(status_code=501, detail=str(exc))
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))
        except RuntimeError as exc:
            raise HTTPException(status_code=500, detail=str(exc))

    @router.get("/api/edge/catalog")
    def api_edge_catalog() -> Dict[str, Any]:
        return studio_engine.deploy.get_edge_catalog()

    @router.post("/api/edge/pull")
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

    @router.post("/api/export/push-hub")
    def api_push_hub(req: PushHubReq) -> Dict[str, Any]:
        safe_model_dir = _guard_path(req.model_path)
        job = studio_engine.deploy.start_push_to_hub_job(safe_model_dir, req.token, req.repo_id)
        return job.to_dict(include_logs=True)

    @router.post("/api/export/push-ollama")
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

    @router.post("/api/cloud/backup")
    def api_cloud_backup(req: CloudSyncReq) -> Dict[str, Any]:
        job = studio_engine.deploy.start_cloud_backup_job(req.hf_token, req.repo_id)
        return job.to_dict(include_logs=True)

    @router.post("/api/cloud/restore")
    def api_cloud_restore(req: CloudSyncReq) -> Dict[str, Any]:
        job = studio_engine.deploy.start_cloud_restore_job(req.hf_token, req.repo_id)
        return job.to_dict(include_logs=True)

    @router.get("/api/deploy/status")
    def api_deploy_status() -> Dict[str, Any]:
        return studio_engine.deploy.get_server_status()

    @router.post("/api/deploy/start")
    def api_deploy_start(req: DeployStartReq) -> Dict[str, Any]:
        clean_engine = (req.engine_type or "edge").strip().lower()
        if clean_engine not in ("edge", "native", "vllm", "vllm_tpu", "mlx", "llama_cpp"):
            raise HTTPException(
                status_code=400,
                detail="Unsupported engine_type. Choose: edge, native, vllm, vllm_tpu, mlx, llama_cpp.",
            )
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
            engine_type=clean_engine,
            port=req.port,
            loras_json=safe_loras_json,
            ab_enable=req.ab_enable,
            path_b=safe_path_b,
            split=req.split,
            api_key=req.api_key,
        )

    @router.post("/api/deploy/stop")
    def api_deploy_stop() -> Dict[str, Any]:
        return studio_engine.deploy.stop_server()


    return router
