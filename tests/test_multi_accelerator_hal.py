"""Public OSS Multi-Accelerator HAL, Non-CUDA Safety, TPU Static Packing & Cloud License Tests.

Runs in GitHub Actions across Linux, macOS (Apple Silicon), Windows, and the
6-chip `accelerator-hal-matrix` without requiring physical GPUs or TPUs.
"""

from __future__ import annotations

import datetime
import json
import os
import sys

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from evonet_studio.api.app_factory import create_studio_app
from evonet_studio.core.cluster_backends import DistributedTrainingLauncher
from evonet_studio.core.config import StudioConfig
from evonet_studio.core.ed25519_license import (
    derive_ed25519_keypair,
    detect_cloud_cluster_identity,
    hash_cluster_token,
    sign_ed25519_envelope,
    verify_cluster_token_binding,
)
from evonet_studio.core.edition import verify_license_envelope_oss
from evonet_studio.core.hardware import (
    AcceleratorBackend,
    build_device_isolation_env,
    detect_accelerator_topology,
    resolve_runtime_policy,
)
from evonet_studio.core.job_manager import GPUScheduler
from evonet_studio.engine import StudioEngine
from evonet_studio.services.training_backends.tpu_xla_backend import (
    build_tpu_static_batches,
    snap_xla_static_seq_len,
)


@pytest.mark.parametrize(
    ("sim_spec", "expected_backend", "expected_count", "expected_bnb", "expected_env_key"),
    [
        ("cuda:2:24", AcceleratorBackend.CUDA, 2, True, "CUDA_VISIBLE_DEVICES"),
        ("rocm:2:24", AcceleratorBackend.ROCM, 2, False, "HIP_VISIBLE_DEVICES"),
        ("mps:1:48", AcceleratorBackend.MPS, 1, False, ""),
        ("xpu:2:16", AcceleratorBackend.XPU, 2, False, "ZE_AFFINITY_MASK"),
        ("tpu:4:16", AcceleratorBackend.TPU_XLA, 4, False, "TPU_VISIBLE_CHIPS"),
        ("cpu:0:0", AcceleratorBackend.CPU, 0, False, ""),
    ],
)
def test_hal_topology_runtime_policy_and_vendor_isolation_matrix(
    sim_spec,
    expected_backend,
    expected_count,
    expected_bnb,
    expected_env_key,
):
    topo = detect_accelerator_topology(env={"EVONET_SIMULATED_ACCELERATOR": sim_spec})
    assert topo.primary_backend == expected_backend
    assert topo.device_count == expected_count

    policy = resolve_runtime_policy(topo, requested_quant="4bit", has_bnb=True)
    # Critical non-CUDA safety guarantee: bitsandbytes is NEVER enabled off NVIDIA CUDA
    if expected_backend != AcceleratorBackend.CUDA:
        assert policy.use_bnb_4bit is False
        assert policy.use_bnb_8bit is False
    else:
        assert policy.use_bnb_4bit is expected_bnb

    if expected_count > 0:
        env = build_device_isolation_env(expected_backend, 0)
        if expected_env_key:
            assert env.get(expected_env_key) == "0"
        if expected_backend == AcceleratorBackend.ROCM:
            assert env.get("ROCR_VISIBLE_DEVICES") == "0"
        if expected_backend == AcceleratorBackend.TPU_XLA:
            assert env.get("PJRT_DEVICE") == "TPU"
            assert policy.dtype == "bfloat16"
            assert policy.requires_static_shapes is True


def test_accelerator_scheduler_reserves_inference_lane_across_vendors():
    sched = GPUScheduler(
        total_gpus=2,
        reserve_inference_gpu0=True,
        backend=AcceleratorBackend.ROCM,
    )
    gid = sched.acquire("job-rocm-1")
    assert gid == 1
    assert sched.backend == AcceleratorBackend.ROCM
    iso_env = sched.build_device_env(gid)
    assert iso_env["HIP_VISIBLE_DEVICES"] == "1"
    assert iso_env["ROCR_VISIBLE_DEVICES"] == "1"
    sched.release("job-rocm-1")

    tpu_sched = GPUScheduler(
        total_gpus=4,
        reserve_inference_gpu0=False,
        backend=AcceleratorBackend.TPU_XLA,
    )
    tpu_gid = tpu_sched.acquire("job-tpu-1")
    assert tpu_gid == 0
    assert tpu_sched.backend == AcceleratorBackend.TPU_XLA
    tpu_env = tpu_sched.build_device_env(tpu_gid)
    assert tpu_env["TPU_VISIBLE_CHIPS"] == "0"
    assert tpu_env["PJRT_DEVICE"] == "TPU"
    tpu_sched.release("job-tpu-1")


def test_tpu_static_shape_packing_eliminates_dynamic_recompilation():
    seq_len = snap_xla_static_seq_len(300)
    assert seq_len == 384 and seq_len % 128 == 0
    items = [
        {"input_ids": [1, 2, 3, 4], "labels": [1, 2, 3, 4], "attention_mask": [1, 1, 1, 1]},
        {"input_ids": [5, 6, 7], "labels": [5, 6, 7], "attention_mask": [1, 1, 1]},
        {"input_ids": [8, 9], "labels": [8, 9], "attention_mask": [1, 1]},
        {"input_ids": [10, 11, 12, 13, 14], "labels": [10, 11, 12, 13, 14], "attention_mask": [1, 1, 1, 1, 1]},
    ]
    batches, stats = build_tpu_static_batches(
        items,
        batch_size=2,
        static_seq_len=16,
        pad_token_id=0,
        eos_token_id=2,
        use_sequence_packing=True,
    )
    assert stats["static_batch_shape"] == [2, 16]
    assert len(batches) >= 1
    for batch in batches:
        assert len(batch) == 2
        assert all(len(row["input_ids"]) == 16 for row in batch)
        assert all(len(row["attention_mask"]) == 16 for row in batch)
        assert all(len(row["labels"]) == 16 for row in batch)


