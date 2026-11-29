"""EvoNet-Studio Pro v2 — Pure Native Entrypoint powered by vietnamese-ai v31.3.0 (Zero-Gradio)."""

from __future__ import annotations

import argparse
from typing import Optional, Tuple

import uvicorn
from fastapi import FastAPI

from evonet_studio.api.app_factory import create_studio_app


def create_app(
    offline_mode: bool = False,
    auth_tuple: Optional[Tuple[str, str]] = None,
) -> FastAPI:
    """Create the Pure Native EvoNet-Studio FastAPI ASGI application."""
    return create_studio_app(
        offline_mode=offline_mode,
        auth_tuple=auth_tuple,
        edition="Open-Source",
    )


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Launch EvoNet-Studio Pro v2 (Pure Native vietnamese-ai v31.3.0)"
    )
    parser.add_argument("--host", type=str, default="0.0.0.0", help="Host interface to bind")
    parser.add_argument("--port", type=int, default=7860, help="Port to run the Studio WebUI on")
    parser.add_argument(
        "--auth",
        type=str,
        default=None,
        help="Enable HTTP Basic Authentication. Format: 'username:password'",
    )
    parser.add_argument(
        "--offline",
        action="store_true",
        help="Run in strict offline/air-gapped mode (no external HF Hub downloads)",
    )
    args = parser.parse_args()

    auth_tuple: Optional[Tuple[str, str]] = None
    if args.auth:
        if ":" not in args.auth:
            print("[!] Lỗi tham số --auth. Vui lòng truyền theo định dạng 'username:password'.")
            raise SystemExit(2)
        user, pwd = args.auth.split(":", 1)
        auth_tuple = (user, pwd)
        print(f"[*] Chế độ bảo mật Basic Auth đã bật cho tài khoản: {user}")

    app = create_app(offline_mode=args.offline, auth_tuple=auth_tuple)
    print(f"[*] Khởi động EvoNet-Studio Pro v2 (Pure Native vietnamese-ai v31.3.0) tại http://{args.host}:{args.port}")
    uvicorn.run(app, host=args.host, port=args.port, reload=False)


if __name__ == "__main__":
    main()
