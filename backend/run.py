"""Local dev runner. Loads backend/.env, binds to localhost, debug off by default.

For anything reachable, serve the production entrypoint instead: `gunicorn
wsgi:app`. The Werkzeug debugger is only enabled when FLASK_DEBUG=1 (never set
that on a reachable host — it exposes an RCE console).
"""
import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent / ".env")

from app import create_app  # noqa: E402 — after load_dotenv (factory reads env)

app = create_app()

if __name__ == "__main__":
    app.run(
        host="127.0.0.1",
        port=5000,
        debug=os.environ.get("FLASK_DEBUG") == "1",
    )
