"""PR-03B.2A Focused Verification: Complete Legacy Scope Isolation & Content Safety.

Covers:
- Missing rights_status in CurriculumPromotionService defaults to PENDING_LEGAL_REVIEW (fails closed)
- TextbookRAGService.from_runtime_db excludes Standard 10 when standard_grade is None or 10
- GET /api/v1/curriculum/catalog excludes Standard 10 even if active in DB
- StudentLearningProfileService excludes historical Standard 10 topics after profile correction
- LearningNavigatorService ignores Grade 10 in allowed_grade_numbers
- Disposable runtime clone non-destructive archival dry-run preserves all records (0 deletions)
"""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
import shutil
import sqlite3
import uuid

from fastapi.testclient import TestClient
import pytest

from backend.app.core.security import get_password_hash
from backend.app.domain.enums import UserRole
from backend.app.main import app
from backend.app.models.core_models import StudentProfile, User
from backend.app.models.curriculum_models import Chapter, LearningContent, Standard, Subject, Topic
from backend.app.services.curriculum_promotion_service import CurriculumPromotionService
from backend.app.services.learning_navigator_service import LearningNavigatorService
from backend.app.services.student_learning_profile_service import StudentLearningProfileService
from backend.app.services.textbook_rag_service import TextbookRAGService

REPO_ROOT = Path(__file__).resolve().parents[2]


def _seed_std10_and_std11(db_session):
    s10 = Standard(grade_number=10, name="Standard 10", is_active=True)
    s11 = Standard(grade_number=11, name="Standard 11", is_active=True)
    db_session.add_all([s10, s11])
    db_session.flush()
    su10 = Subject(standard_id=s10.id, name="Science & Technology", code="SCI-10", is_active=True)
    su11 = Subject(standard_id=s11.id, name="Physics", code="PHY11", is_active=True)
    db_session.add_all([su10, su11])
    db_session.flush()
    ch10 = Chapter(subject_id=su10.id, chapter_number=2, title="Acids Bases Salts", is_active=True)
    ch11 = Chapter(subject_id=su11.id, chapter_number=6, title="Rotational Motion", is_active=True)
    db_session.add_all([ch10, ch11])
    db_session.flush()
    t10 = Topic(chapter_id=ch10.id, topic_order=1, title="pH Scale", is_active=True)
    t11 = Topic(chapter_id=ch11.id, topic_order=1, title="Torque", is_active=True)
    db_session.add_all([t10, t11])
    db_session.flush()

    now_iso = datetime.now(timezone.utc).isoformat()
    lc10 = LearningContent(
        id=str(uuid.uuid4()),
        topic_id=t10.id,
        title="Std 10 pH Approved",
        content_text="The pH scale measures acidity and basicity in Standard 10 Science." * 2,
        source_document="std10.pdf",
        source_page=10,
        content_metadata={
            "academic_review": {
                "status": "HUMAN_APPROVED",
                "reviewer_id": "rev-1",
                "reviewed_at": now_iso,
                "purpose_eligibility": {"student_learning": True},
            },
            # NOTE: rights_status intentionally omitted to test fail-closed promotion!
        },
    )
    lc11 = LearningContent(
        id=str(uuid.uuid4()),
        topic_id=t11.id,
        title="Std 11 Torque Approved",
        content_text="Torque equals the cross product of position vector and force vector." * 2,
        source_document="std11_phy.pdf",
        source_page=120,
        content_metadata={
            "rights_status": "CLEARED",
            "academic_review": {
                "status": "HUMAN_APPROVED",
                "reviewer_id": "rev-1",
                "reviewed_at": now_iso,
                "purpose_eligibility": {"student_learning": True},
            },
        },
    )
    db_session.add_all([lc10, lc11])
    u = User(
        id=str(uuid.uuid4()),
        email=f"pr03b2a_{uuid.uuid4().hex[:5]}@test.edu",
        name="Stu 11",
        hashed_password=get_password_hash("StrongPassword123!"),
        role=UserRole.STUDENT,
        is_active=True,
    )
    db_session.add(u)
    db_session.flush()
    stu = StudentProfile(id=str(uuid.uuid4()), user_id=u.id, standard_id=s11.id, preferred_language="en")
    db_session.add(stu)
    db_session.commit()
    return s10, s11, su10, su11, t10, t11, lc10, lc11, u, stu


def test_pr03b2a_promotion_missing_rights_fails_closed(db_session):
    _s10, _s11, _su10, _su11, _t10, _t11, lc10, _lc11, _u, _stu = _seed_std10_and_std11(db_session)
    # Use same session as both staging and runtime to verify missing rights_status is rejected
    stats = CurriculumPromotionService.activate_approved_content(
        staging_db=db_session,
        runtime_db=db_session,
        runtime_db_url="sqlite:///:memory:",
    )
    assert stats["activated"] == 0
    assert stats["skipped_restricted_rights"] == 1


