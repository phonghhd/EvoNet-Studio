"""Centralized configuration for EvoNet-Studio (vietnamese-ai v31.3.0)."""

from __future__ import annotations

import os
import re
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence
from urllib.parse import quote

_SAFE_NAME_RE = re.compile(r"[^A-Za-z0-9._-]+")
_DEFAULT_LOCAL_CORS_ORIGINS = [
    "http://localhost:7860",
    "http://127.0.0.1:7860",
    "http://localhost:8080",
    "http://127.0.0.1:8080",
]


@dataclass
class StudioConfig:
    """Configuration container for paths, runtime flags, and security limits."""

    base_dir: Path = field(default_factory=lambda: Path.cwd())
    outputs_dir: Path = field(default_factory=lambda: Path("outputs"))
    data_dir: Path = field(default_factory=lambda: Path("data"))
    offline_mode: bool = False
    low_memory_mode: bool = False
    strict_production: bool = False
    default_host: str = "0.0.0.0"
    default_port: int = 7860
    api_server_port: int = 8000
    enterprise_port: int = 8080
    gpu_hourly_rate_usd: float = 2.10
    electricity_rate_vnd_kwh: float = 3000.0
    max_upload_bytes: int = 32 * 1024 * 1024
    portal_url: str = field(
        default_factory=lambda: os.environ.get(
            "EVONET_PORTAL_URL",
            "https://evonet-studio-portal.founder-27e.workers.dev",
        ).rstrip("/")
    )

    @staticmethod
    def get_machine_mac() -> str:
        """Return canonical XX-XX-XX-XX-XX-XX server MAC matching LicenseManager."""
        mac_num = f"{uuid.getnode():012X}"
        return "-".join(mac_num[i : i + 2] for i in range(0, 12, 2))

    @staticmethod
    def detect_available_ram_gb() -> float:
        """Best-effort cross-platform detection of available system RAM in GB (0.0 if unknown)."""
        try:
            import psutil  # type: ignore

            return round(float(psutil.virtual_memory().available) / (1024.0**3), 2)
        except Exception:
            pass
        try:
            meminfo = Path("/proc/meminfo")
            if meminfo.is_file():
                for ln in meminfo.read_text(encoding="utf-8", errors="ignore").splitlines():
                    if ln.startswith("MemAvailable:"):
                        kb = int(ln.split()[1])
                        return round(kb / (1024.0 * 1024.0), 2)
        except Exception:
            pass
        return 0.0

    def __post_init__(self) -> None:
        self.base_dir = Path(self.base_dir).resolve()
        if not self.outputs_dir.is_absolute():
            self.outputs_dir = (self.base_dir / self.outputs_dir).resolve()
        if not self.data_dir.is_absolute():
            self.data_dir = (self.base_dir / self.data_dir).resolve()
        if os.environ.get("EVONET_OFFLINE", "").lower() in ("1", "true", "yes"):
            self.offline_mode = True
        strict_env = os.environ.get("EVONET_STRICT_PRODUCTION", "").strip().lower()
        if strict_env in ("1", "true", "yes"):
            self.strict_production = True
        low_mem_env = os.environ.get("EVONET_LOW_MEMORY", "").strip().lower()
        if low_mem_env in ("1", "true", "yes"):
            self.low_memory_mode = True
        elif low_mem_env == "auto":
            avail_gb = self.detect_available_ram_gb()
            if 0.0 < avail_gb < 3.5:
                self.low_memory_mode = True
        self.ensure_directories()

    @property
    def datalake_dir(self) -> Path:
        return self.data_dir / "datalake"

    @property
    def registry_dir(self) -> Path:
        return self.data_dir / "registry"

    @property
    def experiments_dir(self) -> Path:
        return self.data_dir / "experiments"

    @property
    def workspaces_dir(self) -> Path:
        return self.data_dir / "workspaces"

    @property
    def vaidb_path(self) -> Path:
        return self.data_dir / "vaidb" / "evonet_studio.vaidb"

    @property
    def remote_jobs_dir(self) -> Path:
        return self.data_dir / "remote_jobs"

    @property
    def auth_dir(self) -> Path:
        return self.data_dir / "auth"

    @property
    def audit_dir(self) -> Path:
        return self.data_dir / "audit"

    @property
    def saas_dir(self) -> Path:
        return self.data_dir / "saas"

    @property
    def edge_models_dir(self) -> Path:
        return self.data_dir / "edge_models"

    @property
    def embeddings_dir(self) -> Path:
        return self.data_dir / "models" / "embeddings"

    def ensure_directories(self) -> None:
        for path in (
            self.outputs_dir,
            self.data_dir,
            self.datalake_dir,
            self.registry_dir,
            self.experiments_dir,
            self.workspaces_dir,
            self.vaidb_path.parent,
            self.remote_jobs_dir,
            self.auth_dir,
            self.audit_dir,
            self.saas_dir,
            self.edge_models_dir,
            self.embeddings_dir,
        ):
            path.mkdir(parents=True, exist_ok=True)

    @property
    def jobs_file(self) -> Path:
        return self.data_dir / "jobs_history.json"

    @property
    def cors_origins(self) -> List[str]:
        raw = os.environ.get("EVONET_CORS_ORIGINS", "").strip()
        if not raw:
            return list(_DEFAULT_LOCAL_CORS_ORIGINS)
        if raw == "*":
            return ["*"]
        return [o.strip() for o in raw.split(",") if o.strip()]

    @property
    def safe_read_roots(self) -> List[Path]:
        """Allowed directories for reading user datasets, uploads, and local model artifacts."""
        return [
            self.outputs_dir.resolve(),
            self.datalake_dir.resolve(),
            (self.data_dir / "uploads").resolve(),
            self.edge_models_dir.resolve(),
            self.embeddings_dir.resolve(),
            (self.base_dir / "dataset").resolve(),
        ]

    @property
    def safe_write_roots(self) -> List[Path]:
        """Allowed directories for writing user outputs, datasets, and exported artifacts."""
        return [
            self.outputs_dir.resolve(),
            self.datalake_dir.resolve(),
        ]

    @staticmethod
    def sanitize_filename(name: Optional[str], default: str = "file") -> str:
        """Sanitize an untrusted filename into a safe single-segment basename without traversal."""
        raw = str(name or "").strip()
        if not raw or "\x00" in raw:
            return default
        base = Path(raw.replace("\\", "/")).name
        if base in ("", ".", ".."):
            return default
        cleaned = _SAFE_NAME_RE.sub("_", base).strip(".")
        if not cleaned or cleaned in (".", ".."):
            return default
        return cleaned[:180]

    def resolve_safe_path(
        self,
        raw_path: str,
        allowed_root: Optional[Path] = None,
        allowed_roots: Optional[Sequence[Path]] = None,
    ) -> Path:
        """Resolve a user-provided path and strictly prevent escaping allowed workspace roots."""
        if not raw_path or "\x00" in raw_path:
            raise ValueError("Invalid or empty file path.")
        p = Path(raw_path)
        resolved = p.resolve() if p.is_absolute() else (self.base_dir / p).resolve()

        roots: List[Path] = []
        if allowed_root is not None:
            roots.append(Path(allowed_root).resolve())
        elif allowed_roots is not None:
            roots.extend(Path(r).resolve() for r in allowed_roots)
        else:
            roots = self.safe_read_roots

        if not any(resolved == r or r in resolved.parents for r in roots):
            raise ValueError(f"Path '{raw_path}' escapes allowed workspace directories.")
        return resolved

    def resolve_output_path(self, raw_path: str) -> Path:
        """Strictly resolve a writable output path inside outputs/ or data/datalake/ only."""
        resolved = self.resolve_safe_path(raw_path, allowed_roots=self.safe_write_roots)
        if any(resolved == r for r in self.safe_write_roots):
            raise ValueError("Output path must target a file or subdirectory, not the root directory.")
        return resolved

    _RESTRICTED_OUTPUT_DIRS = frozenset({"legal_reports", "rag_docs"})
    _RESTRICTED_OUTPUT_FILES = frozenset(
        {
            "production_logs.jsonl",
            "arena_dpo_dataset.jsonl",
            "desktop_dpo_training.jsonl",
        }
    )

    def _is_restricted_download_path(self, resolved: Path) -> bool:
        """Block internal audit/DPO/legal/RAG artifacts from generic `/api/files/*` access."""
        out_root = self.outputs_dir.resolve()
        if resolved == out_root or out_root in resolved.parents:
            try:
                rel_parts = [p.lower() for p in resolved.relative_to(out_root).parts]
            except ValueError:
                rel_parts = []
            if rel_parts and rel_parts[0] in self._RESTRICTED_OUTPUT_DIRS:
                return True
            if resolved.name.lower() in self._RESTRICTED_OUTPUT_FILES:
                return True
        if resolved.name.lower() in self._RESTRICTED_OUTPUT_FILES:
            return True
        return False

    def resolve_download_path(self, raw_path: str) -> Path:
        """Strictly resolve a downloadable artifact inside safe user artifact roots only (excludes data/auth, data/tenants, data/audit, outputs/legal_reports, outputs/rag_docs & DPO/production logs)."""
        resolved = self.resolve_safe_path(
            raw_path,
            allowed_roots=self.safe_read_roots,
        )
        if self._is_restricted_download_path(resolved):
            raise ValueError(f"Access denied: '{raw_path}' is a restricted internal artifact.")
        if not resolved.exists() or not resolved.is_file():
            raise FileNotFoundError(f"Artifact not found: '{raw_path}'")
        return resolved

    def list_workspace_files(self) -> Dict[str, Any]:
        """Scan outputs/ and data/ for datasets, downloadable artifacts, and local models."""
        datasets: List[Dict[str, Any]] = []
        artifacts: List[Dict[str, Any]] = []
        local_models: List[str] = []

        dataset_exts = {".jsonl", ".json", ".csv", ".txt"}
        artifact_exts = {".gguf", ".onnx", ".jsonl", ".json", ".gz", ".zip", ".vaidb"}

        def _rel(path: Path) -> str:
            try:
                return path.relative_to(self.base_dir).as_posix()
            except ValueError:
                return path.as_posix()

        out_root_resolved = self.outputs_dir.resolve()
        for scan_root in (self.outputs_dir, self.datalake_dir, self.data_dir / "uploads"):
            if not scan_root.exists():
                continue
            scan_root_resolved = scan_root.resolve()
            for root_dir, dirs, files in os.walk(scan_root_resolved, followlinks=False):
                root_p = Path(root_dir)
                if root_p == out_root_resolved:
                    dirs[:] = [d for d in dirs if d.lower() not in self._RESTRICTED_OUTPUT_DIRS]
                if "adapter_config.json" in files or "config.json" in files:
                    local_models.append(_rel(root_p))
                for fname in sorted(files):
                    fp = root_p / fname
                    if fp.is_symlink() or not fp.is_file():
                        continue
                    try:
                        fp_res = fp.resolve()
                        if scan_root_resolved not in fp_res.parents:
                            continue
                    except OSError:
                        continue
                    if self._is_restricted_download_path(fp_res):
                        continue
                    ext = fp.suffix.lower()
                    size_kb = round(fp.stat().st_size / 1024.0, 2)
                    rel_path = _rel(fp)
                    if ext in dataset_exts and not fname.endswith(".onnx.json") and fname != "jobs_history.json":
                        datasets.append({"path": rel_path, "name": fname, "size_kb": size_kb})
                    if ext in artifact_exts and fname != "jobs_history.json":
                        artifacts.append(
                            {
                                "path": rel_path,
                                "name": fname,
                                "size_kb": size_kb,
                                "download_url": f"/api/files/download?path={quote(rel_path, safe='/')}",
                            }
                        )

        return {
            "datasets": datasets[:120],
            "artifacts": artifacts[:120],
            "local_models": sorted(set(local_models))[:80],
        }


def get_default_config(offline_mode: bool = False) -> StudioConfig:
    return StudioConfig(offline_mode=offline_mode)
