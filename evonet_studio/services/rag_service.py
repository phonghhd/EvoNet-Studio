"""RAG Studio (.vaidb HNSW/IVF), Multi-Format Document & OCR Ingestion, GraphRAG, RAGAS Evaluation & Workspaces."""

from __future__ import annotations

import hashlib
import inspect
import json
import logging
import os
import threading
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np
from vietnamese_ai.rag.evaluation import DanhGiaRAG
from vietnamese_ai.rag.graph.extractor import GraphExtractor
from vietnamese_ai.rag.graph.graph_store import NetworkXStore
from vietnamese_ai.rag.rag_pipeline import RAGPipeline
from vietnamese_ai.rag.vaidb_store import KhoTriThucVAIDB
from vietnamese_ai.ui.workspace_store import QuanLyPhienChatWorkspace

from evonet_studio.core.agent_defense_shield import IndirectPromptInjectionScanner
from evonet_studio.core.config import StudioConfig
from evonet_studio.services.rag_chunking import (
    TableAwareChunker,
    VietnameseBM25Scorer,
    build_fts5_vietnamese_query,
    ensure_vaidb_fts5_synced,
    fold_vietnamese,
    fuse_hybrid_hits,
    get_vaidb_document_chunks,
    hybrid_vaidb_bm25_search,
    list_vaidb_documents,
    rrf_fuse,
)
from evonet_studio.services.rag_embeddings import (
    DEFAULT_ONNX_EMBEDDING_PRESET,
    HttpRemoteDenseEmbedder,
    ONNX_EMBEDDING_CATALOG,
    ONNXDenseEmbedder,
    active_embedding_fingerprint,
    build_embedding_status,
    check_onnx_runtime_support,
    discover_local_onnx_bundles,
    download_onnx_embedding_model,
    embed_texts_np,
    get_vaidb_meta,
    load_onnx_embedder_from_dir,
    reindex_vaidb_embeddings,
    resolve_active_onnx_embedder,
    resolve_http_remote_embedder,
    resolve_onnx_bundle_target,
    set_vaidb_meta,
    write_active_bundle_config,
)
from evonet_studio.services.rag_eval import (
    _LEGAL_REF_RE,
    append_extra_dpo_pairs,
    build_citations,
    evaluate_ragas_sample,
    rerank_sources,
    tokenize_vn,
    verify_citations,
)
from evonet_studio.services.rag_graph import (
    get_knowledge_graph as _export_knowledge_graph,
    index_document_graph,
    load_graph_provenance,
    prune_doc_from_graph,
    retrieve_graph_context as _query_graph_context,
    save_graph_provenance,
)
from evonet_studio.services.rag_parsers import (
    _IMAGE_EXTENSIONS,
    _MAX_ZIP_XML_BYTES,
    _PAGE_MARKER_RE,
    _XML_ENTITY_BOMB_RE,
    chunk_document_smart,
    extract_csv_text,
    extract_document_text,
    extract_docx_text,
    extract_pptx_text,
    extract_xlsx_text,
    parse_xml_safe,
    prepare_document_chunks,
    read_zip_member_bounded,
    run_ocr_on_image,
)


