"""CPU-Native ONNX Runtime Neural Dense Embedding Engine for EvoNet-Studio RAG.

Provides real multilingual/Vietnamese semantic dense embeddings on plain CPU
using `onnxruntime` + HuggingFace `tokenizers` (~120 MB total, ZERO PyTorch/GPU),
supporting both 1-click HuggingFace INT8 model provisioning and 100% Air-Gapped
local bundle drop-in inside `data/models/embeddings/`.
"""

from __future__ import annotations

import importlib.util
import json
import os
import shutil
import threading
from collections import OrderedDict
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple, Union

import numpy as np

# Curated, verified public HuggingFace ONNX INT8 multilingual/Vietnamese embedding models.
ONNX_EMBEDDING_CATALOG: Dict[str, Dict[str, Any]] = {
    "multilingual-e5-small-int8": {
        "id": "multilingual-e5-small-int8",
        "name": "Multilingual E5-Small (INT8 CPU • Khuyến nghị VN)",
        "repo_id": "Xenova/multilingual-e5-small",
        "onnx_file": "onnx/model_int8.onnx",
        "tokenizer_file": "tokenizer.json",
        "config_file": "config.json",
        "dim": 384,
        "max_length": 512,
        "pooling": "mean",
        "query_prefix": "query: ",
        "passage_prefix": "passage: ",
        "quantization": "int8",
        "size_mb": 129,
        "recommended": True,
        "description": "Chuẩn E5 đa ngôn ngữ/Tiếng Việt 384 chiều lượng tử INT8 (~129MB), tốc độ cao trên CPU, hiểu đồng nghĩa ngữ nghĩa sâu.",
    },
    "minilm-l12-v2-int8": {
        "id": "minilm-l12-v2-int8",
        "name": "Multilingual MiniLM-L12-v2 (INT8 CPU • Nhẹ & Nhanh)",
        "repo_id": "Xenova/paraphrase-multilingual-MiniLM-L12-v2",
        "onnx_file": "onnx/model_int8.onnx",
        "tokenizer_file": "tokenizer.json",
        "config_file": "config.json",
        "dim": 384,
        "max_length": 256,
        "pooling": "mean",
        "query_prefix": "",
        "passage_prefix": "",
        "quantization": "int8",
        "size_mb": 129,
        "recommended": False,
        "description": "Paraphrase Multilingual MiniLM 384 chiều lượng tử INT8 (~129MB), không cần prefix, phù hợp đối chiếu câu ngắn & FAQ.",
    },
    "bge-m3-int8": {
        "id": "bge-m3-int8",
        "name": "BAAI BGE-M3 (INT8 CPU • Doanh nghiệp Chính xác cao)",
        "repo_id": "Xenova/bge-m3",
        "onnx_file": "onnx/model_int8.onnx",
        "tokenizer_file": "tokenizer.json",
        "config_file": "config.json",
        "dim": 1024,
        "max_length": 512,
        "pooling": "cls",
        "query_prefix": "",
        "passage_prefix": "",
        "quantization": "int8",
        "size_mb": 558,
        "recommended": False,
        "description": "BGE-M3 1024 chiều lượng tử INT8 (~558MB), độ chính xác ngữ nghĩa tiếng Việt & văn bản dài hàng đầu cho kho tri thức lớn.",
    },
}

DEFAULT_ONNX_EMBEDDING_PRESET = "multilingual-e5-small-int8"
_ONNX_FILE_PRIORITY = (
    "model_int8.onnx",
    "model_quantized.onnx",
    "model_uint8.onnx",
    "model.onnx",
)


def check_onnx_runtime_support() -> Dict[str, Any]:
    """Check whether lightweight CPU ONNX embedding dependencies are installed (no eager import)."""
    has_ort = importlib.util.find_spec("onnxruntime") is not None
    has_tok = importlib.util.find_spec("tokenizers") is not None
    missing: List[str] = []
    if not has_ort:
        missing.append("onnxruntime")
    if not has_tok:
        missing.append("tokenizers")
    return {
        "available": has_ort and has_tok,
        "onnxruntime": has_ort,
        "tokenizers": has_tok,
        "missing": missing,
        "install_cmd": "pip install onnxruntime tokenizers",
    }


def _find_onnx_file_in_dir(bundle_dir: Path) -> Optional[Path]:
    """Locate the preferred `.onnx` model file inside a bundle directory (root or `onnx/` subfolder)."""
    for subdir in (bundle_dir, bundle_dir / "onnx"):
        if not subdir.is_dir():
            continue
        for fname in _ONNX_FILE_PRIORITY:
            cand = subdir / fname
            if cand.is_file():
                return cand
        any_onnx = sorted(subdir.glob("*.onnx"))
        if any_onnx:
            return any_onnx[0]
    return None


