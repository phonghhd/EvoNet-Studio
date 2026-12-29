"""Production OpenAI-compatible API Server powered by vietnamese-ai EvoNetGateway v31.3.0."""

from __future__ import annotations

import argparse
import json
import os
import random
import secrets
import sys
import threading
import time
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional

import anyio
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, PlainTextResponse, StreamingResponse
from pydantic import BaseModel
from vietnamese_ai.api.fastapi_server import BoThuThapTelemetryAPI
from vietnamese_ai.api.security_middleware import AISecurityMiddleware
from vietnamese_ai.edge.native_inference import DongCoSuyLuanEdge
from vietnamese_ai.security.llm_firewall import TuongLuaAI
from vietnamese_ai.security.watermark import TextWatermarker

from evonet_studio.core.adapters import OpenAICompatFormatter
from evonet_studio.core.security_utils import check_prompt_with_firewall


class _SlidingWindowAISecurityMiddleware(AISecurityMiddleware):
    """AISecurityMiddleware subclass that scans long-context user messages via sliding windows (fail-closed)."""

    async def dispatch(self, request: Request, call_next):
        if request.url.path.endswith("/completions"):
            try:
                body = await request.body()
            except Exception as exc:
                if self.ghi_log:
                    self.logger.warning(f"BẢO MẬT: Không thể đọc request body (fail-closed): {exc}")
                return JSONResponse(
                    status_code=400,
                    content={"error": "MalformedRequest", "message": "Unable to read request body."},
                )
            if body:
                try:
                    data = json.loads(body.decode("utf-8"))
                except (UnicodeDecodeError, json.JSONDecodeError):
                    return JSONResponse(
                        status_code=400,
                        content={"error": "MalformedJSON", "message": "Request body must be valid UTF-8 JSON."},
                    )
                if not isinstance(data, dict):
                    return JSONResponse(
                        status_code=400,
                        content={"error": "MalformedJSON", "message": "Request body must be a JSON object."},
                    )
                messages = data.get("messages", [])
                if isinstance(messages, list):
                    for msg in messages:
                        if isinstance(msg, dict) and msg.get("role") == "user":
                            noi_dung = msg.get("content", "")
                            try:
                                an_toan, ly_do = check_prompt_with_firewall(self.tuong_lua, str(noi_dung or ""))
                            except Exception as exc:
                                if self.ghi_log:
                                    self.logger.warning(f"BẢO MẬT: Lỗi nội bộ Tường lửa AI (fail-closed): {exc}")
                                return JSONResponse(
                                    status_code=503,
                                    content={
                                        "error": "SecurityFirewallUnavailable",
                                        "message": "AI security firewall check failed closed.",
                                    },
                                )
                            if not an_toan:
                                if self.ghi_log:
                                    nguon = request.client.host if request.client else "unknown"
                                    self.logger.warning(
                                        f"BẢO MẬT: Đã chặn truy vấn độc hại. Lý do: {ly_do}. Nguồn: {nguon}"
                                    )
                                return JSONResponse(
                                    status_code=400,
                                    content={
                                        "error": "SecurityViolation",
                                        "message": f"Yêu cầu đã bị Tường lửa AI chặn. Lý do: {ly_do}",
                                    },
                                )
        return await call_next(request)


class FeedbackRequest(BaseModel):
    log_id: str
    score: int


