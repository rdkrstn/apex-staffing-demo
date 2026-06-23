"""Repo-root pytest conftest. Ensures `packages.db.*` and `services.*` are importable
from any test invocation, so per-service conftests don't need to repeat this."""
import sys, pathlib

_ROOT = str(pathlib.Path(__file__).resolve().parent)
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)