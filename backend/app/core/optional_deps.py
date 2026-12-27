"""Explicit optional dependency boundary helpers (never silently fake capabilities)."""

from __future__ import annotations

import importlib
from types import ModuleType


class PdfDependencyUnavailableError(RuntimeError):
    """Raised when PyMuPDF (pymupdf) cannot be imported or loaded (e.g. AppControl)."""


def is_pymupdf_available() -> bool:
    """Return True if pymupdf imports cleanly, False on ImportError/OSError."""
    try:
        importlib.import_module("pymupdf")
        return True
    except (ImportError, OSError):
        return False


def require_pymupdf() -> ModuleType:
    """Lazily import pymupdf or raise PdfDependencyUnavailableError."""
    try:
        return importlib.import_module("pymupdf")
    except (ImportError, OSError) as exc:
        raise PdfDependencyUnavailableError(
            f"PyMuPDF (pymupdf) is unavailable in this environment: {exc}"
        ) from exc
