"""Shared PostgreSQL connection handling.

Using ``psycopg2.connect(...)`` as a context manager (``with conn:``) only
commits or rolls back the transaction; it does **not** close the socket. Every
call that did that left a server connection open until garbage collection, so a
few minutes of status polling or a long ingest could exhaust the server's
``max_connections`` (100 by default). The failure then showed up as random
"connection already closed" / "connection is lost" errors while the backend
still looked healthy.

``connection()`` keeps the old commit-on-success / rollback-on-error behaviour
and always closes the socket in ``finally``.
"""

from contextlib import contextmanager

import psycopg2
from pgvector.psycopg2 import register_vector

from .config import Config


@contextmanager
def connection(*, with_pgvector=False):
    """Yield a connection scoped to ``rag, public`` and close it on exit."""
    conn = psycopg2.connect(Config.DATABASE_URL, connect_timeout=10)
    try:
        with conn.cursor() as cur:
            cur.execute('SET search_path TO rag, public')
            cur.execute('SET statement_timeout TO 60000')
        if with_pgvector:
            register_vector(conn)
        yield conn
        conn.commit()
    except BaseException:
        conn.rollback()
        raise
    finally:
        conn.close()
