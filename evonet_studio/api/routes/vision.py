"""Edge Vision & Multimodal .vaidb routes for EvoNet-Studio (OSS + Enterprise).

Provides zero-GPU, zero-mock Computer Vision endpoints powered by `evonet_studio.services.vision_service`
(delegating automatically to `vietnamese_ai.vision` Stage 1-3 when installed, and executing the identical
Pure-NumPy BFS Layout + Decree 13 Visual PII Shield + Multimodal `.vaidb` engine on PyPI `31.3.0`):
- `GET  /api/vision/capabilities`        : Live Edge Vision & ONNX Runtime capability report
- `POST /api/vision/analyze`             : CDR + Auto-Deskew + BFS/ONNX Document Layout + OCR
- `POST /api/vision/redact-pii`          : Decree 13/2023/NĐ-CP Visual PII Shield (face/stamp/signature/QR)
- `POST /api/vision/multimodal/ingest`   : Persistent Multimodal `.vaidb` ingestion (tenant-isolated)
- `POST /api/vision/multimodal/search`   : Image-to-Image, Text-to-Image & Hybrid Multimodal RRF search
- `GET  /api/vision/multimodal/list`     : List indexed multimodal images for active tenant
- `DELETE /api/vision/multimodal/{doc_id}` : Remove an indexed multimodal image for active tenant
"""

from __future__ import annotations

import base64
import tempfile
from pathlib import Path
from typing import Any, Dict, Optional

import anyio
import numpy as np
from fastapi import APIRouter, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import Response

from evonet_studio.api.routes._shared import StudioRouteContext, _read_upload_bounded
from evonet_studio.core.config import StudioConfig
from evonet_studio.services.vision_service import (
    StudioMultimodalStore,
    analyze_document_file,
    has_framework_vision_v314,
    list_vision_models,
    load_sanitized_rgb_from_bytes,
    pull_vision_model,
    redact_image_pii_bytes,
)

_ALLOWED_IMAGE_EXTS = frozenset({".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tif", ".tiff"})
_RESERVED_ADMIN_TENANTS = frozenset({"global", "org_admin"})


def _sanitize_header_tenant_id(request: Request, raw_tid: str) -> str:
    tenant_mgr = getattr(request.app.state, "tenant_manager", None)
    if tenant_mgr is not None and hasattr(tenant_mgr, "sanitize_tenant_id"):
        try:
            return str(tenant_mgr.sanitize_tenant_id(raw_tid))
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))
    import re

    clean = str(raw_tid or "").strip()
    if not clean or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}", clean):
        raise HTTPException(status_code=400, detail=f"Invalid tenant_id '{raw_tid}'.")
    return clean


