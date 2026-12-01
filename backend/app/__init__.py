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
    """Send application logs to backend/logs/app.log as well as the console."""
    global _logging_configured
    if _logging_configured:
        return
    _logging_configured = True

    log_dir = os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'logs'
    )

    try:
        os.makedirs(log_dir, exist_ok=True)
        file_handler = logging.handlers.RotatingFileHandler(
            os.path.join(log_dir, 'app.log'),
            maxBytes=10 * 1024 * 1024,
            backupCount=5,
            encoding='utf-8',
            delay=True,
        )
        console_handler = logging.StreamHandler()
    except OSError:
        file_handler = None
        console_handler = logging.StreamHandler()

    formatter = logging.Formatter(
        '%(asctime)s %(levelname)-7s %(name)s: %(message)s'
    )
    if file_handler is not None:
        file_handler.setFormatter(formatter)
        file_handler.setLevel(logging.INFO)
    console_handler.setFormatter(formatter)
    console_handler.setLevel(logging.INFO)

    app_logger = logging.getLogger('app')
    app_logger.setLevel(max(Config.LOG_LEVEL, logging.DEBUG if Config.FLASK_ENV_LOWER == 'development' else logging.WARNING))
    if not app_logger.handlers:
        app_logger.addHandler(console_handler)
        if file_handler is not None:
            app_logger.addHandler(file_handler)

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