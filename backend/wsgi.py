"""WSGI / dev entrypoint: load backend/.env, then build the Flask app.

Loading .env BEFORE importing the app is essential: the repository factory reads
DATABASE_URL when the service singletons are constructed at import time, so the
app uses the Postgres repositories when DATABASE_URL is set (in-memory otherwise).
Run locally with `python backend/wsgi.py`, or serve `wsgi:app` with gunicorn.
"""
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent / ".env")

from app import create_app  # noqa: E402 — must import after load_dotenv

app = create_app()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
