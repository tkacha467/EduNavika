"""
Sprint 6A: Unified Content Coverage Intelligence, Controlled Activation,
Academic Review Prioritization & Protected DB Isolation Tests.
"""

from __future__ import annotations

import hashlib
from pathlib import Path
import uuid

import pytest

from backend.app.domain.enums import ContentType, OptionKey, QuestionDifficulty, QuestionStatus
from backend.app.models.assessment_models import MCQQuestion
from backend.app.models.curriculum_models import Chapter, LearningContent, Standard, Subject, Topic
from backend.app.services.academic_review_service import AcademicReviewService
from backend.app.services.curriculum_promotion_service import CurriculumPromotionService


REPO_ROOT = Path(__file__).resolve().parents[2]
KNOWN_HISTORICAL_SHA256S = {
    "993F218F5BF15FDCFB2A9F3BFD19B4DEBB4F77D94EB9C35490BC09894F70AF4C",
    "AA32CC3F9CA793CB616A368821ABF470E5F7AB7E25DB20E23AB44ABB53E9BDFB",
}


def test_chapter_readiness_distinguishes_independent_eligibility_states(db_session, seed_data):
    ch = seed_data["chapter"]
    topic = seed_data["topic"]

    # 1. Structure only
    r0 = CurriculumPromotionService.compute_chapter_readiness(db_session, ch)
    assert r0["readiness_flags"] == ["STRUCTURE_ONLY"]
    assert r0["approved_learning_content_count"] == 0

    # 2. Pending / rejected content -> REVIEW_REQUIRED + PUBLICATION_RESTRICTED
    lc_pend = LearningContent(
        id=str(uuid.uuid4()),
        topic_id=topic.id,
        content_type=list(ContentType)[0],
        title="Pending Section",
        content_text="Pending text",
        source_document="Std-10.pdf",
        source_page=2,
        content_metadata={"academic_review": {"status": "PENDING_ACADEMIC_REVIEW", "purpose_eligibility": {"student_learning": False}}},
    )
    lc_rej = LearningContent(
        id=str(uuid.uuid4()),
        topic_id=topic.id,
        content_type=list(ContentType)[0],
        title="Rejected Section",
        content_text="Rejected text",
        source_document="Std-10.pdf",
        source_page=3,
        content_metadata={"academic_review": {"status": "REJECTED", "purpose_eligibility": {"student_learning": False}}},
    )
    db_session.add_all([lc_pend, lc_rej])
    db_session.commit()

    r1 = CurriculumPromotionService.compute_chapter_readiness(db_session, ch, staged_content_count=2)
    assert "REVIEW_REQUIRED" in r1["readiness_flags"]
    assert "PUBLICATION_RESTRICTED" in r1["readiness_flags"]
    assert "LEARNING_AVAILABLE" not in r1["readiness_flags"]

    # 3. Approved LearningContent + Published Practice + Formal Assessment item
    lc_ok = LearningContent(
        id=str(uuid.uuid4()),
        topic_id=topic.id,
        content_type=list(ContentType)[0],
        title="Approved Section",
        content_text="Approved explanation",
        source_document="Std-10.pdf",
        source_page=4,
        content_metadata={"academic_review": {"status": "HUMAN_APPROVED", "purpose_eligibility": {"student_learning": True}}},
    )
    mcq_formal = MCQQuestion(
        id=str(uuid.uuid4()),
        topic_id=topic.id,
        question_text="Balanced equation check?",
        option_a="2H2 + O2 -> 2H2O",
        option_b="H2 + O2 -> H2O",
        option_c="H2 + O -> H2O",
        option_d="2H + O -> H2O",
        correct_option=OptionKey.A,
        explanation="Mass conservation.",
        difficulty=QuestionDifficulty.EASY,
        status=QuestionStatus.PUBLISHED,
        language="en",
        formal_assessment_eligible=True,
        reviewer_id=seed_data["teacher_user"].id,
    )
    db_session.add_all([lc_ok, mcq_formal])
    db_session.commit()

    r2 = CurriculumPromotionService.compute_chapter_readiness(db_session, ch)
    assert "LEARNING_AVAILABLE" in r2["readiness_flags"]
    assert "PRACTICE_AVAILABLE" in r2["readiness_flags"]
    assert "ASSESSMENT_AVAILABLE" in r2["readiness_flags"]
    assert r2["approved_learning_content_count"] == 1
    assert r2["formal_assessment_eligible_count"] == 1


