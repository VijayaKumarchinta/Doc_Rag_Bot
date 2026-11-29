import logging
import os
import threading
import time

from llama_index.llms.ollama import Ollama

from ..config import Config
from .prompt import PROMPT_SEPARATOR

# The answer model is called through the configured provider: local Ollama
# (Qwen3:1.7B). Gemini support has been removed; the legacy gemini branch is
# not part of this Ollama-only configuration.
logging.basicConfig(level=logging.INFO)
log = logging.getLogger(__name__)

_MAX_ATTEMPTS = 3
_RETRY_DELAY_S = 1.5
_TRANSIENT_STATUS = {429, 500, 502, 503, 504}


# `_model` is created once on first use under `_lock` so startup warm-up and
# concurrent chat questions share one LLM client instead of each building its
# own copy of the model (~1 GB on import).
_model = None
_lock = threading.Lock()

# Warm-up state: one daemon thread runs ``_warm_up_safely``; read/written
# under `_lock` so startup and concurrent chat questions share one warm-up.
_warmup_thread = None

def _get_model():
    """Return the loaded Ollama client, creating and priming it on first use.

    The load (~30 s on CPU, single-threaded first encode) runs under `_lock`,
    so startup warm-up and concurrent chat questions wait for one shared load
    instead of each building a separate model.
    """
    global _model, _warmup_thread
    if _model is not None:
        return _model
    with _lock:
        if _model is None:
            started = time.perf_counter()
            llm = Ollama(
                model=Config.OLLAMA_MODEL,
                base_url=Config.OLLAMA_BASE_URL,
                request_timeout=Config.OLLAMA_REQUEST_TIMEOUT,
            )
            # Prime the completion path once (a single short turn) so the
            # tokenizer, chat template and HTTP connection pool initialise
            # before any real request.
            _ = llm.complete('warm up')
            _model = llm
            log.info(
                'answer model %s loaded and primed in %.1fs',
                Config.OLLAMA_MODEL, time.perf_counter() - started,
            )
    return _model


def warm_up():
    """Load and prime the Ollama answer model now; safe to call repeatedly."""
    _get_model()
def _warm_up_safely():
    try:
        warm_up()
    except Exception:
        # A failed warm-up must not stop the server. _model stays None and the
        # first real request retries through its own path.
        log.exception('answer-model warm-up failed; the model will load on first use')



def start_warm_up():
    """Warm the answer model on a daemon thread so startup stays fast.

    Returns the warm-up thread (started now, or the one already running).
    """
    with _lock:
        if _warmup_thread is not None:
            return _warmup_thread
        _warmup_thread = threading.Thread(
            target=_warm_up_safely, name='answer-model-warmup', daemon=True
        )
        thread = _warmup_thread
    thread.start()
    return thread




def _is_transient(error):
    """A transient failure is one we retry; a misconfiguration is not."""
    if isinstance(error, RuntimeError) and 'not configured' in str(error).lower():
        return False
    code = getattr(error, 'code', None) or getattr(error, 'status_code', None)
    if isinstance(code, int) and code in _TRANSIENT_STATUS:
        return True
    text = str(error).lower()
    return (
        'unavailable' in text
        or 'high demand' in text
        or '503' in text
        or '429' in text
        or 'connection' in text
        or 'timeout' in text
        or 'refused' in text
    )


def generate_answer(prompt_text, model=None):
    """Return the model-generated answer text for ``prompt_text``.

    ``prompt.build_prompt`` joins the system instruction and the user turn with
    ``PROMPT_SEPARATOR``; the first part is passed to the provider as the
    system instruction and the remainder as the user turn.
    """
    if model is None:
        model = Config.OLLAMA_MODEL
    if not model:
        raise RuntimeError('No answer model configured.')

    system, separator, user = prompt_text.partition(PROMPT_SEPARATOR)
    if not separator:
        # Prompt assembled elsewhere: send it all as the user turn.
        system, user = '', prompt_text

    llm = _get_model()
    response = None
    for attempt in range(1, _MAX_ATTEMPTS + 1):
        try:
            response = llm.complete(user)
            break
        except Exception as error:
            # Missing configuration is a one-time failure, not a model blip:
            # do not retry it. A transient failure (503/429/connection reset) is
            # retried so a single blip does not break the chat.
            if not _is_transient(error):
                raise
            if attempt == _MAX_ATTEMPTS:
                raise RuntimeError(
                    'The answer model is temporarily unavailable. Please try again.'
                ) from error
            time.sleep(_RETRY_DELAY_S * attempt)

    if isinstance(response, str):
        return response
    return getattr(response, 'text', '') or ''