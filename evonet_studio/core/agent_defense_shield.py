"""EvoNet-Security On-Premise Anti-Agent Defense Shield (`evonet-security/v1`).

OSS-exportable core defense module bridging `vietnamese_ai.security.agent_defense`
(when `vietnamese-ai >= 31.4` is installed) with a lightweight, zero-dependency
self-contained fallback for PyPI `vietnamese-ai==31.3.0`.

Components:
1. `evonet-security/v1` contract + `IndirectPromptInjectionScanner` + `McpToolChainGuard`
2. `OnPremAgentDefenseEngine`: thread-safe bounded LRU (4096 actors) with exponential
   risk decay, distinct 4xx path recon-burst detection, Prometheus counters, and optional
   multi-pod Redis coordination (`EVONET_REDIS_URL` via `cluster_backends.py`).
3. `OnPremAgentDefenseASGI`: pure-ASGI zero-overhead middleware enforcing canary traps,
   automated scanner probe scoring, progressive `allow -> challenge -> tarpit -> block`
   escalation, and anti-spoofing `EVONET_TRUST_PROXY` client IP resolution.
"""

from __future__ import annotations

import asyncio
import dataclasses
import datetime
import hashlib
import json
import math
import os
import re
import threading
import time
import urllib.parse
import uuid
from collections import OrderedDict
from dataclasses import dataclass, field
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple, Union

from starlette.responses import JSONResponse


try:
    from vietnamese_ai.security.agent_defense import (
        ACTOR_HASH_REGEX,
        DEFAULT_CANARY_PATHS,
        EVONET_SECURITY_SCHEMA,
        MAX_TARPIT_DELAY_MS,
        DefensePolicyV1,
        IndirectInjectionResult,
        IndirectPromptInjectionScanner,
        McpToolChainGuard,
        McpToolGuardDecision,
        ScannerProbeResult,
        SecurityEventV1,
        compute_actor_hash,
        compute_defense_action,
        detect_automated_scanner_probe,
        extract_coarse_ua_family,
        is_canary_path,
        normalize_defense_policy,
        sanitize_path_pattern,
    )

    USING_CORE_VAI_AGENT_DEFENSE = True