def _resolve_tenant_id(request: Request, *, allow_unbound_read: bool = False) -> Optional[str]:
    """Resolve and strictly enforce tenant isolation for Multimodal `.vaidb`.

    - Enterprise edition: NEVER falls back to shared `"global"`. Validates `X-EvoNet-Tenant-Id`
      against tenant membership / admin privileges, falls back to authenticated user's bound
      `tenant_id`, scopes unbound `admin` requests to isolated `"org_admin"`, and fails closed
      with HTTP `403` for any non-admin user lacking an authorized tenant binding.
    - Open-Source edition: falls back to `"global"`.
    """
    edition = str(getattr(request.app.state, "edition", "") or "").strip().lower()
    is_enterprise = edition == "enterprise"
    ent_user = getattr(request.state, "user", None) or getattr(request.state, "enterprise_user", None)

    if not is_enterprise:
        if isinstance(ent_user, dict):
            tid = str(ent_user.get("tenant_id") or "").strip()
            if tid:
                return tid
        return "global"

    if not isinstance(ent_user, dict) or not str(ent_user.get("username") or "").strip():
        raise HTTPException(status_code=401, detail="Enterprise authentication required.")

    username = str(ent_user.get("username") or "").strip()
    role = str(ent_user.get("role") or "viewer").strip().lower()
    gw = getattr(request.app.state, "enterprise_gateway", None)
    hdr_tid = (request.headers.get("X-EvoNet-Tenant-Id") or "").strip()

    if hdr_tid:
        clean_tid = _sanitize_header_tenant_id(request, hdr_tid)
        if gw is not None and hasattr(gw, "is_tenant_deleted") and gw.is_tenant_deleted(clean_tid):
            raise HTTPException(status_code=404, detail=f"Tenant '{clean_tid}' has been deleted.")
        if role != "admin":
            if clean_tid.lower() in _RESERVED_ADMIN_TENANTS:
                raise HTTPException(status_code=403, detail=f"Access denied to tenant '{clean_tid}'.")
            if gw is not None and hasattr(gw, "user_can_access_tenant"):
                if not gw.user_can_access_tenant(username, role, clean_tid):
                    raise HTTPException(status_code=403, detail=f"Access denied to tenant '{clean_tid}'.")
            else:
                allowed = set(ent_user.get("tenants") or [])
                if ent_user.get("tenant_id"):
                    allowed.add(str(ent_user.get("tenant_id")))
                if clean_tid not in allowed:
                    raise HTTPException(status_code=403, detail=f"Access denied to tenant '{clean_tid}'.")
        return clean_tid

    bound_tid = str(ent_user.get("tenant_id") or "").strip()
    if not bound_tid and gw is not None and hasattr(gw, "list_user_tenants"):
        try:
            active = [
                str(t).strip()
                for t in gw.list_user_tenants(username)
                if str(t or "").strip() and not (hasattr(gw, "is_tenant_deleted") and gw.is_tenant_deleted(str(t).strip()))
            ]
            if active:
                bound_tid = active[0]
        except Exception:
            bound_tid = ""

    if bound_tid:
        if role != "admin" and bound_tid.lower() in _RESERVED_ADMIN_TENANTS:
            raise HTTPException(status_code=403, detail="Enterprise user is not bound to an authorized tenant workspace.")
        return bound_tid

    if role == "admin":
        return "org_admin"

    if allow_unbound_read:
        return None
    raise HTTPException(
        status_code=403,
        detail="Enterprise user is not bound to any tenant workspace. Specify an authorized X-EvoNet-Tenant-Id header or ask Admin to grant tenant membership.",
    )