class _LoadedTransformerRuntime:
    """Thread-safe Multi-Accelerator HuggingFace + PEFT Multi-LoRA MoE runtime (CUDA/ROCm/MPS/XPU/TPU/CPU)."""

    def __init__(self, model_path: str, loras_json: str = "") -> None:
        import torch
        from transformers import AutoModelForCausalLM, AutoTokenizer

        from evonet_studio.core.hardware import AcceleratorBackend, resolve_torch_runtime_policy

        self.model_path = model_path
        self._lock = threading.Lock()
        self.policy = resolve_torch_runtime_policy(torch, requested_quant="auto")
        model_kwargs: Dict[str, Any] = {"low_cpu_mem_usage": True}

        dt_map = {
            "float32": getattr(torch, "float32", None),
            "float16": getattr(torch, "float16", None),
            "bfloat16": getattr(torch, "bfloat16", None),
        }
        chosen_dt = dt_map.get(self.policy.dtype)
        if self.policy.device_map:
            model_kwargs["device_map"] = self.policy.device_map

        quant_applied = False
        if self.policy.use_bnb_4bit:
            try:
                from transformers import BitsAndBytesConfig

                bnb_kw: Dict[str, Any] = {"load_in_4bit": True, "bnb_4bit_quant_type": "nf4"}
                if chosen_dt is not None:
                    bnb_kw["bnb_4bit_compute_dtype"] = chosen_dt
                model_kwargs["quantization_config"] = BitsAndBytesConfig(**bnb_kw)
                quant_applied = True
            except Exception:
                quant_applied = False
        if not quant_applied and chosen_dt is not None:
            model_kwargs["torch_dtype"] = chosen_dt

        self.tokenizer = AutoTokenizer.from_pretrained(model_path)
        self.model = AutoModelForCausalLM.from_pretrained(model_path, **model_kwargs)
        if not self.policy.device_map and self.policy.backend != AcceleratorBackend.CPU:
            if self.policy.backend in (AcceleratorBackend.TPU_XLA, AcceleratorBackend.NEURON):
                try:
                    import torch_xla.core.xla_model as xm  # type: ignore

                    self.model = self.model.to(xm.xla_device())
                except Exception:
                    pass
            else:
                try:
                    self.model = self.model.to(self.policy.torch_device)
                except Exception:
                    pass
        self.lora_experts: Dict[str, str] = {}

        if loras_json:
            parsed = json.loads(loras_json)
            if isinstance(parsed, dict) and parsed:
                from peft import PeftModel

                items = list(parsed.items())
                first_name, first_path = items[0]
                self.model = PeftModel.from_pretrained(self.model, first_path, adapter_name=first_name)
                for name, path in items[1:]:
                    self.model.load_adapter(path, adapter_name=name)
                self.model.disable_adapter_layers()
                self.lora_experts = parsed
        self.model.eval()

    def _model_device(self) -> Any:
        try:
            return next(self.model.parameters()).device
        except Exception:
            return getattr(self.model, "device", "cpu")

    def sinh_van_ban(self, prompt: str, nhiet_do: float = 0.7, do_dai: int = 256) -> str:
        import torch

        active_expert: Optional[str] = None
        if self.lora_experts:
            prompt_lower = prompt.lower()
            for expert_name in self.lora_experts:
                if expert_name.lower() in prompt_lower:
                    active_expert = expert_name
                    break

        with self._lock:
            inputs = self.tokenizer(prompt, return_tensors="pt").to(self._model_device())
            try:
                if active_expert:
                    self.model.enable_adapter_layers()
                    self.model.set_adapter(active_expert)
                elif self.lora_experts:
                    self.model.disable_adapter_layers()
                with torch.no_grad():
                    outputs = self.model.generate(
                        **inputs,
                        max_new_tokens=int(do_dai),
                        temperature=max(0.05, float(nhiet_do)),
                        do_sample=float(nhiet_do) > 0.05,
                    )
            finally:
                if self.lora_experts:
                    self.model.disable_adapter_layers()

        return self.tokenizer.decode(outputs[0][inputs.input_ids.shape[1] :], skip_special_tokens=True)

    def sinh_van_ban_stream(self, prompt: str, nhiet_do: float = 0.7, do_dai: int = 256):
        """True incremental token streaming via HuggingFace TextIteratorStreamer."""
        import torch
        from transformers import TextIteratorStreamer

        active_expert: Optional[str] = None
        if self.lora_experts:
            prompt_lower = prompt.lower()
            for expert_name in self.lora_experts:
                if expert_name.lower() in prompt_lower:
                    active_expert = expert_name
                    break

        streamer = TextIteratorStreamer(self.tokenizer, skip_prompt=True, skip_special_tokens=True)
        err_holder: List[Optional[Exception]] = [None]

        def _worker() -> None:
            with self._lock:
                inputs = self.tokenizer(prompt, return_tensors="pt").to(self._model_device())
                try:
                    if active_expert:
                        self.model.enable_adapter_layers()
                        self.model.set_adapter(active_expert)
                    elif self.lora_experts:
                        self.model.disable_adapter_layers()
                    with torch.no_grad():
                        self.model.generate(
                            **inputs,
                            max_new_tokens=int(do_dai),
                            temperature=max(0.05, float(nhiet_do)),
                            do_sample=float(nhiet_do) > 0.05,
                            streamer=streamer,
                        )
                except Exception as exc:
                    err_holder[0] = exc
                    try:
                        streamer.end()
                    except Exception:
                        pass
                finally:
                    if self.lora_experts:
                        self.model.disable_adapter_layers()

        t = threading.Thread(target=_worker, daemon=True)
        t.start()
        for piece in streamer:
            if piece:
                yield str(piece)
        t.join(timeout=5.0)
        if err_holder[0] is not None:
            raise err_holder[0]


