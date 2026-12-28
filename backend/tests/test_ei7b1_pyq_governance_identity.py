"""EI-7B.1 Focused Verification: PYQ Governance, Rights Gating & Canonical Identity.

Covers:
- Fail-closed publication-rights checks (key verification alone never authorizes publication)
  across student PYQ catalog, CBT selection, concept intelligence, and protected diagram assets
- PYQProcessingEngine.reconcile_official_answer_key() fails closed when rights_status is pending
- Canonical paper & question identity independent of topic_id + EN/HI language deduplication
- Fallback single-topic collapse treated as UNMAPPED and excluded from mastery/importance analytics
- Disposable runtime clone non-destructive hygiene check (preserves all 29 unmatched legacy rows)
"""

from __future__ import annotations

from pathlib import Path
import re
import shutil
import sqlite3
import uuid

from fastapi.testclient import TestClient
import pytest

from backend.app.core.security import get_password_hash
from backend.app.domain.enums import UserRole
from backend.app.domain.pyq_identity import (
    build_canonical_paper_identity,
    build_canonical_question_identity,
    deduplicate_language_variants,
    is_question_publication_eligible,
    is_rights_cleared,
)
from backend.app.main import app
from backend.app.models.competitive_models import Examination, ExamPaper, Question, QuestionOption
from backend.app.models.core_models import StudentProfile, User
from backend.app.models.curriculum_models import Chapter, Standard, Subject, Topic
from backend.app.services.chapter_exam_service import ChapterExamService, InsufficientQuestionCapacityError
from backend.app.services.competitive_assessment_service import CompetitiveAssessmentService
from backend.app.services.pyq_concept_intelligence_service import PYQConceptIntelligenceService
from backend.app.services.pyq_processing_engine import DEFAULT_PYQ_ASSETS_ROOT, PYQProcessingEngine

REPO_ROOT = Path(__file__).resolve().parents[2]


def _seed_pyq_fixture(db_session):
    std11 = Standard(grade_number=11, name=f"Std 11 EI7B1 {uuid.uuid4().hex[:4]}", is_active=True)
    db_session.add(std11)
    db_session.flush()
    subj = Subject(standard_id=std11.id, name="Physics", code="PHY11", is_active=True)
    db_session.add(subj)
    db_session.flush()
    ch = Chapter(subject_id=subj.id, chapter_number=1, title="Units", is_active=True)
    db_session.add(ch)
    db_session.flush()
    t1 = Topic(chapter_id=ch.id, topic_order=1, title="Measurement", is_active=True)
    t2 = Topic(chapter_id=ch.id, topic_order=2, title="Dimensions", is_active=True)
    db_session.add_all([t1, t2])
    db_session.flush()

    if not db_session.query(Examination).filter(Examination.code == "NEET_UG").first():
        db_session.add(Examination(code="NEET_UG", name="NEET UG", conducting_body="NTA"))
        db_session.flush()

    paper = ExamPaper(
        id=str(uuid.uuid4()),
        paper_identifier=f"NEET_2021_EI7B1_{uuid.uuid4().hex[:4]}",
        exam_code="NEET_UG",
        exam_year=2021,
        session_or_shift="Booklet M4",
        paper_code="M4",
        total_questions=2,
    )
    db_session.add(paper)
    db_session.flush()

    u_stu = User(
        id=str(uuid.uuid4()),
        email=f"stu_ei7b1_{uuid.uuid4().hex[:4]}@test.edu",
        name="Stu EI7B1",
        hashed_password=get_password_hash("TestPass123!"),
        role=UserRole.STUDENT,
        is_active=True,
    )
    u_rev = User(
        id=str(uuid.uuid4()),
        email=f"rev_ei7b1_{uuid.uuid4().hex[:4]}@test.edu",
        name="Rev EI7B1",
        hashed_password=get_password_hash("TestPass123!"),
        role=UserRole.REVIEWER,
        is_active=True,
    )
    db_session.add_all([u_stu, u_rev])
    db_session.flush()
    stu = StudentProfile(id=str(uuid.uuid4()), user_id=u_stu.id, standard_id=std11.id, preferred_language="en")
    db_session.add(stu)
    db_session.commit()
    return std11, ch, t1, t2, paper, u_stu, u_rev, stu


