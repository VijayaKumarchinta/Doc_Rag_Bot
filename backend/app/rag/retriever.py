import re

from ..config import Config
from .embedding_model import embed_queries
from .vector_store import search, search_exact

_WORD = re.compile(r"[a-z0-9]+")

# Largest boost a chunk can earn when it contains every meaningful question word.
_LEXICAL_BOOST = 0.10

_STOPWORDS = frozenset(
    """
    the and for are was were with that this these those from have has had not
    but you your what which who whom whose when where why how can could would
    should will shall does did doing done any all some into onto over under
    about than then there their they them its our out per via also tell give
    show list find get
    """.split()
)


def retrieve(question, document_ids=None, *, top_k=None):
    """Return the most relevant stored excerpts for ``question``.

    Uses hybrid search (exact + vector) and then applies a lightweight
    re-ranking strategy to ensure diversity and relevance.

    Exact matches for times, IDs and short numbers are pulled in first so that
    lookups such as ``12:30:03`` or ``191.63`` are not lost to embedding.

    Args:
        question: user question text.
        document_ids: optional list of document ids to restrict retrieval to.
        top_k: override ``Config.TOP_K`` when provided.

    Returns:
        List of dicts with ``content``, ``metadata``, ``similarity`` exactly as
        ``vector_store.search`` returns them, ordered most relevant first and
        deduplicated by (document_id, chunk_index).
    """
    if not question or not question.strip():
        return []

    limit = top_k or Config.TOP_K
    fetch_limit = limit * 3
    ids = list(document_ids) if document_ids else None

    # Exact matches for times, IDs and short numbers: pull these in first.
    literals = re.findall(r'\d{1,2}:\d{2}:\d{2}|\d{1,2}\.\d{1,2}', question)
    exact_hits = search_exact(literals, document_ids=ids, limit=fetch_limit)

    query_vector = embed_queries([question])[0]
    vector_hits = search(query_vector, top_k=fetch_limit, document_ids=ids)

    merged = _merge_and_dedup(exact_hits, vector_hits)
    return _rank(merged, question)[:limit]


def _merge_and_dedup(exact_hits, vector_hits):
    """Merge exact and vector hits, keeping the highest similarity score."""
    seen = {}
    for hit in exact_hits:
        key = (hit['metadata'].get('document_id'), hit['metadata'].get('chunk_index'))
        if key not in seen:
            seen[key] = hit

    for hit in vector_hits:
        key = (hit['metadata'].get('document_id'), hit['metadata'].get('chunk_index'))
        if key not in seen:
            seen[key] = hit
        else:
            if hit.get('similarity', 0) > seen[key].get('similarity', 0):
                seen[key] = hit

    return list(seen.values())


def _rank(candidates, question):
    """Order excerpts by embedding similarity, nudged by literal word overlap.

    Only whole words count (so "art" does not match "part"), common filler words
    are ignored, and the boost is the share of question terms found, capped at
    ``_LEXICAL_BOOST``. That keeps exact matches such as names, IDs and numbers
    useful without letting long chunks win just for containing "the".
    """
    if not candidates:
        return []

    question_terms = _terms(question)
    ranked = []
    seen = set()
    for candidate in candidates:
        doc_id = candidate.get("metadata", {}).get("document_id")
        chunk_index = candidate.get("metadata", {}).get("chunk_index")
        key = (doc_id, chunk_index)
        if key in seen:
            continue
        similarity = float(candidate.get("similarity") or 0.0)
        boost = 0.0
        if question_terms:
            chunk_words = set(_WORD.findall((candidate.get("content") or "").lower()))
            boost = _LEXICAL_BOOST * len(question_terms & chunk_words) / len(question_terms)
        candidate["_rank_score"] = similarity + boost
        ranked.append(candidate)
        seen.add(key)

    ranked.sort(key=lambda c: c["_rank_score"], reverse=True)
    return ranked

def _terms(text):
    return {w for w in _WORD.findall(text.lower()) if len(w) > 2 and w not in _STOPWORDS}
