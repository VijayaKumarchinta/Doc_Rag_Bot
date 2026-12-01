import logging
import os
import re

import pandas as pd
import psycopg2.extras

from ..config import Config
from ..db import connection as _connect
from ..rag.answer_service import generate_answer
from ..rag.prompt import NOT_FOUND_ANSWER, build_prompt
from ..rag.query_router import classify
from ..rag.retriever import retrieve
from ..rag.table_ops import answer_table_question
from ..utils.citation_builder import build_citations
from .session_store import recent_turns

log = logging.getLogger(__name__)

_WORD = re.compile(r"[a-z0-9']+")

_HISTORY_MESSAGES = 6

_FOLLOW_UP_STARTS = (
    'and', 'also', 'then', 'what about', 'how about',
    'and what', 'the same', 'those', 'these',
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


def _load_table_df(document_id):
    """Load a CSV or a single-sheet Excel file into a DataFrame.

    Returns None for non-tabular files, missing files, and multi-sheet Excel
    workbooks. Multi-sheet workbooks are deliberately excluded from the exact
    pandas path because a single DataFrame cannot represent all sheets, and
    answering from sheet 0 alone would cite a sheet the user did not ask about.
    In that case the normal retrieval/LLM path runs and the citation carries
    the real sheet name.
    """
    try:
        with _connect() as conn, conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute(
                'SELECT filename, file_type FROM documents WHERE id = %s',
                (document_id,),
            )
            row = cur.fetchone()
        if not row:
            return None

        filename = row['filename']
        full = os.path.join(Config.UPLOAD_DIR, f'{document_id}_{filename}')
        if not os.path.isfile(full):
            log.warning('table_ops: uploaded file missing for %s', document_id)
            return None

        if row['file_type'] == 'csv':
            return pd.read_csv(full)

        if row['file_type'] == 'excel':
            try:
                book = pd.ExcelFile(full)
            except Exception:
                log.warning('table_ops: could not open Excel %s', document_id, exc_info=True)
                return None
            if len(book.sheet_names) != 1:
                log.info(
                    'table_ops: skipping multi-sheet Excel %s (%d sheets)',
                    document_id, len(book.sheet_names),
                )
                return None
            return book.parse(book.sheet_names[0])

        return None
    except Exception:
        log.warning('table_ops: could not load table document %s', document_id, exc_info=True)
        return None


class ChatService:
    def __init__(self, *, top_k=None):
        self._top_k = top_k

    def answer(self, question, document_ids=None, *, session_id=None):
        log.info('chat: answering %r (session=%s, docs=%s)', question[:80], session_id or 'new', document_ids or 'all')
        routing = classify(question)
        log.debug('routing: %s (%s)', routing.intent, routing.reason)
        snippets = []
        history = []

        if routing.intent == 'document':
            table_result = self._table_answer(question, document_ids)
            if table_result:
                label = table_result['label']
                return {
                    'answer': table_result['answer'],
                    'sources': [label],
                    'citations': [{'label': label}],
                    'intent': routing.intent,
                    'intent_reason': routing.reason,
                    'follow_up': routing.follow_up_question,
                    'retrieved_count': 0,
                    'session_id': session_id,
                }

            history = self._recent_history(session_id)
            retrieval_question = _retrieval_query(question, history)
            log.debug('retrieving for %s (top_k=%s)', retrieval_question, self._top_k)
            snippets = retrieve(
                retrieval_question,
                document_ids=document_ids,
                top_k=self._top_k,
            )
            log.debug('retrieved %d snippet(s) for %s', len(snippets), retrieval_question)

            # Summarization/overview questions ("summarize the document", "what is this
            # document about", "give me an overview") often fail to match specific
            # content words. When retrieval returns almost nothing, expand to more
            # chunks so the LLM can still synthesize a grounded overview.
            if len(snippets) <= 1 and _is_overview_question(question):
                extra = retrieve(
                    retrieval_question,
                    document_ids=document_ids,
                    top_k=max(self._top_k, 8),
                )
                if extra:
                    snippets = extra

        citations = build_citations(snippets)

        if routing.intent == 'generic':
            answer = self._generic_answer(question)
        elif routing.intent == 'unanswerable':
            answer = self._unanswerable_answer(routing)
        else:
            if _low_confidence_retrieval(snippets):
                answer = NOT_FOUND_ANSWER
                citations = []
            else:
                prompt_text, _ = build_prompt(
                    question, snippets, citations=citations, history=history
                )
                answer = generate_answer(prompt_text)

        # If retrieval still produced almost nothing for an overview-style question,
        # give the user a more helpful reply than a bare "not found".
        if answer == NOT_FOUND_ANSWER and _is_overview_question(question):
            answer = _overview_fallback(question, document_ids)

        if answer == NOT_FOUND_ANSWER:
            citations = []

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

    def _table_answer(self, question, document_ids):
        if not document_ids:
            return None
        for doc_id in document_ids:
            df = _load_table_df(doc_id)
            if df is None:
                continue
            result = answer_table_question(question, df, source_file='table document')
            if result:
                return result
        return None

    @staticmethod
    def _recent_history(session_id):
        if not session_id:
            return []
        try:
            return recent_turns(session_id, limit=_HISTORY_MESSAGES)
        except Exception:
            log.warning('could not load chat history for %s', session_id, exc_info=True)
            return []

    @staticmethod
    def _generic_answer(question):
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


def _is_overview_question(question: str) -> bool:
    """Return True when the question is a document overview/summarization request."""
    normalized = ' '.join(question.lower().split())
    overview_markers = (
        'summarize', 'summary', 'overview', 'what is this document',
        'what is this file', 'tell me about this document', 'describe',
        'what is this about', 'what is the document',
    )
    return any(marker in normalized for marker in overview_markers)


def _overview_fallback(question: str, document_ids: list[str] | None) -> str:
    """A more helpful reply when an overview question matches no excerpts."""
    if not document_ids:
        return (
            "I don't see any documents in scope for this question. Upload a file "
            "and then ask me to summarize it."
        )
    return (
        "I wasn't able to find excerpts that match that request in the uploaded "
        "documents. Try rephrasing the question with a more specific topic or "
        "section name from the document."
    )


def _low_confidence_retrieval(snippets):
    """Return True when retrieval found snippets but all have low similarity.

    When the top chunks all score below SIMILARITY_THRESHOLD, the question is
    likely not about the uploaded documents, so skip the LLM call and return
    not-found directly. This prevents the model from reaching for general
# knowledge when no real matches exist.
    """
    if not snippets:
        return False
    threshold = 0.30
    return all(s.get('similarity', 0) < threshold for s in snippets)


def _retrieval_query(question, history):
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