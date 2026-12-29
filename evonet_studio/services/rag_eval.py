"""RAGAS evaluation, Vietnamese citation builder, dense-aware reranking & claim groundedness verification helpers."""

from __future__ import annotations

import re
from typing import Any, Dict, List, Optional, Tuple

from evonet_studio.services.rag_chunking import _VN_STOPWORDS, fold_vietnamese
from evonet_studio.services.rag_parsers import _PAGE_MARKER_RE

_LEGAL_REF_RE = re.compile(
    r"\b(?:điều\s+\d+|khoản\s+\d+|nghị\s+định\s+\d+(?:/\d+)?|luật\s+[\w\s]{2,24}|thông\s+tư\s+\d+(?:/\d+)?|bộ\s+luật)\b",
    re.IGNORECASE,
)


def tokenize_vn(text: str) -> List[str]:
    """Tokenize Vietnamese/Latin text preserving diacritics, legal codes, slashes and hyphens."""
    return [
        w
        for w in re.findall(
            r"[0-9a-zA-Zàáâãèéêìíòóôõùúýăđĩũơưạảấầẩẫậắằẳẵặẹẻẽếềểễệỉịọỏốồổỗộớờởỡợụủứừửữựỳỵỷỹ_/-]+",
            (text or "").lower(),
        )
        if len(w) >= 2
    ]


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


def rerank_sources(
    question: str,
    sources: List[Dict[str, Any]],
    *,
    dense_mode: bool = False,
) -> List[Dict[str, Any]]:
    """Hybrid BM25-like lexical + legal citation + calibrated dense vector reranker for Vietnamese Enterprise RAG."""
    if not sources or len(sources) <= 1:
        return list(sources or [])

    raw_q_tokens = tokenize_vn(question)
    filtered_q = [t for t in raw_q_tokens if t not in _VN_STOPWORDS and fold_vietnamese(t) not in _VN_STOPWORDS]
    q_tokens = set(filtered_q if filtered_q else raw_q_tokens)
    q_folded_tokens = {fold_vietnamese(t) for t in q_tokens}
    q_legal_refs = {m.group(0).lower().strip() for m in _LEGAL_REF_RE.finditer(question or "")}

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
        d_tok_list = tokenize_vn(txt)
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


def verify_citations(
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
        toks = set(tokenize_vn(str(cit.get("text") or cit.get("snippet") or "")))
        if toks:
            evidence_units.append((f"[{cit.get('index', '?')}] {cit.get('doc_id', 'doc')}", toks))
    for tr in graph_context or []:
        t_str = f"{tr.get('subject', '')} {tr.get('relation', '')} {tr.get('object', '')}"
        toks = set(tokenize_vn(t_str))
        if toks:
            evidence_units.append((f"[Graph] {tr.get('subject', '')}->{tr.get('object', '')}", toks))

    raw_sents = [s.strip() for s in re.split(r"(?<=[.!?])\s+|\n+", ans_clean) if len(s.strip()) >= 8]
    if not raw_sents:
        raw_sents = [ans_clean]

    verified_count = 0
    unsupported: List[str] = []
    evidence_map: List[Dict[str, Any]] = []
    for sent in raw_sents[:25]:
        s_toks = set(tokenize_vn(sent))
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


def evaluate_ragas_sample(
    rag_evaluator: Any,
    *,
    question: str,
    answer: str,
    contexts: List[str],
) -> Optional[Dict[str, Any]]:
    """Run RAGAS faithfulness/relevance evaluation via `DanhGiaRAG.cham_diem_mau` with safe error capture."""
    if not contexts or rag_evaluator is None:
        return None
    try:
        return rag_evaluator.cham_diem_mau(
            cau_hoi=question,
            tra_loi=answer,
            ngu_canh=contexts,
        )
    except Exception as exc:
        return {"error": str(exc)}


def append_extra_dpo_pairs(
    out_file: Any,
    extra_dpo_pairs: Optional[List[Dict[str, Any]]],
    *,
    mask_pii: bool = True,
) -> int:
    """Sanitize and append extra Chat Studio DPO preference pairs to `out_file`, returning count added."""
    import json
    from pathlib import Path

    if not extra_dpo_pairs:
        return 0
    sanitizer = None
    if mask_pii:
        try:
            from vietnamese_ai.security.data_sanitizer import DataSanitizer

            sanitizer = DataSanitizer()
        except Exception:
            sanitizer = None
    lines: List[str] = []
    added = 0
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
        added += 1
    if lines:
        target = Path(out_file)
        target.parent.mkdir(parents=True, exist_ok=True)
        with open(target, "a", encoding="utf-8") as f:
            for ln in lines:
                f.write(ln + "\n")
    return added
