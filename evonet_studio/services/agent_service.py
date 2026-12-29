"""Chat/Edge Inference, MemGPT, Native Tool-Calling ReAct, Multimodal Vision,
Structured Outputs, Auto-Prompt Optimizer, Multi-Agent Swarm, and DAG Workflow Service.

Modular architecture (Track #4 + Track #5):
  - `agent_tool_runtime.py`: Native OpenAI/Ollama/vLLM/Gemini tools + Multi-Step ReAct + HITL + Vision + JSON Schema
  - `agent_llm_providers.py`: Sync & Async upstream HTTP/SSE streamers + Local Model/LoRA Inventory scanner
  - `agent_sessions.py`: Persistent AES-256-GCM chat config, multi-session history, DPO pairs & tenant memory
  - `agent_workflows.py`: LLMOps Workflow DAG engine + Department Prompt Library
"""

from __future__ import annotations

from collections import OrderedDict
import json
import os
import threading
import time
from pathlib import Path
from typing import Any, AsyncIterator, Callable, Dict, Iterator, List, Optional

from vietnamese_ai.agents.long_term_memory import HethongNhoMemGPT
from vietnamese_ai.agents.swarm import HeThongSwarm, TacTuSwarm
from vietnamese_ai.edge.model_hub import QuanLyMoHinhEdge
from vietnamese_ai.edge.native_inference import DongCoSuyLuanEdge
from vietnamese_ai.studio.builder import StudioKeoTha

from evonet_studio.core.config import StudioConfig
from evonet_studio.services.agent_llm_providers import (
    astream_upstream_llm as _astream_upstream_llm,
    generate_local_swarm_reply as _generate_local_swarm_reply,
    load_hf_transformers_model as _load_hf_transformers_model,
    load_mlx_chat_runtime as _load_mlx_chat_runtime,
    scan_local_model_inventory as _scan_local_model_inventory,
    stream_upstream_llm as _stream_upstream_llm,
)
from evonet_studio.services.agent_sessions import AgentSessionStoreMixin
from evonet_studio.services.agent_tool_runtime import (
    build_schema_system_instruction,
    describe_images_offline,
    enforce_structured_output,
    normalize_vision_images,
    run_native_react_loop,
    stream_native_react_loop,
)
from evonet_studio.services.agent_workflows import AgentWorkflowPromptMixin
from evonet_studio.services.data_service import DataService
from evonet_studio.services.rag_service import RagService


class _StudioLocalAgentLLM:
    """Adapter bridging Studio's loaded MLX/HF/API/Edge model to vietnamese-ai TacTuSwarm."""

    def __init__(self, agent_service: "AgentService") -> None:
        self._svc = agent_service
        self.last_backend = "none"
        self.used_real_llm = False

    def sinh_van_ban(self, prompt: str, **kwargs: Any) -> str:
        text, backend, is_real = _generate_local_swarm_reply(self._svc, prompt)
        self.last_backend = backend
        self.used_real_llm = self.used_real_llm or is_real
        return text

    def __call__(self, prompt: str) -> str:
        return self.sinh_van_ban(prompt)


