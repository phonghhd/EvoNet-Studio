"""In-Studio Account, 14-Day Trial, License Activation & Cython Runtime Installer routes."""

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
from evonet_studio.core.edition import (
    DEFAULT_ENTERPRISE_DOCKER_IMAGE,
    detect_enterprise_runtime,
    find_existing_license_file,
    get_effective_public_key_hex,
    get_machine_mac,
    get_platform_wheel_tags,
    get_writable_license_path,
    install_enterprise_wheel_from_portal,
    verify_license_envelope_oss,
)


def build_account_router(rctx: StudioRouteContext) -> APIRouter:
    """Build and wire the `account` APIRouter."""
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
    # 8. In-Studio Account, 14-Day Trial, License Activation & Cython Runtime Installer
    # ------------------------------------------------------------------
    def _effective_pub_key() -> str:
        return get_effective_public_key_hex(public_key_hex)

    def _portal_request(
        method: str,
        endpoint_path: str,
        *,
        json_body: Optional[Dict[str, Any]] = None,
        bearer_token: Optional[str] = None,
        timeout: float = 20.0,
    ) -> Any:
        target_url = f"{studio_engine.config.portal_url}{endpoint_path}"
        hdrs: Dict[str, str] = {}
        if json_body is not None:
            hdrs["Content-Type"] = "application/json"
        if bearer_token:
            hdrs["Authorization"] = f"Bearer {bearer_token}"
        if portal_http_request is not None:
            return portal_http_request(method, target_url, json=json_body, headers=hdrs, timeout=timeout)
        import httpx

        return httpx.request(method, target_url, json=json_body, headers=hdrs, timeout=timeout)

    def _save_and_maybe_upgrade(
        license_text: str,
        *,
        admin_email: str = "",
        admin_password: str = "",
    ) -> Dict[str, Any]:
        mac = get_machine_mac()
        pub_key = _effective_pub_key()
        ok, lic_info = verify_license_envelope_oss(license_text, public_key_hex=pub_key, expected_mac=mac)
        if not ok:
            raise HTTPException(status_code=400, detail=f"Từ chối chứng thư bản quyền: {lic_info}")

        target_path = get_writable_license_path(studio_engine.config.base_dir, studio_engine.config.data_dir)
        target_path.parent.mkdir(parents=True, exist_ok=True)
        tmp_path = target_path.with_suffix(".key.tmp")
        tmp_path.write_text(license_text.strip(), encoding="utf-8")
        tmp_path.replace(target_path)

        rt = detect_enterprise_runtime()
        if rt["installed"] and runtime_controller is not None:
            upgrade_res = runtime_controller.activate_enterprise(
                license_file=str(target_path),
                public_key_hex=pub_key,
                admin_email=admin_email.strip().lower() or None,
                admin_password=admin_password or None,
            )
            return {
                "status": "upgraded",
                "edition": "Enterprise",
                "license_file": str(target_path),
                "license": lic_info,
                "runtime": rt,
                "sso": upgrade_res.get("sso"),
            }

        return {
            "status": "license_saved_runtime_required" if not rt["installed"] else "license_saved",
            "edition": edition,
            "license_file": str(target_path),
            "license": lic_info,
            "runtime": rt,
            "docker_image": DEFAULT_ENTERPRISE_DOCKER_IMAGE,
            "platform": get_platform_wheel_tags(),
        }

    @router.get("/api/account/status")
    def api_account_status() -> Dict[str, Any]:
        mac = get_machine_mac()
        pub_key = _effective_pub_key()
        rt = detect_enterprise_runtime()
        lic_path = find_existing_license_file(studio_engine.config.base_dir, studio_engine.config.data_dir)
        lic_ok = False
        lic_info: Any = None
        if lic_path is not None:
            try:
                lic_ok, lic_info = verify_license_envelope_oss(
                    lic_path.read_text(encoding="utf-8"),
                    public_key_hex=pub_key,
                    expected_mac=mac,
                )
            except Exception as exc:
                lic_ok, lic_info = False, str(exc)
        # Issue a short-lived CSRF callback state token for Studio -> Portal -> Studio handoff
        cb_state = secrets.token_urlsafe(24)
        now_m = time.monotonic()
        app.state._portal_cb_states = {
            k: exp for k, exp in app.state._portal_cb_states.items() if exp > now_m
        }
        if len(app.state._portal_cb_states) > 200:
            app.state._portal_cb_states.clear()
        app.state._portal_cb_states[cb_state] = now_m + 900.0
        return {
            "edition": edition,
            "machine_mac": mac,
            "portal_url": studio_engine.config.portal_url,
            "account_url": f"{studio_engine.config.portal_url}/account?mac={mac}",
            "upgrade_url": f"{studio_engine.config.portal_url}/?mac={mac}#checkout",
            "callback_state": cb_state,
            "docker_image": DEFAULT_ENTERPRISE_DOCKER_IMAGE,
            "platform": get_platform_wheel_tags(),
            "runtime": rt,
            "license_file": str(lic_path) if lic_path else None,
            "license_valid": bool(lic_ok),
            "license": lic_info if lic_ok else None,
            "license_error": None if lic_ok else (str(lic_info) if lic_info else None),
            "can_hot_upgrade": bool(runtime_controller is not None),
        }

    @router.post("/api/account/portal-login")
    def api_account_portal_login(req: AccountPortalLoginReq) -> Dict[str, Any]:
        try:
            resp = _portal_request(
                "POST",
                "/api/customer/login",
                json_body={"email": req.email.strip().lower(), "password": req.password},
            )
        except Exception as exc:
            raise HTTPException(status_code=502, detail=f"Không thể kết nối EvoNet Portal: {exc}")
        data = resp.json() if hasattr(resp, "json") else {}
        if getattr(resp, "status_code", 500) != 200:
            raise HTTPException(
                status_code=getattr(resp, "status_code", 401),
                detail=data.get("error") or "Đăng nhập tài khoản Portal thất bại.",
            )
        token = str(data.get("token") or "")
        mac = get_machine_mac()
        try:
            me_resp = _portal_request("GET", f"/api/customer/me?mac={mac}", bearer_token=token)
            me_data = me_resp.json() if getattr(me_resp, "status_code", 500) == 200 else {}
        except Exception:
            me_data = {}
        return {
            "token": token,
            "customer": me_data.get("customer") or data.get("customer"),
            "active_tier": me_data.get("active_tier", "Free (Open-Source)"),
            "has_active_license": bool(me_data.get("has_active_license")),
            "trial_eligibility": me_data.get("trial_eligibility"),
            "licenses": me_data.get("licenses", []),
            "orders": me_data.get("orders", []),
            "docker_image": me_data.get("docker_image", DEFAULT_ENTERPRISE_DOCKER_IMAGE),
        }

    @router.post("/api/account/portal-register")
    def api_account_portal_register(req: AccountPortalRegisterReq) -> Dict[str, Any]:
        payload: Dict[str, Any] = {
            "email": req.email.strip().lower(),
            "password": req.password,
            "company_name": req.company_name.strip() or req.email.strip().split("@")[0],
        }
        if req.order_code and req.order_code.strip():
            payload["order_code"] = req.order_code.strip().upper()
        try:
            resp = _portal_request("POST", "/api/customer/register", json_body=payload)
        except Exception as exc:
            raise HTTPException(status_code=502, detail=f"Không thể kết nối EvoNet Portal: {exc}")
        data = resp.json() if hasattr(resp, "json") else {}
        if getattr(resp, "status_code", 500) not in (200, 201):
            raise HTTPException(
                status_code=getattr(resp, "status_code", 400),
                detail=data.get("error") or "Đăng ký tài khoản Portal thất bại.",
            )
        token = str(data.get("token") or "")
        mac = get_machine_mac()
        try:
            me_resp = _portal_request("GET", f"/api/customer/me?mac={mac}", bearer_token=token)
            me_data = me_resp.json() if getattr(me_resp, "status_code", 500) == 200 else {}
        except Exception:
            me_data = {}
        return {
            "token": token,
            "customer": me_data.get("customer") or data.get("customer"),
            "active_tier": me_data.get("active_tier", "Free (Open-Source)"),
            "has_active_license": bool(me_data.get("has_active_license")),
            "trial_eligibility": me_data.get("trial_eligibility"),
            "licenses": me_data.get("licenses", []),
            "orders": me_data.get("orders", []),
            "docker_image": me_data.get("docker_image", DEFAULT_ENTERPRISE_DOCKER_IMAGE),
        }

    @router.post("/api/account/trial")
    def api_account_claim_trial(req: AccountTrialReq) -> Dict[str, Any]:
        import socket

        mac = get_machine_mac()
        body: Dict[str, Any] = {
            "mac_address": mac,
            "device_name": (req.device_name or "").strip() or socket.gethostname(),
            "company_name": (req.company_name or "").strip(),
        }
        if not req.portal_token:
            body["email"] = req.email.strip().lower()
            body["password"] = req.password
        try:
            resp = _portal_request(
                "POST",
                "/api/customer/trial",
                json_body=body,
                bearer_token=req.portal_token.strip() or None,
            )
        except Exception as exc:
            raise HTTPException(status_code=502, detail=f"Không thể kết nối EvoNet Portal: {exc}")
        data = resp.json() if hasattr(resp, "json") else {}
        if getattr(resp, "status_code", 500) not in (200, 201):
            raise HTTPException(
                status_code=getattr(resp, "status_code", 400),
                detail=data.get("error") or "Portal từ chối cấp gói Dùng thử 14 ngày.",
            )
        lic_json = str(data.get("license_json") or "")
        admin_email = req.email.strip().lower()
        admin_pwd = (req.admin_password or req.password or "").strip()
        result = _save_and_maybe_upgrade(lic_json, admin_email=admin_email, admin_password=admin_pwd)
        result["trial"] = {
            "claim_id": data.get("claim_id"),
            "license_id": data.get("license_id"),
            "expires_at": data.get("expires_at"),
            "days_valid": data.get("days_valid", 14),
            "download_url": data.get("download_url"),
        }
        return result

    @router.post("/api/account/activate")
    def api_account_activate(req: AccountActivateReq) -> Dict[str, Any]:
        import socket

        mac = get_machine_mac()
        body: Dict[str, Any] = {
            "mac_address": mac,
            "device_name": (req.device_name or "").strip() or socket.gethostname(),
            "license_id": req.license_id or None,
        }
        if not req.portal_token:
            body["email"] = req.email.strip().lower()
            body["password"] = req.password
        try:
            resp = _portal_request(
                "POST",
                "/api/customer/activate",
                json_body=body,
                bearer_token=req.portal_token.strip() or None,
            )
        except Exception as exc:
            raise HTTPException(status_code=502, detail=f"Không thể kết nối EvoNet Portal: {exc}")
        data = resp.json() if hasattr(resp, "json") else {}
        if getattr(resp, "status_code", 500) != 200:
            raise HTTPException(
                status_code=getattr(resp, "status_code", 400),
                detail=data.get("error") or "Portal từ chối kích hoạt thiết bị.",
            )
        lic_json = str(data.get("license_json") or "")
        admin_email = req.email.strip().lower()
        admin_pwd = (req.admin_password or req.password or "").strip()
        result = _save_and_maybe_upgrade(lic_json, admin_email=admin_email, admin_password=admin_pwd)
        result["device"] = {
            "device_id": data.get("device_id"),
            "device_license_id": data.get("device_license_id"),
            "active_devices": data.get("active_devices"),
            "max_devices": data.get("max_devices"),
        }
        return result

    @router.post("/api/account/upload-license")
    def api_account_upload_license(req: AccountUploadLicenseReq) -> Dict[str, Any]:
        return _save_and_maybe_upgrade(
            req.license_content,
            admin_email=req.admin_email,
            admin_password=req.admin_password,
        )

    def _verify_portal_callback_origin(request: Request, cb_state: str = "") -> Optional[str]:
        """Validate Origin/Referer & optional cb_state on /api/account/portal-callback against CSRF attacks."""
        allowed_origins = set()
        for raw_u in (
            getattr(app.state, "portal_url", "") or studio_engine.config.portal_url,
            str(request.base_url),
        ):
            p = urlparse(str(raw_u or "").strip())
            if p.scheme in ("http", "https") and p.netloc:
                allowed_origins.add(f"{p.scheme.lower()}://{p.netloc.lower()}")
        ops_m = getattr(app.state, "ops_manager", None)
        if ops_m is not None and hasattr(ops_m, "get_network_config"):
            try:
                pub = str(ops_m.get_network_config().get("public_url") or "").strip()
                if pub:
                    pp = urlparse(pub)
                    if pp.scheme in ("http", "https") and pp.netloc:
                        allowed_origins.add(f"{pp.scheme.lower()}://{pp.netloc.lower()}")
            except Exception:
                pass

        req_origin = (request.headers.get("Origin") or "").strip()
        req_referer = (request.headers.get("Referer") or "").strip()
        clean_state = (cb_state or "").strip()

        if req_origin:
            if req_origin.lower() == "null" or req_origin.lower().rstrip("/") not in allowed_origins:
                return "csrf_origin_blocked"
        elif req_referer:
            rp = urlparse(req_referer)
            ref_orig = f"{rp.scheme.lower()}://{rp.netloc.lower()}" if rp.scheme and rp.netloc else ""
            if not ref_orig or ref_orig not in allowed_origins:
                return "csrf_origin_blocked"

        if clean_state:
            exp = app.state._portal_cb_states.pop(clean_state, None)
            if exp is None or time.monotonic() > exp:
                return "csrf_state_invalid"
        elif not req_origin and not req_referer:
            return "csrf_origin_missing"
        return None

    @router.post("/api/account/portal-callback", include_in_schema=False)
    def api_account_portal_callback(
        request: Request,
        license_json: str = Form(...),
        customer_email: str = Form(""),
        cb_state: str = Form(""),
    ):
        csrf_err = _verify_portal_callback_origin(request, cb_state=cb_state)
        if csrf_err:
            return RedirectResponse(url=f"/?activate_error={csrf_err}", status_code=303)
        if portal_callback_handler is not None:
            return portal_callback_handler(license_json, customer_email)
        try:
            # Never auto-issue an unauthenticated admin handoff if Enterprise users already existed on disk!
            prior_users_exist = (studio_engine.config.auth_dir / "users.json").is_file()
            res = _save_and_maybe_upgrade(license_json, admin_email=customer_email)
            if res.get("status") == "upgraded":
                sso = res.get("sso")
                if (
                    not prior_users_exist
                    and isinstance(sso, dict)
                    and sso.get("access_token")
                    and runtime_controller is not None
                    and hasattr(runtime_controller, "create_handoff_code")
                ):
                    code = runtime_controller.create_handoff_code(sso)
                    return RedirectResponse(url=f"/?activated=enterprise&handoff={code}", status_code=303)
                email_q = f"&email={quote(customer_email.strip().lower(), safe='')}" if customer_email.strip() else ""
                return RedirectResponse(url=f"/?activated=enterprise{email_q}", status_code=303)
            return RedirectResponse(url="/?activated=license_saved", status_code=303)
        except HTTPException:
            return RedirectResponse(url="/?activate_error=invalid_license", status_code=303)

    @router.post("/api/account/install-runtime")
    def api_account_install_runtime(req: AccountInstallRuntimeReq, request: Request) -> Dict[str, Any]:
        """Download, SHA-256 verify, and install the Cython Enterprise Runtime wheel (.whl) from Portal."""
        ent_user = getattr(request.state, "user", None)
        if isinstance(ent_user, dict) and str(ent_user.get("role") or "") != "admin":
            raise HTTPException(status_code=403, detail="Admin role required for runtime installation.")
        mac = get_machine_mac()
        pub_key = _effective_pub_key()
        lic_path = find_existing_license_file(studio_engine.config.base_dir, studio_engine.config.data_dir)
        lic_text = ""
        if lic_path is not None:
            lic_text = lic_path.read_text(encoding="utf-8")
            ok, err = verify_license_envelope_oss(lic_text, public_key_hex=pub_key, expected_mac=mac)
            if not ok:
                lic_text = ""

        auth_payload: Dict[str, Any] = {}
        bearer = req.portal_token.strip() or None
        if lic_text:
            auth_payload["license_json"] = lic_text
        if not bearer and req.email.strip() and req.password:
            auth_payload["email"] = req.email.strip().lower()
            auth_payload["password"] = req.password

        if not lic_text and not bearer and not auth_payload.get("email"):
            raise HTTPException(
                status_code=400,
                detail="Vui lòng kích hoạt Dùng thử 14 ngày, đăng nhập Portal, hoặc nạp license.key hợp lệ trước khi cài Enterprise Runtime.",
            )

        def _http_post_adapter(url: str, json: Dict[str, Any], headers: Dict[str, str], timeout: float = 60.0):
            if portal_http_request is not None:
                return portal_http_request("POST", url, json=json, headers=headers, timeout=timeout)
            import httpx

            return httpx.post(url, json=json, headers=headers, timeout=timeout, follow_redirects=False)

        def _install_job(ctx):
            ctx.update(progress=10)
            res = install_enterprise_wheel_from_portal(
                portal_url=studio_engine.config.portal_url,
                auth_payload=auth_payload,
                portal_bearer_token=bearer,
                http_post=_http_post_adapter,
                log_cb=ctx.log,
            )
            ctx.update(progress=85)
            upgraded = False
            if res.get("runtime", {}).get("installed") and lic_path is not None and lic_text and runtime_controller is not None:
                ctx.log("Đang chuyển nóng Studio sang chế độ Enterprise (không cần restart)...")
                up = runtime_controller.activate_enterprise(
                    license_file=str(lic_path),
                    public_key_hex=pub_key,
                    admin_email=(req.admin_email or req.email).strip().lower() or None,
                    admin_password=(req.admin_password or req.password or "").strip() or None,
                )
                upgraded = True
                sso_info = up.get("sso")
                # Never persist/store live SSO tokens inside JobRecord or jobs_history.json!
                # Issue a 30s single-use in-memory handoff code delivered once to the SSE stream subscriber.
                if isinstance(sso_info, dict) and sso_info.get("access_token") and hasattr(runtime_controller, "create_handoff_code"):
                    app.state._install_handoff_codes[ctx.job_id] = runtime_controller.create_handoff_code(sso_info)
                ctx.log("Chuyển đổi sang EvoNet-Studio Enterprise thành công!")
            ctx.update(progress=100)
            return {**res, "upgraded": upgraded}

        owner_name = str(ent_user.get("username")) if isinstance(ent_user, dict) and ent_user.get("username") else None
        job = studio_engine.jobs.submit(
            "install_runtime",
            "Cài đặt Enterprise Runtime (Cython .whl)",
            _install_job,
            params={"platform": get_platform_wheel_tags()},
            owner=owner_name,
        )
        return job.to_dict(include_logs=True, sanitize_secrets=True)

    return router
