"""Native 2026 Agent Runtime: OpenAI/Ollama/vLLM/Gemini Native Tool-Calling, Multi-Step ReAct + HITL,
Structured Outputs (JSON Schema Enforcement), and Multimodal Vision Normalization.
"""

from __future__ import annotations

import base64
import io
import json
import re
import uuid
from typing import Any, Callable, Dict, Iterator, List, Optional, Tuple


ALLOWED_VISION_MIMES = frozenset({"image/png", "image/jpeg", "image/jpg", "image/webp", "image/gif"})
MAX_VISION_IMAGES = 4
MAX_VISION_IMAGE_BYTES = 8 * 1024 * 1024  # 8 MB per image


def _detect_magic_mime(raw_bytes: bytes) -> Optional[str]:
    if raw_bytes.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if raw_bytes.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if raw_bytes.startswith(b"RIFF") and raw_bytes[8:12] == b"WEBP":
        return "image/webp"
    if raw_bytes.startswith((b"GIF87a", b"GIF89a")):
        return "image/gif"
    return None


def normalize_vision_images(images: Optional[List[Dict[str, Any]]]) -> List[Dict[str, Any]]:
    """Validate and normalize up to 4 multimodal image attachments (magic bytes + size bounds)."""
    if not images:
        return []
    out: List[Dict[str, Any]] = []
    for idx, item in enumerate(list(images)[:MAX_VISION_IMAGES]):
        if not isinstance(item, dict):
            continue
        raw_val = str(item.get("data_url") or item.get("base64") or item.get("url") or "").strip()
        if not raw_val:
            continue
        declared_mime = str(item.get("mime_type") or "").strip().lower()
        b64_payload = raw_val
        if raw_val.startswith("data:"):
            m = re.match(r"^data:([^;]+);base64,(.*)$", raw_val, re.DOTALL | re.IGNORECASE)
            if not m:
                raise ValueError(f"Vision image #{idx + 1} has malformed data URI.")
            declared_mime = m.group(1).strip().lower()
            b64_payload = m.group(2).strip()
        try:
            raw_bytes = base64.b64decode(b64_payload, validate=True)
        except Exception as exc:
            raise ValueError(f"Vision image #{idx + 1} has invalid base64 encoding.") from exc
        if not raw_bytes or len(raw_bytes) > MAX_VISION_IMAGE_BYTES:
            raise ValueError(f"Vision image #{idx + 1} exceeds 8 MB limit or is empty.")
        magic_mime = _detect_magic_mime(raw_bytes)
        if magic_mime is None:
            raise ValueError(f"Vision image #{idx + 1} is not a valid PNG/JPEG/WEBP/GIF binary.")
        eff_mime = magic_mime
        if declared_mime and declared_mime not in ALLOWED_VISION_MIMES:
            raise ValueError(f"Unsupported vision MIME type: {declared_mime}")

        width = 0
        height = 0
        try:
            from PIL import Image

            with Image.open(io.BytesIO(raw_bytes)) as im:
                width, height = im.size
        except Exception:
            pass

        clean_b64 = base64.b64encode(raw_bytes).decode("ascii")
        out.append(
            {
                "name": str(item.get("name") or f"image_{idx + 1}.{eff_mime.split('/')[-1]}")[:120],
                "mime_type": eff_mime,
                "base64": clean_b64,
                "data_url": f"data:{eff_mime};base64,{clean_b64}",
                "size_bytes": len(raw_bytes),
                "width": width,
                "height": height,
            }
        )
    return out


def describe_images_offline(normalized_images: List[Dict[str, Any]]) -> str:
    """Extract honest offline image metadata (+ optional local Tesseract OCR) for text-only Edge models."""
    if not normalized_images:
        return ""
    lines: List[str] = ["[Tệp ảnh Multimodal đính kèm (chế độ đọc cục bộ)]:"]
    for idx, img in enumerate(normalized_images, start=1):
        dims = f"{img['width']}x{img['height']}px" if img.get("width") and img.get("height") else "unknown-size"
        ocr_text = ""
        try:
            import pytesseract
            from PIL import Image

            raw_bytes = base64.b64decode(img["base64"])
            with Image.open(io.BytesIO(raw_bytes)) as im:
                ocr_text = (pytesseract.image_to_string(im) or "").strip()[:800]
        except Exception:
            ocr_text = ""
        line = f"- Ảnh #{idx}: {img['name']} ({img['mime_type']}, {dims}, {max(1, img['size_bytes'] // 1024)} KB)"
        if ocr_text:
            line += f"\n  OCR trích xuất: {ocr_text}"
        lines.append(line)
    return "\n".join(lines)