class _LoadedMLXRuntime:
    """Native Apple Silicon Metal Unified Memory inference backend powered by `mlx-lm`."""

    def __init__(self, model_path: str, loras_json: str = "") -> None:
        import mlx_lm  # type: ignore

        self.model_path = model_path
        self._mlx_lm = mlx_lm
        self._lock = threading.Lock()
        adapter_path: Optional[str] = None
        if loras_json:
            try:
                parsed = json.loads(loras_json)
                if isinstance(parsed, dict) and parsed:
                    adapter_path = str(next(iter(parsed.values())))
            except Exception:
                pass
        elif model_path and (Path(model_path) / "adapters").is_dir():
            adapter_path = str(Path(model_path) / "adapters")

        load_kw: Dict[str, Any] = {}
        if adapter_path:
            load_kw["adapter_path"] = adapter_path
        self.model, self.tokenizer = mlx_lm.load(model_path, **load_kw)
        self.adapter_path = adapter_path

    def sinh_van_ban(self, prompt: str, nhiet_do: float = 0.7, do_dai: int = 256) -> str:
        with self._lock:
            return str(
                self._mlx_lm.generate(
                    self.model,
                    self.tokenizer,
                    prompt=prompt,
                    max_tokens=int(do_dai),
                    temp=max(0.0, float(nhiet_do)),
                )
            )

    def sinh_van_ban_stream(self, prompt: str, nhiet_do: float = 0.7, do_dai: int = 256):
        stream_fn = getattr(self._mlx_lm, "stream_generate", None)
        if stream_fn is None:
            yield self.sinh_van_ban(prompt, nhiet_do=nhiet_do, do_dai=do_dai)
            return
        with self._lock:
            for item in stream_fn(
                self.model,
                self.tokenizer,
                prompt=prompt,
                max_tokens=int(do_dai),
                temp=max(0.0, float(nhiet_do)),
            ):
                piece = getattr(item, "text", item)
                if piece:
                    yield str(piece)


class _LoadedLlamaCppRuntime:
    """Cross-vendor GGUF inference backend powered by `llama-cpp-python` (CUDA/ROCm/Metal/Vulkan/CPU)."""

    def __init__(self, model_path: str) -> None:
        from llama_cpp import Llama  # type: ignore

        from evonet_studio.core.hardware import detect_accelerator_topology

        self.model_path = model_path
        self._lock = threading.Lock()
        topo = detect_accelerator_topology()
        n_gpu_layers = -1 if topo.has_accelerator else 0
        self.llm = Llama(model_path=model_path, n_gpu_layers=n_gpu_layers, n_ctx=4096, verbose=False)

    def sinh_van_ban(self, prompt: str, nhiet_do: float = 0.7, do_dai: int = 256) -> str:
        with self._lock:
            out = self.llm(
                prompt,
                max_tokens=int(do_dai),
                temperature=max(0.0, float(nhiet_do)),
                stream=False,
            )
            choices = out.get("choices") or [{}]
            return str(choices[0].get("text") or "")

    def sinh_van_ban_stream(self, prompt: str, nhiet_do: float = 0.7, do_dai: int = 256):
        with self._lock:
            for chunk in self.llm(
                prompt,
                max_tokens=int(do_dai),
                temperature=max(0.0, float(nhiet_do)),
                stream=True,
            ):
                choices = chunk.get("choices") or [{}]
                piece = str(choices[0].get("text") or "")
                if piece:
                    yield piece


def _create_backend(model_path: str, engine: str, loras_json: str = "") -> Any:
    eng = (engine or "edge").strip().lower()
    if eng == "edge":
        p = Path(model_path) if model_path and model_path != "micro-core-edge" else None
        return DongCoSuyLuanEdge(duong_dan_mo_hinh=p if (p and p.exists()) else None)
    if eng == "mlx":
        return _LoadedMLXRuntime(model_path, loras_json=loras_json)
    if eng == "llama_cpp":
        return _LoadedLlamaCppRuntime(model_path)
    return _LoadedTransformerRuntime(model_path, loras_json=loras_json)


