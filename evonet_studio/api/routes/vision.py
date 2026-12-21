"""Edge Vision & Multimodal .vaidb routes for EvoNet-Studio (OSS + Enterprise).

Provides zero-GPU, zero-mock Computer Vision endpoints powered by `vietnamese_ai.vision`:
- `GET  /api/vision/capabilities`       : Live Edge Vision & ONNX Runtime capability report
- `POST /api/vision/analyze`            : CDR + Auto-Deskew + BFS/ONNX Document Layout + OCR
- `POST /api/vision/redact-pii`         : Decree 13/2023/NĐ-CP Visual PII Shield (face/stamp/signature/QR)
- `POST /api/vision/multimodal/ingest`  : Persistent Multimodal `.vaidb` ingestion (tenant-isolated + AES-256-GCM)
- `POST /api/vision/multimodal/search`  : Image-to-Image, Text-to-Image & Hybrid Multimodal RRF search
- `GET  /api/vision/multimodal/list`    : List indexed multimodal images for active tenant
- `DELETE /api/vision/multimodal/{doc_id}` : Remove an indexed multimodal image for active tenant
"""

from __future__ import annotations

import base64
import io
import tempfile
from pathlib import Path
from typing import Any, Dict, Optional

import anyio
import numpy as np
from fastapi import APIRouter, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import Response

from evonet_studio.api.routes._shared import StudioRouteContext, _read_upload_bounded
from evonet_studio.core.config import StudioConfig

_ALLOWED_IMAGE_EXTS = frozenset({".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tif", ".tiff"})


def _resolve_tenant_id(request: Request) -> str:
    """Resolve active tenant_id from Enterprise RBAC state (`request.state.user`) or default to 'global' in OSS."""
    ent_user = getattr(request.state, "user", None) or getattr(request.state, "enterprise_user", None)
    if isinstance(ent_user, dict):
        tid = str(ent_user.get("tenant_id") or "").strip()
        if tid:
            return tid
    return "global"


def _vision_modules_available() -> bool:
    try:
        import vietnamese_ai.vision.detectors  # noqa: F401
        import vietnamese_ai.rag.multimodal.vaidb_multimodal  # noqa: F401

        return True
    except ImportError:
        return False


def _encode_rgb_png_bytes(arr: np.ndarray) -> bytes:
    """Encode an RGB uint8 NumPy array to PNG bytes via Pillow."""
    from PIL import Image  # type: ignore

    u8 = np.clip(np.rint(arr), 0, 255).astype(np.uint8)
    buf = io.BytesIO()
    Image.fromarray(u8).save(buf, format="PNG")
    return buf.getvalue()


def _load_sanitized_rgb(raw: bytes, ext: str) -> np.ndarray:
    """Run CDR sanitization (blocks decompression bombs & polyglot malware) and return RGB uint8 array."""
    from vietnamese_ai.rag.multimodal.vaidb_multimodal import _anh_sang_mang_rgb

    tmp_path: Optional[Path] = None
    try:
        with tempfile.NamedTemporaryFile(suffix=ext, delete=False) as tf:
            tf.write(raw)
            tmp_path = Path(tf.name)
        return _anh_sang_mang_rgb(tmp_path, bat_cdr=True)
    finally:
        if tmp_path is not None:
            tmp_path.unlink(missing_ok=True)


