import logging
import re

from ..rag.answer_service import generate_answer
from ..rag.prompt import build_prompt
from ..rag.query_router import classify
from ..rag.retriever import retrieve
from ..utils.citation_builder import build_citations
from .session_store import recent_turns

log = logging.getLogger(__name__)

_WORD = re.compile(r"[a-z0-9']+")

_HISTORY_MESSAGES = 6

_FOLLOW_UP_STARTS = (
    'and',
    'also',
    'then',
    'what about',
    'how about',
    'and what',
    'the same',
    'those',
    'these',
)
_FOLLOW_UP_MAX_WORDS = 3

_GREETINGS = {'hello', 'hi', 'hey', 'greetings'}
_THANKS = {'thank', 'thanks', 'thankyou', 'thx'}
_FAREWELLS = {'bye', 'goodbye', 'farewell'}
_IDENTITY_PHRASES = (
    'who are you',
    'what are you',
    'your name',
    'introduce yourself',
    'tell me about yourself',
)

_GREETING_REPLY = (
    "Hello! I can answer questions about the PDF, Excel, and CSV files you've "
    "uploaded. Upload a document and then ask me something about its contents."
)
_IDENTITY_REPLY = (
    "I'm the document Q&A assistant for your uploaded files. I can search your "
    "PDF, Excel, and CSV documents and answer questions grounded in their "
    "contents."
)
_HELP_REPLY = (
    "I can search your uploaded documents for answers. Try asking about specific "
    "totals, names, tables, or sections in your PDF, Excel, or CSV files."
)
_NOT_FOUND_REPLY = (
    "I don't have information about that in your uploaded documents. I can only "
    "answer questions about the files you have uploaded."
)

class ChatService:
    def __init__(self, *, top_k=None):
        self._top_k = top_k

    def answer(self, question, document_ids=None, *, session_id=None):
        """Answer a user question using the ingested documents.

        Returns a dict with ``answer``, ``sources``, ``citations``, ``intent``,
        ``intent_reason``, ``follow_up``, ``retrieved_count`` and ``session_id``.
        """
        routing = classify(question)
        snippets = []
        history = []
        if routing.intent == 'document':
            history = self._recent_history(session_id)
            snippets = retrieve(
                _retrieval_query(question, history),
                document_ids=document_ids,
                top_k=self._top_k,
            )

        citations = build_citations(snippets)

        if routing.intent == 'generic':
            answer = self._generic_answer(question)
        elif routing.intent == 'unanswerable':
            answer = self._unanswerable_answer(routing)
        else:
            prompt_text, _ = build_prompt(
                question, snippets, citations=citations, history=history
            )
            answer = generate_answer(prompt_text)

        return {
            'answer': answer,
            'sources': [c['label'] for c in citations],
            'citations': citations,
            'intent': routing.intent,
            'intent_reason': routing.reason,
            'follow_up': routing.follow_up_question,
            'retrieved_count': len(snippets),
            'session_id': session_id,
        }

    @staticmethod
    def _recent_history(session_id):
        """Earlier turns for this session; a read failure must not block answering."""
        if not session_id:
            return []
        try:
            return recent_turns(session_id, limit=_HISTORY_MESSAGES)
        except Exception:
            log.warning('could not load chat history for %s', session_id, exc_info=True)
            return []

    @staticmethod
    def _generic_answer(question):
        """Small talk, matched on whole words so e.g. "this" is not "hi"."""
        lower = ' '.join(question.lower().split())
        words = set(_WORD.findall(lower))

        if any(phrase in lower for phrase in _IDENTITY_PHRASES):
            return _IDENTITY_REPLY
        if words & _GREETINGS:
            return _GREETING_REPLY
        if words & _THANKS:
            return "You're welcome!"
        if words & _FAREWELLS:
            return 'Goodbye!'
        return _HELP_REPLY

    @staticmethod
    def _unanswerable_answer(routing):
        return routing.follow_up_question or _NOT_FOUND_REPLY


def _retrieval_query(question, history):
    """Add the previous question to a short follow-up so retrieval has a topic.

    "And the second row?" on its own has no keywords to match; prefixed with the
    question it answers, the embedding lands on the same excerpt again.
    """
    earlier = [turn['content'] for turn in history if turn.get('role') == 'user']
    if not earlier:
        return question

    normalized = ' '.join(question.lower().split())
    is_follow_up = (
        normalized.startswith(_FOLLOW_UP_STARTS)
        or len(normalized.split()) <= _FOLLOW_UP_MAX_WORDS
    )
    if not is_follow_up:
        return question
    return f'{earlier[-1]} {question}'
