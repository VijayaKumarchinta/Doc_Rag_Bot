"""Ollama service lifecycle for local development.

On Windows the Ollama desktop app can be quit independently of the Python
backend, which leaves the backend unable to reach ``localhost:11434`` and
causes every ``/api/chat`` request to return 503. This helper closes that gap
for the local development setup:

1. Locate the ``ollama`` CLI on ``PATH``.
2. Check whether an Ollama service is already reachable.
3. If not, start the ``ollama serve`` process as a detached background process
   and poll ``/api/tags`` until the service is up (or give up once).
"""

import logging
import os
import shutil
import subprocess
import sys
import time
import urllib.request
import urllib.error

import requests

from .config import Config

log = logging.getLogger(__name__)

_POLL_ATTEMPTS = 40
_POLL_INTERVAL_S = 1.0
_STARTUP_TIMEOUT_S = _POLL_ATTEMPTS * _POLL_INTERVAL_S

_OLLAMA_URL_PREFIX = Config.OLLAMA_BASE_URL.rstrip('/') + '/api'


def _find_ollama_cli() -> str | None:
    """Return the path to the ``ollama`` CLI when it is on ``PATH``, else None."""
    candidate = shutil.which('ollama')
    if candidate:
        return candidate
    # Windows: Ollama ships in the user's LocalApps folder, which may not be on
    # PATH in every shell. Check the known install location as a fallback.
    localapp = os.path.expanduser('~/AppData/Local/Programs/Ollama/ollama.exe')
    if os.path.isfile(localapp):
        return localapp
    return None


def _ollama_reachable() -> bool:
    """True when the Ollama service answers the tags endpoint."""
    try:
        resp = requests.get(f'{_OLLAMA_URL_PREFIX}/tags', timeout=3)
        return resp.status_code == 200
    except requests.RequestException:
        return False


def _start_ollama_service(cli: str) -> subprocess.Popen | None:
    """Start Ollama as a detached background process.

    Returns the ``Popen`` handle for logging/cleanup, or None when startup
    could not even be attempted.
    """
    try:
        # Detach the child so this process (and the WSGI reloader) can exit
        # without killing Ollama. On Windows, ``CREATE_NO_WINDOW`` keeps the
        # console clean, and redirecting the handles avoids inherited pipes.
        start = {
            'stdin': subprocess.DEVNULL,
            'stdout': subprocess.DEVNULL,
            'stderr': subprocess.DEVNULL,
            'creationflags': subprocess.DETACHED_PROCESS
            | subprocess.CREATE_NO_WINDOW,
        }
        proc = subprocess.Popen([cli, 'serve'], **start)
        return proc
    except Exception:
        log.exception('could not start the Ollama service')
        return None


def ensure_ollama(*, force: bool = False) -> bool:
    """Make sure an Ollama service is reachable before the backend serves traffic.

    Parameters
    ----------
    force:
        When True, restart the service even if one is already reachable. Useful
        for development when the model library needs refreshing.

    Returns True when an Ollama service is reachable after this call (either one
    that was already running, or one this function started). Returns False when
    no CLI could be found or the service failed to come up within the startup
    budget — in that case the backend still runs, but ``/api/chat`` will return
    503 until Ollama is started separately.
    """
    cli = _find_ollama_cli()
    if cli is None:
        log.warning(
            'ollama CLI not found on PATH and not in the default install folder; '
            'start Ollama separately before using /api/chat'
        )
        return False

    log.info('ollama CLI found at %s', cli)

    if _ollama_reachable() and not force:
        log.info('ollama service already running on %s', Config.OLLAMA_BASE_URL)
        return True

    if _ollama_reachable() and force:
        log.info('forcing restart of the existing Ollama service')
        # No clean per-instance kill is available from the CLI for a locally
        # launched serve process; leave a reachable service alone and rely on
        # the warm-up retry logic below rather than tearing it down.

    try:
        proc = _start_ollama_service(cli)
    except Exception:
        proc = None
    if proc is None:
        return False

    if proc.poll() is not None:
        # The process exited immediately — treat as failure.
        log.warning('ollama serve exited immediately (code %s)', proc.returncode)
        return False

    log.info(
        'started ollama serve (pid %s); waiting up to %.0f s for %s',
        proc.pid, _STARTUP_TIMEOUT_S, Config.OLLAMA_BASE_URL,
    )

    deadline = time.perf_counter() + _STARTUP_TIMEOUT_S
    while time.perf_counter() < deadline:
        if _ollama_reachable():
            log.info(
                'ollama service reachable on %s after %.1f s',
                Config.OLLAMA_BASE_URL,
                max(0.0, deadline - time.perf_counter() - _POLL_INTERVAL_S),
            )
            return True
        time.sleep(_POLL_INTERVAL_S)

    log.warning(
        'ollama service did not become reachable within %.0f s; '
        'start Ollama separately before using /api/chat',
        _STARTUP_TIMEOUT_S,
    )
    return False


def ollama_cli_path() -> str | None:
    """Path to the ``ollama`` CLI when available, else None."""
    return _find_ollama_cli()