def attach_images_to_openai_messages(
    messages: List[Dict[str, Any]], normalized_images: List[Dict[str, Any]]
) -> List[Dict[str, Any]]:
    """Attach normalized images to the final user message in OpenAI/vLLM multimodal format."""
    if not normalized_images:
        return [dict(m) for m in messages]
    out = [dict(m) for m in messages]
    for i in range(len(out) - 1, -1, -1):
        if str(out[i].get("role") or "").lower() == "user":
            txt = out[i].get("content")
            parts: List[Dict[str, Any]] = []
            if isinstance(txt, list):
                parts.extend(txt)
            elif txt:
                parts.append({"type": "text", "text": str(txt)})
            for img in normalized_images:
                parts.append({"type": "image_url", "image_url": {"url": img["data_url"]}})
            out[i] = {**out[i], "content": parts}
            return out
    return out


# ---------------------------------------------------------------------------
# Structured Outputs (JSON Schema Validation, Repair & Provider Formatting)
# ---------------------------------------------------------------------------
def extract_json_from_text(raw_text: str) -> Tuple[Optional[Any], Optional[str]]:
    """Extract and parse JSON from raw text or fenced ```json ... ``` blocks."""
    text = str(raw_text or "").strip()
    if not text:
        return None, "Empty output"
    # Strip <think>...</think> blocks if emitted by reasoning models (Qwen3 / DeepSeek-R1)
    text = re.sub(r"<think>[\s\S]*?</think>", "", text, flags=re.IGNORECASE).strip()

    candidates: List[str] = [text]
    for m in re.finditer(r"```(?:json)?\s*([\s\S]*?)```", text, flags=re.IGNORECASE):
        block = m.group(1).strip()
        if block:
            candidates.append(block)
    # Fallback: outermost {...} or [...]
    first_obj = text.find("{")
    last_obj = text.rfind("}")
    if 0 <= first_obj < last_obj:
        candidates.append(text[first_obj : last_obj + 1])
    first_arr = text.find("[")
    last_arr = text.rfind("]")
    if 0 <= first_arr < last_arr:
        candidates.append(text[first_arr : last_arr + 1])

    last_err = "Invalid JSON"
    for cand in candidates:
        try:
            return json.loads(cand), None
        except json.JSONDecodeError as exc:
            last_err = f"JSONDecodeError: {exc.msg} (pos {exc.pos})"
    return None, last_err


def _matches_json_type(val: Any, expected: Any) -> bool:
    if isinstance(expected, list):
        return any(_matches_json_type(val, t) for t in expected)
    if expected == "object":
        return isinstance(val, dict)
    if expected == "array":
        return isinstance(val, list)
    if expected == "string":
        return isinstance(val, str)
    if expected == "integer":
        return isinstance(val, int) and not isinstance(val, bool)
    if expected == "number":
        return isinstance(val, (int, float)) and not isinstance(val, bool)
    if expected == "boolean":
        return isinstance(val, bool)
    if expected == "null":
        return val is None
    return True


def validate_json_against_schema(data: Any, schema: Dict[str, Any], path: str = "$") -> List[str]:
    """Validate parsed JSON data against a standard JSON Schema dict (pure-Python, zero extra deps)."""
    if not isinstance(schema, dict):
        return []
    errors: List[str] = []

    expected_type = schema.get("type")
    if expected_type is not None and not _matches_json_type(data, expected_type):
        errors.append(f"{path}: expected type '{expected_type}', got '{type(data).__name__}'")
        return errors

    if "enum" in schema and isinstance(schema["enum"], list):
        if data not in schema["enum"]:
            errors.append(f"{path}: value {data!r} not in enum {schema['enum']!r}")

    if isinstance(data, str):
        if "minLength" in schema and len(data) < int(schema["minLength"]):
            errors.append(f"{path}: string length {len(data)} < minLength {schema['minLength']}")
        if "maxLength" in schema and len(data) > int(schema["maxLength"]):
            errors.append(f"{path}: string length {len(data)} > maxLength {schema['maxLength']}")

    if isinstance(data, (int, float)) and not isinstance(data, bool):
        if "minimum" in schema and data < float(schema["minimum"]):
            errors.append(f"{path}: value {data} < minimum {schema['minimum']}")
        if "maximum" in schema and data > float(schema["maximum"]):
            errors.append(f"{path}: value {data} > maximum {schema['maximum']}")

    if isinstance(data, dict):
        props = schema.get("properties") if isinstance(schema.get("properties"), dict) else {}
        required = schema.get("required") if isinstance(schema.get("required"), list) else []
        for req_key in required:
            if req_key not in data:
                errors.append(f"{path}: missing required field '{req_key}'")
        if schema.get("additionalProperties") is False:
            for k in data:
                if k not in props:
                    errors.append(f"{path}.{k}: additional property not allowed")
        for k, sub_schema in props.items():
            if k in data and isinstance(sub_schema, dict):
                errors.extend(validate_json_against_schema(data[k], sub_schema, f"{path}.{k}"))

    if isinstance(data, list) and isinstance(schema.get("items"), dict):
        item_schema = schema["items"]
        for idx, elem in enumerate(data):
            errors.extend(validate_json_against_schema(elem, item_schema, f"{path}[{idx}]"))

    return errors


