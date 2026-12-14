"""Persistent Chat Config (AES-256-GCM Vault), Multi-Session History, DPO Collection & Per-Tenant Agent Memory."""

from __future__ import annotations

import datetime
import hashlib
import json
import os
import re
import time
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


class AgentSessionStoreMixin:
    """Mixin supplying persistent chat sessions, encrypted API provider config, DPO pairs, and tenant memory."""

    @staticmethod
    def _owner_file_key(owner_key: str) -> str:
        clean = (owner_key or "default").strip() or "default"
        return hashlib.sha256(clean.encode("utf-8")).hexdigest()[:24]

    @staticmethod
    def _mask_secret(secret: str) -> str:
        s = (secret or "").strip()
        if not s:
            return ""
        if len(s) <= 8:
            return "****"
        return f"{s[:4]}...{s[-4:]}"

    def _chat_config_file(self, owner_key: str = "default") -> Path:
        return self._chat_configs_dir / f"{self._owner_file_key(owner_key)}.json"

    def _chat_sessions_file(self, owner_key: str = "default") -> Path:
        return self._chat_sessions_dir / f"{self._owner_file_key(owner_key)}.json"

    def _load_sessions_map(self, owner_key: str = "default") -> Dict[str, Dict[str, Any]]:
        fp = self._chat_sessions_file(owner_key)
        if not fp.exists():
            return {}
        try:
            data = json.loads(fp.read_text(encoding="utf-8"))
            return data if isinstance(data, dict) else {}
        except Exception:
            return {}

    def _save_sessions_map(self, owner_key: str, sessions: Dict[str, Dict[str, Any]]) -> None:
        fp = self._chat_sessions_file(owner_key)
        fp.parent.mkdir(parents=True, exist_ok=True)
        tmp = fp.with_suffix(".tmp")
        tmp.write_text(json.dumps(sessions, ensure_ascii=False, indent=2), encoding="utf-8")
        tmp.replace(fp)

    def _get_secret_vault(self) -> Any:
        """Lazily initialize AES-256-GCM SecretVault for encrypting saved chat provider API keys at rest."""
        vault = getattr(self, "_secret_vault", None)
        if vault is None:
            from evonet_studio.core.crypto_vault import SecretVault

            vault = SecretVault(self.config.auth_dir)
            self._secret_vault = vault
        return vault

    def get_chat_config(self, owner_key: str = "default", *, include_secret: bool = False) -> Dict[str, Any]:
        default_cfg: Dict[str, Any] = {
            "backend": "edge",
            "model_path": "micro-core-edge",
            "base_url": "",
            "system_prompt": "",
            "temperature": 0.7,
            "max_tokens": 512,
            "has_api_key": False,
            "api_key_masked": "",
        }
        fp = self._chat_config_file(owner_key)
        if fp.exists():
            try:
                raw = json.loads(fp.read_text(encoding="utf-8"))
                if isinstance(raw, dict):
                    default_cfg["backend"] = str(raw.get("backend") or "edge")
                    default_cfg["model_path"] = str(raw.get("model_path") or "micro-core-edge")
                    default_cfg["base_url"] = str(raw.get("base_url") or "")
                    default_cfg["system_prompt"] = str(raw.get("system_prompt") or "")
                    try:
                        default_cfg["temperature"] = max(0.0, min(2.0, float(raw.get("temperature", 0.7))))
                    except (TypeError, ValueError):
                        default_cfg["temperature"] = 0.7
                    try:
                        default_cfg["max_tokens"] = max(32, min(8192, int(raw.get("max_tokens", 512))))
                    except (TypeError, ValueError):
                        default_cfg["max_tokens"] = 512
                    raw_saved_key = str(raw.get("api_key") or "")
                    saved_key = raw_saved_key
                    if raw_saved_key.startswith("enc:v1:"):
                        aad = f"chat_cfg:{self._owner_file_key(owner_key)}"
                        saved_key = self._get_secret_vault().decrypt_secret(raw_saved_key, aad=aad)
                    default_cfg["has_api_key"] = bool(saved_key)
                    default_cfg["api_key_masked"] = self._mask_secret(saved_key)
                    if include_secret:
                        default_cfg["api_key"] = saved_key
            except Exception:
                pass
        if include_secret and "api_key" not in default_cfg:
            default_cfg["api_key"] = ""
        return default_cfg

    def save_chat_config(self, owner_key: str = "default", updates: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        upd = dict(updates or {})
        with self._session_lock:
            cur = self.get_chat_config(owner_key, include_secret=True)
            if "backend" in upd and upd["backend"] is not None:
                cur["backend"] = str(upd["backend"]).strip().lower() or "edge"
            if "model_path" in upd and upd["model_path"] is not None:
                cur["model_path"] = str(upd["model_path"]).strip() or "micro-core-edge"
            if "base_url" in upd and upd["base_url"] is not None:
                cur["base_url"] = str(upd["base_url"]).strip()
            if "system_prompt" in upd and upd["system_prompt"] is not None:
                cur["system_prompt"] = str(upd["system_prompt"])[:8000]
            if "temperature" in upd and upd["temperature"] is not None:
                try:
                    cur["temperature"] = max(0.0, min(2.0, float(upd["temperature"])))
                except (TypeError, ValueError):
                    pass
            if "max_tokens" in upd and upd["max_tokens"] is not None:
                try:
                    cur["max_tokens"] = max(32, min(8192, int(upd["max_tokens"])))
                except (TypeError, ValueError):
                    pass
            if upd.get("clear_api_key"):
                cur["api_key"] = ""
            elif "api_key" in upd and str(upd.get("api_key") or "").strip():
                cur["api_key"] = str(upd["api_key"]).strip()

            raw_api_key = str(cur.get("api_key") or "").strip()
            enc_api_key = (
                self._get_secret_vault().encrypt_secret(
                    raw_api_key,
                    aad=f"chat_cfg:{self._owner_file_key(owner_key)}",
                )
                if raw_api_key
                else ""
            )
            stored = {
                "backend": cur["backend"],
                "model_path": cur["model_path"],
                "base_url": cur["base_url"],
                "system_prompt": cur["system_prompt"],
                "temperature": cur["temperature"],
                "max_tokens": cur["max_tokens"],
                "api_key": enc_api_key,
                "updated_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
            }
            fp = self._chat_config_file(owner_key)
            fp.parent.mkdir(parents=True, exist_ok=True)
            tmp = fp.with_suffix(".tmp")
            tmp.write_text(json.dumps(stored, ensure_ascii=False, indent=2), encoding="utf-8")
            try:
                os.chmod(tmp, 0o600)
            except OSError:
                pass
            tmp.replace(fp)
        return self.get_chat_config(owner_key, include_secret=False)

    def hydrate_saved_config(self, owner_key: str = "default") -> Dict[str, Any]:
        """Lazily re-activate saved non-Transformers provider config if nothing is loaded yet for `owner_key`."""
        key = (owner_key or "default").strip() or "default"
        cur_info = self.get_loaded_model_info(key)
        if cur_info.get("backend") not in (None, "", "none"):
            return cur_info
        cfg = self.get_chat_config(key, include_secret=True)
        backend = cfg.get("backend", "edge")
        if backend in ("ollama", "vllm", "openai", "gemini"):
            if backend in ("openai", "gemini") and not cfg.get("api_key"):
                return cur_info
            self.load_chat_model(
                model_path=cfg.get("model_path") or "",
                backend=backend,
                api_key=cfg.get("api_key") or "",
                base_url=cfg.get("base_url") or "",
                session_key=key,
                save_config=False,
            )
            return self.get_loaded_model_info(key)
        return cur_info

    def list_chat_sessions(self, owner_key: str = "default") -> List[Dict[str, Any]]:
        with self._session_lock:
            sessions = self._load_sessions_map(owner_key)
            out: List[Dict[str, Any]] = []
            for cid, s in sessions.items():
                msgs = s.get("messages") if isinstance(s.get("messages"), list) else []
                out.append(
                    {
                        "chat_id": cid,
                        "title": str(s.get("title") or "Cuộc trò chuyện mới"),
                        "tenant_id": str(s.get("tenant_id") or ""),
                        "system_prompt": str(s.get("system_prompt") or ""),
                        "message_count": len(msgs),
                        "created_at": str(s.get("created_at") or ""),
                        "updated_at": str(s.get("updated_at") or ""),
                    }
                )
            out.sort(key=lambda r: r.get("updated_at", ""), reverse=True)
            return out

    def create_chat_session(
        self,
        owner_key: str = "default",
        *,
        title: str = "Cuộc trò chuyện mới",
        system_prompt: str = "",
        tenant_id: str = "",
    ) -> Dict[str, Any]:
        now = datetime.datetime.now(datetime.timezone.utc).isoformat()
        chat_id = f"chat_{uuid.uuid4().hex[:12]}"
        rec = {
            "chat_id": chat_id,
            "title": (title or "Cuộc trò chuyện mới").strip()[:120] or "Cuộc trò chuyện mới",
            "tenant_id": (tenant_id or "").strip()[:64],
            "system_prompt": (system_prompt or "")[:8000],
            "messages": [],
            "created_at": now,
            "updated_at": now,
        }
        with self._session_lock:
            sessions = self._load_sessions_map(owner_key)
            sessions[chat_id] = rec
            # Keep bounded to 100 sessions per user
            if len(sessions) > 100:
                oldest_ids = sorted(sessions.keys(), key=lambda k: sessions[k].get("updated_at", ""))[: len(sessions) - 100]
                for oid in oldest_ids:
                    sessions.pop(oid, None)
            self._save_sessions_map(owner_key, sessions)
        return rec

    def get_chat_session(self, owner_key: str = "default", chat_id: str = "") -> Optional[Dict[str, Any]]:
        if not chat_id:
            return None
        with self._session_lock:
            sessions = self._load_sessions_map(owner_key)
            rec = sessions.get(chat_id)
            return dict(rec) if isinstance(rec, dict) else None

    def append_chat_message(
        self,
        owner_key: str,
        chat_id: str,
        role: str,
        content: str,
        *,
        citations: Optional[List[Dict[str, Any]]] = None,
        model: Optional[str] = None,
        tenant_id: Optional[str] = None,
        system_prompt: Optional[str] = None,
    ) -> Dict[str, Any]:
        now = datetime.datetime.now(datetime.timezone.utc).isoformat()
        with self._session_lock:
            sessions = self._load_sessions_map(owner_key)
            rec = sessions.get(chat_id)
            if rec is None:
                rec = {
                    "chat_id": chat_id,
                    "title": "Cuộc trò chuyện mới",
                    "tenant_id": (tenant_id or "").strip()[:64],
                    "system_prompt": (system_prompt or "")[:8000],
                    "messages": [],
                    "created_at": now,
                    "updated_at": now,
                }
                sessions[chat_id] = rec
            msgs = rec.setdefault("messages", [])
            msg_entry: Dict[str, Any] = {
                "role": role,
                "content": str(content),
                "timestamp": now,
            }
            if citations:
                msg_entry["citations"] = citations
            if model:
                msg_entry["model"] = model
            msgs.append(msg_entry)
            if len(msgs) > 200:
                rec["messages"] = msgs[-200:]
            if role == "user" and (not rec.get("title") or rec.get("title") == "Cuộc trò chuyện mới"):
                snippet = " ".join(str(content).strip().split())[:56]
                if snippet:
                    rec["title"] = snippet + ("..." if len(str(content).strip()) > 56 else "")
            if tenant_id is not None:
                rec["tenant_id"] = str(tenant_id).strip()[:64]
            if system_prompt is not None and system_prompt != "":
                rec["system_prompt"] = str(system_prompt)[:8000]
            rec["updated_at"] = now
            self._save_sessions_map(owner_key, sessions)
            return dict(rec)

    def delete_chat_session(self, owner_key: str = "default", chat_id: str = "") -> bool:
        if not chat_id:
            return False
        with self._session_lock:
            sessions = self._load_sessions_map(owner_key)
            if chat_id not in sessions:
                return False
            sessions.pop(chat_id, None)
            self._save_sessions_map(owner_key, sessions)
            return True

    def rate_chat_message(
        self,
        owner_key: str,
        chat_id: str,
        message_index: int,
        rating: str,
        corrected_answer: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Record thumbs-up/thumbs-down feedback (and optional correction) on a Chat Studio message for DPO Flywheel export."""
        r_norm = str(rating or "").strip().lower()
        if r_norm not in ("up", "down", "tot", "xau", "positive", "negative"):
            raise ValueError("rating must be one of: up, down, tot, xau, positive, negative.")
        canonical = "up" if r_norm in ("up", "tot", "positive") else "down"
        with self._session_lock:
            sessions = self._load_sessions_map(owner_key)
            rec = sessions.get(chat_id)
            if not isinstance(rec, dict):
                raise KeyError(f"Chat session '{chat_id}' not found.")
            msgs = rec.get("messages")
            if not isinstance(msgs, list) or message_index < 0 or message_index >= len(msgs):
                raise IndexError(f"Message index {message_index} out of range.")
            target = msgs[message_index]
            if target.get("role") != "assistant":
                raise ValueError("Feedback can only be recorded on assistant messages.")
            target["rating"] = canonical
            if corrected_answer is not None and str(corrected_answer).strip():
                target["corrected_answer"] = str(corrected_answer).strip()
            target["rated_at"] = datetime.datetime.now(datetime.timezone.utc).isoformat()
            rec["updated_at"] = target["rated_at"]
            self._save_sessions_map(owner_key, sessions)
            return {"status": "rated", "chat_id": chat_id, "message_index": message_index, "rating": canonical}

    def collect_chat_dpo_pairs(self, owner_key: Optional[str] = None) -> List[Dict[str, Any]]:
        """Collect rated (prompt, chosen, rejected) DPO preference pairs from persisted Chat Studio sessions."""
        pairs: List[Dict[str, Any]] = []
        with self._session_lock:
            files = (
                [self._chat_sessions_file(owner_key)]
                if owner_key
                else sorted(self._chat_sessions_dir.glob("*.json"))
            )
            for fp in files:
                if not fp.is_file():
                    continue
                try:
                    sessions = json.loads(fp.read_text(encoding="utf-8"))
                except Exception:
                    continue
                if not isinstance(sessions, dict):
                    continue
                for cid, sess in sessions.items():
                    if not isinstance(sess, dict):
                        continue
                    msgs = sess.get("messages")
                    if not isinstance(msgs, list):
                        continue
                    for idx, m in enumerate(msgs):
                        if not isinstance(m, dict) or m.get("role") != "assistant":
                            continue
                        rating = str(m.get("rating") or "")
                        corr = str(m.get("corrected_answer") or "").strip()
                        if rating != "down" or not corr:
                            continue
                        # Find preceding user message as prompt
                        prompt = ""
                        for prev in reversed(msgs[:idx]):
                            if isinstance(prev, dict) and prev.get("role") == "user" and str(prev.get("content") or "").strip():
                                prompt = str(prev["content"]).strip()
                                break
                        rejected = str(m.get("content") or "").strip()
                        if prompt and rejected and corr != rejected:
                            pairs.append(
                                {
                                    "prompt": prompt,
                                    "chosen": corr,
                                    "rejected": rejected,
                                    "source": f"chat_studio:{cid}",
                                }
                            )
        return pairs

    def purge_owner_data(self, owner_key: str) -> Dict[str, int]:
        """Delete persisted chat configs/sessions and evict all in-memory session wrappers for a deleted user."""
        clean = (owner_key or "").strip()
        if not clean:
            return {"files_removed": 0, "sessions_evicted": 0}
        files_removed = 0
        sessions_evicted = 0
        with self._session_lock:
            for fp in (self._chat_sessions_file(clean), self._chat_config_file(clean)):
                if fp.exists():
                    try:
                        fp.unlink()
                        files_removed += 1
                    except OSError:
                        pass
            prefix = f"{clean}:"
            for store in (self._session_wrappers, self._session_model_info, self._session_provider_specs, self._memgpt_sessions):
                for k in [key for key in list(store.keys()) if key == clean or key.startswith(prefix)]:
                    store.pop(k, None)
                    sessions_evicted += 1
        return {"files_removed": files_removed, "sessions_evicted": sessions_evicted}

    def reload_from_disk(self) -> None:
        """Clear in-memory per-session caches after a backup restore so disk chat configs/sessions take effect immediately."""
        with self._session_lock:
            self._session_wrappers.clear()
            self._session_model_info.clear()
            self._session_provider_specs.clear()
            self._memgpt_sessions.clear()

    def _tenant_memory_path(self, tenant_id: str) -> Path:
        clean = re.sub(r"[^A-Za-z0-9_-]+", "", (tenant_id or "").strip())[:64]
        if not clean:
            raise ValueError("Invalid tenant_id for agent memory.")
        p = (self._agent_memory_dir / f"{clean}.jsonl").resolve()
        if self._agent_memory_dir.resolve() not in p.parents:
            raise ValueError("Agent memory path escapes sandbox.")
        return p

    def remember_tenant_fact(
        self,
        tenant_id: str,
        content: str,
        *,
        actor: str = "system",
        tags: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        """Persist a short factual memory entry strictly scoped to `tenant_id`."""
        txt = (content or "").strip()[:1500]
        if not txt:
            raise ValueError("Memory content cannot be empty.")
        rec = {
            "id": f"mem_{uuid.uuid4().hex[:8]}",
            "tenant_id": tenant_id,
            "actor": str(actor or "system")[:80],
            "content": txt,
            "tags": [str(t)[:32] for t in (tags or [])][:8],
            "created_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        }
        mem_file = self._tenant_memory_path(tenant_id)
        with self._session_lock:
            mem_file.parent.mkdir(parents=True, exist_ok=True)
            with open(mem_file, "a", encoding="utf-8") as f:
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        return rec

    def recall_tenant_facts(self, tenant_id: str, query: str = "", top_k: int = 5) -> List[Dict[str, Any]]:
        """Recall the most relevant persisted memory facts for `tenant_id` without leaking across tenants."""
        mem_file = self._tenant_memory_path(tenant_id)
        if not mem_file.is_file():
            return []
        entries: List[Dict[str, Any]] = []
        with self._session_lock:
            try:
                for line in mem_file.read_text(encoding="utf-8").splitlines():
                    s = line.strip()
                    if not s:
                        continue
                    try:
                        obj = json.loads(s)
                        if isinstance(obj, dict) and obj.get("content"):
                            entries.append(obj)
                    except json.JSONDecodeError:
                        continue
            except OSError:
                return []
        if not entries:
            return []
        q_tokens = {w.strip(".,:;!?()[]{}\"'") for w in (query or "").lower().split() if len(w.strip(".,:;!?()[]{}\"'")) >= 2}
        scored: List[Tuple[float, int, Dict[str, Any]]] = []
        for idx, item in enumerate(entries):
            c_low = str(item.get("content") or "").lower()
            if q_tokens:
                hits = sum(1 for tok in q_tokens if tok in c_low)
                score = hits / max(1, len(q_tokens))
            else:
                score = 0.0
            scored.append((score, idx, item))
        scored.sort(key=lambda x: (x[0], x[1]), reverse=True)
        return [item for _s, _i, item in scored[: max(1, min(int(top_k), 20))]]

    def clear_tenant_memory(self, tenant_id: str) -> bool:
        """Delete persisted agent memory for a tenant (used on tenant deletion cascade)."""
        try:
            mem_file = self._tenant_memory_path(tenant_id)
        except ValueError:
            return False
        with self._session_lock:
            if mem_file.is_file():
                try:
                    mem_file.unlink()
                    return True
                except OSError:
                    return False
        return False
