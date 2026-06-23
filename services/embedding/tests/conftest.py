"""Make `packages.db` and `services.embedding` importable when running pytest locally.

The repo-root conftest already handles sys.path, but we keep this for symmetry with
sibling services and in case tests are invoked from within this directory.
"""
from __future__ import annotations
import pathlib
import sys

_REPO_ROOT = pathlib.Path(__file__).resolve().parents[3]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))