"""Production OpenAI-compatible API Server powered by vietnamese-ai EvoNetGateway v31.3.0."""

from __future__ import annotations

import argparse
import json
import os
import random
import sys
import threading
import time
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, PlainTextResponse
from pydantic import BaseModel
from vietnamese_ai.api.fastapi_server import BoThuThapTelemetryAPI
from vietnamese_ai.api.gateway import EvoNetGateway
from vietnamese_ai.api.security_middleware import AISecurityMiddleware
from vietnamese_ai.edge.native_inference import DongCoSuyLuanEdge
from vietnamese_ai.security.llm_firewall import TuongLuaAI
from vietnamese_ai.security.watermark import TextWatermarker


class FeedbackRequest(BaseModel):
    log_id: str
    score: int


class _LoadedTransformerRuntime:
    """Thread-safe HuggingFace + PEFT Multi-LoRA MoE runtime."""

    def __init__(self, model_path: str, loras_json: str = "") -> None:
        import torch
        from transformers import AutoModelForCausalLM, AutoTokenizer

        self.model_path = model_path
        self._lock = threading.Lock()
        device = "cuda" if torch.cuda.is_available() else "cpu"
        model_kwargs: Dict[str, Any] = {}
        if device == "cuda":
            model_kwargs["load_in_4bit"] = True
            model_kwargs["device_map"] = "auto"

        self.tokenizer = AutoTokenizer.from_pretrained(model_path)
        self.model = AutoModelForCausalLM.from_pretrained(model_path, **model_kwargs)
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
            inputs = self.tokenizer(prompt, return_tensors="pt").to(self.model.device)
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


def _create_backend(model_path: str, engine: str, loras_json: str = "") -> Any:
    if engine == "edge":
        p = Path(model_path) if model_path and model_path != "micro-core-edge" else None
        return DongCoSuyLuanEdge(duong_dan_mo_hinh=p if (p and p.exists()) else None)
    return _LoadedTransformerRuntime(model_path, loras_json=loras_json)


