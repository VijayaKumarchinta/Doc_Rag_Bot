import logging
import os
import threading
import time

# Import torch before transformers/hub: on this environment, loading
# sentence-transformers without torch imported first triggers a Rust-backed
# allocator crash (SystemError: memory allocation of ... bytes failed) that
# leaves the embedding model unusable for the rest of the process.
import torch

# The Hugging Face loaders draw progress bars and token hints on stderr, which
# is noise in the server log. Must be set before transformers/hub are imported.
os.environ.setdefault('HF_HUB_DISABLE_PROGRESS_BARS', '1')

import transformers
from sentence_transformers import SentenceTransformer

from app.config import Config

transformers.utils.logging.disable_progress_bar()

log = logging.getLogger(__name__)

_lock = threading.Lock()
_model = None
_thread_lock = threading.Lock()
_warm_thread = None

# Exercising the encode path once at load costs ~0.2 s and makes sure the
# tokenizer and torch CPU thread pool are initialised before any real request.
# The measurable saving is the model load itself (~10 s on CPU), which warm-up
# moves off the first upload; this tiny encode is cheap insurance on top.
_WARMUP_TEXT = 'warm up'

# Qwen3-Embedding is trained for asymmetric retrieval: questions are prefixed
# with a short task instruction, documents are embedded raw. Embedding both the
# same way (the previous behaviour) throws away the instruction-following signal
# the model was tuned for and makes paraphrased questions retrieve worse.
QUERY_INSTRUCTION = (
    'Given a question about the user\'s uploaded documents, retrieve the '
    'passages that answer it'
)


def format_query(text):
    return f'Instruct: {QUERY_INSTRUCTION}\nQuery: {text}'

def _get_model():
    """Return the loaded model, loading and priming it on first use.

    The load runs under `_lock`, so concurrent callers (startup warm-up, an
    ingestion worker, a chat question) wait for one shared load instead of
    each building their own copy of the model.
    """
    global _model
    if _model is not None:
        return _model
    with _lock:
        if _model is None:
            started = time.perf_counter()
            model = SentenceTransformer(
                Config.EMBEDDING_MODEL,
                device='cpu',
                model_kwargs={'dtype': 'float32'},
            )
            # Prime the encode path (see _WARMUP_TEXT). Skipped from the
            # timing claim: this is ~0.2 s, the load above is the real cost.
            model.encode(
                [_WARMUP_TEXT],
                batch_size=1,
                show_progress_bar=False,
                convert_to_numpy=True,
                normalize_embeddings=True,
            )
            _model = model
            log.info(
                'embedding model %s loaded and primed in %.1fs',
                Config.EMBEDDING_MODEL, time.perf_counter() - started,
            )
    return _model


def warm_up():
    """Load and prime the model now; safe to call repeatedly."""
    _get_model()


def _warm_up_safely():
    try:
        warm_up()
    except Exception:
        # A failed warm-up must not stop the server: _model stays None, so the
        # first real request retries and reports the error through its own path.
        log.exception('embedding warm-up failed; the model will load on first use')


def start_warm_up():
    """Warm the model on a daemon thread so startup and health checks stay fast.

    Returns the warm-up thread (started now, or the one already running).
    """
    global _warm_thread
    with _thread_lock:
        if _warm_thread is not None:
            return _warm_thread
        _warm_thread = threading.Thread(
            target=_warm_up_safely, name='embedding-warmup', daemon=True
        )
        thread = _warm_thread
    thread.start()
    return thread

def dim():
    """Return the embedding dimension of the loaded model (1024 for Qwen3)."""
    return int(_get_model().get_sentence_embedding_dimension())


def is_ready():
    """True once the model has been loaded and primed in this process."""
    return _model is not None

def embed_texts(texts, batch_size=16, normalize=True):
    """Encode a list of strings into normalized vectors.

    Returns a list of lists of floats (one vector per input string).
    """
    if not texts:
        return []
    if len(texts) > 64:
        batch_size = 64
    model = _get_model()
    vectors = model.encode(
        texts,
        batch_size=batch_size,
        show_progress_bar=False,
        convert_to_numpy=True,
        normalize_embeddings=normalize,
    )
    return [v.tolist() for v in vectors]


def embed_query(text, batch_size=16):
    """Encode a single question into a normalized vector.

    Returns a flat list of floats (one 1024-dim vector).
    """
    return embed_queries([text], batch_size=batch_size)[0]


def embed_queries(texts, batch_size=16, *, instructed=True):
    """Encode questions into normalized vectors.

    Questions get the Qwen3 retrieval instruction; stored documents are embedded
    raw by ``embed_texts``, which is the asymmetric setup the model expects.
    Pass ``instructed=False`` only to reproduce the document-side encoding.
    """
    if instructed:
        texts = [format_query(text) for text in texts]
    return embed_texts(texts, batch_size=batch_size)

