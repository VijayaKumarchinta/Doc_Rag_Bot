import psycopg2
from pgvector.psycopg2 import register_vector

from contextlib import contextmanager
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
