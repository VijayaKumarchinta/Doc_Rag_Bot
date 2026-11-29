import os
import socket
import sys

from app import create_app
from app.ingestion.ingestion_service import resume_pending_ingestions
from app.rag.answer_service import start_warm_up
from app.rag.embedding_model import start_warm_up

HOST = os.getenv('HOST', '127.0.0.1')
PORT = int(os.getenv('PORT', '5000'))
DEBUG = os.getenv('FLASK_DEBUG', '1').lower() not in ('0', 'false', 'no')
# The reloader runs a second Python process that imports torch and the embedding
# model again (~1 GB), and on Windows it terminates the previous child mid-flight.
# That abrupt socket handover is what produced
# `OSError: [WinError 10038] ... not a socket` in `serve_forever`. Off by
# default; set FLASK_USE_RELOADER=1 to opt back in.
USE_RELOADER = os.getenv('FLASK_USE_RELOADER', '0').lower() in ('1', 'true', 'yes')
# Loading the embedding model costs 10-40 s on CPU and its first `encode` call
# initialises torch's thread pool. Doing both at startup keeps that out of the
# first upload or question. Set EMBEDDING_WARMUP=0 to skip it (e.g. on CI).
WARM_EMBEDDING = os.getenv('EMBEDDING_WARMUP', '1').lower() not in ('0', 'false', 'no')

app = create_app()


def _port_in_use(host, port):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        probe.settimeout(0.5)
        return probe.connect_ex((host, port)) == 0


if __name__ == '__main__':
    # The reloader executes this file twice: a watcher parent and the server
    # child (WERKZEUG_RUN_MAIN=true). Only the child serves requests, so only it
    # may resume interrupted jobs -- and only the parent may check the port:
    # Werkzeug's parent binds the port briefly itself to test availability, so
    # probing from the child would make the real server refuse to start.
    is_reloader_child = os.environ.get('WERKZEUG_RUN_MAIN') == 'true'

    # Windows sockets set SO_REUSEADDR, so a second `python run.py` silently
    # binds the same port instead of failing. Both processes then accept
    # requests and the two servers fight over the same port. Refusing to start
    # on a busy port turns that into one clear message.
    if not is_reloader_child and _port_in_use(HOST, PORT):
        print(
            f'[startup] Port {PORT} is already in use. Stop the other backend '
            f'(check for stray python.exe processes) and run `python run.py` again.'
        )
        sys.exit(1)

    # Only the process that serves requests may resume interrupted jobs. It is
    # also the only one that should hold a warm copy of the embedding model.
    if not USE_RELOADER or is_reloader_child:
        if WARM_EMBEDDING:
            start_warm_up()
        # The Ollama generation model (~30 s on first use) is the live chat's
        # critical path: if it loads mid-request the HTTP timeout turns it into
        # a 500. Warming it on a daemon thread at startup moves that cost out
        # of the request, which is what made the "timed out" 500s. Set
        # ANSWER_WARMUP=0 to skip it (e.g. on CI).
        if os.getenv('ANSWER_WARMUP', '1').lower() not in ('0', 'false', 'no'):
            start_warm_up()
        resume_pending_ingestions()

    app.logger.info(
        'backend listening on http://%s:%s (reloader=%s)', HOST, PORT, USE_RELOADER
    )
    app.run(host=HOST, port=PORT, debug=DEBUG, use_reloader=USE_RELOADER)
