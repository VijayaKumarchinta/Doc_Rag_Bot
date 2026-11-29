from llama_index.core.node_parser import SentenceSplitter

from ..config import Config

# Tabular segments are TSV: the first line is the header row, the rest are data
# rows. SentenceSplitter treats them as prose, so a table longer than one chunk
# produced later chunks full of values with no column names -- useless for
# numeric questions. Tables are therefore split on row boundaries and every
# chunk repeats the header, so each chunk stays self-contained.
_ROWS_PER_CHUNK = 40


def _build_splitter():
    return SentenceSplitter(
        chunk_size=Config.CHUNK_SIZE,
        chunk_overlap=Config.CHUNK_OVERLAP,
    )


def _chunk_table(text):
    """Split TSV text into header-preserving, row-boundary groups.

    Returns a list of ``(chunk_text, row_start, row_count)`` tuples, where
    ``row_start`` is the document row number of the first data row in the
    chunk. Chunks never overlap and no row is dropped or duplicated.
    """
    lines = [line for line in text.splitlines() if line.strip()]
    if len(lines) <= 1:
        return [(lines[0], None, 0)] if lines else []

    header, rows = lines[0], lines[1:]
    # ~4 characters per token is a safe approximation for this budget.
    budget = max(Config.CHUNK_SIZE * 4, len(header) + 1)

    chunks = []
    current = []
    current_size = 0
    chunk_start = 1  # first data row of the current chunk
    for row_index, row in enumerate(rows, start=1):
        row_len = len(row) + 1
        if current and (len(current) >= _ROWS_PER_CHUNK or current_size + row_len > budget):
            chunks.append(('\n'.join([header, *current]), chunk_start, len(current)))
            # Roll to the next chunk: the next row starts the new chunk.
            current = [row]
            current_size = row_len
            chunk_start = row_index + 1
        else:
            current.append(row)
            current_size += row_len
    if current:
        chunks.append(('\n'.join([header, *current]), chunk_start, len(current)))
    return chunks


def _chunk_prose(splitter, text):
    return [part.strip() for part in splitter.split_text(text) if part.strip()]


def _as_text(segment):
    """Segment parsers now return ``Segment`` dataclasses; callers may still
    pass plain dicts. Peek at the object and read the common fields, whatever
    the contract."""
    if isinstance(segment, dict):
        return (segment.get('text') or '').strip(), dict(segment.get('metadata') or {})
    return (segment.text or '').strip(), dict(segment.metadata or {})


def chunk_segments(segments):
    splitter = _build_splitter()
    out = []
    for segment in segments:
        text, metadata = _as_text(segment)
        if not text:
            continue

        chunk_metadata = dict(metadata)
        if metadata.get('headers'):
            parts = _chunk_table(text)
        else:
            parts = [(part, None, None) for part in _chunk_prose(splitter, text)]

        for part_index, (part, chunk_row_start, row_count) in enumerate(parts):
            if not part.strip():
                continue
            # Every chunk gets its own metadata dict. ``chunk_metadata`` is
            # reused across the parts loop, so copy it here: the header/row
            # fields come from the source segment, while the table-specific
            # fields are set per chunk.
            chunk_metadata = dict(metadata)
            chunk_metadata['chunk_part'] = part_index
            # Document-wide, unique index. Page- or table-local numbers collide
            # (a PDF page's text and its table both started at 0), which made
            # citation de-duplication drop distinct chunks.
            chunk_metadata['chunk_index'] = len(out)
            # A split table chunk only holds part of its source window; cite the
            # rows it actually contains, not the whole window.
            if row_count and chunk_metadata.get('row_start') is not None:
                chunk_metadata['row_start'] = chunk_row_start
                chunk_metadata['row_end'] = chunk_row_start + row_count - 1
            out.append({'text': part, 'metadata': chunk_metadata})
    return out
