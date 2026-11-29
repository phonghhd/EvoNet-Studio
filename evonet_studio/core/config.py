"""Centralized configuration for EvoNet-Studio (vietnamese-ai v31.3.0)."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional


@dataclass
class StudioConfig:
    """Configuration container for paths, runtime flags, and security limits."""

    base_dir: Path = field(default_factory=lambda: Path.cwd())
    outputs_dir: Path = field(default_factory=lambda: Path("outputs"))
    data_dir: Path = field(default_factory=lambda: Path("data"))
    offline_mode: bool = False
    default_host: str = "0.0.0.0"
    default_port: int = 7860
    api_server_port: int = 8000
    enterprise_port: int = 8080
    gpu_hourly_rate_usd: float = 2.10
    electricity_rate_vnd_kwh: float = 3000.0
    max_upload_bytes: int = 32 * 1024 * 1024

    def __post_init__(self) -> None:
        self.base_dir = Path(self.base_dir).resolve()
        if not self.outputs_dir.is_absolute():
            self.outputs_dir = (self.base_dir / self.outputs_dir).resolve()
        if not self.data_dir.is_absolute():
            self.data_dir = (self.base_dir / self.data_dir).resolve()
        if os.environ.get("EVONET_OFFLINE", "").lower() in ("1", "true", "yes"):
            self.offline_mode = True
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
        ):
            path.mkdir(parents=True, exist_ok=True)

    def resolve_safe_path(self, raw_path: str, allowed_root: Optional[Path] = None) -> Path:
        """Resolve a user-provided path and prevent escaping allowed_root when enforced."""
        p = Path(raw_path)
        resolved = p.resolve() if p.is_absolute() else (self.base_dir / p).resolve()
        if allowed_root is not None:
            root = Path(allowed_root).resolve()
            if root not in resolved.parents and resolved != root:
                raise ValueError(f"Path '{raw_path}' escapes allowed root '{root}'.")
        return resolved


def get_default_config(offline_mode: bool = False) -> StudioConfig:
    return StudioConfig(offline_mode=offline_mode)
