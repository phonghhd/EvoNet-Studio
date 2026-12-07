"""Clean Adapter & Protocol layer decoupling EvoNet Studio from third-party/SDK internals.

Centralizes:
- Runtime-checkable `Protocol` contracts for inference backends, vector stores, auth stores,
  and audit sinks.
- `VietnameseAIAuthAdapter`: encapsulates `vietnamese_ai`'s `HeThongXacThuc` internal
  attributes (`_users`, `_tokens`, `_luu_json`) behind a single explicit interface so
  upstream SDK upgrades only require touching one file.
- `OpenAICompatFormatter`: shared OpenAI-compatible Chat Completions JSON + SSE frame
  formatter reused by both OSS `evonet_studio/server.py` and Enterprise Gateway routes.
"""

from __future__ import annotations

import json
import time
from typing import Any, Dict, Iterable, List, Optional, Protocol, runtime_checkable


@runtime_checkable
class InferenceBackendProtocol(Protocol):
    """Contract for local or upstream text-generation engines."""

    def generate(
        self,
        prompt: str,
        *,
        max_tokens: int = 256,
        temperature: float = 0.7,
    ) -> str: ...

    def generate_stream(
        self,
        prompt: str,
        *,
        max_tokens: int = 256,
        temperature: float = 0.7,
    ) -> Iterable[str]: ...


@runtime_checkable
class VectorStoreProtocol(Protocol):
    """Contract for local (HNSW/NumPy) or cluster-shared (Qdrant) vector stores."""

    def is_cluster_shared(self) -> bool: ...

    def upsert(self, points: List[Dict[str, Any]]) -> Dict[str, Any]: ...

    def search(self, query_vector: List[float], top_k: int = 5) -> List[Dict[str, Any]]: ...


@runtime_checkable
class AuthStoreProtocol(Protocol):
    """Contract encapsulating user and token persistence."""

    def get_user(self, username: str) -> Optional[Dict[str, Any]]: ...

    def list_usernames(self) -> List[str]: ...

    def get_token_record(self, token_key: str) -> Optional[Dict[str, Any]]: ...

    def store_token_record(self, token_key: str, record: Dict[str, Any]) -> None: ...

    def revoke_token_key(self, token_key: str) -> bool: ...

    def save(self) -> None: ...


@runtime_checkable
class AuditSinkProtocol(Protocol):
    """Contract for tamper-evident audit logging sinks."""

    def verify_chain(self) -> Dict[str, Any]: ...

    def verify_chain_cached(self, ttl_sec: float = 60.0) -> Dict[str, Any]: ...


class VietnameseAIAuthAdapter:
    """Explicit adapter over `vietnamese_ai.security.HeThongXacThuc`.

    Avoids scattering direct access to private `_users`, `_tokens`, and `_luu_json`
    attributes across the gateway and route handlers.
    """

    def __init__(self, auth_backend: Any) -> None:
        self._auth = auth_backend

    @property
    def backend(self) -> Any:
        return self._auth

    @property
    def users_map(self) -> Dict[str, Dict[str, Any]]:
        users = getattr(self._auth, "_users", None)
        if isinstance(users, dict):
            return users
        return {}

    @property
    def tokens_map(self) -> Dict[str, Dict[str, Any]]:
        tokens = getattr(self._auth, "_tokens", None)
        if isinstance(tokens, dict):
            return tokens
        return {}

    def get_user(self, username: str) -> Optional[Dict[str, Any]]:
        rec = self.users_map.get(username)
        return rec if isinstance(rec, dict) else None

    def set_user(self, username: str, record: Dict[str, Any]) -> None:
        users = getattr(self._auth, "_users", None)
        if not isinstance(users, dict):
            users = {}
            setattr(self._auth, "_users", users)
        users[username] = record

    def delete_user(self, username: str) -> bool:
        users = self.users_map
        if username in users:
            del users[username]
            return True
        return False

    def list_usernames(self) -> List[str]:
        return list(self.users_map.keys())

    def get_token_record(self, token_key: str) -> Optional[Dict[str, Any]]:
        rec = self.tokens_map.get(token_key)
        return rec if isinstance(rec, dict) else None

    def store_token_record(self, token_key: str, record: Dict[str, Any]) -> None:
        tokens = getattr(self._auth, "_tokens", None)
        if not isinstance(tokens, dict):
            tokens = {}
            setattr(self._auth, "_tokens", tokens)
        tokens[token_key] = record

    def revoke_token_key(self, token_key: str) -> bool:
        tokens = self.tokens_map
        if token_key in tokens:
            del tokens[token_key]
            return True
        return False

    def revoke_tokens_for_user(self, username: str) -> int:
        tokens = self.tokens_map
        stale = [
            k for k, v in list(tokens.items())
            if isinstance(v, dict) and str(v.get("username", "")) == username
        ]
        for k in stale:
            tokens.pop(k, None)
        return len(stale)

    def save(self) -> None:
        saver = getattr(self._auth, "_luu_json", None)
        if callable(saver):
            saver()


class OpenAICompatFormatter:
    """Shared OpenAI Chat Completions response & SSE chunk formatter."""

    @staticmethod
    def build_completion_response(
        *,
        completion_id: str,
        model: str,
        content: str,
        prompt_tokens: int = 0,
        completion_tokens: int = 0,
        created: Optional[int] = None,
        finish_reason: str = "stop",
        extra: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        payload: Dict[str, Any] = {
            "id": completion_id,
            "object": "chat.completion",
            "created": int(created if created is not None else time.time()),
            "model": model,
            "choices": [
                {
                    "index": 0,
                    "message": {"role": "assistant", "content": content},
                    "finish_reason": finish_reason,
                }
            ],
            "usage": {
                "prompt_tokens": int(prompt_tokens),
                "completion_tokens": int(completion_tokens),
                "total_tokens": int(prompt_tokens) + int(completion_tokens),
            },
        }
        if extra:
            payload.update(extra)
        return payload

    @staticmethod
    def build_stream_chunk(
        *,
        completion_id: str,
        model: str,
        content: Optional[str] = None,
        role: Optional[str] = None,
        finish_reason: Optional[str] = None,
        created: Optional[int] = None,
        extra: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        delta: Dict[str, Any] = {}
        if role is not None:
            delta["role"] = role
        if content is not None:
            delta["content"] = content
        chunk: Dict[str, Any] = {
            "id": completion_id,
            "object": "chat.completion.chunk",
            "created": int(created if created is not None else time.time()),
            "model": model,
            "choices": [
                {
                    "index": 0,
                    "delta": delta,
                    "finish_reason": finish_reason,
                }
            ],
        }
        if extra:
            chunk.update(extra)
        return chunk

    @staticmethod
    def format_sse_data(payload: Dict[str, Any]) -> str:
        return f"data: {json.dumps(payload, ensure_ascii=False)}\n\n"

    @staticmethod
    def format_sse_done() -> str:
        return "data: [DONE]\n\n"
