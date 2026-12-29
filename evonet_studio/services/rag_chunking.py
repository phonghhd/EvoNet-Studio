"""Production RAG v3 Chunking & Hybrid Vietnamese BM25 + Reciprocal Rank Fusion (RRF).

Provides zero-dependency, CPU-friendly retrieval quality upgrades tailored for
Vietnamese enterprise documents (legal contracts, financial tables, SOPs):
- `TableAwareChunker`: preserves Markdown/pipe tables intact (never splits mid-row),
  respects Vietnamese legal clause boundaries (`Chương`, `Điều`, `Khoản`, `Mục`),
  and prepends section breadcrumb context (`[Mục: ...]`) to each chunk.
- `VietnameseBM25Scorer`: BM25Okapi scorer with dual-token indexing (diacritic-preserving
  + Vietnamese accent-folded) so queries with or without diacritics match accurately,
  plus exact preservation of legal/financial codes (`13/2023/NĐ-CP`, `Điều 4`).
- `rrf_fuse`: standard Reciprocal Rank Fusion (`1 / (k + rank)`) blending vector/dense
  hits with BM25 lexical hits before downstream reranking & synthesis.
"""

from __future__ import annotations

import functools
import math
import re
import unicodedata
from collections import Counter
from typing import Any, Dict, List, Optional, Sequence, Tuple

_HEADING_RE = re.compile(
    r"^(?:#{1,6}\s+.+|(?:Chương|CHƯƠNG|Điều|ĐIỀU|Mục|MỤC|Phần|PHẦN)\s+[0-9IVXLCDMivxlcdm]+[\.:]?\s*.*)$"
)
_TABLE_LINE_RE = re.compile(r"^\s*\|.+\|\s*$")
_PIPE_ROW_RE = re.compile(r"^\s*\S[^\n]*\s\|\s[^\n]*\s\|\s[^\n]*\S\s*$")
_PAGE_MARKER_LINE_RE = re.compile(r"^\[(?:Trang|Slide)\s+(\d+)\]$", re.IGNORECASE)
_PAGE_MARKER_ANY_RE = re.compile(r"\[(?:Trang|Slide)\s+(\d+)\]", re.IGNORECASE)
_TOKEN_RE = re.compile(r"[0-9A-Za-zÀ-ỹà-ỹ]+(?:[/-][0-9A-Za-zÀ-ỹà-ỹ]+)*")
_FTS5_WORD_RE = re.compile(r"[0-9A-Za-zÀ-ỹà-ỹ]+")
_LEGAL_HEADING_PREFIX_RE = re.compile(
    r"^((?:Chương|CHƯƠNG|Điều|ĐIỀU|Mục|MỤC|Phần|PHẦN)\s+[0-9IVXLCDMivxlcdm]+)(?:[\.:]?\s*(.*))?$"
)
_VN_STOPWORDS = frozenset(
    {
        "và", "va", "của", "cua", "cho", "với", "voi", "các", "cac", "những", "nhung",
        "được", "duoc", "trong", "khi", "theo", "tại", "tai", "về", "ve", "là", "la",
        "có", "co", "này", "nay", "đó", "do", "một", "mot", "như", "nhu", "từ", "tu",
        "đến", "den", "nếu", "neu", "thì", "thi", "hoặc", "hoac", "hay", "bởi", "boi",
        "trên", "tren", "dưới", "duoi", "sau", "trước", "truoc", "cũng", "cung", "đã", "da",
        "đang", "dang", "sẽ", "se", "nên", "nen", "vì", "vi", "mà", "ma", "nhưng", "nhung",
    }
)


def _extract_concise_heading(stripped_line: str) -> str:
    """Return a concise section breadcrumb label without duplicating full paragraph sentences."""
    if stripped_line.startswith("#"):
        clean = stripped_line.lstrip("#").strip()
        return (clean[:76].rstrip() + "...") if len(clean) > 80 else clean
    m = _LEGAL_HEADING_PREFIX_RE.match(stripped_line)
    if m:
        clause = m.group(1).strip()
        rest = (m.group(2) or "").strip()
        if not rest:
            return clause
        # If there is an inline colon (e.g. "Điều 36. Chấm dứt HĐ: Người lao động..."), keep only the title before ':'
        if ":" in rest and rest.index(":") <= 72:
            title = rest[: rest.index(":")].strip()
            return f"{clause}. {title}" if title else clause
        # If the line is a full prose sentence (>72 chars), keep only the clause number so we never duplicate the body
        if len(rest) > 72:
            return clause
        return f"{clause}. {rest}"
    return (stripped_line[:76].rstrip() + "...") if len(stripped_line) > 80 else stripped_line


