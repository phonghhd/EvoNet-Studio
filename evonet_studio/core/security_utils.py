"""Shared Security Utilities for EvoNet-Studio (SSRF Guard, Secret Redaction, ReDoS Guard, OIDC JWKS Verification)."""

from __future__ import annotations

import base64
import ipaddress
import json
import os
import re
import socket
import threading
import time
from typing import Any, Callable, Dict, Iterable, List, Optional, Tuple
from urllib.parse import urlparse

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec, padding, rsa, utils


_ALWAYS_BLOCKED_HOSTS = frozenset(
    {
        "metadata.google.internal",
        "metadata.goog",
        "metadata",
        "instance-data",
        "instance-data.ec2.internal",
        "0.0.0.0",
        "::",
        "::0",
    }
)

_PRIVATE_HOST_SUFFIXES = (".localhost", ".local", ".internal", ".home.arpa")

_SECRET_REDACTION_PATTERNS: Tuple[Tuple[re.Pattern[str], str], ...] = (
    # Telegram Bot API URLs: https://api.telegram.org/bot123456:ABC-DEF.../sendMessage
    (re.compile(r"(https?://api\.telegram\.org/)bot[0-9]+:[A-Za-z0-9_-]+", re.IGNORECASE), r"\1bot<REDACTED>"),
    (re.compile(r"\bbot[0-9]{5,}:[A-Za-z0-9_-]{10,}\b"), "bot<REDACTED>"),
    # Embedded URL credentials: https://user:pass@host
    (re.compile(r"(https?://)[^/\s:@]+:[^/\s@]+@", re.IGNORECASE), r"\1<REDACTED>@"),
    # Bearer / API keys / tokens
    (re.compile(r"\b(Bearer\s+)[A-Za-z0-9._~+/=-]{8,}", re.IGNORECASE), r"\1<REDACTED>"),
    (re.compile(r"\b(?:sk-[A-Za-z0-9_-]{12,}|hf_[A-Za-z0-9]{12,}|AIza[0-9A-Za-z_-]{20,}|GOCSPX-[A-Za-z0-9_-]{10,}|whsec_[A-Za-z0-9_-]{8,})\b"), "<REDACTED_SECRET>"),
)

# Cache for OIDC JWKS documents: jwks_uri -> (fetched_monotonic, keys_list)
_JWKS_CACHE: Dict[str, Tuple[float, List[Dict[str, Any]]]] = {}
_JWKS_CACHE_LOCK = threading.Lock()
_JWKS_TTL_SECONDS = 300.0


def _env_allows_private_outbound() -> bool:
    return os.environ.get("EVONET_ALLOW_PRIVATE_OUTBOUND", "").strip().lower() in ("1", "true", "yes")


def _check_ip_allowed(ip: ipaddress.IPv4Address | ipaddress.IPv6Address, *, allow_private: bool, field_name: str) -> None:
    # Unwrap IPv4-mapped IPv6 addresses (e.g. ::ffff:169.254.169.254 or ::ffff:127.0.0.1)
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped is not None:
        ip = ip.ipv4_mapped
    # Explicitly block AWS/GCP/Azure/Alibaba IMDS and IPv6 EC2 metadata even if allow_private is enabled
    if str(ip) in ("169.254.169.254", "100.100.100.200", "fd00:ec2::254"):
        raise ValueError(f"Blocked {field_name} cloud metadata IP '{ip}' (SSRF protection).")
    if ip.is_link_local or ip.is_unspecified or ip.is_multicast:
        raise ValueError(f"Blocked {field_name} IP range '{ip}' (SSRF protection).")
    # Note: In Python's ipaddress module, IPv6 loopback '::1' has is_reserved=True (RFC 4291 ::/8).
    # Handle loopback explicitly before is_reserved so localhost/::1 works when allow_private=True.
    if ip.is_loopback:
        if not allow_private:
            raise ValueError(f"Blocked {field_name} loopback IP '{ip}' (SSRF protection).")
        return
    if ip.is_reserved:
        raise ValueError(f"Blocked {field_name} reserved IP range '{ip}' (SSRF protection).")
    if not allow_private and (ip.is_private or not ip.is_global):
        raise ValueError(f"Blocked {field_name} private/non-global IP '{ip}' (SSRF protection).")


