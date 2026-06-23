"""Make `packages.db` and `services.ingest` importable when running pytest locally."""
from __future__ import annotations
import pathlib
import sys

_REPO_ROOT = pathlib.Path(__file__).resolve().parents[3]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))