"""One-off: apply migration 0006 (least-privilege role + RLS) and (re)set its
password. Connects with the CURRENT (superuser) DATABASE_URL, so run this
once before switching .env over to the app_backend connection string.

    python backend/db/provision_app_role.py

Prints the new app_backend connection string — copy it into backend/.env's
DATABASE_URL by hand. The password is never written to a file.
"""
import os
import secrets
import sys
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

from dotenv import load_dotenv

_MIGRATION = Path(__file__).parent / "migrations" / "0006_app_role_and_rls.sql"


def _app_backend_url(superuser_url: str, password: str) -> str:
    parts = urlsplit(superuser_url)
    host_port = parts.netloc.rsplit("@", 1)[-1]
    netloc = f"app_backend:{password}@{host_port}"
    return urlunsplit((parts.scheme, netloc, parts.path, parts.query, parts.fragment))


def main() -> int:
    load_dotenv(Path(__file__).resolve().parents[1] / ".env")
    superuser_url = os.environ.get("DATABASE_URL")
    if not superuser_url:
        print("DATABASE_URL not set")
        return 1

    import psycopg
    from psycopg import sql as psql

    migration_sql = _MIGRATION.read_text(encoding="utf-8")
    password = secrets.token_urlsafe(24)

    with psycopg.connect(superuser_url, connect_timeout=12, autocommit=True) as conn:
        with conn.cursor() as cur:
            cur.execute(migration_sql)
            # DDL (ALTER ROLE) doesn't accept bind parameters; compose the
            # password as a properly quoted SQL literal instead.
            cur.execute(
                psql.SQL("alter role app_backend with password {}").format(
                    psql.Literal(password)
                )
            )

    print("app_backend role provisioned and RLS policies applied.")
    print("New DATABASE_URL for backend/.env:")
    print(_app_backend_url(superuser_url, password))
    return 0


if __name__ == "__main__":
    sys.exit(main())