_VN_FOLD_TABLE = str.maketrans(
    "àáạảãâầấậẩẫăằắặẳẵèéẹẻẽêềếệểễìíịỉĩòóọỏõôồốộổỗơờớợởỡùúụủũưừứựửữỳýỵỷỹđ"
    "ÀÁẠẢÃÂẦẤẬẨẪĂẰẮẶẲẴÈÉẸẺẼÊỀẾỆỂỄÌÍỊỈĨÒÓỌỎÕÔỒỐỘỔỖƠỜỚỢỞỠÙÚỤỦŨƯỪỨỰỬỮỲÝỴỶỸĐ",
    "aaaaaaaaaaaaaaaaaeeeeeeeeeeeiiiiiooooooooooooooooouuuuuuuuuuuyyyyyd"
    "AAAAAAAAAAAAAAAAAEEEEEEEEEEEIIIIIOOOOOOOOOOOOOOOOOUUUUUUUUUUUYYYYYD",
)


def fold_vietnamese(text: str) -> str:
    """Strip Vietnamese diacritics cleanly (including đ/Đ -> d/D) for accent-tolerant search."""
    s = str(text or "")
    if not s:
        return ""
    if s.isascii():
        return s
    folded = s.translate(_VN_FOLD_TABLE)
    if folded.isascii():
        return folded
    nfd = unicodedata.normalize("NFD", folded)
    return "".join(ch for ch in nfd if unicodedata.category(ch) != "Mn")


def build_fts5_vietnamese_query(query: str, *, max_terms: int = 28) -> str:
    """Build a safe, injection-proof SQLite FTS5 MATCH expression for Vietnamese accented & accentless queries.

    Emits both diacritic-preserving tokens and accent-folded variants (including sub-parts of legal codes
    such as `13/2023/NĐ-CP` -> `"13"`, `"2023"`, `"nđ"`, `"nd"`, `"cp"`) while filtering pure function
    stopwords when content terms are present so SQLite FTS5 `bm25()` stays razor-sharp in O(log N) time.
    """
    raw = str(query or "").lower()
    raw_words = _FTS5_WORD_RE.findall(raw)
    content_words = [w for w in raw_words if w not in _VN_STOPWORDS and fold_vietnamese(w) not in _VN_STOPWORDS]
    source_words = content_words if content_words else raw_words

    terms: List[str] = []
    seen: set[str] = set()

    def _add(tok: str) -> None:
        clean = tok.strip().replace('"', "")
        if not clean or clean in seen:
            return
        if len(clean) <= 1 and not clean.isdigit():
            return
        seen.add(clean)
        terms.append(clean)

    for tok in source_words:
        _add(tok)
        folded = fold_vietnamese(tok)
        if folded != tok:
            _add(folded)

    if not terms:
        return ""
    return " OR ".join(f'"{t}"' for t in terms[: max(1, int(max_terms))])


@functools.lru_cache(maxsize=4096)
def _tokenize_vietnamese_dual_cached(text: str) -> Tuple[str, ...]:
    raw = text.lower()
    base_tokens = _TOKEN_RE.findall(raw)
    out: List[str] = []
    for tok in base_tokens:
        if len(tok) <= 1 and not tok.isdigit():
            continue
        folded = fold_vietnamese(tok)
        out.append(tok)
        out.append(f"f:{folded}")
        # Also index sub-parts of slash/hyphen legal/invoice codes like "13/2023/nđ-cp"
        if "/" in tok or "-" in tok:
            for part in re.split(r"[/-]+", tok):
                if len(part) >= 2 or part.isdigit():
                    out.append(part)
                    out.append(f"f:{fold_vietnamese(part)}")
    return tuple(out)


def tokenize_vietnamese_dual(text: str) -> List[str]:
    """Emit lowercase diacritic tokens plus accent-folded variants (for hybrid exact + accent-tolerant BM25)."""
    return list(_tokenize_vietnamese_dual_cached(str(text or "")))


