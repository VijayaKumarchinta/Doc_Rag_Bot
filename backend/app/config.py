import logging
import os

from dotenv import load_dotenv

ENV_PATH = os.path.join(os.path.dirname(__file__), '..', '.env')
if os.path.isfile(ENV_PATH):
    load_dotenv(dotenv_path=ENV_PATH, override=True)

def _int_env(name, default):
    try:
        return int(os.getenv(name, str(default)))
    except (TypeError, ValueError):
        return default

class Config:
    SECRET_KEY = os.getenv('SECRET_KEY', 'dev-secret')
    FLASK_ENV = os.getenv('FLASK_ENV', 'development')

    DATABASE_URL = os.getenv('DATABASE_URL')

    OLLAMA_MODEL = os.getenv('OLLAMA_MODEL', 'qwen3:1.7b')
    LLM_PROVIDER = os.getenv('LLM_PROVIDER', 'ollama')
    OLLAMA_BASE_URL = os.getenv('OLLAMA_BASE_URL', 'http://localhost:11434')
    OLLAMA_REQUEST_TIMEOUT = _int_env('OLLAMA_REQUEST_TIMEOUT', 120)
    # 8192 so the system prompt, several chunks and 1500 reserved output tokens
    # do not overflow the context window and drop the system prompt from the start.
    OLLAMA_NUM_CTX = _int_env('OLLAMA_NUM_CTX', 8192)
    # Keep answers concise: a 1.7B model rambles with a 1500-token budget.
    OLLAMA_NUM_PREDICT = _int_env('OLLAMA_NUM_PREDICT', 400)

    EMBEDDING_MODEL = os.getenv('EMBEDDING_MODEL', 'Qwen/Qwen3-Embedding-0.6B')
    EMBEDDING_DIMENSION = _int_env('EMBEDDING_DIMENSION', 1024)

    UPLOAD_DIR = os.getenv('UPLOAD_DIR', 'data/uploads')
    MAX_CONTENT_LENGTH = _int_env('MAX_CONTENT_LENGTH', 25 * 1024 * 1024)

    CHUNK_SIZE = _int_env('CHUNK_SIZE', 512)
    CHUNK_OVERLAP = _int_env('CHUNK_OVERLAP', 50)
    TABLE_CHUNK_ROWS = _int_env('TABLE_CHUNK_ROWS', 50)
    TOP_K = _int_env('TOP_K', 5)

    FLASK_ENV_LOWER = FLASK_ENV.lower()
    _raw_log_level = os.getenv('LOG_LEVEL')
    if _raw_log_level:
        _parsed = getattr(logging, _raw_log_level, None)
        if isinstance(_parsed, int):
            LOG_LEVEL = _parsed
        else:
            LOG_LEVEL = logging.INFO
            app_log = logging.getLogger('app')
            app_log.warning('unrecognised LOG_LEVEL %r, using INFO', _raw_log_level)
    else:
        LOG_LEVEL = logging.DEBUG if FLASK_ENV_LOWER == 'development' else logging.INFO