def build_vision_router(rctx: StudioRouteContext) -> APIRouter:
    """Build and wire the `vision` APIRouter."""
    router = APIRouter()
    studio_engine = rctx.studio_engine

    def _multimodal_db_path() -> Path:
        return studio_engine.config.data_dir / "multimodal_vision.vaidb"

    async def _read_image_upload(file: UploadFile) -> tuple[str, str, bytes]:
        safe_name = StudioConfig.sanitize_filename(file.filename, default="image.png")
        ext = Path(safe_name).suffix.lower() or ".png"
        if ext not in _ALLOWED_IMAGE_EXTS:
            raise HTTPException(
                status_code=400,
                detail=f"Unsupported image extension '{ext}'. Allowed: {', '.join(sorted(_ALLOWED_IMAGE_EXTS))}",
            )
        raw = await _read_upload_bounded(file, studio_engine.config.max_upload_bytes)
        if not raw:
            raise HTTPException(status_code=400, detail="Uploaded image file is empty.")
        return safe_name, ext, raw

    @router.get("/api/vision/capabilities")
    def api_vision_capabilities(request: Request) -> Dict[str, Any]:
        fw_native = has_framework_vision_v314()
        onnx_providers: list[str] = []
        onnx_available = False
        try:
            import onnxruntime as ort  # type: ignore

            onnx_available = True
            onnx_providers = list(ort.get_available_providers())
        except ImportError:
            pass

        indexed_count = 0
        tenant_id = _resolve_tenant_id(request, allow_unbound_read=True)
        if tenant_id:
            try:
                with StudioMultimodalStore(_multimodal_db_path(), tenant_id=tenant_id) as mm:
                    indexed_count = mm.count()
            except Exception:
                indexed_count = 0

        return {
            "available": True,
            "backend": "vietnamese_ai_vision" if fw_native else "studio_builtin_numpy",
            "pure_numpy_ops": True,
            "bfs_dfs_layout": True,
            "cnn_analytical_backprop": fw_native,
            "decree13_visual_pii_shield": True,
            "multimodal_vaidb": True,
            "onnxruntime_available": onnx_available,
            "onnx_providers": onnx_providers,
            "tenant_id": tenant_id,
            "multimodal_indexed_images": indexed_count,
        }

    @router.post("/api/vision/analyze")
    async def api_vision_analyze(
        file: UploadFile = File(...),
        auto_deskew: bool = Form(True),
        mask_visual_pii: bool = Form(False),
    ) -> Dict[str, Any]:
        """Analyze scanned Vietnamese documents: CDR + Auto-Deskew + BFS Layout + OCR + optional Decree 13 Shield."""
        safe_name, ext, raw = await _read_image_upload(file)
        models_dir = studio_engine.config.data_dir / "vision_models"

        def _run() -> Dict[str, Any]:
            tmp_path: Optional[Path] = None
            try:
                with tempfile.NamedTemporaryFile(suffix=ext, delete=False) as tf:
                    tf.write(raw)
                    tmp_path = Path(tf.name)
                return analyze_document_file(
                    tmp_path,
                    safe_name=safe_name,
                    auto_deskew=bool(auto_deskew),
                    mask_visual_pii=bool(mask_visual_pii),
                    models_dir=models_dir,
                )
            finally:
                if tmp_path is not None:
                    tmp_path.unlink(missing_ok=True)

        try:
            return await anyio.to_thread.run_sync(_run)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    @router.post("/api/vision/redact-pii")
    async def api_vision_redact_pii(
        file: UploadFile = File(...),
        mask_faces: bool = Form(True),
        mask_stamps: bool = Form(True),
        mask_signatures: bool = Form(True),
        mask_qr: bool = Form(False),
        method: str = Form("pixelate"),
        block_size: int = Form(12, ge=4, le=64),
        response_format: str = Form("json"),
    ) -> Any:
        """Apply Decree 13/2023/NĐ-CP Visual PII Shield to redact faces/stamps/signatures/QR."""
        if method not in ("pixelate", "gaussian", "box"):
            raise HTTPException(status_code=400, detail="method must be 'pixelate', 'gaussian', or 'box'.")
        safe_name, ext, raw = await _read_image_upload(file)
        models_dir = studio_engine.config.data_dir / "vision_models"

        try:
            png_bytes, bao_cao = await anyio.to_thread.run_sync(
                lambda: redact_image_pii_bytes(
                    raw,
                    ext,
                    mask_faces=bool(mask_faces),
                    mask_stamps=bool(mask_stamps),
                    mask_signatures=bool(mask_signatures),
                    mask_qr=bool(mask_qr),
                    method=method,
                    block_size=int(block_size),
                    models_dir=models_dir,
                )
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))

        if response_format.strip().lower() == "png":
            return Response(
                content=png_bytes,
                media_type="image/png",
                headers={
                    "X-Visual-PII-Standard": str(bao_cao.get("tieu_chuan", "ND13-2023-Visual-PII-Shield")),
                    "X-Visual-PII-Regions": str(bao_cao.get("tong_so_vung_da_che", 0)),
                },
            )
        return {
            "filename": safe_name,
            "bao_cao": bao_cao,
            "content_type": "image/png",
            "image_png_b64": base64.b64encode(png_bytes).decode("ascii"),
        }

    @router.post("/api/vision/multimodal/ingest")
    async def api_vision_multimodal_ingest(
        request: Request,
        file: UploadFile = File(...),
        doc_id: str = Form(""),
        description: str = Form(""),
        redact_pii: bool = Form(False),
    ) -> Dict[str, Any]:
        """Ingest an image into the persistent tenant-isolated Multimodal `.vaidb` store."""
        safe_name, ext, raw = await _read_image_upload(file)
        clean_id = StudioConfig.sanitize_filename(doc_id.strip() or safe_name, default=safe_name)
        tenant_id = _resolve_tenant_id(request)

        def _run() -> Dict[str, Any]:
            rgb = load_sanitized_rgb_from_bytes(raw, ext)
            with StudioMultimodalStore(_multimodal_db_path(), tenant_id=tenant_id) as mm:
                res = mm.ingest(clean_id, rgb, description=description.strip(), redact_pii=bool(redact_pii))
                return {**res, "tenant_id": tenant_id, "tong_so_anh": mm.count()}

        try:
            return await anyio.to_thread.run_sync(_run)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    @router.post("/api/vision/multimodal/search")
    async def api_vision_multimodal_search(
        request: Request,
        query: str = Form(""),
        file: Optional[UploadFile] = File(None),
        top_k: int = Form(5, ge=1, le=50),
        image_weight: float = Form(0.5, ge=0.0, le=1.0),
    ) -> Dict[str, Any]:
        """Search Multimodal `.vaidb` by Vietnamese text, image similarity, or Hybrid Multimodal RRF."""
        clean_q = query.strip()
        img_payload: Optional[tuple[str, bytes]] = None
        if file is not None and file.filename:
            _, ext, raw = await _read_image_upload(file)
            img_payload = (ext, raw)
        if not clean_q and img_payload is None:
            raise HTTPException(status_code=400, detail="Provide at least `query` text or an image `file`.")

        tenant_id = _resolve_tenant_id(request)

        def _run() -> Dict[str, Any]:
            rgb_q: Optional[np.ndarray] = None
            if img_payload is not None:
                rgb_q = load_sanitized_rgb_from_bytes(img_payload[1], img_payload[0])
            with StudioMultimodalStore(_multimodal_db_path(), tenant_id=tenant_id) as mm:
                hits = mm.search(
                    query=clean_q or None,
                    rgb=rgb_q,
                    top_k=int(top_k),
                    image_weight=float(image_weight),
                )
                return {"tenant_id": tenant_id, "query": clean_q, "count": len(hits), "results": hits}

        try:
            return await anyio.to_thread.run_sync(_run)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    @router.get("/api/vision/multimodal/list")
    def api_vision_multimodal_list(request: Request) -> Dict[str, Any]:
        """List all indexed multimodal images for the active tenant."""
        tenant_id = _resolve_tenant_id(request)
        with StudioMultimodalStore(_multimodal_db_path(), tenant_id=tenant_id) as mm:
            docs = mm.list_items()
            return {"tenant_id": tenant_id, "count": len(docs), "items": docs}

    @router.delete("/api/vision/multimodal/{doc_id}")
    def api_vision_multimodal_delete(doc_id: str, request: Request) -> Dict[str, Any]:
        """Delete an indexed multimodal image from the active tenant's `.vaidb` store."""
        clean_id = StudioConfig.sanitize_filename(doc_id, default="")
        if not clean_id:
            raise HTTPException(status_code=400, detail="Invalid doc_id.")
        tenant_id = _resolve_tenant_id(request)
        with StudioMultimodalStore(_multimodal_db_path(), tenant_id=tenant_id) as mm:
            deleted = mm.delete(clean_id)
            return {"tenant_id": tenant_id, "doc_id": clean_id, "deleted": deleted}

    @router.get("/api/vision/models")
    def api_vision_models() -> Dict[str, Any]:
        """List 1-Click Vision ONNX Hub presets (YuNet, SCRFD, DocLayout-YOLO, VietOCR ONNX) & cache status."""
        models_dir = studio_engine.config.data_dir / "vision_models"
        items = list_vision_models(models_dir)
        return {
            "models_dir": str(models_dir),
            "count": len(items),
            "installed_count": sum(1 for it in items if it.get("da_tai_cuc_bo")),
            "models": items,
        }

    @router.post("/api/vision/models/pull")
    async def api_vision_models_pull(
        preset: str = Form(...),
        dry_run: bool = Form(False),
        force: bool = Form(False),
        hf_token: Optional[str] = Form(None),
    ) -> Dict[str, Any]:
        """Download a pinned-SHA256 Edge Vision ONNX model into Studio's local models directory."""
        if studio_engine.config.offline_mode and not bool(dry_run):
            raise HTTPException(
                status_code=403,
                detail="Blocked: downloading Vision ONNX models is disabled in offline air-gapped mode.",
            )
        models_dir = studio_engine.config.data_dir / "vision_models"
        try:
            return await anyio.to_thread.run_sync(
                lambda: pull_vision_model(
                    preset,
                    models_dir,
                    dry_run=bool(dry_run),
                    force=bool(force),
                    hf_token=hf_token or None,
                )
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))
        except Exception as exc:
            raise HTTPException(status_code=502, detail=f"Failed to download Vision ONNX preset '{preset}': {exc}")

    return router