def test_activate_approved_content_idempotent_and_rejects_historical_db(db_session, seed_data, tmp_path):
    lc_ok = LearningContent(
        id=str(uuid.uuid4()),
        topic_id=seed_data["topic"].id,
        content_type=list(ContentType)[0],
        title="Approved Passage",
        content_text="Verified scientific passage.",
        source_document="Std-10.pdf",
        source_page=10,
        content_metadata={
            "rights_status": "CLEARED",
            "academic_review": {
                "status": "HUMAN_APPROVED",
                "reviewer_id": seed_data["teacher_user"].id,
                "reviewed_at": "2026-12-16T00:00:00Z",
                "purpose_eligibility": {"student_learning": True},
            }
        },
    )
    lc_pend = LearningContent(
        id=str(uuid.uuid4()),
        topic_id=seed_data["topic"].id,
        content_type=list(ContentType)[0],
        title="Unapproved Passage",
        content_text="Unreviewed passage.",
        source_document="Std-10.pdf",
        source_page=11,
        content_metadata={"academic_review": {"status": "PENDING_ACADEMIC_REVIEW", "purpose_eligibility": {"student_learning": False}}},
    )
    db_session.add_all([lc_ok, lc_pend])
    db_session.commit()

    # Must reject historical edunavika.db
    with pytest.raises(RuntimeError, match="protected historical database"):
        CurriculumPromotionService.activate_approved_content(
            staging_db=db_session,
            runtime_db=db_session,
            runtime_db_url="sqlite:///./edunavika.db",
        )

    # Same DB idempotent check -> already_present=1 (since lc_ok is already in db_session), skipped_unapproved=1
    disp_url = f"sqlite:///{(tmp_path / 'runtime_disp.db').as_posix()}"
    res = CurriculumPromotionService.activate_approved_content(
        staging_db=db_session,
        runtime_db=db_session,
        runtime_db_url=disp_url,
    )
    assert res["already_present"] == 1
    assert res["skipped_unapproved"] == 1


def test_catalog_readiness_and_academic_review_topic_filter_and_priority(
    client,
    db_session,
    seed_data,
    student_auth_headers,
    teacher_auth_headers,
):
    # Catalog endpoint returns readiness_flags & primary_readiness_state
    cat_resp = client.get("/api/v1/curriculum/catalog", headers=student_auth_headers)
    assert cat_resp.status_code == 200
    stds = cat_resp.json()["standards"]
    assert len(stds) >= 1
    ch0 = stds[0]["subjects"][0]["chapters"][0]
    assert "readiness_flags" in ch0
    assert "primary_readiness_state" in ch0

    # Academic review queue detects missing_provenance & filters by topic_id
    lc_no_prov = LearningContent(
        id=str(uuid.uuid4()),
        topic_id=seed_data["topic"].id,
        content_type=list(ContentType)[0],
        title="Missing Source Passage",
        content_text="Content missing source document and page.",
        source_document=None,
        source_page=None,
        content_metadata={"academic_review": {"status": "PENDING_ACADEMIC_REVIEW", "purpose_eligibility": {"student_learning": False}}},
    )
    db_session.add(lc_no_prov)
    db_session.commit()

    q_res = AcademicReviewService(db_session).list_review_queue(
        topic_id=seed_data["topic"].id,
        prioritize_complete_chapters=True,
    )
    assert q_res["total"] == 1
    assert q_res["backlog_stats"]["missing_provenance"] == 1
    assert q_res["items"][0]["missing_provenance"] is True
    assert q_res["items"][0]["chapter_review_progress"]["pending"] == 1

    hist_db = REPO_ROOT / "edunavika.db"
    if hist_db.exists():
        import os

        expected_env = os.getenv("EDUNAVIKA_EXPECTED_HISTORICAL_SHA256", "").strip().upper()
        assert hashlib.sha256(hist_db.read_bytes()).hexdigest().upper() in ({expected_env} if expected_env else KNOWN_HISTORICAL_SHA256S)