def build_inference_app(
    model_path: str = "micro-core-edge",
    engine: str = "edge",
    loras_json: str = "",
    ab_model: str = "",
    ab_split: int = 0,
    enable_watermark: bool = False,
) -> FastAPI:
    """Create a production FastAPI app built on vietnamese-ai EvoNetGateway + Telemetry + Firewall."""
    primary_backend = _create_backend(model_path, engine=engine, loras_json=loras_json)
    challenger_backend: Optional[Any] = None
    if ab_model and ab_split > 0:
        try:
            challenger_backend = _create_backend(ab_model, engine=engine)
        except Exception as exc:
            print(f"[!] Could not load Challenger Model B '{ab_model}': {exc}. A/B fallback disabled.")

    gateway_base = EvoNetGateway(bo_xu_ly=primary_backend, ten="EvoNet-Studio Native API", enable_watermark=enable_watermark)
    telemetry = BoThuThapTelemetryAPI(ten_dich_vu="evonet-studio-api")
    firewall = TuongLuaAI(ngat_ket_noi_khi_phat_hien=True, use_aho_corasick=True)

    app = FastAPI(title="EvoNet-Studio Native API (vietnamese-ai v31.3.0)")
    app.add_middleware(AISecurityMiddleware, ghi_log=True)

    @app.get("/health")
    async def health() -> Dict[str, Any]:
        return {
            "status": "ok",
            "engine": engine,
            "model": model_path,
            "challenger_loaded": challenger_backend is not None,
            "ab_split": ab_split if challenger_backend is not None else 0,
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
    async def chat_completions(request: Request) -> JSONResponse:
        started = time.time()
        data = await request.json()
        messages: List[Dict[str, Any]] = data.get("messages", [])
        max_tokens = int(data.get("max_tokens", 256))
        temperature = float(data.get("temperature", 0.7))

        prompt = ""
        for msg in messages:
            prompt += f"{str(msg.get('role', 'user')).capitalize()}: {msg.get('content', '')}\n"
        prompt += "Assistant: "

        is_safe, reason = firewall.kiem_tra_prompt(prompt)
        if not is_safe:
            telemetry.ghi_nhan(time.time() - started, co_loi=True)
            return JSONResponse(status_code=400, content={"error": "Blocked by AI Firewall", "reason": reason})

        # Real Canary / A-B routing between primary_backend and loaded challenger_backend
        use_model_b = challenger_backend is not None and ab_split > 0 and random.randint(1, 100) <= ab_split
        active_backend = challenger_backend if use_model_b else primary_backend
        served_model = ab_model if use_model_b else model_path

        try:
            with telemetry.bat_dau_span("evonet.chat_completions"):
                if isinstance(active_backend, DongCoSuyLuanEdge):
                    user_query = messages[-1].get("content", "") if messages else prompt
                    generated_text = active_backend.sinh_van_ban(
                        str(user_query),
                        do_dai_toi_da=max_tokens,
                        nhiet_do=temperature,
                    )
                else:
                    generated_text = active_backend.sinh_van_ban(
                        prompt,
                        nhiet_do=temperature,
                        do_dai=max_tokens,
                    )

            if enable_watermark:
                generated_text = TextWatermarker.nhung_thuy_an(generated_text, "EVONET_STUDIO_API")

            prompt_tokens = len(prompt.split())
            completion_tokens = len(generated_text.split())
            telemetry.ghi_nhan(
                time.time() - started,
                prompt_tokens=prompt_tokens,
                completion_tokens=completion_tokens,
            )

            log_id = f"chatcmpl-{uuid.uuid4().hex[:16]}"
            response = {
                "id": log_id,
                "object": "chat.completion",
                "created": int(time.time()),
                "model": served_model,
                "canary_route": "challenger_b" if use_model_b else "primary_a",
                "choices": [
                    {
                        "index": 0,
                        "message": {"role": "assistant", "content": generated_text},
                        "finish_reason": "stop",
                    }
                ],
                "usage": {
                    "prompt_tokens": prompt_tokens,
                    "completion_tokens": completion_tokens,
                    "total_tokens": prompt_tokens + completion_tokens,
                },
            }

            try:
                os.makedirs("outputs", exist_ok=True)
                with open("outputs/production_logs.jsonl", "a", encoding="utf-8") as f:
                    f.write(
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
            except Exception:
                pass

            return JSONResponse(content=response)
        except Exception as exc:
            telemetry.ghi_nhan(time.time() - started, co_loi=True)
            return JSONResponse(status_code=500, content={"error": str(exc)})

    @app.post("/v1/feedback")
    async def submit_feedback(req: FeedbackRequest) -> JSONResponse:
        file_path = Path("outputs/production_logs.jsonl")
        if not file_path.exists():
            return JSONResponse(status_code=404, content={"status": "error", "message": "Log file not found."})

        updated_logs: List[Dict[str, Any]] = []
        found = False
        with open(file_path, "r", encoding="utf-8") as f:
            for line in f:
                if not line.strip():
                    continue
                row = json.loads(line)
                if row.get("log_id") == req.log_id:
                    row["score"] = req.score
                    found = True
                updated_logs.append(row)

        if not found:
            return JSONResponse(status_code=404, content={"status": "error", "message": "Log ID not found."})

        with open(file_path, "w", encoding="utf-8") as f:
            for row in updated_logs:
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
        return JSONResponse(content={"status": "success", "message": f"Updated score for {req.log_id} to {req.score}"})

    # Keep reference to gateway_base so OpenAPI metadata remains accessible
    app.state.gateway_base = gateway_base
    return app


def main() -> None:
    parser = argparse.ArgumentParser(description="EvoNet-Studio Native API Server (vietnamese-ai v31.3.0)")
    parser.add_argument("--model", type=str, default="micro-core-edge", help="Model path or GGUF path")
    parser.add_argument("--engine", type=str, default="edge", choices=["edge", "native", "vllm"])
    parser.add_argument("--host", type=str, default="0.0.0.0")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--loras", type=str, default="", help="JSON mapping expert name -> LoRA path")
    parser.add_argument("--ab-model", type=str, default="", help="Path to Challenger Model B")
    parser.add_argument("--ab-split", type=int, default=0, help="Traffic percentage to Model B (0-100)")
    args = parser.parse_args()

    print(f"[*] Starting EvoNet API Server on {args.host}:{args.port} using engine '{args.engine}'...")

    if args.engine == "vllm":
        try:
            import vllm.entrypoints.openai.api_server

            sys.argv = ["vllm", "--model", args.model, "--host", args.host, "--port", str(args.port)]
            vllm.entrypoints.openai.api_server.main()
            return
        except ImportError:
            print("[!] vLLM is not installed. Install requirements-gpu.txt or use --engine edge.")
            sys.exit(1)

    import uvicorn

    app = build_inference_app(
        model_path=args.model,
        engine=args.engine,
        loras_json=args.loras,
        ab_model=args.ab_model,
        ab_split=args.ab_split,
    )
    uvicorn.run(app, host=args.host, port=args.port)


if __name__ == "__main__":
    main()
