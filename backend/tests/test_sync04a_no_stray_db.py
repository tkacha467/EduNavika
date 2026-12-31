"""SYNC-04A: Regression tests proving no stray root edunavika.db can be created."""

from __future__ import annotations

from pathlib import Path

import pytest
from sqlalchemy import create_engine, text

REPO_ROOT = Path(__file__).resolve().parents[2]


def test_pre_connect_guard_blocks_stray_edunavika_db_creation() -> None:
    stray = REPO_ROOT / "edunavika.db"
    existed_before = stray.exists()
    for url in (
        "sqlite:///edunavika.db",
        "sqlite:///./edunavika.db",
        "sqlite:///file:edunavika.db?uri=true",
    ):
        eng = create_engine(url, connect_args={"check_same_thread": False}, future=True)
        try:
            with pytest.raises(RuntimeError, match="DATABASE ISOLATION VIOLATION"):
                with eng.connect() as conn:
                    conn.execute(text("SELECT 1"))
        finally:
            eng.dispose()
    assert stray.exists() == existed_before, "Pre-connect guard must prevent creating a 0-byte edunavika.db"
