from uuid import UUID, uuid4
from flask import Blueprint, current_app, request
from ..config import Config
from ..services import session_store
from ..services.chat_service import ChatService
from ..services.session_store import create_session

chat_bp = Blueprint('chat', __name__, url_prefix='/api')
_chat_service = ChatService(top_k=Config.TOP_K)

@chat_bp.post('/chat')
def ask():
    body = request.get_json(silent=True) or {}
    question = (body.get('question') or '').strip()
    if not question:
        return {'error': 'Missing or empty "question"'}, 400
    raw_session_id = body.get('session_id')
    if session_store.is_valid_session_id(raw_session_id):
        session_id = str(UUID(str(raw_session_id)))
    else:
        session_id = str(uuid4())

    document_ids = body.get('document_ids')
    if document_ids is not None:
        document_ids = list(document_ids)

    # Every chat request needs a session row in chat_sessions: chat_messages
    # has a FK to chat_sessions, so without this the turn insert fails with a
    # ForeignKeyViolation and the answer is discarded (HTTP 500), which is why
    # the conversation appears to vanish.
    create_session(session_id)

    try:
        result = _chat_service.answer(
            question=question,
            document_ids=document_ids,
            session_id=session_id,
        )
    except RuntimeError as exc:
        # Distinguish the two cases cleanly: the Ollama path raises RuntimeError
        # for a missing model rather than a Google API key, so the handler is
        # provider-agnostic here.
        if 'answer model is not configured' in str(exc).lower():
            return {'error': 'Answer model is not configured'}, 503
        return {'error': 'Answer model is temporarily unavailable', 'detail': str(exc)}, 503
    except Exception as exc:
        # Keep error responses stable and user-safe; do not leak internals.
        return {'error': 'Chat request failed', 'detail': str(exc)}, 500

    # Only persist successful turns, so a failed request cannot leave a
    # dangling user message with no answer behind it. A database problem must
    # not discard an answer the user already paid for, so log it and continue.
    try:
        session_store.append_turn(session_id, question, result['answer'])
    except Exception:
        current_app.logger.exception(
            'Failed to persist chat turn for session %s', session_id
        )
    result['session_id'] = session_id

    return result


@chat_bp.get('/sessions/<session_id>/messages')
def messages(session_id):
    return {
        'session_id': session_id,
        'messages': session_store.history(session_id),
    }