def validate_outbound_url(
    raw_url: str,
    *,
    allow_private: bool = False,
    allow_http: bool = True,
    field_name: str = "URL",
    resolve_dns: bool = True,
    fail_closed_dns: bool = False,
) -> str:
    """
    Validate an outbound HTTP(S) URL against SSRF attacks.

    Blocks non-HTTP(S) schemes, control characters, embedded credentials, cloud metadata
    endpoints, link-local/unspecified/multicast/reserved IPs, and (unless `allow_private=True`
    or `EVONET_ALLOW_PRIVATE_OUTBOUND=1`) loopback/private IPs and DNS aliases resolving to them.
    """
    url = (raw_url or "").strip()
    if not url:
        return ""
    if any(ch in url for ch in ("\x00", "\r", "\n", "\t", " ")):
        raise ValueError(f"Invalid {field_name}: control characters or whitespace are not allowed.")

    parsed = urlparse(url)
    allowed_schemes = ("http", "https") if allow_http else ("https",)
    if parsed.scheme.lower() not in allowed_schemes or not parsed.hostname:
        scheme_desc = "http:// or https://" if allow_http else "https://"
        raise ValueError(f"Invalid {field_name}: must be a valid {scheme_desc} URL.")
    if parsed.username or parsed.password:
        raise ValueError(f"Invalid {field_name}: embedded credentials are not allowed.")

    host = parsed.hostname.lower().strip().rstrip(".")
    if not host or host in _ALWAYS_BLOCKED_HOSTS:
        raise ValueError(f"Blocked {field_name} target host '{host}' (SSRF protection).")

    effective_allow_private = bool(allow_private or _env_allows_private_outbound())

    # 1. Literal IP check (handles IPv4, IPv6, IPv4-mapped IPv6, decimal/hex normalized by ipaddress when possible)
    is_literal_ip = False
    try:
        ip_obj = ipaddress.ip_address(host)
        is_literal_ip = True
        _check_ip_allowed(ip_obj, allow_private=effective_allow_private, field_name=field_name)
    except ValueError as exc:
        if is_literal_ip:
            raise
        # Reject integer/octal IP encodings like http://2130706433 or http://0x7f000001
        if host.isdigit() or re.fullmatch(r"0x[0-9a-f]+", host) or re.fullmatch(r"0[0-7]+(?:\.[0-7]+){0,3}", host):
            raise ValueError(f"Blocked obfuscated numeric IP host '{host}' in {field_name} (SSRF protection).")

    if not is_literal_ip:
        if not effective_allow_private:
            if host == "localhost" or any(host.endswith(suf) for suf in _PRIVATE_HOST_SUFFIXES):
                raise ValueError(f"Blocked {field_name} private/local hostname '{host}' (SSRF protection).")

        # 2. DNS resolution to stop DNS rebinding / nip.io / internal aliases
        if resolve_dns:
            try:
                infos = socket.getaddrinfo(host, parsed.port or (443 if parsed.scheme.lower() == "https" else 80), type=socket.SOCK_STREAM)
            except (socket.gaierror, OSError) as exc:
                if fail_closed_dns:
                    raise ValueError(f"Blocked {field_name}: DNS resolution failed for '{host}' ({exc}).") from exc
                infos = []
            if fail_closed_dns and not infos:
                raise ValueError(f"Blocked {field_name}: DNS returned no addresses for '{host}'.")
            for _fam, _stype, _proto, _canon, sockaddr in infos:
                addr_str = str(sockaddr[0]).split("%", 1)[0]
                try:
                    resolved_ip = ipaddress.ip_address(addr_str)
                except ValueError:
                    continue
                _check_ip_allowed(resolved_ip, allow_private=effective_allow_private, field_name=field_name)

    return url


def redact_secrets_in_text(text: str, extra_secrets: Iterable[str] = ()) -> str:
    """Redact bot tokens, API keys, Bearer headers, and any explicit secret values from error/log strings."""
    out = str(text or "")
    for sec in extra_secrets:
        s = str(sec or "").strip()
        if len(s) >= 6:
            out = out.replace(s, "<REDACTED>")
    for pat, repl in _SECRET_REDACTION_PATTERNS:
        out = pat.sub(repl, out)
    return out


