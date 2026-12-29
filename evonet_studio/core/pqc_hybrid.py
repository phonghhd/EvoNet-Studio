"""Post-Quantum Hybrid Cryptography Layer for EvoNet-Studio (NIST FIPS 203 & FIPS 204).

Bit-for-bit interoperable with:
- `vietnamese_ai.crypto.pqc` (delegates directly when available in `vietnamese-ai`)
- `evonet-studio-portal` (`src/crypto/pqc.ts` using `@noble/post-quantum` + WebCrypto)
- `evonet-desktop` (`crates/evonet-core/src/pqc.rs` using `fips203` + `fips204` + `ed25519-dalek` + `x25519-dalek`)

Standards:
- **Signatures (`pqc-hybrid-v4`)**: Hybrid `Ed25519` (RFC 8032) + `ML-DSA-65` (NIST FIPS 204, Security Level 3)
- **Key Exchange & E2EE (`X25519-MLKEM768-HKDF-SHA256-AES256GCM`)**: Hybrid `X25519` + `ML-KEM-768` (NIST FIPS 203)
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import secrets
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

PQC_E2EE_ALLOWED_KEYS = frozenset(
    {
        "version",
        "alg",
        "key_id",
        "ephemeral_x25519_pk",
        "mlkem768_ct",
        "nonce",
        "ciphertext",
        "aad",
    }
)


def _validate_pqc_e2ee_envelope_strict(envelope: Dict[str, Any]) -> None:
    """Validate strict PQC E2EE envelope schema (version == 1 and allowlisted top-level keys only)."""
    if not isinstance(envelope, dict):
        raise ValueError("Invalid PQC E2EE envelope: expected JSON object.")
    unexpected_keys = sorted(set(envelope.keys()) - PQC_E2EE_ALLOWED_KEYS)
    if unexpected_keys:
        raise ValueError(f"Unexpected top-level keys in PQC E2EE envelope: {unexpected_keys}")
    ver = envelope.get("version")
    if type(ver) is not int or ver != 1:
        raise ValueError(f"Unsupported PQC E2EE envelope version: {ver!r}")


try:
    from vietnamese_ai.crypto.pqc import (  # type: ignore
        ED25519_KEY_DOMAIN,
        HYBRID_KEM_HKDF_INFO,
        HYBRID_KEM_SALT_DOMAIN,
        MLDSA65_KEY_DOMAIN,
        MLKEM768_KEM_KEY_DOMAIN,
        PQC_DOMAIN_MAP,
        PQC_E2EE_ALG,
        PQC_HYBRID_ALGORITHMS,
        PQC_HYBRID_SCHEME,
        THONG_SO_PQC_HYBRID,
        X25519_KEM_KEY_DOMAIN,
        HybridKemKeypair as _VaiHybridKemKeypair,
        canonical_json_bytes,
        compute_pqc_hybrid_public_keys,
        derive_pqc_hybrid_signing_keypair,
        is_pqc_available,
        ky_artifact_pqc_hybrid,
        ky_poi_pqc_hybrid,
        pqc_open_bytes as _vai_pqc_open_bytes,
        pqc_seal_bytes,
        pqc_seal_json,
        sign_pqc_hybrid_envelope,
        verify_pqc_hybrid_envelope,
        xac_thuc_artifact_pqc_hybrid,
        xac_thuc_poi_pqc_hybrid,
    )

    def pqc_open_bytes(
        envelope: Dict[str, Any],
        x25519_priv: Any,
        mlkem768_priv: Any,
        recipient_x25519_pub_raw: Optional[bytes] = None,
        expected_aad: Optional[str] = None,
    ) -> bytes:
        _validate_pqc_e2ee_envelope_strict(envelope)
        return _vai_pqc_open_bytes(
            envelope,
            x25519_priv,
            mlkem768_priv,
            recipient_x25519_pub_raw=recipient_x25519_pub_raw,
            expected_aad=expected_aad,
        )

    class HybridKemKeypair(_VaiHybridKemKeypair):  # type: ignore[misc,valid-type]
        def open_bytes(self, envelope: Dict[str, Any], expected_aad: Optional[str] = None) -> bytes:
            _validate_pqc_e2ee_envelope_strict(envelope)
            return super().open_bytes(envelope, expected_aad=expected_aad)

except Exception:
    PQC_HYBRID_SCHEME = "pqc-hybrid-v4"
    PQC_HYBRID_ALGORITHMS = ["Ed25519", "ML-DSA-65"]
    PQC_E2EE_ALG = "X25519-MLKEM768-HKDF-SHA256-AES256GCM"

    ED25519_KEY_DOMAIN = b"evonet-ed25519-key-v3:"
    MLDSA65_KEY_DOMAIN = b"evonet-mldsa65-key-v4:"
    X25519_KEM_KEY_DOMAIN = b"evonet-x25519-kem-v1:"
    MLKEM768_KEM_KEY_DOMAIN = b"evonet-mlkem768-kem-v1:"

    HYBRID_KEM_SALT_DOMAIN = b"evonet-hybrid-kem-v1:"
    HYBRID_KEM_HKDF_INFO = b"evonet-pqc-e2ee-aes256gcm-v1"

    PQC_DOMAIN_MAP = {
        "license": b"evonet-license-pqc-hybrid-v4:",
        "crl": b"evonet-crl-pqc-hybrid-v4:",
        "artifact": b"evonet-artifact-pqc-hybrid-v4:",
        "poi": b"evonet-poi-pqc-hybrid-v4:",
    }

    THONG_SO_PQC_HYBRID = {
        "scheme": PQC_HYBRID_SCHEME,
        "signature_standard": "Hybrid Ed25519 (RFC 8032) + ML-DSA-65 (NIST FIPS 204)",
        "kem_standard": "Hybrid X25519 (RFC 7748) + ML-KEM-768 (NIST FIPS 203) + HKDF-SHA256 + AES-256-GCM",
        "mldsa65_pk_bytes": 1952,
        "mldsa65_sig_bytes": 3309,
        "mlkem768_pk_bytes": 1184,
        "mlkem768_ct_bytes": 1088,
        "aead_key_bits": 256,
        "nist_security_level": 3,
    }

    def _load_pqc_primitives():
        try:
            from cryptography.exceptions import InvalidSignature
            from cryptography.hazmat.primitives import hashes, serialization
            from cryptography.hazmat.primitives.asymmetric.ed25519 import (
                Ed25519PrivateKey,
                Ed25519PublicKey,
            )
            from cryptography.hazmat.primitives.asymmetric.mldsa import (
                MLDSA65PrivateKey,
                MLDSA65PublicKey,
            )
            from cryptography.hazmat.primitives.asymmetric.mlkem import (
                MLKEM768PrivateKey,
                MLKEM768PublicKey,
            )
            from cryptography.hazmat.primitives.asymmetric.x25519 import (
                X25519PrivateKey,
                X25519PublicKey,
            )
            from cryptography.hazmat.primitives.ciphers.aead import AESGCM
            from cryptography.hazmat.primitives.kdf.hkdf import HKDF

            return {
                "InvalidSignature": InvalidSignature,
                "hashes": hashes,
                "serialization": serialization,
                "Ed25519PrivateKey": Ed25519PrivateKey,
                "Ed25519PublicKey": Ed25519PublicKey,
                "MLDSA65PrivateKey": MLDSA65PrivateKey,
                "MLDSA65PublicKey": MLDSA65PublicKey,
                "MLKEM768PrivateKey": MLKEM768PrivateKey,
                "MLKEM768PublicKey": MLKEM768PublicKey,
                "X25519PrivateKey": X25519PrivateKey,
                "X25519PublicKey": X25519PublicKey,
                "AESGCM": AESGCM,
                "HKDF": HKDF,
            }
        except Exception as exc:
            raise RuntimeError(
                "PQC Hybrid requires `cryptography>=46.0.0` built against OpenSSL 3.5+."
            ) from exc

    def is_pqc_available() -> bool:
        try:
            _load_pqc_primitives()
            return True
        except RuntimeError:
            return False

    def canonical_json_bytes(payload: Any) -> bytes:
        return json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")

    def _b64e(raw: bytes) -> str:
        return base64.b64encode(raw).decode("ascii")

    def _b64d(text: str) -> bytes:
        return base64.b64decode(str(text or "").strip().encode("ascii"), validate=True)

    def _signing_message(payload: Any, envelope_type: str) -> bytes:
        if envelope_type not in PQC_DOMAIN_MAP:
            raise ValueError(f"Unsupported PQC envelope_type '{envelope_type}'.")
        return PQC_DOMAIN_MAP[envelope_type] + canonical_json_bytes(payload)

    def derive_pqc_hybrid_signing_keypair(secret: str) -> Tuple[Any, Any, str, str]:
        c = _load_pqc_primitives()
        sb = str(secret or "").encode("utf-8")
        ed_seed = hashlib.sha256(ED25519_KEY_DOMAIN + sb).digest()
        ml_seed = hashlib.sha256(MLDSA65_KEY_DOMAIN + sb).digest()
        ed_priv = c["Ed25519PrivateKey"].from_private_bytes(ed_seed)
        ed_pub_hex = ed_priv.public_key().public_bytes(
            encoding=c["serialization"].Encoding.Raw,
            format=c["serialization"].PublicFormat.Raw,
        ).hex()
        ml_priv = c["MLDSA65PrivateKey"].from_seed_bytes(ml_seed)
        ml_pub_b64 = _b64e(ml_priv.public_key().public_bytes_raw())
        return ed_priv, ml_priv, ed_pub_hex, ml_pub_b64

    def compute_pqc_hybrid_public_keys(secret: str) -> Dict[str, str]:
        _, _, ed_pub_hex, ml_pub_b64 = derive_pqc_hybrid_signing_keypair(secret)
        return {
            "scheme": PQC_HYBRID_SCHEME,
            "ed25519_pub": ed_pub_hex,
            "mldsa65_pub": ml_pub_b64,
            "mldsa65_fingerprint_sha256": hashlib.sha256(_b64d(ml_pub_b64)).hexdigest()[:16],
        }

    def sign_pqc_hybrid_envelope(
        secret: str,
        payload: Dict[str, Any],
        envelope_type: str = "license",
    ) -> Dict[str, Any]:
        ed_priv, ml_priv, ed_pub_hex, ml_pub_b64 = derive_pqc_hybrid_signing_keypair(secret)
        msg = _signing_message(payload, envelope_type)
        return {
            "version": 4,
            "scheme": PQC_HYBRID_SCHEME,
            "algorithms": list(PQC_HYBRID_ALGORITHMS),
            "envelope_type": envelope_type,
            "payload": payload,
            "signature": {
                "ed25519_sig": ed_priv.sign(msg).hex(),
                "ed25519_pub": ed_pub_hex,
                "mldsa65_sig": _b64e(ml_priv.sign(msg)),
                "mldsa65_pub": ml_pub_b64,
            },
        }

    def verify_pqc_hybrid_envelope(
        envelope: Dict[str, Any],
        expected_ed25519_pub_hex: str,
        expected_mldsa65_pub_b64: str,
        expected_envelope_type: str = "license",
    ) -> Tuple[bool, Any]:
        try:
            c = _load_pqc_primitives()
            if not isinstance(envelope, dict) or envelope.get("scheme") != PQC_HYBRID_SCHEME:
                return False, "Invalid pqc-hybrid-v4 envelope."
            if str(envelope.get("envelope_type") or "") != expected_envelope_type:
                return False, "Domain separation violation in pqc-hybrid-v4 envelope."
            payload = envelope.get("payload")
            sig = envelope.get("signature")
            if not isinstance(payload, dict) or not isinstance(sig, dict):
                return False, "Malformed pqc-hybrid-v4 envelope."
            got_ed_pub = str(sig.get("ed25519_pub") or "").strip().lower()
            exp_ed_pub = str(expected_ed25519_pub_hex or "").strip().lower()
            if not exp_ed_pub or not hmac.compare_digest(got_ed_pub, exp_ed_pub):
                return False, "Ed25519 public key mismatch."
            got_ml_pub = _b64d(str(sig.get("mldsa65_pub") or ""))
            exp_ml_pub = _b64d(str(expected_mldsa65_pub_b64 or ""))
            if len(got_ml_pub) != 1952 or not hmac.compare_digest(got_ml_pub, exp_ml_pub):
                return False, "ML-DSA-65 public key mismatch."
            ed_sig = bytes.fromhex(str(sig.get("ed25519_sig") or "").strip())
            ml_sig = _b64d(str(sig.get("mldsa65_sig") or ""))
            if len(ed_sig) != 64 or len(ml_sig) != 3309:
                return False, "Invalid hybrid signature component length."
            msg = _signing_message(payload, expected_envelope_type)
            c["Ed25519PublicKey"].from_public_bytes(bytes.fromhex(got_ed_pub)).verify(ed_sig, msg)
            c["MLDSA65PublicKey"].from_public_bytes(got_ml_pub).verify(ml_sig, msg)
            return True, payload
        except Exception as exc:
            return False, f"pqc-hybrid-v4 verification failed: {exc}"

    def _derive_hybrid_aead_key(
        ss_mlkem: bytes,
        ss_x25519: bytes,
        kem_ct: bytes,
        eph_x25519_pub: bytes,
        recipient_x25519_pub: bytes,
    ) -> bytes:
        c = _load_pqc_primitives()
        ikm = ss_mlkem + ss_x25519
        salt = hashlib.sha256(
            HYBRID_KEM_SALT_DOMAIN + kem_ct + eph_x25519_pub + recipient_x25519_pub
        ).digest()
        return c["HKDF"](
            algorithm=c["hashes"].SHA256(),
            length=32,
            salt=salt,
            info=HYBRID_KEM_HKDF_INFO,
        ).derive(ikm)

    @dataclass
    class HybridKemKeypair:
        key_id: str
        x25519_priv: Any
        mlkem768_priv: Any
        x25519_pub_raw: bytes
        mlkem768_pub_raw: bytes

        @classmethod
        def generate(cls, key_id: Optional[str] = None) -> "HybridKemKeypair":
            c = _load_pqc_primitives()
            x_priv = c["X25519PrivateKey"].generate()
            ml_priv = c["MLKEM768PrivateKey"].generate()
            x_pub = x_priv.public_key().public_bytes(
                encoding=c["serialization"].Encoding.Raw,
                format=c["serialization"].PublicFormat.Raw,
            )
            ml_pub = ml_priv.public_key().public_bytes_raw()
            kid = key_id or ("pqc-kem-" + hashlib.sha256(x_pub + ml_pub).hexdigest()[:12])
            return cls(kid, x_priv, ml_priv, x_pub, ml_pub)

        @classmethod
        def from_seed(cls, seed_secret: str, key_id: Optional[str] = None) -> "HybridKemKeypair":
            c = _load_pqc_primitives()
            sb = str(seed_secret or "").encode("utf-8")
            x_seed = hashlib.sha256(X25519_KEM_KEY_DOMAIN + sb).digest()
            ml_seed = hashlib.sha512(MLKEM768_KEM_KEY_DOMAIN + sb).digest()
            x_priv = c["X25519PrivateKey"].from_private_bytes(x_seed)
            ml_priv = c["MLKEM768PrivateKey"].from_seed_bytes(ml_seed)
            x_pub = x_priv.public_key().public_bytes(
                encoding=c["serialization"].Encoding.Raw,
                format=c["serialization"].PublicFormat.Raw,
            )
            ml_pub = ml_priv.public_key().public_bytes_raw()
            kid = key_id or ("pqc-kem-" + hashlib.sha256(x_pub + ml_pub).hexdigest()[:12])
            return cls(kid, x_priv, ml_priv, x_pub, ml_pub)

        def public_bundle(self) -> Dict[str, Any]:
            return {
                "key_id": self.key_id,
                "alg": PQC_E2EE_ALG,
                "x25519_pub_b64": _b64e(self.x25519_pub_raw),
                "mlkem768_pub_b64": _b64e(self.mlkem768_pub_raw),
                "fingerprint_sha256": hashlib.sha256(self.x25519_pub_raw + self.mlkem768_pub_raw).hexdigest()[:16],
            }

        def open_bytes(self, envelope: Dict[str, Any], expected_aad: Optional[str] = None) -> bytes:
            return pqc_open_bytes(envelope, self.x25519_priv, self.mlkem768_priv, self.x25519_pub_raw, expected_aad)

        def open_json(self, envelope: Dict[str, Any], expected_aad: Optional[str] = None) -> Any:
            return json.loads(self.open_bytes(envelope, expected_aad=expected_aad).decode("utf-8"))

    def pqc_seal_bytes(
        plaintext: bytes,
        recipient_x25519_pub_b64: str,
        recipient_mlkem768_pub_b64: str,
        key_id: str = "",
        aad: str = "",
    ) -> Dict[str, Any]:
        c = _load_pqc_primitives()
        rec_x_raw = _b64d(recipient_x25519_pub_b64)
        rec_ml_raw = _b64d(recipient_mlkem768_pub_b64)
        if len(rec_x_raw) != 32 or len(rec_ml_raw) != 1184:
            raise ValueError("Invalid recipient hybrid KEM public key length.")
        eph_x_sk = c["X25519PrivateKey"].generate()
        eph_x_raw = eph_x_sk.public_key().public_bytes(
            encoding=c["serialization"].Encoding.Raw,
            format=c["serialization"].PublicFormat.Raw,
        )
        ss_x25519 = eph_x_sk.exchange(c["X25519PublicKey"].from_public_bytes(rec_x_raw))
        ss_mlkem, kem_ct = c["MLKEM768PublicKey"].from_public_bytes(rec_ml_raw).encapsulate()
        aead_key = _derive_hybrid_aead_key(ss_mlkem, ss_x25519, kem_ct, eph_x_raw, rec_x_raw)
        nonce = secrets.token_bytes(12)
        aad_str = str(aad or "")
        ct_and_tag = c["AESGCM"](aead_key).encrypt(nonce, plaintext, aad_str.encode("utf-8"))
        return {
            "version": 1,
            "alg": PQC_E2EE_ALG,
            "key_id": key_id,
            "ephemeral_x25519_pk": _b64e(eph_x_raw),
            "mlkem768_ct": _b64e(kem_ct),
            "nonce": _b64e(nonce),
            "aad": aad_str,
            "ciphertext": _b64e(ct_and_tag),
        }

    PQC_E2EE_ALLOWED_KEYS = frozenset(
        {
            "version",
            "alg",
            "key_id",
            "ephemeral_x25519_pk",
            "mlkem768_ct",
            "nonce",
            "ciphertext",
            "aad",
        }
    )

    def pqc_open_bytes(
        envelope: Dict[str, Any],
        x25519_priv: Any,
        mlkem768_priv: Any,
        recipient_x25519_pub_raw: Optional[bytes] = None,
        expected_aad: Optional[str] = None,
    ) -> bytes:
        c = _load_pqc_primitives()
        if not isinstance(envelope, dict):
            raise ValueError("Invalid PQC E2EE envelope: expected JSON object.")
        unexpected_keys = sorted(set(envelope.keys()) - PQC_E2EE_ALLOWED_KEYS)
        if unexpected_keys:
            raise ValueError(f"Unexpected top-level keys in PQC E2EE envelope: {unexpected_keys}")
        ver = envelope.get("version")
        if type(ver) is not int or ver != 1:
            raise ValueError(f"Unsupported PQC E2EE envelope version: {ver!r}")
        if envelope.get("alg") != PQC_E2EE_ALG:
            raise ValueError("Unsupported PQC E2EE envelope.")
        eph_x_raw = _b64d(envelope.get("ephemeral_x25519_pk", ""))
        kem_ct = _b64d(envelope.get("mlkem768_ct", ""))
        nonce = _b64d(envelope.get("nonce", ""))
        ct_and_tag = _b64d(envelope.get("ciphertext", ""))
        aad_str = str(envelope.get("aad") or "")
        if expected_aad is not None and aad_str != expected_aad:
            raise ValueError("PQC envelope AAD mismatch.")
        if len(eph_x_raw) != 32 or len(kem_ct) != 1088 or len(nonce) != 12:
            raise ValueError("Invalid PQC E2EE envelope lengths.")
        rec_x_raw = recipient_x25519_pub_raw or x25519_priv.public_key().public_bytes(
            encoding=c["serialization"].Encoding.Raw,
            format=c["serialization"].PublicFormat.Raw,
        )
        ss_x25519 = x25519_priv.exchange(c["X25519PublicKey"].from_public_bytes(eph_x_raw))
        ss_mlkem = mlkem768_priv.decapsulate(kem_ct)
        aead_key = _derive_hybrid_aead_key(ss_mlkem, ss_x25519, kem_ct, eph_x_raw, rec_x_raw)
        return c["AESGCM"](aead_key).decrypt(nonce, ct_and_tag, aad_str.encode("utf-8"))

    def pqc_seal_json(
        data: Any,
        recipient_x25519_pub_b64: str,
        recipient_mlkem768_pub_b64: str,
        key_id: str = "",
        aad: str = "",
    ) -> Dict[str, Any]:
        raw = json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        return pqc_seal_bytes(raw, recipient_x25519_pub_b64, recipient_mlkem768_pub_b64, key_id=key_id, aad=aad)

    def ky_artifact_pqc_hybrid(
        secret: str,
        artifact_id: str,
        sha256_hex: str,
        size_bytes: int,
        kind: str = "gguf",
        extra: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        payload: Dict[str, Any] = {
            "artifact_id": str(artifact_id),
            "kind": str(kind),
            "sha256": str(sha256_hex).strip().lower(),
            "size_bytes": int(size_bytes),
        }
        if extra:
            payload.update(extra)
        return sign_pqc_hybrid_envelope(secret, payload, envelope_type="artifact")

    def xac_thuc_artifact_pqc_hybrid(
        envelope: Dict[str, Any],
        expected_ed25519_pub_hex: str,
        expected_mldsa65_pub_b64: str,
        expected_sha256_hex: Optional[str] = None,
    ) -> Tuple[bool, Any]:
        ok, payload = verify_pqc_hybrid_envelope(
            envelope, expected_ed25519_pub_hex, expected_mldsa65_pub_b64, expected_envelope_type="artifact"
        )
        if not ok:
            return False, payload
        if expected_sha256_hex is not None:
            if not hmac.compare_digest(str(payload.get("sha256") or "").lower(), str(expected_sha256_hex).lower()):
                return False, "Artifact SHA-256 mismatch."
        return True, payload

    def ky_poi_pqc_hybrid(
        secret: str,
        merkle_root: str,
        model_id: str,
        node_id: str,
        extra: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        payload: Dict[str, Any] = {
            "merkle_root": str(merkle_root).strip().lower(),
            "model_id": str(model_id),
            "node_id": str(node_id),
        }
        if extra:
            payload.update(extra)
        return sign_pqc_hybrid_envelope(secret, payload, envelope_type="poi")

    def xac_thuc_poi_pqc_hybrid(
        envelope: Dict[str, Any],
        expected_ed25519_pub_hex: str,
        expected_mldsa65_pub_b64: str,
    ) -> Tuple[bool, Any]:
        return verify_pqc_hybrid_envelope(
            envelope, expected_ed25519_pub_hex, expected_mldsa65_pub_b64, expected_envelope_type="poi"
        )


class ServerPqcIdentity:
    """Persistent per-Studio Post-Quantum Identity for Desktop E2EE (FIPS 203) & Artifact Signing (FIPS 204)."""

    def __init__(self, state_dir: Path, seed_override: Optional[str] = None) -> None:
        self.state_dir = Path(state_dir)
        self.available = is_pqc_available()
        self._seed = self._load_or_create_seed(seed_override)
        self.kem: Optional[HybridKemKeypair] = None
        self.signing_public_keys: Dict[str, str] = {}
        if self.available:
            self.kem = HybridKemKeypair.from_seed(self._seed)
            self.signing_public_keys = compute_pqc_hybrid_public_keys(self._seed)

    def _load_or_create_seed(self, seed_override: Optional[str]) -> str:
        if seed_override and str(seed_override).strip():
            return str(seed_override).strip()
        env_seed = os.environ.get("EVONET_PQC_SERVER_SEED", "").strip()
        if env_seed:
            return env_seed
        self.state_dir.mkdir(parents=True, exist_ok=True)
        seed_file = self.state_dir / ".pqc_server_seed"
        if seed_file.is_file():
            existing = seed_file.read_text(encoding="utf-8").strip()
            if len(existing) >= 32:
                return existing
        fresh = secrets.token_hex(32)
        tmp = seed_file.with_suffix(".tmp")
        fd = os.open(str(tmp), os.O_CREAT | os.O_WRONLY | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(fresh)
        try:
            os.chmod(tmp, 0o600)
        except OSError:
            pass
        os.replace(tmp, seed_file)
        return fresh

    def public_kem_document(self) -> Dict[str, Any]:
        """Return server's X25519 + ML-KEM-768 public bundle signed with server's pqc-hybrid-v4 key."""
        if not self.available or self.kem is None:
            return {
                "enabled": False,
                "fips_203_mlkem768": False,
                "fips_204_mldsa65": False,
                "reason": "cryptography>=46 with OpenSSL 3.5+ not installed",
            }
        kem_pub = self.kem.public_bundle()
        signed_kem = sign_pqc_hybrid_envelope(self._seed, kem_pub, envelope_type="artifact")
        return {
            "enabled": True,
            "fips_203_mlkem768": True,
            "fips_204_mldsa65": True,
            "scheme": PQC_HYBRID_SCHEME,
            "e2ee_alg": PQC_E2EE_ALG,
            "kem": kem_pub,
            "signing_public_key": self.signing_public_keys,
            "signed_kem_bundle": signed_kem,
        }

    def sign_artifact(
        self,
        artifact_id: str,
        sha256_hex: str,
        size_bytes: int,
        kind: str,
    ) -> Optional[Dict[str, Any]]:
        if not self.available:
            return None
        return ky_artifact_pqc_hybrid(
            self._seed,
            artifact_id=artifact_id,
            sha256_hex=sha256_hex,
            size_bytes=size_bytes,
            kind=kind,
        )

    def decrypt_e2ee_json(self, envelope: Dict[str, Any], expected_aad: Optional[str] = None) -> Any:
        if not self.available or self.kem is None:
            raise RuntimeError("PQC Hybrid KEM is not available on this Studio server.")
        return self.kem.open_json(envelope, expected_aad=expected_aad)

    def run_self_audit(self) -> Dict[str, Any]:
        if not self.available or self.kem is None:
            return {
                "passed": False,
                "available": False,
                "standards": ["NIST-FIPS-203-ML-KEM-768", "NIST-FIPS-204-ML-DSA-65"],
            }
        probe = sign_pqc_hybrid_envelope(self._seed, {"probe": "evonet-pqc-audit"}, envelope_type="artifact")
        sig_ok, _ = verify_pqc_hybrid_envelope(
            probe,
            self.signing_public_keys["ed25519_pub"],
            self.signing_public_keys["mldsa65_pub"],
            expected_envelope_type="artifact",
        )
        cross_ok, _ = verify_pqc_hybrid_envelope(
            probe,
            self.signing_public_keys["ed25519_pub"],
            self.signing_public_keys["mldsa65_pub"],
            expected_envelope_type="license",
        )
        kem_pub = self.kem.public_bundle()
        sealed = pqc_seal_json(
            {"ok": True},
            kem_pub["x25519_pub_b64"],
            kem_pub["mlkem768_pub_b64"],
            key_id=kem_pub["key_id"],
            aad="self-audit",
        )
        kem_ok = self.kem.open_json(sealed, expected_aad="self-audit") == {"ok": True}
        return {
            "passed": bool(sig_ok and (not cross_ok) and kem_ok),
            "available": True,
            "standards": ["NIST-FIPS-203-ML-KEM-768", "NIST-FIPS-204-ML-DSA-65", "AES-256-GCM"],
            "hybrid_signature_ok": sig_ok,
            "domain_separation_ok": not cross_ok,
            "hybrid_kem_e2ee_ok": kem_ok,
            "kem_key_id": kem_pub["key_id"],
            "kem_fingerprint_sha256": kem_pub["fingerprint_sha256"],
            "mldsa65_fingerprint_sha256": self.signing_public_keys.get("mldsa65_fingerprint_sha256", ""),
        }
