"""Answer generation through a local Ollama server (Qwen3:1.7B).

Ollama's /api/chat endpoint is called directly instead of through
llama-index so that every request option is explicit and the raw reply can be
inspected. This fixes the "No answer was returned" case, where the model's
reply text came back empty:

* the system instruction is sent as a real ``system`` message (it used to be
  split off and silently dropped);
* Qwen3 thinking mode is switched off (``think: false``) so the output budget
  is not spent on hidden reasoning;
* any ``<think>...</think>`` text is stripped from the reply;
* an empty reply is retried once with a larger budget and the ``/no_think``
  switch, and if it is still empty a readable message is returned instead of
  an empty string.
"""
import logging
import re
import threading
import time

import requests

from ..config import Config
from .prompt import PROMPT_SEPARATOR

logging.basicConfig(level=logging.INFO)
log = logging.getLogger(__name__)

_MAX_ATTEMPTS = 3
_RETRY_DELAY_S = 1.5
_TRANSIENT_STATUS = {429, 500, 502, 503, 504}
_KEEP_ALIVE = '30m'

_THINK_BLOCK = re.compile(r'<think>.*?(?:</think>|$)', re.DOTALL | re.IGNORECASE)

_lock = threading.Lock()
_ready = False
_warmup_thread = None


def _chat_url():
    return Config.OLLAMA_BASE_URL.rstrip('/') + '/api/chat'


def _post_chat(model, messages, *, num_predict, timeout=None):
    """POST one non-streaming chat request and return Ollama's JSON reply."""
    payload = {
        'model': model,
        'messages': messages,
        'stream': False,
        'think': False,
        'keep_alive': _KEEP_ALIVE,
        'options': {
            'temperature': 0.1,
            'num_ctx': Config.OLLAMA_NUM_CTX,
            'num_predict': num_predict,
        },
    }
    response = requests.post(
        _chat_url(), json=payload, timeout=timeout or Config.OLLAMA_REQUEST_TIMEOUT
    )
    response.raise_for_status()
    return response.json()


def _clean(text):
    return _THINK_BLOCK.sub('', text or '').strip()


def warm_up():
    """Load the answer model into Ollama now; safe to call repeatedly."""
    global _ready
    if _ready:
        return
    with _lock:
        if _ready:
            return
        started = time.perf_counter()
        _post_chat(
            Config.OLLAMA_MODEL,
            [{'role': 'user', 'content': 'Reply with the single word: ready'}],
            num_predict=8,
            timeout=max(Config.OLLAMA_REQUEST_TIMEOUT, 300),
        )
        _ready = True
        log.info(
            'answer model %s loaded and primed in %.1fs',
            Config.OLLAMA_MODEL, time.perf_counter() - started,
        )


def _warm_up_safely():
    try:
        warm_up()
    except Exception:
        # A failed warm-up must not stop the server; the first real request
        # loads the model itself.
        log.exception('answer-model warm-up failed; the model will load on first use')


def start_warm_up():
    """Warm the answer model on a daemon thread so startup stays fast."""
    global _warmup_thread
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
    """A transient failure is retried; a misconfiguration is not."""
    if isinstance(error, RuntimeError) and 'not configured' in str(error).lower():
        return False
    if isinstance(error, (requests.ConnectionError, requests.Timeout)):
        return True
    status = getattr(getattr(error, 'response', None), 'status_code', None)
    return isinstance(status, int) and status in _TRANSIENT_STATUS


def _ask(model, system, user, *, num_predict):
    messages = []
    if system:
        messages.append({'role': 'system', 'content': system})
    messages.append({'role': 'user', 'content': user})

    data = None
    for attempt in range(1, _MAX_ATTEMPTS + 1):
        try:
            data = _post_chat(model, messages, num_predict=num_predict)
            break
        except Exception as error:
            if not _is_transient(error):
                raise
            if attempt == _MAX_ATTEMPTS:
                raise RuntimeError(
                    'The answer model is temporarily unavailable. Please try again.'
                ) from error
            time.sleep(_RETRY_DELAY_S * attempt)

    message = (data or {}).get('message') or {}
    raw = message.get('content') or ''
    log.info(
        'ollama reply: content=%d chars, thinking=%d chars, done_reason=%s',
        len(raw), len(message.get('thinking') or ''), (data or {}).get('done_reason'),
    )
    return _clean(raw), (data or {}).get('done_reason')


def generate_answer(prompt_text, model=None):
    """Return the model-generated answer text for ``prompt_text``.

    ``prompt.build_prompt`` joins the system instruction and the user turn with
    ``PROMPT_SEPARATOR``; the first part is sent as the system message and the
    remainder as the user message.
    """
    if model is None:
        model = Config.OLLAMA_MODEL
    if not model:
        raise RuntimeError('No answer model configured.')

    system, separator, user = prompt_text.partition(PROMPT_SEPARATOR)
    if not separator:
        system, user = '', prompt_text

    text, reason = _ask(model, system, user, num_predict=Config.OLLAMA_NUM_PREDICT)
    if text:
        return text

    log.warning('empty answer (done_reason=%s); retrying with /no_think', reason)
    text, reason = _ask(
        model, system, user + '\n\n/no_think', num_predict=Config.OLLAMA_NUM_PREDICT * 2
    )
    if text:
        return text

    log.error('answer model %s returned no text twice (done_reason=%s)', model, reason)
    return (
        'The model did not produce an answer. Please try again, or ask a more '
        'specific question about the document.'
    )