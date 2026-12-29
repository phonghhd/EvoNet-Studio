"""GraphRAG / NetworkX knowledge graph extraction, provenance pruning, persistence & query helpers."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Dict, List, Tuple


def load_graph_provenance(provenance_file: Path) -> Dict[str, Dict[str, Any]]:
    """Load document-to-graph edge/node provenance mapping from disk."""
    if not provenance_file.exists():
        return {}
    try:
        data = json.loads(provenance_file.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def save_graph_provenance(provenance_file: Path, prov: Dict[str, Dict[str, Any]]) -> None:
    """Atomically persist document-to-graph provenance JSON to disk."""
    provenance_file.parent.mkdir(parents=True, exist_ok=True)
    tmp = provenance_file.with_suffix(".tmp")
    tmp.write_text(json.dumps(prov, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, provenance_file)


def prune_doc_from_graph(
    graph_store: Any,
    provenance_file: Path,
    clean_id: str,
) -> int:
    """Remove GraphRAG edges & orphaned nodes uniquely sourced from `clean_id` while preserving shared triples."""
    g = graph_store.graph
    prov = load_graph_provenance(provenance_file)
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
        save_graph_provenance(provenance_file, prov)
    except Exception:
        pass
    try:
        graph_store.luu_do_thi()
    except Exception:
        pass
    return removed_edges


def index_document_graph(
    graph_extractor: Any,
    graph_store: Any,
    provenance_file: Path,
    doc_id: str,
    clean_text: str,
) -> int:
    """Extract knowledge triples from `clean_text`, persist them with document provenance, and return triple count."""
    triples = graph_extractor.trich_xuat(clean_text)
    added_edges: List[List[str]] = []
    added_nodes: set[str] = set()
    if triples:
        graph_store.them_nhieu(triples)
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
            graph_store.them_bo_ba(doc_id, "đề cập", term)
            u = str(doc_id).lower().strip()
            v = str(term).lower().strip()
            if u and v:
                added_edges.append([u, v, "đề cập"])
                added_nodes.add(u)
                added_nodes.add(v)
    try:
        prov = load_graph_provenance(provenance_file)
        prov[doc_id] = {"edges": added_edges, "nodes": sorted(added_nodes)}
        save_graph_provenance(provenance_file, prov)
    except Exception:
        pass
    try:
        graph_store.luu_do_thi()
    except Exception:
        pass
    return len(triples)


def retrieve_graph_context(
    graph_store: Any,
    question: str,
    max_triples: int = 12,
) -> List[Dict[str, str]]:
    """Retrieve relevant Knowledge Graph neighborhood triples matching entities in `question`."""
    q_low = (question or "").strip().lower()
    if not q_low or graph_store.graph.number_of_nodes() == 0:
        return []
    matched_nodes: List[str] = []
    tokens = {w.strip(".,:;!?()[]{}\"'") for w in q_low.split() if len(w.strip(".,:;!?()[]{}\"'")) >= 3}
    for node in graph_store.graph.nodes():
        node_key = str(node)
        n_str = node_key.lower().strip()
        if len(n_str) >= 3 and (n_str in q_low or n_str in tokens):
            matched_nodes.append(node_key)
        if len(matched_nodes) >= 6:
            break
    seen: set[Tuple[str, str, str]] = set()
    triples_out: List[Dict[str, str]] = []
    for ent in matched_nodes:
        for u, rel, v in graph_store.lay_vung_lan_can(ent, do_sau=1):
            key = (str(u), str(rel), str(v))
            if key in seen:
                continue
            seen.add(key)
            triples_out.append({"subject": str(u), "relation": str(rel), "object": str(v)})
            if len(triples_out) >= max_triples:
                return triples_out
    return triples_out


def get_knowledge_graph(graph_store: Any, limit: int = 60) -> Dict[str, Any]:
    """Export a bounded JSON node/edge snapshot of the NetworkX Knowledge Graph."""
    g = graph_store.graph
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
