import time

from llama_index.llms.ollama import Ollama

from ..config import Config
from .prompt import PROMPT_SEPARATOR

# The answer model is called through the configured provider: local Ollama
# (Qwen3:1.7B). Gemini support has been removed; the legacy gemini branch is
# not part of this Ollama-only configuration.
_MAX_ATTEMPTS = 3
_RETRY_DELAY_S = 1.5
_TRANSIENT_STATUS = {429, 500, 502, 503, 504}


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


def _answer_model():
    """Return the LLM client for the local Ollama provider."""
    return Ollama(
        model=Config.OLLAMA_MODEL,
        base_url=Config.OLLAMA_BASE_URL,
        request_timeout=Config.OLLAMA_REQUEST_TIMEOUT,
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

    llm = _answer_model()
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
