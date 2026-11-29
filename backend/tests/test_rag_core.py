"""Regression tests for the retrieval, prompt and CSV-parsing fixes.

These run without a database or an LLM: they cover the pure functions that were
broken (missing re-ranker helpers, unused system prompt, strict CSV decoding).
"""

import pandas as pd

from app.ingestion.spreadsheet_parser import parse_csv
from app.rag.prompt import PROMPT_SEPARATOR, SYSTEM_PROMPT, build_prompt
from app.rag.retriever import _rank


def _candidate(content, similarity, metadata=None, chunk_index=0):
    metadata = dict(metadata or {"document_id": "d1", "chunk_index": chunk_index})
    return {"content": content, "similarity": similarity, "metadata": metadata}


def test_rank_orders_by_similarity_with_lexical_nudge():
    semantic_best = _candidate("totally unrelated wording", 0.85)
    lexical_match = _candidate("Alice lives in Delhi", 0.60)

    ranked = _rank([lexical_match, semantic_best], "where does Alice live")

    # Keyword overlap is a nudge: it must not beat a clearly better semantic hit.
    assert ranked[0] is semantic_best
    assert ranked[1] is lexical_match
    assert semantic_best["_rank_score"] > lexical_match["_rank_score"]


def test_rank_breaks_near_ties_with_lexical_overlap():
    exact = _candidate("Alice Delhi", 0.70)
    vague = _candidate("something else entirely", 0.70)

    ranked = _rank([vague, exact], "Alice Delhi")

    assert ranked[0] is exact


def test_rank_handles_empty_and_missing_scores():
    assert _rank([], "anything") == []
    candidate = {"content": "unrelated", "metadata": {}}
    ranked = _rank([candidate], "text")
    assert ranked[0]["_rank_score"] == 0.0


def test_build_prompt_carries_system_prompt_and_sources():
    contexts = [
        {
            "content": "id name city\n1 Alice Delhi",
            "metadata": {
                "document_id": "d1",
                "source_file": "customers.csv",
                "file_type": "csv",
                "row_start": 2,
                "row_end": 3,
                "chunk_index": 0,
            },
        }
    ]
    prompt_text, summary = build_prompt("What city is Alice in?", contexts)

    system, separator, user = prompt_text.partition(PROMPT_SEPARATOR)
    assert separator, "prompt must contain the system/user separator"
    assert system == SYSTEM_PROMPT
    assert "Question: What city is Alice in?" in user
    assert "id name city" in user
    assert "customers.csv" in user
    assert "rows 2-3" in user
    assert summary == {"excerpt_count": 1, "citation_count": 0}


def test_build_prompt_without_context_tells_model_not_to_guess():
    prompt_text, summary = build_prompt("Anything?", [])

    assert "not found in the uploaded files" in prompt_text
    assert summary["excerpt_count"] == 0


def test_parse_csv_handles_semicolon_and_cp1252(tmp_path):
    path = tmp_path / "export.csv"
    path.write_bytes("name;city\nJosé;Málaga\nAna;Lisboa\n".encode("cp1252"))

    segments = parse_csv(str(path), document_id="d1", source_file="export.csv")

    assert len(segments) == 1
    text = segments[0].text
    assert "name\tcity" in text
    assert "José\tMálaga" in text
    assert segments[0].metadata["row_start"] == 2
    assert segments[0].metadata["headers"] == ["name", "city"]


def test_parse_csv_rejects_empty_file(tmp_path):
    path = tmp_path / "empty.csv"
    path.write_text("")

    try:
        parse_csv(str(path), document_id="d1", source_file="empty.csv")
    except ValueError as error:
        assert "no data" in str(error).lower()
    else:  # pragma: no cover - explicit failure
        raise AssertionError("empty CSV should raise ValueError")
