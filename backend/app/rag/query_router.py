import re
from dataclasses import dataclass

_GENERIC_PREFIXES = (
    'hello',
    'hi',
    'hey',
    'thanks',
    'thank',
    'bye',
    'goodbye',
    'who are you',
    'what are you',
    'what is your',
    'tell me about yourself',
    'introduce yourself',
    'your name',
    'help',
)

_UNANSWERABLE_HINTS = (
    'weather',
    'president',
)

_WORD = re.compile(r"[A-Za-z0-9]+")

@dataclass
class RouterResult:
    """Routing decision for a single question."""

    intent: str
    reason: str
    follow_up_question: str | None = None

def classify(question: str) -> RouterResult:
    """Classify a question as ``document``, ``generic`` or ``unanswerable``.

    ``document`` questions are answered from the ingested files; ``generic``
    ones are conversational; ``unanswerable`` ones are clearly out of scope and
    get a canned reply instead of a retrieval attempt.
    """
    normalized = _normalize(question)

    if _starts_with_any(normalized, _GENERIC_PREFIXES):
        return RouterResult(
            intent='generic',
            reason='matched a conversational/assistant prefix',
        )

    if _matches_any(normalized, _UNANSWERABLE_HINTS):
        return RouterResult(
            intent='unanswerable',
            reason='matched an out-of-scope hint',
            follow_up_question=(
                "I don't have information about that topic in your uploaded documents. "
                "You may want to ask about the contents of your PDF, Excel, or CSV files."
            ),
        )

    return RouterResult(
        intent='document',
        reason='default routing to retrieval',
    )

def _normalize(text: str) -> str:
    """Lowercase and strip punctuation so prefix matching is predictable."""
    text = re.sub(r"[^A-Za-z0-9\s]", ' ', text.strip())
    return re.sub(r'\s+', ' ', text).strip().lower()

def _starts_with_any(normalized: str, candidates: tuple[str, ...]) -> bool:
    tokens = _WORD.findall(normalized)
    for phrase in candidates:
        words = phrase.split()
        if tokens[:len(words)] == words:
            return True
    return False

def _matches_any(normalized: str, candidates: tuple[str, ...]) -> bool:
    tokens = set(_WORD.findall(normalized))
    for phrase in candidates:
        if ' ' in phrase:
            if phrase in normalized:
                return True
        elif phrase in tokens:
            return True
    return False
