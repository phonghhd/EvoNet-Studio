"""Document text extraction (PDF, DOCX, XLSX, PPTX, CSV/TSV, OCR, Markdown/Text) & Table-Aware Chunking for RAG."""

from __future__ import annotations

import csv
import io
import re
import tempfile
import threading
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

from evonet_studio.services.rag_chunking import TableAwareChunker

_MAX_ZIP_XML_BYTES = 25 * 1024 * 1024
_IMAGE_EXTENSIONS = frozenset({".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tif", ".tiff"})
_PAGE_MARKER_RE = re.compile(r"\[(?:Trang|Slide)\s+(\d+)\]", re.IGNORECASE)
_XML_ENTITY_BOMB_RE = re.compile(rb"<!\s*(?:DOCTYPE|ENTITY)\b", re.IGNORECASE)

_ocr_lock = threading.Lock()
_ocr_engine: Optional[Any] = None


def read_zip_member_bounded(zf: zipfile.ZipFile, name: str, max_bytes: int = _MAX_ZIP_XML_BYTES) -> bytes:
    """Read a ZIP member with an upper byte bound against zip-bomb XML expansion."""
    info = zf.getinfo(name)
    if info.file_size > max_bytes:
        raise ValueError(f"Embedded document entry '{name}' exceeds maximum safe XML size.")
    with zf.open(info, "r") as fp:
        raw = fp.read(max_bytes + 1)
    if len(raw) > max_bytes:
        raise ValueError(f"Embedded document entry '{name}' exceeds maximum safe XML size.")
    return raw


def parse_xml_safe(xml_bytes: bytes) -> ET.Element:
    """Parse XML bytes while blocking DOCTYPE / ENTITY expansion payloads (Billion Laughs / XXE guard)."""
    if _XML_ENTITY_BOMB_RE.search(xml_bytes):
        raise ValueError("Unsafe XML document rejected: DOCTYPE/ENTITY declarations are forbidden.")
    return ET.fromstring(xml_bytes)


def extract_docx_text(path: Path) -> str:
    """Extract paragraph & table text from a `.docx` file (python-docx with zero-dependency OOXML fallback)."""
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
        xml_bytes = read_zip_member_bounded(zf, "word/document.xml")
    root = parse_xml_safe(xml_bytes)
    w_ns = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
    for elem in root.iter():
        if elem.tag == f"{w_ns}p":
            texts = [t.text for t in elem.iter(f"{w_ns}t") if t.text]
            line = "".join(texts).strip()
            if line:
                lines.append(line)
    return "\n".join(lines)


def extract_xlsx_text(path: Path) -> str:
    """Extract sheet & structured row text from an `.xlsx` workbook (openpyxl with OOXML fallback)."""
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
            ss_root = parse_xml_safe(read_zip_member_bounded(zf, "xl/sharedStrings.xml"))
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
            s_root = parse_xml_safe(read_zip_member_bounded(zf, sf))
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


def extract_pptx_text(path: Path) -> str:
    """Extract per-slide text from a `.pptx` deck (python-pptx with zero-dependency OOXML fallback)."""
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
            root = parse_xml_safe(read_zip_member_bounded(zf, sf))
            texts = [
                t.text.strip()
                for t in root.iter()
                if (t.tag.endswith("}t") or t.tag == "t") and t.text and t.text.strip()
            ]
            if texts:
                out.append(f"[Slide {idx}]\n" + " ".join(texts))
    return "\n\n".join(out)


def extract_csv_text(path: Path, delimiter: str = ",") -> str:
    """Extract structured header-paired lines from a CSV or TSV file."""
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


def run_ocr_on_image(image_source: Any) -> Dict[str, Any]:
    """Reuse a lazily cached OCR engine instance across PDF pages and batch uploads."""
    global _ocr_engine
    with _ocr_lock:
        if _ocr_engine is None:
            from vietnamese_ai.vision.ocr import TrichXuatVanBanAnh

            _ocr_engine = TrichXuatVanBanAnh(bat_bao_ve_anh=True)
        ocr = _ocr_engine
    return ocr.doc_van_ban(image_source)


def extract_document_text(
    path: Path,
    *,
    ocr_fn: Optional[Callable[[Any], Dict[str, Any]]] = None,
) -> Tuple[str, str, Dict[str, Any]]:
    """Extract clean UTF-8 text from .pdf (with OCR fallback), .docx, .xlsx, .pptx, .csv/.tsv, images, and text files."""
    ext = path.suffix.lower()
    extra_meta: Dict[str, Any] = {"format": ext.lstrip(".") or "txt", "ocr_used": False}
    ocr_runner = ocr_fn or run_ocr_on_image

    if ext == ".docx":
        return extract_docx_text(path), "docx", extra_meta
    if ext == ".xlsx":
        return extract_xlsx_text(path), "xlsx", extra_meta
    if ext == ".pptx":
        return extract_pptx_text(path), "pptx", extra_meta
    if ext in (".csv", ".tsv"):
        delim = "\t" if ext == ".tsv" else ","
        return extract_csv_text(path, delimiter=delim), ext.lstrip("."), extra_meta
    if ext in _IMAGE_EXTENSIONS:
        res = ocr_runner(path)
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
                        ocr_res = ocr_runner(tmp_img)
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


def chunk_document_smart(
    doc_id: str,
    text: str,
    max_chars: int = 800,
    overlap_chars: int = 100,
) -> List[Dict[str, Any]]:
    """Chunk a document using TableAwareChunker (preserves Markdown/pipe tables, pages & Vietnamese legal sections)."""
    chunker = TableAwareChunker(max_chars=max_chars, overlap_chars=overlap_chars)
    return chunker.chunk(text, doc_title=doc_id)


def prepare_document_chunks(
    doc_id: str,
    text: str,
    *,
    metadata: Optional[Dict[str, Any]] = None,
    firewall_shield: Optional[Any] = None,
    scan_security: bool = True,
    max_chars: Optional[int] = None,
    overlap_chars: Optional[int] = None,
) -> Dict[str, Any]:
    """Sanitize raw document text and split it into table-aware chunks with normalized `.vaidb` chunk metadata."""
    clean_text = str(text or "")
    if scan_security and firewall_shield is not None and clean_text:
        try:
            sanitized = firewall_shield.lam_sach_tai_lieu_rag(clean_text)
            if isinstance(sanitized, dict) and "van_ban_sach" in sanitized:
                clean_text = str(sanitized["van_ban_sach"])
        except Exception:
            pass

    eff_max_chars = int(max_chars) if max_chars is not None else 800
    eff_overlap = int(overlap_chars) if overlap_chars is not None else min(100, eff_max_chars // 6)
    smart_chunks = chunk_document_smart(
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

    return {
        "clean_text": clean_text,
        "smart_chunks": smart_chunks,
        "table_chunk_count": table_chunk_count,
        "ingest_meta": ingest_meta,
        "chunk_texts": chunk_texts,
        "chunk_ids": chunk_ids,
        "chunk_metas": chunk_metas,
    }
