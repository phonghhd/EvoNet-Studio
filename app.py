"""EvoNet-Studio Pro v2 — Pure Native Entrypoint with 1-Click Enterprise Hot-Upgrade (Zero-Gradio)."""

from __future__ import annotations

import argparse
import os
import secrets
import threading
import time
from pathlib import Path
from typing import Any, Callable, Dict, Optional, Tuple

import uvicorn
from fastapi import FastAPI

from evonet_studio.api.app_factory import create_studio_app
from evonet_studio.core.config import StudioConfig, get_default_config
from evonet_studio.core.edition import (
    detect_enterprise_runtime,
    find_existing_license_file,
    get_effective_public_key_hex,
    get_machine_mac,
    load_enterprise_components,
    verify_license_envelope_oss,
)
from evonet_studio.engine import StudioEngine


def _parse_auth_spec(raw: Optional[str]) -> Optional[Tuple[str, str]]:
    spec = (raw or "").strip()
    if not spec:
        return None
    if ":" not in spec:
        raise ValueError("Invalid auth format. Expected 'username:password'.")
    user, pwd = spec.split(":", 1)
    if not user or not pwd:
        raise ValueError("Auth username and password must both be non-empty.")
    return (user, pwd)


class StudioRuntimeSwitcher:
    """
    Thread-safe ASGI runtime switcher enabling zero-restart hot-upgrade from
    Open-Source Studio to Enterprise Edition (and safe downgrade back to Open-Source).
    """

    def __init__(
        self,
        *,
        engine: StudioEngine,
        offline_mode: bool = False,
        auth_tuple: Optional[Tuple[str, str]] = None,
        public_key_hex: Optional[str] = None,
        portal_http_request: Optional[Callable[..., Any]] = None,
    ) -> None:
        self.engine = engine
        self.offline_mode = offline_mode
        self.auth_tuple = auth_tuple
        self.public_key_hex = get_effective_public_key_hex(public_key_hex)
        self.portal_http_request = portal_http_request
        self._lock = threading.RLock()
        self._edition = "Open-Source"
        self._ent_app: Optional[FastAPI] = None
        self._ent_gateway: Optional[Any] = None
        self._handoff_codes: Dict[str, Tuple[Dict[str, Any], float]] = {}

        self._oss_app: FastAPI = create_studio_app(
            engine=self.engine,
            offline_mode=self.offline_mode,
            auth_tuple=self.auth_tuple,
            edition="Open-Source",
            runtime_controller=self,
            public_key_hex=self.public_key_hex,
            portal_http_request=self.portal_http_request,
        )
        self._current_app: FastAPI = self._oss_app

    @property
    def edition(self) -> str:
        with self._lock:
            return self._edition

    @property
    def current_app(self) -> FastAPI:
        with self._lock:
            return self._current_app

    @property
    def state(self) -> Any:
        return self.current_app.state

    def create_handoff_code(self, sso_payload: Dict[str, Any], ttl_seconds: float = 30.0) -> str:
        """Issue a short-lived single-use activation handoff code (never puts JWT in URL)."""
        code = secrets.token_urlsafe(24)
        expires_at = time.monotonic() + max(5.0, float(ttl_seconds))
        with self._lock:
            now = time.monotonic()
            self._handoff_codes = {k: v for k, v in self._handoff_codes.items() if v[1] > now}
            self._handoff_codes[code] = (dict(sso_payload), expires_at)
        return code

    def consume_handoff_code(self, code: str) -> Optional[Dict[str, Any]]:
        if not code:
            return None
        with self._lock:
            entry = self._handoff_codes.pop(code, None)
        if entry is None:
            return None
        payload, expires_at = entry
        if time.monotonic() > expires_at:
            return None
        return payload

    def activate_enterprise(
        self,
        license_file: str,
        *,
        public_key_hex: Optional[str] = None,
        admin_email: Optional[str] = None,
        admin_password: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Verify license, mount Enterprise FastAPI app on shared StudioEngine, and hot-swap ASGI target."""
        comps = load_enterprise_components()
        if comps is None:
            raise RuntimeError(
                "Enterprise Runtime chưa được cài đặt trên máy này. "
                "Vui lòng cài gói Cython .whl hoặc chạy Docker Enterprise."
            )
        factory, EnterpriseAPIGateway = comps

        eff_pub = get_effective_public_key_hex(public_key_hex or self.public_key_hex)
        cfg = self.engine.config

        with self._lock:
            if self._ent_gateway is None:
                self._ent_gateway = EnterpriseAPIGateway(
                    auth_dir=str(cfg.auth_dir),
                    audit_dir=str(cfg.audit_dir),
                    saas_dir=str(cfg.saas_dir),
                    admin_password=admin_password if (admin_password and not admin_email) else None,
                )
            gw = self._ent_gateway

            strict_crl_env = os.environ.get("EVONET_STRICT_CRL", "false").lower() in ("1", "true", "yes")
            enforce_clock_env = os.environ.get("EVONET_ENFORCE_MONOTONIC_CLOCK", "true").lower() in ("1", "true", "yes")
            crl_sync_interval = int(os.environ.get("EVONET_CRL_SYNC_INTERVAL_SEC", "21600"))
            resolved_crl = os.environ.get("EVONET_CRL_URL", "").strip() or (
                "" if self.offline_mode else f"{cfg.portal_url}/api/licenses/crl"
            )

            portal_post_adapter = None
            portal_get_adapter = None
            if self.portal_http_request is not None:
                def _post_adapter(url: str, json: Dict[str, Any], timeout: float = 10.0):
                    return self.portal_http_request("POST", url, json=json, headers={"Content-Type": "application/json"}, timeout=timeout)

                def _get_adapter(url: str, headers: Optional[Dict[str, str]] = None, timeout: float = 10.0):
                    return self.portal_http_request("GET", url, json=None, headers=headers or {}, timeout=timeout)

                portal_post_adapter = _post_adapter
                portal_get_adapter = _get_adapter

            ent_app = factory(
                license_file=license_file,
                enforce_license=True,
                ent_gateway=gw,
                public_key_hex=eff_pub,
                verify_only_license=True,
                allow_legacy_license=False,
                tenants_dir=cfg.data_dir / "tenants",
                portal_url=cfg.portal_url,
                crl_url=resolved_crl,
                strict_crl=strict_crl_env,
                crl_sync_interval_sec=0 if self.offline_mode else crl_sync_interval,
                portal_http_post=portal_post_adapter,
                portal_http_get=portal_get_adapter,
                enforce_monotonic_clock=enforce_clock_env,
                require_explicit_license_key=True,
                shared_engine=self.engine,
                bootstrap_admin_email=admin_email,
                bootstrap_admin_password=admin_password,
                allow_oss_fallback=True,
                on_switch_to_oss=self.switch_to_oss,
                handoff_resolver=self.consume_handoff_code,
            )

            # Issue immediate SSO session token when activated interactively from Studio modal
            sso_payload: Optional[Dict[str, Any]] = None
            if admin_email and admin_password:
                try:
                    sso_payload = gw.login(admin_email.strip().lower(), admin_password, client_ip="local")
                except Exception:
                    sso_payload = None
            if sso_payload is None and getattr(gw, "generated_bootstrap_password", None):
                try:
                    sso_payload = gw.login("admin@enterprise.com", gw.generated_bootstrap_password, client_ip="local")
                    sso_payload["generated_password_notice"] = True
                except Exception:
                    sso_payload = None

            if self._ent_app is not None and self._ent_app is not ent_app:
                self._teardown_ent_app(self._ent_app)

            self._ent_app = ent_app
            self._current_app = ent_app
            self._edition = "Enterprise"
            return {"edition": "Enterprise", "sso": sso_payload}

    @staticmethod
    def _teardown_ent_app(ent_app: FastAPI) -> None:
        """Stop background Enterprise watchers (e.g. CRL sync thread) and close tenant RAG handles cleanly."""
        callbacks = getattr(ent_app.state, "shutdown_callbacks", None) or []
        for cb in callbacks:
            try:
                cb()
            except Exception:
                pass
        try:
            ent_app.state.tenant_manager.close_all()
        except Exception:
            pass

    def switch_to_oss(self) -> None:
        """Gracefully switch active ASGI application back to Open-Source while preserving all Studio data."""
        with self._lock:
            if self._ent_app is not None:
                self._teardown_ent_app(self._ent_app)
                self._ent_app = None
            self._current_app = self._oss_app
            self._edition = "Open-Source"

    def close(self) -> None:
        with self._lock:
            if self._ent_app is not None:
                self._teardown_ent_app(self._ent_app)
                self._ent_app = None
        try:
            self.engine.close()
        except Exception:
            pass

    async def __call__(self, scope: Dict[str, Any], receive: Callable[..., Any], send: Callable[..., Any]) -> None:
        target = self.current_app
        if scope.get("type") == "lifespan":
            closed = False
            shutdown_seen = False

            async def _wrapped_receive() -> Dict[str, Any]:
                nonlocal shutdown_seen
                msg = await receive()
                if msg.get("type") == "lifespan.shutdown":
                    shutdown_seen = True
                return msg

            async def _wrapped_send(message: Dict[str, Any]) -> None:
                nonlocal closed
                if message.get("type") in ("lifespan.shutdown.complete", "lifespan.shutdown.failed") and not closed:
                    closed = True
                    self.close()
                await send(message)

            try:
                await target(scope, _wrapped_receive, _wrapped_send)
            finally:
                if shutdown_seen and not closed:
                    closed = True
                    self.close()
            return
        await target(scope, receive, send)


def create_app(
    offline_mode: bool = False,
    auth_tuple: Optional[Tuple[str, str]] = None,
    config: Optional[StudioConfig] = None,
    oss_only: bool = False,
    public_key_hex: Optional[str] = None,
    portal_http_request: Optional[Callable[..., Any]] = None,
) -> StudioRuntimeSwitcher:
    """Create the unified EvoNet-Studio ASGI application (Open-Source with 1-Click Enterprise Hot-Upgrade)."""
    effective_auth = auth_tuple if auth_tuple is not None else _parse_auth_spec(os.environ.get("EVONET_AUTH"))
    env_oss_only = os.environ.get("EVONET_OSS_ONLY", "").strip().lower() in ("1", "true", "yes")
    effective_oss_only = bool(oss_only or env_oss_only or effective_auth is not None)

    studio_cfg = config or get_default_config(offline_mode=offline_mode)
    studio_engine = StudioEngine(config=studio_cfg, offline_mode=offline_mode)
    switcher = StudioRuntimeSwitcher(
        engine=studio_engine,
        offline_mode=offline_mode,
        auth_tuple=effective_auth,
        public_key_hex=public_key_hex,
        portal_http_request=portal_http_request,
    )

    # Auto-boot into Enterprise when Enterprise Runtime is installed AND a valid Schnorr license.key exists
    if not effective_oss_only and detect_enterprise_runtime()["installed"]:
        lic_path = find_existing_license_file(studio_cfg.base_dir, studio_cfg.data_dir)
        if lic_path is not None:
            try:
                raw_lic = lic_path.read_text(encoding="utf-8")
                ok, _info = verify_license_envelope_oss(
                    raw_lic,
                    public_key_hex=switcher.public_key_hex,
                    expected_mac=get_machine_mac(),
                )
                if ok:
                    switcher.activate_enterprise(license_file=str(lic_path), public_key_hex=switcher.public_key_hex)
            except Exception as exc:
                print(f"[!] Không thể tự động kích hoạt bản quyền tại {lic_path}: {exc}. Khởi động ở chế độ Open-Source.")

    return switcher


def main() -> None:
    default_host = os.environ.get("EVONET_HOST", "0.0.0.0").strip() or "0.0.0.0"
    default_port = int(os.environ.get("EVONET_PORT", "7860"))
    default_auth = os.environ.get("EVONET_AUTH", "").strip() or None
    default_offline = os.environ.get("EVONET_OFFLINE", "").strip().lower() in ("1", "true", "yes")
    default_oss_only = os.environ.get("EVONET_OSS_ONLY", "").strip().lower() in ("1", "true", "yes")
    default_low_mem = os.environ.get("EVONET_LOW_MEMORY", "").strip().lower() in ("1", "true", "yes")

    parser = argparse.ArgumentParser(
        description="Launch EvoNet-Studio Pro v2 (Pure Native vietnamese-ai v31.3.0)"
    )
    parser.add_argument("--host", type=str, default=default_host, help="Host interface to bind")
    parser.add_argument("--port", type=int, default=default_port, help="Port to run the Studio WebUI on")
    parser.add_argument(
        "--auth",
        type=str,
        default=default_auth,
        help="Enable HTTP Basic Authentication (or set EVONET_AUTH). Format: 'username:password'",
    )
    parser.add_argument(
        "--offline",
        action="store_true",
        default=default_offline,
        help="Run in strict offline/air-gapped mode (no external HF Hub downloads)",
    )
    parser.add_argument(
        "--oss-only",
        action="store_true",
        default=default_oss_only,
        help="Force Open-Source mode even if an Enterprise license.key is present",
    )
    parser.add_argument(
        "--low-memory",
        action="store_true",
        default=default_low_mem,
        help="Enable Low-Memory Mode (clamps background concurrency & cache footprint for 4-8GB RAM machines)",
    )
    parser.add_argument(
        "--doctor",
        action="store_true",
        help="Run 8-point self-diagnostic readiness check (hardware, Python, Vault, SQLite, Ollama, Portal) and exit",
    )
    parser.add_argument(
        "--doctor-json",
        action="store_true",
        help="Run self-diagnostic doctor and output machine-readable JSON",
    )
    args = parser.parse_args()

    if args.doctor or args.doctor_json:
        import json as _json
        import sys as _sys
        from evonet_studio.services.monitor_service import MonitorService

        if hasattr(_sys.stdout, "reconfigure"):
            try:
                _sys.stdout.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass
        cfg = StudioConfig(offline_mode=args.offline, low_memory_mode=args.low_memory)
        report = MonitorService(cfg).run_doctor(check_network=not args.offline)
        if args.doctor_json:
            print(_json.dumps(report, ensure_ascii=False, indent=2))
        else:
            icons = {"ok": "[OK]", "warn": "[WARN]", "error": "[ERR]"}
            print("=== EvoNet-Studio Self-Diagnostic Doctor ===")
            print(
                f"Tong quan: {report['overall_status'].upper()} "
                f"(OK={report['passed_count']}, WARN={report['warn_count']}, ERR={report['error_count']})"
            )
            print(f"Phan cung: {report['hardware_profile']['label']}")
            print("")
            for chk in report["checks"]:
                tag = icons.get(chk["status"], "[?]")
                print(f"  {tag:6s} {chk['name']}: {chk['detail']}")
                if chk.get("fix_hint"):
                    print(f"         -> Goi y: {chk['fix_hint']}")
        raise SystemExit(1 if report["overall_status"] == "error" else 0)

    if args.low_memory:
        os.environ["EVONET_LOW_MEMORY"] = "true"

    try:
        auth_tuple = _parse_auth_spec(args.auth)
    except ValueError:
        print("[!] Lỗi tham số --auth / EVONET_AUTH. Vui lòng truyền theo định dạng 'username:password'.")
        raise SystemExit(2)

    if auth_tuple:
        print(f"[*] Chế độ bảo mật Basic Auth đã bật cho tài khoản: {auth_tuple[0]}")

    app = create_app(offline_mode=args.offline, auth_tuple=auth_tuple, oss_only=args.oss_only)
    print(f"[*] Khởi động EvoNet-Studio Pro v2 ({app.edition} • Pure Native vietnamese-ai v31.3.0) tại http://{args.host}:{args.port}")
    if args.host in ("0.0.0.0", "::", ""):
        from evonet_studio.core.edition import detect_lan_ipv4

        lan_ip = detect_lan_ipv4()
        print(f"    • Máy hiện tại      : http://localhost:{args.port}")
        if lan_ip:
            print(f"    • Mạng nội bộ (LAN) : http://{lan_ip}:{args.port}")
    uvicorn.run(app, host=args.host, port=args.port, reload=False)


if __name__ == "__main__":
    main()
