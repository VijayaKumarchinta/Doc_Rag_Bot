import psycopg2
from psycopg2 import pool
from pgvector.psycopg2 import register_vector

from contextlib import contextmanager
from .config import Config


_connection_pool = None


def _get_pool():
    """Lazy-initialize a connection pool for reusable DB connections."""
    global _connection_pool
    if _connection_pool is None:
        _connection_pool = pool.SimpleConnectionPool(
            1, 8, Config.DATABASE_URL, connect_timeout=10
        )
    return _connection_pool


@contextmanager
def connection(*, with_pgvector=False):
    """Yield a connection from the pool; return it when done."""
    conn = _get_pool().getconn()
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
        _get_pool().putconn(conn)
