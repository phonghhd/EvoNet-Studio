"""Public Open-Source Smoke Tests for EvoNet-Studio Pro v2 (vietnamese-ai v31.3.0)."""

from __future__ import annotations

import json
import os
import sys

import pytest
import vietnamese_ai
from fastapi.testclient import TestClient

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from evonet_studio.api.app_factory import create_studio_app
from evonet_studio.core.config import StudioConfig
from evonet_studio.engine import StudioEngine
from evonet_studio.server import build_inference_app


@pytest.fixture()
def oss_client(tmp_path):
    cfg = StudioConfig(
        base_dir=tmp_path,
        outputs_dir=tmp_path / "outputs",
        data_dir=tmp_path / "data",
        offline_mode=True,
    )
    engine = StudioEngine(config=cfg, offline_mode=True)
    app = create_studio_app(engine=engine, offline_mode=True)
    client = TestClient(app)
    yield client, tmp_path
    engine.close()


def test_oss_health_overview_and_static_assets(oss_client):
    client, _tmp = oss_client
    assert vietnamese_ai.__version__ == "31.3.0"
    assert client.get("/health").status_code == 200
    assert client.get("/").status_code == 200
    for asset in ("/static/css/studio.css", "/static/js/api.js", "/static/js/app.js", "/static/js/views_part1.js", "/static/js/views_part2.js"):
        assert client.get(asset).status_code == 200

    ov = client.get("/api/overview").json()
    assert ov["edition"] == "Open-Source"
    assert ov["vietnamese_ai_version"] == "31.3.0"
    assert "hardware_profile" in ov

    doc = client.get("/api/system/doctor", params={"check_network": "false"})
    assert doc.status_code == 200 and doc.json()["error_count"] == 0
    disc = client.get("/api/system/discover-runtimes")
    assert disc.status_code == 200 and "runtimes" in disc.json()
    fm = client.post("/api/system/free-memory")
    assert fm.status_code == 200 and fm.json()["status"] == "ok"


def test_oss_path_sandbox_and_file_download(oss_client):
    client, tmp = oss_client
    # Path traversal must be rejected
    assert client.post("/api/data/preview", json={"file_path": "../../etc/passwd"}).status_code == 400
    assert client.get("/api/files/download", params={"path": "../../etc/passwd"}).status_code == 403

    # Legitimate artifact inside outputs/ succeeds
    art = tmp / "outputs" / "sample_clean.jsonl"
    art.write_text(json.dumps({"instruction": "Hi", "output": "Hello"}) + "\n", encoding="utf-8")

    cat = client.get("/api/files/catalog").json()
    assert any("sample_clean.jsonl" in d["path"] for d in cat["datasets"])

    dl = client.get("/api/files/download", params={"path": "outputs/sample_clean.jsonl"})
    assert dl.status_code == 200
    assert b"Hello" in dl.content


def test_oss_vram_presets_rag_and_defense(oss_client):
    client, _tmp = oss_client

    vram = client.post("/api/training/estimate-vram", json={"model_name": "Qwen2.5-7B-Instruct", "task": "sft"}).json()
    assert vram["total_vram_gb"] > 0

    presets = client.get("/api/training/presets").json()["presets"]
    assert "fast_lora_sft_8gb" in presets

    # Data Defense scan
    scan = client.post(
        "/api/data/scan-content",
        json={"content": json.dumps({"instruction": "Test", "output": "Call 0912345678"}), "format": "jsonl"},
    ).json()
    assert scan["pii_hits"] >= 1

    # RAG ingest + query with RAGAS
    assert client.post("/api/rag/ingest-text", json={"doc_id": "d1", "text": "EvoNet-Studio dùng KhoTriThucVAIDB."}).status_code == 200
    q = client.post("/api/rag/query", json={"question": "EvoNet-Studio dùng gì?", "top_k": 2, "evaluate_ragas": True}).json()
    assert q["source_count"] >= 1
    assert q["ragas"] is not None


