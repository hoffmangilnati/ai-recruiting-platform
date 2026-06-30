import os

import sentry_sdk
from flask import Flask, jsonify, request
from flask_cors import CORS
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from sentry_sdk.integrations.flask import FlaskIntegration

from .auth import enforce_admin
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


# Known insecure placeholder values that must never reach production.
_INSECURE_SECRET_KEYS = {"dev-secret", "change-me"}


def _enforce_production_config() -> None:
    """Fail fast at startup if APP_ENV=production keeps insecure defaults.

    Dev/staging (APP_ENV unset or non-production) are unaffected. Reads
    os.environ directly (not Config's class attributes, which are bound once
    at module-import time) so this is re-evaluated on every create_app() call.
    Compares APP_ENV case-insensitively and trimmed so the guard can't be
    bypassed by a stray "Production"/trailing-whitespace value.
    """
    if os.environ.get("APP_ENV", "").strip().lower() != "production":
        return
    secret_key = os.environ.get("SECRET_KEY", "dev-secret")
    if secret_key in _INSECURE_SECRET_KEYS:
        raise RuntimeError("SECRET_KEY must be set to a real value in production")
    allowed_origins = os.environ.get("ALLOWED_ORIGINS", "*")
    if allowed_origins == "*":
        raise RuntimeError("ALLOWED_ORIGINS must be set explicitly in production")
    # The admin gate (auth.py) is the only thing protecting candidate PII on
    # /api/admin/* and /internal/*; leaving it unset would open all of it.
    if not os.environ.get("ADMIN_API_TOKEN"):
        raise RuntimeError("ADMIN_API_TOKEN must be set in production")


def _init_sentry() -> None:
    """No-op without SENTRY_DSN (so dev/tests are unaffected).

    Candidate PII (resumes, names, emails) flows through this app (SPEC 18),
    so request bodies, default PII (IP/cookies), and local variables in stack
    frames must never be sent to Sentry.
    """
    dsn = os.environ.get("SENTRY_DSN")
    if not dsn:
        return
    sentry_sdk.init(
        dsn=dsn,
        integrations=[FlaskIntegration()],
        environment=os.environ.get("APP_ENV", "development"),
        send_default_pii=False,
        max_request_body_size="never",
        include_local_variables=False,
    )


def create_app(config: Config | None = None) -> Flask:
    _enforce_production_config()
    _init_sentry()

    app = Flask(__name__)
    app.config.from_object(config or Config())
    app.config["MAX_CONTENT_LENGTH"] = MAX_CONTENT_LENGTH
    CORS(app, origins=app.config["ALLOWED_ORIGINS"])

    # Rate limiting (SPEC 18). Off by default; enable with RATELIMIT_ENABLED=1.
    # storage_uri defaults to in-memory; point RATELIMIT_STORAGE_URI at Redis for
    # multi-worker production.
    limiter = Limiter(
        key_func=get_remote_address,
        default_limits=["240 per minute", "20 per second"],
        storage_uri=os.environ.get("RATELIMIT_STORAGE_URI", "memory://"),
    )
    limiter.enabled = os.environ.get("RATELIMIT_ENABLED") == "1"
    limiter.init_app(app)

    # Admin gate (SPEC 18): enforced on every /api/admin/* route when
    # ADMIN_API_TOKEN is set (open in dev/tests otherwise). App-level so it never
    # accumulates across create_app() calls.
    @app.before_request
    def _admin_gate():
        # Admin views and the internal orchestration hooks are operator-only.
        if request.path.startswith("/api/admin") or request.path.startswith("/internal"):
            return enforce_admin()
        return None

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
