"""Unified `evonet` Command-Line Interface for EvoNet-Studio v3.0.

Subcommands:
    evonet up         Start EvoNet-Studio Pro web & API server
    evonet doctor     Run cross-platform hardware, runtime & RAG diagnostics
    evonet gateway    Start standalone OpenAI-compatible inference API server
    evonet rag-embed  Inspect, provision (ONNX CPU INT8), or re-index RAG embeddings
    evonet traces     Inspect recent LLM traces, latency percentiles & cost
    evonet node-id    Display persistent Node ID & machine MAC for licensing
    evonet version    Display EvoNet-Studio & vietnamese-ai versions
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import List, Optional

from evonet_studio.core.config import StudioConfig, get_default_config
from evonet_studio.core.ed25519_license import get_or_create_node_id
from evonet_studio.core.edition import get_machine_mac
from evonet_studio.core.tracing import TraceStore


def _cmd_version(_args: argparse.Namespace) -> int:
    try:
        import vietnamese_ai

        vai_ver = getattr(vietnamese_ai, "__version__", "unknown")
    except Exception:
        vai_ver = "not-installed"
    print(f"EvoNet-Studio v3.0.0 (vietnamese-ai {vai_ver})")
    return 0


def _cmd_node_id(args: argparse.Namespace) -> int:
    data_dir = Path(args.data_dir).resolve() if args.data_dir else get_default_config(offline_mode=True).data_dir
    node_id = get_or_create_node_id(data_dir)
    mac = get_machine_mac()
    info = {"node_id": node_id, "machine_mac": mac, "data_dir": str(data_dir)}
    if args.json:
        print(json.dumps(info, ensure_ascii=False, indent=2))
    else:
        print(f"Persistent Node ID (v3 Ed25519): {node_id}")
        print(f"Machine MAC (v2 Legacy)        : {mac}")
    return 0


def _cmd_doctor(args: argparse.Namespace) -> int:
    from evonet_studio.services.monitor_service import MonitorService

    cfg = StudioConfig(base_dir=Path(args.base_dir).resolve() if args.base_dir else None, offline_mode=bool(args.offline))
    mon = MonitorService(cfg)
    report = mon.run_doctor()
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print(f"EvoNet-Studio Doctor — Status: {report.get('status', 'ok')}")
        for chk in report.get("checks", []):
            icon = "✅" if chk.get("ok") else "⚠️"
            print(f"  {icon} {chk.get('name')}: {chk.get('detail')}")
    return 0


def _cmd_traces(args: argparse.Namespace) -> int:
    cfg = get_default_config(offline_mode=True)
    db_path = Path(args.db_path).resolve() if args.db_path else (cfg.data_dir / "traces.db")
    store = TraceStore(db_path)
    try:
        data = store.list_traces(limit=args.limit, status=args.status or None, model=args.model or None)
    finally:
        store.close()
    if args.json:
        print(json.dumps(data, ensure_ascii=False, indent=2))
        return 0
    s = data["summary"]
    print(
        f"Traces: {s['count']} | Errors: {s['error_count']} | "
        f"p50: {s['p50_ms']}ms | p95: {s['p95_ms']}ms | "
        f"Tokens: {s['total_tokens']} | Cost: ${s['total_cost_usd']:.6f}"
    )
    for t in data["traces"]:
        print(
            f"  [{t['status'].upper():5}] {t['trace_id'][:12]} | {t['name']:<24} | "
            f"{t['model'] or '-':<18} | {t['duration_ms']:7.1f}ms | {t['total_tokens']:5d} tok"
        )
    return 0


def _cmd_up(args: argparse.Namespace) -> int:
    import app as root_app

    argv = ["--host", args.host, "--port", str(args.port)]
    if args.offline:
        argv.append("--offline")
    if args.no_browser:
        argv.append("--no-browser")
    sys.argv = ["evonet up", *argv]
    root_app.main()
    return 0


def _cmd_gateway(args: argparse.Namespace) -> int:
    from evonet_studio import server as srv_mod

    argv = ["--model", args.model, "--port", str(args.port), "--host", args.host, "--engine", args.engine]
    if args.api_key:
        argv.extend(["--api-key", args.api_key])
    sys.argv = ["evonet gateway", *argv]
    srv_mod.main()
    return 0


def _cmd_rag_embed(args: argparse.Namespace) -> int:
    from evonet_studio.services.rag_service import RagService

    cfg = StudioConfig(
        base_dir=Path(args.base_dir).resolve() if args.base_dir else Path.cwd(),
        offline_mode=bool(args.offline),
    )
    rag = RagService(cfg)
    try:
        if args.setup:
            out = rag.setup_onnx_embedding(args.setup, auto_reindex=not bool(args.no_reindex))
        elif args.reindex:
            out = rag.reindex_embeddings()
        else:
            out = rag.get_embedding_status()
    finally:
        rag.close()

    if args.json:
        print(json.dumps(out, ensure_ascii=False, indent=2))
    else:
        st = out.get("embedding_status", out) if isinstance(out, dict) else {}
        print(
            f"RAG Embedding: mode={st.get('mode')} | provider={st.get('provider')} | "
            f"backend={st.get('backend')} | dim={st.get('dim')} | "
            f"FTS5={st.get('fts5_enabled')} ({st.get('fts5_chunk_count', 0)} chunks) | "
            f"reindex_required={st.get('reindex_required')}"
        )
        if st.get("warning"):
            print(f"  Warning: {st['warning']}")
    return 0


def _cmd_db_migrate(args: argparse.Namespace) -> int:
    import sqlite3

    from evonet_studio.core.config import StudioConfig
    from evonet_studio.core.migrations import GATEWAY_SQLITE_MIGRATIONS, SQLiteMigrationRunner

    cfg = StudioConfig(base_dir=Path(args.base_dir) if args.base_dir else None, offline_mode=True)
    db_path = cfg.data_dir / "auth" / "gateway_keys.db"
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path))
    try:
        runner = SQLiteMigrationRunner(GATEWAY_SQLITE_MIGRATIONS)
        res = runner.apply(conn, dry_run=bool(args.dry_run))
    finally:
        conn.close()
    res["db_path"] = str(db_path)
    if args.json:
        print(json.dumps(res, ensure_ascii=False, indent=2))
    else:
        print(
            f"[db-migrate] SQLite {db_path}: v{res['current_version']}/v{res['target_version']} "
            f"(dry_run={res['dry_run']}, applied={res['applied_count']})"
        )
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="evonet",
        description="EvoNet-Studio v3.0 — Sovereign AI Control Plane CLI",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_up = sub.add_parser("up", help="Start EvoNet-Studio Pro Web & API server")
    p_up.add_argument("--host", default="127.0.0.1")
    p_up.add_argument("--port", type=int, default=7860)
    p_up.add_argument("--offline", action="store_true")
    p_up.add_argument("--no-browser", action="store_true")
    p_up.set_defaults(func=_cmd_up)

    p_doc = sub.add_parser("doctor", help="Run cross-platform self-diagnostics")
    p_doc.add_argument("--offline", action="store_true")
    p_doc.add_argument("--base-dir", default="")
    p_doc.add_argument("--json", action="store_true")
    p_doc.set_defaults(func=_cmd_doctor)

    p_gw = sub.add_parser("gateway", help="Start standalone OpenAI-compatible inference gateway")
    p_gw.add_argument("--model", default="micro-core-edge")
    p_gw.add_argument("--host", default="127.0.0.1")
    p_gw.add_argument("--port", type=int, default=8000)
    p_gw.add_argument("--engine", default="native", choices=["native", "vllm", "edge"])
    p_gw.add_argument("--api-key", default="")
    p_gw.set_defaults(func=_cmd_gateway)

    p_rag = sub.add_parser("rag-embed", help="Inspect, provision (ONNX CPU INT8), or re-index RAG embeddings")
    p_rag.add_argument("--setup", default="", help="Catalog preset ID (e.g. multilingual-e5-small-int8) or local ONNX folder")
    p_rag.add_argument("--reindex", action="store_true", help="Re-embed all existing .vaidb chunks with active embedder")
    p_rag.add_argument("--no-reindex", action="store_true", help="Skip auto-reindexing after --setup")
    p_rag.add_argument("--offline", action="store_true", help="Run strictly offline (air-gapped local bundle only)")
    p_rag.add_argument("--base-dir", default="")
    p_rag.add_argument("--json", action="store_true")
    p_rag.set_defaults(func=_cmd_rag_embed)

    p_tr = sub.add_parser("traces", help="Inspect recent LLM traces, latency percentiles & cost")
    p_tr.add_argument("--limit", type=int, default=20)
    p_tr.add_argument("--status", default="", choices=["", "ok", "error"])
    p_tr.add_argument("--model", default="")
    p_tr.add_argument("--db-path", default="")
    p_tr.add_argument("--json", action="store_true")
    p_tr.set_defaults(func=_cmd_traces)

    p_nid = sub.add_parser("node-id", help="Show persistent Node ID (Ed25519 v3) and Machine MAC")
    p_nid.add_argument("--data-dir", default="")
    p_nid.add_argument("--json", action="store_true")
    p_nid.set_defaults(func=_cmd_node_id)

    p_mig = sub.add_parser("db-migrate", help="Inspect or apply versioned SQLite/Postgres schema migrations")
    p_mig.add_argument("--dry-run", action="store_true", help="Show pending migrations without modifying DB")
    p_mig.add_argument("--base-dir", default="")
    p_mig.add_argument("--json", action="store_true")
    p_mig.set_defaults(func=_cmd_db_migrate)

    p_ver = sub.add_parser("version", help="Display EvoNet-Studio version")
    p_ver.set_defaults(func=_cmd_version)

    return parser


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