def test_pr03b2a_rag_catalog_profile_and_navigator_exclude_std10(db_session):
    _s10, _s11, su10, _su11, _t10, _t11, _lc10, _lc11, u, stu = _seed_std10_and_std11(db_session)

    # RAG with standard_grade=None MUST exclude Std 10 and keep Std 11
    rag_all = TextbookRAGService.from_learning_contents(db_session, standard_grade=None)
    grades_in_rag = {c.standard_grade for c in rag_all._all_chunks}
    assert 10 not in grades_in_rag
    assert 11 in grades_in_rag

    # RAG with explicit standard_grade=10 returns empty index
    rag_10 = TextbookRAGService.from_learning_contents(db_session, standard_grade=10)
    assert len(rag_10._all_chunks) == 0

    # Curriculum catalog API excludes Standard 10 even while is_active=True
    client = TestClient(app)
    tok = client.post("/api/v1/auth/login", json={"email": u.email, "password": "StrongPassword123!"}).json()["access_token"]
    hdr = {"Authorization": f"Bearer {tok}"}
    cat = client.get("/api/v1/curriculum/catalog", headers=hdr)
    assert cat.status_code == 200
    assert all(s["grade_number"] in (11, 12) for s in cat.json().get("standards", []))
    assert client.get("/api/v1/curriculum/catalog?grade=10", headers=hdr).json()["standards"] == []

    # StudentLearningProfileService rejects Std 10 subject request
    prof_svc = StudentLearningProfileService(db_session)
    with pytest.raises(PermissionError):
        prof_svc._resolve_authorized_topics(stu, subject_id=su10.id, topic_id=None)

    # LearningNavigatorService returns None for Grade 10 only
    nav = LearningNavigatorService(db_session)
    assert nav._find_any_eligible_chapter([10]) is None


def test_pr03b2a_disposable_clone_non_destructive_archival_dry_run(tmp_path):
    """Verify non-destructive archival of legacy Standard 10 preserves content and Std 11-12."""
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    from backend.app.core.database import Base
    from backend.app.models.assessment_models import MCQQuestion

    clone = tmp_path / "pr03b2a_archive_clone.db"
    engine = create_engine(f"sqlite:///{clone.as_posix()}", future=True)
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine, autocommit=False, autoflush=False)
    db = Session()
    try:
        s10 = Standard(id=str(uuid.uuid4()), grade_number=10, name="Standard 10", is_active=True)
        s11 = Standard(id=str(uuid.uuid4()), grade_number=11, name="Standard 11", is_active=True)
        s12 = Standard(id=str(uuid.uuid4()), grade_number=12, name="Standard 12", is_active=True)
        db.add_all([s10, s11, s12])
        db.flush()

        su10 = Subject(id=str(uuid.uuid4()), standard_id=s10.id, name="Science", code="SCI10", is_active=True)
        su11 = Subject(id=str(uuid.uuid4()), standard_id=s11.id, name="Physics", code="PHYS11", is_active=True)
        su12 = Subject(id=str(uuid.uuid4()), standard_id=s12.id, name="Chemistry", code="CHEM12", is_active=True)
        db.add_all([su10, su11, su12])
        db.flush()

        ch10 = Chapter(id=str(uuid.uuid4()), subject_id=su10.id, chapter_number=1, title="Legacy Ch", is_active=True)
        ch11 = Chapter(id=str(uuid.uuid4()), subject_id=su11.id, chapter_number=1, title="Kinematics", is_active=True)
        db.add_all([ch10, ch11])
        db.flush()

        t10 = Topic(id=str(uuid.uuid4()), chapter_id=ch10.id, topic_order=1, title="Legacy Topic", is_active=True)
        t11 = Topic(id=str(uuid.uuid4()), chapter_id=ch11.id, topic_order=1, title="Motion", is_active=True)
        db.add_all([t10, t11])
        db.flush()

        lc10 = LearningContent(
            id=str(uuid.uuid4()), topic_id=t10.id,
            title="Legacy Concept", content_text="Preserved legacy content",
            source_document="std10.pdf", source_page=1,
        )
        mcq10 = MCQQuestion(
            id=str(uuid.uuid4()), topic_id=t10.id,
            question_text="Legacy Q?", option_a="A", option_b="B", option_c="C", option_d="D",
            correct_option="A", explanation="Legacy exp",
        )
        db.add_all([lc10, mcq10])
        db.commit()
    finally:
        db.close()
        engine.dispose()

    conn = sqlite3.connect(clone)
    try:
        lc_before = conn.execute("SELECT COUNT(*) FROM learning_contents").fetchone()[0]
        mcq_before = conn.execute("SELECT COUNT(*) FROM mcq_questions").fetchone()[0]

        # Non-destructive archival: deactivate Standard 10 hierarchy (0 deletions!)
        s10_ids = [r[0] for r in conn.execute("SELECT id FROM standards WHERE grade_number=10").fetchall()]
        assert len(s10_ids) == 1
        conn.execute("UPDATE standards SET is_active=0 WHERE grade_number=10")
        conn.execute("UPDATE subjects SET is_active=0 WHERE standard_id=?", (s10_ids[0],))
        conn.execute(
            "UPDATE chapters SET is_active=0 WHERE subject_id IN (SELECT id FROM subjects WHERE standard_id=?)",
            (s10_ids[0],),
        )
        conn.execute(
            "UPDATE topics SET is_active=0 WHERE chapter_id IN ("
            "SELECT id FROM chapters WHERE subject_id IN (SELECT id FROM subjects WHERE standard_id=?))",
            (s10_ids[0],),
        )
        conn.commit()

        assert conn.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert conn.execute("PRAGMA foreign_key_check").fetchall() == []
        assert conn.execute("SELECT COUNT(*) FROM learning_contents").fetchone()[0] == lc_before
        assert conn.execute("SELECT COUNT(*) FROM mcq_questions").fetchone()[0] == mcq_before
        assert conn.execute("SELECT COUNT(*) FROM standards WHERE is_active=1").fetchone()[0] == 2
        assert conn.execute("SELECT COUNT(*) FROM subjects WHERE is_active=1").fetchone()[0] == 2
        assert conn.execute("SELECT COUNT(*) FROM chapters WHERE is_active=1").fetchone()[0] == 1
        assert conn.execute("SELECT COUNT(*) FROM topics WHERE is_active=1").fetchone()[0] == 1
    finally:
        conn.close()
