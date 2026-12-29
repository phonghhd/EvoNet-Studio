"""Enterprise Encryption-at-Rest Vault (AES-256-GCM + HKDF-SHA256), Encrypted Backup & RFC 6238 TOTP MFA."""

from __future__ import annotations

import base64
import hashlib
import hmac
import os
import secrets
import struct
import subprocess
import threading
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import quote

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF


ENC_PREFIX = "enc:v1:"
BACKUP_MAGIC = b"EVOBK1"
_BACKUP_PBKDF2_ITERS = 310_000
_ENV_KDF_PBKDF2_ITERS = 200_000
_ENV_KDF_CACHE: Dict[Tuple[str, str], bytes] = {}
_ENV_KDF_CACHE_LOCK = threading.Lock()


def _derive_env_kdf_key(purpose: str, raw_secret: str) -> bytes:
    """Stretch environment secret strings with PBKDF2-HMAC-SHA256 (process-memoized to keep init fast)."""
    digest_id = hashlib.sha256(raw_secret.encode("utf-8")).hexdigest()
    ck = (purpose, digest_id)
    with _ENV_KDF_CACHE_LOCK:
        cached = _ENV_KDF_CACHE.get(ck)
        if cached is not None:
            return cached
    salt = f"evonet-studio-env-kdf-v2:{purpose}".encode("utf-8")
    derived = hashlib.pbkdf2_hmac("sha256", raw_secret.encode("utf-8"), salt, _ENV_KDF_PBKDF2_ITERS, dklen=32)
    with _ENV_KDF_CACHE_LOCK:
        if len(_ENV_KDF_CACHE) > 64:
            _ENV_KDF_CACHE.clear()
        _ENV_KDF_CACHE[ck] = derived
    return derived


