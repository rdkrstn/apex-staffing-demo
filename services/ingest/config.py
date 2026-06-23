"""Service-local config surface. Thin re-export of shared settings (no extras needed yet)."""
from __future__ import annotations
from packages.db.settings import settings

__all__ = ["settings"]