def build_schema_system_instruction(schema: Dict[str, Any], name: str = "structured_response") -> str:
    """Generate a strict system prompt addendum instructing the model to emit schema-compliant JSON."""
    compact = json.dumps(schema, ensure_ascii=False, separators=(",", ":"))[:2500]
    return (
        f"[STRUCTURED OUTPUT REQUIREMENT — {name}]\n"
        "Trả lời DUY NHẤT bằng một đối tượng JSON hợp lệ (không thêm chữ thừa hay markdown fence ngoài JSON) "
        f"tuân thủ đúng JSON Schema sau:\n{compact}"
    )


def _strip_unsupported_gemini_schema_keys(schema: Any) -> Any:
    """Gemini responseSchema rejects `additionalProperties` and `$schema`; strip them recursively."""
    if isinstance(schema, dict):
        return {
            k: _strip_unsupported_gemini_schema_keys(v)
            for k, v in schema.items()
            if k not in ("additionalProperties", "$schema", "$id", "title")
        }
    if isinstance(schema, list):
        return [_strip_unsupported_gemini_schema_keys(x) for x in schema]
    return schema


def enforce_structured_output(
    raw_text: str,
    schema: Optional[Dict[str, Any]],
    *,
    repair_fn: Optional[Callable[[str], str]] = None,
) -> Dict[str, Any]:
    """Parse & validate output against `schema`, running 1 targeted repair attempt if invalid."""
    if not schema:
        return {"text": raw_text, "structured_valid": None, "parsed_json": None, "schema_errors": []}

    parsed, parse_err = extract_json_from_text(raw_text)
    errs = [parse_err] if parse_err else validate_json_against_schema(parsed, schema)

    if errs and repair_fn is not None:
        repair_prompt = (
            "Đầu ra JSON vừa rồi chưa khớp JSON Schema.\n"
            f"Lỗi: {'; '.join(errs)}\n"
            f"JSON Schema yêu cầu: {json.dumps(schema, ensure_ascii=False)}\n"
            f"Đầu ra cũ: {str(raw_text)[:1200]}\n"
            "Hãy chỉ trả về duy nhất JSON hợp lệ đã sửa lỗi:"
        )
        try:
            repaired_raw = repair_fn(repair_prompt)
            r_parsed, r_err = extract_json_from_text(repaired_raw)
            r_errs = [r_err] if r_err else validate_json_against_schema(r_parsed, schema)
            if not r_errs or len(r_errs) < len(errs):
                raw_text = repaired_raw
                parsed = r_parsed
                errs = r_errs
        except Exception:
            pass

    if not errs and parsed is not None:
        return {
            "text": json.dumps(parsed, ensure_ascii=False, indent=2),
            "structured_valid": True,
            "parsed_json": parsed,
            "schema_errors": [],
        }
    return {
        "text": raw_text,
        "structured_valid": False,
        "parsed_json": parsed,
        "schema_errors": errs,
    }


# ---------------------------------------------------------------------------
# Native OpenAI / vLLM / Ollama / Gemini Tool-Calling Single Turn
# ---------------------------------------------------------------------------
def _parse_tool_args(raw_args: Any) -> Dict[str, Any]:
    if isinstance(raw_args, dict):
        return raw_args
    if isinstance(raw_args, str):
        try:
            parsed = json.loads(raw_args)
            if isinstance(parsed, dict):
                return parsed
        except json.JSONDecodeError:
            pass
    return {}


