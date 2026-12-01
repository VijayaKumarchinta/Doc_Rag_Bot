import json
import logging
from typing import Any

import psycopg2.extras
from pgvector import Vector

from ..config import Config
from ..db import connection

log = logging.getLogger(__name__)


def _connect():
    return connection(with_pgvector=True)


def delete_by_document(document_id):
    with _connect() as conn, conn.cursor() as cur:
        cur.execute(
            'DELETE FROM vector_records WHERE document_id = %s',
            (document_id,),
        )
        return cur.rowcount


def upsert_many(document_id, chunks_with_vectors):
    if not chunks_with_vectors:
        return 0
    rows = [
        (
            document_id,
            c['text'],
            c['embedding'],
            json.dumps(c['metadata']),
        )
        for c in chunks_with_vectors
    ]
    with _connect() as conn, conn.cursor() as cur:
        with conn:
            psycopg2.extras.execute_values(
                cur,
                'INSERT INTO vector_records (document_id, content, embedding, metadata) '
                'VALUES %s',
                rows,
                page_size=max(100, len(rows)),
            )
    return len(rows)


def search_exact(literals, document_ids=None, limit=3):
    """Return excerpts whose content contains any of the given literals.

    Used for exact lookups of times, IDs and short numbers that embedding
    similarity can't distinguish (e.g. 12:30:03 vs 12:30:13).

    Where the same chunk matches multiple literals, it is returned only once.
    """
    if not literals:
        return []

    sql = [
        'SELECT content, metadata, 1.0 AS similarity',
        'FROM vector_records',
        'WHERE content LIKE ANY(%s)',
    ]
    params: list[Any] = [[f'%{x}%' for x in literals]]

    if document_ids:
        sql.append('AND document_id = ANY(%s::uuid[])')
        params.append(list(document_ids))

    sql.append('LIMIT %s')
    params.append(limit)

    with _connect() as conn, conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
        cur.execute(' '.join(sql), params)
        return _dedupe(cur.fetchall())


def _dedupe(rows):
    best = {}
    for row in rows:
        md = row['metadata'] or {}
        key = (str(md.get('document_id')), int(md.get('chunk_index', -1)))
        sim = float(row['similarity'])
        prev = best.get(key)
        if prev is None or sim > prev[0]:
            best[key] = (sim, row)

    out = [
        {
            'content': row['content'],
            'metadata': row['metadata'],
            'similarity': sim,
        }
        for sim, row in best.values()
    ]
    out.sort(key=lambda r: r['similarity'], reverse=True)
    return out


def search(query_vector, top_k=None, document_ids=None):
    if top_k is None:
        top_k = Config.TOP_K

    qv = Vector(query_vector)
    sql = [
        'SELECT content, metadata, 1 - (embedding <=> %s) AS similarity',
        'FROM vector_records',
    ]
    params: list[Any] = [qv]

    if document_ids:
        sql.append('WHERE document_id = ANY(%s::uuid[])')
        params.append(list(document_ids))

    sql.append('ORDER BY embedding <=> %s')
    params.append(qv)
    sql.append('LIMIT %s')
    params.append(top_k)

    with _connect() as conn, conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
        cur.execute(' '.join(sql), params)
        return [
            {
                'content': r['content'],
                'metadata': r['metadata'],
                'similarity': float(r['similarity']),
            }
            for r in cur.fetchall()
        ]