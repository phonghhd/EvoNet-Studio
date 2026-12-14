"""StudioEngine Facade — coordinates all vietnamese-ai v31.3.0 services and async jobs."""

from __future__ import annotations

import gc
import time
from typing import Any, Dict, Iterator, List, Optional, Tuple

from evonet_studio.core.cluster_backends import build_cluster_runtime
from evonet_studio.core.config import StudioConfig, get_default_config
from evonet_studio.core.hardware import clear_accelerator_cache
from evonet_studio.core.job_manager import JobManager, JobRecord
from evonet_studio.core.tracing import TraceStore
from evonet_studio.services.agent_service import AgentService
from evonet_studio.services.data_service import DataService
from evonet_studio.services.deploy_service import DeployService
from evonet_studio.services.eval_service import EvalService
from evonet_studio.services.monitor_service import MonitorService
from evonet_studio.services.rag_service import RagService
from evonet_studio.services.training_service import TrainingService


class StudioEngine:
    """
    Unified facade for EvoNet-Studio v2 powered natively by `vietnamese-ai==31.3.0`.

    Delegates all heavy work to modular domain services while preserving backwards-compatible
    helper methods for existing callers and QA tests.
    """

    def __init__(self, config: Optional[StudioConfig] = None, offline_mode: bool = False) -> None:
        self.config = config or get_default_config(offline_mode=offline_mode)
        self.jobs = JobManager(
            storage_path=self.config.jobs_file,
            max_jobs=80 if self.config.low_memory_mode else 200,
            max_concurrent_heavy_jobs=1 if self.config.low_memory_mode else None,
        )
        self.logs: List[str] = []

        self.monitor = MonitorService(self.config)
        try:
            sys_stats = self.monitor.get_system_stats()
            accel_meta = sys_stats.get("accelerator") if isinstance(sys_stats.get("accelerator"), dict) else {}
            detected_gpus = sum(1 for g in (sys_stats.get("gpus") or []) if float(g.get("vram_total", 0) or 0) > 0)
            detected_backend = str(accel_meta.get("primary_backend") or ("cuda" if detected_gpus > 0 else "cpu"))
        except Exception:
            detected_gpus = 0
            detected_backend = "cpu"
        self.jobs.configure_gpu_scheduler(total_gpus=detected_gpus, backend=detected_backend)
        self.cluster = build_cluster_runtime(self.config.data_dir)
        self.traces = TraceStore(
            self.config.data_dir / "traces.db",
            max_traces=300 if self.config.low_memory_mode else 1000,
        )
        self.data = DataService(self.config, self.jobs)
        self.training = TrainingService(self.config, self.jobs, self.monitor)
        self.rag = RagService(self.config, cluster_runtime=self.cluster)
        self.deploy = DeployService(self.config, self.jobs)
        self.agents = AgentService(self.config, self.data, self.rag, deploy_service=self.deploy)
        self.eval = EvalService(self.config, self.jobs, self.data, self.rag, agent_service=self.agents, deploy_service=self.deploy)

    # ------------------------------------------------------------------
    # Backwards-compatible properties & logging
    # ------------------------------------------------------------------
    @property
    def is_training(self) -> bool:
        return self.jobs.has_running_job("training")

    @property
    def available_models(self) -> List[str]:
        return self.training.get_models()

    def log(self, message: str) -> None:
        ts = time.strftime("%H:%M:%S")
        self.logs.append(f"[{ts}] {message}")
        if len(self.logs) > 500:
            self.logs = self.logs[-400:]

    def get_logs(self) -> str:
        return "\n".join(self.logs)

    # ------------------------------------------------------------------
    # Overview & System Monitoring
    # ------------------------------------------------------------------
    def get_overview(self) -> Dict[str, Any]:
        diag = self.monitor.get_diagnostics()
        return {
            "studio": "EvoNet-Studio Pro v2 (Pure Native)",
            "vietnamese_ai_version": diag["vietnamese_ai_version"],
            "python_version": diag["python_version"],
            "offline_mode": self.config.offline_mode,
            "low_memory_mode": self.config.low_memory_mode,
            "active_jobs": sum(
                1 for j in self.jobs.list_jobs(limit=50) if j["status"] in ("pending", "running")
            ),
            "total_jobs": len(self.jobs.list_jobs(limit=50)),
            "hardware": diag["hardware"],
            "accelerator": diag.get("accelerator"),
            "runtime_policy": diag.get("runtime_policy"),
            "hardware_profile": diag.get("hardware_profile"),
            "gpu_scheduler": self.jobs.gpu_scheduler.status(),
            "cost": self.monitor.get_cost_report(),
            "rag_stats": self.rag.get_stats(),
            "server_status": self.deploy.get_server_status(),
            "loaded_chat_model": self.agents.loaded_model_info,
            "dependencies": diag["dependencies"],
            "portal_url": self.config.portal_url,
            "machine_mac": self.config.get_machine_mac(),
        }

    def get_system_stats(self) -> Dict[str, Any]:
        return self.monitor.get_system_stats()

    def get_gpu_cost_stats(self) -> str:
        return self.monitor.get_gpu_cost_display()

    def free_memory(self) -> Dict[str, Any]:
        """Release cached local model weights, run garbage collection, and clear CUDA/ROCm/MPS/XPU/XLA cache."""
        before = self.monitor.get_system_stats()
        unloaded = self.agents.unload_cached_models()
        gc_collected = gc.collect()
        cache_info = clear_accelerator_cache()
        after = self.monitor.get_system_stats()
        return {
            "status": "ok",
            "unloaded": unloaded,
            "gc_collected": gc_collected,
            "cuda_cache_cleared": bool(cache_info.get("cuda_cache_cleared", False)),
            "accelerator_cache_cleared": bool(cache_info.get("cleared", False)),
            "cleared_backends": list(cache_info.get("cleared_backends") or []),
            "low_memory_mode": self.config.low_memory_mode,
            "ram_used_before_gb": before.get("ram_used", 0.0),
            "ram_used_after_gb": after.get("ram_used", 0.0),
        }

    # ------------------------------------------------------------------
    # Models & Training / Alignment / Remote GPU
    # ------------------------------------------------------------------
    def get_models(self) -> List[str]:
        return self.training.get_models()

    def fetch_trending_models(self) -> List[str]:
        return self.training.fetch_trending_models()

    def suggest_hyperparameters(self, dataset_path: str) -> Tuple[int, int, float]:
        return self.training.suggest_hyperparameters(dataset_path)

    def start_training(
        self,
        model_name: str,
        dataset_path: str,
        epochs: int = 3,
        batch_size: int = 2,
        learning_rate: float = 2e-4,
        lora_rank: int = 16,
        lora_alpha: int = 16,
        output_dir: str = "outputs/evonet_model",
        task: str = "sft",
        warmup_steps: int = 10,
        max_seq_length: int = 2048,
        use_rslora: bool = False,
        use_dora: bool = False,
        accel_mode: str = "auto",
        beta: float = 0.1,
        is_vision: bool = False,
        is_bitnet: bool = False,
        is_distributed: bool = False,
        is_agent: bool = False,
        tool_format: str = "ChatML",
    ) -> JobRecord:
        return self.training.start_training_job(
            model_name=model_name,
            dataset_path=dataset_path,
            task=task,
            epochs=epochs,
            batch_size=batch_size,
            learning_rate=learning_rate,
            lora_rank=lora_rank,
            lora_alpha=lora_alpha,
            warmup_steps=warmup_steps,
            max_seq_length=max_seq_length,
            use_rslora=use_rslora,
            use_dora=use_dora,
            accel_mode=accel_mode,
            beta=beta,
            output_dir=output_dir,
            is_vision=is_vision,
            is_bitnet=is_bitnet,
            is_distributed=is_distributed,
            is_agent=is_agent,
            tool_format=tool_format,
        )

    def estimate_vram(self, **kwargs: Any) -> Dict[str, Any]:
        return self.training.estimate_vram(**kwargs)

    # ------------------------------------------------------------------
    # DataLake, Data Defense, Cleaner & Synthesis
    # ------------------------------------------------------------------
    def analyze_dataset(self, file_path: str) -> str:
        return self.data.analyze_dataset(file_path)

    def clean_dataset(
        self,
        file_path: str,
        output_path: str,
        remove_dups: bool = True,
        remove_short: bool = True,
        mask_pii: bool = True,
    ) -> str:
        return self.data.clean_dataset(
            file_path=file_path,
            output_path=output_path,
            remove_dups=remove_dups,
            remove_short=remove_short,
            mask_pii=mask_pii,
        )

    def fetch_llm_models(self, provider: str, api_key: str = "") -> List[str]:
        return self.data.fetch_llm_models(provider, api_key)

    # ------------------------------------------------------------------
    # RAG, Chat, Prompt, Swarm & DAG
    # ------------------------------------------------------------------
    def build_vector_db(self, file_path: str, chunk_size: int = 300) -> str:
        try:
            res = self.rag.ingest_file(file_path, chunk_size=chunk_size)
            return f"Database built successfully ({res['chunks']} chunks indexed in .vaidb)."
        except Exception as exc:
            return f"Error building database: {exc}"

    def load_chat_model(self, model_path: str, backend: str = "auto") -> str:
        return self.agents.load_chat_model(model_path, backend=backend)

    def chat_inference_stream(
        self,
        message: str,
        history: Optional[List[Any]] = None,
        enable_memgpt: bool = False,
        enable_rag: bool = False,
        show_speed: bool = True,
    ) -> Iterator[str]:
        return self.agents.chat_inference_stream(
            message=message,
            history=history,
            enable_memgpt=enable_memgpt,
            enable_rag=enable_rag,
            show_speed=show_speed,
        )

    def optimize_prompt(
        self,
        raw_prompt: str,
        provider: str = "offline",
        api_key: str = "",
        model_name: str = "gemini-2.5-flash",
    ) -> str:
        return self.agents.optimize_prompt(raw_prompt, provider=provider, api_key=api_key, model_name=model_name)

    def run_swarm_test(self, task: str, model_path: str = "") -> Dict[str, Any]:
        return self.agents.run_swarm(task, model_path=model_path)

    # ------------------------------------------------------------------
    # Arena, Telemetry, Eval Gate, Benchmarks
    # ------------------------------------------------------------------
    def arena_chat(
        self,
        prompt: str,
        provider: str = "offline",
        api_key: str = "",
        model_name: str = "gemini-2.5-flash",
    ) -> Tuple[str, str]:
        return self.eval.arena_chat(prompt, provider=provider, api_key=api_key, model_name=model_name)

    def save_arena_vote(self, prompt: str, chosen: str, rejected: str) -> str:
        return self.eval.save_arena_vote(prompt, chosen, rejected)

    def get_telemetry_logs(self) -> List[Dict[str, Any]]:
        return self.eval.get_telemetry_logs()

    def convert_log_to_dpo(self, prompt: str, chosen: str, rejected: str) -> str:
        return self.eval.save_arena_vote(prompt, chosen, rejected)

    def evaluate_model(
        self,
        model_path: str = "outputs/evonet_model",
        dataset_path: str = "",
        method: str = "Statistical (Perplexity)",
        metric_name: str = "Perplexity",
        judge_provider: str = "offline",
        judge_model: str = "gemini-2.5-flash",
        api_key: str = "",
        sample_size: int = 10,
    ) -> Dict[str, Any]:
        return self.eval.evaluate_model(
            model_path=model_path,
            dataset_path=dataset_path,
            method=method,
            metric_name=metric_name,
            judge_provider=judge_provider,
            judge_model=judge_model,
            api_key=api_key,
            sample_size=sample_size,
        )

    # ------------------------------------------------------------------
    # Registry, LoRA, Export & Deployment
    # ------------------------------------------------------------------
    def get_lora_adapters(self) -> List[List[str]]:
        return self.deploy.get_lora_adapters()

    def export_gguf(self, model_path: str, quantization: str = "q4_k_m") -> Dict[str, Any]:
        return self.deploy.export_gguf(model_path, quantization=quantization)

    def export_onnx(self, model_path: str = "outputs/evonet_model", output_path: str = "") -> Dict[str, Any]:
        return self.deploy.export_onnx(model_path=model_path, output_path=output_path)

    def close(self) -> None:
        self.deploy.stop_server()
        self.rag.close()
        self.traces.close()
