"""Ed25519 (v3) Cryptographic License Signing/Verification & Persistent Floating Node ID.

Complements legacy RFC 5114 Schnorr v2 licensing with fast, constant-time Ed25519
signatures (`cryptography.hazmat.primitives.asymmetric.ed25519`) and container/cloud-friendly
node binding (`node_id` / `org_floating` instead of fragile MAC addresses).

Domain separation guarantees CRL envelopes can never be replayed as license keys:
- License signing domain : `evonet-license-ed25519-v3:`
- CRL signing domain     : `evonet-crl-ed25519-v3:`
"""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import secrets
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey,
    Ed25519PublicKey,
)

ED25519_KEY_DOMAIN = b"evonet-ed25519-key-v3:"
ED25519_LICENSE_DOMAIN = b"evonet-license-ed25519-v3:"
ED25519_CRL_DOMAIN = b"evonet-crl-ed25519-v3:"
VALID_BINDING_MODES = frozenset({"mac", "node_id", "org_floating"})


def canonical_json_bytes(data: Dict[str, Any]) -> bytes:
    """Deterministic UTF-8 JSON representation matching TypeScript `canonicalJson`."""
    return json.dumps(data, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def derive_ed25519_seed(secret: str) -> bytes:
    """Derive a deterministic 32-byte Ed25519 private seed from a master secret."""
    return hashlib.sha256(ED25519_KEY_DOMAIN + str(secret).encode("utf-8")).digest()


def derive_ed25519_keypair(secret: str) -> Tuple[Ed25519PrivateKey, str]:
    """Return `(private_key, raw_32byte_public_key_hex)` derived deterministically from `secret`."""
    priv = Ed25519PrivateKey.from_private_bytes(derive_ed25519_seed(secret))
    pub_bytes = priv.public_key().public_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PublicFormat.Raw,
    )
    return priv, pub_bytes.hex()


def get_or_create_node_id(state_dir: Optional[Path] = None) -> str:
    """Return a persistent container/cloud-safe Node ID (`evn-node-<32hex>`) stored under `data/.node_id`."""
    env_override = os.environ.get("EVONET_NODE_ID", "").strip()
    if env_override:
        return env_override
    base = Path(state_dir) if state_dir is not None else Path(os.environ.get("EVONET_DATA_DIR", "data")).resolve()
    node_file = base / ".node_id"
    try:
        if node_file.is_file():
            existing = node_file.read_text(encoding="utf-8").strip()
            if existing and len(existing) >= 12:
                return existing
    except OSError:
        pass
    new_id = f"evn-node-{secrets.token_hex(16)}"
    try:
        base.mkdir(parents=True, exist_ok=True)
        tmp = node_file.with_suffix(".tmp")
        tmp.write_text(new_id, encoding="utf-8")
        try:
            os.chmod(tmp, 0o600)
        except OSError:
            pass
        os.replace(tmp, node_file)
    except OSError:
        pass
    return new_id


def sign_ed25519_envelope(
    secret: str,
    payload: Dict[str, Any],
    *,
    is_crl: bool = False,
) -> Dict[str, Any]:
    """Sign a v3 Ed25519 license or CRL envelope with strict cryptographic domain separation."""
    priv, pub_hex = derive_ed25519_keypair(secret)
    domain = ED25519_CRL_DOMAIN if is_crl else ED25519_LICENSE_DOMAIN
    msg = domain + canonical_json_bytes(payload)
    sig_hex = priv.sign(msg).hex()
    env: Dict[str, Any] = {
        "version": 3,
        "scheme": "ed25519-v3",
        "envelope_type": "crl" if is_crl else "license",
        "payload": payload,
        "signature": {
            "sig": sig_hex,
            "pub": pub_hex,
        },
    }
    return env


def verify_ed25519_envelope_raw(
    envelope: Dict[str, Any],
    *,
    expected_public_key_hex: str,
    expect_crl: bool = False,
) -> Tuple[bool, Any]:
    """Verify an Ed25519 v3 envelope signature and public key pinning (constant-time)."""
    if not isinstance(envelope, dict) or envelope.get("scheme") != "ed25519-v3":
        return False, "Not an ed25519-v3 envelope."
    env_type = str(envelope.get("envelope_type") or "license").strip().lower()
    if expect_crl and env_type != "crl":
        return False, "Envelope is not a signed Ed25519 CRL."
    if not expect_crl and env_type == "crl":
        return False, "Invalid License Key: CRL revocation documents cannot be used as Enterprise licenses."

    payload = envelope.get("payload")
    sig = envelope.get("signature")
    if not isinstance(payload, dict) or not isinstance(sig, dict):
        return False, "Invalid Ed25519 envelope structure."

    sig_hex = str(sig.get("sig") or "").strip().lower()
    pub_hex = str(sig.get("pub") or "").strip().lower()
    exp_pub = str(expected_public_key_hex or "").strip().lower()
    if len(pub_hex) != 64 or len(sig_hex) != 128:
        return False, "Malformed Ed25519 public key or signature length."
    if not exp_pub or not hmac.compare_digest(pub_hex, exp_pub):
        return False, "Invalid License Signature: Ed25519 public key mismatch."

    try:
        pub_key = Ed25519PublicKey.from_public_bytes(bytes.fromhex(pub_hex))
        sig_bytes = bytes.fromhex(sig_hex)
    except ValueError:
        return False, "Invalid Ed25519 hexadecimal encoding."

    domain = ED25519_CRL_DOMAIN if expect_crl else ED25519_LICENSE_DOMAIN
    msg = domain + canonical_json_bytes(payload)
    try:
        pub_key.verify(sig_bytes, msg)
    except InvalidSignature:
        return False, "Invalid License Signature: Ed25519 verification failed (tampered payload)."
    return True, payload
