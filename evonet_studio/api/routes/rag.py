"""RAG Studio (.vaidb, HNSW, GraphRAG, RAGAS) and Workspaces routes."""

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


def build_rag_router(rctx: StudioRouteContext) -> APIRouter:
    """Build and wire the `rag` APIRouter."""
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
    # 4. RAG Studio (.vaidb, HNSW, GraphRAG, RAGAS) & Workspaces
    # ------------------------------------------------------------------
    @router.get("/api/rag/stats")
    def api_rag_stats() -> Dict[str, Any]:
        return studio_engine.rag.get_stats()

    @router.get("/api/rag/embedding/status")
    def api_rag_embedding_status() -> Dict[str, Any]:
        return studio_engine.rag.get_embedding_status()

    @router.post("/api/rag/embedding/setup")
    async def api_rag_embedding_setup(req: RagEmbeddingSetupReq) -> Dict[str, Any]:
        from evonet_studio.services.rag_embeddings import ONNX_EMBEDDING_CATALOG

        target = (req.preset_or_path or "").strip() or "multilingual-e5-small-int8"
        if target not in ONNX_EMBEDDING_CATALOG:
            # Guard arbitrary local filesystem paths against traversal outside allowed roots
            if "/" in target or "\\" in target or ".." in target or Path(target).is_absolute():
                target = str(_guard_path(target))
            else:
                target = StudioConfig.sanitize_filename(target, default="multilingual-e5-small-int8")
        try:
            return await anyio.to_thread.run_sync(
                lambda: studio_engine.rag.setup_onnx_embedding(
                    target,
                    auto_reindex=bool(req.auto_reindex),
                    hf_token=req.hf_token,
                )
            )
        except (ValueError, FileNotFoundError) as exc:
            raise HTTPException(status_code=400, detail=str(exc))
        except RuntimeError as exc:
            raise HTTPException(status_code=503, detail=str(exc))
        except Exception as exc:
            raise HTTPException(status_code=500, detail=str(exc))

    @router.post("/api/rag/reindex")
    async def api_rag_reindex() -> Dict[str, Any]:
        try:
            return await anyio.to_thread.run_sync(studio_engine.rag.reindex_embeddings)
        except Exception as exc:
            raise HTTPException(status_code=500, detail=str(exc))

    @router.post("/api/rag/ingest-text")
    def api_rag_ingest_text(req: RagIngestTextReq, request: Request) -> Dict[str, Any]:
        ingest_text = req.text
        dlp_action = "allow"
        rag_dlp_hook = getattr(app.state, "enterprise_rag_dlp_hook", None)
        if callable(rag_dlp_hook):
            dlp_res = rag_dlp_hook(request, ingest_text, f"global_rag_ingest:{req.doc_id}")
            ingest_text = str(dlp_res.get("text", ingest_text))
            dlp_action = str(dlp_res.get("dlp_action", "allow"))
        try:
            res = studio_engine.rag.ingest_text(req.doc_id, ingest_text, max_chars=req.max_chars)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))
        except RuntimeError as exc:
            raise HTTPException(status_code=422, detail=str(exc))
        if isinstance(res, dict) and callable(rag_dlp_hook):
            res = {**res, "dlp_action": dlp_action}
        return res

    @router.post("/api/rag/upload")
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

    @router.post("/api/rag/build-hnsw")
    def api_rag_build_hnsw(req: RagHnswReq) -> Dict[str, Any]:
        return studio_engine.rag.build_hnsw_index(
            m=req.m, ef_construction=req.ef_construction, ef_search=req.ef_search
        )

    @router.post("/api/rag/query")
    def api_rag_query(req: RagQueryReq) -> Dict[str, Any]:
        try:
            return studio_engine.rag.query(req.question, top_k=req.top_k, evaluate_ragas=req.evaluate_ragas)
        except RuntimeError as exc:
            raise HTTPException(status_code=422, detail=str(exc))

    @router.get("/api/rag/graph")
    def api_rag_graph(limit: int = 60) -> Dict[str, Any]:
        return studio_engine.rag.get_knowledge_graph(limit=limit)

    @router.get("/api/rag/documents")
    def api_rag_list_documents() -> Dict[str, Any]:
        return {"documents": studio_engine.rag.list_documents()}

    @router.get("/api/rag/documents/{doc_id:path}/chunks")
    def api_rag_doc_chunks(doc_id: str, limit: int = 50) -> Dict[str, Any]:
        try:
            return studio_engine.rag.get_document_chunks(doc_id, limit=limit)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    @router.delete("/api/rag/documents/{doc_id:path}")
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

    @router.get("/api/workspaces")
    def api_list_workspaces(request: Request) -> Dict[str, Any]:
        ent_user = getattr(request.state, "user", None)
        all_ws = studio_engine.rag.list_workspaces()
        if isinstance(ent_user, dict):
            all_ws = [ws for ws in all_ws if _workspace_owner_accessible(ws, ent_user)]
        return {"workspaces": all_ws}

    @router.post("/api/workspaces")
    def api_create_workspace(req: WorkspaceCreateReq, request: Request) -> Dict[str, Any]:
        ent_user = getattr(request.state, "user", None)
        eff_owner = str(ent_user["username"]).strip().lower() if isinstance(ent_user, dict) and ent_user.get("username") else req.owner
        return studio_engine.rag.create_workspace(req.name, description=req.description, owner=eff_owner)

    @router.get("/api/workspaces/sessions")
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

    @router.post("/api/workspaces/sessions")
    def api_create_session(req: SessionCreateReq, request: Request) -> Dict[str, Any]:
        _assert_workspace_access(request, req.workspace_id)
        return studio_engine.rag.create_session(workspace_id=req.workspace_id, title=req.title)

    @router.get("/api/workspaces/messages")
    def api_session_messages(session_id: str, request: Request) -> Dict[str, Any]:
        _assert_session_access(request, session_id)
        return {"messages": studio_engine.rag.get_session_history(session_id)}

    @router.post("/api/workspaces/messages")
    def api_send_session_message(req: SessionMessageReq, request: Request) -> Dict[str, Any]:
        _assert_session_access(request, req.session_id)
        return studio_engine.rag.send_workspace_message(req.session_id, req.message)

    @router.post("/api/workspaces/feedback")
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

    @router.post("/api/workspaces/export-dpo")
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


    return router