class AgentService(AgentSessionStoreMixin, AgentWorkflowPromptMixin):
    """Provides Chat & Edge Inference (GGUF/HF/Ollama/API), Vision, JSON Schema, Native ReAct Tools,
    MemGPT, Auto-Prompt, Swarm, and DAG Workflows.
    """

    def __init__(
        self,
        config: StudioConfig,
        data_service: DataService,
        rag_service: RagService,
        deploy_service: Optional[Any] = None,
    ) -> None:
        self.config = config
        self.data_service = data_service
        self.rag_service = rag_service
        self.deploy_service = deploy_service

        self.edge_hub = QuanLyMoHinhEdge(thu_muc_luu=config.edge_models_dir)
        self.edge_engine: Optional[DongCoSuyLuanEdge] = None
        self.mlx_runtime: Optional[Any] = None
        self.api_llm_wrapper: Optional[Any] = None
        self.loaded_chat_model: Optional[Any] = None
        self.loaded_chat_tokenizer: Optional[Any] = None
        self.loaded_model_info: Dict[str, Any] = {"backend": "none", "model": None}

        self._session_lock = threading.RLock()
        self._edge_init_lock = threading.Lock()
        self._max_sessions = 128
        self._memgpt_sessions: "OrderedDict[str, HethongNhoMemGPT]" = OrderedDict()
        self._session_wrappers: "OrderedDict[str, Any]" = OrderedDict()
        self._session_model_info: "OrderedDict[str, Dict[str, Any]]" = OrderedDict()
        self._session_provider_specs: "OrderedDict[str, Dict[str, Any]]" = OrderedDict()
        self._chat_sessions_dir = self.config.data_dir / "chat_sessions"
        self._chat_configs_dir = self.config.data_dir / "chat_configs"
        self._prompt_library_file = self.config.data_dir / "prompt_library.json"
        self._workflows_file = self.config.data_dir / "workflows.json"
        self._agent_memory_dir = self.config.data_dir / "agent_memory"
        self._chat_sessions_dir.mkdir(parents=True, exist_ok=True)
        self._chat_configs_dir.mkdir(parents=True, exist_ok=True)
        self._agent_memory_dir.mkdir(parents=True, exist_ok=True)
        self._ensure_default_prompts()
        self._memgpt_sessions["default"] = HethongNhoMemGPT(
            system_prompt="Bạn là trợ lý AI của EvoNet-Studio (vietnamese-ai v31.3.0).",
            max_core_tokens=2000,
            vector_store=rag_service.rag_pipeline.csdl_vector,
        )

        self.classic_studio = StudioKeoTha(ten="EvoNet-Studio ML Canvas")
        self.dag_nodes_config: List[Dict[str, Any]] = [
            {"id": "ingest", "type": "data_ingest", "label": "Nạp DataLake"},
            {"id": "defense", "type": "data_defense", "label": "Quét Data Defense & PII"},
            {"id": "eval_gate", "type": "eval_gate", "label": "Kiểm định Eval Gate 4 Trục"},
        ]

    @property
    def memgpt(self) -> HethongNhoMemGPT:
        """Backwards-compatible accessor for the default session's MemGPT instance."""
        return self.get_memgpt("default")

    def unload_cached_models(self) -> List[str]:
        """Release in-RAM local model weights and idle wrappers to reclaim RAM/VRAM (Low-Memory helper)."""
        unloaded: List[str] = []
        if self.edge_engine is not None:
            self.edge_engine = None
            unloaded.append("edge_engine")
        if self.mlx_runtime is not None:
            self.mlx_runtime = None
            unloaded.append("mlx_runtime")
        if self.loaded_chat_model is not None:
            self.loaded_chat_model = None
            unloaded.append("loaded_chat_model")
        if self.loaded_chat_tokenizer is not None:
            self.loaded_chat_tokenizer = None
            unloaded.append("loaded_chat_tokenizer")
        if self.loaded_model_info.get("backend") in ("edge", "transformers", "hf", "local", "mlx", "mlx_apple"):
            self.loaded_model_info = {"backend": "none", "model": None}
        with self._session_lock:
            if len(self._session_wrappers) > 4:
                while len(self._session_wrappers) > 4:
                    self._session_wrappers.popitem(last=False)
                unloaded.append("idle_session_wrappers")
        return unloaded

    def get_memgpt(self, session_key: str = "default") -> HethongNhoMemGPT:
        """Return an isolated MemGPT memory instance scoped strictly to `session_key`."""
        key = (session_key or "default").strip() or "default"
        with self._session_lock:
            existing = self._memgpt_sessions.get(key)
            if existing is not None:
                self._memgpt_sessions.move_to_end(key)
                return existing
            vs = self.rag_service.rag_pipeline.csdl_vector if key == "default" else None
            inst = HethongNhoMemGPT(
                system_prompt="Bạn là trợ lý AI của EvoNet-Studio (vietnamese-ai v31.3.0).",
                max_core_tokens=2000,
                vector_store=vs,
            )
            self._memgpt_sessions[key] = inst
            while len(self._memgpt_sessions) > max(2, self._max_sessions):
                oldest_k, oldest_val = self._memgpt_sessions.popitem(last=False)
                if oldest_k == "default":
                    self._memgpt_sessions["default"] = oldest_val
                    if len(self._memgpt_sessions) <= 2:
                        break
                    continue
            return inst

    def get_loaded_model_info(self, session_key: str = "default") -> Dict[str, Any]:
        key = (session_key or "default").strip() or "default"
        with self._session_lock:
            if key != "default" and key in self._session_model_info:
                return dict(self._session_model_info[key])
            return dict(self.loaded_model_info)

    def _get_active_provider_spec(self, session_key: str = "default") -> Optional[Dict[str, Any]]:
        key = (session_key or "default").strip() or "default"
        with self._session_lock:
            spec = self._session_provider_specs.get(key) if key != "default" else self._session_provider_specs.get("default")
            if spec is None and key != "default":
                spec = self._session_provider_specs.get("default")
            return dict(spec) if spec else None

    # ------------------------------------------------------------------
    # Upstream Providers & Local Model Inventory (delegated to agent_llm_providers.py)
    # ------------------------------------------------------------------
    @classmethod
    def stream_upstream_llm(
        cls,
        *,
        provider: str,
        model: str,
        messages: List[Dict[str, Any]],
        api_key: str = "",
        base_url: str = "",
        temperature: float = 0.7,
        max_tokens: int = 512,
        timeout_sec: float = 60.0,
        images: Optional[List[Dict[str, Any]]] = None,
        response_schema: Optional[Dict[str, Any]] = None,
        response_schema_name: str = "structured_response",
    ) -> Iterator[str]:
        yield from _stream_upstream_llm(
            provider=provider,
            model=model,
            messages=messages,
            api_key=api_key,
            base_url=base_url,
            temperature=temperature,
            max_tokens=max_tokens,
            timeout_sec=timeout_sec,
            images=images,
            response_schema=response_schema,
            response_schema_name=response_schema_name,
        )

    @classmethod
    async def astream_upstream_llm(
        cls,
        *,
        provider: str,
        model: str,
        messages: List[Dict[str, Any]],
        api_key: str = "",
        base_url: str = "",
        temperature: float = 0.7,
        max_tokens: int = 512,
        timeout_sec: float = 60.0,
        transport: Optional[Any] = None,
        images: Optional[List[Dict[str, Any]]] = None,
        response_schema: Optional[Dict[str, Any]] = None,
        response_schema_name: str = "structured_response",
    ) -> AsyncIterator[str]:
        async for chunk in _astream_upstream_llm(
            provider=provider,
            model=model,
            messages=messages,
            api_key=api_key,
            base_url=base_url,
            temperature=temperature,
            max_tokens=max_tokens,
            timeout_sec=timeout_sec,
            transport=transport,
            images=images,
            response_schema=response_schema,
            response_schema_name=response_schema_name,
        ):
            yield chunk

    def list_local_model_inventory(self) -> Dict[str, Any]:
        return _scan_local_model_inventory(
            base_dir=self.config.base_dir,
            outputs_dir=self.config.outputs_dir,
            edge_models_dir=self.config.edge_models_dir,
            deploy_service=self.deploy_service,
        )

    # ------------------------------------------------------------------
    # Chat & Edge Inference (+ Multimodal Vision & Structured JSON Schema)
    # ------------------------------------------------------------------
    def load_chat_model(
        self,
        model_path: str,
        backend: str = "auto",
        provider: str = "",
        api_key: str = "",
        base_url: str = "",
        session_key: str = "default",
        save_config: bool = False,
        system_prompt: Optional[str] = None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
        lora_path: str = "",
        quantization: str = "auto",
        hf_token: str = "",
    ) -> str:
        backend_norm = backend.lower().strip()
        key = (session_key or "default").strip() or "default"
        resolved_alias_meta: Optional[Dict[str, Any]] = None
        if self.deploy_service is not None and "@" in str(model_path or ""):
            resolved_path, resolved_alias_meta = self.deploy_service.resolve_model_alias(model_path)
            if resolved_alias_meta:
                model_path = resolved_path
        try:
            if backend_norm in ("gemini", "openai", "openai_compat", "ollama", "vllm") or provider:
                prov = (provider or backend_norm).strip().lower()
                if prov == "openai_compat":
                    prov = "openai"
                effective_key = (api_key or "").strip()
                if not effective_key:
                    saved = self.get_chat_config(key, include_secret=True)
                    if saved.get("backend") == prov and saved.get("api_key"):
                        effective_key = str(saved["api_key"])
                wrapper = self.data_service.build_llm_wrapper(
                    prov,
                    api_key=effective_key,
                    model_name=model_path,
                    base_url=base_url or None,
                )
                info = {"backend": f"api:{prov}", "model": model_path, "base_url": base_url or ""}
                spec = {
                    "provider": prov,
                    "model": model_path,
                    "api_key": effective_key,
                    "base_url": base_url or "",
                }
                with self._session_lock:
                    if key == "default":
                        self.api_llm_wrapper = wrapper
                        self.edge_engine = None
                        self.loaded_chat_model = None
                        self.loaded_model_info = info
                        self._session_provider_specs["default"] = spec
                    else:
                        self._session_wrappers[key] = wrapper
                        self._session_model_info[key] = info
                        self._session_provider_specs[key] = spec
                        self._session_wrappers.move_to_end(key)
                        while len(self._session_wrappers) > self._max_sessions:
                            old_k, _ = self._session_wrappers.popitem(last=False)
                            self._session_model_info.pop(old_k, None)
                            self._session_provider_specs.pop(old_k, None)
                if save_config:
                    upd: Dict[str, Any] = {"backend": prov, "model_path": model_path, "base_url": base_url or ""}
                    if effective_key:
                        upd["api_key"] = effective_key
                    for k_opt, v_opt in (("system_prompt", system_prompt), ("temperature", temperature), ("max_tokens", max_tokens)):
                        if v_opt is not None:
                            upd[k_opt] = v_opt
                    self.save_chat_config(key, upd)
                return f"Connected {prov} model '{model_path}' successfully!"

            local_p = Path(model_path) if model_path else None
            is_local_native_ckpt = bool(
                local_p and local_p.is_dir()
                and not (local_p / "config.json").is_file()
                and not (local_p / "adapter_config.json").is_file()
                and ((local_p / "training_manifest.json").is_file() or any(local_p.glob("*.npz")))
            )

            def _reset_session_api_locked() -> None:
                if key == "default":
                    self.api_llm_wrapper = None
                    self._session_provider_specs.pop("default", None)
                else:
                    self._session_wrappers.pop(key, None)
                    self._session_model_info.pop(key, None)
                    self._session_provider_specs.pop(key, None)

            def _persist_local_cfg(b_name: str, m_name: str) -> None:
                if not save_config:
                    return
                upd_l: Dict[str, Any] = {"backend": b_name, "model_path": m_name, "base_url": ""}
                for k_opt, v_opt in (("system_prompt", system_prompt), ("temperature", temperature), ("max_tokens", max_tokens)):
                    if v_opt is not None:
                        upd_l[k_opt] = v_opt
                self.save_chat_config(key, upd_l)

            if backend_norm == "mlx":
                mlx_rt, mlx_info, mlx_err = _load_mlx_chat_runtime(model_path, lora_path=lora_path)
                if mlx_err:
                    return mlx_err
                with self._session_lock:
                    self.mlx_runtime = mlx_rt
                    self.edge_engine = None
                    self.loaded_chat_model = None
                    self.loaded_chat_tokenizer = None
                    _reset_session_api_locked()
                    self.loaded_model_info = mlx_info
                _persist_local_cfg("mlx", model_path)
                return f"Loaded Apple MLX model '{model_path}' on Metal Unified Memory successfully!"

            if backend_norm == "edge" or str(model_path).endswith(".gguf") or is_local_native_ckpt:
                p = Path(model_path) if model_path else None
                ckpt_manifest: Dict[str, Any] = {}
                if p and p.is_dir() and (p / "training_manifest.json").is_file():
                    try:
                        ckpt_manifest = json.loads((p / "training_manifest.json").read_text(encoding="utf-8"))
                    except Exception:
                        ckpt_manifest = {}
                self.edge_engine = DongCoSuyLuanEdge(
                    duong_dan_mo_hinh=p if (p and p.exists()) else None,
                    rag_pipeline=self.rag_service.rag_pipeline,
                )
                with self._session_lock:
                    _reset_session_api_locked()
                    self.loaded_chat_model = None
                    self.loaded_model_info = {
                        "backend": "vietnamese_ai.DongCoSuyLuanEdge",
                        "model": str(p) if (p and p.exists()) else "micro-core-edge",
                    }
                    if ckpt_manifest:
                        self.loaded_model_info["checkpoint_manifest"] = {
                            "base_model": ckpt_manifest.get("model_name"),
                            "task": ckpt_manifest.get("task"),
                            "lora_rank": ckpt_manifest.get("lora_rank"),
                        }
                    if resolved_alias_meta:
                        self.loaded_model_info["resolved_alias"] = resolved_alias_meta
                _persist_local_cfg("edge", model_path or "micro-core-edge")
                return f"Loaded Edge/Checkpoint Engine ({self.loaded_model_info['model']}) successfully!"

            model, tokenizer, hf_info, err_msg = _load_hf_transformers_model(
                model_path,
                lora_path=lora_path,
                quantization=quantization,
                hf_token=hf_token,
            )
            if err_msg:
                return err_msg
            effective_base = str(hf_info.get("model") or model_path)
            effective_lora = str(hf_info.get("lora_path") or "")
            q_mode = str(hf_info.get("quantization") or quantization or "auto")
            self.loaded_chat_tokenizer = tokenizer
            self.loaded_chat_model = model
            with self._session_lock:
                self.edge_engine = None
                _reset_session_api_locked()
                self.loaded_model_info = hf_info
            _persist_local_cfg("transformers", effective_base)
            lora_note = f" + LoRA '{effective_lora}'" if effective_lora else ""
            return f"Loaded HuggingFace model '{effective_base}'{lora_note} ({q_mode}) successfully!"
        except Exception as exc:
            return f"Failed to load '{model_path}': {exc}"

    def chat_inference_stream(
        self,
        message: str,
        history: Optional[List[Any]] = None,
        enable_memgpt: bool = False,
        enable_rag: bool = False,
        show_speed: bool = True,
        session_key: str = "default",
        system_prompt: str = "",
        temperature: float = 0.7,
        max_tokens: int = 512,
        rag_context_override: Optional[str] = None,
        top_p: float = 0.9,
        repetition_penalty: float = 1.1,
        images: Optional[List[Dict[str, Any]]] = None,
        response_schema: Optional[Dict[str, Any]] = None,
        response_schema_name: str = "structured_response",
    ) -> Iterator[str]:
        history = history or []
        start_time = time.time()
        key = (session_key or "default").strip() or "default"
        session_memgpt = self.get_memgpt(key) if enable_memgpt else None
        norm_images = normalize_vision_images(images)

        with self._session_lock:
            active_wrapper = self._session_wrappers.get(key) if key != "default" else self.api_llm_wrapper
            active_model_info = (
                self._session_model_info.get(key)
                if (key != "default" and key in self._session_model_info)
                else self.loaded_model_info
            )
            active_spec = self._session_provider_specs.get(key) if key != "default" else self._session_provider_specs.get("default")

        context_prefix = ""
        if rag_context_override:
            context_prefix = f"{rag_context_override}\n\n"
        elif enable_rag:
            try:
                hits = self.rag_service.search(message, top_k=3)
                ctx_lines = [
                    (h.get("metadata") or {}).get("noi_dung") or h.get("noi_dung") or ""
                    for h in hits
                ]
                ctx_lines = [c for c in ctx_lines if c]
                if ctx_lines:
                    context_prefix = "Ngữ cảnh RAG:\n" + "\n---\n".join(ctx_lines) + "\n\n"
            except Exception:
                pass

        offline_vision_note = describe_images_offline(norm_images) if norm_images else ""

        prompt_parts: List[str] = []
        structured_msgs: List[Dict[str, Any]] = []
        sys_parts: List[str] = []
        if (system_prompt or "").strip():
            sys_parts.append(system_prompt.strip())
        if response_schema:
            sys_parts.append(build_schema_system_instruction(response_schema, response_schema_name))
        if sys_parts:
            sys_clean = "\n\n".join(sys_parts)
            prompt_parts.append(f"System: {sys_clean}")
            structured_msgs.append({"role": "system", "content": sys_clean})

        if enable_memgpt and session_memgpt is not None:
            session_memgpt.them_tin_nhan("user", message)
            history_msgs = list(session_memgpt.lich_su)
            for idx, msg in enumerate(history_msgs):
                role_raw = "assistant" if msg["role"] == "assistant" else ("system" if msg["role"] == "system" else "user")
                role_lbl = role_raw.capitalize()
                content = msg["content"]
                if context_prefix and idx == len(history_msgs) - 1 and role_raw == "user":
                    content = f"{context_prefix}{content}"
                prompt_parts.append(f"{role_lbl}: {content}")
                structured_msgs.append({"role": role_raw, "content": content})
        else:
            for turn in history:
                if isinstance(turn, dict):
                    r_raw = str(turn.get("role", "user")).lower()
                    r_norm = r_raw if r_raw in ("system", "user", "assistant") else "user"
                    c_txt = str(turn.get("content", ""))
                    prompt_parts.append(f"{r_norm.capitalize()}: {c_txt}")
                    structured_msgs.append({"role": r_norm, "content": c_txt})
                elif isinstance(turn, (list, tuple)) and len(turn) >= 2:
                    prompt_parts.append(f"User: {turn[0]}\nAssistant: {turn[1]}")
                    structured_msgs.append({"role": "user", "content": str(turn[0])})
                    structured_msgs.append({"role": "assistant", "content": str(turn[1])})
            final_user = f"{context_prefix}{message}"
            prompt_parts.append(f"User: {final_user}")
            structured_msgs.append({"role": "user", "content": final_user})

        if offline_vision_note:
            prompt_parts.append(offline_vision_note)

        full_prompt = "\n".join(prompt_parts) + "\nAssistant:"
        safe_temp = max(0.0, min(2.0, float(temperature)))
        safe_max_toks = max(32, min(8192, int(max_tokens)))
        safe_top_p = max(0.05, min(1.0, float(top_p)))
        safe_rep = max(1.0, min(2.0, float(repetition_penalty)))

        # 0. Apple Silicon MLX native Metal streaming
        if active_wrapper is None and self.mlx_runtime is not None:
            try:
                acc = ""
                tokens = 0
                for piece in self.mlx_runtime.sinh_van_ban_stream(
                    full_prompt,
                    nhiet_do=safe_temp,
                    do_dai=safe_max_toks,
                ):
                    acc += str(piece)
                    tokens += 1
                    yield acc
                if enable_memgpt and session_memgpt is not None:
                    session_memgpt.them_tin_nhan("assistant", acc)
                if show_speed and tokens > 0 and not response_schema:
                    elapsed = max(1e-4, time.time() - start_time)
                    yield acc + f"\n\n*(Speed: {tokens / elapsed:.2f} tok/s — Apple MLX Metal)*"
                return
            except Exception as exc:
                yield f"Apple MLX Inference Error: {exc}"
                return

        # 1. Transformers (+ optional PEFT LoRA) streaming
        if active_wrapper is None and self.loaded_chat_model is not None and self.loaded_chat_tokenizer is not None:
            try:
                from transformers import TextIteratorStreamer

                formatted_prompt = full_prompt
                if hasattr(self.loaded_chat_tokenizer, "apply_chat_template") and getattr(
                    self.loaded_chat_tokenizer, "chat_template", None
                ):
                    try:
                        formatted_prompt = self.loaded_chat_tokenizer.apply_chat_template(
                            structured_msgs, tokenize=False, add_generation_prompt=True
                        )
                    except Exception:
                        formatted_prompt = full_prompt

                try:
                    target_dev = next(self.loaded_chat_model.parameters()).device
                except Exception:
                    target_dev = getattr(self.loaded_chat_model, "device", "cpu")
                inputs = self.loaded_chat_tokenizer(formatted_prompt, return_tensors="pt").to(target_dev)
                streamer = TextIteratorStreamer(
                    self.loaded_chat_tokenizer, skip_prompt=True, skip_special_tokens=True
                )
                gen_kwargs = dict(
                    inputs,
                    streamer=streamer,
                    max_new_tokens=safe_max_toks,
                    do_sample=safe_temp > 0,
                    temperature=max(0.01, safe_temp) if safe_temp > 0 else 1.0,
                    top_p=safe_top_p,
                    repetition_penalty=safe_rep,
                )
                gen_error: List[Optional[Exception]] = [None]

                def _run_generate() -> None:
                    try:
                        self.loaded_chat_model.generate(**gen_kwargs)
                    except Exception as exc:
                        gen_error[0] = exc
                    finally:
                        try:
                            streamer.end()
                        except Exception:
                            pass

                gen_thread = threading.Thread(target=_run_generate, daemon=True)
                gen_thread.start()
                generated = ""
                tokens = 0
                for chunk in streamer:
                    generated += chunk
                    tokens += 1
                    yield generated
                gen_thread.join(timeout=2.0)
                if gen_error[0] is not None:
                    yield f"{generated}\n\nError during generation: {gen_error[0]}" if generated else f"Error during generation: {gen_error[0]}"
                    return
                if enable_memgpt and session_memgpt is not None:
                    session_memgpt.them_tin_nhan("assistant", generated)
                if show_speed and tokens > 0 and not response_schema:
                    elapsed = max(1e-4, time.time() - start_time)
                    yield generated + f"\n\n*(Speed: {tokens / elapsed:.2f} tokens/sec)*"
                return
            except Exception as exc:
                yield f"Error during generation: {exc}"
                return

        # 2. Per-Session API LLM Wrapper (native Vision + native JSON Schema streaming!)
        if active_wrapper is not None:
            if active_spec and (not self.config.offline_mode or active_spec.get("provider") in ("ollama", "vllm")):
                try:
                    acc = ""
                    for delta in self.stream_upstream_llm(
                        provider=str(active_spec.get("provider") or ""),
                        model=str(active_spec.get("model") or ""),
                        messages=structured_msgs,
                        api_key=str(active_spec.get("api_key") or ""),
                        base_url=str(active_spec.get("base_url") or ""),
                        temperature=safe_temp,
                        max_tokens=safe_max_toks,
                        images=norm_images or None,
                        response_schema=response_schema,
                        response_schema_name=response_schema_name,
                    ):
                        acc += delta
                        yield acc
                    if acc:
                        if enable_memgpt and session_memgpt is not None:
                            session_memgpt.them_tin_nhan("assistant", acc)
                        if show_speed and not response_schema:
                            elapsed = max(1e-4, time.time() - start_time)
                            words = max(1, len(acc.split()))
                            yield acc + f"\n\n*(Speed: {words / elapsed:.2f} tok/s — {active_model_info['backend']} stream)*"
                        return
                except Exception:
                    pass
            try:
                reply = active_wrapper.sinh_van_ban(full_prompt)
                if enable_memgpt and session_memgpt is not None:
                    session_memgpt.them_tin_nhan("assistant", reply)
                if show_speed and not response_schema:
                    elapsed = max(1e-4, time.time() - start_time)
                    words = max(1, len(reply.split()))
                    reply += f"\n\n*(Speed: {words / elapsed:.2f} tok/s — {active_model_info['backend']})*"
                yield reply
                return
            except Exception as exc:
                yield f"API Inference Error: {exc}"
                return

        # 3. Default / Loaded DongCoSuyLuanEdge (Zero-GPU native, thread-safe single-init)
        edge_eng = self.edge_engine
        if edge_eng is None:
            with self._edge_init_lock:
                edge_eng = self.edge_engine
                if edge_eng is None:
                    edge_eng = DongCoSuyLuanEdge(rag_pipeline=self.rag_service.rag_pipeline)
                    self.edge_engine = edge_eng
                    self.loaded_model_info = {"backend": "vietnamese_ai.DongCoSuyLuanEdge", "model": "micro-core-edge"}

        try:
            if rag_context_override:
                has_real_edge_llm = (
                    getattr(self.edge_engine, "_bpe_gguf", None) is not None
                    or (
                        getattr(self.edge_engine, "_cau_noi_native_c", None) is not None
                        and self.edge_engine._cau_noi_native_c.co_thu_vien_c()
                    )
                )
                if has_real_edge_llm:
                    acc = ""
                    tokens = 0
                    for tok in self.edge_engine.sinh_stream(full_prompt):
                        acc += str(tok)
                        tokens += 1
                        yield acc
                    reply = acc
                    if enable_memgpt and session_memgpt is not None:
                        session_memgpt.them_tin_nhan("assistant", reply)
                    if show_speed and tokens > 0 and not response_schema:
                        elapsed = max(1e-4, time.time() - start_time)
                        yield reply + f"\n\n*(Speed: {tokens / elapsed:.2f} tokens/sec — Edge RAG)*"
                    return
                cleaned_ctx = str(rag_context_override).strip()
                lines = cleaned_ctx.splitlines()
                if lines and (
                    lines[0].startswith("Ngữ cảnh nội bộ Tenant")
                    or lines[0].startswith("[Ngữ cảnh Tenant")
                    or lines[0].startswith("[Ngữ cảnh nội bộ")
                ):
                    if len(lines) > 1:
                        cleaned_ctx = "\n".join(lines[1:]).strip()
                    elif "]:" in lines[0]:
                        cleaned_ctx = lines[0].split("]:", 1)[1].strip()
                reply = (
                    f"Dựa trên tài liệu nội bộ tìm thấy cho câu hỏi của bạn:\n\n{cleaned_ctx}"
                    if cleaned_ctx
                    else "Không tìm thấy thông tin phù hợp trong kho tài liệu hiện tại."
                )
            elif enable_rag:
                rag_ans = self.rag_service.query(message, top_k=3, evaluate_ragas=False)
                reply = str(rag_ans.get("answer", ""))
            else:
                acc = ""
                tokens = 0
                edge_in = f"{offline_vision_note}\n\n{message}" if offline_vision_note else message
                for tok in self.edge_engine.sinh_stream(edge_in):
                    acc += str(tok)
                    tokens += 1
                    yield acc
                reply = acc
                if offline_vision_note and offline_vision_note not in reply:
                    reply = f"{offline_vision_note}\n\n{reply}"
                if enable_memgpt and session_memgpt is not None:
                    session_memgpt.them_tin_nhan("assistant", reply)
                if show_speed and tokens > 0 and not response_schema:
                    elapsed = max(1e-4, time.time() - start_time)
                    yield reply + f"\n\n*(Speed: {tokens / elapsed:.2f} tokens/sec — Edge Native)*"
                else:
                    yield reply
                return

            if offline_vision_note and offline_vision_note not in reply:
                reply = f"{offline_vision_note}\n\n{reply}"
            if enable_memgpt and session_memgpt is not None:
                session_memgpt.them_tin_nhan("assistant", reply)
            if show_speed and not response_schema:
                elapsed = max(1e-4, time.time() - start_time)
                yield reply + f"\n\n*(Elapsed: {elapsed:.2f}s — Edge RAG)*"
            else:
                yield reply
        except Exception as exc:
            yield f"Edge Inference Error: {exc}"

    # ------------------------------------------------------------------
    # Native 2026 Multi-Step Tool-Calling ReAct + HITL + Vision + JSON Schema
    # ------------------------------------------------------------------
    def _build_offline_turn_fn(self, session_key: str) -> Callable[[str], str]:
        def _gen(prompt_text: str) -> str:
            reply = ""
            for partial in self.chat_inference_stream(
                prompt_text,
                enable_rag=False,
                enable_memgpt=False,
                show_speed=False,
                session_key=session_key,
            ):
                reply = partial
            return reply

        return _gen

    def stream_tool_calling_chat(
        self,
        message: str,
        *,
        available_tools: Optional[List[Dict[str, Any]]] = None,
        tool_executor: Optional[Callable[[str, Dict[str, Any]], Dict[str, Any]]] = None,
        explicit_tool_calls: Optional[List[Dict[str, Any]]] = None,
        tenant_id: Optional[str] = None,
        remember_fact: Optional[str] = None,
        session_key: str = "default",
        actor: str = "local",
        max_steps: int = 4,
        images: Optional[List[Dict[str, Any]]] = None,
        response_schema: Optional[Dict[str, Any]] = None,
        response_schema_name: str = "structured_response",
        native_turn_fn: Optional[Callable[..., Dict[str, Any]]] = None,
    ) -> Iterator[Dict[str, Any]]:
        """Stream a native Multi-Step ReAct tool-calling turn with HITL pause, Vision & JSON Schema."""
        recalled_memory: List[Dict[str, Any]] = []
        if tenant_id:
            if remember_fact and remember_fact.strip():
                self.remember_tenant_fact(tenant_id, remember_fact.strip(), actor=actor)
            recalled_memory = self.recall_tenant_facts(tenant_id, query=message, top_k=5)

        provider_spec = self._get_active_provider_spec(session_key)
        if provider_spec and self.config.offline_mode and provider_spec.get("provider") not in ("ollama", "vllm"):
            if native_turn_fn is None:
                provider_spec = None

        yield from stream_native_react_loop(
            message=message,
            available_tools=available_tools,
            tool_executor=tool_executor,
            explicit_tool_calls=explicit_tool_calls,
            provider_spec=provider_spec,
            fallback_generate_fn=self._build_offline_turn_fn(session_key),
            recalled_memory=recalled_memory,
            tenant_id=tenant_id,
            max_steps=max_steps,
            images=images,
            response_schema=response_schema,
            response_schema_name=response_schema_name,
            native_turn_fn=native_turn_fn,
        )

    def run_tool_calling_chat(
        self,
        message: str,
        *,
        available_tools: Optional[List[Dict[str, Any]]] = None,
        tool_executor: Optional[Callable[[str, Dict[str, Any]], Dict[str, Any]]] = None,
        explicit_tool_calls: Optional[List[Dict[str, Any]]] = None,
        tenant_id: Optional[str] = None,
        remember_fact: Optional[str] = None,
        session_key: str = "default",
        actor: str = "local",
        max_steps: int = 4,
        images: Optional[List[Dict[str, Any]]] = None,
        response_schema: Optional[Dict[str, Any]] = None,
        response_schema_name: str = "structured_response",
        native_turn_fn: Optional[Callable[..., Dict[str, Any]]] = None,
    ) -> Dict[str, Any]:
        """Execute a native Multi-Step ReAct tool-calling turn wired to MCP Hub tools + HITL + Vision + JSON Schema."""
        recalled_memory: List[Dict[str, Any]] = []
        if tenant_id:
            if remember_fact and remember_fact.strip():
                self.remember_tenant_fact(tenant_id, remember_fact.strip(), actor=actor)
            recalled_memory = self.recall_tenant_facts(tenant_id, query=message, top_k=5)

        provider_spec = self._get_active_provider_spec(session_key)
        if provider_spec and self.config.offline_mode and provider_spec.get("provider") not in ("ollama", "vllm"):
            if native_turn_fn is None:
                provider_spec = None

        return run_native_react_loop(
            message=message,
            available_tools=available_tools,
            tool_executor=tool_executor,
            explicit_tool_calls=explicit_tool_calls,
            provider_spec=provider_spec,
            fallback_generate_fn=self._build_offline_turn_fn(session_key),
            recalled_memory=recalled_memory,
            tenant_id=tenant_id,
            max_steps=max_steps,
            images=images,
            response_schema=response_schema,
            response_schema_name=response_schema_name,
            native_turn_fn=native_turn_fn,
        )

    @staticmethod
    def validate_structured_response(
        raw_text: str,
        response_schema: Optional[Dict[str, Any]],
        repair_fn: Optional[Callable[[str], str]] = None,
    ) -> Dict[str, Any]:
        """Validate (and optionally repair) a raw LLM response against a JSON Schema."""
        return enforce_structured_output(raw_text, response_schema, repair_fn=repair_fn)

    # ------------------------------------------------------------------
    # Multi-Agent Swarm (vietnamese-ai + MCP Tools)
    # ------------------------------------------------------------------
    def run_swarm(
        self,
        task: str,
        model_path: str = "",
        *,
        available_tools: Optional[List[Dict[str, Any]]] = None,
        tool_executor: Optional[Callable[[str, Dict[str, Any]], Dict[str, Any]]] = None,
        explicit_tool_calls: Optional[List[Dict[str, Any]]] = None,
        tenant_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        llm = _StudioLocalAgentLLM(self)
        tool_trace: List[Dict[str, Any]] = []
        enriched_task = task
        if tenant_id:
            mems = self.recall_tenant_facts(tenant_id, query=task, top_k=4)
            if mems:
                enriched_task = "[Bộ nhớ Tenant]: " + " | ".join(m["content"] for m in mems) + "\n" + enriched_task

        if tool_executor is not None and explicit_tool_calls:
            for tc in explicit_tool_calls[:4]:
                tname = str(tc.get("name") or "").strip()
                targs = tc.get("arguments") if isinstance(tc.get("arguments"), dict) else {}
                if tname:
                    res = tool_executor(tname, targs)
                    tool_trace.append({"name": tname, "arguments": targs, "result": res})
            if tool_trace:
                obs = "; ".join(
                    f"{t['name']}={json.dumps(t['result'].get('output'), ensure_ascii=False, default=str)[:400]}"
                    for t in tool_trace
                )
                enriched_task = f"{enriched_task}\n[Dữ liệu MCP Tool]: {obs}"

        tool_hint = ""
        if available_tools:
            names = [t["function"]["name"] for t in available_tools if isinstance(t.get("function"), dict)]
            if names:
                tool_hint = f" Công cụ MCP sẵn có: {', '.join(names[:8])}."

        planner = TacTuSwarm(
            ten="Planner",
            vai_tro="Chuyên gia phân tích và lập kế hoạch",
            llm=llm,
            max_iterations=2,
            huong_dan="Phân rã nhiệm vụ thành các bước khả thi và bàn giao cho Executor." + tool_hint,
        )
        executor = TacTuSwarm(
            ten="Executor",
            vai_tro="Chuyên gia thực thi kỹ thuật",
            llm=llm,
            max_iterations=2,
            huong_dan="Triển khai chi tiết kế hoạch và bàn giao cho Reviewer.",
        )
        reviewer = TacTuSwarm(
            ten="Reviewer",
            vai_tro="Chuyên gia kiểm định chất lượng & an toàn",
            llm=llm,
            max_iterations=2,
            huong_dan="Rà soát rủi ro, KPI và kết luận giải pháp cuối cùng.",
        )

        swarm = HeThongSwarm(agent_khoi_tao=planner)
        swarm.tao_lien_ket(planner, executor, ly_do="Triển khai kế hoạch chi tiết")
        swarm.tao_lien_ket(executor, reviewer, ly_do="Kiểm định chất lượng & an toàn đầu ra")

        ket_qua = swarm.chay(enriched_task)
        return {
            "task": task,
            "model": model_path or self.loaded_model_info.get("model") or "micro-core-edge",
            "message": ket_qua.tin_nhan,
            "handoff_history": (ket_qua.du_lieu_bo_sung or {}).get("lich_su_handoff", []),
            "agents": ["Planner", "Executor", "Reviewer"],
            "tool_calls_executed": tool_trace,
            "tenant_id": tenant_id,
            "used_real_llm": llm.used_real_llm,
            "llm_backend": llm.last_backend,
        }
