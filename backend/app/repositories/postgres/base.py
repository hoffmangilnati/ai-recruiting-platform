"""Shared helpers for the Postgres-backed repositories (SPEC 5.1, 11, 19).

These repositories mirror the in-memory repositories under ``app/repositories``
and return the same frozen domain dataclasses, so a service can swap one for the
other transparently. The helpers here normalise values read back from psycopg
(numeric -> float, timestamptz -> ISO string) and adapt string ids to native
``uuid.UUID`` objects for parameterised queries.
"""
import uuid


def to_iso(value):
    """Return a timestamptz read from the DB as an ISO 8601 string (or None).

    psycopg returns ``datetime`` for timestamptz columns; the domain dataclasses
    carry timestamps as ISO strings.
    """
    if value is None:
        return None
    if isinstance(value, str):
        return value
    return value.isoformat()


def to_float(value):
    """Return a numeric column read from the DB as a float (or None).

    psycopg returns ``Decimal`` for numeric columns; the dataclasses use float.
    """
    if value is None:
        return None
    return float(value)


def as_uuid(value):
    """Adapt a string id to a psycopg-native UUID so it binds to a uuid column.

    psycopg v3 sends a Python ``str`` as ``text`` and PostgreSQL will not
    implicitly cast ``text`` to ``uuid``; passing a ``uuid.UUID`` avoids the
    "operator does not exist: uuid = text" error. ``None`` passes through.
    """
    if value is None:
        return None
    if isinstance(value, uuid.UUID):
        return value
    return uuid.UUID(str(value))


def maybe_uuid(value):
    """Like ``as_uuid`` but returns None when the value is not a valid UUID.

    Used for free-form ids (e.g. an ``admin_id`` that tests may set to a plain
    string) bound to a uuid column that must store NULL rather than fail.
    """
    if value is None:
        return None
    if isinstance(value, uuid.UUID):
        return value
    try:
        return uuid.UUID(str(value))
    except (ValueError, TypeError, AttributeError):
        return None
