"""RAG Studio (.vaidb HNSW/IVF), Multi-Format Document & OCR Extraction, Real GraphRAG, RAGAS Evaluation, and Workspaces."""

from __future__ import annotations

import csv
import hashlib
import inspect
import io
import json
import logging
import os
import re
import tempfile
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

from evonet_studio.core.config import StudioConfig
from evonet_studio.services.rag_chunking import (
    TableAwareChunker,
    VietnameseBM25Scorer,
    build_fts5_vietnamese_query,
    fold_vietnamese,
    rrf_fuse,
)
from evonet_studio.services.rag_embeddings import (
    DEFAULT_ONNX_EMBEDDING_PRESET,
    HttpRemoteDenseEmbedder,
    ONNX_EMBEDDING_CATALOG,
    ONNXDenseEmbedder,
    check_onnx_runtime_support,
    discover_local_onnx_bundles,
    download_onnx_embedding_model,
    load_onnx_embedder_from_dir,
    resolve_active_onnx_embedder,
    resolve_http_remote_embedder,
    write_active_bundle_config,
)

_MAX_ZIP_XML_BYTES = 25 * 1024 * 1024
_IMAGE_EXTENSIONS = frozenset({".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tif", ".tiff"})
_PAGE_MARKER_RE = re.compile(r"\[(?:Trang|Slide)\s+(\d+)\]", re.IGNORECASE)
_XML_ENTITY_BOMB_RE = re.compile(rb"<!\s*(?:DOCTYPE|ENTITY)\b", re.IGNORECASE)