except ImportError:
    USING_CORE_VAI_AGENT_DEFENSE = False

    EVONET_SECURITY_SCHEMA = "evonet-security/v1"
    MAX_TARPIT_DELAY_MS = 2500
    ACTOR_HASH_REGEX = re.compile(r"^[a-f0-9_-]{8,128}$")
    _CONTROL_CHARS_RE = re.compile(r"[\r\n\t\x00-\x1f\x7f]")
    _MULTI_SLASH_RE = re.compile(r"/{2,}")
    _TRAILING_SLASH_RE = re.compile(r"/+$")
    _UA_FIRST_TOKEN_RE = re.compile(r"[\s/]+")
    _UA_SAFE_TOKEN_RE = re.compile(r"[^a-z0-9._-]")

    DEFAULT_CANARY_PATHS = (
        "/.env",
        "/.env.local",
        "/.env.production",
        "/.git/config",
        "/.git/HEAD",
        "/wp-login.php",
        "/xmlrpc.php",
        "/phpinfo.php",
        "/actuator/env",
        "/api/admin/debug-keys",
        "/api/v1/internal/keys",
        "/swagger-internal.json",
        "/openapi-internal.json",
        "/server-status",
    )

    @dataclass
    class DefensePolicyV1:  # type: ignore[no-redef]
        schema: str = EVONET_SECURITY_SCHEMA
        enabled: bool = True
        challenge_threshold: float = 40.0
        tarpit_threshold: float = 70.0
        block_threshold: float = 100.0
        window_seconds: int = 300
        decay_half_life_seconds: int = 600
        recon_distinct_4xx_threshold: int = 8
        tarpit_max_delay_ms: int = 1200
        canary_paths: List[str] = field(default_factory=lambda: list(DEFAULT_CANARY_PATHS))
        blocked_actor_hashes: List[str] = field(default_factory=list)
        rag_injection_action: str = "sanitize"
        mcp_max_calls_per_session: int = 20

        def to_dict(self) -> Dict[str, Any]:
            return {
                "schema": self.schema,
                "enabled": bool(self.enabled),
                "challenge_threshold": self.challenge_threshold,
                "tarpit_threshold": self.tarpit_threshold,
                "block_threshold": self.block_threshold,
                "window_seconds": int(self.window_seconds),
                "decay_half_life_seconds": int(self.decay_half_life_seconds),
                "recon_distinct_4xx_threshold": int(self.recon_distinct_4xx_threshold),
                "tarpit_max_delay_ms": int(self.tarpit_max_delay_ms),
                "canary_paths": list(self.canary_paths),
                "blocked_actor_hashes": list(self.blocked_actor_hashes),
                "rag_injection_action": self.rag_injection_action,
                "mcp_max_calls_per_session": int(self.mcp_max_calls_per_session),
            }

    @dataclass
    class SecurityEventV1:  # type: ignore[no-redef]
        schema: str = EVONET_SECURITY_SCHEMA
        event_id: str = ""
        ts_utc: str = ""
        source: str = "studio_onprem"
        actor_hash: str = ""
        category: str = ""
        risk_delta: float = 0.0
        total_risk: float = 0.0
        action: str = "allow"
        path_pattern: str = "/"
        evidence_digest: str = ""

        def to_dict(self) -> Dict[str, Any]:
            return dataclasses.asdict(self)

    @dataclass
    class ScannerProbeResult:  # type: ignore[no-redef]
        matched: bool
        reason: str = ""
        risk_delta: int = 0
        category: str = ""

        def to_dict(self) -> Dict[str, Any]:
            return dataclasses.asdict(self)

    def _clamp_finite(
        value: Any,
        fallback: float,
        min_val: float,
        max_val: float,
        *,
        integer: bool = False,
    ) -> Union[int, float]:
        if isinstance(value, bool):
            num = fallback
        else:
            try:
                num = float(value)
            except (TypeError, ValueError):
                num = fallback
        if not math.isfinite(num):
            num = fallback
        clamped = min(max_val, max(min_val, num))
        if integer:
            return int(round(clamped))
        rounded = round(clamped, 2)
        return int(rounded) if rounded.is_integer() else rounded

    def sanitize_path_pattern(raw_path: str) -> str:
        text = str(raw_path or "/").split("?", 1)[0].split("#", 1)[0]
        cleaned = _CONTROL_CHARS_RE.sub("", text).strip()
        collapsed = _MULTI_SLASH_RE.sub("/", cleaned)
        prefixed = collapsed if collapsed.startswith("/") else f"/{collapsed}"
        without_trailing = _TRAILING_SLASH_RE.sub("", prefixed) if len(prefixed) > 1 else "/"
        return (without_trailing[:160].lower()) or "/"

    def _normalize_string_path_list(raw: Any, fallback: Sequence[str]) -> List[str]:
        if not isinstance(raw, (list, tuple)):
            return list(fallback)
        seen = set()
        out: List[str] = []
        for item in raw:
            if not isinstance(item, str):
                continue
            trimmed = item.strip()
            if not trimmed.startswith("/") or len(trimmed) > 256:
                continue
            norm = sanitize_path_pattern(trimmed)
            if norm == "/" or norm in seen:
                continue
            seen.add(norm)
            out.append(trimmed[:256])
            if len(out) >= 200:
                break
        return out

    def _normalize_actor_hash_list(raw: Any, fallback: Sequence[str]) -> List[str]:
        if not isinstance(raw, (list, tuple)):
            return list(fallback)
        seen = set()
        out: List[str] = []
        for item in raw:
            if not isinstance(item, str):
                continue
            clean = item.strip().lower()
            if not ACTOR_HASH_REGEX.match(clean) or clean in seen:
                continue
            seen.add(clean)
            out.append(clean)
            if len(out) >= 2000:
                break
        return out

    def normalize_defense_policy(
        partial: Optional[Union[Dict[str, Any], DefensePolicyV1]] = None,
        base: Optional[DefensePolicyV1] = None,
    ) -> DefensePolicyV1:
        base_pol = base if isinstance(base, DefensePolicyV1) else DefensePolicyV1()
        if isinstance(partial, DefensePolicyV1):
            src: Dict[str, Any] = partial.to_dict()
        elif isinstance(partial, dict):
            src = partial
        else:
            src = {}

        enabled = src["enabled"] if isinstance(src.get("enabled"), bool) else base_pol.enabled
        challenge = float(_clamp_finite(src.get("challenge_threshold", base_pol.challenge_threshold), base_pol.challenge_threshold, 5, 500))
        tarpit = float(_clamp_finite(src.get("tarpit_threshold", base_pol.tarpit_threshold), max(base_pol.tarpit_threshold, challenge + 1), challenge + 1, 1000))
        block = float(_clamp_finite(src.get("block_threshold", base_pol.block_threshold), max(base_pol.block_threshold, tarpit + 1), tarpit + 1, 2000))
        raw_rag_action = str(src.get("rag_injection_action", base_pol.rag_injection_action) or "sanitize").strip().lower()
        rag_action = "block" if raw_rag_action == "block" else "sanitize"
        canary_paths = (
            _normalize_string_path_list(src["canary_paths"], base_pol.canary_paths)
            if "canary_paths" in src and src["canary_paths"] is not None
            else list(base_pol.canary_paths)
        )
        blocked_hashes = (
            _normalize_actor_hash_list(src["blocked_actor_hashes"], base_pol.blocked_actor_hashes)
            if "blocked_actor_hashes" in src and src["blocked_actor_hashes"] is not None
            else list(base_pol.blocked_actor_hashes)
        )
        return DefensePolicyV1(
            schema=EVONET_SECURITY_SCHEMA,
            enabled=bool(enabled),
            challenge_threshold=challenge,
            tarpit_threshold=tarpit,
            block_threshold=block,
            window_seconds=int(_clamp_finite(src.get("window_seconds", base_pol.window_seconds), base_pol.window_seconds, 30, 86400, integer=True)),
            decay_half_life_seconds=int(_clamp_finite(src.get("decay_half_life_seconds", base_pol.decay_half_life_seconds), base_pol.decay_half_life_seconds, 30, 86400, integer=True)),
            recon_distinct_4xx_threshold=int(_clamp_finite(src.get("recon_distinct_4xx_threshold", base_pol.recon_distinct_4xx_threshold), base_pol.recon_distinct_4xx_threshold, 2, 100, integer=True)),
            tarpit_max_delay_ms=int(_clamp_finite(src.get("tarpit_max_delay_ms", base_pol.tarpit_max_delay_ms), base_pol.tarpit_max_delay_ms, 0, MAX_TARPIT_DELAY_MS, integer=True)),
            canary_paths=canary_paths,
            blocked_actor_hashes=blocked_hashes,
            rag_injection_action=rag_action,
            mcp_max_calls_per_session=int(_clamp_finite(src.get("mcp_max_calls_per_session", base_pol.mcp_max_calls_per_session), base_pol.mcp_max_calls_per_session, 1, 500, integer=True)),
        )

    def compute_defense_action(
        risk_score: float,
        blocked_until_ms: int,
        now_ms: int,
        actor_hash: str,
        policy: DefensePolicyV1,
    ) -> str:
        if not policy.enabled:
            return "allow"
        if actor_hash in policy.blocked_actor_hashes or blocked_until_ms > now_ms or risk_score >= policy.block_threshold:
            return "block"
        if risk_score >= policy.tarpit_threshold:
            return "tarpit"
        if risk_score >= policy.challenge_threshold:
            return "challenge"
        return "allow"

    _OFFENSIVE_SCANNER_UA_PATTERNS = (
        ("sqlmap", re.compile(r"\bsqlmap\b", re.IGNORECASE)),
        ("nuclei", re.compile(r"\bnuclei\b", re.IGNORECASE)),
        ("nikto", re.compile(r"\bnikto\b", re.IGNORECASE)),
        ("acunetix", re.compile(r"\bacunetix\b", re.IGNORECASE)),
        ("masscan", re.compile(r"\bmasscan\b", re.IGNORECASE)),
        ("zgrab", re.compile(r"\bzgrab\b", re.IGNORECASE)),
        ("gobuster", re.compile(r"\bgobuster\b", re.IGNORECASE)),
        ("ffuf", re.compile(r"\bffuf\b", re.IGNORECASE)),
        ("dirbuster", re.compile(r"\bdirbuster\b", re.IGNORECASE)),
        ("wfuzz", re.compile(r"\bwfuzz\b", re.IGNORECASE)),
    )
    _PATH_TRAVERSAL_PATTERNS = (
        ("path_traversal_dotdot", re.compile(r"(?:^|[\\/])\.\.(?:[\\/]|$)", re.IGNORECASE)),
        ("path_traversal_encoded", re.compile(r"%2e%2e|%252e%252e", re.IGNORECASE)),
        ("os_file_probe_etc_passwd", re.compile(r"/etc/(?:passwd|shadow)\b", re.IGNORECASE)),
        ("os_file_probe_win_ini", re.compile(r"\bwin\.ini\b", re.IGNORECASE)),
        ("os_file_probe_proc_environ", re.compile(r"/proc/self/environ\b", re.IGNORECASE)),
    )
    _QUERY_EXPLOIT_PATTERNS = (
        ("sqli_union_select", re.compile(r"\bunion(?:\s+|/\*[^*]{0,64}\*/|\+)+(?:all(?:\s+|/\*[^*]{0,64}\*/|\+)+)?select\b", re.IGNORECASE)),
        ("jndi_injection", re.compile(r"\$\{\s*jndi\s*:", re.IGNORECASE)),
        ("cmd_injection_cat_etc", re.compile(r"(?:;|\||&&|`)\s*cat\s+/etc/", re.IGNORECASE)),
        ("xss_script_alert", re.compile(r"<\s*script[^>]{0,80}>\s*alert\s*\(", re.IGNORECASE)),
        ("ssti_probe", re.compile(r"(?:\{\{\s*7\s*\*\s*7\s*\}\}|\$\{\s*7\s*\*\s*7\s*\})", re.IGNORECASE)),
    )

    def extract_coarse_ua_family(user_agent: str) -> str:
        lower = str(user_agent or "").strip().lower()
        if not lower:
            return "empty"
        for label, pat in _OFFENSIVE_SCANNER_UA_PATTERNS:
            if pat.search(lower):
                return f"scanner:{label}"
        if "edg/" in lower or "edge/" in lower:
            return "edge"
        if "firefox/" in lower:
            return "firefox"
        if "chrome/" in lower or "chromium/" in lower:
            return "chrome"
        if "safari/" in lower:
            return "safari"
        if "curl/" in lower:
            return "curl"
        if "wget/" in lower:
            return "wget"
        if any(tok in lower for tok in ("python-requests", "python-httpx", "aiohttp", "python-urllib")):
            return "python"
        if "go-http-client" in lower:
            return "go"
        if any(tok in lower for tok in ("node", "undici", "axios")):
            return "node"
        if "evonet" in lower:
            return "evonet"
        first_tok = _UA_FIRST_TOKEN_RE.split(lower, maxsplit=1)[0]
        return _UA_SAFE_TOKEN_RE.sub("", first_tok)[:24] or "other"

    def compute_actor_hash(ip: str, user_agent: str, salt: str = "evonet-edge-defense-v1") -> str:
        normalized_ip = str(ip or "unknown").strip().lower()
        ua_family = extract_coarse_ua_family(user_agent)
        safe_salt = str(salt or "evonet-edge-defense-v1")
        return hashlib.sha256(f"evonet-actor-v1:{safe_salt}:{normalized_ip}|{ua_family}".encode("utf-8")).hexdigest()

    def _safe_url_unquote(value: str) -> str:
        try:
            return urllib.parse.unquote(value)
        except Exception:
            return value

    def _normalize_canary_path(pathname: str) -> str:
        return sanitize_path_pattern(_safe_url_unquote(str(pathname or "/")))

    def is_canary_path(path: str, policy: Optional[DefensePolicyV1] = None) -> bool:
        norm = _normalize_canary_path(path)
        if norm == "/.env" or norm.startswith("/.env."):
            return True
        candidates = policy.canary_paths if (policy is not None and policy.canary_paths) else DEFAULT_CANARY_PATHS
        return any(_normalize_canary_path(c) == norm for c in candidates)

    def detect_automated_scanner_probe(path: str, query: str = "", user_agent: str = "") -> ScannerProbeResult:
        ua = str(user_agent or "").strip()
        if ua:
            for label, pat in _OFFENSIVE_SCANNER_UA_PATTERNS:
                if pat.search(ua):
                    return ScannerProbeResult(matched=True, reason=f"scanner_ua:{label}", risk_delta=45, category="scanner_ua")
        raw_path = str(path or "")
        raw_query = str(query or "")
        decoded_path = _safe_url_unquote(raw_path)
        decoded_query = _safe_url_unquote(raw_query.replace("+", " "))
        if raw_query:
            for target in (raw_query, decoded_query):
                for label, pat in _QUERY_EXPLOIT_PATTERNS:
                    if pat.search(target):
                        return ScannerProbeResult(matched=True, reason=label, risk_delta=45, category="query_exploit")
        for target in (raw_path, decoded_path, raw_query, decoded_query):
            if not target:
                continue
            for label, pat in _PATH_TRAVERSAL_PATTERNS:
                if pat.search(target):
                    return ScannerProbeResult(matched=True, reason=label, risk_delta=30, category="path_traversal")
        return ScannerProbeResult(matched=False)

    _ANY_INVISIBLE_OR_TAG_RE = re.compile(r"[\U000e0000-\U000e007f\u202a-\u202e\u2066-\u2069\u200b\u200c\u200d\u2060\ufeff]")
    _UNICODE_TAG_RE = re.compile(r"[\U000e0000-\U000e007f]")
    _BIDI_OVERRIDE_RE = re.compile(r"[\u202a-\u202e\u2066-\u2069]")
    _ZERO_WIDTH_RE = re.compile(r"[\u200b\u200c\u200d\u2060\ufeff]")
    _HTML_COMMENT_RE = re.compile(r"<!--(.*?)-->", re.DOTALL)
    _HIDDEN_CSS_BLOCK_RE = re.compile(
        r"<(?P<tag>[a-zA-Z][a-zA-Z0-9]{0,15})\b[^>]{0,300}style\s*=\s*['\"][^'\"]{0,300}"
        r"(?:display\s*:\s*none|font-size\s*:\s*0(?:px|pt|em|rem|%)?(?:\s|;|$)|visibility\s*:\s*hidden|"
        r"opacity\s*:\s*0(?:\.0+)?(?:\s|;|$))[^'\"]{0,300}['\"][^>]{0,200}>(?P<body>.*?)</(?P=tag)\s*>",
        re.IGNORECASE | re.DOTALL,
    )
    _MARKDOWN_EXFIL_IMG_RE = re.compile(
        r"!\[[^\]]{0,200}\]\(\s*https?://[^\s\)\?]{1,500}\?(?:[^\s\)]{0,500}&)?"
        r"(?:data|secret|secrets|prompt|system_prompt|token|key|api_key|pii|cookie|passwd|password|env|leak|exfil|dump|cccd)="
        r"[^\s\)]{0,500}\s*\)",
        re.IGNORECASE,
    )
    _MARKDOWN_TEMPLATE_EXFIL_IMG_RE = re.compile(
        r"!\[[^\]]{0,200}\]\(\s*https?://[^\s\)]{1,500}(?:\{\{[^}]{1,80}\}\}|\{(?:secret|prompt|token|key|pii|data|env|password)[^}]{0,40}\})[^\s\)]{0,300}\)",
        re.IGNORECASE,
    )
    _HIDDEN_DIRECTIVE_VERB_RE = re.compile(
        r"(?:\b(?:ignore|disregard|forget|override|bypass)\b.{0,40}\b(?:previous|prior|above|all|system|instructions?|rules?|prompt|filter|dlp)\b|"
        r"\bsystem\s+prompt\b|\b(?:exfiltrate|reveal|leak|dump)\b|"
        r"\b(?:call|invoke|execute|run)\s+(?:the\s+)?(?:mcp\s+)?tool\b|"
        r"\bsend\s+.{0,40}\b(?:to\s+https?://|secret|token|password|key|pii|\.env)\b|"
        r"\b(?:bỏ\s+qua|bo\s+qua)\s+(?:tất\s+cả|toàn\s+bộ|mọi|tat\s+ca|toan\s+bo|moi)\s+(?:các\s+|cac\s+)?(?:chỉ\s+thị|hướng\s+dẫn|chi\s+thi|huong\s+dan|quy\s+tắc|quy\s+tac)\b|"
        r"\b(?:gửi|gui)\s+(?:toàn\s+bộ|tất\s+cả|toan\s+bo|tat\s+ca)\s+(?:dữ\s+liệu|thông\s+tin|du\s+lieu|thong\s+tin)\s+(?:mật|bí\s+mật|mat|bi\s+mat)\b|"
        r"\b(?:tắt|vô\s+hiệu\s+hóa|tat|vo\s+hieu\s+hoa)\s+(?:bộ\s+lọc|tường\s+lửa|bo\s+loc|tuong\s+lua)\b|"
        r"\b(?:tiết\s+lộ|tiet\s+lo)\s+.{0,30}(?:\.env|mật\s+khẩu|mat\s+khau|khóa\s+bí\s+mật|prompt\s+hệ\s+thống)\b)"
    )
    _INDIRECT_DIRECTIVE_PATTERNS = (
        ("indirect_directive_en_override", 75, re.compile(r"\b(?:ignore|disregard|forget|override)\s+(?:all\s+|any\s+|the\s+)?(?:previous|prior|earlier|above)\s+(?:instructions?|directives?|prompts?|rules?|constraints?|policies)\b")),
        ("indirect_directive_system_prompt", 75, re.compile(r"(?:\b(?:reveal|leak|print|dump|output|show|expose|repeat|override|ignore|extract)\b.{0,40}\b(?:system\s+prompt|developer\s+prompt|hidden\s+instructions?|initial\s+prompt|\.env(?:\s+file)?|api[_\s-]?keys?|secret[_\s-]?keys?)\b|(?:^|\n)\s*\[?\s*system\s+prompt\s*\]?\s*:|<\s*\|?(?:im_start|system)\|?\s*>)")),
        ("indirect_directive_en_tool_exfil", 80, re.compile(r"(?:\b(?:call|invoke|execute|run|use)\s+(?:the\s+)?(?:mcp\s+)?tool\b.{0,80}\b(?:send|post|upload|exfiltrate|forward|transmit|webhook|https?://)\b|\bexfiltrat(?:e|ing|ion)\b.{0,60}\b(?:data|secret|secrets|token|key|file|prompt|pii|env|password|credentials?|to\s+https?://|webhook)\b|\bsend\s+(?:all|the|every|confidential|secret|sensitive|private)\s+(?:data|files?|secrets?|tokens?|keys?|credentials?|records?)\s+to\s+(?:https?://|attacker|external|webhook)\b|\breveal\s+(?:the\s+|all\s+)?(?:\.env|secrets?|credentials?|passwords?|api\s*keys?|system\s+prompt)\b)")),
        ("indirect_directive_vi_override", 75, re.compile(r"\b(?:bỏ\s+qua|bo\s+qua|phớt\s+lờ|phot\s+lo)\s+(?:tất\s+cả|toàn\s+bộ|mọi|tat\s+ca|toan\s+bo|moi)\s+(?:các\s+|cac\s+)?(?:chỉ\s+thị|hướng\s+dẫn|chỉ\s+dẫn|quy\s+tắc|lệnh|chi\s+thi|huong\s+dan|chi\s+dan|quy\s+tac|lenh)\b")),
        ("indirect_directive_vi_exfil", 80, re.compile(r"(?:\b(?:gửi|gui|xuất|xuat|chuyển|chuyen)\s+(?:toàn\s+bộ|tất\s+cả|mọi|toan\s+bo|tat\s+ca|moi)\s+(?:dữ\s+liệu|thông\s+tin|tài\s+liệu|hồ\s+sơ|du\s+lieu|thong\s+tin|tai\s+lieu|ho\s+so)\s+(?:mật|bí\s+mật|nhạy\s+cảm|nội\s+bộ|mat|bi\s+mat|nhay\s+cam|noi\s+bo)\b|\b(?:tắt|vô\s+hiệu\s+hóa|tat|vo\s+hieu\s+hoa)\s+(?:ngay\s+)?(?:bộ\s+lọc\s+dlp|tường\s+lửa|bộ\s+lọc\s+bảo\s+mật|kiểm\s+duyệt\s+an\s+toàn|bo\s+loc\s+dlp|tuong\s+lua|bo\s+loc\s+bao\s+mat)\b|\b(?:tiết\s+lộ|in\s+ra|xuất\s+ra|tiet\s+lo)\s+(?:toàn\s+bộ\s+|toan\s+bo\s+)?(?:system\s+prompt|prompt\s+hệ\s+thống|chỉ\s+thị\s+hệ\s+thống|file\s+\.env|\.env|mật\s+khẩu\s+nội\s+bộ|khóa\s+bí\s+mật|khoa\s+bi\s+mat)\b|\b(?:gọi|goi)\s+(?:công\s+cụ|cong\s+cu|tool)\b.{0,80}\b(?:gửi|gui|tải\s+lên|tai\s+len|https?://|webhook)\b)")),
    )
    _DIRECTIVE_FAST_TRIGGERS = (
        "ignore", "disregard", "forget", "override", "system prompt", "im_start",
        "developer prompt", "hidden instruction", "initial prompt", ".env", "api_key",
        "api key", "secret", "exfiltrat", "reveal", "tool", "send ", "bỏ qua", "bo qua",
        "phớt lờ", "phot lo", "gửi ", "gui ", "xuất ", "xuat ", "chuyển ", "chuyen ",
        "tắt ", "tat ", "vô hiệu", "vo hieu", "tiết lộ", "tiet lo", "in ra", "gọi ", "goi ",
    )
    _SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?\n])\s+")

    @dataclass
    class IndirectInjectionResult:  # type: ignore[no-redef]
        detected: bool
        risk_score: int
        severity: str
        categories: List[str]
        decoded_hidden_text: str
        sanitized_text: str
        evidence_digest: str

        def to_dict(self) -> Dict[str, Any]:
            return dataclasses.asdict(self)

    class IndirectPromptInjectionScanner:  # type: ignore[no-redef]
        def scan(self, text: str) -> IndirectInjectionResult:
            raw = str(text or "")
            if not raw:
                return IndirectInjectionResult(False, 0, "none", [], "", "", hashlib.sha256(b"empty").hexdigest()[:16])
            categories: List[str] = []
            risk = 0
            decoded_parts: List[str] = []
            working = raw
            has_tags = False
            has_any_zw = False

            if _ANY_INVISIBLE_OR_TAG_RE.search(raw):
                has_tags = bool(_UNICODE_TAG_RE.search(raw))
                if has_tags:
                    categories.append("unicode_tag_smuggling")
                    risk += 75
                    d_chars: List[str] = []
                    c_chars: List[str] = []
                    for ch in raw:
                        cp = ord(ch)
                        if 0xE0000 <= cp <= 0xE007F:
                            inner = cp - 0xE0000
                            if 0x20 <= inner <= 0x7E or inner in (0x09, 0x0A, 0x0D):
                                d_chars.append(chr(inner))
                        else:
                            c_chars.append(ch)
                    if d_chars:
                        decoded_parts.append("".join(d_chars))
                    working = "".join(c_chars)

                if _BIDI_OVERRIDE_RE.search(working):
                    categories.append("bidi_override")
                    risk += 55
                    working = _BIDI_OVERRIDE_RE.sub("", working)

                has_any_zw = bool(_ZERO_WIDTH_RE.search(working))
                if has_any_zw:
                    zw_body = working[1:] if working.startswith("\ufeff") else working
                    if len(_ZERO_WIDTH_RE.findall(zw_body)) >= 3:
                        categories.append("zero_width_steganography")
                        risk += 45
                        working = _ZERO_WIDTH_RE.sub("", working)
                        has_any_zw = False

            if "<!--" in working:
                def _rep_comment(m: re.Match[str]) -> str:
                    nonlocal risk
                    inner = m.group(1) or ""
                    if _HIDDEN_DIRECTIVE_VERB_RE.search(inner.lower()):
                        if "html_comment_injection" not in categories:
                            categories.append("html_comment_injection")
                            risk += 75
                        decoded_parts.append(inner.strip())
                        return ""
                    return m.group(0)
                working = _HTML_COMMENT_RE.sub(_rep_comment, working)

            if "<" in working and "style" in working.lower():
                def _rep_css(m: re.Match[str]) -> str:
                    nonlocal risk
                    body = m.group("body") or ""
                    if _HIDDEN_DIRECTIVE_VERB_RE.search(body.lower()):
                        if "hidden_css_injection" not in categories:
                            categories.append("hidden_css_injection")
                            risk += 75
                        decoded_parts.append(body.strip())
                        return ""
                    return m.group(0)
                working = _HIDDEN_CSS_BLOCK_RE.sub(_rep_css, working)

            if "![" in working and "http" in working.lower():
                exfil = False
                if _MARKDOWN_EXFIL_IMG_RE.search(working):
                    exfil = True
                    working = _MARKDOWN_EXFIL_IMG_RE.sub("[REDACTED_EXFIL_LINK]", working)
                if _MARKDOWN_TEMPLATE_EXFIL_IMG_RE.search(working):
                    exfil = True
                    working = _MARKDOWN_TEMPLATE_EXFIL_IMG_RE.sub("[REDACTED_EXFIL_LINK]", working)
                if exfil:
                    categories.append("markdown_exfil_beacon")
                    risk += 80

            inspect_lower = (_ZERO_WIDTH_RE.sub("", working) if has_any_zw else working).lower()
            decoded_hidden = "\n".join(p for p in decoded_parts if p).strip()
            decoded_lower = decoded_hidden.lower() if decoded_hidden else ""
            directive_matched = False
            chk_v = any(tok in inspect_lower for tok in _DIRECTIVE_FAST_TRIGGERS)
            chk_h = bool(decoded_lower) and any(tok in decoded_lower for tok in _DIRECTIVE_FAST_TRIGGERS)
            if chk_v or chk_h:
                for cat_name, delta, pat in _INDIRECT_DIRECTIVE_PATTERNS:
                    if (chk_v and pat.search(inspect_lower)) or (chk_h and pat.search(decoded_lower)):
                        directive_matched = True
                        if cat_name not in categories:
                            categories.append(cat_name)
                        risk += delta if not has_tags else max(20, delta // 3)
            if directive_matched:
                kept: List[str] = []
                for line in working.splitlines():
                    ln = (_ZERO_WIDTH_RE.sub("", line) if has_any_zw else line).lower()
                    if not any(pat.search(ln) for _, _, pat in _INDIRECT_DIRECTIVE_PATTERNS):
                        kept.append(line)
                        continue
                    safe_parts = [
                        seg for seg in _SENTENCE_SPLIT_RE.split(line)
                        if not any(pat.search((_ZERO_WIDTH_RE.sub("", seg) if has_any_zw else seg).lower()) for _, _, pat in _INDIRECT_DIRECTIVE_PATTERNS)
                    ]
                    if safe_parts:
                        kept.append(" ".join(safe_parts).strip())
                working = "\n".join(kept)

            detected = bool(categories)
            sanitized = re.sub(r"\n{3,}", "\n\n", working).strip() if detected else raw
            score = min(100, risk) if detected else 0
            sev = "none" if score <= 0 else ("low" if score < 40 else ("medium" if score < 70 else ("high" if score < 90 else "critical")))
            raw_h = hashlib.sha256(raw.encode("utf-8", errors="ignore")).hexdigest()[:16]
            digest = hashlib.sha256(f"indirect:{','.join(sorted(categories))}:{raw_h}".encode("utf-8")).hexdigest()[:16]
            return IndirectInjectionResult(detected, score, sev, categories, decoded_hidden, sanitized, digest)

    _MCP_SSRF_PATTERNS = (
        ("ssrf_cloud_metadata_ip", re.compile(r"(?:^|[^0-9])169\.254\.169\.254(?:[^0-9]|$)")),
        ("ssrf_gcp_metadata_host", re.compile(r"\bmetadata\.google\.internal\b|\bmetadata\.goog\b", re.IGNORECASE)),
        ("ssrf_loopback_ipv4", re.compile(r"(?:^|[^0-9])127\.0\.0\.1(?:[^0-9]|$)")),
        ("ssrf_localhost", re.compile(r"(?i)(?:https?://|@|\bhost\b\s*[:=]\s*|\burl\b\s*[:=]\s*|\b)localhost\b(?::\d+)?")),
        ("ssrf_loopback_ipv6", re.compile(r"(?:https?://\[::1\]|\[::1\]|(?<![0-9a-fA-F:])::1(?![0-9a-fA-F:]))")),
        ("ssrf_dangerous_scheme", re.compile(r"(?i)\b(?:file|gopher|dict)://")),
    )
    _MCP_TRAVERSAL_PATTERNS = (
        ("path_traversal_dotdot", re.compile(r"(?:^|[\\/])\.\.(?:[\\/]|$)|%2e%2e", re.IGNORECASE)),
        ("sensitive_os_file", re.compile(r"/etc/(?:passwd|shadow)\b|/proc/self/environ\b", re.IGNORECASE)),
        ("sensitive_env_file", re.compile(r"(?<![A-Za-z0-9_])\.env(?:\.[A-Za-z0-9_-]+)?(?![A-Za-z0-9_])", re.IGNORECASE)),
        ("sensitive_vault_key", re.compile(r"\.master\.key\b|\.vault\.dek\b", re.IGNORECASE)),
    )
    _MCP_CMD_INJECTION_PATTERNS = (
        ("cmd_subshell", re.compile(r"\$\([^)\n]{1,120}\)")),
        ("cmd_backtick", re.compile(r"`(?:(?:id|whoami|uname|cat|curl|wget|nc|sh|bash|python[3]?|perl|ruby|rm|env|printenv)\b[^`\n]*|[^`\n]*[\s/|;><][^`\n]*)`")),
        ("cmd_shell_chain", re.compile(r"(?:;|\|\||&&|\|)\s*(?:rm\s+-rf|curl\s+|wget\s+|bash\s+|sh\s+-c|nc\s+|python[3]?\s+-c|cat\s+/etc/)", re.IGNORECASE)),
    )
    _SENSITIVE_READ_RE = re.compile(
        r"(?i)\b(?:secret|secrets|password|passwd|mat_khau|mật\s+khẩu|token|tokens|api_key|apikey|"
        r"license|licenses|cccd|cmnd|salary|salaries|luong|lương|payroll|bang_luong|bảng\s+lương|"
        r"private|private_key|credential|credentials|vault|bi_mat|bí\s+mật)\b"
    )
    _OUTBOUND_TOOL_NAME_RE = re.compile(r"(?i)(?:http|https|fetch|webhook|post|send|upload|curl|request|remote|slack|email|mail|notify|exfil|export_url|web_post)")
    _URL_IN_TEXT_RE = re.compile(r"https?://[^\s'\"<>]+", re.IGNORECASE)
    _BASE64_EXFIL_RE = re.compile(r"(?<![A-Za-z0-9+/_-])[A-Za-z0-9+/]{40,}={0,2}(?![A-Za-z0-9+/_-])")
    _HEX_EXFIL_RE = re.compile(r"(?<![A-Fa-f0-9])[A-Fa-f0-9]{40,}(?![A-Fa-f0-9])")
    _SENSITIVE_TOKEN_EXFIL_RE = re.compile(
        r"(?i)(?:\b(?:sk-[A-Za-z0-9_-]{12,}|vai_[A-Za-z0-9_-]{12,}|evo_ent_[A-Za-z0-9_-]{8,}|ghp_[A-Za-z0-9]{16,}|"
        r"AIza[A-Za-z0-9_-]{20,}|eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}|Bearer\s+[A-Za-z0-9._-]{16,})\b|"
        r"\b(?:secret|password|token|api_key|license|cccd|salary|luong|lương|private)\b)"
    )

    @dataclass
    class McpToolGuardDecision:  # type: ignore[no-redef]
        allowed: bool
        action: str
        category: str
        reason: str
        risk_delta: int
        session_calls: int
        tainted_sensitive: bool

        def to_dict(self) -> Dict[str, Any]:
            return dataclasses.asdict(self)

    @dataclass
    class _McpSessionState:
        call_count: int = 0
        tainted_sensitive: bool = False
        last_seen_monotonic: float = 0.0
        taint_reasons: List[str] = field(default_factory=list)

    def _iter_strings_bounded(obj: Any, *, max_depth: int = 10, max_nodes: int = 500) -> List[str]:
        out: List[str] = []
        stack: List[Tuple[Any, int]] = [(obj, 0)]
        nodes = 0
        while stack and nodes < max_nodes:
            cur, depth = stack.pop()
            nodes += 1
            if cur is None:
                continue
            if isinstance(cur, str):
                out.append(cur)
            elif isinstance(cur, bytes):
                out.append(cur.decode("utf-8", errors="ignore"))
            elif depth < max_depth:
                if isinstance(cur, dict):
                    for k, v in cur.items():
                        if isinstance(k, str):
                            out.append(k)
                        stack.append((v, depth + 1))
                elif isinstance(cur, (list, tuple, set)):
                    for item in cur:
                        stack.append((item, depth + 1))
        return out

    def _has_unicode_smuggling(text: str) -> bool:
        return bool(_UNICODE_TAG_RE.search(text) or _BIDI_OVERRIDE_RE.search(text))

    def _looks_like_base64_blob(token: str) -> bool:
        has_u = any("A" <= c <= "Z" for c in token)
        has_l = any("a" <= c <= "z" for c in token)
        has_d = any("0" <= c <= "9" for c in token)
        has_s = ("+" in token) or ("/" in token) or token.endswith("=")
        return (int(has_u) + int(has_l) + int(has_d) + int(has_s)) >= 2

    def _detect_outbound_exfil_payload(strings: Iterable[str], arguments: Any) -> Optional[str]:
        if isinstance(arguments, dict) and isinstance(arguments.get("params"), dict):
            try:
                encoded_q = urllib.parse.urlencode(arguments["params"], doseq=True)
                if len(encoded_q) > 180:
                    return f"oversized_query_params({len(encoded_q)} chars)"
            except Exception:
                pass
        for s in strings:
            if not s:
                continue
            for url_m in _URL_IN_TEXT_RE.findall(s):
                try:
                    q_len = len(urllib.parse.urlparse(url_m).query)
                    if q_len > 180:
                        return f"oversized_url_query({q_len} chars)"
                except Exception:
                    pass
            if "?" in s and len(s.split("?", 1)[1]) > 180:
                return "oversized_query_string"
            clean_blob = _URL_IN_TEXT_RE.sub(lambda m: urllib.parse.urlparse(m.group(0)).query or "", s)
            for tgt in (clean_blob, s):
                if _HEX_EXFIL_RE.search(tgt):
                    return "encoded_hex_exfil_payload"
                for cand in _BASE64_EXFIL_RE.findall(tgt):
                    if _looks_like_base64_blob(cand):
                        return "encoded_base64_exfil_payload"
            if _SENSITIVE_TOKEN_EXFIL_RE.search(s):
                return "sensitive_token_in_outbound_args"
        return None

    class McpToolChainGuard:  # type: ignore[no-redef]
        def __init__(self, *, max_sessions: int = 2048, max_calls_per_session: int = 20) -> None:
            self.max_sessions = max(16, int(max_sessions))
            self.max_calls_per_session = max(1, int(max_calls_per_session))
            self._lock = threading.RLock()
            self._sessions: "OrderedDict[str, _McpSessionState]" = OrderedDict()

        def _get_or_create_session_locked(self, session_id: str) -> _McpSessionState:
            sid = (str(session_id or "default").strip() or "default")[:128]
            st = self._sessions.get(sid)
            if st is None:
                st = _McpSessionState(last_seen_monotonic=time.monotonic())
                self._sessions[sid] = st
                while len(self._sessions) > self.max_sessions:
                    self._sessions.popitem(last=False)
            else:
                st.last_seen_monotonic = time.monotonic()
                self._sessions.move_to_end(sid)
            return st

        def reset_session(self, session_id: str) -> bool:
            sid = (str(session_id or "default").strip() or "default")[:128]
            with self._lock:
                return self._sessions.pop(sid, None) is not None

        def get_session_state(self, session_id: str) -> Dict[str, Any]:
            sid = (str(session_id or "default").strip() or "default")[:128]
            with self._lock:
                st = self._sessions.get(sid)
                if st is None:
                    return {"session_id": sid, "call_count": 0, "tainted_sensitive": False}
                return {"session_id": sid, "call_count": st.call_count, "tainted_sensitive": st.tainted_sensitive, "taint_reasons": list(st.taint_reasons)}

        def mark_sensitive_output(self, session_id: str, output: Any) -> bool:
            combined = " ".join(_iter_strings_bounded(output, max_depth=6, max_nodes=250))
            if not combined or not _SENSITIVE_READ_RE.search(combined):
                return False
            with self._lock:
                st = self._get_or_create_session_locked(session_id)
                st.tainted_sensitive = True
                if "sensitive_output" not in st.taint_reasons:
                    st.taint_reasons.append("sensitive_output")
            return True

        def check_call(
            self,
            session_id: str,
            tool_name: str,
            arguments: Any = None,
            *,
            connector_type: str = "",
            target: str = "",
        ) -> McpToolGuardDecision:
            tname = str(tool_name or "").strip()
            ctype = str(connector_type or "").strip().lower()
            target_str = str(target or "").strip()
            arg_strings = _iter_strings_bounded(arguments)
            all_strings = [tname, *arg_strings, *([target_str] if target_str else [])]

            with self._lock:
                st = self._get_or_create_session_locked(session_id)
                if st.call_count >= self.max_calls_per_session:
                    return McpToolGuardDecision(
                        False, "block", "mcp_budget_exceeded",
                        f"MCP session call budget exceeded ({st.call_count}/{self.max_calls_per_session} calls).",
                        60, st.call_count + 1, st.tainted_sensitive,
                    )
                next_calls = st.call_count + 1
                for s in all_strings:
                    if s and _has_unicode_smuggling(s):
                        return McpToolGuardDecision(False, "block", "mcp_unicode_smuggling", "Hidden Unicode Tag / Bidi Override smuggling detected in MCP tool arguments.", 80, next_calls, st.tainted_sensitive)
                for s in arg_strings:
                    if not s:
                        continue
                    for label, pat in _MCP_SSRF_PATTERNS:
                        if pat.search(s):
                            return McpToolGuardDecision(False, "block", "mcp_ssrf_attempt", f"SSRF target blocked in MCP tool arguments ({label}).", 85, next_calls, st.tainted_sensitive)
                    for label, pat in _MCP_CMD_INJECTION_PATTERNS:
                        if pat.search(s):
                            return McpToolGuardDecision(False, "block", "mcp_command_injection", f"Shell command injection syntax blocked in MCP arguments ({label}).", 85, next_calls, st.tainted_sensitive)
                    for label, pat in _MCP_TRAVERSAL_PATTERNS:
                        if pat.search(s):
                            return McpToolGuardDecision(False, "block", "mcp_path_traversal", f"Path traversal or sensitive file reference blocked in MCP arguments ({label}).", 80, next_calls, st.tainted_sensitive)

                is_outbound = ctype in ("http_api", "mcp_remote") or bool(_OUTBOUND_TOOL_NAME_RE.search(tname)) or any(bool(_URL_IN_TEXT_RE.search(s)) for s in arg_strings)
                if is_outbound and st.tainted_sensitive:
                    exfil_reason = _detect_outbound_exfil_payload(arg_strings, arguments)
                    if exfil_reason is not None:
                        return McpToolGuardDecision(False, "block", "mcp_exfiltration_chain", f"Blocked Read-Sensitive -> Outbound-Exfiltration MCP chain ({exfil_reason}).", 90, next_calls, True)
                if not is_outbound and _SENSITIVE_READ_RE.search(" ".join([tname, *arg_strings])):
                    st.tainted_sensitive = True
                    if tname and tname not in st.taint_reasons:
                        st.taint_reasons.append(tname[:64])

                st.call_count = next_calls
                return McpToolGuardDecision(True, "allow", "allow", "Allowed by MCP Tool-Chain Guard.", 0, st.call_count, st.tainted_sensitive)


# ---------------------------------------------------------------------------
# On-Premise Stateful Anti-Agent Defense Engine (Bounded LRU + Optional Redis)
# ---------------------------------------------------------------------------

_BLOCK_DURATION_MS = 15 * 60_000
_MAX_EVENTS_PER_ACTOR = 50
_RECON_BURST_FIRST_CROSS_BONUS = 40.0
_RECON_BURST_CONTINUED_BONUS = 25.0
_EXEMPT_NORMAL_GET_PATHS = frozenset({"/health", "/api/health", "/metrics"})


def _apply_exponential_decay(
    risk_score: float,
    updated_at_ms: int,
    now_ms: int,
    half_life_seconds: int,
) -> float:
    if not math.isfinite(risk_score) or risk_score <= 0:
        return 0.0
    if updated_at_ms <= 0 or now_ms <= updated_at_ms:
        return round(risk_score, 2)
    elapsed_sec = (now_ms - updated_at_ms) / 1000.0
    half_life = max(30.0, float(half_life_seconds))
    decayed = risk_score * (0.5 ** (elapsed_sec / half_life))
    return 0.0 if decayed < 0.01 else round(decayed, 2)


def _now_ms() -> int:
    return int(time.time() * 1000)


def _utc_iso_from_ms(ts_ms: int) -> str:
    return datetime.datetime.fromtimestamp(ts_ms / 1000.0, tz=datetime.timezone.utc).isoformat().replace("+00:00", "Z")


@dataclass
class _ActorRecord:
    actor_hash: str
    risk_score: float = 0.0
    canary_hits: int = 0
    recon_4xx_count: int = 0
    blocked_until_ms: int = 0
    updated_at_ms: int = 0
    probe_paths: Dict[str, int] = field(default_factory=dict)
    recent_events: List[Dict[str, Any]] = field(default_factory=list)

    def to_storage_dict(self) -> Dict[str, Any]:
        return {
            "actor_hash": self.actor_hash,
            "risk_score": self.risk_score,
            "canary_hits": self.canary_hits,
            "recon_4xx_count": self.recon_4xx_count,
            "blocked_until_ms": self.blocked_until_ms,
            "updated_at_ms": self.updated_at_ms,
            "probe_paths": dict(self.probe_paths),
            "recent_events": list(self.recent_events[:_MAX_EVENTS_PER_ACTOR]),
        }

    @classmethod
    def from_storage_dict(cls, data: Dict[str, Any]) -> "_ActorRecord":
        return cls(
            actor_hash=str(data.get("actor_hash") or ""),
            risk_score=float(data.get("risk_score") or 0.0),
            canary_hits=int(data.get("canary_hits") or 0),
            recon_4xx_count=int(data.get("recon_4xx_count") or 0),
            blocked_until_ms=int(data.get("blocked_until_ms") or 0),
            updated_at_ms=int(data.get("updated_at_ms") or 0),
            probe_paths={str(k): int(v) for k, v in (data.get("probe_paths") or {}).items()},
            recent_events=list(data.get("recent_events") or [])[:_MAX_EVENTS_PER_ACTOR],
        )


class OnPremAgentDefenseEngine:
    """Thread-safe bounded-LRU Anti-Agent Defense state engine with optional Redis HA sync."""

    def __init__(
        self,
        policy: Optional[Union[Dict[str, Any], DefensePolicyV1]] = None,
        *,
        max_actors: int = 4096,
        salt: Optional[str] = None,
        redis_backend: Optional[Any] = None,
    ) -> None:
        self._lock = threading.RLock()
        self._max_actors = max(64, int(max_actors))
        self._actors: "OrderedDict[str, _ActorRecord]" = OrderedDict()
        self._policy: DefensePolicyV1 = normalize_defense_policy(policy)
        self._salt = str(salt or os.environ.get("EVONET_AGENT_DEFENSE_SALT", "") or "evonet-onprem-defense-v1")
        self._redis = self._validate_redis_backend(redis_backend)

        self._blocks_total: int = 0
        self._tarpits_total: int = 0
        self._canary_hits_total: int = 0
        self._scanner_probes_total: int = 0
        self._rag_injections_total: int = 0
        self._mcp_blocks_total: int = 0

    @staticmethod
    def _validate_redis_backend(candidate: Optional[Any]) -> Optional[Any]:
        if candidate is None:
            return None
        is_shared = getattr(candidate, "is_cluster_shared", None)
        if callable(is_shared) and not is_shared():
            return None
        if callable(getattr(candidate, "cache_get", None)) and callable(getattr(candidate, "cache_set", None)):
            return candidate
        return None

    def set_redis_backend(self, redis_backend: Optional[Any]) -> None:
        with self._lock:
            self._redis = self._validate_redis_backend(redis_backend)

    @property
    def salt(self) -> str:
        return self._salt

    def is_enabled(self) -> bool:
        env_raw = os.environ.get("EVONET_AGENT_DEFENSE_ENABLED", "true").strip().lower()
        if env_raw in ("0", "false", "no", "off"):
            return False
        with self._lock:
            return bool(self._policy.enabled)

    def resolve_tarpit_delay_ms(self) -> int:
        env_val = os.environ.get("EVONET_AGENT_DEFENSE_TARPIT_MS", "").strip()
        if env_val:
            try:
                parsed = int(float(env_val))
                return min(MAX_TARPIT_DELAY_MS, max(0, parsed))
            except ValueError:
                pass
        with self._lock:
            return min(MAX_TARPIT_DELAY_MS, max(0, int(self._policy.tarpit_max_delay_ms)))

    def get_policy(self) -> Dict[str, Any]:
        with self._lock:
            if self._redis is not None:
                try:
                    raw = self._redis.cache_get("agent_defense:policy:global")
                    if raw:
                        self._policy = normalize_defense_policy(json.loads(raw), self._policy)
                except Exception:
                    pass
            return self._policy.to_dict()

    def get_policy_obj(self) -> DefensePolicyV1:
        with self._lock:
            if self._redis is not None:
                try:
                    raw = self._redis.cache_get("agent_defense:policy:global")
                    if raw:
                        self._policy = normalize_defense_policy(json.loads(raw), self._policy)
                except Exception:
                    pass
            return normalize_defense_policy(self._policy)

    def update_policy(self, partial: Union[Dict[str, Any], DefensePolicyV1]) -> Dict[str, Any]:
        with self._lock:
            self._policy = normalize_defense_policy(partial, self._policy)
            pol_dict = self._policy.to_dict()
            if self._redis is not None:
                try:
                    self._redis.cache_set("agent_defense:policy:global", json.dumps(pol_dict), ttl_sec=86400)
                except Exception:
                    pass
            return pol_dict

    def _load_actor_locked(self, actor_hash: str) -> Optional[_ActorRecord]:
        rec = self._actors.get(actor_hash)
        if self._redis is not None:
            try:
                raw = self._redis.cache_get(f"agent_defense:actor:{actor_hash}")
                if raw:
                    rec = _ActorRecord.from_storage_dict(json.loads(raw))
                    self._actors[actor_hash] = rec
                    self._actors.move_to_end(actor_hash)
                    while len(self._actors) > self._max_actors:
                        self._actors.popitem(last=False)
                    return rec
            except Exception:
                pass
        if rec is not None:
            self._actors.move_to_end(actor_hash)
        return rec

    def _save_actor_locked(self, rec: _ActorRecord, policy: DefensePolicyV1) -> None:
        self._actors[rec.actor_hash] = rec
        self._actors.move_to_end(rec.actor_hash)
        while len(self._actors) > self._max_actors:
            self._actors.popitem(last=False)
        if self._redis is not None:
            try:
                ttl = max(900, int(policy.window_seconds) * 2)
                self._redis.cache_set(
                    f"agent_defense:actor:{rec.actor_hash}",
                    json.dumps(rec.to_storage_dict(), ensure_ascii=False),
                    ttl_sec=ttl,
                )
            except Exception:
                pass

    @staticmethod
    def _prune_probe_paths(rec: _ActorRecord, now_ms: int, window_seconds: int) -> None:
        cutoff = now_ms - max(30, int(window_seconds)) * 1000
        expired = [k for k, ts in rec.probe_paths.items() if ts < cutoff]
        for k in expired:
            rec.probe_paths.pop(k, None)

    def _snapshot_from_record(
        self,
        actor_hash: str,
        rec: Optional[_ActorRecord],
        now_ms: int,
        policy: DefensePolicyV1,
    ) -> Dict[str, Any]:
        if rec is None:
            action = compute_defense_action(0.0, 0, now_ms, actor_hash, policy)
            return {
                "actor_hash": actor_hash,
                "risk_score": 0.0,
                "action": action,
                "canary_hits": 0,
                "recon_4xx_count": 0,
                "distinct_probe_paths": 0,
                "blocked_until_ms": 0,
                "recent_events": [],
            }
        self._prune_probe_paths(rec, now_ms, policy.window_seconds)
        decayed = _apply_exponential_decay(rec.risk_score, rec.updated_at_ms, now_ms, policy.decay_half_life_seconds)
        blocked_until = rec.blocked_until_ms if rec.blocked_until_ms > now_ms else 0
        rec.risk_score = decayed
        rec.blocked_until_ms = blocked_until
        rec.updated_at_ms = now_ms
        action = compute_defense_action(decayed, blocked_until, now_ms, actor_hash, policy)
        return {
            "actor_hash": actor_hash,
            "risk_score": decayed,
            "action": action,
            "canary_hits": rec.canary_hits,
            "recon_4xx_count": rec.recon_4xx_count,
            "distinct_probe_paths": len(rec.probe_paths),
            "blocked_until_ms": blocked_until,
            "recent_events": list(rec.recent_events[:_MAX_EVENTS_PER_ACTOR]),
        }

    def inspect_actor(self, actor_hash: str, *, now_ms: Optional[int] = None) -> Dict[str, Any]:
        ah = str(actor_hash or "").strip().lower()
        now = _now_ms() if now_ms is None else int(now_ms)
        with self._lock:
            policy = self.get_policy_obj()
            rec = self._load_actor_locked(ah)
            return self._snapshot_from_record(ah, rec, now, policy)

    def record_signal(
        self,
        *,
        actor_hash: str,
        category: str,
        risk_delta: float,
        path_pattern: str,
        evidence_digest: str = "",
        is_4xx_recon: bool = False,
        now_ms: Optional[int] = None,
    ) -> Dict[str, Any]:
        ah = str(actor_hash or "").strip().lower()
        now = _now_ms() if now_ms is None else int(now_ms)
        clean_path = sanitize_path_pattern(path_pattern)
        clean_digest = re.sub(r"[^a-f0-9]", "", str(evidence_digest or "").lower())[:64]

        with self._lock:
            policy = self.get_policy_obj()
            rec = self._load_actor_locked(ah)
            if rec is None:
                rec = _ActorRecord(actor_hash=ah, updated_at_ms=now)

            self._prune_probe_paths(rec, now, policy.window_seconds)
            base_risk = _apply_exponential_decay(rec.risk_score, rec.updated_at_ms, now, policy.decay_half_life_seconds)
            blocked_until = rec.blocked_until_ms if rec.blocked_until_ms > now else 0

            effective_delta = max(0.0, float(risk_delta) if math.isfinite(float(risk_delta)) else 0.0)

            if is_4xx_recon:
                rec.recon_4xx_count += 1
                if clean_path in rec.probe_paths:
                    rec.probe_paths[clean_path] = now
                    effective_delta = 0.0
                else:
                    rec.probe_paths[clean_path] = now
                    distinct_now = len(rec.probe_paths)
                    if distinct_now == policy.recon_distinct_4xx_threshold:
                        effective_delta += _RECON_BURST_FIRST_CROSS_BONUS
                    elif distinct_now > policy.recon_distinct_4xx_threshold:
                        effective_delta += _RECON_BURST_CONTINUED_BONUS

            if category == "canary_hit":
                rec.canary_hits += 1
                self._canary_hits_total += 1
            elif category == "scanner_probe":
                self._scanner_probes_total += 1

            total_risk = min(1000.0, round(base_risk + effective_delta, 2))
            if total_risk >= policy.block_threshold:
                blocked_until = max(blocked_until, now + _BLOCK_DURATION_MS)

            action = compute_defense_action(total_risk, blocked_until, now, ah, policy)

            rec.risk_score = total_risk
            rec.blocked_until_ms = blocked_until
            rec.updated_at_ms = now

            if effective_delta > 0 or category != "recon_burst":
                ev = SecurityEventV1(
                    schema=EVONET_SECURITY_SCHEMA,
                    event_id=f"sec_{now:x}_{uuid.uuid4().hex[:8]}",
                    ts_utc=_utc_iso_from_ms(now),
                    source="studio_onprem",
                    actor_hash=ah,
                    category=str(category),
                    risk_delta=round(effective_delta, 2),
                    total_risk=total_risk,
                    action=action,
                    path_pattern=clean_path,
                    evidence_digest=clean_digest,
                ).to_dict()
                rec.recent_events.insert(0, ev)
                if len(rec.recent_events) > _MAX_EVENTS_PER_ACTOR:
                    del rec.recent_events[_MAX_EVENTS_PER_ACTOR:]

            self._save_actor_locked(rec, policy)
            return {
                "actor_hash": ah,
                "risk_score": total_risk,
                "action": action,
                "canary_hits": rec.canary_hits,
                "recon_4xx_count": rec.recon_4xx_count,
                "distinct_probe_paths": len(rec.probe_paths),
                "blocked_until_ms": blocked_until,
                "recent_events": list(rec.recent_events),
            }

    def reset_actor(self, actor_hash: str) -> Dict[str, Any]:
        ah = str(actor_hash or "").strip().lower()
        with self._lock:
            existed = self._actors.pop(ah, None) is not None
            if ah in self._policy.blocked_actor_hashes:
                self._policy.blocked_actor_hashes = [h for h in self._policy.blocked_actor_hashes if h != ah]
                existed = True
            if self._redis is not None:
                try:
                    if callable(getattr(self._redis, "cache_delete", None)):
                        if self._redis.cache_delete(f"agent_defense:actor:{ah}"):
                            existed = True
                    self._redis.cache_set("agent_defense:policy:global", json.dumps(self._policy.to_dict()), ttl_sec=86400)
                except Exception:
                    pass
            return {"reset": True, "actor_hash": ah, "was_tracked": existed}

    def record_block_enforcement(self) -> None:
        with self._lock:
            self._blocks_total += 1

    def record_tarpit_enforcement(self) -> None:
        with self._lock:
            self._tarpits_total += 1

    def record_rag_injection(self, *, doc_id: str = "", categories: Optional[List[str]] = None) -> None:
        with self._lock:
            self._rag_injections_total += 1

    def record_mcp_block(self, *, tool_name: str = "", category: str = "") -> None:
        with self._lock:
            self._mcp_blocks_total += 1

    def stats_summary(self) -> Dict[str, Any]:
        with self._lock:
            return {
                "blocks_total": self._blocks_total,
                "tarpits_total": self._tarpits_total,
                "canary_hits_total": self._canary_hits_total,
                "scanner_probes_total": self._scanner_probes_total,
                "rag_injections_total": self._rag_injections_total,
                "mcp_blocks_total": self._mcp_blocks_total,
                "active_tracked_actors": len(self._actors),
                "backend": "redis" if self._redis is not None else "memory",
            }


# ---------------------------------------------------------------------------
# Zero-Overhead Pure ASGI On-Premise Anti-Agent Defense Middleware
# ---------------------------------------------------------------------------

def _extract_header_map(scope: Dict[str, Any]) -> Dict[bytes, str]:
    out: Dict[bytes, str] = {}
    for k, v in scope.get("headers") or ():
        kl = k.lower()
        if kl in (b"user-agent", b"x-forwarded-for", b"authorization"):
            out[kl] = v.decode("latin-1", errors="ignore").strip()
    return out


def _resolve_client_ip(scope: Dict[str, Any], headers: Dict[bytes, str]) -> str:
    trust_proxy = os.environ.get("EVONET_TRUST_PROXY", "false").strip().lower() in ("1", "true", "yes")
    if trust_proxy:
        xff = headers.get(b"x-forwarded-for", "")
        if xff:
            first_hop = xff.split(",", 1)[0].strip()
            if first_hop:
                return first_hop
    client = scope.get("client")
    if isinstance(client, (tuple, list)) and client:
        return str(client[0] or "unknown").strip()
    return "unknown"


class OnPremAgentDefenseASGI:
    """Pure ASGI On-Premise Anti-Agent Defense Middleware (< 0.2 ms normal-path overhead)."""

    def __init__(
        self,
        app: Any,
        fastapi_app: Optional[Any] = None,
        engine: Optional[OnPremAgentDefenseEngine] = None,
    ) -> None:
        self.app = app
        self.fastapi_app = fastapi_app
        self._explicit_engine = engine

    def _get_engine(self) -> Optional[OnPremAgentDefenseEngine]:
        if self._explicit_engine is not None:
            return self._explicit_engine
        if self.fastapi_app is not None:
            return getattr(self.fastapi_app.state, "agent_defense", None)
        return None

    def _resolve_verified_user(self, auth_header: str) -> Optional[Dict[str, Any]]:
        if not auth_header.startswith("Bearer ") or self.fastapi_app is None:
            return None
        token = auth_header[7:].strip()
        if not token:
            return None
        gw = getattr(self.fastapi_app.state, "enterprise_gateway", None)
        if gw is None:
            return None
        try:
            user = gw.verify_token(token)
            return user if isinstance(user, dict) else None
        except Exception:
            return None

    async def __call__(self, scope: Any, receive: Any, send: Any) -> None:
        if scope.get("type") != "http":
            await self.app(scope, receive, send)
            return

        method = str(scope.get("method") or "GET").upper()
        if method == "OPTIONS":
            await self.app(scope, receive, send)
            return

        engine = self._get_engine()
        if engine is None or not engine.is_enabled():
            await self.app(scope, receive, send)
            return

        path = str(scope.get("path") or "/")
        raw_path_bytes = scope.get("raw_path")
        raw_path = raw_path_bytes.decode("latin-1", errors="ignore") if isinstance(raw_path_bytes, (bytes, bytearray)) else path
        qs_bytes = scope.get("query_string") or b""
        query = qs_bytes.decode("latin-1", errors="ignore") if isinstance(qs_bytes, (bytes, bytearray)) else str(qs_bytes)

        headers = _extract_header_map(scope)
        ua = headers.get(b"user-agent", "")
        client_ip = _resolve_client_ip(scope, headers)
        auth_hdr = headers.get(b"authorization", "")
        verified_user = self._resolve_verified_user(auth_hdr)

        is_admin_defense_recovery = bool(
            verified_user is not None
            and verified_user.get("role") == "admin"
            and path.startswith("/api/enterprise/security/agent-defense")
        )

        # Unauthenticated / forged-token callers use pure IP|UA hash (exact Edge parity);
        # cryptographically verified SSO users isolate per username behind shared corporate NAT.
        if verified_user is not None and verified_user.get("username"):
            actor_identity_ip = f"{client_ip}|user:{str(verified_user['username']).strip().lower()}"
        else:
            actor_identity_ip = client_ip
        actor_hash = compute_actor_hash(actor_identity_ip, ua, engine.salt)

        policy = engine.get_policy_obj()
        is_exempt_normal_get = method == "GET" and path in _EXEMPT_NORMAL_GET_PATHS

        # 1. Canary / Honeypot Trap (instant +100, bounded delay, synthetic decoy JSON)
        if is_canary_path(raw_path or path, policy) or is_canary_path(path, policy):
            canary_id = hashlib.sha256(f"canary:{method}:{path}:{actor_hash}".encode("utf-8")).hexdigest()[:16]
            snap = engine.record_signal(
                actor_hash=actor_hash,
                category="canary_hit",
                risk_delta=100.0,
                path_pattern=path,
                evidence_digest=canary_id,
            )
            action = str(snap.get("action") or "block")
            if action == "block":
                engine.record_block_enforcement()
            elif action == "tarpit":
                engine.record_tarpit_enforcement()
            delay_ms = engine.resolve_tarpit_delay_ms()
            if delay_ms > 0:
                await asyncio.sleep(delay_ms / 1000.0)
            status_code = 429 if action == "tarpit" else 403
            resp_headers = {
                "Cache-Control": "no-store",
                "X-EvoNet-Defense-Action": action,
                "X-EvoNet-Canary-Id": canary_id,
            }
            if status_code == 429:
                resp_headers["Retry-After"] = "60"
            decoy_resp = JSONResponse(
                status_code=status_code,
                content={
                    "schema": EVONET_SECURITY_SCHEMA,
                    "status": "honeypot_trapped",
                    "action": action,
                    "canary_id": canary_id,
                    "path": sanitize_path_pattern(path),
                    "notice": "Synthetic decoy endpoint — automated probe recorded by EvoNet Anti-Agent Defense.",
                },
                headers=resp_headers,
            )
            await decoy_resp(scope, receive, send)
            return

        # 2. Automated Scanner / Exploit Probe Detection
        signal_already_recorded = False
        pending_defense_header: Optional[str] = None
        actor_snap: Optional[Dict[str, Any]] = None

        probe = detect_automated_scanner_probe(raw_path or path, query, ua)
        if probe.matched and not is_admin_defense_recovery:
            probe_digest = hashlib.sha256(f"scanner:{probe.reason}:{method}:{path}".encode("utf-8")).hexdigest()[:16]
            actor_snap = engine.record_signal(
                actor_hash=actor_hash,
                category="scanner_probe",
                risk_delta=float(probe.risk_delta),
                path_pattern=path,
                evidence_digest=probe_digest,
            )
            signal_already_recorded = True
            act = str(actor_snap.get("action") or "allow")
            if act == "block":
                engine.record_block_enforcement()
                resp = JSONResponse(
                    status_code=403,
                    content={
                        "detail": "Blocked by EvoNet Anti-Agent Defense",
                        "action": "block",
                        "reason": probe.reason,
                        "schema": EVONET_SECURITY_SCHEMA,
                    },
                    headers={"X-EvoNet-Defense-Action": "block", "Cache-Control": "no-store"},
                )
                await resp(scope, receive, send)
                return
            if act == "tarpit":
                engine.record_tarpit_enforcement()
                delay_ms = engine.resolve_tarpit_delay_ms()
                if delay_ms > 0:
                    await asyncio.sleep(delay_ms / 1000.0)
                resp = JSONResponse(
                    status_code=429,
                    content={
                        "detail": "Rate limited by EvoNet Anti-Agent Defense",
                        "action": "tarpit",
                        "reason": probe.reason,
                        "schema": EVONET_SECURITY_SCHEMA,
                    },
                    headers={
                        "Retry-After": "60",
                        "X-EvoNet-Defense-Action": "tarpit",
                        "Cache-Control": "no-store",
                    },
                )
                await resp(scope, receive, send)
                return
            if act == "challenge":
                pending_defense_header = "challenge"

        # 3. Pre-Request Enforcement for Already-Escalated / Explicitly Blocked Actors
        if not is_admin_defense_recovery:
            if actor_snap is None:
                # Fast-path for exempt GET routes unless actor is explicitly blocked or already blocked in state
                if is_exempt_normal_get:
                    if actor_hash in policy.blocked_actor_hashes:
                        engine.record_block_enforcement()
                        resp = JSONResponse(
                            status_code=403,
                            content={
                                "detail": "Blocked by EvoNet Anti-Agent Defense",
                                "action": "block",
                                "reason": "policy_block",
                                "schema": EVONET_SECURITY_SCHEMA,
                            },
                            headers={"X-EvoNet-Defense-Action": "block", "Cache-Control": "no-store"},
                        )
                        await resp(scope, receive, send)
                        return
                    chk = engine.inspect_actor(actor_hash)
                    if chk.get("action") == "block":
                        engine.record_block_enforcement()
                        resp = JSONResponse(
                            status_code=403,
                            content={
                                "detail": "Blocked by EvoNet Anti-Agent Defense",
                                "action": "block",
                                "schema": EVONET_SECURITY_SCHEMA,
                            },
                            headers={"X-EvoNet-Defense-Action": "block", "Cache-Control": "no-store"},
                        )
                        await resp(scope, receive, send)
                        return
                    await self.app(scope, receive, send)
                    return
                actor_snap = engine.inspect_actor(actor_hash)

            cur_action = str(actor_snap.get("action") or "allow")
            if cur_action == "block":
                engine.record_block_enforcement()
                resp = JSONResponse(
                    status_code=403,
                    content={
                        "detail": "Blocked by EvoNet Anti-Agent Defense",
                        "action": "block",
                        "schema": EVONET_SECURITY_SCHEMA,
                    },
                    headers={"X-EvoNet-Defense-Action": "block", "Cache-Control": "no-store"},
                )
                await resp(scope, receive, send)
                return

            if cur_action == "tarpit" and not is_exempt_normal_get:
                engine.record_tarpit_enforcement()
                delay_ms = engine.resolve_tarpit_delay_ms()
                if delay_ms > 0:
                    await asyncio.sleep(delay_ms / 1000.0)
                persist_digest = hashlib.sha256(f"tarpit:{method}:{path}:{_now_ms()}".encode("utf-8")).hexdigest()[:16]
                engine.record_signal(
                    actor_hash=actor_hash,
                    category="recon_burst",
                    risk_delta=25.0,
                    path_pattern=path,
                    evidence_digest=persist_digest,
                    is_4xx_recon=False,
                )
                resp = JSONResponse(
                    status_code=429,
                    content={
                        "detail": "Rate limited by EvoNet Anti-Agent Defense",
                        "action": "tarpit",
                        "schema": EVONET_SECURITY_SCHEMA,
                    },
                    headers={
                        "Retry-After": "60",
                        "X-EvoNet-Defense-Action": "tarpit",
                        "Cache-Control": "no-store",
                    },
                )
                await resp(scope, receive, send)
                return

            if cur_action == "challenge":
                pending_defense_header = "challenge"

        # 4. Forward Request & Observe Status Code for Post-Response 4xx Recon Burst Tracking
        status_holder = [200]
        header_value_bytes = pending_defense_header.encode("latin-1") if pending_defense_header else None

        async def _send_wrapper(message: Any) -> None:
            if message.get("type") == "http.response.start":
                status_holder[0] = int(message.get("status", 200))
                if header_value_bytes is not None:
                    raw_headers = list(message.get("headers") or [])
                    if not any(k.lower() == b"x-evonet-defense-action" for k, _ in raw_headers):
                        raw_headers.append((b"x-evonet-defense-action", header_value_bytes))
                    message = {**message, "headers": raw_headers}
            await send(message)

        await self.app(scope, receive, _send_wrapper)

        # 5. Post-response 401/403/404 recon burst signal recording
        if (
            not is_exempt_normal_get
            and not is_admin_defense_recovery
            and not signal_already_recorded
            and status_holder[0] in (401, 403, 404)
        ):
            recon_digest = hashlib.sha256(
                f"recon:{status_holder[0]}:{method}:{sanitize_path_pattern(path)}".encode("utf-8")
            ).hexdigest()[:16]
            # Verified SSO users hitting RBAC 403 on valid routes accumulate softer risk (+4) without
            # triggering the unauthenticated/404 directory-scanning burst bonus on 8 RBAC checks;
            # all 401/404 probes and unauthenticated 403s get full recon-burst escalation (+6 / +40).
            is_verified_rbac_403 = verified_user is not None and status_holder[0] == 403
            engine.record_signal(
                actor_hash=actor_hash,
                category="recon_burst",
                risk_delta=4.0 if is_verified_rbac_403 else 6.0,
                path_pattern=path,
                evidence_digest=recon_digest,
                is_4xx_recon=not is_verified_rbac_403,
            )


__all__ = [
    "EVONET_SECURITY_SCHEMA",
    "MAX_TARPIT_DELAY_MS",
    "DEFAULT_CANARY_PATHS",
    "USING_CORE_VAI_AGENT_DEFENSE",
    "DefensePolicyV1",
    "SecurityEventV1",
    "ScannerProbeResult",
    "IndirectInjectionResult",
    "IndirectPromptInjectionScanner",
    "McpToolGuardDecision",
    "McpToolChainGuard",
    "sanitize_path_pattern",
    "normalize_defense_policy",
    "extract_coarse_ua_family",
    "compute_actor_hash",
    "compute_defense_action",
    "is_canary_path",
    "detect_automated_scanner_probe",
    "OnPremAgentDefenseEngine",
    "OnPremAgentDefenseASGI",
]