def _read_bundle_manifest(bundle_dir: Path) -> Dict[str, Any]:
    """Read optional `evonet_embed.json` and `config.json` from a local ONNX embedding bundle."""
    meta: Dict[str, Any] = {}
    manifest_file = bundle_dir / "evonet_embed.json"
    if manifest_file.is_file():
        try:
            loaded = json.loads(manifest_file.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                meta.update(loaded)
        except Exception:
            pass
    cfg_file = bundle_dir / "config.json"
    if cfg_file.is_file():
        try:
            cfg = json.loads(cfg_file.read_text(encoding="utf-8"))
            if isinstance(cfg, dict):
                if "hidden_size" in cfg and "dim" not in meta:
                    meta["dim"] = int(cfg["hidden_size"])
                if "max_position_embeddings" in cfg and "max_length" not in meta:
                    meta["max_length"] = min(512, int(cfg["max_position_embeddings"]))
                model_type = str(cfg.get("model_type") or "").lower()
                if model_type:
                    meta.setdefault("model_type", model_type)
        except Exception:
            pass
    # Infer defaults from catalog if folder name matches a known preset
    preset = ONNX_EMBEDDING_CATALOG.get(bundle_dir.name)
    if preset:
        for k in ("id", "name", "repo_id", "dim", "max_length", "pooling", "query_prefix", "passage_prefix", "quantization"):
            meta.setdefault(k, preset[k])
    meta.setdefault("id", bundle_dir.name)
    meta.setdefault("pooling", "cls" if "bge" in bundle_dir.name.lower() else "mean")
    if "e5" in bundle_dir.name.lower():
        meta.setdefault("query_prefix", "query: ")
        meta.setdefault("passage_prefix", "passage: ")
    else:
        meta.setdefault("query_prefix", "")
        meta.setdefault("passage_prefix", "")
    meta.setdefault("max_length", 512)
    meta.setdefault("quantization", "int8" if "int8" in bundle_dir.name.lower() else "onnx")
    return meta


def discover_local_onnx_bundles(embeddings_dir: Path) -> List[Dict[str, Any]]:
    """Scan `data/models/embeddings/` for air-gapped or downloaded ONNX embedding bundles."""
    bundles: List[Dict[str, Any]] = []
    if not embeddings_dir.is_dir():
        return bundles
    for child in sorted(embeddings_dir.iterdir()):
        if not child.is_dir():
            continue
        onnx_path = _find_onnx_file_in_dir(child)
        tok_path = child / "tokenizer.json"
        if onnx_path is None or not tok_path.is_file():
            continue
        meta = _read_bundle_manifest(child)
        size_bytes = onnx_path.stat().st_size + tok_path.stat().st_size
        bundles.append(
            {
                "id": str(meta.get("id") or child.name),
                "name": str(meta.get("name") or child.name),
                "bundle_dir": str(child.resolve()),
                "onnx_path": str(onnx_path.resolve()),
                "tokenizer_path": str(tok_path.resolve()),
                "dim": int(meta.get("dim") or 384),
                "max_length": int(meta.get("max_length") or 512),
                "pooling": str(meta.get("pooling") or "mean"),
                "query_prefix": str(meta.get("query_prefix") or ""),
                "passage_prefix": str(meta.get("passage_prefix") or ""),
                "quantization": str(meta.get("quantization") or "onnx"),
                "size_mb": round(size_bytes / (1024 * 1024), 1),
            }
        )
    return bundles


class ONNXDenseEmbedder:
    """Thread-safe CPU ONNX Runtime neural dense embedder compatible with `RAGPipeline` & `RagService`."""

    def __init__(
        self,
        onnx_path: Union[str, Path],
        tokenizer_path: Optional[Union[str, Path]] = None,
        *,
        model_id: str = "",
        pooling: str = "mean",
        max_length: int = 512,
        query_prefix: str = "",
        passage_prefix: str = "",
        quantization: str = "int8",
        num_threads: Optional[int] = None,
        batch_size: int = 16,
        max_cache: int = 2048,
    ) -> None:
        self.onnx_path = Path(onnx_path).resolve()
        if not self.onnx_path.is_file():
            raise FileNotFoundError(f"ONNX model file not found: {self.onnx_path}")

        if tokenizer_path is not None:
            self.tokenizer_path = Path(tokenizer_path).resolve()
        else:
            cand = self.onnx_path.parent / "tokenizer.json"
            if not cand.is_file():
                cand = self.onnx_path.parent.parent / "tokenizer.json"
            self.tokenizer_path = cand.resolve()
        if not self.tokenizer_path.is_file():
            raise FileNotFoundError(
                f"Missing HuggingFace tokenizer.json next to ONNX model: {self.tokenizer_path}"
            )

        self.model_id = (model_id or self.onnx_path.parent.name or self.onnx_path.stem).strip()
        self.ten_model = f"onnx:{self.model_id}"
        self.pooling = str(pooling or "mean").lower()
        if self.pooling not in ("mean", "cls", "auto"):
            self.pooling = "mean"
        self.max_length = max(16, min(int(max_length), 2048))
        self.query_prefix = str(query_prefix or "")
        self.passage_prefix = str(passage_prefix or "")
        self.quantization = str(quantization or "onnx")
        self.batch_size = max(1, int(batch_size))
        self._max_cache = max(64, int(max_cache))
        self._che_do = "onnx_runtime_cpu"
        self._lock = threading.RLock()
        self._cache: OrderedDict[Tuple[str, str], np.ndarray] = OrderedDict()

        import onnxruntime as ort  # type: ignore
        from tokenizers import Tokenizer  # type: ignore

        self._tokenizer = Tokenizer.from_file(str(self.tokenizer_path))
        self._tokenizer.enable_truncation(max_length=self.max_length)
        pad_id = self._tokenizer.token_to_id("[PAD]")
        if pad_id is None:
            pad_id = self._tokenizer.token_to_id("<pad>")
        if pad_id is None:
            pad_id = 0
        self._tokenizer.enable_padding(pad_id=int(pad_id))

        sess_opts = ort.SessionOptions()
        eff_threads = int(num_threads) if num_threads is not None else min(4, max(1, os.cpu_count() or 2))
        sess_opts.intra_op_num_threads = max(1, eff_threads)
        sess_opts.inter_op_num_threads = 1
        sess_opts.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL

        self._session = ort.InferenceSession(
            str(self.onnx_path),
            sess_options=sess_opts,
            providers=["CPUExecutionProvider"],
        )
        self._input_specs: List[Tuple[str, str]] = [
            (inp.name, str(inp.type or "tensor(int64)")) for inp in self._session.get_inputs()
        ]
        self._output_names: List[str] = [out.name for out in self._session.get_outputs()]
        self.kich_thuoc = self._infer_dimension()

    def _infer_dimension(self) -> int:
        outputs = self._session.get_outputs()
        if outputs and outputs[0].shape:
            last_dim = outputs[0].shape[-1]
            if isinstance(last_dim, int) and last_dim > 0:
                return int(last_dim)
        probe = self._run_batch(["probe"])
        return int(probe.shape[1])

    @property
    def fingerprint(self) -> str:
        return f"onnx:{self.model_id}:{self.kich_thuoc}"

    def _format_text(self, text: str, mode: str) -> str:
        clean = str(text or "").strip()
        prefix = self.passage_prefix if mode == "passage" else self.query_prefix
        if prefix and not clean.lower().startswith(prefix.lower()):
            return f"{prefix}{clean}"
        return clean

    def _run_batch(self, formatted_texts: Sequence[str]) -> np.ndarray:
        encs = self._tokenizer.encode_batch(list(formatted_texts))
        input_ids = np.asarray([e.ids for e in encs], dtype=np.int64)
        attention_mask = np.asarray([e.attention_mask for e in encs], dtype=np.int64)
        token_type_ids = np.asarray([e.type_ids for e in encs], dtype=np.int64)

        feeds: Dict[str, np.ndarray] = {}
        for name, ort_type in self._input_specs:
            np_dtype = np.int32 if "int32" in ort_type else np.int64
            low = name.lower()
            if "attention" in low or "mask" in low:
                feeds[name] = attention_mask.astype(np_dtype, copy=False)
            elif "token_type" in low or "segment" in low:
                feeds[name] = token_type_ids.astype(np_dtype, copy=False)
            elif "position" in low:
                seq_len = input_ids.shape[1]
                pos = np.broadcast_to(np.arange(seq_len, dtype=np_dtype), input_ids.shape).copy()
                feeds[name] = pos
            else:
                feeds[name] = input_ids.astype(np_dtype, copy=False)

        raw_outputs = self._session.run(None, feeds)
        # Prefer explicit sentence_embedding (2D) output when present; else use last_hidden_state (3D)
        chosen: Optional[np.ndarray] = None
        for out_name, arr in zip(self._output_names, raw_outputs):
            if "sentence_embedding" in out_name.lower() or "pooled" in out_name.lower():
                chosen = np.asarray(arr, dtype=np.float32)
                break
        if chosen is None:
            chosen = np.asarray(raw_outputs[0], dtype=np.float32)

        if chosen.ndim == 3:
            if self.pooling == "cls":
                pooled = chosen[:, 0, :]
            else:
                mask = attention_mask.astype(np.float32)[..., None]
                summed = np.sum(chosen * mask, axis=1)
                denom = np.maximum(np.sum(mask, axis=1), 1e-9)
                pooled = summed / denom
        elif chosen.ndim == 2:
            pooled = chosen
        else:
            pooled = chosen.reshape(len(formatted_texts), -1)

        norms = np.maximum(np.linalg.norm(pooled, axis=1, keepdims=True), 1e-10)
        return (pooled / norms).astype(np.float32, copy=False)

    def embed_batch(self, texts: Sequence[str], *, mode: str = "query") -> np.ndarray:
        """Embed a sequence of strings into L2-normalized float32 vectors `(N, dim)`."""
        if not texts:
            return np.zeros((0, self.kich_thuoc), dtype=np.float32)

        out = np.empty((len(texts), self.kich_thuoc), dtype=np.float32)
        missing_indices: List[int] = []
        missing_formatted: List[str] = []

        with self._lock:
            for i, raw in enumerate(texts):
                key = (mode, str(raw or ""))
                cached = self._cache.get(key)
                if cached is not None:
                    self._cache.move_to_end(key)
                    out[i] = cached
                else:
                    missing_indices.append(i)
                    missing_formatted.append(self._format_text(key[1], mode))

            if missing_indices:
                for start in range(0, len(missing_indices), self.batch_size):
                    sub_idx = missing_indices[start : start + self.batch_size]
                    sub_txt = missing_formatted[start : start + self.batch_size]
                    vecs = self._run_batch(sub_txt)
                    for pos, vec in zip(sub_idx, vecs):
                        out[pos] = vec
                        cache_key = (mode, str(texts[pos] or ""))
                        self._cache[cache_key] = vec.copy()
                        if len(self._cache) > self._max_cache:
                            self._cache.popitem(last=False)

        return out

    def embed_passages(self, texts: Sequence[str]) -> np.ndarray:
        return self.embed_batch(texts, mode="passage")

    def embed_queries(self, texts: Sequence[str]) -> np.ndarray:
        return self.embed_batch(texts, mode="query")

    def nhung(self, van_ban: Union[str, Sequence[str]], *, mode: str = "query") -> np.ndarray:
        if isinstance(van_ban, str):
            return self.embed_batch([van_ban], mode=mode)[0]
        return self.embed_batch(list(van_ban), mode=mode)

    def embed(self, text: str) -> np.ndarray:
        return self.nhung(text, mode="query")

    def __call__(self, van_ban: Union[str, Sequence[str]]) -> np.ndarray:
        return self.nhung(van_ban, mode="query")

    def status_dict(self) -> Dict[str, Any]:
        return {
            "mode": "dense",
            "provider": "onnxruntime_cpu",
            "backend": self.ten_model,
            "model_id": self.model_id,
            "dim": self.kich_thuoc,
            "pooling": self.pooling,
            "quantization": self.quantization,
            "query_prefix": self.query_prefix,
            "passage_prefix": self.passage_prefix,
            "onnx_path": str(self.onnx_path),
            "fingerprint": self.fingerprint,
            "warning": None,
        }

    def close(self) -> None:
        with self._lock:
            self._cache.clear()
            self._session = None


def load_onnx_embedder_from_dir(bundle_dir: Path, *, model_id: Optional[str] = None) -> ONNXDenseEmbedder:
    """Instantiate an `ONNXDenseEmbedder` from a local directory containing `.onnx` + `tokenizer.json`."""
    resolved = Path(bundle_dir).resolve()
    onnx_path = resolved if resolved.is_file() and resolved.suffix.lower() == ".onnx" else _find_onnx_file_in_dir(resolved)
    if onnx_path is None:
        raise FileNotFoundError(f"No .onnx model file found in '{resolved}'.")
    base_dir = onnx_path.parent.parent if onnx_path.parent.name == "onnx" else onnx_path.parent
    tok_path = base_dir / "tokenizer.json"
    if not tok_path.is_file():
        tok_path = onnx_path.parent / "tokenizer.json"
    meta = _read_bundle_manifest(base_dir)
    return ONNXDenseEmbedder(
        onnx_path=onnx_path,
        tokenizer_path=tok_path,
        model_id=model_id or str(meta.get("id") or base_dir.name),
        pooling=str(meta.get("pooling") or "mean"),
        max_length=int(meta.get("max_length") or 512),
        query_prefix=str(meta.get("query_prefix") or ""),
        passage_prefix=str(meta.get("passage_prefix") or ""),
        quantization=str(meta.get("quantization") or "onnx"),
    )


def _read_active_bundle_config(embeddings_dir: Path) -> Optional[Dict[str, Any]]:
    active_file = embeddings_dir / "active.json"
    if not active_file.is_file():
        return None
    try:
        data = json.loads(active_file.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else None
    except Exception:
        return None


def write_active_bundle_config(embeddings_dir: Path, *, model_id: str, bundle_dir: Path) -> None:
    embeddings_dir.mkdir(parents=True, exist_ok=True)
    active_file = embeddings_dir / "active.json"
    tmp = active_file.with_suffix(".tmp")
    tmp.write_text(
        json.dumps(
            {"model_id": str(model_id), "bundle_dir": str(Path(bundle_dir).resolve())},
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    os.replace(tmp, active_file)


def resolve_active_onnx_embedder(
    embeddings_dir: Path,
    *,
    explicit_target: Optional[str] = None,
) -> Optional[ONNXDenseEmbedder]:
    """Auto-discover and load an ONNX CPU dense embedder from env, active.json, or local air-gapped folder."""
    if not check_onnx_runtime_support()["available"]:
        return None

    env_val = str(os.environ.get("EVONET_ONNX_EMBED_MODEL", "") or "").strip()
    if env_val.lower() in ("off", "none", "disabled", "false", "0"):
        return None

    candidates: List[Tuple[Path, Optional[str]]] = []
    for target in (explicit_target, env_val):
        t = str(target or "").strip()
        if not t:
            continue
        p = Path(t)
        if p.exists():
            candidates.append((p, None))
        elif (embeddings_dir / t).exists():
            candidates.append((embeddings_dir / t, t))

    active_cfg = _read_active_bundle_config(embeddings_dir)
    if active_cfg:
        bdir = active_cfg.get("bundle_dir")
        mid = str(active_cfg.get("model_id") or "")
        if bdir and Path(str(bdir)).exists():
            candidates.append((Path(str(bdir)), mid or None))
        elif mid and (embeddings_dir / mid).exists():
            candidates.append((embeddings_dir / mid, mid))

    # Air-gapped auto-discovery: pick any valid local bundle placed inside data/models/embeddings/
    for bundle in discover_local_onnx_bundles(embeddings_dir):
        candidates.append((Path(bundle["bundle_dir"]), bundle["id"]))

    seen: set[str] = set()
    for cand_path, mid in candidates:
        key = str(cand_path.resolve())
        if key in seen:
            continue
        seen.add(key)
        try:
            return load_onnx_embedder_from_dir(cand_path, model_id=mid)
        except Exception:
            continue
    return None


def download_onnx_embedding_model(
    preset_id: str,
    embeddings_dir: Path,
    *,
    offline_mode: bool = False,
    hf_token: str = "",
) -> Dict[str, Any]:
    """Download a curated INT8 ONNX embedding bundle from HuggingFace into `data/models/embeddings/<preset_id>`."""
    pid = str(preset_id or DEFAULT_ONNX_EMBEDDING_PRESET).strip()
    if pid not in ONNX_EMBEDDING_CATALOG:
        raise ValueError(
            f"Unknown ONNX embedding preset '{pid}'. Valid presets: {', '.join(ONNX_EMBEDDING_CATALOG.keys())}"
        )

    rt = check_onnx_runtime_support()
    if not rt["available"]:
        raise RuntimeError(
            f"Missing CPU ONNX runtime dependencies ({', '.join(rt['missing'])}). "
            f"Install with: {rt['install_cmd']}"
        )

    spec = ONNX_EMBEDDING_CATALOG[pid]
    target_dir = (embeddings_dir / pid).resolve()
    existing_onnx = _find_onnx_file_in_dir(target_dir)
    existing_tok = target_dir / "tokenizer.json"

    if existing_onnx is not None and existing_tok.is_file():
        write_active_bundle_config(embeddings_dir, model_id=pid, bundle_dir=target_dir)
        return {
            "status": "cached",
            "preset_id": pid,
            "bundle_dir": str(target_dir),
            "onnx_path": str(existing_onnx.resolve()),
            "tokenizer_path": str(existing_tok.resolve()),
        }

    if offline_mode:
        raise RuntimeError(
            f"Offline/Air-Gapped mode is active and bundle '{pid}' is not present locally. "
            f"Copy `model_int8.onnx` and `tokenizer.json` into '{target_dir}' manually, then activate."
        )

    from huggingface_hub import hf_hub_download

    target_dir.mkdir(parents=True, exist_ok=True)
    token_arg = hf_token.strip() or None
    repo_id = spec["repo_id"]

    dl_onnx = Path(hf_hub_download(repo_id=repo_id, filename=spec["onnx_file"], token=token_arg))
    dl_tok = Path(hf_hub_download(repo_id=repo_id, filename=spec["tokenizer_file"], token=token_arg))
    dl_cfg: Optional[Path] = None
    try:
        dl_cfg = Path(hf_hub_download(repo_id=repo_id, filename=spec["config_file"], token=token_arg))
    except Exception:
        dl_cfg = None

    dest_onnx = target_dir / Path(spec["onnx_file"]).name
    dest_tok = target_dir / "tokenizer.json"
    shutil.copy2(dl_onnx, dest_onnx)
    shutil.copy2(dl_tok, dest_tok)
    if dl_cfg is not None and dl_cfg.is_file():
        shutil.copy2(dl_cfg, target_dir / "config.json")

    manifest = {
        "id": pid,
        "name": spec["name"],
        "repo_id": repo_id,
        "onnx_file": dest_onnx.name,
        "dim": spec["dim"],
        "max_length": spec["max_length"],
        "pooling": spec["pooling"],
        "query_prefix": spec["query_prefix"],
        "passage_prefix": spec["passage_prefix"],
        "quantization": spec["quantization"],
    }
    (target_dir / "evonet_embed.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    write_active_bundle_config(embeddings_dir, model_id=pid, bundle_dir=target_dir)

    return {
        "status": "downloaded",
        "preset_id": pid,
        "bundle_dir": str(target_dir),
        "onnx_path": str(dest_onnx.resolve()),
        "tokenizer_path": str(dest_tok.resolve()),
    }


class HttpRemoteDenseEmbedder:
    """Real neural dense embedder backed by Ollama (`/api/embed`, e.g. `bge-m3`) or OpenAI-compatible `/v1/embeddings`."""

    def __init__(
        self,
        *,
        provider: str = "ollama",
        model_id: str = "bge-m3",
        base_url: str = "",
        api_key: str = "",
        dim: int = 1024,
        timeout: float = 30.0,
        http_post: Optional[Any] = None,
    ) -> None:
        self.provider = str(provider or "ollama").strip().lower()
        if self.provider not in ("ollama", "openai"):
            raise ValueError(f"Unsupported HTTP embedding provider '{provider}' (use 'ollama' or 'openai').")
        self.model_id = str(model_id or ("bge-m3" if self.provider == "ollama" else "text-embedding-3-small")).strip()
        default_url = "http://127.0.0.1:11434" if self.provider == "ollama" else "https://api.openai.com"
        self.base_url = str(base_url or default_url).strip().rstrip("/")
        self.api_key = str(api_key or "").strip()
        self._dim = max(8, int(dim))
        self.timeout = max(2.0, float(timeout))
        self._http_post = http_post
        self.ten_model = f"{self.provider}:{self.model_id}"
        self._che_do = f"http_{self.provider}"
        self._lock = threading.RLock()
        self._cache: "OrderedDict[Tuple[str, str], np.ndarray]" = OrderedDict()

    @property
    def kich_thuoc(self) -> int:
        return self._dim

    @property
    def fingerprint(self) -> str:
        return f"http:{self.provider}:{self.model_id}:{self._dim}"

    def _call_api(self, batch: List[str]) -> np.ndarray:
        headers: Dict[str, str] = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"

        if self.provider == "ollama":
            url = f"{self.base_url}/api/embed"
            payload: Dict[str, Any] = {"model": self.model_id, "input": batch}
        else:
            url = f"{self.base_url}/v1/embeddings"
            payload = {"model": self.model_id, "input": batch}

        if self._http_post is not None:
            resp = self._http_post(url, json=payload, headers=headers, timeout=self.timeout)
        else:
            import httpx

            resp = httpx.post(url, json=payload, headers=headers, timeout=self.timeout)

        status = int(getattr(resp, "status_code", 500))
        if status >= 400:
            body_preview = str(getattr(resp, "text", ""))[:200]
            raise RuntimeError(f"Remote embedding {self.provider} HTTP {status}: {body_preview}")

        data = resp.json()
        raw_vecs: List[List[float]] = []
        if self.provider == "ollama":
            embs = data.get("embeddings")
            if isinstance(embs, list) and embs:
                raw_vecs = [[float(x) for x in row] for row in embs]
            elif isinstance(data.get("embedding"), list):
                raw_vecs = [[float(x) for x in data["embedding"]]]
        else:
            items = sorted(data.get("data") or [], key=lambda r: int(r.get("index", 0)))
            raw_vecs = [[float(x) for x in (item.get("embedding") or [])] for item in items]

        if len(raw_vecs) != len(batch) or not raw_vecs[0]:
            raise RuntimeError(f"Remote embedding {self.provider} returned unexpected vector count/shape.")

        mat = np.asarray(raw_vecs, dtype=np.float32)
        self._dim = int(mat.shape[1])
        norms = np.linalg.norm(mat, axis=1, keepdims=True)
        norms = np.where(norms > 1e-12, norms, 1.0)
        return (mat / norms).astype(np.float32)

    def embed_batch(self, texts: Sequence[str], *, mode: str = "query") -> np.ndarray:
        if not texts:
            return np.zeros((0, self._dim), dtype=np.float32)
        clean = [str(t or "") for t in texts]
        with self._lock:
            missing_idx: List[int] = []
            missing_txt: List[str] = []
            cached: Dict[int, np.ndarray] = {}
            for i, txt in enumerate(clean):
                vec = self._cache.get((mode, txt))
                if vec is not None:
                    cached[i] = vec
                else:
                    missing_idx.append(i)
                    missing_txt.append(txt)
            if missing_txt:
                fetched = self._call_api(missing_txt)
                for pos, vec in zip(missing_idx, fetched):
                    cached[pos] = vec
                    self._cache[(mode, clean[pos])] = vec.copy()
                    if len(self._cache) > 2048:
                        self._cache.popitem(last=False)
            return np.stack([cached[i] for i in range(len(clean))], axis=0).astype(np.float32)

    def embed_passages(self, texts: Sequence[str]) -> np.ndarray:
        return self.embed_batch(texts, mode="passage")

    def embed_queries(self, texts: Sequence[str]) -> np.ndarray:
        return self.embed_batch(texts, mode="query")

    def nhung(self, van_ban: Union[str, Sequence[str]], *, mode: str = "query") -> np.ndarray:
        if isinstance(van_ban, str):
            return self.embed_batch([van_ban], mode=mode)[0]
        return self.embed_batch(list(van_ban), mode=mode)

    def embed(self, text: str) -> np.ndarray:
        return self.nhung(text, mode="query")

    def __call__(self, van_ban: Union[str, Sequence[str]]) -> np.ndarray:
        return self.nhung(van_ban, mode="query")

    def status_dict(self) -> Dict[str, Any]:
        return {
            "mode": "dense",
            "provider": f"http_{self.provider}",
            "backend": self.ten_model,
            "model_id": self.model_id,
            "base_url": self.base_url,
            "dim": self.kich_thuoc,
            "fingerprint": self.fingerprint,
            "warning": None,
        }

    def close(self) -> None:
        with self._lock:
            self._cache.clear()


def resolve_http_remote_embedder(env: Optional[Dict[str, str]] = None) -> Optional[HttpRemoteDenseEmbedder]:
    """Build a real Ollama/OpenAI HTTP dense embedder when `EVONET_EMBEDDING_PROVIDER` is configured."""
    e = env if env is not None else os.environ
    provider = str(e.get("EVONET_EMBEDDING_PROVIDER", "")).strip().lower()
    if provider not in ("ollama", "openai"):
        return None
    model_id = str(e.get("EVONET_EMBEDDING_MODEL", "")).strip() or (
        "bge-m3" if provider == "ollama" else "text-embedding-3-small"
    )
    base_url = str(e.get("EVONET_EMBEDDING_URL", "")).strip()
    api_key = str(e.get("EVONET_EMBEDDING_API_KEY", "")).strip()
    dim_raw = str(e.get("EVONET_EMBEDDING_DIM", "")).strip()
    default_dim = 1024 if "bge-m3" in model_id.lower() else (768 if "nomic" in model_id.lower() else 1536)
    dim = int(dim_raw) if dim_raw.isdigit() else default_dim
    return HttpRemoteDenseEmbedder(
        provider=provider,
        model_id=model_id,
        base_url=base_url,
        api_key=api_key,
        dim=dim,
    )


def get_vaidb_meta(store: Any, key: str) -> Optional[str]:
    """Read a metadata key from `.vaidb` `vai_meta` table."""
    try:
        with store._lock:
            row = store._conn.execute("SELECT gia_tri FROM vai_meta WHERE khoa = ?", (key,)).fetchone()
            return str(row["gia_tri"]) if row is not None else None
    except Exception:
        return None


def set_vaidb_meta(store: Any, key: str, value: str) -> None:
    """Upsert a metadata key into `.vaidb` `vai_meta` table."""
    try:
        with store._lock:
            store._conn.execute(
                "INSERT OR REPLACE INTO vai_meta(khoa, gia_tri) VALUES (?, ?)",
                (key, str(value)),
            )
            store._conn.commit()
    except Exception:
        pass


def active_embedding_fingerprint(onnx_embedder: Optional[Any], rag_pipeline: Any) -> str:
    """Compute a deterministic fingerprint identifying the active dense/hash embedding model & dimension."""
    if onnx_embedder is not None:
        return onnx_embedder.fingerprint
    embedder = getattr(rag_pipeline, "ham_embed", None) or getattr(rag_pipeline, "bo_nhung", None)
    if embedder is not None:
        mode_attr = str(getattr(embedder, "_che_do", "") or "").lower()
        dim = int(getattr(embedder, "kich_thuoc", 0) or 0)
        if mode_attr == "sentence_transformers":
            model_name = str(getattr(embedder, "ten_model", "sentence_transformers"))
            return f"st:{model_name}:{dim}"
        if mode_attr:
            return f"{mode_attr}:{dim or 384}"
    return "hash_fallback:384"


def embed_texts_np(
    texts: Sequence[str],
    *,
    onnx_embedder: Optional[Any],
    rag_pipeline: Any,
    tokenize_fn: Any,
    mode: str = "query",
) -> np.ndarray:
    """Embed texts into a contiguous `(N, dim)` float32 numpy array using active embedder (ONNX / ST / hash)."""
    import hashlib

    items = [str(t or "") for t in texts]
    if not items:
        dim = int(getattr(rag_pipeline.csdl_vector, "kich_thuoc", 384) or 384)
        return np.zeros((0, dim), dtype=np.float32)

    if onnx_embedder is not None:
        if mode == "passage":
            return onnx_embedder.embed_passages(items)
        return onnx_embedder.embed_queries(items)

    embedder = getattr(rag_pipeline, "ham_embed", None) or getattr(rag_pipeline, "bo_nhung", None)
    if embedder is not None:
        nhung_fn = getattr(embedder, "nhung", None)
        if callable(nhung_fn):
            try:
                arr = nhung_fn(items)
                out = np.asarray(arr, dtype=np.float32)
                if out.ndim == 1:
                    out = out.reshape(1, -1)
                if out.shape[0] == len(items):
                    return out
            except Exception:
                pass
        rows: List[np.ndarray] = []
        for txt in items:
            vec = None
            for meth in ("nhung", "nhung_van_ban", "embed"):
                fn = getattr(embedder, meth, None)
                if callable(fn):
                    try:
                        vec = np.asarray(fn(txt), dtype=np.float32).flatten()
                        break
                    except Exception:
                        continue
            if vec is None and callable(embedder):
                try:
                    vec = np.asarray(embedder(txt), dtype=np.float32).flatten()
                except Exception:
                    vec = None
            if vec is None:
                break
            rows.append(vec)
        if len(rows) == len(items):
            return np.vstack(rows).astype(np.float32, copy=False)

    # Deterministic signed-hash projection fallback
    dim = int(getattr(rag_pipeline.csdl_vector, "kich_thuoc", 128) or 128)
    mat = np.zeros((len(items), dim), dtype=np.float32)
    for row_i, clean in enumerate(items):
        for tok in tokenize_fn(clean) or [clean]:
            h = hashlib.sha256(tok.encode("utf-8")).digest()
            for i in range(0, 32, 2):
                idx = h[i] % dim
                sign = 1.0 if (h[i + 1] & 1) == 0 else -1.0
                mat[row_i, idx] += sign
        norm = float(np.linalg.norm(mat[row_i]))
        if norm > 1e-10:
            mat[row_i] /= norm
    return mat


def build_embedding_status(
    *,
    rag_pipeline: Any,
    onnx_embedder: Optional[Any],
    embeddings_dir: Path,
    strict_production: bool,
) -> Dict[str, Any]:
    """Inspect active embedding backend (ONNX CPU / SentenceTransformers / hash fallback), FTS5 sync, and reindex status."""
    from vietnamese_ai.rag.vaidb_store import KhoTriThucVAIDB

    store = rag_pipeline.csdl_vector
    index_dim: Optional[int] = None
    index_fp: Optional[str] = None
    chunk_count = 0
    fts5_enabled = False
    fts5_chunk_count = 0
    if isinstance(store, KhoTriThucVAIDB):
        index_dim = int(store.kich_thuoc)
        index_fp = get_vaidb_meta(store, "embedding_fingerprint")
        chunk_count = len(store._ids)
        fts5_enabled = bool(getattr(store, "_co_fts5", False))
        if fts5_enabled:
            try:
                with store._lock:
                    fts5_chunk_count = int(store._conn.execute("SELECT COUNT(*) FROM vai_chunks_fts").fetchone()[0])
            except Exception:
                fts5_chunk_count = 0

    ort_info = check_onnx_runtime_support()
    local_bundles = discover_local_onnx_bundles(embeddings_dir)
    catalog = list(ONNX_EMBEDDING_CATALOG.values())
    fp_now = active_embedding_fingerprint(onnx_embedder, rag_pipeline)

    base: Dict[str, Any]
    if onnx_embedder is not None:
        base = onnx_embedder.status_dict()
    else:
        embedder = getattr(rag_pipeline, "ham_embed", None) or getattr(rag_pipeline, "bo_nhung", None)
        base = {
            "mode": "hash_fallback",
            "provider": "hash_fallback",
            "backend": "deterministic_hash_projection",
            "model_id": None,
            "dim": int(getattr(embedder, "kich_thuoc", index_dim or 384) or 384),
            "fingerprint": fp_now,
            "warning": (
                "RAG đang dùng bộ nhúng hash/từ khóa (chưa bật ONNX CPU Embedding). "
                "Bấm 'Tải & Kích hoạt ONNX CPU' (multilingual-e5-small-int8 ~129MB, không cần GPU/PyTorch) "
                "hoặc chạy `evonet rag-embed --setup multilingual-e5-small-int8` để tìm kiếm ngữ nghĩa sâu tiếng Việt."
            ),
        }
        if embedder is not None:
            mode_attr = str(getattr(embedder, "_che_do", "") or "").lower()
            if mode_attr == "sentence_transformers" or (
                getattr(embedder, "_model", None) is not None and "hash" not in mode_attr
            ):
                base = {
                    "mode": "dense",
                    "provider": "sentence_transformers",
                    "backend": str(getattr(embedder, "ten_model", None) or type(embedder).__name__),
                    "model_id": str(getattr(embedder, "ten_model", None) or type(embedder).__name__),
                    "dim": int(getattr(embedder, "kich_thuoc", index_dim or 384) or 384),
                    "fingerprint": fp_now,
                    "warning": None,
                }
            elif mode_attr and "hash" in mode_attr:
                base["backend"] = mode_attr
            else:
                fn_name = getattr(embedder, "__name__", type(embedder).__name__)
                if callable(embedder) and "hash" not in str(fn_name).lower() and not hasattr(embedder, "_che_do"):
                    base = {
                        "mode": "dense",
                        "provider": "custom_callable",
                        "backend": str(fn_name),
                        "model_id": str(fn_name),
                        "dim": int(getattr(embedder, "kich_thuoc", index_dim or 384) or 384),
                        "fingerprint": fp_now,
                        "warning": None,
                    }

    active_dim = int(base.get("dim") or 384)
    active_fp = str(base.get("fingerprint") or fp_now)
    reindex_required = False
    if chunk_count > 0:
        if index_dim is not None and index_dim != active_dim:
            reindex_required = True
        elif index_fp and index_fp != active_fp:
            reindex_required = True
        elif index_fp is None and base.get("mode") == "dense":
            reindex_required = True

    if reindex_required and not base.get("warning"):
        base["warning"] = (
            f"Kho .vaidb hiện có {chunk_count} chunks được nhúng bởi '{index_fp or f'legacy:{index_dim}d'}', "
            f"khác với mô hình đang hoạt động '{active_fp}'. Hãy chạy Re-index (`POST /api/rag/reindex`) "
            "để cập nhật toàn bộ vector sang không gian ngữ nghĩa mới."
        )

    is_semantic_real = bool(base.get("mode") == "dense" and base.get("provider") != "hash_fallback")
    base.update(
        {
            "is_semantic_real": is_semantic_real,
            "production_ready": bool(is_semantic_real and not reindex_required),
            "strict_production": bool(strict_production),
            "index_dim": index_dim,
            "index_fingerprint": index_fp,
            "chunk_count": chunk_count,
            "reindex_required": reindex_required,
            "fts5_enabled": fts5_enabled,
            "fts5_chunk_count": fts5_chunk_count,
            "chunking_engine": "table_aware",
            "lexical_engine": "sqlite_fts5_bm25" if fts5_enabled else "in_memory_bm25_fallback",
            "onnx_runtime": ort_info,
            "embeddings_dir": str(embeddings_dir),
            "local_bundles": local_bundles,
            "catalog": catalog,
        }
    )
    return base


def reindex_vaidb_embeddings(
    *,
    store: Any,
    tenant_id: str,
    active_fp: str,
    onnx_embedder: Optional[Any],
    rag_pipeline: Any,
    embed_passages_fn: Any,
) -> Dict[str, Any]:
    """Atomically re-embed all chunks in `.vaidb`, refresh FTS5, and clear stale HNSW/quantization artifacts."""
    from evonet_studio.services.rag_chunking import fold_vietnamese

    has_tenant_col = hasattr(store, "tenant_id")
    eff_tenant_id = getattr(store, "tenant_id", tenant_id)
    dec_text = getattr(store, "_dec_text", lambda s, _aad: s)
    enc_text = getattr(store, "_enc_text", lambda s, _aad: s)
    enc_vec = getattr(store, "_enc_vec", lambda v, _aad: np.ascontiguousarray(v, dtype=np.float32).tobytes())
    is_encrypted = getattr(store, "_aesgcm", None) is not None
    with store._lock:
        if has_tenant_col:
            rows = store._conn.execute(
                "SELECT ma_chunk, ma_tai_lieu, noi_dung, metadata_json FROM vai_chunks WHERE tenant_id = ? ORDER BY rowid ASC",
                (eff_tenant_id,),
            ).fetchall()
        else:
            rows = store._conn.execute(
                "SELECT ma_chunk, ma_tai_lieu, noi_dung, metadata_json FROM vai_chunks ORDER BY rowid ASC"
            ).fetchall()

    if not rows:
        probe_dim = int(onnx_embedder.kich_thuoc) if onnx_embedder is not None else int(
            getattr(getattr(rag_pipeline, "ham_embed", None), "kich_thuoc", store.kich_thuoc) or store.kich_thuoc
        )
        with store._lock:
            if store.kich_thuoc != probe_dim:
                store._cap_nhat_kich_thuoc_meta(probe_dim)
            store._conn.execute(
                "INSERT OR REPLACE INTO vai_meta(khoa, gia_tri) VALUES (?, ?)",
                ("embedding_fingerprint", active_fp),
            )
            store._conn.commit()
        return {
            "status": "ok",
            "reindexed_chunks": 0,
            "dim": probe_dim,
            "fingerprint": active_fp,
        }

    chunk_texts = [
        dec_text(str(r["noi_dung"] or ""), f"vaidb-txt:{eff_tenant_id}:{r['ma_chunk']}")
        for r in rows
    ]
    vecs = embed_passages_fn(chunk_texts)
    new_dim = int(vecs.shape[1])

    with store._lock:
        store._conn.execute("BEGIN IMMEDIATE")
        try:
            for row, nd, vec in zip(rows, chunk_texts, vecs):
                stored_pk = str(row["ma_chunk"])
                v32 = np.asarray(vec, dtype=np.float32).flatten()
                v_norm = float(np.linalg.norm(v32))
                kd = fold_vietnamese(nd).lower()
                stored_vec = enc_vec(v32, f"vaidb-vec:{eff_tenant_id}:{stored_pk}")
                stored_kd = enc_text(kd, f"vaidb-kd:{eff_tenant_id}:{stored_pk}")
                if has_tenant_col:
                    store._conn.execute(
                        "UPDATE vai_chunks SET vector_blob = ?, vector_norm = ?, noi_dung_khong_dau = ? WHERE ma_chunk = ? AND tenant_id = ?",
                        (stored_vec, v_norm, stored_kd, stored_pk, eff_tenant_id),
                    )
                else:
                    store._conn.execute(
                        "UPDATE vai_chunks SET vector_blob = ?, vector_norm = ?, noi_dung_khong_dau = ? WHERE ma_chunk = ?",
                        (stored_vec, v_norm, stored_kd, stored_pk),
                    )
            if getattr(store, "_co_fts5", False):
                if is_encrypted:
                    store._conn.execute("DELETE FROM vai_chunks_fts")
                else:
                    store._conn.executemany(
                        "DELETE FROM vai_chunks_fts WHERE ma_chunk = ?",
                        [(str(r["ma_chunk"]),) for r in rows],
                    )
                    store._conn.executemany(
                        "INSERT INTO vai_chunks_fts (ma_chunk, ma_tai_lieu, noi_dung, noi_dung_khong_dau) VALUES (?, ?, ?, ?)",
                        [
                            (
                                str(r["ma_chunk"]),
                                str(r["ma_tai_lieu"]),
                                nd,
                                fold_vietnamese(nd).lower(),
                            )
                            for r, nd in zip(rows, chunk_texts)
                        ],
                    )
            store._conn.execute("DELETE FROM vai_hnsw_meta")
            store._conn.execute("DELETE FROM vai_hnsw_nodes")
            store._conn.execute("DELETE FROM vai_quant_index")
            store._conn.execute(
                "INSERT OR REPLACE INTO vai_meta(khoa, gia_tri) VALUES (?, ?)",
                ("kich_thuoc", str(new_dim)),
            )
            store._conn.execute(
                "INSERT OR REPLACE INTO vai_meta(khoa, gia_tri) VALUES (?, ?)",
                ("embedding_fingerprint", active_fp),
            )
            store._conn.commit()
        except Exception:
            store._conn.rollback()
            raise

        store.kich_thuoc = new_dim
        store._nap_bo_nho_dem_vector()

    return {
        "status": "ok",
        "reindexed_chunks": len(rows),
        "dim": new_dim,
        "fingerprint": active_fp,
    }


def resolve_onnx_bundle_target(
    target: str,
    embeddings_dir: Path,
    *,
    offline_mode: bool = False,
    hf_token: str = "",
) -> Tuple[Path, str, Dict[str, Any]]:
    """Provision a curated ONNX preset or validate a local air-gapped bundle directory."""
    if target in ONNX_EMBEDDING_CATALOG:
        provision_info = download_onnx_embedding_model(
            target,
            embeddings_dir,
            offline_mode=offline_mode,
            hf_token=hf_token,
        )
        return Path(provision_info["bundle_dir"]), target, provision_info

    cand_direct = Path(target)
    cand_in_emb = embeddings_dir / target
    if cand_in_emb.exists():
        bundle_path = cand_in_emb.resolve()
    elif cand_direct.exists():
        bundle_path = cand_direct.resolve()
    else:
        raise FileNotFoundError(
            f"ONNX embedding preset or local bundle not found: '{target}'. "
            f"Valid presets: {', '.join(ONNX_EMBEDDING_CATALOG.keys())}"
        )
    bundle_dir = bundle_path.parent if bundle_path.is_file() else bundle_path
    model_id = bundle_dir.name
    return (
        bundle_dir,
        model_id,
        {
            "status": "local_activated",
            "preset_id": model_id,
            "bundle_dir": str(bundle_dir),
        },
    )

