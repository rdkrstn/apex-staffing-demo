"""TDD red-green-refactor for the candidate service endpoints.

Postgres is mocked end-to-end: `services.candidate.repository.connect` is patched
with a fake contextmanager that yields a MagicMock cursor. `fetchone`/`fetchall`
return canned rows; `execute` records SQL so assertions can verify parameterized
upsert (ON CONFLICT) and signal insert statements. No live DB is touched.
"""
from __future__ import annotations
from contextlib import contextmanager
from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient


# ---- helpers ----------------------------------------------------------------

class FakeCursor:
    """Minimal stand-in for a psycopg cursor. Records executed SQL + params."""

    def __init__(self, fetchone_seq=None, fetchall_rows=None):
        # fetchone_seq: list of rows returned in successive fetchone() calls.
        # fetchall_rows: single list returned by fetchall().
        self._fetchone_seq = list(fetchone_seq) if fetchone_seq else []
        self._fetchall_rows = fetchall_rows if fetchall_rows is not None else []
        self.executed: list[tuple[str, tuple]] = []
        self.fetchone_calls = 0

    def execute(self, sql, params=()):
        self.executed.append((sql, params))

    def fetchone(self):
        self.fetchone_calls += 1
        if self._fetchone_seq:
            return self._fetchone_seq.pop(0)
        return None

    def fetchall(self):
        return list(self._fetchall_rows)


def make_fake_connect(fetchone_seq=None, fetchall_rows=None):
    """Build a fake `connect` contextmanager factory returning a FakeCursor.

    Each call to the returned fake_connect() yields a NEW FakeCursor seeded from
    copies of the provided canned rows, so multiple repo calls in one request
    get independent cursors. Records all cursors created on `.cursors`.
    """
    cursors: list[FakeCursor] = []

    @contextmanager
    def fake_connect():
        cur = FakeCursor(
            fetchone_seq=list(fetchone_seq) if fetchone_seq else None,
            fetchall_rows=list(fetchall_rows) if fetchall_rows else [],
        )
        cursors.append(cur)
        yield cur

    fake_connect.cursors = cursors
    return fake_connect


@pytest.fixture()
def client():
    """TestClient with the lifespan's init_schema() patched out (no live DB)."""
    with patch("services.candidate.main.init_schema"):
        from services.candidate.main import app
        with TestClient(app) as c:
            yield c


# ---- POST /candidates -------------------------------------------------------

def test_upsert_candidate_insert_returns_201(client):
    """Fresh candidate -> 201 with echoed fields; SQL uses ON CONFLICT + parameterized params."""
    fake = make_fake_connect(fetchone_seq=[("c-1", "Ada", "backend", True)])
    with patch("services.candidate.repository.connect", fake):
        r = client.post("/candidates", json={"candidate_id": "c-1", "name": "Ada", "role_target": "backend"})

    assert r.status_code == 201
    body = r.json()
    assert body == {"candidate_id": "c-1", "name": "Ada", "role_target": "backend"}

    sql, params = fake.cursors[0].executed[0]
    assert "INSERT INTO candidates" in sql
    assert "ON CONFLICT (candidate_id) DO UPDATE" in sql
    assert "EXCLUDED.name" in sql and "EXCLUDED.role_target" in sql
    assert params == ("c-1", "Ada", "backend")


def test_upsert_candidate_update_returns_200(client):
    """Existing candidate -> 200 (was_inserted False)."""
    fake = make_fake_connect(fetchone_seq=[("c-1", "Ada Lovelace", "staff eng", False)])
    with patch("services.candidate.repository.connect", fake):
        r = client.post(
            "/candidates",
            json={"candidate_id": "c-1", "name": "Ada Lovelace", "role_target": "staff eng"},
        )

    assert r.status_code == 200
    assert r.json() == {"candidate_id": "c-1", "name": "Ada Lovelace", "role_target": "staff eng"}


def test_upsert_candidate_missing_id_returns_422(client):
    """Missing candidate_id -> pydantic 422; no SQL executed."""
    fake = make_fake_connect()
    with patch("services.candidate.repository.connect", fake):
        r = client.post("/candidates", json={"name": "Ada"})
    assert r.status_code == 422
    assert fake.cursors == []


