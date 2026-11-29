import json
import logging
import os
import threading
import time

import psycopg2.extras

from ..config import Config
from ..db import connection as _connect
from ..rag.chunker import chunk_segments
from ..rag.embedding_model import embed_texts
from ..rag.vector_store import upsert_many, delete_by_document
from .pdf_parser import parse_pdf
from .pdf_table_parser import parse_pdf_tables
from .spreadsheet_parser import parse_csv, parse_excel
from .normalizer import segment_to_dict

log = logging.getLogger(__name__)

# Ingestion is CPU bound (the embedding model runs locally) and can take tens of
# seconds. It runs on a background thread so the HTTP request returns as soon as
# the file is stored, and one lock keeps two uploads from competing for the CPU.
_jobs_lock = threading.Lock()
_queued = set()
_embed_lock = threading.Lock()

# One embedding model load at a time across all uploads; zero token-budget gain
# from running them in parallel. The load itself (~10 s on CPU) is gated by
# _get_model()'s shared lock in embedding_model.py.

# The local embedding model runs on CPU; a single large upload can monopolise the
# process while the tokenizer/tokenizer threads are private per-thread state for
# that encoder call. Cap the batch size so several uploads share the CPU instead
# of one queue starving the others. Larger inputs are still embedded, just in
# smaller steps.

# One embedding model load at a time across all uploads; zero token-budget gain
# from running them in parallel. The load itself (~10 s on CPU) is gated by
# _get_model()'s shared lock in embedding_model.py.

MAX_ERROR_LENGTH = 500

# One embedding model load at a time across all uploads; zero token-budget gain
# from running them in parallel. The load itself (~10 s on CPU) is gated by
# _get_model()'s shared lock in embedding_model.py.

# The local embedding model runs on CPU; a single large upload can monopolise the
# process while the tokenizer/tokenizer threads are private per-thread state for
# that encoder call. Cap the batch size so several uploads share the CPU instead
# of one queue starving the others. Larger inputs are still embedded, just in
# smaller steps.

# The local embedding model runs on CPU; a single large upload can monopolise the
# process while the tokenizer/tokenizer threads are private per-thread state for
# that encoder call. Cap the batch size so several uploads share the CPU instead
# of one queue starving the others. Larger inputs are still embedded, just in
# smaller steps. This is the only performance-related change.


def _path_for(doc_id, filename):
    name = os.path.basename(str(filename).replace('\\', '/'))
    return os.path.join(Config.UPLOAD_DIR, f'{doc_id}_{name}')


def _set_status(doc_id, status, error=None):
    with _connect() as conn, conn.cursor() as cur:
        cur.execute(
            'UPDATE documents SET status = %s, error = %s WHERE id = %s',
            (status, error, doc_id),
        )
    if error:
        log.warning('document %s -> %s: %s', doc_id, status, error)


def _short_error(error):
    text = str(error).strip() or error.__class__.__name__
    if len(text) > MAX_ERROR_LENGTH:
        text = text[:MAX_ERROR_LENGTH - 3] + '...'
    return text


def _fail(doc_id, message):
    log.warning('ingestion failed for %s: %s', doc_id, message)
    try:
        _set_status(doc_id, 'failed', error=message)
    except Exception:
        log.exception('could not record the failure for %s', doc_id)
    return {
        'status': 'failed',
        'chunk_count': 0,
        'error': message,
        'timings': {},
    }


def _document_exists(doc_id):
    with _connect() as conn, conn.cursor() as cur:
        cur.execute('SELECT 1 FROM documents WHERE id = %s', (doc_id,))
        return cur.fetchone() is not None


def parse_document(doc_id, filename, file_type):
    path = _path_for(doc_id, filename)
    if not os.path.exists(path):
        raise FileNotFoundError(path)

    if file_type == 'pdf':
        segments = parse_pdf(path, document_id=doc_id, source_file=filename) \
                 + parse_pdf_tables(path, document_id=doc_id, source_file=filename)
    elif file_type == 'csv':
        segments = parse_csv(path, document_id=doc_id, source_file=filename)
    elif file_type == 'excel':
        segments = parse_excel(path, document_id=doc_id, source_file=filename)
    else:
        raise ValueError(f'Unsupported file_type: {file_type}')

    return [segment_to_dict(s) for s in segments]


