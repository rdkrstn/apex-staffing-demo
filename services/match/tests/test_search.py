"""Unit tests for the match /search pipeline. All externals are mocked.

Happy path: 3 candidates with multiple signals -> rerank picks winner -> evidence is the
            highest-Qdrant-score signal of the winner; rerank receives the joined documents.
Edge path:  empty query and no-hits both yield an empty list without calling externals.
Name-error path: candidate service failure degrades name to "" without dropping the result.
"""
from __future__ import annotations
import types
from types import SimpleNamespace

import httpx
import pytest

from services.match.main import app as match_app
from services.match.models import MatchResult, SearchRequest
from services.match.ranker import run_search
from fastapi.testclient import TestClient

DIM = 1536
VEC = [0.1] * DIM


def _point(candidate_id: str, raw_text: str, score: float) -> SimpleNamespace:
    return SimpleNamespace(
        payload={"candidate_id": candidate_id, "source": "resume",
                 "raw_text": raw_text, "embedded_at": "2026-06-24T00:00:00Z"},
        score=score,
    )


class _FakeResp:
    def __init__(self, data: dict, status: int = 200):
        self._data = data
        self.status_code = status

    def raise_for_status(self) -> None:
        if self.status_code >= 400:
            raise httpx.HTTPStatusError("err", request=None, response=None)  # type: ignore[arg-type]

    def json(self) -> dict:
        return self._data


class _FakeHttp:
    """Records GETs; returns canned names, raises for unknown candidates."""
    def __init__(self, names: dict[str, str] | None = None):
        self.names = names or {}
        self.requested: list[str] = []

    def get(self, url: str, *_a, **_k):
        cid = url.rsplit("/", 1)[-1]
        self.requested.append(cid)
        if cid in self.names:
            return _FakeResp({"name": self.names[cid]})
        raise httpx.ConnectError("candidate service down")

    def close(self):
        pass


def _fake_embed(text: str) -> list[float]:
    assert text, "embed_one must not be called on empty query"
    return list(VEC)


def _make_rerank(order: list[int], scores: list[float]):
    """Return a recording rerank that yields the given candidate indices/scores."""
    captured: dict = {}

    def _rerank(query: str, documents: list[str], top_n: int | None = None):
        captured["query"] = query
        captured["documents"] = list(documents)
        captured["top_n"] = top_n
        return [{"index": i, "relevance_score": s} for i, s in zip(order, scores)]

    return _rerank, captured


def _app():
    # Reuse the real app from main.py so /health is registered too.
    return match_app


# ---------------------------------------------------------------- happy path
def test_search_happy_path():
    points = [
        _point("c1", "Senior Python backend engineer, 10 years", 0.91),
        _point("c1", "Built FastAPI microservices at scale", 0.72),
        _point("c2", "Full-stack developer, React + Node", 0.85),
        _point("c3", "Data scientist, Python, ML pipelines", 0.60),
    ]
    qdrant = SimpleNamespace(
        search=lambda **kw: points  # ignores kwargs; returns canned points
    )

    rerank_fn, captured = _make_rerank(order=[0, 1], scores=[0.98, 0.80])
    http = _FakeHttp(names={"c1": "Alice Lee", "c2": "Bob Ng"})

    results = run_search(
        query="backend python engineer",
        limit=2,
        qdrant=qdrant,
        embed_fn=_fake_embed,
        rerank_fn=rerank_fn,
        http_client=http,
    )

    # top-2, winner = c1
    assert len(results) == 2
    assert results[0]["candidate_id"] == "c1"
    assert results[0]["name"] == "Alice Lee"
    assert results[0]["score"] == pytest.approx(0.98)
    # evidence_quote = highest-Qdrant-score signal of the winning candidate
    assert results[0]["evidence_quote"] == "Senior Python backend engineer, 10 years"
    assert results[1]["candidate_id"] == "c2"
    assert results[1]["name"] == "Bob Ng"

    # rerank received the joined documents, top_n = limit
    assert captured["top_n"] == 2
    assert captured["query"] == "backend python engineer"
    assert captured["documents"][0] == (
        "Senior Python backend engineer, 10 years | Built FastAPI microservices at scale"
    )
    assert captured["documents"][1] == "Full-stack developer, React + Node"
    assert len(captured["documents"]) == 3  # one doc per candidate


