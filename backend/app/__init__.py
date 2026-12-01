import logging.handlers
import logging
import os

from flask import Flask
from .api.health_routes import health_bp
from .api.document_routes import documents_bp
from .api.chat_routes import chat_bp
from .config import Config
from .extensions import cors

_logging_configured = False


def _configure_logging():
    """Send application logs to backend/logs/app.log using a rotating file handler."""
    global _logging_configured
    if _logging_configured:
        return
    _logging_configured = True

    log_dir = os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'logs'
    )

    log_handler = None
    try:
        os.makedirs(log_dir, exist_ok=True)
        log_handler = logging.handlers.RotatingFileHandler(
            os.path.join(log_dir, 'app.log'),
            maxBytes=10 * 1024 * 1024,
            backupCount=5,
            encoding='utf-8',
            delay=False,
        )
    except OSError:
        log_handler = None

    formatter = logging.Formatter(
        '%(asctime)s %(levelname)-7s %(name)s: %(message)s'
    )

    app_logger = logging.getLogger('app')
    app_logger.setLevel(max(Config.LOG_LEVEL, logging.DEBUG if Config.FLASK_ENV_LOWER == 'development' else logging.WARNING))

    # Remove every handler that is already attached to app_logger (Flask's
    # default StreamHandler as well as any leftover from a previous
    # create_app() call).  We also walk up to the parent so that a handler
    # attached to the root logger does not find its way onto app_logger via
    # propagation.
    for logger in (app_logger,):
        # Detach any handlers placed directly on this logger.
        del logger.handlers[:]

    app_logger.propagate = False

    # When the rotating file handler could not be opened, fall back to a no-op
    # handler so ``app.logger`` always keeps exactly one handler.
    handler = log_handler or logging.NullHandler()
    handler.setFormatter(formatter)
    handler.setLevel(logging.INFO)
    app_logger.addHandler(handler)

    # Do NOT configure any other logger here.  In particular, do not touch
    # the root logger's handlers -- that is what causes the extra
    # StreamHandler to leak onto app.logger after the second create_app().

    logging.getLogger('werkzeug').setLevel(
        Config.LOG_LEVEL if Config.FLASK_ENV == 'production' else logging.WARNING
    )
    logging.getLogger('sqlalchemy.engine').setLevel(logging.WARNING)
    logging.getLogger('sqlalchemy.pool').setLevel(logging.WARNING)


def create_app(config_class=Config):
    _configure_logging()

    app = Flask(__name__)
    app.config.from_object(config_class)

    app.config['MAX_CONTENT_LENGTH'] = int(
        app.config.get('MAX_CONTENT_LENGTH', 25 * 1024 * 1024)
    )

    os.makedirs(app.config['UPLOAD_DIR'], exist_ok=True)

    cors.init_app(app)

    app.register_blueprint(health_bp)
    app.register_blueprint(documents_bp)
    app.register_blueprint(chat_bp)

    @app.errorhandler(413)
    def too_large(_e):
        limit_mb = app.config['MAX_CONTENT_LENGTH'] // (1024 * 1024)
        return {'error': f'File too large. The limit is {limit_mb} MB per file'}, 413

    @app.errorhandler(404)
    def not_found(_e):
        return {'error': 'Not found'}, 404

    @app.errorhandler(500)
    def server_error(_e):
        return {'error': 'Internal server error'}, 500

    app.logger.info('application created (upload dir %s)', app.config['UPLOAD_DIR'])
    return app