def _openai_tools_to_gemini_declarations(tools: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    decls: List[Dict[str, Any]] = []
    for t in tools or []:
        fn = t.get("function") if isinstance(t, dict) else None
        if not isinstance(fn, dict) or not fn.get("name"):
            continue
        entry: Dict[str, Any] = {
            "name": str(fn["name"]),
            "description": str(fn.get("description") or ""),
        }
        params = fn.get("parameters")
        if isinstance(params, dict):
            entry["parameters"] = _strip_unsupported_gemini_schema_keys(params)
        decls.append(entry)
    return decls


def call_native_llm_turn(
    *,
    provider: str,
    model: str,
    messages: List[Dict[str, Any]],
    tools: Optional[List[Dict[str, Any]]] = None,
    api_key: str = "",
    base_url: str = "",
    temperature: float = 0.2,
    max_tokens: int = 1024,
    response_schema: Optional[Dict[str, Any]] = None,
    response_schema_name: str = "structured_response",
    images: Optional[List[Dict[str, Any]]] = None,
    timeout_sec: float = 60.0,
) -> Dict[str, Any]:
    """Execute one native tool-calling / vision / JSON-schema turn against OpenAI, vLLM, Ollama, or Gemini.

    Returns:
      {
        "content": str,
        "tool_calls": [{"id": str, "name": str, "arguments": dict}],
        "raw_assistant_message": dict,
        "protocol": "openai" | "ollama" | "gemini",
      }
    """
    import httpx

    prov = (provider or "").strip().lower()
    norm_images = normalize_vision_images(images)
    timeout = httpx.Timeout(timeout_sec, connect=min(15.0, timeout_sec))

    # --- 1. Native Ollama /api/chat (tools + vision images + format JSON schema) ---
    if "ollama" in prov:
        root = (base_url or "http://localhost:11434").rstrip("/")
        if root.endswith("/v1"):
            root = root[:-3].rstrip("/")
        url = f"{root}/api/chat"
        ollama_msgs: List[Dict[str, Any]] = []
        last_user_idx = -1
        for m in messages:
            role = str(m.get("role") or "user")
            entry: Dict[str, Any] = {"role": role, "content": str(m.get("content") or "")}
            if m.get("tool_calls"):
                entry["tool_calls"] = m["tool_calls"]
            ollama_msgs.append(entry)
            if role == "user":
                last_user_idx = len(ollama_msgs) - 1
        if norm_images and last_user_idx >= 0:
            ollama_msgs[last_user_idx]["images"] = [img["base64"] for img in norm_images]

        payload: Dict[str, Any] = {
            "model": model or "qwen3:8b",
            "messages": ollama_msgs,
            "stream": False,
            "options": {"temperature": float(temperature), "num_predict": int(max_tokens)},
        }
        if tools:
            payload["tools"] = tools
        if response_schema:
            payload["format"] = response_schema

        with httpx.Client(timeout=timeout, follow_redirects=False) as client:
            resp = client.post(url, json=payload)
            if resp.status_code >= 400:
                raise RuntimeError(f"Ollama HTTP {resp.status_code}: {resp.text[:300]}")
            data = resp.json()
        msg = data.get("message") or {}
        content = str(msg.get("content") or "")
        parsed_calls: List[Dict[str, Any]] = []
        for idx, tc in enumerate(msg.get("tool_calls") or []):
            fn = tc.get("function") if isinstance(tc, dict) else {}
            if isinstance(fn, dict) and fn.get("name"):
                parsed_calls.append(
                    {
                        "id": str(tc.get("id") or f"call_{uuid.uuid4().hex[:10]}_{idx}"),
                        "name": str(fn["name"]).strip(),
                        "arguments": _parse_tool_args(fn.get("arguments")),
                    }
                )
        return {
            "content": content,
            "tool_calls": parsed_calls,
            "raw_assistant_message": msg,
            "protocol": "ollama",
        }

    # --- 2. Native Gemini generateContent (functionDeclarations + inlineData + responseSchema) ---
    if "gemini" in prov:
        if not api_key:
            raise RuntimeError("Gemini API Key is required for native Gemini tool-calling.")
        model_id = (model or "gemini-2.5-flash").strip()
        if model_id.startswith("models/"):
            model_id = model_id[7:]
        root = (base_url or "https://generativelanguage.googleapis.com/v1beta").rstrip("/")
        url = f"{root}/models/{model_id}:generateContent"

        sys_parts: List[str] = []
        contents: List[Dict[str, Any]] = []
        last_user_content_idx = -1
        for m in messages:
            r = str(m.get("role") or "user").lower()
            if r == "system":
                if m.get("content"):
                    sys_parts.append(str(m["content"]))
            elif r == "tool":
                tname = str(m.get("name") or "tool")
                try:
                    resp_obj = json.loads(str(m.get("content") or "{}"))
                    if not isinstance(resp_obj, dict):
                        resp_obj = {"result": resp_obj}
                except json.JSONDecodeError:
                    resp_obj = {"result": str(m.get("content") or "")}
                contents.append(
                    {
                        "role": "user",
                        "parts": [{"functionResponse": {"name": tname, "response": resp_obj}}],
                    }
                )
            elif r == "assistant":
                parts: List[Dict[str, Any]] = []
                if m.get("content"):
                    parts.append({"text": str(m["content"])})
                for tc in m.get("tool_calls") or []:
                    fn = tc.get("function") if isinstance(tc, dict) else tc
                    if isinstance(fn, dict) and fn.get("name"):
                        parts.append(
                            {
                                "functionCall": {
                                    "name": str(fn["name"]),
                                    "args": _parse_tool_args(fn.get("arguments")),
                                }
                            }
                        )
                if parts:
                    contents.append({"role": "model", "parts": parts})
            else:
                contents.append({"role": "user", "parts": [{"text": str(m.get("content") or "")}]})
                last_user_content_idx = len(contents) - 1

        if norm_images and last_user_content_idx >= 0:
            for img in norm_images:
                contents[last_user_content_idx]["parts"].append(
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
        decls = _openai_tools_to_gemini_declarations(tools or [])
        if decls:
            payload["tools"] = [{"functionDeclarations": decls}]

        headers = {"x-goog-api-key": api_key, "Content-Type": "application/json"}
        with httpx.Client(timeout=timeout, follow_redirects=False) as client:
            resp = client.post(url, headers=headers, json=payload)
            if resp.status_code >= 400:
                raise RuntimeError(f"Gemini HTTP {resp.status_code}: {resp.text[:300]}")
            data = resp.json()

        text_chunks: List[str] = []
        parsed_calls = []
        cands = data.get("candidates") or []
        parts = ((cands[0].get("content") or {}).get("parts")) if cands else []
        for idx, pt in enumerate(parts or []):
            if pt.get("text"):
                text_chunks.append(str(pt["text"]))
            fc = pt.get("functionCall")
            if isinstance(fc, dict) and fc.get("name"):
                parsed_calls.append(
                    {
                        "id": f"call_{uuid.uuid4().hex[:10]}_{idx}",
                        "name": str(fc["name"]).strip(),
                        "arguments": _parse_tool_args(fc.get("args")),
                    }
                )
        return {
            "content": "".join(text_chunks),
            "tool_calls": parsed_calls,
            "raw_assistant_message": {"role": "assistant", "content": "".join(text_chunks)},
            "protocol": "gemini",
        }

    # --- 3. Native OpenAI / vLLM / OpenAI-Compatible /v1/chat/completions ---
    default_root = "http://localhost:8000/v1" if "vllm" in prov else "https://api.openai.com/v1"
    root = (base_url or default_root).rstrip("/")
    url = root if root.endswith("/chat/completions") else f"{root}/chat/completions"
    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"

    oai_msgs = attach_images_to_openai_messages(messages, norm_images)
    payload = {
        "model": model or ("gpt-4.1-mini" if "openai" in prov else "default"),
        "messages": oai_msgs,
        "temperature": float(temperature),
        "max_tokens": int(max_tokens),
        "stream": False,
    }
    if tools:
        payload["tools"] = tools
        payload["tool_choice"] = "auto"
    if response_schema:
        payload["response_format"] = {
            "type": "json_schema",
            "json_schema": {
                "name": re.sub(r"[^A-Za-z0-9_-]", "_", response_schema_name or "structured_response")[:64],
                "strict": True,
                "schema": response_schema,
            },
        }

    with httpx.Client(timeout=timeout, follow_redirects=False) as client:
        resp = client.post(url, headers=headers, json=payload)
        if resp.status_code >= 400:
            raise RuntimeError(f"Upstream LLM HTTP {resp.status_code}: {resp.text[:300]}")
        data = resp.json()

    choices = data.get("choices") or []
    msg = (choices[0].get("message") or {}) if choices else {}
    content = str(msg.get("content") or "")
    parsed_calls = []
    for idx, tc in enumerate(msg.get("tool_calls") or []):
        fn = tc.get("function") if isinstance(tc, dict) else {}
        if isinstance(fn, dict) and fn.get("name"):
            parsed_calls.append(
                {
                    "id": str(tc.get("id") or f"call_{uuid.uuid4().hex[:10]}_{idx}"),
                    "name": str(fn["name"]).strip(),
                    "arguments": _parse_tool_args(fn.get("arguments")),
                }
            )
    return {
        "content": content,
        "tool_calls": parsed_calls,
        "raw_assistant_message": msg,
        "protocol": "openai",
    }


def _extract_xml_tool_calls(text: str) -> List[Dict[str, Any]]:
    calls: List[Dict[str, Any]] = []
    for idx, m in enumerate(re.finditer(r"<tool_call>\s*(\{.*?\})\s*</tool_call>", text or "", re.DOTALL)):
        try:
            obj = json.loads(m.group(1))
            if isinstance(obj, dict) and obj.get("name"):
                calls.append(
                    {
                        "id": f"xml_{uuid.uuid4().hex[:8]}_{idx}",
                        "name": str(obj["name"]).strip(),
                        "arguments": obj.get("arguments") if isinstance(obj.get("arguments"), dict) else {},
                    }
                )
        except json.JSONDecodeError:
            continue
    return calls


# ---------------------------------------------------------------------------
# Multi-Step Native ReAct Loop with Real HITL Pause & SSE Streaming
# ---------------------------------------------------------------------------
def stream_native_react_loop(
    *,
    message: str,
    available_tools: Optional[List[Dict[str, Any]]] = None,
    tool_executor: Optional[Callable[[str, Dict[str, Any]], Dict[str, Any]]] = None,
    explicit_tool_calls: Optional[List[Dict[str, Any]]] = None,
    provider_spec: Optional[Dict[str, Any]] = None,
    fallback_generate_fn: Optional[Callable[[str], str]] = None,
    recalled_memory: Optional[List[Dict[str, Any]]] = None,
    tenant_id: Optional[str] = None,
    system_prompt: str = "",
    max_steps: int = 4,
    images: Optional[List[Dict[str, Any]]] = None,
    response_schema: Optional[Dict[str, Any]] = None,
    response_schema_name: str = "structured_response",
    native_turn_fn: Optional[Callable[..., Dict[str, Any]]] = None,
) -> Iterator[Dict[str, Any]]:
    """Run a multi-step ReAct loop yielding structured real-time events (`step`, `tool_call`, `tool_result`,
    `hitl_pending`, `token`, `done`) with native OpenAI/Ollama/vLLM/Gemini `tool_calls` and HITL pause.
    """
    tools = list(available_tools or [])
    norm_images = normalize_vision_images(images)
    steps_limit = max(1, min(int(max_steps or 4), 8))
    turn_caller = native_turn_fn or call_native_llm_turn

    use_native = bool(
        provider_spec
        and str(provider_spec.get("provider") or "").strip().lower()
        in ("openai", "vllm", "ollama", "gemini", "openai_compat", "local_openai")
    )

    sys_sections: List[str] = []
    if system_prompt.strip():
        sys_sections.append(system_prompt.strip())
    else:
        sys_sections.append(
            "Bạn là trợ lý EvoNet-Studio Agent. Sử dụng công cụ MCP khi cần dữ liệu chính xác và trả lời súc tích."
        )
    if recalled_memory:
        mem_lines = "\n".join(f"- {m.get('content', '')}" for m in recalled_memory)
        sys_sections.append(f"[Bộ nhớ tác tử Tenant {tenant_id or 'global'}]:\n{mem_lines}")
    if response_schema:
        sys_sections.append(build_schema_system_instruction(response_schema, response_schema_name))

    messages: List[Dict[str, Any]] = [
        {"role": "system", "content": "\n\n".join(sys_sections)},
        {"role": "user", "content": message},
    ]

    tool_results: List[Dict[str, Any]] = []
    pending_approvals: List[Dict[str, Any]] = []
    final_answer = ""
    protocol_used = "offline_edge"

    def _run_tool_batch(calls: List[Dict[str, Any]], step_no: int) -> bool:
        """Execute a batch of tool calls; returns True if HITL approval paused the loop."""
        if tool_executor is None:
            return False
        hitl_paused = False
        oai_tool_calls_msg: List[Dict[str, Any]] = []
        obs_msgs: List[Dict[str, Any]] = []

        for tc in calls[:steps_limit]:
            cid = str(tc.get("id") or f"call_{uuid.uuid4().hex[:8]}")
            tname = str(tc.get("name") or "").strip()
            targs = tc.get("arguments") if isinstance(tc.get("arguments"), dict) else {}
            if not tname:
                continue
            yield_call_ev = {"event": "tool_call", "step": step_no, "id": cid, "name": tname, "arguments": targs}
            pending_events.append(yield_call_ev)

            res = tool_executor(tname, targs)
            status = str(res.get("status") or ("error" if res.get("error") else "ok"))
            record = {
                "id": cid,
                "step": step_no,
                "name": tname,
                "tool": tname,
                "arguments": targs,
                "status": status,
                "approval_id": res.get("approval_id"),
                "result": res,
            }
            tool_results.append(record)
            pending_events.append(
                {
                    "event": "tool_result",
                    "step": step_no,
                    "id": cid,
                    "name": tname,
                    "status": status,
                    "approval_id": res.get("approval_id"),
                    "output": res.get("output") if "output" in res else res,
                }
            )

            oai_tool_calls_msg.append(
                {
                    "id": cid,
                    "type": "function",
                    "function": {"name": tname, "arguments": json.dumps(targs, ensure_ascii=False)},
                }
            )
            obs_msgs.append(
                {
                    "role": "tool",
                    "tool_call_id": cid,
                    "name": tname,
                    "content": json.dumps(res, ensure_ascii=False, default=str)[:2500],
                }
            )

            if status == "approval_required":
                hitl_paused = True
                apr = {
                    "approval_id": res.get("approval_id"),
                    "tool": tname,
                    "arguments": targs,
                    "message": res.get("message") or "Yêu cầu phê duyệt HITL từ Quản trị viên.",
                }
                pending_approvals.append(apr)
                pending_events.append({"event": "hitl_pending", "step": step_no, **apr})

        if oai_tool_calls_msg:
            messages.append({"role": "assistant", "content": "", "tool_calls": oai_tool_calls_msg})
            messages.extend(obs_msgs)
        return hitl_paused

    pending_events: List[Dict[str, Any]] = []

    # 1. Execute explicitly authorized structured tool calls supplied by caller/controller
    if explicit_tool_calls:
        paused = _run_tool_batch(list(explicit_tool_calls), step_no=0)
        for ev in pending_events:
            yield ev
        pending_events.clear()
        if paused:
            apr_ids = [str(a.get("approval_id") or "") for a in pending_approvals if a.get("approval_id")]
            final_answer = (
                f"⏸️ Luồng Agent đã tạm dừng chờ phê duyệt HITL ({', '.join(apr_ids) or 'pending'}). "
                "Vui lòng vào **Enterprise Admin → MCP Hub & Vận hành** để phê duyệt rồi chạy lại."
            )
            yield {"event": "token", "delta": final_answer}
            yield {
                "event": "done",
                "status": "awaiting_approval",
                "answer": final_answer,
                "protocol": protocol_used,
                "steps_executed": 0,
                "tools_available": len(tools),
                "tool_calls_executed": tool_results,
                "tool_results": tool_results,
                "pending_approvals": apr_ids,
                "pending_approval_details": pending_approvals,
                "vision_count": len(norm_images),
                "structured_valid": None,
                "parsed_json": None,
                "schema_errors": [],
                "tenant_id": tenant_id,
                "memory_recalled": recalled_memory or [],
            }
            return

    # 2. Multi-Step ReAct Loop (Native Provider Protocol OR Offline/Edge Fallback)
    steps_executed = 0
    for step_no in range(1, steps_limit + 1):
        steps_executed = step_no
        yield {"event": "step", "step": step_no, "max_steps": steps_limit, "mode": "native" if use_native else "offline"}

        if use_native and provider_spec:
            turn = turn_caller(
                provider=str(provider_spec.get("provider") or ""),
                model=str(provider_spec.get("model") or ""),
                messages=messages,
                tools=tools if step_no < steps_limit else None,
                api_key=str(provider_spec.get("api_key") or ""),
                base_url=str(provider_spec.get("base_url") or ""),
                temperature=float(provider_spec.get("temperature", 0.2)),
                max_tokens=int(provider_spec.get("max_tokens", 1024)),
                response_schema=response_schema if (not tools or step_no == steps_limit) else None,
                response_schema_name=response_schema_name,
                images=norm_images if step_no == 1 else None,
            )
            protocol_used = str(turn.get("protocol") or "openai")
            calls = list(turn.get("tool_calls") or [])
            turn_text = str(turn.get("content") or "")

            if calls and tool_executor is not None:
                paused = _run_tool_batch(calls, step_no=step_no)
                for ev in pending_events:
                    yield ev
                pending_events.clear()
                if paused:
                    apr_ids = [str(a.get("approval_id") or "") for a in pending_approvals if a.get("approval_id")]
                    final_answer = (
                        f"⏸️ Tác vụ gọi công cụ nhạy cảm đã dừng chờ phê duyệt HITL ({', '.join(apr_ids) or 'pending'}). "
                        "Quản trị viên có thể duyệt tại **Enterprise Admin → MCP Hub & Vận hành**."
                    )
                    yield {"event": "token", "delta": final_answer}
                    yield {
                        "event": "done",
                        "status": "awaiting_approval",
                        "answer": final_answer,
                        "protocol": protocol_used,
                        "steps_executed": steps_executed,
                        "tools_available": len(tools),
                        "tool_calls_executed": tool_results,
                        "tool_results": tool_results,
                        "pending_approvals": apr_ids,
                        "pending_approval_details": pending_approvals,
                        "vision_count": len(norm_images),
                        "structured_valid": None,
                        "parsed_json": None,
                        "schema_errors": [],
                        "tenant_id": tenant_id,
                        "memory_recalled": recalled_memory or [],
                    }
                    return
                continue

            final_answer = turn_text
            break

        # Offline / Edge ReAct turn
        prompt_parts: List[str] = []
        if tools:
            td = "\n".join(
                f"- {t['function']['name']}: {t['function'].get('description', '')}"
                for t in tools[:12]
                if isinstance(t.get("function"), dict)
            )
            prompt_parts.append(
                f"[Công cụ MCP được phép gọi]:\n{td}\n"
                'Nếu cần gọi công cụ, trả lời kèm thẻ <tool_call>{"name": "...", "arguments": {...}}</tool_call>.'
            )
        if recalled_memory:
            prompt_parts.append(
                f"[Bộ nhớ tác tử Tenant {tenant_id or 'global'}]:\n"
                + "\n".join(f"- {m.get('content', '')}" for m in recalled_memory)
            )
        if norm_images and step_no == 1:
            prompt_parts.append(describe_images_offline(norm_images))
        if tool_results:
            obs_lines = "\n".join(
                f"- {tr['name']} ({tr['status']}) => {json.dumps(tr['result'].get('output', tr['result']), ensure_ascii=False, default=str)[:800]}"
                for tr in tool_results
            )
            prompt_parts.append(f"[Kết quả thực thi công cụ MCP]:\n{obs_lines}")
        if response_schema:
            prompt_parts.append(build_schema_system_instruction(response_schema, response_schema_name))

        composed = ("\n\n".join(prompt_parts) + f"\n\nYêu cầu người dùng: {message}").strip()
        turn_text = fallback_generate_fn(composed) if fallback_generate_fn else ""
        xml_calls = _extract_xml_tool_calls(turn_text)
        if xml_calls and tool_executor is not None and step_no < steps_limit:
            paused = _run_tool_batch(xml_calls, step_no=step_no)
            for ev in pending_events:
                yield ev
            pending_events.clear()
            if paused:
                apr_ids = [str(a.get("approval_id") or "") for a in pending_approvals if a.get("approval_id")]
                final_answer = (
                    f"⏸️ Tác vụ đã dừng chờ phê duyệt HITL ({', '.join(apr_ids) or 'pending'})."
                )
                yield {"event": "token", "delta": final_answer}
                yield {
                    "event": "done",
                    "status": "awaiting_approval",
                    "answer": final_answer,
                    "protocol": protocol_used,
                    "steps_executed": steps_executed,
                    "tools_available": len(tools),
                    "tool_calls_executed": tool_results,
                    "tool_results": tool_results,
                    "pending_approvals": apr_ids,
                    "pending_approval_details": pending_approvals,
                    "vision_count": len(norm_images),
                    "structured_valid": None,
                    "parsed_json": None,
                    "schema_errors": [],
                    "tenant_id": tenant_id,
                    "memory_recalled": recalled_memory or [],
                }
                return
            continue

        final_answer = turn_text
        break

    # 3. Optional Structured Output JSON Schema Enforcement (+ 1-turn repair)
    repair_cb: Optional[Callable[[str], str]] = None
    if response_schema:
        if use_native and provider_spec:
            def _native_repair(rp: str) -> str:
                r_turn = turn_caller(
                    provider=str(provider_spec.get("provider") or ""),
                    model=str(provider_spec.get("model") or ""),
                    messages=[
                        {"role": "system", "content": build_schema_system_instruction(response_schema, response_schema_name)},
                        {"role": "user", "content": rp},
                    ],
                    tools=None,
                    api_key=str(provider_spec.get("api_key") or ""),
                    base_url=str(provider_spec.get("base_url") or ""),
                    temperature=0.0,
                    max_tokens=int(provider_spec.get("max_tokens", 1024)),
                    response_schema=response_schema,
                    response_schema_name=response_schema_name,
                )
                return str(r_turn.get("content") or "")

            repair_cb = _native_repair
        elif fallback_generate_fn is not None:
            repair_cb = fallback_generate_fn

    struct_res = enforce_structured_output(final_answer, response_schema, repair_fn=repair_cb)
    final_answer = struct_res["text"]

    if final_answer:
        yield {"event": "token", "delta": final_answer}

    yield {
        "event": "done",
        "status": "completed",
        "answer": final_answer,
        "protocol": protocol_used,
        "steps_executed": steps_executed,
        "tools_available": len(tools),
        "tool_calls_executed": tool_results,
        "tool_results": tool_results,
        "pending_approvals": [str(a.get("approval_id") or "") for a in pending_approvals if a.get("approval_id")],
        "vision_count": len(norm_images),
        "structured_valid": struct_res["structured_valid"],
        "parsed_json": struct_res["parsed_json"],
        "schema_errors": struct_res["schema_errors"],
        "tenant_id": tenant_id,
        "memory_recalled": recalled_memory or [],
    }


def run_native_react_loop(**kwargs: Any) -> Dict[str, Any]:
    """Synchronous convenience wrapper returning the terminal `done` payload from `stream_native_react_loop`."""
    final_payload: Dict[str, Any] = {
        "status": "completed",
        "answer": "",
        "protocol": "offline_edge",
        "steps_executed": 0,
        "tools_available": len(kwargs.get("available_tools") or []),
        "tool_calls_executed": [],
        "tool_results": [],
        "pending_approvals": [],
        "vision_count": 0,
        "structured_valid": None,
        "parsed_json": None,
        "schema_errors": [],
    }
    for ev in stream_native_react_loop(**kwargs):
        if ev.get("event") == "done":
            final_payload = {k: v for k, v in ev.items() if k != "event"}
    return final_payload