# ---- GET /candidates/{id} ---------------------------------------------------

def test_get_candidate_returns_candidate_and_signals(client):
    """Found candidate -> 200 with candidate fields + ordered signals list."""
    # repo.get_candidate -> one row; repo.list_signals -> called on a SEPARATE
    # connect() invocation, so we need two cursors. Patch side_effect to return
    # a fresh fake per call.
    cand_row = ("c-2", "Grace", "platform")
    sig_rows = [
        (1, "resume", "built a compiler", "2026-06-24T10:00:00+00:00"),
        (2, "github", "10k stars repo", "2026-06-24T11:00:00+00:00"),
    ]

    seq = [
        make_fake_connect(fetchone_seq=[cand_row]),  # get_candidate
        make_fake_connect(fetchall_rows=sig_rows),    # list_signals
    ]

    def fake_connect_factory():
        return seq.pop(0)()  # pop the fake, call it to get its contextmanager

    with patch("services.candidate.repository.connect", side_effect=fake_connect_factory):
        r = client.get("/candidates/c-2")

    assert r.status_code == 200
    body = r.json()
    assert body["candidate_id"] == "c-2"
    assert body["name"] == "Grace"
    assert body["role_target"] == "platform"
    assert len(body["signals"]) == 2
    assert body["signals"][0] == {
        "id": 1, "source": "resume", "raw_text": "built a compiler",
        "created_at": "2026-06-24T10:00:00Z",
    }


def test_get_candidate_404_when_missing(client):
    """No candidate row -> 404; list_signals never reached."""
    seq = [
        make_fake_connect(fetchone_seq=[None]),  # get_candidate -> None
        make_fake_connect(),                       # list_signals (should not be called)
    ]

    def fake_connect_factory():
        return seq.pop(0)()

    with patch("services.candidate.repository.connect", side_effect=fake_connect_factory):
        r = client.get("/candidates/does-not-exist")

    assert r.status_code == 404
    assert r.json()["detail"] == "candidate not found"


# ---- POST /candidates/{id}/signals ------------------------------------------

def test_add_signal_returns_201_with_id(client):
    """Candidate exists -> insert signal -> 201 {"id": <bigint>}."""
    # add_signal does SELECT 1 (fetchone -> (1,)) then INSERT ... RETURNING id (fetchone -> (42,))
    fake = make_fake_connect(fetchone_seq=[(1,), (42,)])
    with patch("services.candidate.repository.connect", fake):
        r = client.post(
            "/candidates/c-3/signals",
            json={"source": "resume", "raw_text": "5y Python, FastAPI"},
        )

    assert r.status_code == 201
    assert r.json() == {"id": 42}

    executed = fake.cursors[0].executed
    assert len(executed) == 2
    assert "SELECT 1 FROM candidates" in executed[0][0]
    assert executed[0][1] == ("c-3",)
    assert "INSERT INTO signals" in executed[1][0]
    assert executed[1][1] == ("c-3", "resume", "5y Python, FastAPI")


def test_add_signal_404_when_candidate_missing(client):
    """Candidate missing -> 404, no INSERT executed."""
    fake = make_fake_connect(fetchone_seq=[None])  # SELECT 1 -> None
    with patch("services.candidate.repository.connect", fake):
        r = client.post(
            "/candidates/nope/signals",
            json={"source": "resume", "raw_text": "text"},
        )

    assert r.status_code == 404
    assert r.json()["detail"] == "candidate not found"
    executed = fake.cursors[0].executed
    assert len(executed) == 1  # only the existence SELECT, no INSERT
    assert "INSERT INTO signals" not in executed[0][0]


def test_add_signal_empty_raw_text_returns_422(client):
    """Empty raw_text -> pydantic 422; no SQL executed."""
    fake = make_fake_connect()
    with patch("services.candidate.repository.connect", fake):
        r = client.post("/candidates/c-3/signals", json={"raw_text": ""})
    assert r.status_code == 422
    assert fake.cursors == []


# ---- health -----------------------------------------------------------------

def test_health_endpoint(client):
    """GET /health -> 200 {"status":"ok","service":"candidate"}."""
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok", "service": "candidate"}