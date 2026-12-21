"""OSS-safe Edition Detection, Verify-Only Schnorr License Check & Cython Runtime Wheel Installer."""

from __future__ import annotations

import datetime
import hashlib
import importlib
import json
import os
import platform
import re
import subprocess
import sys
import tempfile
import uuid
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

from vietnamese_ai.crypto.schnorr import (
    tinh_thach_thuc_fiat_shamir,
    xac_thuc_schnorr_rfc5114,
)

from evonet_studio.core.ed25519_license import (
    VALID_BINDING_MODES,
    detect_cloud_cluster_identity,
    get_or_create_node_id,
    verify_cluster_token_binding,
    verify_ed25519_envelope_raw,
)

# Public Verify-Only Schnorr RFC5114 key of the official EvoNet-Studio Portal.
# Public keys are non-secret and cannot forge signatures; override via EVONET_LICENSE_PUBLIC_KEY.
DEFAULT_PORTAL_PUBLIC_KEY_HEX = (
    "3e3a91678272289230804cf5d981ab9fbff562efa0a0a30fdb45121d8c5427da"
    "e6a64a256acf585234c9ac062f1cb4e43449b62a61b9e2456043cbbf19227d9d"
    "b34e96f815838d97ea8ec0a6d32c5f1de2bb5c372e81e60826bd6a6b9d4fffcb"
    "10c49ad481511b9a406241ad89c0730131fd451221e7d6e47eb2ccef8bb0dadf"
    "a3b3bfab523194ebaa84231fd1200766d18bdc2a5e7f10b75379d3fe64f8710b"
    "9fce828d1e45b36471f317e0347fc558a41de11aa5d7d2b058706cc9065f734d"
    "069a7c315e55eafd81e73f9f3b0bbf74b368dc320c9d7bc522b9fd8d76b512fa"
    "e36c30f40147f80cff06b3d7799a38f03c6f6e6f398865830193adbb41a872b9"
)

# Pinned official EvoNet Portal verify-only Ed25519 key & ML-DSA-65 SHA-256 fingerprint (matches evonet-desktop).
DEFAULT_PORTAL_ED25519_PUBLIC_KEY_HEX = (
    "58df9a0444d5e696bbfa21c404af2907ca29245ba4d05c2fe3eae613f21e8fe0"
)
DEFAULT_PORTAL_MLDSA65_FP_SHA256 = "954325725e568718"

DEFAULT_ENTERPRISE_DOCKER_IMAGE = os.environ.get(
    "EVONET_ENTERPRISE_DOCKER_IMAGE",
    "ghcr.io/phonghhd/evonet-enterprise:v2",
)

DOMAIN_CHALLENGE = b"evonet-license-rfc5114-v2:"
_SAFE_WHEEL_RE = re.compile(r"^evonet_enterprise_runtime-[A-Za-z0-9._-]+\.whl$")


def get_machine_mac() -> str:
    """Return canonical XX-XX-XX-XX-XX-XX MAC matching LicenseManager & Portal."""
    mac_num = f"{uuid.getnode():012X}"
    return "-".join(mac_num[i : i + 2] for i in range(0, 12, 2))


def normalize_mac(mac: str) -> str:
    return str(mac or "").strip().upper().replace(":", "-")


def detect_lan_ipv4() -> Optional[str]:
    """Detect primary non-loopback LAN IPv4 address without sending external packets."""
    import ipaddress
    import socket

    candidates: List[str] = []
    for probe_ip in ("10.255.255.255", "192.168.1.1", "8.8.8.8"):
        sock = None
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            sock.settimeout(0.2)
            sock.connect((probe_ip, 80))
            ip_str = sock.getsockname()[0]
            if ip_str:
                candidates.append(ip_str)
        except OSError:
            pass
        finally:
            if sock is not None:
                try:
                    sock.close()
                except OSError:
                    pass

    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            ip_str = str(info[4][0])
            if ip_str:
                candidates.append(ip_str)
    except OSError:
        pass

    valid_non_loopback: List[str] = []
    for raw in candidates:
        try:
            addr = ipaddress.IPv4Address(raw)
        except ValueError:
            continue
        if addr.is_loopback or addr.is_unspecified or addr.is_link_local or addr.is_multicast:
            continue
        if addr.is_private:
            return str(addr)
        valid_non_loopback.append(str(addr))
    return valid_non_loopback[0] if valid_non_loopback else None


