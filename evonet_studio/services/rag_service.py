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
from evonet_studio.services.rag_chunking import (
    TableAwareChunker,
    VietnameseBM25Scorer,
    rrf_fuse,
)

_MAX_ZIP_XML_BYTES = 25 * 1024 * 1024
_IMAGE_EXTENSIONS = frozenset({".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tif", ".tiff"})
_PAGE_MARKER_RE = re.compile(r"\[(?:Trang|Slide)\s+(\d+)\]", re.IGNORECASE)
_XML_ENTITY_BOMB_RE = re.compile(rb"<!\s*(?:DOCTYPE|ENTITY)\b", re.IGNORECASE)


class RagService:
    """Manages persistent .vaidb RAG, multi-format/OCR ingestion, document management, GraphRAG, RAGAS & Workspaces."""

    _ocr_lock = threading.Lock()
    _ocr_engine: Optional[Any] = None

    def __init__(self, config: StudioConfig) -> None:
        self.config = config
        self._ingest_lock = threading.RLock()
        self._hnsw_enabled = False
        self._hnsw_dirty = False
        self._hnsw_params: Tuple[int, int, int] = (12, 64, 48)
        self._graph_provenance_file = config.data_dir / "knowledge_graph_provenance.json"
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
        self._configure_sqlite_pragmas()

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

    def _load_graph_provenance(self) -> Dict[str, Dict[str, Any]]:
        if not self._graph_provenance_file.exists():
            return {}
        try:
            data = json.loads(self._graph_provenance_file.read_text(encoding="utf-8"))
            return data if isinstance(data, dict) else {}
        except Exception:
            return {}

    def _save_graph_provenance(self, prov: Dict[str, Dict[str, Any]]) -> None:
        self._graph_provenance_file.parent.mkdir(parents=True, exist_ok=True)
        tmp = self._graph_provenance_file.with_suffix(".tmp")
        tmp.write_text(json.dumps(prov, ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(tmp, self._graph_provenance_file)

    def _prune_doc_from_graph_locked(self, clean_id: str) -> int:
        """Remove GraphRAG edges & orphaned nodes uniquely sourced from `clean_id` while preserving shared triples."""
        g = self.graph_store.graph
        prov = self._load_graph_provenance()
        entry = prov.pop(clean_id, None)
        removed_edges = 0

        remaining_edges: set[Tuple[str, str]] = set()
        remaining_nodes: set[str] = set()
        for other_entry in prov.values():
            if not isinstance(other_entry, dict):
                continue
            for edge in other_entry.get("edges") or []:
                if isinstance(edge, (list, tuple)) and len(edge) >= 2:
                    u, v = str(edge[0]), str(edge[1])
                    remaining_edges.add((u, v))
                    remaining_nodes.add(u)
                    remaining_nodes.add(v)
            for node in other_entry.get("nodes") or []:
                remaining_nodes.add(str(node))

        if isinstance(entry, dict):
            for edge in entry.get("edges") or []:
                if isinstance(edge, (list, tuple)) and len(edge) >= 2:
                    u, v = str(edge[0]), str(edge[1])
                    if (u, v) not in remaining_edges and g.has_edge(u, v):
                        g.remove_edge(u, v)
                        removed_edges += 1
            for node in entry.get("nodes") or []:
                n = str(node)
                if n not in remaining_nodes and g.has_node(n) and g.degree(n) == 0:
                    g.remove_node(n)

        # Also clean direct document node (both exact and lowercased) if not referenced elsewhere
        for cand_node in {clean_id, clean_id.lower().strip()}:
            if cand_node and cand_node not in remaining_nodes and g.has_node(cand_node):
                neighbors = list(g.neighbors(cand_node)) + list(g.predecessors(cand_node))
                g.remove_node(cand_node)
                for nb in neighbors:
                    if nb not in remaining_nodes and g.has_node(nb) and g.degree(nb) == 0:
                        g.remove_node(nb)

        try:
            self._save_graph_provenance(prov)
        except Exception:
            pass
        try:
            self.graph_store.luu_do_thi()
        except Exception:
            pass
        return removed_edges

    def reload_from_disk(self) -> None:
        """Close and reopen .vaidb, GraphRAG, and workspace SQLite handles after a backup restore."""
        with self._ingest_lock:
            self.close()
            self.rag_pipeline = RAGPipeline(
                kich_thuoc_chunk=300,
                chong_chong_chunk=60,
                che_do_tim_kiem="hybrid",
                backend="vaidb",
                duong_dan_vaidb=str(self.config.vaidb_path),
                quet_bao_mat=True,
                bat_tuong_lua=True,
            )
            self.graph_store = NetworkXStore(file_path=str(self.config.data_dir / "knowledge_graph.json"))
            self.workspace_store = QuanLyPhienChatWorkspace(
                thu_muc_du_lieu=self.config.workspaces_dir,
                bat_xac_thuc=False,
                dung_vaidb_cho_workspace=True,
            )
            self._configure_sqlite_pragmas()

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

    @staticmethod
    def _parse_xml_safe(xml_bytes: bytes) -> ET.Element:
        """Parse XML bytes while blocking DOCTYPE / ENTITY expansion payloads (Billion Laughs / XXE guard)."""
        if _XML_ENTITY_BOMB_RE.search(xml_bytes):
            raise ValueError("Unsafe XML document rejected: DOCTYPE/ENTITY declarations are forbidden.")
        return ET.fromstring(xml_bytes)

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
        root = cls._parse_xml_safe(xml_bytes)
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
                ss_root = cls._parse_xml_safe(cls._read_zip_member_bounded(zf, "xl/sharedStrings.xml"))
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
                s_root = cls._parse_xml_safe(cls._read_zip_member_bounded(zf, sf))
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
                root = cls._parse_xml_safe(cls._read_zip_member_bounded(zf, sf))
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

    @classmethod
    def _run_ocr_on_image(cls, image_source: Any) -> Dict[str, Any]:
        """Reuse a lazily cached OCR engine instance across PDF pages and batch uploads."""
        with cls._ocr_lock:
            if cls._ocr_engine is None:
                from vietnamese_ai.vision.ocr import TrichXuatVanBanAnh

                cls._ocr_engine = TrichXuatVanBanAnh(bat_bao_ve_anh=True)
            ocr = cls._ocr_engine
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
    @staticmethod
    def chunk_document_smart(doc_id: str, text: str, max_chars: int = 800, overlap_chars: int = 100) -> List[Dict[str, Any]]:
        """Chunk a document using TableAwareChunker (preserves Markdown tables & Vietnamese legal sections)."""
        chunker = TableAwareChunker(max_chars=max_chars, overlap_chars=overlap_chars)
        return chunker.chunk(text, doc_title=doc_id)

    def hybrid_bm25_search(self, question: str, top_k: int = 5, scan_limit: int = 1500) -> List[Dict[str, Any]]:
        """Run accent-tolerant Vietnamese BM25 lexical search over indexed `.vaidb` chunks."""
        store = self.rag_pipeline.csdl_vector
        if not isinstance(store, KhoTriThucVAIDB):
            return []
        candidates: List[Dict[str, Any]] = []
        with store._lock:
            rows = store._conn.execute(
                "SELECT ma_chunk, ma_tai_lieu, noi_dung, metadata_json FROM vai_chunks ORDER BY rowid DESC LIMIT ?",
                (max(50, int(scan_limit)),),
            ).fetchall()
        for r in rows:
            try:
                meta = json.loads(str(r["metadata_json"] or "{}"))
            except Exception:
                meta = {}
            meta.setdefault("doc_id", str(r["ma_tai_lieu"] or ""))
            candidates.append(
                {
                    "id": str(r["ma_chunk"]),
                    "noi_dung": str(r["noi_dung"] or ""),
                    "metadata": meta,
                }
            )
        if not candidates:
            return []
        scorer = VietnameseBM25Scorer()
        return scorer.score_documents(question, candidates, text_key="noi_dung", top_k=top_k)

    def ingest_text(self, doc_id: str, text: str, metadata: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        with self._ingest_lock:
            # Prune previous graph triples for this doc_id on re-ingest so stale entities never linger
            self._prune_doc_from_graph_locked(doc_id)
            smart_chunks = self.chunk_document_smart(doc_id, text)
            has_structured = any(c.get("has_table") or c.get("section_path") for c in smart_chunks)
            ingest_meta = dict(metadata or {})
            if has_structured:
                ingest_meta["table_aware_chunking"] = True
                ingest_meta["smart_chunk_count"] = len(smart_chunks)
            chunks = self.rag_pipeline.them_tai_lieu(doc_id, text, metadata=ingest_meta)
            triples = self.graph_extractor.trich_xuat(text)
            added_edges: List[List[str]] = []
            added_nodes: set[str] = set()
            if triples:
                self.graph_store.them_nhieu(triples)
                for subj, rel, obj in triples:
                    u = str(subj).lower().strip()
                    r = str(rel).lower().strip()
                    v = str(obj).lower().strip()
                    if u and v:
                        added_edges.append([u, v, r])
                        added_nodes.add(u)
                        added_nodes.add(v)
            else:
                # Always connect document node to summary keyword nodes so GraphRAG has structure
                words = [w.strip(".,:;!?()[]{}") for w in text.split() if len(w.strip(".,:;!?()[]{}")) > 4]
                top_terms = list(dict.fromkeys(words))[:6]
                for term in top_terms:
                    self.graph_store.them_bo_ba(doc_id, "đề cập", term)
                    u = str(doc_id).lower().strip()
                    v = str(term).lower().strip()
                    if u and v:
                        added_edges.append([u, v, "đề cập"])
                        added_nodes.add(u)
                        added_nodes.add(v)
            try:
                prov = self._load_graph_provenance()
                prov[doc_id] = {"edges": added_edges, "nodes": sorted(added_nodes)}
                self._save_graph_provenance(prov)
            except Exception:
                pass
            try:
                self.graph_store.luu_do_thi()
            except Exception:
                pass
            self._hnsw_dirty = True
            self._maybe_refresh_hnsw_locked()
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

            # Prune all GraphRAG edges & orphaned nodes uniquely sourced from this document
            pruned_graph_edges = 0
            try:
                pruned_graph_edges = self._prune_doc_from_graph_locked(clean_id)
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

    def search(self, query: str, top_k: int = 5) -> List[Dict[str, Any]]:
        return self.rag_pipeline.tim_kiem(query, top_k=top_k)

    @staticmethod
    def build_citations(sources: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Normalize RAG source hits into structured inline citation entries ([1], [2], ...)."""
        citations: List[Dict[str, Any]] = []
        for idx, src in enumerate(sources or [], 1):
            meta = src.get("metadata") if isinstance(src.get("metadata"), dict) else {}
            txt = str(meta.get("noi_dung") or src.get("noi_dung") or src.get("text") or "").strip()
            raw_ma = str(src.get("ma") or "").strip()
            ma_doc = re.sub(r"_chunk_\d+$", "", raw_ma) if raw_ma else ""
            doc_id = str(
                meta.get("tai_lieu_goc")
                or meta.get("ma_tai_lieu")
                or meta.get("doc_id")
                or meta.get("filename")
                or src.get("tai_lieu_goc")
                or src.get("ma_tai_lieu")
                or src.get("doc_id")
                or ma_doc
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

    def retrieve_graph_context(self, question: str, max_triples: int = 12) -> List[Dict[str, str]]:
        """Retrieve relevant Knowledge Graph neighborhood triples matching entities in `question`."""
        q_low = (question or "").strip().lower()
        if not q_low or self.graph_store.graph.number_of_nodes() == 0:
            return []
        matched_nodes: List[str] = []
        tokens = {w.strip(".,:;!?()[]{}\"'") for w in q_low.split() if len(w.strip(".,:;!?()[]{}\"'")) >= 3}
        for node in self.graph_store.graph.nodes():
            node_key = str(node)
            n_str = node_key.lower().strip()
            if len(n_str) >= 3 and (n_str in q_low or n_str in tokens):
                matched_nodes.append(node_key)
            if len(matched_nodes) >= 6:
                break
        seen: set[Tuple[str, str, str]] = set()
        triples_out: List[Dict[str, str]] = []
        for ent in matched_nodes:
            for u, rel, v in self.graph_store.lay_vung_lan_can(ent, do_sau=1):
                key = (str(u), str(rel), str(v))
                if key in seen:
                    continue
                seen.add(key)
                triples_out.append({"subject": str(u), "relation": str(rel), "object": str(v)})
                if len(triples_out) >= max_triples:
                    return triples_out
        return triples_out

    _LEGAL_REF_RE = re.compile(
        r"\b(?:điều\s+\d+|khoản\s+\d+|nghị\s+định\s+\d+(?:/\d+)?|luật\s+[\w\s]{2,24}|thông\s+tư\s+\d+(?:/\d+)?|bộ\s+luật)\b",
        re.IGNORECASE,
    )

    @classmethod
    def _tokenize_vn(cls, text: str) -> List[str]:
        return [
            w
            for w in re.findall(r"[0-9a-zA-Zàáâãèéêìíòóôõùúýăđĩũơưạảấầẩẫậắằẳẵặẹẻẽếềểễệỉịọỏốồổỗộớờởỡợụủứừửữựỳỵỷỹ_/-]+", (text or "").lower())
            if len(w) >= 2
        ]

    @classmethod
    def rerank_sources(cls, question: str, sources: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Hybrid BM25-like lexical + legal citation + vector score reranker for Agentic Legal/Enterprise RAG."""
        if not sources or len(sources) <= 1:
            return list(sources or [])
        q_tokens = set(cls._tokenize_vn(question))
        q_legal_refs = {m.group(0).lower().strip() for m in cls._LEGAL_REF_RE.finditer(question or "")}
        scored: List[Tuple[float, int, Dict[str, Any]]] = []
        for idx, src in enumerate(sources):
            meta = src.get("metadata") if isinstance(src.get("metadata"), dict) else {}
            txt = str(meta.get("noi_dung") or src.get("noi_dung") or src.get("text") or "").strip()
            raw_base = src.get("diem", src.get("score"))
            try:
                base_score = float(raw_base) if raw_base is not None else 0.5
            except (TypeError, ValueError):
                base_score = 0.5
            d_tokens = set(cls._tokenize_vn(txt))
            overlap = (len(q_tokens & d_tokens) / max(1, len(q_tokens))) if q_tokens else 0.0
            legal_boost = 0.0
            if q_legal_refs:
                txt_low = txt.lower()
                matched_refs = sum(1 for ref in q_legal_refs if ref in txt_low)
                if matched_refs:
                    legal_boost = min(0.35, 0.2 * matched_refs)
            combined = round(0.55 * min(1.0, max(0.0, base_score)) + 0.45 * overlap + legal_boost, 4)
            enriched = dict(src)
            enriched["rerank_score"] = combined
            scored.append((combined, -idx, enriched))
        scored.sort(key=lambda item: (item[0], item[1]), reverse=True)
        return [item[2] for item in scored]

    @classmethod
    def verify_citations(
        cls,
        answer: str,
        citations: List[Dict[str, Any]],
        graph_context: Optional[List[Dict[str, str]]] = None,
    ) -> Dict[str, Any]:
        """Verify answer sentences against retrieved RAG sources & GraphRAG triples for citation faithfulness."""
        ans_clean = (answer or "").strip()
        if not ans_clean:
            return {
                "citation_status": "ungrounded",
                "grounded_ratio": 0.0,
                "total_claims": 0,
                "verified_claims": 0,
                "unsupported_claims": [],
                "evidence_map": [],
            }
        evidence_units: List[Tuple[str, set[str]]] = []
        for cit in citations or []:
            toks = set(cls._tokenize_vn(str(cit.get("text") or cit.get("snippet") or "")))
            if toks:
                evidence_units.append((f"[{cit.get('index', '?')}] {cit.get('doc_id', 'doc')}", toks))
        for tr in graph_context or []:
            t_str = f"{tr.get('subject', '')} {tr.get('relation', '')} {tr.get('object', '')}"
            toks = set(cls._tokenize_vn(t_str))
            if toks:
                evidence_units.append((f"[Graph] {tr.get('subject', '')}->{tr.get('object', '')}", toks))

        raw_sents = [s.strip() for s in re.split(r"(?<=[.!?])\s+|\n+", ans_clean) if len(s.strip()) >= 8]
        if not raw_sents:
            raw_sents = [ans_clean]

        verified_count = 0
        unsupported: List[str] = []
        evidence_map: List[Dict[str, Any]] = []
        for sent in raw_sents[:25]:
            s_toks = set(cls._tokenize_vn(sent))
            if not s_toks:
                continue
            best_label = ""
            best_overlap = 0.0
            for label, e_toks in evidence_units:
                ov = len(s_toks & e_toks) / max(1, min(len(s_toks), 12))
                if ov > best_overlap:
                    best_overlap = ov
                    best_label = label
            is_supported = best_overlap >= 0.25 and bool(best_label)
            if is_supported:
                verified_count += 1
            else:
                unsupported.append(sent[:220])
            evidence_map.append(
                {
                    "claim": sent[:220],
                    "supported": is_supported,
                    "overlap": round(best_overlap, 3),
                    "best_source": best_label or None,
                }
            )
        total = len(evidence_map)
        ratio = round(verified_count / total, 4) if total > 0 else 0.0
        status = "verified" if ratio >= 0.7 else ("partial" if ratio >= 0.35 else "ungrounded")
        return {
            "citation_status": status,
            "grounded_ratio": ratio,
            "total_claims": total,
            "verified_claims": verified_count,
            "unsupported_claims": unsupported[:8],
            "evidence_map": evidence_map,
        }

    def embed_texts(self, texts: List[str]) -> List[List[float]]:
        """Generate dense embedding vectors using vietnamese-ai's BoNhungVanBan (OpenAI /v1/embeddings compatible)."""
        embedder = getattr(self.rag_pipeline, "ham_embed", None) or getattr(self.rag_pipeline, "bo_nhung", None)
        vectors: List[List[float]] = []
        for txt in texts:
            clean = str(txt or "")
            vec = None
            if embedder is not None:
                for meth in ("nhung", "nhung_van_ban", "embed"):
                    fn = getattr(embedder, meth, None)
                    if callable(fn):
                        try:
                            out = fn(clean)
                            if hasattr(out, "tolist"):
                                out = out.tolist()
                            if isinstance(out, list) and out and isinstance(out[0], list):
                                out = out[0]
                            if isinstance(out, (list, tuple)) and out:
                                vec = [round(float(x), 6) for x in out]
                                break
                        except Exception:
                            continue
            if vec is None:
                # Deterministic 128-dim signed-hash projection fallback when embedder method differs
                import hashlib

                dim = 128
                acc = [0.0] * dim
                for tok in self._tokenize_vn(clean) or [clean]:
                    h = hashlib.sha256(tok.encode("utf-8")).digest()
                    for i in range(0, 32, 2):
                        idx = h[i] % dim
                        sign = 1.0 if (h[i + 1] & 1) == 0 else -1.0
                        acc[idx] += sign
                norm = sum(v * v for v in acc) ** 0.5 or 1.0
                vec = [round(v / norm, 6) for v in acc]
            vectors.append(vec)
        return vectors

    def get_embedding_status(self) -> Dict[str, Any]:
        """Inspect whether RAG vector search uses dense semantic embeddings or deterministic hash fallback."""
        embedder = getattr(self.rag_pipeline, "ham_embed", None) or getattr(self.rag_pipeline, "bo_nhung", None)
        if embedder is not None:
            mode_attr = str(getattr(embedder, "_che_do", "") or "").lower()
            if mode_attr == "sentence_transformers" or (
                getattr(embedder, "_model", None) is not None and "hash" not in mode_attr
            ):
                return {
                    "mode": "dense",
                    "backend": str(getattr(embedder, "ten_model", None) or type(embedder).__name__),
                    "warning": None,
                }
            if mode_attr and "hash" in mode_attr:
                return {
                    "mode": "hash_fallback",
                    "backend": mode_attr,
                    "warning": (
                        "RAG đang dùng bộ nhúng hash/hybrid từ khóa (chưa cài sentence-transformers). "
                        "Để tìm kiếm ngữ nghĩa sâu tiếng Việt, hãy cài `pip install sentence-transformers`."
                    ),
                }
            fn_name = getattr(embedder, "__name__", type(embedder).__name__)
            if callable(embedder) and "hash" not in str(fn_name).lower() and not hasattr(embedder, "_che_do"):
                return {
                    "mode": "dense",
                    "backend": str(fn_name),
                    "warning": None,
                }
        return {
            "mode": "hash_fallback",
            "backend": "deterministic_hash_projection",
            "warning": (
                "RAG đang dùng bộ nhúng hash/hybrid từ khóa (chưa cài sentence-transformers / ONNX embedding). "
                "Để tìm kiếm ngữ nghĩa sâu tiếng Việt, hãy cài `pip install sentence-transformers` hoặc cấu hình embedding backend."
            ),
        }

    def query(
        self,
        question: str,
        top_k: int = 5,
        evaluate_ragas: bool = True,
        use_graph: bool = True,
        rerank: bool = True,
        verify_citations: bool = True,
    ) -> Dict[str, Any]:
        res = self.rag_pipeline.hoi(question, top_k=top_k)
        # Bound internal RAGPipeline query history list to prevent unbounded memory growth
        hist = getattr(self.rag_pipeline, "_lich_su", None)
        if isinstance(hist, list) and len(hist) > 200:
            del hist[:-200]

        if res.get("bi_chan"):
            return {
                "question": question,
                "answer": str(res.get("tra_loi", "") or ""),
                "blocked": True,
                "sources": [],
                "citations": [],
                "graph_context": [],
                "citation_verification": None,
                "source_count": 0,
                "ragas": None,
                "embedding_status": self.get_embedding_status(),
            }

        raw_sources = list(res.get("nguon", []) or [])
        retrieval_mode = "vector_only"
        try:
            bm25_hits = self.hybrid_bm25_search(question, top_k=max(top_k, 5))
            if bm25_hits:
                raw_sources = rrf_fuse([raw_sources, bm25_hits], top_k=max(top_k, len(raw_sources), 5))
                retrieval_mode = "hybrid_bm25_rrf"
        except Exception:
            pass
        sources = self.rerank_sources(question, raw_sources) if (rerank and len(raw_sources) > 1) else raw_sources
        sources = sources[: max(1, int(top_k))]
        citations = self.build_citations(sources)
        graph_context = self.retrieve_graph_context(question) if use_graph else []
        contexts: List[str] = [c["text"] for c in citations if c.get("text")]
        if graph_context:
            contexts.extend(f"{t['subject']} {t['relation']} {t['object']}" for t in graph_context[:5])

        # Synthesize the final answer AFTER rerank & GraphRAG enrichment so both genuinely improve the answer!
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

        if enriched_sources and (rerank or graph_context):
            gen_fn = getattr(self.rag_pipeline, "ham_sinh", None)
            if callable(gen_fn):
                answer_text = str(gen_fn(question, enriched_sources) or "")
            else:
                answer_text = str(self.rag_pipeline._sinh_tra_loi_don_gian(question, enriched_sources) or "")
            fw_shield = getattr(self.rag_pipeline, "_tuong_lua", None)
            if getattr(self.rag_pipeline, "bat_tuong_lua", False) and fw_shield is not None and answer_text:
                answer_text = str(fw_shield.loc_dau_ra(answer_text))
        else:
            answer_text = str(res.get("tra_loi", "") or "")

        citation_verification = (
            self.verify_citations(answer_text, citations, graph_context) if verify_citations else None
        )

        ragas = None
        if evaluate_ragas and contexts:
            try:
                ragas = self.rag_evaluator.cham_diem_mau(
                    cau_hoi=question,
                    tra_loi=answer_text,
                    ngu_canh=contexts,
                )
            except Exception as exc:
                ragas = {"error": str(exc)}
        return {
            "question": question,
            "answer": answer_text,
            "sources": sources,
            "citations": citations,
            "graph_context": graph_context,
            "citation_verification": citation_verification,
            "source_count": len(sources) if sources else res.get("so_luong_nguon", len(contexts)),
            "ragas": ragas,
            "retrieval_mode": retrieval_mode,
            "embedding_status": self.get_embedding_status(),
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
            "embedding_status": self.get_embedding_status(),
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
        # QuanLyPhienChatWorkspace with bat_xac_thuc=False defaults chu_so_huu='local'; persist explicit owner cleanly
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
        # Honor workspace's dedicated .vaidb when it has indexed knowledge; otherwise fall back to Studio global RAG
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
        added_chat = 0
        if extra_dpo_pairs:
            sanitizer = None
            if mask_pii:
                try:
                    from vietnamese_ai.security.data_sanitizer import DataSanitizer

                    sanitizer = DataSanitizer()
                except Exception:
                    sanitizer = None
            lines: List[str] = []
            for pair in extra_dpo_pairs:
                prompt = str(pair.get("prompt") or "").strip()
                chosen = str(pair.get("chosen") or "").strip()
                rejected = str(pair.get("rejected") or "").strip()
                if not prompt or not chosen or not rejected or chosen == rejected:
                    continue
                if sanitizer is not None:
                    try:
                        prompt = sanitizer.lam_sach(prompt)
                        chosen = sanitizer.lam_sach(chosen)
                        rejected = sanitizer.lam_sach(rejected)
                    except Exception:
                        pass
                lines.append(
                    json.dumps(
                        {
                            "prompt": prompt,
                            "chosen": chosen,
                            "rejected": rejected,
                            "source": str(pair.get("source") or "chat_studio"),
                        },
                        ensure_ascii=False,
                    )
                )
                added_chat += 1
            if lines:
                out_file.parent.mkdir(parents=True, exist_ok=True)
                with open(out_file, "a", encoding="utf-8") as f:
                    for ln in lines:
                        f.write(ln + "\n")
        if isinstance(res, dict):
            res = dict(res)
            res["chat_studio_pairs_added"] = added_chat
            if "so_cap_dpo" in res and isinstance(res["so_cap_dpo"], int):
                res["so_cap_dpo"] += added_chat
        return res

    def close(self) -> None:
        try:
            self.rag_pipeline.dong()
        except Exception:
            pass
        try:
            self.workspace_store.dong()
        except Exception:
            pass
