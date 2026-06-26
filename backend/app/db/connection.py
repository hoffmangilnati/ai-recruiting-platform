"""Postgres / Supabase connection seam (SPEC 5.1, 11, 19).

A psycopg connection built from ``DATABASE_URL`` (the Supabase Postgres
connection string). Until the database is provisioned ``DATABASE_URL`` is unset
and the app keeps using the in-memory repositories — ``is_configured()`` is the
switch the repository factory reads. psycopg is imported lazily so the backend
runs (and the whole test suite passes) without the driver installed.
"""
import os


def database_url() -> str | None:
    return os.environ.get("DATABASE_URL") or None


def is_configured() -> bool:
    """True when a real Postgres/Supabase database is configured."""
    return database_url() is not None


def get_connection():
    """Open a new psycopg connection to the configured database.

    Raises RuntimeError when DATABASE_URL is unset (callers should gate on
    ``is_configured()`` / use the repository factory instead of calling this
    directly).
    """
    url = database_url()
    if not url:
        raise RuntimeError("DATABASE_URL is not configured")
    import psycopg  # lazy: only required once a real database is wired in

    return psycopg.connect(url)
