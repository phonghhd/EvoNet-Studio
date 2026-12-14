"""Upstream LLM HTTP/SSE Streaming Providers (Ollama, OpenAI/vLLM, Google Gemini)
with Native Multimodal Vision, Structured JSON Schema Outputs & Local Model Inventory Scanner.
"""

from __future__ import annotations

import datetime
import json
import re
from pathlib import Path
from typing import Any, AsyncIterator, Dict, Iterator, List, Optional, Tuple

from evonet_studio.services.agent_tool_runtime import (
    _strip_unsupported_gemini_schema_keys,
    attach_images_to_openai_messages,
    normalize_vision_images,
)


def _prepare_provider_request(
    *,
    provider: str,
    model: str,
    messages: List[Dict[str, Any]],
    api_key: str,
    base_url: str,
    temperature: float,
    max_tokens: int,
    images: Optional[List[Dict[str, Any]]] = None,
    response_schema: Optional[Dict[str, Any]] = None,
    response_schema_name: str = "structured_response",
) -> Tuple[str, str, Dict[str, str], Dict[str, Any]]:
    """Build normalized `(kind, url, headers, payload)` for Ollama, Gemini, or OpenAI-compatible streaming."""
    prov = (provider or "").strip().lower()
    norm_images = normalize_vision_images(images)
    clean_msgs = [
        {"role": str(m.get("role") or "user"), "content": str(m.get("content") or "")}
        for m in (messages or [])
        if str(m.get("content") or "").strip()
    ]
    if not clean_msgs:
        return "empty", "", {}, {}

    if "ollama" in prov:
        root = (base_url or "http://localhost:11434").rstrip("/")
        if root.endswith("/v1"):
            root = root[:-3].rstrip("/")
        url = f"{root}/api/chat"
        ollama_msgs: List[Dict[str, Any]] = [dict(m) for m in clean_msgs]
        if norm_images:
            for i in range(len(ollama_msgs) - 1, -1, -1):
                if ollama_msgs[i]["role"].lower() == "user":
                    ollama_msgs[i]["images"] = [img["base64"] for img in norm_images]
                    break
        payload: Dict[str, Any] = {
            "model": model or "qwen3:8b",
            "messages": ollama_msgs,
            "stream": True,
            "options": {"temperature": float(temperature), "num_predict": int(max_tokens)},
        }
        if response_schema:
            payload["format"] = response_schema
        return "ollama", url, {}, payload

    if "gemini" in prov:
        if not api_key:
            raise RuntimeError("Gemini API Key is required for upstream Gemini routing.")
        model_id = (model or "gemini-2.5-flash").strip()
        if model_id.startswith("models/"):
            model_id = model_id[7:]
        root = (base_url or "https://generativelanguage.googleapis.com/v1beta").rstrip("/")
        url = f"{root}/models/{model_id}:streamGenerateContent?alt=sse"
        sys_parts: List[str] = []
        contents: List[Dict[str, Any]] = []
        last_user_idx = -1
        for m in clean_msgs:
            r = m["role"].lower()
            if r == "system":
                sys_parts.append(m["content"])
            else:
                g_role = "model" if r == "assistant" else "user"
                contents.append({"role": g_role, "parts": [{"text": m["content"]}]})
                if g_role == "user":
                    last_user_idx = len(contents) - 1
        if not contents:
            contents = [{"role": "user", "parts": [{"text": "\n".join(sys_parts)}]}]
            last_user_idx = 0
            sys_parts = []
        if norm_images and last_user_idx >= 0:
            for img in norm_images:
                contents[last_user_idx]["parts"].append(
                    {"inlineData": {"mimeType": img["mime_type"], "data": img["base64"]}}
                )
        gen_cfg: Dict[str, Any] = {
            "temperature": float(temperature),
            "maxOutputTokens": int(max_tokens),
        }
        if response_schema:
            gen_cfg["responseMimeType"] = "application/json"
            gen_cfg["responseSchema"] = _strip_unsupported_gemini_schema_keys(response_schema)
        payload = {"contents": contents, "generationConfig": gen_cfg}
        if sys_parts:
            payload["systemInstruction"] = {"parts": [{"text": "\n\n".join(sys_parts)}]}
        headers = {"x-goog-api-key": api_key, "Content-Type": "application/json"}
        return "gemini", url, headers, payload

    default_root = "http://localhost:8000/v1" if "vllm" in prov else "https://api.openai.com/v1"
    root = (base_url or default_root).rstrip("/")
    url = root if root.endswith("/chat/completions") else f"{root}/chat/completions"
    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    oai_msgs = attach_images_to_openai_messages(clean_msgs, norm_images)
    payload = {
        "model": model or ("gpt-4.1-mini" if "openai" in prov else "default"),
        "messages": oai_msgs,
        "temperature": float(temperature),
        "max_tokens": int(max_tokens),
        "stream": True,
    }
    if response_schema:
        payload["response_format"] = {
            "type": "json_schema",
            "json_schema": {
                "name": re.sub(r"[^A-Za-z0-9_-]", "_", response_schema_name or "structured_response")[:64],
                "strict": True,
                "schema": response_schema,
            },
        }
    return "openai", url, headers, payload


