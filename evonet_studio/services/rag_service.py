"""RAG Studio (.vaidb HNSW/IVF), Real GraphRAG (NetworkX), RAGAS Evaluation, and Workspaces."""

from __future__ import annotations

import os
import threading
from pathlib import Path
from typing import Any, Dict, List, Optional

from vietnamese_ai.rag.evaluation import DanhGiaRAG
from vietnamese_ai.rag.graph.extractor import GraphExtractor
from vietnamese_ai.rag.graph.graph_store import NetworkXStore
from vietnamese_ai.rag.rag_pipeline import RAGPipeline
from vietnamese_ai.rag.vaidb_store import KhoTriThucVAIDB
from vietnamese_ai.ui.workspace_store import QuanLyPhienChatWorkspace

from evonet_studio.core.config import StudioConfig


class RagService:
    """Manages persistent .vaidb RAG, real GraphRAG extraction, RAGAS scoring, and Workspace chat."""

    def __init__(self, config: StudioConfig) -> None:
        self.config = config
        self._ingest_lock = threading.RLock()
        self.rag_pipeline = RAGPipeline(
            kich_thuoc_chunk=300,
            chong_chong_chunk=60,
            che_do_tim_kiem="hybrid",
            backend="vaidb",
            duong_dan_vaidb=str(config.vaidb_path),
            quet_bao_mat=True,
            bat_tuong_lua=True,
        )
        self.graph_extractor = GraphExtractor(use_slm=True)
        self.graph_store = NetworkXStore(file_path=str(config.data_dir / "knowledge_graph.json"))
        self.rag_evaluator = DanhGiaRAG()
        self.workspace_store = QuanLyPhienChatWorkspace(
            thu_muc_du_lieu=config.workspaces_dir,
            bat_xac_thuc=False,
            dung_vaidb_cho_workspace=True,
        )

    def ingest_text(self, doc_id: str, text: str, metadata: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        with self._ingest_lock:
            chunks = self.rag_pipeline.them_tai_lieu(doc_id, text, metadata=metadata)
            triples = self.graph_extractor.trich_xuat(text)
            if triples:
                self.graph_store.them_nhieu(triples)
            else:
                # Always connect document node to summary keyword nodes so GraphRAG has structure
                words = [w.strip(".,:;!?()[]{}") for w in text.split() if len(w.strip(".,:;!?()[]{}")) > 4]
                top_terms = list(dict.fromkeys(words))[:6]
                for term in top_terms:
                    self.graph_store.them_bo_ba(doc_id, "đề cập", term)
            try:
                self.graph_store.luu_do_thi()
            except Exception:
                pass
            stats = self.get_stats()
        return {
            "status": "ok",
            "doc_id": doc_id,
            "chunks": chunks,
            "triples_extracted": len(triples),
            "stats": stats,
        }

    def ingest_file(self, file_path: str, chunk_size: int = 300) -> Dict[str, Any]:
        if not os.path.exists(file_path):
            raise FileNotFoundError(f"Document not found: {file_path}")
        path = Path(file_path)
        doc_id = path.name

        text = ""
        if path.suffix.lower() == ".pdf":
            from pypdf import PdfReader

            reader = PdfReader(str(path))
            for page in reader.pages:
                extracted = page.extract_text() or ""
                text += extracted + "\n"
        else:
            with open(path, "r", encoding="utf-8", errors="ignore") as f:
                text = f.read()

        if not text.strip():
            raise ValueError(f"No readable text extracted from '{file_path}'.")

        with self._ingest_lock:
            prev_chunk_size = self.rag_pipeline.cat_van_ban.kich_thuoc
            self.rag_pipeline.cat_van_ban.kich_thuoc = max(50, int(chunk_size))
            try:
                return self.ingest_text(doc_id=doc_id, text=text, metadata={"source": str(path)})
            finally:
                self.rag_pipeline.cat_van_ban.kich_thuoc = prev_chunk_size

    def build_hnsw_index(self, m: int = 12, ef_construction: int = 64, ef_search: int = 48) -> Dict[str, Any]:
        store = self.rag_pipeline.csdl_vector
        if isinstance(store, KhoTriThucVAIDB):
            info = store.xay_dung_chi_muc_hnsw(
                m=m,
                ef_construction=ef_construction,
                ef_search=ef_search,
                luu_xuong_dia=True,
            )
            return {"status": "ok", "index": "HNSW", "detail": info, "stats": self.get_stats()}
        return {"status": "skipped", "message": "Active vector store is not KhoTriThucVAIDB."}

    def search(self, query: str, top_k: int = 5) -> List[Dict[str, Any]]:
        return self.rag_pipeline.tim_kiem(query, top_k=top_k)

    def query(self, question: str, top_k: int = 5, evaluate_ragas: bool = True) -> Dict[str, Any]:
        res = self.rag_pipeline.hoi(question, top_k=top_k)
        contexts: List[str] = []
        for src in res.get("nguon", []):
            txt = (src.get("metadata") or {}).get("noi_dung") or src.get("noi_dung") or ""
            if txt:
                contexts.append(str(txt))
        ragas = None
        if evaluate_ragas and contexts:
            try:
                ragas = self.rag_evaluator.cham_diem_mau(
                    cau_hoi=question,
                    tra_loi=str(res.get("tra_loi", "")),
                    ngu_canh=contexts,
                )
            except Exception as exc:
                ragas = {"error": str(exc)}
        return {
            "question": question,
            "answer": res.get("tra_loi", ""),
            "sources": res.get("nguon", []),
            "source_count": res.get("so_luong_nguon", len(contexts)),
            "ragas": ragas,
        }

    def get_knowledge_graph(self, limit: int = 60) -> Dict[str, Any]:
        g = self.graph_store.graph
        nodes = [{"id": str(n), "label": str(n)} for n in list(g.nodes())[:limit]]
        node_ids = {n["id"] for n in nodes}
        edges = []
        for u, v, data in g.edges(data=True):
            if str(u) in node_ids and str(v) in node_ids:
                edges.append(
                    {
                        "source": str(u),
                        "target": str(v),
                        "label": str(data.get("relation", "")),
                    }
                )
        return {
            "node_count": g.number_of_nodes(),
            "edge_count": g.number_of_edges(),
            "nodes": nodes,
            "edges": edges,
        }

    def get_stats(self) -> Dict[str, Any]:
        stats = self.rag_pipeline.thong_ke()
        store = self.rag_pipeline.csdl_vector
        vaidb_stats = store.thong_ke() if isinstance(store, KhoTriThucVAIDB) else {}
        return {
            "pipeline": stats,
            "vaidb": vaidb_stats,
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

    def create_workspace(self, name: str, description: str = "", owner: str = "local") -> Dict[str, Any]:
        return self.workspace_store.tao_workspace(ten=name, mo_ta=description, chu_so_huu=owner)

    def list_sessions(self, workspace_id: Optional[str] = None) -> List[Dict[str, Any]]:
        return self.workspace_store.danh_sach_phien_chat(ma_workspace=workspace_id)

    def create_session(self, workspace_id: str = "mac_dinh", title: str = "Phiên mới") -> Dict[str, Any]:
        return self.workspace_store.tao_phien_chat(ma_workspace=workspace_id, tieu_de=title)

    def send_workspace_message(self, session_id: str, message: str) -> Dict[str, Any]:
        return self.workspace_store.gui_tin_nhan(
            ma_phien=session_id,
            cau_hoi=message,
            rag_override=self.rag_pipeline,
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
    ) -> Dict[str, Any]:
        out_file = self.config.outputs_dir / "workspace_dpo_dataset.jsonl"
        return self.workspace_store.xuat_tap_du_lieu_dpo(
            duong_dan_jsonl=out_file,
            ma_workspace=workspace_id,
            an_pii=mask_pii,
            loc_nhieu=filter_noise,
            thu_muc_xuat_cho_phep=self.config.outputs_dir,
        )

    def close(self) -> None:
        try:
            self.rag_pipeline.dong()
        except Exception:
            pass
        try:
            self.workspace_store.dong()
        except Exception:
            pass
