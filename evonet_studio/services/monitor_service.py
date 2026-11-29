"""System, GPU, Cost, and Framework Status monitoring powered by vietnamese-ai v31.3.0."""

from __future__ import annotations

import platform
import time
from typing import Any, Dict, List

import vietnamese_ai
from vietnamese_ai.monitor.cost_engine import MayTinhTien
from vietnamese_ai.monitor.gpu_monitor import TheoDoiGPU
from vietnamese_ai.monitor.system_monitor import TheoDoiHeThong
from vietnamese_ai.utils.feature_status import bao_cao_ranh_gioi_he_thong

from evonet_studio.core.config import StudioConfig


class MonitorService:
    """Zero-dependency hardware, GPU, cost, and framework capability monitor."""

    def __init__(self, config: StudioConfig) -> None:
        self.config = config
        self.sys_monitor = TheoDoiHeThong()
        self.gpu_monitor = TheoDoiGPU()
        # MayTinhTien operates in VND; we track both VND (electric + rental) and USD GPU estimates.
        self.cost_engine = MayTinhTien(
            gia_dien_kwh=config.electricity_rate_vnd_kwh,
            gia_thue_gpu_gio=config.gpu_hourly_rate_usd * 25500.0,
        )
        self.total_gpu_cost_usd: float = 0.0
        self.training_hours: float = 0.0
        self._started_at = time.time()

    def get_system_stats(self) -> Dict[str, Any]:
        sys_info = self.sys_monitor.lay_thong_tin()
        ram_total_mb = float(sys_info.get("ram_tong_mb", 0) or 0)
        ram_used_mb = float(sys_info.get("ram_su_dung_mb", 0) or 0)
        ram_total_gb = round(ram_total_mb / 1024.0, 2)
        ram_used_gb = round(ram_used_mb / 1024.0, 2)
        ram_percent = round((ram_used_mb / ram_total_mb) * 100.0, 1) if ram_total_mb > 0 else 0.0

        raw_gpus = []
        try:
            raw_gpus = self.gpu_monitor.lay_thong_tin_tat_ca_gpu() or []
        except Exception:
            raw_gpus = []

        gpus: List[Dict[str, Any]] = []
        total_power_w = 0.0
        for g in raw_gpus:
            vram_used_mb = float(g.get("vram_su_dung_mb", g.get("vram_used_mb", 0)) or 0)
            vram_total_mb = float(g.get("vram_tong_mb", g.get("vram_total_mb", 0)) or 0)
            power_w = float(g.get("cong_suat_w", g.get("power_w", 0)) or 0)
            total_power_w += power_w
            gpus.append(
                {
                    "id": g.get("id", len(gpus)),
                    "name": g.get("ten", g.get("name", "NVIDIA GPU")),
                    "vram_used": round(vram_used_mb / 1024.0, 2),
                    "vram_total": round(vram_total_mb / 1024.0, 2),
                    "temp": g.get("nhiet_do_c", g.get("temp", 0)),
                    "util": g.get("tai_phan_tram", g.get("util", 0)),
                    "power_w": power_w,
                }
            )

        if not gpus:
            gpus = [
                {
                    "id": 0,
                    "name": "No NVIDIA GPU detected (CPU/Edge Mode)",
                    "vram_used": 0.0,
                    "vram_total": 0.0,
                    "temp": 0,
                    "util": 0,
                    "power_w": 0.0,
                }
            ]

        if total_power_w > 0:
            self.cost_engine.cap_nhat_muc_tieu_thu(total_power_w)

        return {
            "cpu_percent": float(sys_info.get("cpu_phan_tram", 0.0) or 0.0),
            "ram_used": ram_used_gb,
            "ram_total": ram_total_gb,
            "ram_percent": ram_percent,
            "gpus": gpus,
            "cost": self.get_cost_report(),
            "uptime_seconds": round(time.time() - self._started_at, 1),
        }

    def record_training_cost(self, elapsed_hours: float, hourly_rate_usd: float | None = None) -> float:
        rate = self.config.gpu_hourly_rate_usd if hourly_rate_usd is None else float(hourly_rate_usd)
        cost = max(0.0, elapsed_hours) * max(0.0, rate)
        self.training_hours += max(0.0, elapsed_hours)
        self.total_gpu_cost_usd += cost
        return cost

    def get_gpu_cost_display(self) -> str:
        return f"${self.total_gpu_cost_usd:.2f}"

    def get_cost_report(self) -> Dict[str, Any]:
        engine_report = self.cost_engine.lay_bao_cao_chi_phi()
        return {
            "estimated_gpu_usd": round(self.total_gpu_cost_usd, 4),
            "estimated_gpu_usd_display": self.get_gpu_cost_display(),
            "training_hours": round(self.training_hours, 4),
            "power_kwh": engine_report.get("tong_kwh", 0.0),
            "electricity_vnd": engine_report.get("chi_phi_dien_vnd", 0.0),
            "rental_vnd": engine_report.get("chi_phi_thue_vnd", 0.0),
            "total_vnd": engine_report.get("tong_chi_phi_vnd", 0.0),
        }

    def get_status_map(self) -> Dict[str, Any]:
        return bao_cao_ranh_gioi_he_thong()

    def get_diagnostics(self) -> Dict[str, Any]:
        stats = self.get_system_stats()
        deps_status = {}
        for mod in ("numpy", "fastapi", "uvicorn", "pypdf", "networkx", "torch", "transformers", "peft", "trl", "unsloth", "vllm"):
            try:
                __import__(mod)
                deps_status[mod] = True
            except Exception:
                deps_status[mod] = False

        return {
            "studio_version": "2.0.0-native",
            "vietnamese_ai_version": getattr(vietnamese_ai, "__version__", "unknown"),
            "python_version": platform.python_version(),
            "platform": platform.platform(),
            "offline_mode": self.config.offline_mode,
            "dependencies": deps_status,
            "hardware": {
                "cpu_percent": stats["cpu_percent"],
                "ram_used_gb": stats["ram_used"],
                "ram_total_gb": stats["ram_total"],
                "gpu_count": sum(1 for g in stats["gpus"] if g["vram_total"] > 0),
                "gpus": stats["gpus"],
            },
            "status_map": self.get_status_map(),
        }
