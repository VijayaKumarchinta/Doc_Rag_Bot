import logging
import os
import threading
import time
import torch
os.environ.setdefault('HF_HUB_DISABLE_PROGRESS_BARS', '1')
import transformers
from sentence_transformers import SentenceTransformer
from app.config import Config

transformers.utils.logging.disable_progress_bar()

log = logging.getLogger(__name__)

_lock = threading.Lock()
_model = None
_warm_thread = None

_WARMUP_TEXT = 'warm up'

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
            model.encode(
                [_WARMUP_TEXT],
                batch_size=1,
                show_progress_bar=False,
                convert_to_numpy=True,
                normalize_embeddings=True,
            )
            _model = model
            log.info(
                'embedding model %s loaded and primed on cpu in %.1fs',
                Config.EMBEDDING_MODEL, time.perf_counter() - started,
            )
    return _model


def warm_up():
    """Load and prime the model now; safe to call repeatedly."""
    _get_model()


def start_warm_up():
    """Warm the model on a daemon thread so startup and health checks stay fast.

    Returns the warm-up thread (started now, or the one already running).
    """
    global _warm_thread
    with _lock:
        if _warm_thread is not None:
            return _warm_thread
        _warm_thread = threading.Thread(
            target=warm_up, name='embedding-warmup', daemon=True
        )
        _warm_thread.start()
        return _warm_thread


def embed_texts(texts, batch_size=32, normalize=True):
    """Encode a list of strings into normalized vectors.

    Returns a list of lists of floats (one vector per input string).
    """
    if not texts:
        return []
    max_batch = 64 if len(texts) > 64 else batch_size
    model = _get_model()
    vectors = model.encode(
        texts,
        batch_size=max_batch,
        show_progress_bar=False,
        convert_to_numpy=True,
        normalize_embeddings=normalize,
    )
    return [v.tolist() for v in vectors]


def embed_queries(texts, batch_size=16, *, instructed=True):
    """Encode questions into normalized vectors.

    Questions get the Qwen3 retrieval instruction; stored documents are embedded
    raw by ``embed_texts``, which is the asymmetric setup the model expects.
    Pass ``instructed=False`` only to reproduce the document-side encoding.
    """
    if not texts:
        return []

    raw = [
        format_query(t) if instructed else t for t in texts
    ]
    vectors = embed_texts(raw, batch_size=batch_size)
    return [list(vector) for vector in vectors]
