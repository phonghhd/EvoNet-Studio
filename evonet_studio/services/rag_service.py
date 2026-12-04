"""RAG Studio (.vaidb HNSW/IVF), Multi-Format Document & OCR Extraction, Real GraphRAG, RAGAS Evaluation, and Workspaces."""

from __future__ import annotations

import csv
import io
import json
import os
import re
import tempfile
import threading
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from vietnamese_ai.rag.evaluation import DanhGiaRAG
from vietnamese_ai.rag.graph.extractor import GraphExtractor
from vietnamese_ai.rag.graph.graph_store import NetworkXStore
from vietnamese_ai.rag.rag_pipeline import RAGPipeline
from vietnamese_ai.rag.vaidb_store import KhoTriThucVAIDB
from vietnamese_ai.ui.workspace_store import QuanLyPhienChatWorkspace

from evonet_studio.core.config import StudioConfig

_MAX_ZIP_XML_BYTES = 25 * 1024 * 1024
_IMAGE_EXTENSIONS = frozenset({".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tif", ".tiff"})
_PAGE_MARKER_RE = re.compile(r"\[(?:Trang|Slide)\s+(\d+)\]", re.IGNORECASE)


class RagService:
    """Manages persistent .vaidb RAG, multi-format/OCR ingestion, document management, GraphRAG, RAGAS & Workspaces."""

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

    # ------------------------------------------------------------------
    # Multi-Format Document & OCR Text Extraction (.docx/.xlsx/.pptx/.csv/.pdf/image)
    # ------------------------------------------------------------------
    @staticmethod
    def _read_zip_member_bounded(zf: zipfile.ZipFile, name: str, max_bytes: int = _MAX_ZIP_XML_BYTES) -> bytes:
        info = zf.getinfo(name)
        if info.file_size > max_bytes:
            raise ValueError(f"Embedded document entry '{name}' exceeds maximum safe XML size.")
        with zf.open(info, "r") as fp:
            raw = fp.read(max_bytes + 1)
        if len(raw) > max_bytes:
            raise ValueError(f"Embedded document entry '{name}' exceeds maximum safe XML size.")
        return raw

    @classmethod
    def _extract_docx_text(cls, path: Path) -> str:
        try:
            import docx  # type: ignore

            doc = docx.Document(str(path))
            parts: List[str] = [p.text.strip() for p in doc.paragraphs if p.text and p.text.strip()]
            for tbl in doc.tables:
                for row in tbl.rows:
                    cells = [c.text.strip().replace("\n", " ") for c in row.cells if c.text and c.text.strip()]
                    if cells:
                        parts.append(" | ".join(cells))
            return "\n".join(parts)
        except ImportError:
            pass

        # Zero-dependency Office Open XML parser (word/document.xml)
        lines: List[str] = []
        with zipfile.ZipFile(str(path), "r") as zf:
            if "word/document.xml" not in zf.namelist():
                raise ValueError("Invalid .docx archive: missing word/document.xml")
            xml_bytes = cls._read_zip_member_bounded(zf, "word/document.xml")
        root = ET.fromstring(xml_bytes)
        w_ns = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
        for elem in root.iter():
            if elem.tag == f"{w_ns}p":
                texts = [t.text for t in elem.iter(f"{w_ns}t") if t.text]
                line = "".join(texts).strip()
                if line:
                    lines.append(line)
        return "\n".join(lines)

    @classmethod
    def _extract_xlsx_text(cls, path: Path) -> str:
        try:
            import openpyxl  # type: ignore

            wb = openpyxl.load_workbook(str(path), read_only=True, data_only=True)
            out_lines: List[str] = []
            try:
                for sheet_name in wb.sheetnames:
                    ws = wb[sheet_name]
                    out_lines.append(f"[Sheet: {sheet_name}]")
                    headers: List[str] = []
                    for r_idx, row in enumerate(ws.iter_rows(values_only=True)):
                        vals = [str(v).strip() if v is not None else "" for v in row]
                        if not any(vals):
                            continue
                        if r_idx == 0 and not headers:
                            headers = vals
                            out_lines.append(" | ".join(v for v in vals if v))
                        else:
                            if headers and len(headers) == len(vals):
                                pairs = [f"{h}: {v}" for h, v in zip(headers, vals) if v]
                                out_lines.append(" | ".join(pairs) if pairs else " | ".join(v for v in vals if v))
                            else:
                                out_lines.append(" | ".join(v for v in vals if v))
            finally:
                wb.close()
            return "\n".join(out_lines)
        except ImportError:
            pass

        # Zero-dependency Office Open XML parser for .xlsx
        out_lines = []
        with zipfile.ZipFile(str(path), "r") as zf:
            names = set(zf.namelist())
            shared_strings: List[str] = []
            if "xl/sharedStrings.xml" in names:
                ss_root = ET.fromstring(cls._read_zip_member_bounded(zf, "xl/sharedStrings.xml"))
                for si in ss_root.iter():
                    if si.tag.endswith("}si") or si.tag == "si":
                        chunks = [t.text for t in si.iter() if (t.tag.endswith("}t") or t.tag == "t") and t.text]
                        shared_strings.append("".join(chunks))

            sheet_files = sorted(
                [n for n in names if n.startswith("xl/worksheets/sheet") and n.endswith(".xml")],
                key=lambda s: int(re.search(r"sheet(\d+)\.xml$", s).group(1)) if re.search(r"sheet(\d+)\.xml$", s) else 0,
            )
            if not sheet_files:
                raise ValueError("Invalid .xlsx archive: no worksheets found")
            for idx, sf in enumerate(sheet_files, 1):
                out_lines.append(f"[Sheet {idx}]")
                s_root = ET.fromstring(cls._read_zip_member_bounded(zf, sf))
                headers: List[str] = []
                for row_el in s_root.iter():
                    if not (row_el.tag.endswith("}row") or row_el.tag == "row"):
                        continue
                    row_vals: List[str] = []
                    for c_el in row_el:
                        if not (c_el.tag.endswith("}c") or c_el.tag == "c"):
                            continue
                        cell_type = c_el.attrib.get("t", "")
                        val = ""
                        if cell_type == "inlineStr":
                            val = "".join(
                                t.text for t in c_el.iter() if (t.tag.endswith("}t") or t.tag == "t") and t.text
                            )
                        else:
                            v_el = next((ch for ch in c_el if ch.tag.endswith("}v") or ch.tag == "v"), None)
                            if v_el is not None and v_el.text is not None:
                                raw_v = v_el.text.strip()
                                if cell_type == "s" and raw_v.isdigit():
                                    s_idx = int(raw_v)
                                    val = shared_strings[s_idx] if 0 <= s_idx < len(shared_strings) else raw_v
                                else:
                                    val = raw_v
                        row_vals.append(val.strip())
                    if not any(row_vals):
                        continue
                    if not headers:
                        headers = row_vals
                        out_lines.append(" | ".join(v for v in row_vals if v))
                    elif len(headers) == len(row_vals):
                        pairs = [f"{h}: {v}" for h, v in zip(headers, row_vals) if v]
                        out_lines.append(" | ".join(pairs) if pairs else " | ".join(v for v in row_vals if v))
                    else:
                        out_lines.append(" | ".join(v for v in row_vals if v))
        return "\n".join(out_lines)

    @classmethod
    def _extract_pptx_text(cls, path: Path) -> str:
        try:
            from pptx import Presentation  # type: ignore

            prs = Presentation(str(path))
            out: List[str] = []
            for idx, slide in enumerate(prs.slides, 1):
                slide_lines: List[str] = []
                for shape in slide.shapes:
                    if getattr(shape, "has_text_frame", False):
                        txt = (shape.text_frame.text or "").strip()
                        if txt:
                            slide_lines.append(txt)
                if slide_lines:
                    out.append(f"[Slide {idx}]\n" + "\n".join(slide_lines))
            return "\n\n".join(out)
        except ImportError:
            pass

        out = []
        with zipfile.ZipFile(str(path), "r") as zf:
            slides = sorted(
                [n for n in zf.namelist() if n.startswith("ppt/slides/slide") and n.endswith(".xml")],
                key=lambda s: int(re.search(r"slide(\d+)\.xml$", s).group(1)) if re.search(r"slide(\d+)\.xml$", s) else 0,
            )
            for idx, sf in enumerate(slides, 1):
                root = ET.fromstring(cls._read_zip_member_bounded(zf, sf))
                texts = [t.text.strip() for t in root.iter() if (t.tag.endswith("}t") or t.tag == "t") and t.text and t.text.strip()]
                if texts:
                    out.append(f"[Slide {idx}]\n" + " ".join(texts))
        return "\n\n".join(out)

    @staticmethod
    def _extract_csv_text(path: Path, delimiter: str = ",") -> str:
        raw = path.read_text(encoding="utf-8-sig", errors="ignore")
        reader = csv.reader(io.StringIO(raw), delimiter=delimiter)
        rows = [r for r in reader if any(c.strip() for c in r)]
        if not rows:
            return ""
        headers = [h.strip() for h in rows[0]]
        lines = [" | ".join(h for h in headers if h)]
        for r in rows[1:]:
            if len(headers) == len(r):
                pairs = [f"{h}: {v.strip()}" for h, v in zip(headers, r) if v.strip()]
                if pairs:
                    lines.append(" | ".join(pairs))
            else:
                vals = [v.strip() for v in r if v.strip()]
                if vals:
                    lines.append(" | ".join(vals))
        return "\n".join(lines)

    @staticmethod
    def _run_ocr_on_image(image_source: Any) -> Dict[str, Any]:
        from vietnamese_ai.vision.ocr import TrichXuatVanBanAnh

        ocr = TrichXuatVanBanAnh(bat_bao_ve_anh=True)
        return ocr.doc_van_ban(image_source)

    @classmethod
    def extract_document_text(cls, path: Path) -> Tuple[str, str, Dict[str, Any]]:
        """Extract clean UTF-8 text from .pdf (with OCR fallback), .docx, .xlsx, .pptx, .csv/.tsv, images, and text files."""
        ext = path.suffix.lower()
        extra_meta: Dict[str, Any] = {"format": ext.lstrip(".") or "txt", "ocr_used": False}

        if ext == ".docx":
            return cls._extract_docx_text(path), "docx", extra_meta
        if ext == ".xlsx":
            return cls._extract_xlsx_text(path), "xlsx", extra_meta
        if ext == ".pptx":
            return cls._extract_pptx_text(path), "pptx", extra_meta
        if ext in (".csv", ".tsv"):
            delim = "\t" if ext == ".tsv" else ","
            return cls._extract_csv_text(path, delimiter=delim), ext.lstrip("."), extra_meta
        if ext in _IMAGE_EXTENSIONS:
            res = cls._run_ocr_on_image(path)
            extra_meta["ocr_used"] = True
            extra_meta["ocr_engine"] = res.get("nguon_ocr", "layout_only")
            extra_meta["ocr_lines"] = int(res.get("so_dong", 0))
            return str(res.get("van_ban") or "").strip(), "image_ocr", extra_meta
        if ext == ".pdf":
            from pypdf import PdfReader

            reader = PdfReader(str(path))
            page_texts: List[str] = []
            for idx, page in enumerate(reader.pages, 1):
                extracted = (page.extract_text() or "").strip()
                if extracted:
                    page_texts.append(f"[Trang {idx}]\n{extracted}")
            text = "\n\n".join(page_texts)
            extra_meta["pages"] = len(reader.pages)

            # Scanned PDF fallback: attempt OCR on embedded PDF page images when text layer is empty/sparse
            if len(re.sub(r"\s+", "", text)) < 20:
                ocr_pages: List[str] = []
                ocr_engine_used = None
                for idx, page in enumerate(reader.pages[:15], 1):
                    images = getattr(page, "images", None) or []
                    for img_obj in images[:2]:
                        raw_img = getattr(img_obj, "data", None)
                        if not raw_img:
                            continue
                        img_name = getattr(img_obj, "name", f"page_{idx}.png")
                        img_ext = Path(str(img_name)).suffix or ".png"
                        tmp_img: Optional[Path] = None
                        try:
                            with tempfile.NamedTemporaryFile(suffix=img_ext, delete=False) as tf:
                                tf.write(raw_img)
                                tmp_img = Path(tf.name)
                            ocr_res = cls._run_ocr_on_image(tmp_img)
                            ocr_txt = str(ocr_res.get("van_ban") or "").strip()
                            if ocr_txt:
                                ocr_pages.append(f"[Trang {idx}]\n{ocr_txt}")
                                ocr_engine_used = ocr_res.get("nguon_ocr")
                        except Exception:
                            continue
                        finally:
                            if tmp_img is not None:
                                try:
                                    tmp_img.unlink(missing_ok=True)
                                except Exception:
                                    pass
                if ocr_pages:
                    text = "\n\n".join(ocr_pages)
                    extra_meta["ocr_used"] = True
                    extra_meta["ocr_engine"] = ocr_engine_used or "pdf_image_ocr"
            return text, "pdf", extra_meta

        # Default plain text / markdown / json / code
        with open(path, "r", encoding="utf-8", errors="ignore") as f:
            return f.read(), ext.lstrip(".") or "txt", extra_meta

    # ------------------------------------------------------------------
    # Ingestion, Indexing, Document Management & Structured Citations
    # ------------------------------------------------------------------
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

        text, fmt_label, extra_meta = self.extract_document_text(path)
        if not text.strip():
            raise ValueError(f"No readable text extracted from '{file_path}'.")

        meta = {"source": str(path), "filename": path.name, "size_bytes": path.stat().st_size, **extra_meta}
        with self._ingest_lock:
            prev_chunk_size = self.rag_pipeline.cat_van_ban.kich_thuoc
            self.rag_pipeline.cat_van_ban.kich_thuoc = max(50, int(chunk_size))
            try:
                res = self.ingest_text(doc_id=doc_id, text=text, metadata=meta)
                res["format"] = fmt_label
                res["ocr_used"] = bool(extra_meta.get("ocr_used", False))
                res["char_count"] = len(text)
                return res
            finally:
                self.rag_pipeline.cat_van_ban.kich_thuoc = prev_chunk_size

    def list_documents(self) -> List[Dict[str, Any]]:
        """List all indexed documents in `.vaidb` with chunk counts, formats, and timestamps."""
        store = self.rag_pipeline.csdl_vector
        if isinstance(store, KhoTriThucVAIDB):
            raw_docs = store.danh_sach_tai_lieu()
            docs: List[Dict[str, Any]] = []
            with store._lock:
                for row in raw_docs:
                    doc_id = str(row.get("ma_tai_lieu") or "")
                    meta = dict(row.get("metadata") or {})
                    # If vai_documents had empty metadata, pull from first chunk
                    if not meta and doc_id:
                        try:
                            c_row = store._conn.execute(
                                "SELECT metadata_json FROM vai_chunks WHERE ma_tai_lieu = ? LIMIT 1",
                                (doc_id,),
                            ).fetchone()
                            if c_row and c_row["metadata_json"]:
                                meta = json.loads(str(c_row["metadata_json"]))
                        except Exception:
                            pass
                    docs.append(
                        {
                            "doc_id": doc_id,
                            "chunks": int(row.get("so_chunks", 0)),
                            "size_bytes": int(row.get("kich_thuoc_bytes") or meta.get("size_bytes") or 0),
                            "format": str(meta.get("format") or (Path(doc_id).suffix.lstrip(".") if "." in doc_id else "text")),
                            "ocr_used": bool(meta.get("ocr_used", False)),
                            "source": row.get("duong_dan_nguon") or meta.get("source"),
                            "updated_at": str(row.get("cap_nhat_luc") or ""),
                        }
                    )
            return docs
        return []

    def get_document_chunks(self, doc_id: str, limit: int = 50) -> Dict[str, Any]:
        """Inspect indexed text chunks for a specific `doc_id` inside `.vaidb`."""
        clean_id = (doc_id or "").strip()
        if not clean_id:
            raise ValueError("doc_id is required.")
        cap = max(1, min(int(limit), 200))
        store = self.rag_pipeline.csdl_vector
        chunks: List[Dict[str, Any]] = []
        if isinstance(store, KhoTriThucVAIDB):
            with store._lock:
                rows = store._conn.execute(
                    """
                    SELECT ma_chunk, noi_dung, metadata_json, cap_nhat_luc
                    FROM vai_chunks
                    WHERE ma_tai_lieu = ?
                    ORDER BY rowid ASC
                    LIMIT ?
                    """,
                    (clean_id, cap),
                ).fetchall()
                for idx, r in enumerate(rows, 1):
                    try:
                        meta = json.loads(str(r["metadata_json"] or "{}"))
                    except Exception:
                        meta = {}
                    txt = str(r["noi_dung"] or "")
                    pm = _PAGE_MARKER_RE.search(txt)
                    chunks.append(
                        {
                            "index": idx,
                            "chunk_id": str(r["ma_chunk"]),
                            "text": txt,
                            "char_count": len(txt),
                            "page": int(pm.group(1)) if pm else meta.get("page"),
                            "updated_at": str(r["cap_nhat_luc"] or ""),
                        }
                    )
        return {"doc_id": clean_id, "count": len(chunks), "chunks": chunks}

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

            # Prune matching document node from GraphRAG if present
            try:
                if clean_id in self.graph_store.graph:
                    self.graph_store.graph.remove_node(clean_id)
                    self.graph_store.luu_do_thi()
            except Exception:
                pass

            # Remove matching uploaded file safely inside rag_docs sandbox
            upload_dir = (self.config.outputs_dir / "rag_docs").resolve()
            if upload_dir.exists():
                cand = (upload_dir / clean_id).resolve()
                if upload_dir in cand.parents and cand.is_file():
                    try:
                        cand.unlink()
                    except OSError:
                        pass

            stats = self.get_stats()
        return {
            "status": "deleted",
            "doc_id": clean_id,
            "deleted_chunks": deleted_chunks,
            "stats": stats,
        }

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

    @staticmethod
    def build_citations(sources: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Normalize RAG source hits into structured inline citation entries ([1], [2], ...)."""
        citations: List[Dict[str, Any]] = []
        for idx, src in enumerate(sources or [], 1):
            meta = src.get("metadata") if isinstance(src.get("metadata"), dict) else {}
            txt = str(meta.get("noi_dung") or src.get("noi_dung") or src.get("text") or "").strip()
            doc_id = str(
                meta.get("ma_tai_lieu")
                or meta.get("doc_id")
                or meta.get("filename")
                or src.get("ma_tai_lieu")
                or src.get("doc_id")
                or src.get("id")
                or f"doc_{idx}"
            )
            raw_score = src.get("diem")
            if raw_score is None:
                raw_score = src.get("score")
            try:
                score = round(float(raw_score), 4) if raw_score is not None else None
            except (TypeError, ValueError):
                score = None
            pm = _PAGE_MARKER_RE.search(txt)
            page = int(pm.group(1)) if pm else meta.get("page")
            snippet = (txt[:260] + "...") if len(txt) > 260 else txt
            citations.append(
                {
                    "index": idx,
                    "doc_id": doc_id,
                    "score": score,
                    "page": page,
                    "snippet": snippet,
                    "text": txt[:1200],
                }
            )
        return citations

    def query(self, question: str, top_k: int = 5, evaluate_ragas: bool = True) -> Dict[str, Any]:
        res = self.rag_pipeline.hoi(question, top_k=top_k)
        sources = list(res.get("nguon", []) or [])
        citations = self.build_citations(sources)
        contexts: List[str] = [c["text"] for c in citations if c.get("text")]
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
            "sources": sources,
            "citations": citations,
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
