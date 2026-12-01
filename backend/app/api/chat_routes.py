from uuid import UUID, uuid4

from flask import Blueprint, current_app, request

from ..config import Config
from ..services import session_store
from ..services.chat_service import ChatService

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

    session_store.create_session(session_id)

    try:
        result = _chat_service.answer(
            question=question,
            document_ids=document_ids,
            session_id=session_id,
        )
    except RuntimeError as exc:
        if 'not configured' in str(exc).lower():
            return {'error': 'Answer model is not configured'}, 503
        current_app.logger.warning('chat unavailable: %s', exc)
        return {'error': 'Answer model is temporarily unavailable'}, 503
    except Exception:
        current_app.logger.exception('chat request failed')
        return {'error': 'Chat request failed'}, 500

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
    if not session_store.is_valid_session_id(session_id):
        return {'error': 'Invalid session id'}, 400
    return {
        'session_id': session_id,
        'messages': session_store.history(session_id),
    }