# ---------------------------------------------------------------- edge paths
def test_search_empty_query_returns_empty():
    qdrant = SimpleNamespace(search=lambda **kw: [])
    rerank_fn, _ = _make_rerank(order=[], scores=[])
    embed_calls = {"n": 0}

    def embed_never(text):
        embed_calls["n"] += 1
        return list(VEC)

    results = run_search(
        query="",
        limit=3,
        qdrant=qdrant,
        embed_fn=embed_never,
        rerank_fn=rerank_fn,
        http_client=_FakeHttp(),
    )
    assert results == []
    assert embed_calls["n"] == 0  # early-return before embed


def test_search_no_hits_returns_empty():
    qdrant = SimpleNamespace(search=lambda **kw: [])
    rerank_fn, captured = _make_rerank(order=[], scores=[])
    results = run_search(
        query="nobody matches this",
        limit=3,
        qdrant=qdrant,
        embed_fn=_fake_embed,
        rerank_fn=rerank_fn,
        http_client=_FakeHttp(),
    )
    assert results == []
    # rerank must not be called with documents when there are no candidates
    assert captured.get("documents") is None or captured["documents"] == []


def test_search_candidate_service_error_degrades_name():
    points = [_point("c9", "Lone signal candidate", 0.88)]
    qdrant = SimpleNamespace(search=lambda **kw: points)
    rerank_fn, _ = _make_rerank(order=[0], scores=[0.95])
    http = _FakeHttp(names={})  # c9 not in names -> raises ConnectError

    results = run_search(
        query="someone",
        limit=1,
        qdrant=qdrant,
        embed_fn=_fake_embed,
        rerank_fn=rerank_fn,
        http_client=http,
    )
    assert len(results) == 1
    assert results[0]["candidate_id"] == "c9"
    assert results[0]["name"] == ""          # degraded, not dropped
    assert results[0]["evidence_quote"] == "Lone signal candidate"
    assert results[0]["score"] == pytest.approx(0.95)


# ---------------------------------------------------------------- endpoint shape
def test_search_endpoint_via_test_client(monkeypatch):
    """End-to-end through FastAPI with all externals monkeypatched at the router module."""
    points = [
        _point("c1", "Senior Python backend engineer, 10 years", 0.91),
        _point("c1", "Built FastAPI microservices at scale", 0.72),
        _point("c2", "Full-stack developer, React + Node", 0.85),
    ]

    monkeypatch.setattr("services.match.router.get_qdrant",
                       lambda: SimpleNamespace(search=lambda **kw: points))
    monkeypatch.setattr("services.match.router.embed_one", _fake_embed)
    rerank_fn, _ = _make_rerank(order=[0, 1], scores=[0.98, 0.80])
    monkeypatch.setattr("services.match.router.rerank", rerank_fn)

    class _CtxHttp:
        def __enter__(self): return _FakeHttp(names={"c1": "Alice Lee", "c2": "Bob Ng"})
        def __exit__(self, *a): return False
    monkeypatch.setattr("services.match.router.httpx.Client", lambda **kw: _CtxHttp())

    client = TestClient(_app())
    resp = client.post("/search", json={"query": "backend python", "limit": 2})
    assert resp.status_code == 200
    body = resp.json()
    assert isinstance(body, list) and len(body) == 2
    assert set(body[0].keys()) == {"candidate_id", "name", "score", "evidence_quote"}
    assert body[0]["candidate_id"] == "c1"
    assert body[0]["evidence_quote"] == "Senior Python backend engineer, 10 years"

    # /health
    hresp = client.get("/health")
    assert hresp.json() == {"status": "ok", "service": "match"}


def test_models_validate():
    req = SearchRequest(query="x")
    assert req.limit == 3
    m = MatchResult(candidate_id="c1", name="n", score=0.5, evidence_quote="q")
    assert m.candidate_id == "c1"