def build_inference_app(
    model_path: str = "micro-core-edge",
    engine: str = "edge",
    loras_json: str = "",
    ab_model: str = "",
    ab_split: int = 0,
    enable_watermark: bool = False,
    api_key: str = "",
    outputs_dir: Optional[Path] = None,
) -> FastAPI:
    """Create a production FastAPI app built on vietnamese-ai EvoNetGateway + Telemetry + Firewall."""
    resolved_outputs_dir = Path(outputs_dir or os.environ.get("EVONET_OUTPUTS_DIR", "outputs")).resolve()
    log_lock = threading.Lock()
    primary_backend = _create_backend(model_path, engine=engine, loras_json=loras_json)
    challenger_backend: Optional[Any] = None
    if ab_model and ab_split > 0:
        try:
            challenger_backend = _create_backend(ab_model, engine=engine)
        except Exception as exc:
            print(f"[!] Could not load Challenger Model B '{ab_model}': {exc}. A/B fallback disabled.")

    expected_api_key = (api_key or os.environ.get("EVONET_API_KEY", "")).strip()
    telemetry = BoThuThapTelemetryAPI(ten_dich_vu="evonet-studio-api")
    firewall = TuongLuaAI(ngat_ket_noi_khi_phat_hien=True, use_aho_corasick=True)

    app = FastAPI(title="EvoNet-Studio Native API (vietnamese-ai v31.3.0)")
    app.add_middleware(_SlidingWindowAISecurityMiddleware, ghi_log=True)

    if expected_api_key:
        @app.middleware("http")
        async def api_key_middleware(request: Request, call_next):
            if not request.url.path.startswith("/v1/"):
                return await call_next(request)
            auth_header = request.headers.get("Authorization", "")
            bearer = auth_header[7:].strip() if auth_header.startswith("Bearer ") else ""
            header_key = request.headers.get("X-API-Key", "").strip()
            candidate = bearer or header_key
            if candidate and secrets.compare_digest(candidate, expected_api_key):
                return await call_next(request)
            return JSONResponse(status_code=401, content={"error": "Unauthorized — valid API Key required."})

    @app.get("/health")
    async def health() -> Dict[str, Any]:
        from evonet_studio.core.hardware import detect_accelerator_topology, resolve_runtime_policy

        topo = detect_accelerator_topology()
        return {
            "status": "ok",
            "engine": engine,
            "model": model_path,
            "accelerator_backend": topo.primary_backend.value,
            "runtime_policy": resolve_runtime_policy(topo).to_dict(),
            "challenger_loaded": challenger_backend is not None,
            "ab_split": ab_split if challenger_backend is not None else 0,
            "auth_enabled": bool(expected_api_key),
        }

    @app.get("/metrics", response_class=PlainTextResponse)
    async def metrics() -> str:
        return telemetry.xuat_prometheus()

    @app.get("/sdk/version")
    async def sdk_version() -> Dict[str, Any]:
        from vietnamese_ai import __version__

        return {
            "name": "EvoNet-Studio Native API",
            "vietnamese_ai_version": __version__,
            "engine": engine,
            "supported_sdks": ["python", "nodejs", "php"],
        }

    @app.get("/sdk/openapi.json")
    async def sdk_openapi() -> Dict[str, Any]:
        return app.openapi()

    @app.post("/v1/chat/completions")
    async def chat_completions(request: Request):
        started = time.time()
        try:
            data = await request.json()
        except Exception:
            return JSONResponse(status_code=400, content={"error": "Malformed JSON request body."})
        if not isinstance(data, dict):
            return JSONResponse(status_code=400, content={"error": "Request body must be a JSON object."})

        raw_messages = data.get("messages", [])
        if not isinstance(raw_messages, list) or not all(isinstance(m, dict) for m in raw_messages):
            return JSONResponse(status_code=400, content={"error": "'messages' must be a list of message objects."})
        messages: List[Dict[str, Any]] = raw_messages

        try:
            max_tokens = max(1, min(8192, int(data.get("max_tokens", 256))))
            temperature = max(0.0, min(2.0, float(data.get("temperature", 0.7))))
        except (TypeError, ValueError):
            return JSONResponse(status_code=400, content={"error": "Invalid numeric parameter for max_tokens or temperature."})
        want_stream = bool(data.get("stream", False))

        prompt = ""
        for msg in messages:
            prompt += f"{str(msg.get('role', 'user')).capitalize()}: {msg.get('content', '')}\n"
        prompt += "Assistant: "

        is_safe, reason = check_prompt_with_firewall(firewall, prompt)
        if not is_safe:
            telemetry.ghi_nhan(time.time() - started, co_loi=True)
            return JSONResponse(status_code=400, content={"error": "Blocked by AI Firewall", "reason": reason})

        # Real Canary / A-B routing between primary_backend and loaded challenger_backend
        use_model_b = challenger_backend is not None and ab_split > 0 and random.randint(1, 100) <= ab_split
        active_backend = challenger_backend if use_model_b else primary_backend
        served_model = ab_model if use_model_b else model_path

        def _generate_sync() -> str:
            with telemetry.bat_dau_span("evonet.chat_completions"):
                if isinstance(active_backend, DongCoSuyLuanEdge):
                    user_query = messages[-1].get("content", "") if messages else prompt
                    return active_backend.sinh_van_ban(
                        str(user_query),
                        do_dai_toi_da=max_tokens,
                        nhiet_do=temperature,
                    )
                return active_backend.sinh_van_ban(
                    prompt,
                    nhiet_do=temperature,
                    do_dai=max_tokens,
                )

        try:
            def _append_log_sync(line_text: str) -> None:
                log_file = resolved_outputs_dir / "production_logs.jsonl"
                with log_lock:
                    resolved_outputs_dir.mkdir(parents=True, exist_ok=True)
                    with open(log_file, "a", encoding="utf-8") as f:
                        f.write(line_text)

            log_id = f"chatcmpl-{uuid.uuid4().hex[:16]}"
            created_ts = int(time.time())

            if want_stream:
                import asyncio

                def _iter_true_tokens():
                    with telemetry.bat_dau_span("evonet.chat_completions.stream"):
                        if isinstance(active_backend, DongCoSuyLuanEdge) and hasattr(active_backend, "sinh_stream"):
                            user_query = messages[-1].get("content", "") if messages else prompt
                            for tok in active_backend.sinh_stream(str(user_query)):
                                yield str(tok)
                            return
                        if hasattr(active_backend, "sinh_van_ban_stream"):
                            for tok in active_backend.sinh_van_ban_stream(
                                prompt, nhiet_do=temperature, do_dai=max_tokens
                            ):
                                yield str(tok)
                            return
                        yield _generate_sync()

                async def _async_sse_stream():
                    loop = asyncio.get_running_loop()
                    queue: asyncio.Queue[tuple[str, Any]] = asyncio.Queue(maxsize=64)
                    cancel_ev = threading.Event()

                    def _put_sync(item: tuple[str, Any]) -> bool:
                        try:
                            asyncio.run_coroutine_threadsafe(queue.put(item), loop).result(timeout=30.0)
                            return True
                        except Exception:
                            return False

                    def _produce() -> None:
                        try:
                            for piece in _iter_true_tokens():
                                if cancel_ev.is_set():
                                    break
                                if not _put_sync(("tok", piece)):
                                    break
                        except Exception as exc:
                            _put_sync(("err", str(exc)))
                        finally:
                            _put_sync(("end", None))

                    worker_fut = loop.run_in_executor(None, _produce)
                    acc_pieces: List[str] = []
                    try:
                        while True:
                            kind, val = await queue.get()
                            if kind == "end":
                                break
                            if kind == "err":
                                telemetry.ghi_nhan(time.time() - started, co_loi=True)
                                yield OpenAICompatFormatter.format_sse_data({"error": str(val)})
                                yield OpenAICompatFormatter.format_sse_done()
                                return
                            piece = str(val)
                            if not piece:
                                continue
                            acc_pieces.append(piece)
                            chunk = OpenAICompatFormatter.build_stream_chunk(
                                completion_id=log_id,
                                model=served_model,
                                content=piece,
                                finish_reason=None,
                                created=created_ts,
                            )
                            yield OpenAICompatFormatter.format_sse_data(chunk)

                        full_text = "".join(acc_pieces)
                        if enable_watermark and full_text:
                            wm = TextWatermarker.nhung_thuy_an("", "EVONET_STUDIO_API")
                            if wm:
                                wm_chunk = OpenAICompatFormatter.build_stream_chunk(
                                    completion_id=log_id,
                                    model=served_model,
                                    content=wm,
                                    finish_reason=None,
                                    created=created_ts,
                                )
                                yield OpenAICompatFormatter.format_sse_data(wm_chunk)
                                full_text += wm

                        p_toks = len(prompt.split())
                        c_toks = len(full_text.split())
                        telemetry.ghi_nhan(time.time() - started, prompt_tokens=p_toks, completion_tokens=c_toks)
                        try:
                            entry_line = (
                                json.dumps(
                                    {
                                        "log_id": log_id,
                                        "timestamp": created_ts,
                                        "model": served_model,
                                        "prompt": prompt,
                                        "response": full_text,
                                        "score": 0,
                                    },
                                    ensure_ascii=False,
                                )
                                + "\n"
                            )
                            await anyio.to_thread.run_sync(_append_log_sync, entry_line)
                        except Exception:
                            pass

                        final_chunk = OpenAICompatFormatter.build_stream_chunk(
                            completion_id=log_id,
                            model=served_model,
                            finish_reason="stop",
                            created=created_ts,
                        )
                        yield OpenAICompatFormatter.format_sse_data(final_chunk)
                        yield OpenAICompatFormatter.format_sse_done()
                    finally:
                        cancel_ev.set()
                        try:
                            await asyncio.wrap_future(worker_fut)
                        except Exception:
                            pass

                return StreamingResponse(_async_sse_stream(), media_type="text/event-stream")

            generated_text = await anyio.to_thread.run_sync(_generate_sync)

            if enable_watermark:
                generated_text = TextWatermarker.nhung_thuy_an(generated_text, "EVONET_STUDIO_API")

            prompt_tokens = len(prompt.split())
            completion_tokens = len(generated_text.split())
            telemetry.ghi_nhan(
                time.time() - started,
                prompt_tokens=prompt_tokens,
                completion_tokens=completion_tokens,
            )

            response = OpenAICompatFormatter.build_completion_response(
                completion_id=log_id,
                model=served_model,
                content=generated_text,
                prompt_tokens=prompt_tokens,
                completion_tokens=completion_tokens,
                created=created_ts,
                extra={"canary_route": "challenger_b" if use_model_b else "primary_a"},
            )

            try:
                entry_line = (
                    json.dumps(
                        {
                            "log_id": log_id,
                            "timestamp": response["created"],
                            "model": served_model,
                            "prompt": prompt,
                            "response": generated_text,
                            "score": 0,
                        },
                        ensure_ascii=False,
                    )
                    + "\n"
                )
                await anyio.to_thread.run_sync(_append_log_sync, entry_line)
            except Exception:
                pass

            return JSONResponse(content=response)
        except Exception as exc:
            telemetry.ghi_nhan(time.time() - started, co_loi=True)
            return JSONResponse(status_code=500, content={"error": str(exc)})

    @app.post("/v1/feedback")
    def submit_feedback(req: FeedbackRequest) -> JSONResponse:
        file_path = resolved_outputs_dir / "production_logs.jsonl"
        with log_lock:
            if not file_path.exists():
                return JSONResponse(status_code=404, content={"status": "error", "message": "Log file not found."})

            updated_logs: List[Dict[str, Any]] = []
            found = False
            with open(file_path, "r", encoding="utf-8") as f:
                for line in f:
                    if not line.strip():
                        continue
                    try:
                        row = json.loads(line)
                    except json.JSONDecodeError:
                        continue
                    if row.get("log_id") == req.log_id:
                        row["score"] = req.score
                        found = True
                    updated_logs.append(row)

            if not found:
                return JSONResponse(status_code=404, content={"status": "error", "message": "Log ID not found."})

            tmp_path = file_path.with_suffix(".jsonl.tmp")
            with open(tmp_path, "w", encoding="utf-8") as f:
                for row in updated_logs:
                    f.write(json.dumps(row, ensure_ascii=False) + "\n")
            tmp_path.replace(file_path)
        return JSONResponse(content={"status": "success", "message": f"Updated score for {req.log_id} to {req.score}"})

    return app


