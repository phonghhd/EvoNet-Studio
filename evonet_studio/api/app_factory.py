"""Unified FastAPI & SSE Application Factory for EvoNet-Studio (vietnamese-ai v31.3.0).

Orchestrates middleware wiring, lifespan management, static asset serving, and
modular domain APIRouters under `evonet_studio.api.routes`.
"""

from __future__ import annotations

import base64
from contextlib import asynccontextmanager
import secrets
import time
from typing import Any, Callable, List, Optional, Tuple

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, PlainTextResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from vietnamese_ai.api.fastapi_server import BoThuThapTelemetryAPI

from evonet_studio.api.routes import (
    StudioRouteContext,
    build_account_router,
    build_chat_router,
    build_deploy_router,
    build_rag_router,
    build_system_router,
    build_training_router,
    build_vision_router,
)
from evonet_studio.api.routes._shared import (
    WEB_DIR,
    _BLOCKED_SSRF_HOSTS,
    _CHAT_INFER_EXECUTOR,
    _SAFE_HF_MODEL_RE,
    _SAFE_IDENTIFIER_RE,
    _SAFE_OLLAMA_NAME_RE,
    _SAFE_TASK_RE,
    _read_upload_bounded,
    _sse_frame,
    _validate_external_base_url,
)
from evonet_studio.api.schemas import *  # noqa: F401, F403
from evonet_studio.core.config import StudioConfig
from evonet_studio.engine import StudioEngine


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
        origin_ok = bool(
            bot
            and bot.get("enabled", True)
            and bot.get("channel") == "web_widget"
            and ("*" in allowed or (origin and origin in allowed))
        )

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
            response.headers["Access-Control-Allow-Origin"] = (
                "*" if ("*" in allowed and not origin) else (origin or "*")
            )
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

    rctx = StudioRouteContext(
        app=app,
        studio_engine=studio_engine,
        telemetry=telemetry,
        edition=edition,
        runtime_controller=runtime_controller,
        public_key_hex=public_key_hex,
        portal_http_request=portal_http_request,
        portal_callback_handler=portal_callback_handler,
    )

    app.include_router(build_system_router(rctx))
    app.include_router(build_training_router(rctx))
    app.include_router(build_rag_router(rctx))
    app.include_router(build_chat_router(rctx))
    app.include_router(build_deploy_router(rctx))
    app.include_router(build_account_router(rctx))
    app.include_router(build_vision_router(rctx))

    return app