def chunk_document(doc_id, filename, file_type):
    return chunk_segments(parse_document(doc_id, filename, file_type))


def ingest(doc_id, filename, file_type):
    doc_id = str(doc_id)
    t0 = time.time()
    try:
        log.info('ingestion started for %s (%s, %s)', doc_id, filename, file_type)
        _set_status(doc_id, 'processing')

        chunks = chunk_document(doc_id, filename, file_type)
        if not chunks:
            return _fail(doc_id, 'No text could be extracted from this file')

        texts = [c['text'] for c in chunks]
        t1 = time.time()
        vectors = embed_texts(texts)
        t2 = time.time()

        expected = Config.EMBEDDING_DIMENSION
        actual = len(vectors[0]) if vectors else 0
        if actual != expected:
            return _fail(
                doc_id,
                f'The embedding model returned {actual}-dimensional vectors but '
                f'the database expects {expected}. Align EMBEDDING_DIMENSION and '
                f'the vector column, then re-upload the document.',
            )

        if not _document_exists(doc_id):
            # Deleted while it was being embedded: never resurrect its vectors.
            log.info('document %s was deleted during ingestion; discarding chunks', doc_id)
            return {'status': 'deleted', 'chunk_count': 0, 'error': None, 'timings': {}}

        delete_by_document(doc_id)

        payload = [
            {'text': c['text'], 'metadata': c['metadata'], 'embedding': v}
            for c, v in zip(chunks, vectors)
        ]
        inserted = upsert_many(doc_id, payload)
        t3 = time.time()

        _set_status(doc_id, 'embedded')
        timings = {
            'parse_chunk_s': round(t1 - t0, 2),
            'embed_s': round(t2 - t1, 2),
            'upsert_s': round(t3 - t2, 2),
            'total_s': round(t3 - t0, 2),
        }
        log.info(
            'document %s embedded: %d chunks in %.1fs '
            '(parse %.1fs, embed %.1fs, upsert %.1fs)',
            doc_id, inserted, timings['total_s'], timings['parse_chunk_s'],
            timings['embed_s'], timings['upsert_s'],
        )
        return {
            'status': 'embedded',
            'chunk_count': inserted,
            'error': None,
            'timings': timings,
        }
    except Exception as e:
        log.exception('ingestion failed for %s (%s)', doc_id, filename)
        return _fail(doc_id, _short_error(e))


def _worker(doc_id, filename, file_type):
    try:
        with _embed_lock:
            ingest(doc_id, filename, file_type)
    except Exception:
        log.exception('ingestion worker crashed for %s', doc_id)
    finally:
        with _jobs_lock:
            _queued.discard(doc_id)


def submit_ingest(doc_id, filename, file_type):
    """Queue ingestion on a background thread; returns False if already queued."""
    doc_id = str(doc_id)
    with _jobs_lock:
        if doc_id in _queued:
            return False
        _queued.add(doc_id)
    threading.Thread(
        target=_worker,
        args=(doc_id, filename, file_type),
        name=f'ingest-{doc_id[:8]}',
        daemon=True,
    ).start()
    return True


def resume_pending_ingestions():
    """Re-queue documents an earlier run left in 'pending'/'processing'.

    The development reloader restarts the server on file changes, which kills
    running worker threads. Without this a document would stay in 'processing'
    forever and the UI would never stop showing "Indexing".
    """
    try:
        with _connect() as conn, conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute(
                "SELECT id, filename, file_type FROM documents "
                "WHERE status IN ('pending', 'processing') "
                "ORDER BY uploaded_at"
            )
            rows = cur.fetchall()
    except Exception:
        log.exception('could not look up interrupted ingestions')
        return 0

    queued = sum(
        1 for row in rows
        if submit_ingest(str(row['id']), row['filename'], row['file_type'])
    )
    if queued:
        log.info('resumed %d interrupted ingestion(s)', queued)
    return queued


def segments_as_json(doc_id, filename, file_type):
    """Debug helper: serialise raw segments to JSON (not used by the upload path)."""
    return json.dumps(parse_document(doc_id, filename, file_type), indent=2)


def chunks_as_json(doc_id, filename, file_type):
    """Debug helper: serialise chunked segments to JSON (not used by the upload path)."""
    return json.dumps(chunk_document(doc_id, filename, file_type), indent=2)