def test_ei7b1_fail_closed_rights_gate_across_cbt_stats_and_assets(db_session, tmp_path):
    _std, ch, t1, t2, paper, u_stu, u_rev, stu = _seed_pyq_fixture(db_session)

    # Create a real tiny PNG asset in DEFAULT_PYQ_ASSETS_ROOT/ei7b1_test
    asset_dir = DEFAULT_PYQ_ASSETS_ROOT / "ei7b1_test"
    asset_dir.mkdir(parents=True, exist_ok=True)
    asset_file = asset_dir / f"diag_{uuid.uuid4().hex[:6]}.png"
    asset_file.write_bytes(b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR")
    asset_rel = f"ei7b1_test/{asset_file.name}"
    asset_url = f"/api/v1/exams/assets/{asset_rel}"

    try:
        # Question A: key-verified + APPROVED, BUT rights_status=PENDING_LEGAL_REVIEW -> MUST FAIL CLOSED
        q_pending = Question(
            id=str(uuid.uuid4()),
            exam_paper_id=paper.id,
            paper_question_number=1,
            topic_id=t1.id,
            question_type="SCQ",
            question_text="SI unit of force?",
            diagram_asset_url=asset_url,
            correct_answer_raw="A",
            answer_verification_status="VERIFIED",
            eligibility_for_scoring="ELIGIBLE_FOR_SCORING",
            quarantine_status="CLEAN",
            publish_permission="APPROVED",
            rights_status="PENDING_LEGAL_REVIEW",
            content_hash=uuid.uuid4().hex,
        )
        db_session.add(q_pending)
        db_session.flush()
        db_session.add(QuestionOption(id=str(uuid.uuid4()), question_id=q_pending.id, option_key="A", option_text="Newton", is_correct=True, sort_order=0))
        db_session.commit()

        assert is_rights_cleared("PENDING_LEGAL_REVIEW") is False
        assert is_question_publication_eligible(q_pending) is False

        # CBT selection & PYQ paper start must reject rights-pending question
        cexam = ChapterExamService(db_session)
        assert cexam.check_availability(chapter_ids=[ch.id], student_id=stu.id)["eligible_total"] == 0
        with pytest.raises(InsufficientQuestionCapacityError):
            cexam.start_pyq_paper_session(student_id=stu.id, paper_identifier=paper.paper_identifier, simulation=False)

        with pytest.raises(ValueError):
            CompetitiveAssessmentService(db_session).start_assessment_session(student_id=stu.id, exam_code="NEET_UG", paper_id=paper.id)

        # Concept stats must exclude rights-pending question
        stats_before = PYQConceptIntelligenceService(db_session).compute_historical_concept_stats(exam_code="NEET_UG")
        assert stats_before["total_verified_papers_covered"] == 0

        # Protected diagram asset endpoint: STUDENT -> 403, REVIEWER -> 200
        client = TestClient(app)
        stu_login = client.post("/api/v1/auth/login", json={"email": u_stu.email, "password": "TestPass123!"})
        rev_login = client.post("/api/v1/auth/login", json={"email": u_rev.email, "password": "TestPass123!"})
        assert stu_login.status_code == 200, stu_login.text
        assert rev_login.status_code == 200, rev_login.text
        stu_hdr = {"Authorization": f"Bearer {stu_login.json()['access_token']}"}
        rev_hdr = {"Authorization": f"Bearer {rev_login.json()['access_token']}"}
        assert client.get(asset_url, headers=stu_hdr).status_code == 403
        assert client.get(asset_url, headers=rev_hdr).status_code == 200

        # Reconcile official key while rights_status is pending -> publish_permission becomes FORBIDDEN
        PYQProcessingEngine(db_session).reconcile_official_answer_key(
            paper_identifier=paper.paper_identifier,
            key_entries={q_pending.id: {"official_status": "REGULAR", "answer": "A", "evidence": "Official key"}},
            verified_by="reviewer_1",
            policy_version="NTA_NEET_2021",
        )
        db_session.refresh(q_pending)
        assert q_pending.publish_permission == "FORBIDDEN"

        # Once explicitly rights-cleared + APPROVED, student access succeeds
        q_pending.rights_status = "CLEARED"
        q_pending.publish_permission = "APPROVED"
        # Add a second mapped topic question so this isn't a 10-question single-topic fallback
        q_cleared2 = Question(
            id=str(uuid.uuid4()),
            exam_paper_id=paper.id,
            paper_question_number=2,
            topic_id=t2.id,
            question_type="SCQ",
            question_text="Dimensions of velocity?",
            correct_answer_raw="B",
            answer_verification_status="VERIFIED",
            eligibility_for_scoring="ELIGIBLE_FOR_SCORING",
            quarantine_status="CLEAN",
            publish_permission="APPROVED",
            rights_status="CLEARED",
            content_hash=uuid.uuid4().hex,
        )
        db_session.add(q_cleared2)
        db_session.commit()

        assert client.get(asset_url, headers=stu_hdr).status_code == 200
        assert cexam.check_availability(chapter_ids=[ch.id], student_id=stu.id)["eligible_total"] == 2
        stats_after = PYQConceptIntelligenceService(db_session).compute_historical_concept_stats(exam_code="NEET_UG")
        assert stats_after["total_verified_papers_covered"] == 1
    finally:
        if asset_file.exists():
            asset_file.unlink()
        if asset_dir.exists() and not any(asset_dir.iterdir()):
            asset_dir.rmdir()


def test_ei7b1_canonical_identity_and_language_deduplication():
    p_en = build_canonical_paper_identity(exam_code="JEE_ADVANCED", exam_year=2025, session="Annual", shift="Morning", paper_code="P2", exam_date="2025-05-18")
    p_hi = build_canonical_paper_identity(exam_code="JEE_ADVANCED", exam_year=2025, session="Annual", shift="Morning", paper_code="P2", exam_date="2025-05-18")
    assert p_en == p_hi

    q1 = build_canonical_question_identity(
        exam_code="JEE_ADVANCED", exam_year=2025, session="Annual", shift="Morning",
        paper_code="P2", exam_date="2025-05-18", subject_code="PHY", section_code="SEC1", official_question_number=4,
    )
    q_other_shift = build_canonical_question_identity(
        exam_code="JEE_ADVANCED", exam_year=2025, session="Annual", shift="Afternoon",
        paper_code="P2", exam_date="2025-05-18", subject_code="PHY", section_code="SEC1", official_question_number=4,
    )
    assert q1 != q_other_shift

    # Language variants share canonical ID without double-counting
    grouped = deduplicate_language_variants([
        {"exam_code": "JEE_ADVANCED", "exam_year": 2025, "session": "Annual", "shift": "Morning", "paper_code": "P2", "subject": "PHY", "section": "SEC1", "official_question_number": 4, "language": "HI", "stem": "हिंदी"},
        {"exam_code": "JEE_ADVANCED", "exam_year": 2025, "session": "Annual", "shift": "Morning", "paper_code": "P2", "subject": "PHY", "section": "SEC1", "official_question_number": 4, "language": "EN", "stem": "English"},
    ])
    assert len(grouped) == 1
    assert grouped[0]["available_languages"] == ["EN", "HI"]
    assert len(grouped[0]["variants"]) == 2


def test_ei7b1_single_topic_fallback_excluded_as_unmapped(db_session):
    _std, _ch, t1, _t2, paper, _u_stu, _u_rev, stu = _seed_pyq_fixture(db_session)
    for i in range(1, 11):
        db_session.add(
            Question(
                id=str(uuid.uuid4()),
                exam_paper_id=paper.id,
                paper_question_number=i,
                topic_id=t1.id,  # 100% of 10 questions on one fallback topic
                question_type="SCQ",
                question_text=f"Fallback mapped question {i}",
                correct_answer_raw="A",
                answer_verification_status="VERIFIED",
                eligibility_for_scoring="ELIGIBLE_FOR_SCORING",
                quarantine_status="CLEAN",
                publish_permission="APPROVED",
                rights_status="CLEARED",
                content_hash=uuid.uuid4().hex,
            )
        )
    db_session.commit()

    stats = PYQConceptIntelligenceService(db_session).compute_historical_concept_stats(exam_code="NEET_UG")
    assert stats["unmapped_question_count"] == 10
    assert stats["concepts"] == []

    cmap = ChapterExamService(db_session).get_concept_performance_map(student_id=stu.id, allowed_grade_numbers=[11])
    t1_row = next(c for c in cmap["concepts"] if c["topic_id"] == t1.id)
    assert t1_row["verified_pyq_count"] == 0


def test_ei7b1_disposable_runtime_clone_hygiene_preserves_unmatched_legacy(tmp_path):
    src = REPO_ROOT / "data" / "edunavika_runtime.db"
    if not src.exists():
        pytest.skip("data/edunavika_runtime.db not present")

    clone = tmp_path / "ei7b1_runtime_clone.db"
    shutil.copy2(src, clone)
    conn = sqlite3.connect(clone)
    conn.row_factory = sqlite3.Row
    try:
        total_before = conn.execute("SELECT COUNT(*) FROM questions").fetchone()[0]
        p2025 = conn.execute(
            "SELECT paper_identifier, paper_code, source_pdf_path, source_pdf_hash FROM exam_papers WHERE paper_identifier='JEE_ADV_2025_P1_EN'"
        ).fetchone()
        if not p2025:
            pytest.skip("data/edunavika_runtime.db has no seeded JEE_ADV_2025_P1_EN paper")
        assert "2025_2_English.pdf" in p2025["source_pdf_path"]
        assert p2025["source_pdf_hash"] == "bdc7e174f608718a8e409e52bdfee43b22b74be8a01b6291761fdc0adf930bac"

        # Non-destructive plan on clone: supersede ONLY exact/substring-overlap legacy rows
        norm = lambda s: re.sub(r"\s+", " ", (s or "").lower()).strip()
        superseded_ids = []
        retained_unmatched_ids = []
        papers = conn.execute("SELECT id FROM exam_papers WHERE exam_code='JEE_ADVANCED'").fetchall()
        for p in papers:
            qs = conn.execute(
                "SELECT id, question_text, official_status_evidence FROM questions WHERE exam_paper_id=?",
                (p["id"],),
            ).fetchall()
            v2_texts = [norm(q["question_text"]) for q in qs if (q["official_status_evidence"] or "").strip().startswith("{")]
            for q in qs:
                if (q["official_status_evidence"] or "").strip().startswith("{"):
                    continue
                t = norm(q["question_text"])
                if t in v2_texts or any((t[:60] in vt or vt[:60] in t) for vt in v2_texts if len(vt) >= 60):
                    superseded_ids.append(q["id"])
                else:
                    retained_unmatched_ids.append(q["id"])

        for qid in superseded_ids:
            conn.execute("UPDATE questions SET quarantine_status='SUPERSEDED_LEGACY_PARSE' WHERE id=?", (qid,))
        conn.commit()

        # Zero hard deletions, exact 29 unmatched legacy rows preserved for human review
        assert conn.execute("SELECT COUNT(*) FROM questions").fetchone()[0] == total_before
        assert len(superseded_ids) == 228
        assert len(retained_unmatched_ids) == 29
    finally:
        conn.close()
