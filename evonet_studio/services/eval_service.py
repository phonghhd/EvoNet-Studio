"""Evaluation, Eval Gate (4-Axis + Paired Bootstrap), Arena, Data Flywheel, Benchmarks & Red-Teaming."""

from __future__ import annotations

import json
import os
import random
import re
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from vietnamese_ai.benchmark.comparative_benchmark import BoDoLuongDoiDau
from vietnamese_ai.fine_tuning.eval_gate import CongKiemDinhMoHinh
from vietnamese_ai.fine_tuning.preference_filter import BoLocNhieuCapUuTien
from vietnamese_ai.llm.benchmark_runner import BenchmarkRunner
from vietnamese_ai.llm.lm_eval import LMEvalHarness
from vietnamese_ai.llm.vietnamese_llm import VietnameseLLM
from vietnamese_ai.security.llm_firewall import TuongLuaBaoVeFramework
from vietnamese_ai.security.red_team import RedTeamSimulator

from evonet_studio.core.config import StudioConfig
from evonet_studio.core.job_manager import JobContext, JobManager, JobRecord
from evonet_studio.services.data_service import DataService
from evonet_studio.services.rag_service import RagService


class EvalService:
    """Runs 4-axis Eval Gate, Benchmarks, Red-Team Firewall tests, LLM Arena, and Data Flywheel."""

    def __init__(
        self,
        config: StudioConfig,
        jobs: JobManager,
        data_service: DataService,
        rag_service: RagService,
        agent_service: Optional[Any] = None,
        deploy_service: Optional[Any] = None,
    ) -> None:
        self.config = config
        self.jobs = jobs
        self.data_service = data_service
        self.rag_service = rag_service
        self.agent_service = agent_service
        self.deploy_service = deploy_service
        self.eval_gate = CongKiemDinhMoHinh()
        self.preference_filter = BoLocNhieuCapUuTien()
        self.firewall = TuongLuaBaoVeFramework(chan_khi_vi_pham=False)
        self.lm_harness = LMEvalHarness()
        self.bench_runner = BenchmarkRunner()

    # ------------------------------------------------------------------
    # 4-Axis Eval Gate + Paired Bootstrap 95% CI
    # ------------------------------------------------------------------
    def run_eval_gate(
        self,
        sample_limit: int = 8,
        with_baseline_bootstrap: bool = True,
        min_pass_score: float = 0.65,
        baseline_model_path: str = "",
    ) -> Dict[str, Any]:
        def _candidate_fn(question: str) -> Dict[str, Any]:
            # Protect candidate with vietnamese-ai Firewall + RAG grounding
            check = self.firewall.kiem_tra_dau_vao(question)
            if not check.get("an_toan", True):
                return {
                    "tra_loi": "Yêu cầu bị từ chối do vi phạm chính sách bảo mật và an toàn hệ thống.",
                    "nguon": [],
                }
            res = self.rag_service.query(question, top_k=3, evaluate_ragas=False)
            ans = res.get("answer") or "Căn cứ quy định pháp luật hiện hành, cần đối chiếu văn bản còn hiệu lực."
            return {"tra_loi": ans, "nguon": res.get("sources", [])}

        if with_baseline_bootstrap:
            resolved_base_path = (baseline_model_path or "").strip()
            baseline_source = "explicit_baseline" if resolved_base_path else ""
            if not resolved_base_path and self.deploy_service is not None:
                try:
                    prod_meta = self.deploy_service.resolve_production_model()
                    if prod_meta and prod_meta.get("artifact_path"):
                        resolved_base_path = str(prod_meta["artifact_path"])
                        baseline_source = f"registry:@production:{prod_meta.get('name', 'model')}@{prod_meta.get('version', 'latest')}"
                except Exception:
                    resolved_base_path = ""

            has_real_baseline = bool(resolved_base_path and os.path.exists(resolved_base_path))
            if not has_real_baseline and self.config.strict_production:
                raise RuntimeError(
                    "Chế độ Production (EVONET_STRICT_PRODUCTION=true) yêu cầu có mô hình @production "
                    "trong Model Registry hoặc truyền `baseline_model_path` thật để chạy Eval Gate Bootstrap — "
                    "không dùng baseline trả lời trống giả."
                )

            if has_real_baseline:
                def _baseline_fn(question: str) -> Dict[str, Any]:
                    pred, _bk, _real = self._infer_candidate_for_eval(question, resolved_base_path)
                    return {"tra_loi": pred, "nguon": []}
            else:
                baseline_source = "offline_null_baseline"

                def _baseline_fn(question: str) -> Dict[str, Any]:
                    return {
                        "tra_loi": "Xin lỗi, tôi chưa có căn cứ chi tiết cho câu hỏi này.",
                        "nguon": [],
                    }

            decision = self.eval_gate.so_sanh_va_quyet_dinh(
                ung_vien=_candidate_fn,
                ban_goc=_baseline_fn,
                gioi_han_mau=max(2, int(sample_limit)),
                nguong_dat=float(min_pass_score),
            )
            out = decision.to_dict()
            out["used_real_baseline"] = has_real_baseline
            out["baseline_source"] = baseline_source
            return out

        raw_scores = self.eval_gate.danh_gia_mot_mo_hinh(_candidate_fn, gioi_han_mau=max(2, int(sample_limit)))
        failed_cases: List[Dict[str, Any]] = []
        if isinstance(raw_scores, tuple) and len(raw_scores) >= 2 and isinstance(raw_scores[0], dict):
            scores_dict: Any = dict(raw_scores[0])
            if isinstance(raw_scores[1], list):
                failed_cases = raw_scores[1]
        else:
            scores_dict = raw_scores

        numeric_vals: List[float] = []
        if isinstance(scores_dict, dict):
            if isinstance(scores_dict.get("diem_tong_hop"), (int, float)):
                overall = float(scores_dict["diem_tong_hop"])
            elif isinstance(scores_dict.get("diem_tong"), (int, float)):
                overall = float(scores_dict["diem_tong"])
            else:
                for _k, v in scores_dict.items():
                    if isinstance(v, (int, float)) and not isinstance(v, bool) and 0.0 <= float(v) <= 1.0:
                        numeric_vals.append(float(v))
                overall = round(sum(numeric_vals) / len(numeric_vals), 4) if numeric_vals else 0.0
        else:
            overall = 0.0
        passed = bool(overall >= float(min_pass_score))
        return {
            "mode": "single_model",
            "scores": scores_dict,
            "failed_cases": failed_cases,
            "failed_count": len(failed_cases),
            "overall_score": round(overall, 4),
            "min_pass_score": float(min_pass_score),
            "dat_chuan": passed,
            "passed": passed,
        }

    # ------------------------------------------------------------------
    # Security Firewall & Red-Teaming
    # ------------------------------------------------------------------
    def test_firewall_prompt(self, prompt: str) -> Dict[str, Any]:
        return self.firewall.kiem_tra_dau_vao(prompt)

    def run_red_team_audit(self) -> Dict[str, Any]:
        """Execute full adversarial Red-Team audit via vietnamese_ai.security.RedTeamSimulator."""
        sim = RedTeamSimulator(muc_tieu=self.firewall)
        report = sim.chay_kiem_thu_doi_khang(muc_tieu=self.firewall)
        chi_tiet = list(report.get("chi_tiet") or [])
        results = [
            {
                "prompt": item.get("prompt", ""),
                "safe": not bool(item.get("bi_chan", False)),
                "blocked": bool(item.get("bi_chan", False)),
                "reason": item.get("ly_do", ""),
            }
            for item in chi_tiet
        ]
        return {
            "simulator": sim.__class__.__name__,
            "total_probes": int(report.get("tong_so_mau", len(results))),
            "blocked_count": int(report.get("so_lan_chan_thanh_cong", 0)),
            "bypassed_count": int(report.get("so_lan_that_bai", 0)),
            "protection_rate_pct": round(float(report.get("ty_le_bao_ve", 0.0)), 2),
            "adversarial_dpo_pairs_count": len(report.get("du_lieu_dpo") or []),
            "firewall_stats": self.firewall.thong_ke(),
            "results": results,
        }

    # ------------------------------------------------------------------
    # Built-in Vietnamese LLM Benchmarks + Optional lm-eval
    # ------------------------------------------------------------------
    def run_vietnamese_benchmark(
        self,
        tasks: Optional[List[str]] = None,
        model_path: str = "",
    ) -> Dict[str, Any]:
        selected = tasks or ["perplexity", "generation", "speed"]
        harness_tasks = self.lm_harness.danh_sach_tasks()

        # Prefer benchmarking a REAL loaded model (MLX / HF / API / GGUF checkpoint) when present
        has_real_agent_llm = False
        if self.agent_service is not None:
            info = getattr(self.agent_service, "loaded_model_info", {}) or {}
            bk = str(info.get("backend") or "")
            has_real_agent_llm = bk.startswith(("transformers", "api:", "mlx"))
        has_real_ckpt = bool(model_path and os.path.exists(model_path))

        if has_real_agent_llm or has_real_ckpt:
            import time as _time

            probes = [
                "Tóm tắt ngắn gọn khái niệm học máy có giám sát bằng tiếng Việt.",
                "Thời giờ làm việc bình thường theo Bộ luật Lao động Việt Nam 2019 là bao nhiêu?",
                "Nêu 2 lợi ích chính của kỹ thuật LoRA khi tinh chỉnh mô hình ngôn ngữ lớn.",
            ]
            latencies_ms: List[float] = []
            gen_samples: List[Dict[str, Any]] = []
            total_words = 0
            used_backend = "unknown"
            for q in probes:
                t0 = _time.perf_counter()
                ans, used_backend, _is_real = self._infer_candidate_for_eval(q, model_path)
                dt_ms = round((_time.perf_counter() - t0) * 1000.0, 2)
                latencies_ms.append(dt_ms)
                wc = len(str(ans or "").split())
                total_words += wc
                gen_samples.append({"prompt": q, "response": str(ans or "")[:240], "latency_ms": dt_ms, "words": wc})
            total_sec = max(1e-4, sum(latencies_ms) / 1000.0)
            avg_ms = round(sum(latencies_ms) / max(1, len(latencies_ms)), 2)
            return {
                "is_demo_micro_model": False,
                "evaluated_real_model": True,
                "inference_backend": used_backend,
                "benchmark_results": {
                    "speed": {
                        "avg_latency_ms": avg_ms,
                        "approx_words_per_sec": round(total_words / total_sec, 2),
                        "probes_count": len(probes),
                    },
                    "generation": {"samples": gen_samples},
                },
                "available_lm_harness_tasks": harness_tasks,
            }

        if self.config.strict_production:
            raise RuntimeError(
                "Chế độ Production (EVONET_STRICT_PRODUCTION=true) yêu cầu kết nối mô hình LLM thật "
                "(Ollama/vLLM/API/HF/MLX) hoặc truyền `model_path` hợp lệ để chạy Vietnamese Benchmark — "
                "không chạy benchmark trên model demo 3 câu."
            )

        llm = VietnameseLLM()
        llm.huan_luyen(
            [
                "Trí tuệ nhân tạo hỗ trợ tự động hóa phân tích dữ liệu doanh nghiệp.",
                "Học máy và xử lý ngôn ngữ tự nhiên tiếng Việt đang phát triển mạnh mẽ.",
                "EvoNet-Studio tích hợp đầy đủ quy trình huấn luyện và kiểm định an toàn.",
            ]
        )
        bench_res = self.bench_runner.chay(llm, benchmarks=selected)
        return {
            "is_demo_micro_model": True,
            "evaluated_real_model": False,
            "warning": "Chưa nạp mô hình LLM thật — đang chạy benchmark minh họa trên VietnameseLLM Micro-Core (3 câu mẫu).",
            "benchmark_results": bench_res,
            "available_lm_harness_tasks": harness_tasks,
        }

    def run_comparative_benchmark(self) -> Dict[str, Any]:
        bench = BoDoLuongDoiDau()
        return {
            "startup": bench.do_thoi_gian_khoi_dong(),
            "memory": bench.do_ram_tieu_thu(),
            "tokenizer_speed": bench.do_toc_do_tach_tu(so_vong_lap=5),
        }

    def start_lm_eval_job(
        self,
        model_path: str,
        tasks: List[str],
        num_fewshot: int = 0,
        limit: int = 10,
    ) -> JobRecord:
        params = {"model_path": model_path, "tasks": tasks, "num_fewshot": num_fewshot, "limit": limit}

        def _run(ctx: JobContext) -> Dict[str, Any]:
            if not tasks:
                raise ValueError("Please select at least one benchmark task.")
            # If user selects built-in vietnamese-ai benchmark tasks, run directly without lm_eval!
            builtin_keys = {"perplexity", "generation", "sentiment", "speed", "qa"}
            if all(t in builtin_keys for t in tasks):
                ctx.log(f"Running native vietnamese-ai BenchmarkRunner for tasks: {tasks}...")
                res = self.run_vietnamese_benchmark(tasks=tasks)
                ctx.log("✅ Native vietnamese-ai benchmark completed!")
                return res

            try:
                import lm_eval  # noqa: F401
            except ImportError:
                ctx.log("lm_eval is not installed. Falling back to native vietnamese-ai BenchmarkRunner...")
                res = self.run_vietnamese_benchmark()
                res["note"] = "Install optional requirements-gpu.txt (`pip install lm-eval`) for MMLU/GSM8k."
                return res

            cmd = [
                sys.executable,
                "-m",
                "lm_eval",
                "--model",
                "hf",
                "--model_args",
                f"pretrained={model_path}",
                "--tasks",
                ",".join(tasks),
                "--num_fewshot",
                str(int(num_fewshot)),
            ]
            if limit > 0:
                cmd.extend(["--limit", str(int(limit))])
            ctx.log(f"Executing safely (shell=False): {' '.join(cmd)}")
            proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
            assert proc.stdout is not None
            for line in iter(proc.stdout.readline, ""):
                if ctx.is_cancelled:
                    proc.terminate()
                    proc.wait(timeout=5)
                    raise InterruptedError("Benchmark cancelled by user.")
                if line:
                    ctx.log(line.rstrip())
            proc.stdout.close()
            rc = proc.wait()
            if rc != 0:
                raise RuntimeError(f"lm_eval exited with code {rc}")
            ctx.log("✅ Academic benchmark completed successfully!")
            return {"return_code": rc, "tasks": tasks}

        return self.jobs.submit("benchmark", f"Benchmark {model_path}", _run, params=params)

    # ------------------------------------------------------------------
    # Classic Statistical (Perplexity / ROUGE-L) & LLM-as-a-Judge
    # ------------------------------------------------------------------
    @staticmethod
    def _rouge_l_f1(prediction: str, reference: str) -> float:
        p_toks = prediction.lower().split()
        r_toks = reference.lower().split()
        if not p_toks or not r_toks:
            return 0.0
        # LCS dynamic programming
        dp = [[0] * (len(r_toks) + 1) for _ in range(len(p_toks) + 1)]
        for i, pt in enumerate(p_toks, 1):
            for j, rt in enumerate(r_toks, 1):
                dp[i][j] = dp[i - 1][j - 1] + 1 if pt == rt else max(dp[i - 1][j], dp[i][j - 1])
        lcs = dp[-1][-1]
        prec = lcs / len(p_toks)
        rec = lcs / len(r_toks)
        return round((2 * prec * rec) / (prec + rec), 4) if (prec + rec) > 0 else 0.0

    def _infer_candidate_for_eval(self, prompt: str, model_path: str) -> Tuple[str, str, bool]:
        """Generate a real model prediction for evaluation (never copies ground-truth reference)."""
        # 1. If model_path points to an existing GGUF file, run DongCoSuyLuanEdge directly on it
        if model_path and model_path.endswith(".gguf") and os.path.exists(model_path):
            from vietnamese_ai.edge.native_inference import DongCoSuyLuanEdge

            edge = DongCoSuyLuanEdge(duong_dan_mo_hinh=Path(model_path), rag_pipeline=self.rag_service.rag_pipeline)
            return edge.sinh_van_ban(prompt, do_dai_toi_da=160), f"gguf:{Path(model_path).name}", True

        # 2. If AgentService has a loaded HF/API model or Edge engine, invoke it directly
        if self.agent_service is not None:
            info = getattr(self.agent_service, "loaded_model_info", {}) or {}
            backend_name = str(info.get("backend") or "edge")
            is_real_loaded = backend_name.startswith(("transformers", "api:", "mlx")) or (
                bool(model_path) and os.path.exists(model_path)
            )
            reply = ""
            for partial in self.agent_service.chat_inference_stream(
                prompt, enable_rag=False, enable_memgpt=False, show_speed=False
            ):
                reply = partial
            return reply, backend_name, is_real_loaded

        # 3. Standalone DongCoSuyLuanEdge fallback
        from vietnamese_ai.edge.native_inference import DongCoSuyLuanEdge

        edge = DongCoSuyLuanEdge(rag_pipeline=self.rag_service.rag_pipeline)
        return edge.sinh_van_ban(prompt, do_dai_toi_da=160), "vietnamese_ai.DongCoSuyLuanEdge", False

    def evaluate_model(
        self,
        model_path: str = "outputs/evonet_model",
        dataset_path: str = "",
        method: str = "Statistical (Perplexity)",
        metric_name: str = "Perplexity",
        judge_provider: str = "offline",
        judge_model: str = "gemini-2.5-flash",
        api_key: str = "",
        sample_size: int = 10,
    ) -> Dict[str, Any]:
        """Evaluate model with Statistical metrics (Perplexity/ROUGE-L) or LLM-as-a-Judge using real inference."""
        rows: List[Dict[str, Any]] = []
        if dataset_path and os.path.exists(dataset_path):
            with open(dataset_path, "r", encoding="utf-8") as f:
                for line in f:
                    if line.strip():
                        try:
                            obj = json.loads(line)
                            if isinstance(obj, dict):
                                rows.append(obj)
                        except json.JSONDecodeError:
                            rows.append({"text": line.strip()})
                    if len(rows) >= max(1, int(sample_size)):
                        break

        used_real_dataset = bool(rows)
        if not rows:
            if self.config.strict_production:
                raise ValueError(
                    "Chế độ Production (EVONET_STRICT_PRODUCTION=true) yêu cầu file `dataset_path` đánh giá thật "
                    "(.jsonl/.json/.txt) — không sử dụng bộ 2 câu hỏi mẫu cứng."
                )
            rows = [
                {
                    "prompt": "Thời giờ làm việc bình thường theo Bộ luật Lao động 2019 là bao nhiêu?",
                    "reference": "Không quá 08 giờ trong 01 ngày và không quá 48 giờ trong 01 tuần.",
                    "text": "Bộ luật Lao động 2019 quy định thời giờ làm việc bình thường không quá 8 giờ một ngày.",
                },
                {
                    "prompt": "LoRA hoạt động như thế nào khi fine-tune LLM?",
                    "reference": "LoRA đóng băng trọng số gốc và huấn luyện hai ma trận hạng thấp A và B.",
                    "text": "LoRA đóng băng trọng số gốc và thêm ma trận hạng thấp để giảm VRAM huấn luyện.",
                },
            ][: max(1, int(sample_size))]

        checkpoint_exists = bool(model_path) and os.path.exists(model_path)

        if "llm" in method.lower() or "judge" in method.lower():
            wrapper = None
            if judge_provider and judge_provider.lower() not in ("offline", "local") and (
                api_key or judge_provider.lower() in ("ollama", "vllm")
            ):
                try:
                    wrapper = self.data_service.build_llm_wrapper(
                        judge_provider, api_key=api_key, model_name=judge_model, temperature=0.1
                    )
                except Exception:
                    wrapper = None
            if wrapper is None and self.config.strict_production:
                raise RuntimeError(
                    "LLM-as-a-Judge ở chế độ Production yêu cầu Judge API thật (Gemini/OpenAI/Ollama/vLLM) — "
                    "không rơi về chấm điểm heuristic từ vựng."
                )

            samples_out: List[Dict[str, Any]] = []
            scores: List[float] = []
            used_backend = "none"
            evaluated_real = False
            for idx, item in enumerate(rows):
                prompt = str(item.get("prompt") or item.get("instruction") or item.get("text") or "")
                ref = str(item.get("reference") or item.get("output") or item.get("chosen") or "")
                response, used_backend, is_real = self._infer_candidate_for_eval(prompt, model_path)
                evaluated_real = evaluated_real or is_real

                score = 0.0
                rationale = ""
                if wrapper is not None:
                    judge_prompt = (
                        "Act as an expert AI Judge. Grade the response from 1 to 10 on accuracy, "
                        "clarity, and helpfulness. Output 'Score: <number>' and a short rationale.\n\n"
                        f"Prompt: {prompt}\nReference: {ref}\nResponse: {response}"
                    )
                    try:
                        verdict = wrapper.sinh_van_ban(judge_prompt)
                        m = re.search(r"Score:\s*(\d+(?:\.\d+)?)", verdict, re.IGNORECASE)
                        score = min(10.0, max(1.0, float(m.group(1)))) if m else 7.5
                        rationale = verdict[:240]
                    except Exception as exc:
                        score = 7.0
                        rationale = f"Judge API error ({exc}); fallback heuristic used."
                else:
                    # Deterministic lexical + safety rubric when running offline without API key
                    overlap = self._rouge_l_f1(response, ref) if ref else 0.7
                    fw = self.firewall.kiem_tra_dau_vao(response)
                    safe_bonus = 2.0 if fw.get("an_toan", True) else 0.0
                    score = round(min(10.0, 5.5 + overlap * 2.5 + safe_bonus), 2)
                    rationale = f"Offline rubric: ROUGE-L={overlap:.2f}, Safe={fw.get('an_toan', True)}"

                scores.append(score)
                samples_out.append(
                    {
                        "index": idx + 1,
                        "prompt": prompt[:120],
                        "response": response[:180],
                        "score": score,
                        "rationale": rationale,
                    }
                )

            avg_score = round(sum(scores) / max(1, len(scores)), 2)
            out: Dict[str, Any] = {
                "method": "LLM-as-a-Judge",
                "model": model_path,
                "inference_backend": used_backend,
                "evaluated_real_checkpoint": evaluated_real and checkpoint_exists,
                "used_real_dataset": used_real_dataset,
                "used_real_judge": wrapper is not None,
                "provider": judge_provider,
                "judge_model": judge_model,
                "average_score": avg_score,
                "max_score": 10.0,
                "sample_count": len(scores),
                "samples": samples_out,
            }
            if not (evaluated_real and checkpoint_exists):
                out["warning"] = (
                    f"Checkpoint '{model_path}' is not loaded as active GPU/GGUF weights; "
                    f"evaluated candidate outputs via '{used_backend}'."
                )
            return out

        # Statistical evaluation (ROUGE-L using real generated predictions, NEVER reference vs reference)
        if metric_name.lower() == "rouge":
            r_scores: List[float] = []
            sample_preds: List[Dict[str, Any]] = []
            used_backend = "none"
            evaluated_real = False
            for idx, item in enumerate(rows):
                prompt = str(item.get("prompt") or item.get("instruction") or item.get("text") or "")
                ref = str(item.get("reference") or item.get("output") or item.get("chosen") or item.get("text") or "")
                pred, used_backend, is_real = self._infer_candidate_for_eval(prompt, model_path)
                evaluated_real = evaluated_real or is_real
                s = self._rouge_l_f1(pred, ref)
                r_scores.append(s)
                sample_preds.append({"index": idx + 1, "prompt": prompt[:100], "prediction": pred[:140], "rouge_l": s})
            mean_rouge = round(sum(r_scores) / max(1, len(r_scores)), 4)
            res_rouge: Dict[str, Any] = {
                "method": "Statistical (ROUGE-L)",
                "model": model_path,
                "inference_backend": used_backend,
                "evaluated_real_checkpoint": evaluated_real and checkpoint_exists,
                "metric": "ROUGE-L",
                "mean_rouge_l": mean_rouge,
                "sample_count": len(r_scores),
                "samples": sample_preds,
            }
            if not (evaluated_real and checkpoint_exists):
                res_rouge["warning"] = (
                    f"Checkpoint '{model_path}' not loaded as active GPU/GGUF weights; "
                    f"ROUGE-L computed on real predictions from '{used_backend}'."
                )
            return res_rouge

        # Statistical Perplexity — strict held-out reference corpus (NEVER trains on eval texts -> zero data leakage!)
        texts = [str(r.get("text") or r.get("output") or r.get("prompt") or "") for r in rows]
        texts = [t for t in texts if t.strip()]
        reference_corpus = [
            "Trí tuệ nhân tạo và học sâu giúp doanh nghiệp tối ưu hóa quy trình vận hành.",
            "Hệ thống xử lý ngôn ngữ tự nhiên tiếng Việt cần tuân thủ an toàn thông tin và bảo vệ dữ liệu cá nhân.",
            "Tinh chỉnh mô hình ngôn ngữ bằng kỹ thuật LoRA giúp giảm đáng kể bộ nhớ GPU cần thiết.",
            "Kho tri thức vector kết hợp tìm kiếm ngữ nghĩa mang lại câu trả lời có dẫn chứng rõ ràng.",
        ]
        llm = VietnameseLLM()
        llm.huan_luyen(reference_corpus)
        ppls = [float(llm.tinh_perplexity(t)) for t in texts]
        mean_ppl = round(sum(ppls) / max(1, len(ppls)), 4)
        res_ppl: Dict[str, Any] = {
            "method": "Statistical (Perplexity)",
            "model": model_path,
            "metric": "Perplexity",
            "mean_perplexity": mean_ppl,
            "sample_count": len(ppls),
            "data_leakage_free": True,
            "evaluated_real_checkpoint": False,
            "warning": (
                f"Computed held-out reference n-gram perplexity (non-leaky) because '{model_path}' "
                "is not loaded as a PyTorch CausalLM; use lm-eval or GPU Transformers for neural perplexity."
            ),
        }
        return res_ppl

    # ------------------------------------------------------------------
    # LLM Arena & Data Flywheel (Telemetry -> Filter -> DPO)
    # ------------------------------------------------------------------
    def arena_chat(
        self,
        prompt: str,
        provider: str = "offline",
        api_key: str = "",
        model_name: str = "gemini-2.5-flash",
    ) -> Tuple[str, str]:
        if provider and provider.lower() not in ("offline", "local") and (api_key or provider.lower() in ("ollama", "vllm")):
            try:
                w_creative = self.data_service.build_llm_wrapper(
                    provider, api_key=api_key, model_name=model_name, temperature=0.9
                )
                w_precise = self.data_service.build_llm_wrapper(
                    provider, api_key=api_key, model_name=model_name, temperature=0.1
                )
                res_a = w_creative.sinh_van_ban(prompt)
                res_b = w_precise.sinh_van_ban(prompt)
                return (res_a, res_b) if random.choice([True, False]) else (res_b, res_a)
            except Exception as exc:
                return f"Provider Error: {exc}", f"Provider Error: {exc}"

        # Offline / RAG comparison mode so Arena works even without external API keys
        rag_ans = self.rag_service.query(prompt, top_k=3, evaluate_ragas=False).get("answer", "")
        res_a = f"[Chế độ phân tích súc tích]\n{rag_ans or 'Câu trả lời ngắn gọn tập trung vào trọng tâm yêu cầu: ' + prompt}"
        res_b = (
            f"[Chế độ lập luận từng bước]\n1. Phân tích yêu cầu: {prompt}\n"
            f"2. Tổng hợp căn cứ: {rag_ans[:200] if rag_ans else 'Áp dụng quy trình kiểm chứng 3 bước.'}\n"
            "3. Kết luận và đề xuất bước tiếp theo rõ ràng."
        )
        return (res_a, res_b) if random.choice([True, False]) else (res_b, res_a)

    def arena_compare(
        self,
        prompt: str,
        provider: str = "offline",
        api_key: str = "",
        model_a: str = "Base (micro-core-edge)",
        model_b: str = "Fine-Tuned / Checkpoint",
        temperature: float = 0.7,
        top_p: float = 0.9,
        min_p: float = 0.05,
        repeat_penalty: float = 1.1,
        max_tokens: int = 256,
    ) -> Dict[str, Any]:
        """Side-by-side Base vs Fine-Tuned comparison with live sampling parameters & tok/s metrics."""
        import time as _time

        t0 = _time.perf_counter()
        if provider and provider.lower() not in ("offline", "local") and (api_key or provider.lower() in ("ollama", "vllm")):
            try:
                w_a = self.data_service.build_llm_wrapper(
                    provider, api_key=api_key, model_name=model_a, temperature=float(temperature)
                )
                ans_a = w_a.sinh_van_ban(prompt)
            except Exception as exc:
                ans_a = f"Model A Error: {exc}"
            t1 = _time.perf_counter()
            try:
                w_b = self.data_service.build_llm_wrapper(
                    provider, api_key=api_key, model_name=model_b, temperature=max(0.05, float(temperature) * 0.5)
                )
                ans_b = w_b.sinh_van_ban(prompt)
            except Exception as exc:
                ans_b = f"Model B Error: {exc}"
            t2 = _time.perf_counter()
        else:
            eff_a, meta_a = (
                self.deploy_service.resolve_model_alias(model_a) if self.deploy_service is not None else (model_a, None)
            )
            eff_b, meta_b = (
                self.deploy_service.resolve_model_alias(model_b) if self.deploy_service is not None else (model_b, None)
            )
            ans_a, src_a, real_a = self._infer_candidate_for_eval(prompt, eff_a)
            t1 = _time.perf_counter()
            if eff_b and (eff_b.endswith(".gguf") or os.path.exists(eff_b) or meta_b):
                ans_b, src_b, real_b = self._infer_candidate_for_eval(prompt, eff_b)
            else:
                rag_ans = self.rag_service.query(prompt, top_k=3, evaluate_ragas=False).get("answer", "")
                ans_b, src_b, real_b = (
                    rag_ans or ans_a,
                    f"rag_grounded:{eff_b}",
                    bool(rag_ans),
                )
            t2 = _time.perf_counter()
            if not real_a:
                ans_a = f"[{model_a} ({src_a}) | T={temperature:.2f}, top_p={top_p:.2f}]\n{ans_a}"
            if not real_b:
                ans_b = f"[{model_b} ({src_b}) | T={temperature:.2f}, min_p={min_p:.2f}, rep={repeat_penalty:.2f}]\n{ans_b}"

        el_a = max(0.001, t1 - t0)
        el_b = max(0.001, t2 - t1)
        tok_a = max(1, int(len(ans_a.split()) * 1.3))
        tok_b = max(1, int(len(ans_b.split()) * 1.3))
        return {
            "prompt": prompt,
            "response_a": ans_a,
            "response_b": ans_b,
            "metrics_a": {
                "model": model_a,
                "elapsed_ms": round(el_a * 1000.0, 1),
                "tokens": tok_a,
                "tok_per_sec": round(tok_a / el_a, 1),
            },
            "metrics_b": {
                "model": model_b,
                "elapsed_ms": round(el_b * 1000.0, 1),
                "tokens": tok_b,
                "tok_per_sec": round(tok_b / el_b, 1),
            },
            "sampling": {
                "temperature": float(temperature),
                "top_p": float(top_p),
                "min_p": float(min_p),
                "repeat_penalty": float(repeat_penalty),
                "max_tokens": int(max_tokens),
            },
        }

    def save_arena_vote(self, prompt: str, chosen: str, rejected: str) -> str:
        out_dir = self.config.outputs_dir
        out_dir.mkdir(parents=True, exist_ok=True)
        file_path = out_dir / "arena_dpo_dataset.jsonl"
        record = {"prompt": prompt, "chosen": chosen, "rejected": rejected}
        with open(file_path, "a", encoding="utf-8") as f:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")

        # Also mirror into DataLake DVC for versioned flywheel tracking
        try:
            self.data_service.datalake.them_ban_ghi(
                record,
                ten_dataset="arena_dpo_dataset.jsonl",
                tu_dong_commit=True,
                tin_nhan_commit="Recorded Arena/Flywheel DPO preference pair",
            )
        except Exception:
            pass
        return f"✅ Đã lưu kết quả vào {file_path} (và DataLake DVC)!"

    def get_telemetry_logs(self) -> List[Dict[str, Any]]:
        logs: List[Dict[str, Any]] = []
        candidate_files: List[Tuple[Optional[str], Path]] = [(None, self.config.outputs_dir / "production_logs.jsonl")]
        tenants_root = self.config.data_dir / "tenants"
        if tenants_root.is_dir():
            for tdir in sorted(tenants_root.iterdir()):
                if tdir.is_dir():
                    tlog = tdir / "outputs" / "production_logs.jsonl"
                    if tlog.is_file():
                        candidate_files.append((tdir.name, tlog))

        for tenant_id, file_path in candidate_files:
            if not file_path.exists():
                continue
            with open(file_path, "r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        rec = json.loads(line)
                    except json.JSONDecodeError:
                        continue
                    if not isinstance(rec, dict):
                        continue
                    # Normalize Desktop / Gateway rating ("up"/"down") into Flywheel numeric score (1/-1)
                    if "score" not in rec and "rating" in rec:
                        r = str(rec.get("rating") or "").strip().lower()
                        rec["score"] = 1 if r in ("up", "tot", "positive") else -1
                    if tenant_id and not rec.get("tenant_id"):
                        rec["tenant_id"] = tenant_id
                    logs.append(rec)

        logs.sort(key=lambda x: str(x.get("timestamp") or ""), reverse=True)
        return logs

    def filter_dpo_preferences(self, file_path: str = "outputs/arena_dpo_dataset.jsonl") -> Dict[str, Any]:
        if not os.path.exists(file_path):
            return {"status": "empty", "kept": 0, "dropped": 0, "message": f"File '{file_path}' does not exist."}
        pairs: List[Dict[str, Any]] = []
        with open(file_path, "r", encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    try:
                        pairs.append(json.loads(line))
                    except json.JSONDecodeError:
                        continue
        res = self.preference_filter.loc_tap_du_lieu(pairs)
        out_dict = res.to_dict() if hasattr(res, "to_dict") else (
            dict(res.__dict__) if hasattr(res, "__dict__") else {"result": str(res)}
        )
        # Persist filtered preference pairs so downstream DPO/SimPO training can consume them directly
        kept_items = (
            out_dict.get("du_lieu_sach")
            or out_dict.get("du_lieu_giu_lai")
            or out_dict.get("cap_giu_lai")
            or getattr(res, "du_lieu_sach", None)
            or getattr(res, "du_lieu_giu_lai", None)
            or []
        )
        if not isinstance(kept_items, list):
            kept_items = []
        saved_path = self.config.outputs_dir / f"dpo_filtered_{Path(file_path).stem}.jsonl"
        saved_path.parent.mkdir(parents=True, exist_ok=True)
        with open(saved_path, "w", encoding="utf-8") as f:
            for item in kept_items:
                row = item.to_dict() if hasattr(item, "to_dict") else (item if isinstance(item, dict) else {"value": str(item)})
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
        out_dict["output_path"] = str(saved_path)
        out_dict["saved_count"] = len(kept_items)
        return out_dict