def normalize_public_studio_url(raw_url: str) -> str:
    """Validate and normalize an optional public Studio URL (http/https origin or base path)."""
    from urllib.parse import urlparse

    cleaned = str(raw_url or "").strip().rstrip("/")
    if not cleaned:
        return ""
    if any(ch in cleaned for ch in ("\r", "\n", "\x00", " ", "\t")):
        raise ValueError("URL không được chứa khoảng trắng hoặc ký tự điều khiển.")
    parsed = urlparse(cleaned)
    if parsed.scheme not in ("http", "https") or not parsed.netloc or not parsed.hostname:
        raise ValueError("URL phải bắt đầu bằng http:// hoặc https:// kèm tên miền/IP hợp lệ (VD: https://ai.company.vn).")
    path_clean = (parsed.path or "").rstrip("/")
    return f"{parsed.scheme}://{parsed.netloc}{path_clean}"


def resolve_studio_access_urls(
    request_url: Optional[str] = None,
    *,
    public_url: str = "",
    default_port: Optional[int] = None,
) -> Dict[str, Any]:
    """
    Resolve LAN URL, configured Public URL, and effective shareable Studio URL so Admin
    on `localhost` never copies broken `http://localhost:...` links for other machines.
    """
    from urllib.parse import urlparse

    port = default_port
    req_origin = ""
    req_host = ""
    if request_url:
        try:
            rp = urlparse(str(request_url))
            if rp.scheme in ("http", "https") and rp.netloc:
                req_origin = f"{rp.scheme}://{rp.netloc}"
                req_host = (rp.hostname or "").lower()
                if port is None:
                    port = rp.port or (443 if rp.scheme == "https" else 80)
        except Exception:
            pass
    if port is None:
        try:
            port = int(os.environ.get("EVONET_PORT", "7860"))
        except ValueError:
            port = 7860

    lan_ip = detect_lan_ipv4()
    lan_url = f"http://{lan_ip}:{port}" if lan_ip else ""

    saved_pub = ""
    env_pub = ""
    if public_url and str(public_url).strip():
        try:
            saved_pub = normalize_public_studio_url(public_url)
        except ValueError:
            saved_pub = ""
    raw_env_pub = os.environ.get("EVONET_PUBLIC_URL", "").strip()
    if raw_env_pub:
        try:
            env_pub = normalize_public_studio_url(raw_env_pub)
        except ValueError:
            env_pub = ""

    effective_pub = saved_pub or env_pub
    loopback_hosts = {"localhost", "127.0.0.1", "::1", "0.0.0.0", "testserver"}
    if effective_pub:
        share_url = effective_pub
        source = "public_url"
    elif req_origin and req_host and req_host not in loopback_hosts:
        share_url = req_origin
        source = "request_origin"
    elif lan_url:
        share_url = lan_url
        source = "lan_ip"
    else:
        share_url = req_origin or f"http://localhost:{port}"
        source = "localhost"

    return {
        "lan_ip": lan_ip,
        "lan_url": lan_url,
        "public_url": effective_pub,
        "saved_public_url": saved_pub,
        "public_url_from_env": bool(env_pub and not saved_pub),
        "effective_share_url": share_url,
        "share_url_source": source,
        "is_localhost_only": source == "localhost",
        "port": port,
    }


