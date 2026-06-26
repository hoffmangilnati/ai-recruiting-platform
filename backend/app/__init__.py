from flask import Flask, jsonify
from flask_cors import CORS

from .config import Config
from .routes.admin_blueprints import admin_blueprints_bp
from .routes.admin_jobs import admin_jobs_bp
from .routes.health import health_bp


def create_app(config: Config | None = None) -> Flask:
    app = Flask(__name__)
    app.config.from_object(config or Config())
    CORS(app, origins=app.config["ALLOWED_ORIGINS"])
    app.register_blueprint(health_bp)
    app.register_blueprint(admin_jobs_bp)
    app.register_blueprint(admin_blueprints_bp)

    @app.errorhandler(500)
    def _internal_error(_exc):
        # Deterministic body that never echoes internals (no stack trace leak).
        return jsonify({"errors": ["internal server error"]}), 500

    return app
