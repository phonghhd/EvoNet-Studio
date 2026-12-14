"""Chat/Edge Inference, Model Catalog/Inventory, Prompts, Agents, Swarm & Workflow DAG routes."""

from __future__ import annotations

import json
import re
import secrets
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import quote, urlparse

import anyio
from fastapi import APIRouter, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, PlainTextResponse, RedirectResponse, StreamingResponse

from evonet_studio.core.security_utils import estimate_token_count
from evonet_studio.core.tracing import new_trace_id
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
from evonet_studio.core.model_catalog import (
    CLOUD_API_MODELS,
    HF_BASE_MODELS,
    OLLAMA_RECOMMENDED_MODELS,
    detect_local_inference_capabilities,
)


def build_chat_router(rctx: StudioRouteContext) -> APIRouter:
    """Build and wire the `chat` APIRouter."""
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

    @router.get("/api/chat/config")
    def api_chat_get_config(request: Request) -> Dict[str, Any]:
        owner_key = _resolve_chat_owner_key(request)
        loaded = studio_engine.agents.hydrate_saved_config(owner_key)
        return {
            "config": studio_engine.agents.get_chat_config(owner_key, include_secret=False),
            "loaded": loaded,
        }

    @router.post("/api/chat/config")
    def api_chat_save_config(req: ChatConfigSaveReq, request: Request) -> Dict[str, Any]:
        owner_key = _resolve_chat_owner_key(request)
        updates = req.model_dump(exclude_none=True)
        if updates.get("base_url"):
            bk = str(updates.get("backend") or "").strip().lower()
            allow_priv = bk not in ("openai", "gemini", "anthropic")
            updates["base_url"] = _validate_external_base_url(updates["base_url"], allow_private=allow_priv)
        saved = studio_engine.agents.save_chat_config(owner_key, updates)
        return {"status": "saved", "config": saved}

    @router.get("/api/chat/sessions")
    def api_chat_list_sessions(request: Request) -> Dict[str, Any]:
        owner_key = _resolve_chat_owner_key(request)
        return {"sessions": studio_engine.agents.list_chat_sessions(owner_key)}

    @router.post("/api/chat/sessions")
    def api_chat_create_session(req: ChatSessionCreateReq, request: Request) -> Dict[str, Any]:
        owner_key = _resolve_chat_owner_key(request)
        rec = studio_engine.agents.create_chat_session(
            owner_key,
            title=req.title,
            system_prompt=req.system_prompt,
            tenant_id=req.tenant_id,
        )
        return {"session": rec}

    @router.get("/api/chat/sessions/{chat_id}")
    def api_chat_get_session(chat_id: str, request: Request) -> Dict[str, Any]:
        owner_key = _resolve_chat_owner_key(request)
        rec = studio_engine.agents.get_chat_session(owner_key, chat_id)
        if rec is None:
            raise HTTPException(status_code=404, detail="Chat session not found.")
        return {"session": rec}

    @router.delete("/api/chat/sessions/{chat_id}")
    def api_chat_delete_session(chat_id: str, request: Request) -> Dict[str, Any]:
        owner_key = _resolve_chat_owner_key(request)
        deleted = studio_engine.agents.delete_chat_session(owner_key, chat_id)
        if not deleted:
            raise HTTPException(status_code=404, detail="Chat session not found.")
        return {"status": "deleted", "chat_id": chat_id}

    @router.post("/api/chat/sessions/{chat_id}/feedback")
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

    @router.get("/api/models/catalog")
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

    @router.get("/api/models/inventory")
    def api_models_inventory(request: Request) -> Dict[str, Any]:
        """List local Fine-Tuned checkpoints, LoRA/DoRA adapters, GGUF exports, and Registry aliases ready to run."""
        sess_key = _resolve_chat_session_key(request, None)
        inv = studio_engine.agents.list_local_model_inventory()
        inv["loaded"] = studio_engine.agents.get_loaded_model_info(sess_key)
        inv["config"] = studio_engine.agents.get_chat_config(_resolve_chat_owner_key(request), include_secret=False)
        return inv

    @router.post("/api/models/unload")
    def api_models_unload() -> Dict[str, Any]:
        """Unload active HuggingFace / LoRA / Edge weights from RAM/VRAM cleanly."""
        return studio_engine.free_memory()

    @router.post("/api/chat/load")
    def api_chat_load(req: LoadChatModelReq, request: Request) -> Dict[str, Any]:
        backend_norm = (req.backend or "").lower().strip()
        provider_norm = (req.provider or "").lower().strip()
        allow_priv = (provider_norm or backend_norm) not in ("openai", "gemini", "anthropic")
        safe_base_url = _validate_external_base_url(req.base_url, allow_private=allow_priv)
        if backend_norm in ("edge", "transformers", "lora", "hf", "auto", "mlx") and not req.provider:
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

    @router.post("/api/chat/stream")
    async def api_chat_stream(req: ChatStreamReq, request: Request):
        import asyncio
        import threading

        owner_key = _resolve_chat_owner_key(request)
        sess_key = _resolve_chat_session_key(request, req.session_id)
        trace_id = new_trace_id()
        if not req.session_id:
            await anyio.to_thread.run_sync(studio_engine.agents.hydrate_saved_config, owner_key)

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

        # Validate multimodal Vision image attachments upfront (fail-fast HTTP 400 on malformed/oversized images)
        norm_images: List[Dict[str, Any]] = []
        if req.images:
            from evonet_studio.services.agent_tool_runtime import normalize_vision_images

            try:
                norm_images = normalize_vision_images(req.images)
            except ValueError as exc:
                raise HTTPException(status_code=400, detail=str(exc))

        # Enterprise DLP + AI Firewall + Tenant RAG hook (runs for ALL Enterprise chats, both global and tenant-scoped!)
        ent_hook = getattr(app.state, "enterprise_chat_rag_hook", None)
        if callable(ent_hook):
            with studio_engine.traces.start_span(
                "enterprise.dlp_and_rag",
                trace_id=trace_id,
                tenant_id=clean_tid or None,
                attributes={"channel": "studio_chat"},
            ) as hook_sp:
                hook_res = await anyio.to_thread.run_sync(ent_hook, request, clean_tid, user_msg, safe_history)
                user_msg = str(hook_res.get("message", user_msg))
                if "history" in hook_res and isinstance(hook_res["history"], list):
                    safe_history = hook_res["history"]
                rag_context_override = hook_res.get("context_prefix") or None
                citations = list(hook_res.get("citations") or [])
                dlp_action = str(hook_res.get("dlp_action") or "allow")
                hook_sp.set_attribute("dlp_action", dlp_action)
                hook_sp.set_attribute("citation_count", len(citations))

        # Single-pass RAG retrieval: reuse these exact hits for BOTH citations and model context (eliminates duplicate search)
        use_global_rag = bool(not clean_tid and req.enable_rag)
        if use_global_rag and not rag_context_override:
            with studio_engine.traces.start_span(
                "rag.retrieve",
                trace_id=trace_id,
                attributes={"top_k": 3},
            ) as rag_sp:
                try:
                    hits = await anyio.to_thread.run_sync(lambda: studio_engine.rag.search(user_msg, top_k=3))
                    if len(hits) > 1:
                        hits = studio_engine.rag.rerank_sources(user_msg, hits)
                    citations = studio_engine.rag.build_citations(hits)
                    ctx_lines = [f"[{c['index']}] ({c['doc_id']}): {c['text']}" for c in citations if c.get("text")]
                    if ctx_lines:
                        rag_context_override = "[Ngữ cảnh nội bộ RAG]:\n" + "\n---\n".join(ctx_lines)
                    rag_sp.set_attribute("hit_count", len(citations))
                except Exception as exc:
                    rag_sp.set_error(str(exc))
                    citations = []

        chat_id = (req.chat_id or "").strip()
        if chat_id:
            # Always persist the DLP-sanitized user_msg (never raw unmasked PII!)
            await anyio.to_thread.run_sync(
                lambda: studio_engine.agents.append_chat_message(
                    owner_key,
                    chat_id,
                    "user",
                    user_msg,
                    tenant_id=clean_tid,
                    system_prompt=eff_system_prompt,
                )
            )

        egress_dlp_hook = getattr(app.state, "enterprise_egress_dlp_hook", None)

        async def _agen():
            nonlocal dlp_action
            loop = asyncio.get_running_loop()
            queue: asyncio.Queue[Tuple[str, Any]] = asyncio.Queue(maxsize=64)
            cancel_ev = threading.Event()

            def _put_sync(item: Tuple[str, Any]) -> bool:
                try:
                    asyncio.run_coroutine_threadsafe(queue.put(item), loop).result(timeout=30.0)
                    return True
                except Exception:
                    return False

            def _produce() -> None:
                try:
                    for partial in studio_engine.agents.chat_inference_stream(
                        message=user_msg,
                        history=safe_history,
                        enable_memgpt=req.enable_memgpt,
                        enable_rag=False,
                        show_speed=req.show_speed,
                        session_key=sess_key,
                        system_prompt=eff_system_prompt,
                        temperature=eff_temp,
                        max_tokens=eff_max_tokens,
                        rag_context_override=rag_context_override,
                        top_p=req.top_p,
                        repetition_penalty=req.repetition_penalty,
                        images=norm_images or None,
                        response_schema=req.response_schema,
                        response_schema_name=req.response_schema_name,
                    ):
                        if cancel_ev.is_set():
                            break
                        if not _put_sync(("chunk", str(partial))):
                            break
                except Exception as exc:
                    _put_sync(("error", str(exc)))
                finally:
                    _put_sync(("end", None))

            worker_fut = loop.run_in_executor(_CHAT_INFER_EXECUTOR, _produce)
            last_text = ""
            emitted_text = ""
            stream_err = ""
            with studio_engine.traces.start_span(
                "chat.stream",
                trace_id=trace_id,
                kind="server",
                tenant_id=clean_tid or None,
                attributes={"enable_rag": bool(req.enable_rag), "dlp_action": dlp_action},
            ) as root_sp:
                try:
                    while True:
                        kind, payload = await queue.get()
                        if kind == "end":
                            break
                        if kind == "error":
                            stream_err = str(payload)
                            root_sp.set_error(stream_err)
                            yield _sse_frame("error", {"error": stream_err, "trace_id": trace_id})
                            return
                        partial = str(payload)
                        last_text = partial
                        if not callable(egress_dlp_hook):
                            # O(N) incremental delta emission instead of O(N^2) full-text resends
                            if partial.startswith(emitted_text):
                                delta = partial[len(emitted_text) :]
                                if delta:
                                    emitted_text = partial
                                    yield _sse_frame("token", {"delta": delta})
                            else:
                                emitted_text = partial
                                yield _sse_frame("token", {"text": partial})

                    if callable(egress_dlp_hook) and last_text:
                        eg_res = await anyio.to_thread.run_sync(
                            egress_dlp_hook, request, last_text, f"studio_chat_egress:{clean_tid or 'global'}"
                        )
                        last_text = str(eg_res.get("text", last_text))
                        if eg_res.get("dlp_action") in ("mask", "block"):
                            dlp_action = str(eg_res["dlp_action"])
                        yield _sse_frame("token", {"text": last_text})

                    struct_meta: Dict[str, Any] = {
                        "structured_valid": None,
                        "parsed_json": None,
                        "schema_errors": [],
                    }
                    if req.response_schema:
                        struct_meta = studio_engine.agents.validate_structured_response(last_text, req.response_schema)
                        if struct_meta.get("structured_valid") and struct_meta.get("text"):
                            last_text = str(struct_meta["text"])
                            yield _sse_frame("token", {"text": last_text})

                    model_info = studio_engine.agents.get_loaded_model_info(sess_key)
                    served_model = str(model_info.get("model") or model_info.get("backend") or "edge")
                    root_sp.set_usage(
                        tokens_in=estimate_token_count(user_msg),
                        tokens_out=estimate_token_count(last_text),
                        model=served_model,
                    )
                    root_sp.set_attribute("dlp_action", dlp_action)
                    root_sp.set_attribute("citation_count", len(citations))
                    root_sp.set_attribute("vision_count", len(norm_images))
                    if chat_id:
                        await anyio.to_thread.run_sync(
                            lambda: studio_engine.agents.append_chat_message(
                                owner_key,
                                chat_id,
                                "assistant",
                                last_text,
                                citations=citations,
                                model=served_model,
                                tenant_id=clean_tid,
                            )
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
                            "trace_id": trace_id,
                            "vision_count": len(norm_images),
                            "structured_valid": struct_meta.get("structured_valid"),
                            "parsed_json": struct_meta.get("parsed_json"),
                            "schema_errors": struct_meta.get("schema_errors") or [],
                        },
                    )
                finally:
                    cancel_ev.set()
                    try:
                        await asyncio.wrap_future(worker_fut)
                    except Exception:
                        pass

        return StreamingResponse(
            _agen(),
            media_type="text/event-stream",
            headers={"X-EvoNet-Trace-Id": trace_id},
        )

    @router.post("/api/agents/optimize-prompt")
    def api_optimize_prompt(req: OptimizePromptReq) -> Dict[str, Any]:
        prompt = studio_engine.agents.optimize_prompt(
            raw_prompt=req.raw_prompt,
            provider=req.provider,
            api_key=req.api_key,
            model_name=req.model_name,
        )
        return {"optimized_prompt": prompt}

    @router.get("/api/prompts")
    def api_list_prompts(department: Optional[str] = None, q: Optional[str] = None) -> Dict[str, Any]:
        prompts = studio_engine.agents.list_prompts(department=department, query=q)
        departments = sorted({str(p.get("department") or "Chung") for p in studio_engine.agents.list_prompts()})
        return {"prompts": prompts, "departments": departments}

    @router.post("/api/prompts")
    def api_create_prompt(req: PromptCreateReq, request: Request) -> Dict[str, Any]:
        ent_user = getattr(request.state, "user", None)
        owner = str(ent_user["username"]) if isinstance(ent_user, dict) and ent_user.get("username") else "local"
        try:
            rec = studio_engine.agents.create_prompt(req.model_dump(), owner=owner)
            return {"status": "created", "prompt": rec}
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    @router.put("/api/prompts/{prompt_id}")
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

    @router.delete("/api/prompts/{prompt_id}")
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

    @router.post("/api/agents/swarm")
    def api_run_swarm(req: SwarmReq) -> Dict[str, Any]:
        safe_model = _guard_model_or_path(req.model_path, allow_empty=True)
        try:
            return studio_engine.agents.run_swarm(req.task, model_path=safe_model)
        except RuntimeError as exc:
            raise HTTPException(status_code=422, detail=str(exc))

    def _req_actor(request: Request) -> str:
        ent_user = getattr(request.state, "user", None)
        return str(ent_user.get("username") or "local") if isinstance(ent_user, dict) else "local"

    def _req_role(request: Request) -> str:
        ent_user = getattr(request.state, "user", None)
        return str(ent_user.get("role") or "admin") if isinstance(ent_user, dict) else "admin"

    @router.get("/api/workflow/catalog")
    def api_workflow_catalog() -> Dict[str, Any]:
        return studio_engine.agents.get_workflow_catalog()

    @router.get("/api/workflow/saved")
    def api_workflow_saved_list(tenant_id: Optional[str] = None) -> Dict[str, Any]:
        return {"workflows": studio_engine.agents.list_saved_workflows(tenant_id=tenant_id)}

    @router.post("/api/workflow/saved")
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

    @router.delete("/api/workflow/saved/{workflow_id}")
    def api_workflow_saved_delete(workflow_id: str) -> Dict[str, Any]:
        if not studio_engine.agents.delete_workflow(workflow_id):
            raise HTTPException(status_code=404, detail="Workflow not found.")
        return {"status": "deleted", "workflow_id": workflow_id}

    @router.get("/api/workflow/runs")
    def api_workflow_runs(tenant_id: Optional[str] = None, limit: int = 30) -> Dict[str, Any]:
        return {"runs": studio_engine.agents.get_workflow_runs(tenant_id=tenant_id, limit=limit)}

    @router.post("/api/workflow/run-dag")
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

    @router.post("/api/workflow/run-classic")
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


    return router