def get_effective_public_key_hex(explicit_pub_key: Optional[str] = None) -> str:
    """Return Verify-Only Schnorr public key (explicit arg -> ENV -> pinned Portal default)."""
    candidate = (explicit_pub_key or os.environ.get("EVONET_LICENSE_PUBLIC_KEY", "")).strip()
    return (candidate or DEFAULT_PORTAL_PUBLIC_KEY_HEX).lower()


def parse_utc_iso(iso_str: str) -> datetime.datetime:
    cleaned = str(iso_str or "").strip()
    if cleaned.endswith("Z"):
        cleaned = cleaned[:-1] + "+00:00"
    dt = datetime.datetime.fromisoformat(cleaned)
    if dt.tzinfo is None:
        return dt.replace(tzinfo=datetime.timezone.utc)
    return dt.astimezone(datetime.timezone.utc)


def _canonical_payload(data: Dict[str, Any]) -> bytes:
    return json.dumps(data, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def verify_license_envelope_oss(
    raw_text: str,
    public_key_hex: Optional[str] = None,
    expected_mac: Optional[str] = None,
    ed25519_public_key_hex: Optional[str] = None,
    pqc_mldsa65_public_key_b64: Optional[str] = None,
    expected_node_id: Optional[str] = None,
    expected_cluster_token: Optional[str] = None,
) -> Tuple[bool, Any]:
    """Cryptographically verify a PQC Hybrid v4, Ed25519 v3, or Schnorr RFC5114 v2 license.key (Verify-Only, OSS-safe)."""
    cleaned = (raw_text or "").strip()
    if not cleaned:
        return False, "License content is empty."
    try:
        envelope = json.loads(cleaned)
    except Exception as exc:
        return False, f"Invalid license JSON: {exc}"

    if not isinstance(envelope, dict) or envelope.get("scheme") not in ("schnorr-rfc5114", "ed25519-v3", "pqc-hybrid-v4"):
        return False, "Unsupported license format (expected PQC Hybrid v4, Ed25519 v3, or Schnorr RFC5114 JSON)."

    if str(envelope.get("envelope_type") or "").strip().lower() == "crl":
        return False, "Invalid License Key: CRL revocation documents cannot be used as Enterprise licenses."

    payload = envelope.get("payload")
    sig = envelope.get("signature")
    if not isinstance(payload, dict) or not isinstance(sig, dict):
        return False, "Malformed license envelope."

    tier_norm = str(payload.get("tier") or "").strip().upper()
    feats = payload.get("features")
    if (
        tier_norm == "CRL"
        or (isinstance(feats, list) and any(str(f or "").strip().lower() == "crl" for f in feats))
        or "revoked_license_ids" in payload
    ):
        return False, "Invalid License Key: CRL revocation documents cannot be used as Enterprise licenses."

    scheme = str(envelope.get("scheme"))
    if scheme == "pqc-hybrid-v4":
        from evonet_studio.core.pqc_hybrid import verify_pqc_hybrid_envelope

        ed_pub = (
            ed25519_public_key_hex
            or os.environ.get("EVONET_ED25519_PUBLIC_KEY", "").strip()
            or (public_key_hex if (public_key_hex and len(public_key_hex.strip()) == 64) else "")
        )
        ml_pub = (pqc_mldsa65_public_key_b64 or os.environ.get("EVONET_PQC_MLDSA65_PUBLIC_KEY", "")).strip()
        ok_pqc, pqc_res = verify_pqc_hybrid_envelope(
            envelope,
            expected_ed25519_pub_hex=ed_pub,
            expected_mldsa65_pub_b64=ml_pub,
            expected_envelope_type="license",
        )
        if not ok_pqc:
            return False, pqc_res
    elif scheme == "ed25519-v3":
        ed_pub = (
            ed25519_public_key_hex
            or os.environ.get("EVONET_ED25519_PUBLIC_KEY", "").strip()
            or (public_key_hex if (public_key_hex and len(public_key_hex.strip()) == 64) else "")
        )
        ok_ed, ed_res = verify_ed25519_envelope_raw(envelope, expected_public_key_hex=ed_pub, expect_crl=False)
        if not ok_ed:
            return False, ed_res
    else:
        expected_pub = get_effective_public_key_hex(public_key_hex)
        r_hex = str(sig.get("r", ""))
        s_hex = str(sig.get("s", ""))
        y_hex = str(sig.get("y", ""))
        if not r_hex or not s_hex or not y_hex:
            return False, "Missing Schnorr signature fields."
        if y_hex.lower() != expected_pub.lower():
            return False, "Invalid License Signature: Public key mismatch."

        challenge = tinh_thach_thuc_fiat_shamir(
            r_hex,
            y_hex,
            _canonical_payload(payload),
            tien_to_mien=DOMAIN_CHALLENGE,
        )
        try:
            ok = xac_thuc_schnorr_rfc5114(int(r_hex, 16), int(s_hex, 16), int(y_hex, 16), challenge)
        except ValueError:
            return False, "Invalid License Signature: Malformed hexadecimal values."
        if not ok:
            return False, "Invalid License Signature: Schnorr verification failed (tampered payload)."

    expiry_str = payload.get("expiry_date")
    if not expiry_str:
        return False, "Invalid License Key: Missing expiry_date."
    try:
        exp_dt = parse_utc_iso(str(expiry_str))
    except ValueError as exc:
        return False, f"Invalid expiry_date: {exc}"

    now_utc = datetime.datetime.now(datetime.timezone.utc)
    if now_utc > exp_dt:
        return False, f"License expired on {exp_dt.strftime('%Y-%m-%d')}."

    binding_mode = str(payload.get("binding_mode") or "mac").strip().lower()
    if binding_mode not in VALID_BINDING_MODES:
        return False, f"Unsupported license binding_mode '{binding_mode}'."
    if binding_mode == "org_floating":
        if not str(payload.get("company_name") or "").strip():
            return False, "org_floating license requires a non-empty company_name."
    elif binding_mode == "cluster_token":
        tok_ok, tok_err = verify_cluster_token_binding(
            str(payload.get("cluster_token_sha256") or ""),
            current_token=expected_cluster_token,
        )
        if not tok_ok:
            return False, tok_err
    elif binding_mode == "node_id":
        bound_node = str(payload.get("node_id") or "").strip()
        cur_node = (expected_node_id or get_or_create_node_id()).strip()
        if bound_node.upper() != "ANY" and bound_node != cur_node:
            return False, f"Node ID mismatch: license is bound to {bound_node}, this node is {cur_node}."
    else:
        current_mac = normalize_mac(expected_mac or get_machine_mac())
        bound_mac = normalize_mac(str(payload.get("mac_address", "")))
        if bound_mac != current_mac and bound_mac != "ANY":
            return False, f"Hardware Lock mismatch: license is bound to {bound_mac}, this machine is {current_mac}."

    days_left = max(0, int((exp_dt - now_utc).total_seconds() // 86400) + 1)
    tier = str(payload.get("tier", "Enterprise"))
    result = dict(payload)
    result["signature_scheme"] = scheme
    result["binding_mode"] = binding_mode
    result["verify_only_mode"] = True
    result["is_trial"] = "trial" in tier.lower()
    result["days_remaining"] = days_left
    return True, result


def find_existing_license_file(
    base_dir: Path,
    data_dir: Path,
    explicit_path: Optional[str] = None,
) -> Optional[Path]:
    """Locate an existing license.key across ENV, data/license.key, ./license.key, ./license/license.key."""
    candidates: List[Path] = []
    env_path = (explicit_path or os.environ.get("EVONET_LICENSE_FILE", "")).strip()
    if env_path:
        p = Path(env_path)
        candidates.append(p if p.is_absolute() else (base_dir / p))
    candidates.extend(
        [
            data_dir / "license.key",
            base_dir / "license.key",
            base_dir / "license" / "license.key",
        ]
    )
    for cand in candidates:
        try:
            if cand.exists() and cand.is_file() and cand.stat().st_size > 0:
                return cand.resolve()
        except OSError:
            continue
    return None


def get_writable_license_path(base_dir: Path, data_dir: Path, explicit_path: Optional[str] = None) -> Path:
    env_path = (explicit_path or os.environ.get("EVONET_LICENSE_FILE", "")).strip()
    if env_path:
        p = Path(env_path)
        return (p if p.is_absolute() else (base_dir / p)).resolve()
    return (data_dir / "license.key").resolve()


def detect_enterprise_runtime() -> Dict[str, Any]:
    """Detect whether Enterprise runtime is available via compiled Cython wheel or local modules."""
    importlib.invalidate_caches()
    try:
        mod = importlib.import_module("evonet_enterprise_runtime")
        if hasattr(mod, "create_enterprise_app"):
            return {
                "installed": True,
                "source": "wheel",
                "version": getattr(mod, "__version__", "2.0.0"),
            }
    except Exception:
        pass

    try:
        ent_mod = importlib.import_module("app_enterprise")
        importlib.import_module("evonet_studio.enterprise.license_manager")
        importlib.import_module("evonet_studio.enterprise.api_gateway")
        if hasattr(ent_mod, "create_enterprise_app"):
            return {
                "installed": True,
                "source": "local",
                "version": "2.0.0-local",
            }
    except Exception:
        pass

    return {"installed": False, "source": "none", "version": None}


def load_enterprise_components() -> Optional[Tuple[Callable[..., Any], Any]]:
    """Return `(create_enterprise_app, EnterpriseAPIGateway)` from Cython wheel or local modules."""
    importlib.invalidate_caches()
    try:
        mod = importlib.import_module("evonet_enterprise_runtime")
        factory = getattr(mod, "create_enterprise_app", None)
        gw_cls = getattr(mod, "EnterpriseAPIGateway", None)
        if callable(factory) and gw_cls is not None:
            return (factory, gw_cls)
    except Exception:
        pass

    try:
        ent_mod = importlib.import_module("app_enterprise")
        gw_mod = importlib.import_module("evonet_studio.enterprise.api_gateway")
        factory = getattr(ent_mod, "create_enterprise_app", None)
        gw_cls = getattr(gw_mod, "EnterpriseAPIGateway", None)
        if callable(factory) and gw_cls is not None:
            return (factory, gw_cls)
    except Exception:
        pass

    return None


def load_enterprise_app_factory() -> Optional[Callable[..., Any]]:
    """Return `create_enterprise_app` callable from Cython wheel or local `app_enterprise`."""
    comps = load_enterprise_components()
    return comps[0] if comps is not None else None


def get_platform_wheel_tags() -> Dict[str, str]:
    """Return normalized OS / CPU arch / CPython tag for matching Cython runtime wheels."""
    sys_name = platform.system().lower()
    if sys_name.startswith("linux"):
        os_tag = "linux"
    elif sys_name == "darwin":
        os_tag = "darwin"
    elif sys_name.startswith("win"):
        os_tag = "windows"
    else:
        os_tag = sys_name

    machine = platform.machine().lower()
    if machine in ("x86_64", "amd64"):
        arch_tag = "x86_64"
    elif machine in ("aarch64", "arm64"):
        arch_tag = "arm64"
    else:
        arch_tag = machine

    py_tag = f"cp{sys.version_info.major}{sys.version_info.minor}"
    return {
        "os": os_tag,
        "arch": arch_tag,
        "python_tag": py_tag,
        "python_version": platform.python_version(),
    }


def select_matching_wheel(
    wheels: List[Dict[str, Any]],
    platform_tags: Optional[Dict[str, str]] = None,
) -> Optional[Dict[str, Any]]:
    """Select the best matching wheel entry from Portal runtime manifest."""
    tags = platform_tags or get_platform_wheel_tags()
    want_os = tags["os"]
    want_arch = tags["arch"]
    want_py = tags["python_tag"]

    # 1. Exact OS + Arch + CPython ABI match (Cython compiled binary)
    for w in wheels:
        if (
            str(w.get("os", "")).lower() == want_os
            and str(w.get("arch", "")).lower() == want_arch
            and str(w.get("python_tag", "")).lower() == want_py
        ):
            return w

    # 2. Pure py3/any fallback if published
    for w in wheels:
        w_os = str(w.get("os", "")).lower()
        w_py = str(w.get("python_tag", "")).lower()
        if w_os in (want_os, "any") and w_py in (want_py, "py3", "cp3"):
            return w
    return None


def install_enterprise_wheel_from_portal(
    portal_url: str,
    auth_payload: Dict[str, Any],
    *,
    portal_bearer_token: Optional[str] = None,
    http_post: Optional[Callable[..., Any]] = None,
    pip_runner: Optional[Callable[[List[str]], subprocess.CompletedProcess]] = None,
    log_cb: Optional[Callable[[str], None]] = None,
    require_pqc_manifest: Optional[bool] = None,
    expected_ed25519_pub_hex: Optional[str] = None,
    expected_mldsa65_pub_b64: Optional[str] = None,
    expected_mldsa65_fp_sha256: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Download, PQC-manifest + SHA-256 verify, and install the matching Cython Enterprise Runtime wheel from Portal.

    Security invariants:
    - Strictly pins all HTTP calls to `portal_url` (never follows redirects that leak auth tokens).
    - Fail-closed PQC (`Ed25519 + ML-DSA-65`) manifest verification against pinned Portal public keys.
    - Strictly validates wheel filename via `_SAFE_WHEEL_RE`.
    - Strictly verifies SHA-256 checksum bound inside the signed manifest (never trusts same-response headers alone).
    - Installs with `--no-deps --no-index --force-reinstall` to block PyPI hijacking.
    """
    import base64
    import hmac as _hmac

    log = log_cb or (lambda _msg: None)
    base_url = portal_url.rstrip("/")
    headers: Dict[str, str] = {"Content-Type": "application/json"}
    if portal_bearer_token:
        headers["Authorization"] = f"Bearer {portal_bearer_token}"

    def _post(url: str, payload: Dict[str, Any], timeout: float = 60.0) -> Any:
        if http_post is not None:
            return http_post(url, json=payload, headers=headers, timeout=timeout)
        import httpx

        return httpx.post(url, json=payload, headers=headers, timeout=timeout, follow_redirects=False)

    tags = get_platform_wheel_tags()
    log(f"Kiểm tra gói Enterprise Runtime (Cython .whl) cho {tags['os']}/{tags['arch']}/{tags['python_tag']}...")

    manifest_resp = _post(f"{base_url}/api/customer/runtime/manifest", auth_payload, timeout=20.0)
    if getattr(manifest_resp, "status_code", 500) != 200:
        err_body = manifest_resp.json() if hasattr(manifest_resp, "json") else {}
        raise RuntimeError(err_body.get("error") or f"Portal từ chối manifest (HTTP {manifest_resp.status_code}).")

    manifest = manifest_resp.json()
    pqc_manifest_sig = manifest.get("pqc_manifest_signature")
    allow_unsigned_env = os.environ.get("EVONET_ALLOW_UNSIGNED_WHEEL_MANIFEST", "").strip().lower() in (
        "1",
        "true",
        "yes",
    )
    must_verify_pqc = (not allow_unsigned_env) if require_pqc_manifest is None else bool(require_pqc_manifest)
    if must_verify_pqc or isinstance(pqc_manifest_sig, dict):
        if not isinstance(pqc_manifest_sig, dict):
            raise RuntimeError(
                "Portal runtime-manifest thiếu chữ ký hậu lượng tử PQC (pqc_manifest_signature) — từ chối cài đặt (fail-closed)."
            )
        from evonet_studio.core.pqc_hybrid import is_pqc_available, verify_pqc_hybrid_envelope

        if not is_pqc_available():
            raise RuntimeError(
                "Môi trường Python thiếu hỗ trợ ML-DSA-65 (cryptography>=46) để xác minh chữ ký PQC của runtime-manifest."
            )

        exp_ed = (
            expected_ed25519_pub_hex
            or os.environ.get("EVONET_ED25519_PUBLIC_KEY")
            or DEFAULT_PORTAL_ED25519_PUBLIC_KEY_HEX
        ).strip().lower()
        exp_ml = (expected_mldsa65_pub_b64 or os.environ.get("EVONET_PQC_MLDSA65_PUBLIC_KEY") or "").strip()
        exp_ml_fp = (
            expected_mldsa65_fp_sha256
            or os.environ.get("EVONET_PQC_MLDSA65_FINGERPRINT")
            or (DEFAULT_PORTAL_MLDSA65_FP_SHA256 if (not exp_ml and exp_ed == DEFAULT_PORTAL_ED25519_PUBLIC_KEY_HEX) else "")
        ).strip().lower()

        if not exp_ed:
            raise RuntimeError("Thiếu khóa công khai Ed25519 (EVONET_ED25519_PUBLIC_KEY) để xác minh runtime-manifest.")
        if not exp_ml:
            if not exp_ml_fp:
                raise RuntimeError(
                    "Thiếu khóa công khai ML-DSA-65 (EVONET_PQC_MLDSA65_PUBLIC_KEY hoặc fingerprint ghim sẵn) để xác minh runtime-manifest."
                )
            sig_obj = pqc_manifest_sig.get("signature")
            cand_ml = str(sig_obj.get("mldsa65_pub") or "").strip() if isinstance(sig_obj, dict) else ""
            if not cand_ml:
                raise RuntimeError("Chữ ký PQC của runtime-manifest thiếu mldsa65_pub.")
            try:
                cand_ml_bytes = base64.b64decode(cand_ml.encode("ascii"), validate=True)
            except Exception as exc:
                raise RuntimeError(f"mldsa65_pub trong runtime-manifest không hợp lệ: {exc}")
            actual_fp = hashlib.sha256(cand_ml_bytes).hexdigest()[:16].lower()
            if not _hmac.compare_digest(actual_fp, exp_ml_fp):
                raise RuntimeError(
                    f"Fingerprint khóa ML-DSA-65 của runtime-manifest không khớp khóa Portal đã ghim ({actual_fp} != {exp_ml_fp})."
                )
            exp_ml = cand_ml

        ok_msig, m_err = verify_pqc_hybrid_envelope(
            pqc_manifest_sig,
            expected_ed25519_pub_hex=exp_ed,
            expected_mldsa65_pub_b64=exp_ml,
            expected_envelope_type="artifact",
        )
        if not ok_msig:
            raise RuntimeError(f"Chữ ký hậu lượng tử PQC của runtime-manifest không hợp lệ: {m_err}")
        signed_wheels = pqc_manifest_sig.get("payload", {}).get("wheels")
        if signed_wheels != manifest.get("wheels"):
            raise RuntimeError("Danh sách wheel trong runtime-manifest không khớp bản đã ký PQC.")
        log("Đã xác minh chữ ký hậu lượng tử PQC (Ed25519 + ML-DSA-65) của runtime-manifest.")
    wheels = manifest.get("wheels") or []
    if not manifest.get("available") or not wheels:
        raise RuntimeError(
            manifest.get("message")
            or f"Chưa có gói Cython .whl khả dụng trên Portal. Bạn có thể dùng Docker image: {manifest.get('docker_image', DEFAULT_ENTERPRISE_DOCKER_IMAGE)}"
        )

    matched = select_matching_wheel(wheels, tags)
    if not matched:
        avail_list = ", ".join(f"{w.get('os')}/{w.get('arch')}/{w.get('python_tag')}" for w in wheels[:8])
        raise RuntimeError(
            f"Không tìm thấy gói .whl khớp {tags['os']}/{tags['arch']}/{tags['python_tag']} "
            f"(hiện có: {avail_list}). Hãy dùng Docker: {manifest.get('docker_image', DEFAULT_ENTERPRISE_DOCKER_IMAGE)}"
        )

    filename = str(matched.get("filename") or "").strip()
    if not _SAFE_WHEEL_RE.match(filename):
        raise RuntimeError(f"Tên gói wheel không hợp lệ: '{filename}'.")

    expected_sha256 = str(matched.get("sha256") or "").strip().lower()
    if not expected_sha256 or not re.fullmatch(r"[0-9a-f]{64}", expected_sha256):
        raise RuntimeError("Manifest thiếu hoặc chứa mã SHA-256 không hợp lệ — hủy cài đặt để đảm bảo an toàn.")

    log(f"Đang tải {filename} từ EvoNet Portal...")
    dl_resp = _post(f"{base_url}/api/customer/runtime/download/{filename}", auth_payload, timeout=180.0)
    if getattr(dl_resp, "status_code", 500) != 200:
        detail = ""
        try:
            detail = dl_resp.json().get("error", "")
        except Exception:
            detail = getattr(dl_resp, "text", "")[:200]
        raise RuntimeError(detail or f"Tải gói wheel thất bại (HTTP {dl_resp.status_code}).")

    raw_bytes: bytes = dl_resp.content
    if not raw_bytes:
        raise RuntimeError("Tệp .whl tải về bị rỗng.")

    actual_sha256 = hashlib.sha256(raw_bytes).hexdigest().lower()
    resp_hdr_sha = ""
    if hasattr(dl_resp, "headers") and dl_resp.headers:
        resp_hdr_sha = str(dl_resp.headers.get("X-EvoNet-SHA256") or dl_resp.headers.get("x-evonet-sha256") or "").strip().lower()
    if resp_hdr_sha and resp_hdr_sha != expected_sha256:
        raise RuntimeError(
            f"Header X-EvoNet-SHA256 ({resp_hdr_sha[:16]}...) không khớp manifest đã ký ({expected_sha256[:16]}...)."
        )
    if actual_sha256 != expected_sha256:
        raise RuntimeError(f"Sai chữ ký toàn vẹn SHA-256 (mong đợi {expected_sha256[:16]}..., nhận được {actual_sha256[:16]}...).")

    log(f"Đã xác minh toàn vẹn SHA-256 ({actual_sha256[:16]}...). Đang cài vào môi trường Python hiện tại...")

    with tempfile.TemporaryDirectory(prefix="evonet_ent_whl_") as tmp_dir:
        whl_path = Path(tmp_dir) / filename
        whl_path.write_bytes(raw_bytes)
        cmd = [
            sys.executable,
            "-m",
            "pip",
            "install",
            "--no-deps",
            "--no-index",
            "--force-reinstall",
            str(whl_path),
        ]
        if pip_runner is not None:
            proc = pip_runner(cmd)
        else:
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=180, check=False)
        if proc.returncode != 0:
            err_tail = (proc.stderr or proc.stdout or "")[-600:]
            raise RuntimeError(f"Cài đặt pip thất bại (exit={proc.returncode}): {err_tail}")

    importlib.invalidate_caches()
    rt = detect_enterprise_runtime()
    log(f"Cài đặt hoàn tất! Trạng thái Enterprise Runtime: {rt}")
    return {
        "status": "installed",
        "filename": filename,
        "sha256": actual_sha256,
        "runtime": rt,
        "platform": tags,
    }
