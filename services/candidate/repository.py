"""Postgres persistence layer for candidates and signals.

All SQL is parameterized — user input never reaches the query string. Each public
function opens its own short-lived connection via `packages.db.postgres.connect`
(a contextmanager that yields a cursor and commits on clean exit).
"""
from __future__ import annotations
from typing import Any

from packages.db.postgres import connect


def upsert_candidate(
    candidate_id: str, name: str, role_target: str | None
) -> tuple[str, str, str | None, bool]:
    """Idempotent insert-or-update. Returns (candidate_id, name, role_target, was_inserted).

    Uses the `xmax = 0` Postgres idiom to distinguish a fresh insert from an update
    on the same row returned by INSERT ... ON CONFLICT DO UPDATE.
    """
    with connect() as cur:
        cur.execute(
            """
            INSERT INTO candidates (candidate_id, name, role_target)
            VALUES (%s, %s, %s)
            ON CONFLICT (candidate_id) DO UPDATE
            SET name = EXCLUDED.name, role_target = EXCLUDED.role_target
            RETURNING candidate_id, name, role_target, (xmax = 0) AS was_inserted
            """,
            (candidate_id, name, role_target),
        )
        row = cur.fetchone()
    return (row[0], row[1], row[2], bool(row[3]))


def get_candidate(candidate_id: str) -> tuple[str, str, str | None] | None:
    with connect() as cur:
        cur.execute(
            "SELECT candidate_id, name, role_target FROM candidates WHERE candidate_id = %s",
            (candidate_id,),
        )
        return cur.fetchone()


def list_signals(candidate_id: str) -> list[tuple[int, str | None, str, Any]]:
    with connect() as cur:
        cur.execute(
            "SELECT id, source, raw_text, created_at "
            "FROM signals WHERE candidate_id = %s ORDER BY created_at",
            (candidate_id,),
        )
        return cur.fetchall()


def add_signal(candidate_id: str, source: str | None, raw_text: str) -> int | None:
    """Insert a signal row in the same transaction as the candidate existence check.

    Returns the new signal id, or None if the candidate does not exist (FK would
    otherwise violation). Single transaction => no race between check and insert.
    """
    with connect() as cur:
        cur.execute(
            "SELECT 1 FROM candidates WHERE candidate_id = %s", (candidate_id,)
        )
        if cur.fetchone() is None:
            return None
        cur.execute(
            "INSERT INTO signals (candidate_id, source, raw_text) "
            "VALUES (%s, %s, %s) RETURNING id",
            (candidate_id, source, raw_text),
        )
        return int(cur.fetchone()[0])