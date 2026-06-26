from flask import Flask, jsonify
from flask_cors import CORS

from .config import Config
from .routes.admin_audit import admin_audit_bp
from .routes.admin_blueprints import admin_blueprints_bp
from .routes.admin_candidates import admin_candidates_bp
from .routes.admin_jobs import admin_jobs_bp
from .routes.admin_messages import admin_messages_bp
from .routes.admin_review import admin_review_bp
from .routes.applications import applications_bp
from .routes.health import health_bp
from .routes.interviews import interviews_bp
from .routes.pipeline import pipeline_bp
from .routes.public_jobs import public_jobs_bp

# Upload cap for candidate resumes (SPEC 18): 5 MB.
MAX_CONTENT_LENGTH = 5 * 1024 * 1024


def create_app(config: Config | None = None) -> Flask:
    app = Flask(__name__)
    app.config.from_object(config or Config())
    app.config["MAX_CONTENT_LENGTH"] = MAX_CONTENT_LENGTH
    CORS(app, origins=app.config["ALLOWED_ORIGINS"])
    app.register_blueprint(health_bp)
    app.register_blueprint(admin_jobs_bp)
    app.register_blueprint(admin_blueprints_bp)
    app.register_blueprint(public_jobs_bp)
    app.register_blueprint(applications_bp)
    app.register_blueprint(admin_candidates_bp)
    app.register_blueprint(admin_review_bp)
    app.register_blueprint(admin_messages_bp)
    app.register_blueprint(admin_audit_bp)
    app.register_blueprint(interviews_bp)
    app.register_blueprint(pipeline_bp)

    @app.errorhandler(500)
    def _internal_error(_exc):
        # Deterministic body that never echoes internals (no stack trace leak).
        return jsonify({"errors": ["internal server error"]}), 500

    return app