def stream_upstream_llm(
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
    """Yield incremental text deltas from Ollama, OpenAI/vLLM, or Gemini streaming APIs."""
    import httpx

    kind, url, headers, payload = _prepare_provider_request(
        provider=provider,
        model=model,
        messages=messages,
        api_key=api_key,
        base_url=base_url,
        temperature=temperature,
        max_tokens=max_tokens,
        images=images,
        response_schema=response_schema,
        response_schema_name=response_schema_name,
    )
    if kind == "empty":
        return

    timeout = httpx.Timeout(timeout_sec, connect=min(15.0, timeout_sec))
    with httpx.Client(timeout=timeout, follow_redirects=False) as client:
        with client.stream("POST", url, headers=headers or None, json=payload) as resp:
            if resp.status_code >= 400:
                body = resp.read().decode("utf-8", errors="ignore")[:300]
                label = "Ollama" if kind == "ollama" else ("Gemini" if kind == "gemini" else "Upstream LLM")
                raise RuntimeError(f"{label} HTTP {resp.status_code}: {body}")
            for line in resp.iter_lines():
                if not line:
                    continue
                if kind == "ollama":
                    try:
                        obj = json.loads(line)
                    except json.JSONDecodeError:
                        continue
                    delta = (obj.get("message") or {}).get("content") or obj.get("response") or ""
                    if delta:
                        yield str(delta)
                    if obj.get("done"):
                        break
                elif line.startswith("data:"):
                    raw_data = line[5:].strip()
                    if not raw_data or raw_data == "[DONE]":
                        if raw_data == "[DONE]" and kind == "openai":
                            break
                        continue
                    try:
                        obj = json.loads(raw_data)
                    except json.JSONDecodeError:
                        continue
                    if kind == "gemini":
                        for cand in obj.get("candidates") or []:
                            for pt in ((cand.get("content") or {}).get("parts")) or []:
                                if pt.get("text"):
                                    yield str(pt["text"])
                    else:
                        choices = obj.get("choices") or []
                        if choices:
                            delta = (choices[0].get("delta") or {}).get("content")
                            if delta:
                                yield str(delta)


async def astream_upstream_llm(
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
    """True non-blocking async token streamer (httpx.AsyncClient) for Ollama, OpenAI/vLLM, and Gemini."""
    import httpx

    kind, url, headers, payload = _prepare_provider_request(
        provider=provider,
        model=model,
        messages=messages,
        api_key=api_key,
        base_url=base_url,
        temperature=temperature,
        max_tokens=max_tokens,
        images=images,
        response_schema=response_schema,
        response_schema_name=response_schema_name,
    )
    if kind == "empty":
        return

    timeout = httpx.Timeout(timeout_sec, connect=min(15.0, timeout_sec))
    client_kwargs: Dict[str, Any] = {"timeout": timeout, "follow_redirects": False}
    if transport is not None:
        client_kwargs["transport"] = transport

    async with httpx.AsyncClient(**client_kwargs) as client:
        async with client.stream("POST", url, headers=headers or None, json=payload) as resp:
            if resp.status_code >= 400:
                body = (await resp.aread()).decode("utf-8", errors="ignore")[:300]
                label = "Ollama" if kind == "ollama" else ("Gemini" if kind == "gemini" else "Upstream LLM")
                raise RuntimeError(f"{label} HTTP {resp.status_code}: {body}")
            async for line in resp.aiter_lines():
                if not line:
                    continue
                if kind == "ollama":
                    try:
                        obj = json.loads(line)
                    except json.JSONDecodeError:
                        continue
                    delta = (obj.get("message") or {}).get("content") or obj.get("response") or ""
                    if delta:
                        yield str(delta)
                    if obj.get("done"):
                        break
                elif line.startswith("data:"):
                    raw_data = line[5:].strip()
                    if not raw_data or raw_data == "[DONE]":
                        if raw_data == "[DONE]" and kind == "openai":
                            break
                        continue
                    try:
                        obj = json.loads(raw_data)
                    except json.JSONDecodeError:
                        continue
                    if kind == "gemini":
                        for cand in obj.get("candidates") or []:
                            for pt in ((cand.get("content") or {}).get("parts")) or []:
                                if pt.get("text"):
                                    yield str(pt["text"])
                    else:
                        choices = obj.get("choices") or []
                        if choices:
                            delta = (choices[0].get("delta") or {}).get("content")
                            if delta:
                                yield str(delta)


def scan_local_model_inventory(
    base_dir: Path,
    outputs_dir: Path,
    edge_models_dir: Path,
    deploy_service: Optional[Any] = None,
) -> Dict[str, Any]:
    """Scan outputs/, edge_models/, and ModelRegistry for ready-to-run Fine-Tuned, LoRA, and GGUF models."""
    lora_adapters: List[Dict[str, Any]] = []
    finetuned_models: List[Dict[str, Any]] = []
    seen_paths: set[str] = set()

    def _dir_size_mb(path: Path) -> float:
        try:
            if path.is_file():
                return round(path.stat().st_size / (1024.0 * 1024.0), 2)
            total = sum(f.stat().st_size for f in path.rglob("*") if f.is_file())
            return round(total / (1024.0 * 1024.0), 2)
        except Exception:
            return 0.0

    def _rel(path: Path) -> str:
        try:
            return str(path.resolve().relative_to(base_dir.resolve()))
        except Exception:
            return str(path)

    for root_dir in (outputs_dir, edge_models_dir):
        if not root_dir.exists():
            continue
        for gguf in sorted(root_dir.rglob("*.gguf")):
            rel_p = _rel(gguf)
            if rel_p in seen_paths:
                continue
            seen_paths.add(rel_p)
            finetuned_models.append(
                {
                    "name": gguf.name,
                    "path": rel_p,
                    "kind": "gguf",
                    "backend": "edge",
                    "base_model": "",
                    "size_mb": _dir_size_mb(gguf),
                    "modified": datetime.datetime.fromtimestamp(gguf.stat().st_mtime).isoformat(timespec="seconds"),
                }
            )

        cand_dirs: List[Path] = []
        for p in sorted(root_dir.iterdir()):
            if p.is_dir():
                cand_dirs.append(p)
                for sub in sorted(p.iterdir()):
                    if sub.is_dir():
                        cand_dirs.append(sub)
        for d in cand_dirs:
            rel_p = _rel(d)
            if rel_p in seen_paths:
                continue
            adapter_cfg = d / "adapter_config.json"
            manifest_f = d / "training_manifest.json"
            hf_cfg = d / "config.json"
            has_npz = any(d.glob("*.npz"))

            if adapter_cfg.is_file():
                seen_paths.add(rel_p)
                meta: Dict[str, Any] = {}
                try:
                    meta = json.loads(adapter_cfg.read_text(encoding="utf-8"))
                except Exception:
                    meta = {}
                lora_adapters.append(
                    {
                        "name": d.name,
                        "path": rel_p,
                        "kind": "lora_peft",
                        "backend": "transformers",
                        "base_model": str(meta.get("base_model_name_or_path") or ""),
                        "lora_r": meta.get("r"),
                        "lora_alpha": meta.get("lora_alpha"),
                        "peft_type": str(meta.get("peft_type") or "LORA"),
                        "size_mb": _dir_size_mb(d),
                        "modified": datetime.datetime.fromtimestamp(d.stat().st_mtime).isoformat(timespec="seconds"),
                    }
                )
            elif hf_cfg.is_file() or manifest_f.is_file() or has_npz:
                seen_paths.add(rel_p)
                man: Dict[str, Any] = {}
                if manifest_f.is_file():
                    try:
                        man = json.loads(manifest_f.read_text(encoding="utf-8"))
                    except Exception:
                        man = {}
                is_lora_native = bool((d / "lora_weights.npz").is_file() or man.get("lora_rank"))
                kind = "hf_checkpoint" if hf_cfg.is_file() else ("lora_native" if is_lora_native else "finetuned_native")
                entry = {
                    "name": d.name,
                    "path": rel_p,
                    "kind": kind,
                    "backend": "transformers" if hf_cfg.is_file() else "edge",
                    "base_model": str(man.get("model_name") or man.get("base_model") or ""),
                    "task": str(man.get("task") or ""),
                    "lora_r": man.get("lora_rank"),
                    "size_mb": _dir_size_mb(d),
                    "modified": datetime.datetime.fromtimestamp(d.stat().st_mtime).isoformat(timespec="seconds"),
                }
                if is_lora_native and not hf_cfg.is_file():
                    lora_adapters.append(entry)
                else:
                    finetuned_models.append(entry)

    registry_models: List[Dict[str, Any]] = []
    if deploy_service is not None:
        try:
            reg = deploy_service.list_registered_models()
            for item in reg.get("models") or []:
                if not isinstance(item, dict):
                    continue
                name = str(item.get("name") or item.get("ten") or "")
                aliases = item.get("aliases") or {}
                latest = str(item.get("latest") or item.get("phien_ban_moi_nhat") or item.get("version") or "")
                alias_list = [f"{name}@{a}" for a in aliases.keys()] if (name and isinstance(aliases, dict)) else []
                registry_models.append(
                    {
                        "name": name,
                        "latest": latest,
                        "aliases": aliases,
                        "run_ref": alias_list[0] if alias_list else (f"{name}@{latest}" if latest else name),
                    }
                )
        except Exception:
            pass

    return {
        "lora_adapters": lora_adapters,
        "finetuned_models": finetuned_models,
        "registry_models": registry_models,
        "total_local_models": len(lora_adapters) + len(finetuned_models),
    }


def load_hf_transformers_model(
    model_path: str,
    *,
    lora_path: str = "",
    quantization: str = "auto",
    hf_token: str = "",
) -> Tuple[Optional[Any], Optional[Any], Dict[str, Any], Optional[str]]:
    """Load a local/HF Transformers CausalLM (+ optional PEFT LoRA adapter).

    Returns `(model, tokenizer, model_info, error_message)`.
    """
    import os

    local_p = Path(model_path) if model_path else None
    effective_base = model_path
    effective_lora = (lora_path or "").strip()
    if local_p and local_p.is_dir() and (local_p / "adapter_config.json").is_file() and not effective_lora:
        try:
            acfg = json.loads((local_p / "adapter_config.json").read_text(encoding="utf-8"))
            detected_base = str(acfg.get("base_model_name_or_path") or "").strip()
            if detected_base:
                effective_base = detected_base
                effective_lora = str(local_p)
        except Exception:
            pass

    try:
        import torch
        from transformers import AutoModelForCausalLM, AutoTokenizer
    except ImportError as imp_err:
        return (
            None,
            None,
            {},
            (
                f"Failed to load '{model_path}': Thiếu thư viện chạy HuggingFace cục bộ ({imp_err}). "
                "Hãy chạy: pip install transformers accelerate peft bitsandbytes (hoặc chuyển sang Ollama / Cloud API)."
            ),
        )

    token_arg = (hf_token or os.environ.get("HF_TOKEN") or "").strip() or None
    q_mode = (quantization or "auto").strip().lower()
    kwargs: Dict[str, Any] = {"low_cpu_mem_usage": True}
    if token_arg:
        kwargs["token"] = token_arg

    from evonet_studio.core.hardware import AcceleratorBackend, resolve_torch_runtime_policy

    policy = resolve_torch_runtime_policy(torch, requested_quant=q_mode)
    dt_map = {
        "float32": getattr(torch, "float32", None),
        "float16": getattr(torch, "float16", None),
        "bfloat16": getattr(torch, "bfloat16", None),
    }
    chosen_dt = dt_map.get(policy.dtype)
    if policy.device_map:
        kwargs["device_map"] = policy.device_map

    quant_applied = False
    if policy.use_bnb_4bit:
        try:
            from transformers import BitsAndBytesConfig

            bnb_kw: Dict[str, Any] = {
                "load_in_4bit": True,
                "bnb_4bit_quant_type": "nf4",
                "bnb_4bit_use_double_quant": True,
            }
            if chosen_dt is not None:
                bnb_kw["bnb_4bit_compute_dtype"] = chosen_dt
            kwargs["quantization_config"] = BitsAndBytesConfig(**bnb_kw)
            quant_applied = True
        except Exception:
            quant_applied = False
    elif policy.use_bnb_8bit:
        try:
            from transformers import BitsAndBytesConfig

            kwargs["quantization_config"] = BitsAndBytesConfig(load_in_8bit=True)
            quant_applied = True
        except Exception:
            quant_applied = False

    if not quant_applied and chosen_dt is not None:
        kwargs["torch_dtype"] = chosen_dt

    tok_kwargs: Dict[str, Any] = {}
    if token_arg:
        tok_kwargs["token"] = token_arg
    tokenizer = AutoTokenizer.from_pretrained(effective_base, **tok_kwargs)
    model = AutoModelForCausalLM.from_pretrained(effective_base, **kwargs)

    # Explicitly place model onto non-device_map accelerators (Apple MPS, Intel XPU, Google TPU XLA)
    if not policy.device_map and policy.backend != AcceleratorBackend.CPU:
        if policy.backend in (AcceleratorBackend.TPU_XLA, AcceleratorBackend.NEURON):
            try:
                import torch_xla.core.xla_model as xm  # type: ignore

                model = model.to(xm.xla_device())
            except Exception as exc:
                policy.warnings.append(f"XLA device placement fallback to CPU: {exc}")
        else:
            try:
                model = model.to(policy.torch_device)
            except Exception as exc:
                policy.warnings.append(f"Device placement '{policy.torch_device}' fallback to CPU: {exc}")

    if effective_lora:
        try:
            from peft import PeftModel
        except ImportError as imp_err:
            return (
                None,
                None,
                {},
                (
                    f"Failed to load '{effective_base}' + LoRA '{effective_lora}': "
                    f"Thiếu thư viện peft ({imp_err}). Chạy: pip install peft"
                ),
            )
        model = PeftModel.from_pretrained(model, effective_lora)

    info = {
        "backend": "transformers+lora" if effective_lora else "transformers",
        "model": effective_base,
        "lora_path": effective_lora,
        "quantization": q_mode,
        "device": policy.torch_device,
        "accelerator_backend": policy.backend.value,
        "dtype": policy.dtype,
        "bnb_quantized": quant_applied,
        "runtime_warnings": list(policy.warnings),
    }
    return model, tokenizer, info, None


def load_mlx_chat_runtime(
    model_path: str,
    *,
    lora_path: str = "",
) -> Tuple[Optional[Any], Dict[str, Any], Optional[str]]:
    """Load an Apple Silicon Metal MLX chat runtime (`mlx-lm`) without touching CUDA dependencies."""
    from evonet_studio.server import _LoadedMLXRuntime

    loras_arg = json.dumps({"adapter": lora_path}) if (lora_path or "").strip() else ""
    try:
        mlx_rt = _LoadedMLXRuntime(model_path, loras_json=loras_arg)
    except ImportError as imp_err:
        return (
            None,
            {},
            (
                f"Failed to load '{model_path}': Thiếu thư viện Apple MLX ({imp_err}). "
                "Hãy chạy: pip install -e '.[mps]' trên Apple Silicon macOS arm64."
            ),
        )
    info = {
        "backend": "mlx_apple",
        "model": model_path,
        "lora_path": getattr(mlx_rt, "adapter_path", "") or "",
        "device": "mps",
        "accelerator_backend": "mps",
    }
    return mlx_rt, info, None


def generate_local_swarm_reply(agent_service: Any, prompt: str) -> Tuple[str, str, bool]:
    """Invoke the active real LLM (MLX / HF Transformers / Upstream API / Edge GGUF) for Multi-Agent Swarm.

    Returns ``(reply_text, backend_name, used_real_llm)``.
    In ``strict_production`` mode, refuses to emit canned placeholder templates when no real LLM is connected.
    """
    if getattr(agent_service, "mlx_runtime", None) is not None:
        chunks = list(agent_service.mlx_runtime.sinh_van_ban_stream(prompt, max_tokens=256, temperature=0.4))
        return "".join(chunks).strip(), "mlx_apple", True

    if getattr(agent_service, "loaded_chat_model", None) is not None and getattr(
        agent_service, "loaded_chat_tokenizer", None
    ) is not None:
        reply = ""
        for partial in agent_service.chat_inference_stream(
            prompt, enable_rag=False, enable_memgpt=False, show_speed=False
        ):
            reply = partial
        return reply.strip(), str((agent_service.loaded_model_info or {}).get("backend") or "transformers"), True

    if getattr(agent_service, "api_llm_wrapper", None) is not None:
        return (
            str(agent_service.api_llm_wrapper.sinh_van_ban(prompt)),
            str((agent_service.loaded_model_info or {}).get("backend") or "api"),
            True,
        )

    if getattr(agent_service, "edge_engine", None) is not None:
        return (
            str(agent_service.edge_engine.sinh_van_ban(prompt, do_dai_toi_da=256)),
            "vietnamese_ai.DongCoSuyLuanEdge",
            True,
        )

    if bool(getattr(getattr(agent_service, "config", None), "strict_production", False)):
        raise RuntimeError(
            "Chưa kết nối mô hình LLM thật (Ollama/vLLM/API/HF/MLX/GGUF). "
            "Multi-Agent Swarm ở chế độ Production (EVONET_STRICT_PRODUCTION=true) không trả câu mẫu giả."
        )

    last_line = prompt.strip().splitlines()[-1] if prompt.strip() else ""
    fallback_text = (
        "Kết luận: Đã phân tích nhiệm vụ dựa trên ngữ cảnh hiện có và lập kế hoạch thực thi gồm 3 bước "
        "(1. Chuẩn bị & kiểm định dữ liệu, 2. Thực thi tinh chỉnh/suy luận, 3. Kiểm chứng Eval Gate). "
        f"[Tóm tắt đầu vào: {last_line[:120]}]"
    )
    return fallback_text, "offline_template_fallback", False
