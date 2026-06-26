"""Quick live-DB check: connect via DATABASE_URL and list public tables.

    python backend/db/verify_connection.py

Reads backend/.env. Used to confirm the Supabase schema is applied and the
connection string works from this machine.
"""
import os
import sys
from pathlib import Path

from dotenv import load_dotenv


def main() -> int:
    load_dotenv(Path(__file__).resolve().parents[1] / ".env")
    url = os.environ.get("DATABASE_URL")
    if not url:
        print("DATABASE_URL not set")
        return 1
    import psycopg

    with psycopg.connect(url, connect_timeout=12) as conn:
        with conn.cursor() as cur:
            cur.execute(
                "select table_name from information_schema.tables "
                "where table_schema = 'public' order by table_name"
            )
            tables = [r[0] for r in cur.fetchall()]
    print(f"connected OK — {len(tables)} tables:")
    print(", ".join(tables))
    return 0


if __name__ == "__main__":
    sys.exit(main())
