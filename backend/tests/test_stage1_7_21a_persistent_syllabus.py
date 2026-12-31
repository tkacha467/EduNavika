"""
Stage 1.7.21A: 3-Level Automated Tests for Persistent Syllabus Storage,
Domain Boundaries, Question Eligibility, and API Integration.
Uses isolated tmp SQLite databases only — zero protected DB modifications.
"""

from __future__ import annotations

from pathlib import Path
import sqlite3
import uuid

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker

from backend.app.core.database import Base, get_db
from backend.app.domain.question_eligibility import (
    QuestionPurpose,
    filter_eligible_questions,
)
from backend.app.domain.syllabus_mapping import is_subject_eligible_for_exam
from backend.app.main import app
from backend.app.models import Chapter, Standard, Subject, Topic
from backend.app.models.syllabus_models import (
    SyllabusCurriculumMappingRecord,
    SyllabusUnitRecord,
    SyllabusVersionRecord,
)


def _sqlite_fk_engine(db_file: Path):
    eng = create_engine(f"sqlite:///{db_file.as_posix()}", connect_args={"check_same_thread": False})

    @event.listens_for(eng, "connect")
    def _fk_on(dbapi_conn, _rec):
        cur = dbapi_conn.cursor()
        cur.execute("PRAGMA foreign_keys=ON")
        cur.close()

    Base.metadata.create_all(bind=eng)
    return eng


def test_level1_domain_boundaries_and_eligibility() -> None:
    assert is_subject_eligible_for_exam("JEE_MAIN", "Physics") is True
    assert is_subject_eligible_for_exam("JEE_MAIN", "Biology") is False
    assert is_subject_eligible_for_exam("NEET_UG", "Biology") is True
    assert is_subject_eligible_for_exam("NEET_UG", "Mathematics") is False

    records = [
        {
            "id": "q_pending",
            "question_type": "SCQ",
            "exam_paper_id": "ep",
            "topic_id": "tp",
            "answer_verification_status": "VERIFIED",
            "quarantine_status": "CLEAN",
            "rights_status": "PENDING_LEGAL_REVIEW",
            "publish_permission": "APPROVED",
            "scoring_policy_version": "v1",
        },
        {
            "id": "q_ok",
            "question_type": "NUMERICAL",
            "exam_paper_id": "ep",
            "topic_id": "tp",
            "answer_verification_status": "VERIFIED",
            "quarantine_status": "CLEAN",
            "rights_status": "RIGHTS_CLEARED",
            "publish_permission": "APPROVED",
            "scoring_policy_version": "v1",
        },
    ]
    assert [r["id"] for r in filter_eligible_questions(records, QuestionPurpose.SCORED_EXAM)] == ["q_ok"]
    assert len(filter_eligible_questions(records, QuestionPurpose.REVIEWER_INSPECTION, reviewer_authorized=True)) == 2


def test_level2_persistent_schema_uniqueness_fk_and_rollback(tmp_path: Path) -> None:
    db_file = tmp_path / "syl_persist.db"
    eng = _sqlite_fk_engine(db_file)
    Session = sessionmaker(bind=eng)
    try:
        with Session() as db:
            std = Standard(id=str(uuid.uuid4()), grade_number=11, name="Standard 11", is_active=True)
            subj = Subject(id=str(uuid.uuid4()), standard_id=std.id, code="PHY11", name="Physics", is_active=True)
            ch = Chapter(id=str(uuid.uuid4()), subject_id=subj.id, chapter_number=1, title="Laws", is_active=True)
            tp = Topic(id=str(uuid.uuid4()), chapter_id=ch.id, topic_order=1, title="Newton's Laws", is_active=True)
            db.add_all([std, subj, ch, tp])
            db.flush()

            v27 = SyllabusVersionRecord(
                id="ver_jm_2027",
                exam_code="JEE_MAIN",
                effective_year=2027,
                version_label="NTA_2027",
                source_asset_id="asset_test",
                issuing_authority="NTA",
            )
            db.add(v27)
            db.flush()

            unit = SyllabusUnitRecord(
                id="unit_1",
                version_id=v27.id,
                official_subject="Physics",
                unit_title="Unit 1",
                topic_title="Newton's Laws",
                normalized_topic="newton s laws",
                source_page=2,
                evidence_ref="fixture:p2",
                extraction_status="VERIFIED",
            )
            db.add(unit)
            db.flush()

            mapping = SyllabusCurriculumMappingRecord(
                id="map_1",
                syllabus_unit_id=unit.id,
                curriculum_topic_id=tp.id,
                relationship="EXACT_MATCH",
                inclusion_status="ACTIVE",
                mapping_method="DETERMINISTIC_EXACT_OR_ALIAS",
                verification_status="MACHINE_MAPPED_UNREVIEWED",
                reviewer_status="PENDING",
                evidence_ref="fixture:p2",
                rationale="Exact normalized match",
            )
            db.add(mapping)
            db.commit()

            # Duplicate version identity MUST fail unique constraint
            db.add(
                SyllabusVersionRecord(
                    id="ver_jm_2027_dup",
                    exam_code="JEE_MAIN",
                    effective_year=2027,
                    version_label="NTA_2027",
                    source_asset_id="asset_test_2",
                    issuing_authority="NTA",
                )
            )
            with pytest.raises(IntegrityError):
                db.commit()
            db.rollback()

            # Verify valid row survived rollback cleanly
            assert db.query(SyllabusVersionRecord).count() == 1
            assert db.query(SyllabusUnitRecord).count() == 1
            assert db.query(SyllabusCurriculumMappingRecord).count() == 1

        c = sqlite3.connect(str(db_file))
        assert c.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert len(c.execute("PRAGMA foreign_key_check").fetchall()) == 0
        c.close()
    finally:
        eng.dispose()


def test_level3_api_general_vs_missing_exam_mapping(tmp_path: Path) -> None:
    db_file = tmp_path / "syl_api.db"
    eng = _sqlite_fk_engine(db_file)
    Session = sessionmaker(bind=eng)
    with Session() as db:
        std = Standard(id=str(uuid.uuid4()), grade_number=11, name="Standard 11", is_active=True)
        subj = Subject(id=str(uuid.uuid4()), standard_id=std.id, code="PHY11", name="Physics", is_active=True)
        ch = Chapter(id=str(uuid.uuid4()), subject_id=subj.id, chapter_number=1, title="Motion", is_active=True)
        tp = Topic(id=str(uuid.uuid4()), chapter_id=ch.id, topic_order=1, title="Kinematics", is_active=True)
        db.add_all([std, subj, ch, tp])
        db.commit()

    def _ov():
        s = Session()
        try:
            yield s
        finally:
            s.close()

    app.dependency_overrides[get_db] = _ov
    client = TestClient(app)
    try:
        r_gen = client.get("/api/v1/curriculum/hierarchy?grade=11")
        assert r_gen.status_code == 200
        assert r_gen.json()["total_subjects"] == 1

        # Must NOT silently fall back to unfiltered curriculum when exam_topics is empty
        r_jm = client.get("/api/v1/curriculum/hierarchy?grade=11&exam_code=JEE_MAIN")
        assert r_jm.status_code == 200
        assert r_jm.json()["total_subjects"] == 0
    finally:
        app.dependency_overrides.pop(get_db, None)
        eng.dispose()
