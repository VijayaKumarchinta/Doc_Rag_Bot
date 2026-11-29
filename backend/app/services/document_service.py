import os
import uuid

import psycopg2.extras

from ..config import Config
from ..db import connection as _connect
from ..utils.file_validation import validate_upload
from ..utils.file_hash import sha256_of_stream

ALLOWED_EXTENSIONS = {'.pdf', '.xlsx', '.xls', '.csv'}

_DOCUMENT_COLUMNS = 'id, filename, file_hash, file_type, status, error, uploaded_at'


def _safe_filename(filename):
    """Keep only the file name: a client-supplied path must never be joined."""
    name = os.path.basename(str(filename or '').replace('\\', '/'))
    name = name.replace('\x00', '').strip()
    return name or 'document'


def _queue_ingest(doc_id, filename, file_type):
    """Start ingestion in the background; imported lazily to keep startup fast."""
    from ..ingestion.ingestion_service import submit_ingest
    return submit_ingest(doc_id, filename, file_type)


def _row_to_dict(row):
    return {
        'id': str(row['id']),
        'filename': row['filename'],
        'file_hash': row['file_hash'],
        'file_type': row['file_type'],
        'status': row['status'],
        'error': row['error'],
        'uploaded_at': row['uploaded_at'].isoformat(),
    }


def list_documents():
    with _connect() as conn, conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
        cur.execute(
            f'SELECT {_DOCUMENT_COLUMNS} FROM documents ORDER BY uploaded_at DESC'
        )
        return [_row_to_dict(r) for r in cur.fetchall()]


def get_document(doc_id):
    try:
        uuid.UUID(doc_id)
    except (ValueError, TypeError):
        return None
    with _connect() as conn, conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
        cur.execute(
            f'SELECT {_DOCUMENT_COLUMNS} FROM documents WHERE id = %s',
            (doc_id,),
        )
        row = cur.fetchone()
        return _row_to_dict(row) if row else None


def delete_document(doc_id):
    doc = get_document(doc_id)
    if not doc:
        return False
    from ..rag.vector_store import delete_by_document
    delete_by_document(doc_id)
    disk_path = os.path.join(Config.UPLOAD_DIR, f"{doc_id}_{doc['filename']}")
    with _connect() as conn, conn.cursor() as cur:
        cur.execute('DELETE FROM documents WHERE id = %s', (doc_id,))
    if os.path.exists(disk_path):
        try:
            os.remove(disk_path)
        except OSError:
            pass
    return True


def upload_document(file_storage, filename, mimetype):
    filename = _safe_filename(filename)
    file_storage.stream.seek(0, os.SEEK_END)
    size = file_storage.stream.tell()
    file_storage.stream.seek(0)

    # mimetype is the authoritative signal for the allow-list; extension is
    # kept only for file_type mapping and storage naming.
    ext = validate_upload(
        filename=filename,
        content_length=size,
        mimetype=mimetype,
        max_bytes=Config.MAX_CONTENT_LENGTH,
    )
    file_type = {
        '.pdf': 'pdf',
        '.xlsx': 'excel',
        '.xls': 'excel',
        '.csv': 'csv',
    }[ext]
    file_hash = sha256_of_stream(file_storage)

    with _connect() as conn, conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
        cur.execute(
            f'SELECT {_DOCUMENT_COLUMNS} FROM documents WHERE file_hash = %s',
            (file_hash,),
        )
        existing = cur.fetchone()

    if existing:
        doc = _row_to_dict(existing)
        # Re-run ingestion for documents left unembedded by an interrupted
        # upload (status 'pending'/'processing'/'failed'); otherwise the
        # duplicate short-circuit would keep them without vectors forever.
        if doc['status'] != 'embedded':
            _queue_ingest(doc['id'], doc['filename'], doc['file_type'])
            doc['status'] = 'processing'
            doc['error'] = None
        return {'duplicate': True, 'document': doc}

    os.makedirs(Config.UPLOAD_DIR, exist_ok=True)
    doc_id = str(uuid.uuid4())
    disk_path = os.path.join(Config.UPLOAD_DIR, f'{doc_id}_{filename}')
    file_storage.save(disk_path)

    try:
        with _connect() as conn, conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute(
                'INSERT INTO documents (id, filename, file_hash, file_type, status) '
                'VALUES (%s, %s, %s, %s, %s) '
                f'RETURNING {_DOCUMENT_COLUMNS}',
                (doc_id, filename, file_hash, file_type, 'processing'),
            )
            row = cur.fetchone()
    except Exception:
        # An orphan file would keep the hash occupied and hide the real error.
        try:
            os.remove(disk_path)
        except OSError:
            pass
        raise

    _queue_ingest(doc_id, filename, file_type)
    return {'duplicate': False, 'document': _row_to_dict(row)}
