"""EvoNet-Studio Pro v2 — Pure Native Entrypoint powered by vietnamese-ai v31.3.0 (Zero-Gradio)."""

from __future__ import annotations

import argparse
import os
from typing import Optional, Tuple

import uvicorn
from fastapi import FastAPI

from evonet_studio.api.app_factory import create_studio_app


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


def create_app(
    offline_mode: bool = False,
    auth_tuple: Optional[Tuple[str, str]] = None,
) -> FastAPI:
    """Create the Pure Native EvoNet-Studio FastAPI ASGI application."""
    effective_auth = auth_tuple if auth_tuple is not None else _parse_auth_spec(os.environ.get("EVONET_AUTH"))
    return create_studio_app(
        offline_mode=offline_mode,
        auth_tuple=effective_auth,
        edition="Open-Source",
    )


def main() -> None:
    default_host = os.environ.get("EVONET_HOST", "0.0.0.0").strip() or "0.0.0.0"
    default_port = int(os.environ.get("EVONET_PORT", "7860"))
    default_auth = os.environ.get("EVONET_AUTH", "").strip() or None
    default_offline = os.environ.get("EVONET_OFFLINE", "").strip().lower() in ("1", "true", "yes")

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
    args = parser.parse_args()

    try:
        auth_tuple = _parse_auth_spec(args.auth)
    except ValueError:
        print("[!] Lỗi tham số --auth / EVONET_AUTH. Vui lòng truyền theo định dạng 'username:password'.")
        raise SystemExit(2)

    if auth_tuple:
        print(f"[*] Chế độ bảo mật Basic Auth đã bật cho tài khoản: {auth_tuple[0]}")

    app = create_app(offline_mode=args.offline, auth_tuple=auth_tuple)
    print(f"[*] Khởi động EvoNet-Studio Pro v2 (Pure Native vietnamese-ai v31.3.0) tại http://{args.host}:{args.port}")
    uvicorn.run(app, host=args.host, port=args.port, reload=False)


if __name__ == "__main__":
    main()