class RagService:
    """Manages persistent .vaidb RAG, multi-format/OCR ingestion, document management, GraphRAG, RAGAS & Workspaces."""

    _ocr_lock = threading.Lock()
    _ocr_engine: Optional[Any] = None
    _LEGAL_REF_RE = _LEGAL_REF_RE

    def __init__(
        self,
        config: StudioConfig,
        cluster_runtime: Optional[Any] = None,
        *,
        tenant_id: str = "global",
        agent_defense: Optional[Any] = None,
    ) -> None:
        self.config = config
        self.cluster_runtime = cluster_runtime
        self.tenant_id = (tenant_id or "global").strip() or "global"
        self._agent_defense = agent_defense
        self._indirect_injection_scanner = IndirectPromptInjectionScanner()
        self._logger = logging.getLogger("evonet.rag_service")
        self._shared_vector_errors: int = 0
        self._last_shared_vector_error: str = ""
        self._ingest_lock = threading.RLock()
        self._hnsw_enabled = False
        self._hnsw_dirty = False
        self._hnsw_params: Tuple[int, int, int] = (12, 64, 48)
        self._graph_provenance_file = config.data_dir / "knowledge_graph_provenance.json"
        self._onnx_embedder: Optional[ONNXDenseEmbedder] = None
        self.rag_pipeline = self._create_rag_pipeline()
        self.graph_extractor = GraphExtractor(use_slm=True)
        self.graph_store = NetworkXStore(file_path=str(config.data_dir / "knowledge_graph.json"))
        self.rag_evaluator = DanhGiaRAG()
        self.workspace_store = QuanLyPhienChatWorkspace(
            thu_muc_du_lieu=config.workspaces_dir,
            bat_xac_thuc=False,
            dung_vaidb_cho_workspace=True,
        )
        self._configure_sqlite_pragmas()
        self.ensure_fts5_synced()

    def _create_rag_pipeline(self, *, explicit_onnx: Optional[Any] = None) -> RAGPipeline:
        """Build `RAGPipeline` preferring HTTP Ollama/OpenAI or local CPU ONNX neural dense embedder when available."""
        onnx_emb = explicit_onnx
        if onnx_emb is None:
            onnx_emb = resolve_http_remote_embedder() or resolve_active_onnx_embedder(self.config.embeddings_dir)
        self._onnx_embedder = onnx_emb

        extra_kwargs: Dict[str, Any] = {}
        try:
            if "tenant_id" in inspect.signature(RAGPipeline.__init__).parameters:
                extra_kwargs["tenant_id"] = self.tenant_id
        except Exception:
            pass

        if onnx_emb is not None:
            pipe = RAGPipeline(
                ham_embed=onnx_emb,
                kich_thuoc_vector=onnx_emb.kich_thuoc,
                tu_dong_embed=False,
                kich_thuoc_chunk=300,
                chong_chong_chunk=60,
                che_do_tim_kiem="hybrid",
                backend="vaidb",
                duong_dan_vaidb=str(self.config.vaidb_path),
                quet_bao_mat=True,
                bat_tuong_lua=True,
                **extra_kwargs,
            )
            pipe._embedder = onnx_emb
            return pipe

        return RAGPipeline(
            kich_thuoc_chunk=300,
            chong_chong_chunk=60,
            che_do_tim_kiem="hybrid",
            backend="vaidb",
            duong_dan_vaidb=str(self.config.vaidb_path),
            quet_bao_mat=True,
            bat_tuong_lua=True,
            **extra_kwargs,
        )

    def _configure_sqlite_pragmas(self) -> None:
        """Enable WAL journaling and busy_timeout on underlying .vaidb and workspace SQLite connections."""
        for obj in (getattr(self.rag_pipeline, "csdl_vector", None), self.workspace_store):
            conn = getattr(obj, "_conn", None)
            lock = getattr(obj, "_lock", None)
            if conn is None:
                continue
            try:
                if lock is not None:
                    with lock:
                        conn.execute("PRAGMA journal_mode=WAL;")
                        conn.execute("PRAGMA synchronous=NORMAL;")
                        conn.execute("PRAGMA busy_timeout=5000;")
                else:
                    conn.execute("PRAGMA journal_mode=WAL;")
                    conn.execute("PRAGMA synchronous=NORMAL;")
                    conn.execute("PRAGMA busy_timeout=5000;")
            except Exception:
                pass

    # ------------------------------------------------------------------
    # GraphRAG Delegation Helpers (evonet_studio.services.rag_graph)
    # ------------------------------------------------------------------
    def _load_graph_provenance(self) -> Dict[str, Dict[str, Any]]:
        return load_graph_provenance(self._graph_provenance_file)

    def _save_graph_provenance(self, prov: Dict[str, Dict[str, Any]]) -> None:
        save_graph_provenance(self._graph_provenance_file, prov)

    def _prune_doc_from_graph_locked(self, clean_id: str) -> int:
        return prune_doc_from_graph(self.graph_store, self._graph_provenance_file, clean_id)

    def retrieve_graph_context(self, question: str, max_triples: int = 12) -> List[Dict[str, str]]:
        return _query_graph_context(self.graph_store, question, max_triples=max_triples)

    def get_knowledge_graph(self, limit: int = 60) -> Dict[str, Any]:
        return _export_knowledge_graph(self.graph_store, limit=limit)

    def reload_from_disk(self) -> None:
        """Close and reopen .vaidb, GraphRAG, and workspace SQLite handles after a backup restore."""
        with self._ingest_lock:
            self.close()
            self.rag_pipeline = self._create_rag_pipeline()
            self.graph_store = NetworkXStore(file_path=str(self.config.data_dir / "knowledge_graph.json"))
            self.workspace_store = QuanLyPhienChatWorkspace(
                thu_muc_du_lieu=self.config.workspaces_dir,
                bat_xac_thuc=False,
                dung_vaidb_cho_workspace=True,
            )
            self._configure_sqlite_pragmas()
            self.ensure_fts5_synced()

    # ------------------------------------------------------------------
    # Multi-Format Document & OCR Extraction (evonet_studio.services.rag_parsers)
    # ------------------------------------------------------------------
    @staticmethod
    def _read_zip_member_bounded(zf: zipfile.ZipFile, name: str, max_bytes: int = _MAX_ZIP_XML_BYTES) -> bytes:
        return read_zip_member_bounded(zf, name, max_bytes=max_bytes)

    @staticmethod
    def _parse_xml_safe(xml_bytes: bytes) -> ET.Element:
        return parse_xml_safe(xml_bytes)

    @classmethod
    def _extract_docx_text(cls, path: Path) -> str:
        return extract_docx_text(path)

    @classmethod
    def _extract_xlsx_text(cls, path: Path) -> str:
        return extract_xlsx_text(path)

    @classmethod
    def _extract_pptx_text(cls, path: Path) -> str:
        return extract_pptx_text(path)

    @staticmethod
    def _extract_csv_text(path: Path, delimiter: str = ",") -> str:
        return extract_csv_text(path, delimiter=delimiter)

    @classmethod
    def _run_ocr_on_image(cls, image_source: Any) -> Dict[str, Any]:
        """Reuse a lazily cached OCR engine instance across PDF pages and batch uploads."""
        with cls._ocr_lock:
            if cls._ocr_engine is not None:
                ocr = cls._ocr_engine
                return ocr.doc_van_ban(image_source)
        return run_ocr_on_image(image_source)

    @classmethod
    def extract_document_text(cls, path: Path) -> Tuple[str, str, Dict[str, Any]]:
        """Extract clean UTF-8 text from .pdf (with OCR fallback), .docx, .xlsx, .pptx, .csv/.tsv, images, and text files."""
        return extract_document_text(path, ocr_fn=cls._run_ocr_on_image)

    @staticmethod
    def chunk_document_smart(doc_id: str, text: str, max_chars: int = 800, overlap_chars: int = 100) -> List[Dict[str, Any]]:
        """Chunk a document using TableAwareChunker (preserves Markdown/pipe tables, pages & Vietnamese legal sections)."""
        return chunk_document_smart(doc_id, text, max_chars=max_chars, overlap_chars=overlap_chars)

    # ------------------------------------------------------------------
    # Embeddings, FTS5 BM25 & Metadata Helpers
    # ------------------------------------------------------------------
    @staticmethod
    def _get_vaidb_meta(store: KhoTriThucVAIDB, key: str) -> Optional[str]:
        return get_vaidb_meta(store, key)

    @staticmethod
    def _set_vaidb_meta(store: KhoTriThucVAIDB, key: str, value: str) -> None:
        set_vaidb_meta(store, key, value)

    def _active_embedding_fingerprint(self) -> str:
        return active_embedding_fingerprint(self._onnx_embedder, self.rag_pipeline)

    def _embed_texts_np(self, texts: Sequence[str], *, mode: str = "query") -> np.ndarray:
        return embed_texts_np(
            texts,
            onnx_embedder=self._onnx_embedder,
            rag_pipeline=self.rag_pipeline,
            tokenize_fn=self._tokenize_vn,
            mode=mode,
        )

    def ensure_fts5_synced(self) -> Dict[str, Any]:
        return ensure_vaidb_fts5_synced(self.rag_pipeline.csdl_vector)

    def hybrid_bm25_search(self, question: str, top_k: int = 5, scan_limit: int = 0) -> List[Dict[str, Any]]:
        return hybrid_vaidb_bm25_search(
            self.rag_pipeline.csdl_vector,
            question,
            top_k=top_k,
            scan_limit=scan_limit,
            default_tenant_id=self.tenant_id,
        )

    def _assert_production_embedding_ready(self) -> None:
        """In strict production mode, refuse silent hash_fallback embeddings so RAG always uses real semantics."""
        if not self.config.strict_production:
            return
        st = self.get_embedding_status()
        if not st.get("is_semantic_real", False):
            raise RuntimeError(
                "Chế độ Production (EVONET_STRICT_PRODUCTION=true) cấm RAG hoạt động ở chế độ `hash_fallback` "
                "(không hiểu ngữ nghĩa tiếng Việt). Hãy kích hoạt ONNX Embedding (`POST /api/rag/embedding/setup`) "
                "hoặc cấu hình Ollama/OpenAI Embedding (`EVONET_EMBEDDING_PROVIDER=ollama`, `EVONET_EMBEDDING_MODEL=bge-m3`)."
            )

    def set_agent_defense(self, agent_defense: Optional[Any]) -> None:
        """Attach an `OnPremAgentDefenseEngine` for indirect RAG injection metrics & policy checks."""
        self._agent_defense = agent_defense

    # ------------------------------------------------------------------
    # Ingestion, Document Management & HNSW Indexing
    # ------------------------------------------------------------------
    def ingest_text(
        self,
        doc_id: str,
        text: str,
        metadata: Optional[Dict[str, Any]] = None,
        *,
        max_chars: Optional[int] = None,
        overlap_chars: Optional[int] = None,
    ) -> Dict[str, Any]:
        self._assert_production_embedding_ready()
        raw_text = str(text or "")
        scan_res = self._indirect_injection_scanner.scan(raw_text)
        security_scan: Dict[str, Any] = {
            "indirect_injection_detected": bool(scan_res.detected),
            "action": "allow",
            "categories": list(scan_res.categories),
            "risk_score": int(scan_res.risk_score),
            "severity": str(scan_res.severity),
            "evidence_digest": str(scan_res.evidence_digest),
        }
        if scan_res.detected:
            if self._agent_defense is not None and callable(getattr(self._agent_defense, "record_rag_injection", None)):
                self._agent_defense.record_rag_injection(doc_id=doc_id, categories=scan_res.categories)
            env_block = os.environ.get("EVONET_RAG_BLOCK_INDIRECT_INJECTION", "false").strip().lower() in (
                "1",
                "true",
                "yes",
            )
            policy_block = False
            if self._agent_defense is not None and callable(getattr(self._agent_defense, "get_policy", None)):
                try:
                    policy_block = str(self._agent_defense.get_policy().get("rag_injection_action") or "").lower() == "block"
                except Exception:
                    policy_block = False
            if env_block or policy_block:
                raise ValueError(
                    f"Blocked indirect prompt injection in document '{doc_id}' "
                    f"(categories={', '.join(scan_res.categories)}, severity={scan_res.severity})."
                )
            raw_text = scan_res.sanitized_text
            security_scan["action"] = "sanitized"

        eff_metadata = dict(metadata or {})
        if scan_res.detected:
            eff_metadata["indirect_injection_sanitized"] = True
            eff_metadata["indirect_injection_categories"] = list(scan_res.categories)

        with self._ingest_lock:
            # Prune previous graph triples for this doc_id on re-ingest so stale entities never linger
            self._prune_doc_from_graph_locked(doc_id)

            prepared = prepare_document_chunks(
                doc_id,
                raw_text,
                metadata=eff_metadata,
                firewall_shield=getattr(self.rag_pipeline, "_tuong_lua", None),
                scan_security=bool(getattr(self.rag_pipeline, "quet_bao_mat", True)),
                max_chars=max_chars,
                overlap_chars=overlap_chars,
            )
            clean_text = prepared["clean_text"]
            smart_chunks = prepared["smart_chunks"]
            table_chunk_count = prepared["table_chunk_count"]
            ingest_meta = prepared["ingest_meta"]
            chunk_texts = prepared["chunk_texts"]
            chunk_ids = prepared["chunk_ids"]
            chunk_metas = prepared["chunk_metas"]

            store = self.rag_pipeline.csdl_vector
            if isinstance(store, KhoTriThucVAIDB):
                store.xoa_tai_lieu(doc_id)
                if chunk_texts:
                    vecs = self._embed_texts_np(chunk_texts, mode="passage")
                    if len(store._ids) > 0 and vecs.shape[1] != store.kich_thuoc:
                        raise ValueError(
                            f"Embedding dimension mismatch ({vecs.shape[1]}d vs existing .vaidb {store.kich_thuoc}d). "
                            "Call POST /api/rag/reindex first to migrate existing chunks."
                        )
                    store.chen_batch(chunk_ids, vecs, chunk_metas)
                    # Dual-write to shared HA vector backend (Qdrant / pgvector) when configured
                    vec_backend = getattr(self.cluster_runtime, "vector", None)
                    if vec_backend is not None and callable(getattr(vec_backend, "is_cluster_shared", None)) and vec_backend.is_cluster_shared():
                        try:
                            if callable(getattr(vec_backend, "ensure_collection", None)):
                                vec_backend.ensure_collection(self.tenant_id, dim=int(vecs.shape[1]))
                            if callable(getattr(vec_backend, "upsert_chunks", None)):
                                vec_backend.upsert_chunks(
                                    tenant_id=self.tenant_id,
                                    doc_id=doc_id,
                                    chunks=[
                                        (ctext, vec.tolist(), {**cmeta, "chunk_id": cid})
                                        for cid, ctext, vec, cmeta in zip(chunk_ids, chunk_texts, vecs, chunk_metas)
                                    ],
                                )
                        except Exception as exc:
                            self._shared_vector_errors += 1
                            self._last_shared_vector_error = f"upsert({doc_id}): {exc}"[:240]
                            self._logger.warning(
                                "Shared vector dual-write failed for tenant=%s doc=%s (degraded to local .vaidb): %s",
                                self.tenant_id,
                                doc_id,
                                exc,
                            )

                sha = hashlib.sha256(clean_text.encode("utf-8")).hexdigest()
                store.ghi_nhan_tai_lieu(
                    ma_tai_lieu=doc_id,
                    sha256_noi_dung=sha,
                    so_chunks=len(smart_chunks),
                    duong_dan_nguon=ingest_meta.get("source") or ingest_meta.get("duong_dan_tep"),
                    kich_thuoc_bytes=len(clean_text.encode("utf-8")),
                    metadata=ingest_meta,
                )
                self._set_vaidb_meta(store, "embedding_fingerprint", self._active_embedding_fingerprint())
                try:
                    self.rag_pipeline.trich_xuat._van_ban_goc[doc_id] = clean_text
                except Exception:
                    pass
                chunks = len(smart_chunks)
            else:
                chunks = self.rag_pipeline.them_tai_lieu(doc_id, clean_text, metadata=ingest_meta)

            triples_count = index_document_graph(
                self.graph_extractor,
                self.graph_store,
                self._graph_provenance_file,
                doc_id,
                clean_text,
            )
            self._hnsw_dirty = True
            self._maybe_refresh_hnsw_locked()
            stats = self.get_stats()
        return {
            "status": "ok",
            "doc_id": doc_id,
            "chunks": chunks,
            "chunking_mode": "table_aware",
            "table_chunks": table_chunk_count,
            "triples_extracted": triples_count,
            "security_scan": security_scan,
            "stats": stats,
        }

    def ingest_file(self, file_path: str, chunk_size: int = 300) -> Dict[str, Any]:
        if not os.path.exists(file_path):
            raise FileNotFoundError(f"Document not found: {file_path}")
        path = Path(file_path)
        doc_id = path.name

        text, fmt_label, extra_meta = self.extract_document_text(path)
        if not text.strip():
            raise ValueError(f"No readable text extracted from '{file_path}'.")

        meta = {"source": str(path), "filename": path.name, "size_bytes": path.stat().st_size, **extra_meta}
        raw_cs = max(50, int(chunk_size))
        eff_max_chars = max(240, raw_cs * 3) if raw_cs <= 400 else raw_cs
        with self._ingest_lock:
            prev_chunk_size = self.rag_pipeline.cat_van_ban.kich_thuoc
            self.rag_pipeline.cat_van_ban.kich_thuoc = raw_cs
            try:
                res = self.ingest_text(
                    doc_id=doc_id,
                    text=text,
                    metadata=meta,
                    max_chars=eff_max_chars,
                    overlap_chars=min(120, eff_max_chars // 6),
                )
                res["format"] = fmt_label
                res["ocr_used"] = bool(extra_meta.get("ocr_used", False))
                res["char_count"] = len(text)
                return res
            finally:
                self.rag_pipeline.cat_van_ban.kich_thuoc = prev_chunk_size

    def list_documents(self) -> List[Dict[str, Any]]:
        """List all indexed documents in `.vaidb` with chunk counts, formats, and timestamps."""
        return list_vaidb_documents(self.rag_pipeline.csdl_vector, default_tenant_id=self.tenant_id)

    def get_document_chunks(self, doc_id: str, limit: int = 50) -> Dict[str, Any]:
        """Inspect indexed text chunks for a specific `doc_id` inside `.vaidb`."""
        return get_vaidb_document_chunks(
            self.rag_pipeline.csdl_vector,
            doc_id,
            limit=limit,
            default_tenant_id=self.tenant_id,
        )

    def delete_document(self, doc_id: str) -> Dict[str, Any]:
        """Delete a document and all of its indexed vectors/FTS entries from `.vaidb`, graph, and local upload cache."""
        clean_id = (doc_id or "").strip()
        if not clean_id:
            raise ValueError("doc_id is required.")
        with self._ingest_lock:
            deleted_chunks = 0
            try:
                deleted_chunks = int(self.rag_pipeline.xoa_tai_lieu(clean_id) or 0)
            except Exception:
                store = self.rag_pipeline.csdl_vector
                if isinstance(store, KhoTriThucVAIDB):
                    deleted_chunks = int(store.xoa_tai_lieu(clean_id) or 0)

            vec_backend = getattr(self.cluster_runtime, "vector", None)
            if vec_backend is not None and callable(getattr(vec_backend, "is_cluster_shared", None)) and vec_backend.is_cluster_shared():
                try:
                    if callable(getattr(vec_backend, "delete_document", None)):
                        vec_backend.delete_document(tenant_id=self.tenant_id, doc_id=clean_id)
                except Exception as exc:
                    self._shared_vector_errors += 1
                    self._last_shared_vector_error = f"delete({clean_id}): {exc}"[:240]
                    self._logger.warning(
                        "Shared vector delete_document failed for tenant=%s doc=%s: %s",
                        self.tenant_id,
                        clean_id,
                        exc,
                    )

            pruned_graph_edges = 0
            try:
                pruned_graph_edges = self._prune_doc_from_graph_locked(clean_id)
            except Exception:
                pass

            upload_dir = (self.config.outputs_dir / "rag_docs").resolve()
            if upload_dir.exists():
                cand = (upload_dir / clean_id).resolve()
                if upload_dir in cand.parents and cand.is_file():
                    try:
                        cand.unlink()
                    except OSError:
                        pass

            self._hnsw_dirty = True
            self._maybe_refresh_hnsw_locked()
            stats = self.get_stats()
        return {
            "status": "deleted",
            "doc_id": clean_id,
            "deleted_chunks": deleted_chunks,
            "pruned_graph_edges": pruned_graph_edges,
            "stats": stats,
        }

    def _maybe_refresh_hnsw_locked(self) -> None:
        """Auto-rebuild HNSW index after ingest/delete once enabled so searches don't silently degrade to linear scan."""
        if not self._hnsw_enabled or not self._hnsw_dirty:
            return
        store = self.rag_pipeline.csdl_vector
        if isinstance(store, KhoTriThucVAIDB):
            try:
                m, ef_c, ef_s = self._hnsw_params
                store.xay_dung_chi_muc_hnsw(m=m, ef_construction=ef_c, ef_search=ef_s, luu_xuong_dia=True)
                self._hnsw_dirty = False
            except Exception:
                pass

    def build_hnsw_index(self, m: int = 12, ef_construction: int = 64, ef_search: int = 48) -> Dict[str, Any]:
        store = self.rag_pipeline.csdl_vector
        if isinstance(store, KhoTriThucVAIDB):
            with self._ingest_lock:
                self._hnsw_params = (int(m), int(ef_construction), int(ef_search))
                info = store.xay_dung_chi_muc_hnsw(
                    m=m,
                    ef_construction=ef_construction,
                    ef_search=ef_search,
                    luu_xuong_dia=True,
                )
                self._hnsw_enabled = True
                self._hnsw_dirty = False
            return {"status": "ok", "index": "HNSW", "detail": info, "stats": self.get_stats()}
        return {"status": "skipped", "message": "Active vector store is not KhoTriThucVAIDB."}

    # ------------------------------------------------------------------
    # Hybrid Retrieval, Citations, Rerank & Evaluation (rag_eval)
    # ------------------------------------------------------------------
    def _vector_search_vaidb(self, query: str, top_k: int = 10) -> List[Dict[str, Any]]:
        """Run dense/vector search directly against `.vaidb` using active query embedder (E5 query-prefix aware)."""
        store = self.rag_pipeline.csdl_vector
        if not isinstance(store, KhoTriThucVAIDB) or len(store._ids) == 0:
            return []
        try:
            q_vec = self._embed_texts_np([query], mode="query")[0]
        except Exception:
            return []
        if q_vec.shape[0] != store.kich_thuoc:
            return []
        hits = store.tim_kiem(q_vec, top_k=max(1, int(top_k)))
        normalized: List[Dict[str, Any]] = []
        for h in hits or []:
            meta = h.get("metadata") if isinstance(h.get("metadata"), dict) else {}
            cid = str(h.get("ma") or h.get("id") or "")
            score = float(h.get("diem", h.get("score", 0.0)) or 0.0)
            nd = str(meta.get("noi_dung") or h.get("noi_dung") or "")
            normalized.append(
                {
                    "id": cid,
                    "ma": cid,
                    "noi_dung": nd,
                    "diem": round(score, 6),
                    "vector_score": round(score, 6),
                    "metadata": meta,
                    "tai_lieu_goc": meta.get("tai_lieu_goc") or meta.get("doc_id") or "",
                }
            )
        return normalized

    def _hybrid_retrieve(self, question: str, top_k: int = 5, *, rerank: bool = True) -> Tuple[List[Dict[str, Any]], str, str]:
        """Run unified Vector (ONNX/ST/Hash) + Unlimited SQLite FTS5 BM25 + canonical-ID RRF + dense-aware rerank."""
        cap = max(1, int(top_k))
        store = self.rag_pipeline.csdl_vector
        vec_hits: List[Dict[str, Any]] = []
        vec_backend = getattr(self.cluster_runtime, "vector", None)
        if (
            vec_backend is not None
            and callable(getattr(vec_backend, "is_cluster_shared", None))
            and vec_backend.is_cluster_shared()
            and callable(getattr(vec_backend, "search", None))
        ):
            try:
                q_vec = self._embed_texts_np([question], mode="query")[0].tolist()
                cluster_hits = list(
                    vec_backend.search(
                        tenant_id=self.tenant_id,
                        query_vector=q_vec,
                        top_k=max(cap * 3, 15),
                    )
                    or []
                )
                for ch in cluster_hits:
                    if not isinstance(ch, dict):
                        continue
                    c_meta = ch.get("metadata") if isinstance(ch.get("metadata"), dict) else {}
                    c_txt = str(ch.get("text") or c_meta.get("noi_dung") or "")
                    vec_hits.append(
                        {
                            "ma": str(ch.get("id") or ch.get("chunk_id") or ""),
                            "diem": float(ch.get("score") or 0.0),
                            "vector_score": float(ch.get("score") or 0.0),
                            "noi_dung": c_txt,
                            "metadata": {**c_meta, "noi_dung": c_txt, "doc_id": ch.get("doc_id") or c_meta.get("doc_id")},
                        }
                    )
            except Exception as exc:
                self._shared_vector_errors += 1
                self._last_shared_vector_error = f"search: {exc}"[:240]
                self._logger.warning(
                    "Shared vector search failed for tenant=%s (degraded to local .vaidb): %s",
                    self.tenant_id,
                    exc,
                )
                vec_hits = []
        if not vec_hits:
            if isinstance(store, KhoTriThucVAIDB):
                vec_hits = self._vector_search_vaidb(question, top_k=max(cap * 3, 15))
            else:
                vec_hits = list(self.rag_pipeline.tim_kiem(question, top_k=max(cap * 2, 10)) or [])

        bm25_hits: List[Dict[str, Any]] = []
        lexical_engine = "none"
        try:
            bm25_hits = self.hybrid_bm25_search(question, top_k=max(cap * 3, 15))
            if bm25_hits:
                lexical_engine = str(bm25_hits[0].get("lexical_engine") or "sqlite_fts5_bm25")
        except Exception:
            bm25_hits = []

        raw_sources, retrieval_mode = fuse_hybrid_hits(vec_hits, bm25_hits, top_k=cap)

        is_dense = self._onnx_embedder is not None or bool(
            getattr(getattr(self.rag_pipeline, "_embedder", None), "la_ngu_nghia_that", False)
        )
        sources = (
            self.rerank_sources(question, raw_sources, dense_mode=is_dense)
            if (rerank and len(raw_sources) > 1)
            else raw_sources
        )
        return sources[:cap], retrieval_mode, lexical_engine

    def search(self, query: str, top_k: int = 5) -> List[Dict[str, Any]]:
        sources, _, _ = self._hybrid_retrieve(query, top_k=top_k, rerank=True)
        return sources

    @staticmethod
    def build_citations(sources: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        return build_citations(sources)

    @classmethod
    def _tokenize_vn(cls, text: str) -> List[str]:
        return tokenize_vn(text)

    @classmethod
    def rerank_sources(
        cls,
        question: str,
        sources: List[Dict[str, Any]],
        *,
        dense_mode: bool = False,
    ) -> List[Dict[str, Any]]:
        return rerank_sources(question, sources, dense_mode=dense_mode)

    @classmethod
    def verify_citations(
        cls,
        answer: str,
        citations: List[Dict[str, Any]],
        graph_context: Optional[List[Dict[str, str]]] = None,
    ) -> Dict[str, Any]:
        return verify_citations(answer, citations, graph_context=graph_context)

    def embed_texts(self, texts: List[str], *, mode: str = "query") -> List[List[float]]:
        """Generate dense embedding vectors using active ONNX CPU / SentenceTransformers / BoNhungVanBan backend."""
        if not texts:
            return []
        mat = self._embed_texts_np(texts, mode=mode)
        return [[round(float(x), 6) for x in row] for row in mat.tolist()]

    def get_embedding_status(self) -> Dict[str, Any]:
        return build_embedding_status(
            rag_pipeline=self.rag_pipeline,
            onnx_embedder=self._onnx_embedder,
            embeddings_dir=self.config.embeddings_dir,
            strict_production=bool(self.config.strict_production),
        )

    def setup_onnx_embedding(
        self,
        preset_or_path: str = DEFAULT_ONNX_EMBEDDING_PRESET,
        *,
        auto_reindex: bool = True,
        hf_token: str = "",
    ) -> Dict[str, Any]:
        """Provision or activate a CPU-native ONNX INT8 dense embedding bundle and optionally re-index `.vaidb`."""
        target = str(preset_or_path or DEFAULT_ONNX_EMBEDDING_PRESET).strip() or DEFAULT_ONNX_EMBEDDING_PRESET

        rt = check_onnx_runtime_support()
        if not rt["available"]:
            raise RuntimeError(
                f"Thiếu thư viện ONNX CPU ({', '.join(rt['missing'])}). "
                f"Cài nhanh (không cần PyTorch): `{rt['install_cmd']}`"
            )

        with self._ingest_lock:
            bundle_dir, model_id, provision_info = resolve_onnx_bundle_target(
                target,
                self.config.embeddings_dir,
                offline_mode=self.config.offline_mode,
                hf_token=hf_token,
            )

            new_embedder = load_onnx_embedder_from_dir(bundle_dir, model_id=model_id)
            write_active_bundle_config(self.config.embeddings_dir, model_id=new_embedder.model_id, bundle_dir=bundle_dir)

            prev_onnx = self._onnx_embedder
            self._onnx_embedder = new_embedder
            self.rag_pipeline.ham_embed = new_embedder
            self.rag_pipeline._embedder = new_embedder
            if hasattr(self.rag_pipeline, "trich_xuat"):
                self.rag_pipeline.trich_xuat.ham_embed = new_embedder
            if prev_onnx is not None and prev_onnx is not new_embedder:
                try:
                    prev_onnx.close()
                except Exception:
                    pass

            reindex_res: Optional[Dict[str, Any]] = None
            store = self.rag_pipeline.csdl_vector
            if isinstance(store, KhoTriThucVAIDB):
                if len(store._ids) == 0:
                    if store.kich_thuoc != new_embedder.kich_thuoc:
                        store._cap_nhat_kich_thuoc_meta(new_embedder.kich_thuoc)
                    self._set_vaidb_meta(store, "embedding_fingerprint", new_embedder.fingerprint)
                elif auto_reindex:
                    reindex_res = self.reindex_embeddings()

            return {
                "status": "ok",
                "provision": provision_info,
                "reindexed": reindex_res,
                "embedding_status": self.get_embedding_status(),
            }

    def reindex_embeddings(self) -> Dict[str, Any]:
        """Atomically re-embed all chunks in `.vaidb` with the active embedder, sync FTS5, and refresh HNSW."""
        store = self.rag_pipeline.csdl_vector
        if not isinstance(store, KhoTriThucVAIDB):
            return {"status": "skipped", "reindexed_chunks": 0, "message": "Active vector store is not KhoTriThucVAIDB."}

        with self._ingest_lock:
            res = reindex_vaidb_embeddings(
                store=store,
                tenant_id=self.tenant_id,
                active_fp=self._active_embedding_fingerprint(),
                onnx_embedder=self._onnx_embedder,
                rag_pipeline=self.rag_pipeline,
                embed_passages_fn=lambda txts: self._embed_texts_np(txts, mode="passage"),
            )
            if int(res.get("reindexed_chunks", 0)) > 0:
                self._hnsw_dirty = True
                self._maybe_refresh_hnsw_locked()
            res["embedding_status"] = self.get_embedding_status()
            return res

    def query(
        self,
        question: str,
        top_k: int = 5,
        evaluate_ragas: bool = True,
        use_graph: bool = True,
        rerank: bool = True,
        verify_citations: bool = True,
    ) -> Dict[str, Any]:
        self._assert_production_embedding_ready()
        hist = getattr(self.rag_pipeline, "_lich_su", None)
        if isinstance(hist, list) and len(hist) > 200:
            del hist[:-200]

        # Step 1: Enforce input AI Firewall before retrieval (matches RAGPipeline.hoi security boundary)
        fw_shield = getattr(self.rag_pipeline, "_tuong_lua", None)
        if getattr(self.rag_pipeline, "bat_tuong_lua", False) and fw_shield is not None:
            try:
                kq_in = fw_shield.kiem_tra_dau_vao(str(question))
                if isinstance(kq_in, dict) and not kq_in.get("an_toan", True):
                    return {
                        "question": question,
                        "answer": f"[Bị chặn bởi Tường lửa AI]: {kq_in.get('ly_do', 'Nội dung không an toàn')}",
                        "blocked": True,
                        "sources": [],
                        "citations": [],
                        "graph_context": [],
                        "citation_verification": None,
                        "source_count": 0,
                        "ragas": None,
                        "retrieval_mode": "blocked",
                        "lexical_engine": "none",
                        "embedding_status": self.get_embedding_status(),
                    }
            except Exception:
                pass

        # Step 2: Unified Dense/Vector + Unlimited SQLite FTS5 BM25 + RRF + Dense-Aware Rerank
        sources, retrieval_mode, lexical_engine = self._hybrid_retrieve(question, top_k=top_k, rerank=rerank)
        citations = self.build_citations(sources)
        graph_context = self.retrieve_graph_context(question) if use_graph else []
        contexts: List[str] = [c["text"] for c in citations if c.get("text")]
        if graph_context:
            contexts.extend(f"{t['subject']} {t['relation']} {t['object']}" for t in graph_context[:5])

        # Step 3: Single-pass answer synthesis AFTER rerank & GraphRAG enrichment
        enriched_sources: List[Dict[str, Any]] = list(sources)
        if graph_context:
            graph_summary = "; ".join(
                f"{t['subject']} — {t['relation']} — {t['object']}" for t in graph_context[:5]
            )
            enriched_sources.append(
                {
                    "id": "graph_rag_context",
                    "noi_dung": f"[Ngữ cảnh đồ thị tri thức GraphRAG]: {graph_summary}",
                    "metadata": {"doc_id": "graph_rag", "source": "knowledge_graph"},
                }
            )

        if enriched_sources:
            gen_fn = getattr(self.rag_pipeline, "ham_sinh", None)
            if callable(gen_fn):
                answer_text = str(gen_fn(question, enriched_sources) or "")
            else:
                answer_text = str(self.rag_pipeline._sinh_tra_loi_don_gian(question, enriched_sources) or "")
            if getattr(self.rag_pipeline, "bat_tuong_lua", False) and fw_shield is not None and answer_text:
                answer_text = str(fw_shield.loc_dau_ra(answer_text))
        else:
            answer_text = "Không tìm thấy thông tin liên quan trong kho tài liệu."

        citation_verification = (
            self.verify_citations(answer_text, citations, graph_context) if verify_citations else None
        )
        ragas = (
            evaluate_ragas_sample(
                self.rag_evaluator,
                question=question,
                answer=answer_text,
                contexts=contexts,
            )
            if (evaluate_ragas and contexts)
            else None
        )
        return {
            "question": question,
            "answer": answer_text,
            "sources": sources,
            "citations": citations,
            "graph_context": graph_context,
            "citation_verification": citation_verification,
            "source_count": len(sources) if sources else len(contexts),
            "ragas": ragas,
            "retrieval_mode": retrieval_mode,
            "lexical_engine": lexical_engine,
            "embedding_status": self.get_embedding_status(),
        }

    def shared_vector_health(self) -> Dict[str, Any]:
        vec_backend = getattr(self.cluster_runtime, "vector", None)
        shared = bool(
            vec_backend is not None
            and callable(getattr(vec_backend, "is_cluster_shared", None))
            and vec_backend.is_cluster_shared()
        )
        return {
            "enabled": shared,
            "backend": getattr(vec_backend, "backend_type", "vaidb") if vec_backend is not None else "vaidb",
            "tenant_id": self.tenant_id,
            "status": "disabled" if not shared else ("degraded" if self._shared_vector_errors > 0 else "ok"),
            "error_count": self._shared_vector_errors,
            "last_error": self._last_shared_vector_error,
        }

    def get_stats(self) -> Dict[str, Any]:
        stats = self.rag_pipeline.thong_ke()
        store = self.rag_pipeline.csdl_vector
        vaidb_stats = store.thong_ke() if isinstance(store, KhoTriThucVAIDB) else {}
        return {
            "pipeline": stats,
            "vaidb": vaidb_stats,
            "embedding_status": self.get_embedding_status(),
            "shared_vector_health": self.shared_vector_health(),
            "graph": {
                "nodes": self.graph_store.graph.number_of_nodes(),
                "edges": self.graph_store.graph.number_of_edges(),
            },
        }

    # ------------------------------------------------------------------
    # Multi-Workspace Chat Sessions & Feedback (QuanLyPhienChatWorkspace)
    # ------------------------------------------------------------------
    def list_workspaces(self) -> List[Dict[str, Any]]:
        return self.workspace_store.danh_sach_workspace()

    def get_workspace(self, workspace_id: str) -> Optional[Dict[str, Any]]:
        wid = (workspace_id or "").strip()
        if not wid:
            return None
        for ws in self.list_workspaces():
            if str(ws.get("ma_workspace") or "") == wid:
                return ws
        return None

    def get_session_info(self, session_id: str) -> Optional[Dict[str, Any]]:
        sid = (session_id or "").strip()
        if not sid:
            return None
        with self.workspace_store._lock:
            row = self.workspace_store._conn.execute(
                "SELECT ma_phien, ma_workspace, tieu_de, nguoi_tao FROM chat_sessions WHERE ma_phien = ?",
                (sid,),
            ).fetchone()
            return dict(row) if row is not None else None

    def get_message_workspace_id(self, message_id: int) -> Optional[str]:
        with self.workspace_store._lock:
            row = self.workspace_store._conn.execute(
                """
                SELECT s.ma_workspace
                FROM chat_messages m
                JOIN chat_sessions s ON m.ma_phien = s.ma_phien
                WHERE m.id = ?
                """,
                (int(message_id),),
            ).fetchone()
            return str(row["ma_workspace"]) if row is not None else None

    def create_workspace(self, name: str, description: str = "", owner: str = "local") -> Dict[str, Any]:
        res = self.workspace_store.tao_workspace(ten=name, mo_ta=description, chu_so_huu=owner)
        clean_owner = (owner or "local").strip() or "local"
        ma_ws = str(res.get("ma_workspace") or "")
        if ma_ws and clean_owner != str(res.get("chu_so_huu") or ""):
            with self.workspace_store._lock:
                self.workspace_store._conn.execute(
                    "UPDATE workspaces SET chu_so_huu = ? WHERE ma_workspace = ?",
                    (clean_owner, ma_ws),
                )
                self.workspace_store._conn.commit()
            res = dict(res)
            res["chu_so_huu"] = clean_owner
        return res

    def list_sessions(self, workspace_id: Optional[str] = None) -> List[Dict[str, Any]]:
        return self.workspace_store.danh_sach_phien_chat(ma_workspace=workspace_id)

    def create_session(self, workspace_id: str = "mac_dinh", title: str = "Phiên mới") -> Dict[str, Any]:
        return self.workspace_store.tao_phien_chat(ma_workspace=workspace_id, tieu_de=title)

    def send_workspace_message(self, session_id: str, message: str) -> Dict[str, Any]:
        rag_override: Optional[RAGPipeline] = self.rag_pipeline
        sess = self.get_session_info(session_id)
        if sess:
            ma_ws = str(sess.get("ma_workspace") or "mac_dinh")
            if ma_ws != "mac_dinh":
                try:
                    ws_rag = self.workspace_store.lay_rag_workspace(ma_ws)
                    ws_stats = ws_rag.thong_ke() if ws_rag is not None else {}
                    if int(ws_stats.get("so_tai_lieu", 0) or 0) > 0 or int(ws_stats.get("so_chunks", 0) or 0) > 0:
                        rag_override = None
                except Exception:
                    rag_override = self.rag_pipeline
        return self.workspace_store.gui_tin_nhan(
            ma_phien=session_id,
            cau_hoi=message,
            rag_override=rag_override,
        )

    def get_session_history(self, session_id: str) -> List[Dict[str, Any]]:
        return self.workspace_store.lay_lich_su_phien(ma_phien=session_id)

    def rate_workspace_message(
        self,
        message_id: int,
        rating: str,
        corrected_answer: Optional[str] = None,
    ) -> Dict[str, Any]:
        return self.workspace_store.danh_gia_tin_nhan(
            id_tin_nhan=int(message_id),
            danh_gia=rating,
            cau_tra_loi_sua=corrected_answer,
        )

    def export_workspace_dpo(
        self,
        workspace_id: Optional[str] = None,
        mask_pii: bool = True,
        filter_noise: bool = True,
        extra_dpo_pairs: Optional[List[Dict[str, Any]]] = None,
    ) -> Dict[str, Any]:
        out_file = self.config.outputs_dir / "workspace_dpo_dataset.jsonl"
        res = self.workspace_store.xuat_tap_du_lieu_dpo(
            duong_dan_jsonl=out_file,
            ma_workspace=workspace_id,
            an_pii=mask_pii,
            loc_nhieu=filter_noise,
            thu_muc_xuat_cho_phep=self.config.outputs_dir,
        )
        added_chat = append_extra_dpo_pairs(out_file, extra_dpo_pairs, mask_pii=mask_pii)
        if isinstance(res, dict):
            res = dict(res)
            res["chat_studio_pairs_added"] = added_chat
            if "so_cap_dpo" in res and isinstance(res["so_cap_dpo"], int):
                res["so_cap_dpo"] += added_chat
        return res

    def close(self) -> None:
        if self._onnx_embedder is not None:
            try:
                self._onnx_embedder.close()
            except Exception:
                pass
            self._onnx_embedder = None
        try:
            self.rag_pipeline.dong()
        except Exception:
            pass
        try:
            self.workspace_store.dong()
        except Exception:
            pass


__all__ = [
    "RagService",
    "TableAwareChunker",
    "VietnameseBM25Scorer",
    "ONNXDenseEmbedder",
    "HttpRemoteDenseEmbedder",
    "ONNX_EMBEDDING_CATALOG",
    "DEFAULT_ONNX_EMBEDDING_PRESET",
    "build_fts5_vietnamese_query",
    "fold_vietnamese",
    "rrf_fuse",
    "extract_document_text",
    "extract_docx_text",
    "extract_xlsx_text",
    "extract_pptx_text",
    "extract_csv_text",
    "run_ocr_on_image",
    "chunk_document_smart",
    "prepare_document_chunks",
    "read_zip_member_bounded",
    "parse_xml_safe",
    "load_graph_provenance",
    "save_graph_provenance",
    "prune_doc_from_graph",
    "index_document_graph",
    "build_citations",
    "rerank_sources",
    "verify_citations",
    "evaluate_ragas_sample",
    "tokenize_vn",
    "_MAX_ZIP_XML_BYTES",
    "_IMAGE_EXTENSIONS",
    "_PAGE_MARKER_RE",
    "_XML_ENTITY_BOMB_RE",
    "_LEGAL_REF_RE",
]