class TableAwareChunker:
    """Contextual chunker that keeps Markdown tables & Vietnamese legal sections intact."""

    def __init__(self, max_chars: int = 800, overlap_chars: int = 100) -> None:
        self.max_chars = max(120, int(max_chars))
        self.overlap_chars = max(0, min(int(overlap_chars), self.max_chars // 3))

    def chunk(self, text: str, *, doc_title: str = "") -> List[Dict[str, Any]]:
        """Split text into structured contextual chunks with `section_path`, `has_table`, and `page` metadata."""
        raw_lines = str(text or "").splitlines()
        if not any(ln.strip() for ln in raw_lines):
            return []

        blocks: List[Dict[str, Any]] = []
        current_section = doc_title.strip()
        current_page: Optional[int] = None
        buf_lines: List[str] = []
        buf_is_table = False
        buf_page: Optional[int] = None

        def _flush() -> None:
            nonlocal buf_lines, buf_is_table, buf_page
            joined = "\n".join(buf_lines).strip()
            if joined:
                blocks.append(
                    {
                        "text": joined,
                        "section": current_section,
                        "is_table": buf_is_table,
                        "page": buf_page,
                    }
                )
            buf_lines = []
            buf_is_table = False
            buf_page = current_page

        for line in raw_lines:
            stripped = line.strip()
            if not stripped:
                _flush()
                continue
            pm_line = _PAGE_MARKER_LINE_RE.match(stripped)
            if pm_line:
                _flush()
                current_page = int(pm_line.group(1))
                buf_page = current_page
                continue
            pm_any = _PAGE_MARKER_ANY_RE.search(stripped)
            if pm_any:
                current_page = int(pm_any.group(1))
            is_table_ln = bool(_TABLE_LINE_RE.match(line) or _PIPE_ROW_RE.match(line))
            if not is_table_ln and _HEADING_RE.match(stripped):
                _flush()
                clean_h = _extract_concise_heading(stripped)
                current_section = f"{doc_title.strip()} > {clean_h}" if doc_title.strip() else clean_h
                buf_page = current_page
                buf_lines.append(stripped)
                buf_is_table = False
                continue
            if buf_lines and is_table_ln != buf_is_table:
                _flush()
            if not buf_lines:
                buf_page = current_page
            buf_is_table = is_table_ln
            buf_lines.append(line)
        _flush()

        chunks: List[Dict[str, Any]] = []
        acc_text = ""
        acc_section = doc_title.strip()
        acc_has_table = False
        acc_page: Optional[int] = None

        def _emit_chunk(body: str, section: str, has_table: bool, page: Optional[int]) -> None:
            clean_body = body.strip()
            if not clean_body:
                return
            prefix = f"[Mục: {section}]\n" if section and not clean_body.startswith("[Mục:") else ""
            chunks.append(
                {
                    "text": f"{prefix}{clean_body}",
                    "section_path": section,
                    "has_table": has_table,
                    "page": page,
                }
            )

        for blk in blocks:
            btxt = blk["text"]
            bsec = blk["section"]
            btbl = bool(blk["is_table"])
            bpage = blk.get("page")

            # Never break a table mid-row: if a single table exceeds max_chars, split by complete rows preserving header!
            if btbl and len(btxt) > self.max_chars:
                if acc_text:
                    _emit_chunk(acc_text, acc_section, acc_has_table, acc_page)
                    acc_text = ""
                    acc_has_table = False
                    acc_page = None
                tlines = [ln for ln in btxt.splitlines() if ln.strip()]
                header = tlines[:2] if len(tlines) >= 2 and "---" in tlines[1] else tlines[:1]
                body_rows = tlines[len(header) :]
                cur_rows = list(header)
                for row in body_rows:
                    cand = "\n".join(cur_rows + [row])
                    if len(cand) > self.max_chars and len(cur_rows) > len(header):
                        _emit_chunk("\n".join(cur_rows), bsec, True, bpage)
                        cur_rows = list(header) + [row]
                    else:
                        cur_rows.append(row)
                if cur_rows:
                    _emit_chunk("\n".join(cur_rows), bsec, True, bpage)
                continue

            # Start a new chunk if section changes or size would exceed max_chars
            if acc_text and (bsec != acc_section or len(acc_text) + 2 + len(btxt) > self.max_chars):
                _emit_chunk(acc_text, acc_section, acc_has_table, acc_page)
                tail = (
                    acc_text[-self.overlap_chars :].strip()
                    if (self.overlap_chars > 0 and bsec == acc_section and not acc_has_table and not btbl)
                    else ""
                )
                acc_text = f"{tail}\n{btxt}".strip() if tail else btxt
                acc_section = bsec
                acc_has_table = btbl
                acc_page = bpage
            else:
                acc_text = f"{acc_text}\n\n{btxt}".strip() if acc_text else btxt
                acc_section = bsec
                acc_has_table = acc_has_table or btbl
                if acc_page is None:
                    acc_page = bpage

            # Split overly long non-table paragraph cleanly on sentence boundaries
            while not acc_has_table and len(acc_text) > self.max_chars * 1.35:
                cut = acc_text.rfind(". ", self.max_chars // 2, self.max_chars)
                if cut == -1:
                    cut = acc_text.rfind(" ", self.max_chars // 2, self.max_chars)
                if cut == -1:
                    cut = self.max_chars
                _emit_chunk(acc_text[: cut + 1], acc_section, False, acc_page)
                rem_start = max(0, cut + 1 - self.overlap_chars)
                acc_text = acc_text[rem_start:].strip()

        if acc_text:
            _emit_chunk(acc_text, acc_section, acc_has_table, acc_page)

        return chunks


class VietnameseBM25Scorer:
    """In-memory BM25Okapi scorer for hybrid lexical + vector retrieval over Vietnamese documents."""

    def __init__(self, k1: float = 1.5, b: float = 0.75) -> None:
        self.k1 = float(k1)
        self.b = float(b)

    def score_documents(
        self,
        query: str,
        docs: Sequence[Dict[str, Any]],
        *,
        text_key: str = "noi_dung",
        top_k: int = 10,
    ) -> List[Dict[str, Any]]:
        if not docs:
            return []
        q_tokens = tokenize_vietnamese_dual(query)
        if not q_tokens:
            return []

        tokenized_docs: List[List[str]] = [tokenize_vietnamese_dual(str(d.get(text_key) or d.get("text") or "")) for d in docs]
        n_docs = len(tokenized_docs)
        avgdl = sum(len(td) for td in tokenized_docs) / max(1, n_docs)

        df: Counter[str] = Counter()
        for td in tokenized_docs:
            for term in set(td):
                df[term] += 1

        q_unique = list(dict.fromkeys(q_tokens))
        scored: List[Tuple[float, int]] = []
        for idx, td in enumerate(tokenized_docs):
            if not td:
                continue
            tf = Counter(td)
            dl = len(td)
            score = 0.0
            for term in q_unique:
                freq = tf.get(term, 0)
                if freq <= 0:
                    continue
                n_qi = df.get(term, 0)
                idf = math.log(1.0 + (n_docs - n_qi + 0.5) / (n_qi + 0.5))
                denom = freq + self.k1 * (1.0 - self.b + self.b * (dl / max(1e-6, avgdl)))
                score += idf * ((freq * (self.k1 + 1.0)) / max(1e-6, denom))
            if score > 0.0:
                scored.append((score, idx))

        scored.sort(key=lambda pair: pair[0], reverse=True)
        out: List[Dict[str, Any]] = []
        for sc, idx in scored[: max(1, int(top_k))]:
            item = dict(docs[idx])
            item["bm25_score"] = round(float(sc), 6)
            out.append(item)
        return out


def rrf_fuse(
    ranked_lists: Sequence[Sequence[Dict[str, Any]]],
    *,
    id_fn: Optional[Any] = None,
    k: int = 60,
    top_k: int = 5,
) -> List[Dict[str, Any]]:
    """Reciprocal Rank Fusion (RRF) combining multiple ranked retrieval lists (e.g. vector + BM25)."""
    def _key(item: Dict[str, Any]) -> str:
        if callable(id_fn):
            return str(id_fn(item))
        return str(item.get("id") or item.get("chunk_id") or item.get("noi_dung", "")[:120])

    scores: Dict[str, float] = {}
    items: Dict[str, Dict[str, Any]] = {}
    for lst in ranked_lists:
        for rank, item in enumerate(lst, 1):
            key = _key(item)
            if not key:
                continue
            scores[key] = scores.get(key, 0.0) + (1.0 / (float(k) + float(rank)))
            if key not in items:
                items[key] = dict(item)
            else:
                # Merge optional diagnostics like bm25_score / vector score
                for extra_k in ("bm25_score", "diem", "score"):
                    if extra_k in item and extra_k not in items[key]:
                        items[key][extra_k] = item[extra_k]

    ordered = sorted(
        scores.items(),
        key=lambda kv: (
            kv[1],
            float(items[kv[0]].get("bm25_score") or 0.0),
            float(items[kv[0]].get("diem") or items[kv[0]].get("score") or 0.0),
        ),
        reverse=True,
    )[: max(1, int(top_k))]
    result: List[Dict[str, Any]] = []
    for key, rrf_sc in ordered:
        rec = dict(items[key])
        rec["rrf_score"] = round(float(rrf_sc), 6)
        result.append(rec)
    return result


def ensure_vaidb_fts5_synced(store: Any) -> Dict[str, Any]:
    """Ensure SQLite FTS5 `vai_chunks_fts` index is 100% synchronized with `vai_chunks` (auto-backfill if drifted)."""
    from vietnamese_ai.rag.vaidb_store import KhoTriThucVAIDB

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


def hybrid_vaidb_bm25_search(
    store: Any,
    question: str,
    *,
    top_k: int = 5,
    scan_limit: int = 0,
    default_tenant_id: str = "global",
) -> List[Dict[str, Any]]:
    """Run unlimited-scale SQLite FTS5 Vietnamese BM25 lexical search over the full `.vaidb` corpus."""
    import json
    from vietnamese_ai.rag.vaidb_store import KhoTriThucVAIDB

    if not isinstance(store, KhoTriThucVAIDB):
        return []

    clean_q = str(question or "").strip()
    if not clean_q:
        return []

    cap = max(1, int(top_k))
    has_tenant_col = hasattr(store, "tenant_id")
    tenant_id = getattr(store, "tenant_id", default_tenant_id)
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


def fuse_hybrid_hits(
    vec_hits: List[Dict[str, Any]],
    bm25_hits: List[Dict[str, Any]],
    *,
    top_k: int = 5,
) -> Tuple[List[Dict[str, Any]], str]:
    """Fuse vector and BM25 hit lists via canonical-ID RRF while preserving dense `vector_score`."""
    cap = max(1, int(top_k))

    def _canon_id(item: Dict[str, Any]) -> str:
        cid = str(item.get("id") or item.get("ma") or item.get("chunk_id") or "").strip()
        if cid:
            return cid
        meta = item.get("metadata") if isinstance(item.get("metadata"), dict) else {}
        return str(meta.get("noi_dung") or item.get("noi_dung") or "")[:120]

    if bm25_hits and vec_hits:
        fused = rrf_fuse([vec_hits, bm25_hits], id_fn=_canon_id, top_k=max(cap * 2, 10))
        vec_scores = {_canon_id(v): float(v.get("vector_score", v.get("diem", 0.0)) or 0.0) for v in vec_hits}
        for item in fused:
            k = _canon_id(item)
            if k in vec_scores:
                item["vector_score"] = vec_scores[k]
        return fused, "hybrid_bm25_rrf"
    if bm25_hits:
        return bm25_hits[: max(cap * 2, 10)], "hybrid_bm25_rrf"
    return vec_hits[: max(cap * 2, 10)], "vector_only"


def list_vaidb_documents(store: Any, *, default_tenant_id: str = "global") -> List[Dict[str, Any]]:
    """List all indexed documents in `.vaidb` with chunk counts, formats, and timestamps."""
    import json
    from pathlib import Path
    from vietnamese_ai.rag.vaidb_store import KhoTriThucVAIDB

    if not isinstance(store, KhoTriThucVAIDB):
        return []
    raw_docs = store.danh_sach_tai_lieu()
    docs: List[Dict[str, Any]] = []
    with store._lock:
        has_tenant_col = hasattr(store, "tenant_id")
        tenant_id = getattr(store, "tenant_id", default_tenant_id)
        dec_text = getattr(store, "_dec_text", lambda s, _aad: s)
        for row in raw_docs:
            doc_id = str(row.get("ma_tai_lieu") or "")
            meta = dict(row.get("metadata") or {})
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


def get_vaidb_document_chunks(
    store: Any,
    doc_id: str,
    *,
    limit: int = 50,
    default_tenant_id: str = "global",
) -> Dict[str, Any]:
    """Inspect indexed text chunks for a specific `doc_id` inside `.vaidb`."""
    import json
    from vietnamese_ai.rag.vaidb_store import KhoTriThucVAIDB

    clean_id = (doc_id or "").strip()
    if not clean_id:
        raise ValueError("doc_id is required.")
    cap = max(1, min(int(limit), 200))
    chunks: List[Dict[str, Any]] = []
    if isinstance(store, KhoTriThucVAIDB):
        with store._lock:
            has_tenant_col = hasattr(store, "tenant_id")
            tenant_id = getattr(store, "tenant_id", default_tenant_id)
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
                pm = _PAGE_MARKER_ANY_RE.search(txt)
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

