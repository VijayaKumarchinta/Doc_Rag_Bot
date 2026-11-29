import os
from pathlib import Path
from dotenv import load_dotenv

# ``load_dotenv()`` without a path searches for ``.env`` by walking the call
# stack, which fails in the Flask debug reloader (each worker runs the same
# module from ``-c`` and has no real frame). Point it at this file's directory
# so the secret keys are available no matter where ``run.py`` was started from.
ENV_PATH = Path(__file__).resolve().parent.parent.joinpath('.env')
if ENV_PATH.is_file():
    load_dotenv(dotenv_path=str(ENV_PATH), override=True)

def _int_env(name, default):
    try:
        return int(os.getenv(name, str(default)))
    except (TypeError, ValueError):
        return default

class Config:
    SECRET_KEY = os.getenv('SECRET_KEY', 'dev-secret')
    FLASK_ENV = os.getenv('FLASK_ENV', 'development')

    DATABASE_URL = os.getenv('DATABASE_URL')

    # Local generation model. Gemini-specific configuration has been removed:
    # the application no longer reaches the hosted Gemini API, and the local
    # Ollama service needs no key.
    LLM_PROVIDER = os.getenv('LLM_PROVIDER', 'ollama').strip().lower()
    OLLAMA_MODEL = os.getenv('OLLAMA_MODEL', 'qwen3:1.7b')
    OLLAMA_BASE_URL = os.getenv('OLLAMA_BASE_URL', 'http://localhost:11434')
    OLLAMA_REQUEST_TIMEOUT = _int_env('OLLAMA_REQUEST_TIMEOUT', 120)
    OLLAMA_NUM_CTX = _int_env('OLLAMA_NUM_CTX', 4096)
    OLLAMA_NUM_PREDICT = _int_env('OLLAMA_NUM_PREDICT', 600)

    EMBEDDING_MODEL = os.getenv('EMBEDDING_MODEL', 'Qwen/Qwen3-Embedding-0.6B')
    EMBEDDING_DIMENSION = _int_env('EMBEDDING_DIMENSION', 1024)

    UPLOAD_DIR = os.getenv('UPLOAD_DIR', 'data/uploads')
    MAX_CONTENT_LENGTH = _int_env('MAX_CONTENT_LENGTH', 25 * 1024 * 1024)

    CHUNK_SIZE = _int_env('CHUNK_SIZE', 512)
    CHUNK_OVERLAP = _int_env('CHUNK_OVERLAP', 50)
    TOP_K = _int_env('TOP_K', 5)