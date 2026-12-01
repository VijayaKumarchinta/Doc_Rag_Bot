import os
import socket
import sys

from app import create_app
from app.ingestion.ingestion_service import resume_pending_ingestions
from app.ollama_service import ensure_ollama
from app.rag.answer_service import start_warm_up as warm_up_answer_model
from app.rag.embedding_model import start_warm_up as warm_up_embedding_model

HOST = os.getenv('HOST', '127.0.0.1')
PORT = int(os.getenv('PORT', '5000'))
DEBUG = os.getenv('FLASK_DEBUG', '1').lower() not in ('0', 'false', 'no')
USE_RELOADER = os.getenv('FLASK_USE_RELOADER', '0').lower() in ('1', 'true', 'yes')
WARM_EMBEDDING = os.getenv('EMBEDDING_WARMUP', '1').lower() not in ('0', 'false', 'no')
WARM_ANSWER = os.getenv('ANSWER_WARMUP', '1').lower() not in ('0', 'false', 'no')
START_OLLAMA = os.getenv('START_OLLAMA', '1').lower() not in ('0', 'false', 'no')

import logging.handlers

app = create_app()
logging.getLogger('app').handlers[0].flush

def _port_in_use(host, port):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        probe.settimeout(0.5)
        return probe.connect_ex((host, port)) == 0

if __name__ == '__main__':
    is_reloader_child = os.environ.get('WERKZEUG_RUN_MAIN') == 'true'
    if not is_reloader_child and _port_in_use(HOST, PORT):
        print(
            f'[startup] Port {PORT} is already in use. Stop the other backend '
            f'(check for stray python.exe processes) and run `python run.py` again.'
        )
        sys.exit(1)

    ollama_ok = ensure_ollama() if START_OLLAMA else False
    app.logger.info(
        'ollama service reachable: %s', 'yes' if ollama_ok else 'no'
    )

    if not USE_RELOADER or is_reloader_child:
        if WARM_EMBEDDING:
            warm_up_embedding_model()
        if WARM_ANSWER:
            warm_up_answer_model()
        resume_pending_ingestions()

    app.logger.info(
        'backend listening on http://%s:%s (reloader=%s)', HOST, PORT, USE_RELOADER
    )
    app.run(host=HOST, port=PORT, debug=DEBUG, use_reloader=USE_RELOADER)