class SecretVault:
    """
    Authenticated Encryption-at-Rest (AES-256-GCM) with HKDF-SHA256 domain-separated subkeys.

    Key source precedence:
    1. Explicit `master_key` argument or `EVONET_MASTER_KEY` environment variable (recommended for KMS / Prod).
    2. Auto-generated persistent 256-bit local key at `<auth_dir>/.master.key` (chmod 0600, excluded from backups).
    """

    def __init__(self, auth_dir: Path, master_key: Optional[str] = None) -> None:
        self.auth_dir = Path(auth_dir).resolve()
        self.auth_dir.mkdir(parents=True, exist_ok=True)
        self._key_file = self.auth_dir / ".master.key"
        self._lock = threading.RLock()
        self._source = "local_key_file"
        self._key_acl: Dict[str, Any] = {"platform": os.name, "hardened": False}
        self._legacy_aesgcm: Optional[AESGCM] = None
        self._root_key = self._load_or_create_root_key(master_key)
        self._secret_key = self._derive_subkey(b"evonet-vault-aes256gcm-v1:")
        self._audit_hmac_key = self._derive_subkey(b"evonet-audit-hmac-sha256-v1:")
        self._backup_key = self._derive_subkey(b"evonet-backup-aes256gcm-v1:")
        self._aesgcm = AESGCM(self._secret_key)

    @staticmethod
    def harden_file_permissions(path: Path, *, platform_name: Optional[str] = None) -> Dict[str, Any]:
        """Restrict key file permissions to owner-only on POSIX (0600) and Windows (icacls ACL)."""
        plat = platform_name or os.name
        if plat == "nt":
            user = (os.environ.get("USERNAME") or os.environ.get("USER") or "").strip()
            if not user:
                return {
                    "platform": "nt",
                    "hardened": False,
                    "detail": "USERNAME unavailable; set EVONET_MASTER_KEY or restrict NTFS ACL manually.",
                }
            try:
                proc = subprocess.run(
                    ["icacls", str(path), "/inheritance:r", "/grant:r", f"{user}:(R,W)"],
                    capture_output=True,
                    text=True,
                    timeout=5.0,
                    check=False,
                )
                if proc.returncode == 0:
                    return {"platform": "nt", "hardened": True, "mode": f"icacls:{user}:RW"}
                return {
                    "platform": "nt",
                    "hardened": False,
                    "detail": (proc.stderr or proc.stdout or f"icacls exit {proc.returncode}").strip()[:180],
                }
            except Exception as exc:
                return {"platform": "nt", "hardened": False, "detail": str(exc)[:180]}
        try:
            os.chmod(path, 0o600)
            return {"platform": plat, "hardened": True, "mode": "0600"}
        except OSError as exc:
            return {"platform": plat, "hardened": False, "detail": str(exc)[:180]}

    def _load_or_create_root_key(self, explicit_key: Optional[str]) -> bytes:
        raw_env = (explicit_key if explicit_key is not None else os.environ.get("EVONET_MASTER_KEY", "")).strip()
        if raw_env:
            self._source = "env_master_key"
            self._key_acl = {"platform": os.name, "hardened": True, "mode": "env_ram_only_pbkdf2"}
            # Keep legacy SHA-256 cipher solely for transparent read-migration of pre-P1 ciphertexts
            legacy_root = hashlib.sha256(b"evonet-master-env:" + raw_env.encode("utf-8")).digest()
            legacy_secret = HKDF(
                algorithm=hashes.SHA256(),
                length=32,
                salt=b"evonet-studio-crypto-vault-salt-v1",
                info=b"evonet-vault-aes256gcm-v1:",
            ).derive(legacy_root)
            self._legacy_aesgcm = AESGCM(legacy_secret)
            return _derive_env_kdf_key("master_key", raw_env)

        with self._lock:
            if self._key_file.exists():
                try:
                    raw_hex = self._key_file.read_text(encoding="utf-8").strip()
                    key_bytes = bytes.fromhex(raw_hex)
                except Exception as exc:
                    raise RuntimeError(
                        f"Refusing to overwrite existing SecretVault key file '{self._key_file}' after read/parse failure: {exc}. "
                        "Restore the key file, fix permissions, or provide EVONET_MASTER_KEY explicitly."
                    ) from exc
                if len(key_bytes) < 32:
                    raise RuntimeError(
                        f"Existing SecretVault key file '{self._key_file}' is truncated/corrupt (<32 bytes). "
                        "Refusing to silently regenerate a new key to avoid irreversible data loss."
                    )
                self._source = "local_key_file"
                self._key_acl = self.harden_file_permissions(self._key_file)
                return key_bytes[:32]
            new_key = secrets.token_bytes(32)
            tmp = self._key_file.with_suffix(".tmp")
            fd = os.open(str(tmp), os.O_CREAT | os.O_WRONLY | os.O_TRUNC, 0o600)
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                fh.write(new_key.hex())
            self.harden_file_permissions(tmp)
            os.replace(tmp, self._key_file)
            self._key_acl = self.harden_file_permissions(self._key_file)
            self._source = "local_key_file"
            return new_key

    def _derive_subkey(self, info: bytes) -> bytes:
        hkdf = HKDF(
            algorithm=hashes.SHA256(),
            length=32,
            salt=b"evonet-studio-crypto-vault-salt-v1",
            info=info,
        )
        return hkdf.derive(self._root_key)

    @property
    def key_source(self) -> str:
        return self._source

    @property
    def audit_hmac_key(self) -> bytes:
        env_audit = os.environ.get("EVONET_AUDIT_HMAC_KEY", "").strip()
        if env_audit:
            return _derive_env_kdf_key("audit_hmac_key", env_audit)
        return self._audit_hmac_key

    @property
    def audit_key_external(self) -> bool:
        return bool(os.environ.get("EVONET_AUDIT_HMAC_KEY", "").strip() or self._source == "env_master_key")

    @staticmethod
    def is_encrypted(value: Optional[str]) -> bool:
        return isinstance(value, str) and value.startswith(ENC_PREFIX)

    def encrypt_secret(self, plaintext: str, *, aad: str = "") -> str:
        """Encrypt a non-empty secret string with AES-256-GCM + AAD context binding."""
        clean = str(plaintext or "")
        if not clean:
            return ""
        if clean.startswith(ENC_PREFIX):
            return clean
        nonce = secrets.token_bytes(12)
        aad_bytes = aad.encode("utf-8") if aad else None
        ct = self._aesgcm.encrypt(nonce, clean.encode("utf-8"), aad_bytes)
        token = base64.urlsafe_b64encode(nonce + ct).decode("ascii")
        return f"{ENC_PREFIX}{token}"

    def decrypt_secret(self, stored: Optional[str], *, aad: str = "", strict: bool = False) -> str:
        """
        Decrypt an `enc:v1:...` secret.
        Legacy plaintext values are returned as-is for transparent migration until next save.
        When `strict=True`, invalid tags or AAD mismatch raise ValueError.
        """
        val = str(stored or "")
        if not val:
            return ""
        if not val.startswith(ENC_PREFIX):
            return val
        b64_part = val[len(ENC_PREFIX) :]
        try:
            raw = base64.urlsafe_b64decode(b64_part.encode("ascii"))
            if len(raw) < 12 + 16:
                raise ValueError("Truncated encrypted secret payload.")
            nonce, ct = raw[:12], raw[12:]
            aad_bytes = aad.encode("utf-8") if aad else None
            try:
                pt = self._aesgcm.decrypt(nonce, ct, aad_bytes)
            except InvalidTag:
                if self._legacy_aesgcm is not None:
                    pt = self._legacy_aesgcm.decrypt(nonce, ct, aad_bytes)
                else:
                    raise
            return pt.decode("utf-8")
        except (InvalidTag, ValueError, Exception) as exc:
            if strict:
                raise ValueError(f"Secret decryption failed (tampered ciphertext or wrong AAD/key): {exc}") from exc
            return ""

    # ------------------------------------------------------------------
    # Encrypted Backup Archive (.evobak — AES-256-GCM + PBKDF2-HMAC-SHA256)
    # ------------------------------------------------------------------
    @staticmethod
    def is_encrypted_backup(blob: bytes) -> bool:
        return isinstance(blob, (bytes, bytearray)) and bytes(blob[: len(BACKUP_MAGIC)]) == BACKUP_MAGIC

    def encrypt_backup_bytes(self, raw_archive: bytes, passphrase: Optional[str] = None) -> bytes:
        """
        Wrap a backup `.tar.gz` archive in an authenticated AES-256-GCM container (`EVOBK1`).
        Layout: `EVOBK1` (6B) || mode_flag (1B: 1=passphrase, 2=vault_key) || salt (16B) || nonce (12B) || ciphertext+tag.
        """
        salt = secrets.token_bytes(16)
        nonce = secrets.token_bytes(12)
        clean_pw = (passphrase or "").strip()
        if clean_pw:
            mode_byte = b"\x01"
            key = hashlib.pbkdf2_hmac("sha256", clean_pw.encode("utf-8"), salt, _BACKUP_PBKDF2_ITERS, dklen=32)
        else:
            mode_byte = b"\x02"
            hkdf = HKDF(algorithm=hashes.SHA256(), length=32, salt=salt, info=b"evonet-backup-wrap-v1")
            key = hkdf.derive(self._backup_key)
        header = BACKUP_MAGIC + mode_byte + salt + nonce
        ct = AESGCM(key).encrypt(nonce, raw_archive, header)
        return header + ct

    def decrypt_backup_bytes(self, encrypted_blob: bytes, passphrase: Optional[str] = None) -> bytes:
        """Decrypt and authenticate an `EVOBK1` encrypted backup archive."""
        header_len = len(BACKUP_MAGIC) + 1 + 16 + 12
        if not self.is_encrypted_backup(encrypted_blob) or len(encrypted_blob) < header_len + 16:
            raise ValueError("Invalid encrypted backup container format.")
        header = encrypted_blob[:header_len]
        mode_byte = encrypted_blob[len(BACKUP_MAGIC) : len(BACKUP_MAGIC) + 1]
        salt = encrypted_blob[len(BACKUP_MAGIC) + 1 : len(BACKUP_MAGIC) + 17]
        nonce = encrypted_blob[len(BACKUP_MAGIC) + 17 : header_len]
        ct = encrypted_blob[header_len:]
        if mode_byte == b"\x01":
            clean_pw = (passphrase or "").strip()
            if not clean_pw:
                raise ValueError("Encrypted backup requires a decryption passphrase.")
            key = hashlib.pbkdf2_hmac("sha256", clean_pw.encode("utf-8"), salt, _BACKUP_PBKDF2_ITERS, dklen=32)
        elif mode_byte == b"\x02":
            hkdf = HKDF(algorithm=hashes.SHA256(), length=32, salt=salt, info=b"evonet-backup-wrap-v1")
            key = hkdf.derive(self._backup_key)
        else:
            raise ValueError("Unsupported encrypted backup key mode.")
        try:
            return AESGCM(key).decrypt(nonce, ct, header)
        except InvalidTag as exc:
            raise ValueError("Backup decryption failed: wrong passphrase, wrong master key, or tampered archive.") from exc

    def status_summary(self) -> dict:
        return {
            "cipher": "AES-256-GCM",
            "kdf": "HKDF-SHA256",
            "key_source": self._source,
            "external_master_key": self._source == "env_master_key",
            "audit_hmac_external": self.audit_key_external,
            "key_file_acl": dict(self._key_acl),
        }