def _has_nested_quantifier(pattern: str) -> bool:
    """Static parentheses scanner that detects quantified groups containing inner quantifiers or risky alternations."""
    stack: List[Dict[str, bool]] = []
    in_char_class = False
    i = 0
    n = len(pattern)
    while i < n:
        ch = pattern[i]
        if ch == "\\":
            # Backreference like \1 inside a quantified group can cause exponential backtracking
            if i + 1 < n and pattern[i + 1].isdigit() and stack:
                stack[-1]["has_quant"] = True
            i += 2
            continue
        if in_char_class:
            if ch == "]":
                in_char_class = False
            i += 1
            continue
        if ch == "[":
            in_char_class = True
            i += 1
            continue
        if ch == "(":
            stack.append({"has_quant": False, "has_alt": False})
            i += 1
            continue
        if ch == "|":
            if stack:
                stack[-1]["has_alt"] = True
            i += 1
            continue
        if ch == ")":
            frame = stack.pop() if stack else {"has_quant": False, "has_alt": False}
            # Look ahead for quantifier after ')'
            j = i + 1
            while j < n and pattern[j] in " \t":
                j += 1
            quantified_group = False
            if j < n and pattern[j] in ("+", "*", "{"):
                if pattern[j] == "{":
                    # Check if upper bound is unbounded or > 1, e.g. {2,}, {1,100}
                    close_brace = pattern.find("}", j + 1)
                    brace_body = pattern[j + 1 : close_brace] if close_brace != -1 else ""
                    if "," in brace_body:
                        quantified_group = True
                    elif brace_body.isdigit() and int(brace_body) > 1:
                        quantified_group = True
                else:
                    quantified_group = True
            if quantified_group and (frame["has_quant"] or frame["has_alt"]):
                return True
            if stack and (frame["has_quant"] or quantified_group):
                stack[-1]["has_quant"] = True
            i += 1
            continue
        if ch in ("+", "*"):
            if stack:
                stack[-1]["has_quant"] = True
            i += 1
            continue
        if ch == "{":
            close_brace = pattern.find("}", i + 1)
            if close_brace != -1:
                body = pattern[i + 1 : close_brace]
                if re.fullmatch(r"\d+(?:,\d*)?", body):
                    if "," in body or (body.isdigit() and int(body) > 1):
                        if stack:
                            stack[-1]["has_quant"] = True
                    i = close_brace + 1
                    continue
        i += 1
    return False


def validate_safe_regex(
    pattern: str,
    *,
    max_len: int = 300,
    flags: int = re.IGNORECASE,
    label: str = "regex",
) -> re.Pattern[str]:
    """
    Compile a user-supplied regex while guarding against ReDoS (catastrophic backtracking).
    Combines length limits, nested-quantifier AST scanning, and a fast adversarial probe timing check.
    """
    raw = str(pattern or "").strip()
    if not raw or len(raw) > max_len:
        raise ValueError(f"Invalid {label}: pattern must be between 1 and {max_len} characters.")
    if _has_nested_quantifier(raw):
        raise ValueError(f"Unsafe nested-quantifier pattern rejected in {label} (ReDoS protection).")
    # Reject excessive chained wildcards like .*.*.* or .+.+.+
    if len(re.findall(r"(?:\.\*|\.\+|\\w\+|\\s\*|\\d\+)", raw)) >= 4 and re.search(r"(?:\.\*|\.\+).*?(?:\.\*|\.\+).*?(?:\.\*|\.\+)", raw):
        raise ValueError(f"Unsafe overlapping wildcard pattern rejected in {label} (ReDoS protection).")
    try:
        compiled = re.compile(raw, flags)
    except re.error as exc:
        raise ValueError(f"Invalid regular expression in {label}: {exc}")

    # Fast timing probe on short adversarial strings to catch subtle superlinear backtracking
    probes = (
        "a" * 24 + "!",
        "0" * 24 + "!",
        "a " * 12 + "!",
    )
    for probe in probes:
        t0 = time.monotonic()
        compiled.search(probe)
        if (time.monotonic() - t0) > 0.05:
            raise ValueError(f"Pattern in {label} exceeded safe evaluation time budget (ReDoS protection).")
    return compiled


