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
from evonet_studio.core.agent_defense_shield import OnPremAgentDefenseASGI, OnPremAgentDefenseEngine
from evonet_studio.core.config import StudioConfig
from evonet_studio.engine import StudioEngine


_DEFAULT_SECURITY_HEADERS: Tuple[Tuple[bytes, bytes], ...] = (
    (b"x-content-type-options", b"nosniff"),
    (b"x-frame-options", b"DENY"),
    (b"referrer-policy", b"no-referrer"),
    (
        b"content-security-policy",
        b"default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
        b"img-src 'self' data: blob:; connect-src 'self'; frame-ancestors 'none'",
    ),
)


class _SecurityHeadersASGI:
    """Zero-overhead pure ASGI middleware attaching default security & cache headers."""

    def __init__(self, app: Any) -> None:
        self.app = app

    async def __call__(self, scope: Any, receive: Any, send: Any) -> None:
        if scope.get("type") != "http":
            await self.app(scope, receive, send)
            return
        path = str(scope.get("path") or "")
        no_cache = path == "/" or path.startswith("/static/")

        async def _send_wrapper(message: Any) -> None:
            if message.get("type") == "http.response.start":
                raw_headers = list(message.get("headers") or [])
                existing = {k.lower() for k, _ in raw_headers}
                for hk, hv in _DEFAULT_SECURITY_HEADERS:
                    if hk not in existing:
                        raw_headers.append((hk, hv))
                if no_cache:
                    raw_headers = [(k, v) for k, v in raw_headers if k.lower() != b"cache-control"]
                    raw_headers.append((b"cache-control", b"no-cache, must-revalidate"))
                message = {**message, "headers": raw_headers}
            await send(message)

        await self.app(scope, receive, _send_wrapper)


class _WidgetCorsASGI:
    """Zero-overhead pure ASGI middleware for public embeddable /api/widget/{bot_id}/* CORS (H12)."""

    def __init__(self, app: Any, fastapi_app: FastAPI) -> None:
        self.app = app
        self.fastapi_app = fastapi_app

    async def __call__(self, scope: Any, receive: Any, send: Any) -> None:
        if scope.get("type") != "http":
            await self.app(scope, receive, send)
            return
        path = str(scope.get("path") or "")
        if not path.startswith("/api/widget/"):
            await self.app(scope, receive, send)
            return

        origin = ""
        for k, v in scope.get("headers") or ():
            if k.lower() == b"origin":
                origin = v.decode("latin-1", errors="ignore").strip()
                break
        parts = [p for p in path.split("/") if p]
        bot_id = parts[2] if len(parts) >= 3 else ""
        bot_mgr = getattr(self.fastapi_app.state, "omnichannel_manager", None)
        bot = bot_mgr.get_bot(bot_id, include_secrets=False) if (bot_mgr is not None and bot_id) else None
        allowed = list(bot.get("allowed_origins") or ["*"]) if isinstance(bot, dict) else []
        origin_ok = bool(
            bot
            and bot.get("enabled", True)
            and bot.get("channel") == "web_widget"
            and ("*" in allowed or (origin and origin in allowed))
        )

        if str(scope.get("method") or "").upper() == "OPTIONS":
            if not origin_ok:
                resp = JSONResponse(status_code=403, content={"detail": "Widget origin is not allowed."})
                await resp(scope, receive, send)
                return
            acao = "*" if ("*" in allowed and not origin) else (origin or "*")
            resp = Response(
                status_code=204,
                headers={
                    "Access-Control-Allow-Origin": acao,
                    "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
                    "Access-Control-Allow-Headers": "Content-Type, Authorization",
                    "Access-Control-Max-Age": "600",
                    "Vary": "Origin",
                },
            )
            await resp(scope, receive, send)
            return

        if not origin_ok:
            await self.app(scope, receive, send)
            return

        acao_bytes = ("*" if ("*" in allowed and not origin) else (origin or "*")).encode("latin-1")

        async def _send_wrapper(message: Any) -> None:
            if message.get("type") == "http.response.start":
                raw_headers = [
                    (k, v)
                    for k, v in (message.get("headers") or [])
                    if k.lower() not in (b"access-control-allow-origin", b"vary")
                ]
                raw_headers.append((b"access-control-allow-origin", acao_bytes))
                raw_headers.append((b"vary", b"Origin"))
                message = {**message, "headers": raw_headers}
            await send(message)

        await self.app(scope, receive, _send_wrapper)


