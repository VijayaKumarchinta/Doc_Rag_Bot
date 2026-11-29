import psycopg2
import psycopg2.extras
from uuid import UUID

from ..config import Config


def _connect():
    conn = psycopg2.connect(Config.DATABASE_URL)
    with conn.cursor() as cur:
        cur.execute('SET search_path TO rag, public')
    return conn


def is_valid_session_id(raw):
    if not raw:
        return False
    try:
        UUID(str(raw))
        return True
    except (TypeError, ValueError):
        return False


def history(session_id: str) -> list[dict]:
    """Return message history for a session as a list of dicts."""
    try:
        UUID(session_id)
    except (TypeError, ValueError):
        return []

    with _connect() as conn, conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
        cur.execute(
            'SELECT role, content, created_at FROM chat_messages '
            'WHERE session_id = %s ORDER BY created_at ASC',
            (session_id,),
        )
        return [
            {
                'role': row['role'],
                'content': row['content'],
                'created_at': row['created_at'].isoformat(),
            }
            for row in cur.fetchall()
        ]


def append_turn(session_id: str, question: str, answer: str) -> bool | None:
    """Persist a user/assistant turn pair to the database."""
    try:
        UUID(session_id)
    except (TypeError, ValueError):
        return None

    with _connect() as conn, conn.cursor() as cur:
        cur.execute(
            '''INSERT INTO chat_messages (session_id, role, content)
               VALUES (%s, %s, %s), (%s, %s, %s)''',
            (session_id, 'user', question,
             session_id, 'assistant', answer),
        )
        conn.commit()
    return True
