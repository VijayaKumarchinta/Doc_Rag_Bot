import psycopg2.extras
from uuid import UUID

from ..db import connection as _connect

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
            'WHERE session_id = %s ORDER BY created_at ASC, role DESC',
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


def recent_turns(session_id: str, limit: int = 6) -> list[dict]:
    """Return the last ``limit`` messages of a session, oldest first."""
    try:
        UUID(session_id)
    except (TypeError, ValueError):
        return []

    with _connect() as conn, conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
        cur.execute(
            'SELECT role, content FROM chat_messages WHERE session_id = %s '
            'ORDER BY created_at DESC, role ASC LIMIT %s',
            (session_id, limit),
        )
        rows = cur.fetchall()
    return [{'role': row['role'], 'content': row['content']} for row in reversed(rows)]

def append_turn(session_id: str, question: str, answer: str) -> bool | None:
    try:
        UUID(session_id)
    except (TypeError, ValueError):
        return None

    with _connect() as conn, conn.cursor() as cur:
        cur.execute(
            '''INSERT INTO chat_messages (session_id, role, content, created_at)
               VALUES (%s, %s, %s, clock_timestamp()),
                      (%s, %s, %s, clock_timestamp())''',
            (session_id, 'user', question,
             session_id, 'assistant', answer),
        )
    return True

def create_session(session_id: str) -> bool:
    """Ensure a chat session row exists, creating it if needed.

    ``chat_messages.session_id`` has a foreign key to ``chat_sessions.id``, so a
    turn cannot be persisted unless the session exists first. Creating it on the
    read path keeps the session alive across refreshes and prevents the 500
    that silently dropped a user's answer.
    """
    try:
        UUID(session_id)
    except (TypeError, ValueError):
        return False

    with _connect() as conn, conn.cursor() as cur:
        cur.execute(
            'INSERT INTO chat_sessions (id) VALUES (%s) ON CONFLICT (id) DO NOTHING',
            (session_id,),
        )
        return cur.rowcount > 0