class _TelemetryASGI:
    """Zero-overhead pure ASGI middleware recording request latency & 5xx counters."""

    def __init__(self, app: Any, telemetry: Any) -> None:
        self.app = app
        self.telemetry = telemetry

    async def __call__(self, scope: Any, receive: Any, send: Any) -> None:
        if scope.get("type") != "http":
            await self.app(scope, receive, send)
            return
        started = time.time()
        path = str(scope.get("path") or "")
        is_stream = "stream" in path
        status_holder = [200]

        async def _send_wrapper(message: Any) -> None:
            if message.get("type") == "http.response.start":
                status_holder[0] = int(message.get("status", 200))
            await send(message)

        try:
            await self.app(scope, receive, _send_wrapper)
            self.telemetry.ghi_nhan(
                time.time() - started,
                la_stream=is_stream,
                co_loi=status_holder[0] >= 500,
            )
        except Exception:
            self.telemetry.ghi_nhan(time.time() - started, co_loi=True)
            raise


def add_outer_security_middlewares(app: FastAPI, cors_origins: List[str]) -> None:
    """Attach anti-agent defense, security headers and CORSMiddleware as the outermost HTTP middlewares (Starlette LIFO)."""
    app.add_middleware(OnPremAgentDefenseASGI, fastapi_app=app)
    app.add_middleware(_SecurityHeadersASGI)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=cors_origins,
        allow_credentials=(cors_origins != ["*"]),
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.add_middleware(_WidgetCorsASGI, fastapi_app=app)


