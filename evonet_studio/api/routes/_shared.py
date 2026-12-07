"""Shared route context, input guards, and SSE helpers for OSS Studio routers."""

from __future__ import annotations

import json
import re
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, List, Optional

from fastapi import FastAPI, HTTPException, UploadFile
from fastapi.responses import RedirectResponse

from evonet_studio.core.security_utils import validate_outbound_url
from evonet_studio.engine import StudioEngine

WEB_DIR = Path(__file__).resolve().parent.parent.parent / "web"
_CHAT_INFER_EXECUTOR = ThreadPoolExecutor(max_workers=4, thread_name_prefix="evonet-chat-infer")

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


@dataclass
class StudioRouteContext:
    """Shared dependencies passed into every Studio domain APIRouter factory."""

    app: FastAPI
    studio_engine: StudioEngine
    telemetry: Any
    edition: str
    runtime_controller: Optional[Any] = None
    public_key_hex: Optional[str] = None
    portal_http_request: Optional[Callable[..., Any]] = None
    portal_callback_handler: Optional[Callable[[str, str], RedirectResponse]] = None

    def guard_path(self, raw_path: Optional[str]) -> str:
        if not raw_path or not raw_path.strip():
            return ""
        try:
            return str(self.studio_engine.config.resolve_safe_path(raw_path.strip()))
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    def guard_write_path(self, raw_path: Optional[str]) -> str:
        if not raw_path or not raw_path.strip():
            return ""
        try:
            return str(self.studio_engine.config.resolve_output_path(raw_path.strip()))
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    def guard_identifier(self, raw_val: Optional[str], field_name: str = "identifier") -> str:
        val = (raw_val or "").strip()
        if not val or not _SAFE_IDENTIFIER_RE.match(val) or ".." in val:
            raise HTTPException(
                status_code=400,
                detail=f"Invalid {field_name}: only alphanumeric, '.', '_', '-' allowed without traversal.",
            )
        return val

    def guard_model_or_path(self, raw_val: Optional[str], allow_empty: bool = False) -> str:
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
            return self.guard_path(val)
        if not _SAFE_HF_MODEL_RE.match(val):
            raise HTTPException(status_code=400, detail=f"Invalid model identifier '{val}'.")
        return val