def test_distributed_launcher_emits_runnable_cli_and_tpu_manifests():
    plan_tr = DistributedTrainingLauncher.build_plan(
        backend="torchrun",
        model_name="Qwen/Qwen3-8B",
        dataset_path="data/datalake/train.jsonl",
        output_dir="outputs/dist",
        num_nodes=2,
        gpus_per_node=4,
    )
    assert "evonet_studio.workers.distributed_cli" in plan_tr["command"]
    assert "vietnamese_ai.training.distributed_cli" not in plan_tr["command"]

    plan_tpu = DistributedTrainingLauncher.build_plan(
        backend="k8s_tpu_jobset",
        model_name="Qwen/Qwen3-8B",
        dataset_path="gs://bucket/train.jsonl",
        output_dir="gs://bucket/out",
        num_nodes=2,
        gpus_per_node=4,
    )
    assert plan_tpu["manifest"]["kind"] == "JobSet"
    assert "google.com/tpu" in json.dumps(plan_tpu["manifest"])

    plan_jax = DistributedTrainingLauncher.build_plan(
        backend="jax_maxtext_tpu",
        model_name="Qwen/Qwen3-8B",
        dataset_path="gs://bucket/train.jsonl",
        output_dir="gs://bucket/out",
        num_nodes=2,
        gpus_per_node=4,
    )
    assert "MaxText.train" in plan_jax["command"]
    assert plan_jax["accelerator_type"] == "tpu"


def test_cloud_cluster_token_license_binding_oss_verify_only(tmp_path):
    ident_k8s = detect_cloud_cluster_identity(
        state_dir=tmp_path,
        env={
            "KUBERNETES_SERVICE_HOST": "10.96.0.1",
            "TPU_NAME": "evonet-v5e-slice",
            "PJRT_DEVICE": "TPU",
            "EVONET_CLUSTER_TOKEN": "prod-tpu-cluster-secret-2026",
        },
    )
    assert ident_k8s["environment"] == "kubernetes_tpu"
    assert ident_k8s["is_ephemeral_mac_env"] is True
    assert ident_k8s["recommended_binding_mode"] == "cluster_token"

    ok, err = verify_cluster_token_binding(
        hash_cluster_token("prod-tpu-cluster-secret-2026"),
        current_token="prod-tpu-cluster-secret-2026",
    )
    assert ok is True and err == ""

    bad_ok, bad_err = verify_cluster_token_binding(
        hash_cluster_token("prod-tpu-cluster-secret-2026"),
        current_token="wrong-cluster-secret",
    )
    assert bad_ok is False and "mismatch" in bad_err.lower()

    secret = "TEST_ED25519_CLOUD_ISSUER_SECRET"
    _, pub_hex = derive_ed25519_keypair(secret)
    expiry = (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(days=30)).isoformat()
    payload = {
        "company_name": "EvoNet Cloud TPU Lab",
        "binding_mode": "cluster_token",
        "cluster_token_sha256": hash_cluster_token("prod-tpu-cluster-secret-2026"),
        "expiry_date": expiry,
        "tier": "Enterprise Cloud",
    }
    raw_env = json.dumps(sign_ed25519_envelope(secret, payload, is_crl=False))
    assert "prod-tpu-cluster-secret-2026" not in raw_env

    v_ok, v_data = verify_license_envelope_oss(
        raw_env,
        ed25519_public_key_hex=pub_hex,
        expected_cluster_token="prod-tpu-cluster-secret-2026",
    )
    assert v_ok is True
    assert v_data["binding_mode"] == "cluster_token"

    v_fail, v_msg = verify_license_envelope_oss(
        raw_env,
        ed25519_public_key_hex=pub_hex,
        expected_cluster_token="other-cluster",
    )
    assert v_fail is False
    assert "mismatch" in str(v_msg).lower()


def test_oss_multi_accelerator_api_endpoints(tmp_path):
    cfg = StudioConfig(
        base_dir=tmp_path,
        outputs_dir=tmp_path / "outputs",
        data_dir=tmp_path / "data",
        offline_mode=True,
    )
    engine = StudioEngine(config=cfg, offline_mode=True)
    app = create_studio_app(engine=engine, offline_mode=True)
    client = TestClient(app)
    try:
        hw = client.get("/api/system/hardware")
        assert hw.status_code == 200
        hw_body = hw.json()
        assert "accelerator" in hw_body and "runtime_policy" in hw_body

        tb = client.get("/api/training/backends")
        assert tb.status_code == 200
        ids = {b["id"] for b in tb.json()["backends"]}
        assert {"torch_xla_tpu", "mlx_apple", "hf_peft_accelerate", "unsloth_cuda", "native_micro_core"}.issubset(ids)

        tc = client.get("/api/deploy/export-toolchains")
        assert tc.status_code == 200
        tc_body = tc.json()
        assert "gguf" in tc_body and "onnx" in tc_body

        cw = client.get("/api/cluster/workers")
        assert cw.status_code == 200
        assert "worker_role" in cw.json() and "queue" in cw.json()

        cs = client.get("/api/system/cluster-status")
        assert cs.status_code == 200
        assert "cloud_identity" in cs.json() and "compute_queue" in cs.json()
    finally:
        engine.close()