# ------------------------------------------------------------------
# OIDC Cryptographic ID Token Verification (RS256/384/512, PS*, ES*)
# ------------------------------------------------------------------
def _b64url_decode(segment: str) -> bytes:
    s = (segment or "").strip()
    if not s:
        raise ValueError("Empty base64url segment.")
    pad = "=" * (-len(s) % 4)
    return base64.urlsafe_b64decode(s + pad)


def _b64url_to_int(segment: str) -> int:
    return int.from_bytes(_b64url_decode(segment), byteorder="big")


def _jwk_to_public_key(jwk: Dict[str, Any]) -> Any:
    kty = str(jwk.get("kty") or "").upper()
    if kty == "RSA":
        n = _b64url_to_int(str(jwk["n"]))
        e = _b64url_to_int(str(jwk["e"]))
        return rsa.RSAPublicNumbers(e, n).public_key()
    if kty == "EC":
        crv_name = str(jwk.get("crv") or "")
        curves = {
            "P-256": ec.SECP256R1(),
            "P-384": ec.SECP384R1(),
            "P-521": ec.SECP521R1(),
        }
        curve = curves.get(crv_name)
        if curve is None:
            raise ValueError(f"Unsupported EC curve '{crv_name}'.")
        x = _b64url_to_int(str(jwk["x"]))
        y = _b64url_to_int(str(jwk["y"]))
        return ec.EllipticCurvePublicNumbers(x, y, curve).public_key()
    raise ValueError(f"Unsupported JWK key type '{kty}'.")


def _verify_jws_signature(alg: str, signing_input: bytes, signature: bytes, pub_key: Any) -> None:
    hash_map = {
        "256": hashes.SHA256(),
        "384": hashes.SHA384(),
        "512": hashes.SHA512(),
    }
    if alg in ("RS256", "RS384", "RS512"):
        if not isinstance(pub_key, rsa.RSAPublicKey):
            raise ValueError("JWK key type mismatch for RS* algorithm.")
        h = hash_map[alg[2:]]
        pub_key.verify(signature, signing_input, padding.PKCS1v15(), h)
        return
    if alg in ("PS256", "PS384", "PS512"):
        if not isinstance(pub_key, rsa.RSAPublicKey):
            raise ValueError("JWK key type mismatch for PS* algorithm.")
        h = hash_map[alg[2:]]
        pub_key.verify(
            signature,
            signing_input,
            padding.PSS(mgf=padding.MGF1(h), salt_length=h.digest_size),
            h,
        )
        return
    if alg in ("ES256", "ES384", "ES512"):
        if not isinstance(pub_key, ec.EllipticCurvePublicKey):
            raise ValueError("JWK key type mismatch for ES* algorithm.")
        h = hash_map[alg[2:]]
        coord_size = {"ES256": 32, "ES384": 48, "ES512": 66}[alg]
        if len(signature) != coord_size * 2:
            raise ValueError("Invalid ECDSA raw signature length.")
        r = int.from_bytes(signature[:coord_size], "big")
        s = int.from_bytes(signature[coord_size:], "big")
        der_sig = utils.encode_dss_signature(r, s)
        pub_key.verify(der_sig, signing_input, ec.ECDSA(h))
        return
    raise ValueError(f"Unsupported or disallowed OIDC JWS algorithm '{alg}'.")