def build_vllm_launch_config(
    *,
    model_path: str,
    host: str = "0.0.0.0",
    port: int = 8000,
    accelerator_backend: str = "auto",
    tensor_parallel_size: int = 1,
) -> Dict[str, Any]:
    """Build accelerator-aware vLLM OpenAI server argv + environment variables (CUDA / ROCm / TPU / XPU)."""
    from evonet_studio.core.hardware import AcceleratorBackend, detect_accelerator_topology, normalize_backend

    if str(accelerator_backend or "auto").strip().lower() in ("", "auto"):
        topo = detect_accelerator_topology()
        accel = topo.primary_backend
        tp = max(1, int(tensor_parallel_size or 1))
    else:
        accel = normalize_backend(accelerator_backend)
        tp = max(1, int(tensor_parallel_size or 1))

    target_map = {
        AcceleratorBackend.CUDA: "cuda",
        AcceleratorBackend.ROCM: "rocm",
        AcceleratorBackend.TPU_XLA: "tpu",
        AcceleratorBackend.XPU: "xpu",
        AcceleratorBackend.NEURON: "neuron",
        AcceleratorBackend.CPU: "cpu",
    }
    vllm_target = target_map.get(accel, "cuda")
    env_vars: Dict[str, str] = {"VLLM_TARGET_DEVICE": vllm_target}
    argv = ["vllm", "--model", model_path, "--host", host, "--port", str(int(port))]

    if accel == AcceleratorBackend.TPU_XLA:
        env_vars["PJRT_DEVICE"] = "TPU"
        env_vars["XLA_USE_BF16"] = "1"
        argv.extend(["--dtype", "bfloat16", "--tensor-parallel-size", str(tp)])
    elif accel == AcceleratorBackend.ROCM:
        argv.extend(["--dtype", "bfloat16"])
        if tp > 1:
            argv.extend(["--tensor-parallel-size", str(tp)])
    elif tp > 1:
        argv.extend(["--tensor-parallel-size", str(tp)])

    return {
        "accelerator_backend": accel.value,
        "vllm_target_device": vllm_target,
        "env": env_vars,
        "argv": argv,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="EvoNet-Studio Native API Server (vietnamese-ai v31.3.0)")
    parser.add_argument("--model", type=str, default="micro-core-edge", help="Model path or GGUF path")
    parser.add_argument(
        "--engine",
        type=str,
        default="edge",
        choices=["edge", "native", "vllm", "vllm_tpu", "mlx", "llama_cpp"],
    )
    parser.add_argument("--host", type=str, default="0.0.0.0")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--loras", type=str, default="", help="JSON mapping expert name -> LoRA path")
    parser.add_argument("--ab-model", type=str, default="", help="Path to Challenger Model B")
    parser.add_argument("--ab-split", type=int, default=0, help="Traffic percentage to Model B (0-100)")
    parser.add_argument("--api-key", type=str, default="", help="Optional Bearer / X-API-Key protecting /v1/*")
    args = parser.parse_args()

    print(f"[*] Starting EvoNet API Server on {args.host}:{args.port} using engine '{args.engine}'...")

    if args.engine in ("vllm", "vllm_tpu"):
        launch_cfg = build_vllm_launch_config(
            model_path=args.model,
            host=args.host,
            port=args.port,
            accelerator_backend="tpu_xla" if args.engine == "vllm_tpu" else "auto",
        )
        for k, v in launch_cfg["env"].items():
            os.environ.setdefault(k, v)
        vllm_target = launch_cfg["vllm_target_device"]
        try:
            import vllm.entrypoints.openai.api_server

            sys.argv = list(launch_cfg["argv"])
            vllm.entrypoints.openai.api_server.main()
            return
        except ImportError:
            print(
                f"[!] vLLM (target={vllm_target}) is not installed. "
                "Install the matching accelerator stack (requirements-gpu.txt / rocm/vllm / vllm/vllm-tpu) "
                "or use --engine edge | mlx | llama_cpp."
            )
            sys.exit(1)

    import uvicorn

    app = build_inference_app(
        model_path=args.model,
        engine=args.engine,
        loras_json=args.loras,
        ab_model=args.ab_model,
        ab_split=args.ab_split,
        api_key=args.api_key,
    )
    uvicorn.run(app, host=args.host, port=args.port)


if __name__ == "__main__":
    main()
