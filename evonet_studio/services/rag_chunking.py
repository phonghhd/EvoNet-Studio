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


def fold_vietnamese(text: str) -> str:
    """Strip Vietnamese diacritics cleanly (including đ/Đ -> d/D) for accent-tolerant search."""
    s = str(text or "").replace("đ", "d").replace("Đ", "D")
    nfd = unicodedata.normalize("NFD", s)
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


def tokenize_vietnamese_dual(text: str) -> List[str]:
    """Emit lowercase diacritic tokens plus accent-folded variants (for hybrid exact + accent-tolerant BM25)."""
    raw = str(text or "").lower()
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
    return out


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