def _fetch_jwks_keys(
    *,
    issuer_url: str,
    jwks_uri: str = "",
    http_get: Optional[Callable[..., Any]] = None,
    allow_private: bool = False,
) -> List[Dict[str, Any]]:
    import httpx

    def _do_get(u: str) -> Any:
        safe_u = validate_outbound_url(u, allow_private=allow_private, field_name="OIDC discovery/JWKS URL")
        if http_get is not None:
            return http_get(safe_u, timeout=10.0)
        return httpx.get(safe_u, headers={"Accept": "application/json"}, timeout=10.0, follow_redirects=False)

    resolved_jwks_uri = (jwks_uri or "").strip()
    if not resolved_jwks_uri:
        iss_clean = (issuer_url or "").strip().rstrip("/")
        if not iss_clean:
            raise ValueError("OIDC issuer_url or jwks_uri is required to verify ID token signatures.")
        disc_url = f"{iss_clean}/.well-known/openid-configuration"
        disc_resp = _do_get(disc_url)
        if getattr(disc_resp, "status_code", 500) != 200:
            raise ValueError(f"Failed to fetch OIDC discovery document (HTTP {getattr(disc_resp, 'status_code', '?')}).")
        disc_json = disc_resp.json()
        resolved_jwks_uri = str(disc_json.get("jwks_uri") or "").strip()
        if not resolved_jwks_uri:
            raise ValueError("OIDC discovery document did not include 'jwks_uri'.")

    now = time.monotonic()
    with _JWKS_CACHE_LOCK:
        cached = _JWKS_CACHE.get(resolved_jwks_uri)
        if cached and (now - cached[0]) < _JWKS_TTL_SECONDS:
            return list(cached[1])

    jwks_resp = _do_get(resolved_jwks_uri)
    if getattr(jwks_resp, "status_code", 500) != 200:
        raise ValueError(f"Failed to fetch OIDC JWKS (HTTP {getattr(jwks_resp, 'status_code', '?')}).")
    jwks_json = jwks_resp.json()
    keys = jwks_json.get("keys")
    if not isinstance(keys, list) or not keys:
        raise ValueError("OIDC JWKS endpoint returned no signing keys.")

    with _JWKS_CACHE_LOCK:
        _JWKS_CACHE[resolved_jwks_uri] = (now, list(keys))
    return list(keys)


def verify_oidc_id_token(
    id_token: str,
    *,
    issuer_url: str,
    client_id: str,
    expected_nonce: Optional[str] = None,
    jwks_uri: str = "",
    jwks_keys: Optional[List[Dict[str, Any]]] = None,
    http_get: Optional[Callable[..., Any]] = None,
    allow_private: bool = False,
    leeway_seconds: int = 60,
) -> Dict[str, Any]:
    """
    Cryptographically verify an OIDC ID Token (JWS) against provider JWKS and validate
    `alg`, `iss`, `aud`/`azp`, `exp`, `nbf`, and `nonce` claims.
    """
    token = (id_token or "").strip()
    parts = token.split(".")
    if len(parts) != 3:
        raise ValueError("Malformed OIDC id_token (expected 3-part JWS).")

    try:
        header = json.loads(_b64url_decode(parts[0]).decode("utf-8"))
        claims = json.loads(_b64url_decode(parts[1]).decode("utf-8"))
    except Exception as exc:
        raise ValueError(f"Failed to decode OIDC id_token segments: {exc}")

    if not isinstance(header, dict) or not isinstance(claims, dict):
        raise ValueError("Invalid OIDC id_token header or payload.")

    alg = str(header.get("alg") or "").strip()
    if alg not in ("RS256", "RS384", "RS512", "PS256", "PS384", "PS512", "ES256", "ES384", "ES512"):
        raise ValueError(f"Disallowed or unsupported OIDC id_token algorithm '{alg}'.")

    try:
        signature = _b64url_decode(parts[2])
    except Exception as exc:
        raise ValueError(f"Failed to decode OIDC id_token signature: {exc}")

    keys = (
        list(jwks_keys)
        if jwks_keys is not None
        else _fetch_jwks_keys(issuer_url=issuer_url, jwks_uri=jwks_uri, http_get=http_get, allow_private=allow_private)
    )
    kid = header.get("kid")
    candidate_keys = [
        k for k in keys
        if isinstance(k, dict)
        and (not k.get("use") or k.get("use") == "sig")
        and (kid is None or k.get("kid") == kid)
    ]
    if not candidate_keys and kid is not None and jwks_keys is None:
        # Possible key rotation: invalidate cache and re-fetch once
        with _JWKS_CACHE_LOCK:
            _JWKS_CACHE.clear()
        keys = _fetch_jwks_keys(issuer_url=issuer_url, jwks_uri=jwks_uri, http_get=http_get, allow_private=allow_private)
        candidate_keys = [
            k for k in keys
            if isinstance(k, dict)
            and (not k.get("use") or k.get("use") == "sig")
            and k.get("kid") == kid
        ]
    if not candidate_keys:
        raise ValueError(f"No matching signing JWK found for kid='{kid}'.")

    signing_input = f"{parts[0]}.{parts[1]}".encode("ascii")
    verified = False
    last_err: Optional[Exception] = None
    for jwk in candidate_keys:
        try:
            pub_key = _jwk_to_public_key(jwk)
            _verify_jws_signature(alg, signing_input, signature, pub_key)
            verified = True
            break
        except (InvalidSignature, ValueError, KeyError) as exc:
            last_err = exc
    if not verified:
        raise ValueError(f"OIDC id_token cryptographic signature verification failed: {last_err}")

    # Standard OIDC claim validation
    now = time.time()
    exp = claims.get("exp")
    if not isinstance(exp, (int, float)):
        raise ValueError("OIDC id_token missing numeric 'exp' claim.")
    if now > float(exp) + leeway_seconds:
        raise ValueError("OIDC id_token has expired.")

    nbf = claims.get("nbf")
    if isinstance(nbf, (int, float)) and now + leeway_seconds < float(nbf):
        raise ValueError("OIDC id_token is not yet valid (nbf).")

    expected_iss = (issuer_url or "").strip().rstrip("/")
    token_iss = str(claims.get("iss") or "").strip().rstrip("/")
    if not expected_iss:
        raise ValueError("OIDC issuer_url must be configured for strict issuer validation.")
    if "/common/" in expected_iss.lower() or expected_iss.lower().endswith("/common/v2.0"):
        raise ValueError(
            "Multi-tenant Microsoft '/common/' issuer is disallowed for security; configure your specific Entra Tenant ID."
        )
    if token_iss != expected_iss:
        raise ValueError(f"OIDC id_token issuer mismatch (got '{token_iss}', expected '{expected_iss}').")

    aud = claims.get("aud")
    if isinstance(aud, str):
        aud_list = [aud]
    elif isinstance(aud, list):
        aud_list = [str(a) for a in aud]
    else:
        aud_list = []
    if client_id not in aud_list:
        raise ValueError("OIDC id_token audience ('aud') does not match configured client_id.")
    if len(aud_list) > 1 and str(claims.get("azp") or "") != client_id:
        raise ValueError("OIDC id_token 'azp' claim does not match configured client_id.")

    if expected_nonce is not None:
        if not isinstance(claims.get("nonce"), str) or claims.get("nonce") != expected_nonce:
            raise ValueError("OIDC id_token 'nonce' mismatch (replay/CSRF protection).")

    return claims