class RagService:
    """Manages persistent .vaidb RAG, multi-format/OCR ingestion, document management, GraphRAG, RAGAS & Workspaces."""

    _ocr_lock = threading.Lock()
    _ocr_engine: Optional[Any] = None

    def __init__(
        self,
        config: StudioConfig,
        cluster_runtime: Optional[Any] = None,
        *,
        tenant_id: str = "global",
    ) -> None:
        self.config = config
        self.cluster_runtime = cluster_runtime
        self.tenant_id = (tenant_id or "global").strip() or "global"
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
    # Ingestion, Indexing, FTS5 BM25, Document Management & Structured Citations
    # ------------------------------------------------------------------
    @staticmethod
    def chunk_document_smart(doc_id: str, text: str, max_chars: int = 800, overlap_chars: int = 100) -> List[Dict[str, Any]]:
        """Chunk a document using TableAwareChunker (preserves Markdown/pipe tables, pages & Vietnamese legal sections)."""
        chunker = TableAwareChunker(max_chars=max_chars, overlap_chars=overlap_chars)
        return chunker.chunk(text, doc_title=doc_id)

    @staticmethod
    def _get_vaidb_meta(store: KhoTriThucVAIDB, key: str) -> Optional[str]:
        try:
            with store._lock:
                row = store._conn.execute("SELECT gia_tri FROM vai_meta WHERE khoa = ?", (key,)).fetchone()
                return str(row["gia_tri"]) if row is not None else None
        except Exception:
            return None

    @staticmethod
    def _set_vaidb_meta(store: KhoTriThucVAIDB, key: str, value: str) -> None:
        try:
            with store._lock:
                store._conn.execute(
                    "INSERT OR REPLACE INTO vai_meta(khoa, gia_tri) VALUES (?, ?)",
                    (key, str(value)),
                )
                store._conn.commit()
        except Exception:
            pass

    def _active_embedding_fingerprint(self) -> str:
        if self._onnx_embedder is not None:
            return self._onnx_embedder.fingerprint
        embedder = getattr(self.rag_pipeline, "ham_embed", None) or getattr(self.rag_pipeline, "bo_nhung", None)
        if embedder is not None:
            mode_attr = str(getattr(embedder, "_che_do", "") or "").lower()
            dim = int(getattr(embedder, "kich_thuoc", 0) or 0)
            if mode_attr == "sentence_transformers":
                model_name = str(getattr(embedder, "ten_model", "sentence_transformers"))
                return f"st:{model_name}:{dim}"
            if mode_attr:
                return f"{mode_attr}:{dim or 384}"
        return "hash_fallback:384"

    def _embed_texts_np(self, texts: Sequence[str], *, mode: str = "query") -> np.ndarray:
        """Embed texts into a contiguous `(N, dim)` float32 numpy array using active embedder (ONNX / ST / hash)."""
        items = [str(t or "") for t in texts]
        if not items:
            dim = int(getattr(self.rag_pipeline.csdl_vector, "kich_thuoc", 384) or 384)
            return np.zeros((0, dim), dtype=np.float32)

        if self._onnx_embedder is not None:
            if mode == "passage":
                return self._onnx_embedder.embed_passages(items)
            return self._onnx_embedder.embed_queries(items)

        embedder = getattr(self.rag_pipeline, "ham_embed", None) or getattr(self.rag_pipeline, "bo_nhung", None)
        if embedder is not None:
            nhung_fn = getattr(embedder, "nhung", None)
            if callable(nhung_fn):
                try:
                    arr = nhung_fn(items)
                    out = np.asarray(arr, dtype=np.float32)
                    if out.ndim == 1:
                        out = out.reshape(1, -1)
                    if out.shape[0] == len(items):
                        return out
                except Exception:
                    pass
            # Single-item callable fallback (e.g. custom embedder function)
            rows: List[np.ndarray] = []
            for txt in items:
                vec = None
                for meth in ("nhung", "nhung_van_ban", "embed"):
                    fn = getattr(embedder, meth, None)
                    if callable(fn):
                        try:
                            vec = np.asarray(fn(txt), dtype=np.float32).flatten()
                            break
                        except Exception:
                            continue
                if vec is None and callable(embedder):
                    try:
                        vec = np.asarray(embedder(txt), dtype=np.float32).flatten()
                    except Exception:
                        vec = None
                if vec is None:
                    break
                rows.append(vec)
            if len(rows) == len(items):
                return np.vstack(rows).astype(np.float32, copy=False)

        # Deterministic signed-hash projection fallback
        dim = int(getattr(self.rag_pipeline.csdl_vector, "kich_thuoc", 128) or 128)
        mat = np.zeros((len(items), dim), dtype=np.float32)
        for row_i, clean in enumerate(items):
            for tok in self._tokenize_vn(clean) or [clean]:
                h = hashlib.sha256(tok.encode("utf-8")).digest()
                for i in range(0, 32, 2):
                    idx = h[i] % dim
                    sign = 1.0 if (h[i + 1] & 1) == 0 else -1.0
                    mat[row_i, idx] += sign
            norm = float(np.linalg.norm(mat[row_i]))
            if norm > 1e-10:
                mat[row_i] /= norm
        return mat

    def ensure_fts5_synced(self) -> Dict[str, Any]:
        """Ensure SQLite FTS5 `vai_chunks_fts` index is 100% synchronized with `vai_chunks` (auto-backfill if drifted)."""
        store = self.rag_pipeline.csdl_vector
        if not isinstance(store, KhoTriThucVAIDB):
            return {"fts5_enabled": False, "synced": False, "chunk_count": 0, "fts_count": 0, "rebuilt": False}
        if getattr(store, "_aesgcm", None) is not None:
            # Encryption-at-rest mode: never populate unencrypted FTS5 table with chunk plaintext/ciphertext
            with store._lock:
                if getattr(store, "_co_fts5", False):
                    store._conn.execute("DELETE FROM vai_chunks_fts")
                    store._conn.commit()
            return {
                "fts5_enabled": False,
                "encrypted_at_rest": True,
                "synced": True,
                "chunk_count": len(store._ids),
                "fts_count": 0,
                "rebuilt": False,
            }
        if not getattr(store, "_co_fts5", False):
            return {"fts5_enabled": False, "synced": False, "chunk_count": len(store._ids), "fts_count": 0, "rebuilt": False}

        with store._lock:
            c_cnt = int(store._conn.execute("SELECT COUNT(*) FROM vai_chunks").fetchone()[0])
            f_cnt = int(store._conn.execute("SELECT COUNT(*) FROM vai_chunks_fts").fetchone()[0])
            rebuilt = False
            if c_cnt != f_cnt:
                rows = store._conn.execute(
                    "SELECT ma_chunk, ma_tai_lieu, noi_dung, noi_dung_khong_dau FROM vai_chunks"
                ).fetchall()
                store._conn.execute("DELETE FROM vai_chunks_fts")
                if rows:
                    payload = [
                        (
                            str(r["ma_chunk"]),
                            str(r["ma_tai_lieu"]),
                            str(r["noi_dung"] or ""),
                            str(r["noi_dung_khong_dau"] or fold_vietnamese(str(r["noi_dung"] or "")).lower()),
                        )
                        for r in rows
                    ]
                    store._conn.executemany(
                        "INSERT INTO vai_chunks_fts (ma_chunk, ma_tai_lieu, noi_dung, noi_dung_khong_dau) VALUES (?, ?, ?, ?)",
                        payload,
                    )
                store._conn.commit()
                f_cnt = len(rows)
                rebuilt = True
        return {
            "fts5_enabled": True,
            "synced": True,
            "chunk_count": c_cnt,
            "fts_count": f_cnt,
            "rebuilt": rebuilt,
        }

    def hybrid_bm25_search(self, question: str, top_k: int = 5, scan_limit: int = 0) -> List[Dict[str, Any]]:
        """Run unlimited-scale SQLite FTS5 Vietnamese BM25 lexical search over the full `.vaidb` corpus.

        Stage 1 queries SQLite's native inverted FTS5 index (`vai_chunks_fts`) across ALL indexed chunks
        belonging to `self.tenant_id` with column weighting (`noi_dung` accented 2.5x, `noi_dung_khong_dau`
        accent-folded 1.0x) in O(log N) time — completely removing the legacy 1,500-chunk scan cap.
        When `.vaidb` encryption-at-rest is enabled, skips unencrypted FTS5 and scores decrypted tenant chunks in memory.
        Stage 2 applies dual-token + legal-code precision scoring over the compact candidate set.
        """
        store = self.rag_pipeline.csdl_vector
        if not isinstance(store, KhoTriThucVAIDB):
            return []

        clean_q = str(question or "").strip()
        if not clean_q:
            return []

        cap = max(1, int(top_k))
        has_tenant_col = hasattr(store, "tenant_id")
        tenant_id = getattr(store, "tenant_id", self.tenant_id)
        if getattr(store, "_co_fts5", False) and getattr(store, "_aesgcm", None) is None:
            expr = build_fts5_vietnamese_query(clean_q)
            if not expr:
                return []
            cand_limit = max(cap * 8, 64)
            rows: List[Any] = []
            with store._lock:
                try:
                    if has_tenant_col:
                        rows = store._conn.execute(
                            """
                            SELECT c.ma_chunk, c.ma_tai_lieu, c.noi_dung, c.metadata_json,
                                   bm25(vai_chunks_fts, 0.0, 0.0, 2.5, 1.0) AS fts_rank
                            FROM vai_chunks_fts
                            JOIN vai_chunks c ON c.ma_chunk = vai_chunks_fts.ma_chunk
                            WHERE vai_chunks_fts MATCH ? AND c.tenant_id = ?
                            ORDER BY fts_rank ASC
                            LIMIT ?
                            """,
                            (expr, tenant_id, cand_limit),
                        ).fetchall()
                    else:
                        rows = store._conn.execute(
                            """
                            SELECT c.ma_chunk, c.ma_tai_lieu, c.noi_dung, c.metadata_json,
                                   bm25(vai_chunks_fts, 0.0, 0.0, 2.5, 1.0) AS fts_rank
                            FROM vai_chunks_fts
                            JOIN vai_chunks c ON c.ma_chunk = vai_chunks_fts.ma_chunk
                            WHERE vai_chunks_fts MATCH ?
                            ORDER BY fts_rank ASC
                            LIMIT ?
                            """,
                            (expr, cand_limit),
                        ).fetchall()
                except Exception:
                    rows = []

            if not rows:
                return []

            raw_fts_scores = [max(0.0, -float(r["fts_rank"])) for r in rows]
            max_fts = max(raw_fts_scores) if raw_fts_scores else 0.0
            candidates: List[Dict[str, Any]] = []
            fts_by_id: Dict[str, float] = {}
            strip_pk = getattr(store, "_strip_chunk_pk", lambda x: x)
            for r, raw_fts in zip(rows, raw_fts_scores):
                cid = strip_pk(str(r["ma_chunk"]))
                try:
                    meta = json.loads(str(r["metadata_json"] or "{}"))
                except Exception:
                    meta = {}
                meta.setdefault("doc_id", str(r["ma_tai_lieu"] or ""))
                norm_fts = round(float(raw_fts / max_fts), 6) if max_fts > 0.0 else 1.0
                fts_by_id[cid] = norm_fts
                candidates.append(
                    {
                        "id": cid,
                        "ma": cid,
                        "noi_dung": str(r["noi_dung"] or ""),
                        "metadata": meta,
                        "fts5_score": norm_fts,
                        "lexical_engine": "sqlite_fts5_bm25",
                    }
                )

            # Precision rescoring on the compact FTS5 candidate pool (<=64 chunks) for exact legal codes & tie-breaking
            scorer = VietnameseBM25Scorer()
            rescored = scorer.score_documents(clean_q, candidates, text_key="noi_dung", top_k=len(candidates))
            if rescored:
                max_bm = max(float(x.get("bm25_score") or 0.0) for x in rescored) or 1.0
                for item in rescored:
                    bm_norm = float(item.get("bm25_score") or 0.0) / max_bm
                    fts_norm = float(fts_by_id.get(item["id"], 0.0))
                    blended = round(0.60 * fts_norm + 0.40 * bm_norm, 6)
                    item["bm25_score"] = round(float(item.get("bm25_score") or 0.0), 6)
                    item["diem"] = blended
                    item["lexical_engine"] = "sqlite_fts5_bm25"
                rescored.sort(key=lambda x: (float(x.get("diem") or 0.0), float(x.get("bm25_score") or 0.0)), reverse=True)
                return rescored[:cap]

            for item in candidates[:cap]:
                item["bm25_score"] = item["fts5_score"]
                item["diem"] = item["fts5_score"]
            return candidates[:cap]

        # Decrypted & tenant-isolated in-memory BM25 fallback (used when encrypted-at-rest or SQLite lacks FTS5)
        fallback_limit = max(50, int(scan_limit)) if scan_limit and scan_limit > 0 else 5000
        candidates = []
        with store._lock:
            n_total = len(store._ids)
            start_idx = max(0, n_total - fallback_limit)
            for idx in range(n_total - 1, start_idx - 1, -1):
                cid = str(store._ids[idx])
                meta = dict(store._metadata[idx]) if idx < len(store._metadata) else {}
                nd = str(meta.get("noi_dung") or meta.get("page_content") or meta.get("text") or "")
                meta.setdefault("doc_id", str(meta.get("tai_lieu_goc") or cid.split("_chunk_")[0]))
                candidates.append(
                    {
                        "id": cid,
                        "ma": cid,
                        "noi_dung": nd,
                        "metadata": meta,
                        "lexical_engine": (
                            "encrypted_memory_bm25"
                            if getattr(store, "_aesgcm", None) is not None
                            else "in_memory_bm25_fallback"
                        ),
                    }
                )
        if not candidates:
            return []
        scorer = VietnameseBM25Scorer()
        return scorer.score_documents(clean_q, candidates, text_key="noi_dung", top_k=cap)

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
        with self._ingest_lock:
            # Prune previous graph triples for this doc_id on re-ingest so stale entities never linger
            self._prune_doc_from_graph_locked(doc_id)

            # Apply RAG security sanitizer (Indirect Prompt Injection & secret scrubbing) before chunking
            clean_text = str(text or "")
            fw_shield = getattr(self.rag_pipeline, "_tuong_lua", None)
            if getattr(self.rag_pipeline, "quet_bao_mat", True) and fw_shield is not None and clean_text:
                try:
                    sanitized = fw_shield.lam_sach_tai_lieu_rag(clean_text)
                    if isinstance(sanitized, dict) and "van_ban_sach" in sanitized:
                        clean_text = str(sanitized["van_ban_sach"])
                except Exception:
                    pass

            eff_max_chars = int(max_chars) if max_chars is not None else 800
            eff_overlap = int(overlap_chars) if overlap_chars is not None else min(100, eff_max_chars // 6)
            smart_chunks = self.chunk_document_smart(
                doc_id,
                clean_text,
                max_chars=max(120, eff_max_chars),
                overlap_chars=max(0, eff_overlap),
            )
            if not smart_chunks and clean_text.strip():
                smart_chunks = [
                    {
                        "text": clean_text.strip(),
                        "section_path": doc_id,
                        "has_table": False,
                        "page": None,
                    }
                ]

            table_chunk_count = sum(1 for c in smart_chunks if c.get("has_table"))
            ingest_meta = dict(metadata or {})
            ingest_meta["table_aware_chunking"] = True
            ingest_meta["chunking_mode"] = "table_aware"
            ingest_meta["smart_chunk_count"] = len(smart_chunks)
            ingest_meta["table_chunk_count"] = table_chunk_count

            store = self.rag_pipeline.csdl_vector
            if isinstance(store, KhoTriThucVAIDB):
                store.xoa_tai_lieu(doc_id)
                chunk_texts = [str(c["text"]) for c in smart_chunks]
                chunk_ids = [f"{doc_id}_chunk_{i}" for i in range(len(smart_chunks))]
                chunk_metas: List[Dict[str, Any]] = []
                for i, c in enumerate(smart_chunks):
                    cmeta = {
                        **ingest_meta,
                        "noi_dung": str(c["text"]),
                        "page_content": str(c["text"]),
                        "tai_lieu_goc": doc_id,
                        "doc_id": doc_id,
                        "chunk_index": i,
                        "section_path": str(c.get("section_path") or ""),
                        "has_table": bool(c.get("has_table", False)),
                    }
                    if c.get("page") is not None:
                        cmeta["page"] = int(c["page"])
                    chunk_metas.append(cmeta)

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
                # Keep retriever document map synchronized for any legacy callers
                try:
                    self.rag_pipeline.trich_xuat._van_ban_goc[doc_id] = clean_text
                except Exception:
                    pass
                chunks = len(smart_chunks)
            else:
                chunks = self.rag_pipeline.them_tai_lieu(doc_id, clean_text, metadata=ingest_meta)

            triples = self.graph_extractor.trich_xuat(clean_text)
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
                words = [w.strip(".,:;!?()[]{}") for w in clean_text.split() if len(w.strip(".,:;!?()[]{}")) > 4]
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
            "chunking_mode": "table_aware",
            "table_chunks": table_chunk_count,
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
        store = self.rag_pipeline.csdl_vector
        if isinstance(store, KhoTriThucVAIDB):
            raw_docs = store.danh_sach_tai_lieu()
            docs: List[Dict[str, Any]] = []
            with store._lock:
                has_tenant_col = hasattr(store, "tenant_id")
                tenant_id = getattr(store, "tenant_id", self.tenant_id)
                dec_text = getattr(store, "_dec_text", lambda s, _aad: s)
                for row in raw_docs:
                    doc_id = str(row.get("ma_tai_lieu") or "")
                    meta = dict(row.get("metadata") or {})
                    # If vai_documents had empty metadata, pull from first chunk belonging to this tenant
                    if not meta and doc_id:
                        try:
                            if has_tenant_col:
                                c_row = store._conn.execute(
                                    "SELECT ma_chunk, metadata_json FROM vai_chunks WHERE ma_tai_lieu = ? AND tenant_id = ? LIMIT 1",
                                    (doc_id, tenant_id),
                                ).fetchone()
                            else:
                                c_row = store._conn.execute(
                                    "SELECT ma_chunk, metadata_json FROM vai_chunks WHERE ma_tai_lieu = ? LIMIT 1",
                                    (doc_id,),
                                ).fetchone()
                            if c_row and c_row["metadata_json"]:
                                raw_m = dec_text(
                                    str(c_row["metadata_json"]),
                                    f"vaidb-meta:{tenant_id}:{c_row['ma_chunk']}",
                                )
                                meta = json.loads(raw_m)
                        except Exception:
                            meta = {}
                    docs.append(
                        {
                            "doc_id": doc_id,
                            "chunks": int(row.get("so_chunks", 0)),
                            "size_bytes": int(row.get("kich_thuoc_bytes") or meta.get("size_bytes") or 0),
                            "format": str(meta.get("format") or (Path(doc_id).suffix.lstrip(".") if "." in doc_id else "text")),
                            "ocr_used": bool(meta.get("ocr_used", False)),
                            "chunking_mode": str(meta.get("chunking_mode") or "legacy"),
                            "table_chunks": int(meta.get("table_chunk_count") or 0),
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
                has_tenant_col = hasattr(store, "tenant_id")
                tenant_id = getattr(store, "tenant_id", self.tenant_id)
                dec_text = getattr(store, "_dec_text", lambda s, _aad: s)
                strip_pk = getattr(store, "_strip_chunk_pk", lambda x: x)
                if has_tenant_col:
                    rows = store._conn.execute(
                        """
                        SELECT ma_chunk, noi_dung, metadata_json, cap_nhat_luc
                        FROM vai_chunks
                        WHERE ma_tai_lieu = ? AND tenant_id = ?
                        ORDER BY rowid ASC
                        LIMIT ?
                        """,
                        (clean_id, tenant_id, cap),
                    ).fetchall()
                else:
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
                    stored_pk = str(r["ma_chunk"])
                    try:
                        meta_str = dec_text(
                            str(r["metadata_json"] or "{}"),
                            f"vaidb-meta:{tenant_id}:{stored_pk}",
                        )
                        meta = json.loads(meta_str)
                    except Exception:
                        meta = {}
                    txt = dec_text(str(r["noi_dung"] or ""), f"vaidb-txt:{tenant_id}:{stored_pk}")
                    pm = _PAGE_MARKER_RE.search(txt)
                    chunks.append(
                        {
                            "index": idx,
                            "chunk_id": strip_pk(stored_pk),
                            "text": txt,
                            "char_count": len(txt),
                            "page": int(pm.group(1)) if pm else meta.get("page"),
                            "section_path": str(meta.get("section_path") or ""),
                            "has_table": bool(meta.get("has_table", False)),
                            "chunking_mode": str(meta.get("chunking_mode") or "legacy"),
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

            # Propagate deletion to shared HA vector backend when active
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

    def _vector_search_vaidb(self, query: str, top_k: int = 10) -> List[Dict[str, Any]]:
        """Run dense/vector search directly against `.vaidb` using active query embedder (E5 query-prefix aware)."""
        store = self.rag_pipeline.csdl_vector
        if not isinstance(store, KhoTriThucVAIDB):
            return []
        if len(store._ids) == 0:
            return []
        try:
            q_vec = self._embed_texts_np([query], mode="query")[0]
        except Exception:
            return []
        if q_vec.shape[0] != store.kich_thuoc:
            # Dimension mismatch before reindex: skip vector search safely while FTS5 continues serving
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

        def _canon_id(item: Dict[str, Any]) -> str:
            cid = str(item.get("id") or item.get("ma") or item.get("chunk_id") or "").strip()
            if cid:
                return cid
            meta = item.get("metadata") if isinstance(item.get("metadata"), dict) else {}
            return str(meta.get("noi_dung") or item.get("noi_dung") or "")[:120]

        if bm25_hits and vec_hits:
            fused = rrf_fuse([vec_hits, bm25_hits], id_fn=_canon_id, top_k=max(cap * 2, 10))
            # Preserve vector_score on fused hits for dense-aware reranking
            vec_scores = {_canon_id(v): float(v.get("vector_score", v.get("diem", 0.0)) or 0.0) for v in vec_hits}
            for item in fused:
                k = _canon_id(item)
                if k in vec_scores:
                    item["vector_score"] = vec_scores[k]
            raw_sources = fused
            retrieval_mode = "hybrid_bm25_rrf"
        elif bm25_hits:
            raw_sources = bm25_hits[: max(cap * 2, 10)]
            retrieval_mode = "hybrid_bm25_rrf"
        else:
            raw_sources = vec_hits[: max(cap * 2, 10)]
            retrieval_mode = "vector_only"

        is_dense = self.get_embedding_status().get("mode") == "dense"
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
    def rerank_sources(
        cls,
        question: str,
        sources: List[Dict[str, Any]],
        *,
        dense_mode: bool = False,
    ) -> List[Dict[str, Any]]:
        """Hybrid BM25-like lexical + legal citation + calibrated dense vector reranker for Vietnamese Enterprise RAG."""
        if not sources or len(sources) <= 1:
            return list(sources or [])
        from evonet_studio.services.rag_chunking import _VN_STOPWORDS

        raw_q_tokens = cls._tokenize_vn(question)
        filtered_q = [t for t in raw_q_tokens if t not in _VN_STOPWORDS and fold_vietnamese(t) not in _VN_STOPWORDS]
        q_tokens = set(filtered_q if filtered_q else raw_q_tokens)
        q_folded_tokens = {fold_vietnamese(t) for t in q_tokens}
        q_legal_refs = {m.group(0).lower().strip() for m in cls._LEGAL_REF_RE.finditer(question or "")}

        # Vietnamese compound bigrams prevent false single-syllable collisions ("nhân sự" vs "cá nhân", "quy định" vs "nghị định")
        q_bigrams = {f"{raw_q_tokens[i]} {raw_q_tokens[i + 1]}" for i in range(len(raw_q_tokens) - 1)}
        q_folded_bigrams = {fold_vietnamese(bg) for bg in q_bigrams}

        # Calibrate anisotropic dense cosine scores (e.g. E5/BGE living in [0.75, 0.92]) across the candidate pool
        raw_bases: List[float] = []
        for src in sources:
            raw_val = src.get("vector_score") if (dense_mode and src.get("vector_score") is not None) else src.get("diem", src.get("score"))
            try:
                raw_bases.append(float(raw_val) if raw_val is not None else 0.5)
            except (TypeError, ValueError):
                raw_bases.append(0.5)
        b_min = min(raw_bases) if raw_bases else 0.0
        b_max = max(raw_bases) if raw_bases else 1.0
        b_span = b_max - b_min

        scored: List[Tuple[float, int, Dict[str, Any]]] = []
        for idx, (src, base_score) in enumerate(zip(sources, raw_bases)):
            meta = src.get("metadata") if isinstance(src.get("metadata"), dict) else {}
            txt = str(meta.get("noi_dung") or src.get("noi_dung") or src.get("text") or "").strip()
            d_tok_list = cls._tokenize_vn(txt)
            d_tokens = set(d_tok_list)
            d_folded = {fold_vietnamese(t) for t in d_tokens}
            exact_ov = (len(q_tokens & d_tokens) / max(1, len(q_tokens))) if q_tokens else 0.0
            folded_ov = (len(q_folded_tokens & d_folded) / max(1, len(q_folded_tokens))) if q_folded_tokens else 0.0
            overlap = max(exact_ov, 0.9 * folded_ov)

            d_bigrams = {f"{d_tok_list[i]} {d_tok_list[i + 1]}" for i in range(len(d_tok_list) - 1)}
            d_folded_bigrams = {fold_vietnamese(bg) for bg in d_bigrams}
            bg_ov = (
                max(
                    len(q_bigrams & d_bigrams) / max(1, len(q_bigrams)),
                    0.9 * (len(q_folded_bigrams & d_folded_bigrams) / max(1, len(q_folded_bigrams))),
                )
                if q_bigrams
                else overlap
            )

            legal_boost = 0.0
            if q_legal_refs:
                txt_low = txt.lower()
                matched_refs = sum(1 for ref in q_legal_refs if ref in txt_low)
                if matched_refs:
                    legal_boost = min(0.35, 0.2 * matched_refs)
            if dense_mode and b_span > 1e-4:
                calibrated_base = (base_score - b_min) / b_span
                # In neural dense mode, prioritize semantic cosine + Vietnamese compound bigrams over noisy single syllables
                combined = round(0.84 * calibrated_base + 0.16 * bg_ov + legal_boost, 4)
            else:
                rrf_bonus = min(0.12, float(src.get("rrf_score") or 0.0) * 3.0)
                combined = round(0.55 * min(1.0, max(0.0, base_score)) + 0.45 * overlap + legal_boost + rrf_bonus, 4)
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

    def embed_texts(self, texts: List[str], *, mode: str = "query") -> List[List[float]]:
        """Generate dense embedding vectors using active ONNX CPU / SentenceTransformers / BoNhungVanBan backend."""
        if not texts:
            return []
        mat = self._embed_texts_np(texts, mode=mode)
        return [[round(float(x), 6) for x in row] for row in mat.tolist()]

    def get_embedding_status(self) -> Dict[str, Any]:
        """Inspect active embedding backend (ONNX CPU / SentenceTransformers / hash fallback), FTS5 sync, and reindex status."""
        store = self.rag_pipeline.csdl_vector
        index_dim: Optional[int] = None
        index_fp: Optional[str] = None
        chunk_count = 0
        fts5_enabled = False
        fts5_chunk_count = 0
        if isinstance(store, KhoTriThucVAIDB):
            index_dim = int(store.kich_thuoc)
            index_fp = self._get_vaidb_meta(store, "embedding_fingerprint")
            chunk_count = len(store._ids)
            fts5_enabled = bool(getattr(store, "_co_fts5", False))
            if fts5_enabled:
                try:
                    with store._lock:
                        fts5_chunk_count = int(store._conn.execute("SELECT COUNT(*) FROM vai_chunks_fts").fetchone()[0])
                except Exception:
                    fts5_chunk_count = 0

        ort_info = check_onnx_runtime_support()
        local_bundles = discover_local_onnx_bundles(self.config.embeddings_dir)
        catalog = list(ONNX_EMBEDDING_CATALOG.values())

        base: Dict[str, Any]
        if self._onnx_embedder is not None:
            base = self._onnx_embedder.status_dict()
        else:
            embedder = getattr(self.rag_pipeline, "ham_embed", None) or getattr(self.rag_pipeline, "bo_nhung", None)
            base = {
                "mode": "hash_fallback",
                "provider": "hash_fallback",
                "backend": "deterministic_hash_projection",
                "model_id": None,
                "dim": int(getattr(embedder, "kich_thuoc", index_dim or 384) or 384),
                "fingerprint": self._active_embedding_fingerprint(),
                "warning": (
                    "RAG đang dùng bộ nhúng hash/từ khóa (chưa bật ONNX CPU Embedding). "
                    "Bấm 'Tải & Kích hoạt ONNX CPU' (multilingual-e5-small-int8 ~129MB, không cần GPU/PyTorch) "
                    "hoặc chạy `evonet rag-embed --setup multilingual-e5-small-int8` để tìm kiếm ngữ nghĩa sâu tiếng Việt."
                ),
            }
            if embedder is not None:
                mode_attr = str(getattr(embedder, "_che_do", "") or "").lower()
                if mode_attr == "sentence_transformers" or (
                    getattr(embedder, "_model", None) is not None and "hash" not in mode_attr
                ):
                    base = {
                        "mode": "dense",
                        "provider": "sentence_transformers",
                        "backend": str(getattr(embedder, "ten_model", None) or type(embedder).__name__),
                        "model_id": str(getattr(embedder, "ten_model", None) or type(embedder).__name__),
                        "dim": int(getattr(embedder, "kich_thuoc", index_dim or 384) or 384),
                        "fingerprint": self._active_embedding_fingerprint(),
                        "warning": None,
                    }
                elif mode_attr and "hash" in mode_attr:
                    base["backend"] = mode_attr
                else:
                    fn_name = getattr(embedder, "__name__", type(embedder).__name__)
                    if callable(embedder) and "hash" not in str(fn_name).lower() and not hasattr(embedder, "_che_do"):
                        base = {
                            "mode": "dense",
                            "provider": "custom_callable",
                            "backend": str(fn_name),
                            "model_id": str(fn_name),
                            "dim": int(getattr(embedder, "kich_thuoc", index_dim or 384) or 384),
                            "fingerprint": self._active_embedding_fingerprint(),
                            "warning": None,
                        }

        active_dim = int(base.get("dim") or 384)
        active_fp = str(base.get("fingerprint") or self._active_embedding_fingerprint())
        reindex_required = False
        if chunk_count > 0:
            if index_dim is not None and index_dim != active_dim:
                reindex_required = True
            elif index_fp and index_fp != active_fp:
                reindex_required = True
            elif index_fp is None and base.get("mode") == "dense":
                # Legacy chunks indexed before fingerprint tracking when dense mode is now active
                reindex_required = True

        if reindex_required and not base.get("warning"):
            base["warning"] = (
                f"Kho .vaidb hiện có {chunk_count} chunks được nhúng bởi '{index_fp or f'legacy:{index_dim}d'}', "
                f"khác với mô hình đang hoạt động '{active_fp}'. Hãy chạy Re-index (`POST /api/rag/reindex`) "
                "để cập nhật toàn bộ vector sang không gian ngữ nghĩa mới."
            )

        is_semantic_real = bool(base.get("mode") == "dense" and base.get("provider") != "hash_fallback")
        base.update(
            {
                "is_semantic_real": is_semantic_real,
                "production_ready": bool(is_semantic_real and not reindex_required),
                "strict_production": bool(self.config.strict_production),
                "index_dim": index_dim,
                "index_fingerprint": index_fp,
                "chunk_count": chunk_count,
                "reindex_required": reindex_required,
                "fts5_enabled": fts5_enabled,
                "fts5_chunk_count": fts5_chunk_count,
                "chunking_engine": "table_aware",
                "lexical_engine": "sqlite_fts5_bm25" if fts5_enabled else "in_memory_bm25_fallback",
                "onnx_runtime": ort_info,
                "embeddings_dir": str(self.config.embeddings_dir),
                "local_bundles": local_bundles,
                "catalog": catalog,
            }
        )
        return base

    def setup_onnx_embedding(
        self,
        preset_or_path: str = DEFAULT_ONNX_EMBEDDING_PRESET,
        *,
        auto_reindex: bool = True,
        hf_token: str = "",
    ) -> Dict[str, Any]:
        """Provision or activate a CPU-native ONNX INT8 dense embedding bundle and optionally re-index `.vaidb`."""
        target = str(preset_or_path or DEFAULT_ONNX_EMBEDDING_PRESET).strip()
        if not target:
            target = DEFAULT_ONNX_EMBEDDING_PRESET

        rt = check_onnx_runtime_support()
        if not rt["available"]:
            raise RuntimeError(
                f"Thiếu thư viện ONNX CPU ({', '.join(rt['missing'])}). "
                f"Cài nhanh (không cần PyTorch): `{rt['install_cmd']}`"
            )

        with self._ingest_lock:
            provision_info: Dict[str, Any]
            if target in ONNX_EMBEDDING_CATALOG:
                provision_info = download_onnx_embedding_model(
                    target,
                    self.config.embeddings_dir,
                    offline_mode=self.config.offline_mode,
                    hf_token=hf_token,
                )
                bundle_dir = Path(provision_info["bundle_dir"])
                model_id = target
            else:
                # Local air-gapped folder or `.onnx` file (or preset folder inside embeddings_dir)
                cand_direct = Path(target)
                cand_in_emb = self.config.embeddings_dir / target
                if cand_in_emb.exists():
                    bundle_path = cand_in_emb.resolve()
                elif cand_direct.exists():
                    bundle_path = cand_direct.resolve()
                else:
                    raise FileNotFoundError(
                        f"ONNX embedding preset or local bundle not found: '{target}'. "
                        f"Valid presets: {', '.join(ONNX_EMBEDDING_CATALOG.keys())}"
                    )
                bundle_dir = bundle_path.parent if bundle_path.is_file() else bundle_path
                model_id = bundle_dir.name
                provision_info = {
                    "status": "local_activated",
                    "preset_id": model_id,
                    "bundle_dir": str(bundle_dir),
                }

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
            has_tenant_col = hasattr(store, "tenant_id")
            tenant_id = getattr(store, "tenant_id", self.tenant_id)
            dec_text = getattr(store, "_dec_text", lambda s, _aad: s)
            enc_text = getattr(store, "_enc_text", lambda s, _aad: s)
            enc_vec = getattr(store, "_enc_vec", lambda v, _aad: np.ascontiguousarray(v, dtype=np.float32).tobytes())
            is_encrypted = getattr(store, "_aesgcm", None) is not None
            with store._lock:
                if has_tenant_col:
                    rows = store._conn.execute(
                        "SELECT ma_chunk, ma_tai_lieu, noi_dung, metadata_json FROM vai_chunks WHERE tenant_id = ? ORDER BY rowid ASC",
                        (tenant_id,),
                    ).fetchall()
                else:
                    rows = store._conn.execute(
                        "SELECT ma_chunk, ma_tai_lieu, noi_dung, metadata_json FROM vai_chunks ORDER BY rowid ASC"
                    ).fetchall()

            active_fp = self._active_embedding_fingerprint()
            if not rows:
                probe_dim = int(self._onnx_embedder.kich_thuoc) if self._onnx_embedder is not None else int(
                    getattr(getattr(self.rag_pipeline, "ham_embed", None), "kich_thuoc", store.kich_thuoc) or store.kich_thuoc
                )
                with store._lock:
                    if store.kich_thuoc != probe_dim:
                        store._cap_nhat_kich_thuoc_meta(probe_dim)
                    store._conn.execute(
                        "INSERT OR REPLACE INTO vai_meta(khoa, gia_tri) VALUES (?, ?)",
                        ("embedding_fingerprint", active_fp),
                    )
                    store._conn.commit()
                return {
                    "status": "ok",
                    "reindexed_chunks": 0,
                    "dim": probe_dim,
                    "fingerprint": active_fp,
                    "embedding_status": self.get_embedding_status(),
                }

            chunk_texts = [
                dec_text(str(r["noi_dung"] or ""), f"vaidb-txt:{tenant_id}:{r['ma_chunk']}")
                for r in rows
            ]
            vecs = self._embed_texts_np(chunk_texts, mode="passage")
            new_dim = int(vecs.shape[1])

            with store._lock:
                store._conn.execute("BEGIN IMMEDIATE")
                try:
                    for row, nd, vec in zip(rows, chunk_texts, vecs):
                        stored_pk = str(row["ma_chunk"])
                        v32 = np.asarray(vec, dtype=np.float32).flatten()
                        v_norm = float(np.linalg.norm(v32))
                        kd = fold_vietnamese(nd).lower()
                        stored_vec = enc_vec(v32, f"vaidb-vec:{tenant_id}:{stored_pk}")
                        stored_kd = enc_text(kd, f"vaidb-kd:{tenant_id}:{stored_pk}")
                        if has_tenant_col:
                            store._conn.execute(
                                "UPDATE vai_chunks SET vector_blob = ?, vector_norm = ?, noi_dung_khong_dau = ? WHERE ma_chunk = ? AND tenant_id = ?",
                                (stored_vec, v_norm, stored_kd, stored_pk, tenant_id),
                            )
                        else:
                            store._conn.execute(
                                "UPDATE vai_chunks SET vector_blob = ?, vector_norm = ?, noi_dung_khong_dau = ? WHERE ma_chunk = ?",
                                (stored_vec, v_norm, stored_kd, stored_pk),
                            )
                    if getattr(store, "_co_fts5", False):
                        if is_encrypted:
                            store._conn.execute("DELETE FROM vai_chunks_fts")
                        else:
                            store._conn.executemany(
                                "DELETE FROM vai_chunks_fts WHERE ma_chunk = ?",
                                [(str(r["ma_chunk"]),) for r in rows],
                            )
                            store._conn.executemany(
                                "INSERT INTO vai_chunks_fts (ma_chunk, ma_tai_lieu, noi_dung, noi_dung_khong_dau) VALUES (?, ?, ?, ?)",
                                [
                                    (
                                        str(r["ma_chunk"]),
                                        str(r["ma_tai_lieu"]),
                                        nd,
                                        fold_vietnamese(nd).lower(),
                                    )
                                    for r, nd in zip(rows, chunk_texts)
                                ],
                            )
                    # Clear persisted HNSW/quantization artifacts from previous vector space
                    store._conn.execute("DELETE FROM vai_hnsw_meta")
                    store._conn.execute("DELETE FROM vai_hnsw_nodes")
                    store._conn.execute("DELETE FROM vai_quant_index")
                    store._conn.execute(
                        "INSERT OR REPLACE INTO vai_meta(khoa, gia_tri) VALUES (?, ?)",
                        ("kich_thuoc", str(new_dim)),
                    )
                    store._conn.execute(
                        "INSERT OR REPLACE INTO vai_meta(khoa, gia_tri) VALUES (?, ?)",
                        ("embedding_fingerprint", active_fp),
                    )
                    store._conn.commit()
                except Exception:
                    store._conn.rollback()
                    raise

                store.kich_thuoc = new_dim
                store._nap_bo_nho_dem_vector()

            self._hnsw_dirty = True
            self._maybe_refresh_hnsw_locked()
            return {
                "status": "ok",
                "reindexed_chunks": len(rows),
                "dim": new_dim,
                "fingerprint": active_fp,
                "embedding_status": self.get_embedding_status(),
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
        self._assert_production_embedding_ready()
        # Bound internal RAGPipeline query history list to prevent unbounded memory growth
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
            "source_count": len(sources) if sources else len(contexts),
            "ragas": ragas,
            "retrieval_mode": retrieval_mode,
            "lexical_engine": lexical_engine,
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
