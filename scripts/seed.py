"""Seed the running stack from data/seed/candidates.json (+ optional resumes.json).

For each candidate: POST /candidates to candidate:8001, then POST each testimonial
signal to ingest:8002 with source="seed". If data/seed/resumes.json exists, each of
its resume bullets is POSTed with source="resume" (synthetic-resume corpus).

Re-running is safe: candidate upsert is ON CONFLICT (idempotent) and Qdrant point ids
are uuid5(candidate_id + signal_text), so duplicate signals overwrite, not multiply.

Usage: python scripts/seed.py  (expects services up on localhost ports)
"""
from __future__ import annotations
import json, pathlib, sys
import httpx

HERE = pathlib.Path(__file__).resolve().parent.parent
CANDIDATES_URL = "http://localhost:8001/candidates"
INGEST_URL = "http://localhost:8002/webhook"


def main() -> int:
    data = json.loads((HERE / "data/seed/candidates.json").read_text())
    resumes_path = HERE / "data/seed/resumes.json"
    resumes = {r["candidate_id"]: r["resume"] for r in json.loads(resumes_path.read_text())} if resumes_path.exists() else {}

    n_cand = n_sig = n_resume = 0
    with httpx.Client(timeout=15.0) as c:
        for cand in data:
            r = c.post(CANDIDATES_URL, json={
                "candidate_id": cand["candidate_id"],
                "name": cand["name"],
                "role_target": cand["role_target"],
            })
            if r.status_code not in (201, 200, 409):
                print(f"candidate {cand['candidate_id']} -> {r.status_code}: {r.text}", file=sys.stderr)
                continue
            n_cand += 1
            for sig in cand["signals"]:
                r = c.post(INGEST_URL, json={
                    "candidate_id": cand["candidate_id"],
                    "signal": sig,
                    "source": "seed",
                })
                if r.status_code != 202:
                    print(f"signal {cand['candidate_id']} -> {r.status_code}: {r.text}", file=sys.stderr)
                    continue
                n_sig += 1
            for bullet in resumes.get(cand["candidate_id"], []):
                r = c.post(INGEST_URL, json={
                    "candidate_id": cand["candidate_id"],
                    "signal": bullet,
                    "source": "resume",
                })
                if r.status_code != 202:
                    print(f"resume {cand['candidate_id']} -> {r.status_code}: {r.text}", file=sys.stderr)
                    continue
                n_resume += 1
    print(f"seeded {n_cand} candidates, {n_sig} testimonial signals, {n_resume} resume signals")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())