def build_vision_router(rctx: StudioRouteContext) -> APIRouter:
    """Build and wire the `vision` APIRouter."""
    router = APIRouter()
    studio_engine = rctx.studio_engine

    def _multimodal_db_path() -> Path:
        return studio_engine.config.data_dir / "multimodal_vision.vaidb"

    def _require_vision() -> None:
        if not _vision_modules_available():
            raise HTTPException(
                status_code=503,
                detail=(
                    "Edge Vision modules require vietnamese-ai with Vision Stage 1-3 "
                    "(vietnamese_ai.vision.detectors & KhoDaPhuongThucVAIDB)."
                ),
            )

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
        avail = _vision_modules_available()
        onnx_providers: list[str] = []
        onnx_available = False
        try:
            import onnxruntime as ort  # type: ignore

            onnx_available = True
            onnx_providers = list(ort.get_available_providers())
        except ImportError:
            pass

        indexed_count = 0
        tenant_id = _resolve_tenant_id(request)
        if avail and _multimodal_db_path().is_file():
            try:
                from vietnamese_ai.rag.multimodal.vaidb_multimodal import KhoDaPhuongThucVAIDB

                with KhoDaPhuongThucVAIDB(duong_dan=_multimodal_db_path(), tenant_id=tenant_id) as mm:
                    indexed_count = mm.so_luong()
            except Exception:
                indexed_count = 0

        return {
            "available": avail,
            "pure_numpy_ops": avail,
            "bfs_dfs_layout": avail,
            "cnn_analytical_backprop": avail,
            "decree13_visual_pii_shield": avail,
            "multimodal_vaidb": avail,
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
        _require_vision()
        safe_name, ext, raw = await _read_image_upload(file)

        def _run() -> Dict[str, Any]:
            from vietnamese_ai.vision.ocr import TrichXuatVanBanAnh

            tmp_path: Optional[Path] = None
            try:
                with tempfile.NamedTemporaryFile(suffix=ext, delete=False) as tf:
                    tf.write(raw)
                    tmp_path = Path(tf.name)
                ocr = TrichXuatVanBanAnh(bat_bao_ve_anh=True)
                res = ocr.phan_tich_tai_lieu_thong_minh(
                    tmp_path,
                    tu_xoay_thang=bool(auto_deskew),
                    che_pii_anh=bool(mask_visual_pii),
                    tra_ve_anh_da_che=False,
                )
                return {
                    "filename": safe_name,
                    "van_ban": res.get("van_ban", ""),
                    "nguon_ocr": res.get("nguon_ocr", ""),
                    "goc_nghieng_do": res.get("goc_nghieng_do", 0.0),
                    "co_dau_do": bool(res.get("co_dau_do", False)),
                    "co_chu_ky_xanh": bool(res.get("co_chu_ky_xanh", False)),
                    "so_bang": int(res.get("so_bang", 0)),
                    "so_dong_bfs": int(res.get("so_dong_bfs", 0)),
                    "bo_cuc_bfs": res.get("bo_cuc_bfs", {}),
                    "bao_cao_pii_anh": res.get("bao_cao_pii_anh"),
                }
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
        """Apply Decree 13/2023/NĐ-CP Visual PII Shield (`ChePIIHinhAnh`) to redact faces/stamps/signatures/QR."""
        _require_vision()
        if method not in ("pixelate", "gaussian", "box"):
            raise HTTPException(status_code=400, detail="method must be 'pixelate', 'gaussian', or 'box'.")
        safe_name, ext, raw = await _read_image_upload(file)

        def _run() -> tuple[bytes, Dict[str, Any]]:
            from vietnamese_ai.vision.detectors import ChePIIHinhAnh

            rgb = _load_sanitized_rgb(raw, ext)
            shield = ChePIIHinhAnh(
                che_mat=bool(mask_faces),
                che_dau_do=bool(mask_stamps),
                che_chu_ky_xanh=bool(mask_signatures),
                che_ma_qr_day_dac=bool(mask_qr),
                phuong_phap_che=method,
                kich_thuoc_khoi=int(block_size),
            )
            redacted, bao_cao = shield.che_anh(rgb)
            return _encode_rgb_png_bytes(redacted), bao_cao

        try:
            png_bytes, bao_cao = await anyio.to_thread.run_sync(_run)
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
        _require_vision()
        safe_name, ext, raw = await _read_image_upload(file)
        clean_id = StudioConfig.sanitize_filename(doc_id.strip() or safe_name, default=safe_name)
        tenant_id = _resolve_tenant_id(request)

        def _run() -> Dict[str, Any]:
            from vietnamese_ai.rag.multimodal.vaidb_multimodal import KhoDaPhuongThucVAIDB

            rgb = _load_sanitized_rgb(raw, ext)
            with KhoDaPhuongThucVAIDB(duong_dan=_multimodal_db_path(), tenant_id=tenant_id) as mm:
                res = mm.nap_hinh_anh(
                    clean_id,
                    rgb,
                    mo_ta=description.strip(),
                    tu_dong_ocr=True,
                    tu_dong_bo_cuc=True,
                    che_pii_anh=bool(redact_pii),
                )
                return {**res, "tenant_id": tenant_id, "tong_so_anh": mm.so_luong()}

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
        _require_vision()
        clean_q = query.strip()
        img_payload: Optional[tuple[str, bytes]] = None
        if file is not None and file.filename:
            _, ext, raw = await _read_image_upload(file)
            img_payload = (ext, raw)
        if not clean_q and img_payload is None:
            raise HTTPException(status_code=400, detail="Provide at least `query` text or an image `file`.")

        tenant_id = _resolve_tenant_id(request)

        def _run() -> Dict[str, Any]:
            from vietnamese_ai.rag.multimodal.vaidb_multimodal import KhoDaPhuongThucVAIDB

            rgb_q: Optional[np.ndarray] = None
            if img_payload is not None:
                rgb_q = _load_sanitized_rgb(img_payload[1], img_payload[0])
            with KhoDaPhuongThucVAIDB(duong_dan=_multimodal_db_path(), tenant_id=tenant_id) as mm:
                hits = mm.tim_kiem_da_phuong_thuc(
                    cau_hoi=clean_q or None,
                    anh=rgb_q,
                    top_k=int(top_k),
                    trong_so_anh=float(image_weight),
                )
                return {"tenant_id": tenant_id, "query": clean_q, "count": len(hits), "results": hits}

        try:
            return await anyio.to_thread.run_sync(_run)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    @router.get("/api/vision/multimodal/list")
    def api_vision_multimodal_list(request: Request) -> Dict[str, Any]:
        """List all indexed multimodal images for the active tenant."""
        _require_vision()
        tenant_id = _resolve_tenant_id(request)
        if not _multimodal_db_path().is_file():
            return {"tenant_id": tenant_id, "count": 0, "items": []}
        from vietnamese_ai.rag.multimodal.vaidb_multimodal import KhoDaPhuongThucVAIDB

        with KhoDaPhuongThucVAIDB(duong_dan=_multimodal_db_path(), tenant_id=tenant_id) as mm:
            docs = mm.danh_sach_anh()
            return {"tenant_id": tenant_id, "count": len(docs), "items": docs}

    @router.delete("/api/vision/multimodal/{doc_id}")
    def api_vision_multimodal_delete(doc_id: str, request: Request) -> Dict[str, Any]:
        """Delete an indexed multimodal image from the active tenant's `.vaidb` store."""
        _require_vision()
        clean_id = StudioConfig.sanitize_filename(doc_id, default="")
        if not clean_id:
            raise HTTPException(status_code=400, detail="Invalid doc_id.")
        tenant_id = _resolve_tenant_id(request)
        if not _multimodal_db_path().is_file():
            return {"tenant_id": tenant_id, "doc_id": clean_id, "deleted": 0}
        from vietnamese_ai.rag.multimodal.vaidb_multimodal import KhoDaPhuongThucVAIDB

        with KhoDaPhuongThucVAIDB(duong_dan=_multimodal_db_path(), tenant_id=tenant_id) as mm:
            deleted = mm.xoa_anh(clean_id)
            return {"tenant_id": tenant_id, "doc_id": clean_id, "deleted": deleted}

    return router