def install_fast_static_route_dispatch(app: FastAPI) -> None:
    """Install an O(1) exact-path HTTP dispatcher on `app.router` for static APIRoutes.

    FastAPI 0.13+ wraps included sub-routers in `_IncludedRouter`, which linearly scans
    every registered route regex twice per request (`matches()` + `_handle_selected()`).
    This wrapper pre-warms included routers and indexes unambiguous static `(method, path)`
    APIRoutes into a dict keyed by `router._get_routes_version()`, falling back to the
    native router for dynamic `{param}` routes, Mounts, 405/404, redirects, WebSockets,
    and lifespan events while preserving exact route precedence and FastAPI scope state.
    """
    router = app.router
    if getattr(router, "_evonet_fast_dispatch_rebuild", None) is not None:
        router._evonet_fast_dispatch_rebuild()
        return

    try:
        from fastapi import routing as _fa_routing
        from fastapi.routing import APIRoute
        from starlette._utils import get_route_path
        from starlette.routing import Match
    except Exception:
        return

    apply_form_limits = getattr(_fa_routing, "_apply_router_form_limits", None)
    get_fa_scope = getattr(_fa_routing, "_get_fastapi_scope", None)
    eff_ctx_key = getattr(_fa_routing, "_FASTAPI_EFFECTIVE_ROUTE_CONTEXT_KEY", None)
    route_selected = getattr(_fa_routing, "_route_selected", None)
    orig_app = router.middleware_stack

    state: dict[str, Any] = {"version": None, "table": {}}

    def _get_version() -> Any:
        ver_fn = getattr(router, "_get_routes_version", None)
        if callable(ver_fn):
            try:
                return ver_fn()
            except Exception:
                pass
        return len(router.routes)

    def _rebuild() -> dict[Tuple[str, str], Tuple[Any, Any, Tuple[Any, ...]]]:
        table: dict[Tuple[str, str], Tuple[Any, Any, Tuple[Any, ...]]] = {}
        blockers: List[Any] = []

        def _is_blocked(method: str, path: str) -> bool:
            if not blockers:
                return False
            probe = {"type": "http", "method": method, "path": path, "root_path": "", "headers": []}
            for b in blockers:
                try:
                    m, _ = b.matches(probe)
                    if m != Match.NONE:
                        return True
                except Exception:
                    return True
            return False

        def _walk(items: Any, limits_chain: Tuple[Any, ...]) -> None:
            for item in items:
                eff_fn = getattr(item, "effective_candidates", None)
                if callable(eff_fn):
                    inc_ctx = getattr(item, "include_context", None)
                    fl = getattr(inc_ctx, "form_limits", None) if inc_ctx is not None else None
                    next_chain = limits_chain + ((fl,) if fl is not None else ())
                    try:
                        sub_items = eff_fn()
                    except Exception:
                        blockers.append(item)
                        continue
                    _walk(sub_items, next_chain)
                    continue

                # Handle _EffectiveRouteContext from _IncludedRouter
                orig_route = getattr(item, "original_route", None)
                if orig_route is not None:
                    if isinstance(orig_route, APIRoute) and not getattr(item, "param_convertors", None):
                        path_fmt = str(getattr(item, "path_format", "") or "")
                        methods = getattr(item, "methods", None) or ()
                        eff_app = getattr(item, "app", None)
                        if path_fmt and eff_app is not None and "{" not in path_fmt:
                            for m in methods:
                                m_up = str(m).upper()
                                key = (m_up, path_fmt)
                                if key not in table and not _is_blocked(m_up, path_fmt):
                                    table[key] = (orig_route, item, limits_chain)
                            continue
                    # Dynamic or non-APIRoute inside included router -> act as blocker
                    blocker_obj = getattr(item, "starlette_route", None) or orig_route
                    blockers.append(blocker_obj)
                    continue

                # Top-level APIRoute directly on router
                if isinstance(item, APIRoute) and not getattr(item, "param_convertors", None):
                    path_fmt = str(getattr(item, "path_format", "") or "")
                    methods = getattr(item, "methods", None) or ()
                    if path_fmt and "{" not in path_fmt:
                        for m in methods:
                            m_up = str(m).upper()
                            key = (m_up, path_fmt)
                            if key not in table and not _is_blocked(m_up, path_fmt):
                                table[key] = (item, None, limits_chain)
                        continue

                blockers.append(item)

        _walk(router.routes, ())
        state["table"] = table
        state["version"] = _get_version()
        return table

    async def _fast_dispatch(scope: Any, receive: Any, send: Any) -> None:
        if scope.get("type") == "http":
            ver = _get_version()
            table = state["table"] if ver == state["version"] else _rebuild()
            hit = table.get((scope["method"], get_route_path(scope)))
            if hit is not None:
                orig_route, eff_ctx, limits_chain = hit
                if "router" not in scope:
                    scope["router"] = router
                if callable(apply_form_limits):
                    r_fl = getattr(router, "form_limits", None)
                    if r_fl is not None:
                        apply_form_limits(scope, r_fl)
                    for fl in limits_chain:
                        apply_form_limits(scope, fl)
                scope["endpoint"] = orig_route.endpoint
                scope["path_params"] = dict(scope.get("path_params", {}))
                scope["route"] = orig_route
                if callable(route_selected):
                    route_selected(
                        scope=scope,
                        path=getattr(eff_ctx, "path_format", None) or getattr(orig_route, "path_format", None),
                        mount=False,
                    )
                if eff_ctx is not None:
                    if callable(get_fa_scope) and eff_ctx_key is not None:
                        get_fa_scope(scope)[eff_ctx_key] = eff_ctx
                    await eff_ctx.app(scope, receive, send)
                    return
                await orig_route.handle(scope, receive, send)
                return
        await orig_app(scope, receive, send)

    _rebuild()
    router.middleware_stack = _fast_dispatch
    router._evonet_fast_dispatch_rebuild = _rebuild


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

    redis_coord = getattr(getattr(studio_engine, "cluster", None), "coord", None)
    agent_defense = OnPremAgentDefenseEngine(redis_backend=redis_coord)
    app.state.agent_defense = agent_defense
    if hasattr(studio_engine, "rag") and callable(getattr(studio_engine.rag, "set_agent_defense", None)):
        studio_engine.rag.set_agent_defense(agent_defense)

    # Register inner middlewares first; CORSMiddleware is added last so it wraps outermost (Starlette LIFO).
    app.add_middleware(_TelemetryASGI, telemetry=telemetry)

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

    if not defer_outer_middleware:
        install_fast_static_route_dispatch(app)

    return app
