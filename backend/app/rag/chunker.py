from typing import Optional

from llama_index.core.node_parser import SentenceSplitter

from ..config import Config


def _build_splitter():
    return SentenceSplitter(
        chunk_size=Config.CHUNK_SIZE,
        chunk_overlap=Config.CHUNK_OVERLAP,
    )


def _chunk_table(text: str, first_row: int = 1) -> list[tuple[str, Optional[int], int]]:
    """Split TSV text into header-preserving, row-boundary groups.

    ``first_row`` is the document row number of the first data row, so the
    returned ``row_start`` values stay absolute even when the segment is one
    window of a larger sheet. Returns ``(chunk_text, row_start, row_count)``
    tuples. Chunks never overlap and no row is dropped or duplicated.

    The row cap comes from ``Config.TABLE_CHUNK_ROWS`` (default 50) so the
    chunker and the spreadsheet parser stay in sync.
    """
    lines = [line for line in text.splitlines() if line.strip()]
    if len(lines) <= 1:
        return [(lines[0], None, 0)] if lines else []

    header, rows = lines[0], lines[1:]
    budget = max(Config.CHUNK_SIZE * 4, len(header) + 1)
    max_rows = max(1, Config.TABLE_CHUNK_ROWS)

    chunks: list[tuple[str, Optional[int], int]] = []
    current: list[str] = []
    current_size = 0
    chunk_start: Optional[int] = first_row

    for row_index, row in enumerate(rows, start=1):
        row_len = len(row) + 1
        over_rows = len(current) >= max_rows
        over_bytes = (current_size + row_len) > budget
        if current and (over_rows or over_bytes):
            chunks.append(('\n'.join([header, *current]), chunk_start, len(current)))
            current = [row]
            current_size = row_len
            chunk_start = first_row + row_index - 1
        else:
            current.append(row)
            current_size += row_len

    if current:
        chunks.append(('\n'.join([header, *current]), chunk_start, len(current)))
    return chunks


def _chunk_prose(splitter: SentenceSplitter, text: str) -> list[str]:
    return [part.strip() for part in splitter.split_text(text) if part.strip()]


def _peek(segment) -> tuple[str, dict]:
    """Read ``text`` and ``metadata`` from a Segment dataclass or a plain dict."""
    if isinstance(segment, dict):
        return (segment.get('text') or '').strip(), dict(segment.get('metadata') or {})
    return (segment.text or '').strip(), dict(segment.metadata or {})


def chunk_segments(segments) -> list[dict]:
    """Chunk a list of Segment dataclasses (or plain dicts) into smaller pieces."""
    splitter = _build_splitter()
    out: list[dict] = []
    for segment in segments:
        text, metadata = _peek(segment)
        if not text:
            continue

        if metadata.get('headers'):
            parts = _chunk_table(text, first_row=metadata.get('row_start') or 1)
        else:
            parts = [(part, None, 0) for part in _chunk_prose(splitter, text)]

        for part_index, (part, chunk_row_start, row_count) in enumerate(parts):
            if not part.strip():
                continue
            chunk_metadata = dict(metadata)
            chunk_metadata['chunk_part'] = part_index
            chunk_metadata['chunk_index'] = len(out)
            if row_count and chunk_metadata.get('row_start') is not None and chunk_row_start is not None:
                chunk_metadata['row_start'] = chunk_row_start
                chunk_metadata['row_end'] = chunk_row_start + row_count - 1
            out.append({'text': part, 'metadata': chunk_metadata})
    return out