"""Unit tests for the RAG core: retrieval ranking, prompt building, CSV parsing,
and query routing. These tests run without a database or an LLM.
"""

from dataclasses import asdict

from app.ingestion.spreadsheet_parser import parse_csv
from app.rag.chunker import chunk_segments
from app.rag.prompt import PROMPT_SEPARATOR, SYSTEM_PROMPT, build_prompt
from app.rag.query_router import classify
from app.rag.retriever import _rank
from app.services.chat_service import _low_confidence_retrieval, _retrieval_query


def _candidate(content, similarity, metadata=None, chunk_index=0):
    metadata = dict(metadata or {"document_id": "d1", "chunk_index": chunk_index})
    return {"content": content, "similarity": similarity, "metadata": metadata}


def test_rank_orders_by_similarity_with_lexical_nudge():
    semantic_best = _candidate("totally unrelated wording", 0.85, metadata={"document_id": "d1"})
    lexical_match = _candidate("Alice lives in Delhi", 0.60, metadata={"document_id": "d2"})

    ranked = _rank([lexical_match, semantic_best], "where does Alice live")

    assert ranked[0] is semantic_best
    assert ranked[1] is lexical_match
    assert semantic_best["_rank_score"] > lexical_match["_rank_score"]


def test_rank_breaks_near_ties_with_lexical_overlap():
    exact = _candidate("Alice Delhi", 0.70, metadata={"document_id": "d1"})
    vague = _candidate("something else entirely", 0.70, metadata={"document_id": "d2"})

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


def test_build_prompt_includes_previous_turns():
    history = [
        {"role": "user", "content": "Which table lists the customers?"},
        {"role": "assistant", "content": "The customers table."},
    ]
    prompt_text, _ = build_prompt("And the second row?", [], history=history)

    assert "Previous conversation" in prompt_text
    assert "User: Which table lists the customers?" in prompt_text
    assert "Assistant: The customers table." in prompt_text
    assert "Question: And the second row?" in prompt_text


def test_build_prompt_without_history_has_no_context_block():
    prompt_text, _ = build_prompt("What city is Alice in?", [])

    assert "Previous conversation" not in prompt_text


def test_retrieval_query_folds_in_the_previous_question():
    history = [
        {"role": "user", "content": "What is in the customers table?"},
        {"role": "assistant", "content": "Names and cities."},
    ]

    assert _retrieval_query("and the second row?", history) == (
        "What is in the customers table? and the second row?"
    )
    assert _retrieval_query("What is the total revenue for 2024?", history) == (
        "What is the total revenue for 2024?"
    )
    assert _retrieval_query("and the second row?", []) == "and the second row?"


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


def test_chunk_rows_use_document_row_numbers(tmp_path):
    path = tmp_path / "rows.csv"
    path.write_text("name;city\nAlice;Delhi\nBob;Paris\n", encoding="utf-8")
    segments = parse_csv(str(path), document_id="d1", source_file="rows.csv")

    chunks = chunk_segments([asdict(segments[0])])

    assert [
        (chunk["metadata"]["row_start"], chunk["metadata"]["row_end"])
        for chunk in chunks
    ] == [(2, 3)]


def test_chunk_rows_stay_absolute_across_windows(tmp_path):
    path = tmp_path / "many.csv"
    lines = ["name,city"] + [f"name{i},city{i}" for i in range(60)]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    segments = parse_csv(str(path), document_id="d1", source_file="many.csv")

    chunks = chunk_segments([asdict(segment) for segment in segments])
    assert [
        (chunk["metadata"]["row_start"], chunk["metadata"]["row_end"])
        for chunk in chunks
    ] == [(2, 51), (52, 61)]


def test_router_ignores_greeting_words_mid_sentence():
    assert classify("How many help desk tickets were filed?").intent == "document"
    assert classify("Where is the help page documented?").intent == "document"


def test_router_keeps_conversational_prefixes_and_out_of_scope_topics():
    assert classify("hi there").intent == "generic"
    assert classify("hello").intent == "generic"
    # The router only treats a message as out-of-scope when it is the entire
    # message and it matches a narrow out-of-scope phrase.  "What's the weather
    # in Paris?" is a real question that can be answered from the documents.
    assert classify("What's the weather in Paris?").intent == "document"


def test_router_narrows_out_of_scope_hints_to_phrases():
    # Whole-message, narrow weather phrases are out of scope.
    assert classify("weather today").intent == "unanswerable"
    assert classify("weather forecast").intent == "unanswerable"


def test_router_keeps_legitimate_questions_with_weather_words():
    # "In Paris" and "today" are not in the narrow hints, so this is a
    # document question that retrieval will answer from the files.
    assert classify("What's the weather in Paris?").intent == "document"


def test_low_confidence_retrieval_threshold():
    # All snippets below threshold -> low confidence (skip LLM).
    snippets = [
        {'content': 'unrelated text', 'similarity': 0.20, 'metadata': {}},
        {'content': 'another unrelated chunk', 'similarity': 0.25, 'metadata': {}},
    ]
    assert _low_confidence_retrieval(snippets) is True

    # One snippet above threshold (0.45) -> not low confidence.
    snippets = [
        {'content': 'relevant chunk', 'similarity': 0.50, 'metadata': {}},
        {'content': 'unrelated', 'similarity': 0.10, 'metadata': {}},
    ]
    assert _low_confidence_retrieval(snippets) is False

    # Empty snippets -> not low confidence (no retrieval at all).
    assert _low_confidence_retrieval([]) is False


def test_parse_csv_rejects_empty_file(tmp_path):
    path = tmp_path / "empty.csv"
    path.write_text("")

    try:
        parse_csv(str(path), document_id="d1", source_file="empty.csv")
    except ValueError as error:
        assert "no data" in str(error).lower()
    else:
        raise AssertionError("empty CSV should raise ValueError")
