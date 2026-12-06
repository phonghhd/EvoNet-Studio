"""Model Registry, LoRA Manager, Export (GGUF v3/ONNX/Ollama/HF), Cloud Sync & 1-Click Deployment."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
import tarfile
import threading
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
from vietnamese_ai.edge.model_hub import QuanLyMoHinhEdge
from vietnamese_ai.export.gguf import XuatGGUF
from vietnamese_ai.export.onnx_export import XuatONNX
from vietnamese_ai.registry.model_registry import QuanLyMoHinh

from evonet_studio.core.config import StudioConfig
from evonet_studio.core.job_manager import JobContext, JobManager, JobRecord


class DeployService:
    """Manages Model Registry, LoRA scanning/merging, GGUF/ONNX export, Cloud Sync, and API Server."""

    def __init__(self, config: StudioConfig, jobs: JobManager) -> None:
        self.config = config
        self.jobs = jobs
        self.registry = QuanLyMoHinh(duong_dan=str(config.registry_dir), xac_thuc_chu_ky=True)
        self.gguf_exporter = XuatGGUF()
        self.onnx_exporter = XuatONNX()
        self.edge_hub = QuanLyMoHinhEdge(thu_muc_luu=config.edge_models_dir)

        self.server_process: Optional[subprocess.Popen[str]] = None
        self.server_logs: List[str] = []
        self._server_lock = threading.Lock()

    # ------------------------------------------------------------------
    # LoRA Manager & Model Registry (QuanLyMoHinh)
    # ------------------------------------------------------------------
    def get_lora_adapters(self, outputs_root: Optional[str] = None) -> List[List[str]]:
        adapters: List[List[str]] = []
        root_dir = Path(outputs_root) if outputs_root else self.config.outputs_dir
        if not root_dir.exists():
            return adapters
        for root, _dirs, files in os.walk(root_dir):
            if "adapter_config.json" in files:
                size_bytes = sum(
                    os.path.getsize(os.path.join(root, f))
                    for f in files
                    if os.path.isfile(os.path.join(root, f))
                )
                size_mb = round(size_bytes / (1024 * 1024), 2)
                adapters.append([root, f"{size_mb} MB"])
        return adapters

    def list_registered_models(self, name: Optional[str] = None) -> Dict[str, Any]:
        try:
            models = self.registry.danh_sach(ten=name)
        except Exception:
            models = []
        return {
            "models": models,
            "lora_adapters": self.get_lora_adapters(),
            "edge_downloaded": self.edge_hub.danh_sach_da_tai(),
            "edge_recommendations": self.edge_hub.goi_y_mo_hinh_theo_may(),
        }

    @staticmethod
    def _compute_artifact_digest(artifact_path: Path) -> Dict[str, Any]:
        """Compute deterministic SHA-256 checksum & size metadata for a real file or checkpoint directory."""
        h = hashlib.sha256()
        total_bytes = 0
        files_count = 0
        if artifact_path.is_file():
            files_count = 1
            total_bytes = artifact_path.stat().st_size
            with open(artifact_path, "rb") as f:
                for chunk in iter(lambda: f.read(1024 * 1024), b""):
                    h.update(chunk)
        elif artifact_path.is_dir():
            for fp in sorted(p for p in artifact_path.rglob("*") if p.is_file()):
                files_count += 1
                total_bytes += fp.stat().st_size
                rel = str(fp.relative_to(artifact_path)).encode("utf-8")
                h.update(rel)
                with open(fp, "rb") as f:
                    for chunk in iter(lambda: f.read(1024 * 1024), b""):
                        h.update(chunk)
        return {
            "artifact_path": str(artifact_path),
            "sha256": h.hexdigest(),
            "size_bytes": total_bytes,
            "files_count": files_count,
        }

    @staticmethod
    def _load_checkpoint_tensors(model_path: str) -> Tuple[Dict[str, np.ndarray], str]:
        """Load real float32 NumPy tensors from a saved checkpoint directory/file when available."""
        if not model_path:
            return {}, "none"
        p = Path(model_path)
        if not p.exists():
            return {}, "none"

        # 1. Native .npz weights saved by BoTinhChinhMoHinh / TrainingService
        npz_candidates: List[Path] = []
        if p.is_file() and p.suffix.lower() == ".npz":
            npz_candidates.append(p)
        elif p.is_dir():
            for name in ("model_weights.npz", "lora_weights.npz"):
                cand = p / name
                if cand.is_file():
                    npz_candidates.append(cand)
            if not npz_candidates:
                npz_candidates.extend(sorted(p.glob("*.npz"))[:4])

        if npz_candidates:
            tensors: Dict[str, np.ndarray] = {}
            for npz_file in npz_candidates:
                try:
                    with np.load(str(npz_file), allow_pickle=False) as data:
                        for k in data.files:
                            arr = np.asarray(data[k], dtype=np.float32)
                            if arr.size > 0:
                                tensors[f"{npz_file.stem}.{k}"] = arr
                except Exception:
                    continue
            if tensors:
                return tensors, f"checkpoint_npz:{npz_candidates[0].name}"

        # 2. HuggingFace safetensors (when optional safetensors package is installed)
        st_files = [p] if (p.is_file() and p.suffix == ".safetensors") else (sorted(p.glob("*.safetensors")) if p.is_dir() else [])
        if st_files:
            try:
                from safetensors.numpy import load_file as load_safetensors

                tensors = {}
                for sf in st_files[:2]:
                    loaded = load_safetensors(str(sf))
                    for k, v in list(loaded.items())[:16]:
                        tensors[k] = np.asarray(v, dtype=np.float32)
                if tensors:
                    return tensors, f"checkpoint_safetensors:{st_files[0].name}"
            except Exception:
                pass

        return {}, "none"

    def register_model_artifact(
        self,
        name: str,
        version: Optional[str] = None,
        metrics: Optional[Dict[str, float]] = None,
        params: Optional[Dict[str, Any]] = None,
        tags: Optional[List[str]] = None,
        notes: str = "",
        artifact_path: str = "",
    ) -> Dict[str, Any]:
        from vietnamese_ai.models.classifier import PhanLoai

        merged_params: Dict[str, Any] = dict(params or {})
        artifact_meta: Optional[Dict[str, Any]] = None
        if artifact_path and os.path.exists(artifact_path):
            ap = Path(artifact_path)
            artifact_meta = self._compute_artifact_digest(ap)
            manifest_file = ap / "training_manifest.json" if ap.is_dir() else None
            if manifest_file and manifest_file.is_file():
                try:
                    artifact_meta["training_manifest"] = json.loads(manifest_file.read_text(encoding="utf-8"))
                except Exception:
                    pass
            merged_params["artifact"] = artifact_meta

        # Lightweight artifact wrapper compatible with QuanLyMoHinh.dang_ky signature & HMAC verification
        artifact = PhanLoai(thuat_toan="logistic")
        ver = self.registry.dang_ky(
            mo_hinh=artifact,
            ten=name,
            version=version,
            metrics=metrics or {},
            params=merged_params,
            tags=tags or ["evonet-studio"],
            ghi_chu=notes,
        )
        return {
            "status": "registered",
            "name": name,
            "version": ver,
            "artifact": artifact_meta,
            "linked_real_artifact": artifact_meta is not None,
        }

    def promote_model(self, name: str, version: str, alias: str = "production") -> Dict[str, Any]:
        self.registry.promote(name, version, alias)
        return {"status": "promoted", "name": name, "version": version, "alias": alias}

    def resolve_production_model(
        self,
        model_name: Optional[str] = None,
        alias: str = "production",
    ) -> Optional[Dict[str, Any]]:
        """Resolve a promoted Registry alias (e.g. 'production' or 'staging') to its real version & artifact_path."""
        meta = getattr(self.registry, "_metadata", None)
        if not isinstance(meta, dict):
            return None
        clean_alias = (alias or "production").strip().lstrip("@")
        target_name = (model_name or "").strip()

        candidates: List[Tuple[str, str, Dict[str, Any]]] = []
        for m_name, m_info in meta.items():
            if target_name and m_name != target_name:
                continue
            if not isinstance(m_info, dict):
                continue
            aliases = m_info.get("aliases") or {}
            ver = aliases.get(clean_alias)
            if not ver:
                continue
            ver_info = (m_info.get("versions") or {}).get(ver)
            if isinstance(ver_info, dict):
                candidates.append((m_name, str(ver), ver_info))

        if not candidates:
            return None
        # Pick newest created version if multiple models carry the alias and no model_name was specified
        candidates.sort(key=lambda item: str(item[2].get("thoi_gian_tao") or ""), reverse=True)
        m_name, ver, ver_info = candidates[0]
        params = ver_info.get("params") if isinstance(ver_info.get("params"), dict) else {}
        art = params.get("artifact") if isinstance(params.get("artifact"), dict) else {}
        artifact_path = str(art.get("artifact_path") or "").strip()
        return {
            "name": m_name,
            "version": ver,
            "alias": clean_alias,
            "artifact_path": artifact_path,
            "artifact_exists": bool(artifact_path and os.path.exists(artifact_path)),
            "sha256": str(art.get("sha256") or ""),
            "metrics": dict(ver_info.get("metrics") or {}),
            "registry_file": str(ver_info.get("duong_dan") or ""),
            "created_at": str(ver_info.get("thoi_gian_tao") or ""),
        }

    def resolve_model_alias(self, model_spec: str) -> Tuple[str, Optional[Dict[str, Any]]]:
        """
        Resolve '@production' or '<model_name>@<alias>' to its underlying real artifact_path.
        Non-alias model paths/IDs are returned unchanged.
        """
        raw = str(model_spec or "").strip()
        if not raw or "@" not in raw:
            return raw, None
        prefix, alias = raw.rsplit("@", 1)
        alias_clean = alias.strip()
        if not alias_clean or "/" in alias_clean or "\\" in alias_clean:
            return raw, None
        resolved = self.resolve_production_model(model_name=prefix.strip() or None, alias=alias_clean)
        if not resolved:
            return raw, None
        effective = resolved["artifact_path"] or resolved["name"]
        return effective, resolved

    def rollback_model(self, name: str, target_version: Optional[str] = None, alias: str = "production") -> Dict[str, Any]:
        res = self.registry.rollback(name, target_version=target_version, alias_muc_tieu=alias)
        return {
            "status": "rolled_back",
            "name": name,
            "target_version": target_version,
            "alias": alias,
            "model_class": type(res).__name__ if res is not None else None,
        }

    # ------------------------------------------------------------------
    # Merge LoRA, GGUF v3 Export, ONNX Export, HF Hub, Ollama, Cloud Sync
    # ------------------------------------------------------------------
    def start_merge_lora_job(self, base_model: str, lora_path: str, out_path: str) -> JobRecord:
        def _run(ctx: JobContext) -> Dict[str, Any]:
            import torch
            from peft import PeftModel
            from transformers import AutoModelForCausalLM, AutoTokenizer

            ctx.log(f"Loading base model '{base_model}' on CPU for merging...")
            model = AutoModelForCausalLM.from_pretrained(
                base_model, torch_dtype=torch.float16, device_map="cpu", low_cpu_mem_usage=True
            )
            tokenizer = AutoTokenizer.from_pretrained(base_model)
            ctx.log(f"Loading LoRA adapter '{lora_path}'...")
            model = PeftModel.from_pretrained(model, lora_path)
            ctx.log("Merging LoRA weights into base model...")
            model = model.merge_and_unload()
            Path(out_path).mkdir(parents=True, exist_ok=True)
            model.save_pretrained(out_path)
            tokenizer.save_pretrained(out_path)
            ctx.log(f"✅ Merged model saved to {out_path}")
            return {"output_dir": out_path}

        return self.jobs.submit("merge", f"Merge LoRA -> {out_path}", _run, params={"base_model": base_model, "lora_path": lora_path, "out_path": out_path})

    def export_gguf(self, model_path: str, quantization: str = "q4_k_m") -> Dict[str, Any]:
        """Export model to GGUF v3 using vietnamese_ai.export.XuatGGUF (with Unsloth GPU fast path)."""
        out_path = f"{model_path}-{quantization}.gguf" if not model_path.endswith(".gguf") else model_path
        Path(out_path).parent.mkdir(parents=True, exist_ok=True)

        # 1. Try PyTorch / Unsloth model export if available
        llama_dir = str(Path(out_path).parent / "llama_cpp")
        try:
            from vietnamese_ai.fine_tuning.unsloth_wrapper import UnslothWrapper

            uw = UnslothWrapper()
            if getattr(uw, "co_san_gpu", False) and os.path.exists(model_path):
                uw.tai_mo_hinh(model_path)
                exported = uw.xuat_gguf(out_path, quantization=quantization)
                cfg = self.gguf_exporter.tao_config_llama_cpp(exported, duong_dan=llama_dir)
                return {"status": "ok", "backend": "unsloth", "gguf_path": exported, "llama_cpp_config": cfg}
        except Exception:
            pass

        # 2. Native vietnamese-ai XuatGGUF v3 export (loads REAL trained tensors from model_path when available!)
        weights, weights_source = self._load_checkpoint_tensors(model_path)
        loaded_from_checkpoint = bool(weights)
        warning_msg: Optional[str] = None
        if not weights:
            rng = np.random.default_rng(42)
            weights = {"evonet.embed.weight": rng.standard_normal((64, 64)).astype(np.float32)}
            weights_source = "placeholder_micro_core"
            warning_msg = (
                f"No saved weight files (.npz/.safetensors) found at '{model_path}'. "
                "Exported deterministic placeholder weights for smoke testing; point to a trained checkpoint directory for production weights."
            )

        exported = self.gguf_exporter.xuat_tu_numpy(
            trong_so=weights,
            duong_dan=out_path,
            quantization=quantization,
            thong_tin={
                "name": Path(model_path).name or "evonet-model",
                "architecture": "vietnamese_ai",
                "weights_source": weights_source,
            },
        )
        cfg = self.gguf_exporter.tao_config_llama_cpp(exported, duong_dan=llama_dir)
        meta = self.gguf_exporter.doc_metadata(exported)
        result: Dict[str, Any] = {
            "status": "ok",
            "backend": "vietnamese_ai.XuatGGUF",
            "gguf_path": exported,
            "loaded_from_checkpoint": loaded_from_checkpoint,
            "is_simulated_weights": not loaded_from_checkpoint,
            "weights_source": weights_source,
            "tensor_count": len(weights),
            "metadata": meta,
            "llama_cpp_config": cfg,
        }
        if warning_msg:
            result["warning"] = warning_msg
        return result

    def export_gguf_matrix(
        self,
        model_path: str,
        quantizations: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        """Export multiple GGUF quantization levels in 1 click (q4_k_m, q5_k_m, q8_0, f16)."""
        allowed = {"q4_k_m", "q5_k_m", "q8_0", "f16"}
        quants = [q.lower().strip() for q in (quantizations or ["q4_k_m", "q8_0"]) if q.lower().strip() in allowed]
        if not quants:
            quants = ["q4_k_m"]
        results: List[Dict[str, Any]] = []
        base = model_path[:-5] if model_path.endswith(".gguf") else model_path
        for q in quants:
            res = self.export_gguf(base, quantization=q)
            p = Path(str(res.get("gguf_path", "")))
            size_kb = round(p.stat().st_size / 1024.0, 2) if p.exists() else 0.0
            results.append(
                {
                    "quantization": q,
                    "gguf_path": str(p),
                    "size_kb": size_kb,
                    "backend": res.get("backend"),
                    "loaded_from_checkpoint": res.get("loaded_from_checkpoint", False),
                    "weights_source": res.get("weights_source"),
                    "warning": res.get("warning"),
                    "llama_cpp_config": res.get("llama_cpp_config"),
                }
            )
        return {"status": "ok", "count": len(results), "exports": results}

    def list_storage_artifacts(self) -> Dict[str, Any]:
        """Inspect disk usage of local checkpoints, GGUF/ONNX exports, datasets, and edge models."""
        items: List[Dict[str, Any]] = []
        total_bytes = 0
        roots = [
            ("outputs", self.config.outputs_dir),
            ("edge_models", self.config.edge_models_dir),
        ]
        for root_label, root_dir in roots:
            if not root_dir.exists():
                continue
            for entry in sorted(root_dir.iterdir()):
                try:
                    if entry.is_dir():
                        sz = sum(f.stat().st_size for f in entry.rglob("*") if f.is_file())
                        kind = "checkpoint/dir"
                    else:
                        sz = entry.stat().st_size
                        kind = entry.suffix.lower().lstrip(".") or "file"
                    total_bytes += sz
                    try:
                        rel = str(entry.relative_to(self.config.base_dir))
                    except ValueError:
                        rel = str(entry)
                    items.append(
                        {
                            "name": entry.name,
                            "root": root_label,
                            "path": str(entry),
                            "relative_path": rel,
                            "kind": kind,
                            "size_mb": round(sz / (1024 * 1024), 3),
                            "modified_at": time.strftime("%Y-%m-%d %H:%M", time.localtime(entry.stat().st_mtime)),
                        }
                    )
                except OSError:
                    continue
        items.sort(key=lambda x: x["size_mb"], reverse=True)
        return {
            "total_mb": round(total_bytes / (1024 * 1024), 3),
            "item_count": len(items),
            "items": items,
        }

    def delete_storage_artifact(self, target_path: str) -> Dict[str, Any]:
        """Safely delete an artifact strictly inside outputs/ or data/edge_models/ (Path Sandbox)."""
        if not target_path or not target_path.strip():
            raise ValueError("Target path is required.")
        raw = Path(target_path)
        resolved = raw.resolve() if raw.is_absolute() else (self.config.base_dir / raw).resolve()
        allowed_roots = [self.config.outputs_dir.resolve(), self.config.edge_models_dir.resolve()]

        is_safe_child = False
        for root in allowed_roots:
            try:
                resolved.relative_to(root)
                if resolved != root:
                    is_safe_child = True
                    break
            except ValueError:
                continue

        if not is_safe_child:
            raise PermissionError("Deletion is strictly limited to artifacts inside outputs/ or data/edge_models/.")
        if not resolved.exists():
            raise FileNotFoundError(f"Artifact not found: {target_path}")

        if resolved.is_dir():
            sz = sum(f.stat().st_size for f in resolved.rglob("*") if f.is_file())
            shutil.rmtree(resolved)
        else:
            sz = resolved.stat().st_size
            resolved.unlink()
        return {
            "status": "deleted",
            "path": str(resolved),
            "freed_mb": round(sz / (1024 * 1024), 3),
        }

    def export_onnx(self, model_path: str = "outputs/evonet_model", output_path: str = "") -> Dict[str, Any]:
        """Export model artifact to ONNX using checkpoint weights when present, with explicit fallback warnings."""
        out_file = output_path or (f"{model_path}.onnx" if not model_path.endswith(".onnx") else model_path)
        Path(out_file).parent.mkdir(parents=True, exist_ok=True)

        # 1. Prefer real saved checkpoint tensors from `model_path`
        tensors, weights_source = self._load_checkpoint_tensors(model_path)
        if tensors:
            manifest_info: Dict[str, Any] = {}
            mp = Path(model_path)
            mf = mp / "training_manifest.json" if mp.is_dir() else None
            if mf and mf.is_file():
                try:
                    manifest_info = json.loads(mf.read_text(encoding="utf-8"))
                except Exception:
                    pass
            graph = {
                "ir_version": 8,
                "opset_import": 12,
                "format": "vietnamese-ai-native-onnx",
                "source_model": model_path,
                "weights_source": weights_source,
                "loaded_from_checkpoint": True,
                "training_manifest": manifest_info,
                "nodes": ["MatMul", "Add"],
                "initializers": {
                    k: {"shape": list(v.shape), "dtype": str(v.dtype), "norm": round(float(np.linalg.norm(v)), 6)}
                    for k, v in tensors.items()
                },
            }
            manifest_out = Path(out_file).with_suffix(".onnx.manifest.json")
            manifest_out.write_text(json.dumps(graph, ensure_ascii=False, indent=2), encoding="utf-8")
            return {
                "status": "manifest_exported",
                "backend": "vietnamese_ai.XuatONNX (checkpoint manifest)",
                "onnx_path": str(manifest_out),
                "loaded_from_checkpoint": True,
                "weights_source": weights_source,
                "tensor_count": len(tensors),
                "note": "Exported structured ONNX checkpoint manifest (.onnx.manifest.json) because binary ONNX protobuf export requires PyTorch + onnx.",
                "detail": graph,
            }

        # 2. Fallback to reference Micro-Core ONNX export with explicit transparency warning
        warning_msg = (
            f"No trained checkpoint weights found at '{model_path}'. "
            "Exported reference Micro-Core ONNX artifact instead; train or specify a saved checkpoint directory for real model export."
        )
        try:
            from vietnamese_ai.fine_tuning.auto_finetuner import BoTinhChinhMoHinh

            ft = BoTinhChinhMoHinh(mo_hinh="vgpt2", nhiem_vu="sft", che_do_offline=True)
            res = ft.xuat_onnx(out_file)
            return {
                "status": "ok",
                "backend": "vietnamese_ai.XuatONNX",
                "onnx_path": res.get("duong_dan", out_file),
                "loaded_from_checkpoint": False,
                "warning": warning_msg,
                "detail": res,
            }
        except Exception as exc:
            meta_file = Path(out_file).with_suffix(".onnx.json")
            manifest = {
                "format": "vietnamese-ai-onnx-manifest",
                "source_model": model_path,
                "target_onnx": out_file,
                "loaded_from_checkpoint": False,
                "warning": warning_msg,
                "note": f"Install optional `vietnamese-ai[export]` (onnxruntime + skl2onnx) for binary ONNX graph export ({exc}).",
            }
            meta_file.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
            return {
                "status": "manifest_exported",
                "backend": "vietnamese_ai.XuatONNX",
                "onnx_path": str(meta_file),
                "loaded_from_checkpoint": False,
                "warning": warning_msg,
                "detail": manifest,
            }

    def get_edge_catalog(self) -> Dict[str, Any]:
        """Return RAM-aware Vietnamese GGUF & ONNX Edge Model Hub catalog."""
        return {
            "recommendations": self.edge_hub.goi_y_mo_hinh_theo_may(),
            "downloaded": self.edge_hub.danh_sach_da_tai(),
            "onnx_models": self.edge_hub.danh_sach_mo_hinh_onnx(),
        }

    def pull_edge_model(
        self,
        model_name: str,
        quant: str = "auto",
        apply_download: bool = False,
        hf_token: str = "",
    ) -> Dict[str, Any]:
        """Plan (dry-run) or download an Edge GGUF model via QuanLyMoHinhEdge."""
        return self.edge_hub.tai_mo_hinh(
            ten_hoac_nguon=model_name,
            muc_luong_tu=quant,
            chay_that=bool(apply_download),
            hf_token=hf_token or None,
        )

    def start_push_to_hub_job(self, model_path: str, token: str, repo_id: str) -> JobRecord:
        def _run(ctx: JobContext) -> Dict[str, Any]:
            from huggingface_hub import HfApi

            api = HfApi(token=token)
            ctx.log(f"Creating/verifying HuggingFace model repo '{repo_id}'...")
            api.create_repo(repo_id, exist_ok=True)
            ctx.log(f"Uploading '{model_path}' to HuggingFace Hub...")
            api.upload_folder(folder_path=model_path, repo_id=repo_id, repo_type="model")
            url = f"https://huggingface.co/{repo_id}"
            ctx.log(f"✅ Pushed successfully to {url}")
            return {"url": url}

        return self.jobs.submit("hub_push", f"Push to HF {repo_id}", _run, params={"model_path": model_path, "repo_id": repo_id})

    def start_push_to_ollama_job(self, gguf_path: str, model_name: str) -> JobRecord:
        safe_gguf = str(gguf_path or "").strip()
        if not safe_gguf or any(ch in safe_gguf for ch in ("\r", "\n", "\x00")):
            raise ValueError("Invalid GGUF path.")
        # H18 safety net: if caller passes a checkpoint directory instead of a .gguf file, auto-locate newest matching .gguf
        cand_p = Path(safe_gguf)
        if cand_p.is_dir():
            ggufs = sorted(cand_p.glob("*.gguf"), key=lambda p: p.stat().st_mtime, reverse=True)
            if not ggufs and cand_p.parent.exists():
                ggufs = sorted(cand_p.parent.glob(f"{cand_p.name}-*.gguf"), key=lambda p: p.stat().st_mtime, reverse=True)
            if ggufs:
                safe_gguf = str(ggufs[0])
            else:
                raise ValueError(f"No .gguf file found in '{safe_gguf}'. Export GGUF first before pushing to Ollama.")
        safe_name = str(model_name or "").strip()
        if not safe_name or safe_name.startswith("-") or ".." in safe_name or "/" in safe_name or "\\" in safe_name:
            raise ValueError("Invalid Ollama model name.")

        def _run(ctx: JobContext) -> Dict[str, Any]:
            modelfile_name = StudioConfig.sanitize_filename(f"Modelfile.{safe_name}", default="Modelfile.evonet")
            modelfile_path = (self.config.outputs_dir / modelfile_name).resolve()
            if self.config.outputs_dir.resolve() not in modelfile_path.parents:
                raise ValueError("Modelfile path escapes outputs directory.")
            with open(modelfile_path, "w", encoding="utf-8") as f:
                f.write(f"FROM {safe_gguf}\n")
            cmd = ["ollama", "create", safe_name, "-f", str(modelfile_path)]
            ctx.log(f"Running safely (shell=False): {' '.join(cmd)}")
            proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
            assert proc.stdout is not None
            for line in iter(proc.stdout.readline, ""):
                if ctx.is_cancelled:
                    proc.terminate()
                    proc.wait(timeout=5)
                    raise InterruptedError("Ollama push cancelled by user.")
                if line:
                    ctx.log(line.rstrip())
            proc.stdout.close()
            rc = proc.wait()
            if rc != 0:
                raise RuntimeError(f"ollama create failed with exit code {rc}. Ensure Ollama is installed and running.")
            ctx.log(f"✅ Pushed to Ollama! Run: ollama run {safe_name}")
            return {"model_name": safe_name, "modelfile": str(modelfile_path)}

        return self.jobs.submit("ollama_push", f"Push {safe_name} to Ollama", _run, params={"gguf_path": safe_gguf, "model_name": safe_name})

    def start_cloud_backup_job(self, hf_token: str, repo_id: str) -> JobRecord:
        def _run(ctx: JobContext) -> Dict[str, Any]:
            from huggingface_hub import HfApi

            outputs_dir = self.config.outputs_dir
            if not outputs_dir.exists():
                raise FileNotFoundError(f"'{outputs_dir}' directory does not exist. Nothing to backup.")
            archive_path = self.config.data_dir / "workspace_backup.tar.gz"
            ctx.log(f"Archiving '{outputs_dir}' safely using Python tarfile...")
            with tarfile.open(archive_path, "w:gz") as tar:
                tar.add(outputs_dir, arcname="outputs")
            api = HfApi(token=hf_token)
            api.create_repo(repo_id, repo_type="dataset", private=True, exist_ok=True)
            ctx.log(f"Uploading backup archive to HuggingFace dataset '{repo_id}'...")
            api.upload_file(
                path_or_fileobj=str(archive_path),
                path_in_repo="workspace_backup.tar.gz",
                repo_id=repo_id,
                repo_type="dataset",
            )
            archive_path.unlink(missing_ok=True)
            url = f"https://huggingface.co/datasets/{repo_id}"
            ctx.log(f"✅ Backup uploaded to {url}")
            return {"url": url}

        return self.jobs.submit("cloud_backup", f"Backup workspace -> {repo_id}", _run, params={"repo_id": repo_id})

    def safe_extract_outputs_archive(self, archive_path: str) -> int:
        """Strictly validate and extract a backup archive ONLY into outputs/ (blocks root/code overwrite & symlinks)."""
        outputs_root = self.config.outputs_dir.resolve()
        outputs_root.mkdir(parents=True, exist_ok=True)
        extracted = 0
        with tarfile.open(archive_path, "r:gz") as tar:
            members = tar.getmembers()
            safe_members: List[tarfile.TarInfo] = []
            for member in members:
                if member.issym() or member.islnk() or member.isdev():
                    raise ValueError(f"Blocked unsafe tar member (link/device): {member.name}")
                clean_parts = Path(member.name).parts
                if (
                    not clean_parts
                    or Path(member.name).is_absolute()
                    or ".." in clean_parts
                    or clean_parts[0] != "outputs"
                ):
                    raise ValueError(
                        f"Blocked tar member outside 'outputs/': {member.name}"
                    )
                rel_under_outputs = Path(*clean_parts[1:]) if len(clean_parts) > 1 else Path(".")
                target = (outputs_root / rel_under_outputs).resolve()
                if target != outputs_root and outputs_root not in target.parents:
                    raise ValueError(f"Tar member escapes outputs directory: {member.name}")
                member.name = str(rel_under_outputs)
                safe_members.append(member)
            for member in safe_members:
                if member.name == ".":
                    continue
                tar.extract(member, path=str(outputs_root), filter="data")
                extracted += 1
        return extracted

    def start_cloud_restore_job(self, hf_token: str, repo_id: str) -> JobRecord:
        def _run(ctx: JobContext) -> Dict[str, Any]:
            from huggingface_hub import hf_hub_download

            ctx.log(f"Downloading workspace_backup.tar.gz from '{repo_id}'...")
            downloaded = hf_hub_download(
                repo_id=repo_id,
                filename="workspace_backup.tar.gz",
                repo_type="dataset",
                token=hf_token,
            )
            ctx.log("Validating & extracting archive strictly inside outputs/...")
            count = self.safe_extract_outputs_archive(downloaded)
            ctx.log(f"✅ Workspace restored safely ({count} entries into outputs/)!")
            return {"repo_id": repo_id, "restored_to": str(self.config.outputs_dir), "entries": count}

        return self.jobs.submit("cloud_restore", f"Restore workspace <- {repo_id}", _run, params={"repo_id": repo_id})

    # ------------------------------------------------------------------
    # 1-Click Production API Server (evonet_studio.server)
    # ------------------------------------------------------------------
    def start_server(
        self,
        model_path: str,
        engine_type: str = "edge",
        port: int = 8000,
        loras_json: str = "",
        ab_enable: bool = False,
        path_b: str = "",
        split: int = 0,
        api_key: str = "",
    ) -> Dict[str, Any]:
        with self._server_lock:
            if self.server_process is not None and self.server_process.poll() is None:
                return {"status": "already_running", "pid": self.server_process.pid, "port": port}

            effective_model, resolved_alias = self.resolve_model_alias(model_path or "micro-core-edge")
            self.server_logs = [f"Starting EvoNetGateway API Server ({engine_type}) on port {port}..."]
            if resolved_alias:
                self.server_logs.append(
                    f"Resolved Registry alias '{model_path}' -> {resolved_alias['name']} v{resolved_alias['version']} ({effective_model})"
                )
            cmd = [
                sys.executable,
                "-m",
                "evonet_studio.server",
                "--model",
                effective_model or "micro-core-edge",
                "--engine",
                engine_type,
                "--port",
                str(int(port)),
            ]
            if loras_json and loras_json.strip():
                cmd.extend(["--loras", loras_json.strip()])
            if ab_enable and path_b:
                cmd.extend(["--ab-model", path_b, "--ab-split", str(int(split))])

            proc_env = os.environ.copy()
            proc_env["EVONET_OUTPUTS_DIR"] = str(self.config.outputs_dir)
            if api_key and api_key.strip():
                # Pass API key via environment variable so it is never exposed in process argv (`ps aux`)
                proc_env["EVONET_API_KEY"] = api_key.strip()
            else:
                proc_env.pop("EVONET_API_KEY", None)

            self.server_process = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                bufsize=1,
                env=proc_env,
            )

            proc = self.server_process

            def _reader() -> None:
                assert proc.stdout is not None
                for line in iter(proc.stdout.readline, ""):
                    if line:
                        self.server_logs.append(line.rstrip())
                        if len(self.server_logs) > 200:
                            self.server_logs = self.server_logs[-150:]
                proc.stdout.close()
                proc.wait()
                with self._server_lock:
                    if self.server_process is proc:
                        self.server_process = None
                self.server_logs.append("Server process terminated.")

            threading.Thread(target=_reader, daemon=True).start()
            return {"status": "started", "pid": proc.pid, "port": port, "engine": engine_type}

    def stop_server(self) -> Dict[str, Any]:
        with self._server_lock:
            if self.server_process is None or self.server_process.poll() is not None:
                self.server_process = None
                return {"status": "stopped", "message": "Server is not running."}
            self.server_process.terminate()
            try:
                self.server_process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.server_process.kill()
            self.server_process = None
            self.server_logs.append("Server stopped by user.")
            return {"status": "stopped", "message": "Server stopped."}

    def get_server_status(self) -> Dict[str, Any]:
        with self._server_lock:
            running = self.server_process is not None and self.server_process.poll() is None
            pid = self.server_process.pid if running and self.server_process else None
        return {
            "running": running,
            "pid": pid,
            "logs": list(self.server_logs[-100:]),
        }
