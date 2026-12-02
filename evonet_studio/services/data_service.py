"""DataLake (DVC), Data Defense (Backdoor/CDR/PII), Cleaning, and Synthesis service."""

from __future__ import annotations

import base64
import csv
import json
import os
from pathlib import Path
from typing import Any, Dict, List, Optional

from vietnamese_ai.datalake.dataset_manager import HoDuLieu
from vietnamese_ai.llm.wrappers import (
    GeminiWrapper,
    LlamaCppWrapper,
    OllamaWrapper,
    OpenAIWrapper,
    VLLMWrapper,
)
from vietnamese_ai.preprocessing.text_augmenter import TangCuongVanBan
from vietnamese_ai.security.data_defense import (
    CongChatLuongDauVao,
    KhienBaoVeHinhAnh,
    PhongThuDuLieu,
)
from vietnamese_ai.security.data_sanitizer import DataSanitizer

from evonet_studio.core.config import StudioConfig
from evonet_studio.core.job_manager import JobContext, JobManager, JobRecord


class DataService:
    """Manages DataLake versioning, dataset diagnostics/cleaning, Data Defense, and Synthesis."""

    def __init__(self, config: StudioConfig, jobs: JobManager) -> None:
        self.config = config
        self.jobs = jobs
        self.datalake = HoDuLieu(duong_dan_luu_tru=str(config.datalake_dir))
        self.image_shield = KhienBaoVeHinhAnh()
        self.augmenter = TangCuongVanBan()

    # ------------------------------------------------------------------
    # DataLake & DVC Versioning
    # ------------------------------------------------------------------
    def list_sample_datasets(self) -> List[str]:
        try:
            samples = HoDuLieu.danh_sach_bo_mau()
            if isinstance(samples, dict):
                return list(samples.keys())
            return list(samples)
        except Exception:
            return ["uit_vsfc", "phap_ly_vn"]

    def list_datasets(self) -> Dict[str, Any]:
        files: List[Dict[str, Any]] = []
        for root_dir in (self.config.datalake_dir, self.config.outputs_dir):
            if not root_dir.exists():
                continue
            for p in sorted(root_dir.rglob("*")):
                if p.is_file() and p.suffix.lower() in (".jsonl", ".json", ".csv", ".txt"):
                    files.append(
                        {
                            "name": p.name,
                            "path": str(p),
                            "size_kb": round(p.stat().st_size / 1024.0, 2),
                            "format": p.suffix.lower().lstrip("."),
                        }
                    )
        try:
            history = self.datalake.xem_lich_su()
        except Exception:
            history = []
        return {
            "files": files,
            "dvc_history": history,
            "sample_datasets": self.list_sample_datasets(),
        }

    def import_to_datalake(
        self,
        source_path: Optional[str] = None,
        records: Optional[List[Dict[str, Any]]] = None,
        dataset_name: str = "studio_dataset.jsonl",
        commit_message: str = "Import from EvoNet-Studio",
        scan_security: bool = True,
    ) -> Dict[str, Any]:
        if records is not None:
            res = self.datalake.nhap_danh_sach(
                records,
                ten_dataset=dataset_name,
                tin_nhan_commit=commit_message,
                quet_an_toan=scan_security,
            )
            return {"status": "ok", "dataset": dataset_name, "detail": res}

        if not source_path or not os.path.exists(source_path):
            raise FileNotFoundError(f"Source dataset not found: {source_path}")
        commit_hash = self.datalake.nhap_du_lieu(
            duong_dan_nguon=source_path,
            ten_dataset=dataset_name,
            tin_nhan_commit=commit_message,
        )
        return {"status": "ok", "dataset": dataset_name, "commit": commit_hash}

    def load_sample_to_datalake(self, sample_name: str = "uit_vsfc") -> Dict[str, Any]:
        data = self.datalake.tai_bo_mau(sample_name)
        records = data if isinstance(data, list) else [{"data": str(data)}]
        ds_name = f"sample_{sample_name}.jsonl"
        res = self.datalake.nhap_danh_sach(
            records,
            ten_dataset=ds_name,
            tin_nhan_commit=f"Loaded built-in sample {sample_name}",
            quet_an_toan=True,
        )
        return {
            "status": "ok",
            "sample": sample_name,
            "dataset": ds_name,
            "count": len(records),
            "preview": records[:10],
            "detail": res,
        }

    def restore_dvc_version(self, dataset_name: str, commit_hash: str) -> Dict[str, Any]:
        res = self.datalake.phuc_hoi_phien_ban(dataset_name, commit_hash)
        return {"status": "ok", "dataset": dataset_name, "commit": commit_hash, "detail": res}

    def preview_dataset(
        self,
        file_path: Optional[str] = None,
        hf_id: Optional[str] = None,
        limit: int = 50,
    ) -> Dict[str, Any]:
        rows: List[Dict[str, Any]] = []
        columns: List[str] = []
        total_rows = 0

        if file_path:
            path = Path(file_path)
            if not path.exists():
                raise FileNotFoundError(f"Dataset file not found: {file_path}")
            suffix = path.suffix.lower()
            if suffix == ".csv":
                with open(path, "r", encoding="utf-8", newline="") as f:
                    reader = csv.DictReader(f)
                    columns = list(reader.fieldnames or [])
                    for row in reader:
                        total_rows += 1
                        if len(rows) < limit:
                            rows.append(dict(row))
            elif suffix == ".jsonl":
                with open(path, "r", encoding="utf-8") as f:
                    for line in f:
                        line = line.strip()
                        if not line:
                            continue
                        total_rows += 1
                        if len(rows) < limit:
                            try:
                                obj = json.loads(line)
                                rows.append(obj if isinstance(obj, dict) else {"value": obj})
                            except json.JSONDecodeError:
                                rows.append({"_corrupt_line": line})
            elif suffix == ".json":
                with open(path, "r", encoding="utf-8") as f:
                    parsed = json.load(f)
                items = parsed if isinstance(parsed, list) else parsed.get("data", [parsed])
                total_rows = len(items)
                rows = [x if isinstance(x, dict) else {"value": x} for x in items[:limit]]
            else:
                with open(path, "r", encoding="utf-8") as f:
                    lines = [ln.strip() for ln in f if ln.strip()]
                total_rows = len(lines)
                rows = [{"text": ln} for ln in lines[:limit]]
            if not columns and rows:
                seen: List[str] = []
                for r in rows:
                    for k in r.keys():
                        if k not in seen:
                            seen.append(k)
                columns = seen
        elif hf_id:
            items = self.datalake.tai_tu_huggingface(
                hf_id,
                split="train",
                gioi_han=max(limit, 100),
                che_do_offline=self.config.offline_mode,
            )
            if isinstance(items, list):
                total_rows = len(items)
                rows = [x if isinstance(x, dict) else {"value": x} for x in items[:limit]]
                if rows:
                    columns = list(rows[0].keys())
        else:
            raise ValueError("Provide either file_path or hf_id.")

        return {
            "total_rows": total_rows,
            "columns": columns,
            "rows": rows,
        }

    # ------------------------------------------------------------------
    # Diagnostics, Data Defense (Backdoor/PII/Trojan/CDR) & Cleaning
    # ------------------------------------------------------------------
    def _parse_jsonl_lines(self, lines: List[str]) -> Dict[str, Any]:
        total_rows = 0
        invalid_rows = 0
        duplicates = 0
        est_tokens = 0
        hashes = set()
        valid_records: List[Dict[str, Any]] = []
        pii_hits = 0
        trojan_hits = 0

        for raw_line in lines:
            if not raw_line.strip():
                continue
            total_rows += 1
            try:
                data = json.loads(raw_line)
                if not isinstance(data, dict):
                    invalid_rows += 1
                    continue
                if (
                    "messages" not in data
                    and "prompt" not in data
                    and "instruction" not in data
                    and "text" not in data
                ):
                    invalid_rows += 1
                    continue

                content_str = json.dumps(data, sort_keys=True, ensure_ascii=False)
                h = hash(content_str)
                if h in hashes:
                    duplicates += 1
                else:
                    hashes.add(h)

                _, has_trojan = CongChatLuongDauVao.loai_bo_unicode_trojan(content_str)
                if has_trojan:
                    trojan_hits += 1
                leaks = DataSanitizer.quet_ro_ri(content_str)
                if leaks:
                    pii_hits += 1

                words = len(content_str.split())
                est_tokens += int(words * 1.3)
                valid_records.append(data)
            except json.JSONDecodeError:
                invalid_rows += 1

        # Run vietnamese-ai Data Defense (Sleeper Backdoor / Split-Payload)
        defense_report: Dict[str, Any] = {}
        poison_count = 0
        if valid_records:
            try:
                cleaned_items, defense_report = PhongThuDuLieu.quet_va_lam_sach_dataset(
                    valid_records,
                    an_pii=False,
                    loai_bo_mau_doc=True,
                )
                poison_count = int(
                    defense_report.get("so_mau_dau_doc_bi_loai", max(0, len(valid_records) - len(cleaned_items))) or 0
                )
            except ValueError as exc:
                # Raised when 100% of samples were flagged as poisoned
                poison_count = len(valid_records)
                defense_report = {"an_toan": False, "warning": str(exc), "so_mau_dau_doc_bi_loai": poison_count}
            except Exception as exc:
                defense_report = {"warning": str(exc)}

        return {
            "total_rows": total_rows,
            "valid_rows": total_rows - invalid_rows,
            "invalid_rows": invalid_rows,
            "duplicates": duplicates,
            "est_tokens": est_tokens,
            "pii_hits": pii_hits,
            "trojan_hits": trojan_hits,
            "poison_count": poison_count,
            "defense_report": defense_report,
        }

    @staticmethod
    def _load_dataset_lines_as_jsonl(file_path: str) -> List[str]:
        """Load JSONL, JSON (array/object), or CSV files into normalized JSONL strings."""
        ext = Path(file_path).suffix.lower()
        with open(file_path, "r", encoding="utf-8", errors="replace") as f:
            if ext == ".csv":
                reader = csv.DictReader(f)
                return [json.dumps(dict(r), ensure_ascii=False) for r in reader]
            if ext == ".json":
                parsed = json.load(f)
                if isinstance(parsed, list):
                    return [json.dumps(item, ensure_ascii=False) for item in parsed]
                if isinstance(parsed, dict):
                    return [json.dumps(parsed, ensure_ascii=False)]
                return []
            return f.readlines()

    def analyze_dataset(self, file_path: str) -> str:
        """Analyze a JSONL/JSON/CSV dataset and return a Markdown Health & Security Report."""
        if not os.path.exists(file_path):
            return f"❌ Error: File {file_path} does not exist."
        try:
            lines = self._load_dataset_lines_as_jsonl(file_path)
            stats = self._parse_jsonl_lines(lines)
            report = "### 📊 Dataset Health & Data Defense Report\n\n"
            report += f"- **Total Rows:** {stats['total_rows']}\n"
            report += f"- **Valid Rows:** {stats['valid_rows']}\n"
            report += f"- **Invalid/Corrupt Rows:** {stats['invalid_rows']} ⚠️\n"
            report += f"- **Exact Duplicates:** {stats['duplicates']} ♻️\n"
            report += f"- **PII / Secret Rows Detected:** {stats['pii_hits']} 🔒\n"
            report += f"- **Unicode Trojan Bidi Rows:** {stats['trojan_hits']} 🛡️\n"
            report += f"- **Poisoned / Backdoor Samples:** {stats['poison_count']} ☣️\n"
            report += f"- **Estimated Total Tokens:** ~{stats['est_tokens']:,}\n"

            has_issues = (
                stats["duplicates"] > 0
                or stats["invalid_rows"] > 0
                or stats["poison_count"] > 0
                or stats["trojan_hits"] > 0
            )
            if has_issues:
                report += "\n> **Recommendation:** Use **Clean & Defend Dataset** before training to protect model safety and save VRAM."
            else:
                report += "\n> **Status:** 🟢 Dataset is healthy and passed Data Defense!"
            return report
        except Exception as exc:
            return f"❌ Error during analysis: {exc}"

    def scan_dataset_content(self, content: str, fmt: str = "jsonl") -> Dict[str, Any]:
        lines = content.splitlines()
        if fmt.lower() == "csv":
            reader = csv.DictReader(lines)
            jsonl_lines = [json.dumps(dict(r), ensure_ascii=False) for r in reader]
            stats = self._parse_jsonl_lines(jsonl_lines)
        else:
            stats = self._parse_jsonl_lines(lines)
        return stats

    def scan_and_disarm_image(self, image_base64: str) -> Dict[str, Any]:
        payload = image_base64.split(",", 1)[1] if "," in image_base64 else image_base64
        raw = base64.b64decode(payload)
        scan = self.image_shield.quet_anh(raw, chan_khi_nguy_hiem=False)
        return {"scan": scan, "bytes": len(raw)}

    def _sanitize_value(self, obj: Any, mask_pii: bool, strip_trojan: bool) -> Any:
        if isinstance(obj, str):
            out = obj
            if strip_trojan:
                out, _ = CongChatLuongDauVao.loai_bo_unicode_trojan(out)
            if mask_pii:
                out = DataSanitizer.lam_sach(out)
            return out
        if isinstance(obj, list):
            return [self._sanitize_value(x, mask_pii, strip_trojan) for x in obj]
        if isinstance(obj, dict):
            return {k: self._sanitize_value(v, mask_pii, strip_trojan) for k, v in obj.items()}
        return obj

    def clean_dataset(
        self,
        file_path: str,
        output_path: str,
        remove_dups: bool = True,
        remove_short: bool = True,
        mask_pii: bool = True,
        strip_trojan: bool = True,
        remove_poison: bool = True,
    ) -> str:
        if not os.path.exists(file_path):
            return f"❌ Error: File {file_path} does not exist."
        try:
            out_dir = os.path.dirname(output_path)
            if out_dir:
                os.makedirs(out_dir, exist_ok=True)

            hashes = set()
            candidates: List[Dict[str, Any]] = []
            dropped_dups = 0
            dropped_short = 0
            dropped_invalid = 0

            raw_lines = self._load_dataset_lines_as_jsonl(file_path)
            for line in raw_lines:
                if not line.strip():
                    continue
                try:
                    data = json.loads(line)
                    if not isinstance(data, dict):
                        dropped_invalid += 1
                        continue
                    content_str = json.dumps(data, sort_keys=True, ensure_ascii=False)
                    if remove_dups:
                        h = hash(content_str)
                        if h in hashes:
                            dropped_dups += 1
                            continue
                        hashes.add(h)
                    if remove_short and len(content_str.split()) < 5:
                        dropped_short += 1
                        continue
                    data = self._sanitize_value(data, mask_pii=mask_pii, strip_trojan=strip_trojan)
                    candidates.append(data)
                except json.JSONDecodeError:
                    dropped_invalid += 1

            dropped_poison = 0
            final_rows = candidates
            if remove_poison and candidates:
                try:
                    cleaned_list, _ = PhongThuDuLieu.quet_va_lam_sach_dataset(
                        candidates,
                        an_pii=mask_pii,
                        loai_bo_mau_doc=True,
                    )
                    if isinstance(cleaned_list, list):
                        dropped_poison = max(0, len(candidates) - len(cleaned_list))
                        final_rows = cleaned_list
                except ValueError:
                    dropped_poison = len(candidates)
                    final_rows = []
                except Exception:
                    pass

            with open(output_path, "w", encoding="utf-8") as fout:
                for row in final_rows:
                    fout.write(json.dumps(row, ensure_ascii=False) + "\n")

            return (
                "### ✨ Cleaning & Defense Complete\n\n"
                f"- **Rows Kept:** {len(final_rows)}\n"
                f"- **Duplicates Removed:** {dropped_dups}\n"
                f"- **Short/Invalid Removed:** {dropped_short + dropped_invalid}\n"
                f"- **Poison/Backdoor Removed:** {dropped_poison}\n"
                f"- **PII Masked:** {'Yes (DataSanitizer)' if mask_pii else 'No'}\n"
                f"- **Saved to:** `{output_path}`"
            )
        except Exception as exc:
            return f"❌ Error during cleaning: {exc}"

    # ------------------------------------------------------------------
    # Multi-Provider LLM Wrappers & Data Synthesis (SinhDuLieuTuDong)
    # ------------------------------------------------------------------
    def fetch_llm_models(self, provider: str, api_key: str = "") -> List[str]:
        prov = provider.lower()
        if "gemini" in prov:
            if not api_key:
                return ["gemini-2.5-flash", "gemini-2.0-flash", "gemini-1.5-pro"]
            try:
                import httpx

                url = "https://generativelanguage.googleapis.com/v1beta/models"
                resp = httpx.get(url, headers={"x-goog-api-key": api_key}, timeout=10.0)
                if resp.status_code == 200:
                    models = []
                    for m in resp.json().get("models", []):
                        if "generateContent" in m.get("supportedGenerationMethods", []):
                            name = m.get("name", "").replace("models/", "")
                            if "gemini" in name.lower():
                                models.append(name)
                    if models:
                        return models
            except Exception:
                pass
            return ["gemini-2.5-flash", "gemini-2.0-flash", "gemini-1.5-pro"]
        if "openai" in prov:
            return ["gpt-4o", "gpt-4o-mini", "gpt-4.1-mini"]
        if "ollama" in prov:
            try:
                ow = OllamaWrapper(che_do_offline=self.config.offline_mode)
                models = ow.danh_sach_mo_hinh()
                if models:
                    return models
            except Exception:
                pass
            return ["qwen2.5:7b", "llama3.1:8b", "vistral:7b"]
        if "vllm" in prov:
            return ["Qwen/Qwen2.5-7B-Instruct"]
        return ["local-augmenter"]

    def build_llm_wrapper(
        self,
        provider: str,
        api_key: str = "",
        model_name: str = "gemini-2.0-flash",
        base_url: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 1024,
    ) -> Any:
        prov = provider.lower()
        if "gemini" in prov:
            return GeminiWrapper(
                api_key=api_key,
                model=model_name,
                max_tokens=max_tokens,
                temperature=temperature,
            )
        if "openai" in prov:
            return OpenAIWrapper(
                api_key=api_key,
                model=model_name,
                max_tokens=max_tokens,
                temperature=temperature,
            )
        if "ollama" in prov:
            return OllamaWrapper(
                model=model_name,
                base_url=base_url or "http://localhost:11434",
                max_tokens=max_tokens,
                temperature=temperature,
                che_do_offline=self.config.offline_mode,
            )
        if "vllm" in prov:
            return VLLMWrapper(
                model=model_name,
                base_url=base_url or "http://localhost:8000/v1",
                api_key=api_key or "EMPTY",
                max_tokens=max_tokens,
                temperature=temperature,
                che_do_offline=self.config.offline_mode,
            )
        if "gguf" in prov or "llama" in prov:
            return LlamaCppWrapper(
                duong_dan_gguf=model_name,
                max_tokens=max_tokens,
                temperature=temperature,
            )
        raise ValueError(f"Unsupported LLM provider: {provider}")

    def start_synthesis_job(
        self,
        provider: str,
        api_key: str,
        model_name: str,
        topic: str,
        count: int,
        fmt: str,
        out_path: str,
        commit_to_datalake: bool = True,
    ) -> JobRecord:
        params = {
            "provider": provider,
            "model_name": model_name,
            "topic": topic,
            "count": count,
            "format": fmt,
            "out_path": out_path,
        }

        def _run(ctx: JobContext) -> Dict[str, Any]:
            ctx.log(f"Starting Data Synthesis ({count} samples) via {provider} ({model_name})...")
            out_file = Path(out_path)
            if out_file.parent and str(out_file.parent) != ".":
                out_file.parent.mkdir(parents=True, exist_ok=True)

            is_chatml = "chatml" in fmt.lower()
            records: List[Dict[str, Any]] = []

            if "offline" in provider.lower() or (not api_key and "gemini" in provider.lower()):
                ctx.log("Using vietnamese-ai TangCuongVanBan + DataLake (Offline Synthesis Mode)...")
                seed_prompts = [
                    f"Giải thích tổng quan về {topic}",
                    f"Các bước triển khai thực tiễn cho {topic}",
                    f"Những rủi ro và cách kiểm định an toàn khi áp dụng {topic}",
                    f"So sánh các phương pháp tối ưu liên quan đến {topic}",
                ]
                for idx in range(max(1, int(count))):
                    if ctx.is_cancelled:
                        break
                    instr = f"{seed_prompts[idx % len(seed_prompts)]} (mẫu #{idx + 1})"
                    base_out = (
                        f"Phân tích chuyên sâu về {topic}: Bước 1 xác định mục tiêu, "
                        f"Bước 2 kiểm định dữ liệu an toàn, Bước 3 đánh giá định lượng và triển khai."
                    )
                    try:
                        aug = self.augmenter.tang_cuong(base_out)
                        out_txt = str(aug[0]) if isinstance(aug, list) and aug else str(aug)
                    except Exception:
                        out_txt = base_out
                    if is_chatml:
                        records.append(
                            {
                                "messages": [
                                    {"role": "user", "content": instr},
                                    {"role": "assistant", "content": out_txt},
                                ]
                            }
                        )
                    else:
                        records.append({"instruction": instr, "input": "", "output": out_txt})
                    ctx.update(progress=((idx + 1) / max(1, count)) * 90.0)
            else:
                wrapper = self.build_llm_wrapper(provider, api_key=api_key, model_name=model_name)
                generated_count = 0
                attempts = 0
                consecutive_failures = 0
                max_attempts = max(6, int(count) * 2)
                max_consecutive_failures = 4
                while (
                    generated_count < count
                    and not ctx.is_cancelled
                    and attempts < max_attempts
                    and consecutive_failures < max_consecutive_failures
                ):
                    attempts += 1
                    batch = min(5, count - generated_count)
                    schema_hint = (
                        'a pure JSON array of objects with "messages": [{"role":"user","content":"..."},{"role":"assistant","content":"..."}]'
                        if is_chatml
                        else 'a pure JSON array of objects with "instruction", "input", and "output"'
                    )
                    prompt = (
                        f"Generate {batch} diverse, high-quality training examples in Vietnamese/English "
                        f"for topic: '{topic}'. Return ONLY {schema_hint}. No markdown fences."
                    )
                    try:
                        raw_text = wrapper.sinh_van_ban(prompt)
                        cleaned = str(raw_text or "").replace("```json", "").replace("```", "").strip()
                        try:
                            batch_items = json.loads(cleaned)
                        except json.JSONDecodeError:
                            # Attempt to recover a JSON array wrapped in extra prose
                            start_idx = cleaned.find("[")
                            end_idx = cleaned.rfind("]")
                            if start_idx != -1 and end_idx > start_idx:
                                batch_items = json.loads(cleaned[start_idx : end_idx + 1])
                            else:
                                raise
                        if not isinstance(batch_items, list):
                            batch_items = [batch_items]
                        added = 0
                        for item in batch_items:
                            if isinstance(item, dict):
                                records.append(item)
                                generated_count += 1
                                added += 1
                                if generated_count >= count:
                                    break
                        if added == 0:
                            consecutive_failures += 1
                            ctx.log(
                                f"⚠️ Batch attempt {attempts} returned 0 valid objects "
                                f"({consecutive_failures}/{max_consecutive_failures})."
                            )
                        else:
                            consecutive_failures = 0
                            ctx.log(f"Synthesized {generated_count}/{count} samples...")
                            ctx.update(progress=(generated_count / max(1, count)) * 90.0)
                    except Exception as exc:
                        consecutive_failures += 1
                        ctx.log(
                            f"⚠️ Batch attempt {attempts} parse/provider error "
                            f"({consecutive_failures}/{max_consecutive_failures}): {exc}"
                        )
                if generated_count < count and not ctx.is_cancelled:
                    ctx.log(
                        f"⚠️ Stopped early after {attempts} attempts with {generated_count}/{count} valid samples "
                        "(preserved all valid records)."
                    )

            with open(out_file, "w", encoding="utf-8") as f:
                for rec in records:
                    f.write(json.dumps(rec, ensure_ascii=False) + "\n")

            dvc_info = None
            if commit_to_datalake and records:
                try:
                    dvc_info = self.datalake.nhap_danh_sach(
                        records,
                        ten_dataset=out_file.name,
                        tin_nhan_commit=f"Synthesized {len(records)} samples ({topic[:40]})",
                        quet_an_toan=True,
                    )
                except Exception as exc:
                    ctx.log(f"DataLake commit skipped: {exc}")

            ctx.log(f"✅ Synthesis complete: {len(records)} samples saved to {out_file}")
            return {
                "samples": len(records),
                "out_path": str(out_file),
                "dvc": dvc_info,
            }

        return self.jobs.submit("synthesis", f"Synthesize {count} samples ({provider})", _run, params=params)

    # ------------------------------------------------------------------
    # Data Recipes: Raw Documents (PDF/TXT/MD/CSV) -> Fine-Tuning JSONL
    # ------------------------------------------------------------------
    @staticmethod
    def _extract_document_text(source_path: str) -> str:
        path = Path(source_path)
        if not path.exists():
            raise FileNotFoundError(f"Document not found: {source_path}")
        suffix = path.suffix.lower()
        if suffix == ".pdf":
            try:
                from pypdf import PdfReader

                reader = PdfReader(str(path))
                return "\n\n".join((p.extract_text() or "").strip() for p in reader.pages if (p.extract_text() or "").strip())
            except Exception:
                try:
                    from vietnamese_ai.rag.document_loaders import DocTaiLieu

                    docs = DocTaiLieu().doc_file(str(path))
                    return "\n\n".join(str(d.get("noi_dung", d)) if isinstance(d, dict) else str(d) for d in docs)
                except Exception:
                    return path.read_bytes().decode("utf-8", errors="ignore")
        if suffix == ".csv":
            lines: List[str] = []
            with open(path, "r", encoding="utf-8", newline="") as f:
                for row in csv.DictReader(f):
                    lines.append(" | ".join(f"{k}: {v}" for k, v in row.items() if v))
            return "\n".join(lines)
        return path.read_text(encoding="utf-8", errors="ignore")

    @staticmethod
    def _chunk_text_semantic(text: str, chunk_size: int = 450, overlap: int = 60) -> List[str]:
        cleaned = "\n".join(ln.strip() for ln in text.splitlines() if ln.strip())
        if not cleaned:
            return []
        paragraphs = [p.strip() for p in cleaned.split("\n") if len(p.strip()) >= 20]
        if not paragraphs:
            paragraphs = [cleaned]

        chunks: List[str] = []
        buf = ""
        target = max(150, int(chunk_size))
        for para in paragraphs:
            if len(buf) + len(para) + 1 <= target:
                buf = f"{buf}\n{para}".strip()
            else:
                if buf:
                    chunks.append(buf)
                if len(para) > target:
                    step = max(100, target - overlap)
                    for i in range(0, len(para), step):
                        seg = para[i : i + target].strip()
                        if len(seg) >= 20:
                            chunks.append(seg)
                    buf = ""
                else:
                    buf = para
        if buf:
            chunks.append(buf)
        return chunks

    def build_data_recipe(
        self,
        source_text: str = "",
        source_path: str = "",
        recipe_type: str = "sft_qa",
        chunk_size: int = 450,
        max_samples: int = 30,
        mask_pii: bool = True,
        out_path: str = "outputs/dataset_recipe.jsonl",
        commit_to_datalake: bool = True,
    ) -> Dict[str, Any]:
        """Unsloth-style Data Recipe: convert raw PDF/TXT/MD/CSV documents into clean SFT/GRPO/DPO JSONL."""
        raw_text = source_text.strip()
        if not raw_text and source_path:
            raw_text = self._extract_document_text(source_path).strip()
        if not raw_text:
            raise ValueError("Provide either source_text or a valid source_path document.")

        # Strip Trojan Bidi & optionally mask PII via vietnamese-ai DataSanitizer
        raw_text, had_trojan = CongChatLuongDauVao.loai_bo_unicode_trojan(raw_text)
        pii_leaks = DataSanitizer.quet_ro_ri(raw_text)
        if mask_pii:
            raw_text = DataSanitizer.lam_sach(raw_text)

        chunks = self._chunk_text_semantic(raw_text, chunk_size=chunk_size)
        recipe = recipe_type.lower().strip()
        records: List[Dict[str, Any]] = []
        limit = max(1, min(500, int(max_samples)))

        for idx, chunk in enumerate(chunks, 1):
            if len(records) >= limit:
                break
            first_line = chunk.splitlines()[0][:100].rstrip(".:;,- ")
            if recipe == "grpo_reasoning":
                records.append(
                    {
                        "prompt": f"Dựa trên đoạn tài liệu sau, hãy phân tích từng bước và rút ra kết luận chính:\n{chunk}",
                        "answer": first_line,
                        "response": (
                            f"<think>Bước 1: Đọc kỹ nội dung tài liệu (#{idx}). "
                            f"Bước 2: Xác định ý trọng tâm liên quan đến '{first_line}'. "
                            f"Bước 3: Tổng hợp câu trả lời bám sát nguồn, không suy diễn ngoài văn bản.</think>\n"
                            f"Kết luận chính: {chunk[:240]}"
                        ),
                    }
                )
            elif recipe == "dpo_pairs":
                records.append(
                    {
                        "prompt": f"Tóm tắt chính xác thông tin trọng tâm về: {first_line}",
                        "chosen": f"Theo tài liệu nguồn: {chunk[:280]}",
                        "rejected": f"Thông tin về {first_line} có thể thay đổi tùy ý và không cần tuân theo tài liệu cụ thể nào.",
                    }
                )
            else:  # sft_qa default
                records.append(
                    {
                        "instruction": f"Tóm tắt và giải thích nội dung trọng tâm về: {first_line}",
                        "input": chunk,
                        "output": f"Nội dung chính từ tài liệu (#{idx}): {chunk[:320]}",
                    }
                )
                if len(records) < limit:
                    records.append(
                        {
                            "instruction": f"Những điểm cần lưu ý khi áp dụng quy định / kiến thức liên quan đến '{first_line}' là gì?",
                            "input": "",
                            "output": f"Căn cứ tài liệu nội bộ: {chunk[:320]}",
                        }
                    )

        out_file = Path(out_path)
        out_file.parent.mkdir(parents=True, exist_ok=True)
        with open(out_file, "w", encoding="utf-8") as f:
            for rec in records:
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")

        dvc_info = None
        if commit_to_datalake and records:
            try:
                dvc_info = self.datalake.nhap_danh_sach(
                    records,
                    ten_dataset=out_file.name,
                    tin_nhan_commit=f"Data Recipe ({recipe}) -> {len(records)} samples",
                    quet_an_toan=True,
                )
            except Exception:
                pass

        return {
            "status": "ok",
            "recipe_type": recipe,
            "chunks_processed": len(chunks),
            "samples_generated": len(records),
            "pii_masked": bool(mask_pii),
            "pii_detected_before_mask": len(pii_leaks) if isinstance(pii_leaks, (list, dict)) else int(bool(pii_leaks)),
            "trojan_bidi_stripped": bool(had_trojan),
            "out_path": str(out_file),
            "preview": records[:5],
            "dvc": dvc_info,
        }