def sanitize_csv_cell(value: Any) -> str:
    """Escape spreadsheet formula prefixes (=, +, -, @, tab, CR) to prevent CSV Formula Injection (DDE/Excel RCE)."""
    if value is None:
        return ""
    s = str(value)
    if not s:
        return ""
    if s[0] in ("=", "+", "-", "@", "\t", "\r") or s.lstrip(" \t\r\n").startswith(("=", "+", "-", "@")):
        return "'" + s
    return s


def estimate_token_count(text: str) -> int:
    """Estimate token count resilient against no-space / CJK / base64 payloads (~6 chars per token floor)."""
    s = str(text or "")
    if not s:
        return 0
    return max(1, len(s.split()), (len(s) + 5) // 6)


def check_prompt_with_firewall(
    firewall: Any,
    text: str,
    *,
    max_chars: int = 200_000,
    window_size: int = 7500,
    overlap: int = 500,
) -> Tuple[bool, str]:
    """
    Scan prompts of arbitrary length up to `max_chars` through `TuongLuaAI` using overlapping
    sliding windows.

    `vietnamese_ai.security.llm_firewall.TuongLuaAI.kiem_tra_prompt` enforces an internal
    8,000-character limit per call. Using overlapping 7,500-char windows (500-char overlap)
    unlocks long-context enterprise prompts (32k-128k tokens / RAG documents) while still
    catching prompt-injection patterns anywhere in the payload, including across chunk boundaries.
    """
    s = str(text or "")
    if not s:
        return True, "An toàn."
    if len(s) > max_chars:
        return False, f"Prompt vượt quá giới hạn bảo vệ DoS tối đa ({max_chars} ký tự)."
    safe_window = max(1000, min(7900, int(window_size)))
    if len(s) <= safe_window:
        return firewall.kiem_tra_prompt(s)

    safe_overlap = max(0, min(int(overlap), safe_window - 1))
    step = max(1, safe_window - safe_overlap)
    n = len(s)
    start = 0
    while start < n:
        chunk = s[start : start + safe_window]
        ok, reason = firewall.kiem_tra_prompt(chunk)
        if not ok:
            return False, reason
        if start + safe_window >= n:
            break
        start += step
    return True, "An toàn."
