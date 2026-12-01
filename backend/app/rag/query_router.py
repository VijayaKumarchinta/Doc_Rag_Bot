import re
from dataclasses import dataclass

# A message is "generic" only when the WHOLE message is small talk. Matching on
# the first words (the old behaviour) sent real questions such as
# "help me find the total revenue" or "Hello, what is the refund policy?" to the
# conversational path instead of the documents.
_GENERIC_PATTERNS = tuple(
    re.compile(pattern)
    for pattern in (
        r'(?:hi|hello|hey|hiya|good (?:morning|afternoon|evening))(?: there| bot| assistant)?',
        r'(?:thanks|thank you|thx)(?: a lot| so much| very much| again)?',
        r'(?:bye|goodbye|see you)',
        r'who are you',
        r'what are you(?: able to do| doing)?',
        r'what is your (?:name|purpose|role)',
        r'what s your name',
        r'your name',
        r'tell me about yourself',
        r'introduce yourself',
        r'help(?: me)?',
        r'what can you do',
        r'how can you help(?: me)?',
    )
)

# Narrow, phrase-level hints only. Words like "weather" or "president" also
# appear in legitimate documents (sensor logs, reports), so anything broader is
# left to retrieval: no matching excerpts means the quick not-found reply.
_UNANSWERABLE_HINTS = (
    'weather today',
    'weather forecast',
    'today s weather',
    'weather right now',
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

    if any(pattern.fullmatch(normalized) for pattern in _GENERIC_PATTERNS):
        return RouterResult(
            intent='generic',
            reason='whole message is a conversational/assistant phrase',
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
    """Lowercase and strip punctuation so matching is predictable."""
    text = re.sub(r"[^A-Za-z0-9\s]", ' ', text.strip())
    return re.sub(r'\s+', ' ', text).strip().lower()

def _matches_any(normalized: str, candidates: tuple[str, ...]) -> bool:
    """Whole-word match of any candidate phrase inside ``normalized``."""
    padded = f' {normalized} '
    return any(f' {phrase} ' in padded for phrase in candidates)
