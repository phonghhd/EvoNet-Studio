"""System, GPU, Cost, and Framework Status monitoring powered by vietnamese-ai v31.3.0."""

from __future__ import annotations

import datetime
import json
import os
import platform
import threading
import time
from typing import Any, Dict, List

import vietnamese_ai
from vietnamese_ai.monitor.cost_engine import MayTinhTien
from vietnamese_ai.monitor.gpu_monitor import TheoDoiGPU
from vietnamese_ai.monitor.system_monitor import TheoDoiHeThong
from vietnamese_ai.utils.feature_status import bao_cao_ranh_gioi_he_thong

from evonet_studio.core.config import StudioConfig


class MonitorService:
    """Zero-dependency hardware, GPU, cost, and framework capability monitor with persistent GPU cost telemetry."""

    def __init__(self, config: StudioConfig) -> None:
        self.config = config
        self._lock = threading.RLock()
        self._usage_file = config.data_dir / "monitor_usage.json"
        self.sys_monitor = TheoDoiHeThong()
        self.gpu_monitor = TheoDoiGPU()
        # MayTinhTien operates in VND; we track both VND (electric + rental) and USD GPU estimates.
        self.cost_engine = MayTinhTien(
            gia_dien_kwh=config.electricity_rate_vnd_kwh,
            gia_thue_gpu_gio=config.gpu_hourly_rate_usd * 25500.0,
        )
        self.total_gpu_cost_usd: float = 0.0
        self.training_hours: float = 0.0
        self._cost_sessions: List[Dict[str, Any]] = []
        self._started_at = time.time()
        self._load_usage()

    def _load_usage(self) -> None:
        if not self._usage_file.is_file():
            return
        try:
            data = json.loads(self._usage_file.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                self.total_gpu_cost_usd = max(0.0, float(data.get("total_gpu_cost_usd", 0.0) or 0.0))
                self.training_hours = max(0.0, float(data.get("training_hours", 0.0) or 0.0))
                sess = data.get("sessions")
                self._cost_sessions = list(sess[-200:]) if isinstance(sess, list) else []
        except Exception:
            pass

    def _save_usage(self) -> None:
        try:
            self._usage_file.parent.mkdir(parents=True, exist_ok=True)
            payload = {
                "total_gpu_cost_usd": round(self.total_gpu_cost_usd, 6),
                "training_hours": round(self.training_hours, 6),
                "updated_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
                "sessions": self._cost_sessions[-200:],
            }
            tmp = self._usage_file.with_suffix(".tmp")
            tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
            os.replace(tmp, self._usage_file)
        except Exception:
            pass

    def reload_from_disk(self) -> None:
        with self._lock:
            self.total_gpu_cost_usd = 0.0
            self.training_hours = 0.0
            self._cost_sessions = []
            self._load_usage()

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

    def record_training_cost(
        self,
        elapsed_hours: float,
        hourly_rate_usd: float | None = None,
        *,
        label: str = "training",
    ) -> float:
        rate = self.config.gpu_hourly_rate_usd if hourly_rate_usd is None else float(hourly_rate_usd)
        hrs = max(0.0, float(elapsed_hours))
        cost = hrs * max(0.0, rate)
        with self._lock:
            self.training_hours += hrs
            self.total_gpu_cost_usd += cost
            self._cost_sessions.append(
                {
                    "timestamp": datetime.datetime.now(datetime.timezone.utc).isoformat(),
                    "label": str(label or "training")[:80],
                    "hours": round(hrs, 6),
                    "rate_usd": round(max(0.0, rate), 4),
                    "cost_usd": round(cost, 6),
                }
            )
            if len(self._cost_sessions) > 200:
                self._cost_sessions = self._cost_sessions[-200:]
            self._save_usage()
        return cost

    def get_gpu_cost_display(self) -> str:
        with self._lock:
            return f"${self.total_gpu_cost_usd:.2f}"

    def get_cost_report(self) -> Dict[str, Any]:
        engine_report = self.cost_engine.lay_bao_cao_chi_phi()
        with self._lock:
            return {
                "estimated_gpu_usd": round(self.total_gpu_cost_usd, 4),
                "estimated_gpu_usd_display": self.get_gpu_cost_display(),
                "training_hours": round(self.training_hours, 4),
                "recorded_sessions": len(self._cost_sessions),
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