def test_oss_inference_server_streaming_and_api_key(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    api_app = build_inference_app(model_path="micro-core-edge", engine="edge", api_key="secret-oss-key")
    client = TestClient(api_app)

    assert client.get("/health").json()["auth_enabled"] is True

    # Missing key -> 401
    r_unauth = client.post("/v1/chat/completions", json={"messages": [{"role": "user", "content": "Hello"}]})
    assert r_unauth.status_code == 401

    # Valid key + stream=True -> OpenAI SSE chunks + [DONE]
    r_stream = client.post(
        "/v1/chat/completions",
        headers={"Authorization": "Bearer secret-oss-key"},
        json={"messages": [{"role": "user", "content": "Xin chào"}], "stream": True},
    )
    assert r_stream.status_code == 200
    assert "text/event-stream" in r_stream.headers.get("content-type", "")
    assert "chat.completion.chunk" in r_stream.text
    assert "data: [DONE]" in r_stream.text


def test_oss_unsloth_tinh_hoa_recipes_template_grpo_arena_and_storage(oss_client):
    """Verify Gói Tinh Hoa 1 & 2: Data Recipes, Template Masking, GRPO Rewards, Speed Bench, Arena Compare, GGUF Matrix & Storage."""
    client, tmp = oss_client

    # 1. Data Recipes (Raw docs -> SFT / GRPO / DPO JSONL with automatic PII masking)
    raw_doc = (
        "Điều 105 Bộ luật Lao động 2019: thời giờ làm việc bình thường không quá 8 giờ/ngày và 48 giờ/tuần. "
        "Liên hệ nhân sự SĐT 0912345678 hoặc email hr@company.vn để đăng ký ca làm việc.\n"
        "Điều 107 quy định làm thêm giờ cần sự đồng ý của người lao động và không quá 50% giờ bình thường."
    )
    for rtype in ("sft_qa", "grpo_reasoning", "dpo_pairs"):
        out_f = str(tmp / "outputs" / f"recipe_{rtype}.jsonl")
        r = client.post(
            "/api/data/recipes/build",
            json={"source_text": raw_doc, "recipe_type": rtype, "mask_pii": True, "out_path": out_f},
        )
        assert r.status_code == 200
        d = r.json()
        assert d["samples_generated"] >= 1
        assert "0912345678" not in (tmp / "outputs" / f"recipe_{rtype}.jsonl").read_text(encoding="utf-8")

    # 2. Chat Template Visual Debugger + train_on_responses_only masking
    tp_on = client.post(
        "/api/training/template-preview",
        json={"template_name": "ChatML", "max_seq_length": 2048, "train_on_responses_only": True},
    ).json()
    assert tp_on["masked_tokens"] > 0
    assert tp_on["loss_tokens"] > 0
    assert any(s["role"] == "user" and s["compute_loss"] is False for s in tp_on["segments"])
    assert any(s["role"] == "assistant" and s["compute_loss"] is True for s in tp_on["segments"])

    tp_trunc = client.post(
        "/api/training/template-preview",
        json={"template_name": "Llama-3-Instruct", "max_seq_length": 5, "train_on_responses_only": False},
    ).json()
    assert tp_trunc["truncated"] is True
    assert tp_trunc["masked_tokens"] == 0

    # 3. VRAM savings from Chunked Cross-Entropy & GaLore Optimizer
    v_base = client.post(
        "/api/training/estimate-vram",
        json={"model_name": "Qwen2.5-7B-Instruct", "use_chunked_ce": False, "use_galore": False},
    ).json()
    v_opt = client.post(
        "/api/training/estimate-vram",
        json={"model_name": "Qwen2.5-7B-Instruct", "use_chunked_ce": True, "use_galore": True},
    ).json()
    assert v_opt["total_vram_gb"] < v_base["total_vram_gb"]

    # 4. GRPO Reward Function Studio + Group Relative Advantages (vietnamese-ai GRPOTrainer)
    grpo = client.post(
        "/api/training/grpo/test-rewards",
        json={
            "prompt": "Tính 15 * 4 + 10",
            "expected_answer": "70",
            "rules": ["think_format", "exact_answer", "vietnamese_quality"],
            "completions": [
                "<think>15 * 4 = 60, cộng 10 = 70.</think> Kết quả là 70.",
                "Chắc khoảng 999.",
            ],
        },
    ).json()
    assert grpo["best_index"] == 0
    assert grpo["candidates"][0]["total_reward"] > grpo["candidates"][1]["total_reward"]
    assert grpo["candidates"][0]["group_advantage"] > 0
    assert grpo["candidates"][1]["group_advantage"] < 0

    # 5. Speed & GaLore Hardware Benchmark
    bench = client.post("/api/training/speed-benchmark", json={}).json()
    assert "hardware" in bench
    assert "training_benchmark" in bench
    assert "kv_cache_benchmark" in bench

    # 6. Base vs Fine-Tuned Side-by-Side Playground with Sampling Params & tok/s
    cmp = client.post(
        "/api/arena/compare",
        json={
            "prompt": "So sánh LoRA và DoRA",
            "model_a": "Base",
            "model_b": "outputs/evonet_model",
            "temperature": 0.6,
            "top_p": 0.9,
            "min_p": 0.05,
            "repeat_penalty": 1.15,
        },
    ).json()
    assert cmp["metrics_a"]["tok_per_sec"] > 0
    assert cmp["metrics_b"]["tok_per_sec"] > 0
    assert cmp["sampling"]["min_p"] == 0.05

    # 7. Multi-Quant GGUF Matrix & Sandboxed Storage Cleanup Manager
    mx = client.post(
        "/api/export/gguf-matrix",
        json={"model_path": str(tmp / "outputs" / "demo_llm"), "quantizations": ["q4_k_m", "q8_0"]},
    ).json()
    assert mx["count"] == 2
    first_gguf = mx["exports"][0]["gguf_path"]

    st = client.get("/api/deploy/storage").json()
    assert st["item_count"] >= 2

    # Sandbox MUST reject deleting outside outputs/ or edge_models/
    assert client.delete("/api/deploy/storage", params={"path": "../../etc/passwd"}).status_code == 403

    # Legitimate deletion inside outputs/ succeeds
    del_res = client.delete("/api/deploy/storage", params={"path": first_gguf})
    assert del_res.status_code == 200
    assert del_res.json()["status"] == "deleted"
