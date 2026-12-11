"""
Focused tests for Sprint 1 Batch 4 — 2015–2026 PYQ Acquisition Manifest & Idempotent Reconciliation.
"""

from __future__ import annotations

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.app.core.database import Base
from backend.app.models.competitive_models import Question
from backend.app.services.pyq_manifest_service import (
    build_pyq_acquisition_manifest,
    reconcile_verified_neet_2021,
)


def test_pyq_manifest_2015_2026_and_idempotent_neet_2021_reconciliation(tmp_path):
    out_file = tmp_path / "manifest.json"
    manifest = build_pyq_acquisition_manifest(output_path=out_file)
    assert out_file.exists()
    assert manifest["target_period"] == "2015-2026"
    assert manifest["summary"]["total_expected_slots"] == 48
    assert manifest["summary"]["local_pdf_available_slots"] >= 1
    assert manifest["summary"]["missing_slots"] >= 1
    assert manifest["summary"]["official_key_verified_slots"] == 1

    families = {e["exam_family"] for e in manifest["entries"]}
    assert families == {"NEET_UG", "JEE_MAIN", "JEE_ADVANCED"}

    # Isolated DB test for idempotent official key reconciliation
    db_path = tmp_path / "pyq_isolated.db"
    engine = create_engine(f"sqlite:///{db_path}", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    SessionLocal = sessionmaker(bind=engine)

    with SessionLocal() as db:
        first = reconcile_verified_neet_2021(db, limit=15)
        assert first["created"] > 0
        assert first["skipped_duplicates"] == 0
        first_q_count = db.query(Question).count()
        assert first_q_count == first["created"]

        # Second run must not create duplicates
        second = reconcile_verified_neet_2021(db, limit=15)
        assert second["created"] == 0
        assert second["skipped_duplicates"] == first["created"]
        assert db.query(Question).count() == first_q_count