# ----------------------------------------------------------------------
# RFC 6238 TOTP (2FA / Google Authenticator / Authy) — Zero Dependencies
# ----------------------------------------------------------------------
def generate_totp_secret(num_bytes: int = 20) -> str:
    """Generate a 160-bit RFC 4648 Base32 secret (without padding) compatible with Google Authenticator."""
    raw = secrets.token_bytes(max(16, int(num_bytes)))
    return base64.b32encode(raw).decode("ascii").rstrip("=")


def build_totp_uri(secret_b32: str, account_name: str, issuer: str = "EvoNet-Studio Enterprise") -> str:
    """Build standard `otpauth://totp/...` provisioning URI for authenticator QR apps."""
    label = quote(f"{issuer}:{account_name}", safe="")
    iss_q = quote(issuer, safe="")
    return f"otpauth://totp/{label}?secret={secret_b32}&issuer={iss_q}&algorithm=SHA1&digits=6&period=30"


def _decode_b32(secret_b32: str) -> bytes:
    cleaned = "".join(str(secret_b32 or "").strip().upper().split())
    pad = "=" * ((8 - len(cleaned) % 8) % 8)
    return base64.b32decode(cleaned + pad, casefold=True)


def compute_totp(secret_b32: str, *, for_time: Optional[float] = None, step_sec: int = 30, digits: int = 6) -> str:
    """Compute a 6-digit RFC 6238 TOTP code using HMAC-SHA1."""
    key = _decode_b32(secret_b32)
    t_val = time.time() if for_time is None else float(for_time)
    counter = int(t_val // step_sec)
    msg = struct.pack(">Q", counter)
    digest = hmac.new(key, msg, hashlib.sha1).digest()
    offset = digest[-1] & 0x0F
    code_int = struct.unpack(">I", digest[offset : offset + 4])[0] & 0x7FFFFFFF
    return str(code_int % (10**digits)).zfill(digits)


def verify_totp(
    secret_b32: str,
    code: str,
    *,
    for_time: Optional[float] = None,
    step_sec: int = 30,
    window: int = 1,
) -> Tuple[bool, Optional[int]]:
    """
    Verify a 6-digit TOTP code across `[-window, +window]` time steps in constant time.
    Returns `(is_valid, matched_time_step)` so callers can block same-step replay attacks.
    """
    clean_code = "".join(ch for ch in str(code or "").strip() if ch.isdigit())
    if len(clean_code) != 6:
        return False, None
    t_val = time.time() if for_time is None else float(for_time)
    base_step = int(t_val // step_sec)
    try:
        for delta in range(-window, window + 1):
            step = base_step + delta
            if step < 0:
                continue
            expected = compute_totp(secret_b32, for_time=step * step_sec, step_sec=step_sec)
            if hmac.compare_digest(expected, clean_code):
                return True, step
    except Exception:
        return False, None
    return False, None


def generate_recovery_codes(count: int = 6) -> List[str]:
    """Generate human-readable single-use MFA recovery codes (`XXXX-XXXX`)."""
    codes: List[str] = []
    for _ in range(max(4, min(int(count), 12))):
        tok = secrets.token_hex(4).upper()
        codes.append(f"{tok[:4]}-{tok[4:]}")
    return codes


def hash_recovery_code(code: str) -> str:
    norm = "".join(ch for ch in str(code or "").upper() if ch.isalnum())
    return hashlib.sha256(f"evonet-mfa-rec-v1:{norm}".encode("utf-8")).hexdigest()
